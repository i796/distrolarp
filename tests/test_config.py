"""fastfetch config surgery: apply / re-apply / restore must be exact and leave comments alone."""
import json
import re
import subprocess

import pytest

from conftest import ds, needs_fastfetch


def module(text, mtype):
    sp = ds.find_module(text, mtype)
    assert sp, f"no {mtype} module"
    return text[sp[0]:sp[1]]


def fmt(obj):
    m = re.search(r'"format"\s*:\s*"((?:[^"\\]|\\.)*)"', obj)
    return json.loads(f'"{m.group(1)}"') if m else None


def test_roundtrip_is_byte_exact(ff):
    original = ff.load("boxed.jsonc")
    ff.apply(host="gentoo", kernel="7.0-gentoo", cpu="Fake CPU", gpus=[("GPU A", "drv")], ram="64 GiB")
    assert ff.config.read_text() != original
    assert ff.restore() == original


def test_comments_survive(ff):
    ff.load("boxed.jsonc")
    out = ff.apply(host="gentoo")
    assert out.startswith("// Boxed layout")
    assert "presets/*.jsonc */" in out


def test_second_apply_keeps_first_originals(ff):
    original = ff.load("boxed.jsonc")
    ff.apply(logo="Gentoo", host="gentoo", kernel="a")
    ff.apply(logo="Debian", name="Debian GNU/Linux", host="debian", kernel="b")
    assert ff.restore() == original


def test_logo_os_and_glyph(ff):
    ff.load("boxed.jsonc")
    out = ff.apply()
    assert ds.ff_current_logo(out) == "Gentoo"
    os_mod = module(out, "os")
    assert fmt(os_mod) == "Gentoo Linux"
    assert " OS" in os_mod
    assert '"padding": { "top": 1 }' in out, "unrelated logo keys must be kept"


def test_title_host_and_back(ff):
    ff.load("boxed.jsonc")
    assert fmt(module(ff.apply(host="gentoo"), "title")) == "{6} {7} {#title}gentoo{#}"
    assert fmt(module(ff.apply(host="debian"), "title")) == "{6} {7} {#title}debian{#}"
    assert fmt(module(ff.apply(host=""), "title")) == "{6} {7} {8}"


def test_kernel_and_cpu(ff):
    ff.load("boxed.jsonc")
    out = ff.apply(kernel="7.3.6-gentoo", cpu="AMD Ryzen 9 9950X3D @ 5.75 GHz")
    assert fmt(module(out, "kernel")) == "7.3.6-gentoo"
    assert fmt(module(out, "cpu")) == "AMD Ryzen 9 9950X3D @ 5.75 GHz"
    out = ff.apply(kernel="", cpu="")
    assert fmt(module(out, "kernel")) == "{2}"
    assert fmt(module(out, "cpu")) == "{1} @ {7}"


def lines_in(out, mtype):
    """(type, key, format) of every module object inside our clone markers for mtype, in order."""
    res = []
    for block in re.findall(r"/\*dl-%s:\d+\*/(.*?)/\*dl-%s-end\*/" % (mtype, mtype), out, re.S):
        for a, b in ds.scan_objects(block):
            obj = block[a:b]
            res.append((ds.get_prop(obj, "type"), ds.get_prop(obj, "key"), fmt(obj)))
    return res


def test_gpu_rows(ff):
    original = ff.load("boxed.jsonc")
    out = ff.apply(gpus=[("RTX 5090", "nvidia"), ("RX 9070 XT", "amdgpu")])
    assert lines_in(out, "gpu") == [
        ("custom", "  󰊴 GPU 1", "RTX 5090"), ("custom", "  󰊴 GPU 2", "RX 9070 XT"),
        ("custom", "   GPU Driver 1", "nvidia"), ("custom", "   GPU Driver 2", "amdgpu")]
    assert '"keyColor": "blue"' in out.split("/*dl-gpu:0*/")[1].split("/*dl-gpu-end*/")[0]
    out = ff.apply(gpus=[("S3 ViRGE/DX", "")])
    assert lines_in(out, "gpu") == [("custom", "  󰊴 GPU", "S3 ViRGE/DX"), ("gpu", "   GPU Driver", "{3}")]
    out = ff.apply(gpus=[("", "")])
    assert "/*dl-gpu" not in out
    assert ff.restore() == original


