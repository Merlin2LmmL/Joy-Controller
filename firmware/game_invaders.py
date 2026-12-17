# game_invaders.py

import hardware as hw
from settings_ui import show_settings
import time
import random

SY = 57;  SW = 9


def run():
    # ── Settings ──────────────────────────────────────────────────────────
    cfg = show_settings("INVADERS", [
        ["Speed",  ["Slow", "Med",  "Fast" ], 1],
        ["Rows",   ["2",    "3",    "4"    ], 1],
        ["Cols",   ["6",    "8",    "10"   ], 1],
        ["Fire",   ["Slow", "Med",  "Fast" ], 1],
    ])
    if cfg is None: return 0

    spd_idx, rows_idx, cols_idx, fire_idx = cfg
    EMOVE_BASE = [500, 380, 220][spd_idx]
    EROWS      = [2, 3, 4][rows_idx]
    ECOLS      = [6, 8, 10][cols_idx]
    ESDLY      = [1500, 1000, 600][fire_idx]

    EW, EH   = 9, 5
    EGX, EGY = 9, 7
    SDLY     = 280

    # ── Init ──────────────────────────────────────────────────────────────
    ship_x  = 60
    bullets = [];  e_buls = []
    enemies = [[True]*ECOLS for _ in range(EROWS)]
    ex_off  = 2;  ey_off = 0;  ex_dir = 1
    score   = 0

    t_emove  = time.ticks_ms()
    t_eshoot = time.ticks_ms()
    t_shot   = time.ticks_ms()
    prev_jb  = False

    while True:
        now = time.ticks_ms()
        if hw.btn(hw.btn_menu): return score

        # Ship movement: joystick X (inverted) or d-pad
        jv = -hw.joy_x()
        if abs(jv) > 250: ship_x += int(jv / 350)
        if hw.btn(hw.btn_left):  ship_x -= 2
        if hw.btn(hw.btn_right): ship_x += 2
        ship_x = max(0, min(127-SW, ship_x))

        # Shoot
        cur_jb = hw.btn(hw.btn_joy)
        if hw.btn(hw.btn_up) or (cur_jb and not prev_jb):
            if time.ticks_diff(now, t_shot) > SDLY:
                bullets.append([ship_x + SW//2, SY-2])
                t_shot = now
        prev_jb = cur_jb

        bullets = [[x,y-4] for x,y in bullets if y > hw.Y_PLAY]

        alive = [(r,c) for r in range(EROWS) for c in range(ECOLS) if enemies[r][c]]
        total = ECOLS * EROWS
        emv   = max(60, EMOVE_BASE - (total - len(alive)) * (EMOVE_BASE // total))

        if time.ticks_diff(now, t_emove) > emv:
            ex_off += ex_dir * 3
            hit = False
            for r,c in alive:
                ex = ex_off + c*EGX
                if ex <= 0 or ex+EW >= 127: hit = True
            if hit:
                ex_dir  = -ex_dir
                ey_off += 3
            t_emove = now

        if time.ticks_diff(now, t_eshoot) > ESDLY and alive:
            r,c = random.choice(alive)
            e_buls.append([ex_off+c*EGX+EW//2, ey_off+r*EGY+EH+1+hw.Y_PLAY])
            t_eshoot = now

        e_buls = [[x,y+3] for x,y in e_buls if y < 64]

        new_b = []
        for bx,by in bullets:
            hit = False
            for r in range(EROWS):
                for c in range(ECOLS):
                    if enemies[r][c]:
                        ex = ex_off+c*EGX; ey = ey_off+r*EGY+hw.Y_PLAY
                        if ex <= bx <= ex+EW and ey <= by <= ey+EH:
                            enemies[r][c] = False; score += 10; hit = True
            if not hit: new_b.append([bx,by])
        bullets = new_b

        for ex,ey in e_buls:
            if ship_x <= ex <= ship_x+SW and SY <= ey <= SY+5: return score
        for r,c in alive:
            if ey_off+r*EGY+hw.Y_PLAY+EH >= SY: return score
        if not alive: return score + 50

        d = hw.display
        d.fill(0)
        d.text("INVADERS {:>4}".format(score), 0, 1)
        for r in range(EROWS):
            for c in range(ECOLS):
                if enemies[r][c]:
                    ex = ex_off+c*EGX; ey = ey_off+r*EGY+hw.Y_PLAY
                    d.fill_rect(ex+1,ey,EW-2,EH,1)
                    d.pixel(ex,ey+1,1); d.pixel(ex+EW-1,ey+1,1)
        for bx,by in bullets:  d.fill_rect(bx,by,1,4,1)
        for bx,by in e_buls:   d.fill_rect(bx,by,1,3,1)
        d.fill_rect(ship_x,SY+2,SW,3,1)
        d.fill_rect(ship_x+3,SY,3,2,1)
        d.pixel(ship_x+SW//2,SY-1,1)
        d.show()
        time.sleep_ms(20)