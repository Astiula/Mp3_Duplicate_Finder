"""Regression tests for AcoustID authentication and batch stop behavior."""
import hashlib
import io
import json
import queue
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
from pathlib import Path
from unittest.mock import patch, MagicMock

import mp3_duplikaty as m


class ApiTests(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(m, "_acoustid_last_request", 0.0)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_http_code_four(self):
        payload = json.dumps({"status":"error","error":{"code":4,"message":"invalid API key"}}).encode()
        response = urllib.error.HTTPError("https://api.acoustid.org/v2/lookup", 400, "Bad Request", {}, io.BytesIO(payload))
        with patch.object(m.urllib.request, "urlopen", side_effect=response):
            with self.assertRaises(m.AcoustIDInvalidKey):
                m.acoustid_lookup("wrong", 20, "test")

    def test_json_code_four(self):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b'{"status":"error","error":{"code":4,"message":"invalid API key"}}'
        with patch.object(m.urllib.request, "urlopen", return_value=response):
            with self.assertRaises(m.AcoustIDInvalidKey):
                m.acoustid_lookup("wrong", 20, "test")

    def test_rate_limit(self):
        response = urllib.error.HTTPError("https://api.acoustid.org/v2/lookup",429,"Too Many Requests",{},io.BytesIO(b""))
        with patch.object(m.urllib.request, "urlopen", side_effect=response):
            with self.assertRaises(m.AcoustIDRateLimit):
                m.acoustid_lookup("client",20,"test")

    def test_valid_key_no_match(self):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b'{"status":"ok","results":[]}'
        with patch.object(m.urllib.request, "urlopen", return_value=response) as call:
            self.assertTrue(m.check_acoustid_key("client"))
            request=call.call_args.args[0]
            args=urllib.parse.parse_qs(request.data.decode())
            self.assertEqual(args["client"],["client"])
            self.assertEqual(args["duration"],["20"])

    def test_old_local_key_migration_preserves_other_settings(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"settings.json"
            with patch.object(m,"settings_path",return_value=path), \
                 patch.object(m,"REVOKED_ACOUSTID_KEY_SHA256",hashlib.sha256(b"obsolete").hexdigest()), \
                 patch.object(m,"ACOUSTID_API_KEY","new-default"):
                m.write_settings({"theme":"dark","acoustid_api_key":"obsolete","last_folder":"/music"})
                self.assertEqual(m.configured_acoustid_key(),"new-default")
                self.assertEqual(m.read_settings(),{"theme":"dark","acoustid_api_key":"new-default","last_folder":"/music"})
                m.save_acoustid_key("custom")
                self.assertEqual(m.configured_acoustid_key(),"custom")


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.items=[]
        for i in range(3):
            path=Path(self.temp.name)/f"{i}.mp3"
            path.write_bytes(b"fixture")
            st=path.stat()
            self.items.append({"path":path,"fp":(120,[0]*20),"hash":"test","size":st.st_size,"mtime_ns":st.st_mtime_ns,"tags":{}})
        self.worker=m.App.__new__(m.App)
        self.worker.events=queue.Queue()
        self.worker.tag_cancel=threading.Event()

    def test_tag_batch_stops_after_first_rejected_key(self):
        with patch.object(m,"read_id3_tags",return_value={}), \
             patch.object(m,"run_cancellable",return_value=("DURATION=20\nFINGERPRINT=test\n","")), \
             patch.object(m,"acoustid_lookup",side_effect=m.AcoustIDInvalidKey()) as lookup, \
             patch.object(m,"fill_missing_id3_tags") as write:
            self.worker._tag_completion_worker(self.items,"bad","fpcalc",False)
        self.assertEqual(lookup.call_count,1)
        self.assertEqual(lookup.call_args.args[1],20)
        write.assert_not_called()
        done=list(self.worker.events.queue)[-1]
        self.assertEqual(done[0],"tags_done")
        self.assertEqual(done[1:5],(0,0,1,1))
        self.assertTrue(done[-1][0])
        self.assertTrue(all(i["hash"]=="test" for i in self.items))

    def test_live_batch_stops_after_first_rejected_key(self):
        prior={"status":"match"}
        self.items[0]["verification"]=prior
        with patch.object(m,"read_id3_tags",return_value={}), \
             patch.object(m,"run_cancellable",return_value=("DURATION=20\nFINGERPRINT=test\n","")), \
             patch.object(m,"acoustid_lookup",side_effect=m.AcoustIDInvalidKey()) as lookup:
            self.worker._verify_worker(self.items,"bad","fpcalc")
        self.assertEqual(lookup.call_count,1)
        done=list(self.worker.events.queue)[-1]
        self.assertEqual(done[0],"verify_done")
        self.assertEqual(done[1:4],(1,0,1))
        self.assertTrue(done[-1][0])
        self.assertEqual(self.items[0]["verification"],prior)

    def test_rate_limit_stops_tag_batch(self):
        with patch.object(m,"read_id3_tags",return_value={}), \
             patch.object(m,"run_cancellable",return_value=("DURATION=20\nFINGERPRINT=test\n","")), \
             patch.object(m,"acoustid_lookup",side_effect=m.AcoustIDRateLimit()) as lookup:
            self.worker._tag_completion_worker(self.items,"client","fpcalc",False)
        self.assertEqual(lookup.call_count,1)
        done=list(self.worker.events.queue)[-1]
        self.assertIsNotNone(done[-1])
        self.assertFalse(done[-1][0])

if __name__ == "__main__":
    unittest.main()
