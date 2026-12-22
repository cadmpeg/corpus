# SPDX-License-Identifier: CC0-1.0
# CC0 control-suite builder: readback.
import adsk.core, adsk.fusion, math
from suite_core import *  # noqa

SKIP = {'cast', 'classType', 'this', 'thisown', 'objectType', 'deleteMe', 'attributes', 'nativeObject', 'createForAssemblyContext',
        'parentComponent', 'assemblyContext', 'timelineObject', 'baseFeature', 'linkedFeatures', 'faces', 'bodies', 'parentDesign',
        'entityToken', 'meshManager', 'isValid', 'healthState', 'errorOrWarningMessage'}


def g(fn):
    try:
        return fn()
    except Exception as ex:
        return 'API_ERR: ' + str(ex).strip().splitlines()[0][:160] if str(ex).strip() else 'API_ERR'


def r6(v):
    return round(v, 6)


def brief(v, depth=0):
    if v is None or isinstance(v, (bool, int, str)):
        return v
    if isinstance(v, float):
        return r6(v)
    if isinstance(v, (list, tuple)):
        return [brief(x, depth + 1) for x in v[:40]]
    ot = g(lambda: v.objectType)
    if isinstance(ot, str) and ot.startswith('adsk::core::Point3D'):
        return {'point_mm': mm3(v)}
    if isinstance(ot, str) and ot.startswith('adsk::core::Vector3D'):
        return {'vector': [r6(v.x), r6(v.y), r6(v.z)]}
    if isinstance(ot, str) and ('Parameter' in ot):
        return {'type': ot.split('::')[-1], 'name': g(lambda: v.name), 'expression': g(lambda: v.expression), 'value': g(lambda: r6(v.value)),
                'unit': g(lambda: v.unit)}
    if hasattr(v, 'count') and hasattr(v, 'item') and depth < 2:
        n = g(lambda: v.count)
        if isinstance(n, int):
            return {'type': ot.split('::')[-1] if isinstance(ot, str) else '?', 'count': n,
                    'items': [brief(g(lambda i=i: v.item(i)), depth + 1) for i in range(min(n, 20))]}
    if depth < 2 and isinstance(ot, str) and ('Definition' in ot or 'Input' in ot or 'Override' in ot or 'Limits' in ot or 'Motion' in ot):
        return {'type': ot.split('::')[-1], 'props': props(v, depth + 1)}
    nm = g(lambda: v.name)
    return {'type': ot.split('::')[-1] if isinstance(ot, str) else str(type(v)), 'name': nm if isinstance(nm, str) and not nm.startswith('API_ERR') else None}


def props(o, depth=0):
    d = {}
    for a in dir(o):
        if a.startswith('_') or a in SKIP:
            continue
        v = g(lambda: getattr(o, a))
        if callable(v):
            continue
        d[a] = brief(v, depth) if not (isinstance(v, str) and v.startswith('API_ERR')) else v
    return d


def body_rec(b, comp_name):
    bb = b.boundingBox
    return {'name': b.name, 'component': comp_name, 'kind': 'solid' if b.isSolid else 'surface',
            'volume_mm3': round(b.volume * 1000, 4) if b.isSolid else 0.0, 'area_mm2': round(b.area * 100, 4),
            'faces': b.faces.count, 'edges': b.edges.count, 'vertices': b.vertices.count, 'shells': b.shells.count,
            'bbox_min_mm': mm3(bb.minPoint), 'bbox_max_mm': mm3(bb.maxPoint), 'visible': g(lambda: b.isVisible),
            'light_bulb': g(lambda: b.isLightBulbOn), 'is_sheet_metal': g(lambda: b.isSheetMetal)}


def bodies_with_comp(ctx):
    out = [(b, ctx.root.name, None) for b in seq(ctx.root.bRepBodies)]
    for o in seq(ctx.root.allOccurrences):
        out += [(b, o.component.name, o.fullPathName) for b in seq(o.bRepBodies)]
    return out


def face_rec(f):
    ap = f.area
    c = g(lambda: f.centroid)
    n = None
    try:
        ok, prm = f.evaluator.getParameterAtPoint(c)
        ok2, nv = f.evaluator.getNormalAtParameter(prm)
        n = [r6(nv.x), r6(nv.y), r6(nv.z)]
    except Exception:
        n = g(lambda: [r6(x) for x in face_normal(f).asArray()])
    return {'type': g(lambda: f.geometry.objectType.split('::')[-1]), 'area_mm2': round(ap * 100, 4),
            'centroid_mm': mm3(c) if not isinstance(c, str) else c, 'normal': n}


