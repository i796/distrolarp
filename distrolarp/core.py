"""Everything that isn't UI: presets, fastfetch config surgery, state, ANSI→HTML.

No Qt imports here, so the test suite runs without a display.
"""
import html
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

__version__ = "0.1.0"
MIN_FASTFETCH = (2, 15, 0)  # {#title} colour placeholders in format strings

PKG_DIR = Path(__file__).resolve().parent
HELPER_SRC = PKG_DIR / "helper" / "distrolarp-helper"
HOOK_SRC = PKG_DIR / "helper" / "zz-distrolarp.hook"
# A distro package ships the helper root-owned here (and its own pacman hook); preferred when present.
PACKAGED_HELPER = Path("/usr/lib/distrolarp/distrolarp-helper")
# Otherwise the app installs its bundled copy here on first use (one pkexec prompt).
HELPER_DST = Path("/usr/local/libexec/distrolarp-helper")
HOOK_DST = Path("/etc/pacman.d/hooks/zz-distrolarp.hook")
SYS_STATE = Path("/etc/distrolarp")


def _xdg(var, default):
    v = os.environ.get(var)
    return Path(v) if v and os.path.isabs(v) else Path.home() / default


FF_CONFIG = _xdg("XDG_CONFIG_HOME", ".config") / "fastfetch" / "config.jsonc"
STATE_DIR = _xdg("XDG_CONFIG_HOME", ".config") / "distrolarp"
STATE_FILE = STATE_DIR / "state.json"
SETTINGS_FILE = STATE_DIR / "settings.json"
LOGO_DIR = FF_CONFIG.parent / "logo"
CACHE_DIR = _xdg("XDG_CACHE_HOME", ".cache") / "distrolarp"
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".icon", ".tif", ".tiff", ".ico"}
TEXT_EXTS = {".txt", ".ans", ".ascii"}

NAME_RE = re.compile(r"^[A-Za-z0-9 ._+()/:,!&-]{1,64}$")  # must match the helper's valid_name
KERNEL_RE = re.compile(r"^[A-Za-z0-9 ._+~#:()-]{1,64}$")  # no { } — fastfetch would treat them as placeholders
HW_RE = re.compile(r'^[^{}\x00-\x1f]{1,96}$')  # cpu / gpu / driver text; { } would be fastfetch placeholders
HOST_RE = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")  # helper's valid_host

# Nerd Font (nf-linux-*) glyphs for the OS key icon
GLYPHS = {
    "alpine": "", "aosc": "", "macos": "", "apple": "", "arch": "",
    "centos": "", "coreos": "", "debian": "", "devuan": "",
    "elementary": "", "fedora": "", "freebsd": "", "gentoo": "",
    "mint": "", "linuxmint": "", "mageia": "", "mandriva": "",
    "manjaro": "", "nixos": "", "opensuse": "", "raspbian": "",
    "redhat": "", "rhel": "", "sabayon": "", "slackware": "",
    "ubuntu": "", "artix": "", "deepin": "", "endeavouros": "",
    "endeavour": "", "guix": "", "kali": "", "openbsd": "",
    "parrot": "", "pop": "", "popos": "", "rocky": "", "solus": "",
    "void": "", "zorin": "", "windows": "", "blackarch": "",
    "cachyos": "", "garuda": "", "archcraft": "", "kubuntu": "",
    "xubuntu": "", "lubuntu": "", "tux": "",
}

PRETTY = {
    "arch": "Arch Linux", "gentoo": "Gentoo Linux", "debian": "Debian GNU/Linux", "ubuntu": "Ubuntu",
    "fedora": "Fedora Linux", "nixos": "NixOS", "void": "Void Linux", "manjaro": "Manjaro Linux",
    "mint": "Linux Mint", "linuxmint": "Linux Mint", "opensuse": "openSUSE",
    "opensuse-tumbleweed": "openSUSE Tumbleweed", "opensuse-leap": "openSUSE Leap",
    "endeavouros": "EndeavourOS", "endeavour": "EndeavourOS", "alpine": "Alpine Linux",
    "artix": "Artix Linux", "slackware": "Slackware", "kali": "Kali GNU/Linux", "freebsd": "FreeBSD",
    "openbsd": "OpenBSD", "macos": "macOS", "windows": "Windows", "cachyos": "CachyOS",
    "blackarch": "BlackArch Linux", "bedrock": "Bedrock Linux", "pop": "Pop!_OS", "popos": "Pop!_OS",
    "garuda": "Garuda Linux", "zorin": "Zorin OS", "elementary": "elementary OS",
    "centos": "CentOS Linux", "rocky": "Rocky Linux", "almalinux": "AlmaLinux", "redhat": "Red Hat Enterprise Linux",
    "rhel": "Red Hat Enterprise Linux", "kubuntu": "Kubuntu", "xubuntu": "Xubuntu", "lubuntu": "Lubuntu",
    "parrot": "Parrot Security", "solus": "Solus", "deepin": "Deepin", "mx": "MX Linux",
    "nobara": "Nobara Linux", "bazzite": "Bazzite", "chimera": "Chimera Linux", "guix": "Guix System",
    "templeos": "TempleOS", "android": "Android", "steamos": "SteamOS", "archcraft": "Archcraft",
    "omarchy": "Omarchy", "crux": "CRUX", "funtoo": "Funtoo Linux", "puppy": "Puppy Linux",
}

