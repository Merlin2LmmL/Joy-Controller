# game_mario.py  –  Super Mario Bros World 1-1  (complete rewrite)
# Target : RP2040  +  128×64 SSD1306 OLED
# Play area : y=16…63  (48 px  =  6 tile-rows × 8 px)
# Tile coords: col 0..LW-1, row 0..5  (row 5 = ground)

import gc
gc.collect()

import hardware as hw
from settings_ui import show_settings
import time

# ── Constants ─────────────────────────────────────────────────────────────────
T       = 8          # tile size (px)
TOP     = hw.Y_PLAY  # 16  – top of play area in display coords
PH      = 48         # play-area height (64-16)
ROWS    = 6          # tile rows
VIS_C   = 17         # visible tile columns (+1 for partial scroll)
LW      = 210        # level width in tiles

# ── Tile IDs ──────────────────────────────────────────────────────────────────
AIR  = 0; GND  = 1; BRICK = 2; QMARK = 3; QUSED = 4
COIN = 5; PTOP = 6; PBOD  = 7; SOLID = 8; STAIR = 9; FLAGP = 10

_SOLID_SET = (GND, BRICK, QUSED, PTOP, PBOD, SOLID, STAIR, FLAGP)

def _solid(t):   return t in _SOLID_SET
def _tile(c, r):
    if c < 0 or c >= LW: return AIR
    if r < 0:            return AIR
    if r >= ROWS:        return GND
    return _lev[r * LW + c]
def _set(c, r, v):
    if 0 <= c < LW and 0 <= r < ROWS:
        _lev[r * LW + c] = v
def _sol(c, r):  return _solid(_tile(c, r))

# ── Level builder ─────────────────────────────────────────────────────────────
_lev = None

def _build():
    global _lev
    if _lev is not None: return
    gc.collect()
    _lev = bytearray(LW * ROWS)

    def s(c, r, v):
        if 0 <= c < LW and 0 <= r < ROWS:
            _lev[r * LW + c] = v
    def row(r, c0, c1, v):
        for c in range(c0, min(c1, LW)): _lev[r * LW + c] = v
    def pipe(c, top_r):
        s(c, top_r, PTOP); s(c+1, top_r, PTOP)
        for r in range(top_r+1, ROWS): s(c, r, PBOD); s(c+1, r, PBOD)

    # Ground – two gaps (pits)
    row(5, 0,  70, GND)
    row(5, 72, 90, GND)
    row(5, 92, LW, GND)

    # ── World 1-1 layout ──────────────────────────────────────────────────────
    # Q-blocks row 3
    for c in (16, 21, 22, 23): s(c, 3, QMARK)
    # Floating coins row 2
    for c in range(17, 21):    s(c, 2, COIN)

    pipe(28, 3)          # pipe 1  (2 tiles tall)
    pipe(38, 2)          # pipe 2  (3 tiles tall)
    pipe(46, 1)          # pipe 3  (4 tiles tall)

    # Brick row + Q  x=77-82, row 3
    for c in range(77, 83): s(c, 3, BRICK)
    s(80, 3, QMARK)

    # Upper floating row x=80-87, row 2
    for c in range(80, 88): s(c, 2, BRICK)
    s(83, 2, QMARK); s(86, 2, QMARK)

    # Q cluster x=91-93
    s(91, 3, QMARK); s(92, 3, QMARK); s(93, 3, QMARK)
    s(92, 1, QMARK)

    # Brick row x=107-114, row 2
    for c in range(107, 115): s(c, 2, BRICK)
    s(113, 2, QMARK)

    # Brick row x=117-123, row 3
    for c in range(117, 124): s(c, 3, BRICK)

    # Very tall pipe  x=134, rows 0-5
    s(134, 0, PTOP); s(135, 0, PTOP)
    for r in range(1, ROWS): s(134, r, PBOD); s(135, r, PBOD)

    pipe(157, 3)         # pipe after gap
    for c in (163, 164, 165): s(c, 3, QMARK)

    # Ascending staircase x=178-185
    for step in range(8):
        for r in range(5, 4 - step, -1):
            if r >= 0: s(178 + step, r, STAIR)

    # Descending staircase x=187-194
    for step in range(8):
        for r in range(5, 5 - (8 - step), -1):
            if r >= 0: s(187 + step, r, STAIR)

    # Flagpole x=198
    for r in range(ROWS): s(198, r, FLAGP)

    # Castle x=200-210
    for c in range(200, 210):
        s(c, 5, SOLID); s(c, 4, SOLID)
    for c in range(200, 207):
        s(c, 3, SOLID); s(c, 2, SOLID)
    for c in range(200, 204):
        s(c, 1, SOLID)

    gc.collect()

