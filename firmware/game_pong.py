# game_pong.py

import hardware as hw
from settings_ui import show_settings
import time
import random

PW = 3
BW = 3
TOP = hw.Y_PLAY
BOT = 63


def _reset(dir_x, ball_spd):
    return [64.0, 36.0, dir_x * ball_spd, random.uniform(-1.0, 1.0)]


def run():
    # ── Settings ──────────────────────────────────────────────────────────
    cfg = show_settings("PONG", [
        ["AI",     ["Easy", "Med",  "Hard"  ], 1],
        ["Ball",   ["Slow", "Med",  "Fast"  ], 1],
        ["Score",  ["3",    "5",    "7"     ], 2],
        ["PaddleH",["Small","Med",  "Large" ], 1],
    ])
    if cfg is None: return 0

    ai_idx, ball_idx, score_idx, ph_idx = cfg
    AI_SPEED  = [1.5, 2.0, 3.0][ai_idx]
    BALL_SPD  = [3.0, 5.0, 8.0][ball_idx]
    WIN_SCORE = [3, 5, 7][score_idx]
    PH        = [8, 14, 20][ph_idx]

    bx, by, bdx, bdy = _reset(1, BALL_SPD)
    p1y = 25.0;  p2y = 25.0
    s1  = s2 = 0

    while True:
        if hw.btn(hw.btn_menu): return s2

        # Player: joystick Y (inverted) or d-pad
        jv = -hw.joy_y()
        if abs(jv) > 200: p2y += jv / 450.0
        if hw.btn(hw.btn_up):   p2y -= 2.2
        if hw.btn(hw.btn_down): p2y += 2.2
        p2y = max(TOP, min(BOT - PH, p2y))

        # AI
        mid1 = p1y + PH / 2
        p1y += max(-AI_SPEED, min(AI_SPEED, (by - mid1) * 0.15))
        p1y  = max(TOP, min(BOT - PH, p1y))

        bx += bdx;  by += bdy
        if by <= TOP:       by = TOP;       bdy =  abs(bdy)
        if by+BW >= BOT:    by = BOT-BW;    bdy = -abs(bdy)

        if bx <= 1+PW and p1y <= by+BW and by <= p1y+PH:
            bx=1+PW+1; bdx=abs(bdx)*1.03; bdy=((by-p1y)/PH-0.5)*3
        rpx = 127-PW-1
        if bx+BW >= rpx and p2y <= by+BW and by <= p2y+PH:
            bx=rpx-BW-1; bdx=-abs(bdx)*1.03; bdy=((by-p2y)/PH-0.5)*3
        bdx = max(-4.0, min(4.0, bdx))
        bdy = max(-3.5, min(3.5, bdy))

        if bx < 0:
            s2 += 1; bx,by,bdx,bdy = _reset(1, BALL_SPD); time.sleep_ms(400)
        if bx > 127:
            s1 += 1; bx,by,bdx,bdy = _reset(-1, BALL_SPD); time.sleep_ms(400)
        if s1 >= WIN_SCORE or s2 >= WIN_SCORE:
            return s2

        d = hw.display
        d.fill(0)
        d.text("AI:{} YOU:{}".format(s1, s2), 14, 1)
        for y in range(TOP, BOT, 4): d.pixel(64, y, 1)
        d.fill_rect(1,   int(p1y), PW, PH, 1)
        d.fill_rect(rpx, int(p2y), PW, PH, 1)
        d.fill_rect(int(bx), int(by), BW, BW, 1)
        d.show()
        time.sleep_ms(20)