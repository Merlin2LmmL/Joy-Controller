# game_asteroids.py
import hardware as hw
from settings_ui import show_settings
import math, time, random

TOP  = hw.Y_PLAY   # 16
BOT  = 63
LEFT = 0
RIGHT= 127

_TAU = 2 * math.pi


def _line(d, x0, y0, x1, y1):
    """Bresenham line, clipped to play area."""
    x0=int(x0); y0=int(y0); x1=int(x1); y1=int(y1)
    dx=abs(x1-x0); dy=abs(y1-y0)
    sx=1 if x0<x1 else -1
    sy=1 if y0<y1 else -1
    err=dx-dy
    for _ in range(200):
        if LEFT<=x0<=RIGHT and TOP<=y0<=BOT: d.pixel(x0,y0,1)
        if x0==x1 and y0==y1: break
        e2=2*err
        if e2>-dy: err-=dy; x0+=sx
        if e2< dx: err+=dx; y0+=sy


def _draw_ship(d, sx, sy, angle):
    """Draw a 3-point triangle ship."""
    nose_x = sx + math.cos(angle)*7
    nose_y = sy + math.sin(angle)*7
    left_x = sx + math.cos(angle+2.3)*5
    left_y = sy + math.sin(angle+2.3)*5
    right_x= sx + math.cos(angle-2.3)*5
    right_y= sy + math.sin(angle-2.3)*5
    _line(d, nose_x,nose_y, left_x,left_y)
    _line(d, nose_x,nose_y, right_x,right_y)
    _line(d, left_x,left_y, right_x,right_y)


def _draw_asteroid(d, ax, ay, size):
    """Draw a rough asteroid using a simple polygon."""
    r = [4, 7, 11][size]   # size 0=small,1=med,2=large
    steps = [6, 8, 10][size]
    points = []
    for i in range(steps):
        a = _TAU * i / steps
        # Irregular shape: vary radius slightly
        rand_r = r + (hash((int(ax)+i*7, int(ay)+i*3)) % 3) - 1
        px = ax + math.cos(a) * rand_r
        py = ay + math.sin(a) * rand_r
        points.append((px, py))
    for i in range(steps):
        x0,y0 = points[i]
        x1,y1 = points[(i+1)%steps]
        _line(d, x0,y0, x1,y1)


def _wrap(x, y):
    return x % (RIGHT+1), TOP + (y-TOP) % (BOT-TOP+1)


def _new_asteroid(size, exclude_zone=None):
    """Spawn an asteroid, optionally away from exclude_zone (cx,cy,r)."""
    for _ in range(50):
        x = random.uniform(LEFT, RIGHT)
        y = random.uniform(TOP, BOT)
        if exclude_zone:
            cx,cy,er = exclude_zone
            if math.sqrt((x-cx)**2+(y-cy)**2) < er:
                continue
        angle = random.uniform(0, _TAU)
        spd = [1.5, 0.9, 0.5][size]
        spd *= random.uniform(0.7, 1.3)
        return [x, y, math.cos(angle)*spd, math.sin(angle)*spd, size]
    # fallback: spawn at edge
    x = random.choice([LEFT+5, RIGHT-5])
    y = random.uniform(TOP+5, BOT-5)
    angle = random.uniform(0, _TAU)
    spd = [1.5, 0.9, 0.5][size]
    return [x, y, math.cos(angle)*spd, math.sin(angle)*spd, size]


