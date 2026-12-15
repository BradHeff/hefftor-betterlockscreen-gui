# =================================================================
# =                  Author: Brad Heffernan                       =
# =================================================================
"""Application setup for Lock Screen."""

import os

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from . import APP_ID, VERSION  # noqa: E402
from .window import Window  # noqa: E402

HERE = os.path.dirname(os.path.realpath(__file__))


class LockScreenApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        GLib.set_application_name("Lock Screen")
        GLib.set_prgname(APP_ID)
        self.window = None

    def do_startup(self):
        Adw.Application.do_startup(self)
        # betterlockscreen ships on the window manager and XFCE editions, all dark.
        Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.PREFER_DARK)
        css = Gtk.CssProvider()
        css.load_from_path(os.path.join(HERE, "style.css"))
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        for name, cb, accels in (("quit", lambda *_: self.quit(), ["<Ctrl>q", "<Ctrl>w"]),
                                 ("about", self.on_about, None)):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", cb)
            self.add_action(action)
            if accels:
                self.set_accels_for_action("app." + name, accels)

    def do_activate(self):
        if not self.window:
            self.window = Window(self)
        self.window.present()

    def on_about(self, *_):
        kwargs = dict(application_name="Lock Screen", application_icon="hefftorlinux",
                      developer_name="Brad Heffernan", version=VERSION,
                      website="https://hefftorlinux.com",
                      comments="Choose the picture and effect betterlockscreen shows when "
                               "the screen locks.")
        if hasattr(Adw, "AboutDialog"):
            Adw.AboutDialog(**kwargs).present(self.window)
        else:
            Adw.AboutWindow(transient_for=self.window, **kwargs).present()


def main(argv):
    return LockScreenApp().run(argv)
