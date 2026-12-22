# SPDX-License-Identifier: CC0-1.0
# CC0 control-suite builder: recipe handlers. Each handler(ctx, p, refs, step) returns the created object.
import adsk.core, adsk.fusion, math, os
from suite_core import *  # noqa

RECIPES = {}


def recipe(name):
    def deco(fn):
        RECIPES[name] = fn
        return fn
    return deco


def feats(ctx):
    return ctx.root.features


def prof_input(profs):
    return profs[0] if len(profs) == 1 else coll(profs)


def path_of(ctx, ents):
    if not isinstance(ents, list):
        ents = [ents]
    return feats(ctx).createPath(coll(ents), False)


def bool_or(p, k, d):
    return p[k] if k in p else d


# ---------------- generic ----------------
@recipe('none')
def r_none(ctx, p, refs, st):
    return None


@recipe('sequence')
def r_sequence(ctx, p, refs, st):
    last = None
    for s in p['steps']:
        last = do_step(ctx, s)
    return last


@recipe('sketch')
def r_sketch(ctx, p, refs, st):
    for op in p.get('ops', []):
        sketch_op(ctx, op)
    for c in p.get('constraints', []):
        sketch_constraint(ctx, c)
    for d in p.get('dimensions', []):
        sketch_dimension(ctx, d)
    names = [s['name'] for s in p.get('sketches', [])]
    return get_sketch(ctx, names[-1]) if names else None


def _first_new(ctx, sk, before_curves, name, res=None):
    if name:
        ent = None
        if res is not None:
            try:
                ent = res.item(0) if hasattr(res, 'item') else res
            except Exception:
                ent = res
        if ent is None:
            now = seq(sk.sketchCurves)
            ent = now[len(before_curves)] if len(now) > len(before_curves) else None
        ctx.named[sk.name + '.' + name] = ent


def sketch_op(ctx, op):
    sk = get_sketch(ctx, op['sketch'])
    before = seq(sk.sketchCurves)
    o = op['op']
    res = None
    if o == 'project':
        ents = resolve(ctx, op['entities'])
        res = sk.project2(ents, bool(op.get('linked', True))) if hasattr(sk, 'project2') else sk.project(ents[0])
    elif o == 'include':
        res = sk.include(resolve(ctx, op['entities'])[0])
    elif o == 'intersect':
        res = sk.intersectWithSketchPlane(resolve(ctx, op['entities']))
    elif o == 'project_cut_edges':
        res = sk.projectCutEdges(resolve(ctx, op['body']))
    elif o == 'project_to_surface':
        res = sk.projectToSurface(resolve(ctx, op['faces']), resolve(ctx, op['curves']), EN(op['type']),
                                  resolve(ctx, op['direction']) if op.get('direction') else None)
    elif o == 'fillet':
        a, b = resolve(ctx, op['one']), resolve(ctx, op['two'])
        pa, pb = _shared_end(a, b)
        res = sk.sketchCurves.sketchArcs.addFillet(a, pa, b, pb, op['radius'] / 10.0)
    elif o == 'polygon':
        res = sk.sketchCurves.sketchLines.addScribedPolygon(pt(op['center']), op['edges'], math.radians(op.get('angle', 0)),
                                                            op['radius'] / 10.0, bool(op.get('inscribed', True)))
    elif o == 'slot':
        s, e, w = pt(op['start']), pt(op['end']), L(op['width'])
        fn = {'center_to_center': sk.addCenterToCenterSlot, 'overall': sk.addOverallSlot, 'center_point': sk.addCenterPointSlot}[op.get('kind', 'center_to_center')]
        res = fn(s, e, w)
    elif o in ('copy', 'move'):
        m = C.Matrix3D.create()
        m.translation = V3(op.get('x', 0) / 10.0, op.get('y', 0) / 10.0, 0)
        ents = coll(resolve(ctx, op['curves']))
        res = sk.copy(ents, m) if o == 'copy' else sk.move(ents, m)
    elif o == 'redefine':
        res = sk.redefine(plane_of(ctx, op['plane']))
    else:
        raise Unsupported('sketch op ' + o)
    _first_new(ctx, sk, before, op.get('name'), res if o != 'fillet' else res)


def _shared_end(a, b):
    ends_a = [a.startSketchPoint.geometry, a.endSketchPoint.geometry]
    ends_b = [b.startSketchPoint.geometry, b.endSketchPoint.geometry]
    best = min(((pa.distanceTo(pb), pa, pb) for pa in ends_a for pb in ends_b), key=lambda t: t[0])
    # points slightly inside each curve from the shared end
    def inward(c, p):
        o = c.startSketchPoint.geometry if c.endSketchPoint.geometry.distanceTo(p) < 1e-9 else c.endSketchPoint.geometry
        return P3(p.x + (o.x - p.x) * 0.1, p.y + (o.y - p.y) * 0.1, 0)
    return inward(a, best[1]), inward(b, best[2])


def sketch_constraint(ctx, c):
    sk = get_sketch(ctx, c['sketch'])
    g = sk.geometricConstraints
    t = c['type']
    r = lambda k: resolve(ctx, c[k])
    m = {'coincident': lambda: g.addCoincident(_pt_or(r('a')), r('b')),
         'collinear': lambda: g.addCollinear(r('a'), r('b')),
         'concentric': lambda: g.addConcentric(r('a'), r('b')),
         'midpoint': lambda: g.addMidPoint(_pt_or(r('a')), r('b')),
         'parallel': lambda: g.addParallel(r('a'), r('b')),
         'perpendicular': lambda: g.addPerpendicular(r('a'), r('b')),
         'horizontal': lambda: g.addHorizontal(r('a')),
         'horizontal_points': lambda: g.addHorizontalPoints(r('a'), r('b')),
         'vertical': lambda: g.addVertical(r('a')),
         'vertical_points': lambda: g.addVerticalPoints(r('a'), r('b')),
         'tangent': lambda: g.addTangent(r('a'), r('b')),
         'smooth': lambda: g.addSmooth(r('a'), r('b')),
         'equal': lambda: g.addEqual(r('a'), r('b')),
         'symmetry': lambda: g.addSymmetry(r('a'), r('b'), r('axis')),
         'polygon': lambda: g.addPolygon(coll(r('curves'))),
         'offset': lambda: _offset_con(ctx, sk, g, c),
         'line_on_surface': lambda: g.addLineOnPlanarSurface(r('a'), r('face')),
         'line_parallel_surface': lambda: g.addLineParallelToPlanarSurface(r('a'), r('face')),
         'coincident_surface': lambda: g.addCoincidentToSurface(r('a'), r('face'))}
    if t not in m:
        raise Unsupported('constraint ' + t)
    m[t]()


def _offset_con(ctx, sk, g, c):
    curves = resolve(ctx, c['curves'])
    q = curves[0].startSketchPoint.geometry if hasattr(curves[0], 'startSketchPoint') else curves[0].geometry
    ctx.defaults_used.append('sketch offset constraint: addOffset needs a basePoint; passed the first curve start point, sign from the offset value')
    return g.addOffset(curves, L(c['offset']), q)


def _pt_or(e):
    return e


def _text_point(ent, sk):
    try:
        if hasattr(ent, 'centerSketchPoint'):
            q = ent.centerSketchPoint.geometry
        elif hasattr(ent, 'startSketchPoint'):
            q = ent.startSketchPoint.geometry
        else:
            q = ent.geometry
        return P3(q.x + 1.0, q.y + 1.0, 0)
    except Exception:
        return P3(1, 1, 0)


def sketch_dimension(ctx, d):
    sk = get_sketch(ctx, d['sketch'])
    sd = sk.sketchDimensions
    t = d['type']
    a = resolve(ctx, d['a'])
    b = resolve(ctx, d['b']) if 'b' in d else None
    tp = _text_point(a, sk)
    if t == 'distance':
        if b is None and hasattr(a, 'startSketchPoint'):
            a, b = a.startSketchPoint, a.endSketchPoint
        elif hasattr(a, 'startSketchPoint') or hasattr(b, 'startSketchPoint'):
            raise Unsupported('distance dimension between curves: addDistanceDimension takes sketch points only')
        dim = sd.addDistanceDimension(a, b, EN(d.get('orientation', 'AlignedDimensionOrientation')), tp)
    elif t == 'offset':
        dim = sd.addOffsetDimension(a, b, tp)
    elif t == 'angle':
        dim = sd.addAngularDimension(a, b, tp)
    elif t == 'diameter':
        dim = sd.addDiameterDimension(a, tp)
    elif t == 'radius':
        dim = sd.addRadialDimension(a, tp)
    elif t == 'major':
        dim = sd.addEllipseMajorRadiusDimension(a, tp)
    elif t == 'minor':
        dim = sd.addEllipseMinorRadiusDimension(a, tp)
    elif t == 'concentric':
        dim = sd.addConcentricCircleDimension(a, b, tp)
    elif t == 'tangent_distance':
        dim = sd.addTangentDistanceDimension(a, bool(d.get('close_two', True)), b, bool(d.get('close_one', True)), tp)
        if 'close_one' not in d:
            ctx.defaults_used.append('sketch tangent_distance: isCloseToEntityOne/Two are required; passed True, True')
    elif t == 'linear_diameter':
        dim = sd.addLinearDiameterDimension(a, b, tp)
    else:
        raise Unsupported('dimension ' + t)
    if 'driving' in d and not d['driving']:
        dim.isDriving = False
    if 'value' in d and d.get('driving', True):
        unit = ' deg' if t == 'angle' else ' mm'
        dim.parameter.expression = (d['value']['expr'] if isinstance(d['value'], dict) else ('%.10g' % d['value']) + unit)
    if d.get('name'):
        dim.parameter.name = d['name']


# ---------------- extents ----------------
def ext_def(ctx, e):
    t = e['type']
    if t == 'distance':
        return F.DistanceExtentDefinition.create(L(e['distance']))
    if t == 'through_all':
        d = F.ThroughAllExtentDefinition.create()
        if 'direction' in e:
            # setOneSideExtent ignores its direction argument for through-all; the definition carries it
            d.isPositiveDirection = e['direction'] != 'NegativeExtentDirection'
        return d
    if t == 'to_entity':
        return F.ToEntityExtentDefinition.create(resolve(ctx, e['entity']), bool(e.get('chained', False)), L(0))
    raise StepError('extent type ' + t)


def apply_extrude_extent(ctx, inp, e):
    t = e['type']
    if t in ('distance', 'through_all', 'to_entity'):
        d = ext_def(ctx, e)
        if t == 'to_entity' and e.get('direction_hint'):
            d.directionHint = vec(e['direction_hint'])
        args = [d, EN(e.get('direction', 'PositiveExtentDirection'))]
        if 'taper' in e:
            args.append(A(e['taper']))
        inp.setOneSideExtent(*args)
    elif t == 'symmetric':
        args = [L(e['distance']), bool(e.get('full_length', False))]
        if 'taper' in e:
            args.append(A(e['taper']))
        inp.setSymmetricExtent(*args)
    elif t == 'two_sides':
        d1, d2 = ext_def(ctx, e['one']), ext_def(ctx, e['two'])
        args = [d1, d2]
        if 'taper' in e['one'] or 'taper' in e['two']:
            args += [A(e['one'].get('taper', 0)), A(e['two'].get('taper', 0))]
        inp.setTwoSidesExtent(*args)
    else:
        raise StepError('extrude extent ' + t)


