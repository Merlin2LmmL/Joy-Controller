# game_breakout.py
import hardware as hw
from settings_ui import show_settings
import time, random

TOP=hw.Y_PLAY; BOT=63
BPR=10; BW=11; BH=4; BGAP=2
BMAR=(128-BPR*(BW+BGAP)+BGAP)//2

LEVELS=[(2,0),(3,1),(4,2),(4,3),(5,4)]

def _build_bricks(n_rows,pattern):
    bricks=[]
    for row in range(n_rows):
        for col in range(BPR):
            skip=False
            if pattern==1: skip=(row+col)%2==1
            elif pattern==2:
                cx=BPR//2; cr=n_rows//2
                skip=(abs(col-cx)+abs(row-cr))>max(cx,cr)
            elif pattern==3: skip=(col+row*2)%4==0
            elif pattern==4: skip=not((abs(col-4.5)<col/3+1) or (abs(col-4.5)<(n_rows-1-row)/3+1))
            if skip: continue
            x=BMAR+col*(BW+BGAP); y=TOP+4+row*(BH+2); hp=n_rows-row
            bricks.append([x,y,True,hp])
    return bricks

def _draw_bricks(d,bricks):
    for b in bricks:
        if not b[2]: continue
        hp=b[3]
        d.rect(b[0],b[1],BW,BH,1)
        if hp>=3: d.fill_rect(b[0]+1,b[1]+1,BW-2,BH-2,1)
        elif hp==2: d.fill_rect(b[0]+2,b[1]+1,BW-4,BH-2,1)

def run():
    cfg=show_settings("BREAKOUT",[
        ["Start",  ["Lv1","Lv2","Lv3","Lv4","Lv5"],0],
        ["Ball",   ["Slow","Med","Fast"],           1],
        ["Paddle", ["Small","Med","Large"],         1],
        ["Lives",  ["1","3","5"],                   1],
    ])
    if cfg is None: return 0
    start_i,ball_i,pad_i,live_i=cfg

    BASE_SPD=[1.4,2.0,2.9][ball_i]; PAD_W=[14,20,30][pad_i]; lives=[1,3,5][live_i]
    score=0; level=start_i

    while level<len(LEVELS) and lives>0:
        n_rows,pattern=LEVELS[level]
        bricks=_build_bricks(n_rows,pattern)
        spd=BASE_SPD*(1.0+level*0.12)
        pad_x=float(64-PAD_W//2)
        PY=BOT-5; PH=3

        # Ball starts above paddle
        bx=64.0; by=float(PY-4)
        bvx=spd*(1 if random.random()>0.5 else -1); bvy=-abs(spd*0.85)
        launched=False; level_done=False
        prev_by=by   # track previous Y for proper face detection

        while True:
            if hw.btn(hw.btn_menu): return score

            # Paddle
            jv=-hw.joy_x()
            if abs(jv)>200: pad_x+=jv/300
            if hw.btn(hw.btn_left):  pad_x-=3.0
            if hw.btn(hw.btn_right): pad_x+=3.0
            pad_x=max(0,min(128-PAD_W,pad_x))

            if not launched and (hw.btn(hw.btn_up) or hw.btn(hw.btn_joy)):
                launched=True

            prev_by=by
            if launched: bx+=bvx; by+=bvy
            else:        bx=pad_x+PAD_W//2

            # Walls
            if bx<2:    bx=2;   bvx=abs(bvx)
            if bx>125:  bx=125; bvx=-abs(bvx)
            if by<TOP+2: by=TOP+2; bvy=abs(bvy)

            # Lost
            if by>66:
                lives-=1; launched=False
                bx=pad_x+PAD_W//2; by=float(PY-4)
                bvx=spd*(1 if random.random()>0.5 else -1); bvy=-abs(spd*0.85)
                if lives<=0: break
                time.sleep_ms(400)
                continue

            ibx=int(bx); iby=int(by)

            # ── Paddle collision: only from above ────────────────────────
            # Ball must be moving downward (bvy>0) and cross the paddle top
            if bvy>0 and prev_by<=PY and iby>=PY:
                if pad_x-1<=bx<=pad_x+PAD_W+1:
                    by=float(PY-1)   # push ball above paddle surface
                    bvy=-abs(bvy)
                    rel=(bx-pad_x-PAD_W/2)/(PAD_W/2)
                    bvx=rel*spd*1.6
                    if abs(bvx)<0.5: bvx=0.5*(1 if bvx>=0 else -1)
                    bvx=max(-spd*2.0,min(spd*2.0,bvx))

            # ── Brick collisions ─────────────────────────────────────────
            for b in bricks:
                if not b[2]: continue
                bkx,bky=b[0],b[1]
                # Quick bounding check first
                if not(bkx-3<=ibx<=bkx+BW+3 and bky-3<=iby<=bky+BH+3): continue
                # Which face did ball approach from?
                # Use previous position to determine approach direction
                from_top    = prev_by<=bky   and iby>=bky   and bkx-1<=ibx<=bkx+BW+1
                from_bottom = prev_by>=bky+BH and iby<=bky+BH and bkx-1<=ibx<=bkx+BW+1
                from_left   = bx-bvx>=bkx+BW  and ibx<=bkx+BW
                from_right  = bx-bvx<=bkx      and ibx>=bkx
                b[3]-=1
                if b[3]<=0: b[2]=False; score+=10*(level+1)
                else:        score+=3*(level+1)
                if from_top or from_bottom:
                    bvy=-bvy
                elif from_left or from_right:
                    bvx=-bvx
                else:
                    # fallback: reflect based on closest face
                    if min(abs(ibx-bkx),abs(ibx-(bkx+BW)))<min(abs(iby-bky),abs(iby-(bky+BH))):
                        bvx=-bvx
                    else:
                        bvy=-bvy
                break

            if all(not b[2] for b in bricks):
                score+=lives*100*(level+1)
                hw.display.fill(0)
                hw.display.text("LEVEL {}!".format(level+1),24,1)
                hw.display.text("Score: {}".format(score),20,28)
                hw.display.text("Next level..." if level+1<len(LEVELS) else "YOU WIN!",8,44)
                hw.display.show(); time.sleep_ms(2000)
                level_done=True; break

            d=hw.display; d.fill(0)
            d.text("Lv{} {:>4} L:{}".format(level+1,score,lives),0,1)
            _draw_bricks(d,bricks)
            d.fill_rect(int(pad_x),PY,PAD_W,PH,1)
            d.fill_rect(ibx-1,iby-1,3,3,1)   # 3×3 ball
            if not launched: d.text("UP=launch",22,34)
            d.show()
            time.sleep_ms(12)

        if level_done: level+=1
        else: break

    return score
