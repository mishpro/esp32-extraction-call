"""schematic.py — minimal, dependency-free electrical schematic builder (SVG, millimetres).

Design goals
------------
* no third-party packages, Python 3.10+;
* reproducible output: every coordinate is a number in millimetres;
* built-in checks: dangling wire ends, wires crossing a component body,
  duplicate net labels, unconnected pins;
* IEC symbols by default (rectangle resistor), ANSI optional (zig-zag).

Typical use
-----------
    from schematic import Sheet

    s = Sheet(297, 210)                       # A4 landscape, mm
    s.block(20, 40, 90, 90, "U1 MCP73871", ["liner charger"])
    s.pin("U1.OUT", 90, 60)
    s.res(120, 40, 120, 60, "R1 10к")         # vertical resistor
    s.wire((90, 60), (120, 60))
    s.gnd(120, 60)
    s.save("out.svg")
    print(s.check())                          # {'dangling': [], 'through_body': [], ...}

Every helper returns the pin coordinates it created, so wires can be routed
against real geometry instead of guessed numbers.
"""

from __future__ import annotations

import math
import sys

MM = 1.0
DEFAULT_W, DEFAULT_H = 297.0, 210.0


class Sheet:
    def __init__(self, width: float = DEFAULT_W, height: float = DEFAULT_H, style: str = "iec",
                 lang: str = "en"):
        if style not in ("iec", "ansi"):
            raise ValueError("style must be 'iec' or 'ansi'")
        self.w, self.h, self.style, self.lang = width, height, style, lang
        self._out: list[str] = []
        self._pins: list[tuple[str, float, float]] = []
        self._wires: list[list[tuple[float, float]]] = []
        self._bodies: list[tuple[float, float, float, float, str]] = []
        self._links: list[tuple[tuple[float, float], tuple[float, float]]] = []
        self._dots: list[tuple[float, float]] = []
        self._labels: list[tuple[str, float, float]] = []
        self._flag_ends: set[tuple[float, float]] = set()

    # ---------------------------------------------------------------- primitives
    def wire(self, *pts, cls: str = "wire"):
        pts = [(float(x), float(y)) for x, y in pts]
        self._wires.append(list(pts))
        self._out.append('<path class="%s" d="M%s"/>' % (cls, " L".join("%s,%s" % p for p in pts)))
        return pts

    def pin(self, name: str, x: float, y: float):
        self._pins.append((name, float(x), float(y)))

    def rail(self, *pts, cls: str = "wire"):
        """Bus/rail: both ends are open by design (not dangling)."""
        self.wire(*pts, cls=cls)
        for p in (pts[0], pts[-1]):
            self._flag_ends.add((round(float(p[0]), 2), round(float(p[1]), 2)))
        return pts

    def junction(self, x: float, y: float):
        self._dots.append((float(x), float(y)))

    def text(self, x: float, y: float, s: str, cls: str = "pin", anchor: str = "start", rot: float | None = None):
        a = ' text-anchor="%s"' % anchor if anchor != "start" else ""
        r = ' transform="rotate(%s %s,%s)"' % (rot, x, y) if rot is not None else ""
        self._out.append('<text class="%s" x="%s" y="%s"%s%s>%s</text>' % (cls, x, y, a, r, s))

    def block(self, x1, y1, x2, y2, title: str = "", sub=()):
        self._out.append('<rect class="block" x="%s" y="%s" width="%s" height="%s"/>'
                         % (x1, y1, x2 - x1, y2 - y1))
        # body of a module is a no-go area for wires
        self._bodies.append((float(x1), float(y1), float(x2), float(y2), "block"))
        if title:
            self.text(x1 + 2.6, y1 + 5.6, title, cls="mod")
        for i, line in enumerate(sub):
            self.text(x1 + 2.6, y1 + 9.6 + i * 3.2, line, cls="tiny")

    # ---------------------------------------------------------------- components
    def _body(self, x1, y1, x2, y2, label: str):
        self._bodies.append((float(x1), float(y1), float(x2), float(y2), label))

    def res(self, x1, y1, x2, y2, label: str | None = None, dashed: bool = False):
        """Resistor between two pins. Vertical if x1 == x2, horizontal if y1 == y2."""
        cls = "dash" if dashed else "wire"
        if x1 == x2:
            c = (y1 + y2) / 2
            b1, b2 = c - 6, c + 6
            self.wire((x1, y1), (x1, b1), cls=cls)
            self.wire((x1, b2), (x1, y2), cls=cls)
            if self.style == "iec":
                self._out.append('<rect class="%s" x="%s" y="%s" width="3.6" height="12"/>'
                                 % ("bodyd" if dashed else "body", x1 - 1.8, b1))
                self._body(x1 - 1.8, b1, x1 + 1.8, b2, label or "res")
            else:  # ANSI zig-zag
                pts = " ".join("%s,%s" % (x1 + (3.2 if i % 2 else -3.2), b1 + i * 12 / 7) for i in range(8))
                self._out.append('<polyline class="body" points="%s,%s %s %s,%s"/>' % (x1, b1, pts, x1, b2))
                self._body(x1 - 3.6, b1, x1 + 3.6, b2, label or "res")
        else:
            c = (x1 + x2) / 2
            b1, b2 = c - 6, c + 6
            self.wire((x1, y1), (b1, y1), cls=cls)
            self.wire((b2, y1), (x2, y1), cls=cls)
            if self.style == "iec":
                self._out.append('<rect class="%s" x="%s" y="%s" width="12" height="3.6"/>'
                                 % ("bodyd" if dashed else "body", b1, y1 - 1.8))
                self._body(b1, y1 - 1.8, b2, y1 + 1.8, label or "res")
            else:
                pts = " ".join("%s,%s" % (b1 + i * 12 / 7, y1 + (3.2 if i % 2 else -3.2)) for i in range(8))
                self._out.append('<polyline class="body" points="%s,%s %s %s,%s"/>' % (b1, y1, pts, b2, y1))
                self._body(b1, y1 - 3.6, b2, y1 + 3.6, label or "res")
        self._links.append(((float(x1), float(y1)), (float(x2), float(y2))))
        if label:
            if x1 == x2:
                self.text(x1 - 4.3, (y1 + y2) / 2 + min(6.0, 0.55 * len(label)),
                          label, cls="val", anchor="middle", rot=-90)
            else:
                self.text((x1 + x2) / 2, y1 - 3, label, cls="val", anchor="middle")
        return (x1, y1), (x2, y2)

    def cap(self, x1, y1, x2, y2, label: str | None = None, pol: bool = False):
        if x1 == x2:
            c = (y1 + y2) / 2
            self.wire((x1, y1), (x1, c - 1.2))
            self.wire((x1, c + 1.2), (x1, y2))
            self._out.append('<path class="body" d="M%s,%sH%sM%s,%sH%s"/>'
                             % (x1 - 3.4, c - 1.2, x1 + 3.4, x1 - 3.4, c + 1.2, x1 + 3.4))
            if pol:
                self._out.append('<path class="thin" d="M%s,%sH%sM%s,%sV%s"/>'
                                 % (x1 - 6.6, c - 4, x1 - 4.4, x1 - 5.5, c - 4.6, c - 2.6))
            self._body(x1 - 3.4, c - 2.4, x1 + 3.4, c + 2.4, label or "cap")
        else:
            c = (x1 + x2) / 2
            self.wire((x1, y1), (c - 1.2, y1))
            self.wire((c + 1.2, y1), (x2, y1))
            self._out.append('<path class="body" d="M%s,%sV%sM%s,%sV%s"/>'
                             % (c - 1.2, y1 - 3.4, y1 + 3.4, c + 1.2, y1 - 3.4, y1 + 3.4))
            self._body(c - 2.4, y1 - 3.4, c + 2.4, y1 + 3.4, label or "cap")
        self._links.append(((float(x1), float(y1)), (float(x2), float(y2))))
        if label:
            if x1 == x2:
                self.text(x1 + 3.4, (y1 + y2) / 2 + 4, label, cls="val", anchor="middle", rot=-90)
            else:
                self.text((x1 + x2) / 2, y1 - 5, label, cls="val", anchor="middle")
        return (x1, y1), (x2, y2)

    def diode(self, x: float, y: float, kind: str = "diode", rot: float = 0, label: str | None = None):
        """Diode family: diode | schottky | zener | tvs. Terminals are ±6 from (x, y)."""
        tri = '<path class="body" d="M-3,-3L-3,3L3,0Z"/>'
        bar = {"diode": '<path class="body" d="M3,-3V3"/>',
               "zener": '<path class="body" d="M4.4,-3H3V3H1.6"/>',
               "schottky": '<path class="body" d="M3,-3V3M3,-3H1M3,3H5"/>'}[kind if kind != "tvs" else "diode"]
        if kind == "tvs":
            body = ('<path class="body" d="M-3,-3L-3,3L-0.6,0Z"/><path class="body" d="M3,-3L3,3L0.6,0Z"/>'
                    '<path class="body" d="M-0.6,-3V3M-0.6,-3H-1.8M-0.6,3H0.6"/>')
        else:
            body = tri + bar
        self._out.append('<g transform="translate(%s,%s) rotate(%s)"><path class="wire" d="M-6,0H-3M3,0H6"/>%s</g>'
                         % (x, y, rot, body))
        self._links.append(((x, y - 6), (x, y + 6)))
        self._body(x - 6, y - 3.4, x + 6, y + 3.4, label or kind)
        if label:
            self.text(x + 8, y + 1, label, cls="val")
        return (x, y - 6), (x, y + 6)

    def ntc(self, x1, y1, x2, y2, label: str | None = None):
        self.res(x1, y1, x2, y2)
        if x1 == x2:
            self._out.append('<path class="thin" d="M%s,%sL%s,%s"/>'
                             % (x1 - 5.6, (y1 + y2) / 2 + 8, x1 + 5.6, (y1 + y2) / 2 - 8))
        else:
            self._out.append('<path class="thin" d="M%s,%sL%s,%s"/>'
                             % ((x1 + x2) / 2 - 8, y1 + 5.6, (x1 + x2) / 2 + 8, y1 - 5.6))
        if label:
            self.text(x1 - 2.8, (y1 + y2) / 2 + 5, label, cls="val", anchor="middle", rot=-90)
        return (x1, y1), (x2, y2)

    def gnd(self, x: float, y: float, rot: float = 0):
        self._out.append('<g transform="translate(%s,%s) rotate(%s)"><path class="wire" d="M0,0V3"/>'
                         '<path class="body" d="M-5,3H5M-3,5.5H3M-1,8H1"/></g>' % (x, y, rot))
        self._pins.append(("GND", x, y))

    def nc(self, x: float, y: float):
        self._out.append('<g transform="translate(%s,%s)"><path class="body" d="M-1.3,-1.3L1.3,1.3M1.3,-1.3L-1.3,1.3"/></g>'
                         % (x, y))

    def net_flag(self, x: float, y: float, name: str, direction: str = "r"):
        """Address label: stub + text. Does not imply a connection by itself."""
        d = {"r": (6, 0), "l": (-6, 0), "u": (0, -6), "d": (0, 6)}[direction]
        self.wire((x, y), (x + d[0], y + d[1]), cls="thin")
        self._flag_ends.add((round(x + d[0], 2), round(y + d[1], 2)))
        self._flag_ends.add((round(x, 2), round(y, 2)))
        dx, dy = d[0], d[1]
        if direction == "r":
            self.text(x + 7, y + 1, name, cls="net")
        elif direction == "l":
            self.text(x - 7, y + 1, name, cls="net", anchor="end")
        elif direction == "d":
            self.text(x, y + 9, name, cls="net", anchor="middle")
        else:
            self.text(x, y - 7, name, cls="net", anchor="middle")
        self._labels.append((name, x, y))

    # ---------------------------------------------------------------- checks
    def _segments(self):
        """Segments with their owner: wire index, or -1 for a component internal link."""
        seg = []
        for i, w in enumerate(self._wires):
            for a, b in zip(w, w[1:]):
                seg.append((((round(a[0], 2), round(a[1], 2)), (round(b[0], 2), round(b[1], 2))), i))
        for a, b in self._links:
            seg.append((((round(a[0], 2), round(a[1], 2)), (round(b[0], 2), round(b[1], 2))), -1))
        return seg

    def check(self) -> dict:
        seg = self._segments()
        pin_pts = {(round(x, 2), round(y, 2)) for _, x, y in self._pins}

        def touches(q, own):
            if q in pin_pts or q in self._flag_ends:
                return True
            for ((x1, y1), (x2, y2)), owner in seg:
                if owner == own:
                    continue
                if x1 == x2 == q[0] and min(y1, y2) <= q[1] <= max(y1, y2):
                    return True
                if y1 == y2 == q[1] and min(x1, x2) <= q[0] <= max(x1, x2):
                    return True
            return False

        dangling = []
        for i, w in enumerate(self._wires):
            for p in (w[0], w[-1]):
                q = (round(p[0], 2), round(p[1], 2))
                if not touches(q, i):
                    dangling.append(q)

        through = []
        for (bx1, by1, bx2, by2, name) in self._bodies:
            for w in self._wires:
                for a, b in zip(w, w[1:]):
                    ax, ay = a
                    bx, by = b
                    if ax == bx and bx1 < ax < bx2 and min(ay, by) < by1 and max(ay, by) > by2:
                        through.append((name, ax, by1, by2))
                    if ay == by and by1 < ay < by2 and min(ax, bx) < bx1 and max(ax, bx) > bx2:
                        through.append((name, ay, bx1, bx2))

        seen = {}
        dup_labels = []
        for name, x, y in self._labels:
            if name in seen and math.dist(seen[name], (x, y)) > 1:
                dup_labels.append(name)
            seen.setdefault(name, (x, y))

        used = set()
        for w in self._wires:
            for p in w:
                used.add((round(p[0], 2), round(p[1], 2)))
        # note: only explicit pin() calls and ground symbols are tracked here;
        # component terminals are not registered as pins.
        free_pins = [n for n, x, y in self._pins
                     if (round(x, 2), round(y, 2)) not in used and n != "GND"]

        return {"dangling": dangling, "through_body": through,
                "duplicate_labels": dup_labels, "unconnected_pins": free_pins}

    def ok(self) -> bool:
        r = self.check()
        return not r["dangling"] and not r["through_body"]

    # ---------------------------------------------------------------- output
    def svg(self) -> str:
        head = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                '<svg xmlns="http://www.w3.org/2000/svg" width="%smm" height="%smm" viewBox="0 0 %s %s">\n'
                '<defs><style>\n'
                '.wire{stroke:#000;stroke-width:0.35;fill:none;stroke-linecap:round;stroke-linejoin:round}\n'
                '.body{stroke:#000;stroke-width:0.5;fill:none;stroke-linecap:round;stroke-linejoin:round}\n'
                '.bodyd{stroke:#000;stroke-width:0.5;fill:none;stroke-dasharray:1.6 1.1}\n'
                '.thin{stroke:#000;stroke-width:0.25;fill:none}\n'
                '.frame{stroke:#000;stroke-width:0.7;fill:none}\n'
                '.block{stroke:#000;stroke-width:0.6;fill:none}\n'
                '.dash{stroke:#000;stroke-width:0.35;fill:none;stroke-dasharray:1.4 1.0}\n'
                '.t{font-family:"DejaVu Sans",Liberation Sans,sans-serif;fill:#000}\n'
                '.pin{font-size:1.9px;font-family:"DejaVu Sans",Liberation Sans,sans-serif;fill:#000}\n'
                '.val{font-size:1.9px;font-family:"DejaVu Sans",Liberation Sans,sans-serif;fill:#000}\n'
                '.net{font-size:2.2px;font-weight:bold;font-family:"DejaVu Sans",Liberation Sans,sans-serif;fill:#000}\n'
                '.mod{font-size:2.6px;font-weight:bold;font-family:"DejaVu Sans",Liberation Sans,sans-serif;fill:#000}\n'
                '.tiny{font-size:1.8px;font-family:"DejaVu Sans",Liberation Sans,sans-serif;fill:#000}\n'
                '.sec{font-size:3.0px;font-weight:bold;font-family:"DejaVu Sans",Liberation Sans,sans-serif;fill:#000}\n'
                '</style></defs>\n') % (self.w, self.h, self.w, self.h)
        dots = "\n".join('<circle cx="%s" cy="%s" r="0.8" fill="#000"/>' % d for d in self._dots)
        return head + "\n".join(self._out) + ("\n" + dots if dots else "") + "\n</svg>\n"

    def save(self, path: str):
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(self.svg())
        return path


def _main(argv):
    if len(argv) < 3 or argv[1] != "check":
        print("usage: python schematic.py check <file.svg>")
        return 2
    import xml.etree.ElementTree as ET
    try:
        ET.parse(argv[2])
    except Exception as exc:  # noqa: BLE001
        print("XML ERROR:", exc)
        return 1
    print("XML OK:", argv[2])
    print("note: full checks run inside the builder (Sheet.check());")
    print("      a plain SVG can only be validated for well-formedness.")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv))
