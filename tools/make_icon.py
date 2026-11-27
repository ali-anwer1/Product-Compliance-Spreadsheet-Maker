"""Writes app\\gui\\icon.ico (16, 32, 48 px): a blue rounded square with a white tick. Pure Python, no packages.
   python tools\\make_icon.py"""
import struct
from pathlib import Path

BLUE, WHITE = (0x0B, 0x5C, 0xAD), (0xFF, 0xFF, 0xFF)


def pixels(n: int):
    """Rows top-to-bottom of (r, g, b, a)."""
    r = n * 0.22  # corner radius
    tick = [(0.24, 0.52), (0.42, 0.70), (0.76, 0.32)]  # the tick's three points, as fractions of n
    w = max(1.6, n * 0.11)  # stroke half-width
    out = []
    for y in range(n):
        row = []
        for x in range(n):
            cx, cy = x + 0.5, y + 0.5
            dx = max(r - cx, 0, cx - (n - r))
            dy = max(r - cy, 0, cy - (n - r))
            if dx * dx + dy * dy > r * r:
                row.append((0, 0, 0, 0))
                continue
            d = min(_seg(cx, cy, tick[i][0] * n, tick[i][1] * n, tick[i + 1][0] * n, tick[i + 1][1] * n) for i in range(2))
            row.append((*WHITE, 255) if d <= w else (*BLUE, 255))
        out.append(row)
    return out


def _seg(px, py, ax, ay, bx, by):
    vx, vy, wx, wy = bx - ax, by - ay, px - ax, py - ay
    t = max(0.0, min(1.0, (wx * vx + wy * vy) / (vx * vx + vy * vy)))
    return ((px - ax - t * vx) ** 2 + (py - ay - t * vy) ** 2) ** 0.5


def bmp(n: int) -> bytes:
    rows = pixels(n)
    xor = b"".join(bytes((b, g, r, a)) for row in reversed(rows) for (r, g, b, a) in row)  # BGRA, bottom-up
    mask_row = ((n + 31) // 32) * 4
    and_mask = bytes(mask_row * n)  # alpha does the masking
    header = struct.pack("<IiiHHIIiiII", 40, n, n * 2, 1, 32, 0, len(xor) + len(and_mask), 0, 0, 0, 0)
    return header + xor + and_mask


def ico(sizes=(16, 32, 48)) -> bytes:
    images = [bmp(n) for n in sizes]
    head = struct.pack("<HHH", 0, 1, len(sizes))
    offset = 6 + 16 * len(sizes)
    entries = b""
    for n, data in zip(sizes, images):
        entries += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    return head + entries + b"".join(images)


if __name__ == "__main__":
    out = Path(__file__).resolve().parent.parent / "app" / "gui" / "icon.ico"
    out.write_bytes(ico())
    print("written:", out)
