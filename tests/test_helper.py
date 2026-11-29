"""The root helper, run unprivileged against a fake root (DS_ROOT)."""
import os
import subprocess
from pathlib import Path

import pytest

HELPER = Path(__file__).resolve().parent.parent / "distrolarp" / "helper" / "distrolarp-helper"
OS_RELEASE = '''NAME="Arch Linux"
PRETTY_NAME="Arch Linux"
ID=arch
BUILD_ID=rolling
LOGO=archlinux-logo
'''
LSB = 'DISTRIB_ID="Arch"\nDISTRIB_RELEASE="rolling"\nDISTRIB_DESCRIPTION="Arch Linux"\n'


@pytest.fixture
def root(tmp_path):
    (tmp_path / "etc").mkdir()
    (tmp_path / "usr/lib").mkdir(parents=True)
    (tmp_path / "usr/lib/os-release").write_text(OS_RELEASE)
    (tmp_path / "etc/os-release").symlink_to("../usr/lib/os-release")
    (tmp_path / "etc/lsb-release").write_text(LSB)
    (tmp_path / "etc/hostname").write_text("archlinux\n")
    return tmp_path


def run(root, *args, ok=True):
    r = subprocess.run([str(HELPER), *args], env={**os.environ, "DS_ROOT": str(root)},
                       capture_output=True, text=True)
    if ok:
        assert r.returncode == 0, r.stderr
    return r


def keys(path):
    return dict(line.split("=", 1) for line in Path(path).read_text().splitlines() if "=" in line)


def test_apply_changes_only_display_fields(root):
    run(root, "apply", "Gentoo Linux", "gentoo", "-")
    osr = keys(root / "etc/os-release")
    assert osr["PRETTY_NAME"] == '"Gentoo Linux"' and osr["NAME"] == '"Gentoo Linux"'
    assert osr["ID"] == "arch" and osr["BUILD_ID"] == "rolling"
    assert not (root / "etc/os-release").is_symlink()
    lsb = keys(root / "etc/lsb-release")
    assert lsb["DISTRIB_ID"] == '"Gentoo"' and lsb["DISTRIB_RELEASE"] == '"rolling"'
    assert (root / "etc/hostname").read_text() == "archlinux\n"


def test_reapply_twice_then_restore(root):
    run(root, "apply", "Gentoo Linux", "gentoo", "gentoo")
    run(root, "apply", "Debian GNU/Linux", "debian", "debian")
    assert run(root, "status").stdout.strip() == "Debian GNU/Linux"
    run(root, "restore")
    assert (root / "etc/os-release").is_symlink()
    assert os.readlink(root / "etc/os-release") == "../usr/lib/os-release"
    assert (root / "etc/lsb-release").read_text() == LSB
    assert (root / "etc/hostname").read_text().strip() == "archlinux"
    assert not (root / "etc/distrolarp").exists()


def test_pacman_hook_reapply_after_upgrade(root):
    run(root, "apply", "Gentoo Linux", "gentoo", "-")
    # an upgrade of the "filesystem" package puts the symlink back, with new content
    (root / "etc/os-release").unlink()
    (root / "usr/lib/os-release").write_text(OS_RELEASE.replace("rolling", "rolling2"))
    (root / "etc/os-release").symlink_to("../usr/lib/os-release")
    run(root, "reapply")
    osr = keys(root / "etc/os-release")
    assert osr["PRETTY_NAME"] == '"Gentoo Linux"' and osr["BUILD_ID"] == "rolling2"
    run(root, "restore")
    assert (root / "etc/os-release").is_symlink()


def test_hostname_only_and_uppercase_original(root):
    (root / "etc/hostname").write_text("LFS\n")
    run(root, "apply", "-", "-", "nixos")
    assert (root / "etc/hostname").read_text().strip() == "nixos"
    assert (root / "etc/os-release").is_symlink(), "os-release untouched"
    run(root, "restore")
    assert (root / "etc/hostname").read_text().strip() == "LFS"


@pytest.mark.parametrize("args", [
    ("apply", 'x"; rm -rf /', "a", "-"),
    ("apply", "Ok", "../etc", "-"),
    ("apply", "-", "-", "bad_host"),
    ("apply", "-", "-", "-starts-with-dash"),
    ("apply", "only-two", "args"),
    ("frobnicate",),
])
def test_rejects_bad_input(root, args):
    before = (root / "etc/hostname").read_text()
    r = run(root, *args, ok=False)
    assert r.returncode != 0
    assert (root / "etc/hostname").read_text() == before
    assert (root / "etc/os-release").is_symlink()


def test_restore_without_backup_is_noop(root):
    run(root, "restore")
    assert (root / "etc/os-release").is_symlink()
