# game_2048.py
import hardware as hw
from settings_ui import show_settings
import time, random

TOP = hw.Y_PLAY   # 16

# Grid layout in cyan zone (48px):  4 cols × 4 rows
# CW=30, CH=11, GAP=1 → 4*30+3*1=123px wide, 4*11+3*1=47px tall
CW   = 30
CH   = 11
GAP  = 1
COLS = 4
ROWS = 4
GX   = 2     # grid left offset (centers 123px in 128px)
GY   = TOP + 1


def _val_str(v):
    if v == 0:    return ""
    if v < 1000:  return str(v)
    return "{}k".format(v//1024)


def _draw_grid(d, grid, score, best):
    d.fill(0)
    d.text("2048 {:>5}".format(score), 0, 1)
    d.text("B:{:>4}".format(best),    72, 1)

    for r in range(ROWS):
        for c in range(COLS):
            x = GX + c*(CW+GAP)
            y = GY + r*(CH+GAP)
            v = grid[r][c]
            if v:
                d.fill_rect(x, y, CW, CH, 1)   # filled white cell
                s = _val_str(v)
                tx = x + (CW - len(s)*8)//2
                ty = y + 1
                d.text(s, tx, ty, 0)            # black text on white
            else:
                d.rect(x, y, CW, CH, 1)         # empty cell outline


def _slide_row_left(row):
    """Slide and merge a single row leftward. Returns (new_row, score_gained)."""
    tiles = [x for x in row if x]
    merged = []
    gained = 0
    i = 0
    while i < len(tiles):
        if i+1 < len(tiles) and tiles[i] == tiles[i+1]:
            val = tiles[i]*2
            merged.append(val)
            gained += val
            i += 2
        else:
            merged.append(tiles[i])
            i += 1
    merged += [0]*(COLS-len(merged))
    return merged, gained


def _slide(grid, direction):
    """Slide grid in direction (0=left,1=right,2=up,3=down). Returns (new_grid, score)."""
    score = 0
    g = [row[:] for row in grid]

    if direction == 0:   # left
        for r in range(ROWS):
            g[r], pts = _slide_row_left(g[r])
            score += pts

    elif direction == 1:  # right
        for r in range(ROWS):
            rev, pts = _slide_row_left(g[r][::-1])
            g[r] = rev[::-1]
            score += pts

    elif direction == 2:  # up
        for c in range(COLS):
            col = [g[r][c] for r in range(ROWS)]
            col, pts = _slide_row_left(col)
            for r in range(ROWS): g[r][c] = col[r]
            score += pts

    else:                 # down
        for c in range(COLS):
            col = [g[r][c] for r in range(ROWS)]
            col, pts = _slide_row_left(col[::-1])
            col = col[::-1]
            for r in range(ROWS): g[r][c] = col[r]
            score += pts

    return g, score


def _changed(a, b):
    return any(a[r][c] != b[r][c] for r in range(ROWS) for c in range(COLS))


def _add_tile(grid):
    empty = [(r,c) for r in range(ROWS) for c in range(COLS) if grid[r][c]==0]
    if not empty: return
    r,c = random.choice(empty)
    grid[r][c] = 4 if random.random()<0.1 else 2


def _has_moves(grid):
    for r in range(ROWS):
        for c in range(COLS):
            if grid[r][c] == 0: return True
            if c+1<COLS and grid[r][c]==grid[r][c+1]: return True
            if r+1<ROWS and grid[r][c]==grid[r+1][c]: return True
    return False


def run():
    cfg = show_settings("2048", [
        ["Start", ["Normal(2)","Headstart(4)"], 0],
        ["Tiles", ["2 start","4 start tiles"], 0],
        ["Target",["512","1024","2048"],        2],
    ])
    if cfg is None: return 0
    start_i, tile_i, tgt_i = cfg

    START_VAL  = [2,4][start_i]
    START_TILES= [2,4][tile_i]
    TARGET     = [512,1024,2048][tgt_i]

    # Init grid
    grid = [[0]*COLS for _ in range(ROWS)]
    for _ in range(START_TILES):
        _add_tile(grid)
    # If start_val=4, replace all 2s with 4s
    if START_VAL == 4:
        for r in range(ROWS):
            for c in range(COLS):
                if grid[r][c] == 2: grid[r][c] = 4

    score    = 0
    best     = 0
    won      = False
    prev_dir = [False]*4   # up,down,left,right

    while True:
        if hw.btn(hw.btn_menu): return score

        _draw_grid(hw.display, grid, score, best)
        hw.display.show()

        # Read direction (edge detect)
        cu = hw.btn(hw.btn_up)
        cd = hw.btn(hw.btn_down)
        cl = hw.btn(hw.btn_left)
        cr = hw.btn(hw.btn_right)

        # Also read joystick (inverted, debounced via prev_dir)
        jx = -hw.joy_x();  jy = -hw.joy_y()
        if jx >  700: cr = True
        if jx < -700: cl = True
        if jy >  700: cd = True
        if jy < -700: cu = True

        direction = None
        if cu and not prev_dir[0]: direction = 2   # up
        if cd and not prev_dir[1]: direction = 3   # down
        if cl and not prev_dir[2]: direction = 0   # left
        if cr and not prev_dir[3]: direction = 1   # right
        prev_dir = [cu, cd, cl, cr]

        if direction is not None:
            new_grid, pts = _slide(grid, direction)
            if _changed(grid, new_grid):
                grid   = new_grid
                score += pts
                best   = max(best, score)
                _add_tile(grid)

                # Check win
                if not won:
                    for r in range(ROWS):
                        for c in range(COLS):
                            if grid[r][c] >= TARGET:
                                won = True
                                hw.display.fill(0)
                                hw.display.text("YOU WIN!", 20, 1)
                                hw.display.text("Score:{}".format(score), 4, 28)
                                hw.display.text("Joy=continue", 4, 44)
                                hw.display.text("Menu=quit",    4, 56)
                                hw.display.show()
                                # Wait for input
                                while not hw.any_key(): time.sleep_ms(50)
                                if hw.btn(hw.btn_menu):
                                    hw.wait_release(); return score
                                hw.wait_release()

                # Check game over
                if not _has_moves(grid):
                    return score

        time.sleep_ms(80)   # slower loop is fine for turn-based game
