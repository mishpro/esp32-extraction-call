#!/usr/bin/env python3
"""Лист S7, вариант 1: модуль Adafruit 4755 (bq24074) + MT3608.

Запуск: python3 plan/img/s7/lib/build_bq24074.py
Выход:  plan/img/s7/bq24074-wired.svg
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from schematic import Sheet

GND = 20
s = Sheet(297, 210, style="iec")

s.text(6, 9, "Nightcall S7 — питание, вариант 1: Adafruit 4755 (bq24074) + MT3608", cls="sec")
s.text(6, 13.5, "Масштаб 1:1, мм. Точка — узел; пересечение без точки не соединяет.", cls="tiny")

s.rail((14, GND), (283, GND)); s.gnd(150, GND); s.text(14, GND - 2.4, "GND", cls="net")

# ---- USB-C ----
s.block(14, 40, 64, 96, "J1 USB-C")
s.text(16.6, 60, "5.1 кОм на CC", cls="tiny")
s.pin("J1.GND", 22, 40); s.pin("J1.CC2", 42, 40); s.pin("J1.CC1", 52, 40)
s.pin("J1.VBUS", 64, 60)
for x, n in ((22, "GND"), (42, "CC2"), (52, "CC1")):
    s.text(x, 52, n, cls="pin", anchor="middle")
s.text(60, 59, "VBUS", cls="pin", anchor="end")
s.wire((22, 40), (22, GND))
s.res(42, GND, 42, 40, "R1 5.1к")
s.res(52, GND, 52, 40, "R2 5.1к")
s.wire((64, 60), (110, 60))
s.junction(72, 60); s.wire((72, 60), (72, 54)); s.diode(72, 48, "tvs", rot=90)
s.text(67.4, 48, "D1 SMAJ5.0A", cls="val", anchor="middle", rot=-90)
s.wire((72, 42), (72, GND))
s.junction(88, 60); s.wire((88, 60), (88, 54)); s.cap(88, 54, 88, 44, "C1 4.7мк"); s.wire((88, 44), (88, GND))

# ---- bq24074 ----
s.block(110, 40, 180, 110, "U1 bq24074", ["power path, OUT 4.4 В", "заряд 1.5 А, CHG/PGOOD"])
s.pin("U1.IN", 110, 60); s.pin("U1.BAT", 110, 90); s.pin("U1.GND", 145, 110)
s.pin("U1.OUT", 180, 70)
s.text(113, 58, "IN"); s.text(113, 88, "BAT")
s.text(145, 106, "GND", cls="pin", anchor="middle")
s.text(177, 69, "OUT", cls="pin", anchor="end")
s.wire((145, 110), (145, 116)); s.gnd(145, 116)

# ---- MT3608 ----
s.block(200, 40, 270, 100, "U2 MT3608", ["boost, выход 5.35 В"])
s.pin("U2.IN", 200, 70); s.pin("U2.GND", 235, 100); s.pin("U2.OUT", 270, 80)
s.text(203, 68, "IN"); s.text(235, 96, "GND", cls="pin", anchor="middle")
s.text(267, 79, "OUT", cls="pin", anchor="end")
s.wire((180, 70), (200, 70))
s.wire((235, 100), (235, 106)); s.gnd(235, 106)
s.wire((270, 80), (278, 80)); s.net_flag(278, 80, "5V", "r")

# ---- АКБ ----
s.block(14, 140, 90, 196, "GB1 18650 + BMS 4.28 В")
s.pin("GB1.P", 90, 156); s.pin("GB1.N", 90, 180)
s.text(86, 155, "P+", cls="pin", anchor="end"); s.text(86, 179, "P-", cls="pin", anchor="end")
s.wire((90, 156), (96, 156)); s.wire((96, 156), (96, 90)); s.wire((96, 90), (110, 90))
s.wire((90, 180), (96, 180)); s.wire((96, 180), (96, 186)); s.gnd(96, 186)
s.junction(96, 120)

# ---- делитель VBUS -> GPIO32 ----
s.junction(92, 60)
s.wire((92, 60), (92, 64)); s.res(92, 64, 92, 88, "R3 100к")
s.junction(92, 94); s.res(92, 94, 92, 114, "R4 100к"); s.gnd(92, 114)
s.wire((92, 94), (86, 94)); s.net_flag(86, 94, "GPIO32", "l")

# ---- делитель BAT -> GPIO34 ----
s.wire((96, 120), (100, 120)); s.res(100, 120, 100, 144, "R5 100к")
s.junction(100, 150); s.res(100, 150, 100, 174, "R6 100к"); s.gnd(100, 174)
s.cap(104, 150, 104, 174, "C3 100н")
s.wire((100, 150), (104, 150)); s.wire((104, 174), (100, 174))
s.wire((100, 150), (116, 150)); s.net_flag(116, 150, "34", "r")

# ---- примечания ----
s.text(130, 130, "ПРИМЕЧАНИЯ", cls="sec")
for i, line in enumerate([
    "1. OUT у bq24074 — 4.4 В, не 5 В: DevKit питать только через MT3608.",
    "2. CHG/PGOOD на модуле идут в светодиоды: «идёт заряд» — эвристика по GPIO34.",
    "3. Делители R3/R4 (VBUS) и R5/R6 (BAT) — по 100 кОм; C3 100 нФ.",
    "4. Метки 32/34 — GPIO32 (VBUS) и GPIO34 (BAT).",
    "5. Модуль — блок с выводами; клон проверять на плате.",
]):
    s.text(130, 136 + i * 5.0, line, cls="tiny")

r = s.check()
for key in ("dangling", "through_body", "text_overlaps", "junction_off_wire", "flag_on_wire"):
    if r[key]:
        print(key, "->", r[key])
out = pathlib.Path(__file__).resolve().parents[1] / "bq24074-wired.svg"
s.save(str(out))
print("wrote", out, "| unconnected:", r["unconnected_pins"])
