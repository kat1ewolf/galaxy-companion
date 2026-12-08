# SPDX-License-Identifier: MIT
"""The window's navigation, laid out like GNOME Settings.

A sidebar lists the pages; the selected page fills the rest of the window
under a header bar that carries its title.  A narrow window (a phone, or a
tablet split in two) shows one of the two at a time, with a back button, as
Settings does.

The search button at the top left of the sidebar, or typing anywhere,
searches every setting: the titles and subtitles of the rows and groups on
every page, collected from the pages themselves when the search runs, so a
new row is searchable without being listed here.  Results replace the page
list; choosing one opens its page, scrolls to the row and highlights it.
"""
import html
import re

from gi.repository import Adw, Gdk, GLib, GObject, Graphene, Gtk, Pango

from .i18n import _

SIDEBAR_BREAKPOINT = "max-width: 600sp"
MAX_RESULTS = 60
HIGHLIGHT_SECONDS = 2

_CSS = """
row.search-highlight, box.search-highlight {
  background-color: alpha(@accent_bg_color, 0.25);
  transition: background-color 400ms;
}
"""
_css_loaded = False

_TAGS = re.compile(r"<[^>]+>")


def strip_markup(text):
    """Plain text of a row title, which may use Pango markup."""
    if not text:
        return ""
    return " ".join(html.unescape(_TAGS.sub("", text)).split())


def _hidden(widget, root):
    """True when the widget, or anything between it and the page, is hidden."""
    while widget is not None and widget is not root:
        if not widget.get_visible():
            return True
        widget = widget.get_parent()
    return False


def _children(widget):
    child = widget.get_first_child()
    while child is not None:
        yield child
        child = child.get_next_sibling()


def entries_for_page(page_widget, page_name, page_title, icon_name):
    """Every searchable setting on one page, in the order it appears."""
    found = [{"page": page_name, "page_title": page_title, "icon": icon_name,
              "title": page_title, "subtitle": "", "context": "", "widget": None}]

    def walk(widget, group_title):
        for child in _children(widget):
            if not child.get_visible():
                continue
            if isinstance(child, Adw.PreferencesGroup):
                title = strip_markup(child.get_title())
                if title:
                    found.append({"page": page_name, "page_title": page_title,
                                  "icon": icon_name, "title": title,
                                  "subtitle": strip_markup(child.get_description() or ""),
                                  "context": "", "widget": child})
                walk(child, title or group_title)
                continue
            if isinstance(child, Adw.PreferencesRow):
                title = strip_markup(child.get_title())
                if title:
                    subtitle = ""
                    if isinstance(child, (Adw.ActionRow, Adw.ExpanderRow)):
                        subtitle = strip_markup(child.get_subtitle() or "")
                    found.append({"page": page_name, "page_title": page_title,
                                  "icon": icon_name, "title": title, "subtitle": subtitle,
                                  "context": group_title, "widget": child})
                # An expander's own rows are settings too.
                walk(child, title or group_title)
                continue
            walk(child, group_title)

    walk(page_widget, "")
    return found


def entries_for_stack(stack):
    """Every searchable setting on every page of an Adw.ViewStack."""
    found = []
    pages = stack.get_pages()
    for index in range(pages.get_n_items()):
        page = pages.get_item(index)
        if not page.get_visible():
            continue
        found += entries_for_page(page.get_child(), page.get_name(), page.get_title(),
                                  page.get_icon_name())
    return found


def _matches(query, text):
    return bool(text) and GLib.str_match_string(query, text, True)


def search(query, entries, limit=MAX_RESULTS):
    """The entries matching every word of `query`, best first.

    Words match the start of words in the title, its subtitle, its group or
    its page, ignoring case and accents ("bat" finds "Battery", "carga"
    finds "Límite de carga").  Title matches rank above the rest.
    """
    query = query.strip()
    if not query:
        return []
    ranked = []
    for order, entry in enumerate(entries):
        if _matches(query, entry["title"]):
            rank = 0 if entry["widget"] is None else 1
        elif _matches(query, entry["subtitle"]):
            rank = 2
        elif _matches(query, f'{entry["title"]} {entry["subtitle"]} {entry["context"]} '
                             f'{entry["page_title"]}'):
            rank = 3
        else:
            continue
        ranked.append((rank, order, entry))
    ranked.sort(key=lambda item: (item[0], item[1]))
    return [entry for _rank, _order, entry in ranked[:limit]]


