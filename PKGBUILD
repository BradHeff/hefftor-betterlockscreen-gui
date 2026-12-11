# Maintainer: Brad Heffernan <brad.heffernan83@outlook.com>
pkgname=hefftor-betterlockscreen-gui-git
_gitname=hefftor-betterlockscreen-gui
pkgver=1.0.r20.26e721e
pkgrel=1
pkgdesc="Betterlockscreen GUI by Brad Heffernan"
arch=('any')
url="https://github.com/BradHeff/hefftor-betterlockscreen-gui"
license=('CC-BY-NC-SA-4.0')
depends=('python' 'python-gobject' 'gtk3' 'gdk-pixbuf2' 'betterlockscreen')
makedepends=('git')
optdepends=('xdg-utils: open the Patreon and donation links')
provides=("${_gitname}")
conflicts=("${_gitname}")
replaces=('hefftor-skel-app-git' 'hefftor-skelap-git')
source=("${_gitname}::git+ssh://git@github.com/BradHeff/${_gitname}.git")
sha256sums=('SKIP')

pkgver() {
  cd "${_gitname}"
  # keep the 1.0 prefix so this sorts above the old 1.0-11 binary package
  printf "1.0.r%s.%s" "$(git rev-list --count HEAD)" "$(git rev-parse --short=7 HEAD)"
}

package() {
  cd "${_gitname}"
  local app=usr/share/${_gitname}

  install -Dm755 usr/local/bin/${_gitname} "${pkgdir}/usr/bin/${_gitname}"
  install -Dm644 usr/share/applications/${_gitname}.desktop \
    "${pkgdir}/usr/share/applications/${_gitname}.desktop"

  install -Dm644 -t "${pkgdir}/${app}" ${app}/*.py
  chmod 755 "${pkgdir}/${app}/${_gitname}.py"
  install -Dm644 -t "${pkgdir}/${app}/images" ${app}/images/*

  python -m compileall -q -d "/${app}" "${pkgdir}/${app}"
}