def run():
    cfg = show_settings("ASTEROIDS", [
        ["Count",   ["Few(3)","Normal(5)","Many(7)"], 1],
        ["Speed",   ["Slow","Med","Fast"],            1],
        ["Bullets", ["Slow","Normal","Fast"],         1],
        ["Lives",   ["1","2","3"],                    1],
    ])
    if cfg is None: return 0
    cnt_i, spd_i, blt_i, live_i = cfg

    AST_COUNT  = [3,5,7][cnt_i]
    SPD_SCALE  = [0.6,1.0,1.6][spd_i]
    BULLET_SPD = [4.0,5.5,7.0][blt_i]
    FIRE_DELAY = [350,250,150][blt_i]
    lives      = [1,2,3][live_i]

    # Ship state
    ship_x   = 64.0;  ship_y = float((TOP+BOT)//2)
    ship_vx  = 0.0;   ship_vy = 0.0
    ship_ang = -_TAU/4   # pointing up
    ROTATE   = 0.12   # radians per frame
    THRUST   = 0.22
    MAX_SPD  = 3.5
    DRAG     = 0.97

    # Asteroids: [x, y, vx, vy, size]  size: 2=large,1=med,0=small
    asteroids = []
    for _ in range(AST_COUNT):
        a = _new_asteroid(2, (ship_x, ship_y, 30))
        a[2] *= SPD_SCALE;  a[3] *= SPD_SCALE
        asteroids.append(a)

    # Bullets: [x, y, vx, vy, life_frames]
    bullets   = []
    score     = 0
    t_fire    = 0
    t_invuln  = time.ticks_ms()   # brief invulnerability after respawn
    INVULN_MS = 1500
    flame     = False   # thruster flame toggle

    while True:
        now = time.ticks_ms()
        if hw.btn(hw.btn_menu): return score

        # ── Input ─────────────────────────────────────────────────────────
        jx = -hw.joy_x()   # inverted
        if hw.btn(hw.btn_left) or jx < -500:
            ship_ang -= ROTATE
        if hw.btn(hw.btn_right) or jx > 500:
            ship_ang += ROTATE

        thrusting = hw.btn(hw.btn_up) or (-hw.joy_y() > 600)
        if thrusting:
            ship_vx += math.cos(ship_ang) * THRUST
            ship_vy += math.sin(ship_ang) * THRUST
            flame = not flame   # flicker

        # Shoot: joy click or down dpad
        if (hw.btn(hw.btn_joy) or hw.btn(hw.btn_down)):
            if time.ticks_diff(now, t_fire) > FIRE_DELAY and len(bullets) < 5:
                bullets.append([
                    ship_x + math.cos(ship_ang)*8,
                    ship_y + math.sin(ship_ang)*8,
                    ship_vx + math.cos(ship_ang)*BULLET_SPD,
                    ship_vy + math.sin(ship_ang)*BULLET_SPD,
                    30,   # life frames
                ])
                t_fire = now

        # ── Physics ───────────────────────────────────────────────────────
        ship_vx *= DRAG;  ship_vy *= DRAG
        speed = math.sqrt(ship_vx**2 + ship_vy**2)
        if speed > MAX_SPD:
            ship_vx = ship_vx/speed*MAX_SPD
            ship_vy = ship_vy/speed*MAX_SPD
        ship_x, ship_y = _wrap(ship_x+ship_vx, ship_y+ship_vy)

        # Move asteroids
        for a in asteroids:
            a[0], a[1] = _wrap(a[0]+a[2], a[1]+a[3])

        # Move bullets
        new_buls = []
        for b in bullets:
            b[0]+=b[2]; b[1]+=b[3]; b[4]-=1
            b[0],b[1] = _wrap(b[0],b[1])
            if b[4] > 0: new_buls.append(b)
        bullets = new_buls

        # ── Bullet-Asteroid collision ──────────────────────────────────────
        HIT_R = [4, 8, 12]   # hit radii per size
        new_ast = []
        for a in asteroids:
            hit_r = HIT_R[a[4]]
            hit   = False
            new_buls2 = []
            for b in bullets:
                dist = math.sqrt((b[0]-a[0])**2 + (b[1]-a[1])**2)
                if dist < hit_r:
                    hit = True
                else:
                    new_buls2.append(b)
            if hit:
                bullets = new_buls2
                pts = [50, 100, 200][a[4]]
                score += pts
                # Split large/medium into 2 smaller
                if a[4] > 0:
                    for _ in range(2):
                        child = _new_asteroid(a[4]-1)
                        child[0] = a[0];  child[1] = a[1]
                        child[2] *= SPD_SCALE;  child[3] *= SPD_SCALE
                        new_ast.append(child)
            else:
                new_ast.append(a)
        asteroids = new_ast

        # New wave when all cleared
        if not asteroids:
            AST_COUNT += 1
            for _ in range(AST_COUNT):
                a = _new_asteroid(2, (ship_x, ship_y, 30))
                a[2] *= SPD_SCALE;  a[3] *= SPD_SCALE
                asteroids.append(a)
            score += 500   # wave bonus

        # ── Ship-Asteroid collision ────────────────────────────────────────
        invuln = time.ticks_diff(now, t_invuln) < INVULN_MS
        if not invuln:
            for a in asteroids:
                dist = math.sqrt((ship_x-a[0])**2 + (ship_y-a[1])**2)
                if dist < HIT_R[a[4]] + 4:
                    lives -= 1
                    if lives <= 0:
                        return score
                    # Respawn
                    ship_x=64.0; ship_y=float((TOP+BOT)//2)
                    ship_vx=0.0; ship_vy=0.0
                    t_invuln = now
                    break

        # ── Draw ──────────────────────────────────────────────────────────
        d = hw.display
        d.fill(0)
        d.text("AST {:<5} L:{}".format(score, lives), 0, 1)

        for a in asteroids:
            _draw_asteroid(d, a[0], a[1], a[4])

        for b in bullets:
            bx,by = int(b[0]),int(b[1])
            if LEFT<=bx<=RIGHT and TOP<=by<=BOT:
                d.fill_rect(bx,by,2,2,1)

        # Draw ship (blink when invulnerable)
        if not invuln or (now//120)%2==0:
            _draw_ship(d, ship_x, ship_y, ship_ang)
            if thrusting and flame:
                # Thruster flame
                tail_x = ship_x + math.cos(ship_ang+math.pi)*5
                tail_y = ship_y + math.sin(ship_ang+math.pi)*5
                if TOP<=int(tail_y)<=BOT:
                    d.pixel(int(tail_x), int(tail_y), 1)

        d.show()
        time.sleep_ms(20)
