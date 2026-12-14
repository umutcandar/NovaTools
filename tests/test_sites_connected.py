import base64
from http.server import ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from threading import BoundedSemaphore, Thread
import unittest
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from pypdf import PdfReader

from release.sites_build import build_worker
from sandbox.connected_gateway import Gateway
from test_v11 import pdf_fixture


ROOT = Path(__file__).resolve().parents[1]
TOKEN = "test-token-" + "x" * 43


class SitesConnectedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http = ThreadingHTTPServer(("127.0.0.1", 0), Gateway)
        cls.http.authorization = f"Bearer {TOKEN}".encode()
        cls.http.slots = BoundedSemaphore(1)
        # Use synthetic fixtures with the real worker protocol without requiring Docker in unit tests.
        cls.http.run_conversion = lambda source: subprocess.run(
            [sys.executable, str(ROOT / "sandbox" / "connected_job.py")],
            stdin=source, capture_output=True, check=True, cwd=ROOT,
            env={**os.environ, "PYTHONPATH": str(ROOT)}, timeout=15,
        ).stdout
        cls.thread = Thread(target=cls.http.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f"http://127.0.0.1:{cls.http.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()
        cls.thread.join()

    def test_worker_artifact(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "dist"
            report = build_worker(output)
            self.assertEqual(report["html_pages"], 1264)
            self.assertEqual(report["indexable_pages"], 0)
            worker = (output / "server" / "index.js").read_text()
            self.assertIn("Aramayı ve filtreleri sıfırla", worker)
            self.assertIn("seçilen dosyayı dönüştürme hizmetine yükler", worker)
            self.assertIn("connect-src 'self'", worker)
            self.assertNotIn("Requires local development server.", worker)
            self.assertNotIn("import socket", worker)

    def test_authenticated_conversion(self):
        options = base64.b64encode(json.dumps({"page": 2}).encode()).decode()
        request = Request(
            self.url + "/pdf-local/split", data=pdf_fixture(),
            headers={"Authorization": f"Bearer {TOKEN}", "X-Nova-Options": options},
        )
        with urlopen(request) as response:
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            pages = PdfReader(io.BytesIO(response.read())).pages
        self.assertEqual(len(pages), 1)
        self.assertEqual(pages[0].extract_text().strip(), "Second page")

    def test_route_requires_authentication(self):
        with self.assertRaises(HTTPError) as failure:
            urlopen(Request(self.url + "/pdf-local/split", data=b"sample"))
        failure.exception.close()
        self.assertEqual(failure.exception.code, 401)

    def test_gateway_does_not_serve_source(self):
        with self.assertRaises(HTTPError) as failure:
            urlopen(self.url + "/server.py")
        failure.exception.close()
        self.assertEqual(failure.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