def post_to_entity_offset(f, e):
    def fix(ext, side):
        if side.get('type') == 'to_entity' and side.get('offset'):
            ext.offset.expression = ('%.10g mm' % side['offset']) if not isinstance(side['offset'], dict) else side['offset']['expr']
    if e['type'] == 'to_entity':
        fix(f.extentOne, e)
    elif e['type'] == 'two_sides':
        fix(f.extentOne, e['one'])
        fix(f.extentTwo, e['two'])


# ---------------- features ----------------
@recipe('extrude')
def r_extrude(ctx, p, refs, st):
    ef = feats(ctx).extrudeFeatures
    profs = RL(ctx, refs, 'profile')
    inp = ef.createInput(prof_input(profs), OP(p['operation']))
    if 'solid' in p:
        inp.isSolid = bool(p['solid'])
    if 'participants' in refs:
        inp.participantBodies = RL(ctx, refs, 'participants')
    if 'start' in p:
        s = p['start']
        if s['type'] == 'offset':
            inp.startExtent = F.OffsetStartDefinition.create(L(s['offset']))
        else:
            inp.startExtent = F.FromEntityStartDefinition.create(resolve(ctx, s['entity']), L(s.get('offset', 0)))
    apply_extrude_extent(ctx, inp, p['extent'])
    if 'thin' in p:
        t = p['thin']
        args = [EN(t['location_one']), L(t['thickness_one'])]
        if 'location_two' in t:
            args += [EN(t['location_two']), L(t['thickness_two'])]
        inp.setThinExtrude(*args)
    f = ef.add(inp)
    post_to_entity_offset(f, p['extent'])
    return f


@recipe('revolve')
def r_revolve(ctx, p, refs, st):
    rf = feats(ctx).revolveFeatures
    inp = rf.createInput(prof_input(RL(ctx, refs, 'profile')), R(ctx, refs, 'axis'), OP(p['operation']))
    if 'solid' in p:
        inp.isSolid = bool(p['solid'])
    if 'project_axis' in p:
        inp.isProjectAxis = bool(p['project_axis'])
    if 'participants' in refs:
        inp.participantBodies = RL(ctx, refs, 'participants')
    e = p['extent']
    t = e['type']
    if t == 'angle':
        inp.setAngleExtent(bool(e.get('symmetric', False)), A(e['angle']))
    elif t == 'two_angles':
        inp.setTwoSideAngleExtent(A(e['one']), A(e['two']))
    elif t == 'to_entity':
        if e.get('direction_hint'):
            inp.setOneSideToExtent(resolve(ctx, e['entity']), vec(e['direction_hint']))
        else:
            inp.setOneSideToExtent(resolve(ctx, e['entity']))
    elif t == 'two_to_entities':
        inp.setTwoSideToExtent(resolve(ctx, e['one']), resolve(ctx, e['two']))
    else:
        raise StepError('revolve extent ' + t)
    return rf.add(inp)


@recipe('sweep')
def r_sweep(ctx, p, refs, st):
    sf = feats(ctx).sweepFeatures
    path = path_of(ctx, RL(ctx, refs, 'path'))
    if 'solid_body' in refs:
        inp = sf.createInputForSolid(R(ctx, refs, 'solid_body'), path, OP(p['operation']))
    else:
        inp = sf.createInput(prof_input(RL(ctx, refs, 'profile')), path, OP(p['operation']))
    if 'guide_rail' in refs:
        inp.guideRail = path_of(ctx, RL(ctx, refs, 'guide_rail'))
    if 'guide_surfaces' in refs:
        inp.guideSurfaces = RL(ctx, refs, 'guide_surfaces')
    if 'participants' in refs:
        inp.participantBodies = RL(ctx, refs, 'participants')
    for k, a, f in (('solid', 'isSolid', bool), ('flipped', 'isDirectionFlipped', bool)):
        if k in p:
            setattr(inp, a, f(p[k]))
    if 'distance_one' in p:
        inp.distanceOne = U(p['distance_one'])
    if 'distance_two' in p:
        inp.distanceTwo = U(p['distance_two'])
    if 'orientation' in p:
        inp.orientation = EN(p['orientation'])
    if 'taper' in p:
        inp.taperAngle = A(p['taper'])
    if 'twist' in p:
        inp.twistAngle = A(p['twist'])
    if 'extent' in p:
        inp.extent = EN(p['extent'])
    if 'scaling' in p:
        inp.profileScaling = EN(p['scaling'])
    if 'solid_orientation' in p:
        inp.solidOrientation = EN(p['solid_orientation'])
    if 'aligned_axis' in refs:
        inp.solidAlignedAxis = R(ctx, refs, 'aligned_axis')
    if 'twist_axis' in refs:
        inp.solidTwistAxis = R(ctx, refs, 'twist_axis')
    return sf.add(inp)


@recipe('loft')
def r_loft(ctx, p, refs, st):
    lf = feats(ctx).loftFeatures
    inp = lf.createInput(OP(p['operation']))
    for s in p['sections']:
        ent = resolve(ctx, s['entity'])
        if isinstance(ent, F.BRepEdge) and (s.get('end') or {}).get('type') in ('tangent', 'smooth'):
            # a bare BRepEdge section refuses tangent/smooth ("can only be applied to BRepEdge"); a Path of it is accepted
            ent = feats(ctx).createPath(ent, True)
            ctx.note('loft: edge section passed as createPath(edge, True) so the tangent/smooth condition is accepted')
        sec = inp.loftSections.add(ent)
        e = s.get('end')
        if e:
            t = e['type']
            if t == 'free':
                sec.setFreeEndCondition()
            elif t == 'direction':
                sec.setDirectionEndCondition(A(e.get('angle', 0)), U(e.get('weight', 1)))
            elif t == 'tangent':
                sec.setTangentEndCondition(U(e.get('weight', 1)))
            elif t == 'smooth':
                sec.setSmoothEndCondition(U(e.get('weight', 1)))
            elif t == 'point_sharp':
                sec.setPointSharpEndCondition()
            elif t == 'point_tangent':
                sec.setPointTangentEndCondition(U(e.get('weight', 1)))
    for rl in p.get('rails', []):
        ents = resolve(ctx, rl)
        inp.centerLineOrRails.addRail(path_of(ctx, ents) if isinstance(ents, list) else ents)
    if p.get('centerline'):
        inp.centerLineOrRails.addCenterLine(path_of(ctx, resolve(ctx, p['centerline'])))
    for k, a in (('solid', 'isSolid'), ('closed', 'isClosed'), ('merge_tangent', 'isTangentEdgesMerged')):
        if k in p:
            setattr(inp, a, bool(p[k]))
    if 'start_alignment' in p:
        inp.startLoftEdgeAlignment = EN(p['start_alignment'])
    if 'end_alignment' in p:
        inp.endLoftEdgeAlignment = EN(p['end_alignment'])
    if 'participants' in refs:
        inp.participantBodies = RL(ctx, refs, 'participants')
    return lf.add(inp)


@recipe('pipe')
def r_pipe(ctx, p, refs, st):
    pf = feats(ctx).pipeFeatures
    inp = pf.createInput(path_of(ctx, RL(ctx, refs, 'path')), OP(p['operation']))
    inp.sectionType = EN(p['section'])
    inp.sectionSize = L(p['size'])
    if 'hollow' in p:
        inp.isHollow = bool(p['hollow'])
    if 'thickness' in p:
        inp.sectionThickness = L(p['thickness'])
    if 'distance_one' in p:
        inp.distanceOne = U(p['distance_one'])
    if 'distance_two' in p:
        inp.distanceTwo = U(p['distance_two'])
    if 'participants' in refs:
        inp.participantBodies = RL(ctx, refs, 'participants')
    return pf.add(inp)


def _ribweb(ctx, coll_, p, refs):
    inp = coll_.createInput(RL(ctx, refs, 'curves'), L(p['thickness']), R(ctx, refs, 'target'))
    if p['extentType'] == 'next':
        inp.setToNextExtent()
    elif p['extentType'] == 'distance':
        inp.setDistanceExtent(L(p['depth']))
    else:
        raise StepError('extentType ' + p['extentType'])
    if 'draftAngle' in p:
        inp.draftAngle = A(p['draftAngle'])
    if 'filletRadius' in p:
        inp.filletRadius = L(p['filletRadius'])
    for k in ('isExtended', 'isFlipped', 'isSymmetric', 'isThicknessFromTop', 'isDraftDirectionFlipped'):
        if k in p:
            if not hasattr(inp, k):
                raise StepError('key %s has no property in this build' % k)
            setattr(inp, k, bool(p[k]))
    return coll_.add(inp)


@recipe('rib')
def r_rib(ctx, p, refs, st):
    return _ribweb(ctx, feats(ctx).ribFeatures, p, refs)


@recipe('web')
def r_web(ctx, p, refs, st):
    return _ribweb(ctx, feats(ctx).webFeatures, p, refs)


@recipe('emboss')
def r_emboss(ctx, p, refs, st):
    ef = feats(ctx).embossFeatures
    inp = ef.createInput(RL(ctx, refs, 'profile'), RL(ctx, refs, 'faces'), L(p['depth']))
    if 'tangent_chain' in p:
        inp.isTangentChain = bool(p['tangent_chain'])
    if 'horizontal' in p:
        inp.horizontalDistance = L(p['horizontal'])
    if 'vertical' in p:
        inp.verticalDistance = L(p['vertical'])
    if 'rotation' in p:
        inp.rotationAngle = A(p['rotation'])
    return ef.add(inp)


@recipe('boss')
def r_boss(ctx, p, refs, st):
    bf = feats(ctx).bossFeatures
    inp = bf.createInput()
    inp.setPositionBySketchPoints(coll(RL(ctx, refs, 'points')))
    for side in ('side1', 'side2'):
        if side in p:
            si = getattr(inp, side)
            if si is None:
                si = inp.createSideInput()
                setattr(inp, side, si)
            for k, v in p[side].items():
                _set_any(si, k, v)
    if 'offset' in p:
        inp.offset = L(p['offset'])
    if 'default_direction' in p:
        inp.isDefaultDirection = bool(p['default_direction'])
    if 'participants' in refs:
        inp.participantBodies = RL(ctx, refs, 'participants')
    return bf.add(inp)


def _set_any(obj, k, v):
    if isinstance(v, str) and not hasattr(obj, k):
        raise StepError('no property %s' % k)
    if isinstance(v, str):
        try:
            setattr(obj, k, EN(v))
            return
        except Exception:
            pass
    if isinstance(v, bool):
        setattr(obj, k, v)
        return
    low = k.lower()
    if isinstance(v, (int, float)):
        if 'angle' in low or 'rotation' in low:
            vi = A(v)
        elif 'count' in low:
            vi = U(v)
        else:
            vi = L(v)
        try:
            setattr(obj, k, vi)
            return
        except Exception:
            setattr(obj, k, v)
            return
    setattr(obj, k, v)


