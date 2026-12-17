# mode_streamdeck.py  –  Macro keyboard with persistent key bindings
#
# NORMAL MODE   (sends keys when pressed)
#   ▲ ▼ ◄ ► Menu Joy  →  each sends its bound key
#   Hold Menu 1s       →  back to main menu
#   Hold Joy  1.5s     →  enter EDIT mode
#
# EDIT MODE     (rebind keys, saved to bindings.json)
#   ◄ ►   →  cycle which button you are editing
#   ▲ ▼   →  scroll through available keys
#   Joy   →  confirm & save this binding
#   Menu  →  exit edit mode back to normal

import hardware as hw
import hid
import time
import json

_FILE    = "bindings.json"
_BTNS    = ["up", "down", "left", "right", "menu", "joy"]
_SYMS    = [" UP", "DWN", " LT", " RT", "MNU", "JOY"]
_DEFAULT = {"up":"F1","down":"F2","left":"F3","right":"F4","menu":"F5","joy":"F6"}

_MENU_HOLD = 900
_EDIT_HOLD = 1500

# ── Persistence ───────────────────────────────────────────────────────────────

def _load():
    try:
        with open(_FILE) as f:
            d = json.load(f)
        for k in _DEFAULT:
            if k not in d: d[k] = _DEFAULT[k]
        return d
    except Exception:
        return dict(_DEFAULT)

def _save(b):
    try:
        with open(_FILE, "w") as f:
            json.dump(b, f)
    except Exception as e:
        print("Save err:", e)

# ── Display helpers ───────────────────────────────────────────────────────────
#
# Cyan zone: rows 16-63  (48px)
# Layout constants:
#   ROW0 = 18   (first binding row)
#   ROW1 = 30
#   ROW2 = 42
#   SEP  = 53   (separator line)
#   TIP  = 55   (bottom tip text)

_R0 = hw.Y_PLAY + 2   # 18
_R1 = _R0 + 12        # 30
_R2 = _R1 + 12        # 42
_SEP = 53
_TIP = 55


def _draw_normal(bindings):
    d = hw.display
    d.fill(0)
    d.text("STREAM DECK", 8, 1)   # yellow

    # 3 rows × 2 columns
    #   col 0 = x:0   col 1 = x:66
    rows = [_R0, _R1, _R2]
    for i, key in enumerate(_BTNS):
        col = i % 2
        row = i // 2
        x   = col * 66
        y   = rows[row]
        sym = _SYMS[i]
        val = bindings.get(key, "?")[:5]
        d.text("{}:{}".format(sym, val), x, y)

    d.hline(0, _SEP, 128, 1)
    d.text("Hold JOY=edit", 0, _TIP)
    d.show()


def _draw_edit(bindings, btn_idx, key_idx):
    d = hw.display
    d.fill(0)

    # Yellow: which button is being edited
    btn_name = _BTNS[btn_idx]
    sym      = _SYMS[btn_idx]
    d.text("BIND [{}]".format(sym.strip()), 0, 1)

    # Row 0: current saved binding for this button
    saved = bindings.get(btn_name, "?")
    d.text("Saved: {}".format(saved), 0, _R0)

    # Rows 1-3: scrolling key list (3 items: prev, selected, next)
    total = len(hid.KEY_NAMES)
    items = [
        ((key_idx - 1) % total, False),
        (key_idx,               True),
        ((key_idx + 1) % total, False),
    ]
    ys = [_R1, _R1 + 11, _R1 + 22]   # 30, 41, 52
    for (idx, selected), y in zip(items, ys):
        name = hid.KEY_NAMES[idx]
        if selected:
            d.fill_rect(0, y - 1, 128, 10, 1)
            d.text("> {}".format(name), 2, y, 0)
        else:
            d.text("  {}".format(name), 2, y)

    d.hline(0, _SEP, 128, 1)
    d.text("JOY=save MNU=done", 0, _TIP)
    d.show()


# ── Main ──────────────────────────────────────────────────────────────────────

def run():
    bindings  = _load()
    edit_mode = False
    btn_idx   = 0
    key_idx   = 0

    prev = {k: False for k in _BTNS + ["menu_key"]}
    joy_hold_since  = None
    menu_hold_since = None

    def _pins():
        return {
            "up":    hw.btn(hw.btn_up),
            "down":  hw.btn(hw.btn_down),
            "left":  hw.btn(hw.btn_left),
            "right": hw.btn(hw.btn_right),
            "menu":  hw.btn(hw.btn_menu),
            "joy":   hw.btn(hw.btn_joy),
        }

    while True:
        cur = _pins()

        # ── EDIT MODE ────────────────────────────────────────────────────
        if edit_mode:
            _draw_edit(bindings, btn_idx, key_idx)
            total = len(hid.KEY_NAMES)

            # Scroll key list
            if cur["up"]   and not prev["up"]:
                key_idx = (key_idx - 1) % total
            if cur["down"] and not prev["down"]:
                key_idx = (key_idx + 1) % total

            # Cycle button being edited
            if cur["left"] and not prev["left"]:
                btn_idx = (btn_idx - 1) % len(_BTNS)
                saved   = bindings.get(_BTNS[btn_idx], hid.KEY_NAMES[0])
                key_idx = hid.KEY_NAMES.index(saved) if saved in hid.KEY_NAMES else 0
            if cur["right"] and not prev["right"]:
                btn_idx = (btn_idx + 1) % len(_BTNS)
                saved   = bindings.get(_BTNS[btn_idx], hid.KEY_NAMES[0])
                key_idx = hid.KEY_NAMES.index(saved) if saved in hid.KEY_NAMES else 0

            # Joy click = confirm & save current selection
            if cur["joy"] and not prev["joy"]:
                bindings[_BTNS[btn_idx]] = hid.KEY_NAMES[key_idx]
                _save(bindings)
                # Flash confirmation
                hw.display.fill(0)
                hw.display.text("SAVED!", 32, 1)
                hw.display.text("{} = {}".format(_SYMS[btn_idx].strip(),
                                                  hid.KEY_NAMES[key_idx]), 8, 28)
                hw.display.show()
                time.sleep_ms(600)

            # Menu = exit edit mode
            if cur["menu"] and not prev["menu"]:
                edit_mode = False
                hw.wait_release()

            prev = cur
            time.sleep_ms(70)
            continue

        # ── NORMAL MODE ──────────────────────────────────────────────────
        _draw_normal(bindings)

        # Menu hold → back to main menu
        if cur["menu"]:
            if menu_hold_since is None: menu_hold_since = time.ticks_ms()
            elif time.ticks_diff(time.ticks_ms(), menu_hold_since) > _MENU_HOLD:
                hid.release_all()
                hw.wait_release()
                return
        else:
            menu_hold_since = None

        # Joy hold → enter edit mode
        if cur["joy"]:
            if joy_hold_since is None: joy_hold_since = time.ticks_ms()
            elif time.ticks_diff(time.ticks_ms(), joy_hold_since) > _EDIT_HOLD:
                edit_mode = True
                # Pre-select key to current binding of first button
                saved   = bindings.get(_BTNS[btn_idx], hid.KEY_NAMES[0])
                key_idx = hid.KEY_NAMES.index(saved) if saved in hid.KEY_NAMES else 0
                joy_hold_since = None
                hw.wait_release()
                continue
        else:
            joy_hold_since = None

        # Fire keys on button press (edge detect)
        for name in _BTNS:
            if cur[name] and not prev[name]:
                hid.tap_key(bindings.get(name, ""))

        prev = cur
        time.sleep_ms(30)
