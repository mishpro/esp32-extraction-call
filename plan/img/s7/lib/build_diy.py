#!/usr/bin/env python3
"""Лист S7, DIY-стенд по ADR-0028: USB-C + TP4056 + ключ + MT3608.

Запуск: python3 plan/img/s7/lib/build_diy.py
Выход:  plan/img/s7/diy-wired.svg
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from schematic import Sheet

GND = 24
s = Sheet(420, 297, style="iec")

s.text(8, 10, "Nightcall S7 — питание, DIY-стенд (ADR-0028): USB-C + TP4056 + ключ + MT3608", cls="sec")
s.text(8, 15, "Масштаб 1:1, мм. Точка — узел; пересечение без точки не соединяет.", cls="tiny")

s.rail((14, GND), (404, GND)); s.gnd(210, GND); s.text(14, GND - 2.4, "GND", cls="net")

# ---- USB-C ----
s.block(14, 50, 70, 110, "J1 USB-C")
s.text(16.6, 58, "5.1 кОм CC", cls="tiny")
s.pin("J1.GND", 22, 50); s.pin("J1.CC2", 42, 50); s.pin("J1.CC1", 52, 50)
s.pin("J1.VBUS", 70, 74)
for x, n in ((22, "GND"), (42, "CC2"), (52, "CC1")):
    s.text(x, 57, n, cls="pin", anchor="middle")
s.text(66, 73, "VBUS", cls="pin", anchor="end")
s.wire((22, 50), (22, GND))
s.res(42, GND, 42, 50, "R1 5.1к")
s.res(52, GND, 52, 50, "R2 5.1к")
s.wire((70, 74), (110, 74))
s.junction(78, 74); s.wire((78, 74), (78, 68)); s.diode(78, 62, "tvs", rot=90, label="D1 SMAJ5.0A")
s.wire((78, 56), (78, GND))

# ---- TP4056 ----
s.block(100, 120, 190, 195, "U1 TP4056", ["линейный, 1 А max", "Rprog → 500 мА"])
s.pin("U1.IN", 100, 140); s.pin("U1.BAT", 100, 170); s.pin("U1.PROG", 145, 195)
s.pin("U1.GND", 120, 120); s.pin("U1.CHG", 190, 150)
s.text(103, 139, "IN"); s.text(103, 169, "BAT")
s.text(145, 192, "PROG", cls="pin", anchor="middle")
s.text(120, 127, "GND", cls="pin", anchor="middle")
s.text(187, 149, "CHG", cls="pin", anchor="end")
s.wire((110, 74), (96, 74)); s.wire((96, 74), (96, 140)); s.wire((96, 140), (100, 140))
s.wire((120, 120), (120, GND))
s.res(145, 195, 145, 219, "R3 2.4к"); s.gnd(145, 219)
s.wire((190, 150), (198, 150)); s.junction(198, 150)
s.res(198, GND, 198, 140, "R4 10к"); s.wire((198, 140), (198, 136)); s.text(198, 134, "3V3", cls="net", anchor="middle")
s.wire((198, 150), (206, 150)); s.net_flag(206, 150, "GPIO25 CHG", "r")

# ---- АКБ ----
s.block(14, 230, 96, 280, "GB1 18650 + BMS 4.28 В")
s.pin("GB1.P", 96, 245); s.pin("GB1.N", 96, 265)
s.text(92, 244, "P+", cls="pin", anchor="end"); s.text(92, 264, "P-", cls="pin", anchor="end")
s.wire((96, 245), (104, 245)); s.wire((104, 245), (104, 170)); s.wire((104, 170), (100, 170))
s.junction(100, 170)
s.wire((96, 265), (108, 265)); s.wire((108, 265), (108, 272)); s.gnd(108, 272)

# ---- SS34 в узел 5 В ----
s.wire((84, 74), (90, 74)); s.wire((90, 74), (90, 82)); s.diode(90, 88, "schottky", rot=90, label="D2 SS34")
s.wire((90, 94), (90, 100)); s.wire((90, 100), (370, 100))

# ---- ключ на буст ----
s.block(200, 120, 260, 170, "Q1/Q2 ключ", ["P-MOSFET + NPN", "закрыт при VBUS"])
s.pin("Q.IN", 200, 140); s.pin("Q.OUT", 260, 140); s.pin("Q.CTRL", 230, 170)
s.text(203, 139, "IN"); s.text(257, 139, "OUT", cls="pin", anchor="end")
s.text(230, 167, "CTRL", cls="pin", anchor="middle")
s.junction(104, 245); s.wire((104, 245), (196, 245)); s.wire((196, 245), (196, 140)); s.wire((196, 140), (200, 140))
s.wire((230, 170), (230, 186)); s.net_flag(230, 186, "VBUS (закрыть)", "d")
s.wire((260, 140), (280, 140))

# ---- MT3608 ----
s.block(280, 120, 360, 195, "U2 MT3608", ["boost, выход 5.35 В"])
s.pin("U2.IN", 280, 140); s.pin("U2.GND", 320, 195); s.pin("U2.OUT", 360, 160)
s.text(283, 139, "IN"); s.text(320, 192, "GND", cls="pin", anchor="middle")
s.text(357, 159, "OUT", cls="pin", anchor="end")
s.wire((320, 195), (320, GND))
s.wire((360, 160), (376, 160)); s.wire((376, 160), (376, 100)); s.junction(376, 100)

# ---- конденсаторы 5 В ----
s.junction(300, 100); s.cap(300, 100, 300, 60, "C1 470мк"); s.wire((300, 60), (300, GND))
s.junction(344, 100); s.cap(344, 100, 344, 70, "C2 10мк"); s.wire((344, 70), (344, GND))
s.wire((370, 100), (396, 100)); s.net_flag(396, 100, "5V → DevKit", "r")

# ---- делители ----
# VBUS до диода
s.junction(84, 74)
s.wire((84, 74), (84, 78)); s.res(84, 78, 84, 102, "R5 100к")
s.junction(84, 108); s.res(84, 108, 84, 132, "R6 100к"); s.gnd(84, 132)
s.wire((84, 108), (90, 108)); s.net_flag(90, 108, "GPIO32 USB", "l")
s.text(94, 108, "", cls="tiny")
# BAT
s.wire((104, 175), (120, 175)); s.junction(120, 175)
s.res(120, 175, 120, 199, "R7 100к")
s.junction(120, 205); s.res(120, 205, 120, 229, "R8 100к"); s.gnd(120, 229)
s.wire((120, 205), (128, 205)); s.net_flag(128, 205, "GPIO34 BAT", "r")
s.junction(112, 190)
s.wire((104, 190), (112, 190)); s.wire((112, 190), (112, 186))
s.cap(112, 186, 112, 205, "C3 100н"); s.wire((112, 205), (120, 205))

# ---- примечания ----
s.text(14, 288, "ПРИМЕЧАНИЯ", cls="sec")
s.text(14, 293, "1. Ключ обязателен: у MT3608 нет EN, без ключа буст питает нагрузку при воткнутом кабеле.", cls="tiny")
s.text(230, 288, "2. Нет OVP: только 5.1 кОм на CC и TVS; 9/12 В не подавать.", cls="tiny")
s.text(230, 293, "3. Заряд 500 мА (Rprog 2.4 кОм), C1 470 мкФ на узле 5 В, C3 100 нФ на BAT.", cls="tiny")

# ВНИМАНИЕ: черновик. Новый чекер находит пересечения блоков; лист ждёт
# перерисовки по коридорам. Скрипт печатает проблемы и продолжает сборку.
r = s.check()
for key in ("dangling", "through_body", "text_overlaps", "junction_off_wire", "flag_on_wire"):
    if r[key]:
        print(key, "->", r[key])
out = pathlib.Path(__file__).resolve().parents[1] / "diy-wired.svg"
s.save(str(out))
print("wrote", out, "| unconnected:", r["unconnected_pins"])
