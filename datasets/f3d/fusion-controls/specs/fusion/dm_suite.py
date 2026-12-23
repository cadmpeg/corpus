# SPDX-License-Identifier: CC0-1.0
import os as _os_s, sys as _sys_s
_sys_s.path.insert(0, _os_s.path.dirname(_os_s.path.abspath(__file__)))
import dm_scrub as SCRUB
# CC0 control-suite runner. Job: queue\suite_job.json {cases, bases, out, ids?, time_limit_s?, redo?}
# Each case: new empty design -> base steps -> case step 'F' -> readback -> local .f3d export -> close(False). Never saved to the cloud.
import adsk.core, adsk.fusion, json, os, sys, time, traceback, importlib, hashlib

Q = r'<FIXTURES_DIR>\queue'
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)


def _load():
    import suite_core, suite_recipes, suite_readback
    importlib.reload(suite_core)
    importlib.reload(suite_recipes)
    importlib.reload(suite_readback)
    return suite_core, suite_recipes, suite_readback


def check_expect(exp, rb, failed):
    if not exp:
        return []
    bad = []
    if exp.get('error'):
        if not failed:
            bad.append('expected an error, built without one')
        return bad
    if 'volume_mm3' in exp:
        v = rb['volume_mm3']
        if abs(v - exp['volume_mm3']) > max(0.01, 1e-5 * abs(exp['volume_mm3'])):
            bad.append('volume %.4f != expected %.4f' % (v, exp['volume_mm3']))
    if 'body_count' in exp and rb['body_count'] != exp['body_count']:
        bad.append('body_count %d != expected %d' % (rb['body_count'], exp['body_count']))
    return bad


def run(context):
    app = adsk.core.Application.get()
    res = {'done': [], 'more': False}
    try:
        job = json.load(open(os.path.join(Q, 'suite_job.json')))
        core, recs, rbk = _load()
        out_dir = job['out']
        os.makedirs(out_dir, exist_ok=True)
        bases = json.load(open(job['bases'], encoding='utf-8'))
        cases = [json.loads(l) for l in open(job['cases'], encoding='utf-8') if l.strip()]
        if job.get('ids'):
            want = set(job['ids'])
            cases = [c for c in cases if c['id'] in want]
        cases = [c for c in cases if c.get('mode', 'api') == 'api']
        prog_path = os.path.join(out_dir, 'progress.jsonl')
        done = {}
        if os.path.exists(prog_path):
            for l in open(prog_path, encoding='utf-8'):
                if l.strip():
                    r = json.loads(l)
                    done[r['id']] = r
        redo = set(job.get('redo', []))
        cur_path = os.path.join(out_dir, 'current.txt')
        if os.path.exists(cur_path):
            crashed = open(cur_path).read().strip()
            if crashed and crashed not in done:
                rec = {'id': crashed, 'status': 'failed', 'error': 'Fusion stopped (crash or hang) while building this case', 'crash': True}
                open(prog_path, 'a', encoding='utf-8').write(json.dumps(rec) + '\n')
                done[crashed] = rec
            os.remove(cur_path)
        t0 = time.time()
        limit = job.get('time_limit_s', 240)
        for c in cases:
            cid = c['id']
            if cid in done and cid not in redo:
                continue
            if time.time() - t0 > limit:
                res['more'] = True
                break
            open(cur_path, 'w').write(cid)
            rec = build_case(app, core, recs, rbk, c, bases, out_dir)
            open(prog_path, 'a', encoding='utf-8').write(json.dumps(rec) + '\n')
            os.remove(cur_path)
            res['done'].append({k: rec.get(k) for k in ('id', 'status', 'error', 'expect_mismatch', 'secs')})
    except Exception:
        res['error'] = traceback.format_exc()
    SCRUB.dump(res, open(os.path.join(Q, 'suite_result.json'), 'w'), indent=1)


