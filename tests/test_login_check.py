"""The login check, against a fake Xert on this computer."""

import base64
import contextlib
import hashlib
import importlib.util
import io
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

SCRIPT = Path(__file__).parent.parent / "scripts" / "login_check.py"
SECRETS = ("xa_test", "xk_test", "xs_test", "ACCESS1", "ACCESS2", "REFRESH1", "REFRESH2", "Rider Name", "ride1")


def load():
    spec = importlib.util.spec_from_file_location("login_check", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeXert(BaseHTTPRequestHandler):
    challenge = None
    rotate = True

    def log_message(self, *args):
        pass

    def reply(self, status, body, kind="application/json"):
        data = body.encode() if isinstance(body, str) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        form = {k: v[0] for k, v in parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode()).items()}
        cls = type(self)
        if form["grant_type"] == "authorization_code":
            digest = hashlib.sha256(form["code_verifier"].encode()).digest()
            ok = base64.urlsafe_b64encode(digest).rstrip(b"=").decode() == cls.challenge
            if not ok or "client_secret" in form:
                return self.reply(400, {"error": "code_verifier_mismatch"})
            return self.reply(200, {"access_token": "ACCESS1", "refresh_token": "REFRESH1", "expires_in": 3600})
        if form["grant_type"] == "refresh_token":
            new = "REFRESH2" if cls.rotate else "REFRESH1"
            return self.reply(200, {"access_token": "ACCESS2", "refresh_token": new, "expires_in": 3600})
        if self.headers.get("Authorization") != "Basic " + base64.b64encode(b"xk_test:xs_test").decode():
            return self.reply(401, {"error": "invalid_client"})
        return self.reply(200, {"access_token": "ACCESS1", "expires_in": 604800})

    def do_GET(self):
        path = urlsplit(self.path).path
        if self.headers.get("Authorization") not in ("Bearer ACCESS1", "Bearer ACCESS2"):
            return self.reply(401, {"error": "invalid_token"})
        if path.endswith("/calendar"):
            return self.reply(403, {"error": "insufficient_scope", "message": "Rider Name"})
        if path.endswith("/pacer"):
            return self.reply(500, "<html>Rider Name</html>", "text/html")
        if path.endswith("/activity"):
            return self.reply(200, {"activities": [{"path": "ride1"}]})
        if path.endswith("/activity/ride1/analysis"):
            return self.reply(200, {"dose": 1.5})
        return self.reply(200, {"name": "Rider Name", "days": [{"xss": 1.5}], "none": None})


class LoginCheckTest(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeXert)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.mod = load()
        self.mod.BASE = f"http://127.0.0.1:{self.server.server_port}"
        self.mod.PORT = 0
        FakeXert.rotate = True

    def browser(self, **override):
        """Stand in for the rider approving in the browser."""

        def open_page(url):
            q = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
            self.query = q
            FakeXert.challenge = q["code_challenge"]
            answer = {"code": "CODE", "state": q["state"], **override}

            def visit():
                with contextlib.suppress(urllib.error.HTTPError):
                    urllib.request.urlopen(q["redirect_uri"] + "?" + urlencode(answer), timeout=5).read()

            threading.Thread(target=visit, daemon=True).start()

        return open_page

    def run_quiet(self, fn, *args, **kwargs):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            result = fn(*args, **kwargs)
        for secret in SECRETS:
            self.assertNotIn(secret, out.getvalue())
        return result, out.getvalue()

    def test_full_login(self):
        ok, out = self.run_quiet(self.mod.check_full, "xa_test", open_page=self.browser())
        self.assertTrue(ok)
        self.assertEqual(self.query["code_challenge_method"], "S256")
        self.assertEqual(self.query["scope"], "profile training:read activities:read calendar:read")
        self.assertIn("refresh: rotated", out)
        self.assertRegex(out, r"v2/user\s+200")
        self.assertRegex(out, r"v2/calendar\s+403 insufficient_scope")
        self.assertRegex(out, r"v2/fitness/power-curve\s+200")
        self.assertRegex(out, r"v2/activity/one/analysis\s+200")
        self.assertRegex(out, r"v2/training/pacer\s+500 not JSON")

    def test_not_rotated_is_reported(self):
        FakeXert.rotate = False
        _, out = self.run_quiet(self.mod.check_full, "xa_test", open_page=self.browser())
        self.assertIn("refresh: NOT rotated", out)

    def test_wrong_state_is_refused(self):
        with self.assertRaisesRegex(self.mod.CheckFailed, "state"):
            self.run_quiet(self.mod.check_full, "xa_test", open_page=self.browser(state="other"))

    def test_basic_login(self):
        ok, out = self.run_quiet(self.mod.check_basic, "xk_test", "xs_test")
        self.assertTrue(ok)
        self.assertRegex(out, r"v2/training_info\s+200")

    def test_basic_wrong_secret(self):
        with self.assertRaisesRegex(self.mod.CheckFailed, "invalid_client"):
            self.run_quiet(self.mod.check_basic, "xk_test", "wrong")

    def test_shapes_hold_no_values(self):
        with tempfile.TemporaryDirectory() as folder:
            self.run_quiet(self.mod.check_basic, "xk_test", "xs_test", shapes=Path(folder))
            text = "".join(p.read_text() for p in Path(folder).iterdir())
        self.assertIn('"xss": "number"', text)
        self.assertNotIn("1.5", text)
        for secret in SECRETS:
            self.assertNotIn(secret, text)


if __name__ == "__main__":
    unittest.main()