def edge_rec(e):
    return {'type': g(lambda: e.geometry.objectType.split('::')[-1]), 'length_mm': round(e.length * 10, 4),
            'start_mm': g(lambda: mm3(e.startVertex.geometry)), 'end_mm': g(lambda: mm3(e.endVertex.geometry))}


def mesh_stats(m):
    """Each value on its own; one failure never drops the others."""
    def gm(fn):
        try:
            return fn()
        except Exception as e:
            return 'API_ERR ' + str(e).strip().splitlines()[-1][:120]
    pm = gm(lambda: m.mesh)
    dm = gm(lambda: m.displayMesh)
    rec = {'name': gm(lambda: m.name),
           'nodes': gm(lambda: pm.nodeCount), 'triangles': gm(lambda: pm.triangleCount),
           'quads': gm(lambda: pm.quadCount), 'polygons': gm(lambda: pm.polygonCount),
           'display_nodes': gm(lambda: dm.nodeCount), 'display_triangles': gm(lambda: dm.triangleCount),
           'face_groups': gm(lambda: m.faceGroups.count),
           'area_mm2': gm(lambda: round(m.area * 100, 4)), 'volume_mm3': gm(lambda: round(m.volume * 1000, 4)),
           'closed': gm(lambda: m.isClosed), 'oriented': gm(lambda: m.isOriented),
           'bbox_min_mm': gm(lambda: mm3(m.boundingBox.minPoint)), 'bbox_max_mm': gm(lambda: mm3(m.boundingBox.maxPoint)),
           'component': gm(lambda: m.parentComponent.name)}
    return rec


def timeline(ctx):
    tl = g(lambda: ctx.design.timeline)
    if isinstance(tl, str):
        return {'error': tl}
    items = []
    for i in range(tl.count):
        t = tl.item(i)
        items.append({'index': i, 'name': g(lambda: t.name), 'type': g(lambda: t.entity.objectType.split('::')[-1]),
                      'isSuppressed': g(lambda: t.isSuppressed), 'isRolledBack': g(lambda: t.isRolledBack),
                      'healthState': g(lambda: t.healthState), 'message': g(lambda: t.errorOrWarningMessage),
                      'group': g(lambda: t.parentGroup.name if t.parentGroup else None)})
    groups = [{'name': g(lambda: gr.name), 'collapsed': g(lambda: gr.isCollapsed), 'suppressed': g(lambda: gr.isSuppressed)}
              for gr in seq(tl.timelineGroups)] if not isinstance(g(lambda: tl.timelineGroups), str) else []
    return {'items': items, 'marker': g(lambda: tl.markerPosition), 'count': tl.count, 'groups': groups}


def sketches(ctx):
    out = []
    allsk = seq(ctx.root.sketches)
    for o in seq(ctx.root.allOccurrences):
        allsk += seq(o.component.sketches)
    for s in allsk:
        curves = []
        for c in seq(s.sketchCurves):
            rec = {'type': c.objectType.split('::')[-1], 'construction': g(lambda: c.isConstruction), 'centerline': g(lambda: c.isCenterLine),
                   'reference': g(lambda: c.isReference), 'fixed': g(lambda: c.isFixed), 'linked': g(lambda: c.isLinked)}
            for a in ('startSketchPoint', 'endSketchPoint', 'centerSketchPoint'):
                v = g(lambda: getattr(c, a))
                if not isinstance(v, str) and v is not None:
                    rec[a.replace('SketchPoint', '_mm')] = mm3(v.geometry)
            r_ = g(lambda: c.radius)
            if isinstance(r_, float):
                rec['radius_mm'] = r6(r_ * 10)
            curves.append(rec)
        texts = [{'text': g(lambda: t.text), 'height_mm': g(lambda: r6(t.height * 10)), 'font': g(lambda: t.fontName)} for t in seq(s.sketchTexts)]
        out.append({'name': s.name, 'component': g(lambda: s.parentComponent.name), 'origin_mm': g(lambda: mm3(s.origin)),
                    'xDirection': g(lambda: [r6(x) for x in s.xDirection.asArray()]), 'yDirection': g(lambda: [r6(x) for x in s.yDirection.asArray()]),
                    'visible': g(lambda: s.isLightBulbOn), 'curves': curves, 'points': s.sketchPoints.count, 'texts': texts,
                    'constraints': [c.objectType.split('::')[-1] for c in seq(s.geometricConstraints)],
                    'dimensions': [{'type': d.objectType.split('::')[-1], 'expression': g(lambda: d.parameter.expression),
                                    'driving': g(lambda: d.isDriving), 'value': g(lambda: r6(d.value))} for d in seq(s.sketchDimensions)],
                    'profile_areas_mm2': [g(lambda: round(pr.areaProperties().area * 100, 4)) for pr in seq(s.profiles)]})
    return out