def _ensure_css():
    global _css_loaded
    if _css_loaded:
        return
    display = Gdk.Display.get_default()
    if display is None:
        return
    provider = Gtk.CssProvider()
    provider.load_from_string(_CSS)
    Gtk.StyleContext.add_provider_for_display(display, provider,
                                              Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    _css_loaded = True


def reveal(widget):
    """Scroll `widget` into view on its page and highlight it briefly."""
    scrolled = widget.get_ancestor(Gtk.ScrolledWindow)
    if scrolled is not None and scrolled.get_child() is not None:
        ok, point = widget.compute_point(scrolled.get_child(), Graphene.Point())
        if ok:
            adjustment = scrolled.get_vadjustment()
            target = max(0, point.y - 24)
            adjustment.set_value(min(target, adjustment.get_upper() - adjustment.get_page_size()))
    _ensure_css()
    widget.add_css_class("search-highlight")
    GLib.timeout_add_seconds(HIGHLIGHT_SECONDS,
                             lambda: (widget.remove_css_class("search-highlight"), False)[1])
    if widget.get_focusable():
        widget.grab_focus()


class Navigation(GObject.Object):
    """The sidebar, its search, and the split view around the pages."""

    def __init__(self, window, stack, end_widget=None):
        super().__init__()
        self.window = window
        self.stack = stack
        self.rows = {}
        self.result_entries = []

        # -- sidebar: header with the search button, page list or results --
        self.search_button = Gtk.ToggleButton(icon_name="edit-find-symbolic",
                                              tooltip_text=_("Search"))
        sidebar_header = Adw.HeaderBar()
        sidebar_header.pack_start(self.search_button)
        if end_widget is not None:
            sidebar_header.pack_end(end_widget)

        self.search_entry = Gtk.SearchEntry(placeholder_text=_("Search settings"), hexpand=True)
        self.search_bar = Gtk.SearchBar(child=self.search_entry, show_close_button=False)
        self.search_bar.connect_entry(self.search_entry)
        self.search_bar.set_key_capture_widget(window)
        self.search_button.bind_property("active", self.search_bar, "search-mode-enabled",
                                         GObject.BindingFlags.BIDIRECTIONAL
                                         | GObject.BindingFlags.SYNC_CREATE)
        self.search_entry.connect("search-changed", self._search_changed)
        self.search_entry.connect("activate", self._search_activate)
        self.search_entry.connect("stop-search", lambda *_a: self.search_button.set_active(False))
        self.search_bar.connect("notify::search-mode-enabled", self._search_mode_changed)

        self.page_list = Gtk.ListBox(css_classes=["navigation-sidebar"])
        pages = stack.get_pages()
        for index in range(pages.get_n_items()):
            page = pages.get_item(index)
            row = self._row(page.get_icon_name(), page.get_title())
            row.page_name = page.get_name()
            dot = Gtk.Image(icon_name="media-record-symbolic", pixel_size=10,
                            css_classes=["accent"], valign=Gtk.Align.CENTER)
            page.bind_property("needs-attention", dot, "visible", GObject.BindingFlags.SYNC_CREATE)
            # Pages that come and go (Android apps) hide their row with them.
            page.bind_property("visible", row, "visible", GObject.BindingFlags.SYNC_CREATE)
            row.get_child().append(dot)
            self.rows[page.get_name()] = row
            self.page_list.append(row)
        self.page_list.connect("row-activated", self._page_activated)

        self.result_list = Gtk.ListBox(css_classes=["navigation-sidebar"])
        self.result_list.connect("row-activated", self._result_activated)
        no_results = Adw.StatusPage(icon_name="edit-find-symbolic", title=_("No Results Found"),
                                    description=_("Try a different search."),
                                    css_classes=["compact"])

        self.sidebar_stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.sidebar_stack.add_named(self._scrolled(self.page_list), "pages")
        self.sidebar_stack.add_named(self._scrolled(self.result_list), "results")
        self.sidebar_stack.add_named(no_results, "empty")

        sidebar = Adw.ToolbarView(content=self.sidebar_stack)
        sidebar.add_top_bar(sidebar_header)
        sidebar.add_top_bar(self.search_bar)
        self.sidebar_page = Adw.NavigationPage(title="Galaxy Companion", child=sidebar,
                                               tag="sidebar")

        # -- content: the page under a header bar with its title ------------
        self.content_title = Adw.WindowTitle()
        content_header = Adw.HeaderBar(title_widget=self.content_title)
        content = Adw.ToolbarView(content=stack)
        content.add_top_bar(content_header)
        self.content_page = Adw.NavigationPage(title="", child=content, tag="content")

        self.split_view = Adw.NavigationSplitView(sidebar=self.sidebar_page,
                                                  content=self.content_page,
                                                  min_sidebar_width=260, max_sidebar_width=340)
        breakpoint = Adw.Breakpoint.new(Adw.BreakpointCondition.parse(SIDEBAR_BREAKPOINT))
        breakpoint.add_setter(self.split_view, "collapsed", True)
        window.add_breakpoint(breakpoint)

        stack.connect("notify::visible-child-name", self._page_changed)
        self._page_changed()

    # -- building --------------------------------------------------------------

    @staticmethod
    def _row(icon_name, title, subtitle=None):
        box = Gtk.Box(spacing=12)
        box.append(Gtk.Image(icon_name=icon_name or "applications-system-symbolic"))
        labels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True,
                         valign=Gtk.Align.CENTER)
        labels.append(Gtk.Label(label=title, xalign=0, ellipsize=Pango.EllipsizeMode.END))
        if subtitle:
            labels.append(Gtk.Label(label=subtitle, xalign=0, ellipsize=Pango.EllipsizeMode.END,
                                    css_classes=["caption", "dim-label"]))
        box.append(labels)
        return Gtk.ListBoxRow(child=box)

    @staticmethod
    def _scrolled(child):
        return Gtk.ScrolledWindow(child=child, hscrollbar_policy=Gtk.PolicyType.NEVER,
                                  vexpand=True)

    # -- pages -----------------------------------------------------------------

    def _page_changed(self, *_args):
        name = self.stack.get_visible_child_name()
        page = self.stack.get_page(self.stack.get_visible_child()) if name else None
        title = page.get_title() if page is not None else ""
        self.content_title.set_title(title)
        self.content_page.set_title(title)
        row = self.rows.get(name)
        if row is not None and self.page_list.get_selected_row() is not row:
            self.page_list.select_row(row)

    def show_page(self, name):
        self.stack.set_visible_child_name(name)
        self.split_view.set_show_content(True)

    def _page_activated(self, _list, row):
        self.show_page(row.page_name)

    # -- search ----------------------------------------------------------------

    def _search_mode_changed(self, *_args):
        if not self.search_bar.get_search_mode():
            self.search_entry.set_text("")
            self.sidebar_stack.set_visible_child_name("pages")

    def _search_changed(self, entry):
        query = entry.get_text()
        while (child := self.result_list.get_first_child()) is not None:
            self.result_list.remove(child)
        if not query.strip():
            self.result_entries = []
            self.sidebar_stack.set_visible_child_name("pages")
            return
        self.result_entries = search(query, entries_for_stack(self.stack))
        if not self.result_entries:
            self.sidebar_stack.set_visible_child_name("empty")
            return
        for entry_ in self.result_entries:
            if entry_["widget"] is None:
                row = self._row(entry_["icon"], entry_["title"])
            else:
                where = " › ".join(part for part in (entry_["page_title"], entry_["context"])
                                   if part)
                row = self._row(entry_["icon"], entry_["title"], where)
            row.entry = entry_
            self.result_list.append(row)
        self.sidebar_stack.set_visible_child_name("results")

    def _search_activate(self, _entry):
        row = self.result_list.get_row_at_index(0)
        if row is not None and self.sidebar_stack.get_visible_child_name() == "results":
            self._result_activated(self.result_list, row)

    def _result_activated(self, _list, row):
        entry = row.entry
        self.show_page(entry["page"])
        widget = entry["widget"]
        if widget is not None:
            # After the page has been allocated, so its rows have positions.
            GLib.idle_add(lambda: (reveal(widget), False)[1])
