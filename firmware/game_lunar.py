# game_lunar.py
import hardware as hw
from settings_ui import show_settings
import math, time, random

TOP = hw.Y_PLAY   # 16
BOT = 63
W   = 128

def run():
    cfg = show_settings("LUNAR", [
        ["Gravity", ["Light","Normal","Heavy"], 1],
        ["Fuel",    ["Lots","Normal","Scarce"], 1],
        ["Wind",    ["None","Light","Strong"],  0],
        ["Terrain", ["Smooth","Normal","Rough"],1],
    ])
    if cfg is None: return 0
    grav_i, fuel_i, wind_i, terr_i = cfg

    GRAVITY  = [0.012, 0.025, 0.045][grav_i]
    FUEL_MAX = [999, 500, 250][fuel_i]
    WIND_F   = [0.0, 0.003, 0.009][wind_i]
    # Roughness: max height change per segment
    ROUGH    = [2, 4, 7][terr_i]

    # ── Smooth terrain via running average ───────────────────────────────
    SEG_W  = 4
    N_SEGS = W // SEG_W + 2
    raw = []
    h = 45
    for _ in range(N_SEGS):
        h = max(TOP+12, min(BOT-6, h + random.randint(-ROUGH, ROUGH)))
        raw.append(h)

    # Smooth with a simple 3-tap average to remove jaggies
    heights = raw[:]
    for _ in range(3):
        sm = heights[:]
        for i in range(1, len(heights)-1):
            sm[i] = (heights[i-1] + heights[i]*2 + heights[i+1]) // 4
        heights = sm

    # Insert flat landing pad (8 segments wide)
    pad_start = random.randint(4, N_SEGS - 13)
    pad_h     = random.randint(44, 54)
    for i in range(8):
        heights[pad_start+i] = pad_h
    # Smooth transitions into pad edges
    for i in range(1,4):
        if pad_start-i >= 0:
            heights[pad_start-i] = (heights[pad_start-i] + pad_h) // 2
        if pad_start+8+i < len(heights):
            heights[pad_start+8+i] = (heights[pad_start+8+i] + pad_h) // 2

    def terrain_y(x):
        seg = min(x // SEG_W, len(heights)-2)
        t   = (x - seg*SEG_W) / SEG_W
        return int(heights[seg]*(1-t) + heights[seg+1]*t)

    pad_x1 = pad_start * SEG_W
    pad_x2 = (pad_start+7) * SEG_W
    pad_y  = pad_h

    # ── Ship ─────────────────────────────────────────────────────────────
    sx, sy   = 64.0, float(TOP+8)
    vx, vy   = 0.0, 0.0
    angle    = 0.0     # 0=pointing up
    fuel     = FUEL_MAX
    wind_dir = 1 if random.random()>0.5 else -1
    t_start  = time.ticks_ms()
    flame    = False
    ROTATE_S = 3.0
    THRUST_F = 0.08
    MAX_SPD  = 3.5
    DRAG     = 0.995
    MAX_LAND = 0.8

    def pline(d,x0,y0,x1,y1):
        x0,y0,x1,y1=int(x0),int(y0),int(x1),int(y1)
        dx=abs(x1-x0);dy=abs(y1-y0);sx2=1 if x0<x1 else-1;sy2=1 if y0<y1 else-1;e=dx-dy
        for _ in range(60):
            if 0<=x0<W and TOP<=y0<=BOT: d.pixel(x0,y0,1)
            if x0==x1 and y0==y1: break
            e2=2*e
            if e2>-dy: e-=dy; x0+=sx2
            if e2< dx: e+=dx; y0+=sy2

    def draw():
        d=hw.display; d.fill(0)
        spd=math.sqrt(vx**2+vy**2)
        safe = spd<=MAX_LAND
        d.text("F:{} V:{:.1f}{}".format(int(fuel),spd," OK" if safe else " !"), 0, 1)
        # Terrain (draw every 2px for speed)
        prev_ty = terrain_y(0)
        for x in range(1, W):
            ty = terrain_y(x)
            if ty < BOT: d.vline(x, ty, BOT-ty, 1)
            prev_ty = ty
        # Pad markers
        d.hline(pad_x1, pad_y-1, pad_x2-pad_x1, 1)
        d.fill_rect(pad_x1,   pad_y-4, 3, 3, 1)
        d.fill_rect(pad_x2-3, pad_y-4, 3, 3, 1)
        # Ship
        ang_r = math.radians(angle)
        nx=sx+math.sin(ang_r)*6; ny=sy-math.cos(ang_r)*6
        lx=sx+math.sin(ang_r+2.3)*4; ly=sy-math.cos(ang_r+2.3)*4
        rx=sx+math.sin(ang_r-2.3)*4; ry=sy-math.cos(ang_r-2.3)*4
        pline(d,nx,ny,lx,ly); pline(d,nx,ny,rx,ry); pline(d,lx,ly,rx,ry)
        if fuel>0 and flame:
            tx=sx-math.sin(ang_r)*7; ty2=sy+math.cos(ang_r)*7
            if TOP<=int(ty2)<=BOT: d.pixel(int(tx),int(ty2),1)
        d.show()

    while True:
        if hw.btn(hw.btn_menu): return 0
        rot_l = hw.btn(hw.btn_left)  or hw.joy_x()<-500
        rot_r = hw.btn(hw.btn_right) or hw.joy_x()> 500
        thrusting = hw.btn(hw.btn_up) or (-hw.joy_y())>500 or hw.btn(hw.btn_joy)
        if rot_l: angle -= ROTATE_S
        if rot_r: angle += ROTATE_S
        angle %= 360
        flame = False
        if thrusting and fuel>0:
            ang_r = math.radians(angle)
            vx += math.sin(ang_r)*THRUST_F
            vy -= math.cos(ang_r)*THRUST_F
            fuel -= 1; flame = True
        vy += GRAVITY
        vx += WIND_F * wind_dir
        vx *= DRAG; vy *= DRAG
        spd = math.sqrt(vx**2+vy**2)
        if spd>MAX_SPD: vx=vx/spd*MAX_SPD; vy=vy/spd*MAX_SPD
        sx = (sx+vx) % W
        sy += vy
        if sy < TOP+2: sy=float(TOP+2); vy=abs(vy)*0.3
        ty = terrain_y(int(sx))
        if int(sy) >= ty:
            sy=float(ty)
            spd=math.sqrt(vx**2+vy**2)
            upright=(abs(angle)%360)<25 or (abs(angle)%360)>335
            on_pad = pad_x1<=int(sx)<=pad_x2 and abs(ty-pad_y)<3
            draw()
            if on_pad and upright and spd<=MAX_LAND:
                elapsed=time.ticks_diff(time.ticks_ms(),t_start)//1000
                score=int(fuel*10+max(0,300-elapsed*2))
                hw.display.text("LANDED!",28,32); hw.display.text("+{}".format(score),40,44); hw.display.show()
                time.sleep_ms(2500); return score
            else:
                hw.display.text("CRASHED!",20,32); hw.display.show()
                time.sleep_ms(1500); return 0
        draw()
        time.sleep_ms(20)
