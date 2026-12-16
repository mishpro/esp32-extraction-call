#!/usr/bin/env python3
"""Сборка проводного листа S7 (вариант 4: MCP73871 + MT3608).

Источник координат для plan/img/s7/mcp73871-wired.svg.
Запуск:  python3 plan/img/s7/lib/build_wired.py [output.svg]
Лист в миллиметрах, масштаб 1:1. Рамки и штампа нет — только символы,
шины, подписи выводов и примечания.

Проверка: скрипт считает висячие концы (провод, не пришедший ни в вывод,
ни в другой провод) и печатает их число. Норма — 0.
"""
import sys

W, H = 594, 420
GND_T, P3, GND_B = 36, 24, 340
P5_Y = 320
out, pins, wires, dots, links, bodies = [], [], [], [], [], []


def wire(*pts, cls="wire"):
    wires.append(list(pts))
    out.append('<path class="%s" d="M%s"/>' % (cls, " L".join("%s,%s" % p for p in pts)))


def pin(n, x, y):
    pins.append((n, x, y))


def dot(x, y):
    dots.append((x, y))


def text(x, y, s, cls="t pin", anchor="start", rot=None):
    a = ' text-anchor="%s"' % anchor if anchor != "start" else ""
    r = ' transform="rotate(%s %s,%s)"' % (rot, x, y) if rot is not None else ""
    out.append('<text class="%s" x="%s" y="%s"%s%s>%s</text>' % (cls, x, y, a, r, s))


def block(x1, y1, x2, y2, title, sub=()):
    out.append('<rect class="block" x="%s" y="%s" width="%s" height="%s"/>' % (x1, y1, x2 - x1, y2 - y1))
    text(x1 + 2.6, y1 + 5.6, title, cls="t mod")
    for i, s in enumerate(sub):
        text(x1 + 2.6, y1 + 9.4 + i * 3.2, s, cls="t tiny")


def res_v(x, ytop, ybot, label=None, dashed=False):
    """Резистор: корпус фиксированные 12 мм по центру пролёта."""
    c = (ytop + ybot) / 2
    b1, b2 = c - 6, c + 6
    cls = "dash" if dashed else "wire"
    wire((x, ytop), (x, b1), cls=cls); wire((x, b2), (x, ybot), cls=cls)
    links.append(((x, ytop), (x, ybot)))
    out.append('<rect class="%s" x="%s" y="%s" width="3.6" height="12"/>'
               % ("bodyd" if dashed else "body", x - 1.8, b1))
    bodies.append((x - 1.8, b1, x + 1.8, b2))
    if label:
        text(x - 2.8, c + 5, label, cls="t val", anchor="middle", rot=-90)


def cap_v(x, ytop, ybot, label=None, label_dx=3.4, label_dy=4):
    c = (ytop + ybot) / 2
    wire((x, ytop), (x, c - 1.2)); wire((x, c + 1.2), (x, ybot))
    links.append(((x, ytop), (x, ybot)))
    out.append('<path class="body" d="M%s,%sH%sM%s,%sH%s"/>' % (x - 3.4, c - 1.2, x + 3.4, x - 3.4, c + 1.2, x + 3.4))
    bodies.append((x - 3.4, c - 2.4, x + 3.4, c + 2.4))
    if label:
        text(x + label_dx, c + label_dy, label, cls="t val", anchor="middle", rot=-90)


def ntc_v(x, ytop, ybot, label=None):
    c = (ytop + ybot) / 2
    b1, b2 = c - 6, c + 6
    wire((x, ytop), (x, b1)); wire((x, b2), (x, ybot))
    links.append(((x, ytop), (x, ybot)))
    out.append('<rect class="body" x="%s" y="%s" width="3.6" height="12"/>' % (x - 1.8, b1))
    bodies.append((x - 1.8, b1, x + 1.8, b2))
    out.append('<path class="thin" d="M%s,%sL%s,%s"/>' % (x - 5.6, b2 + 2, x + 5.6, b1 - 2))
    if label:
        text(x - 2.8, c + 5, label, cls="t val", anchor="middle", rot=-90)


def gnd(x, y, rot=0):
    out.append('<g transform="translate(%s,%s) rotate(%s)"><path class="wire" d="M0,0V3"/>'
               '<path class="body" d="M-5,3H5M-3,5.5H3M-1,8H1"/></g>' % (x, y, rot))


