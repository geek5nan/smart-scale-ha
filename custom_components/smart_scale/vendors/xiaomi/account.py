"""Mi Fitness account login. One isolated cookie jar per attempt.

QR sign-in follows the Xiaomi Account flow known to work with the Xiaomi Home
app: a login code for the `xiaomiio` service, long-polled until it is scanned.
The account's passToken from that reply then signs in to Mi Fitness
(`miothealth`) without asking again, and is kept so that an expired Mi Fitness
token can be renewed later without the person (`Login.refresh`).
"""
import base64
import hashlib
from http.cookiejar import CookieJar
from http.cookies import SimpleCookie
import json
import logging
import re
import secrets
import socket
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit
from urllib.request import build_opener, HTTPCookieProcessor, HTTPRedirectHandler, Request

ACCOUNT = "https://account.xiaomi.com"
SERVICE = "/pass/serviceLogin?_json=true&sid=miothealth"
HOSTS = {"account.xiaomi.com", "sts-hlth.io.mi.com", "hlth.io.mi.com", "sts.api.io.mi.com"}
QR_SID = "xiaomiio"
QR_WAIT_S = 300   # a login code lives about five minutes
POLL_S = 10       # each long poll; an unscanned code just times out and is asked again


_LOG = logging.getLogger(__name__)


class LoginError(ValueError):
    """A translation key, never account data or a continuation URL."""


