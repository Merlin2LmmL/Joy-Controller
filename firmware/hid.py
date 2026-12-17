# hid.py  –  Raw USB HID: keyboard + mouse + gamepad
#
# Does NOT use the high-level micropython-usb-device-keyboard/mouse packages.
# Everything is raw HIDInterface subclasses so the report bytes are explicit.
#
# INSTALL (only one package needed now):
#   Thonny > Tools > Manage Packages > micropython-usb-device-hid
#
# After uploading all files, UNPLUG and REPLUG the Pico so the host
# re-enumerates the USB device.  You must do this every time hid.py changes.

HID_OK   = False
_kb      = None
_mouse   = None
_gamepad = None

# ─────────────────────────────────────────────────────────────────────────────
# HID REPORT DESCRIPTORS
# ─────────────────────────────────────────────────────────────────────────────

# Standard 6KRO keyboard
# Report: [modifier, 0x00, key0, key1, key2, key3, key4, key5]
_KB_DESC = bytes([
    0x05,0x01, 0x09,0x06, 0xA1,0x01,          # App collection: Keyboard
    0x05,0x07,                                  # Usage Page: Key Codes
    0x19,0xE0, 0x29,0xE7,                       # Usage min/max: modifier keys
    0x15,0x00, 0x25,0x01,                       # Logical min 0, max 1
    0x75,0x01, 0x95,0x08, 0x81,0x02,            # 8 x 1-bit: modifier byte
    0x95,0x01, 0x75,0x08, 0x81,0x01,            # 1 x 8-bit: reserved
    0x95,0x06, 0x75,0x08,                       # 6 x 8-bit: keycodes
    0x15,0x00, 0x25,0x65,
    0x05,0x07, 0x19,0x00, 0x29,0x65,
    0x81,0x00,                                  # Array (keycodes)
    0xC0,
])

# 3-button relative mouse with scroll wheel
# Report: [buttons, x(signed), y(signed), wheel(signed)]
_MOUSE_DESC = bytes([
    0x05,0x01, 0x09,0x02, 0xA1,0x01,           # App collection: Mouse
    0x09,0x01, 0xA1,0x00,                       # Physical collection: Pointer
    0x05,0x09,                                  # Usage Page: Buttons
    0x19,0x01, 0x29,0x03,                       # Usage min 1, max 3
    0x15,0x00, 0x25,0x01,                       # Logical min 0, max 1
    0x95,0x03, 0x75,0x01, 0x81,0x02,            # 3 x 1-bit buttons
    0x95,0x01, 0x75,0x05, 0x81,0x01,            # 5-bit padding
    0x05,0x01,                                  # Usage Page: Generic Desktop
    0x09,0x30, 0x09,0x31,                       # Usage X, Usage Y
    0x15,0x81, 0x25,0x7F,                       # Logical min -127, max +127
    0x75,0x08, 0x95,0x02, 0x81,0x06,            # 2 x 8-bit relative axes
    0x09,0x38,                                  # Usage Wheel
    0x15,0x81, 0x25,0x7F,                       # Logical min -127, max +127
    0x75,0x08, 0x95,0x01, 0x81,0x06,            # 1 x 8-bit wheel
    0xC0, 0xC0,
])

# Gamepad: 8 buttons + left stick (signed X/Y) + 4-bit d-pad
# Report: [buttons, lx(signed), ly(signed), dpad_nibble]
_GP_DESC = bytes([
    0x05,0x01, 0x09,0x05, 0xA1,0x01,           # App collection: Gamepad
    0xA1,0x00,                                  # Physical collection
    # 8 face/shoulder buttons
    0x05,0x09, 0x19,0x01, 0x29,0x08,
    0x15,0x00, 0x25,0x01,
    0x75,0x01, 0x95,0x08, 0x81,0x02,
    # Left stick X + Y  (signed 8-bit, ABSOLUTE – required for ROS joy_node)
    0x05,0x01, 0x09,0x30, 0x09,0x31,
    0x15,0x81, 0x25,0x7F,
    0x75,0x08, 0x95,0x02, 0x81,0x02,  # 0x02 = Absolute (NOT 0x06 Relative!)
    # D-pad as 4 individual buttons (bits 9-12)
    0x05,0x09, 0x19,0x09, 0x29,0x0C,
    0x15,0x00, 0x25,0x01,
    0x75,0x01, 0x95,0x04, 0x81,0x02,
    # 4-bit padding
    0x75,0x04, 0x95,0x01, 0x81,0x03,
    0xC0, 0xC0,
])