PALETTE = ["#232627", "#ed1515", "#11d116", "#f67400", "#1d99f3", "#9b59b6", "#1abc9c", "#fcfcfc",
           "#7f8c8d", "#c0392b", "#1cdc9a", "#fdbc4b", "#3daee9", "#8e44ad", "#16a085", "#ffffff"]
PREVIEW_BG, PREVIEW_FG = "#16181c", "#e6e6e6"


# ---------------------------------------------------------------- helpers

def base_id(name: str) -> str:
    s = name.lower().strip()
    s = re.sub(r"(_small|_old\d*|_old|_icon)+$", "", s)
    s = re.sub(r"\d+$", "", s)
    return s.replace(" ", "").replace("!", "").replace("_", "")


def pretty_for(name: str) -> str:
    b = base_id(name)
    if b in PRETTY:
        return PRETTY[b]
    clean = re.sub(r"(_small|_old\d*|_old)+$", "", name).replace("_", " ")
    clean = re.sub(r"[^A-Za-z0-9 ._+()/:,!&-]", "", clean).strip()
    return clean or "Linux"


def hostname_for(name: str) -> str:
    b = base_id(name)
    if b == "arch":
        return "archlinux"
    h = re.sub(r"[^a-z0-9-]", "", b).strip("-")[:63].strip("-")
    return h or "linux"


# kernel release suffixes in each distro's style; "{v}" = real upstream version (e.g. 7.3.6)
KERNEL_STYLE = {
    "arch": "{v}-arch1-1", "blackarch": "{v}-arch1-1", "endeavouros": "{v}-arch1-1", "endeavour": "{v}-arch1-1",
    "archcraft": "{v}-arch1-1", "omarchy": "{v}-arch1-1", "artix": "{v}-artix1-1", "manjaro": "{v}-1-MANJARO",
    "garuda": "{v}-zen1-1-zen", "gentoo": "{v}-gentoo", "funtoo": "{v}-gentoo", "debian": "{v}-amd64",
    "kali": "{v}+kali-amd64", "parrot": "{v}-amd64", "mx": "{v}-amd64", "devuan": "{v}-amd64",
    "ubuntu": "{v}-generic", "kubuntu": "{v}-generic", "xubuntu": "{v}-generic", "lubuntu": "{v}-generic",
    "mint": "{v}-generic", "linuxmint": "{v}-generic", "pop": "{v}-76060306-generic", "popos": "{v}-76060306-generic",
    "zorin": "{v}-generic", "elementary": "{v}-generic", "fedora": "{v}-200.fc43.x86_64",
    "nobara": "{v}-200.nobara.fc43.x86_64", "bazzite": "{v}-ba01.fc43.x86_64", "centos": "{v}-el10.x86_64",
    "rocky": "{v}-el10.x86_64", "almalinux": "{v}-el10.x86_64", "redhat": "{v}-el10.x86_64", "rhel": "{v}-el10.x86_64",
    "opensuse": "{v}-1-default", "opensuse-tumbleweed": "{v}-1-default", "opensuse-leap": "{v}-150700.1-default",
    "alpine": "{v}-0-lts", "void": "{v}_1", "nixos": "{v}", "guix": "{v}-gnu", "slackware": "{v}",
    "solus": "{v}-1.current", "chimera": "{v}-0-generic", "cachyos": "{v}-1-cachyos", "steamos": "{v}-valve1-1-neptune",
    "bedrock": "{v}", "crux": "{v}",
    "macos": "Darwin 25.0.0", "freebsd": "15.0-RELEASE", "openbsd": "7.8", "windows": "WIN32_NT 10.0.26200",
}


