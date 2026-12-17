# mode_controller.py
#
# Sub-menu → pick one of three modes:
#
# ┌─────────────────────────────────────────────────────┐
# │  XBOX CTRL                                          │
# │    D-pad          → d-pad hat                       │
# │    Joystick X/Y   → left analogue stick             │
# │    Joy click      → A button                        │
# │    Menu tap       → Start                           │
# │    Menu hold 1s   → back to sub-menu                │
# ├─────────────────────────────────────────────────────┤
# │  GAMEPAD  (WASD + mouse)                            │
# │    D-pad Up/Down/Left/Right → W S A D               │
# │    Joystick X/Y   → mouse  (inverted)               │
# │    Joy click      → Left Shift (sneak)              │
# │    Menu hold 1s   → back to sub-menu                │
# ├─────────────────────────────────────────────────────┤
# │  FPS MODE                                           │
# │    D-pad Up       → W          (forward)            │
# │    D-pad Down     → Space      (jump)               │
# │    D-pad Left     → LMB click  (attack)             │
# │    D-pad Right    → RMB click  (aim/place)          │
# │    Joystick X/Y   → mouse      (inverted)           │
# │    Joy btn IDLE   → left Shift (sneak)              │
# │    Joy btn + MOVE → scroll wheel                    │
# │    Menu hold 1s   → back to sub-menu                │
# └─────────────────────────────────────────────────────┘

import hardware as hw
import hid
import time

_DEAD          = 300     # joystick dead-zone (raw 0-2047)
_SCROLL_THRESH = 600     # raw units beyond which joy-held = scroll, not shift
_MOUSE_SENS    = 10      # pixels per full deflection per 16ms tick
_MENU_HOLD_MS  = 900
_SCROLL_DIV    = 4       # reduce scroll speed (every N frames)


def _axis(raw):
    """raw offset -2048..+2047 → clamped -127..+127, dead-zoned, inverted."""
    if abs(raw) < _DEAD:
        return 0
    return max(-127, min(127, -int(raw / 2048 * 127)))   # note: inverted


def _axis_xbox(raw):
    """Same but NOT inverted (Xbox stick is normal orientation)."""
    if abs(raw) < _DEAD:
        return 0
    return max(-127, min(127, int(raw / 2048 * 127)))


# ── Sub-menu ──────────────────────────────────────────────────────────────────

_SUBMENU = ["XBOX CTRL", "GAMEPAD", "FPS MODE"]
_SUBHINT = [
    "Real gamepad / ROS joy",
    "WASD + mouse / Minecraft",
    "W+Space+LMB+RMB+E+scroll",
]


def _draw_sub(sel, scroll_off):
    d = hw.display
    d.fill(0)
    d.text("CONTROLLER", 16, 1)

    VISIBLE = 3
    ITEM_H  = 13
    for i in range(VISIBLE):
        idx = scroll_off + i
        if idx >= len(_SUBMENU):
            break
        y = hw.Y_PLAY + 2 + i * ITEM_H
        if idx == sel:
            d.fill_rect(0, y-1, 128, 11, 1)
            d.text("> " + _SUBMENU[idx], 2, y, 0)
        else:
            d.text("  " + _SUBMENU[idx], 2, y)

    if scroll_off > 0:
        d.text("^", 120, hw.Y_PLAY + 2)
    if scroll_off + VISIBLE < len(_SUBMENU):
        d.text("v", 120, hw.Y_PLAY + 2 + (VISIBLE-1)*ITEM_H)

    d.hline(0, 54, 128, 1)
    d.text(_SUBHINT[sel], 0, 56)
    d.show()


def _pick_mode():
    sel = 0; scroll_off = 0
    VISIBLE = 3
    pu = pd = ps = pm = False
    while True:
        _draw_sub(sel, scroll_off)
        cu = hw.btn(hw.btn_up)
        cd = hw.btn(hw.btn_down)
        cs = hw.btn(hw.btn_right) or hw.btn(hw.btn_joy)
        cm = hw.btn(hw.btn_menu)

        if cu and not pu:
            sel = (sel - 1) % len(_SUBMENU)
            if sel < scroll_off: scroll_off = sel
            if sel == len(_SUBMENU)-1: scroll_off = max(0, len(_SUBMENU)-VISIBLE)
        if cd and not pd:
            sel = (sel + 1) % len(_SUBMENU)
            if sel >= scroll_off + VISIBLE: scroll_off = sel - VISIBLE + 1
            if sel == 0: scroll_off = 0
        if cs and not ps:
            hw.wait_release(); return sel
        if cm and not pm:
            hw.wait_release(); return -1

        pu,pd,ps,pm = cu,cd,cs,cm
        time.sleep_ms(40)


