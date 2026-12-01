# SPDX-License-Identifier: LGPL-2.1-or-later
"""Per-component editing evidence. Inspection never mutates; probes use worker copies only."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import zipfile
import xml.etree.ElementTree as ET

from integrations.ai_master.parametric_checks import broken, drivers, shape_signature

REFERENCE = ('Sketcher::', 'Spreadsheet::', 'App::', 'PartDesign::Plane', 'PartDesign::Line',
             'PartDesign::Point', 'PartDesign::CoordinateSystem')
FIXED = ('Part::Feature', 'PartDesign::Feature')


def dependencies(obj):
    """Only the final feature's dependency chain, not abandoned history in a Body.Group."""
    start = getattr(obj, 'Tip', None) if str(obj.TypeId) == 'PartDesign::Body' else obj
    pending = [start] if start is not None else []
    found = {}
    while pending:
        item = pending.pop()
        if item.Name in found or item is obj and str(obj.TypeId) == 'PartDesign::Body':
            continue
        found[item.Name] = item
        # FreeCAD may retain BaseFeature links on a fixed cached feature. Those
        # links do not make its copied Shape execute when the old pad changes.
        if str(item.TypeId) in FIXED:
            continue
        pending.extend(getattr(item, 'OutList', []))
    return found


def components(doc):
    result = []
    for obj in doc.Objects:
        kind = str(obj.TypeId)
        if kind in ('PartDesign::Body', 'App::Link') or kind.startswith('Mesh::'):
            result.append(obj)
        elif not kind.startswith(REFERENCE) and not any(str(x.TypeId) == 'PartDesign::Body' for x in getattr(obj, 'InList', [])):
            shape = getattr(obj, 'Shape', None)
            consumers = [x for x in getattr(obj, 'InList', []) if str(x.TypeId) not in ('App::Part', 'App::DocumentObjectGroup')]
            if shape is not None and not shape.isNull() and not consumers:
                result.append(obj)
    return result


def inspect_parts(doc):
    controls = list(drivers(doc))
    parts = []
    for obj in components(doc):
        chain = dependencies(obj)
        connected = [x for x in chain.values() if str(x.TypeId).startswith(('PartDesign::', 'Part::'))
                     and str(x.TypeId) not in (*FIXED, 'PartDesign::Body')
                     and not str(x.TypeId).startswith(REFERENCE)]
        custom = [x.Name for x in chain.values() if 'Python' in str(x.TypeId)]
        names = set(chain) | {obj.Name}
        available = [{'parameter': label, 'object': driver.Name, 'kind': kind, 'key': key,
                      'current_value': str(getattr(value, 'UserString', value))}
                     for driver, kind, key, value, label in controls if driver.Name in names]
        errors = [name for name in broken(doc) if name in names]
        mesh = str(obj.TypeId).startswith('Mesh::')
        category = ('linked_reference' if str(obj.TypeId) == 'App::Link' else 'mesh' if mesh else 'broken_dependencies' if errors else 'custom_feature'
                    if custom else 'native_history' if connected else 'fixed_shape')
        instructions = {
            'linked_reference': 'Linked component: the linked source document and supporting dependencies may be required. This report does not certify standalone portability.',
            'mesh': 'Imported mesh: original sketches and dimensions are absent. Direct mesh edits are possible; use a separate reconstruction for parametric controls.',
            'fixed_shape': 'Fixed shape: original dimension controls were not found. Direct shape edits may be possible; rebuilding native controls requires a separate reconstruction.',
            'broken_dependencies': 'Feature dependencies contain errors. Repair them on a separate revision before claiming this part is editable.',
            'custom_feature': 'Custom feature dependencies require compatible supporting code. Reopening a cached shape does not prove portable editing.',
            'native_history': 'Native construction history is present. Use the listed spreadsheet cells, sketch dimensions or feature properties. Only tested controls are verified.',
        }[category]
        parts.append({'name': obj.Name, 'label': str(obj.Label), 'type': str(obj.TypeId),
                      'visible': bool(getattr(getattr(obj, 'ViewObject', None), 'Visibility', getattr(obj, 'Visibility', True))),
                      'category': category, 'controls': available, 'native_features': [x.Name for x in connected],
                      'custom_dependencies': custom, 'errors': errors, 'verified_parameters': [],
                      'verification': 'NOT TESTED', 'instructions': instructions})
    counts = {kind: sum(p['category'] == kind for p in parts) for kind in
              ('native_history', 'mesh', 'fixed_shape', 'custom_feature', 'broken_dependencies', 'linked_reference')}
    return {'parts': parts, 'counts': counts,
            'summary': ', '.join(f'{n} {kind.replace("_", " ")}' for kind, n in counts.items() if n) or 'No model parts found',
            'limitation': 'File type and visible feature count alone do not prove editability. Untested controls are not verified.'}


