# DistroLarp

[![tests](https://github.com/i796/distrolarp/actions/workflows/tests.yml/badge.svg)](https://github.com/i796/distrolarp/actions/workflows/tests.yml)

A small desktop app that changes what [fastfetch](https://github.com/fastfetch-cli/fastfetch) says about your machine. Pick Gentoo from a list and fastfetch shows the Gentoo logo, "Gentoo Linux", a Gentoo-style kernel string and a matching hostname. You can also type in whatever CPU, graphics cards, monitors, memory and package count you like, or use your own picture as the logo.

It edits your existing fastfetch config in place and keeps your comments and layout. One button puts everything back.

![Main window](docs/screenshot-main.png)

## What it does

### Distros

All of fastfetch's built-in logos (about 550 on fastfetch 2.71) are in a searchable list. Picking one fills in the distro name, hostname, kernel string and the Nerd Font icon in front of the OS line. You can edit any of them before applying.

![Switching distros](docs/demo-distros.gif)

### Hardware

CPU, any number of graphics cards (shown as `GPU 1`, `GPU 2`, the way fastfetch shows real multi-GPU machines) and their drivers, any number of monitors, and total memory. If you enter a memory size such as `64 GiB`, used memory stays live and the percentage is worked out against the size you typed. Empty fields show the real values.

The Packages line is filled in when you pick a distro: your real package count, credited to that distro's package manager, so Gentoo gives you something like `1852 (emerge)` and Fedora `1852 (rpm)`. You can type anything else there too.

![Hardware fields](docs/demo-hardware.gif)

### Your own pictures

Add PNG, JPG, WebP or GIF files and show them through the kitty graphics protocol, sixel or chafa. There's also a built-in converter that turns a picture into coloured text, so it works in any terminal. It has four styles (ASCII, detailed ASCII, half blocks, braille), 24-bit, 256 or no colour, and brightness and contrast controls. The converted art is saved next to your other logos so you can pick it again later.

![Pictures and the ASCII converter](docs/demo-pictures.gif)

### What it looks like

These are rendered from real fastfetch output:

![fastfetch output with different settings](docs/results.png)

## System-wide mode (optional)

By default only the fastfetch config changes and no password is needed. Two extra checkboxes go further, through polkit:

- **Whole system** rewrites the display fields of `/etc/os-release` and `/etc/lsb-release`: `NAME`, `PRETTY_NAME`, `LOGO`, `DISTRIB_ID` and `DISTRIB_DESCRIPTION`. `ID` and `ID_LIKE` are never touched, so package managers, AUR helpers and anything else that checks which distro you run keep seeing the real one. The new name shows up in your desktop's About page, `hostnamectl` and other tools that read the pretty name.
- **Real hostname** sets the hostname with `hostnamectl`. On systems without systemd it writes `/etc/hostname` and calls `hostname` instead.

The originals are saved in `/etc/distrolarp/` the first time, and **Restore system** puts them back. On Arch-based systems a pacman hook re-applies the name if an upgrade of `filesystem` or `lsb-release` overwrites it.

Root work is done by one small shell script ([`distrolarp/helper/distrolarp-helper`](distrolarp/helper/distrolarp-helper)). It validates its arguments and builds the files itself; the GUI only passes a name, an icon name and a hostname. The AUR package installs it root-owned in `/usr/lib/distrolarp/`. When you install by hand, the app copies it to `/usr/local/libexec/` on first use, and polkit asks for your password for that.

Kernel version, CPU, GPU and memory can only be changed in fastfetch. The real values come from the kernel, `/proc` and PCI, and changing those would take a lot more than a config file.

## Install

### Arch Linux

The repository has a PKGBUILD, so you can build a proper package with makepkg:

```sh
git clone https://github.com/i796/distrolarp
cd distrolarp
makepkg -si
```

An AUR package (`distrolarp-git`) is ready and will be uploaded once AUR account registration reopens.

### Manual

You need Python 3.9+, PySide6, fastfetch 2.15 or newer, and polkit if you want the system-wide mode. Pillow is optional; without it the ASCII converter is disabled.

| Distro | Dependencies |
|---|---|
| Arch | `sudo pacman -S fastfetch pyside6 python-pillow polkit` |
| Fedora | `sudo dnf install fastfetch python3-pyside6 python3-pillow polkit` |
| Debian 13 / Ubuntu 25.04+ | `sudo apt install fastfetch python3-pyside6.qtwidgets python3-pil pkexec` |
| Anything else | `pip install --user PySide6 Pillow` plus fastfetch from your distro |

Then:

```sh
git clone https://github.com/i796/distrolarp
cd distrolarp
./install.sh --user        # into ~/.local; use "sudo ./install.sh" for /usr/local
distrolarp
```

To run it without installing: `python3 -m distrolarp` from the repository root.

To uninstall: press **Restore fastfetch** and **Restore system** first, then run `./install.sh --user --uninstall`.

## How it edits your config

Your `~/.config/fastfetch/config.jsonc` is never re-serialised. DistroLarp finds the `logo` block and the `os`, `title`, `kernel`, `packages`, `cpu`, `gpu`, `display` and `memory` modules and replaces only those spans of text, so comments, ordering and formatting stay as they were. If you have no config yet, it starts from what `fastfetch --gen-config` writes. Modules written as plain strings (`"os"`) are turned into objects (`{ "type": "os" }`) so they can carry a format.

The untouched versions are saved in `~/.config/distrolarp/state.json` the first time you apply, and a full copy of the file goes to `config.jsonc.distrolarp.bak`. **Restore fastfetch** splices the saved versions back in.

A few details:

- The hostname is replaced inside the title format and keeps the title colour (`{#title}gentoo{#}`).
- A fake memory size turns the memory module into a command module that reads `/proc/meminfo`, so the "used" number stays real.
- Each GPU and display module becomes one line per card or monitor you entered, wrapped in `/*dl-gpu:N*/ … /*dl-gpu-end*/` (or `dl-display`) comments so they can be removed cleanly. Filled-in lines are `custom` modules with your key and colours. A real `gpu` or `display` module prints once per detected device, so a fake card would otherwise show up twice on a machine with two GPUs, or not at all on one without.

[`examples/boxed.jsonc`](examples/boxed.jsonc) is the layout used in the screenshots, if you want a starting point.

## Language

The interface is in English and Russian. It follows your locale, and you can switch with the menu next to **Apply** (the window restarts). `DISTROLARP_LANG=ru distrolarp` also works. Adding a language means adding one dictionary to [`distrolarp/i18n.py`](distrolarp/i18n.py).

![Russian interface](docs/screenshot-ru.png)

## Compatibility

Tested:

- An Arch-based system with KDE Plasma 6 on Wayland, Python 3.14, PySide6 6.12, fastfetch 2.71.
- CI runs the test suite on every push with Python 3.9, 3.12 and 3.14, each against fastfetch 2.15.0 (the minimum) and the latest release, on Ubuntu 24.04 and 26.04.
- The test suite (`python -m pytest tests`) covers the config editing, the ASCII converter, the root helper (against a fake root) and the translations. It also runs fastfetch on the edited configs and checks the output. CI runners have no GPU, so the GPU lines are only checked on machines that have one.
- An earlier build's system-wide mode was used on the machine above; the current build's polkit flow hasn't been run on a real system yet.

Not tested:

- Other distros and desktops. Apart from the optional pacman hook, nothing in the code is specific to Arch or KDE, but it hasn't been run anywhere else yet.
- fastfetch releases between 2.15 and the latest, other than in CI. 2.15 is the floor because the `{#title}` colour placeholders used for the hostname arrived in 2.15.0. `scripts/compat-matrix.sh` runs the tests against any official release binary if you want to check a specific version.
- Kitty and sixel output hasn't been checked in a live terminal yet. The preview in the app shows the picture itself rather than what your terminal will draw, so if nothing appears in the terminal, try sixel, chafa or the ASCII converter.

The screenshots and GIFs are offscreen renders made by [`scripts/capture_docs.py`](scripts/capture_docs.py) with a demo config and fake hardware values. They aren't photos of a terminal.

## Please don't use this to mislead people

This is for screenshots, jokes and ricing. Don't post a doctored fastfetch screenshot in a listing when you sell a computer.

## Development

```sh
python -m pytest tests              # no display needed
ruff check .
python3 scripts/capture_docs.py     # regenerate docs/ (needs ffmpeg)
./scripts/compat-matrix.sh 2.15.0   # test against an older fastfetch
```

The code is in [`distrolarp/`](distrolarp/): `core.py` has no Qt imports and holds the config editing, `app.py` is the window, `ascii_art.py` is the converter and `i18n.py` has the translations.

## License

MIT, see [LICENSE](LICENSE).