# ─────────────────────────────────────────────────────────────────────────────
# INTERFACE CLASSES
# ─────────────────────────────────────────────────────────────────────────────

try:
    import usb.device
    from usb.device.hid import HIDInterface

    # ── Keyboard ─────────────────────────────────────────────────────────────
    class _Keyboard(HIDInterface):
        def __init__(self):
            super().__init__(_KB_DESC)
            self._buf = bytearray(8)   # [mod, 0, k0..k5]

        def send(self, modifier=0, *codes):
            self._buf[0] = modifier & 0xFF
            self._buf[1] = 0
            for i in range(6):
                self._buf[2+i] = codes[i] if i < len(codes) else 0
            self.send_report(self._buf)

        def release(self):
            self.send(0)

    # ── Mouse ─────────────────────────────────────────────────────────────────
    class _Mouse(HIDInterface):
        def __init__(self):
            super().__init__(_MOUSE_DESC)
            self._buf = bytearray(4)   # [buttons, x, y, wheel]

        def move(self, dx, dy):
            self._buf[0] = 0
            self._buf[1] = dx & 0xFF
            self._buf[2] = dy & 0xFF
            self._buf[3] = 0
            self.send_report(self._buf)

        def click(self, btn=0x01):     # 0x01=left 0x02=right
            self._buf[0] = btn
            self._buf[1] = 0
            self._buf[2] = 0
            self._buf[3] = 0
            self.send_report(self._buf)
            self._buf[0] = 0
            self.send_report(self._buf)

        def scroll(self, delta):       # positive=up, negative=down
            self._buf[0] = 0
            self._buf[1] = 0
            self._buf[2] = 0
            self._buf[3] = max(-127, min(127, delta)) & 0xFF
            self.send_report(self._buf)

    # ── Gamepad ───────────────────────────────────────────────────────────────
    class _Gamepad(HIDInterface):
        def __init__(self):
            super().__init__(_GP_DESC)
            self._buf = bytearray(4)

        def send(self, buttons=0, lx=0, ly=0,
                 dp_up=False, dp_down=False, dp_left=False, dp_right=False):
            self._buf[0] = buttons & 0xFF
            self._buf[1] = max(-127,min(127,lx)) & 0xFF
            self._buf[2] = max(-127,min(127,ly)) & 0xFF
            self._buf[3] = (int(dp_up)            |
                            (int(dp_down)  << 1)  |
                            (int(dp_left)  << 2)  |
                            (int(dp_right) << 3)) & 0x0F
            self.send_report(self._buf)

    _kb      = _Keyboard()
    _mouse   = _Mouse()
    _gamepad = _Gamepad()

    usb.device.get().init(_kb, _mouse, _gamepad, builtin_driver=True)
    HID_OK = True
    print("HID OK – keyboard + mouse + gamepad ready")

except Exception as e:
    print("HID init failed:", e)
    print("Install: micropython-usb-device-hid  via Manage Packages")