def occurrences(ctx):
    out = []
    for o in seq(ctx.root.allOccurrences):
        t = o.transform2
        out.append({'path': o.fullPathName, 'component': o.component.name, 'transform2': [r6(x if i not in (3, 7, 11) else x * 10) for i, x in enumerate(t.asArray())],
                    'isGrounded': g(lambda: o.isGrounded), 'isGroundToParent': g(lambda: o.isGroundToParent), 'visible': g(lambda: o.isLightBulbOn)})
    return {'occurrences': out, 'pending_snapshot': g(lambda: ctx.design.snapshots.hasPendingSnapshot)}


def joints(ctx):
    out = []
    for coll_name in ('allJoints', 'allAsBuiltJoints'):
        for j in seq(getattr(ctx.root, coll_name)):
            jm = g(lambda: j.jointMotion)
            rec = {'collection': coll_name, 'name': j.name, 'motion': props(jm, 1) if not isinstance(jm, str) else jm,
                   'offset': g(lambda: brief(j.offset)), 'angle': g(lambda: brief(j.angle)), 'flipped': g(lambda: j.isFlipped),
                   'health': g(lambda: j.healthState)}
            for a in ('geometryOrOriginOne', 'geometryOrOriginTwo', 'geometry'):
                gg = g(lambda: getattr(j, a))
                if gg is not None and not isinstance(gg, str):
                    rec[a] = {'origin_mm': g(lambda: mm3(gg.origin)), 'primary': g(lambda: [r6(x) for x in gg.primaryAxisVector.asArray()]),
                              'z': g(lambda: [r6(x) for x in gg.thirdAxisVector.asArray()])}
            out.append(rec)
    out += [{'collection': 'jointOrigins', 'name': jo.name, 'props': props(jo, 1)} for jo in seq(ctx.root.allJointOrigins)]
    out += [{'collection': 'motionLinks', 'name': ml.name, 'props': props(ml, 1)} for ml in seq(ctx.root.motionLinks)]
    out += [{'collection': 'rigidGroups', 'name': rg.name, 'occs': [o.fullPathName for o in seq(rg.occurrences)]} for rg in seq(ctx.root.allRigidGroups)]
    out += [{'collection': 'contactSets', 'name': cs.name} for cs in seq(ctx.design.contactSets)]
    return out


def sheet_metal(ctx):
    r = ctx.root.activeSheetMetalRule
    rec = {'isSheetMetal': [(b.name, g(lambda: b.isSheetMetal)) for b in seq(ctx.root.bRepBodies)]}
    if r:
        rec.update({'rule': r.name, 'thickness': brief(g(lambda: r.thickness)), 'kFactor': brief(g(lambda: r.kFactor)),
                    'bendRadius': brief(g(lambda: r.bendRadius)), 'reliefShape': g(lambda: r.reliefShape),
                    'reliefWidth': brief(g(lambda: r.reliefWidth)), 'reliefDepth': brief(g(lambda: r.reliefDepth)),
                    'twoBendReliefShape': g(lambda: r.twoBendReliefShape), 'twoBendReliefSize': brief(g(lambda: r.twoBendReliefSize)),
                    'threeBendReliefShape': g(lambda: r.threeBendReliefShape)})
    rec['flatPattern'] = g(lambda: ctx.root.flatPattern is not None)
    return rec