@recipe('hole')
def r_hole(ctx, p, refs, st):
    hf = feats(ctx).holeFeatures
    k = p['kind']
    if k == 'simple':
        inp = hf.createSimpleInput(L(p['diameter']))
    elif k == 'counterbore':
        inp = hf.createCounterboreInput(L(p['diameter']), L(p['cbore_diameter']), L(p['cbore_depth']))
    elif k == 'countersink':
        inp = hf.createCountersinkInput(L(p['diameter']), L(p['csink_diameter']), A(p['csink_angle']))
    else:
        raise StepError('hole kind ' + k)
    pos = p['position']
    t = pos['type']
    if t == 'sketch_points':
        pts = [resolve(ctx, r) for r in pos['points']]
        if len(pts) == 1:
            inp.setPositionBySketchPoint(pts[0])
        else:
            inp.setPositionBySketchPoints(coll(pts))
    elif t == 'point':
        inp.setPositionByPoint(resolve(ctx, pos['plane']), pt(pos['at']))
    elif t == 'center':
        inp.setPositionAtCenter(resolve(ctx, pos['plane']), resolve(ctx, pos['edge']))
    elif t == 'plane_offsets':
        inp.setPositionByPlaneAndOffsets(resolve(ctx, pos['plane']), pt(pos['at']), resolve(ctx, pos['edge1']), L(pos['offset1']),
                                         resolve(ctx, pos['edge2']), L(pos['offset2']))
    elif t == 'on_edge':
        inp.setPositionOnEdge(resolve(ctx, pos['plane']), resolve(ctx, pos['edge']), EN(pos['where']))
    else:
        raise StepError('hole position ' + t)
    e = p['extent']
    if e['type'] == 'distance':
        inp.setDistanceExtent(L(e['distance']))
    elif e['type'] == 'through_all':
        inp.setAllExtent(EN(e.get('direction', 'PositiveExtentDirection')))
    elif e['type'] == 'to_entity':
        inp.setOneSideToExtent(resolve(ctx, e['entity']), bool(e.get('match_shape', False)))
    if 'tip_angle' in p:
        inp.tipAngle = A(p['tip_angle'])
    if 'default_direction' in p:
        inp.isDefaultDirection = bool(p['default_direction'])
    if 'participants' in refs:
        inp.participantBodies = RL(ctx, refs, 'participants')
    tap = p.get('tap')
    if tap:
        tf = feats(ctx).threadFeatures
        if tap['type'] == 'tapped' or tap['type'] == 'taper':
            info = F.ThreadInfo.create(tap['type'] == 'taper', True, tap['thread_type'], tap['designation'], tap['class'],
                                       bool(tap.get('right_handed', True)))
            inp.setToTappedHole(info)
            if 'modeled' in tap:
                inp.isModeled = bool(tap['modeled'])
            if 'length' in tap:
                inp.setLengthAndOffset(L(tap['length']), L(tap.get('offset', 0)))
            elif 'full_length' in tap:
                inp.isFullLength = bool(tap['full_length'])
        elif tap['type'] == 'clearance':
            info = F.ClearanceHoleInfo.create(tap['standard'], tap['fastener'], tap['size'], EN(tap['fit']))
            if not inp.setToClearanceHole(info):
                raise StepError('setToClearanceHole returned false')
    return hf.add(inp)


@recipe('thread')
def r_thread(ctx, p, refs, st):
    tf = feats(ctx).threadFeatures
    info = F.ThreadInfo.create(False, bool(p['internal']), p['thread_type'], p['designation'], p['class'], bool(p.get('right_handed', True)))
    inp = tf.createInput(coll(RL(ctx, refs, 'faces')), info)
    if 'modeled' in p:
        inp.isModeled = bool(p['modeled'])
    if 'full_length' in p:
        inp.isFullLength = bool(p['full_length'])
    if 'length' in p:
        inp.threadLength = L(p['length'])
    if 'offset' in p:
        inp.threadOffset = L(p['offset'])
    if 'location' in p:
        inp.threadLocation = EN(p['location'])
    return tf.add(inp)


@recipe('fillet')
def r_fillet(ctx, p, refs, st):
    ff = feats(ctx).filletFeatures
    inp = ff.createInput()
    es = inp.edgeSetInputs
    for s in p['sets']:
        ents = coll(resolve(ctx, s['entities']))
        tc = bool(s.get('tangent_chain', True))
        t = s['type']
        if t == 'constant':
            e = es.addConstantRadiusEdgeSet(ents, L(s['radius']), tc)
        elif t == 'chord':
            e = es.addChordLengthEdgeSet(ents, L(s['chord']), tc)
        elif t == 'asymmetric':
            e = es.addAsymmetricRadiusEdgeSet(ents, L(s['offset_one']), L(s['offset_two']), tc)
            if 'flipped' in s:
                e.isFlipped = bool(s['flipped'])
        elif t == 'variable':
            e = es.addVariableRadiusEdgeSet(ents, L(s['start']), L(s['end']), tc)
            if s.get('mid'):
                e.setMidRadii([L(m[1]) for m in s['mid']], [U(m[0]) for m in s['mid']])
        else:
            raise StepError('fillet set ' + t)
        if 'continuity' in s:
            e.continuity = EN(s['continuity'])
        if 'weight' in s:
            e.tangencyWeight = U(s['weight'])
    if 'rolling_ball' in p:
        inp.isRollingBallCorner = bool(p['rolling_ball'])
    return ff.add(inp)


@recipe('fillet_rule')
def r_fillet_rule(ctx, p, refs, st):
    ff = feats(ctx).filletFeatures
    inp = ff.createRuleFilletInput()
    f1 = RL(ctx, refs, 'faces_one')
    if 'faces_two' in refs:
        inp.setByBetweenFacesOrFeatures(f1, RL(ctx, refs, 'faces_two'))
    else:
        inp.setByAllEdges(f1)
    try:
        inp.ruleType = EN(p['rule'])
    except Exception:
        pass
    inp.radius = L(p['radius'])
    if 'topology' in p:
        inp.topologyType = EN(p['topology'])
    if 'tangent_chain' in p:
        ctx.note('fillet_rule: tangent_chain has no property on RuleFilletFeatureInput; not set')
    return ff.addRuleFillet(inp)


@recipe('fillet_full_round')
def r_fillet_full_round(ctx, p, refs, st):
    ff = feats(ctx).filletFeatures
    inp = ff.createFullRoundFilletInput()
    s1, c, s2 = R(ctx, refs, 'side_one'), R(ctx, refs, 'center'), R(ctx, refs, 'side_two')
    inp.faceSets.add(c, [s1], [s2])
    if 'tangent_chain' in p:
        ctx.note('fillet_full_round: tangent_chain has no argument in FullRoundFilletFaceSets.add; not set')
    return ff.addFullRoundFillet(inp)


@recipe('chamfer')
def r_chamfer(ctx, p, refs, st):
    cf = feats(ctx).chamferFeatures
    inp = cf.createInput2()
    sets = inp.chamferEdgeSets
    for s in p['sets']:
        ents = coll(resolve(ctx, s['entities']))
        tc = bool(s.get('tangent_chain', True))
        t = s['type']
        if t == 'equal':
            sets.addEqualDistanceChamferEdgeSet(ents, L(s['distance']), tc)
        elif t == 'two':
            sets.addTwoDistancesChamferEdgeSet(ents, L(s['distance_one']), L(s['distance_two']), bool(s.get('flipped', False)), tc)
        elif t == 'angle':
            sets.addDistanceAndAngleChamferEdgeSet(ents, L(s['distance']), A(s['angle']), bool(s.get('flipped', False)), tc)
        else:
            raise StepError('chamfer set ' + t)
    if 'corner' in p:
        inp.cornerType = EN(p['corner'])
    return cf.add(inp)


@recipe('shell')
def r_shell(ctx, p, refs, st):
    sf = feats(ctx).shellFeatures
    ents = RL(ctx, refs, 'faces', False) or RL(ctx, refs, 'bodies')
    inp = sf.createInput(coll(ents), bool(p.get('tangent_chain', True)))
    if 'inside' in p:
        inp.insideThickness = L(p['inside'])
    if 'outside' in p:
        inp.outsideThickness = L(p['outside'])
    if 'shell_type' in p:
        inp.shellType = EN(p['shell_type'])
    return sf.add(inp)


@recipe('draft')
def r_draft(ctx, p, refs, st):
    df = feats(ctx).draftFeatures
    inp = df.createInput(RL(ctx, refs, 'faces'), R(ctx, refs, 'plane'), bool(p.get('tangent_chain', True)))
    if 'angle_two' in p:
        inp.setTwoAngles(A(p['angle']), A(p['angle_two']))
    elif 'angle' in p:
        inp.setSingleAngle(bool(p.get('symmetric', False)), A(p['angle']))
    if 'flipped' in p:
        inp.isDirectionFlipped = bool(p['flipped'])
    if p.get('parting') == 'fixed':
        inp.setFixedPartingLineDraftFeatureType(RL(ctx, refs, 'curves'), bool(p.get('chained', False)))
    elif p.get('parting') == 'moving':
        md = p.get('moving_direction')
        if md is None:
            mdv = getattr(F.MovingPartingLineDirections, [a for a in dir(F.MovingPartingLineDirections) if not a.startswith('_') and isinstance(getattr(F.MovingPartingLineDirections, a), int)][0])
            ctx.defaults_used.append('draft: setMovingPartingLineDraftFeatureType needs a direction; used first MovingPartingLineDirections member')
        else:
            mdv = EN(md) if md[0].isupper() else EM('MovingPartingLineDirections', md)
        fixed = RL(ctx, refs, 'fixed_edges', False) or []
        inp.setMovingPartingLineDraftFeatureType(RL(ctx, refs, 'curves'), bool(p.get('chained', False)), mdv, A(p.get('angle', 0)), fixed)
    if 'parting_type' in p:
        inp.partingLineType = EN(p['parting_type'])
    return df.add(inp)


@recipe('move')
def r_move(ctx, p, refs, st):
    mf = feats(ctx).moveFeatures
    inp = mf.createInput2(coll(RL(ctx, refs, 'entities')))
    h = p['how']
    ds = bool(p.get('design_space', True))
    if h == 'free':
        m = C.Matrix3D.create()
        a = list(p['matrix'])
        for i in (3, 7, 11):
            a[i] = a[i] / 10.0
        m.setWithArray(a)
        inp.defineAsFreeMove(m)
    elif h == 'xyz':
        inp.defineAsTranslateXYZ(L(p.get('x', 0)), L(p.get('y', 0)), L(p.get('z', 0)), ds)
    elif h == 'along':
        inp.defineAsTranslateAlongEntity(R(ctx, refs, 'line'), L(p['distance']))
    elif h == 'rotate':
        inp.defineAsRotate(R(ctx, refs, 'line'), A(p['angle']))
    elif h == 'point_to_point':
        inp.defineAsPointToPoint(R(ctx, refs, 'from'), R(ctx, refs, 'to'))
    elif h == 'point_to_position':
        inp.defineAsPointToPosition(R(ctx, refs, 'from'), L(p.get('x', 0)), L(p.get('y', 0)), L(p.get('z', 0)), ds)
    else:
        raise StepError('move how ' + h)
    return mf.add(inp)


@recipe('scale')
def r_scale(ctx, p, refs, st):
    sf = feats(ctx).scaleFeatures
    inp = sf.createInput(coll(RL(ctx, refs, 'entities')), R(ctx, refs, 'point'), U(p.get('factor', 1)))
    if 'x' in p or 'y' in p or 'z' in p:
        inp.setToNonUniform(U(p.get('x', 1)), U(p.get('y', 1)), U(p.get('z', 1)))
    return sf.add(inp)


@recipe('offset_faces')
def r_offset_faces(ctx, p, refs, st):
    of = feats(ctx).offsetFacesFeatures
    return of.add(of.createInput(RL(ctx, refs, 'faces'), L(p['distance'])))


@recipe('replace_face')
def r_replace_face(ctx, p, refs, st):
    rf = feats(ctx).replaceFaceFeatures
    t = RL(ctx, refs, 'targets')
    return rf.add(rf.createInput(coll(RL(ctx, refs, 'faces')), bool(p.get('tangent_chain', True)), t[0] if len(t) == 1 else coll(t)))


@recipe('delete_face')
def r_delete_face(ctx, p, refs, st):
    return feats(ctx).deleteFaceFeatures.add(coll(RL(ctx, refs, 'faces')))


