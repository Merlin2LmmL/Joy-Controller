from machine import Pin, I2C, ADC
from neopixel import NeoPixel
import ssd1306
import time

# ──────────────────────────────────────────────
# HARDWARE DEFINITIONS
# ──────────────────────────────────────────────

# Onboard LED
led = Pin(17, Pin.OUT)

# D-Pad Buttons (active-low, internal pull-up)
btn_right = Pin(1, Pin.IN, Pin.PULL_UP)   # Rechts
btn_down  = Pin(2, Pin.IN, Pin.PULL_UP)   # Unten
btn_left  = Pin(3, Pin.IN, Pin.PULL_UP)   # Links
btn_up    = Pin(4, Pin.IN, Pin.PULL_UP)   # Oben
btn_menu  = Pin(0, Pin.IN, Pin.PULL_UP)   # Menu

# Joystick Axes (12-bit ADC: 0–4095, center ≈ 2048)
joy_x = ADC(Pin(26))   # VRx → ADC0
joy_y = ADC(Pin(27))   # VRy → ADC1

# Joystick Click Button
btn_joy = Pin(29, Pin.IN, Pin.PULL_UP)

# SK6812mini – 2x RGBW addressable LEDs on GPIO28
# Values: (R, G, B, W)  each 0–255
pixels = NeoPixel(Pin(28), 2, bpp=4)

# OLED – SSD1306 128×64 bicolor via I2C1
# ┌─────────────────┐  ← rows  0–15  YELLOW (hardware fixed)
# │                 │
# ├─────────────────┤  ← rows 16–63  CYAN   (hardware fixed)
# │                 │
# └─────────────────┘
i2c = I2C(1, sda=Pin(6), scl=Pin(7), freq=400_000)
display = ssd1306.SSD1306_I2C(128, 64, i2c)

# ──────────────────────────────────────────────
# HELPERS
# ──────────────────────────────────────────────

def btn(pin):
    return pin.value() == 0

def joy_percent(raw):
    return int((raw - 2048) / 2048 * 100)

def set_pixels(r, g, b, w=0):
    pixels[0] = (r, g, b, w)
    pixels[1] = (r, g, b, w)
    pixels.write()

# ──────────────────────────────────────────────
# STARTUP: RGB LED TEST  (cycles through colors)
# ──────────────────────────────────────────────

display.fill(0)
display.text("LED TEST", 28, 4)        # yellow zone
display.text("Cycling colors...", 0, 24)  # cyan zone
display.show()

led_test_colors = [
    ("Red",     (255,   0,   0, 0)),
    ("Green",   (  0, 255,   0, 0)),
    ("Blue",    (  0,   0, 255, 0)),
    ("White W", (  0,   0,   0, 255)),
    ("Magenta", (255,   0, 255, 0)),
    ("Cyan",    (  0, 255, 255, 0)),
    ("Yellow",  (255, 255,   0, 0)),
    ("Off",     (  0,   0,   0, 0)),
]

for name, color in led_test_colors:
    set_pixels(*color)
    display.fill(0)
    display.text("LED TEST", 28, 4)       # yellow zone
    display.text("Color:", 0, 24)
    display.text(name, 0, 36)
    display.show()
    time.sleep(0.5)

# ──────────────────────────────────────────────
# MAIN TEST LOOP
# ──────────────────────────────────────────────

# Pixel color cycles on joystick click
pixel_colors = [
    (255,   0,   0, 0),   # Red
    (  0, 255,   0, 0),   # Green
    (  0,   0, 255, 0),   # Blue
    (  0,   0,   0, 255), # White (W channel)
    (255, 255,   0, 0),   # Yellow
    (  0,   0,   0, 0),   # Off
]
color_index = 0
set_pixels(*pixel_colors[color_index])

last_joy_click = False  # for edge detection

while True:
    # Read joystick
    x_raw = joy_x.read_u16() >> 4
    y_raw = joy_y.read_u16() >> 4
    x_pct = joy_percent(x_raw)
    y_pct = joy_percent(y_raw)

    # Read buttons
    up        = btn(btn_up)
    down      = btn(btn_down)
    left      = btn(btn_left)
    right     = btn(btn_right)
    menu      = btn(btn_menu)
    joy_click = btn(btn_joy)

    # Cycle pixel color on joystick click (rising edge)
    if joy_click and not last_joy_click:
        color_index = (color_index + 1) % len(pixel_colors)
        set_pixels(*pixel_colors[color_index])
    last_joy_click = joy_click

    # LED on when any button pressed
    any_pressed = up or down or left or right or menu or joy_click
    led.value(1 if any_pressed else 0)

    # D-pad string
    dpad = ""
    if up:    dpad += "U"
    if down:  dpad += "D"
    if left:  dpad += "L"
    if right: dpad += "R"
    if not dpad: dpad = "--"

    # ── Draw display ──────────────────────────
    display.fill(0)

    # YELLOW ZONE (rows 0–15): title bar
    display.text("HW TEST", 32, 4)

    # CYAN ZONE (rows 16–63): live data
    display.text("DPAD: " + dpad, 0, 16)

    menu_str = "MNU:ON " if menu      else "MNU:-- "
    jclk_str = "JOY:ON"  if joy_click else "JOY:--"
    display.text(menu_str + jclk_str, 0, 26)

    display.text("JX: {:+4d}%".format(x_pct), 0, 38)
    display.text("JY: {:+4d}%".format(y_pct), 0, 50)

    display.show()
    time.sleep(0.05)