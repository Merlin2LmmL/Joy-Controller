# game_flappy.py
import hardware as hw
from settings_ui import show_settings
import time, random

BIRD_X = 22
BIRD_W = 6
BIRD_H = 4
TOP    = hw.Y_PLAY   # 16
BOT    = 62
PIPE_W = 13


def run():
    cfg = show_settings("FLAPPY", [
        ["Gap",     ["Wide","Normal","Tight"], 1],
        ["Speed",   ["Slow","Med","Fast"],     1],
        ["Gravity", ["Light","Normal","Heavy"],1],
    ])
    if cfg is None: return 0
    gap_i, spd_i, grav_i = cfg

    GAP      = [22, 16, 11][gap_i]
    PIPE_GAP = [64, 48, 32][gap_i]
    PIPE_SPD = [1.0, 1.8, 2.8][spd_i]
    GRAV     = [0.18, 0.32, 0.52][grav_i]
    FLAP_V   = [-2.0, -2.5, -3.2][grav_i]   # flap harder when heavier

    bird_y  = float((TOP + BOT)//2)
    bird_vy = 0.0

    def rand_gap():
        return random.randint(TOP + 6, BOT - GAP - 6)

    # Two pipes staggered across the screen
    pipes = [
        [128.0,              rand_gap()],
        [128.0 + PIPE_GAP,   rand_gap()],
    ]

    score      = 0
    prev_flap  = False
    hi_score   = 0
    passed     = [False, False]   # scored for each pipe?

    # ── Countdown ──────────────────────────────────────────────────────────
    for n in ["3","2","1","GO!"]:
        hw.display.fill(0)
        hw.display.text("FLAPPY", 36, 1)
        hw.display.text(n, 56, 32)
        hw.display.show()
        time.sleep_ms(500)

    while True:
        if hw.btn(hw.btn_menu): return score

        # Flap: d-pad up, joy click, or joystick up (inverted → push down = go up)
        flap = hw.btn(hw.btn_up) or hw.btn(hw.btn_joy) or hw.btn(hw.btn_down)
        jy   = -hw.joy_y()
        if jy > 700: flap = True

        if flap and not prev_flap:
            bird_vy = FLAP_V
        prev_flap = flap

        # Physics
        bird_vy = min(bird_vy + GRAV, 5.0)
        bird_y += bird_vy
        iby = int(bird_y)

        # Ceiling bounce (not death, just nudge)
        if bird_y < TOP:
            bird_y  = float(TOP)
            bird_vy = 0.5

        # Floor = death
        if bird_y + BIRD_H > BOT:
            return score

        # Move pipes
        for i, p in enumerate(pipes):
            p[0] -= PIPE_SPD

            # Score when bird passes pipe center
            if not passed[i] and p[0] + PIPE_W < BIRD_X:
                score   += 1
                passed[i] = True

            # Recycle pipe off left edge
            if p[0] + PIPE_W < 0:
                # Move to far right, behind the other pipe
                other_x  = max(q[0] for j,q in enumerate(pipes) if j!=i)
                p[0]     = other_x + PIPE_GAP
                p[1]     = rand_gap()
                passed[i] = False

        # Pipe collision
        for p in pipes:
            px = p[0];  gap_y = p[1]
            if px <= BIRD_X + BIRD_W and BIRD_X <= px + PIPE_W:
                if iby < gap_y or iby + BIRD_H > gap_y + GAP:
                    return score

        # Draw
        d = hw.display
        d.fill(0)
        d.text("FLAPPY  {:>3}".format(score), 0, 1)

        for p in pipes:
            px = int(p[0]);  gap_y = p[1]
            if -PIPE_W < px < 128:
                top_h = gap_y - TOP
                if top_h > 0:
                    d.fill_rect(max(0,px), TOP, PIPE_W, top_h, 1)
                bot_y = gap_y + GAP
                bot_h = BOT - bot_y + 1
                if bot_h > 0:
                    d.fill_rect(max(0,px), bot_y, PIPE_W, bot_h, 1)
                # Pipe lips
                d.fill_rect(max(0,px-1), gap_y-2,   PIPE_W+2, 2, 1)
                d.fill_rect(max(0,px-1), gap_y+GAP,  PIPE_W+2, 2, 1)

        # Bird body
        d.fill_rect(BIRD_X, iby, BIRD_W, BIRD_H, 1)
        # Bird eye
        d.pixel(BIRD_X+4, iby+1, 0)
        # Bird wing (flapping)
        wing_y = iby + BIRD_H if bird_vy < 0 else iby - 1
        d.hline(BIRD_X+1, wing_y, 3, 1)

        # Ground line
        d.hline(0, BOT+1, 128, 1)

        d.show()
        time.sleep_ms(20)
