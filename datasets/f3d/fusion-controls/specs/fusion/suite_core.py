# SPDX-License-Identifier: CC0-1.0
# CC0 control-suite builder: core (units, enums, refs, sketches, step runner).
import adsk.core, adsk.fusion, math, os, json, traceback, zlib, struct, tempfile

F = adsk.fusion
C = adsk.core
P3 = C.Point3D.create
V3 = C.Vector3D.create
TOL_AMBIG = 0.0001  # cm (0.001 mm)


class StepError(Exception):
    pass


class Unsupported(Exception):
    pass


def app():
    return C.Application.get()


# ---------- values ----------
def _num(v):
    return ('%.10g' % v) if isinstance(v, (int, float)) else str(v)


def L(v):
    if isinstance(v, dict) and 'expr' in v:
        return C.ValueInput.createByString(v['expr'])
    return C.ValueInput.createByString(_num(v) + ' mm')


def A(v):
    if isinstance(v, dict) and 'expr' in v:
        return C.ValueInput.createByString(v['expr'])
    return C.ValueInput.createByString(_num(v) + ' deg')


def U(v):
    if isinstance(v, dict) and 'expr' in v:
        return C.ValueInput.createByString(v['expr'])
    return C.ValueInput.createByReal(float(v))


def pt(xyz):
    return P3(xyz[0] / 10.0, xyz[1] / 10.0, (xyz[2] if len(xyz) > 2 else 0) / 10.0)


def vec(xyz):
    return V3(xyz[0], xyz[1], xyz[2] if len(xyz) > 2 else 0)


def coll(items):
    oc = C.ObjectCollection.create()
    for i in items:
        oc.add(i)
    return oc


def seq(c):
    if c is None:
        return []
    if hasattr(c, 'count') and hasattr(c, 'item') and not isinstance(c, (list, tuple)):
        try:
            return [c.item(i) for i in range(c.count)]
        except Exception:
            pass
    return list(c)


def mm3(p):
    return [round(p.x * 10, 6), round(p.y * 10, 6), round(p.z * 10, 6)]


# ---------- enums ----------
_ENUM = None


def _enum_table():
    global _ENUM
    if _ENUM is None:
        _ENUM = {}
        for mod in (F, C):
            for cn in dir(mod):
                if cn.startswith('_') or cn.endswith('_classType'):
                    continue
                cls = getattr(mod, cn)
                if not isinstance(cls, type):
                    continue
                for a in dir(cls):
                    if a.startswith('_'):
                        continue
                    try:
                        v = getattr(cls, a)
                    except Exception:
                        continue
                    if isinstance(v, int) and not isinstance(v, bool):
                        _ENUM.setdefault(a, v)
    return _ENUM


def EN(name):
    if isinstance(name, int):
        return name
    t = _enum_table()
    if name not in t:
        raise StepError('unknown enum name %r' % name)
    return t[name]


def EM(clsname, token):
    """Pick a member of enum class clsname whose name contains token (case/underscore-insensitive)."""
    if token is None:
        return None
    cls = getattr(F, clsname, None) or getattr(C, clsname, None)
    if cls is None:
        raise StepError('no enum class ' + clsname)
    if hasattr(cls, token):
        return getattr(cls, token)
    tk = token.lower().replace('_', '')
    cands = [a for a in dir(cls) if not a.startswith('_') and isinstance(getattr(cls, a), int) and tk in a.lower()]
    if len(cands) == 1:
        return getattr(cls, cands[0])
    exact = [a for a in cands if a.lower().startswith(tk)]
    if len(exact) == 1:
        return getattr(cls, exact[0])
    raise StepError('enum %s: token %r matches %r (members %r)' % (
        clsname, token, cands, [a for a in dir(cls) if not a.startswith('_') and isinstance(getattr(cls, a), int)]))


def OP(name):
    return EN(name)


# ---------- context ----------
class Ctx:
    def __init__(self, design, case_id, tmpdir):
        self.design = design
        self.root = design.rootComponent
        self.case_id = case_id
        self.steps = {}
        self.sketches = {}
        self.named = {}
        self.made = []
        self.notes = []
        self.tmp = tmpdir
        self.defaults_used = []

    def note(self, s):
        self.notes.append(s)


