# mode_screensaver.py
#
# Settings menu + 9 screensavers.
# Also exposes check_idle(last_input_ms) → called from main.py every loop.
#
# Screensavers:
#   0  DVD BOUNCE    – "DVD" box bounces, flips at corners
#   1  BUBBLES       – circles grow, float upward, pop
#   2  STARFIELD     – warp-speed stars from centre
#   3  MATRIX RAIN   – columns of falling random characters
#   4  PLASMA        – sine-wave interference moiré
#   5  FIREWORKS     – particle rocket explosions
#   6  LISSAJOUS     – animated parametric curves
#   7  GAME OF LIFE  – Conway's cellular automaton
#   8  CLOCK         – minimalist uptime clock with sweeping second hand

import hardware as hw
import time, math, random, json

_CFG_FILE  = "screensaver.json"
_DEFAULT_CFG = {"timeout": 1, "saver": 0, "speed": 1}

SAVER_NAMES = [
    "DVD BOUNCE",
    "BUBBLES",
    "STARFIELD",
    "MATRIX RAIN",
    "PLASMA",
    "FIREWORKS",
    "LISSAJOUS",
    "GAME OF LIFE",
    "CLOCK",
]

_TIMEOUT_OPTIONS  = ["30s", "1min", "2min", "5min", "Never"]
_TIMEOUT_MS       = [30000, 60000, 120000, 300000, 0]
_SPEED_OPTIONS    = ["Slow", "Normal", "Fast"]

# ── Config persistence ────────────────────────────────────────────────────────

def _load_cfg():
    try:
        with open(_CFG_FILE) as f:
            d = json.load(f)
        for k,v in _DEFAULT_CFG.items():
            if k not in d: d[k] = v
        return d
    except Exception:
        return dict(_DEFAULT_CFG)

def _save_cfg(cfg):
    try:
        with open(_CFG_FILE,"w") as f: json.dump(cfg,f)
    except Exception: pass

# ── Idle check (called from main.py) ─────────────────────────────────────────

_cfg_cache = None

def _get_cfg():
    global _cfg_cache
    if _cfg_cache is None:
        _cfg_cache = _load_cfg()
    return _cfg_cache

def invalidate_cache():
    global _cfg_cache
    _cfg_cache = None

def check_idle():
    """Call from any loop. Reads hw.last_input_ms() – no argument needed."""
    cfg = _get_cfg()
    ms  = _TIMEOUT_MS[cfg["timeout"]]
    if ms == 0: return
    if time.ticks_diff(time.ticks_ms(), hw.last_input_ms()) >= ms:
        _run_saver(cfg["saver"], cfg["speed"], preview=False)

# ── Helpers ───────────────────────────────────────────────────────────────────

def _any():
    return hw.any_key()

def _exit_check():
    return hw.any_key()

def _line(d, x0,y0,x1,y1):
    x0,y0,x1,y1=int(x0),int(y0),int(x1),int(y1)
    dx=abs(x1-x0);dy=abs(y1-y0);sx=1 if x0<x1 else-1;sy=1 if y0<y1 else-1;e=dx-dy
    for _ in range(300):
        if 0<=x0<128 and 0<=y0<64: d.pixel(x0,y0,1)
        if x0==x1 and y0==y1: break
        e2=2*e
        if e2>-dy: e-=dy;x0+=sx
        if e2< dx: e+=dx;y0+=sy

def _circle(d, cx, cy, r, c=1):
    if r <= 0: return
    x,y,m=0,r,1-r
    while x<=y:
        for px,py in [(cx+x,cy+y),(cx-x,cy+y),(cx+x,cy-y),(cx-x,cy-y),
                      (cx+y,cy+x),(cx-y,cy+x),(cx+y,cy-x),(cx-y,cy-x)]:
            if 0<=px<128 and 0<=py<64: d.pixel(px,py,c)
        if m<0: m+=2*x+3
        else:   m+=2*(x-y)+5; y-=1
        x+=1

# ── Screensaver 0: DVD BOUNCE ─────────────────────────────────────────────────