# ── Pixel-art sprites ─────────────────────────────────────────────────────────

def draw_tile(d, tile, sx, sy):
    if tile == AIR:
        return
    if tile == GND:
        d.fill_rect(sx, sy, 8, 8, 1)
        d.hline(sx, sy, 8, 0)             # top highlight
        d.vline(sx, sy+1, 7, 0)           # left highlight
    elif tile == BRICK:
        d.fill_rect(sx, sy, 8, 8, 1)
        d.hline(sx,   sy+4, 8, 0)         # horizontal mortar
        d.vline(sx+4, sy,   4, 0)         # vertical mortars
        d.vline(sx+2, sy+4, 4, 0)
        d.vline(sx+6, sy+4, 4, 0)
    elif tile == QMARK:
        d.fill_rect(sx, sy, 8, 8, 1)
        d.fill_rect(sx+1, sy+1, 6, 6, 0) # inner dark area
        d.fill_rect(sx+3, sy+2, 2, 1, 1) # top of ?
        d.pixel(sx+4,     sy+3, 1)
        d.pixel(sx+3,     sy+4, 1)
        d.pixel(sx+3,     sy+6, 1)        # dot
    elif tile == QUSED:
        d.fill_rect(sx, sy, 8, 8, 1)
        d.fill_rect(sx+1, sy+1, 6, 6, 0)
        d.pixel(sx+3, sy+4, 1); d.pixel(sx+4, sy+4, 1)
    elif tile in (PTOP, PBOD):
        d.fill_rect(sx, sy, 8, 8, 1)
        d.vline(sx+1, sy, 8, 0)
        d.vline(sx+6, sy, 8, 0)
        if tile == PTOP:
            d.hline(sx, sy,   8, 1)
            d.hline(sx, sy+1, 8, 1)
            d.vline(sx,   sy, 3, 1)
            d.vline(sx+7, sy, 3, 1)
    elif tile == SOLID:
        d.fill_rect(sx, sy, 8, 8, 1)
        d.pixel(sx+1, sy+1, 0); d.pixel(sx+2, sy+1, 0)
        d.pixel(sx+1, sy+2, 0)
    elif tile == STAIR:
        d.fill_rect(sx, sy, 8, 8, 1)
        d.hline(sx, sy, 8, 0)
    elif tile == FLAGP:
        d.vline(sx+4, sy, 8, 1)
        if sy == TOP:
            d.fill_rect(sx+4, sy, 5, 4, 1)
            d.fill_rect(sx+5, sy+1, 3, 2, 0)
    elif tile == COIN:
        d.fill_rect(sx+2, sy+1, 4, 6, 1)
        d.fill_rect(sx+3, sy,   2, 8, 1)
        d.pixel(sx+2, sy+2, 0); d.pixel(sx+5, sy+2, 0)
        d.pixel(sx+2, sy+5, 0); d.pixel(sx+5, sy+5, 0)


def draw_mario(d, sx, sy, face, anim, jumping):
    """8-wide × 10-tall Mario."""
    sx = int(sx); sy = int(sy)
    if sy > 64 or sy < TOP - 12: return
    # Hat
    d.fill_rect(sx+2, sy,   4, 1, 1)
    d.fill_rect(sx+1, sy+1, 6, 1, 1)
    # Face
    d.fill_rect(sx+1, sy+2, 6, 3, 1)
    if face >= 0:
        d.pixel(sx+5, sy+3, 0); d.pixel(sx+6, sy+3, 0)   # eye right
        d.fill_rect(sx+2, sy+4, 2, 1, 0)
    else:
        d.pixel(sx+1, sy+3, 0); d.pixel(sx+2, sy+3, 0)   # eye left
        d.fill_rect(sx+4, sy+4, 2, 1, 0)
    # Body
    d.fill_rect(sx,   sy+5, 8, 3, 1)
    d.fill_rect(sx+1, sy+5, 2, 1, 0)
    d.fill_rect(sx+5, sy+5, 2, 1, 0)
    d.pixel(sx, sy+6, 1); d.pixel(sx+7, sy+6, 1)
    # Legs
    phase = anim % 6
    if jumping:
        d.fill_rect(sx,   sy+8, 3, 2, 1)
        d.fill_rect(sx+5, sy+8, 3, 2, 1)
    elif phase < 2:
        d.fill_rect(sx+1, sy+8, 3, 2, 1)
        d.fill_rect(sx+5, sy+8, 2, 2, 1)
    elif phase < 4:
        d.fill_rect(sx,   sy+8, 3, 2, 1)
        d.fill_rect(sx+4, sy+8, 3, 2, 1)
    else:
        d.fill_rect(sx+1, sy+8, 6, 2, 1)