def all_bodies(ctx, occ=None):
    root = ctx.root
    if occ is not None:
        return seq(occ.bRepBodies)
    out = seq(root.bRepBodies)
    for o in seq(root.allOccurrences):
        out += seq(o.bRepBodies)
    return out


def all_mesh(ctx):
    out = seq(ctx.root.meshBodies)
    for o in seq(ctx.root.allOccurrences):
        try:
            out += seq(o.component.meshBodies) if o.component.meshBodies.count else []
        except Exception:
            pass
    return out


def find_occ(ctx, name):
    for o in seq(ctx.root.allOccurrences):
        if o.name == name:
            return o
    raise StepError('no occurrence named %r (have %r)' % (name, [o.name for o in seq(ctx.root.allOccurrences)]))


def _dist(a, b):
    """Distance from Point3D a to a trimmed BRep face/edge/body (measureMinimumDistance uses untrimmed surfaces)."""
    if isinstance(b, F.BRepEdge):
        return _edge_dist(a, b)
    if isinstance(b, F.BRepFace):
        return _face_dist(a, b)
    if isinstance(b, F.BRepBody):
        if b.isSolid and b.pointContainment(a) == F.PointContainment.PointInsidePointContainment:
            return 0.0
        return min(_face_dist(a, f) for f in seq(b.faces))
    return app().measureManager.measureMinimumDistance(a, b).value


def _edge_dist(P, e):
    ev = e.evaluator
    ok, s, t = ev.getParameterExtents()
    best = min(P.distanceTo(e.startVertex.geometry) if e.startVertex else 1e9, P.distanceTo(e.endVertex.geometry) if e.endVertex else 1e9)
    try:
        ok, prm = ev.getParameterAtPoint(P)
        if ok and min(s, t) - 1e-9 <= prm <= max(s, t) + 1e-9:
            ok, q = ev.getPointAtParameter(prm)
            best = min(best, P.distanceTo(q))
    except Exception:
        pass
    # sample fallback for curved edges
    ok, pts = ev.getStrokes(s, t, 0.0005)
    if ok:
        for i in range(len(pts) - 1):
            best = min(best, _seg_dist(P, pts[i], pts[i + 1]))
    return best


def _seg_dist(P, A_, B_):
    ax, ay, az = B_.x - A_.x, B_.y - A_.y, B_.z - A_.z
    L2 = ax * ax + ay * ay + az * az
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((P.x - A_.x) * ax + (P.y - A_.y) * ay + (P.z - A_.z) * az) / L2))
    return math.sqrt((A_.x + t * ax - P.x) ** 2 + (A_.y + t * ay - P.y) ** 2 + (A_.z + t * az - P.z) ** 2)


def _face_dist(P, f):
    ev = f.evaluator
    try:
        ok, prm = ev.getParameterAtPoint(P)
        if ok and ev.isParameterOnFace(prm):
            ok, q = ev.getPointAtParameter(prm)
            return P.distanceTo(q)
    except Exception:
        pass
    return min([_edge_dist(P, e) for e in seq(f.edges)] or [1e9])


def _pick(cands, keyfun, what):
    if not cands:
        raise StepError('no candidate for ' + what)
    sc = sorted(((keyfun(c), i, c) for i, c in enumerate(cands)), key=lambda t: (t[0], t[1]))
    if len(sc) > 1 and sc[1][0] - sc[0][0] < TOL_AMBIG:
        raise StepError('ambiguous %s: two candidates within 0.001 mm (d=%.6f mm, %.6f mm)' % (what, sc[0][0] * 10, sc[1][0] * 10))
    return sc[0][2]


def face_normal(f, p=None):
    ev = f.evaluator
    q = p if p is not None else f.pointOnFace
    ok, n = ev.getNormalAtPoint(q)
    return n


