# game_sand.py – input polled every frame, independent of physics timer
import hardware as hw
from settings_ui import show_settings
import time, random

PW=128; PH=48; TOP=hw.Y_PLAY

SHAPES=[
    [[(0,1),(1,1),(2,1),(3,1)],[(1,0),(1,1),(1,2),(1,3)]],
    [[(0,0),(1,0),(0,1),(1,1)]],
    [[(1,0),(0,1),(1,1),(2,1)],[(1,0),(1,1),(2,1),(1,2)],
     [(0,1),(1,1),(2,1),(1,2)],[(1,0),(0,1),(1,1),(1,2)]],
    [[(0,0),(0,1),(1,1),(2,1)],[(1,0),(2,0),(1,1),(1,2)],
     [(0,1),(1,1),(2,1),(2,2)],[(1,0),(1,1),(0,2),(1,2)]],
    [[(2,0),(0,1),(1,1),(2,1)],[(1,0),(1,1),(1,2),(2,2)]],
    [[(1,0),(2,0),(0,1),(1,1)],[(0,0),(0,1),(1,1),(1,2)]],
    [[(0,0),(1,0),(1,1),(2,1)],[(1,0),(0,1),(1,1),(0,2)]],
]

def _pixels(cells,ox,oy,S):
    out=[]
    for dc,dr in cells:
        for py in range(S):
            for px in range(S):
                x=ox+dc*S+px; y=oy+dr*S+py
                if 0<=x<PW and 0<=y<PH: out.append((x,y))
    return out

def _can_move(sand,cells,ox,oy,S,dox,doy):
    """Edge-only check for a single-step move."""
    nox=ox+dox; noy=oy+doy
    for dc,dr in cells:
        x0=nox+dc*S; y0=noy+dr*S
        if x0<0 or x0+S>PW: return False
        if y0+S>PH: return False
        if dox==1:   # right edge
            for py in range(S):
                if 0<=y0+py<PH and sand[(y0+py)*PW+(x0+S-1)]: return False
        elif dox==-1:# left edge
            for py in range(S):
                if 0<=y0+py<PH and sand[(y0+py)*PW+x0]: return False
        if doy==1:   # bottom edge
            yc=y0+S-1
            for px in range(S):
                if 0<=yc<PH and sand[yc*PW+(x0+px)]: return False
    return True

def _can_rot(sand,cells,ox,oy,S):
    for dc,dr in cells:
        for py in range(S):
            for px in range(S):
                x=ox+dc*S+px; y=oy+dr*S+py
                if x<0 or x>=PW or y>=PH: return False
                if y>=0 and sand[y*PW+x]: return False
    return True

def _sand_step(sand,top_row):
    for y in range(max(0,top_row-1),PH-1):
        base=y*PW; nbase=(y+1)*PW
        xs=range(PW) if y%2==0 else range(PW-1,-1,-1)
        for x in xs:
            if sand[base+x]:
                if not sand[nbase+x]:
                    sand[base+x]=0; sand[nbase+x]=1
                    if y<top_row: top_row=y
                else:
                    d1,d2=(1,-1) if random.getrandbits(1) else (-1,1)
                    if 0<=x+d1<PW and not sand[nbase+x+d1]:
                        sand[base+x]=0; sand[nbase+x+d1]=1
                    elif 0<=x+d2<PW and not sand[nbase+x+d2]:
                        sand[base+x]=0; sand[nbase+x+d2]=1
    return top_row

def _clear_rows(sand):
    cleared=0; y=PH-1
    while y>=0:
        if all(sand[y*PW+x] for x in range(PW)):
            for ry in range(y,0,-1):
                for x in range(PW): sand[ry*PW+x]=sand[(ry-1)*PW+x]
            for x in range(PW): sand[x]=0
            cleared+=1
        else: y-=1
    return cleared

def _blit(d,sand,piece_set,top_row):
    buf=d.buffer
    for p in range(2,8):
        b=p*128
        for x in range(128): buf[b+x]=0
    for y in range(max(0,top_row-1),PH):
        ay=y+TOP; page=ay>>3; bit=1<<(ay&7); base=page*128
        row=y*PW
        for x in range(PW):
            if sand[row+x]: buf[base+x]|=bit
    for px2,py2 in piece_set:
        ay=py2+TOP; page=ay>>3; bit=1<<(ay&7)
        buf[page*128+px2]^=bit

