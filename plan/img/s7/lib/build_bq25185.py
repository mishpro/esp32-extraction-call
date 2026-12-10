#!/usr/bin/env python3
"""Лист S7, вариант 2: модуль bq25185 (заряд + SYS 4.5 В + boost 5 В на плате).

Запуск: python3 plan/img/s7/lib/build_bq25185.py
Выход:  plan/img/s7/bq25185-wired.svg
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from schematic import Sheet

GND = 20
s = Sheet(297, 210, style="iec")

s.text(6, 9, "Nightcall S7 — питание, вариант 2: bq25185 (5 В boost на плате)", cls="sec")
s.text(6, 13.5, "Масштаб 1:1, мм. Точка — узел; пересечение без точки не соединяет.", cls="tiny")

s.rail((14, GND), (283, GND)); s.gnd(150, GND); s.text(14, GND - 2.4, "GND", cls="net")

# ---- USB-C ----
s.block(14, 40, 64, 96, "J1 USB-C")
s.text(16.6, 48, "5.1 кОм на CC", cls="tiny")
s.pin("J1.GND", 22, 40); s.pin("J1.CC2", 40, 40); s.pin("J1.CC1", 50, 40)
s.pin("J1.VBUS", 64, 60)
for x, n in ((22, "GND"), (40, "CC2"), (50, "CC1")):
    s.text(x, 47, n, cls="pin", anchor="middle")
s.text(60, 59, "VBUS", cls="pin", anchor="end")
s.wire((22, 40), (22, GND))
s.res(40, GND, 40, 40, "R1 5.1к")
s.res(50, GND, 50, 40, "R2 5.1к")

s.wire((64, 60), (110, 60))
s.junction(74, 60); s.wire((74, 60), (74, 54)); s.diode(74, 48, "tvs", rot=90, label="D1 SMAJ5.0A")
s.wire((74, 42), (74, GND))
s.junction(84, 60); s.wire((84, 60), (84, 54)); s.cap(84, 54, 84, 44, "C1 4.7мк"); s.wire((84, 44), (84, GND))

# ---- bq25185 ----
s.block(110, 40, 190, 130, "U1 bq25185", ["SYS 4.5 В ±2 %, до 3.125 А", "заряд 1 А, boost 5 В на плате", "safety timer 6 ч, неотключаемый"])
s.pin("U1.IN", 110, 60); s.pin("U1.BAT", 110, 110); s.pin("U1.GND", 150, 130)
s.pin("U1.SYS", 190, 66); s.pin("U1.5V", 190, 86)
s.text(113, 59, "IN"); s.text(113, 109, "BAT")
s.text(150, 127, "GND", cls="pin", anchor="middle")
s.text(187, 65, "SYS", cls="pin", anchor="end"); s.text(187, 85, "5V", cls="pin", anchor="end")
s.wire((150, 130), (150, 136)); s.gnd(150, 136)
s.nc(196, 66); s.text(199, 64, "SYS не используется: 5 В уже с модуля", cls="tiny")
s.wire((190, 86), (198, 86)); s.net_flag(198, 86, "5V → DevKit", "r")

# ---- АКБ ----
s.block(14, 140, 90, 196, "GB1 18650 + BMS 4.28 В")
s.pin("GB1.P", 90, 156); s.pin("GB1.N", 90, 180)
s.text(86, 155, "P+", cls="pin", anchor="end"); s.text(86, 179, "P-", cls="pin", anchor="end")
s.wire((90, 156), (100, 156)); s.wire((100, 156), (100, 110)); s.wire((100, 110), (110, 110))
s.wire((90, 180), (96, 180)); s.wire((96, 180), (96, 184)); s.gnd(96, 184)
s.junction(100, 118)

# ---- делитель VBUS -> GPIO32 ----
s.junction(90, 60)
s.wire((90, 60), (90, 64)); s.res(90, 64, 90, 88, "R3 100к")
s.junction(90, 94); s.res(90, 94, 90, 118, "R4 100к"); s.gnd(90, 118)
s.wire((90, 94), (96, 94)); s.net_flag(96, 94, "GPIO32", "r")

# ---- делитель BAT -> GPIO34 ----
s.wire((100, 118), (106, 118)); s.res(106, 118, 106, 142, "R5 100к")
s.junction(106, 148); s.res(106, 148, 106, 172, "R6 100к"); s.gnd(106, 172)
s.cap(116, 148, 116, 172, "C3 100н")
s.wire((106, 148), (116, 148)); s.wire((116, 172), (106, 172))
s.wire((106, 148), (122, 148)); s.net_flag(122, 148, "GPIO34", "r")

# ---- примечания ----
s.text(14, 202, "ПРИМЕЧАНИЯ", cls="sec")
s.text(14, 207, "1. SYS 4.5 В не используется: 5 В даёт boost на модуле; MT3608 не нужен.", cls="tiny")
s.text(14, 210.5, "2. STAT только светодиодом → «идёт заряд» по тренду напряжения на GPIO34.", cls="tiny")
s.text(120, 207, "3. Делители R3/R4 (VBUS) и R5/R6 (BAT) — по 100 кОм; C3 100 нФ на BAT.", cls="tiny")
s.text(120, 210.5, "4. Модуль — блок с выводами; клон проверять на плате.", cls="tiny")

r = s.check()
blocking = [d for d in r["dangling"]]
assert not blocking, ("dangling", blocking)
assert not r["through_body"], r["through_body"]
out = pathlib.Path(__file__).resolve().parents[1] / "bq25185-wired.svg"
s.save(str(out))
print("wrote", out, "| unconnected:", r["unconnected_pins"])
