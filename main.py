#!/usr/bin/env python3
"""Friday 27 November 2026 world news in one image.

Pure Python standard library: my own raster canvas, my own 5x7 bitmap
font, my own PNG encoder. No imaging library, no network, no randomness,
no clock. Running it twice writes byte-identical output.
"""

import os
import struct
import zlib

W = 1024
H = 1024

# ---------------------------------------------------------------- palette
PAPER = (250, 246, 236)
PANEL = (253, 252, 248)
INK = (30, 30, 34)
NAVY = (22, 44, 88)
RED = (178, 34, 34)
GOLD = (198, 148, 52)
BLUE = (38, 84, 160)
TEAL = (14, 110, 110)
AMBER = (176, 108, 20)
PURPLE = (96, 58, 140)
GREY = (110, 110, 116)
FAINT = (200, 192, 176)
WHITE = (255, 255, 255)

# ------------------------------------------------------- 5x7 bitmap font
# Each glyph is 7 rows; each row is a 5-bit mask, bit 4 is the left pixel.
FONT = {
    "A": (14, 17, 17, 31, 17, 17, 17),
    "B": (30, 17, 17, 30, 17, 17, 30),
    "C": (14, 17, 16, 16, 16, 17, 14),
    "D": (30, 17, 17, 17, 17, 17, 30),
    "E": (31, 16, 16, 30, 16, 16, 31),
    "F": (31, 16, 16, 30, 16, 16, 16),
    "G": (14, 17, 16, 23, 17, 17, 15),
    "H": (17, 17, 17, 31, 17, 17, 17),
    "I": (14, 4, 4, 4, 4, 4, 14),
    "J": (7, 2, 2, 2, 2, 18, 12),
    "K": (17, 18, 20, 24, 20, 18, 17),
    "L": (16, 16, 16, 16, 16, 16, 31),
    "M": (17, 27, 21, 21, 17, 17, 17),
    "N": (17, 25, 21, 19, 17, 17, 17),
    "O": (14, 17, 17, 17, 17, 17, 14),
    "P": (30, 17, 17, 30, 16, 16, 16),
    "Q": (14, 17, 17, 17, 21, 18, 13),
    "R": (30, 17, 17, 30, 20, 18, 17),
    "S": (15, 16, 16, 14, 1, 1, 30),
    "T": (31, 4, 4, 4, 4, 4, 4),
    "U": (17, 17, 17, 17, 17, 17, 14),
    "V": (17, 17, 17, 17, 17, 10, 4),
    "W": (17, 17, 17, 21, 21, 27, 17),
    "X": (17, 17, 10, 4, 10, 17, 17),
    "Y": (17, 17, 10, 4, 4, 4, 4),
    "Z": (31, 1, 2, 4, 8, 16, 31),
    "0": (14, 17, 19, 21, 25, 17, 14),
    "1": (4, 12, 4, 4, 4, 4, 14),
    "2": (14, 17, 1, 6, 8, 16, 31),
    "3": (31, 2, 4, 2, 1, 17, 14),
    "4": (2, 6, 10, 18, 31, 2, 2),
    "5": (31, 16, 30, 1, 1, 17, 14),
    "6": (6, 8, 16, 30, 17, 17, 14),
    "7": (31, 1, 2, 4, 8, 8, 8),
    "8": (14, 17, 17, 14, 17, 17, 14),
    "9": (14, 17, 17, 15, 1, 2, 12),
    " ": (0, 0, 0, 0, 0, 0, 0),
    ".": (0, 0, 0, 0, 0, 12, 12),
    ",": (0, 0, 0, 0, 12, 4, 8),
    ":": (0, 12, 12, 0, 12, 12, 0),
    ";": (0, 12, 12, 0, 12, 4, 8),
    "'": (4, 4, 8, 0, 0, 0, 0),
    "-": (0, 0, 0, 14, 0, 0, 0),
    "/": (1, 2, 2, 4, 8, 8, 16),
    "(": (2, 4, 8, 8, 8, 4, 2),
    ")": (8, 4, 2, 2, 2, 4, 8),
    "%": (25, 26, 2, 4, 8, 11, 19),
    "+": (0, 4, 4, 31, 4, 4, 0),
    "&": (12, 18, 20, 8, 21, 18, 13),
    "$": (4, 15, 20, 14, 5, 30, 4),
    "?": (14, 17, 1, 6, 4, 0, 4),
    "!": (4, 4, 4, 4, 4, 0, 4),
    '"': (10, 10, 0, 0, 0, 0, 0),
    "=": (0, 0, 31, 0, 31, 0, 0),
}