def resolve(ctx, ref):
    if ref is None:
        return None
    if isinstance(ref, list):
        return [resolve(ctx, r) for r in ref]
    if not isinstance(ref, dict):
        raise StepError('bad ref %r' % (ref,))
    k = list(ref.keys())
    if 'face' in ref:
        d = ref['face']
        occ = find_occ(ctx, d['occ']) if 'occ' in d else None
        P = pt(d['at'])
        faces = []
        for b in all_bodies(ctx, occ):
            for f in seq(b.faces):
                if 'n' in d:
                    if f.geometry.surfaceType != C.SurfaceTypes.PlaneSurfaceType:
                        continue
                    n = face_normal(f)
                    w = vec(d['n'])
                    w.normalize()
                    if n.angleTo(w) > math.radians(1.0):
                        continue
                faces.append(f)
        return _pick(faces, lambda f: _dist(P, f), 'face at %r' % (d['at'],))
    if 'edge' in ref:
        d = ref['edge']
        occ = find_occ(ctx, d['occ']) if 'occ' in d else None
        P = pt(d['at'])
        edges = [e for b in all_bodies(ctx, occ) for e in seq(b.edges)]
        return _pick(edges, lambda e: _dist(P, e), 'edge at %r' % (d['at'],))
    if 'vertex' in ref:
        d = ref['vertex']
        occ = find_occ(ctx, d['occ']) if 'occ' in d else None
        P = pt(d['at'])
        vs = [v for b in all_bodies(ctx, occ) for v in seq(b.vertices)]
        return _pick(vs, lambda v: v.geometry.distanceTo(P), 'vertex at %r' % (d['at'],))
    if 'body' in ref:
        d = ref['body']
        if isinstance(d, str):
            for b in all_bodies(ctx):
                if b.name == d:
                    return b
            raise StepError('no body named %r (have %r)' % (d, [b.name for b in all_bodies(ctx)]))
        P = pt(d['at'])
        return _pick(all_bodies(ctx), lambda b: _dist(P, b), 'body at %r' % (d['at'],))
    if 'mesh_body' in ref:
        for m in all_mesh(ctx):
            if m.name == ref['mesh_body']:
                return m
        raise StepError('no mesh body %r (have %r)' % (ref['mesh_body'], [m.name for m in all_mesh(ctx)]))
    if 'origin' in ref:
        r = ctx.root
        return {'XY': r.xYConstructionPlane, 'XZ': r.xZConstructionPlane, 'YZ': r.yZConstructionPlane,
                'X': r.xConstructionAxis, 'Y': r.yConstructionAxis, 'Z': r.zConstructionAxis,
                'O': r.originConstructionPoint}[ref['origin']]
    if 'step' in ref:
        if ref['step'] not in ctx.steps:
            raise StepError('step %r not built yet' % ref['step'])
        return ctx.steps[ref['step']]
    if 'sketch' in ref and isinstance(ref['sketch'], str) and len(k) == 1:
        return get_sketch(ctx, ref['sketch'])
    if 'curve' in ref:
        if ref['curve'] not in ctx.named:
            raise StepError('no sketch entity %r' % ref['curve'])
        return ctx.named[ref['curve']]
    if 'profile' in ref:
        d = ref['profile']
        return find_profile(ctx, get_sketch(ctx, d['sketch']), d['at'], d.get('space') == 'model' or ref.get('space') == 'model')
    if 'open_profile' in ref:
        return ctx.root.createOpenProfile(coll([ctx.named[n] for n in ref['open_profile']]), False)
    if 'occ' in ref:
        return find_occ(ctx, ref['occ'])
    raise StepError('unknown ref form %r' % (ref,))


def R(ctx, refs, key, required=True):
    if key not in refs:
        if required:
            raise StepError('missing ref ' + key)
        return None
    return resolve(ctx, refs[key])


def RL(ctx, refs, key, required=True):
    v = R(ctx, refs, key, required)
    if v is None:
        return None
    return v if isinstance(v, list) else [v]


def get_sketch(ctx, name):
    if name in ctx.sketches:
        return ctx.sketches[name]
    for s in seq(ctx.root.sketches):
        if s.name == name:
            return s
    raise StepError('no sketch %r' % name)


