# game_tetris.py

import hardware as hw
from settings_ui import show_settings
import time
import random

PIECES = [
    [[1,1,1,1]],
    [[1,1],[1,1]],
    [[0,1,0],[1,1,1]],
    [[1,0],[1,1],[0,1]],
    [[0,1],[1,1],[1,0]],
    [[1,0],[1,0],[1,1]],
    [[0,1],[0,1],[1,1]],
]


def _rot(p):
    return [list(r) for r in zip(*p[::-1])]


def _valid(g, p, px, py, TCOLS, TROWS):
    for r, row in enumerate(p):
        for c, v in enumerate(row):
            if v:
                nx, ny = px+c, py+r
                if nx < 0 or nx >= TCOLS or ny >= TROWS: return False
                if ny >= 0 and g[ny][nx]: return False
    return True


def _place(g, p, px, py):
    for r, row in enumerate(p):
        for c, v in enumerate(row):
            if v and py+r >= 0:
                g[py+r][px+c] = 1


def _clear(g, TCOLS, TROWS):
    ng = [row for row in g if not all(row)]
    cl = TROWS - len(ng)
    for _ in range(cl):
        ng.insert(0, [0]*TCOLS)
    return ng, cl


def _draw(grid, piece, px, py, nxt, score, level, CS, TCOLS, TROWS, TGX, TGY, SBX):
    d = hw.display
    d.fill(0)

    # Yellow zone: title
    d.text("TETRIS", 0, 1)

    # Play field border
    d.rect(TGX-1, TGY-1, TCOLS*CS+2, TROWS*CS+2, 1)

    # Placed blocks
    for r in range(TROWS):
        for c in range(TCOLS):
            if grid[r][c]:
                d.fill_rect(TGX + c*CS, TGY + r*CS, CS-1, CS-1, 1)

    # Falling piece
    for r, row in enumerate(piece):
        for c, v in enumerate(row):
            if v and py+r >= 0:
                d.fill_rect(TGX+(px+c)*CS, TGY+(py+r)*CS, CS-1, CS-1, 1)

    # Sidebar — all safely in cyan zone
    d.text("S:{}".format(score), SBX, TGY)
    d.text("L:{}".format(level), SBX, TGY+10)
    d.hline(SBX, TGY+21, 128-SBX, 1)
    d.text("NXT", SBX, TGY+24)
    PS = max(2, CS-1)
    for r, row in enumerate(nxt):
        for c, v in enumerate(row):
            if v:
                d.fill_rect(SBX + c*PS, TGY+34 + r*PS, PS-1, PS-1, 1)

    d.show()   # ← was missing before, caused the freeze!


def run():
    # ── Settings ──────────────────────────────────────────────────────────
    cfg = show_settings("TETRIS", [
        ["Speed",  ["Slow", "Med", "Fast"], 1],
        ["Width",  ["8",    "9",   "10"  ], 2],
    ])
    if cfg is None: return 0

    spd_idx, w_idx = cfg
    FALL_START = [700, 500, 300][spd_idx]
    TCOLS = [8, 9, 10][w_idx]

    # Calculate CS and TROWS to fill the cyan zone (48px = rows 16-63)
    # We want the grid to fit: TROWS*CS + 2(border) <= 48
    # And sidebar needs at least 20px wide: SBX + 20 <= 128
    CS    = 4
    TROWS = (64 - hw.Y_PLAY - 2) // CS   # = 46//4 = 11
    TGX   = 1
    TGY   = hw.Y_PLAY + 1   # row 17 — 1px clear of yellow boundary
    SBX   = TGX + TCOLS*CS + 4

    # ── Init ──────────────────────────────────────────────────────────────
    grid   = [[0]*TCOLS for _ in range(TROWS)]
    score  = 0
    level  = 1

    def new_p():
        return [r[:] for r in random.choice(PIECES)]

    piece  = new_p();  nxt = new_p()
    px     = TCOLS//2 - len(piece[0])//2
    py     = -len(piece)
    fall   = FALL_START
    t_fall = time.ticks_ms()
    t_move = time.ticks_ms()
    DLY    = 130
    prev_up = False
    prev_rot = False   # joystick click rotate

    while True:
        now = time.ticks_ms()

        if hw.btn(hw.btn_menu):
            return score

        # ── Move left/right + soft drop ───────────────────────────────────
        if time.ticks_diff(now, t_move) > DLY:
            moved = False
            if hw.btn(hw.btn_left):
                if _valid(grid, piece, px-1, py, TCOLS, TROWS): px -= 1
                moved = True
            elif hw.btn(hw.btn_right):
                if _valid(grid, piece, px+1, py, TCOLS, TROWS): px += 1
                moved = True
            elif hw.btn(hw.btn_down):
                if _valid(grid, piece, px, py+1, TCOLS, TROWS): py += 1
                moved = True
            # Joystick horizontal (inverted: push right = negative raw)
            jx_raw = hw.joy_x()
            jy_raw = hw.joy_y()
            if not moved:
                if -jx_raw > 700:
                    if _valid(grid, piece, px+1, py, TCOLS, TROWS): px += 1
                    moved = True
                elif jx_raw > 700:
                    if _valid(grid, piece, px-1, py, TCOLS, TROWS): px -= 1
                    moved = True
            if not moved and -jy_raw > 700:
                if _valid(grid, piece, px, py+1, TCOLS, TROWS): py += 1
                moved = True
            if moved:
                t_move = now

        # ── Rotate: D-pad up or joy click ────────────────────────────────
        cur_up  = hw.btn(hw.btn_up)
        cur_rot = hw.btn(hw.btn_joy)
        if (cur_up and not prev_up) or (cur_rot and not prev_rot):
            rot = _rot(piece)
            if _valid(grid, rot, px, py, TCOLS, TROWS): piece = rot
        prev_up  = cur_up
        prev_rot = cur_rot

        # ── Gravity ───────────────────────────────────────────────────────
        if time.ticks_diff(now, t_fall) > fall:
            if _valid(grid, piece, px, py+1, TCOLS, TROWS):
                py += 1
            else:
                _place(grid, piece, px, py)
                grid, cl = _clear(grid, TCOLS, TROWS)
                score += [0, 10, 25, 50, 100][min(cl, 4)] * level
                level   = score // 60 + 1
                fall    = max(80, FALL_START - level*30)
                piece   = nxt;  nxt = new_p()
                px      = TCOLS//2 - len(piece[0])//2
                py      = -len(piece)
                if not _valid(grid, piece, px, py, TCOLS, TROWS):
                    return score
            t_fall = now

        _draw(grid, piece, px, py, nxt, score, level, CS, TCOLS, TROWS, TGX, TGY, SBX)
        time.sleep_ms(20)