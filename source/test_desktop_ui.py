"""Windows desktop smoke test: widget construction, resize, filtering and theme changes."""
import os
import tempfile
import tkinter as tk
from pathlib import Path
from unittest.mock import patch

import mp3_duplikaty as m


def item(path, tags):
    return {"path": path, "tags": tags, "size": 20, "mtime_ns": 0, "fp": (0, []), "quality": {}}


with tempfile.TemporaryDirectory() as temp:
    with patch.object(m, "settings_path", return_value=Path(temp) / "settings.json"):
        for lang in ("pl", "en"):
            m.LANGUAGE = lang
            root = m.create_root()
            app = m.App(root)
            try:
                root.geometry("1040x660")
                root.update()
                assert root.winfo_class().casefold() == m.APP_WM_CLASS.casefold(), root.winfo_class()
                assert root.title() == m.APP_TITLE
                assert [icon.width() for icon in root._app_icons] == [256, 48]
                if m.sys.platform.startswith("linux"):
                    import subprocess
                    identity = subprocess.check_output(["xprop", "-name", m.APP_TITLE, "WM_CLASS", "_NET_WM_ICON"], text=True)
                    assert m.APP_WM_CLASS.casefold() in identity.casefold(), identity
                    assert "_NET_WM_ICON(CARDINAL)" in identity, identity[:300]
                    print("X11 WM_CLASS and window icon verified:", identity.splitlines()[0])
                assert "\n" in app.concert_btn.cget("text")
                assert app.concert_btn.winfo_ismapped()
                assert app.clean_btn.winfo_ismapped()
                assert app.clean_btn.cget("text") == ("Grupuj" if lang == "pl" else "Group")
                assert app.clean_btn.winfo_rootx() + app.clean_btn.winfo_width() <= root.winfo_rootx() + root.winfo_width()
                assert "tag_comparison" in app.tree["columns"]
                assert app.style.layout("GlassTileBlue.TButton") == app.style.layout("TButton")
                assert app.style.lookup("GlassTileBlue.TButton", "foreground") == "#FFFFFF"
                assert app.style.lookup("GlassTileBlue.TButton", "background") == "#245A87"
                assert app.style.lookup("GlassTileBlue.TButton", "relief", ("pressed",)) == "sunken"
                assert app.move_live_btn.winfo_ismapped()
                assert app.concert_btn.winfo_rootx() + app.concert_btn.winfo_width() <= root.winfo_rootx() + root.winfo_width()
                assert app.move_live_btn.winfo_rootx() + app.move_live_btn.winfo_width() <= root.winfo_rootx() + root.winfo_width()
                assert app.move_live_btn.winfo_rooty() + app.move_live_btn.winfo_height() <= root.winfo_rooty() + root.winfo_height()
                studio = item(Path(temp) / "Song.mp3", {})
                studio["duplicate_tag_status"] = "match"
                live = item(Path(temp) / "Song (Live).mp3", {})
                review = item(Path(temp) / "Live and Let Die.mp3", {})
                app.scanned_items = [studio, live, review]
                app.results = [(studio, "DUPLIKAT — podobny utwór", "90%", True)]
                app.render_inventory()
                assert len(app.tree.get_children()) == 3
                root.update()
                initial_widths = {c: app.tree.column(c, "width") for c in ("path", "tags")}
                assert all(width >= 340 for width in initial_widths.values()), initial_widths
                assert all(app.tree.column(c, "minwidth") >= 340 for c in ("path", "tags"))
                assert all(not app.tree.column(c, "stretch") for c in app.tree["columns"])
                # Shrinking the window must not crush either text column.
                root.geometry("980x620")
                root.update()
                assert {c: app.tree.column(c, "width") for c in initial_widths} == initial_widths
                assert app.tree.xview()[1] < 1.0, app.tree.xview()
                app.tree.xview_moveto(1.0)
                root.update()
                assert app.tree.xview()[0] > 0.0, app.tree.xview()
                app.tree.xview_moveto(0.0)
                # A manually resized column survives a filter refresh; a
                # double-click/autofit resets that override.
                app._manual_tree_widths["path"] = initial_widths["path"] + 85
                app.set_filter("all")
                root.update()
                assert app.tree.column("path", "width") == initial_widths["path"] + 85
                app._fit_tree_columns("path")
                assert "path" not in app._manual_tree_widths
                assert app.tree.column("path", "width") >= 340
                # Long values can be read in the native tooltip.
                row = app.tree.get_children()[0]
                app._cell_tip_target = (row, "path")
                app._show_cell_tooltip(row, "path")
                root.update()
                assert app._cell_tip is not None
                assert app.tree.set(row, "path") in app._cell_tip.winfo_children()[0].cget("text")
                app._hide_cell_tooltip()
                assert app._cell_tip is None
                root.geometry("1040x660")
                root.update()
                for view in ("duplicates", "live", "review"):
                    app.set_filter(view)
                    assert len(app.tree.get_children()) == 1, view
                app.select_concerts()
                assert app.selected_paths() == [live["path"]]
                app.select_suggested_duplicates()
                assert app.selected_paths() == [studio["path"]]
                app.toggle_theme()
                root.update()
                assert app.tree.column("path", "width") >= 340
                assert app.tree.column("tags", "width") >= 340
                app.toggle_theme()
                root.update()
                assert app.tree.column("path", "width") >= 340
                assert app.tree.column("tags", "width") >= 340
                # Cancellation after fingerprinting must show the whole
                # inventory, even when the previous view was an empty filter.
                app.scanned_items = [dict(x, hash="test", fp=(120, [0]*32)) for x in (studio, live, review)]
                app.results = []
                app.is_scanning = True
                app.scan_mode = "duplicates"
                app.set_filter("duplicates")
                assert not app.tree.get_children()
                app.finish_scan([], [], 3, 3, None, True)
                root.update()
                assert app.filter_name == "all"
                assert len(app.scanned_items) == len(app.tree.get_children()) == 3
                assert len(app.cache_items) == 3
                assert not app.tree.selection()
                assert not app.duplicate_scan_valid
                assert app.stop_btn.instate(("disabled",))
                # Same behavior for an exception after files were streamed.
                app.scan_mode = "duplicates"
                app.is_scanning = True
                app.set_filter("duplicates")
                with patch.object(m.messagebox, "showerror"):
                    app.finish_scan([], [], 3, 3, "test error", False)
                assert len(app.tree.get_children()) == 3
                assert app.filter_name == "all"
            finally:
                root.destroy()