@recipe('merge_faces')
def r_merge_faces(ctx, p, refs, st):
    mf = feats(ctx).mergeFacesFeatures
    return mf.add(mf.createInput(RL(ctx, refs, 'faces'), bool(p.get('chain', True))))


@recipe('split_face')
def r_split_face(ctx, p, refs, st):
    sf = feats(ctx).splitFaceFeatures
    tools = RL(ctx, refs, 'tools')
    ext = bool(p.get('extended', False))
    inp = sf.createInput(coll(RL(ctx, refs, 'faces')), tools[0] if len(tools) == 1 else coll(tools), ext)
    m = p['method']
    if m == 'along_vector':
        inp.setAlongVectorSplitType(R(ctx, refs, 'direction'))
    elif m == 'closest_point':
        inp.setClosestPointSplitType()
    elif m == 'intersection':
        inp.setSurfaceIntersectionSplitType(ext)
    return sf.add(inp)


@recipe('split_body')
def r_split_body(ctx, p, refs, st):
    sf = feats(ctx).splitBodyFeatures
    tool = R(ctx, refs, 'tool')
    tool = tool[0] if isinstance(tool, list) and len(tool) == 1 else (coll(tool) if isinstance(tool, list) else tool)
    return sf.add(sf.createInput(coll(RL(ctx, refs, 'bodies')), tool, bool(p.get('extended', True))))


@recipe('silhouette_split')
def r_silhouette(ctx, p, refs, st):
    sf = feats(ctx).silhouetteSplitFeatures
    return sf.add(sf.createInput(R(ctx, refs, 'direction'), R(ctx, refs, 'body'), EN(p['operation'])))


@recipe('combine')
def r_combine(ctx, p, refs, st):
    cf = feats(ctx).combineFeatures
    inp = cf.createInput(R(ctx, refs, 'target'), coll(RL(ctx, refs, 'tools')))
    inp.operation = OP(p['operation'])
    if 'keep_tools' in p:
        inp.isKeepToolBodies = bool(p['keep_tools'])
    if 'new_component' in p:
        inp.isNewComponent = bool(p['new_component'])
    return cf.add(inp)


@recipe('mirror')
def r_mirror(ctx, p, refs, st):
    mf = feats(ctx).mirrorFeatures
    inp = mf.createInput(coll(RL(ctx, refs, 'entities')), R(ctx, refs, 'plane'))
    if 'compute' in p:
        inp.patternComputeOption = EN(p['compute'])
    if 'combine' in p:
        inp.isCombine = bool(p['combine'])
    return mf.add(inp)


def _suppress(f, p):
    if p.get('suppress'):
        tl = f.parentComponent.parentDesign.timeline
        f.timelineObject.rollTo(True)
        try:
            f.suppressedElementsIds = [int(x) for x in p['suppress']]
        finally:
            tl.moveToEnd()


@recipe('pattern_rect')
def r_pattern_rect(ctx, p, refs, st):
    pf = feats(ctx).rectangularPatternFeatures
    inp = pf.createInput(coll(RL(ctx, refs, 'entities')), R(ctx, refs, 'dir1'), U(p['q1']), L(p['d1']), EN(p['distance_type']))
    if 'q2' in p or 'dir2' in refs:
        inp.setDirectionTwo(R(ctx, refs, 'dir2'), U(p.get('q2', 1)), L(p.get('d2', 0)))
    if 'sym1' in p:
        inp.isSymmetricInDirectionOne = bool(p['sym1'])
    if 'sym2' in p:
        inp.isSymmetricInDirectionTwo = bool(p['sym2'])
    if 'compute' in p:
        inp.patternComputeOption = EN(p['compute'])
    f = pf.add(inp)
    _suppress(f, p)
    return f


@recipe('pattern_circ')
def r_pattern_circ(ctx, p, refs, st):
    pf = feats(ctx).circularPatternFeatures
    inp = pf.createInput(coll(RL(ctx, refs, 'entities')), R(ctx, refs, 'axis'))
    inp.quantity = U(p['quantity'])
    inp.totalAngle = A(p['angle'])
    if 'symmetric' in p:
        inp.isSymmetric = bool(p['symmetric'])
    if 'compute' in p:
        inp.patternComputeOption = EN(p['compute'])
    f = pf.add(inp)
    _suppress(f, p)
    return f


@recipe('pattern_path')
def r_pattern_path(ctx, p, refs, st):
    pf = feats(ctx).pathPatternFeatures
    inp = pf.createInput(coll(RL(ctx, refs, 'entities')), path_of(ctx, RL(ctx, refs, 'path')), U(p['quantity']), L(p['distance']),
                         EN(p['distance_type']))
    if 'start' in p:
        inp.startPoint = float(p['start'])
    if 'flip' in p:
        inp.isFlipDirection = bool(p['flip'])
    if 'symmetric' in p:
        inp.isSymmetric = bool(p['symmetric'])
    if 'along_path' in p:
        inp.isOrientationAlongPath = bool(p['along_path'])
    if 'compute' in p:
        inp.patternComputeOption = EN(p['compute'])
    f = pf.add(inp)
    _suppress(f, p)
    return f


@recipe('boundary_fill')
def r_boundary_fill(ctx, p, refs, st):
    bf = feats(ctx).boundaryFillFeatures
    inp = bf.createInput(coll(RL(ctx, refs, 'tools')), OP(p['operation']))
    cells = seq(inp.bRepCells)
    picked = 0
    for c in p['cells']:
        P = pt(c)
        for cell in cells:
            if cell.cellBody.pointContainment(P) == F.PointContainment.PointInsidePointContainment:
                cell.isSelected = True
                picked += 1
    if not picked:
        inp.cancel()
        raise StepError('boundary_fill: no cell contains %r (cells: %d)' % (p['cells'], len(cells)))
    if 'remove_tools' in p:
        inp.isRemoveTools = bool(p['remove_tools'])
    return bf.add(inp)


@recipe('remove')
def r_remove(ctx, p, refs, st):
    return feats(ctx).removeFeatures.add(R(ctx, refs, 'entity'))


def _paste(ctx, p, refs, which):
    tgt = R(ctx, refs, 'into', False)
    comp = tgt.component if tgt is not None else ctx.root
    return getattr(comp.features, which).add(coll(RL(ctx, refs, 'bodies')))


@recipe('copy_paste')
def r_copy_paste(ctx, p, refs, st):
    return _paste(ctx, p, refs, 'copyPasteBodies')


@recipe('cut_paste')
def r_cut_paste(ctx, p, refs, st):
    return _paste(ctx, p, refs, 'cutPasteBodies')


@recipe('thicken')
def r_thicken(ctx, p, refs, st):
    tf = feats(ctx).thickenFeatures
    inp = tf.createInput(coll(RL(ctx, refs, 'faces')), L(p['thickness']), bool(p.get('symmetric', False)), OP(p['operation']),
                         bool(p.get('chain', True)))
    if 'thicken_type' in p:
        inp.thickenType = EN(p['thicken_type'])
    return tf.add(inp)


@recipe('offset_surface')
def r_offset_surface(ctx, p, refs, st):
    of = feats(ctx).offsetFeatures
    inp = of.createInput(coll(RL(ctx, refs, 'faces')), L(p['distance']), OP(p['operation']), bool(p.get('chain', True)))
    return of.add(inp)


@recipe('patch')
def r_patch(ctx, p, refs, st):
    pf = feats(ctx).patchFeatures
    b = R(ctx, refs, 'boundary')
    if isinstance(b, list):
        b = path_of(ctx, b)
    inp = pf.createInput(b, OP(p['operation']))
    if 'continuity' in p:
        inp.continuity = EN(p['continuity'])
    if 'group_edges' in p:
        inp.isGroupEdges = bool(p['group_edges'])
    if 'interior' in refs:
        inp.interiorRailsAndPoints = coll(RL(ctx, refs, 'interior'))
    return pf.add(inp)


@recipe('trim')
def r_trim(ctx, p, refs, st):
    tf = feats(ctx).trimFeatures
    inp = tf.createInput(R(ctx, refs, 'tool'))
    cells = seq(inp.bRepCells)
    if not cells:
        raise StepError('trim: no cells')
    for c in p['cells']:
        P = pt(c)
        best = min(cells, key=lambda cl: app().measureManager.measureMinimumDistance(P, cl.cellBody).value)
        best.isSelected = True
    return tf.add(inp)


@recipe('untrim')
def r_untrim(ctx, p, refs, st):
    uf = feats(ctx).untrimFeatures
    inp = uf.createInputFromFaces(RL(ctx, refs, 'faces'), EN(p['loops']), L(p.get('extension', 0)))
    return uf.add(inp)


@recipe('extend')
def r_extend(ctx, p, refs, st):
    ef = feats(ctx).extendFeatures
    inp = ef.createInput(coll(RL(ctx, refs, 'edges')), L(p['distance']), EN(p['extend_type']), bool(p.get('chain', True)))
    return ef.add(inp)


@recipe('stitch')
def r_stitch(ctx, p, refs, st):
    sf = feats(ctx).stitchFeatures
    return sf.add(sf.createInput(coll(RL(ctx, refs, 'bodies')), L(p['tolerance']), OP(p['operation'])))


@recipe('unstitch')
def r_unstitch(ctx, p, refs, st):
    return feats(ctx).unstitchFeatures.add(coll(RL(ctx, refs, 'faces')), bool(p.get('chain', True)))


@recipe('ruled')
def r_ruled(ctx, p, refs, st):
    rf = feats(ctx).ruledSurfaceFeatures
    args = [path_of(ctx, RL(ctx, refs, 'edges')), L(p['distance']), A(p['angle']), EN(p['ruled_type'])]
    if 'direction' in refs:
        args.append(R(ctx, refs, 'direction'))
    inp = rf.createInput(*args)
    inp.operation = OP(p['operation'])
    if 'alternate_face' in p:
        inp.alternateFace = bool(p['alternate_face'])
    if 'corner' in p:
        inp.cornerType = EN(p['corner'])
    return rf.add(inp)


@recipe('reverse_normal')
def r_reverse_normal(ctx, p, refs, st):
    return feats(ctx).reverseNormalFeatures.add(coll(RL(ctx, refs, 'bodies')))


@recipe('delete_surface_face')
def r_delete_surface_face(ctx, p, refs, st):
    return feats(ctx).surfaceDeleteFaceFeatures.add(coll(RL(ctx, refs, 'faces')))


# ---------------- construction ----------------
@recipe('construction_plane')
def r_cplane(ctx, p, refs, st):
    cp = ctx.root.constructionPlanes
    i = cp.createInput()
    m = p['method']
    r = lambda k: R(ctx, refs, k)
    if m == 'offset':
        i.setByOffset(r('plane'), L(p.get('offset', 0)))
    elif m == 'angle':
        i.setByAngle(r('line'), A(p['angle']), r('plane'))
    elif m == 'tangent':
        i.setByTangent(r('face'), A(p.get('angle', 0)), r('plane'))
    elif m == 'two_planes':
        i.setByTwoPlanes(r('plane'), r('plane2'))
    elif m == 'two_edges':
        i.setByTwoEdges(r('line'), r('line2'))
    elif m == 'three_points':
        i.setByThreePoints(r('a'), r('b'), r('c'))
    elif m == 'tangent_at_point':
        i.setByTangentAtPoint(r('face'), r('a'))
    elif m == 'on_path':
        i.setByDistanceOnPath(r('path'), U(p['distance']))
    elif m == 'offset_through_point':
        i.setByOffsetThroughPoint(r('plane'), r('a'))
    else:
        raise StepError('plane method ' + m)
    return cp.add(i)