def test_displays(ff):
    original = ff.load("boxed.jsonc")
    out = ff.apply(displays=["3840x2160 @ 240Hz", "2560x1440 @ 165Hz"])
    assert lines_in(out, "display") == [("custom", "  󰍹 Display 1", "3840x2160 @ 240Hz"),
                                        ("custom", "  󰍹 Display 2", "2560x1440 @ 165Hz")]
    out = ff.apply(displays=["1024x768 @ 60Hz"])
    assert lines_in(out, "display") == [("custom", "  󰍹 Display", "1024x768 @ 60Hz")]
    out = ff.apply(displays=[])
    assert "/*dl-display" not in out
    assert ff.restore() == original


def test_packages(ff):
    original = ff.load("strings.jsonc").replace('"host",', '"host",\n        "packages",')
    ff.config.write_text(original)
    out = ff.apply(packages="1337 (emerge)")
    assert fmt(module(out, "packages")) == "1337 (emerge)"
    out = ff.apply(packages="")
    assert fmt(module(out, "packages")) is None
    assert ff.restore() == ds.prepare_config(original)


def test_packages_for():
    ds._PKG_COUNT = 1852
    try:
        assert ds.packages_for("Gentoo") == "1852 (emerge)"
        assert ds.packages_for("ubuntu_small") == "1852 (dpkg)"
        assert ds.packages_for("TempleOS") == ""
    finally:
        ds._PKG_COUNT = None


@pytest.mark.parametrize("ram,expect", [
    ("64 GiB", "command"), ("1 TiB", "command"), ("8,5 GB", "command"), ("4", "command"),
    ("lots", "format"), ("", None),
])
def test_ram(ff, ram, expect):
    original = ff.load("boxed.jsonc")
    out = ff.apply(ram=ram)
    mem = out[slice(*ds.find_mem_module(out))]
    if expect == "command":
        assert '"type": "command"' in mem and ds.MEM_MARK in mem
    elif expect == "format":
        assert '"type": "memory"' in mem and fmt(mem) == ram
    else:
        assert mem == module(original, "memory")
    assert ff.restore() == original


def test_ram_total_parsing():
    assert ds.ram_total_gib("64 GiB") == 64
    assert ds.ram_total_gib("1 TiB") == 1024
    assert ds.ram_total_gib("512 MiB") == 0.5
    assert ds.ram_total_gib("8,5") == 8.5
    assert ds.ram_total_gib("lots") is None
    assert ds.ram_total_gib("0") is None


def test_logo_string_form(ff):
    original = ff.load("logo-string.jsonc")
    out = ff.apply()
    assert ds.ff_current_logo(out) == "Gentoo"
    assert ff.restore() == original


def test_remove_key_positions():
    assert ds.remove_key('{ "a": 1, "width": 30 }', "width") == '{ "a": 1 }'
    assert ds.remove_key('{ "width": 30, "a": 1 }', "width") == '{ "a": 1 }'
    assert ds.remove_key('{ "a": 1 }', "width") == '{ "a": 1 }'


def test_image_logo_then_builtin_drops_size(ff):
    ff.load("boxed.jsonc")
    out = ff.apply(logo={"type": "kitty", "source": "/tmp/x.png", "width": 30, "height": 15})
    assert '"width": 30' in out and '"type": "kitty"' in out
    out = ff.apply(logo="Gentoo")
    logo = out[slice(*ds.find_logo_value(out))]
    assert '"width"' not in logo and '"height"' not in logo and '"type": "builtin"' in logo


def test_ansi_to_html():
    h = ds.ansi_to_html("\x1b[1;31mred\x1b[0m plain \x1b[38;2;1;2;3mrgb\x1b[38;5;196mx")
    assert "color:#" in h and "red</span>" in h and "#010203" in h and "plain" in h


