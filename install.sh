#!/bin/sh
# Install DistroLarp without a package manager.
#
#   ./install.sh --user          into ~/.local (no root needed)
#   sudo ./install.sh            into /usr/local
#   ./install.sh --prefix DIR    anywhere; DESTDIR=... is honoured for packaging
#   ./install.sh --user --uninstall
set -eu

PREFIX=/usr/local
ACTION=install
while [ $# -gt 0 ]; do
    case "$1" in
        --user) PREFIX="$HOME/.local" ;;
        --prefix) PREFIX="$2"; shift ;;
        --uninstall) ACTION=uninstall ;;
        -h|--help) sed -n '2,8p' "$0"; exit 0 ;;
        *) echo "unknown option: $1" >&2; exit 2 ;;
    esac
    shift
done

DESTDIR="${DESTDIR:-}"
SRC=$(cd "$(dirname "$0")" && pwd)
DATA="$PREFIX/share/distrolarp"
BIN="$PREFIX/bin/distrolarp"
DESKTOP="$PREFIX/share/applications/distrolarp.desktop"
ICON="$PREFIX/share/icons/hicolor/scalable/apps/distrolarp.svg"

if [ "$ACTION" = uninstall ]; then
    rm -rf "$DESTDIR$DATA"
    rm -f "$DESTDIR$BIN" "$DESTDIR$DESKTOP" "$DESTDIR$ICON"
    echo "Removed DistroLarp from $PREFIX."
    echo "If you used the system-wide mode, press \"Restore system\" first next time, or remove"
    echo "/usr/local/libexec/distrolarp-helper and /etc/pacman.d/hooks/zz-distrolarp.hook as root."
    exit 0
fi

for f in "$SRC"/distrolarp/*.py; do
    install -Dm644 "$f" "$DESTDIR$DATA/distrolarp/$(basename "$f")"
done
install -Dm755 "$SRC/distrolarp/helper/distrolarp-helper" "$DESTDIR$DATA/distrolarp/helper/distrolarp-helper"
install -Dm644 "$SRC/distrolarp/helper/zz-distrolarp.hook" "$DESTDIR$DATA/distrolarp/helper/zz-distrolarp.hook"
install -Dm644 "$SRC/distrolarp/data/distrolarp.svg" "$DESTDIR$DATA/distrolarp/data/distrolarp.svg"
install -Dm644 "$SRC/distrolarp/data/distrolarp.svg" "$DESTDIR$ICON"
install -Dm644 "$SRC/data/distrolarp.desktop" "$DESTDIR$DESKTOP"

mkdir -p "$DESTDIR$PREFIX/bin"
cat > "$DESTDIR$BIN" <<LAUNCHER
#!/bin/sh
PYTHONPATH="$DATA\${PYTHONPATH:+:\$PYTHONPATH}" exec python3 -m distrolarp "\$@"
LAUNCHER
chmod 755 "$DESTDIR$BIN"

if [ -z "$DESTDIR" ]; then
    command -v update-desktop-database >/dev/null && update-desktop-database -q "$PREFIX/share/applications" 2>/dev/null || true
    command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -t "$PREFIX/share/icons/hicolor" 2>/dev/null || true
    echo "Installed. Run: distrolarp"
fi