CPU_PRESETS = [
    "AMD Ryzen 9 9950X3D @ 5.75 GHz", "AMD Ryzen 7 9800X3D @ 5.27 GHz", "AMD Ryzen 9 7950X @ 5.88 GHz",
    "AMD Ryzen 5 7600X @ 5.45 GHz", "AMD Ryzen Threadripper PRO 7995WX @ 5.14 GHz",
    "Intel(R) Core(TM) Ultra 9 285K @ 5.70 GHz", "13th Gen Intel(R) Core(TM) i9-13900K @ 5.80 GHz",
    "12th Gen Intel(R) Core(TM) i5-12400F @ 4.40 GHz", "Intel(R) Xeon(R) w9-3595X @ 4.80 GHz",
    "Apple M4 Max @ 4.51 GHz", "Apple M3 Pro @ 4.05 GHz", "Intel(R) Pentium(R) 4 @ 3.00 GHz",
]
GPU_PRESETS = [
    "NVIDIA GeForce RTX 5090", "NVIDIA GeForce RTX 4090", "NVIDIA GeForce RTX 4060",
    "NVIDIA GeForce GTX 1080 Ti", "AMD Radeon RX 9070 XT", "AMD Radeon RX 7900 XTX",
    "Intel Arc B580", "Apple M4 Max (40-core)", "NVIDIA H100 80GB HBM3", "S3 ViRGE/DX",
]
RAM_PRESETS = ["8 GiB", "16 GiB", "32 GiB", "64 GiB", "128 GiB", "256 GiB", "512 GiB", "1 TiB", "2 TiB"]
RAM_RE = re.compile(r"^\s*(\d+(?:[.,]\d+)?)\s*(MiB|MB|GiB|GB|TiB|TB|M|G|T)?\s*$", re.I)
MEM_MARK = "#distrolarp-mem"
LEGACY_MEM_MARKS = ("#distro-switcher-mem",)  # written by pre-release builds (then called Distro Switcher)
DISPLAY_PRESETS = [
    "3840x2160 @ 240Hz [External]", "2560x1440 @ 165Hz [External]", "1920x1080 @ 60Hz [External]",
    "5120x1440 @ 240Hz [External]", "7680x4320 @ 120Hz [External]", "3440x1440 @ 175Hz [External]",
    "3456x2234 @ 120Hz [Built-in]", "2880x1800 @ 120Hz [Built-in]", "1024x768 @ 60Hz [External]",
]
PACKAGES_PRESETS = ["1337 (emerge)", "42069 (nix-system)", "1 (pacman)", "9001 (dpkg), 12 (snap)",
                    "2718 (rpm), 31 (flatpak)", "420 (xbps)"]
# package manager each distro would show in the Packages line
PKG_MANAGER = {
    "arch": "pacman", "blackarch": "pacman", "manjaro": "pacman", "endeavouros": "pacman", "endeavour": "pacman",
    "garuda": "pacman", "artix": "pacman", "archcraft": "pacman", "cachyos": "pacman", "omarchy": "pacman",
    "steamos": "pacman", "gentoo": "emerge", "funtoo": "emerge", "debian": "dpkg", "ubuntu": "dpkg",
    "kubuntu": "dpkg", "xubuntu": "dpkg", "lubuntu": "dpkg", "mint": "dpkg", "linuxmint": "dpkg", "pop": "dpkg",
    "popos": "dpkg", "zorin": "dpkg", "elementary": "dpkg", "kali": "dpkg", "parrot": "dpkg", "mx": "dpkg",
    "devuan": "dpkg", "deepin": "dpkg", "raspbian": "dpkg", "fedora": "rpm", "nobara": "rpm", "bazzite": "rpm",
    "centos": "rpm", "rocky": "rpm", "almalinux": "rpm", "redhat": "rpm", "rhel": "rpm", "opensuse": "rpm",
    "opensuse-tumbleweed": "rpm", "opensuse-leap": "rpm", "mageia": "rpm", "nixos": "nix-system",
    "void": "xbps", "alpine": "apk", "chimera": "apk", "solus": "eopkg", "guix": "guix-system",
    "slackware": "pkgtool", "crux": "pkgutils", "freebsd": "pkg", "openbsd": "pkg_info", "macos": "brew",
    "windows": "scoop",
}
DRIVER_PRESETS = ["nvidia", "nvidia-open", "nouveau", "amdgpu", "xe", "i915", "apple-gpu"]


def ram_total_gib(text):
    """'64 GiB' / '64' / '1 TiB' -> 64.0 / 64.0 / 1024.0; None if it isn't a plain size."""
    m = RAM_RE.match(text or "")
    if not m:
        return None
    v = float(m.group(1).replace(",", "."))
    unit = (m.group(2) or "G").upper()[0]
    v = v / 1024 if unit == "M" else v * 1024 if unit == "T" else v
    return v if 0 < v < 1 << 20 else None


def ram_command(total_gib):
    """Shell for a fastfetch command module: real used memory, fake total, percent against the fake total,
    printed exactly like fastfetch's own memory line (same colours for the percentage)."""
    return ("awk -v T=%s '/^MemTotal:/{t=$2}/^MemAvailable:/{a=$2}END{u=(t-a)/1048576;p=int(u/T*100+0.5);"
            "c=(p<50)?\"92\":(p<80)?\"93\":\"91\";if(T>=1024){tv=T/1024;tu=\"TiB\"}else{tv=T;tu=\"GiB\"};"
            "printf \"%%.2f GiB / %%.2f %%s (\\033[%%sm%%d%%%%\\033[m)\",u,tv,tu,c,p}' /proc/meminfo %s"
            % (repr(total_gib), MEM_MARK))