@recipe('construction_axis')
def r_caxis(ctx, p, refs, st):
    ca = ctx.root.constructionAxes
    i = ca.createInput()
    m = p['method']
    r = lambda k: R(ctx, refs, k)
    if m == 'circular_face':
        i.setByCircularFace(r('face'))
    elif m == 'perpendicular_at_point':
        i.setByPerpendicularAtPoint(r('face'), r('a'))
    elif m == 'two_planes':
        i.setByTwoPlanes(r('plane'), r('plane2'))
    elif m == 'two_points':
        i.setByTwoPoints(r('a'), r('b'))
    elif m == 'edge':
        i.setByEdge(r('edge'))
    elif m == 'normal_at_point':
        i.setByNormalToFaceAtPoint(r('face'), r('a'))
    else:
        raise StepError('axis method ' + m)
    return ca.add(i)


@recipe('construction_point')
def r_cpoint(ctx, p, refs, st):
    cp = ctx.root.constructionPoints
    i = cp.createInput()
    m = p['method']
    r = lambda k: R(ctx, refs, k)
    if m == 'two_edges':
        i.setByTwoEdges(r('edge'), r('edge2'))
    elif m == 'three_planes':
        i.setByThreePlanes(r('plane'), r('plane2'), r('plane3'))
    elif m == 'edge_plane':
        i.setByEdgePlane(r('edge'), r('plane'))
    elif m == 'center':
        i.setByCenter(r('entity'))
    elif m == 'point':
        i.setByPoint(r('entity'))
    else:
        raise StepError('point method ' + m)
    return cp.add(i)


@recipe('ucs')
def r_ucs(ctx, p, refs, st):
    uc = ctx.root.userCoordinateSystems
    at = R(ctx, refs, 'at')
    UG = F.UserCoordinateSystemGeometry
    KP = F.UserCoordinateSystemKeyPointTypes
    if isinstance(at, F.BRepFace):
        geo = UG.createByPlanarFace(at, None, KP.CenterUserCoordinateSystemKeyPointType) if at.geometry.surfaceType == C.SurfaceTypes.PlaneSurfaceType else UG.createByNonPlanarFace(at, KP.MiddleUserCoordinateSystemKeyPointType)
    elif isinstance(at, (F.BRepEdge, F.SketchCurve)):
        geo = UG.createByCurve(at, KP.MiddleUserCoordinateSystemKeyPointType)
    else:
        geo = UG.createByPoint(at)
    i = uc.createInput(geo)
    if 'offset' in p:
        i.offsetX, i.offsetY, i.offsetZ = L(p['offset'][0]), L(p['offset'][1]), L(p['offset'][2])
    if 'angles' in p:
        i.angleX, i.angleY, i.angleZ = A(p['angles'][0]), A(p['angles'][1]), A(p['angles'][2])
    return uc.add(i)


def _box_body(mn, mx):
    tbm = F.TemporaryBRepManager.get()
    c = P3((mn[0] + mx[0]) / 20.0, (mn[1] + mx[1]) / 20.0, (mn[2] + mx[2]) / 20.0)
    obb = C.OrientedBoundingBox3D.create(c, V3(1, 0, 0), V3(0, 1, 0), (mx[0] - mn[0]) / 10.0, (mx[1] - mn[1]) / 10.0, (mx[2] - mn[2]) / 10.0)
    return tbm.createBox(obb)


@recipe('base_feature')
def r_base_feature(ctx, p, refs, st):
    bf = feats(ctx).baseFeatures.add()
    bf.startEdit()
    try:
        for b in p['boxes']:
            body = ctx.root.bRepBodies.add(_box_body(b['min'], b['max']), bf)
            if b.get('name'):
                body.name = b['name']
    finally:
        bf.finishEdit()
    return bf


@recipe('update_base')
def r_update_base(ctx, p, refs, st):
    bf = R(ctx, refs, 'feature')
    name = refs['body']['body'] if isinstance(refs['body'].get('body'), str) else None
    bf.startEdit()
    try:
        src = [b for b in list(bf.sourceBodies) if b.name == name] if name else list(bf.sourceBodies)
        if not src:
            raise StepError('update_base: no source body %r' % name)
        bf.updateBody(src[0], _box_body(p['min'], p['max']))
    finally:
        bf.finishEdit()
    return bf


# ---------------- sheet metal ----------------
def _sm_rule(ctx):
    rules = ctx.design.librarySheetMetalRules
    r = rules.itemByName('Steel (mm)') if hasattr(rules, 'itemByName') else None
    return r or rules.item(0)


@recipe('to_sheet_metal')
def r_to_sheet_metal(ctx, p, refs, st):
    face = R(ctx, refs, 'face')
    ok = face.body.convertToSheetMetal(face, _sm_rule(ctx))
    if not ok:
        raise StepError('convertToSheetMetal returned false')
    tl = ctx.design.timeline
    return tl.item(tl.count - 1).entity if tl.count else None


@recipe('base_flange')
def r_base_flange(ctx, p, refs, st):
    ff = feats(ctx).flangeFeatures
    if ctx.root.activeSheetMetalRule is None:
        try:
            ctx.root.activeSheetMetalRule = _sm_rule(ctx)
        except Exception as e:
            ctx.note('activeSheetMetalRule set failed: %s' % e)
    inp = ff.createBaseFlangeInput(RL(ctx, refs, 'profile'))
    if 'side' in p:
        inp.orientation = EM('FlangeOrientations', {'side_one': 'SideOne', 'side_two': 'SideTwo', 'symmetric': 'Centered'}.get(p['side'], p['side']))
    return ff.add(inp)


@recipe('contour_flange')
def r_contour_flange(ctx, p, refs, st):
    ff = feats(ctx).flangeFeatures
    curves = RL(ctx, refs, 'curves')
    prof = ctx.root.createOpenProfile(coll(curves), False)
    inp = ff.createContourFlangeInput([prof], L(p['distance']))
    if p.get('symmetric'):
        inp.setSymmetricDirection(L(p['distance']))
    elif 'distance_two' in p:
        inp.setTwoSidesDirection(L(p['distance']), L(p['distance_two']))
    if 'side' in p:
        inp.orientation = EM('FlangeOrientations', {'side_one': 'SideOne', 'side_two': 'SideTwo', 'symmetric': 'Centered'}.get(p['side'], p['side']))
    if 'radius' in p:
        inp.bendRadiusOverride.setOverride(L(p['radius']))
    return ff.add(inp)


@recipe('edge_flange')
def r_edge_flange(ctx, p, refs, st):
    ff = feats(ctx).flangeFeatures
    inp = ff.createEdgeFlangeInput(RL(ctx, refs, 'edges'), L(p['height']))
    if 'angle' in p:
        inp.angle = A(p['angle'])
    if 'flipped' in p:
        inp.isFlipped = bool(p['flipped'])
    if 'datum' in p:
        inp.heightDatumType = EM('FlangeHeightDatumTypes', p['datum'])
    if 'bend_position' in p:
        inp.bendPositionType = EN(p['bend_position'])
    if 'miter' in p:
        inp.isMiteredCorners = bool(p['miter'])
    if 'radius' in p:
        inp.bendRadiusOverride.setOverride(L(p['radius']))
    if 'to' in p or 'to' in refs:
        inp.setToObjectExtent(resolve(ctx, p.get('to') or refs.get('to')), L(p.get('to_offset', 0)))
    for k in ('width', 'offsets', 'gap', 'corner_relief', 'bend_relief'):
        if k in p:
            raise Unsupported('edge_flange key %s not mapped yet (edgeDefinitions/overrides)' % k)
    return ff.add(inp)


@recipe('fold')
def r_fold(ctx, p, refs, st):
    ff = feats(ctx).foldFeatures
    inp = ff.createInput(R(ctx, refs, 'stationary'))
    pos = p.get('line_position', p.get('bend_position'))
    if pos in ('center', 'start', 'end', 'tangent'):
        pos = EM('FoldBendLinePositionTypes', pos.capitalize())
    if pos is None:
        posv = EM('FoldBendLinePositionTypes', 'Center')
        ctx.defaults_used.append('fold: linePosition is a required argument of FoldBendLineDefinitions.add; used Center')
    else:
        posv = pos if isinstance(pos, int) else EN(pos)
    ang = p['angle']
    if p.get('flipped'):
        raise Unsupported('fold: flipped has no property on FoldFeatureInput/FoldBendLineDefinition in this build')
    for ln in RL(ctx, refs, 'lines'):
        inp.bendLines.add(ln, A(ang), posv, True)
    if 'radius' in p:
        inp.bendRadiusOverride.setOverride(L(p['radius']))
    return ff.add(inp)


@recipe('unfold')
def r_unfold(ctx, p, refs, st):
    uf = feats(ctx).unfoldFeatures
    inp = uf.createInput(R(ctx, refs, 'stationary'))
    if 'all_bends' in p:
        inp.isUnfoldAllBends = bool(p['all_bends'])
    if 'bends' in refs:
        inp.bendFaces = RL(ctx, refs, 'bends')
    return uf.add(inp)


@recipe('refold')
def r_refold(ctx, p, refs, st):
    rf = feats(ctx).refoldFeatures
    return rf.add(rf.createInput(R(ctx, refs, 'unfold')))


@recipe('flat_pattern')
def r_flat_pattern(ctx, p, refs, st):
    fp = ctx.root.createFlatPattern(R(ctx, refs, 'stationary'))
    try:
        if app().activeProduct != ctx.design:
            ctx.design.activateRootComponent()
    except Exception:
        pass
    return fp


@recipe('hem')
def r_hem(ctx, p, refs, st):
    hf = feats(ctx).hemFeatures
    inp = hf.createHemFeatureInput()
    e = R(ctx, refs, 'edge')
    fl = bool(p.get('flipped', False))
    if 'bend_position' in p:
        bps = [EN(p['bend_position'])]
    else:
        bps = [getattr(F.BendPositionTypes, n) for n in ('InsideBendPositionType', 'OutsideBendPositionType', 'StartEdgeBendPositionType',
                                                          'TangentToSideBendPositionType', 'LegacyBendPositionType')]
    last = None
    for bp in bps:
        try:
            _hem_set(inp, p, e, fl, bp)
            if 'bend_position' not in p:
                ctx.defaults_used.append('hem: bendPositionType is a required argument of set*Hem; first accepted member = %s' %
                                         [n for n in dir(F.BendPositionTypes) if getattr(F.BendPositionTypes, n) == bp][0])
            last = None
            break
        except Exception as ex:
            last = ex
            if 'bendPositionType' not in str(ex):
                raise
    if last:
        raise last
    return hf.add(inp)


def _hem_set(inp, p, e, fl, bp):
    t = p['type']
    if t == 'flat':
        inp.setFlatHem(e, L(p['length']), fl, bp)
    elif t == 'open':
        inp.setOpenHem(e, L(p['length']), L(p['gap']), fl, bp)
    elif t == 'rolled':
        inp.setRolledHem(e, L(p['radius']), A(p['angle']), fl, bp)
    elif t == 'rope':
        inp.setRopeHem(e, L(p['length']), L(p['gap']), L(p['radius']), fl, bp)
    elif t == 'teardrop':
        inp.setTeardropHem(e, L(p['radius']), L(p['length']), L(p['gap']), fl, bp)
    elif t == 'double':
        inp.setDoubleHem(e, L(p['gap']), L(p['length']), L(p['setback']), fl, bp)
    else:
        raise StepError('hem type ' + t)