def readback(ctx, keys):
    out = {}
    bc = bodies_with_comp(ctx)
    out['bodies'] = [dict(body_rec(b, cn), occurrence=op) for b, cn, op in bc]
    out['volume_mm3'] = round(sum(b.volume for b, _, _ in bc if b.isSolid) * 1000, 4)
    out['body_count'] = len(bc)
    out['mesh_body_count'] = len(all_mesh(ctx))
    out['timeline'] = timeline(ctx)
    if 'area' in keys:
        out['area_mm2'] = round(sum(b.area for b, _, _ in bc) * 100, 4)
    if 'faces' in keys:
        out['faces'] = {b.name + ('@' + op if op else ''): [face_rec(f) for f in seq(b.faces)] for b, _, op in bc}
    if 'edges' in keys:
        out['edges'] = {b.name + ('@' + op if op else ''): [edge_rec(e) for e in seq(b.edges)] for b, _, op in bc}
    if 'bbox' in keys and bc:
        mins = [b.boundingBox.minPoint for b, _, _ in bc]
        maxs = [b.boundingBox.maxPoint for b, _, _ in bc]
        out['bbox_mm'] = {'min': [round(min(p.x for p in mins) * 10, 6), round(min(p.y for p in mins) * 10, 6), round(min(p.z for p in mins) * 10, 6)],
                          'max': [round(max(p.x for p in maxs) * 10, 6), round(max(p.y for p in maxs) * 10, 6), round(max(p.z for p in maxs) * 10, 6)]}
    if 'params' in keys:
        out['params'] = g(lambda: [{'name': p.name, 'expression': g(lambda: p.expression), 'value': g(lambda: r6(p.value)), 'unit': g(lambda: p.unit),
                          'role': g(lambda: p.role) if hasattr(p, 'role') else None, 'kind': p.objectType.split('::')[-1],
                          'feature': g(lambda: p.createdBy.name if p.createdBy else None) if hasattr(p, 'createdBy') else None,
                          'comment': g(lambda: p.comment)}
                         for p in seq(ctx.design.allParameters)])
    if 'feature_props' in keys:
        fp = []
        for sid, rec, obj in ctx.made:
            fp.append({'step': sid, 'recipe': rec, 'object': g(lambda: obj.objectType.split('::')[-1]), 'name': g(lambda: obj.name),
                       'health': g(lambda: obj.healthState), 'message': g(lambda: obj.errorOrWarningMessage), 'props': g(lambda: props(obj))})
        out['feature_props'] = fp
    if 'cyl_faces' in keys:
        cf = []
        for b, _, op in bc:
            for f in seq(b.faces):
                c = C.Cylinder.cast(f.geometry)
                if c:
                    cf.append({'body': b.name, 'axis_origin_mm': mm3(c.origin), 'axis': [r6(c.axis.x), r6(c.axis.y), r6(c.axis.z)], 'radius_mm': r6(c.radius * 10)})
        out['cyl_faces'] = cf
    if 'sketches' in keys:
        out['sketches'] = g(lambda: sketches(ctx))
    if 'occurrences' in keys:
        out['occurrences'] = g(lambda: occurrences(ctx))
    if 'joints' in keys:
        out['joints'] = g(lambda: joints(ctx))
    if 'mesh' in keys:
        out['mesh'] = [mesh_stats(m) for m in all_mesh(ctx)]
    if 'sheet_metal' in keys:
        out['sheet_metal'] = g(lambda: sheet_metal(ctx))
    if 'tspline' in keys:
        ts = []
        for ff in seq(ctx.root.features.formFeatures):
            for tb in seq(ff.tSplineBodies):
                ts.append({'form': ff.name, 'name': g(lambda: tb.name), 'tsm': g(lambda: tb.getTSMDescription())})
        out['tspline'] = ts
    if 'configurations' in keys:
        def cfg():
            t = ctx.design.configurationTopTable
            if t is None:
                return None
            return {'rows': [r.name for r in seq(t.rows)], 'columns': [g(lambda: c.title) for c in seq(t.columns)],
                    'active': g(lambda: t.activeRow.name),
                    'cells': [[g(lambda: brief(t.getCell(ci, ri), 1)) for ci in range(t.columns.count)] for ri in range(t.rows.count)]}
        out['configurations'] = g(cfg)
    if 'appearance' in keys:
        out['appearance'] = {'components': [{'name': ctx.root.name, 'material': g(lambda: ctx.root.material.name)}],
                             'bodies': [{'name': b.name, 'material': g(lambda: b.material.name), 'appearance': g(lambda: b.appearance.name),
                                         'opacity': g(lambda: b.opacity),
                                         'faces': [g(lambda: f.appearance.name) for f in seq(b.faces) if g(lambda: f.appearanceSourceType) not in (None,)]}
                                        for b, _, _ in bc],
                             'design_appearances': [a.name for a in seq(ctx.design.appearances)],
                             'units': g(lambda: ctx.design.fusionUnitsManager.distanceDisplayUnits)}
    if 'views' in keys:
        out['views'] = [{'name': v.name, 'eye_mm': g(lambda: mm3(v.camera.eye)), 'target_mm': g(lambda: mm3(v.camera.target)),
                         'up': g(lambda: [r6(x) for x in v.camera.upVector.asArray()])} for v in seq(ctx.design.namedViews)]
    if 'attributes' in keys:
        out['attributes'] = g(lambda: [{'group': a.groupName, 'name': a.name, 'value': a.value, 'parent': g(lambda: a.parent.objectType.split('::')[-1])}
                             for a in seq(ctx.design.findAttributes('', ''))])
    out['canvases'] = g(lambda: [c.name for c in seq(ctx.root.canvases)])
    out['decals'] = g(lambda: [d.name for d in seq(ctx.root.decals)])
    out['analyses'] = g(lambda: [a.name for a in seq(ctx.design.analyses)])
    return out