# ---------- profiles ----------
def _segments_of_profile(pr):
    segs = []
    for lp in seq(pr.profileLoops):
        for pc in seq(lp.profileCurves):
            geo = pc.geometry
            ev = geo.evaluator
            ok, s, e = ev.getParameterExtents()
            ok, pts = ev.getStrokes(s, e, 0.0005)
            for a, b in zip(pts[:-1], pts[1:]):
                segs.append(((a.x, a.y), (b.x, b.y)))
    return segs


def _inside(segs, x, y):
    c = False
    for (x1, y1), (x2, y2) in segs:
        if (y1 > y) != (y2 > y):
            xi = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if xi > x:
                c = not c
    return c


def find_profile(ctx, sk, at, model):
    if model:
        q = sk.modelToSketchSpace(pt(at))
        x, y = q.x, q.y
    else:
        x, y = at[0] / 10.0, at[1] / 10.0
    x, y = x + 1.2345e-7, y + 2.3456e-7  # keep the ray off stroke vertices
    best = None
    for pr in seq(sk.profiles):
        if _inside(_segments_of_profile(pr), x, y):
            a = pr.areaProperties(F.CalculationAccuracy.HighCalculationAccuracy).area
            if best is None or a < best[0]:
                best = (a, pr)
    if best is None:
        raise StepError('no profile of sketch %s contains %r (profiles: %d)' % (sk.name, at, sk.profiles.count))
    return best[1]


# ---------- sketches ----------
def plane_of(ctx, spec):
    r = ctx.root
    if isinstance(spec, str):
        if spec in ('XY', 'XZ', 'YZ'):
            return {'XY': r.xYConstructionPlane, 'XZ': r.xZConstructionPlane, 'YZ': r.yZConstructionPlane}[spec]
        if spec.startswith('offset:'):
            _, base, off = spec.split(':')
            pi = r.constructionPlanes.createInput()
            pi.setByOffset(plane_of(ctx, base), L(float(off)))
            return r.constructionPlanes.add(pi)
        raise StepError('bad plane ' + spec)
    return resolve(ctx, spec)


