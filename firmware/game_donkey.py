# game_donkey.py  –  Donkey Kong
#
# FLOORS: 4 angled platforms (bottom=0, top=3).
# LADDERS: connect adjacent floors. Mario can ONLY change floors via ladders.
#   Jump is cosmetic only (low arc, cannot reach next floor).
# BARRELS: spawn at floor 3, roll along slope, and fall down ladders
#   deterministically when they roll over a ladder opening.

import hardware as hw
from settings_ui import show_settings
import time, random

TOP = hw.Y_PLAY   # 16 px

# ── Layout ────────────────────────────────────────────────────────────────────
# (y_left, y_right, x_left, x_right)  – surface y is linearly interpolated
FLOORS = [
    (59, 59, 0,  127),   # 0: ground (flat)
    (47, 43, 4,  122),   # 1: slopes down to right
    (38, 42, 6,  120),   # 2: slopes up to right
    (22, 26, 8,  118),   # 3: DK level, slopes down to right
]

# Ladders: (x, lower_floor, upper_floor, broken)
# broken = Mario can't use it; barrels ignore broken status
LADDERS = [
    (20,  0, 1, False),
    (52,  0, 1, True),
    (75,  1, 2, False),
    (103, 1, 2, True),
    (40,  2, 3, False),
    (88,  2, 3, False),
    (110, 2, 3, True),
]

def _fy(fi, x):
    """Surface y of floor fi at pixel x."""
    fl = FLOORS[fi]
    x  = max(fl[2], min(fl[3], x))
    t  = (x - fl[2]) / max(1, fl[3] - fl[2])
    return int(fl[0] * (1-t) + fl[1] * t)

def _on_floor(fi, mx, my):
    """True if Mario's feet are within 3px of floor fi surface."""
    return abs((my + 10) - _fy(fi, int(mx+4))) <= 3

def _mario_ladder_at(mx, fi, going_up):
    """Return ladder x-centre if an unbroken ladder at mx connects fi upward/downward."""
    for lx, lo, hi, broken in LADDERS:
        if broken: continue
        if abs(int(mx+4) - lx) <= 7:
            if going_up  and lo == fi: return lx
            if not going_up and hi == fi: return lx
    return None

def _barrel_ladder_at(bx, fi):
    """Return (ladder_x, lower_floor) if a barrel on fi rolls over a ladder opening."""
    for lx, lo, hi, broken in LADDERS:
        if hi == fi and abs(int(bx+3) - lx) <= 5:
            return lx, lo
    return None, None

# ── Sprites ───────────────────────────────────────────────────────────────────

def _draw_mario(d, mx, my, face, fr, climbing, jumping):
    x = int(mx); y = int(my)
    d.fill_rect(x+1,y,   6,2,1)            # hat top
    d.fill_rect(x,  y+1, 8,1,1)            # hat brim
    d.fill_rect(x+1,y+2, 6,3,1)            # head
    d.fill_rect(x,  y+5, 8,3,1)            # body
    d.fill_rect(x+1,y+5, 6,1,0)            # collar gap
    if climbing:
        if fr%2==0: d.fill_rect(x+1,y+8,3,2,1); d.fill_rect(x+5,y+8,2,2,1)
        else:       d.fill_rect(x+2,y+8,2,2,1); d.fill_rect(x+4,y+8,3,2,1)
    elif jumping:
        d.fill_rect(x,y+8,3,2,1); d.fill_rect(x+5,y+8,3,2,1)
    elif fr%3==0: d.fill_rect(x+1,y+8,3,2,1); d.fill_rect(x+5,y+8,2,2,1)
    elif fr%3==1: d.fill_rect(x,  y+8,3,2,1); d.fill_rect(x+4,y+8,3,2,1)
    else:         d.fill_rect(x+2,y+8,2,2,1); d.fill_rect(x+5,y+8,2,2,1)

def _draw_dk(d, fr):
    x=4; y=TOP-4
    d.fill_rect(x+2,y,   10,8,1)   # body
    d.fill_rect(x,  y+3, 14,5,1)
    d.fill_rect(x+3,y-1,  8,3,1)   # head
    d.fill_rect(x+5,y,    4,2,0)   # face gap
    if fr%60 < 30:                  # raise one arm when throwing
        d.fill_rect(x+12,y-3,4,5,1)
        d.fill_rect(x-1,y+3, 4,4,1)
    else:
        d.fill_rect(x-1,y+3, 4,4,1)
        d.fill_rect(x+11,y+3,4,4,1)
    d.fill_rect(x+2,y+8,4,3,1); d.fill_rect(x+8,y+8,4,3,1)

