# game_pacman.py – smooth sub-pixel movement, BFS ghosts
import hardware as hw
from settings_ui import show_settings
import time, random

TW=8; TH=8; COLS=16; ROWS=12
TOP=hw.Y_PLAY; VIS_ROWS=6
W=1; D=2; P=3; E=0; H=4

MAZE_T=[
    [W,W,W,W,W,W,W,W,W,W,W,W,W,W,W,W],
    [W,P,D,D,D,W,D,D,D,D,W,D,D,D,P,W],
    [W,D,W,W,D,W,D,W,W,D,W,D,W,W,D,W],
    [W,D,W,E,D,D,D,D,D,D,D,D,E,W,D,W],
    [W,D,W,W,D,W,W,W,W,W,W,D,W,W,D,W],
    [W,D,D,D,D,D,D,D,D,D,D,D,D,D,D,W],
    [W,D,W,W,D,W,H,H,H,H,W,D,W,W,D,W],
    [W,D,W,E,D,W,H,H,H,H,W,D,E,W,D,W],
    [W,D,W,W,D,W,W,E,E,W,W,D,W,W,D,W],
    [W,D,D,D,D,D,D,D,D,D,D,D,D,D,D,W],
    [W,P,W,W,D,W,D,D,D,D,W,D,W,W,P,W],
    [W,W,W,W,W,W,W,W,W,W,W,W,W,W,W,W],
]
TOTAL_DOTS=sum(1 for row in MAZE_T for c in row if c in(D,P))

def _maze_copy(): return [[c for c in row] for row in MAZE_T]
def _can(m,r,c): return 0<=r<ROWS and 0<=c<COLS and m[r][c]!=W

def _bfs(maze,sr,sc,tr,tc):
    if sr==tr and sc==tc: return (0,0)
    visited=bytearray(ROWS*COLS); visited[sr*COLS+sc]=1
    queue=[(sr,sc,None)]; head=0
    DIRS=[(0,1),(0,-1),(1,0),(-1,0)]
    while head<len(queue):
        r,c,fs=queue[head]; head+=1
        for dr,dc in DIRS:
            nr,nc=r+dr,c+dc
            if 0<=nr<ROWS and 0<=nc<COLS and not visited[nr*COLS+nc] and _can(maze,nr,nc):
                step=fs if fs is not None else (dr,dc)
                if nr==tr and nc==tc: return step
                visited[nr*COLS+nc]=1; queue.append((nr,nc,step))
    # No path found – pick any valid direction
    for dr,dc in DIRS:
        if _can(maze,sr+dr,sc+dc): return (dr,dc)
    return (0,0)

def _draw_pm(d, px, py, cam, mouth, direction):
    """px,py are float pixel coords (already in display space)."""
    x=int(px); y=int(py)
    if y<TOP or y+TH>TOP+VIS_ROWS*TH: return
    d.fill_rect(x+1,y,TW-2,TH,1); d.fill_rect(x,y+1,TW,TH-2,1)
    if mouth:
        dc,dr=direction
        if   dc== 1: d.fill_rect(x+4,y+3,4,2,0)
        elif dc==-1: d.fill_rect(x,  y+3,4,2,0)
        elif dr==-1: d.fill_rect(x+3,y,  2,4,0)
        elif dr== 1: d.fill_rect(x+3,y+4,2,4,0)

def _draw_ghost(d, px, py, cam, scared):
    x=int(px); y=int(py)
    if y<TOP or y+TH>TOP+VIS_ROWS*TH: return
    if scared:
        d.fill_rect(x+1,y+2,TW-2,TH-2,1); d.hline(x+1,y+2,TW-2,1)
        d.fill_rect(x+2,y+3,2,2,0); d.fill_rect(x+5,y+3,2,2,0)
    else:
        d.fill_rect(x+1,y,TW-2,TH,1); d.fill_rect(x,y+2,TW,TH-2,1)
        d.pixel(x+1,y+TH-1,0); d.pixel(x+3,y+TH-1,0); d.pixel(x+5,y+TH-1,0)
        d.fill_rect(x+1,y+2,2,2,0); d.fill_rect(x+4,y+2,2,2,0)