@recipe('rip')
def r_rip(ctx, p, refs, st):
    rf = feats(ctx).ripFeatures
    inp = rf.createRipFeatureInput()
    t = p['type']
    if t == 'face':
        inp.setByFace(R(ctx, refs, 'face'))
    elif t == 'edge':
        inp.setAlongEdge(R(ctx, refs, 'edge'), L(p.get('gap', 0)))
    elif t == 'points':
        inp.setBetweenPoints(R(ctx, refs, 'a'), R(ctx, refs, 'b'), L(p.get('gap', 0)), L(p.get('offset_one', 0)), L(p.get('offset_two', 0)))
    else:
        raise StepError('rip type ' + t)
    return rf.add(inp)


@recipe('corner_closure')
def r_corner_closure(ctx, p, refs, st):
    cf = feats(ctx).cornerClosureFeatures
    inp = cf.createInput(R(ctx, refs, 'dominant'), R(ctx, refs, 'submissive'))
    if p['bends'] == 2 and ('shape' in p or 'size' in p or 'placement' in p):
        o = inp.twoBendCornerOverride
        shape = EN(p['shape']) if 'shape' in p else o.shape
        size = L(p['size']) if 'size' in p else None
        if 'placement' in p:
            plc = EN(p['placement'])
        else:
            plc = o.placement
            ctx.defaults_used.append('corner_closure: setOverride needs placement; kept the input default %r' % plc)
        o.setOverride(shape, size, plc)
    elif p['bends'] == 3 and ('shape' in p or 'radius' in p):
        o = inp.threeBendCornerOverride
        o.setOverride(EN(p['shape']) if 'shape' in p else o.shape, L(p['radius']) if 'radius' in p else None)
    if p.get('rule_defaults') is not None:
        ctx.note('corner_closure: rule_defaults not mapped')
    return cf.add(inp)


@recipe('sheet_rule')
def r_sheet_rule(ctx, p, refs, st):
    rules = ctx.design.designSheetMetalRules
    act = ctx.root.activeSheetMetalRule
    if act is None:
        raise StepError('no active sheet metal rule')
    nr = rules.addByCopy(act, p['name'])
    for k, a, u in (('thickness', 'thickness', ' mm'), ('k_factor', 'kFactor', ''), ('bend_radius', 'bendRadius', ' mm')):
        if k in p:
            par = getattr(nr, a)
            if hasattr(par, 'expression'):
                par.expression = ('%.10g' % p[k]) + u
            else:
                setattr(nr, a, p[k] / 10.0 if u == ' mm' else p[k])
    ctx.root.activeSheetMetalRule = nr
    return nr


# ---------------- mesh ----------------
CUBE_NODES = [(0, 0, 0), (20, 0, 0), (20, 20, 0), (0, 20, 0), (0, 0, 20), (20, 0, 20), (20, 20, 20), (0, 20, 20)]
CUBE_TRIS = [(0, 2, 1), (0, 3, 2),  # z=0 (outward -z)
             (4, 5, 6), (4, 6, 7),  # z=20
             (0, 1, 5), (0, 5, 4),  # y=0
             (2, 3, 7), (2, 7, 6),  # y=20
             (1, 2, 6), (1, 6, 5),  # x=20
             (3, 0, 4), (3, 4, 7)]  # x=0


@recipe('mesh_insert')
def r_mesh_insert(ctx, p, refs, st):
    tris = CUBE_TRIS if p['mesh'] == 'cube20' else [t for i, t in enumerate(CUBE_TRIS) if i not in (2, 3)]
    coords = [c / 10.0 for n in CUBE_NODES for c in n]
    idx = [i for t in tris for i in t]
    bf = feats(ctx).baseFeatures.add()
    bf.startEdit()
    try:
        before = set(m.entityToken for m in seq(ctx.root.meshBodies))
        ctx.root.meshBodies.addByTriangleMeshData(coords, idx, [], [])
    finally:
        bf.finishEdit()
    new = [m for m in seq(ctx.root.meshBodies) if m.entityToken not in before] or [ctx.root.meshBodies.item(ctx.root.meshBodies.count - 1)]
    for m, n in zip(new, p.get('body_names', [])):
        m.name = n
    st['_names_done'] = True
    return bf


def _mesh_feat(ctx, collname, mesh, setters):
    mc = getattr(feats(ctx), collname)
    inp = mc.createInput(mesh)
    for a, v in setters:
        setp(inp, a, v)
    return mc.add(inp)


@recipe('tessellate')
def r_tessellate(ctx, p, refs, st):
    s = [('tessellateRefinementType', EN(p['refinement']))]
    for k, a, f in (('surface_deviation', 'surfaceDeviation', L), ('normal_deviation', 'normalDeviation', float), ('max_edge', 'maximumEdgeLength', L),
                    ('aspect', 'aspectRatio', U)):
        if k in p:
            s.append((a, f(p[k])))
    if 'quads' in p:
        s.append(('createQuads', bool(p['quads'])))
    return _mesh_feat(ctx, 'tessellateFeatures', RL(ctx, refs, 'bodies'), s)


@recipe('mesh_combine')
def r_mesh_combine(ctx, p, refs, st):
    mc = feats(ctx).meshCombineFeatures
    inp = mc.createInput(R(ctx, refs, 'target'), RL(ctx, refs, 'tools'))
    inp.meshCombineOperationType = EN(p['operation'])
    if 'keep_tools' in p:
        inp.isKeepToolBodies = bool(p['keep_tools'])
    if 'new_component' in p:
        inp.isNewComponent = bool(p['new_component'])
    if 'algorithm' in p:
        inp.algorithmType = EN(p['algorithm'])
    return mc.add(inp)


@recipe('mesh_convert')
def r_mesh_convert(ctx, p, refs, st):
    s = [('meshConvertMethodType', EN(p['method']))]
    for k, a in (('resolution', 'meshConvertResolutionType'), ('accuracy', 'meshConvertAccuracyType'), ('operation', 'meshConvertOperationType')):
        if k in p:
            s.append((a, EN(p[k])))
    if 'faces' in p:
        s.append(('numberOfFaces', p['faces']))
    if 'preprocess_holes' in p:
        s.append(('isPreprocessHoles', bool(p['preprocess_holes'])))
    return _mesh_feat(ctx, 'meshConvertFeatures', RL(ctx, refs, 'mesh'), s)


@recipe('mesh_groups')
def r_mesh_groups(ctx, p, refs, st):
    s = [('meshGenerateFaceGroupsMethodType', EN(p['method']))]
    if 'angle' in p:
        s.append(('angleThreshold', A(p['angle'])))
    if 'min_size' in p:
        s.append(('minimumFaceGroupSize', U(p['min_size'])))
    if 'tolerance' in p:
        s.append(('boundaryTolerance', U(p['tolerance'])))
    return _mesh_feat(ctx, 'meshGenerateFaceGroupsFeatures', R(ctx, refs, 'mesh'), s)


@recipe('mesh_plane_cut')
def r_mesh_plane_cut(ctx, p, refs, st):
    mc = feats(ctx).meshPlaneCutFeatures
    inp = mc.createInput(R(ctx, refs, 'mesh'), R(ctx, refs, 'plane'))
    if 'type' in p:
        inp.meshPlaneCutType = EM('MeshPlaneCutTypes', {'trim': 'Trim', 'split_body': 'SplitBody', 'split_faces': 'SplitFaces'}.get(p['type'], p['type']))
    if 'flip' in p:
        inp.isFlip = bool(p['flip'])
    if 'fill' in p:
        inp.meshPlaneCutFillType = EM('MeshPlaneCutFillTypes', {'none': 'NoFill', 'minimal': 'Minimal', 'uniform': 'Uniform'}.get(p['fill'], p['fill']))
    return mc.add(inp)


@recipe('mesh_reduce')
def r_mesh_reduce(ctx, p, refs, st):
    s = [('meshReduceMethodType', EN(p['method'])), ('meshReduceTargetType', EN(p['target']))]
    if 'deviation' in p:
        s.append(('maximumDeviation', L(p['deviation'])))
    if 'proportion' in p:
        s.append(('proportion', U(p['proportion'])))
    if 'count' in p:
        s.append(('facecount', p['count']))
    return _mesh_feat(ctx, 'meshReduceFeatures', R(ctx, refs, 'mesh'), s)


@recipe('mesh_remesh')
def r_mesh_remesh(ctx, p, refs, st):
    s = [('meshRemeshMethodType', EN(p['method']))]
    if 'density' in p:
        s.append(('density', U(p['density'])))
    if 'shape' in p:
        s.append(('shapePreservation', U(p['shape'])))
    if 'sharp_edges' in p:
        s.append(('isPreserveSharpEdgesEnabled', bool(p['sharp_edges'])))
    if 'boundaries' in p:
        s.append(('isPreserveBoundariesEnabled', bool(p['boundaries'])))
    return _mesh_feat(ctx, 'meshRemeshFeatures', R(ctx, refs, 'mesh'), s)


@recipe('mesh_remove')
def r_mesh_remove(ctx, p, refs, st):
    return _mesh_feat(ctx, 'meshRemoveFeatures', RL(ctx, refs, 'mesh'), [])


@recipe('mesh_repair')
def r_mesh_repair(ctx, p, refs, st):
    s = [('meshRepairType', EN(p['type']))]
    if 'rebuild' in p:
        s.append(('meshRepairRebuildType', EN(p['rebuild'])))
    if 'density' in p:
        s.append(('density', U(p['density'])))
    if 'offset' in p:
        s.append(('offset', L(p['offset'])))
    return _mesh_feat(ctx, 'meshRepairFeatures', R(ctx, refs, 'mesh'), s)


@recipe('mesh_reverse_normal')
def r_mesh_reverse_normal(ctx, p, refs, st):
    return _mesh_feat(ctx, 'meshReverseNormalFeatures', R(ctx, refs, 'mesh'), [])


@recipe('mesh_separate')
def r_mesh_separate(ctx, p, refs, st):
    s = [('meshSeparateType', EN(p['type']))]
    if 'keep_body' in p:
        s.append(('isKeepBody', bool(p['keep_body'])))
    if 'multiple_bodies' in p:
        s.append(('isMultipleBodies', bool(p['multiple_bodies'])))
    return _mesh_feat(ctx, 'meshSeparateFeatures', R(ctx, refs, 'mesh'), s)


@recipe('mesh_shell')
def r_mesh_shell(ctx, p, refs, st):
    return _mesh_feat(ctx, 'meshShellFeatures', R(ctx, refs, 'mesh'), [('thickness', L(p['thickness']))])


@recipe('mesh_smooth')
def r_mesh_smooth(ctx, p, refs, st):
    return _mesh_feat(ctx, 'meshSmoothFeatures', R(ctx, refs, 'mesh'), [('smoothness', U(p['smoothness']))])


