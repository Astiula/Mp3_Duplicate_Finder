import os
import queue
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import concerts
import mp3_duplikaty as app


class ConcertTests(unittest.TestCase):
    def test_explicit_and_ambiguous(self):
        for path, tags in [
            ("Song (Live).mp3", {}),
            ("Song - Live.mp3", {}),
            ("Song.mp3", {"TALB": "Live at Wembley"}),
            ("Song.mp3", {"COMM": "Nagranie na żywo"}),
            ("Song.mp3", {"TIT2": "Track [LIVE]"}),
        ]:
            with self.subTest(path=path, tags=tags):
                self.assertEqual(concerts.classify(path, tags)[0], concerts.LIVE)
        self.assertEqual(concerts.classify("Live and Let Die.mp3")[0], concerts.REVIEW)
        self.assertEqual(concerts.classify("Song.mp3", {"TPE1": "Live"})[0], concerts.OTHER)
        self.assertEqual(concerts.classify("Song (Live).mp3", {"COMM": "not live"})[0], concerts.REVIEW)
        self.assertEqual(concerts.classify("Song.mp3")[0], concerts.OTHER)

    def test_audio_metadata(self):
        live = {"title": "Song (Live)", "artists": [{"name": "Artist"}], "id": "live-1"}
        studio = {"title": "Song", "artists": [{"name": "Artist"}], "id": "studio-1"}
        tags = {"TIT2": "Song (Live)", "TPE1": "Artist"}
        v = concerts.assess_lookup(tags, [(.95, live)])
        self.assertEqual(v["status"], "match")
        self.assertEqual(concerts.item_category({"path": "Song.mp3", "tags": tags, "verification": v})[0], concerts.LIVE)
        self.assertEqual(concerts.assess_lookup(tags, [(.96, studio)])["status"], "different")
        v = concerts.assess_lookup(tags, [(.96, studio), (.95, live)])
        self.assertEqual(v["status"], "ambiguous")
        self.assertEqual(concerts.item_category({"path": "Song.mp3", "tags": tags, "verification": v})[0], concerts.REVIEW)
        v = concerts.assess_lookup({}, [(.97, live)])
        self.assertEqual(concerts.item_category({"path": "Song.mp3", "tags": {}, "verification": v})[0], concerts.REVIEW)
        self.assertEqual(concerts.assess_lookup(tags, [(.70, live)])["status"], "unknown")

    def test_move_collision(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "song.mp3"
            source.write_bytes(b"new")
            destination = root / "Koncertowe"
            destination.mkdir()
            existing = destination / source.name
            existing.write_bytes(b"original")
            moved = concerts.safe_move(source, destination)
            self.assertEqual(moved.name, "song_1.mp3")
            self.assertEqual(moved.read_bytes(), b"new")
            self.assertEqual(existing.read_bytes(), b"original")
            self.assertFalse(source.exists())
            with self.assertRaises(ValueError):
                concerts.safe_move(moved, destination)

    def test_failed_copy_keeps_source(self):
        import errno
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "song.mp3"
            source.write_bytes(b"music")
            dest = root / "out"
            # Simulate different volumes and copy failure on either OS.
            with patch("pathlib.Path.rename", side_effect=OSError(errno.EXDEV, "cross device")), \
                 patch("os.link", side_effect=OSError(errno.EXDEV, "cross device")), \
                 patch("shutil.copyfileobj", side_effect=OSError("disk full")):
                with self.assertRaises(OSError):
                    concerts.safe_move(source, dest)
            self.assertEqual(source.read_bytes(), b"music")
            self.assertEqual(list(dest.iterdir()), [])

    def test_concert_worker_exclusions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Koncertowe").mkdir()
            (root / "Duplikaty").mkdir()
            (root / "Chosen").mkdir()
            for name in ["Song (Live).mp3", "Song.mp3", "Koncertowe/existing.mp3",
                         "Duplikaty/dup.mp3", "Chosen/live.mp3"]:
                (root / name).write_bytes(b"dummy")
            worker = app.App.__new__(app.App)
            worker.events = queue.Queue()
            worker.cancel_event = threading.Event()
            worker.prior_duplicate_valid = False
            with patch.object(app, "read_id3_tags", return_value={}), patch.object(app, "read_mp3_quality", return_value={}):
                worker._concert_worker(root, root / "Chosen", {}, [])
            events = list(worker.events.queue)
            done = events[-1]
            self.assertEqual(done[0], "done")
            self.assertIsNone(done[5])
            self.assertEqual(len(done[2]), 2)
            self.assertEqual({concerts.item_category(item)[0] for item in done[2]}, {"live", "other"})

    def test_fingerprint_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ["Song.mp3", "Song (Live).mp3", "Song copy.mp3"]:
                (root / name).write_bytes(name.encode())
            worker = app.App.__new__(app.App)
            worker.events = queue.Queue()
            worker.cancel_event = threading.Event()
            with patch.object(app, "decode_audio", side_effect=lambda path, *_: path.read_bytes()), \
                 patch.object(app, "chromaprint_signature", return_value=(100, [0]*32)), \
                 patch.object(app, "read_id3_tags", side_effect=lambda path: {"TIT2": "Song (Live)" if "Live" in path.name else "Song", "TPE1": "Artist"}), \
                 patch.object(app, "read_mp3_quality", return_value={}), \
                 patch.object(app, "fingerprint_similarity", return_value=1.0) as similarity:
                worker._scan_worker(root, "", "", .82)
            done = list(worker.events.queue)[-1]
            self.assertIsNone(done[5])
            self.assertEqual(similarity.call_count, 3)
            self.assertEqual(len(done[1]), 3)
            live = next(row for row in done[1] if concerts.item_category(row[0])[0] == concerts.LIVE)
            self.assertEqual(live[0]["duplicate_tag_status"], "live")
            self.assertFalse(live[3])
            self.assertEqual(sum(row[3] for row in done[1]), 1)


if __name__ == "__main__":
    unittest.main()