# ── Shared bar helper ─────────────────────────────────────────────────────────

def _bar(d, label, val, x, y, w=50):
    """Draw a labelled horizontal bar for an axis value (-127..127)."""
    d.text(label, x, y)
    bx = x + len(label)*8
    mid = bx + w//2
    d.rect(bx, y, w, 7, 1)
    if val > 0:
        d.fill_rect(mid, y+1, max(1, int(val/127*(w//2))), 5, 1)
    elif val < 0:
        fill_w = max(1, int(-val/127*(w//2)))
        d.fill_rect(mid - fill_w, y+1, fill_w, 5, 1)


# ── XBOX mode ─────────────────────────────────────────────────────────────────

def _xbox():
    menu_since = None
    prev_menu  = False
    hud_t      = 0

    while True:
        now  = time.ticks_ms()
        up   = hw.btn(hw.btn_up);    down  = hw.btn(hw.btn_down)
        left = hw.btn(hw.btn_left);  right = hw.btn(hw.btn_right)
        menu = hw.btn(hw.btn_menu);  jc    = hw.btn(hw.btn_joy)
        jx   = hw.joy_x();           jy    = hw.joy_y()

        if menu:
            if menu_since is None: menu_since = now
            elif time.ticks_diff(now, menu_since) > _MENU_HOLD_MS:
                hid.gamepad_release(); hw.wait_release(); return
        else:
            menu_since = None

        btns = 0
        if jc:                     btns |= (1<<0)   # A
        if menu and not prev_menu: btns |= (1<<6)   # Start tap

        ax = _axis_xbox(jx)
        ay = _axis_xbox(jy)

        hid.gamepad(buttons=btns, lx=ax, ly=ay,
                    dp_up=up, dp_down=down, dp_left=left, dp_right=right)

        # HUD with live axes
        if time.ticks_diff(now, hud_t) > 80:
            d = hw.display
            d.fill(0)
            d.text("XBOX CTRL", 0, 1)
            _bar(d, "X", ax, 0,  hw.Y_PLAY+4,  54)
            _bar(d, "Y", ay, 0,  hw.Y_PLAY+16, 54)
            d.text("Dpad=hat  JC=A", 0, hw.Y_PLAY+28)
            d.hline(0,54,128,1)
            d.text("Hold MNU=back", 0, 56)
            d.show()
            hud_t = now

        prev_menu = menu
        time.sleep_ms(16)


# ── GAMEPAD (WASD + mouse) mode ───────────────────────────────────────────────

def _gamepad():
    menu_since = None
    prev_wasd  = set()
    hud_t      = 0

    while True:
        now  = time.ticks_ms()
        up   = hw.btn(hw.btn_up);    down  = hw.btn(hw.btn_down)
        left = hw.btn(hw.btn_left);  right = hw.btn(hw.btn_right)
        menu = hw.btn(hw.btn_menu);  jc    = hw.btn(hw.btn_joy)
        jx   = hw.joy_x();           jy    = hw.joy_y()

        if menu:
            if menu_since is None: menu_since = now
            elif time.ticks_diff(now, menu_since) > _MENU_HOLD_MS:
                hid.release_all(); hw.wait_release(); return
        else:
            menu_since = None

        wanted = set()
        if up:    wanted.add("W")
        if down:  wanted.add("S")
        if left:  wanted.add("A")
        if right: wanted.add("D")
        if jc:    wanted.add("LShift")

        if wanted:   hid.hold_keys(wanted)
        elif prev_wasd: hid.release_all()
        prev_wasd = wanted

        ax = _axis(jx);  ay = _axis(jy)   # inverted
        if ax or ay:
            mx = int(ax / 127 * _MOUSE_SENS)
            my = int(ay / 127 * _MOUSE_SENS)
            hid.mouse_move(mx, my)

        if time.ticks_diff(now, hud_t) > 160:
            d = hw.display
            d.fill(0)
            d.text("GAMEPAD", 0, 1)
            d.text("Dpad = WASD", 0, hw.Y_PLAY+4)
            d.text("Joy  = mouse (inv)", 0, hw.Y_PLAY+16)
            d.text("JoyBtn = Shift" + (" <SNK>" if jc else ""), 0, hw.Y_PLAY+28)
            d.hline(0,54,128,1)
            d.text("Hold MNU=back", 0, 56)
            d.show()
            hud_t = now

        time.sleep_ms(16)


# ── FPS MODE ──────────────────────────────────────────────────────────────────

def _fps():
    menu_since   = None
    prev_left    = False
    prev_right   = False
    prev_menu    = False
    scroll_frame = 0
    hud_t        = 0

    while True:
        now  = time.ticks_ms()
        up   = hw.btn(hw.btn_up)
        down = hw.btn(hw.btn_down)
        bleft  = hw.btn(hw.btn_left)    # LMB
        bright = hw.btn(hw.btn_right)   # RMB
        menu   = hw.btn(hw.btn_menu)
        jc     = hw.btn(hw.btn_joy)
        jx     = hw.joy_x()
        jy     = hw.joy_y()

        # ── Menu: tap = E (inventory), hold = exit ────────────────────────
        # wanted is defined first so the tap branch can add to it
        wanted = set()
        if up:   wanted.add("W")
        if down: wanted.add("Space")

        if menu:
            if menu_since is None:
                menu_since = now
            elif time.ticks_diff(now, menu_since) > _MENU_HOLD_MS:
                hid.release_all(); hw.wait_release(); return
        else:
            # Menu just released — was it a tap (shorter than hold threshold)?
            if menu_since is not None:
                if time.ticks_diff(now, menu_since) < _MENU_HOLD_MS:
                    wanted.add("E")   # tap = open inventory
            menu_since = None
        if wanted: hid.hold_keys(wanted)
        else:      hid.release_all()

        # Left / right d-pad → mouse clicks (edge detect)
        if bleft  and not prev_left:  hid.mouse_click(left=True)
        if bright and not prev_right: hid.mouse_click(left=False)
        prev_left  = bleft
        prev_right = bright

        # ── Joystick ─────────────────────────────────────────────────────
        ax = _axis(jx);  ay = _axis(jy)   # inverted

        joy_moving = (abs(jx) > _SCROLL_THRESH or abs(jy) > _SCROLL_THRESH)

        if jc and joy_moving:
            # Scroll wheel mode: Y axis scrolls, throttled
            scroll_frame += 1
            if scroll_frame >= _SCROLL_DIV:
                scroll_frame = 0
                sv = int(ay / 127 * 3)   # -3..+3 per tick
                if sv != 0:
                    hid.mouse_scroll(sv)
            # No cursor movement while scrolling
        else:
            scroll_frame = 0
            if jc:
                # Joy held but stick not past threshold → hold Left Shift
                hid.hold_keys({"LShift"})
            else:
                # Joy not held → normal mouse movement
                if ax or ay:
                    mx = int(ax / 127 * _MOUSE_SENS)
                    my = int(ay / 127 * _MOUSE_SENS)
                    hid.mouse_move(mx, my)

        # ── HUD ──────────────────────────────────────────────────────────
        if time.ticks_diff(now, hud_t) > 160:
            d = hw.display
            d.fill(0)
            d.text("FPS MODE", 0, 1)
            d.text("Up=W Dn=Spc Mnu=E", 0, hw.Y_PLAY+4)
            d.text("Lt=LMB  Rt=RMB", 0, hw.Y_PLAY+15)
            if jc and joy_moving:
                d.text("Joy = SCROLL", 0, hw.Y_PLAY+26)
            elif jc:
                d.text("Joy = SNEAK", 0, hw.Y_PLAY+26)
            else:
                d.text("Joy = mouse", 0, hw.Y_PLAY+26)
            d.hline(0,54,128,1)
            d.text("Hold MNU=back", 0, 56)
            d.show()
            hud_t = now

        time.sleep_ms(16)


# ── Entry point ───────────────────────────────────────────────────────────────

def run():
    while True:
        mode = _pick_mode()
        if mode == -1:
            return
        if mode == 0: _xbox()
        elif mode == 1: _gamepad()
        elif mode == 2: _fps()
        # returns here after hold-menu → show sub-menu again
