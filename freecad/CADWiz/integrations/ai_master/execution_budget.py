"""Bounded budgets derived from saved native pattern complexity, never AI activity claims."""
from pathlib import Path
import ast
import zipfile
import xml.etree.ElementTree as ET

MAX_SECONDS = 600.0
MAX_XML_BYTES = 10 * 1024 * 1024


def saved_pattern_instances(path):
    try:
        with zipfile.ZipFile(Path(path)) as archive:
            if archive.getinfo('Document.xml').file_size > MAX_XML_BYTES:
                return 0
            with archive.open('Document.xml') as stream:
                data = stream.read(MAX_XML_BYTES + 1)
        if len(data) > MAX_XML_BYTES or b'<!DOCTYPE' in data.upper():
            return 0
        root = ET.fromstring(data)
        total = 0
        for prop in root.iter('Property'):
            if prop.get('name') == 'Occurrences':
                for value in prop:
                    if value.tag in ('Integer', 'Unsigned'):
                        total += max(0, min(10000, int(value.get('value', '0'))))
        return total
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, ET.ParseError):
        return 0


def seconds_for(request, base=60):
    if request.get('time_limit_s') is not None:
        return max(1.0, min(MAX_SECONDS, float(request['time_limit_s'])))
    instances = saved_pattern_instances(request.get('source_path') or request.get('native_path', ''))
    script = request.get('script', '')
    if isinstance(script, str) and len(script) <= 200_000:
        try:
            planned = 0
            for node in ast.walk(ast.parse(script)):
                if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and type(node.value.value) is int:
                    if any(isinstance(target, ast.Attribute) and target.attr == 'Occurrences' for target in node.targets):
                        planned += max(0, min(10000, node.value.value))
            instances = max(instances, planned)
        except (SyntaxError, RecursionError, MemoryError):
            pass
    # Cost includes recompute, save/reopen and independent checks. An absolute
    # ceiling remains even when the worker is busy; progress cannot extend it.
    return min(MAX_SECONDS, max(float(base), 60.0 + .8 * instances))
