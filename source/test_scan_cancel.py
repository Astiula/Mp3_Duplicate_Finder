"""Regression tests for interrupted scans and private AcoustID settings."""
import json
import os
import queue
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
import mp3_duplikaty as m


class CancelTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for name in ("a.mp3", "b.mp3", "c.mp3"):
            (self.root / name).write_bytes(name.encode())
        self.worker = m.App.__new__(m.App)
        self.worker.events = queue.Queue()
        self.worker.cancel_event = threading.Event()

    def scan(self, compare=None, compare_tags=None, decode=None):
        with patch.object(m, "decode_audio", side_effect=decode or (lambda p,*_: p.read_bytes())), \
             patch.object(m, "chromaprint_signature", return_value=(100,[0]*32)), \
             patch.object(m, "read_id3_tags", return_value={"TIT2":"Track","TPE1":"Artist"}), \
             patch.object(m, "read_mp3_quality", return_value={}), \
             patch.object(m, "fingerprint_similarity", side_effect=compare or (lambda *_:.95)), \
             patch.object(m, "compare_tags", side_effect=compare_tags or (lambda *_:"match")):
            self.worker._scan_worker(self.root, "", "", .82)
        events = list(self.worker.events.queue)
        self.assertEqual(events[-1][0], "done")
        return events[-1]

    def test_cancel_during_audio_comparison_keeps_all_fingerprints(self):
        def compare(*_):
            self.worker.cancel_event.set()
            return .95
        done = self.scan(compare=compare)
        self.assertTrue(done[6])
        self.assertEqual(len(done[2]), 3)
        self.assertEqual(done[3:5], (3,3))
        self.assertEqual(done[1], [])
        self.assertTrue(all(i["hash"] and i["fp"][1] for i in done[2]))

    def test_cancel_during_tag_phase_keeps_complete_inventory(self):
        def tags(*_):
            self.worker.cancel_event.set()
            return "match"
        done = self.scan(compare_tags=tags)
        self.assertTrue(done[6])
        self.assertEqual(len(done[2]), 3)
        self.assertEqual(done[1], [])

    def test_cancel_decoding_keeps_previously_scanned_items(self):
        def decode(path,*_):
            if path.name == "b.mp3":
                self.worker.cancel_event.set()
                raise InterruptedError()
            return path.read_bytes()
        done = self.scan(decode=decode)
        self.assertTrue(done[6])
        self.assertEqual([i["path"].name for i in done[2]], ["a.mp3"])

    def test_comparison_error_keeps_inventory(self):
        def compare(*_):
            raise RuntimeError("comparison failure")
        done = self.scan(compare=compare)
        self.assertEqual(done[5],"comparison failure")
        self.assertEqual(len(done[2]),3)

    def test_merge_retains_unchanged_previous_items_not_changed_or_deleted(self):
        original=[]
        for path in self.root.glob("*.mp3"):
            stat=path.stat()
            original.append(dict(path=path,size=stat.st_size,mtime_ns=stat.st_mtime_ns,
                                 hash="old",fp=(10,[0]*32),duplicate_tag_status="match"))
        a=next(x for x in original if x["path"].name=="a.mp3")
        b=self.root/"b.mp3"
        b.write_bytes(b"changed")
        (self.root/"c.mp3").unlink()
        merged=m.interrupted_inventory(original, [], [], self.root)
        self.assertEqual([i["path"].name for i in merged], ["a.mp3"])
        self.assertNotIn("duplicate_tag_status",merged[0])
        updated=dict(a, hash="new")
        merged=m.interrupted_inventory(original,[a],[updated],self.root)
        self.assertEqual(len(merged),1)
        self.assertEqual(merged[0]["hash"],"new")

    def test_empty_final_event_does_not_discard_streamed_rows(self):
        item={"path": self.root/"a.mp3", "hash":"cached", "fp":(10,[1]*32)}
        merged=m.interrupted_inventory([], [item], [], self.root)
        self.assertEqual(len(merged),1)
        self.assertEqual(merged[0]["hash"],"cached")


class SettingsTests(unittest.TestCase):
    def test_acoustid_preserves_existing_settings(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"config"/"settings.json"
            with patch.object(m,"settings_path",return_value=path):
                m.write_settings({"theme":"dark","last_folder":"/music"})
                self.assertEqual(m.save_acoustid_key(" test-client "), "test-client")
                self.assertEqual(m.read_settings(),{"theme":"dark","last_folder":"/music","acoustid_api_key":"test-client"})
                if os.name == "posix":
                    self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                with self.assertRaises(ValueError):
                    m.save_acoustid_key(" ")
                self.assertEqual(m.read_settings()["acoustid_api_key"], "test-client")


if __name__ == "__main__":
    unittest.main()
