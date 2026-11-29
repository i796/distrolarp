#!/usr/bin/env python3
"""Render the README screenshots and GIFs offscreen.

Nothing from the machine running this ends up in the images: the fastfetch config is a demo
config with a literal user name, every hardware field is filled with fake values, and the
"real ..." helpers (shown in placeholders and the status line) are stubbed.

    python3 scripts/capture_docs.py [outdir]      (needs ffmpeg for the GIFs)
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs"
WORK = Path(tempfile.mkdtemp(prefix="ds-capture-"))
os.environ.update(QT_QPA_PLATFORM="offscreen", XDG_CONFIG_HOME=str(WORK / "config"),
                  XDG_CACHE_HOME=str(WORK / "cache"), DISTROLARP_LANG="en")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

# ---- sandbox config + demo pictures
cfg_dir = WORK / "config" / "fastfetch"
(cfg_dir / "logo").mkdir(parents=True)
demo = (ROOT / "examples" / "boxed.jsonc").read_text().replace('"{6}{7}{8}"', '"{#title}demo{#}{7}{8}"')
(cfg_dir / "config.jsonc").write_text(demo)
import demo_images  # noqa: E402

demo_images.penguin().save(cfg_dir / "logo" / "penguin.png")
demo_images.planet().save(cfg_dir / "logo" / "planet.png")
demo_images.sunset().save(cfg_dir / "logo" / "sunset.png")
demo_images.heart().save(cfg_dir / "logo" / "pixel-heart.png")

from distrolarp import app as dsapp, core, i18n  # noqa: E402


def real_tokens():
    """Values from this machine that must never appear in a frame."""
    import getpass
    import json as _json
    toks = {core.real_cpu_name(), core.real_ram_text(), core.real_kernel_release(), getpass.getuser()}
    cfg = WORK / "probe.jsonc"
    cfg.write_text(_json.dumps({"logo": {"type": "none"}, "modules": [
        {"type": "cpu", "key": "x", "format": "{name}"}, {"type": "gpu", "key": "x", "format": "{name}"},
        {"type": "gpu", "key": "x", "format": "{driver}"}, {"type": "memory", "key": "x", "format": "{total}"},
        {"type": "host", "key": "x", "format": "{name}"}, {"type": "chassis", "key": "x", "format": "{vendor}"},
        {"type": "display", "key": "x", "format": "{name}"}, {"type": "display", "key": "x"},
        {"type": "packages", "key": "x"}]}))
    try:
        out = subprocess.run(["fastfetch", "--pipe", "true", "-c", str(cfg)], capture_output=True, text=True,
                             timeout=30).stdout
        for line in out.splitlines():
            if ":" in line:
                val = line.split(":", 1)[1].strip()
                toks.add(val)
                toks |= {part.strip() for part in val.split(",")}  # "32 (flatpak), 1779 (pacman)" pieces
    except (OSError, subprocess.SubprocessError):
        pass
    toks.add(str(core.real_package_count()))
    toks = {t.strip() for t in toks if t and len(t.strip()) >= 4}
    host = core.current_hostname()
    if host and host not in ("archlinux", "localhost"):
        toks.add(host)  # short hostnames too (but not the stub we display ourselves)
    return sorted(toks)


REAL = real_tokens()
_real_read = core.read_os_release
core.read_os_release = lambda path="/etc/os-release": (
    {"PRETTY_NAME": "Arch Linux", "LOGO": "archlinux-logo"} if str(path) == "/etc/os-release" else _real_read(path))
core.current_hostname = lambda: "archlinux"
core.real_cpu_name = lambda: "Generic x86-64 CPU"
core.real_ram_text = lambda: "16.00 GiB"
core.real_kernel_release = lambda: "6.17.9-arch1-1"
core.real_package_count = lambda: 1524
_real_pkgs_for = core.packages_for
# distros without a known package manager leave the field empty (= real line); never show that here
core.packages_for = lambda name: _real_pkgs_for(name) or "1524 (dpkg)"
core.SYS_STATE = WORK / "no-system-state"

from PySide6.QtGui import QColor, QFont, QIcon, QPalette  # noqa: E402
from PySide6.QtWidgets import QApplication, QFrame, QLabel, QTextEdit, QVBoxLayout  # noqa: E402

app = QApplication(sys.argv)
if "Breeze" in __import__("PySide6.QtWidgets", fromlist=["QStyleFactory"]).QStyleFactory.keys():
    app.setStyle("Breeze")
QIcon.setThemeName("breeze-dark")
pal = QPalette()
for role, col in {QPalette.Window: "#202326", QPalette.WindowText: "#fcfcfc", QPalette.Base: "#141618",
                  QPalette.AlternateBase: "#1d1f22", QPalette.Text: "#fcfcfc", QPalette.Button: "#292c30",
                  QPalette.ButtonText: "#fcfcfc", QPalette.Highlight: "#3daee9",
                  QPalette.HighlightedText: "#fcfcfc", QPalette.ToolTipBase: "#292c30",
                  QPalette.ToolTipText: "#fcfcfc", QPalette.PlaceholderText: "#8a8f95"}.items():
    pal.setColor(role, QColor(col))
pal.setColor(QPalette.Disabled, QPalette.Text, QColor("#6e7175"))
pal.setColor(QPalette.Disabled, QPalette.WindowText, QColor("#6e7175"))
pal.setColor(QPalette.Disabled, QPalette.ButtonText, QColor("#6e7175"))
app.setPalette(pal)
app.setFont(QFont("Noto Sans", 10))


def visible_text(w):
    from PySide6.QtWidgets import QComboBox, QLabel, QLineEdit
    parts = [w.preview.toPlainText()]
    for le in w.findChildren(QLineEdit):
        parts += [le.text(), le.placeholderText()]
    for cb in w.findChildren(QComboBox):
        parts.append(cb.currentText())
    for lb in w.findChildren(QLabel):
        parts.append(lb.text())
    return "\n".join(parts)


def assert_clean(w):
    text = visible_text(w)
    leaks = [t for t in REAL if t in text]
    if leaks:
        raise SystemExit(f"refusing to capture, real values visible: {leaks}")


def settle(w):
    """Render the preview synchronously and let Qt paint it."""
    w.timer.stop()
    w.render_preview()
    if w.proc:
        w.proc.waitForFinished(10000)
    for _ in range(5):
        app.processEvents()


class Frames:
    def __init__(self, name):
        self.dir = WORK / "frames" / name
        self.dir.mkdir(parents=True)
        self.n = 0

    def snap(self, w, hold=1):
        assert_clean(w)
        img = w.grab()
        for _ in range(hold):
            img.save(str(self.dir / f"{self.n:04d}.png"))
            self.n += 1


def gif(frames, out, fps=8, width=960):
    pal_ = frames.dir / "palette.png"
    src = ["-framerate", str(fps), "-i", str(frames.dir / "%04d.png")]
    scale = f"scale={width}:-1:flags=lanczos"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *src, "-vf", f"{scale},palettegen=stats_mode=diff",
                    str(pal_)], check=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *src, "-i", str(pal_), "-lavfi",
                    f"{scale}[x];[x][1:v]paletteuse=dither=sierra2_4a:diff_mode=rectangle", str(out)], check=True)


def fill_hardware(w, gpus=(("NVIDIA GeForce RTX 4090", "nvidia"),), cpu="AMD Ryzen 9 9950X3D @ 5.75 GHz",
                  ram="64 GiB", displays=("3840x2160 @ 240Hz [External]",)):
    w.cpu.setCurrentText(cpu)
    while len(w.display_rows) > len(displays):
        w.remove_display_row(w.display_rows[-1])
    while len(w.display_rows) < len(displays):
        w.add_display_row()
    for (_, c, _), d in zip(w.display_rows, displays):
        c.setCurrentText(d)
    while len(w.gpu_rows) < len(gpus):
        w.add_gpu_row()
    for (_, n, d, _), (gn, gd) in zip(w.gpu_rows, gpus):
        n.setCurrentText(gn)
        d.setCurrentText(gd)
    w.ram.setCurrentText(ram)


def type_into(w, frames, widget, text, hold_end=10):
    widget.clear()
    for i in range(1, len(text) + 1):
        widget.setText(text[:i])
        settle(w)
        frames.snap(w)
    frames.snap(w, hold_end)


def terminal_card(html, title):
    """A plain dark 'terminal' frame around rendered fastfetch output (offscreen render, not a live terminal)."""
    frame = QFrame()
    frame.setStyleSheet("QFrame { background:#16181c; border-radius:12px; }")
    lay = QVBoxLayout(frame)
    lay.setContentsMargins(0, 0, 0, 0)
    bar = QLabel(f"  ●  ●  ●     {title}")
    bar.setStyleSheet("background:#24272d; color:#9aa0ad; padding:8px; border-top-left-radius:12px;"
                      "border-top-right-radius:12px; font-family:'Noto Sans';")
    te = QTextEdit(readOnly=True)
    te.setFont(dsapp.mono_font())
    te.setStyleSheet("QTextEdit { background:#16181c; color:#e6e6e6; border:none; padding:10px; }")
    te.setHtml(html)
    lay.addWidget(bar)
    lay.addWidget(te)
    frame.resize(980, 520)
    frame.show()
    app.processEvents()
    return frame


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    i18n.setup("en")
    w = dsapp.Window()
    w.resize(1280, 1010)
    w.show()
    app.processEvents()

    # 1) main screenshot: Gentoo + fake hardware with two GPUs
    w.search.setText("gentoo")
    fill_hardware(w, gpus=(("NVIDIA GeForce RTX 5090", "nvidia"), ("NVIDIA GeForce RTX 5090", "nvidia")))
    settle(w)
    assert_clean(w)
    w.grab().save(str(OUT / "screenshot-main.png"))

    # 2) GIF: switching distros by typing in the search box
    fr = Frames("distros")
    fill_hardware(w)
    for q in ("gentoo", "debian", "nixos", "void", "arch"):
        type_into(w, fr, w.search, q)
    gif(fr, OUT / "demo-distros.gif", fps=7)

    # 3) GIF: hardware fields
    fr = Frames("hardware")
    w.search.setText("fedora")
    while len(w.gpu_rows) > 1:
        w.remove_gpu_row(w.gpu_rows[-1])
    fill_hardware(w, gpus=(("S3 ViRGE/DX", "s3virge"),), cpu="Intel(R) Pentium(R) 4 @ 3.00 GHz", ram="512 MiB",
                  displays=("1024x768 @ 60Hz [External]",))
    settle(w)
    fr.snap(w, 8)
    w.cpu.setCurrentText("AMD Ryzen Threadripper PRO 7995WX @ 5.14 GHz")
    settle(w)
    fr.snap(w, 6)
    w.gpu_rows[0][1].setCurrentText("NVIDIA H100 80GB HBM3")
    w.gpu_rows[0][2].setCurrentText("nvidia")
    settle(w)
    fr.snap(w, 6)
    for _ in range(2):
        w.add_gpu_row()
        w.gpu_rows[-1][1].setCurrentText("NVIDIA H100 80GB HBM3")
        w.gpu_rows[-1][2].setCurrentText("nvidia")
        settle(w)
        fr.snap(w, 6)
    w.display_rows[0][1].setCurrentText("7680x4320 @ 120Hz [External]")
    settle(w)
    fr.snap(w, 6)
    w.add_display_row()
    w.display_rows[-1][1].setCurrentText("5120x1440 @ 240Hz [External]")
    settle(w)
    fr.snap(w, 6)
    for ram in ("128 GiB", "1 TiB"):
        w.ram.setCurrentText(ram)
        settle(w)
        fr.snap(w, 7)
    gif(fr, OUT / "demo-hardware.gif", fps=5)

    # 4) pictures tab: converter styles, then a picture through the kitty protocol
    fill_hardware(w)
    while len(w.gpu_rows) > 1:
        w.remove_gpu_row(w.gpu_rows[-1])
    w.search.setText("arch")
    w.tabs.setCurrentIndex(1)
    fr = Frames("pictures")
    for pic in ("penguin", "planet", "sunset"):
        for i in range(w.pics.count()):
            if w.pics.item(i).text() == pic:
                w.pics.setCurrentRow(i)
        w.pic_mode.setCurrentIndex(0)
        for style_i in range(w.art_style.count()):
            w.art_style.setCurrentIndex(style_i)
            settle(w)
            fr.snap(w, 6)
    w.pic_mode.setCurrentIndex(1)
    settle(w)
    fr.snap(w, 10)
    gif(fr, OUT / "demo-pictures.gif", fps=4)

    # 5) terminal renders of the result (real fastfetch output, drawn offscreen)
    cards = []
    for q, pic in (("gentoo", None), ("debian", None), ("nixos", None), (None, "penguin")):
        if q:
            w.tabs.setCurrentIndex(0)
            w.search.setText(q)
        else:
            w.tabs.setCurrentIndex(1)
            for i in range(w.pics.count()):
                if w.pics.item(i).text() == pic:
                    w.pics.setCurrentRow(i)
            w.pic_mode.setCurrentIndex(0)
            w.art_style.setCurrentIndex(2)
            w.pic_width.setValue(30)
            w.name.setText("Penguin OS")
            w.host.setText("penguin")
        settle(w)
        assert_clean(w)
        card = terminal_card(w.preview.toHtml(), "fastfetch")
        path = WORK / f"card-{q or pic}.png"
        card.grab().save(str(path))
        cards.append(path)
        card.close()
    from PIL import Image
    ims = [Image.open(p) for p in cards]
    cw, ch = ims[0].size
    sheet = Image.new("RGBA", (cw * 2 + 30, ch * 2 + 30), (0, 0, 0, 0))
    for k, im in enumerate(ims):
        sheet.paste(im, ((k % 2) * (cw + 30), (k // 2) * (ch + 30)))
    sheet.save(OUT / "results.png")

    # 6) Russian UI
    w.close()
    i18n.setup("ru")
    w = dsapp.Window()
    w.resize(1280, 1010)
    w.show()
    w.search.setText("gentoo")
    fill_hardware(w)
    settle(w)
    assert_clean(w)
    w.grab().save(str(OUT / "screenshot-ru.png"))
    w.close()
    print("written to", OUT)
    shutil.rmtree(WORK, ignore_errors=True)


if __name__ == "__main__":
    main()