def real_cpu_name():
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return "?"


def real_ram_text():
    try:
        kb = int(re.search(r"MemTotal:\s+(\d+)", Path("/proc/meminfo").read_text()).group(1))
        return f"{kb / 1048576:.2f} GiB"
    except (OSError, AttributeError):
        return "?"


_PKG_COUNT = None


def real_package_count():
    """Total number of installed packages as fastfetch counts them (cached; 0 if unknown)."""
    global _PKG_COUNT
    if _PKG_COUNT is None:
        _PKG_COUNT = 0
        try:
            import tempfile
            with tempfile.NamedTemporaryFile("w", suffix=".jsonc", delete=False) as f:
                json.dump({"logo": {"type": "none"}, "modules": [{"type": "packages", "key": "P", "format": "{all}"}]}, f)
            out = subprocess.run(["fastfetch", "-c", f.name, "--pipe", "true"], capture_output=True, text=True,
                                 timeout=30).stdout
            os.unlink(f.name)
            m = re.search(r"(\d+)", out)
            _PKG_COUNT = int(m.group(1)) if m else 0
        except (OSError, subprocess.SubprocessError):
            pass
    return _PKG_COUNT


def packages_for(name: str) -> str:
    """'1852 (emerge)': the real package total, credited to the picked distro's package manager."""
    b = base_id(name)
    mgr = PKG_MANAGER.get(b) or PKG_MANAGER.get(b.split("-")[0])
    n = real_package_count()
    return f"{n} ({mgr})" if mgr and n else ""


def real_kernel_release():
    return os.uname().release


def real_kernel_version():
    rel = real_kernel_release()
    m = re.match(r"\d+\.\d+(\.\d+)?", rel)
    return m.group(0) if m else rel


def kernel_for(name: str) -> str:
    b = base_id(name)
    style = KERNEL_STYLE.get(b) or KERNEL_STYLE.get(b.split("-")[0]) or "{v}"
    return style.format(v=real_kernel_version())


def current_hostname():
    try:
        return Path("/etc/hostname").read_text().split()[0]
    except (OSError, IndexError):
        return os.uname().nodename


def glyph_for(name: str) -> str:
    b = base_id(name)
    for key in (b, b.split("-")[0]):
        if key in GLYPHS:
            return GLYPHS[key]
    return GLYPHS["tux"]