def trusted(url, hosts=HOSTS):
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in hosts or parts.username or parts.password or parts.port not in (None, 443):
        raise LoginError("invalid_reply")
    return url


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Login:
    def __init__(self, device=None):
        self.jar = CookieJar()
        self.client = build_opener(NoRedirect(), HTTPCookieProcessor(self.jar))
        # The passToken is tied to the device id it was issued to; renewals reuse it.
        self.device = device or secrets.token_hex(8)
        self.identity = {}
        self.sso = {}
        self.deadline = 0
        self.cancelled = threading.Event()

    def cancel(self):
        """Stop waiting for a QR scan (the flow was closed)."""
        self.cancelled.set()

    def request(self, url, form=None):
        url = trusted(urljoin(ACCOUNT, url))
        for _ in range(8):
            headers = {"User-Agent":"Mozilla/5.0"}
            req = Request(url, data=urlencode(form).encode() if form is not None else None, headers=headers)
            if urlsplit(url).hostname == "account.xiaomi.com":
                self.jar.add_cookie_header(req)
                cookies = req.get_header("Cookie", "")
                sso = "; ".join(f"{k}={v}" for k, v in self.sso.items())
                req.add_unredirected_header("Cookie", "; ".join(filter(None, (cookies, sso, "sdkVersion=3.9", "deviceId="+self.device))))
            try:
                res = self.client.open(req, timeout=20)
            except HTTPError as exc:
                res = exc
            with res:
                for key in ("userId", "cUserId"):
                    if res.headers.get(key):
                        self.identity[key] = res.headers[key]
                extra = res.headers.get("Extension-Pragma")
                if extra:
                    security = json.loads(extra).get("ssecurity")
                    if security:
                        self.identity["ssecurity"] = security
                if urlsplit(url).hostname in HOSTS - {"account.xiaomi.com"}:
                    token = res.headers.get("miothealth_serviceToken") or res.headers.get("serviceToken")
                    for line in res.headers.get_all("Set-Cookie", []):
                        cookie = SimpleCookie()
                        cookie.load(line)
                        if "serviceToken" in cookie and cookie["serviceToken"].value != "miothealth":
                            token = cookie["serviceToken"].value
                    if token and token != "miothealth":
                        self.identity["serviceToken"] = token
                if res.status in (301,302,303,307,308):
                    if not res.headers.get("Location") or (form is not None and res.status in (307,308)):
                        raise LoginError("invalid_reply")
                    url = trusted(urljoin(url, res.headers["Location"]))
                    form = None
                    continue
                if res.status != 200:
                    raise LoginError("cannot_connect")
                return url, res.read()
        raise LoginError("invalid_reply")

    def json(self, url, form=None):
        _, body = self.request(url, form)
        value = json.loads(body.removeprefix(b"&&&START&&&"))
        if not isinstance(value, dict):
            raise LoginError("invalid_reply")
        return value

    def start_qr(self):
        """A login code for the Xiaomi Home app; returns the QR image URL."""
        reply = self.json("/longPolling/loginUrl?" + urlencode({
            "_qrsize": "360", "qs": f"%3Fsid%3D{QR_SID}%26_json%3Dtrue", "callback": "https://sts.api.io.mi.com/sts",
            "_hasLogo": "false", "sid": QR_SID, "serviceParam": "", "_locale": "zh_CN", "_dc": str(time.time_ns() // 1_000_000),
        }))
        if reply.get("code", 0) != 0 or not reply.get("qr") or not reply.get("lp"):
            raise LoginError("invalid_reply")
        endpoints = {}
        for name in ("qr", "lp", "loginUrl"):
            url = reply.get(name) or ""
            host = urlsplit(url).hostname or ""
            if url and host != "account.xiaomi.com" and not host.endswith(".account.xiaomi.com"):
                raise LoginError("invalid_reply")
            endpoints[name] = trusted(url, {host}) if url else None
        self.poll_url, self.login_url = endpoints["lp"], endpoints["loginUrl"] or endpoints["qr"]
        timeout = reply.get("timeout")
        self.qr_deadline = time.monotonic() + (min(float(timeout), QR_WAIT_S) if isinstance(timeout, (int, float)) and timeout > 0 else QR_WAIT_S)
        return endpoints["qr"]

    def wait_qr(self):
        """Block until the code is scanned and confirmed, then sign in to Mi Fitness. Runs in an executor."""
        while not self.cancelled.is_set():
            if time.monotonic() >= self.qr_deadline:
                raise LoginError("qr_expired")
            try:
                # The polling URL is confined to Xiaomi Account and cannot redirect.
                with self.client.open(Request(self.poll_url), timeout=POLL_S) as response:
                    body = response.read()
            except HTTPError as exc:
                exc.close()
                time.sleep(1)
                continue
            except (TimeoutError, socket.timeout):
                continue
            except URLError as exc:
                if isinstance(exc.reason, (TimeoutError, socket.timeout)):
                    continue
                raise
            reply = json.loads(body.removeprefix(b"&&&START&&&"))
            if not isinstance(reply, dict) or reply.get("code", 0) != 0:
                raise LoginError("qr_expired")
            if reply.get("passToken") and str(reply.get("userId", "")).isdecimal():
                return self.after_qr(reply)
        raise LoginError("qr_expired")

    def after_qr(self, reply):
        """The scan gave an account sign-in; complete its own service, then switch to Mi Fitness."""
        if reply.get("location"):
            try:
                self.request(trusted(reply["location"]))
            except LoginError:
                pass  # only the passToken is needed from here on
        self.identity.clear()
        return self.service_login(reply["passToken"], reply["userId"], reply.get("cUserId"))

    def service_login(self, pass_token, user_id, c_user_id=None):
        """Mi Fitness sign-in with the account's passToken; no password or scan."""
        self.sso = {"passToken": pass_token, "userId": str(user_id)}
        if c_user_id:
            self.sso["cUserId"] = c_user_id
        data = self.json(SERVICE)
        if data.get("code") != 0 or not data.get("location"):
            raise LoginError("expired_pass")
        session = self.finish(data)
        return {**session, "pass_token": data.get("passToken") or pass_token}

    @classmethod
    def refresh(cls, session):
        """A fresh Mi Fitness session from a saved one, using its passToken. Runs in an executor."""
        if not session.get("pass_token") or not session.get("device_id"):
            raise LoginError("expired_pass")
        login = cls(device=session["device_id"])
        return login.service_login(session["pass_token"], session["uid"], session.get("c_user_id"))

    def start(self, username, password):
        setup = self.json(SERVICE)
        data = self.json("/pass/serviceLoginAuth2", {
            "sid":"miothealth", "_sign":setup["_sign"], "callback":setup["callback"],
            "qs":setup["qs"], "_json":"true", "user":username,
            "hash":hashlib.md5(password.encode()).hexdigest().upper(),
        })
        if data.get("notificationUrl"):
            url = trusted(urljoin(ACCOUNT, data["notificationUrl"]), {"account.xiaomi.com"})
            self.request(url)
            ctx = parse_qs(urlsplit(url).query).get("context", [""])[0]
            methods = self.json("/identity/list?"+urlencode({
                "sid":"miothealth","supportedMask":"0","_locale":"zh_CN","context":ctx}))
            if methods.get("code") not in (0,2) or methods.get("flag",4) != 4:
                # Only the kind of check is logged, never the account or its contact details.
                _LOG.warning("Xiaomi asked for an unsupported identity check (code=%s, flag=%s, options=%s)",
                             methods.get("code"), methods.get("flag"), methods.get("options"))
                raise LoginError("unsupported_challenge")
            if (phone := self.json("/identity/auth/verifyPhone?_flag=4&_json=true")).get("code") != 0:
                _LOG.warning("Xiaomi refused SMS verification (code=%s)", phone.get("code"))
                raise LoginError("unsupported_challenge")
            if self.json("/identity/auth/sendPhoneTicket", {"retry":"0","icode":"","_json":"true"}).get("code") != 0:
                raise LoginError("sms_failed")
            self.deadline = time.monotonic()+600
            return None
        if data.get("captchaUrl"):
            _LOG.warning("Xiaomi asked for an image captcha before sign-in")
            raise LoginError("unsupported_challenge")
        if data.get("code") != 0:
            raise LoginError("invalid_auth")
        return self.finish(data)

    def sms(self, code):
        if time.monotonic() >= self.deadline:
            raise LoginError("expired_challenge")
        if not re.fullmatch(r"[0-9]{6}", code):
            raise LoginError("invalid_code")
        result = self.json("/identity/auth/verifyPhone?_dc="+str(time.time_ns()//1000000),
                           {"ticket":code,"trust":"false","_flag":"4","_json":"true"})
        if result.get("code") != 0:
            raise LoginError("invalid_code")
        location = trusted(urljoin(ACCOUNT, result["location"]), {"account.xiaomi.com"})
        final, _ = self.request(location)
        confirm = parse_qs(urlsplit(final).query).get("confirmUrl")
        if confirm:
            self.request(trusted(urljoin(ACCOUNT, confirm[0]), {"account.xiaomi.com"}))
        return self.finish({} if self.identity.get("serviceToken") and self.identity.get("ssecurity") else self.json(SERVICE))

    def finish(self, data):
        self.identity.update({k:data[k] for k in ("userId","cUserId","ssecurity") if data.get(k)})
        if data.get("location"):
            target = trusted(data["location"])
            if data.get("nonce") is not None:
                sign = hashlib.sha1(f"nonce={data['nonce']}&{self.identity['ssecurity']}".encode()).digest()
                target += ("&" if "?" in target else "?")+urlencode({"clientSign":base64.b64encode(sign).decode()})
            self.request(target)
        for item in self.jar:
            if item.name in ("userId", "cUserId", "passToken"):
                self.identity.setdefault(item.name, item.value)
        if data.get("passToken"):
            self.identity["passToken"] = data["passToken"]
        uid = str(self.identity.get("userId", ""))
        token = self.identity.get("serviceToken", "")
        security = self.identity.get("ssecurity", "")
        if not uid.isdecimal() or not token or not base64.b64decode(security,validate=True):
            raise LoginError("invalid_reply")
        cookies = SimpleCookie()
        cookies["userId"], cookies["serviceToken"] = uid, token
        if self.identity.get("cUserId"):
            cookies["cUserId"] = self.identity["cUserId"]
        session = {"uid": int(uid), "cookies": "; ".join(v.OutputString() for v in cookies.values()), "ssecurity": security,
                   "device_id": self.device}
        # Long-lived account credentials, kept so the Mi Fitness token can be renewed without the person.
        pass_token = self.identity.get("passToken") or self.sso.get("passToken")
        if pass_token:
            session["pass_token"] = pass_token
        if self.identity.get("cUserId"):
            session["c_user_id"] = self.identity["cUserId"]
        return session
