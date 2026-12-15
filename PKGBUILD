# Maintainer: Brad Heffernan <brad.heffernan83@outlook.com>
pkgname=hefftor-betterlockscreen-gui-git
_gitname=hefftor-betterlockscreen-gui
pkgver=2.0.r21.0000000
pkgrel=1
pkgdesc="Betterlockscreen GUI by Brad Heffernan"
arch=('any')
url="https://github.com/BradHeff/hefftor-betterlockscreen-gui"
license=('CC-BY-NC-SA-4.0')
depends=('python' 'python-gobject' 'gtk4' 'libadwaita' 'gdk-pixbuf2' 'betterlockscreen')
makedepends=('git')
provides=("${_gitname}")
conflicts=("${_gitname}")
replaces=('hefftor-skel-app-git' 'hefftor-skelap-git')
source=("${_gitname}::git+ssh://git@github.com/BradHeff/${_gitname}.git")
sha256sums=('SKIP')

pkgver() {
  cd "${_gitname}"
  # 2.0: GTK 4 / libadwaita rewrite
  printf "2.0.r%s.%s" "$(git rev-list --count HEAD)" "$(git rev-parse --short=7 HEAD)"
}

package() {
  cd "${_gitname}"
  local app=usr/lib/${_gitname}

  install -Dm755 usr/local/bin/${_gitname} "${pkgdir}/usr/bin/${_gitname}"
  install -Dm644 usr/share/applications/${_gitname}.desktop \
    "${pkgdir}/usr/share/applications/${_gitname}.desktop"
  install -Dm755 ${app}/main.py "${pkgdir}/${app}/main.py"
  install -Dm644 -t "${pkgdir}/${app}/lockgui" ${app}/lockgui/*.py ${app}/lockgui/style.css

  python -m compileall -q -d "/${app}" "${pkgdir}/${app}"
}