def fastfetch_version():
    """(major, minor, patch) of the installed fastfetch, or None."""
    try:
        out = subprocess.run(["fastfetch", "--version"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", out)
    return tuple(map(int, m.groups())) if m else None


def list_logos():
    try:
        out = subprocess.run(["fastfetch", "--list-logos"], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    logos = []
    for line in out.splitlines():
        names = re.findall(r'"([^"]+)"', line)
        if re.match(r"^\s*\d+\)", line) and names:
            logos.append(names)
    return logos


def read_os_release(path="/etc/os-release"):
    data = {}
    try:
        for line in Path(path).read_text().splitlines():
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                data[k] = v.strip().strip('"')
    except OSError:
        pass
    return data


# ---------------------------------------------------------------- JSONC surgery
# The user's config has comments and hand formatting, so we never re-serialize it:
# we locate spans and splice new text in.

def scan_objects(text):
    """Return list of (start, end) spans of every {...} object, ignoring strings and comments."""
    spans, stack, i, n = [], [], 0, len(text)
    while i < n:
        c = text[i]
        if c == '"':
            i += 1
            while i < n and text[i] != '"':
                i += 2 if text[i] == "\\" else 1
        elif text.startswith("//", i):
            i = text.find("\n", i)
            if i < 0:
                break
        elif text.startswith("/*", i):
            i = text.find("*/", i + 2)
            if i < 0:
                break
            i += 1
        elif c == "{":
            stack.append(i)
        elif c == "}" and stack:
            spans.append((stack.pop(), i + 1))
        i += 1
    return spans


def own_text(text, span, spans):
    """Text of an object with nested child objects blanked, so key lookups hit only its own keys."""
    s, e = span
    chunk = list(text[s:e])
    for cs, ce in spans:
        if s < cs and ce <= e:
            for k in range(cs - s, ce - s):
                chunk[k] = " "
    return "".join(chunk)


def set_key(obj_text, key, value):
    """Set "key": value (JSON-encoded) inside an object's text."""
    enc = json.dumps(value, ensure_ascii=False)
    pat = re.compile(r'("%s"\s*:\s*)("(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?|true|false|null)' % re.escape(key))
    if pat.search(obj_text):
        return pat.sub(lambda m: m.group(1) + enc, obj_text, count=1)
    m = re.match(r"\{(\s*)", obj_text)
    ws = m.group(1) or " "
    return "{" + ws + f'"{key}": {enc},' + obj_text[1:]


def remove_key(obj_text, key):
    k = re.escape(key)
    val = r'(?:"(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?|true|false|null)'
    new = re.sub(r'"%s"\s*:\s*%s\s*,\s*' % (k, val), "", obj_text, count=1)
    if new == obj_text:
        new = re.sub(r',\s*"%s"\s*:\s*%s' % (k, val), "", obj_text, count=1)
    return new


def find_logo_value(text):
    """Span of the value of the top-level "logo" key, or None."""
    spans = scan_objects(text)
    root = max(spans, key=lambda sp: sp[1] - sp[0]) if spans else None
    if not root:
        return None
    own = own_text(text, root, spans)
    m = re.search(r'"logo"\s*:', own)
    if not m:
        return None
    vs = root[0] + m.end()
    while vs < len(text) and text[vs].isspace():
        vs += 1
    if text[vs] == "{":
        for s, e in spans:
            if s == vs:
                return (s, e)
    if text[vs] == '"':
        m2 = re.match(r'"(?:[^"\\]|\\.)*"', text[vs:])
        return (vs, vs + m2.end())
    return None


def find_modules(text, mtype):
    """All module objects of a type, in file order."""
    spans = scan_objects(text)
    hits = [sp for sp in spans if re.search(r'"type"\s*:\s*"%s"' % mtype, own_text(text, sp, spans))]
    hits = [h for h in hits if not any(o != h and o[0] <= h[0] and h[1] <= o[1] for o in hits)]
    return sorted(hits)


def is_driver_module(obj):
    m = re.search(r'"format"\s*:\s*"((?:[^"\\]|\\.)*)"', obj or "")
    f = m.group(1) if m else ""
    return ("{3}" in f or "{driver}" in f) and "{2}" not in f and "{name}" not in f


def find_module(text, mtype):
    spans = scan_objects(text)
    best = None
    for sp in spans:
        if re.search(r'"type"\s*:\s*"%s"' % mtype, own_text(text, sp, spans)):
            if best is None or sp[1] - sp[0] < best[1] - best[0]:
                best = sp
    return best


def find_mem_module(text):
    """The memory module, or the command module we turned it into."""
    sp = find_module(text, "memory")
    if sp:
        return sp
    spans = scan_objects(text)
    for sp in spans:
        own = own_text(text, sp, spans)
        if any(m in own for m in (MEM_MARK, *LEGACY_MEM_MARKS)) and re.search(r'"type"\s*:\s*"command"', own):
            return sp
    return None


def locate_module(text, mod):
    return find_mem_module(text) if mod == "memory" else find_module(text, mod)


def find_os_module(text):
    return find_module(text, "os")


def title_format_with_host(orig_obj, host):
    """Swap the host placeholder of the title module's (original) format for a literal hostname.
    Empty host -> the format with the real-hostname placeholder."""
    m = re.search(r'"format"\s*:\s*"((?:[^"\\]|\\.)*)"', orig_obj or "")
    fmt = json.loads(f'"{m.group(1)}"') if m else "{6}{7}{8}"
    if not host:
        return fmt
    colored = "{#title}" + host + "{#}"
    fmt = fmt.replace("{8}", colored).replace("{host-name-colored}", colored)
    return fmt.replace("{2}", host).replace("{host-name}", host)


def splice(text, span, new):
    return text[:span[0]] + new + text[span[1]:]


TOUCHED_MODULES = ("title", "os", "kernel", "cpu", "gpu", "memory", "display", "packages")


def find_modules_array(text):
    """Span of the top-level "modules": [...] array (brackets included), or None."""
    spans = scan_objects(text)
    if not spans:
        return None
    root = max(spans, key=lambda sp: sp[1] - sp[0])
    m = re.search(r'"modules"\s*:', own_text(text, root, spans))
    if not m:
        return None
    i = root[0] + m.end()
    while i < len(text) and text[i].isspace():
        i += 1
    if i >= len(text) or text[i] != "[":
        return None
    depth, j, n = 0, i, len(text)
    while j < n:
        c = text[j]
        if c == '"':
            j += 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
        elif text.startswith("//", j):
            j = text.find("\n", j)
            if j < 0:
                return None
        elif text.startswith("/*", j):
            j = text.find("*/", j + 2) + 1
            if j <= 0:
                return None
        elif c in "[{":
            depth += 1
        elif c in "]}":
            depth -= 1
            if depth == 0:
                return (i, j + 1)
        j += 1
    return None


def prepare_config(text):
    """fastfetch accepts modules as plain strings ("os"), which is what `--gen-config` writes.
    Turn the ones we edit into objects ({ "type": "os" }) so they can carry a format/key."""
    arr = find_modules_array(text)
    if not arr:
        return text
    body = text[arr[0]:arr[1]]
    pat = re.compile(r'([\[,]\s*)"(%s)"(?=\s*[,\]])' % "|".join(TOUCHED_MODULES))
    new = pat.sub(lambda m: f'{m.group(1)}{{ "type": "{m.group(2)}" }}', body)
    return text[:arr[0]] + new + text[arr[1]:]


def ensure_config():
    """Make sure ~/.config/fastfetch/config.jsonc exists (fastfetch's own default if possible)."""
    if FF_CONFIG.exists():
        return
    FF_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    try:
        # stdin closed: since 2.67 --gen-config may want to start an interactive TUI
        subprocess.run(["fastfetch", "--gen-config", str(FF_CONFIG)], capture_output=True, timeout=20,
                       stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        pass
    if not FF_CONFIG.exists():
        FF_CONFIG.write_text('{\n  "modules": [\n    "title", "separator", "os", "host", "kernel", "uptime",\n'
                             '    "packages", "shell", "de", "wm", "terminal", "cpu", "gpu", "memory",\n'
                             '    "disk", "break", "colors"\n  ]\n}\n')


def ff_current_logo_spec(text):
    sp = find_logo_value(text)
    if not sp:
        return "auto", "auto"
    v = text[sp[0]:sp[1]]
    if v.startswith('"'):
        return "auto", json.loads(v)
    src = re.search(r'"source"\s*:\s*"((?:[^"\\]|\\.)*)"', v)
    typ = re.search(r'"type"\s*:\s*"([^"]*)"', v)
    return (typ.group(1) if typ else "auto"), (json.loads(f'"{src.group(1)}"') if src else "auto")


def ff_current_logo(text):
    sp = find_logo_value(text)
    if not sp:
        return "auto"
    v = text[sp[0]:sp[1]]
    if v.startswith('"'):
        return json.loads(v)
    m = re.search(r'"source"\s*:\s*"((?:[^"\\]|\\.)*)"', v)
    return m.group(1) if m else "auto"


CLONE_RE = {  # modules we expand into one line per fake device, wrapped in comment markers
    "gpu": re.compile(r"/\*(?:dl|ds)-gpu:(\d+)\*/.*?/\*(?:dl|ds)-gpu-end\*/", re.S),  # ds- = pre-release
    "display": re.compile(r"/\*dl-display:(\d+)\*/.*?/\*dl-display-end\*/", re.S),
}
CLONED_MODULES = tuple(CLONE_RE)
KEY_PROPS = ("key", "keyColor", "keyIcon", "keyWidth", "outputColor")


def strip_clones(text, mtype, origs):
    """Put the original module back wherever we expanded it into several devices."""
    def back(m):
        k = int(m.group(1))
        return origs[k] if origs and k < len(origs) and origs[k] else m.group(0)
    return CLONE_RE[mtype].sub(back, text)


def strip_gpu_clones(text, origs):
    return strip_clones(text, "gpu", origs)


def get_prop(obj, key):
    m = re.search(r'"%s"\s*:\s*("(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?)' % re.escape(key), obj or "")
    return json.loads(m.group(1)) if m else None


def number_key(key, n):
    core = key.rstrip()
    return f"{core} {n}" + key[len(core):]   # keep trailing padding the user had


def numbered_key(obj, n):
    return number_key(get_prop(obj, "key") or "GPU", n)


def custom_line(base, value, default_key, n=None):
    """A "custom" module that prints exactly one line, styled like `base`. Unlike gpu/display modules it
    doesn't depend on detection, so it prints once even on machines with several (or zero) real devices."""
    obj = {"type": "custom"}
    for k in KEY_PROPS:
        v = get_prop(base, k)
        if v is not None:
            obj[k] = v
    key = obj.get("key") or default_key
    obj["key"] = number_key(key, n) if n else key
    obj["format"] = value
    return "{ " + ", ".join(f"{json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in obj.items()) + " }"


def expand_clones(text, mtype, rows, origs, pick, default_key):
    """Replace each `mtype` module by one line per row. pick(base, row) -> text ('' = keep the real line)."""
    text = strip_clones(text, mtype, origs)
    spans = find_modules(text, mtype)
    if len(origs) != len(spans):
        origs = [None] * len(spans)
    for k, (sp, orig) in reversed(list(enumerate(zip(spans, origs)))):
        base = orig or text[sp[0]:sp[1]]
        if not rows:
            if orig:
                text = splice(text, sp, orig)
            continue
        clones = []
        for i, row in enumerate(rows, 1):
            n = i if len(rows) > 1 else None
            v = pick(base, row)
            if v:
                clones.append(custom_line(base, v, default_key(base), n))
            else:
                clones.append(set_key(base, "key", number_key(get_prop(base, "key") or default_key(base), n))
                              if n else base)
        line_start = text.rfind("\n", 0, sp[0]) + 1
        indent = re.match(r"[ \t]*", text[line_start:sp[0]]).group(0)
        text = splice(text, sp, f"/*dl-{mtype}:{k}*/" + (",\n" + indent).join(clones) + f"/*dl-{mtype}-end*/")
    return text


def ff_apply(text, logo, name, glyph, host="", kernel="", cpu="", gpus=(), ram="", displays=(), packages=""):
    """Return the config text with the logo and the touched modules changed. Empty values = real ones."""
    spec = logo if isinstance(logo, dict) else {"type": "builtin", "source": logo}
    sp = find_logo_value(text)
    if not sp:
        i = text.index("{", next((m.end() for m in re.finditer(r"\*/", text)), 0))
        text = text[:i + 1] + '\n  "logo": { "source": "", "type": "builtin" },' + text[i + 1:]
        sp = find_logo_value(text)
    v = text[sp[0]:sp[1]]
    if v.startswith('"'):
        v = '{ "source": "", "type": "builtin" }'
    v = set_key(v, "type", spec["type"])
    v = set_key(v, "source", spec["source"])
    for k in ("width", "height"):
        v = set_key(v, k, spec[k]) if spec.get(k) else remove_key(v, k)
    text = splice(text, sp, v)

    osp = find_os_module(text)
    if osp:
        o = text[osp[0]:osp[1]]
        o = set_key(o, "format", name)
        km = re.search(r'"key"\s*:\s*"((?:[^"\\]|\\.)*)"', o)
        if km and glyph:
            key = json.loads(f'"{km.group(1)}"')
            # replace the first icon-ish (non-ASCII, non-space) char of the key with the distro glyph
            new_key = re.sub(r"[^\x00-\x7f\s]", glyph, key, count=1)
            o = set_key(o, "key", new_key)
        text = splice(text, osp, o)

    tsp = find_module(text, "title")
    if tsp:
        orig = load_state().get("title") or text[tsp[0]:tsp[1]]
        o = set_key(text[tsp[0]:tsp[1]], "format", title_format_with_host(orig, host))
        text = splice(text, tsp, o)

    ksp = find_module(text, "kernel")
    if ksp:
        orig = load_state().get("kernel")
        if kernel:
            text = splice(text, ksp, set_key(text[ksp[0]:ksp[1]], "format", kernel))
        elif orig:
            text = splice(text, ksp, orig)

    csp = find_module(text, "cpu")
    if csp:
        orig = load_state().get("cpu")
        if cpu:
            text = splice(text, csp, set_key(text[csp[0]:csp[1]], "format", cpu))
        elif orig:
            text = splice(text, csp, orig)

    st = load_state()
    # gpu: a config may have several gpu modules (name line, driver line); each becomes one line per fake
    # card ("GPU 1", "GPU 2", like real fastfetch on a multi-GPU machine)
    text = expand_clones(text, "gpu", [(n, d) for n, d in gpus if n or d], st.get("gpu") or [],
                         lambda base, row: row[1] if is_driver_module(base) else row[0],
                         lambda base: "Driver" if is_driver_module(base) else "GPU")
    text = expand_clones(text, "display", [d for d in displays if d], st.get("display") or [],
                         lambda base, row: row, lambda base: "Display")

    psp = find_module(text, "packages")
    if psp:
        orig = st.get("packages")
        if packages:
            text = splice(text, psp, set_key(text[psp[0]:psp[1]], "format", packages))
        elif orig:
            text = splice(text, psp, orig)

    msp = find_mem_module(text)
    if msp:
        orig = load_state().get("memory")
        base = orig or text[msp[0]:msp[1]]
        total = ram_total_gib(ram)
        if total:      # live: real used, fake total
            # no "format": numbered placeholders are deprecated and the default prints the output as is
            o = set_key(remove_key(set_key(base, "type", "command"), "format"), "text", ram_command(total))
            text = splice(text, msp, o)
        elif ram:      # free text -> static line
            text = splice(text, msp, set_key(base, "format", ram))
        elif orig:
            text = splice(text, msp, orig)
    return text


def migrate_legacy():
    """Pre-release builds were called Distro Switcher; move their per-user files to the new names."""
    old_dir = STATE_DIR.parent / "distro-switcher"
    if old_dir.is_dir() and not STATE_DIR.exists():
        old_dir.rename(STATE_DIR)
    old_bak = FF_CONFIG.with_name("config.jsonc.distro-switcher.bak")
    new_bak = FF_CONFIG.with_name("config.jsonc.distrolarp.bak")
    if old_bak.exists() and not new_bak.exists():
        old_bak.rename(new_bak)


def load_settings():
    try:
        return json.loads(SETTINGS_FILE.read_text())
    except (OSError, ValueError):
        return {}


def save_settings(**kw):
    st = load_settings()
    st.update(kw)
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps(st, ensure_ascii=False, indent=2))


def load_state():
    try:
        return json.loads(STATE_FILE.read_text())
    except (OSError, ValueError):
        return {}


MODULES = ("os", "title", "kernel", "cpu", "memory", "packages")


def save_original(text):
    """Remember the untouched logo value / os module once, plus a one-time full backup."""
    st = load_state()
    changed = False
    if "logo" not in st:
        sp = find_logo_value(text)
        st["logo"] = text[sp[0]:sp[1]] if sp else None
        changed = True
    for mod in MODULES:  # each module captured once, the first time we touch it
        if mod not in st:
            msp = locate_module(text, mod)
            st[mod] = text[msp[0]:msp[1]] if msp else None
            changed = True
    for mod in CLONED_MODULES:
        if mod not in st:
            st[mod] = [text[a:b] for a, b in find_modules(text, mod)]
            changed = True
    if not changed:
        return
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(st, ensure_ascii=False, indent=2))
    bak = FF_CONFIG.with_name("config.jsonc.distrolarp.bak")
    if not bak.exists():
        shutil.copy2(FF_CONFIG, bak)


def ff_restore(text):
    st = load_state()
    if "logo" not in st:
        return None
    for mod in MODULES:
        if st.get(mod):
            msp = locate_module(text, mod)
            if msp:
                text = splice(text, msp, st[mod])
    for mod in CLONED_MODULES:
        text = strip_clones(text, mod, st.get(mod))
        spans = find_modules(text, mod)
        if st.get(mod) and len(st[mod]) == len(spans):
            for sp, orig in reversed(list(zip(spans, st[mod]))):
                text = splice(text, sp, orig)
    sp = find_logo_value(text)
    if sp and st.get("logo"):
        text = splice(text, sp, st["logo"])
    elif sp and st.get("logo") is None:
        text = remove_logo_key(text)  # the config had no logo block; we added one
    return text


def remove_logo_key(text):
    """Remove the top-level "logo": <value> pair (and its comma / line) that ff_apply inserted."""
    sp = find_logo_value(text)
    if not sp:
        return text
    key = text.rfind('"logo"', 0, sp[0])
    start = text.rfind("\n", 0, key)
    start = start if start >= 0 and not text[start + 1:key].strip() else key
    end = sp[1]
    m = re.match(r"\s*,", text[end:])
    if m:
        end += m.end()
    else:  # last member: eat the comma before it instead
        prev = text[:start].rstrip()
        if prev.endswith(","):
            start = len(prev) - 1
    return text[:start] + text[end:]


# ---------------------------------------------------------------- ANSI → HTML

def sgr_color(params, i):
    """Parse 38/48 extended color starting at params[i] (the 5 or 2). Returns (color, consumed)."""
    if i < len(params) and params[i] == 5 and i + 1 < len(params):
        n = params[i + 1]
        if n < 16:
            return PALETTE[n], 2
        if n < 232:
            n -= 16
            lv = [0, 95, 135, 175, 215, 255]
            return "#%02x%02x%02x" % (lv[n // 36], lv[(n // 6) % 6], lv[n % 6]), 2
        g = 8 + (n - 232) * 10
        return "#%02x%02x%02x" % (g, g, g), 2
    if i < len(params) and params[i] == 2 and i + 3 < len(params):
        return "#%02x%02x%02x" % tuple(params[i + 1:i + 4]), 4
    return None, 1


def ansi_to_html(s):
    out, fg, bg, bold = [], None, None, False
    pos = 0
    for m in re.finditer(r"\x1b\[([0-9;?]*)([A-Za-z])", s):
        chunk = s[pos:m.start()]
        pos = m.end()
        if chunk:
            style = []
            if fg:
                style.append(f"color:{fg}")
            if bg:
                style.append(f"background:{bg}")
            if bold:
                style.append("font-weight:bold")
            esc = html.escape(chunk)
            out.append(f'<span style="{";".join(style)}">{esc}</span>' if style else esc)
        if m.group(2) != "m":
            continue
        params = [int(p) if p.isdigit() else 0 for p in m.group(1).split(";")] if m.group(1) else [0]
        i = 0
        while i < len(params):
            p = params[i]
            if p == 0:
                fg = bg = None
                bold = False
            elif p == 1:
                bold = True
            elif p == 22:
                bold = False
            elif 30 <= p <= 37:
                fg = PALETTE[p - 30 + (8 if bold else 0)]
            elif 90 <= p <= 97:
                fg = PALETTE[p - 90 + 8]
            elif 40 <= p <= 47:
                bg = PALETTE[p - 40]
            elif 100 <= p <= 107:
                bg = PALETTE[p - 100 + 8]
            elif p == 39:
                fg = None
            elif p == 49:
                bg = None
            elif p in (38, 48):
                col, used = sgr_color(params, i + 1)
                if p == 38:
                    fg = col
                else:
                    bg = col
                i += used
            i += 1
    out.append(html.escape(s[pos:]))
    return "".join(out)


# ---------------------------------------------------------------- UI
