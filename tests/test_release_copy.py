# SPDX-License-Identifier: LGPL-2.1-or-later
"""Current 1.0 product guidance must not retain obsolete test-product labels."""
from pathlib import Path
import ast
import re

ROOT = Path(__file__).resolve().parents[1]


def test_current_product_guides_identify_one_release_without_obsolete_beta_claims():
    for name in ['README.md', 'SECURITY.md', 'freecad/CADWiz/docs/KNOWN-LIMITATIONS.md', 'docs/RELEASE-NOTES-1.0.0.md',
                 'docs/BETA-GEARBOX-EXERCISE.md', 'freecad/CADWiz/docs/BETA-GEARBOX-EXERCISE.md']:
        text = (ROOT / name).read_text(encoding='utf-8')
        assert '1.0' in text, name
        assert not re.search(r'CADWiz is a beta|beta trial|test build|early beta|during the beta|reproducible beta|Beta_Herringbone|v0\.5\.0-beta', text, re.I), name
    limits = (ROOT / 'freecad/CADWiz/docs/KNOWN-LIMITATIONS.md').read_text()
    assert 'unsigned installer' in limits and 'closed, cancelled or disconnected' in limits


def test_active_ui_and_installer_strings_do_not_call_one_zero_a_test_build():
    folders = [ROOT / 'freecad/CADWiz/integrations/cadwiz_plugin', ROOT / 'scripts']
    for folder in folders:
        files = folder.glob('*.py')
        for path in files:
            tree = ast.parse(path.read_text(encoding='utf-8'))
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    assert not re.search(r'CADWiz is a beta|this beta installer|uncertified test beta|Free AIWiz beta trial', node.value, re.I), str(path)