# ---------------- form ----------------
@recipe('form')
def r_form(ctx, p, refs, st):
    ff = feats(ctx).formFeatures.add()
    ff.startEdit()
    try:
        tsb = ff.tSplineBodies
        X, Y = V3(1, 0, 0), V3(0, 1, 0)
        s = p['shape']
        fc = p.get('faces')
        if s == 'box':
            l, w, h = p['length'] / 10.0, p['width'] / 10.0, p['height'] / 10.0
            i = tsb.createBoxInput(P3(-l / 2, -w / 2, 0), X, Y, l, w, h)
            if fc:
                i.xFaceCount, i.yFaceCount, i.zFaceCount = fc[0], fc[1], fc[2]
        elif s == 'plane':
            l, w = p['length'] / 10.0, p['width'] / 10.0
            i = tsb.createPlaneInput(P3(-l / 2, -w / 2, 0), X, Y, l, w)
            if fc:
                i.xFaceCount, i.yFaceCount = fc[0], fc[1]
        elif s == 'cylinder':
            i = tsb.createCylinderInput(P3(0, 0, 0), X, Y, p['diameter'] / 20.0, p['height'] / 10.0)
        elif s == 'sphere':
            i = tsb.createSphereInput(P3(0, 0, 0), X, Y, p['diameter'] / 20.0)
        elif s == 'torus':
            i = tsb.createTorusInput(P3(0, 0, 0), X, Y, p['diameter'] / 20.0, p['diameter_two'] / 20.0)
        elif s == 'quadball':
            i = tsb.createQuadballInput(P3(0, 0, 0), X, Y, p['diameter'] / 20.0)
        else:
            raise StepError('form shape ' + s)
        if fc and s not in ('box', 'plane'):
            ctx.note('form: face counts for %s not mapped (%r)' % (s, fc))
        tsb.addByShapeInput(i)
    finally:
        ff.finishEdit()
    return ff


# ---------------- assembly ----------------
def _mat(at, rz=0):
    m = C.Matrix3D.create()
    if rz:
        m.setToRotation(math.radians(rz), V3(0, 0, 1), P3(0, 0, 0))
    m.translation = V3(at[0] / 10.0, at[1] / 10.0, at[2] / 10.0)
    return m


@recipe('component')
def r_component(ctx, p, refs, st):
    parent = R(ctx, refs, 'in', False)
    pcomp = parent.component if parent is not None else ctx.root
    occ = pcomp.occurrences.addNewComponent(_mat(p.get('at', [0, 0, 0]), p.get('rotate_z', 0)))
    comp = occ.component
    comp.name = p['name']
    if p.get('body'):
        dx, dy, dz = p['body']
        sk = comp.sketches.add(comp.xYConstructionPlane)
        sk.sketchCurves.sketchLines.addTwoPointRectangle(P3(0, 0, 0), P3(dx / 10.0, dy / 10.0, 0))
        e = comp.features.extrudeFeatures.addSimple(sk.profiles.item(0), L(dz), F.FeatureOperations.NewBodyFeatureOperation)
        e.bodies.item(0).name = p['name'] + 'Body'
    return occ


@recipe('instance')
def r_instance(ctx, p, refs, st):
    parent = R(ctx, refs, 'in', False)
    pcomp = parent.component if parent is not None else ctx.root
    return pcomp.occurrences.addExistingComponent(R(ctx, refs, 'of').component, _mat(p['at'], p.get('rotate_z', 0)))


@recipe('component_copy')
def r_component_copy(ctx, p, refs, st):
    return ctx.root.occurrences.addNewComponentCopy(R(ctx, refs, 'of').component, _mat(p['at'], p.get('rotate_z', 0)))


@recipe('body_to_component')
def r_body_to_component(ctx, p, refs, st):
    return R(ctx, refs, 'body').createComponent()


@recipe('move_occurrence')
def r_move_occurrence(ctx, p, refs, st):
    o = R(ctx, refs, 'occ')
    o.transform2 = _mat(p['at'], p.get('rotate_z', 0))
    return o


@recipe('capture_position')
def r_capture(ctx, p, refs, st):
    return ctx.design.snapshots.add()


@recipe('revert_position')
def r_revert(ctx, p, refs, st):
    return ctx.design.snapshots.revertPendingSnapshot()


@recipe('ground')
def r_ground(ctx, p, refs, st):
    o = R(ctx, refs, 'occ')
    if p['how'] == 'ground':
        o.isGrounded = bool(p['value'])
    else:
        o.isGroundToParent = bool(p['value'])
    return o


def jgeo(ent):
    JK = F.JointKeyPointTypes
    if isinstance(ent, F.JointOrigin):
        return ent
    if isinstance(ent, F.BRepFace):
        if ent.geometry.surfaceType == C.SurfaceTypes.PlaneSurfaceType:
            return F.JointGeometry.createByPlanarFace(ent, None, JK.CenterKeyPoint)
        return F.JointGeometry.createByNonPlanarFace(ent, JK.MiddleKeyPoint)
    if isinstance(ent, F.BRepEdge) or isinstance(ent, F.SketchCurve):
        circ = ent.geometry.curveType == C.Curve3DTypes.Circle3DCurveType if hasattr(ent.geometry, 'curveType') else False
        return F.JointGeometry.createByCurve(ent, JK.CenterKeyPoint if circ else JK.MiddleKeyPoint)
    return F.JointGeometry.createByPoint(ent)


def _motion(inp, p, ctx, refs):
    m = p['motion']
    ax = EN(p['axis']) if 'axis' in p else None
    if m == 'RigidJointType':
        inp.setAsRigidJointMotion()
    elif m == 'RevoluteJointType':
        inp.setAsRevoluteJointMotion(ax)
    elif m == 'SliderJointType':
        inp.setAsSliderJointMotion(EN(p.get('slide_axis', p.get('axis'))))
    elif m == 'CylindricalJointType':
        inp.setAsCylindricalJointMotion(ax)
    elif m == 'PinSlotJointType':
        inp.setAsPinSlotJointMotion(ax, EN(p['slide_axis']))
    elif m == 'PlanarJointType':
        inp.setAsPlanarJointMotion(ax)
    elif m == 'BallJointType':
        inp.setAsBallJointMotion(EN(p.get('pitch_axis', 'ZAxisJointDirection')), EN(p.get('yaw_axis', 'XAxisJointDirection')))
    else:
        raise StepError('joint motion ' + m)


_LIM = {'rotate': ('rotationLimits', 'rotationValue', True), 'slide': ('slideLimits', 'slideValue', False),
        'slide_two': ('secondarySlideLimits', 'secondarySlideValue', False), 'pitch': ('pitchLimits', 'pitchValue', True),
        'yaw': ('yawLimits', 'yawValue', True), 'roll': ('rollLimits', 'rollValue', True)}


def _limits_drive(j, p):
    jm = j.jointMotion
    planar = hasattr(jm, 'primarySlideLimits')
    for k, d in (p.get('limits') or {}).items():
        a, _, ang = _LIM[k]
        if planar and k in ('slide', 'slide_two'):
            a = 'primarySlideLimits' if k == 'slide' else 'secondarySlideLimits'
        lim = getattr(jm, a)
        conv = math.radians if ang else (lambda v: v / 10.0)
        if 'min' in d:
            lim.isMinimumValueEnabled = True
            lim.minimumValue = conv(d['min'])
        if 'max' in d:
            lim.isMaximumValueEnabled = True
            lim.maximumValue = conv(d['max'])
        if 'rest' in d:
            lim.isRestValueEnabled = True
            lim.restValue = conv(d['rest'])
    for k, v in (p.get('drive') or {}).items():
        _, a, ang = _LIM[k]
        if planar and k in ('slide', 'slide_two'):
            a = 'primarySlideValue' if k == 'slide' else 'secondarySlideValue'
        setattr(jm, a, math.radians(v) if ang else v / 10.0)


@recipe('joint')
def r_joint(ctx, p, refs, st):
    js = ctx.root.joints
    inp = js.createInput(jgeo(R(ctx, refs, 'one')), jgeo(R(ctx, refs, 'two')))
    _motion(inp, p, ctx, refs)
    if 'angle' in p:
        inp.angle = A(p['angle'])
    if 'offset' in p:
        inp.offset = L(p['offset'])
    if 'flipped' in p:
        inp.isFlipped = bool(p['flipped'])
    j = js.add(inp)
    _limits_drive(j, p)
    return j


@recipe('as_built_joint')
def r_as_built_joint(ctx, p, refs, st):
    js = ctx.root.asBuiltJoints
    g = jgeo(R(ctx, refs, 'at')) if 'at' in refs else None
    inp = js.createInput(R(ctx, refs, 'one'), R(ctx, refs, 'two'), g)
    _motion(inp, p, ctx, refs)
    j = js.add(inp)
    _limits_drive(j, p)
    return j


@recipe('joint_origin')
def r_joint_origin(ctx, p, refs, st):
    jo = ctx.root.jointOrigins
    inp = jo.createInput(jgeo(R(ctx, refs, 'at')))
    if 'offset' in p:
        inp.offsetX, inp.offsetY, inp.offsetZ = L(p['offset'][0]), L(p['offset'][1]), L(p['offset'][2])
    if 'angle' in p:
        inp.angle = A(p['angle'])
    if 'flipped' in p:
        inp.isFlipped = bool(p['flipped'])
    return jo.add(inp)


@recipe('rigid_group')
def r_rigid_group(ctx, p, refs, st):
    return ctx.root.rigidGroups.add(coll(RL(ctx, refs, 'occs')), bool(p.get('include_children', True)))


@recipe('motion_link')
def r_motion_link(ctx, p, refs, st):
    ml = ctx.root.motionLinks
    inp = ml.createInput(R(ctx, refs, 'one'), R(ctx, refs, 'two'))
    inp.motionOne = EN(p['motion_one'])
    inp.motionTwo = EN(p['motion_two'])
    rot1 = 'Rotate' in p['motion_one'] or 'Pitch' in p['motion_one'] or 'Yaw' in p['motion_one'] or 'Roll' in p['motion_one']
    rot2 = 'Rotate' in p['motion_two'] or 'Pitch' in p['motion_two'] or 'Yaw' in p['motion_two'] or 'Roll' in p['motion_two']
    inp.valueOne = A(p['value_one']) if rot1 else L(p['value_one'])
    inp.valueTwo = A(p['value_two']) if rot2 else L(p['value_two'])
    if 'reversed' in p:
        inp.isReversed = bool(p['reversed'])
    return ml.add(inp)


@recipe('contact_set')
def r_contact_set(ctx, p, refs, st):
    return ctx.design.contactSets.add(RL(ctx, refs, 'entities'))


@recipe('assembly_constraint')
def r_assembly_constraint(ctx, p, refs, st):
    ac = ctx.root.assemblyConstraints
    inp = ac.createInput()
    for rel in p['relationships']:
        gr = inp.geometricRelationships
        a, b = resolve(ctx, rel['one']), resolve(ctx, rel['two'])
        try:
            mate = bool(rel.get('mate', True))
            gr.add(a, b, mate, (L if mate else A)(rel['value']) if 'value' in rel else None)
        except Exception as e1:
            try:
                gr.add(a, b)
            except Exception:
                raise StepError('GeometricRelationships.add: %s' % e1)
    return ac.add(inp)


@recipe('arrange')
def r_arrange(ctx, p, refs, st):
    af = feats(ctx).arrangeFeatures
    inp = af.createInput(EN(p['solver']))
    comps = inp.arrangeComponents
    for o in RL(ctx, refs, 'occs'):
        comps.add(o)
    inp.setPlaneEnvelope(R(ctx, refs, 'plane'), L(p['length']), L(p['width']))
    return af.add(inp)


# ---------------- timeline / params ----------------
def _tobj(x):
    return x.timelineObject


@recipe('roll_to')
def r_roll_to(ctx, p, refs, st):
    f = R(ctx, refs, 'feature')
    _tobj(f).rollTo(bool(p['before']))
    ctx.rolled = True
    return f


@recipe('suppress')
def r_suppress(ctx, p, refs, st):
    f = R(ctx, refs, 'feature')
    _tobj(f).isSuppressed = bool(p['value'])
    return f