def _draw_pauline(d):
    x=106; y=TOP-2
    d.fill_rect(x+2,y,  4,3,1)
    d.fill_rect(x+1,y+3,6,4,1)
    d.fill_rect(x+2,y+7,2,2,1); d.fill_rect(x+4,y+7,2,2,1)
    if (time.ticks_ms()//500)%2==0: d.text("!",x+1,y-8)

def _draw_barrel(d, bx, by, fr):
    bx=int(bx); by=int(by)
    d.fill_rect(bx,  by,  7,5,1)
    d.fill_rect(bx+1,by+1,5,3,0)
    d.pixel(bx+3,by+2,1)
    if fr%4<2: d.hline(bx,by+2,7,1)
    else:      d.vline(bx+3,by,5,1)

def _draw_ladders(d):
    for lx,lo,hi,broken in LADDERS:
        y_bot = _fy(lo, lx)
        y_top = _fy(hi, lx)
        mid   = (y_bot + y_top)//2
        d.vline(lx-2, y_top, y_bot-y_top, 1)
        d.vline(lx+2, y_top, y_bot-y_top, 1)
        for sy in range(y_top, y_bot, 5):
            if broken and abs(sy - mid) < 6:
                continue   # gap in broken ladder
            d.hline(lx-2, sy, 5, 1)

def _draw_floors(d):
    for fi, fl in enumerate(FLOORS):
        prev_y = fl[0]
        for x in range(fl[2], fl[3], 2):
            y = _fy(fi, x)
            d.fill_rect(x, y, 2, 2, 1)

# ── Game ──────────────────────────────────────────────────────────────────────

def run():
    cfg = show_settings("DKONG",[
        ["Diff",  ["Easy","Normal","Hard"],1],
        ["Lives", ["3","5"],              0],
    ])
    if cfg is None: return 0
    diff_i, lives_i = cfg

    BARREL_INT = [220, 140, 85][diff_i]
    WALK_S     = 1.8
    JUMP_V     = -2.8     # LOW jump – cannot reach next floor (floor gap ~12px)
    GRAVITY    = 0.40
    CLIMB_S    = 1.4

    lives = [3,5][lives_i]; score = 0

    def reset():
        start_y = float(_fy(0, 60) - 10)
        return 60.0, start_y, 0, False, False, 1, 0.0

    mx, my, m_floor, m_climbing, m_jumping, m_face, mvy = reset()
    frame = 0; barrel_t = 0

    # Each barrel: [px, py, floor_idx, falling, fall_vy, vx]
    # falling=True → barrel is between floors, gravity pulls it to next floor
    barrels = []

    while True:
        frame = (frame+1) % 60
        if hw.btn(hw.btn_menu): return score

        # ── Input ─────────────────────────────────────────────────────────
        jx  =  -hw.joy_x()
        jy  =  -hw.joy_y()
        go_l = hw.btn(hw.btn_left)  or jx < -400
        go_r = hw.btn(hw.btn_right) or jx >  400
        go_u = hw.btn(hw.btn_up)    or jy < -400
        go_d = hw.btn(hw.btn_down)  or jy >  400
        jump = hw.btn(hw.btn_joy)   or (jy < -600)

        # ── Mario ─────────────────────────────────────────────────────────
        fl = FLOORS[m_floor]

        if m_climbing:
            # ── CLIMB MODE: only vertical movement ────────────────────────
            if go_u:
                my -= CLIMB_S
                # Check if reached upper floor (floor index = m_floor+1 is higher)
                if m_floor < 3:
                    upper_surf = _fy(m_floor+1, int(mx+4))
                    if my+10 <= upper_surf + 3:
                        # Arrived on upper floor
                        m_floor += 1
                        my  = float(_fy(m_floor, int(mx+4)) - 10)
                        mvy = 0; m_climbing = False
            elif go_d:
                my += CLIMB_S
                # Check if reached lower floor
                if m_floor > 0:
                    lower_surf = _fy(m_floor-1, int(mx+4))
                    if my+10 >= lower_surf - 2:
                        m_floor -= 1
                        my  = float(_fy(m_floor, int(mx+4)) - 10)
                        mvy = 0; m_climbing = False
            else:
                pass   # stay still on ladder
            # Keep horizontally locked to ladder x while climbing
            # (already snapped when entering)
            # Allow hopping off ladder sideways
            if go_l or go_r:
                m_climbing = False

        else:
            # ── WALK MODE ─────────────────────────────────────────────────
            if go_l:  mx -= WALK_S; m_face = -1
            elif go_r: mx += WALK_S; m_face =  1

            # Clamp to current floor
            mx = max(float(fl[2]), min(float(fl[3]-8), mx))

            # Gravity
            mvy = min(mvy + GRAVITY, 4.0)
            my += mvy

            # Snap to floor surface
            surf = _fy(m_floor, int(mx+4))
            if my + 10 >= surf:
                my  = float(surf - 10)
                mvy = 0; m_jumping = False

            # Jump – cosmetic, very short, CANNOT reach next floor
            if jump and not m_jumping:
                mvy = JUMP_V; m_jumping = True

            # Enter ladder going UP
            if go_u and not m_jumping and m_floor < 3:
                lx = _mario_ladder_at(mx, m_floor, True)
                if lx is not None:
                    mx = float(lx - 4)   # snap to ladder centre
                    m_climbing = True

            # Enter ladder going DOWN
            if go_d and not m_jumping and m_floor > 0:
                lx = _mario_ladder_at(mx, m_floor, False)
                if lx is not None:
                    mx = float(lx - 4)
                    m_climbing = True

        # Fell off bottom
        if my > 70:
            lives -= 1
            if lives <= 0: return score
            mx,my,m_floor,m_climbing,m_jumping,m_face,mvy = reset()
            time.sleep_ms(400); continue

        # Win: Mario on floor 3, near Pauline
        if m_floor == 3 and mx > 98:
            score += 1000
            hw.oled_msg("YOU SAVED","PAULINE! +1000")
            time.sleep_ms(1500)
            mx,my,m_floor,m_climbing,m_jumping,m_face,mvy = reset()
            barrels = []; continue

        # ── Spawn barrels ──────────────────────────────────────────────────
        barrel_t += 1
        if barrel_t >= BARREL_INT:
            barrel_t = 0
            spx = float(FLOORS[3][2] + 14)
            spy = float(_fy(3, int(spx)) - 4)
            barrels.append([spx, spy, 3, False, 0.0, 1.4])

        # ── Update barrels ─────────────────────────────────────────────────
        new_barrels = []
        for b in barrels:
            bpx, bpy, bfl, bfall, bfvy, bvx = b

            if bfall:
                # ── Falling between floors ────────────────────────────────
                bfvy += 0.35
                bpy  += bfvy
                # Check if landed on lower floor
                if bfl > 0:
                    land_y = _fy(bfl-1, int(bpx+3))
                    if bpy + 4 >= land_y:
                        bpy   = float(land_y - 4)
                        bfl  -= 1
                        bfall = False
                        bfvy  = 0.0
                        # Reverse direction ~50% of the time (authentic DK feel)
                        if random.random() > 0.5: bvx = -bvx
            else:
                # ── Rolling on floor ──────────────────────────────────────
                bpx += bvx
                # Follow slope
                bpy = float(_fy(bfl, int(bpx+3)) - 4)

                # Bounce at floor edges
                fl_data = FLOORS[bfl]
                if bpx <= fl_data[2] + 2:
                    bvx =  abs(bvx)
                if bpx >= fl_data[3] - 9:
                    bvx = -abs(bvx)

                # ── Fall down ladder? ──────────────────────────────────────
                # Barrels ALWAYS fall when rolling over a ladder opening
                if bfl > 0:
                    lx_hit, lower_fl = _barrel_ladder_at(bpx, bfl)
                    if lx_hit is not None:
                        bpx  = float(lx_hit - 3)   # centre on ladder
                        bfall = True
                        bfvy  = 0.5

            # Barrel hits Mario?
            if abs(bpx - mx) < 9 and abs(bpy - my) < 9:
                lives -= 1
                if lives <= 0: return score
                mx,my,m_floor,m_climbing,m_jumping,m_face,mvy = reset()
                barrels = []; time.sleep_ms(400); break

            b[0]=bpx; b[1]=bpy; b[2]=bfl; b[3]=bfall; b[4]=bfvy; b[5]=bvx
            if 0 <= bpx <= 130 and bpy < 68:
                new_barrels.append(b)
            else:
                score += 10   # barrel escaped = bonus

        barrels = new_barrels

        # ── Draw ──────────────────────────────────────────────────────────
        d = hw.display; d.fill(0)
        d.text("DK Sc:{:>5} x{}".format(score, lives), 0, 1)

        _draw_floors(d)
        _draw_ladders(d)
        _draw_dk(d, frame)
        _draw_pauline(d)

        for b in barrels:
            _draw_barrel(d, b[0], b[1], frame)

        _draw_mario(d, mx, my, m_face, frame, m_climbing, m_jumping)
        d.show()
        time.sleep_ms(16)