def parameter_preflight(doc, object_name):
    matches = ([o for o in doc.Objects if o.Name == object_name] or
               [o for o in doc.Objects if str(o.Label) == object_name])
    if len(matches) != 1:
        raise ValueError('Select one exact part before changing its dimensions; the object name is missing or ambiguous.')
    obj = matches[0]
    report = inspect_parts(doc)
    part = next((p for p in report['parts'] if p['name'] == obj.Name), None)
    if part is not None and part['category'] in ('mesh', 'fixed_shape', 'broken_dependencies'):
        raise ValueError(f'{part["label"]}: {part["instructions"]} No dimension edit was started.')
    return report


def _geometry(doc):
    result = {}
    for obj in components(doc):
        if str(obj.TypeId).startswith('Mesh::'):
            points, facets = obj.Mesh.Topology
            values = [[[round(float(v), 8) for v in (p.x, p.y, p.z)] for p in points], facets]
            result[obj.Name] = hashlib.sha256(json.dumps(values).encode()).hexdigest()
        else:
            result[obj.Name] = shape_signature(obj)
        # Local mesh topology does not change when a component or its parent
        # assembly moves. Include the global transform in unchanged-part checks.
        placement = obj.getGlobalPlacement() if callable(getattr(obj, 'getGlobalPlacement', None)) else getattr(obj, 'Placement', None)
        if placement is not None:
            result[obj.Name] = (result[obj.Name], [round(float(v), 8) for v in placement.toMatrix().A])
    return result


def _valid(doc):
    if broken(doc):
        return False
    return all(o.Shape.isValid() for o in components(doc) if getattr(o, 'Shape', None) is not None and not o.Shape.isNull())


def preserve_presentation(source, output):
    """Keep the last GUI-saved view and its resources when a headless save omits them."""
    if not source or not Path(source).is_file():
        return 'No GUI-saved source presentation available; recipient view is not verified.'
    with zipfile.ZipFile(source) as original:
        if 'GuiDocument.xml' not in original.namelist():
            return 'Source has no GuiDocument.xml; recipient view is not verified.'
        info = original.getinfo('GuiDocument.xml')
        if info.file_size > 4 * 1024 * 1024:
            raise ValueError('Source presentation XML exceeds the supported bound.')
        xml = original.read('GuiDocument.xml')
        if b'<!DOCTYPE' in xml.upper():
            raise ValueError('Unsupported presentation XML declaration.')
        names = {'GuiDocument.xml'} | {x.get('file') for x in ET.fromstring(xml).iter() if x.get('file')}
        payload = {name: original.read(name) for name in names if name in original.namelist()}
    temporary = Path(str(output) + '.presentation.tmp')
    with zipfile.ZipFile(output) as current, zipfile.ZipFile(temporary, 'x', zipfile.ZIP_DEFLATED) as result:
        document = ET.fromstring(current.read('Document.xml'))
        geometry_files = {x.get('file') for x in document.iter() if x.get('file')}
        if (set(payload) - {'GuiDocument.xml'}) & (geometry_files | {'Document.xml'}):
            raise ValueError('Presentation resource conflicts with model geometry; output was not replaced.')
        for item in current.infolist():
            if item.filename not in payload:
                result.writestr(item, current.read(item.filename))
        for name, data in payload.items():
            result.writestr(name, data)
    temporary.replace(output)  # Newly created handoff file only; never the source.
    return 'Preserved last GUI-saved presentation and resources. Recipient native viewport not independently verified.'


