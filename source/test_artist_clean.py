import os
import queue
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from artist_clean import plan_clean, execute_clean, folder_name
from tag_matching import compare_tags
import mp3_duplikaty as app


class GroupTests(unittest.TestCase):
    def make(self, root, name, data=b"music"):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def test_existing_new_and_album_folders(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t).resolve()
            self.make(root, "Queen/song.mp3", b"existing")
            self.make(root, "Queen/Album/old.mp3")
            move = self.make(root, "Inbox/song.mp3", b"other")
            create = self.make(root, "new.mp3")
            missing = self.make(root, "unknown.mp3")
            excluded = [self.make(root, "Duplikaty/copy.mp3"), self.make(root, "Koncertowe/live.mp3"),
                        self.make(root, "Chosen/live.mp3")]
            tags = lambda p: {"TPE1": "queen" if p.name != "new.mp3" else "Pink Floyd"} if p != missing else {}
            plan = plan_clean(root, tags, root / "Chosen")
            self.assertEqual(plan.already, 2)
            self.assertEqual(plan.missing, 1)
            self.assertEqual(len(plan.tasks), 2)
            self.assertFalse((root / "Pink Floyd").exists())
            moved, errors, cancelled = execute_clean(plan)
            self.assertEqual(len(moved), 2, errors)
            self.assertFalse(errors)
            self.assertFalse(cancelled)
            self.assertTrue((root / "Queen/song_1.mp3").is_file())
            self.assertEqual((root / "Queen/song.mp3").read_bytes(), b"existing")
            self.assertEqual((root / "Pink Floyd/new.mp3").read_bytes(), b"music")
            self.assertFalse(move.exists())
            self.assertFalse(create.exists())
            self.assertTrue(missing.exists())
            self.assertTrue(all(p.exists() for p in excluded))

    def test_ambiguous_and_new_case_variants(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t).resolve()
            (root / "A/Artist").mkdir(parents=True)
            (root / "B/Artist").mkdir(parents=True)
            self.make(root, "song.mp3")
            self.make(root, "two.mp3")
            self.make(root, "three.mp3")
            values = {"song.mp3": "Artist", "two.mp3": "ABBA", "three.mp3": "abba"}
            plan = plan_clean(root, lambda p: {"TPE1": values[p.name]})
            self.assertEqual(plan.ambiguous, 1)
            self.assertEqual(len({task.directory for task in plan.tasks}), 1)
            self.assertEqual(len(plan.tasks), 2)

    def test_nested_existing_and_safe_names(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t).resolve()
            (root / "Rock/AC-DC").mkdir(parents=True)
            self.make(root, "track.mp3")
            plan = plan_clean(root, lambda p: {"TPE1": "AC/DC"})
            self.assertEqual(plan.tasks[0].directory, root / "Rock/AC-DC")
            self.assertEqual(folder_name("CON"), "_CON")
            self.assertEqual(folder_name(".."), "")
            self.assertEqual(folder_name("AC/DC"), "AC-DC")

    def test_changed_file_and_cancel(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t).resolve()
            original = self.make(root, "song.mp3")
            plan = plan_clean(root, lambda p: {"TPE1": "Artist"})
            original.write_bytes(b"changed")
            moved, errors, _ = execute_clean(plan)
            self.assertFalse(moved)
            self.assertEqual(len(errors), 1)
            self.assertEqual(original.read_bytes(), b"changed")
            plan = plan_clean(root, lambda p: {"TPE1": "Artist"})
            moved, errors, cancelled = execute_clean(plan, lambda: True)
            self.assertTrue(cancelled)
            self.assertFalse(moved)
            self.assertTrue(original.exists())

    def test_sanitized_collision(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t).resolve()
            self.make(root, "one.mp3")
            self.make(root, "two.mp3")
            plan = plan_clean(root, lambda p: {"TPE1": "A/B" if p.name == "one.mp3" else "A:B"})
            self.assertEqual(plan.ambiguous, 2)
            self.assertFalse(plan.tasks)


class TagTests(unittest.TestCase):
    def tags(self, title, artist):
        return {"TIT2": title, "TPE1": artist}

    def test_audio_then_tags(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            for name in ("a.mp3", "b.mp3", "c.mp3", "d.mp3"):
                (root / name).write_bytes(name.encode())
            values = {"a.mp3": self.tags("Song", "Artist"), "b.mp3": self.tags("song", "artist"),
                      "c.mp3": self.tags("Other", "Artist"), "d.mp3": self.tags("song", "artist")}
            worker = app.App.__new__(app.App)
            worker.events = queue.Queue()
            worker.cancel_event = threading.Event()
            phases = []
            def compare_audio(a, b):
                phases.append("audio")
                # d has same tags but completely different audio.
                return .95 if 4 not in (a[1][0], b[1][0]) else .1
            def compare_metadata(a, b):
                phases.append("tag")
                return compare_tags(a, b)
            with patch.object(app, "decode_audio", side_effect=lambda p,*_: p.read_bytes()), \
                 patch.object(app, "chromaprint_signature", side_effect=lambda p,*_: (100,[ord(p.stem)-96]*32)), \
                 patch.object(app, "read_id3_tags", side_effect=lambda p: values[p.name]), \
                 patch.object(app, "read_mp3_quality", return_value={}), \
                 patch.object(app, "fingerprint_similarity", side_effect=compare_audio), \
                 patch.object(app, "compare_tags", side_effect=compare_metadata):
                worker._scan_worker(root, "", "", .82)
            self.assertEqual(phases[:6], ["audio"]*6)
            self.assertTrue(all(phase == "tag" for phase in phases[6:]))
            done = list(worker.events.queue)[-1]
            self.assertIsNone(done[5])
            rows = {r[0]["path"].name: r for r in done[1]}
            self.assertNotIn("d.mp3", rows)
            self.assertFalse(rows["c.mp3"][3])
            self.assertEqual(rows["c.mp3"][0]["duplicate_tag_status"], "conflict")
            self.assertTrue(rows["b.mp3"][3])
            self.assertEqual(rows["b.mp3"][0]["duplicate_tag_status"], "match")
            self.assertTrue(worker.is_suggested(rows["b.mp3"][0], rows["b.mp3"][1], rows["b.mp3"][3]))
            self.assertFalse(worker.is_suggested(rows["c.mp3"][0], rows["c.mp3"][1], rows["c.mp3"][3]))

    def test_identical_audio_with_different_tags(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            for name in ("a.mp3", "b.mp3"):
                (root / name).write_bytes(b"audio")
            worker = app.App.__new__(app.App)
            worker.events = queue.Queue()
            worker.cancel_event = threading.Event()
            with patch.object(app, "decode_audio", return_value=b"identical"), \
                 patch.object(app, "chromaprint_signature", return_value=(100,[0]*32)), \
                 patch.object(app, "read_id3_tags", side_effect=lambda p: self.tags(p.stem,"Artist")), \
                 patch.object(app, "read_mp3_quality", return_value={}):
                worker._scan_worker(root, "", "", .82)
            done = list(worker.events.queue)[-1]
            self.assertIsNone(done[5])
            row = next(r for r in done[1] if r[3])
            self.assertEqual(row[2], "100.0%")
            self.assertEqual(row[0]["duplicate_tag_status"], "conflict")
            self.assertFalse(worker.is_suggested(row[0], row[1], row[3]))


if __name__ == "__main__":
    unittest.main()