def text_width(text, scale):
    return len(text) * 6 * scale


def wrap(text, width, scale):
    """Greedy word wrap; returns a list of lines that fit width pixels."""
    words = text.split(" ")
    lines = []
    cur = ""
    for word in words:
        trial = word if not cur else cur + " " + word
        if text_width(trial, scale) <= width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


# ------------------------------------------------------------------ canvas
class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)
        self.fill_rect(0, 0, w, h, bg)

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i] = color[0]
            self.px[i + 1] = color[1]
            self.px[i + 2] = color[2]

    def fill_rect(self, x, y, w, h, color):
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        r, g, b = color
        for yy in range(y0, y1):
            base = (yy * self.w + x0) * 3
            for xx in range(x0, x1):
                i = base + (xx - x0) * 3
                self.px[i] = r
                self.px[i + 1] = g
                self.px[i + 2] = b

    def rect(self, x, y, w, h, color, t=2):
        self.fill_rect(x, y, w, t, color)
        self.fill_rect(x, y + h - t, w, t, color)
        self.fill_rect(x, y, t, h, color)
        self.fill_rect(x + w - t, y, t, h, color)

    def line(self, x0, y0, x1, y1, color, t=1):
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            for a in range(t):
                for b in range(t):
                    self.set(x0 + a, y0 + b, color)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def fill_circle(self, cx, cy, r, color):
        for yy in range(cy - r, cy + r + 1):
            dx = int((r * r - (yy - cy) * (yy - cy)) ** 0.5) if abs(yy - cy) <= r else 0
            self.fill_rect(cx - dx, yy, dx * 2 + 1, 1, color)

    def text(self, x, y, s, scale, color):
        s = s.upper()
        cx = x
        for ch in s:
            glyph = FONT.get(ch, FONT[" "])
            for row in range(7):
                bits = glyph[row]
                for col in range(5):
                    if bits & (1 << (4 - col)):
                        self.fill_rect(cx + col * scale, y + row * scale,
                                       scale, scale, color)
            cx += 6 * scale
        return cx

    def text_center(self, y, s, scale, color):
        self.text((self.w - text_width(s, scale)) // 2, y, s, scale, color)


# -------------------------------------------------------------- PNG writer
def _chunk(typ, data):
    out = struct.pack(">I", len(data)) + typ + data
    out += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
    return out


def encode_png(canvas):
    raw = bytearray()
    stride = canvas.w * 3
    for y in range(canvas.h):
        raw.append(0)
        raw += canvas.px[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", canvas.w, canvas.h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + _chunk(b"IHDR", ihdr)
            + _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + _chunk(b"IEND", b""))


# ------------------------------------------------------------------- icons
def icon_drone(cv, x, y, s, color):
    # Quad-rotor drone: central body, four arms, four rotor discs.
    u = s // 28
    cv.fill_rect(x + 10 * u, y + 12 * u, 8 * u, 5 * u, color)
    for ax, ay in ((2, 4), (24, 4), (2, 22), (24, 22)):
        cv.line(x + 14 * u, y + 14 * u, x + ax * u, y + ay * u, color, 2)
        cv.fill_rect(x + (ax - 4) * u, y + (ay - 1) * u, 8 * u, 2 * u, color)
    # burst below: small star
    cx, cy = x + 14 * u, y + 24 * u
    cv.line(cx - 4 * u, cy, cx + 4 * u, cy, color, 1)
    cv.line(cx, cy - 4 * u, cx, cy + 4 * u, color, 1)
    cv.line(cx - 3 * u, cy - 3 * u, cx + 3 * u, cy + 3 * u, color, 1)
    cv.line(cx - 3 * u, cy + 3 * u, cx + 3 * u, cy - 3 * u, color, 1)


def icon_storm(cv, x, y, s, color):
    # Rain cloud with a lightning bolt.
    u = s // 28
    cv.fill_circle(x + 9 * u, y + 10 * u, 6 * u, color)
    cv.fill_circle(x + 17 * u, y + 8 * u, 7 * u, color)
    cv.fill_circle(x + 23 * u, y + 12 * u, 5 * u, color)
    cv.fill_rect(x + 4 * u, y + 10 * u, 24 * u, 6 * u, color)
    # rain
    for rx in (7, 13, 19, 25):
        cv.line(x + rx * u, y + 20 * u, x + (rx - 2) * u, y + 26 * u, color, 1)
    # lightning
    pts = [(16, 14), (12, 21), (15, 21), (11, 27), (18, 19), (14, 19), (18, 14)]
    for a, b in zip(pts, pts[1:]):
        cv.line(x + a[0] * u, y + a[1] * u, x + b[0] * u, y + b[1] * u, GOLD, 2)


# ------------------------------------------------------------------ panels
def draw_panel(cv, x, y, w, h, kicker, kcolor, headline, body, stat,
                icon=None, icon_color=None, head_lh=26, body_lh=18):
    cv.fill_rect(x, y, w, h, PANEL)
    cv.rect(x, y, w, h, INK, 2)
    cv.fill_rect(x, y, w, 30, kcolor)
    cv.text(x + 12, y + 8, kicker, 2, WHITE)
    head_w = w - 24 - (104 if icon else 0)
    lines = wrap(headline, head_w, 3)
    hy = y + 42
    for ln in lines:
        cv.text(x + 12, hy, ln, 3, INK)
        hy += head_lh
    if icon == "drone":
        icon_drone(cv, x + w - 96, y + 40, 88, icon_color or INK)
    elif icon == "storm":
        icon_storm(cv, x + w - 96, y + 40, 88, icon_color or INK)
    cv.fill_rect(x + 12, hy + 6, w - 24, 2, GOLD)
    by = hy + 16
    for ln in wrap(body, w - 24, 2):
        cv.text(x + 12, by, ln, 2, INK)
        by += body_lh
    cv.fill_rect(x + 12, y + h - 36, w - 24, 2, FAINT)
    cv.text(x + 12, y + h - 28, stat, 2, kcolor)


MORE_LEFT = [
    "US TARIFFS: PARTNERS REJECT NEW DUTIES ON 14 ECONOMIES; CHINA FACES 20%.",
    "HAMAS WEIGHS REPLY TO ISRAELI STRIKES; AT LEAST 10 KILLED IN GAZA.",
    "TRUMP URGES PUTIN TO END AGGRESSION ACROSS EUROPE AFTER SHENZHEN TALKS.",
    "NORTH KOREA SUSPENDS SOME MILITARY AID TO RUSSIA IN DIPLOMATIC ROW.",
    "CONGO EBOLA: 12,021 CASES, 5,904 DEAD; FASTEST OUTBREAK ON RECORD.",
    "UN SEES ZERO GROWTH IN GLOBAL MARITIME TRADE IN 2026.",
    "BRITAIN CONTACTS 100,000 VETERANS OVER WAR READINESS.",
    "NEW ZEALAND: RULING COALITION ONE SEAT SHORT; HUNG PARLIAMENT.",
]
MORE_RIGHT = [
    "AMAZON WORKERS STRIKE IN 20+ COUNTRIES ON BLACK FRIDAY.",
    "UK: DWP TAKES SERVICES OFFLINE AFTER CYBER INCIDENT.",
    "GUINEA-BISSAU: MILITARY DELAYS CIVILIAN RULE UNTIL 2028.",
    "UK ENERGY BILLS TO RISE 26% IN JANUARY, GAS PRICES SURGE.",
    "TAIWAN HOLDS LOCAL ELECTIONS AMID CHINA INTERFERENCE FEARS.",
    "COSTA RICA DENIES ENTRY TO UN RAPPORTEUR ALBANESE.",
    "ARGENTINA BANS CENTRAL BANK FUNDING OF GOVERNMENT SPENDING.",
    "BLACK FRIDAY SALES EXPAND WORLDWIDE; ASIAN SHARES REBOUND.",
]


def render():
    cv = Canvas(W, H, PAPER)

    # Masthead.
    cv.fill_rect(0, 0, W, 104, NAVY)
    cv.fill_rect(0, 104, W, 4, GOLD)
    cv.text_center(16, "FRIDAY 27 NOVEMBER 2026", 4, WHITE)
    cv.text_center(64, "MORNING EDITION  -  THE WORLD IN ONE IMAGE", 2, GOLD)

    # Lead row: two big panels.
    draw_panel(cv, 12, 120, 494, 272, "MIDDLE EAST", RED,
               "DRONE ATTACK IN KUWAIT KILLS TWO ITALIANS",
               "Two Rheinmetall technicians dead. Kuwait and Italy blame "
               "Iran. Tehran denies it, calling the strike a false flag. "
               "A Kuwaiti and a Pakistani were hurt.",
               "IRAN BLAMED  -  TEHRAN DENIES IT",
               icon="drone", icon_color=RED)
    draw_panel(cv, 518, 120, 494, 272, "UNITED STATES", BLUE,
               "THANKSGIVING STORM BATTERS US EAST COAST",
               "A nor'easter floods coasts and cuts power to hundreds of "
               "thousands. Travel is disrupted and the Macy's parade is "
               "postponed.",
               "HUNDREDS OF THOUSANDS WITHOUT POWER",
               icon="storm", icon_color=BLUE)

    # Second row: three panels.
    draw_panel(cv, 12, 404, 328, 232, "EUROPE", NAVY,
               "DE COS TO LEAD EUROPEAN CENTRAL BANK",
               "First Spaniard to head the ECB. Succeeds Lagarde on "
               "7 February. Eurozone inflation is 4%.",
               "FIRST SPANIARD AT THE ECB",
               head_lh=24, body_lh=17)
    draw_panel(cv, 348, 404, 328, 232, "ENERGY", AMBER,
               "ARAMCO REFINERY HIT, ONE WORKER KILLED",
               "Attack on the Jazan refinery halts part of operations. "
               "The coalition blames Houthi rebels.",
               "JAZAN, SAUDI ARABIA",
               head_lh=24, body_lh=17)
    draw_panel(cv, 684, 404, 328, 232, "EUROPE", PURPLE,
               "EU BUDGET TALKS STALL OVER UKRAINE AID",
               "Merz pushes a EUR 45BN loan for 2027. Slovakia, Hungary "
               "and Czechia object to the plan.",
               "EUR 45BN FOR 2027",
               head_lh=24, body_lh=17)

    # More from the morning.
    cv.fill_rect(12, 648, 1000, 34, RED)
    cv.text(26, 657, "MORE FROM THE MORNING", 3, WHITE)
    cv.text(1012 - 12 - text_width("27 NOV 2026", 2), 659, "27 NOV 2026", 2, WHITE)
    for col_x, items in ((12, MORE_LEFT), (518, MORE_RIGHT)):
        iy = 692
        for item in items:
            cv.fill_rect(col_x, iy + 4, 8, 8, RED)
            for ln in wrap(item, 478 - 16, 2):
                cv.text(col_x + 16, iy, ln, 2, INK)
                iy += 17
            iy += 3

    # Footer credit.
    cv.text_center(1004, "SOURCES: AP, REUTERS, BBC, FT, BLOOMBERG, UNCTAD",
                   2, GREY)

    return encode_png(cv)


def main():
    out = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "entry.png"), "wb") as f:
        f.write(render())


if __name__ == "__main__":
    main()