# ─────────────────────────────────────────────────────────────────────────────
# KEY MAP  (name → (modifier, keycode))
# modifier: 0x01=LCtrl  0x02=LShift  0x04=LAlt  0x08=LGui
# ─────────────────────────────────────────────────────────────────────────────
KEYMAP = {
    # Function keys
    "F1": (0,0x3A),"F2": (0,0x3B),"F3": (0,0x3C),"F4": (0,0x3D),
    "F5": (0,0x3E),"F6": (0,0x3F),"F7": (0,0x40),"F8": (0,0x41),
    "F9": (0,0x42),"F10":(0,0x43),"F11":(0,0x44),"F12":(0,0x45),
    "F13":(0,0x68),"F14":(0,0x69),"F15":(0,0x6A),"F16":(0,0x6B),
    "F17":(0,0x6C),"F18":(0,0x6D),"F19":(0,0x6E),"F20":(0,0x6F),
    # Control shortcuts
    "Copy": (0x01,0x06),"Paste":(0x01,0x19),"Cut":  (0x01,0x1B),
    "Undo": (0x01,0x1D),"Redo": (0x01,0x1C),"Save": (0x01,0x16),
    "All":  (0x01,0x04),"Find": (0x01,0x09),
    # Navigation
    "Up":   (0,0x52),"Down": (0,0x51),"Left": (0,0x50),"Right":(0,0x4F),
    "PgUp": (0,0x4B),"PgDn": (0,0x4E),"Home": (0,0x4A),"End":  (0,0x4D),
    "Enter":(0,0x28),"Esc":  (0,0x29),"Space":(0,0x2C),"Tab":  (0,0x2B),
    "Del":  (0,0x4C),"BkSp": (0,0x2A),
    # Letters
    "W":(0,0x1A),"A":(0,0x04),"S":(0,0x16),"D":(0,0x07),
    "E":(0,0x08),"R":(0,0x15),"Q":(0,0x14),"I":(0,0x0C),
    "Z":(0,0x1D),"X":(0,0x1B),"C":(0,0x06),"V":(0,0x19),
    # Numbers
    "1":(0,0x1E),"2":(0,0x1F),"3":(0,0x20),"4":(0,0x21),"5":(0,0x22),
    # Modifiers as standalone keys
    "LShift":(0x02,0),   # Left Shift (sneak / crouch)
    "LCtrl": (0x01,0),
    "LAlt":  (0x04,0),
}
KEY_NAMES = list(KEYMAP.keys())

# ─────────────────────────────────────────────────────────────────────────────
# PUBLIC API
# ─────────────────────────────────────────────────────────────────────────────

def hold_keys(names):
    """Send a keyboard report holding every named key. Call every frame."""
    if not HID_OK or not names:
        return
    mod   = 0
    codes = []
    for n in names:
        if n not in KEYMAP:
            continue
        m, c = KEYMAP[n]
        mod |= m
        if c and c not in codes:
            codes.append(c)
    try:
        _kb.send(mod, *codes[:6])
    except Exception as e:
        print("hold_keys err:", e)


def tap_key(name):
    """Press and immediately release one named key."""
    if not HID_OK or name not in KEYMAP:
        return
    m, c = KEYMAP[name]
    try:
        if c:
            _kb.send(m, c)
        else:
            _kb.send(m)      # modifier-only
        _kb.release()
    except Exception as e:
        print("tap_key err:", e)


def release_all():
    if not HID_OK:
        return
    try:
        _kb.release()
    except Exception:
        pass


def mouse_move(dx, dy):
    if not HID_OK:
        return
    try:
        _mouse.move(max(-127,min(127,dx)), max(-127,min(127,dy)))
    except Exception as e:
        print("mouse_move err:", e)


def mouse_click(left=True):
    if not HID_OK:
        return
    try:
        _mouse.click(0x01 if left else 0x02)
    except Exception as e:
        print("mouse_click err:", e)


def mouse_scroll(delta):
    """Scroll wheel. Positive = scroll up, negative = scroll down."""
    if not HID_OK:
        return
    try:
        _mouse.scroll(delta)
    except Exception as e:
        print("mouse_scroll err:", e)


def gamepad(buttons=0, lx=0, ly=0,
            dp_up=False, dp_down=False, dp_left=False, dp_right=False):
    if not HID_OK:
        return
    try:
        _gamepad.send(buttons, lx, ly, dp_up, dp_down, dp_left, dp_right)
    except Exception as e:
        print("gamepad err:", e)


def gamepad_release():
    gamepad()
