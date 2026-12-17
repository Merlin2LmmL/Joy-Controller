# game_snake.py

import hardware as hw
from settings_ui import show_settings
import time
import random

RIGHT = ( 1,  0);  LEFT = (-1,  0)
UP    = ( 0, -1);  DOWN = ( 0,  1)
_JOY_DEAD = 600


def _new_food(snake, cols, rows, count):
    foods = []
    attempts = 0
    while len(foods) < count and attempts < 200:
        attempts += 1
        f = (random.randint(0, cols-1), random.randint(0, rows-1))
        if f not in snake and f not in foods:
            foods.append(f)
    return foods


def _poll(direction, queued, speed_ms):
    """Poll all inputs for speed_ms ms. Returns updated queued dir, or None to quit."""
    deadline = time.ticks_add(time.ticks_ms(), speed_ms)
    while time.ticks_diff(deadline, time.ticks_ms()) > 0:
        if hw.btn(hw.btn_menu): return None
        # D-pad
        if   hw.btn(hw.btn_right) and direction != LEFT:  queued = RIGHT
        elif hw.btn(hw.btn_up)    and direction != DOWN:  queued = UP
        elif hw.btn(hw.btn_left)  and direction != RIGHT: queued = LEFT
        elif hw.btn(hw.btn_down)  and direction != UP:    queued = DOWN
        # Joystick (inverted both axes)
        jx = -hw.joy_x();  jy = -hw.joy_y()
        if   jx >  _JOY_DEAD and direction != LEFT:  queued = RIGHT
        elif jx < -_JOY_DEAD and direction != RIGHT: queued = LEFT
        elif jy >  _JOY_DEAD and direction != UP:    queued = DOWN
        elif jy < -_JOY_DEAD and direction != DOWN:  queued = UP
        time.sleep_ms(14)
    return queued


def run():
    # ── Settings ──────────────────────────────────────────────────────────
    cfg = show_settings("SNAKE", [
        ["Cells",  ["Small",	"Med",		"Large"				], 1],
        ["Speed",  ["Slow",		"Normal",	"Fast", 	"Insane"], 1],
        ["Fruits", ["1",		"2",		"3"					], 0],
    ])
    if cfg is None: return 0

    cell_idx, spd_idx, fruit_idx = cfg
    CELL  = [4, 6, 8][cell_idx]
    SPEED = [270, 180, 90, 30][spd_idx]   # ms per tick
    FCNT  = fruit_idx + 1

    COLS = 128 // CELL
    ROWS = (64 - hw.Y_PLAY) // CELL

    # ── Init ──────────────────────────────────────────────────────────────
    snake = [
        (COLS//2,   ROWS//2),
        (COLS//2-1, ROWS//2),
        (COLS//2-2, ROWS//2),
    ]
    direction = RIGHT
    queued    = RIGHT
    foods     = _new_food(snake, COLS, ROWS, FCNT)
    score     = 0
    speed_ms  = SPEED

    while True:
        # Draw current state
        d = hw.display
        d.fill(0)
        d.text("SNAKE {:>3}".format(score), 0, 1)
        d.hline(0, hw.Y_PLAY - 1, 128, 1)
        for sx, sy in snake:
            d.fill_rect(sx*CELL, sy*CELL + hw.Y_PLAY, CELL-1, CELL-1, 1)
        for fx, fy in foods:
            d.fill_rect(fx*CELL+1, fy*CELL + hw.Y_PLAY+1, CELL-2, CELL-2, 1)
        d.show()

        # Poll input for full tick — never drops a press
        result = _poll(direction, queued, speed_ms)
        if result is None: return score
        queued = result

        # Move
        direction = queued
        hx, hy = snake[0]
        dx, dy = direction
        head = ((hx+dx) % COLS, (hy+dy) % ROWS)

        if head in snake: return score

        snake.insert(0, head)
        if head in foods:
            score  += 1
            foods.remove(head)
            foods  += _new_food(snake, COLS, ROWS, 1)
            speed_ms = max(60, speed_ms - 3)
        else:
            snake.pop()