"""One-screen SSD1306 view: status bar + state + last event (128x64, 16x8 font).

Layout (6 rows of 10 px, separator under the status bar)::

    WS:OK APP:ON      <- connection + app presence
    TIME 10:42:56     <- server time (offset from config.utc_offset_h)
    STATE: ARMED      <- or NO APP / AUTH FAIL notice
    LAST 10:42:56     <- last press / delivered ack
    SEQ 7

``screen_lines()`` is pure and tested on CPython; [Display] only adds the
SSD1306 driver. The built-in framebuf font is 8x8, so 128 px = 16 characters.
"""

try:
    import ssd1306
except ImportError:  # CPython: only screen_lines() is usable
    ssd1306 = None

LINE_H = 10
COLS = 16


def screen_lines(model):
    """Build the five text lines for a state model (each <= 16 chars)."""
    ws = "OK" if model.get("ws") else "ERR"
    app = "ON" if model.get("app") else "OFF"
    raw_state = model.get("state", "BOOT")
    state = "WAIT ETA" if raw_state == "WAIT_ETA" else raw_state
    time_text = model.get("time", "--:--:--")
    last_text = model.get("last", "--:--:--")
    seq = model.get("seq", 0)
    lines = [
        f"WS:{ws} APP:{app}",
        f"TIME {time_text}",
        f"STATE: {state}",
        f"LAST {last_text}",
        f"SEQ {seq}",
    ]
    # S4: while the countdown runs the fourth row is the time left instead of
    # the last press; ARRIVED keeps STATE: ARRIVED as the only signal.
    left = model.get("left")
    if raw_state == "COUNTDOWN" and left:
        lines[3] = f"LEFT {left}"
    notice = model.get("notice")
    if notice:
        lines[2] = notice
    return [line[:COLS] for line in lines]


class Display:
    def __init__(self, i2c, width=128, height=64, addr=0x3C):
        if ssd1306 is None:
            raise RuntimeError("ssd1306 driver is not available")
        self.i2c = i2c
        self.width = width
        self.height = height
        self.addr = addr
        self.oled = None
        self._open()

    def _open(self):
        self.oled = ssd1306.SSD1306_I2C(self.width, self.height, self.i2c, self.addr)

    def render(self, model):
        # A loose GND / hot-unplug raises OSError (ENODEV) from show(). The
        # firmware must keep running: drop the driver and retry on the next
        # frame, so the screen recovers when it is plugged back in.
        if self.oled is None:
            try:
                self._open()
            except OSError:
                return
        try:
            oled = self.oled
            oled.fill(0)
            y = 0
            for line in screen_lines(model):
                if line:
                    oled.text(line, 0, y)
                y += LINE_H
            oled.hline(0, 9, self.width, 1)
            oled.show()
        except OSError:
            self.oled = None

    def render_text(self, lines, inverted=False):
        """Plain text page (5 rows of 16 characters) for setup mode."""
        if self.oled is None:
            try:
                self._open()
            except OSError:
                return
        background = 1 if inverted else 0
        foreground = 1 - background
        try:
            oled = self.oled
            oled.fill(background)
            y = 0
            for line in lines:
                if line:
                    oled.text(line[:COLS], 0, y, foreground)
                y += LINE_H
            oled.show()
        except OSError:
            self.oled = None

    def render_qr(self, symbol, lines=(), x=2, y=3, scale=2, text_x=None, inverted=False):
        """Setup screen: a QR on a light background and dark text next to it.

        The QR standard wants dark modules on a light quiet zone, so the whole
        screen is filled white and the modules are drawn with 0 (off). Text is
        drawn the same way, in the free area next to the symbol. A 29x29 symbol
        at scale 2 is 58x58 px, which leaves 3 px above and below and 68 px on
        the right of the 128x64 screen. ``inverted`` swaps the colours, for the
        test where the phone camera prefers light modules on a dark background.
        """
        if self.oled is None:
            try:
                self._open()
            except OSError:
                return
        background = 0 if inverted else 1
        foreground = 1 - background
        try:
            oled = self.oled
            oled.fill(background)
            for row in range(symbol.size):
                bits = symbol.matrix[row]
                for col in range(symbol.size):
                    if bits[col]:
                        oled.fill_rect(x + col * scale, y + row * scale, scale, scale, foreground)
            if text_x is None:
                text_x = x + symbol.size * scale + 4
            text_y = 4
            for line in lines:
                oled.text(line, text_x, text_y, foreground)
                text_y += LINE_H
            oled.show()
        except OSError:
            self.oled = None

