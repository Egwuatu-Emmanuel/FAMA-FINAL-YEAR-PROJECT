"""Check the actual static-file response path, independent of browser test interception."""
import mimetypes
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

from backend.app.fama.api import WebFiles


class AssetTypes(IsolatedAsyncioTestCase):
    async def test_incorrect_system_file_associations(self):
        with TemporaryDirectory() as folder:
            files = WebFiles(directory=folder, html=True)
            scope = {"type": "http", "method": "GET", "headers": []}
            for name, expected in (("main.js", "text/javascript"),
                                   ("entry.mjs", "text/javascript"),
                                   ("style.css", "text/css"),
                                   ("notes.txt", "text/plain")):
                with self.subTest(name=name):
                    Path(folder, name).write_text("/* test */", encoding="utf-8")
                    # Simulate a machine where all of these files open as plain text.
                    with patch.object(mimetypes, "guess_type", return_value=("text/plain", None)), \
                            patch.object(mimetypes, "guess_file_type", create=True,
                                         return_value=("text/plain", None)), \
                            patch("starlette.responses.guess_type", create=True,
                                  return_value=("text/plain", None)):
                        reply = await files.get_response(name, scope)
                    self.assertEqual(reply.status_code, 200)
                    self.assertEqual(reply.headers["content-type"].split(";")[0], expected)
                    if name == "main.js":
                        cached = dict(scope, headers=[(b"if-none-match", reply.headers["etag"].encode())])
                        retry = await files.get_response(name, cached)
                        self.assertEqual(retry.status_code, 304)
                        self.assertTrue(retry.headers["content-type"].startswith(expected))