def verify_handoff(doc, output, *, parameters=None, max_probes=12, progress=None):
    """Worker-only: save/reopen, change real controls, discard every trial, verify restoration.

    Output and both sidecars stay together; the hash binds evidence to the actual
    handed-over FCStd. Bounded sampling is disclosed, never promoted to all-controls success.
    """
    import FreeCAD
    from integrations.ai_master.native_preservation import snapshot, failures

    output = Path(output)
    say = progress or (lambda _message: None)
    source = Path(doc.FileName) if getattr(doc, 'FileName', '') else None
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest() if source and source.is_file() else None
    if output.exists():
        raise ValueError('Handoff output already exists; choose a new file rather than overwriting it.')
    parameters = list(parameters or [])
    if len(parameters) > 16 or any(not isinstance(x, str) for x in parameters):
        raise ValueError('Request at most sixteen exact parameter names.')
    initial = _geometry(doc)
    native = snapshot(doc)
    say('Saving and reopening the separate handoff copy')
    doc.saveAs(str(output))
    FreeCAD.closeDocument(doc.Name)

    def reopen():
        opened = FreeCAD.openDocument(str(output))
        for obj in opened.Objects:
            obj.touch()
        opened.recompute()
        return opened

    doc = reopen()
    report = inspect_parts(doc)
    report.update(roundtrip=_geometry(doc) == initial and not failures(native, snapshot(doc)),
                  valid_geometry=_valid(doc), probes=[], probe_limit=max_probes if not parameters else 16)
    candidates = {label: (driver.Name, kind, key) for driver, kind, key, value, label in drivers(doc)}
    missing = [p for p in parameters if p not in candidates]
    report['requested_parameters_missing'] = missing
    # Round-robin across parts instead of spending the whole budget on the first body.
    choices = parameters or list(dict.fromkeys(c['parameter'] for index in range(2)
                for part in report['parts'] if part['category'] == 'native_history'
                for c in part['controls'][index:index+1]))
    choices = choices[:report['probe_limit']]
    if report['roundtrip'] and report['valid_geometry'] and not missing:
        for label in choices:
            say('Testing and restoring dimension: ' + label)
            name, kind, key = candidates[label]
            affected = {p['name'] for p in report['parts'] if any(c['parameter'] == label for c in p['controls'])}
            trial = {'parameter': label, 'status': 'FAIL', 'changed_parts': []}
            try:
                obj = doc.getObject(name)
                if kind == 'cell':
                    alias = obj.getAlias(key)
                    value = getattr(obj, alias, obj.get(key))
                    obj.set(key, (value * 1.05).UserString if hasattr(value, 'UserString') else str(float(value) * 1.05))
                elif kind == 'constraint':
                    obj.setDatum(key, obj.getDatum(key) * 1.05)
                else:
                    setattr(obj, key, getattr(obj, key) * 1.05)
                for item in doc.Objects:
                    item.touch()
                doc.recompute()
                after = _geometry(doc)
                changed = {n for n in initial if after.get(n) != initial[n]}
                if changed and changed <= affected and set(after) == set(initial) and _valid(doc) and not failures(native, snapshot(doc)):
                    trial.update(status='PASS', changed_parts=sorted(changed))
                else:
                    trial['reason'] = 'No verified downstream change, invalid feature/shape, lost history or an unrelated part changed.'
            except Exception as error:
                trial['reason'] = str(error)
            finally:
                FreeCAD.closeDocument(doc.Name)  # Never save a trial or alter the sender's file.
                doc = reopen()
            restored = _geometry(doc) == initial and _valid(doc) and not failures(native, snapshot(doc))
            trial['defaults_restored'] = bool(restored)
            report['probes'].append(trial)
            if not restored:
                trial['status'] = 'FAIL'
                report['roundtrip'] = False
                break
    for part in report['parts']:
        part['verified_parameters'] = [t['parameter'] for t in report['probes'] if t['status'] == 'PASS'
                                      and t['defaults_restored'] and part['name'] in t['changed_parts']]
        attempted = [t for t in report['probes'] if any(c['parameter'] == t['parameter'] for c in part['controls'])]
        part['verification'] = ('FAILED' if not report['roundtrip'] or any(t['status'] != 'PASS' for t in attempted)
                                else 'PARTIALLY VERIFIED' if part['verified_parameters'] else 'NOT TESTED')
    report['all_controls_verified'] = False
    report['source_unchanged'] = (hashlib.sha256(source.read_bytes()).hexdigest() == source_hash
                                  if source_hash is not None else None)
    report['verification_status'] = ('VERIFICATION FAILED' if not report['roundtrip'] or not report['valid_geometry']
                                      or report['source_unchanged'] is False or missing or any(t['status'] != 'PASS' for t in report['probes'])
                                      else 'PARTIALLY VERIFIED' if report['probes'] else 'NOT TESTED')
    report['presentation'] = preserve_presentation(source, output)
    report['model_file'] = str(output)
    report['model_sha256'] = hashlib.sha256(output.read_bytes()).hexdigest()
    report_path = output.with_suffix('.editability.json')
    text_path = output.with_suffix('.editing.txt')
    report['report_file'] = str(report_path)
    report['instructions_file'] = str(text_path)
    say('Writing the file-bound editing report and recipient instructions')
    report_path.write_text(json.dumps(report, indent=2), encoding='utf8')
    text_path.write_text(plain_report(report), encoding='utf8')
    return doc, report


def plain_report(report):
    lines = ['CADWiz — editing and handoff report', report['summary'],
             'Only specifically tested controls are verified; this is not a guarantee for every edit.']
    if report.get('model_sha256'):
        lines += ['File: ' + report['model_file'], 'SHA256: ' + report['model_sha256'],
                  'Overall result: ' + report.get('verification_status', 'NOT TESTED'),
                  report.get('presentation', ''),
                  'Save/reopen: ' + ('PASS' if report['roundtrip'] else 'FAIL'),
                  'Requested parameters not found: ' + (', '.join(report.get('requested_parameters_missing', [])) or 'none')]
    for part in report['parts']:
        lines += ['', f'{part["label"]} [{part["name"]}]: {part["category"].replace("_", " ")} — {part["verification"]}',
                  part['instructions']]
        if part['errors']:
            lines.append('  Features requiring repair: ' + ', '.join(part['errors']))
        lines += [f'  {c["parameter"]}: open {c["object"]}; ' +
                  (f'edit spreadsheet cell {c["key"]}' if c['kind'] == 'cell' else
                   f'ask your assistant to edit this sketch dimension (zero-based constraint index {c["key"]})'
                   if c['kind'] == 'constraint' else f'edit property {c["key"]}') +
                  f' (current: {c["current_value"]})' +
                  (' — tested change and restoration passed' if c['parameter'] in part['verified_parameters'] else ' — not verified')
                  for c in part['controls']]
    lines += ['', 'Send the native FCStd together with this report. Saving a mesh in FCStd does not recreate missing history.',
              'Keep the original and test intended changes on a separate revision. STEP/STL exports do not carry the original feature tree.']
    return '\n'.join(lines) + '\n'
