"""Preserve an adopted model's actual native capability, not an invented E3 baseline."""
from __future__ import annotations

CURVED = frozenset({'ArcOfCircle', 'ArcOfEllipse', 'Circle', 'Ellipse', 'BSplineCurve', 'BezierCurve'})


def describe_sketch(sketch, limit=64):
    rows = []
    values = list(getattr(sketch, 'Geometry', []))
    for index, geometry in enumerate(values[:limit]):
        row = {'index': index, 'type': type(geometry).__name__}
        for name in ('Radius', 'MajorRadius', 'MinorRadius'):
            value = getattr(geometry, name, None)
            if isinstance(value, (int, float)):
                row[name.lower() + '_mm'] = round(float(value), 8)
        for name in ('StartPoint', 'EndPoint', 'Center'):
            value = getattr(geometry, name, None)
            if value is not None:
                row[name] = [round(float(v), 8) for v in (value.x, value.y, value.z)]
        rows.append(row)
    return {'geometry': rows, 'geometry_truncated': len(values) > limit,
            'fully_constrained': bool(getattr(sketch, 'FullyConstrained', False))}


def snapshot(document):
    features = {}
    sketches = {}
    driving_features = {o.Name for o in document.Objects if str(o.TypeId).startswith('PartDesign::')
                        and str(o.TypeId) not in ('PartDesign::Body', 'PartDesign::Feature')}
    for obj in document.Objects:
        kind = str(obj.TypeId)
        if kind.startswith('PartDesign::') or (kind.startswith('Part::') and kind != 'Part::Feature'):
            features[obj.Name] = kind
        if kind.startswith('Sketcher::'):
            sketches[obj.Name] = {
                'geometry': [type(g).__name__ for g in obj.Geometry],
                'fully_constrained': bool(getattr(obj, 'FullyConstrained', False)),
                'constraints': len(getattr(obj, 'Constraints', [])),
                'functional': any(item.Name in driving_features for item in
                                  getattr(obj, 'InListRecursive', getattr(obj, 'InList', []))),
            }
    from integrations.ai_master.editability_report import dependencies, components
    active = {o.Name: sorted(name for name in dependencies(o) if name in features or name in sketches)
              for o in components(document)}
    from integrations.ai_master.parametric_checks import drivers
    controls = list(drivers(document))
    links = {o.Name: sorted(label for driver, _kind, _key, _value, label in controls
                           if driver.Name in dependencies(o))
             for o in components(document)}
    return {'features': features, 'sketches': sketches, 'active_histories': active, 'control_links': links}


def failures(before, after, intentional_curve_changes=()):
    """Default existing-model edit contract. Intentional reconstruction is a separate operation."""
    problems = []
    for name, history in before.get('active_histories', {}).items():
        lost = set(history) - set(after.get('active_histories', {}).get(name, []))
        if lost:
            problems.append(f'Part {name} no longer depends on its native history: {", ".join(sorted(lost))}')
    for name, controls in before.get('control_links', {}).items():
        lost = set(controls) - set(after.get('control_links', {}).get(name, []))
        if lost:
            problems.append(f'Part {name} lost connected dimension controls: {", ".join(sorted(lost))}')
    for name, kind in before['features'].items():
        if after['features'].get(name) != kind:
            problems.append(f'Native feature {name} ({kind}) was removed or replaced')
    for name, sketch in before['sketches'].items():
        result = after['sketches'].get(name)
        if result is None:
            problems.append(f'Native sketch {name} was removed')
            continue
        if sketch['fully_constrained'] and not result['fully_constrained']:
            problems.append(f'Previously constrained sketch {name} lost its constraints')
        old_curves = sum(g in CURVED for g in sketch['geometry'])
        new_curves = sum(g in CURVED for g in result['geometry'])
        if new_curves < old_curves and name not in intentional_curve_changes:
            problems.append(f'Sketch {name} lost curved geometry ({old_curves} to {new_curves}); a curve must not silently become a straight chord')
    return problems


def requires_e3(*, new_design, baseline, explicit=False):
    # CADWiz-created models retain their strong creation requirement. A health
    # marker on an adopted model is not proof that the model ever achieved E3.
    active = set(name for history in baseline.get('active_histories', {}).values() for name in history)
    sketches = [s for name, s in baseline['sketches'].items() if s.get('functional', True)
                and ('active_histories' not in baseline or name in active)]
    return bool(new_design or explicit or (sketches and all(s['fully_constrained'] for s in sketches)))