def make_sketch(ctx, sd, comp=None):
    comp = comp or ctx.root
    pl = plane_of(ctx, sd['plane'])
    is_face = isinstance(pl, F.BRepFace)
    if is_face and not sd.get('project_edges'):
        sk = comp.sketches.addWithoutEdges(pl)
    else:
        sk = comp.sketches.add(pl)
    if sd.get('name'):
        sk.name = sd['name']
    ctx.sketches[sk.name] = sk
    model = sd.get('space') == 'model'
    pts = {}

    def SP(p):
        q = sk.modelToSketchSpace(pt(p)) if model else pt(p)
        key = (round(q.x, 7), round(q.y, 7), round(q.z, 7))
        if key in pts:
            return pts[key]
        return q

    def remember(p, ent_pt):
        q = sk.modelToSketchSpace(pt(p)) if model else pt(p)
        pts[(round(q.x, 7), round(q.y, 7), round(q.z, 7))] = ent_pt

    def P2(p):
        return sk.modelToSketchSpace(pt(p)) if model else pt(p)

    for cv in sd.get('curves', []):
        ent = None
        if 'line' in cv:
            a, b = cv['line']
            ent = sk.sketchCurves.sketchLines.addByTwoPoints(SP(a), SP(b))
            remember(a, ent.startSketchPoint)
            remember(b, ent.endSketchPoint)
        elif 'circle' in cv:
            ent = sk.sketchCurves.sketchCircles.addByCenterRadius(P2(cv['circle']['c']), cv['circle']['r'] / 10.0)
        elif 'arc3' in cv:
            s, o, e = cv['arc3']
            ent = sk.sketchCurves.sketchArcs.addByThreePoints(SP(s), P2(o), SP(e))
            remember(s, ent.startSketchPoint)
            remember(e, ent.endSketchPoint)
        elif 'point' in cv:
            ent = sk.sketchPoints.add(P2(cv['point']))
            remember(cv['point'], ent)
        elif 'spline' in cv:
            sp = cv['spline']
            fit = sp['points'] if isinstance(sp, dict) else sp
            ent = sk.sketchCurves.sketchFittedSplines.add(coll([P2(p) for p in fit]))
            if (isinstance(sp, dict) and sp.get('closed')) or cv.get('closed'):
                ent.isClosed = True
        elif 'cp_spline' in cv:
            d = cv['cp_spline']
            deg = {1: 'SplineDegreeOne', 2: 'SplineDegreeTwo', 3: 'SplineDegreeThree', 5: 'SplineDegreeFive'}[d.get('degree', 3)]
            ent = sk.sketchCurves.sketchControlPointSplines.add([P2(p) for p in d['points']], getattr(F.SplineDegrees, deg))
        elif 'ellipse' in cv:
            d = cv['ellipse']
            c, m = d['c'], d['major']
            dx, dy = m[0] - c[0], m[1] - c[1]
            n = math.hypot(dx, dy)
            mp = [c[0] - dy / n * d['minor_r'], c[1] + dx / n * d['minor_r']]
            ent = sk.sketchCurves.sketchEllipses.add(P2(c), P2(m), P2(mp))
        elif 'ellipse_arc' in cv:
            d = cv['ellipse_arc']
            ent = sk.sketchCurves.sketchEllipticalArcs.addByAngle(P2(d['c']), V3(d['major'][0] / 10.0, d['major'][1] / 10.0, 0),
                                                                    V3(d['minor'][0] / 10.0, d['minor'][1] / 10.0, 0),
                                                                    math.radians(d['start']), math.radians(d['sweep']))
        elif 'conic' in cv:
            d = cv['conic']
            ent = sk.sketchCurves.sketchConicCurves.add(P2(d['start']), P2(d['end']), P2(d['apex']), d['rho'])
        elif 'text' in cv:
            d = cv['text']
            txt = d['expression']
            if len(txt) >= 2 and txt[0] == txt[-1] and txt[0] in "'\"":
                txt = txt[1:-1]
            hv = d['height']
            if isinstance(hv, dict):
                hv = app().activeProduct.unitsManager.evaluateExpression(hv['expr'], 'mm') * 10
            ti = sk.sketchTexts.createInput2(txt, hv / 10.0)
            ti.setAsMultiLine(P2(d['corner']), P2(d['diagonal']),
                              getattr(C.HorizontalAlignments, d.get('h_align', 'Left') + 'HorizontalAlignment'),
                              getattr(C.VerticalAlignments, d.get('v_align', 'Bottom') + 'VerticalAlignment'),
                              d.get('spacing', 0))
            if d.get('font'):
                ti.fontName = d['font']
            ent = sk.sketchTexts.add(ti)
        else:
            raise StepError('unknown curve %r' % (cv,))
        if cv.get('construction'):
            ent.isConstruction = True
        if cv.get('centerline'):
            ent.isCenterLine = True
        if cv.get('name'):
            ctx.named[sk.name + '.' + cv['name']] = ent
    return sk


# ---------- PNG / SVG ----------
def png_path(ctx):
    p = os.path.join(ctx.tmp, 'suite_canvas.png')
    if not os.path.exists(p):
        w, h = 64, 32
        raw = b''
        for y in range(h):
            raw += b'\x00' + b''.join((b'\xff\x00\x00' if x < 32 else b'\x00\x00\xff') for x in range(w))

        def chunk(t, d):
            c = struct.pack('>I', len(d)) + t + d
            return c + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
        png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + \
            chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')
        open(p, 'wb').write(png)
    return p


def svg_path(ctx):
    p = os.path.join(ctx.tmp, 'suite_tri.svg')
    if not os.path.exists(p):
        open(p, 'w').write('<svg xmlns="http://www.w3.org/2000/svg" width="20mm" height="10mm" viewBox="0 0 20 10">'
                           '<path d="M 0 0 L 20 0 L 0 10 Z" fill="none" stroke="black"/></svg>')
    return p


# ---------- property setting ----------
def setp(obj, name, value):
    """Set property trying the raw value, then a ValueInput (real)."""
    try:
        setattr(obj, name, value)
        return
    except Exception as e1:
        err = e1
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            setattr(obj, name, C.ValueInput.createByReal(float(value)))
            return
        except Exception:
            pass
    raise StepError('set %s=%r failed: %s' % (name, value, err))