def _ss_dvd(speed):
    d = hw.display
    SPD = [0.7, 1.2, 2.0][speed]
    W,H = 128,64
    TW,TH = 21,9   # "DVD" text bounding box
    x,y = float(random.randint(0,W-TW)), float(random.randint(0,H-TH))
    vx,vy = SPD, SPD*0.7
    corners = 0; frame=0
    bounce_flash = 0
    while not _exit_check():
        d.fill(0)
        # Bounce
        x+=vx; y+=vy
        bounced=False
        if x<=0:       x=0;      vx=abs(vx); bounced=True
        if x>=W-TW:    x=W-TW;   vx=-abs(vx); bounced=True
        if y<=0:       y=0;      vy=abs(vy); bounced=True
        if y>=H-TH:    y=H-TH;   vy=-abs(vy); bounced=True
        if bounced:
            corners+=1; bounce_flash=4
        # Flash white on bounce
        if bounce_flash>0:
            d.fill_rect(int(x)-1,int(y)-1,TW+2,TH+2,1)
            d.text("DVD",int(x)+1,int(y)+1,0)
            bounce_flash-=1
        else:
            d.rect(int(x),int(y),TW,TH,1)
            d.text("DVD",int(x)+2,int(y)+1)
        # Corner counter
        d.text(str(corners),0,0)
        d.show()
        time.sleep_ms(20)

# ── Screensaver 1: BUBBLES ────────────────────────────────────────────────────

