"""Xiaomi Account QR sign-in and passToken renewal, against a scripted HTTP exchange."""
import base64
from email.message import Message
import json
import socket
import unittest
from urllib.parse import parse_qs, urlsplit

from custom_components.smart_scale.vendors.xiaomi.account import Login, LoginError

SECURITY_QR = base64.b64encode(b"qr-security-0123").decode()
SECURITY_HEALTH = base64.b64encode(b"health-security!").decode()


class Reply:
    def __init__(self, status=200, body=b"", cookies=()):
        self.status = status
        self.headers = Message()
        for cookie in cookies:
            self.headers["Set-Cookie"] = cookie
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def account_json(value):
    return b"&&&START&&&" + json.dumps(value).encode()


class Scripted:
    """Answers each request by host and path; records what was sent."""

    def __init__(self, pass_token_valid=True, timeouts=1):
        self.sent = []
        self.timeouts = timeouts
        self.pass_token_valid = pass_token_valid

    def open(self, request, timeout=None):
        url = request.full_url
        parts = urlsplit(url)
        cookie = request.get_header("Cookie") or ""
        self.sent.append((parts.hostname, parts.path, parse_qs(parts.query), cookie))
        if parts.path == "/longPolling/loginUrl":
            return Reply(body=account_json({"code": 0, "qr": "https://account.xiaomi.com/longPolling/qr?id=1",
                                            "lp": "https://c3.account.xiaomi.com/longPolling/lp?id=1",
                                            "loginUrl": "https://account.xiaomi.com/longPolling/login?id=1", "timeout": 300}))
        if parts.path == "/longPolling/lp":
            if self.timeouts:
                self.timeouts -= 1
                raise socket.timeout("not scanned yet")
            return Reply(body=account_json({"code": 0, "passToken": "PT", "userId": 123, "cUserId": "cu",
                                            "ssecurity": SECURITY_QR, "location": "https://sts.api.io.mi.com/sts?d=1"}))
        if parts.hostname == "sts.api.io.mi.com":
            return Reply(cookies=["serviceToken=home-token; Path=/"])
        if parts.path == "/pass/serviceLogin":
            if not self.pass_token_valid or "passToken=" not in cookie:
                return Reply(body=account_json({"code": 70016, "_sign": "x"}))
            return Reply(body=account_json({"code": 0, "location": "https://sts-hlth.io.mi.com/healthapp/sts?x=1",
                                            "nonce": 42, "ssecurity": SECURITY_HEALTH, "userId": 123, "passToken": "PT2"}))
        if parts.hostname == "sts-hlth.io.mi.com":
            return Reply(cookies=["serviceToken=health-token; Path=/"])
        raise AssertionError(f"unexpected request {url}")


class QrLoginTest(unittest.TestCase):
    def login(self, script):
        attempt = Login(device="dev1")
        attempt.client = script
        return attempt

    def test_scan_signs_in_to_mi_fitness_and_keeps_the_pass_token(self):
        script = Scripted()
        attempt = self.login(script)
        image = attempt.start_qr()
        self.assertEqual(image, "https://account.xiaomi.com/longPolling/qr?id=1")
        start = script.sent[0]
        self.assertEqual((start[1], start[2]["sid"]), ("/longPolling/loginUrl", ["xiaomiio"]))
        session = attempt.wait_qr()  # one unscanned long poll, then confirmed
        health = next(item for item in script.sent if item[1] == "/pass/serviceLogin")
        self.assertEqual(health[2]["sid"], ["miothealth"])
        self.assertIn("passToken=PT", health[3])
        self.assertIn("deviceId=dev1", health[3])
        self.assertEqual((session["uid"], session["ssecurity"], session["pass_token"], session["device_id"]),
                         (123, SECURITY_HEALTH, "PT2", "dev1"))
        self.assertIn("serviceToken=health-token", session["cookies"])
        sts = next(item for item in script.sent if item[0] == "sts-hlth.io.mi.com")
        self.assertIn("clientSign", sts[2])

    def test_closing_the_dialog_stops_waiting(self):
        attempt = self.login(Scripted(timeouts=1000))
        attempt.start_qr()
        attempt.cancel()
        with self.assertRaises(LoginError) as raised:
            attempt.wait_qr()
        self.assertEqual(str(raised.exception), "qr_expired")

    def test_expired_code(self):
        attempt = self.login(Scripted(timeouts=1000))
        attempt.start_qr()
        attempt.qr_deadline = 0
        with self.assertRaises(LoginError):
            attempt.wait_qr()


class RefreshTest(unittest.TestCase):
    def refresh(self, script, session):
        original = Login.__init__

        def init(self, device=None):
            original(self, device)
            self.client = script
        Login.__init__ = init
        try:
            return Login.refresh(session)
        finally:
            Login.__init__ = original

    def test_pass_token_renews_the_mi_fitness_token(self):
        script = Scripted()
        fresh = self.refresh(script, {"uid": 123, "pass_token": "PT", "device_id": "dev1", "cookies": "old"})
        self.assertIn("serviceToken=health-token", fresh["cookies"])
        self.assertEqual(fresh["pass_token"], "PT2")
        self.assertIn("deviceId=dev1", script.sent[0][3])

    def test_rejected_pass_token_asks_to_sign_in_again(self):
        with self.assertRaises(LoginError) as raised:
            self.refresh(Scripted(pass_token_valid=False), {"uid": 123, "pass_token": "PT", "device_id": "dev1"})
        self.assertEqual(str(raised.exception), "expired_pass")
        with self.assertRaises(LoginError):
            Login.refresh({"uid": 123, "cookies": "old"})  # signed in before passTokens were kept


if __name__ == "__main__":
    unittest.main()
