# hardware.py – shared pin definitions for every file
from machine import Pin, I2C, ADC
import ssd1306
import time

# ── Buttons (active-low) ─────────────────────
btn_right = Pin(1, Pin.IN, Pin.PULL_UP)
btn_down  = Pin(2, Pin.IN, Pin.PULL_UP)
btn_left  = Pin(3, Pin.IN, Pin.PULL_UP)
btn_up    = Pin(4, Pin.IN, Pin.PULL_UP)
btn_menu  = Pin(0, Pin.IN, Pin.PULL_UP)
btn_joy   = Pin(29, Pin.IN, Pin.PULL_UP)

# ── Joystick ADC ─────────────────────────────
_joy_x_adc = ADC(Pin(26))
_joy_y_adc = ADC(Pin(27))

# ── Display ──────────────────────────────────
i2c      = I2C(1, sda=Pin(6), scl=Pin(7), freq=400_000)
display  = ssd1306.SSD1306_I2C(128, 64, i2c)

# ── LED ──────────────────────────────────────
led = Pin(17, Pin.OUT)

# ── Constants ────────────────────────────────
Y_PLAY = 16   # rows 0-15 = yellow zone, rows 16-63 = cyan zone

# ── Idle tracking ─────────────────────────────────────────────────────────────
_last_input   = [time.ticks_ms()]  # reset on boot
_ss_callback  = [None]             # registered by main.py after importing screensaver

def touch():
    """Reset idle timer. Called automatically by btn() / any_key()."""
    _last_input[0] = time.ticks_ms()

def last_input_ms():
    return _last_input[0]

def register_screensaver(cb):
    """main.py calls this once: hw.register_screensaver(mode_screensaver.check_idle)"""
    _ss_callback[0] = cb

# ── Screensaver-aware display.show() wrapper ─────────────────────────────────
# Every game/mode calls display.show() each frame. We intercept it here so
# the idle check fires automatically everywhere, with no changes to game files.
_raw_show    = display.show
_ss_running  = [False]   # re-entry guard

def _show_hook():
    _raw_show()
    if _ss_running[0]: return   # already inside screensaver – don't recurse
    cb = _ss_callback[0]
    if cb is not None:
        _ss_running[0] = True
        try:
            cb()
        finally:
            _ss_running[0] = False

display.show = _show_hook

# ── Input helpers ─────────────────────────────────────────────────────────────
def btn(pin):
    v = pin.value() == 0
    if v: touch()
    return v

def joy_x():
    return (_joy_x_adc.read_u16() >> 4) - 2048

def joy_y():
    return (_joy_y_adc.read_u16() >> 4) - 2048

def any_key():
    for p in (btn_up, btn_down, btn_left, btn_right, btn_menu, btn_joy):
        if p.value() == 0:
            touch()
            return True
    return False

def wait_release():
    while any_key():
        time.sleep_ms(10)

class Keys:
    """Fresh presses of the buttons, with auto repeat for the d-pad."""
    PINS = (("up", btn_up), ("down", btn_down), ("left", btn_left), ("right", btn_right),
            ("ok", btn_joy), ("menu", btn_menu))

    def __init__(self):
        # buttons still held from the last screen don't count
        self.next = {name: None for name, pin in self.PINS if pin.value() == 0}

    def poll(self):
        now = time.ticks_ms()
        hits = []
        for name, pin in self.PINS:
            if not btn(pin):
                self.next.pop(name, None)
            elif name not in self.next:
                hits.append(name)
                self.next[name] = None if name in ("ok", "menu") else time.ticks_add(now, 300)
            elif self.next[name] is not None and time.ticks_diff(now, self.next[name]) >= 0:
                hits.append(name)
                self.next[name] = time.ticks_add(now, 100)
        return hits

def idle():
    """For screens that only redraw on input. True if the screensaver ran."""
    if _ss_callback[0] is None:
        return False
    t = time.ticks_ms()
    _ss_callback[0]()
    return time.ticks_diff(time.ticks_ms(), t) > 20

def oled_msg(title, *lines):
    display.fill(0)
    display.text(title, 0, 1)
    for i, l in enumerate(lines):
        display.text(l, 0, Y_PLAY + 4 + i * 12)
    display.show()