def build_case(app, core, recs, rbk, c, bases, out_dir):
    cid = c['id']
    t0 = time.time()
    rec = {'id': cid, 'recipe': c['recipe'], 'base': c['base']}
    doc = None
    result = {'id': cid, 'license': 'CC0 1.0 (synthetic; built from the suite spec in a new empty design through the Fusion API)',
              'app_version': app.version, 'units': 'mm, degrees', 'case': c,
              'cloud': 'never saved; exported locally with FusionArchiveExportOptions; document closed without saving'}
    failed = None
    orient_restore = None
    try:
        # orientation must be set before the design exists
        orient = _find_orientation(c)
        if orient:
            gp = app.preferences.generalPreferences
            orient_restore = gp.defaultModelingOrientation
            gp.defaultModelingOrientation = (adsk.core.DefaultModelingOrientations.ZUpModelingOrientation if orient == 'z_up'
                                             else adsk.core.DefaultModelingOrientations.YUpModelingOrientation)
        doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
        design = adsk.fusion.Design.cast(app.activeProduct)
        design.designType = adsk.fusion.DesignTypes.ParametricDesignType
        design.fusionUnitsManager.distanceDisplayUnits = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
        ctx = core.Ctx(design, cid, Q)
        try:
            for st in bases[c['base']]['steps']:
                recs.do_step(ctx, st)
            main = {'id': 'F', 'recipe': c['recipe'], 'params': c.get('params', {}), 'refs': c.get('refs', {})}
            recs.do_step(ctx, main)
        except core.Unsupported as e:
            failed = ('unsupported', str(e))
        except Exception as e:
            failed = ('failed', str(e) if isinstance(e, core.StepError) else '%s: %s' % (type(e).__name__, e))
        expect_err = bool((c.get('expect') or {}).get('error'))
        if failed and not expect_err:
            rec['status'] = failed[0]
            rec['error'] = failed[1]
            result['status'] = failed[0]
            result['error'] = failed[1]
            try:
                result['partial_readback'] = rbk.readback(ctx, ['timeline'])
            except Exception:
                pass
        else:
            if failed:
                result['expected_error'] = failed[1]
            rb = rbk.readback(ctx, set(c.get('readback', [])))
            result['readback'] = rb
            result['notes'] = ctx.notes
            result['api_required_defaults'] = ctx.defaults_used
            mism = check_expect(c.get('expect'), rb, bool(failed))
            result['expect'] = c.get('expect')
            result['expect_mismatch'] = mism
            path = os.path.join(out_dir, cid + '.f3d')
            if os.path.exists(path):
                os.remove(path)
            ok = design.exportManager.execute(design.exportManager.createFusionArchiveExportOptions(path))
            result['export_ok'] = ok
            result['file'] = cid + '.f3d'
            rec['status'] = 'built' if ok else 'export_failed'
            result['status'] = rec['status']
            if mism:
                rec['expect_mismatch'] = mism
            rec['volume_mm3'] = rb['volume_mm3']
            rec['body_count'] = rb['body_count']
    except Exception:
        rec['status'] = 'failed'
        rec['error'] = 'runner: ' + traceback.format_exc()[-600:]
        result['status'] = 'failed'
        result['error'] = rec['error']
    finally:
        try:
            if doc:
                doc.close(False)
        except Exception:
            pass
        if orient_restore is not None:
            try:
                app.preferences.generalPreferences.defaultModelingOrientation = orient_restore
            except Exception:
                pass
    rec['secs'] = round(time.time() - t0, 1)
    result['secs'] = rec['secs']
    with open(os.path.join(out_dir, cid + '.json'), 'w', encoding='utf-8') as fh:
        SCRUB.dump(result, fh, indent=1, default=str)
    return rec


def _find_orientation(c):
    def walk(steps):
        for s in steps or []:
            if s.get('recipe') == 'doc_settings' and 'orientation' in (s.get('params') or {}):
                return s['params']['orientation']
            p = s.get('params') or {}
            r = walk(p.get('steps')) or walk(p.get('setup')) or walk(p.get('after'))
            if r:
                return r
        return None
    if c['recipe'] == 'doc_settings' and 'orientation' in c.get('params', {}):
        return c['params']['orientation']
    return walk([{'recipe': c['recipe'], 'params': c.get('params', {})}])
