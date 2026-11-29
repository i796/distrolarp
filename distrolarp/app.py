"""Qt UI for DistroLarp."""
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QProcess, QSize, Qt, QTimer
from PySide6.QtGui import QFont, QFontDatabase, QIcon, QImageReader, QPixmap
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QPushButton, QSpinBox,
    QFrame, QScrollArea, QSplitter, QTabWidget, QTextEdit, QToolButton, QVBoxLayout, QWidget,
)

from . import core, i18n
from .i18n import tr

try:
    from . import ascii_art
except ImportError:  # Pillow missing: the converter is disabled, everything else works
    ascii_art = None

APP_NAME = "DistroLarp"
ICON_FILE = core.PKG_DIR / "data" / "distrolarp.svg"
IMAGE_MODES = [  # (label, fastfetch logo type); None = our converter
    ("ASCII art (converter, works in any terminal)", None),
    ("Image: kitty graphics protocol (kitty, Konsole, WezTerm, Ghostty)", "kitty"),
    ("Image: sixel (foot, Konsole, xterm -ti vt340, WezTerm)", "sixel"),
    ("chafa symbols (fastfetch draws them itself)", "chafa"),
]
STYLE_LABELS = {"ascii": "ASCII ( .:-=+*#%@)", "detailed": "ASCII, detailed (70 characters)",
                "blocks": "Half blocks ▀ (most detail, colour)", "braille": "Braille ⣿ (dots)"}
COLOR_LABELS = {"truecolor": "24-bit (exact colours)", "256": "256 colours", "none": "No colour"}


def mono_font():
    """A Nerd Font if one is installed (the icons in many configs need it), else the system monospace."""
    families = QFontDatabase.families()
    for pick in ("JetBrainsMono Nerd Font Mono", "JetBrainsMonoNL Nerd Font Mono"):
        if pick in families:
            f = QFont(pick)
            break
    else:
        nerd = [f for f in families if "Nerd Font Mono" in f]
        f = QFont(nerd[0]) if nerd else QFontDatabase.systemFont(QFontDatabase.FixedFont)
    f.setPointSize(10)
    f.setStyleHint(QFont.Monospace)
    return f


