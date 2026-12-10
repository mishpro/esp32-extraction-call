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
s.text(16.6, 58, "5.1 кОм на CC", cls="tiny")
s.pin("J1.GND", 22, 40); s.pin("J1.CC2", 40, 40); s.pin("J1.CC1", 50, 40)
s.pin("J1.VBUS", 64, 60)
for x, n in ((22, "GND"), (40, "CC2"), (50, "CC1")):
    s.text(x, 53, n, cls="pin", anchor="middle")
s.text(60, 59, "VBUS", cls="pin", anchor="end")
s.wire((22, 40), (22, GND))
s.res(40, GND, 40, 40, "R1 5.1к")
s.res(50, GND, 50, 40, "R2 5.1к")

s.wire((64, 60), (110, 60))
s.junction(72, 60); s.wire((72, 60), (72, 54)); s.diode(72, 48, "tvs", rot=90)
s.text(67.4, 48, "D1 SMAJ5.0A", cls="val", anchor="middle", rot=-90)
s.wire((72, 42), (72, GND))
s.junction(88, 60); s.wire((88, 60), (88, 54)); s.cap(88, 54, 88, 44, "C1 4.7мк"); s.wire((88, 44), (88, GND))

# ---- bq25185 ----
s.block(110, 40, 190, 130, "U1 bq25185", ["SYS 4.5 В ±2 %, до 3.125 А", "заряд 1 А, boost 5 В на плате", "safety timer 6 ч, неотключаемый"])
s.pin("U1.IN", 110, 60); s.pin("U1.BAT", 110, 110); s.pin("U1.GND", 150, 130)
s.pin("U1.SYS", 190, 66); s.pin("U1.5V", 190, 86)
s.text(113, 59, "IN"); s.text(113, 109, "BAT")
s.text(150, 127, "GND", cls="pin", anchor="middle")
s.text(187, 65, "SYS", cls="pin", anchor="end"); s.text(187, 85, "5V", cls="pin", anchor="end")
s.wire((150, 130), (150, 136)); s.gnd(150, 136)
s.wire((190, 66), (196, 66)); s.nc(196, 66)
s.text(206, 70, "SYS (н/п):", cls="tiny", anchor="middle")
s.text(206, 74, "5 В с boost", cls="tiny", anchor="middle")
s.wire((190, 86), (198, 86)); s.net_flag(198, 86, "5V → DevKit", "r")

# ---- АКБ ----
s.block(14, 140, 90, 196, "GB1 18650 + BMS 4.28 В")
s.pin("GB1.P", 90, 156); s.pin("GB1.N", 90, 180)
s.text(86, 155, "P+", cls="pin", anchor="end"); s.text(86, 179, "P-", cls="pin", anchor="end")
s.wire((90, 156), (94, 156)); s.wire((94, 156), (94, 110)); s.wire((94, 110), (110, 110))
s.wire((90, 180), (96, 180)); s.wire((96, 180), (96, 184)); s.gnd(96, 184)

# ---- делитель VBUS -> GPIO32 ----
s.junction(92, 60)
s.wire((92, 60), (92, 64)); s.res(92, 64, 92, 88, "R3 100к")
s.junction(92, 94); s.res(92, 94, 92, 114, "R4 100к"); s.gnd(92, 114)
s.wire((92, 94), (86, 94)); s.net_flag(86, 94, "GPIO32", "l")

# ---- делитель BAT -> GPIO34 (в свободной зоне, вход меткой) ----
s.wire((104, 110), (104, 104)); s.net_flag(104, 104, "BAT", "u")
s.junction(104, 110)
s.net_flag(210, 134, "BAT", "u")
s.wire((210, 134), (210, 138)); s.res(210, 138, 210, 162, "R5 100к")
s.wire((210, 162), (210, 168)); s.junction(210, 168)
s.res(210, 168, 210, 192, "R6 100к"); s.gnd(210, 192)
s.cap(220, 168, 220, 192, "C3 100н")
s.wire((210, 168), (220, 168)); s.wire((220, 192), (210, 192))
s.wire((210, 168), (226, 168)); s.net_flag(226, 168, "34", "r")
# ---- примечания ----
s.text(130, 160, "ПРИМЕЧАНИЯ", cls="sec")
s.text(130, 166, "1. SYS 4.5 В не используется: 5 В даёт boost на модуле; MT3608 не нужен.", cls="tiny")
s.text(130, 170.5, "2. STAT только светодиодом → «идёт заряд» по тренду напряжения на GPIO34.", cls="tiny")
s.text(130, 175, "3. Делители R3/R4 (VBUS) и R5/R6 (BAT) — по 100 кОм; C3 100 нФ.", cls="tiny")
s.text(130, 179.5, "4. Метки 32/34 — GPIO32/GPIO34 (ADC1, VBUS и BAT).", cls="tiny")
s.text(130, 184, "5. Модуль — блок с выводами; клон проверять на плате.", cls="tiny")
s.text(130, 188.5, "6. Пунктира на листе нет: STAT здесь не разведён, это опция.", cls="tiny")

r = s.check()
blocking = [d for d in r["dangling"]]
assert not blocking, ("dangling", blocking)
assert not r["through_body"], r["through_body"]
assert not r["text_overlaps"], r["text_overlaps"]
assert not r["junction_off_wire"], r["junction_off_wire"]
assert not r["flag_on_wire"], r["flag_on_wire"]
assert not r["body_overlap"], r["body_overlap"]
assert not r["text_in_block"], r["text_in_block"]
assert not r["text_out_of_sheet"], r["text_out_of_sheet"]
assert not r["text_on_wire"], r["text_on_wire"]
out = pathlib.Path(__file__).resolve().parents[1] / "bq25185-wired.svg"
s.save(str(out))
print("wrote", out, "| unconnected:", r["unconnected_pins"])
