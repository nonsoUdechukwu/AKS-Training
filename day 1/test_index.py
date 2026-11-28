import os
import threading
import unittest
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import urlopen

from index import Handler


class HandlerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.addClassCleanup(server.server_close)
        cls.url = f"http://127.0.0.1:{server.server_port}"
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        cls.addClassCleanup(thread.join)
        cls.addClassCleanup(server.shutdown)

    def test_default_and_configured_greetings(self):
        with patch.dict(os.environ, clear=True):
            with urlopen(f"{self.url}/", timeout=3) as response:
                self.assertEqual(response.status, 200)
                self.assertEqual(response.read(), b"Welcome to AKS Training\n")
            os.environ["LAB_GREETING"] = "Server 2"
            with urlopen(f"{self.url}/?example=1", timeout=3) as response:
                self.assertEqual(response.read(), b"Server 2\n")

    def test_probe_paths_and_unknown_route(self):
        for path in ("/livez", "/readyz"):
            with self.subTest(path=path):
                with urlopen(f"{self.url}{path}", timeout=3) as response:
                    self.assertEqual(response.status, 200)
                    self.assertEqual(response.read(), b"ok\n")

        with self.assertRaises(HTTPError) as error:
            urlopen(f"{self.url}/missing", timeout=3)
        with error.exception as response:
            self.assertEqual(response.code, 404)


if __name__ == "__main__":
    unittest.main()
