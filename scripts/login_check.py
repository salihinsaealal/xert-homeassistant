#!/usr/bin/env python3
"""Check which of Xert's endpoints your own login can reach.

  python3 scripts/login_check.py full     your own app's Client ID (starts with xa_)
  python3 scripts/login_check.py basic    your own Client Key and Secret (xk_ and xs_)

Add --shapes to also save the replies' field names and types, never their values, in
.login-check/. Your ID, secret, tokens and training data are never printed or saved.
"""

from __future__ import annotations

import argparse
import base64
import getpass
import hashlib
import json
import re
import secrets
import sys
import urllib.error
import urllib.request
import webbrowser
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlencode, urlsplit

BASE = "https://www.xertonline.com"
PORT = 8765
WAIT_SECONDS = 300
SCOPES = "profile training:read activities:read calendar:read"


class CheckFailed(Exception):
    """The check can't go on; the message is safe to show."""


def _error_code(raw: bytes) -> str:
    """Xert's error code, or why there is none. Never any other text from the reply."""
    try:
        code = json.loads(raw).get("error")
    except (ValueError, AttributeError):
        return "not JSON"
    return code if isinstance(code, str) and re.fullmatch(r"[a-z_]{1,40}", code) else ""


def _request(url: str, headers: dict[str, str], data: dict[str, str] | None = None) -> tuple[int, bytes]:
    body = urlencode(data).encode() if data is not None else None
    request = urllib.request.Request(url, data=body, headers={"User-Agent": "login-check", **headers})
    try:
        with urllib.request.urlopen(request, timeout=30) as reply:
            return reply.status, reply.read()
    except urllib.error.HTTPError as err:
        return err.code, err.read()
    except OSError as err:
        raise CheckFailed(f"Could not reach Xert ({type(err).__name__})") from None


def _token(form: dict[str, str], headers: dict[str, str] | None = None) -> dict:
    status, raw = _request(f"{BASE}/oauth/token", headers or {}, form)
    if status != 200:
        raise CheckFailed(f"Xert refused the {form['grant_type']} step: {status} {_error_code(raw)}")
    return json.loads(raw)