def draw_goomba(d, sx, sy, anim, squished):
    """8×8 Goomba with angry eyebrows."""
    sx = int(sx); sy = int(sy)
    if sy > 64 or sy < TOP - 10: return
    if squished:
        d.fill_rect(sx,   sy+4, 8, 4, 1)
        d.fill_rect(sx+1, sy+4, 6, 2, 0)
        d.pixel(sx+1, sy+6, 1); d.pixel(sx+6, sy+6, 1)
        return
    # Body blob
    d.fill_rect(sx+1, sy+1, 6, 3, 1)
    d.fill_rect(sx,   sy+3, 8, 4, 1)
    d.pixel(sx,   sy+2, 1); d.pixel(sx+7, sy+2, 1)
    # Angry eyes
    d.fill_rect(sx+1, sy+2, 2, 2, 0)
    d.fill_rect(sx+5, sy+2, 2, 2, 0)
    d.pixel(sx+2, sy+3, 1)
    d.pixel(sx+5, sy+3, 1)
    # Eyebrows (slant inward = angry)
    d.hline(sx+1, sy+1, 2, 1); d.pixel(sx+2, sy,   1)
    d.hline(sx+5, sy+1, 2, 1); d.pixel(sx+5, sy,   1)
    # Feet
    if (anim % 6) < 3:
        d.fill_rect(sx,   sy+7, 3, 1, 1)
        d.fill_rect(sx+5, sy+7, 3, 1, 1)
    else:
        d.fill_rect(sx+1, sy+7, 3, 1, 1)
        d.fill_rect(sx+4, sy+7, 3, 1, 1)


def draw_koopa(d, sx, sy, anim, shelled):
    """8×11 Koopa / 8×8 shell."""
    sx = int(sx); sy = int(sy)
    if sy > 64 or sy < TOP - 13: return
    if shelled:
        d.rect(sx+1, sy+2, 6, 6, 1)
        d.fill_rect(sx+2, sy+3, 4, 4, 1)
        d.hline(sx+1, sy+5, 6, 0)
        d.vline(sx+4, sy+2, 6, 0)
        return
    # Head
    d.fill_rect(sx+2, sy,   4, 3, 1)
    d.pixel(sx+3, sy+1, 0)
    # Neck
    d.pixel(sx+3, sy+3, 1); d.pixel(sx+4, sy+3, 1)
    # Shell body
    d.fill_rect(sx+1, sy+3, 6, 6, 1)
    d.fill_rect(sx+2, sy+4, 4, 4, 0)
    d.vline(sx+4, sy+3, 6, 1)
    d.hline(sx+1, sy+5, 6, 1)
    # Feet
    if (anim % 6) < 3:
        d.fill_rect(sx,   sy+9, 3, 2, 1)
        d.fill_rect(sx+5, sy+9, 3, 2, 1)
    else:
        d.fill_rect(sx+1, sy+9, 3, 2, 1)
        d.fill_rect(sx+4, sy+9, 3, 2, 1)


# ── Particle system ───────────────────────────────────────────────────────────
# [x, y, vx, vy, life, kind]   kind: 0=coin, 1=brick chunk

_parts = []

def _p_add_coin(px, py):
    _parts.append([float(px), float(py), 0.0, -2.8, 28, 0])

def _p_add_brick(px, py):
    for vx, vy in ((-1.2, -3.0), (1.2, -3.0), (-0.7, -2.0), (0.7, -2.0)):
        _parts.append([float(px), float(py), vx, vy, 18, 1])

def _p_update():
    i = len(_parts) - 1
    while i >= 0:
        p = _parts[i]; p[0] += p[2]; p[1] += p[3]; p[3] += 0.32; p[4] -= 1
        if p[4] <= 0: _parts.pop(i)
        i -= 1

def _p_draw(d, cam):
    for p in _parts:
        sx = int(p[0]) - cam; sy = TOP + int(p[1])
        if not (0 <= sx < 128 and TOP <= sy < 64): continue
        if p[5] == 0:
            d.fill_rect(sx, sy, 3, 4, 1)
            d.fill_rect(sx+1, sy-1, 1, 6, 1)
        else:
            d.fill_rect(sx, sy, 3, 3, 1)


