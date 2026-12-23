import io
import json
import os
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

import watch_disclosures as watch


class RetryAndCacheTests(unittest.TestCase):
    def test_transient_timeout_then_success(self):
        response = io.BytesIO(b'{"status":"000","list":[]}')
        with patch.object(watch.urllib.request, "urlopen", side_effect=[TimeoutError(), response]) as request, \
                patch.object(watch.time, "sleep"):
            self.assertEqual(watch.get_json("https://example.invalid/?key=secret")["status"], "000")
            self.assertEqual(request.call_count, 2)

    def test_permanent_http_error_does_not_retry_or_expose_url(self):
        error = urllib.error.HTTPError("https://example.invalid/?key=secret", 403, "", {}, None)
        with patch.object(watch.urllib.request, "urlopen", side_effect=error) as request:
            with self.assertRaises(RuntimeError) as caught:
                watch.get_json("https://example.invalid/?key=secret")
        self.assertNotIn("secret", str(caught.exception))
        self.assertEqual(request.call_count, 1)

    def test_main_uses_cached_company_code(self):
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "state.json"
            state.write_text(json.dumps({"company": watch.COMPANY, "stock_code": watch.STOCK_CODE,
                                         "corp_code": "00411048", "filings": []}), encoding="utf-8")
            with patch.object(watch, "STATE_PATH", state), patch.dict(os.environ, {"DART_API_KEY": "test"}), \
                    patch.object(watch, "get_corp_code", side_effect=AssertionError("downloaded unexpectedly")), \
                    patch.object(watch, "collect_filings", return_value=[]) as collect:
                self.assertEqual(watch.main(), 0)
                self.assertEqual(collect.call_args.args[1], "00411048")


if __name__ == "__main__":
    unittest.main()