def image_size(path):
    sz = QImageReader(str(path)).size()
    return (sz.width(), sz.height()) if sz.isValid() and sz.width() > 0 else (1, 1)


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(QIcon.fromTheme("distrolarp", QIcon(str(ICON_FILE))))
        self.resize(1260, 980)
        self.proc = None
        self.root_proc = None
        self.preview_image = None
        self._default_cfg = None
        self.tmpcfg = Path(tempfile.gettempdir()) / f"distrolarp-preview-{os.getuid()}.jsonc"
        mono = mono_font()

        # ---------- left: distro list
        self.search = QLineEdit(placeholderText=tr("Search distros…"))
        self.search.setClearButtonEnabled(True)
        self.list = QListWidget()
        self.list.setUniformItemSizes(True)
        distro_tab = QWidget()
        lv = QVBoxLayout(distro_tab)
        lv.setContentsMargins(4, 4, 4, 4)
        lv.addWidget(self.search)
        lv.addWidget(self.list)

        # ---------- left: own pictures
        self.pics = QListWidget()
        self.pics.setViewMode(QListWidget.IconMode)
        self.pics.setIconSize(QSize(72, 72))
        self.pics.setGridSize(QSize(96, 104))
        self.pics.setResizeMode(QListWidget.Adjust)
        self.pics.setMovement(QListWidget.Static)
        self.pics.setWordWrap(True)
        btn_add_pic = QPushButton(QIcon.fromTheme("list-add"), tr("Add picture…"))
        btn_add_pic.clicked.connect(self.add_picture)
        self.btn_del_pic = QPushButton(QIcon.fromTheme("edit-delete"), tr("Delete"))
        self.btn_del_pic.clicked.connect(self.delete_picture)
        pic_btns = QHBoxLayout()
        pic_btns.addWidget(btn_add_pic)
        pic_btns.addWidget(self.btn_del_pic)

        self.pic_mode = QComboBox()
        for label, mode in IMAGE_MODES:
            self.pic_mode.addItem(tr(label), mode)
        if ascii_art is None:  # no Pillow: grey out the converter, default to kitty
            self.pic_mode.model().item(0).setEnabled(False)
            self.pic_mode.setCurrentIndex(1)
        self.pic_width = QSpinBox(minimum=8, maximum=160, value=38, suffix=tr(" chars"))
        self.art_style = QComboBox()
        for k, label in STYLE_LABELS.items():
            self.art_style.addItem(tr(label), k)
        self.art_color = QComboBox()
        for k, label in COLOR_LABELS.items():
            self.art_color.addItem(tr(label), k)
        self.art_invert = QCheckBox(tr("Invert brightness"))
        self.art_bright = QDoubleSpinBox(minimum=0.2, maximum=3.0, singleStep=0.1, value=1.0)
        self.art_contrast = QDoubleSpinBox(minimum=0.2, maximum=3.0, singleStep=0.1, value=1.0)
        pf = QFormLayout()
        pf.addRow(tr("Show as:"), self.pic_mode)
        pf.addRow(tr("Width:"), self.pic_width)
        self.art_rows = []
        for label, w in ((tr("Style:"), self.art_style), (tr("Colour:"), self.art_color),
                         (tr("Brightness:"), self.art_bright), (tr("Contrast:"), self.art_contrast),
                         ("", self.art_invert)):
            pf.addRow(label, w)
            self.art_rows.append(w)
        self.pic_hint = QLabel(wordWrap=True)
        self.pic_hint.setStyleSheet("color: gray")
        pic_tab = QWidget()
        pv = QVBoxLayout(pic_tab)
        pv.setContentsMargins(4, 4, 4, 4)
        pv.addLayout(pic_btns)
        pv.addWidget(self.pics, 1)
        pv.addLayout(pf)
        pv.addWidget(self.pic_hint)

        self.tabs = QTabWidget()
        self.tabs.addTab(distro_tab, tr("Distros"))
        self.tabs.addTab(pic_tab, tr("My pictures"))

        # ---------- right: preview
        self.preview = QTextEdit(readOnly=True)
        self.preview.setLineWrapMode(QTextEdit.NoWrap)
        self.preview.setFont(mono)
        self.preview.setStyleSheet(f"QTextEdit {{ background:{core.PREVIEW_BG}; color:{core.PREVIEW_FG}; "
                                   "border-radius:10px; padding:10px; }")

        # ---------- right: fields
        self.name = QLineEdit(maxLength=64)
        self.host = QLineEdit(maxLength=63, placeholderText=tr("empty = real hostname"))
        self.host.setToolTip(tr("What fastfetch prints after the “@” in the title line"))
        self.kernel = QLineEdit(maxLength=64, placeholderText=tr("empty = real kernel ({})").format(
            core.real_kernel_release()))
        self.kernel.setToolTip(tr("fastfetch only: the real kernel release (uname -r) can't be changed "
                                  "without rebuilding the kernel"))
        self.glyph = QLineEdit(maxLength=2)
        self.glyph.setFont(mono)
        self.glyph.setFixedWidth(60)
        self.glyph.setToolTip(tr("Nerd Font icon in front of “OS” (only if your config's OS key has one)"))
        form = QFormLayout()
        form.addRow(tr("Distro name:"), self.name)
        form.addRow(tr("Hostname:"), self.host)
        form.addRow(tr("Kernel:"), self.kernel)

        hw_tip = tr("fastfetch only: the system reads hardware from /proc and PCI, that can't be faked")

        def combo(presets, placeholder, tip=hw_tip):
            c = QComboBox()
            c.setEditable(True)
            c.addItems([""] + presets)
            c.setInsertPolicy(QComboBox.NoInsert)
            c.lineEdit().setPlaceholderText(placeholder)
            c.lineEdit().setMaxLength(96)
            c.setToolTip(tip)
            c.editTextChanged.connect(lambda: self.timer.start())
            return c

        self._combo = combo
        self.cpu = combo(core.CPU_PRESETS, tr("empty = real ({})").format(core.real_cpu_name()))
        form.addRow(tr("CPU:"), self.cpu)

        self.gpu_rows = []
        gpu_w = QWidget()
        self.gpu_layout = QVBoxLayout(gpu_w)
        self.gpu_layout.setContentsMargins(0, 0, 0, 0)
        self.gpu_layout.setSpacing(4)
        self.btn_add_gpu = QPushButton(QIcon.fromTheme("list-add"), tr("Add graphics card"))
        self.btn_add_gpu.setToolTip(tr("Several cards are shown as “GPU 1”, “GPU 2”…, like real fastfetch does"))
        self.btn_add_gpu.clicked.connect(lambda: (self.add_gpu_row(), self.timer.start()))
        add_line = QHBoxLayout()
        add_line.addWidget(self.btn_add_gpu)
        add_line.addStretch()
        self.gpu_layout.addLayout(add_line)
        self.add_gpu_row()
        form.addRow(tr("Graphics cards:"), gpu_w)

        self.display_rows = []
        disp_w = QWidget()
        self.display_layout = QVBoxLayout(disp_w)
        self.display_layout.setContentsMargins(0, 0, 0, 0)
        self.display_layout.setSpacing(4)
        self.btn_add_display = QPushButton(QIcon.fromTheme("list-add"), tr("Add monitor"))
        self.btn_add_display.clicked.connect(lambda: (self.add_display_row(), self.timer.start()))
        add_line = QHBoxLayout()
        add_line.addWidget(self.btn_add_display)
        add_line.addStretch()
        self.display_layout.addLayout(add_line)
        self.add_display_row()
        form.addRow(tr("Monitors:"), disp_w)
        self.packages = combo(core.PACKAGES_PRESETS, tr("empty = real"),
                              tr("fastfetch only. Filled in with your real package count and the picked "
                                 "distro's package manager, e.g. “1852 (emerge)”."))
        self.packages.setMinimumContentsLength(28)
        self.packages.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        form.addRow(tr("Packages:"), self.packages)
        self.ram = combo(core.RAM_PRESETS, tr("empty = real ({})").format(core.real_ram_text()),
                         tr("fastfetch only. A size (“64 GiB”, “1 TiB”) keeps used memory live and computes "
                            "the total and percentage from the fake size. Any other text is shown as is."))
        form.addRow(tr("Memory (total):"), self.ram)
        form.addRow(tr("OS line icon:"), self.glyph)

        # ---------- right: where to apply
        self.cb_ff = QCheckBox(tr("fastfetch: logo, OS, kernel, hardware, packages and hostname (no password)"))
        self.cb_ff.setChecked(True)
        self.cb_sys = QCheckBox(tr("Whole system: /etc/os-release and /etc/lsb-release (password)"))
        self.cb_sys.setToolTip(tr("Only NAME, PRETTY_NAME, LOGO, DISTRIB_ID and DISTRIB_DESCRIPTION change.\n"
                                  "ID stays as it is, so package managers and other tools keep working.\n"
                                  "The new name shows up in system settings, hostnamectl and so on."))
        self.cb_host = QCheckBox(tr("Real hostname: hostnamectl (password)"))
        self.cb_host.setToolTip(tr("Changes the actual hostname: shell prompt, KDE Connect, name on the network.\n"
                                   "“Restore system” puts the previous name back."))
        box = QGroupBox(tr("Apply to"))
        bv = QVBoxLayout(box)
        for w in (self.cb_ff, self.cb_sys, self.cb_host):
            bv.addWidget(w)

        self.btn_apply = QPushButton(QIcon.fromTheme("dialog-ok-apply"), tr("Apply"))
        self.btn_apply.setDefault(True)
        self.btn_rff = QPushButton(QIcon.fromTheme("edit-undo"), tr("Restore fastfetch"))
        self.btn_rsys = QPushButton(QIcon.fromTheme("edit-undo"), tr("Restore system"))
        self.lang = QComboBox()
        for code, label in i18n.LANGUAGES.items():
            self.lang.addItem(label, code)
        self.lang.setCurrentIndex(max(0, self.lang.findData(i18n.current())))
        self.lang.setToolTip(tr("Language (restarts the window)"))
        self.lang.currentIndexChanged.connect(self.change_language)
        btns = QHBoxLayout()
        btns.addWidget(self.btn_rff)
        btns.addWidget(self.btn_rsys)
        btns.addStretch()
        btns.addWidget(self.lang)
        btns.addWidget(self.btn_apply)

        self.status = QLabel(textFormat=Qt.RichText, wordWrap=True)

        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        # the form scrolls when there are many card/monitor rows, so the preview keeps its size
        fields_w = QWidget()
        fl = QVBoxLayout(fields_w)
        fl.setContentsMargins(0, 0, 4, 0)
        fl.addLayout(form)
        fl.addStretch()
        scroll = QScrollArea(widgetResizable=True, frameShape=QFrame.NoFrame)
        scroll.setWidget(fields_w)
        self.preview.setMinimumHeight(360)
        rv.addWidget(self.preview, 1)
        rv.addWidget(scroll, 1)
        rv.addWidget(box)
        rv.addLayout(btns)
        rv.addWidget(self.status)

        split = QSplitter()
        split.addWidget(self.tabs)
        split.addWidget(right)
        split.setStretchFactor(1, 1)
        split.setSizes([330, 930])
        split.setContentsMargins(10, 10, 10, 10)
        self.setCentralWidget(split)

        self.timer = QTimer(singleShot=True, interval=200, timeout=self.render_preview)
        self.search.textChanged.connect(self.filter)
        self.list.currentItemChanged.connect(self.on_select)
        for w in (self.name, self.glyph, self.host, self.kernel):
            w.textEdited.connect(lambda *_: self.timer.start())
        for sig in (self.pic_mode.currentIndexChanged, self.pic_width.valueChanged,
                    self.art_style.currentIndexChanged, self.art_color.currentIndexChanged,
                    self.art_invert.toggled, self.art_bright.valueChanged, self.art_contrast.valueChanged,
                    self.pics.currentItemChanged):
            sig.connect(self.on_pic_options)
        self.tabs.currentChanged.connect(lambda _: self.on_pic_options())
        self.btn_apply.clicked.connect(self.apply)
        self.btn_rff.clicked.connect(self.restore_ff)
        self.btn_rsys.clicked.connect(self.restore_sys)

        self.populate()
        self.refresh_status()

    # ------------------------------------------------------------------ data
    def base_config(self):
        """The user's config, or (before the first apply) fastfetch's default, for previews."""
        if core.FF_CONFIG.exists():
            return core.prepare_config(core.FF_CONFIG.read_text())
        if self._default_cfg is None:
            tmp = Path(tempfile.gettempdir()) / f"distrolarp-default-{os.getuid()}.jsonc"
            tmp.unlink(missing_ok=True)
            try:
                subprocess.run(["fastfetch", "--gen-config", str(tmp)], capture_output=True, timeout=20,
                               stdin=subprocess.DEVNULL)
            except (OSError, subprocess.SubprocessError):
                pass
            self._default_cfg = tmp.read_text() if tmp.exists() else '{ "modules": ["title", "os", "kernel"] }'
            tmp.unlink(missing_ok=True)
        return core.prepare_config(self._default_cfg)

    def load_pictures(self, select=None):
        self.pics.blockSignals(True)
        self.pics.clear()
        core.LOGO_DIR.mkdir(parents=True, exist_ok=True)
        exts = core.IMAGE_EXTS | core.TEXT_EXTS
        files = sorted(f for f in core.LOGO_DIR.iterdir() if f.is_file() and f.suffix.lower() in exts)
        chosen = None
        for f in files:
            is_img = f.suffix.lower() in core.IMAGE_EXTS
            it = QListWidgetItem(f.stem if is_img else f.name)
            it.setData(Qt.UserRole, str(f))
            it.setToolTip(str(f))
            pm = QPixmap(str(f)) if is_img else QPixmap()
            if not pm.isNull():
                it.setIcon(QIcon(pm.scaled(72, 72, Qt.KeepAspectRatio, Qt.SmoothTransformation)))
            else:
                it.setIcon(QIcon.fromTheme("image-x-generic" if is_img else "text-plain"))
            self.pics.addItem(it)
            if select and Path(select) == f:
                chosen = it
        self.pics.blockSignals(False)
        self.pics.setCurrentItem(chosen or self.pics.item(0))

    def populate(self):
        ctype, csrc = core.ff_current_logo_spec(self.base_config())
        builtin = ctype in ("builtin", "small", "auto")
        self.load_pictures(select=None if builtin else csrc)
        modes = [m for _, m in IMAGE_MODES]
        if ctype in modes and ctype:
            self.pic_mode.setCurrentIndex(modes.index(ctype))
        cur = csrc.lower() if builtin else ""
        select = None
        for names in core.list_logos():
            it = QListWidgetItem(names[0])
            it.setData(Qt.UserRole, names[0])
            it.setData(Qt.UserRole + 1, [n.lower() for n in names])
            if len(names) > 1:
                it.setToolTip(tr("Also: {}").format(", ".join(names[1:])))
            self.list.addItem(it)
            if cur and cur in (n.lower() for n in names):
                select = it
        if not shutil.which("fastfetch"):
            QMessageBox.critical(self, APP_NAME, tr("fastfetch was not found. Install it first."))
        elif not self.list.count():
            ver = core.fastfetch_version()
            QMessageBox.warning(self, APP_NAME, tr("Could not read the logo list from fastfetch {}.").format(
                ".".join(map(str, ver)) if ver else "?"))
        else:
            ver = core.fastfetch_version()
            if ver and ver < core.MIN_FASTFETCH:
                QMessageBox.warning(self, APP_NAME, tr("fastfetch {} is older than {}; some lines may not "
                                                       "look right.").format(".".join(map(str, ver)),
                                                                             ".".join(map(str, core.MIN_FASTFETCH))))
        self.list.setCurrentItem(select or self.list.item(0))
        if select:
            self.list.scrollToItem(select, QListWidget.PositionAtCenter)
        if not builtin:
            self.tabs.setCurrentIndex(1)
        self.on_pic_options()

    def filter(self, q):
        q = q.lower().strip()
        best, best_rank = None, 9
        for i in range(self.list.count()):
            it = self.list.item(i)
            names = it.data(Qt.UserRole + 1)
            hit = any(q in n for n in names)
            it.setHidden(not hit)
            if not hit:
                continue
            # exact name/alias > name starts with q > alias starts with q > substring
            rank = 0 if q in names else 1 if names[0].startswith(q) else 2 if any(
                n.startswith(q) for n in names) else 3
            if rank < best_rank:
                best, best_rank = it, rank
        if best and q and self.list.currentItem() is not best:
            self.list.setCurrentItem(best)
            self.list.scrollToItem(best)

    def logo(self):
        it = self.list.currentItem()
        return it.data(Qt.UserRole) if it else "linux"

    def using_picture(self):
        return self.tabs.currentIndex() == 1 and self.pics.currentItem() is not None

    def picture_path(self):
        it = self.pics.currentItem()
        return Path(it.data(Qt.UserRole)) if it else None

    def art_params(self):
        return dict(width=self.pic_width.value(), style=self.art_style.currentData(),
                    color=self.art_color.currentData(), invert=self.art_invert.isChecked(),
                    brightness=self.art_bright.value(), contrast=self.art_contrast.value())

    def logo_spec(self, for_apply=False):
        """What goes into the config's "logo" block. In converter mode the art is written to a file:
        a cache file for the preview, ~/.config/fastfetch/logo/<name>.<style>.txt on apply."""
        if not self.using_picture():
            return {"type": "builtin", "source": self.logo()}
        path = self.picture_path()
        if path.suffix.lower() in core.TEXT_EXTS:
            return {"type": "file-raw", "source": str(path)}
        mode = self.pic_mode.currentData()
        if mode or ascii_art is None:
            iw, ih = image_size(path)
            w = self.pic_width.value()
            return {"type": mode or "kitty", "source": str(path), "width": w,
                    "height": max(1, round(w * ih / iw / 2))}
        art = ascii_art.convert(path, **self.art_params())
        if for_apply:
            out = core.LOGO_DIR / f"{path.stem}.{self.art_style.currentData()}.txt"
        else:
            core.CACHE_DIR.mkdir(parents=True, exist_ok=True)
            out = core.CACHE_DIR / "preview-art.txt"
        out.write_text(art)
        return {"type": "file-raw", "source": str(out)}

    def on_pic_options(self, *_):
        path = self.picture_path() if self.pics.count() else None
        is_text = bool(path and path.suffix.lower() in core.TEXT_EXTS)
        conv = self.pic_mode.currentData() is None
        self.pic_mode.setEnabled(not is_text)
        self.pic_width.setEnabled(not is_text)
        for w in self.art_rows:
            w.setEnabled(conv and not is_text)
        self.btn_del_pic.setEnabled(path is not None)
        if path is None:
            hint = tr("Add a picture (PNG, JPG, WebP…). It is copied to {}.").format(core.LOGO_DIR)
        elif is_text:
            hint = tr("Ready-made text art, printed as is (file-raw).")
        elif conv:
            hint = tr("The picture becomes coloured text that works in any terminal. On Apply the art is "
                      "saved next to it as logo/<name>.<style>.txt")
        else:
            hint = tr("The terminal draws the real picture. If yours shows nothing, pick sixel, chafa or "
                      "ASCII art. The preview shows the picture itself.")
        if ascii_art is None:
            hint += " " + tr("(The ASCII converter needs Pillow: python-pillow / python3-pil.)")
        self.pic_hint.setText(hint)
        self.timer.start()

    def add_picture(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, tr("Choose a picture"), str(Path.home() / "Pictures"),
            tr("Images") + " (*.png *.jpg *.jpeg *.webp *.gif *.bmp *.ico *.tif *.tiff);;"
            + tr("Text art") + " (*.txt *.ans);;" + tr("All files") + " (*)")
        last = None
        core.LOGO_DIR.mkdir(parents=True, exist_ok=True)
        for f in map(Path, files):
            dst = core.LOGO_DIR / f.name
            n = 1
            while dst.exists() and dst.resolve() != f.resolve():
                dst = core.LOGO_DIR / f"{f.stem}-{n}{f.suffix}"
                n += 1
            if dst.resolve() != f.resolve():
                shutil.copy2(f, dst)
            last = dst
        if last:
            self.load_pictures(select=last)
            self.tabs.setCurrentIndex(1)

    def delete_picture(self):
        path = self.picture_path()
        if not path:
            return
        if core.FF_CONFIG.exists() and core.ff_current_logo_spec(core.FF_CONFIG.read_text())[1] == str(path):
            QMessageBox.warning(self, APP_NAME, tr("{} is the current fastfetch logo. Pick another logo "
                                                   "first.").format(path.name))
            return
        msg = tr("Delete {} from {}?").format(path.name, core.LOGO_DIR)
        if QMessageBox.question(self, APP_NAME, msg) == QMessageBox.Yes:
            path.unlink(missing_ok=True)
            self.load_pictures()

    def on_select(self, cur, _prev):
        if not cur:
            return
        self.name.setText(core.pretty_for(cur.text()))
        self.glyph.setText(core.glyph_for(cur.text()))
        self.host.setText(core.hostname_for(cur.text()))
        self.kernel.setText(core.kernel_for(cur.text()))
        self.packages.setCurrentText(core.packages_for(cur.text()))
        self.timer.start()

    def refresh_status(self):
        txt = core.FF_CONFIG.read_text() if core.FF_CONFIG.exists() else ""
        osr = core.read_os_release()
        spoof = (core.SYS_STATE / "current").exists()
        sys_txt = html.escape(osr.get("PRETTY_NAME", "?"))
        if spoof:
            real = core.read_os_release(core.SYS_STATE / "os-release.content").get("PRETTY_NAME", "?")
            sys_txt += " <span style='color:gray'>" + tr("(really {})").format(html.escape(real)) + "</span>"
        host = html.escape(core.current_hostname())
        try:
            real_host = (core.SYS_STATE / "hostname.orig").read_text().split()[0]
            host += " <span style='color:gray'>" + tr("(was {})").format(html.escape(real_host)) + "</span>"
        except (OSError, IndexError):
            pass
        logo = Path(core.ff_current_logo(txt)).name if txt else tr("default")
        self.status.setText(f"<b>{tr('Now')}</b> fastfetch: {html.escape(logo)} &nbsp;·&nbsp; "
                            f"{tr('system')}: {sys_txt} &nbsp;·&nbsp; {tr('host')}: {host}")
        self.btn_rff.setEnabled("logo" in core.load_state())
        self.btn_rsys.setEnabled(spoof or (core.SYS_STATE / "hostname.orig").exists())

    # ------------------------------------------------------------------ preview
    def fields(self, strict=False):
        """Current values; with strict=False invalid ones are blanked (preview), strict validates (apply)."""
        def ok(rx, v):
            return v if not v or rx.match(v) else ("\0" if strict else "")
        cpu, gpus, ram = self.hw_values()
        displays = [c.currentText().strip() for _, c, _ in self.display_rows]
        return dict(
            displays=[ok(core.HW_RE, d) for d in displays],
            packages=ok(core.HW_RE, self.packages.currentText().strip()),
            name=self.name.text().strip(),
            host=ok(core.HOST_RE, self.host.text().strip()),
            kernel=ok(core.KERNEL_RE, self.kernel.text().strip()),
            cpu=ok(core.HW_RE, cpu),
            gpus=[(ok(core.HW_RE, n), ok(core.HW_RE, d)) for n, d in gpus],
            ram=ok(core.HW_RE, ram),
        )

    def render_preview(self):
        try:
            spec = self.logo_spec()
        except Exception as e:  # unreadable image etc.
            self.preview.setPlainText(tr("Could not open the picture: {}").format(e))
            return
        self.preview_image = spec if spec["type"] in ("kitty", "sixel", "chafa") else None
        f = self.fields()
        self.tmpcfg.write_text(core.ff_apply(self.base_config(), spec, f["name"], self.glyph.text(), f["host"],
                                             f["kernel"], f["cpu"], f["gpus"], f["ram"], f["displays"],
                                             f["packages"]))
        args = ["-c", str(self.tmpcfg), "--pipe", "false"]
        if self.preview_image:
            args += ["--logo", "none"]
        if self.proc and self.proc.state() != QProcess.NotRunning:
            self.proc.kill()
            self.proc.waitForFinished(500)
        p = QProcess(self)
        env = p.processEnvironment().systemEnvironment()
        env.insert("COLUMNS", "160")
        p.setProcessEnvironment(env)
        p.finished.connect(lambda *_: self.show_output(p))
        self.proc = p
        p.start("fastfetch", args)

    def show_output(self, p):
        if p is not self.proc:
            return
        data = bytes(p.readAllStandardOutput()).decode("utf-8", "replace")
        info = f'<pre style="color:{core.PREVIEW_FG}">{core.ansi_to_html(data)}</pre>'
        spec = self.preview_image
        if spec:
            cw = self.preview.fontMetrics().horizontalAdvance("M")
            img = f'<img src="{html.escape(Path(spec["source"]).as_uri())}" width="{spec["width"] * cw}">'
            info = (f'<table><tr><td valign="top">{img}</td><td width="24"></td>'
                    f'<td valign="top">{info}</td></tr></table>')
        self.preview.setHtml(info)

    # ------------------------------------------------------------------ actions
    def apply(self):
        f = self.fields(strict=True)
        problems = []
        if not core.NAME_RE.match(f["name"]):
            problems.append(tr("Distro name: up to 64 characters: Latin letters, digits, space and . _ + ( ) / : , ! & -"))
        if f["host"] == "\0":
            problems.append(tr("Hostname: up to 63 characters: Latin letters, digits and “-” (not first or last)"))
        if f["kernel"] == "\0":
            problems.append(tr("Kernel: up to 64 characters: Latin letters, digits, space and . _ + ~ # : ( ) -"))
        if ("\0" in (f["cpu"], f["ram"], f["packages"]) or "\0" in f["displays"]
                or any("\0" in pair for pair in f["gpus"])):
            problems.append(tr("Hardware and package fields: up to 96 characters, no { }"))
        if self.cb_host.isChecked() and not f["host"]:
            problems.append(tr("Type a hostname or untick “Real hostname”"))
        if problems:
            QMessageBox.warning(self, APP_NAME, "\n".join(problems))
            return
        if self.cb_ff.isChecked():
            core.ensure_config()
            text = core.prepare_config(core.FF_CONFIG.read_text())
            core.save_original(text)
            spec = self.logo_spec(for_apply=True)
            core.FF_CONFIG.write_text(core.ff_apply(text, spec, f["name"], self.glyph.text(), f["host"],
                                                    f["kernel"], f["cpu"], f["gpus"], f["ram"], f["displays"],
                                                    f["packages"]))
            if self.using_picture() and spec["type"] == "file-raw" and Path(spec["source"]) != self.picture_path():
                self.load_pictures(select=self.picture_path())  # the new art file shows up in the gallery
        if self.cb_sys.isChecked() or self.cb_host.isChecked():
            self.run_root(["apply",
                           f["name"] if self.cb_sys.isChecked() else "-",
                           self.sys_logo_icon() if self.cb_sys.isChecked() else "-",
                           f["host"] if self.cb_host.isChecked() else "-"])
        self.refresh_status()

    def add_gpu_row(self):
        if len(self.gpu_rows) >= 8:
            return
        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 0, 0, 0)
        name = self._combo(core.GPU_PRESETS, tr("empty = real graphics card"))
        drv = self._combo(core.DRIVER_PRESETS, tr("driver: empty = real"))
        rm = QToolButton(icon=QIcon.fromTheme("list-remove"), toolTip=tr("Remove this card"))
        if rm.icon().isNull():
            rm.setText("−")
        h.addWidget(name, 3)
        h.addWidget(drv, 1)
        h.addWidget(rm)
        entry = (row, name, drv, rm)
        rm.clicked.connect(lambda: self.remove_gpu_row(entry))
        self.gpu_rows.append(entry)
        self.gpu_layout.insertWidget(len(self.gpu_rows) - 1, row)
        self.update_gpu_buttons()

    def remove_gpu_row(self, entry):
        if len(self.gpu_rows) <= 1:
            return
        self.gpu_rows.remove(entry)
        entry[0].hide()
        entry[0].deleteLater()
        self.update_gpu_buttons()
        self.timer.start()

    def update_gpu_buttons(self):
        for *_, rm in self.gpu_rows:
            rm.setEnabled(len(self.gpu_rows) > 1)
        self.btn_add_gpu.setEnabled(len(self.gpu_rows) < 8)

    def add_display_row(self):
        if len(self.display_rows) >= 8:
            return
        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 0, 0, 0)
        c = self._combo(core.DISPLAY_PRESETS, tr("empty = real monitor"))
        rm = QToolButton(icon=QIcon.fromTheme("list-remove"), toolTip=tr("Remove this monitor"))
        if rm.icon().isNull():
            rm.setText("−")
        h.addWidget(c, 1)
        h.addWidget(rm)
        entry = (row, c, rm)
        rm.clicked.connect(lambda: self.remove_display_row(entry))
        self.display_rows.append(entry)
        self.display_layout.insertWidget(len(self.display_rows) - 1, row)
        self.update_display_buttons()

    def remove_display_row(self, entry):
        if len(self.display_rows) <= 1:
            return
        self.display_rows.remove(entry)
        entry[0].hide()
        entry[0].deleteLater()
        self.update_display_buttons()
        self.timer.start()

    def update_display_buttons(self):
        for *_, rm in self.display_rows:
            rm.setEnabled(len(self.display_rows) > 1)
        self.btn_add_display.setEnabled(len(self.display_rows) < 8)

    def hw_values(self):
        """(cpu, [(gpu, driver), ...], ram)"""
        gpus = [(n.currentText().strip(), d.currentText().strip()) for _, n, d, _ in self.gpu_rows]
        return self.cpu.currentText().strip(), gpus, self.ram.currentText().strip()

    def sys_logo_icon(self):
        if not self.using_picture():
            b = core.base_id(self.logo())
            for cand in (f"{b}-logo", f"distributor-logo-{b}", f"{b}linux-logo", b):
                if re.fullmatch(r"[A-Za-z0-9._-]+", cand) and QIcon.hasThemeIcon(cand):
                    return cand
        spoofed = (core.SYS_STATE / "current").exists()
        orig = core.read_os_release(core.SYS_STATE / "os-release.content" if spoofed else "/etc/os-release")
        logo = orig.get("LOGO", "linux")
        return logo if re.fullmatch(r"[A-Za-z0-9._-]+", logo) else "linux"

    def restore_ff(self):
        text = core.ff_restore(core.FF_CONFIG.read_text()) if core.FF_CONFIG.exists() else None
        if text is not None:
            core.FF_CONFIG.write_text(text)
            core.STATE_FILE.unlink(missing_ok=True)
        self.refresh_status()
        self.timer.start()

    def restore_sys(self):
        self.run_root(["restore"])

    # ------------------------------------------------------------------ root helper
    def root_command(self, args):
        """argv for pkexec. Prefer a distro-packaged helper; else (re)install the bundled one first."""
        try:
            packaged = self.packaged_helper_ok()
        except OSError:
            packaged = False
        if packaged:
            return ["pkexec", str(core.PACKAGED_HELPER)] + args
        has_pacman = Path("/etc/pacman.d").is_dir()
        try:
            current = core.HELPER_DST.read_bytes() == core.HELPER_SRC.read_bytes() and (
                not has_pacman or core.HOOK_DST.exists())
        except OSError:
            current = False
        if current:
            return ["pkexec", str(core.HELPER_DST)] + args
        # first use / after an update: copy the bundled helper (and, on pacman systems, its hook) in place
        script = ('install -Dm755 "$1" "$3" && { [ ! -d /etc/pacman.d ] || install -Dm644 "$2" "$4"; } '
                  '&& shift 4 && exec "%s" "$@"' % core.HELPER_DST)
        return ["pkexec", "/bin/sh", "-c", script, "sh", str(core.HELPER_SRC), str(core.HOOK_SRC),
                str(core.HELPER_DST), str(core.HOOK_DST)] + args

    @staticmethod
    def packaged_helper_ok():
        st = core.PACKAGED_HELPER.stat()
        return st.st_uid == 0 and not (st.st_mode & 0o022)

    def run_root(self, args):
        if not shutil.which("pkexec"):
            QMessageBox.critical(self, APP_NAME, tr("pkexec (polkit) is needed for system-wide changes."))
            return
        if self.root_proc and self.root_proc.state() != QProcess.NotRunning:
            return
        cmd = self.root_command(args)
        p = QProcess(self)
        p.finished.connect(lambda code, _status: self.root_done(p, code))
        self.root_proc = p
        self.setEnabled(False)  # the polkit dialog is up; the window stays responsive but locked
        p.start(cmd[0], cmd[1:])

    def root_done(self, p, code):
        self.setEnabled(True)
        err = bytes(p.readAllStandardError()).decode("utf-8", "replace").strip()
        if code not in (0, 126):  # 126 = the user dismissed the polkit dialog
            QMessageBox.critical(self, APP_NAME, err or tr("Error ({})").format(code))
        self.refresh_status()
        self.timer.start()

    def change_language(self):
        code = self.lang.currentData()
        if code == i18n.current():
            return
        core.save_settings(language=code)
        env = dict(os.environ)
        env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(core.PKG_DIR.parent), env.get("PYTHONPATH")]))
        os.execve(sys.executable, [sys.executable, "-m", "distrolarp"] + sys.argv[1:], env)

    def closeEvent(self, e):
        self.tmpcfg.unlink(missing_ok=True)
        super().closeEvent(e)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(core.__version__)
    app.setDesktopFileName("distrolarp")
    core.migrate_legacy()
    i18n.setup(core.load_settings().get("language"))
    w = Window()
    w.show()
    sys.exit(app.exec())