def run():
    cfg=show_settings("PACMAN",[
        ["Speed",  ["Slow","Med","Fast"],     1],
        ["Ghosts", ["0","1","2"],             1],
        ["Scared", ["Short","Long","Longer"], 1],
        ["Lives",  ["1","3","5"],             1],
    ])
    if cfg is None: return 0
    spd_i,gh_i,sc_i,lv_i=cfg

    # Sub-pixel movement: each cell = TW pixels, step per tick
    STEPS_PER_CELL = [4,3,2][spd_i]    # ticks to cross one cell
    PX_STEP_PM     = TW / STEPS_PER_CELL
    GHOST_STEP     = TW / (STEPS_PER_CELL+1)   # ghosts slightly slower
    N_GHOSTS=[0,1,2][gh_i]; SCARE_DUR=[3000,6000,10000][sc_i]; lives=[1,3,5][lv_i]

    maze=_maze_copy(); score=0; dots=TOTAL_DOTS

    # Pacman: cell position + float pixel position + queued direction
    pr,pc=9,7; p_dir=(1,0); p_next=(1,0)
    # Pixel coords: top-left of pacman sprite
    ppx=float(pc*TW); ppy=float((pr-0)*TH)  # relative to maze top
    # Target pixel coords
    p_tx=ppx; p_ty=ppy
    mouth=True; mouth_tick=0

    # Ghosts: [cell_r, cell_c, px, py, scared_until, offset, moving]
    gh_spawns=[(7,6),(7,9)]
    ghosts=[]
    for i in range(min(N_GHOSTS,2)):
        gr,gc=gh_spawns[i]
        ghosts.append([gr, gc, float(gc*TW), float(gr*TH), 0, i])

    DIRS=[(0,1),(0,-1),(1,0),(-1,0)]
    gh_move_acc=[0.0]*2   # accumulated pixels toward next cell

    def respawn():
        nonlocal pr,pc,p_dir,p_next,ppx,ppy,p_tx,p_ty
        pr,pc=9,7; p_dir=(1,0); p_next=(1,0)
        ppx=float(pc*TW); ppy=float(pr*TH)
        p_tx=ppx; p_ty=ppy

    cam=max(0,min(ROWS-VIS_ROWS,pr-VIS_ROWS//2))

    while True:
        now=time.ticks_ms()
        if hw.btn(hw.btn_menu): return score

        # Input
        jx=-hw.joy_x(); jy=-hw.joy_y()
        if hw.btn(hw.btn_left) or jx<-500:  p_next=(-1, 0) if (1,0)!=(-1,0) else p_next
        if hw.btn(hw.btn_right)or jx> 500:  p_next=( 1, 0)
        if hw.btn(hw.btn_up)   or jy<-500:  p_next=( 0,-1)
        if hw.btn(hw.btn_down) or jy> 500:  p_next=( 0, 1)
        if hw.btn(hw.btn_left) or jx<-500:  p_next=(-1, 0)

        # ── Move Pacman smoothly ──────────────────────────────────────────
        # Check if we've reached the centre of current cell
        at_cx = abs(ppx - p_tx) < 0.5
        at_cy = abs(ppy - p_ty) < 0.5

        if at_cx and at_cy:
            # Snap to cell centre
            ppx=p_tx; ppy=p_ty
            # Try queued direction first
            dc,dr=p_next
            nr,nc=pr+dr,pc+dc
            if _can(maze,nr,nc):
                p_dir=p_next; pr,pc=nr,nc
                p_tx=float(pc*TW); p_ty=float(pr*TH)
            else:
                # Try current direction
                dc,dr=p_dir; nr,nc=pr+dr,pc+dc
                if _can(maze,nr,nc):
                    pr,pc=nr,nc; p_tx=float(pc*TW); p_ty=float(pr*TH)
            # Eat dot
            cell=maze[pr][pc]
            if cell==D:  maze[pr][pc]=E; score+=10; dots-=1
            elif cell==P:
                maze[pr][pc]=E; score+=50; dots-=1
                ut=time.ticks_add(now,SCARE_DUR)
                for g in ghosts: g[4]=ut
            # Tunnel wrap
            if pc<=0:     pc=COLS-1; p_tx=float(pc*TW); ppx=p_tx
            if pc>=COLS-1:pc=0;      p_tx=float(pc*TW); ppx=p_tx
            mouth_tick+=1
            if mouth_tick>=STEPS_PER_CELL//2: mouth=not mouth; mouth_tick=0
        else:
            # Move toward target
            if abs(ppx-p_tx)>0.1: ppx+=PX_STEP_PM*(1 if p_tx>ppx else -1)
            if abs(ppy-p_ty)>0.1: ppy+=PX_STEP_PM*(1 if p_ty>ppy else -1)

        cam=max(0,min(ROWS-VIS_ROWS,pr-VIS_ROWS//2))

        # ── Move Ghosts smoothly ──────────────────────────────────────────
        for i,g in enumerate(ghosts):
            gr,gc,gpx,gpy,su,offset=g
            scared=time.ticks_diff(now,su)<0

            # Check if ghost has reached cell centre
            tgx=float(gc*TW); tgy=float(gr*TH)
            at_c=abs(gpx-tgx)<GHOST_STEP+0.5 and abs(gpy-tgy)<GHOST_STEP+0.5

            if at_c:
                gpx=tgx; gpy=tgy
                # Decide next cell
                if scared:
                    corners=[(1,1),(1,14),(10,1),(10,14)]
                    best_c=max(corners,key=lambda c2:(c2[0]-pr)**2+(c2[1]-pc)**2)
                    dr,dc=_bfs(maze,gr,gc,best_c[0],best_c[1])
                else:
                    if offset==0: tr,tc=pr,pc
                    else:
                        pdc,pdr=p_dir
                        tr=max(0,min(ROWS-1,pr+pdr*3)); tc=max(0,min(COLS-1,pc+pdc*3))
                    dr,dc=_bfs(maze,gr,gc,tr,tc)
                nr,nc=gr+dr,gc+dc
                if _can(maze,nr,nc): g[0]=nr; g[1]=nc
            else:
                # Move toward target cell centre
                tgx2=float(g[1]*TW); tgy2=float(g[0]*TH)
                if abs(gpx-tgx2)>0.1: gpx+=GHOST_STEP*(1 if tgx2>gpx else -1)
                if abs(gpy-tgy2)>0.1: gpy+=GHOST_STEP*(1 if tgy2>gpy else -1)
            g[2]=gpx; g[3]=gpy

        # ── Collisions ───────────────────────────────────────────────────
        for i,g in enumerate(ghosts):
            gdist=abs(ppx-g[2])+abs(ppy-g[3])
            if gdist<TW-2:
                if time.ticks_diff(now,g[4])<0:
                    score+=200; g[0],g[1]=gh_spawns[i]; g[2]=float(gh_spawns[i][1]*TW); g[3]=float(gh_spawns[i][0]*TH); g[4]=0
                else:
                    lives-=1
                    if lives<=0: return score
                    respawn(); time.sleep_ms(600)

        if dots<=0:
            score+=lives*500; hw.oled_msg("YOU WIN!","Score:{}".format(score))
            time.sleep_ms(2000); return score

        # ── Draw ─────────────────────────────────────────────────────────
        d=hw.display; d.fill(0)
        d.text("PAC {:>4} L:{}".format(score,lives),0,1)
        # Tiles
        for r in range(ROWS):
            if not(cam<=r<cam+VIS_ROWS): continue
            for c in range(COLS):
                cell=maze[r][c]
                x=c*TW; y=TOP+(r-cam)*TH
                if cell==W: d.fill_rect(x,y,TW,TH,1)
                elif cell==D: d.fill_rect(x+3,y+3,2,2,1)
                elif cell==P: d.fill_rect(x+2,y+2,4,4,1)
        # Pacman (pixel coords relative to cam)
        screen_ppy=TOP+ppy-cam*TH
        _draw_pm(d,ppx,screen_ppy,cam,mouth,p_dir)
        # Ghosts
        for g in ghosts:
            screen_gpy=TOP+g[3]-cam*TH
            _draw_ghost(d,g[2],screen_gpy,cam,time.ticks_diff(now,g[4])<0)
        d.show()
        time.sleep_ms(16)
