"""Integer and length-delimited fields of the MS3001 protobuf messages."""


def varint(n):
    if n < 0:
        raise ValueError("Unsigned protobuf field cannot be negative")
    out = bytearray()
    while n >= 128:
        out.append((n & 127) | 128)
        n >>= 7
    out.append(n)
    return bytes(out)


def number(k, n):
    return varint(k * 8) + varint(n)


def blob(k, b):
    return varint(k * 8 + 2) + varint(len(b)) + b


def fields(data):
    i = 0

    def read():
        nonlocal i
        v = 0
        for shift in range(0, 70, 7):
            if i >= len(data):
                break
            b = data[i]
            i += 1
            v |= (b & 127) << shift
            if b < 128:
                return v
        raise ValueError("invalid varint")

    out = {}
    while i < len(data):
        tag = read()
        k, w = tag >> 3, tag & 7
        if k == 0:
            raise ValueError("zero field")
        if w == 0:
            v = read()
        else:
            if w == 2:
                n = read()
            elif w in (1, 5):
                n = 8 if w == 1 else 4
            else:
                raise ValueError("unsupported wire type")
            if i + n > len(data):
                raise ValueError("truncated field")
            v = data[i : i + n]
            i += n
        out[k] = v
    return out


def authmsg(cmd, sub, payload):
    return number(1, 1) + number(2, cmd) + blob(3, blob(sub, payload))