def _shape(value):
    if isinstance(value, dict):
        return {k: _shape(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_shape(value[0])] if value else []
    if value is None or isinstance(value, bool):
        return "null" if value is None else "boolean"
    return "number" if isinstance(value, int | float) else "string"


def _endpoints() -> list[str]:
    today = date.today()
    month, quarter = today - timedelta(days=30), today - timedelta(days=90)
    return [
        "v2/user",
        "v2/training_info",
        "v2/training/status",
        "v2/training/targets",
        "v2/training/today?limit=5",
        "v2/training/pacer",
        "v2/plan/progress",
        "v2/calendar",
        f"v2/activity?from={month}&to={today}&include_details=1",
        "v2/fitness/history",
        f"v2/fitness/breakthroughs?from={quarter}",
        f"v2/fitness/power-curve?from={quarter}&to={today}",
        "training_info",
    ]


def _a_ride(reply) -> str | None:
    """The path of a ride, for the endpoints that ask for one ride."""
    items = reply.get("activities") if isinstance(reply, dict) else None
    rides = [item for item in items or [] if isinstance(item, dict) and item.get("path")]
    return quote(str(rides[0]["path"]), safe="") if rides else None


def _probe(token: str, shapes: Path | None) -> bool:
    """Print one line per endpoint. True when training info could be read."""
    ok, endpoints = False, _endpoints()
    for endpoint in endpoints:
        status, raw = _request(f"{BASE}/oauth/{endpoint}", {"Authorization": f"Bearer {token}"})
        name, note = re.sub(r"(?<=v2/activity/)[^/]+", "one", endpoint.split("?")[0]), ""
        try:
            reply = json.loads(raw)
        except ValueError:
            reply, note = None, "not JSON"
        if status != 200:
            note = _error_code(raw)
        elif reply is not None:
            ok = ok or name == "v2/training_info"
            if name == "v2/activity" and (path := _a_ride(reply)):
                endpoints.append(f"v2/activity/{path}/analysis")
            if shapes:
                shapes.mkdir(parents=True, exist_ok=True)
                (shapes / f"{name.replace('/', '_')}.json").write_text(json.dumps(_shape(reply), indent=1))
        print(f"  {name:<26} {status} {note}".rstrip())
    return ok


def _approve(client_id: str, open_page) -> tuple[str, str, str]:
    """Send the rider to Xert and wait for the answer: (code, verifier, redirect address)."""
    verifier, state = secrets.token_urlsafe(64), secrets.token_urlsafe(24)
    answer: dict[str, str] = {}

    class Callback(BaseHTTPRequestHandler):
        def log_message(self, *args):
            """Stay quiet: the address holds the code."""

        def do_GET(self):
            url = urlsplit(self.path)
            if url.path != "/callback":
                self.send_error(404)
                return
            answer.update({k: v[0] for k, v in parse_qs(url.query).items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"Done. You can close this tab and go back to the terminal.")

    with HTTPServer(("127.0.0.1", PORT), Callback) as server:
        redirect = f"http://127.0.0.1:{server.server_port}/callback"
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        print("Opening Xert in your browser. Approve the access there...")
        open_page(
            f"{BASE}/oauth/authorize?"
            + urlencode(
                {
                    "client_id": client_id,
                    "redirect_uri": redirect,
                    "response_type": "code",
                    "scope": SCOPES,
                    "state": state,
                    "code_challenge": challenge,
                    "code_challenge_method": "S256",
                }
            )
        )
        server.timeout = 1
        for _ in range(WAIT_SECONDS):
            server.handle_request()
            if answer:
                break
    if not answer:
        raise CheckFailed("No answer from Xert within 5 minutes. If its page showed an error, note what it said")
    if answer.get("state") != state:
        raise CheckFailed("The answer had the wrong state, so it was ignored")
    if "code" not in answer:
        raise CheckFailed("Xert didn't give access: " + _error_code(json.dumps(answer).encode()))
    return answer["code"], verifier, redirect


def check_full(client_id: str, shapes: Path | None = None, open_page=webbrowser.open) -> bool:
    code, verifier, redirect = _approve(client_id, open_page)
    first = _token(
        {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect,
            "client_id": client_id,
            "code_verifier": verifier,
        }
    )
    print("  sign-in: ok")
    second = _token({"grant_type": "refresh_token", "refresh_token": first["refresh_token"], "client_id": client_id})
    rotated = second.get("refresh_token") not in (None, first["refresh_token"])
    print("  refresh: rotated" if rotated else "  refresh: NOT rotated")
    return _probe(second["access_token"], shapes)


def check_basic(key: str, secret: str, shapes: Path | None = None) -> bool:
    login = base64.b64encode(f"{key}:{secret}".encode()).decode()
    token = _token({"grant_type": "client_credentials"}, {"Authorization": f"Basic {login}"})
    print("  sign-in: ok")
    return _probe(token["access_token"], shapes)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("login", choices=("full", "basic"))
    parser.add_argument("--shapes", action="store_true", help="save field names and types in .login-check/")
    args = parser.parse_args()
    shapes = Path(".login-check") / args.login if args.shapes else None
    try:
        if args.login == "full":
            client_id = input("Client ID (starts with xa_): ").strip()
            if not client_id.startswith("xa_"):
                raise CheckFailed("That isn't an app's Client ID. It starts with xa_")
            ok = check_full(client_id, shapes)
        else:
            ok = check_basic(
                input("Client Key (starts with xk_): ").strip(),
                getpass.getpass("Client Secret (starts with xs_, hidden): ").strip(),
                shapes,
            )
    except CheckFailed as err:
        print(f"FAILED: {err}.")
        return 1
    except KeyboardInterrupt:
        print("\nStopped.")
        return 1
    print("RESULT: the login works." if ok else "RESULT: signed in, but training info could not be read.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
