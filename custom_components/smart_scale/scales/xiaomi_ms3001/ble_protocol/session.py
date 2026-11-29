"""Authenticated GATT session. Send frames and deliver reports via callbacks."""

from datetime import datetime
import hmac
import os
import struct
import time

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESCCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from .wire import authmsg, blob, fields, number


def note(*parts):
    print(datetime.now().isoformat(timespec="milliseconds"), *parts, flush=True)


class Reader:
    """One authenticated GATT connection. Data and acknowledgements use separate characteristics."""

    def __init__(self, binding, send, trace=False, on_report=None, emit=note, *, on_lock=None, on_member=None):
        self.emit = emit
        self.on_report = on_report
        self.on_lock = on_lock
        self.on_member = on_member
        self.member_request_counter = 0
        self.lock_ms = None
        self.lock_weight = None
        self.trace = trace
        self.uid, self.key, self.owner, self.mac = binding
        self.send = send
        self.step = "waiting"
        self.parts = {}  # Incoming fragments, indexed by characteristic and sequence.
        self.outgoing = {}
        self.mtu = 20
        self.version = False
        self.subs = set()
        self.target_ad = False
        self.stable_seen = False

    def send_packet(self, ch, kind, payload):
        if len(payload) + 4 <= self.mtu:
            self.send(ch, b"\x00\x00\x02" + bytes([kind]) + payload)
        else:
            size = self.mtu - 2
            chunks = [payload[i : i + size] for i in range(0, len(payload), size)]
            self.outgoing[ch] = chunks
            self.send(ch, b"\x00\x00\x00" + bytes([kind]) + struct.pack("<H", len(chunks)))

    def begin(self):
        if not self.owner:
            raise ValueError("owner status not confirmed")
        self.step = "owner"
        self.send_packet("0052", 2, authmsg(35, 43, blob(1, self.uid.encode()) + number(2, 1)))
        self.emit("Owner session verification sent on FE95/0052")

    def request_members(self):
        """Send only the app's getUserList request on the authenticated session."""
        if self.step != "ready" or self.member_request_counter >= 65535:
            raise ValueError("fresh authenticated session required")
        self.member_request_counter += 1
        counter = self.member_request_counter
        nonce = self.keys[36:40] + bytes(4) + struct.pack("<I", counter)
        request = number(1, 32) + number(2, 17)
        encrypted = AESCCM(self.keys[16:32], tag_length=4).encrypt(nonce, request, None)
        self.send_packet("0052", 1, struct.pack("<H", counter) + encrypted)

    def receive(self, ch, data):
        if len(data) < 2:
            raise ValueError("short frame")
        seq = int.from_bytes(data[:2], "little")
        if seq:
            kind, total, buff = self.parts[ch]
            if not 1 <= seq <= total:
                raise ValueError("invalid sequence")
            buff[seq] = data[2:]
            if len(buff) == total:
                del self.parts[ch]
                self.send(ch, b"\x00\x00\x01\x00")
                self.payload(ch, kind, b"".join(buff[i] for i in range(1, total + 1)))
            return
        if len(data) < 4:
            raise ValueError("short header")
        typ, code = data[2:4]
        if typ == 0:
            if len(data) != 6:
                raise ValueError("bad frame count")
            count = int.from_bytes(data[4:6], "little")
            if not 1 <= count <= 256:
                raise ValueError("bad split length")
            self.parts[ch] = (code, count, {})
            self.send(ch, b"\x00\x00\x01\x01")
        elif typ == 1 and code == 1:
            for n, part in enumerate(self.outgoing.pop(ch), 1):
                self.send(ch, struct.pack("<H", n) + part)
        elif typ == 2:
            self.send(ch, b"\x00\x00\x03\x00")
            self.payload(ch, code, data[4:])
        elif typ in (1, 3) and code == 0:
            pass
        else:
            raise ValueError("unexpected transport response %d/%d" % (typ, code))

    def payload(self, ch, kind, payload):
        if ch != "0051":
            raise ValueError("unexpected application channel")
        if kind == 1:
            if self.step != "ready":
                raise ValueError("protected report before confirmation")
            payload = AESCCM(self.keys[:16], tag_length=4).decrypt(
                self.keys[32:36] + bytes(8), payload, None
            )
        elif kind != 2:
            raise ValueError("unexpected payload type")
        f = fields(payload)
        service, cmd = f.get(1), f.get(2)
        if kind == 1 and service == 32 and cmd == 17 and self.on_member:
            entry = fields(fields(f.get(30, b"")).get(17, b"")).get(1)
            if entry:
                identity = fields(entry)
                if 1 in identity and 2 in identity:
                    account = fields(identity[1]).get(1, 0)
                    member = fields(identity[2]).get(1, 0)
                    if isinstance(account, int) and account > 0 and isinstance(member, int):
                        self.on_member(account, member)
            return
        if self.trace or self.step != "ready":
            self.emit("Received", ch, "service", service, "command", cmd)
        if self.trace and kind == 1 and service == 32 and cmd == 12:
            self.emit("BODY_COMPOSITION", "payload", payload.hex())
        if service == 32 and cmd == 12 and kind == 1 and self.on_report:
            stamp = time.time_ns() // 1_000_000
            if self.lock_ms is None:
                self.lock_ms = stamp
            self.on_report(payload, self.lock_ms, stamp)
        if service == 32 and cmd == 13 and kind == 1:
            measure = fields(fields(f[30])[13])
            if self.trace:
                self.emit(
                    "PROCEDURE",
                    "weight_tenths",
                    measure.get(1),
                    "unit",
                    measure.get(2),
                    "lock",
                    measure.get(3),
                    "matches",
                    measure.get(4),
                    "payload",
                    payload.hex(),
                )
            if measure.get(3) == 0:
                self.lock_ms = self.lock_weight = None
            if measure.get(3) == 1 and measure.get(2) == 1 and measure[1] > 0:
                received_ms = time.time_ns() // 1_000_000
                # Emit each lock notification; session events can repeat on the scale.
                if self.lock_weight != measure[1]:
                    self.lock_ms = received_ms
                    self.lock_weight = measure[1]
                if self.on_lock:
                    self.on_lock(payload, self.lock_ms, received_ms)
                self.stable_seen = True
                self.emit("STABLE", format(measure[1] / 10, ".1f"), "kg", ch)
            return
        if service != 1 or kind != 2:
            return
        auth = fields(f.get(3, b""))
        if 3 in auth and auth[3]:
            raise ValueError("scale rejected auth, code %s" % auth[3])
        if cmd == 35 and self.step == "owner":
            self.nonce = os.urandom(16)
            self.step = "challenge"
            self.send_packet("0052", 2, authmsg(26, 30, blob(1, self.nonce)))
        elif cmd == 26 and self.step == "challenge":
            peer = fields(auth[31])
            remote, signature = peer[1], peer[2]
            if len(remote) != 16 or len(signature) != 32:
                raise ValueError("bad challenge format")
            self.keys = HKDF(
                algorithm=hashes.SHA256(),
                length=64,
                salt=self.nonce + remote,
                info=b"miwear-auth",
            ).derive(self.key)
            if not hmac.compare_digest(
                hmac.digest(self.keys[:16], remote + self.nonce, "sha256"), signature
            ):
                raise ValueError("device signature mismatch")
            self.emit("Device signature verified")
            appkey = self.keys[16:32]
            own_sig = hmac.digest(appkey, self.nonce + remote, "sha256")
            info = number(1, 0) + blob(3, b"Mac")
            encrypted = AESCCM(appkey, tag_length=4).encrypt(
                self.keys[36:40] + bytes(8), info, None
            )
            self.step = "confirm"
            self.send_packet("0052", 2, authmsg(27, 32, blob(1, own_sig) + blob(2, encrypted)))
        elif cmd == 27 and self.step == "confirm":
            if fields(auth[33]).get(1) != 1:
                raise ValueError("scale did not confirm")
            self.step = "ready"
            self.emit("AUTHENTICATED; waiting for stable weight")