def run():
    cfg=show_settings("SAND",[
        ["Scale",  ["4px","6px","8px"],   1],
        ["Speed",  ["Slow","Med","Fast"], 1],
        ["Sand",   ["Slow","Med","Fast"], 1],
    ])
    if cfg is None: return 0
    sc_i,spd_i,sand_i=cfg
    SCALE=[4,6,8][sc_i]
    FALL_DELAY=[700,400,180][spd_i]
    SAND_STEPS=[1,2,4][sand_i]
    # Input delays: horizontal very fast, drop also fast
    MOVE_DELAY=[40,20,10][spd_i]    # ms between held left/right repeats
    DROP_DELAY=[25,150,5][spd_i]    # ms between held down repeats

    sand=bytearray(PW*PH); score=0; level=1; top_row=PH-1; sand_acc=0

    def new_p():
        t=random.randrange(len(SHAPES)); cells=SHAPES[t][0]
        max_c=max(dc for dc,dr in cells)
        ox=(PW-(max_c+1)*SCALE)//2; oy=0
        return t,0,cells,ox,oy

    p_type,p_rot,cells,ox,oy=new_p(); nxt=random.randrange(len(SHAPES))
    t_fall=time.ticks_ms(); t_lr=time.ticks_ms(); t_dn=time.ticks_ms()
    prev_up=prev_jc=False

    while True:
        now=time.ticks_ms()
        if hw.btn(hw.btn_menu): return score

        jx=-hw.joy_x()
        # ── Horizontal movement: very fast repeat ────────────────────────
        if time.ticks_diff(now,t_lr)>MOVE_DELAY:
            if hw.btn(hw.btn_left) or jx<-400:
                if _can_move(sand,cells,ox,oy,SCALE,-1,0): ox-=1
                t_lr=now
            elif hw.btn(hw.btn_right) or jx>400:
                if _can_move(sand,cells,ox,oy,SCALE,1,0): ox+=1
                t_lr=now

        # ── Fast drop ────────────────────────────────────────────────────
        if time.ticks_diff(now,t_dn)>DROP_DELAY:
            if hw.btn(hw.btn_down) or (-hw.joy_y())>400:
                if _can_move(sand,cells,ox,oy,SCALE,0,1): oy+=1
                t_dn=now

        # ── Rotate ───────────────────────────────────────────────────────
        cu=hw.btn(hw.btn_up); cj=hw.btn(hw.btn_joy)
        if (cu and not prev_up) or (cj and not prev_jc):
            rots=SHAPES[p_type]; nr=(p_rot+1)%len(rots)
            if _can_rot(sand,rots[nr],ox,oy,SCALE): p_rot=nr; cells=rots[p_rot]
        prev_up=cu; prev_jc=cj

        # ── Gravity ──────────────────────────────────────────────────────
        if time.ticks_diff(now,t_fall)>FALL_DELAY:
            if _can_move(sand,cells,ox,oy,SCALE,0,1):
                oy+=1
            else:
                pix=_pixels(cells,ox,oy,SCALE); pix_set=set(pix)
                for flash in range(6):
                    _blit(d:=hw.display, sand, pix_set if flash%2==0 else set(), top_row)
                    d.fill_rect(0,0,128,16,0)
                    d.text("SAND {:>4} L:{}".format(score,level),0,1)
                    d.show(); time.sleep_ms(45)
                for px2,py2 in pix:
                    if 0<=py2<PH: sand[py2*PW+px2]=1
                    if py2<top_row: top_row=py2
                for _ in range(20): top_row=_sand_step(sand,top_row)
                cl=_clear_rows(sand); score+=cl*100*level+8; level=score//250+1
                p_type,p_rot,cells,ox,oy=new_p(); nxt=random.randrange(len(SHAPES))
                if not _can_rot(sand,cells,ox,oy,SCALE): return score
                top_row=max(0,top_row-SCALE*2)
            t_fall=now

        # ── Sand physics ─────────────────────────────────────────────────
        sand_acc+=1
        if sand_acc>=max(1,5-SAND_STEPS):
            top_row=_sand_step(sand,top_row)
            cl=_clear_rows(sand)
            if cl: score+=cl*30
            sand_acc=0

        pix_set=set(_pixels(cells,ox,oy,SCALE))
        _blit(hw.display,sand,pix_set,top_row)
        hw.display.fill_rect(0,0,128,16,0)
        hw.display.text("SAND {:>4} L:{}".format(score,level),0,1)
        hw.display.show()
        time.sleep_ms(10)
