#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Sidebar navigation and the settings search.

The ranking runs anywhere.  The widget tests need a display (they build a
window); without one they are skipped.
"""
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packaging/galaxy-companion/usr/lib/galaxy-companion"))

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

from galaxy_companion import navigation  # noqa: E402


def entry(title, subtitle="", context="", page="p", page_title="Page", widget=object()):
    return {"page": page, "page_title": page_title, "icon": "x", "title": title,
            "subtitle": subtitle, "context": context, "widget": widget}


class SearchTests(unittest.TestCase):
    def test_markup_is_stripped(self):
        self.assertEqual(navigation.strip_markup("<b>Fast</b> charging &amp; more"),
                         "Fast charging & more")
        self.assertEqual(navigation.strip_markup(None), "")

    def test_titles_rank_above_subtitles_and_context(self):
        entries = [
            entry("Voltage", subtitle="Battery voltage now"),
            entry("Health", context="Battery"),
            entry("Battery", widget=None, page="battery", page_title="Battery"),
            entry("Battery saver"),
        ]
        titles = [e["title"] for e in navigation.search("battery", entries)]
        self.assertEqual(titles, ["Battery", "Battery saver", "Voltage", "Health"])

    def test_every_word_must_match_and_accents_fold(self):
        entries = [entry("Límite de carga"), entry("Fast charging")]
        self.assertEqual([e["title"] for e in navigation.search("limite carga", entries)],
                         ["Límite de carga"])
        self.assertEqual(navigation.search("charging slow", entries), [])

    def test_word_prefixes(self):
        entries = [entry("Charge limit"), entry("Recharge")]
        self.assertEqual([e["title"] for e in navigation.search("char", entries)],
                         ["Charge limit"])

    def test_blank_and_limit(self):
        self.assertEqual(navigation.search("   ", [entry("Anything")]), [])
        many = [entry(f"Row {i}") for i in range(100)]
        self.assertEqual(len(navigation.search("row", many, limit=7)), 7)


def have_display():
    return bool(os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY"))


@unittest.skipUnless(have_display(), "needs a display")
class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        Adw.init()

    def build(self):
        window = Adw.ApplicationWindow()
        window.set_default_size(1000, 700)
        stack = Adw.ViewStack()

        battery = Adw.PreferencesPage()
        group = Adw.PreferencesGroup(title="Charging")
        self.limit = Adw.SwitchRow(title="Limit charging", subtitle="Stop at a level")
        hidden = Adw.ActionRow(title="Secret battery row", visible=False)
        group.add(self.limit)
        group.add(hidden)
        for i in range(30):  # enough rows that the target needs scrolling to
            group.add(Adw.ActionRow(title=f"Filler {i}"))
        self.target = Adw.ActionRow(title="Charge cycles")
        group.add(self.target)
        battery.add(group)

        home = Adw.PreferencesPage()
        home.add(Adw.PreferencesGroup())
        stack.add_titled_with_icon(home, "home", "Home", "go-home-symbolic")
        stack.add_titled_with_icon(battery, "battery", "Battery", "battery-good-symbolic")
        nav = navigation.Navigation(window, stack)
        window.set_content(nav.split_view)
        window.present()
        return window, stack, nav

    def spin(self, seconds=0.3):
        context = GLib.MainContext.default()
        deadline = GLib.get_monotonic_time() + int(seconds * 1e6)
        while GLib.get_monotonic_time() < deadline:
            context.iteration(False)

    def test_sidebar_lists_pages_and_follows_the_stack(self):
        window, stack, nav = self.build()
        self.assertEqual(sorted(nav.rows), ["battery", "home"])
        stack.set_visible_child_name("battery")
        self.assertIs(nav.page_list.get_selected_row(), nav.rows["battery"])
        self.assertEqual(nav.content_title.get_title(), "Battery")
        nav.page_list.emit("row-activated", nav.rows["home"])
        self.assertEqual(stack.get_visible_child_name(), "home")
        window.destroy()

    def test_search_finds_rows_skips_hidden_and_opens_the_page(self):
        window, stack, nav = self.build()
        self.spin()
        nav.search_button.set_active(True)
        nav.search_entry.set_text("battery")
        nav._search_changed(nav.search_entry)
        titles = [e["title"] for e in nav.result_entries]
        self.assertEqual(titles[0], "Battery")             # the page itself first
        self.assertNotIn("Secret battery row", titles)     # hidden rows are not settings
        nav.search_entry.set_text("cycles")
        nav._search_changed(nav.search_entry)
        self.assertEqual(nav.sidebar_stack.get_visible_child_name(), "results")
        row = nav.result_list.get_row_at_index(0)
        self.assertEqual(row.entry["widget"], self.target)
        nav.result_list.emit("row-activated", row)
        self.spin()
        self.assertEqual(stack.get_visible_child_name(), "battery")
        self.assertTrue(self.target.has_css_class("search-highlight"))
        scrolled = self.target.get_ancestor(Gtk.ScrolledWindow)
        self.assertGreater(scrolled.get_vadjustment().get_value(), 0)
        nav.search_entry.set_text("zzzz nothing")
        nav._search_changed(nav.search_entry)
        self.assertEqual(nav.sidebar_stack.get_visible_child_name(), "empty")
        nav.search_button.set_active(False)
        self.assertEqual(nav.sidebar_stack.get_visible_child_name(), "pages")
        self.assertEqual(nav.search_entry.get_text(), "")
        window.destroy()


if __name__ == "__main__":
    unittest.main()
