"""FG2508WB frames on FFB2 (notify) and FFB1 (write).

D5 carries live weight, D6 carries foot-to-foot impedance after a profile was
written, D8 is a stored record and never a new weighing.
"""
WEIGHT, IMPEDANCE = 0xD5, 0xD6
DEVICE_TYPE = 0x27


def _frame(packet: bytes) -> int | None:
    """Return the frame type of a valid 20-byte notification."""
    if len(packet) != 20 or packet[0] != 0xAC or packet[1] & 0x80:
        return None
    if sum(packet[2:19]) & 31 != packet[19] & 31:
        return None
    return packet[18]


def _grams(word: int) -> int:
    return word & 0x3FFFF


def battery(packet: bytes) -> int | None:
    """Battery percent carried by D5 frames in mode 1 or 2."""
    if _frame(packet) != WEIGHT:
        return None
    offset = {1: 8, 2: 11}.get(packet[6])
    return packet[offset] & 0x7F if offset else None


def live_weight(packet: bytes) -> tuple[float, bool] | None:
    """Every D5 reading as (kg, locked), including the unstable ones before the lock."""
    if _frame(packet) != WEIGHT:
        return None
    word = int.from_bytes(packet[2:6], "big")
    return _grams(word) / 1000, bool(word & (1 << 31))


class StableWeight:
    def __init__(self):
        self.last_grams = None

    def feed(self, packet: bytes) -> float | None:
        if _frame(packet) != WEIGHT:
            return None
        word = int.from_bytes(packet[2:6], "big")
        grams = _grams(word)
        if not grams or not word & (1 << 31):
            self.last_grams = None
            return None
        if grams == self.last_grams:
            return None
        self.last_grams = grams
        return grams / 1000


def impedance(packet: bytes) -> tuple[float, list[float]] | None:
    """Decode a D6 frame into (weight kg, ohms). Ohms is empty when the scale skipped the measurement."""
    if _frame(packet) != IMPEDANCE:
        return None
    count = packet[2]
    end = 4 + 2 * count
    if not 1 <= count <= 6 or end + 5 > 19 or packet[end] != 1:
        return None
    kg = _grams(int.from_bytes(packet[end + 1:end + 5], "big")) / 1000
    raw = [int.from_bytes(packet[i:i + 2], "big") for i in range(4, end, 2)]
    if not any(raw):
        return kg, []
    # Codes of 1500 and above are offset by weight, as with the MS3001 electrode paths.
    return kg, [round(v if v < 1500 else ((v - 1000) - 4 * kg) / 6, 1) for v in raw]


def profile_packet(*, timestamp: int, utc_offset_s: int, height_cm: int, age: int, male: bool,
                   user_index: int = 1) -> bytes:
    """Time and user profile; bit 0 of the function flags asks for impedance."""
    if not (50 <= height_cm <= 250 and 1 <= age <= 120 and 1 <= user_index <= 8):
        raise ValueError("profile out of range")
    body = bytearray([0xAC, DEVICE_TYPE])
    body += int(timestamp).to_bytes(4, "big")
    body += bytes([int(utc_offset_s // 900) & 0xFF, 0, user_index, height_cm])
    body += bytes(2)  # profile weight
    body += bytes([age, 1 if male else 2])
    body += bytes(2)  # target weight
    body += bytes([0x03, 0, 0xD0])
    return bytes(body + bytes([sum(body[2:19]) & 0xFF]))
