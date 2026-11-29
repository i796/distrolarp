# Maintainer: Viacheslav Gerasymenko <i796 at users dot noreply dot github dot com>
pkgname=distrolarp-git
pkgver=0.1.0
pkgrel=1
pkgdesc="GUI to make fastfetch (and optionally the system) show any distro, hostname, kernel, hardware and your own pictures"
arch=('any')
url="https://github.com/i796/distrolarp"
license=('MIT')
depends=('fastfetch' 'pyside6' 'python' 'polkit')
optdepends=('python-pillow: image to ASCII art converter')
makedepends=('git')
checkdepends=('python-pytest')
provides=('distrolarp')
conflicts=('distrolarp')
source=("distrolarp-src::git+$url.git")
sha256sums=('SKIP')

pkgver() {
    cd distrolarp-src
    printf "0.1.0.r%s.g%s" "$(git rev-list --count HEAD)" "$(git rev-parse --short HEAD)"
}

check() {
    cd distrolarp-src
    python -m pytest -q tests
}

package() {
    cd distrolarp-src
    DESTDIR="$pkgdir" ./install.sh --prefix /usr
    # root-owned helper + pacman hook that the app prefers over its self-installing fallback
    install -Dm755 distrolarp/helper/distrolarp-helper "$pkgdir/usr/lib/distrolarp/distrolarp-helper"
    sed 's|/usr/local/libexec/distrolarp-helper|/usr/lib/distrolarp/distrolarp-helper|' \
        distrolarp/helper/zz-distrolarp.hook > zz-distrolarp.hook
    install -Dm644 zz-distrolarp.hook "$pkgdir/usr/share/libalpm/hooks/zz-distrolarp.hook"
    install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
}
