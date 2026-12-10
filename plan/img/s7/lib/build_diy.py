#!/usr/bin/env python3
"""Лист S7, DIY-стенд по ADR-0028: USB-C + TP4056 + ключ + MT3608.

Запуск: python3 plan/img/s7/lib/build_diy.py
Выход:  plan/img/s7/diy-wired.svg
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from schematic import Sheet

s = Sheet(420, 297, style="iec")

s.text(8, 10, "Nightcall S7 — питание, DIY-стенд (ADR-0028): USB-C + TP4056 + ключ + MT3608", cls="sec")
s.text(8, 15, "Масштаб 1:1, мм. Точка — узел; пересечение без точки не соединяет.", cls="tiny")

# ---------------- USB-C ----------------
s.block(14, 40, 70, 96, "J1 USB-C")
s.text(16.6, 60, "5.1 кОм CC", cls="tiny")
s.pin("J1.GND", 22, 40); s.pin("J1.CC2", 42, 40); s.pin("J1.CC1", 52, 40)
s.pin("J1.VBUS", 70, 64)
for x, n in ((22, "GND"), (42, "CC2"), (52, "CC1")):
    s.text(x, 52, n, cls="pin", anchor="middle")
s.text(66, 63, "VBUS", cls="pin", anchor="end")
s.wire((22, 40), (22, 30)); s.gnd(22, 30)
s.res(42, 26, 42, 40, "R1 5.1к"); s.gnd(42, 26)
s.res(52, 26, 52, 40, "R2 5.1к"); s.gnd(52, 26)

# VBUS: ветка TP4056 и ветка диода
s.wire((70, 64), (110, 64))
s.junction(74, 64); s.wire((74, 64), (74, 120)); s.wire((74, 120), (100, 120))
s.junction(86, 64)
s.junction(110, 64)
s.wire((110, 64), (110, 70)); s.diode(110, 76, "schottky", rot=90, label=None)
s.text(104, 76, "D2 SS34", cls="val", anchor="middle", rot=-90)
s.wire((110, 82), (110, 86)); s.wire((110, 86), (370, 86))

# ---------------- TP4056 ----------------
s.block(100, 110, 190, 180, "U1 TP4056", ["линейный, 1 A, Rprog 500 мА"])
s.pin("U1.IN", 100, 120); s.pin("U1.BAT", 100, 160)
s.pin("U1.GND", 150, 180); s.pin("U1.PROG", 120, 180); s.pin("U1.CHG", 190, 140)
s.text(103, 125, "IN"); s.text(103, 165, "BAT")
s.text(150, 176, "GND", cls="pin", anchor="middle")
s.text(120, 176, "PROG", cls="pin", anchor="middle")
s.text(187, 144, "CHG", cls="pin", anchor="end")
s.wire((150, 180), (150, 186)); s.gnd(150, 186)
s.wire((120, 180), (120, 184)); s.res(120, 184, 120, 208, "R3 2.4к"); s.gnd(120, 208)
s.wire((190, 140), (196, 140)); s.junction(196, 140)
s.wire((196, 140), (196, 130)); s.res(196, 130, 196, 106, "R4 10к")
s.wire((196, 106), (196, 100)); s.net_flag(196, 100, "3V3", "u")
s.wire((196, 140), (196, 146)); s.net_flag(196, 146, "CHG 25", "d")

# ---------------- АКБ ----------------
s.block(14, 210, 90, 262, "GB1 18650 + BMS 4.28 В")
s.pin("GB1.P", 90, 225); s.pin("GB1.N", 90, 247)
s.text(86, 224, "P+", cls="pin", anchor="end"); s.text(86, 246, "P-", cls="pin", anchor="end")
s.wire((90, 225), (94, 225)); s.wire((94, 225), (94, 160)); s.wire((94, 160), (100, 160))
s.wire((90, 247), (96, 247)); s.wire((96, 247), (96, 252)); s.gnd(96, 252)
s.junction(94, 200)

# ---------------- ключ ----------------
s.block(210, 110, 260, 160, "Q1/Q2 ключ", ["P-MOSFET + NPN, закрыт при VBUS"])
s.pin("Q.IN", 210, 120); s.pin("Q.OUT", 260, 120); s.pin("Q.CTRL", 235, 160)
s.text(213, 125, "IN"); s.text(257, 125, "OUT", cls="pin", anchor="end")
s.text(235, 156, "CTRL", cls="pin", anchor="middle")
s.wire((94, 225), (204, 225)); s.wire((204, 225), (204, 120)); s.wire((204, 120), (210, 120))
s.wire((235, 160), (235, 168)); s.net_flag(235, 168, "VBUS (закрыть)", "d")

# ---------------- MT3608 ----------------
s.block(280, 110, 350, 180, "U2 MT3608", ["boost, выход 5.35 В"])
s.pin("U2.IN", 280, 120); s.pin("U2.GND", 315, 180); s.pin("U2.OUT", 350, 150)
s.text(283, 125, "IN"); s.text(315, 176, "GND", cls="pin", anchor="middle")
s.text(347, 149, "OUT", cls="pin", anchor="end")
s.wire((260, 120), (280, 120))
s.wire((315, 180), (315, 186)); s.gnd(315, 186)
s.wire((350, 150), (370, 150)); s.junction(370, 86)

# ---------------- конденсаторы и выход 5 В ----------------
s.wire((370, 86), (370, 150))
s.junction(370, 100); s.wire((370, 100), (386, 100))
s.cap(386, 100, 386, 124, "C1 470мк"); s.gnd(386, 124)
s.junction(370, 120); s.wire((370, 120), (400, 120))
s.cap(400, 120, 400, 144, "C2 10мк"); s.gnd(400, 144)
s.wire((370, 86), (404, 86)); s.net_flag(404, 86, "5V", "r")

# ---------------- датчики ----------------
# VBUS до диода
s.wire((86, 68), (86, 68))
s.wire((86, 64), (86, 68)); s.res(86, 68, 86, 92, "R5 100к")
s.junction(86, 98); s.res(86, 98, 86, 122, "R6 100к"); s.gnd(86, 122)
s.wire((86, 98), (92, 98)); s.net_flag(92, 98, "32", "r")
# BAT
s.wire((94, 200), (110, 200)); s.res(110, 200, 110, 224, "R7 100к")
s.junction(110, 230); s.res(110, 230, 110, 254, "R8 100к"); s.gnd(110, 254)
s.cap(120, 230, 120, 254, "C3 100н")
s.wire((110, 230), (120, 230)); s.wire((120, 254), (110, 254))
s.wire((110, 230), (126, 230)); s.net_flag(126, 230, "34", "r")

# ---------------- примечания ----------------
s.text(215, 240, "ПРИМЕЧАНИЯ", cls="sec")
for i, line in enumerate([
    "1. Ключ обязателен: у MT3608 нет EN, без него буст питает нагрузку при воткнутом кабеле.",
    "2. Нет OVP: только 5.1 кОм на CC и TVS; 9/12 В не подавать.",
    "3. Заряд 500 мА (Rprog 2.4 кОм); C1 470 мкФ на узле 5 В, C3 100 нФ на BAT.",
    "4. Метки 32/34 — GPIO32 (VBUS до диода) и GPIO34 (BAT), CHG 25 — GPIO25.",
    "5. GND — отдельными знаками у каждого узла: одна цепь, разведена звездой на макетке.",
    "6. Модули показаны блоками; распайку клона проверять на плате.",
]):
    s.text(215, 246 + i * 4.8, line, cls="tiny")

r = s.check()
for key in ("dangling", "through_body", "text_overlaps", "junction_off_wire", "flag_on_wire",
            "body_overlap", "text_in_block", "text_out_of_sheet", "text_on_wire"):
    if r[key]:
        print(key, "->", r[key])
out = pathlib.Path(__file__).resolve().parents[1] / "diy-wired.svg"
s.save(str(out))
print("wrote", out, "| unconnected:", r["unconnected_pins"])
