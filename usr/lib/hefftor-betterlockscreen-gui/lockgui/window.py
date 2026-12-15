# =================================================================
# =                  Author: Brad Heffernan                       =
# =================================================================
"""Main window: a grid of pictures, and a side panel with a live preview of
the lock effect, its settings and the buttons to apply and try it."""

import os
import threading

from gi.repository import Adw, Gdk, GdkPixbuf, Gio, GLib, GObject, Gtk, Pango

from . import core

TILE_W, TILE_H = 240, 150


def esc(text):
    return GLib.markup_escape_text(text or "")


def load_texture(path, width, height):
    """Texture of path cropped to fill width x height (call from any thread)."""
    try:
        pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, width * 2, height * 2, True)
    except GLib.Error:
        return None
    scale = max(width / pb.get_width(), height / pb.get_height())
    w, h = max(1, round(pb.get_width() * scale)), max(1, round(pb.get_height() * scale))
    pb = pb.scale_simple(w, h, GdkPixbuf.InterpType.BILINEAR)
    pb = pb.new_subpixbuf((w - width) // 2, (h - height) // 2, min(width, w), min(height, h))
    return Gdk.Texture.new_for_pixbuf(pb)


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Lock Screen")
        self.set_default_size(1100, 720)
        self.set_size_request(360, 480)
        self.saved = core.load()
        self.folder = core.start_folder(self.saved["path"])
        self.selected = self.saved["last"] if os.path.isfile(self.saved["last"]) else None
        self.tiles = {}
        self.load_id = 0
        self.proc = None

        self.toasts = Adw.ToastOverlay()
        self.set_content(self.toasts)

        self.split = Adw.OverlaySplitView(sidebar_position=Gtk.PackType.END,
                                          min_sidebar_width=320, max_sidebar_width=400,
                                          sidebar_width_fraction=0.34)
        self.toasts.set_child(self.split)

        # ---- main: the pictures
        main = Adw.ToolbarView()
        header = Adw.HeaderBar()
        self.title = Adw.WindowTitle(title="Lock Screen")
        header.set_title_widget(self.title)
        folder_btn = Gtk.Button(icon_name="folder-open-symbolic", tooltip_text="Choose a folder")
        folder_btn.connect("clicked", self.on_folder)
        header.pack_start(folder_btn)
        self.search_btn = Gtk.ToggleButton(icon_name="system-search-symbolic",
                                           tooltip_text="Search")
        header.pack_start(self.search_btn)
        self.panel_btn = Gtk.ToggleButton(icon_name="sidebar-show-right-symbolic",
                                          tooltip_text="Show the settings", visible=False,
                                          active=True)
        self.panel_btn.bind_property("active", self.split, "show-sidebar",
                                     GObject.BindingFlags.BIDIRECTIONAL | GObject.BindingFlags.SYNC_CREATE)
        header.pack_end(self.panel_btn)
        menu = Gio.Menu()
        menu.append("About Lock Screen", "app.about")
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu,
                                       tooltip_text="Main menu"))
        main.add_top_bar(header)

        self.search_bar = Gtk.SearchBar()
        self.search = Gtk.SearchEntry(placeholder_text="Filter by file name", hexpand=True)
        self.search.connect("search-changed", lambda *_: self.flow.invalidate_filter())
        clamp = Adw.Clamp(maximum_size=480, child=self.search)
        self.search_bar.set_child(clamp)
        self.search_bar.connect_entry(self.search)
        self.search_btn.bind_property("active", self.search_bar, "search-mode-enabled",
                                      GObject.BindingFlags.BIDIRECTIONAL)
        self.search_bar.set_key_capture_widget(self)
        main.add_top_bar(self.search_bar)

        self.flow = Gtk.FlowBox(valign=Gtk.Align.START, homogeneous=True,
                                selection_mode=Gtk.SelectionMode.SINGLE,
                                min_children_per_line=1, max_children_per_line=8,
                                column_spacing=10, row_spacing=10,
                                margin_top=12, margin_bottom=12, margin_start=12, margin_end=12)
        self.flow.set_filter_func(self.filter)
        self.flow.connect("child-activated", self.on_tile)
        self.empty = Adw.StatusPage(icon_name="image-missing-symbolic", vexpand=True,
                                    title="No pictures here",
                                    description="Choose a folder with PNG, JPEG or WebP pictures.")
        stack = Gtk.Stack()
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, child=self.flow,
                                    vexpand=True)
        stack.add_named(scroll, "grid")
        stack.add_named(self.empty, "empty")
        self.grid_stack = stack
        main.set_content(stack)
        self.split.set_content(main)

        # ---- side panel
        side = Adw.ToolbarView()
        side_header = Adw.HeaderBar(show_title=False)
        side.add_top_bar(side_header)
        page = Adw.PreferencesPage()
        group = Adw.PreferencesGroup()
        frame = Gtk.Overlay()
        frame.add_css_class("login-preview")
        frame.set_size_request(-1, 190)
        self.preview = Gtk.Picture(content_fit=Gtk.ContentFit.COVER, can_shrink=True)
        self.preview.add_css_class("fx-preview")
        frame.set_child(self.preview)
        scrim = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.END, spacing=2)
        scrim.add_css_class("preview-scrim")
        self.clock = Gtk.Label(xalign=0)
        self.clock.add_css_class("preview-title")
        scrim.append(self.clock)
        self.preview_name = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.MIDDLE)
        self.preview_name.add_css_class("preview-sub")
        scrim.append(self.preview_name)
        frame.add_overlay(scrim)
        frame.set_overflow(Gtk.Overflow.HIDDEN)
        group.add(frame)
        page.add(group)

        group = Adw.PreferencesGroup(title="Effect",
                                     description="The preview shows roughly how it will look.")
        self.blur = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0.1, 1.0, 0.1)
        self.blur.set_value(self.saved["blur"])
        self.blur.set_draw_value(False)
        row = Adw.ActionRow(title="Blur")
        row.add_suffix(self.blur)
        self.blur.set_size_request(150, -1)
        group.add(row)
        self.dim = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 90, 5)
        self.dim.set_value(self.saved["dim"])
        self.dim.set_draw_value(False)
        self.dim.set_size_request(150, -1)
        row = Adw.ActionRow(title="Darken")
        row.add_suffix(self.dim)
        group.add(row)
        for s in (self.blur, self.dim):
            s.connect("value-changed", lambda *_: self.update_preview())
        model = Gtk.StringList()
        for _, label in core.DISPLAY_MODES:
            model.append(label)
        self.display = Adw.ComboRow(title="Several screens", model=model)
        keys = [k for k, _ in core.DISPLAY_MODES]
        self.display.set_selected(keys.index(self.saved["display"]))
        group.add(self.display)
        page.add(group)

        group = Adw.PreferencesGroup()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.apply_btn = Gtk.Button(label="Set as lock screen")
        self.apply_btn.add_css_class("suggested-action")
        self.apply_btn.add_css_class("pill")
        self.apply_btn.connect("clicked", self.on_apply)
        box.append(self.apply_btn)
        self.try_btn = Gtk.Button(label="Lock now to try it")
        self.try_btn.add_css_class("pill")
        self.try_btn.connect("clicked", self.on_try)
        box.append(self.try_btn)
        self.progress = Gtk.ProgressBar(visible=False, pulse_step=0.08)
        box.append(self.progress)
        self.status = Gtk.Label(wrap=True, xalign=0)
        self.status.add_css_class("dim-label")
        self.status.add_css_class("caption")
        box.append(self.status)
        group.add(box)
        page.add(group)
        side.set_content(page)
        self.split.set_sidebar(side)

        # narrow windows (tiling): the panel slides over the grid
        bp = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 720sp"))
        bp.add_setter(self.split, "collapsed", True)
        bp.add_setter(self.panel_btn, "visible", True)
        bp.add_setter(self.split, "show-sidebar", False)
        self.add_breakpoint(bp)

        self.fx_css = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), self.fx_css,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        GLib.timeout_add_seconds(20, self.tick)
        self.tick()
        self.load_folder(self.folder)
        self.connect("close-request", self.on_close)

    # ------------------------------------------------------------ grid
    def load_folder(self, folder):
        self.folder = folder
        self.title.set_subtitle(folder.replace(os.path.expanduser("~"), "~", 1))
        child = self.flow.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            self.flow.remove(child)
            child = nxt
        self.tiles = {}
        files = core.images(folder)
        self.grid_stack.set_visible_child_name("grid" if files else "empty")
        self.load_id += 1
        my = self.load_id
        for path in files:
            pic = Gtk.Picture(can_shrink=True, content_fit=Gtk.ContentFit.COVER)
            pic.set_size_request(TILE_W // 2, 110)
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            box.add_css_class("wall-tile")
            box.append(pic)
            box.set_tooltip_text(os.path.basename(path))
            child = Gtk.FlowBoxChild(child=box)
            child.path = path
            self.flow.append(child)
            self.tiles[path] = (child, pic)
            if path == self.selected:
                self.flow.select_child(child)

        def work():
            for path in files:
                if my != self.load_id:
                    return
                tex = load_texture(path, TILE_W, TILE_H)
                if tex:
                    GLib.idle_add(self.set_tile, my, path, tex)
        threading.Thread(target=work, daemon=True).start()
        self.update_preview()

    def set_tile(self, my, path, tex):
        if my == self.load_id and path in self.tiles:
            self.tiles[path][1].set_paintable(tex)
        return False

    def filter(self, child):
        q = self.search.get_text().strip().lower()
        return not q or q in os.path.basename(child.path).lower()

    def on_tile(self, flow, child):
        self.selected = child.path
        self.update_preview()

    def on_folder(self, *_):
        dialog = Gtk.FileDialog(title="Choose a folder of pictures", modal=True)
        dialog.set_initial_folder(Gio.File.new_for_path(self.folder))

        def done(d, res):
            try:
                f = d.select_folder_finish(res)
            except GLib.Error:
                return
            self.load_folder(f.get_path())
        dialog.select_folder(self, None, done)

    # ------------------------------------------------------------ preview
    def tick(self):
        self.clock.set_label(GLib.DateTime.new_now_local().format("%H:%M"))
        return True

    def update_preview(self):
        path = self.selected or core.cached_lock()
        tex = load_texture(path, 800, 500) if path else None
        self.preview.set_paintable(tex)
        if self.selected:
            self.preview_name.set_label(os.path.basename(self.selected))
        elif path:
            self.preview_name.set_label("Your current lock screen")
        else:
            self.preview_name.set_label("Pick a picture")
        blur = self.blur.get_value() * 6 if self.selected else 0
        bright = 1 - self.dim.get_value() / 100 if self.selected else 1
        css = ".fx-preview { filter: blur(%.1fpx) brightness(%.2f); }" % (blur, bright)
        if hasattr(self.fx_css, "load_from_string"):
            self.fx_css.load_from_string(css)
        else:
            self.fx_css.load_from_data(css.encode(), -1)
        self.apply_btn.set_sensitive(bool(self.selected) and not self.proc)

    # ------------------------------------------------------------ actions
    def settings(self):
        return {"path": self.folder, "last": self.selected or "",
                "blur": round(self.blur.get_value(), 1), "dim": int(self.dim.get_value()),
                "display": core.DISPLAY_MODES[self.display.get_selected()][0]}

    def on_apply(self, *_):
        if not self.selected or self.proc:
            return
        s = self.settings()
        try:
            core.save(s)
        except OSError as e:
            self.toast("Couldn't save your choices: %s" % e.strerror)
        cmd = core.build_command(self.selected, s["blur"], s["dim"], s["display"])
        try:
            self.proc = Gio.Subprocess.new(cmd, Gio.SubprocessFlags.STDOUT_PIPE |
                                           Gio.SubprocessFlags.STDERR_MERGE)
        except GLib.Error as e:
            self.proc = None
            self.status.set_label("betterlockscreen couldn't start: %s" % e.message)
            return
        self.last_line = ""
        self.progress.set_visible(True)
        self.pulse = GLib.timeout_add(120, lambda: self.progress.pulse() or True)
        self.status.set_label("Making the lock pictures. This takes a few seconds…")
        self.update_preview()
        stream = Gio.DataInputStream.new(self.proc.get_stdout_pipe())
        stream.read_line_async(GLib.PRIORITY_DEFAULT, None, self.on_line, stream)
        self.proc.wait_async(None, self.on_done)

    def on_line(self, stream, res, _):
        try:
            line, _ = stream.read_line_finish_utf8(res)
        except GLib.Error:
            return
        if line is None:
            return
        line = core.clean(line)
        if line:
            self.last_line = line
            self.status.set_label(line)
        stream.read_line_async(GLib.PRIORITY_DEFAULT, None, self.on_line, stream)

    def on_done(self, proc, res):
        try:
            proc.wait_finish(res)
        except GLib.Error:
            pass
        GLib.source_remove(self.pulse)
        self.progress.set_visible(False)
        ok = proc.get_successful()
        self.proc = None
        if ok:
            self.status.set_label("")
            self.toast("Lock screen set. It shows the next time the screen locks.")
        else:
            self.status.set_label("betterlockscreen failed: %s" % (self.last_line or "no output"))
        self.update_preview()

    def on_try(self, *_):
        try:
            Gio.Subprocess.new(["betterlockscreen", "-l", "dimblur"], Gio.SubprocessFlags.NONE)
        except GLib.Error as e:
            self.toast("Couldn't lock: %s" % e.message)

    def on_close(self, *_):
        try:
            core.save(self.settings())
        except OSError:
            pass
        return False

    def toast(self, text):
        self.toasts.add_toast(Adw.Toast(title=esc(text), timeout=5))