def _ss_bubbles(speed):
    d = hw.display
    SPAWN = [40, 25, 12][speed]
    RISE  = [0.3, 0.6, 1.2][speed]
    # Each bubble: [x, y (float), r, lifetime, wobble_phase]
    bubbles = []
    frame = 0
    while not _exit_check():
        d.fill(0)
        frame+=1
        if frame % SPAWN == 0 and len(bubbles)<20:
            bubbles.append([
                random.randint(8,120),
                float(random.randint(48,63)),
                random.randint(2,10),
                0,
                random.uniform(0, math.pi*2),
            ])
        new_b=[]
        for b in bubbles:
            b[1] -= RISE + random.uniform(0,0.3)
            b[3] += 1
            b[4] += 0.15
            wx = b[0] + math.sin(b[4])*2
            # Shrink slightly as it rises
            r = max(1, b[2] - b[3]//30)
            if b[1]-r < 0:
                # Pop: flash
                for pr in range(b[2]):
                    _circle(d,int(wx),int(b[1]),pr,1)
                continue
            _circle(d,int(wx),int(b[1]),r,1)
            # Highlight
            if r>3: d.pixel(int(wx)-r//2, int(b[1])-r//2, 1)
            if b[1] > -b[2]:
                new_b.append(b)
        bubbles=new_b
        # Rising mist at bottom
        for i in range(0,128,4):
            if random.random()>0.7: d.pixel(i,63,1)
        d.show()
        time.sleep_ms(16)

# ── Screensaver 2: STARFIELD ──────────────────────────────────────────────────

def _ss_starfield(speed):
    d = hw.display
    N    = 60
    SPD  = [0.04, 0.07, 0.13][speed]
    CX,CY= 64.0, 32.0
    # Each star: [x(-1..1), y(-1..1), z(0..1)]
    stars = [[random.uniform(-1,1), random.uniform(-1,1),
              random.uniform(0.01,1)] for _ in range(N)]
    while not _exit_check():
        d.fill(0)
        for s in stars:
            s[2] -= SPD
            if s[2] <= 0: s[0]=random.uniform(-1,1); s[1]=random.uniform(-1,1); s[2]=1.0
            sx = int(CX + s[0]/s[2]*CX)
            sy = int(CY + s[1]/s[2]*CY)
            brightness = int((1-s[2])*3)+1
            if 0<=sx<128 and 0<=sy<64:
                if brightness>=3:
                    d.fill_rect(sx,sy,2,2,1)
                elif brightness==2:
                    d.pixel(sx,sy,1); d.pixel(sx+1,sy,1)
                else:
                    d.pixel(sx,sy,1)
        d.show()
        time.sleep_ms(20)

# ── Screensaver 3: MATRIX RAIN ────────────────────────────────────────────────

def _ss_matrix(speed):
    d = hw.display
    DELAY = [80,45,18][speed]
    COLS  = 16   # 128/8
    # Each column: [y_head, tail_length, active, speed_divisor, tick]
    cols = [[random.randint(0,7), random.randint(3,8),
             random.random()>0.4, random.randint(1,3), 0] for _ in range(COLS)]
    chars = "01アイウエオカキクケコサシスセソ#@!?"
    frame = 0
    while not _exit_check():
        d.fill(0)
        frame+=1
        for ci, col in enumerate(cols):
            yh,tl,active,sdiv,tick = col
            if not active:
                if random.random()>0.96: col[2]=True; col[0]=0
                continue
            col[4]+=1
            if col[4]<sdiv: continue
            col[4]=0
            col[0]+=1
            if col[0]>7+tl:
                col[2]=False; col[0]=0
                col[1]=random.randint(3,8)
                col[3]=random.randint(1,3)
                continue
            # Draw tail
            for ti in range(tl):
                row = yh-ti
                if 0<=row<8:
                    py=row*8
                    brightness = ti==0  # head brighter
                    ch = random.choice(chars)
                    d.text(ch, ci*8, py, 1)
                    if not brightness:
                        # Dim: erase top of char
                        d.fill_rect(ci*8, py, 8, 3, 0)
        d.show()
        time.sleep_ms(DELAY)

# ── Screensaver 4: PLASMA ─────────────────────────────────────────────────────

def _ss_plasma(speed):
    d = hw.display
    STEP = [3,2,1][speed]   # pixel step (lower=finer but slower)
    t    = 0.0
    DT   = [0.06, 0.10, 0.18][speed]
    while not _exit_check():
        d.fill(0)
        for y in range(0,64,STEP):
            for x in range(0,128,STEP):
                v = math.sin(x*0.1+t) + math.sin(y*0.15+t*1.3) + \
                    math.sin((x+y)*0.07+t*0.7) + \
                    math.sin(math.sqrt((x-64)**2+(y-32)**2)*0.09+t*0.5)
                if v > 0.5:
                    d.fill_rect(x,y,STEP,STEP,1)
        t += DT
        d.show()
        time.sleep_ms(8)

# ── Screensaver 5: FIREWORKS ──────────────────────────────────────────────────

def _ss_fireworks(speed):
    d = hw.display
    LAUNCH = [120, 70, 35][speed]
    MAX_P  = 40
    # Rockets: [x,y,vy,active]
    # Particles: [x,y,vx,vy,life,max_life]
    rockets    = []
    particles  = []
    frame      = 0
    while not _exit_check():
        d.fill(0); frame+=1
        # Launch new rocket
        if frame%LAUNCH==0 and len(rockets)<3:
            rockets.append([random.randint(20,108), 63.0, -random.uniform(1.5,3.0), True])
        # Update rockets
        new_r=[]
        for r in rockets:
            r[1]+=r[2]; r[2]+=0.08
            if r[1]<=random.randint(10,35) or r[2]>=0:
                # Explode
                ex,ey=r[0],int(r[1])
                n_parts=random.randint(15,MAX_P)
                for _ in range(n_parts):
                    a=random.uniform(0,math.pi*2)
                    spd=random.uniform(0.5,2.5)
                    life=random.randint(20,40)
                    particles.append([float(ex),float(ey),
                                      math.cos(a)*spd,math.sin(a)*spd,
                                      life,life])
            else:
                d.fill_rect(int(r[0]),int(r[1]),1,3,1)
                new_r.append(r)
        rockets=new_r
        # Update particles
        new_p=[]
        for p in particles:
            p[0]+=p[2]; p[1]+=p[3]; p[3]+=0.07; p[4]-=1
            p[2]*=0.97; p[3]*=0.97
            ratio=p[4]/p[5]
            if 0<int(p[0])<128 and 0<int(p[1])<64:
                if ratio>0.5:   d.fill_rect(int(p[0]),int(p[1]),2,2,1)
                elif ratio>0.2: d.pixel(int(p[0]),int(p[1]),1)
            if p[4]>0: new_p.append(p)
        particles=new_p
        # Sparkle ground
        for i in range(0,128,6):
            if random.random()>0.85: d.pixel(i,63,1)
        d.show()
        time.sleep_ms(20)

# ── Screensaver 6: LISSAJOUS ──────────────────────────────────────────────────

def _ss_lissajous(speed):
    d = hw.display
    DT    = [0.012,0.022,0.04][speed]
    TRAIL = 80
    t     = 0.0
    # Slowly morphing a/b ratio
    configs = [(3,2),(3,4),(5,4),(5,6),(2,3),(4,3)]
    ci      = 0
    morph_t = 0.0
    points  = []
    while not _exit_check():
        a1,b1=configs[ci]; a2,b2=configs[(ci+1)%len(configs)]
        mf=morph_t
        a=a1*(1-mf)+a2*mf; b=b1*(1-mf)+b2*mf
        x=int(60+58*math.sin(a*t+math.pi/4))
        y=int(30+28*math.sin(b*t))
        points.append((x,y))
        if len(points)>TRAIL: points.pop(0)
        d.fill(0)
        for i in range(1,len(points)):
            px0,py0=points[i-1]; px1,py1=points[i]
            # Fade: draw only if not too old
            if i>len(points)-8:
                d.fill_rect(px1,py1,2,2,1)
            elif i>len(points)-25:
                d.pixel(px1,py1,1); d.pixel(px0,py0,1)
            else:
                d.pixel(px1,py1,1)
        # Labels
        d.text("LISSAJOUS",22,1)
        d.show()
        t+=DT; morph_t+=0.0003
        if morph_t>=1.0: morph_t=0.0; ci=(ci+1)%len(configs)
        time.sleep_ms(16)

# ── Screensaver 7: GAME OF LIFE ───────────────────────────────────────────────

def _ss_life(speed):
    d = hw.display
    DELAY=[150,80,30][speed]
    W,H=64,32   # 2×2 pixels per cell → fits 128×64
    # Init with random seed
    grid=bytearray(W*H)
    for i in range(W*H): grid[i]=1 if random.random()>0.65 else 0
    gen=0
    while not _exit_check():
        d.fill(0)
        new=bytearray(W*H)
        for y in range(H):
            for x in range(W):
                n=0
                for dy in[-1,0,1]:
                    for dx in[-1,0,1]:
                        if dy==0 and dx==0: continue
                        nx=(x+dx)%W; ny=(y+dy)%H
                        n+=grid[ny*W+nx]
                c=grid[y*W+x]
                new[y*W+x]=1 if (c and 2<=n<=3) or (not c and n==3) else 0
                if new[y*W+x]:
                    d.fill_rect(x*2,y*2,2,2,1)
        # Check if stagnant → randomise
        alive=sum(new)
        if alive==0 or alive==sum(grid):
            gen+=1
            if gen>3:
                for i in range(W*H): new[i]=1 if random.random()>0.65 else 0
                gen=0
        grid=new
        d.show()
        time.sleep_ms(DELAY)

# ── Screensaver 8: CLOCK ──────────────────────────────────────────────────────

def _ss_clock(speed):
    d=hw.display
    DT=[80,50,25][speed]
    t_start=time.ticks_ms()
    sweep_a=0.0
    SWEEP_SPD=[0.04,0.07,0.12][speed]
    while not _exit_check():
        now=time.ticks_diff(time.ticks_ms(),t_start)//1000
        secs=now%60; mins=(now//60)%60; hrs=(now//3600)%24
        d.fill(0)
        # Big time display
        d.text("{:02d}:{:02d}".format(hrs,mins), 28, 4)
        d.hline(22,14,84,1)
        # Seconds bar
        bar_w=int(secs/59*124)
        d.rect(2,16,124,4,1)
        d.fill_rect(2,16,bar_w,4,1)
        # Sweep line (decorative)
        sweep_a+=SWEEP_SPD
        cx,cy=64,42
        for r in [18,20,22,24]:
            sx=int(cx+math.cos(sweep_a)*r); sy=int(cy+math.sin(sweep_a)*r)
            if 0<=sx<128 and 16<=sy<64: d.pixel(sx,sy,1)
        # Concentric circles
        for r in [10,16,22]:
            _circle(d,cx,cy,r,1)
        # Clock hand
        ex=int(cx+math.cos(sweep_a)*22); ey=int(cy+math.sin(sweep_a)*22)
        _line(d,cx,cy,ex,ey)
        # Tick marks
        for i in range(12):
            a=math.pi*2*i/12
            ix=int(cx+math.cos(a)*22); iy=int(cy+math.sin(a)*22)
            ox=int(cx+math.cos(a)*18); oy=int(cy+math.sin(a)*18)
            _line(d,ox,oy,ix,iy)
        d.text("{:02d}s".format(secs),54,57)
        d.show()
        time.sleep_ms(DT)

# ── Dispatch ─────────────────────────────────────────────────────────────────

_SAVERS = [
    _ss_dvd, _ss_bubbles, _ss_starfield, _ss_matrix,
    _ss_plasma, _ss_fireworks, _ss_lissajous, _ss_life, _ss_clock,
]

def _run_saver(idx, speed, preview=False):
    hw.display.fill(0)
    if preview:
        hw.display.text("PREVIEW",36,1)
        hw.display.text("Any key=stop",14,24)
        hw.display.show()
        time.sleep_ms(800)
    hw.wait_release()
    _SAVERS[idx % len(_SAVERS)](speed)
    hw.wait_release()

# ── Settings + preview menu ───────────────────────────────────────────────────

_ITEMS_Y  = hw.Y_PLAY + 2
_ITEM_H   = 12
_TIP_Y    = 56
_VISIBLE  = 3

def _draw_settings(cfg, sel, scroll):
    d=hw.display; d.fill(0)
    d.text("SCREENSAVER",4,1)
    items=[
        ("Timeout", _TIMEOUT_OPTIONS, cfg["timeout"]),
        ("Saver",   SAVER_NAMES,      cfg["saver"]),
        ("Speed",   _SPEED_OPTIONS,   cfg["speed"]),
    ]
    for i in range(_VISIBLE):
        idx=scroll+i
        if idx>=len(items): break
        name,opts,cur=items[idx]
        y=_ITEMS_Y+i*_ITEM_H
        if idx==sel:
            d.fill_rect(0,y-1,128,10,1)
            d.text(name[:5],2,y,0)
            d.text(opts[cur][:9],44,y,0)
        else:
            d.text(name[:5],2,y)
            d.text(opts[cur][:9],44,y)
    if scroll>0:              d.text("^",120,_ITEMS_Y)
    if scroll+_VISIBLE<3:     d.text("v",120,_ITEMS_Y+(_VISIBLE-1)*_ITEM_H)
    d.hline(0,_TIP_Y-2,128,1)
    d.text("JOY=preview MNU=back",0,_TIP_Y)
    d.show()

def run():
    cfg  = _load_cfg()
    sel  = 0; scroll=0
    pu=pd=pl=pr=pj=pm=False
    items_len=3

    while True:
        _draw_settings(cfg,sel,scroll)
        cu=hw.btn(hw.btn_up); cd=hw.btn(hw.btn_down)
        cl=hw.btn(hw.btn_left); cr=hw.btn(hw.btn_right)
        jc=hw.btn(hw.btn_joy); cm=hw.btn(hw.btn_menu)

        if cu and not pu:
            sel=(sel-1)%items_len
            if sel<scroll: scroll=sel
            if sel==items_len-1: scroll=max(0,items_len-_VISIBLE)
        if cd and not pd:
            sel=(sel+1)%items_len
            if sel>=scroll+_VISIBLE: scroll=sel-_VISIBLE+1
            if sel==0: scroll=0

        # Left/right changes value of selected setting
        if cl and not pl:
            if sel==0: cfg["timeout"]=(cfg["timeout"]-1)%len(_TIMEOUT_OPTIONS); _save_cfg(cfg); invalidate_cache()
            elif sel==1: cfg["saver"]=(cfg["saver"]-1)%len(SAVER_NAMES); _save_cfg(cfg); invalidate_cache()
            elif sel==2: cfg["speed"]=(cfg["speed"]-1)%len(_SPEED_OPTIONS); _save_cfg(cfg); invalidate_cache()
        if cr and not pr:
            if sel==0: cfg["timeout"]=(cfg["timeout"]+1)%len(_TIMEOUT_OPTIONS); _save_cfg(cfg); invalidate_cache()
            elif sel==1: cfg["saver"]=(cfg["saver"]+1)%len(SAVER_NAMES); _save_cfg(cfg); invalidate_cache()
            elif sel==2: cfg["speed"]=(cfg["speed"]+1)%len(_SPEED_OPTIONS); _save_cfg(cfg); invalidate_cache()

        # Joy click = preview currently selected screensaver
        if jc and not pj:
            hw.wait_release()
            _run_saver(cfg["saver"], cfg["speed"], preview=True)

        # Menu = back
        if cm and not pm:
            hw.wait_release(); return

        pu,pd,pl,pr,pj,pm=cu,cd,cl,cr,jc,cm
        time.sleep_ms(50)