@needs_fastfetch
@pytest.mark.parametrize("fixture", ["boxed.jsonc", "strings.jsonc", "logo-string.jsonc"])
def test_fastfetch_accepts_result(ff, fixture):
    ff.load(fixture)
    ff.apply(host="gentoo", kernel="7.0-gentoo", cpu="Fake CPU", gpus=[("GPU A", "a"), ("GPU B", "b")],
             ram="64 GiB", displays=["3840x2160 @ 240Hz", "1024x768 @ 60Hz"], packages="1337 (emerge)")
    r = subprocess.run(["fastfetch", "-c", str(ff.config), "--pipe", "true", "--logo", "none"],
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and not r.stderr.strip(), r.stderr
    out, cfg = r.stdout, ff.config.read_text()
    assert "Gentoo Linux" in out and "7.0-gentoo" in out and re.search(r"@ ?gentoo", out)
    if '"cpu"' in cfg:
        assert "Fake CPU" in out
    if '"gpu"' in cfg:
        assert "GPU A" in out and "GPU B" in out  # custom lines: printed even without a real GPU
    if ds.MEM_MARK in cfg:
        assert "/ 64.00 GiB" in out
    if "/*dl-display" in cfg:
        assert "3840x2160 @ 240Hz" in out and "1024x768 @ 60Hz" in out
    if '"packages"' in cfg:
        assert "1337 (emerge)" in out


@needs_fastfetch
def test_list_logos_parses():
    logos = ds.list_logos()
    flat = {n.lower() for names in logos for n in names}
    assert len(logos) > 100 and {"arch", "gentoo", "debian"} <= flat


def test_prepare_config_objectifies_only_touched_string_modules(ff):
    text = (ff.load("strings.jsonc"))
    out = ds.prepare_config(text)
    assert '{ "type": "os" }' in out and '{ "type": "memory" }' in out
    assert '"separator"' in out and '"break"' in out and '"host"' in out, "untouched modules stay strings"
    assert ds.prepare_config(out) == out, "idempotent"


def test_prepare_config_ignores_values_outside_modules():
    text = '{ "logo": { "source": "os" }, "display": { "key": { "type": "string" } }, "modules": ["os"] }'
    out = ds.prepare_config(text)
    assert '"source": "os"' in out and '"modules": [{ "type": "os" }]' in out


def test_strings_config_full_cycle(ff):
    original = ff.load("strings.jsonc")
    ff.apply(host="gentoo", kernel="k", cpu="c", gpus=[("g1", ""), ("g2", "")], ram="64 GiB")
    restored = ff.restore()
    assert restored == ds.prepare_config(original)


@pytest.mark.parametrize("text", [
    '{\n  "logo": { "source": "x" },\n  "modules": []\n}',
    '{\n  "modules": [],\n  "logo": { "source": "x" }\n}',
    '{ "logo": "arch", "modules": [] }',
])
def test_remove_logo_key(text):
    out = ds.remove_logo_key(text)
    assert '"logo"' not in out
    assert ds.find_modules_array(out)
    json.loads(re.sub(r",\s*([}\]])", r"\1", out))  # still valid JSON (modulo trailing commas)


def test_title_keeps_users_own_colour_text(ff):
    """A literal "{#title}demo{#}" in the user's format is theirs, not a hostname we put there."""
    text = ff.load("boxed.jsonc").replace('"{6} {7} {8}"', '"{#title}demo{#}{7}{8}"')
    ff.config.write_text(text)
    assert fmt(module(ff.apply(host="gentoo"), "title")) == "{#title}demo{#}{7}{#title}gentoo{#}"
    assert fmt(module(ff.apply(host="nixos"), "title")) == "{#title}demo{#}{7}{#title}nixos{#}"
    assert ff.restore() == text


def test_reads_pre_release_markers(ff):
    """Configs edited by pre-release builds (ds-gpu / #distro-switcher-mem) still restore cleanly."""
    original = ff.load("boxed.jsonc")
    out = ff.apply(gpus=[("A", "a"), ("B", "b")], ram="64 GiB")
    legacy = out.replace("dl-gpu", "ds-gpu").replace(ds.MEM_MARK, "#distro-switcher-mem")
    assert "dl-gpu" not in legacy and ds.MEM_MARK not in legacy
    ff.config.write_text(legacy)
    assert ds.find_mem_module(legacy)
    assert ff.restore() == original


def test_migrate_legacy(ff, monkeypatch):
    old = ds.STATE_DIR.parent / "distro-switcher"
    old.mkdir(parents=True)
    (old / "state.json").write_text("{}")
    ff.config.write_text("{}")
    ff.config.with_name("config.jsonc.distro-switcher.bak").write_text("{}")
    ds.migrate_legacy()
    assert (ds.STATE_DIR / "state.json").exists() and not old.exists()
    assert ff.config.with_name("config.jsonc.distrolarp.bak").exists()
