"""Packaging regressions: a fresh clone must contain its runtime-facing assets."""
import ast
import json
from pathlib import Path
import re

from pi.visibot_speech_cache import PromptCache

ROOT = Path(__file__).resolve().parents[1]


def test_mini_program_pages_and_declared_images_exist():
    base = ROOT / 'miniprogram'
    app = json.loads((base / 'app.json').read_text())
    assert app['window']['navigationBarTitleText'] == '防空营长'
    for page in app['pages']:
        for suffix in ['.js', '.json', '.wxml']:
            assert (base / (page + suffix)).is_file(), page + suffix
    for tab in app['tabBar']['list']:
        for key in ['iconPath', 'selectedIconPath']:
            assert (base / tab[key]).is_file(), tab[key]
    for page in base.rglob('*.wxml'):
        for src in re.findall(r'src="(/assets/[^"]+)"', page.read_text()):
            assert (base / src.lstrip('/')).is_file(), src


def test_shipped_prompt_bundle_is_complete_and_authentic():
    manifest = PromptCache.validate_bundle(ROOT / 'assets/prompts/tide-wake-20261201-v6')
    assert len(manifest['prompts']) == 76


def test_documentation_links_resolve_in_the_standalone_tree():
    for doc in ROOT.rglob('*.md'):
        if any(part.startswith('.') for part in doc.relative_to(ROOT).parts):
            continue
        for link in re.findall(r'\]\(([^)]+)\)', doc.read_text()):
            if '://' in link or link.startswith('#'):
                continue
            assert (doc.parent / link.split('#')[0]).exists(), (str(doc.relative_to(ROOT)), link)


def test_runtime_has_no_import_from_the_old_business_package():
    for folder in ['server', 'pi', 'scripts']:
        for path in (ROOT / folder).glob('*.py'):
            for node in ast.walk(ast.parse(path.read_text())):
                modules = ([node.module] if isinstance(node, ast.ImportFrom) else
                           [n.name for n in node.names] if isinstance(node, ast.Import) else [])
                assert not any(m and (m == 'english_class' or m.startswith('english_class.')) for m in modules), path
