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
            root = tk.Tk()
            app = m.App(root)
            try:
                root.geometry("1040x660")
                root.update()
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
                for view in ("duplicates", "live", "review"):
                    app.set_filter(view)
                    assert len(app.tree.get_children()) == 1, view
                app.select_concerts()
                assert app.selected_paths() == [live["path"]]
                app.select_suggested_duplicates()
                assert app.selected_paths() == [studio["path"]]
                app.toggle_theme()
                root.update()
                app.toggle_theme()
                root.update()
            finally:
                root.destroy()
