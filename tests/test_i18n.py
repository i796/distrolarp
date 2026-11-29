import ast
import re
from pathlib import Path

from distrolarp import i18n

PKG = Path(__file__).resolve().parent.parent / "distrolarp"


def tr_literals():
    src = (PKG / "app.py").read_text()
    tree = ast.parse(src)
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "tr" and node.args:
            if isinstance(node.args[0], ast.Constant):
                found.add(node.args[0].value)
    # labels translated through variables
    for name in ("IMAGE_MODES", "STYLE_LABELS", "COLOR_LABELS"):
        node = next(n for n in tree.body if isinstance(n, ast.Assign) and n.targets[0].id == name)
        value = ast.literal_eval(node.value)
        labels = value.values() if isinstance(value, dict) else [label for label, _ in value]
        found.update(labels)
    return found


def test_every_string_has_russian():
    missing = sorted(s for s in tr_literals() if s not in i18n.RU)
    assert not missing, missing


def test_no_stale_russian_entries():
    stale = sorted(set(i18n.RU) - tr_literals())
    assert not stale, stale


def test_placeholders_match():
    for en, ru in i18n.RU.items():
        assert en.count("{}") == ru.count("{}"), en


def test_no_cyrillic_outside_translations():
    for f in PKG.rglob("*.py"):
        if f.name == "i18n.py":
            continue
        assert not re.search("[А-Яа-яЁё]", f.read_text()), f


def test_language_detection(monkeypatch):
    monkeypatch.delenv("DISTROLARP_LANG", raising=False)
    monkeypatch.setenv("LANG", "ru_RU.UTF-8")
    monkeypatch.delenv("LC_ALL", raising=False)
    monkeypatch.delenv("LC_MESSAGES", raising=False)
    assert i18n.setup() == "ru" and i18n.tr("Apply") == "Применить"
    assert i18n.setup("en") == "en" and i18n.tr("Apply") == "Apply"
    assert i18n.setup("de") == "en"
