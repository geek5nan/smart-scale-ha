"""Synthetic FG2508WB notifications for the tests: invented readings, valid checksums.

Layout (20 bytes): AC 29, payload, 0x29 at 17, frame type at 18, and the low five bits of the
sum of bytes 2..18 at 19. Real captures stay outside the repository; to check the decoder
against a scale, record frames locally and compare as in doc/en/development.md.
"""


def _finish(body: bytearray, kind: int) -> bytes:
    body[17], body[18] = 0x29, kind
    body[19] = sum(body[2:19]) & 31
    return bytes(body)


def weight(grams: int, stable: bool, battery: int = 100) -> bytes:
    """D5 live weight in mode 2, which carries the battery level."""
    body = bytearray(20)
    body[0], body[1] = 0xAC, 0x29
    body[2:6] = (grams | (int(stable) << 31)).to_bytes(4, "big")
    body[6], body[11] = 2, battery
    return _finish(body, 0xD5)


def impedance(grams: int, ohms: tuple[int, int] | None) -> bytes:
    """D6 foot-to-foot impedance (two paths, or zeros when the scale skipped it) with the weight."""
    body = bytearray(20)
    body[0], body[1], body[2] = 0xAC, 0x29, 2
    for i, value in enumerate(ohms or (0, 0)):
        body[4 + 2 * i:6 + 2 * i] = value.to_bytes(2, "big")
    body[8] = 1
    body[9:13] = (grams | 1 << 31).to_bytes(4, "big")
    return _finish(body, 0xD6)


def stored() -> bytes:
    """D8, a record the scale kept from an earlier weighing: never a new one."""
    body = bytearray(20)
    body[0], body[1] = 0xAC, 0x29
    body[2:10] = bytes.fromhex("016A000000801320")
    return _finish(body, 0xD8)


# One invented person throughout: 78.4 kg, paths of 520 and 470 ohms.
MEASURED = impedance(78400, (520, 470))
SKIPPED = impedance(78700, None)
STORED = stored()