def tvs_v(x, y):
    out.append('<g transform="translate(%s,%s) rotate(90)"><path class="wire" d="M-6,0H-3M3,0H6"/>'
               '<path class="body" d="M-3,-3L-3,3L-0.6,0Z"/><path class="body" d="M3,-3L3,3L0.6,0Z"/>'
               '<path class="body" d="M-0.6,-3V3M-0.6,-3H-1.8M-0.6,3H0.6"/></g>' % (x, y))
    links.append(((x, y - 6), (x, y + 6)))


def plabel(x, y, s, anchor="start"):
    text(x, y, s, cls="t pin", anchor=anchor)


def build():
    # шапка
    text(24, 14, "Nightcall S7 — проводная схема, вариант 4 (MCP73871 + MT3608)", cls="t sec")
    text(24, 19, "Масштаб 1:1, миллиметры. Точка — электрический узел, пересечение без точки не соединяет.", cls="t tiny")

    # шины
    wire((24, GND_T), (560, GND_T)); gnd(300, GND_T)
    text(24, GND_T - 2, "GND", cls="t net")
    wire((24, P3), (556, P3))
    text(24, P3 - 2, "3V3", cls="t net")
    wire((24, GND_B), (560, GND_B)); gnd(300, GND_B)
    wire((556, GND_T), (556, GND_B)); dot(556, GND_T); dot(556, GND_B)

    # ---- J1 ----
    block(24, 68, 84, 120, "J1")
    plabel(34, 76, "GND", "middle"); plabel(52, 76, "CC2", "middle"); plabel(62, 76, "CC1", "middle")
    plabel(80, 89, "VBUS", "end")
    for n, x in (("GND", 34), ("CC2", 52), ("CC1", 62)):
        pin("J1." + n, x, 68)
    pin("J1.VBUS", 84, 90)
    wire((34, 68), (34, GND_T))
    res_v(52, GND_T, 68, "R1 5.1"); res_v(62, GND_T, 68, "R2 5.1")

    # VBUS
    wire((84, 90), (136, 90))
    pin("D1", 96, 90); wire((96, 90), (96, 82)); tvs_v(96, 76); wire((96, 70), (96, GND_T)); dot(96, 90)
    pin("C1", 104, 90); wire((104, 90), (104, 80)); cap_v(104, 80, 68, "C1 4.7"); wire((104, 68), (104, GND_T)); dot(104, 90)

    # делитель VBUS -> GPIO32
    wire((114, 90), (114, 86))
    res_v(114, 60, 86, "R3 100к"); dot(114, 60)
    res_v(114, GND_T, 60, "R4 100к")
    wire((114, 60), (118, 60)); wire((118, 60), (118, 310)); wire((118, 310), (474, 310))

    # ---- MCP ----
    block(136, 68, 268, 150, "MCP73871")
    text(196, 86, "DS20002090E", cls="t tiny")
    plabel(139, 90, "IN"); plabel(139, 130, "BAT"); plabel(265, 89, "OUT", "end")
    for n, x, lab in (("VSS", 144, "VSS"), ("PROG1", 156, "PROG1"), ("PROG2", 168, "PROG2"),
                      ("SEL", 180, "SEL"), ("PROG3", 192, "PROG3"), ("TE", 204, "TE"),
                      ("THERM", 216, "THERM"), ("CE", 228, "CE"),
                      ("STAT1", 240, "STAT1*"), ("STAT2", 252, "STAT2*")):
        pin("U1." + n, x, 68)
        plabel(x, 76, lab, "middle")
    wire((144, 68), (144, GND_T))
    for x, lab in ((156, "1к"), (180, "0"), (192, "10к"), (204, "0")):
        res_v(x, GND_T, 68, "R" + str(7 + (x - 156) // 12) + " " + lab)
    res_v(168, P3, 68, "R8 0")
    ntc_v(216, GND_T, 68, "NTC 10к")
    wire((228, 68), (228, P3))
    res_v(240, P3, 68, "R12 10к", dashed=True); res_v(252, P3, 68, "R13 10к", dashed=True)

    # BAT
    wire((96, 265), (104, 265)); wire((104, 265), (104, 130)); wire((104, 130), (136, 130))
    # делитель BAT -> GPIO34
    dot(126, 130)
    res_v(126, 96, 130, "R5 100к")
    wire((126, 96), (126, 92)); dot(126, 92)
    res_v(126, GND_T, 92, "R6 100к")
    wire((126, 92), (131, 92)); wire((131, 92), (131, 302)); wire((131, 302), (474, 302))

    # ---- MT3608 ----
    block(140, 248, 240, 292, "MT3608")
    plabel(160, 256, "IN", "middle"); plabel(200, 285, "OUT", "middle"); plabel(230, 285, "GND", "middle")
    pin("U2.IN", 160, 248); pin("U2.OUT", 200, 292); pin("U2.GND", 230, 292)
    wire((268, 90), (290, 90)); wire((290, 90), (290, 240)); wire((290, 240), (160, 240)); wire((160, 240), (160, 248))
    cap_v(284, GND_T, 90, "C3 10мк"); dot(284, 90)
    wire((200, 292), (200, P5_Y)); wire((200, P5_Y), (474, P5_Y))
    wire((230, 292), (230, GND_B))

    # ---- АКБ ----
    block(24, 250, 96, 300, "GB1 + BMS")
    plabel(92, 264, "P+", "end"); plabel(92, 284, "P-", "end")
    pin("GB1.P", 96, 265); pin("GB1.N", 96, 285)
    wire((96, 285), (100, 285)); wire((100, 285), (100, GND_B))

    # ---- OLED ----
    block(326, 90, 398, 134, "SSD1306 128×64")
    plabel(336, 99, "VCC", "middle"); plabel(350, 99, "GND", "middle")
    plabel(394, 106, "SDA", "end"); plabel(394, 121, "SCL", "end")
    pin("OLED.VCC", 336, 90); pin("OLED.GND", 350, 90)
    pin("OLED.SDA", 398, 105); pin("OLED.SCL", 398, 120)
    wire((336, 90), (336, P3)); wire((350, 90), (350, GND_T))

    # ---- кнопки ----
    block(318, 200, 398, 270, "X2 BTN1 / X3 BTN2 / S1")
    text(321, 209, "S1 рвёт BTN1", cls="t tiny")
    plabel(394, 216, "BTN1", "end"); plabel(394, 236, "BTN2", "end"); plabel(394, 256, "S1", "end")
    pin("SW.BTN1", 398, 215); pin("SW.BTN2", 398, 235); pin("SW.FUSE", 398, 255)
    pin("SW.P33", 322, 200); pin("SW.GND", 336, 270)
    wire((322, 200), (322, P3)); wire((336, 270), (336, GND_B))

    # ---- DevKit ----
    block(474, 68, 548, 330, "ESP32")
    text(477, 78, "DevKit V1", cls="t tiny")
    plabel(512, 76, "3V3", "middle"); plabel(534, 76, "GND", "middle")
    pin("U3.3V3", 512, 68); pin("U3.GND", 534, 68)
    wire((512, 68), (512, P3)); wire((534, 68), (534, GND_T))
    for n, y in (("GPIO25", 110), ("GPIO26", 120), ("SDA", 140), ("SCL", 150),
                 ("GPIO4", 230), ("GPIO14", 250), ("GPIO27", 270),
                 ("GPIO34", 302), ("GPIO32", 310), ("5V", 320)):
        pin("U3." + n, 474, y)
        plabel(477, y + 1, n)
    wire((474, 330), (474, GND_B))
    wire((474, 110), (466, 110), cls="dash"); text(464, 111, "← STAT1", cls="t net", anchor="end")
    wire((474, 120), (466, 120), cls="dash"); text(464, 121, "← STAT2", cls="t net", anchor="end")

    # сигналы OLED/кнопок
    wire((398, 105), (430, 105)); wire((430, 105), (430, 140)); wire((430, 140), (474, 140))
    wire((398, 120), (444, 120)); wire((444, 120), (444, 150)); wire((444, 150), (474, 150))
    res_v(430, P3, 105, "R14 4.7к"); dot(430, 105)
    res_v(444, P3, 120, "R15 4.7к"); dot(444, 120)
    wire((398, 215), (440, 215)); wire((440, 215), (440, 230)); wire((440, 230), (474, 230))
    wire((398, 235), (446, 235)); wire((446, 235), (446, 250)); wire((446, 250), (474, 250))
    wire((398, 255), (452, 255)); wire((452, 255), (452, 270)); wire((452, 270), (474, 270))

    # конденсаторы 5V
    cap_v(430, P5_Y, GND_B, "C4 470мк"); dot(430, P5_Y)
    cap_v(442, P5_Y, GND_B, "C5 10мк"); dot(442, P5_Y)

    # примечания
    text(24, 362, "ПРИМЕЧАНИЯ", cls="t sec")
    for i, line in enumerate([
        "1. Земля — две шины (сверху и снизу), соединены проводом справа; это одна цепь GND.",
        "2. 3V3 — от пина DevKit (AMS1117); 5V — от MT3608 напрямую в пин 5V DevKit.",
        "3. Пунктир — опция: STAT1*/STAT2*, R12/R13 и провода на GPIO25/26 ставятся вместе и только при наличии пятаков.",
        "4. R7 1 кОм → 1 А заряда (предел); R8 → 3V3 = вход USB 500 мА; R10 10 кОм → 100 мА терминации; R9/R11 = 0 Ом (SEL=0, TE=0).",
        "5. Делители: R3/R4 (VBUS→GPIO32) и R5/R6 (BAT→GPIO34), 100 кОм; R14/R15 = 4.7 кОм (I²C).",
        "6. Точка — узел соединения; пересечение без точки не соединяет.",
        "7. Модули показаны блоками; распайку клона проверять на плате.",
    ]):
        text(24, 368 + i * 4.4, line, cls="t tiny")


build()

# --- проверка висячих концов ---
pset = {(round(x, 2), round(y, 2)) for _, x, y in pins}
seg = []
for w in wires:
    for a, b in zip(w, w[1:]):
        seg.append(((round(a[0], 2), round(a[1], 2)), (round(b[0], 2), round(b[1], 2))))
for a, b in links:
    seg.append(((round(a[0], 2), round(a[1], 2)), (round(b[0], 2), round(b[1], 2))))

dang = []
for w in wires:
    for p in (w[0], w[-1]):
        q = (round(p[0], 2), round(p[1], 2))
        ok = q in pset
        for (x1, y1), (x2, y2) in seg:
            if x1 == x2 == q[0] and min(y1, y2) <= q[1] <= max(y1, y2):
                ok = True
            if y1 == y2 == q[1] and min(x1, x2) <= q[0] <= max(x1, x2):
                ok = True
        if not ok:
            dang.append((q, w[0], w[-1]))

head = '''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="%dmm" height="%dmm" viewBox="0 0 %d %d">
<title>Nightcall S7 — проводная схема варианта 4 (MCP73871 + MT3608)</title>
<defs><style>
.wire{stroke:#000;stroke-width:0.35;fill:none;stroke-linecap:round;stroke-linejoin:round}
.body{stroke:#000;stroke-width:0.5;fill:none;stroke-linecap:round;stroke-linejoin:round}
.bodyd{stroke:#000;stroke-width:0.5;fill:none;stroke-dasharray:1.6 1.1}
.thin{stroke:#000;stroke-width:0.25;fill:none}
.dash{stroke:#000;stroke-width:0.35;fill:none;stroke-dasharray:1.4 1.0}
.block{stroke:#000;stroke-width:0.6;fill:none}
.t{font-family:'DejaVu Sans','Liberation Sans',sans-serif;fill:#000}
.pin{font-size:1.9px}.val{font-size:1.9px}.net{font-size:2.2px;font-weight:bold}
.mod{font-size:2.6px;font-weight:bold}.tiny{font-size:1.8px}.sec{font-size:3.0px;font-weight:bold}
</style></defs>''' % (W, H, W, H)
svg = head + "\n" + "\n".join(out) + "\n" + \
      "\n".join('<circle cx="%s" cy="%s" r="0.8" fill="#000"/>' % d for d in dots) + "\n</svg>\n"

dst = sys.argv[1] if len(sys.argv) > 1 else "plan/img/s7/mcp73871-wired.svg"
open(dst, "w").write(svg)
cross = []
for (x1, y1, x2, y2) in bodies:
    for w in wires:
        for a, b in zip(w, w[1:]):
            ax, ay = a; bx, by = b
            if ax == bx and x1 < ax < x2:
                lo, hi = sorted((ay, by))
                if lo < y1 and hi > y2:
                    cross.append((ax, y1, y2))
            if ay == by and y1 < ay < y2:
                lo, hi = sorted((ax, bx))
                if lo < x1 and hi > x2:
                    cross.append((ay, x1, x2))

print("dangling:", len(dang), " through-body:", len(cross))
for d in dang:
    print("  dangling", d[0], d[1], "->", d[2])
for c in cross:
    print("  through-body at", c)