@recipe('reorder')
def r_reorder(ctx, p, refs, st):
    f = R(ctx, refs, 'feature')
    if 'before' in refs:
        idx = _tobj(R(ctx, refs, 'before')).index
    else:
        idx = ctx.design.timeline.count
    ok = _tobj(f).reorder(idx)
    if not ok:
        raise StepError('reorder returned false')
    return f


@recipe('group')
def r_group(ctx, p, refs, st):
    a, b = _tobj(R(ctx, refs, 'first')).index, _tobj(R(ctx, refs, 'last')).index
    g = ctx.design.timeline.timelineGroups.add(a, b)
    g.name = p['name']
    if 'collapsed' in p:
        g.isCollapsed = bool(p['collapsed'])
    if 'suppressed' in p:
        g.isSuppressed = bool(p['suppressed'])
    return g


@recipe('delete_feature')
def r_delete_feature(ctx, p, refs, st):
    f = R(ctx, refs, 'feature')
    ok = f.deleteMe()
    if not ok:
        raise StepError('deleteMe returned false')
    return None


@recipe('rename')
def r_rename(ctx, p, refs, st):
    e = R(ctx, refs, 'entity')
    if isinstance(e, F.Occurrence):
        e.component.name = p['name']
        ctx.note('rename: Occurrence.name has no setter; renamed its component (what a browser rename does)')
    else:
        e.name = p['name']
    return e


@recipe('user_param')
def r_user_param(ctx, p, refs, st):
    up = ctx.design.userParameters.add(p['name'], C.ValueInput.createByString(p['expression']), p['unit'], p.get('comment', ''))
    if 'favorite' in p:
        up.isFavorite = bool(p['favorite'])
    return up


@recipe('edit_param')
def r_edit_param(ctx, p, refs, st):
    if p.get('name'):
        par = ctx.design.allParameters.itemByName(p['name'])
        if par is None:
            raise StepError('no parameter ' + p['name'])
        par.expression = p['expression']
        return par
    f = R(ctx, refs, 'feature')
    for par in seq(ctx.design.allParameters):
        try:
            if par.createdBy == f and par.role == p['role']:
                v = p['value']
                par.expression = v if isinstance(v, str) else ('%.10g %s' % (v, 'deg' if 'ngle' in p['role'] else 'mm'))
                return par
        except Exception:
            continue
    raise StepError('no parameter with role %r on feature' % p['role'])


@recipe('redefine')
def r_redefine(ctx, p, refs, st):
    f = R(ctx, refs, 'feature')
    tl = ctx.design.timeline
    _tobj(f).rollTo(True)
    try:
        s = p['set']
        if isinstance(f, F.ExtrudeFeature):
            for k, v in s.items():
                if k == 'extent':
                    e = v
                    if e['type'] in ('distance', 'through_all', 'to_entity'):
                        if 'taper' not in e:
                            ctx.defaults_used.append('redefine: ExtrudeFeature.setOneSideExtent needs taperAngle; passed 0 deg')
                        f.setOneSideExtent(ext_def(ctx, e), EN(e.get('direction', 'PositiveExtentDirection')), A(e.get('taper', 0)))
                    elif e['type'] == 'symmetric':
                        f.setSymmetricExtent(L(e['distance']), bool(e.get('full_length', False)), A(e.get('taper', 0)))
                    elif e['type'] == 'two_sides':
                        f.setTwoSidesExtent(ext_def(ctx, e['one']), ext_def(ctx, e['two']), A(e['one'].get('taper', 0)), A(e['two'].get('taper', 0)))
                elif k == 'operation':
                    f.operation = OP(v)
                else:
                    raise Unsupported('redefine extrude key ' + k)
        else:
            for k, v in s.items():
                _set_any(f, k, v)
    finally:
        tl.moveToEnd()
    return f


@recipe('redefine_refs')
def r_redefine_refs(ctx, p, refs, st):
    f = R(ctx, refs, 'feature')
    tl = ctx.design.timeline
    _tobj(f).rollTo(True)
    try:
        if 'profile' in refs:
            pr = RL(ctx, refs, 'profile')
            f.profile = pr[0] if len(pr) == 1 else coll(pr)
        if 'faces' in refs:
            f.inputFaces = RL(ctx, refs, 'faces')
        if 'plane' in refs:
            f.plane = R(ctx, refs, 'plane')
    finally:
        tl.moveToEnd()
    return f


@recipe('configuration')
def r_configuration(ctx, p, refs, st):
    tbl = ctx.design.createConfiguredDesign()
    cols = []
    for c in p['columns']:
        of = resolve(ctx, c['of'])
        if c['kind'] == 'suppress':
            cols.append(tbl.columns.addSuppressColumn(of))
        elif c['kind'] == 'param':
            cols.append(tbl.columns.addParameterColumn(of))
        elif c['kind'] == 'visibility':
            cols.append(tbl.columns.addVisibilityColumn(of))
    rows = []
    for i, r in enumerate(p['rows']):
        if i == 0 and tbl.rows.count >= 1:
            row = tbl.rows.item(0)
            row.name = r['name']
        else:
            row = tbl.rows.add(r['name'])
        rows.append(row)
        for col, val in zip(cols, r['cells']):
            cell = tbl.getCell(col.index if hasattr(col, 'index') else cols.index(col), row.index if hasattr(row, 'index') else i)
            _set_cell(cell, val)
    if 'active' in p:
        row = [r for r in rows if r.name == p['active']][0]
        row.activate()
    return tbl


def _set_cell(cell, val):
    for a in ('isSuppressed', 'isVisible', 'expression', 'value'):
        if hasattr(cell, a):
            try:
                setattr(cell, a, val)
                return
            except Exception:
                continue
    raise StepError('cannot set configuration cell %s' % cell.objectType)


@recipe('doc_settings')
def r_doc_settings(ctx, p, refs, st):
    if 'units' in p:
        ctx.design.fusionUnitsManager.distanceDisplayUnits = EN(p['units'])
    if 'orientation' in p:
        ctx.note('doc_settings orientation handled before design creation')
    return None


@recipe('design_type')
def r_design_type(ctx, p, refs, st):
    ctx.design.designType = EN(p['type'])
    return None


@recipe('material')
def r_material(ctx, p, refs, st):
    lib = app().materialLibraries.itemByName('Fusion Material Library')
    m = lib.materials.itemByName(p['name'])
    if m is None:
        raise StepError('no material %r' % p['name'])
    e = R(ctx, refs, 'entity')
    e.material = m
    return e


@recipe('appearance')
def r_appearance(ctx, p, refs, st):
    a = ctx.design.appearances.itemByName(p['name'])
    if a is None:
        lib = app().materialLibraries.itemByName('Fusion Appearance Library')
        la = lib.appearances.itemByName(p['name'])
        if la is None:
            raise StepError('no appearance %r' % p['name'])
        a = ctx.design.appearances.addByCopy(la, p['name'])
    e = R(ctx, refs, 'entity')
    e.appearance = a
    return e


@recipe('visibility')
def r_visibility(ctx, p, refs, st):
    e = R(ctx, refs, 'entity')
    e.isLightBulbOn = bool(p['value'])
    return e


@recipe('opacity')
def r_opacity(ctx, p, refs, st):
    e = R(ctx, refs, 'entity')
    e.opacity = float(p['value'])
    return e


@recipe('attribute')
def r_attribute(ctx, p, refs, st):
    return R(ctx, refs, 'entity').attributes.add(p['group'], p['name'], p['value'])


@recipe('named_view')
def r_named_view(ctx, p, refs, st):
    cam = app().activeViewport.camera
    cam.isSmoothTransition = False
    cam.eye = pt(p['eye'])
    cam.target = pt(p['target'])
    cam.upVector = vec(p['up'])
    return ctx.design.namedViews.add(cam, p['name'])


@recipe('canvas')
def r_canvas(ctx, p, refs, st):
    cv = ctx.root.canvases
    inp = cv.createInput(png_path(ctx), R(ctx, refs, 'plane'))
    if 'opacity' in p:
        inp.opacity = p['opacity']
    if 'flip_h' in p:
        inp.flipHorizontal = bool(p['flip_h'])
    if 'flip_v' in p:
        inp.flipVertical = bool(p['flip_v'])
    if 'through' in p:
        inp.isDisplayedThrough = bool(p['through'])
    return cv.add(inp)


@recipe('decal')
def r_decal(ctx, p, refs, st):
    dc = ctx.root.decals
    faces = RL(ctx, refs, 'faces')
    try:
        inp = dc.createInput(png_path(ctx), faces, pt(p['at']))
    except Exception:
        inp = dc.createInput(png_path(ctx), faces)
    if 'opacity' in p:
        inp.opacity = p['opacity']
    if 'chain' in p:
        inp.isChainFaces = bool(p['chain'])
    return dc.add(inp)


@recipe('analysis')
def r_analysis(ctx, p, refs, st):
    an = ctx.design.analyses
    t = p['type']
    if t == 'zebra':
        c = an.zebraAnalyses
        return c.add(c.createInput(RL(ctx, refs, 'bodies')))
    if t == 'curvature_map':
        c = an.curvatureMapAnalyses
        return c.add(c.createInput(RL(ctx, refs, 'bodies')))
    if t == 'draft':
        c = an.draftAnalyses
        return c.add(c.createInput(RL(ctx, refs, 'bodies'), R(ctx, refs, 'direction')))
    if t == 'section':
        c = an.sectionAnalyses
        return c.add(c.createInput(R(ctx, refs, 'direction'), p.get('distance', 0) / 10.0))
    raise StepError('analysis type ' + t)


@recipe('import_svg')
def r_import_svg(ctx, p, refs, st):
    sk = R(ctx, refs, 'sketch')
    ok = sk.importSVG(svg_path(ctx), p['x'] / 10.0, p['y'] / 10.0, float(p['scale']))
    if not ok:
        raise StepError('importSVG returned false')
    return sk


# ---------------- step runner ----------------
def do_step(ctx, st):
    sid = st.get('id', '?')
    rec = st['recipe']
    p = st.get('params', {}) or {}
    refs = st.get('refs', {}) or {}
    try:
        for s in p.get('setup', []) or []:
            do_step(ctx, s)
        for sd in p.get('sketches', []) or []:
            make_sketch(ctx, sd)
        if rec not in RECIPES:
            raise Unsupported('recipe %s not implemented' % rec)
        before_b = set(b.entityToken for b in seq(ctx.root.bRepBodies))
        before_m = set(m.entityToken for m in seq(ctx.root.meshBodies))
        obj = RECIPES[rec](ctx, p, refs, st)
        ctx.steps[sid] = obj
        if obj is not None and rec not in ('sequence',):
            ctx.made.append((sid, rec, obj))
        if p.get('body_names') and not st.get('_names_done'):
            news = []
            try:
                if obj is not None and hasattr(obj, 'bodies') and obj.bodies.count:
                    news = seq(obj.bodies)
            except Exception:
                news = []
            if not news:
                news = [b for b in seq(ctx.root.bRepBodies) if b.entityToken not in before_b]
            if not news:
                news = [m for m in seq(ctx.root.meshBodies) if m.entityToken not in before_m]
            for b, n in zip(news, p['body_names']):
                b.name = n
        for s in p.get('after', []) or []:
            do_step(ctx, s)
        return obj
    except StepError as e:
        if str(e).startswith('step '):
            raise
        raise StepError('step %s (%s): %s' % (sid, rec, e))
    except Unsupported as e:
        raise Unsupported('step %s (%s): %s' % (sid, rec, e))
    except Exception as e:
        raise StepError('step %s (%s): %s: %s' % (sid, rec, type(e).__name__, str(e).strip().splitlines()[0] if str(e).strip() else ''))