# ── Enemy ─────────────────────────────────────────────────────────────────────
# List: [px, py, vx, vy, kind, alive, squish_t, shell_t, on_gnd]

_GOOMBA = 0; _KOOPA = 1

def _e_make(tile_col, kind, vx=-0.9):
    h  = 8 if kind == _GOOMBA else 11
    py = float(5 * T - h)
    return [float(tile_col * T), py, vx, 0.0, kind, True, 0, 0, True]

def _e_update(e):
    if not e[5]: return
    if e[6] > 0:
        e[6] -= 1
        if e[6] == 0: e[5] = False
        return
    h = 8 if e[4] == _GOOMBA else 11
    if not e[8]: e[3] = min(e[3] + 0.40, 6.0)
    else:        e[3] = 0.0
    if e[7] == 0: e[0] += e[2]
    else:
        e[7] -= 1
        if e[7] == 0: e[2] = -0.9
    e[1] += e[3]
    ec_l = int(e[0]) // T; ec_r = (int(e[0]) + 7) // T
    er_b = (int(e[1]) + h) // T; er_m = (int(e[1]) + h // 2) // T
    if e[3] >= 0 and (_sol(ec_l, er_b) or _sol(ec_r, er_b)):
        e[1] = float(er_b * T - h); e[3] = 0.0; e[8] = True
    else:
        e[8] = False
    if e[2] > 0 and _sol((int(e[0]) + 8) // T, er_m): e[2] = -abs(e[2])
    if e[2] < 0 and _sol(int(e[0]) // T, er_m):        e[2] =  abs(e[2])
    if e[1] > ROWS * T + 16: e[5] = False
    e[0] = max(0.0, min(float((LW - 1) * T), e[0]))

def _e_draw(d, e, cam, frame):
    if not e[5]: return
    sx = int(e[0]) - cam; sy = TOP + int(e[1])
    if not (-10 <= sx < 138): return
    if e[4] == _GOOMBA: draw_goomba(d, sx, sy, frame, e[6] > 0)
    else:               draw_koopa(d, sx, sy, frame, e[7] > 0)


# ── Main entry point ──────────────────────────────────────────────────────────

def run():
    gc.collect()
    _build()
    gc.collect()

    cfg = show_settings("MARIO", [
        ["Lives", ["3", "5"],          0],
        ["Speed", ["Normal", "Fast"],  0],
    ])
    if cfg is None: return 0

    lives      = [3, 5][cfg[0]]
    WALK       = [1.9, 2.7][cfg[1]]
    JUMP_V     = -5.6
    GRAV       = 0.40
    MAX_FALL   = 6.0
    INVULN_MAX = 96

    score  = 0; coins  = 0; frame  = 0; invuln = 0

    # Enemy roster
    _roster = [
        (22,_GOOMBA),(30,_GOOMBA),(42,_GOOMBA),(57,_GOOMBA),
        (63,_GOOMBA),(72,_GOOMBA),(79,_KOOPA), (84,_GOOMBA),
        (94,_GOOMBA),(107,_KOOPA),(121,_KOOPA),(128,_GOOMBA),
        (136,_GOOMBA),(152,_GOOMBA),(160,_KOOPA),(171,_GOOMBA),
    ]
    enemies = [_e_make(tc, kind) for tc, kind in _roster]
    del _parts[:]

    # Player
    START_X = 24.0
    START_Y = float(5 * T - 10)   # feet resting on ground row 5

    mx = START_X; my = START_Y
    mvx = 0.0;    mvy = 0.0
    on_gnd = True; m_face = 1; cam = 0

    def _respawn():
        nonlocal mx, my, mvx, mvy, on_gnd, m_face, cam, invuln
        mx = START_X; my = START_Y
        mvx = 0.0; mvy = 0.0; on_gnd = True
        m_face = 1; cam = 0; invuln = INVULN_MAX

    # ── Game loop ─────────────────────────────────────────────────────────────
    while True:
        frame = (frame + 1) % 24
        if hw.btn(hw.btn_menu): return score

        # Input
        jx   = -hw.joy_x()
        go_l = hw.btn(hw.btn_left)  or jx < -350
        go_r = hw.btn(hw.btn_right) or jx > 350
        jump = (hw.btn(hw.btn_up) or hw.btn(hw.btn_joy)
                or (-hw.joy_y()) > 500)

        if go_l:   mvx = max(mvx - 0.65, -WALK); m_face = -1
        elif go_r: mvx = min(mvx + 0.65,  WALK); m_face =  1
        else:
            mvx *= 0.72
            if abs(mvx) < 0.12: mvx = 0.0

        if jump and on_gnd: mvy = JUMP_V; on_gnd = False

        # Physics
        mvy    = min(mvy + GRAV, MAX_FALL)
        on_gnd = False
        mx    += mvx; my += mvy

        # Vertical tile collision
        imx = int(mx); imy = int(my)
        mc_l = imx // T; mc_r = (imx + 7) // T

        if mvy >= 0:
            rb = (imy + 10) // T
            if _sol(mc_l, rb) or _sol(mc_r, rb):
                my = float(rb * T - 10); mvy = 0.0; on_gnd = True
        elif mvy < 0:
            rt = imy // T
            if _sol(mc_l, rt) or _sol(mc_r, rt):
                my  = float((rt + 1) * T); mvy = 0.4
                hc  = (imx + 4) // T; bt = _tile(hc, rt)
                if bt == QMARK:
                    _set(hc, rt, QUSED)
                    score += 100; coins += 1
                    _p_add_coin(hc * T + 2, rt * T)
                elif bt == BRICK:
                    _set(hc, rt, AIR)
                    score += 50
                    _p_add_brick(hc * T + 4, rt * T + 4)

        # Horizontal tile collision
        imx = int(mx); imy = int(my); mr = (imy + 5) // T
        if mvx > 0 and _sol((imx + 8) // T, mr):
            mx = float(((imx + 8) // T) * T - 8); mvx = 0.0
        if mvx < 0 and _sol(imx // T, mr):
            mx = float((imx // T + 1) * T); mvx = 0.0

        # Collect coins in level
        for dr in (-1, 0):
            for dc in (-1, 0, 1):
                cc = int(mx + 4) // T + dc
                cr = int(my + 5) // T + dr
                if _tile(cc, cr) == COIN:
                    if abs(mx - cc * T) < 10 and abs(my - cr * T) < 10:
                        _set(cc, cr, AIR)
                        score += 200; coins += 1
                        _p_add_coin(cc * T + 2, cr * T)

        # Bounds
        if mx < 0: mx = 0.0; mvx = 0.0
        mx = min(mx, float((LW - 2) * T))

        # Pit death
        if my > ROWS * T + 20:
            lives -= 1
            if lives <= 0:
                hw.oled_msg("GAME OVER", "Score: {:5d}".format(score))
                time.sleep_ms(2000)
                return score
            _respawn(); time.sleep_ms(400); continue

        # Flag / level clear
        if _tile(int(mx + 4) // T, int(my + 5) // T) == FLAGP:
            score += 5000
            hw.oled_msg("LEVEL CLEAR!", "Score: {:5d}".format(score))
            time.sleep_ms(2500)
            return score

        # Camera
        cam_max = (LW - VIS_C) * T
        cam     = max(0, min(cam_max, int(mx) - 48))
        if invuln > 0: invuln -= 1

        # Enemy update + collision
        for e in enemies:
            _e_update(e)
            if not (e[5] and invuln == 0 and e[6] == 0): continue
            if abs(mx - e[0]) < 9 and abs(my - e[1]) < 12:
                if mvy > 0.4 and (my + 9) < (e[1] + 5):
                    if e[4] == _GOOMBA: e[6] = 22
                    else:               e[2] = 0.0; e[7] = 200
                    score += 100; mvy = -3.2
                else:
                    lives -= 1
                    if lives <= 0:
                        hw.oled_msg("GAME OVER", "Score: {:5d}".format(score))
                        time.sleep_ms(2000)
                        return score
                    _respawn(); time.sleep_ms(350); break

        _p_update()

        # ── Draw ──────────────────────────────────────────────────────────────
        d = hw.display
        d.fill(0)

        # HUD
        d.text("M {:5d} x{} C:{:2d}".format(score, lives, coins), 0, 1)

        # Tiles
        cc0 = cam // T
        for tc in range(cc0, min(cc0 + VIS_C + 1, LW)):
            sx = tc * T - cam
            for tr in range(ROWS):
                t = _tile(tc, tr)
                if t != AIR:
                    draw_tile(d, t, sx, TOP + tr * T)

        # Particles, enemies, Mario
        _p_draw(d, cam)
        for e in enemies: _e_draw(d, e, cam, frame)

        # Mario blinks when invulnerable
        if invuln == 0 or (invuln >> 2) & 1:
            draw_mario(d, int(mx) - cam, TOP + int(my), m_face, frame, not on_gnd)

        d.show()
        time.sleep_ms(14)