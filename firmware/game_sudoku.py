# game_sudoku.py
import gc
gc.collect()   # free memory before allocating anything

import hardware as hw
from settings_ui import show_settings
import time, random

TOP=hw.Y_PLAY; CW=11; CH=11; SEP=2; VIS_ROWS=4

def _cx(c): return 2+c*CW+(c//3)*SEP
def _cy_rel(r,vs): return (r-vs)*CH+((r//3)-(vs//3))*SEP

# ── Puzzles stored as plain strings (no tuples, no list of tuples) ────────────
# Interleaved: puzzle0, solution0, puzzle1, solution1, ...
_PZ=[
"530070000600195000098000060800060003400803001700020006060000280000419005000080079",
"534678912672195348198342567859761423426853791713924856961537284287419635345286179",
"200080300060070084030500209000105408000000000402706000301007040720040060004010003",
"246185379169273584738594219987135426513468792452796138391827645825641967674952831",
"000000907000420180000705026100904000050000040000507009920108000034059000507000000",
"462831957795426183813795426137964285659278341248517369926183574374652918581349762",
"020000000000600003074080000000003002080040010600500000000010780500009000000000040",
"126437598598621473374985126457193682983246715612578934249316857531897264867524391",
"800000000003600000070090200060005030004800012040007600000030900060001050007000008",
"812753649943682175675491283169285734734816952258974361521347896486159527397528418",
"003020600900305001001806400008102900700000008006708200002609500800203009005010300",
"483921657967345821251876493548132976729564138136798245372689514814253769695417382",
]
N_PZ=len(_PZ)//2

def _get_puz(idx): return _PZ[idx*2]
def _get_sol(idx): return _PZ[idx*2+1]

def _valid_place(b,r,c,v):
    for cc in range(9):
        if cc!=c and b[r*9+cc]==v: return False
    for rr in range(9):
        if rr!=r and b[rr*9+c]==v: return False
    br,bc=(r//3)*3,(c//3)*3
    for dr in range(3):
        for dc in range(3):
            if (br+dr!=r or bc+dc!=c) and b[(br+dr)*9+(bc+dc)]==v: return False
    return True

def _find_errors(b):
    errs=set()
    for r in range(9):
        for c in range(9):
            v=b[r*9+c]
            if v and not _valid_place(b,r,c,v): errs.add((r,c))
    return errs

def _is_solved(b): return all(v!=0 for v in b) and not _find_errors(b)

def _draw(d,board,given,cur_r,cur_c,errors,v_scroll,timer_s,done):
    d.fill(0)
    d.text("SUDOKU",0,1); d.text("{:>4}s".format(timer_s),88,1)
    d.text("R:{}/9".format(cur_r+1),48,1)
    for col_box in [3,6]:
        lx=2+col_box*CW+(col_box//3)*SEP-SEP
        d.fill_rect(lx,TOP,SEP,VIS_ROWS*CH+4,1)
    for box_r in [3,6]:
        rel=box_r-v_scroll
        if 0<=rel<=VIS_ROWS:
            vy=TOP+rel*CH-SEP
            if TOP<=vy<TOP+VIS_ROWS*CH: d.fill_rect(0,vy,103+SEP,SEP,1)
    d.rect(1,TOP,103+SEP,VIS_ROWS*CH+2,1)
    for vi in range(VIS_ROWS):
        r=v_scroll+vi
        if r>=9: break
        vy=TOP+_cy_rel(r,v_scroll)
        if vy<TOP: continue
        for c in range(9):
            vx=_cx(c); v=board[r*9+c]
            is_cur=(r==cur_r and c==cur_c); is_err=(r,c) in errors; is_giv=given[r*9+c]
            if is_cur: d.fill_rect(vx,vy,CW,CH,1)
            if v:
                tx=vx+(CW-8)//2; ty=vy+(CH-8)//2; col=0 if is_cur else 1
                d.text(str(v),tx,ty,col)
                if is_err and not is_cur: d.hline(vx,vy+CH-2,CW,1)
                if is_giv and not is_cur and not is_err: d.text(str(v),tx+1,ty,1)
    if v_scroll>0:          d.text("^",118,TOP)
    if v_scroll+VIS_ROWS<9: d.text("v",118,TOP+VIS_ROWS*CH-8)
    if done:
        d.fill_rect(8,26,112,14,0); d.rect(8,26,112,14,1)
        d.text("SOLVED! {:>4}s".format(timer_s),10,30)
    d.show()

def run():
    gc.collect()   # collect again right before settings UI
    cfg=show_settings("SUDOKU",[
        ["Puzzle",     ["Rnd","1","2","3","4","5","6"], 0],
        ["Difficulty", ["Hard","Medium","Easy"],        1],
        ["Timer",      ["Off","On"],                    1],
    ])
    if cfg is None: return 0
    gc.collect()   # collect once more before building board
    puz_i,diff_i,tmr_i=cfg

    idx=random.randrange(N_PZ) if puz_i==0 else min(puz_i-1,N_PZ-1)
    puz_str=_get_puz(idx); sol_str=_get_sol(idx)

    # Use a bytearray for the board (compact, no Python int objects per cell)
    board=bytearray(int(ch) for ch in puz_str)
    given=bytearray(1 if v!=0 else 0 for v in board)

    # Apply difficulty: reveal % of blank cells using pre-stored solution
    pct=[0,12,32][diff_i]
    if pct>0:
        blanks=[i for i in range(81) if not given[i]]
        # Simple shuffle without random.shuffle (avoids list copy overhead)
        for i in range(len(blanks)-1,0,-1):
            j=random.randint(0,i); blanks[i],blanks[j]=blanks[j],blanks[i]
        n_fill=len(blanks)*pct//100
        for i in blanks[:n_fill]:
            board[i]=int(sol_str[i]); given[i]=1

    cur_r=0; cur_c=0
    for i,v in enumerate(board):
        if v==0: cur_r,cur_c=i//9,i%9; break

    v_scroll=0; errors=set(); t_start=time.ticks_ms(); done=False
    pu=pd=pl=pr=pj=pjy=False

    while True:
        if hw.btn(hw.btn_menu): return 0
        now=time.ticks_ms()
        elapsed=time.ticks_diff(now,t_start)//1000 if tmr_i else 0
        cu=hw.btn(hw.btn_up); cd=hw.btn(hw.btn_down)
        cl=hw.btn(hw.btn_left); cr=hw.btn(hw.btn_right)
        jc=hw.btn(hw.btn_joy); jy=-hw.joy_y()
        if cu and not pu:
            cur_r=(cur_r-1)%9
            if cur_r<v_scroll: v_scroll=cur_r
            if cur_r==8: v_scroll=max(0,9-VIS_ROWS)
        if cd and not pd:
            cur_r=(cur_r+1)%9
            if cur_r>=v_scroll+VIS_ROWS: v_scroll=cur_r-VIS_ROWS+1
            if cur_r==0: v_scroll=0
        if cl and not pl: cur_c=(cur_c-1)%9
        if cr and not pr: cur_c=(cur_c+1)%9
        if not given[cur_r*9+cur_c]:
            if jy>700 and not pjy:
                board[cur_r*9+cur_c]=(board[cur_r*9+cur_c]%9)+1
                errors=_find_errors(board)
                if _is_solved(board): done=True
            if jy<-700 and not pjy:
                board[cur_r*9+cur_c]=(board[cur_r*9+cur_c]-1)%10
                errors=_find_errors(board)
            if jc and not pj:
                board[cur_r*9+cur_c]=0; errors=_find_errors(board)
        _draw(hw.display,board,given,cur_r,cur_c,errors,v_scroll,elapsed,done)
        if done: time.sleep_ms(3000); return max(0,10000-elapsed*10)
        pu,pd,pl,pr,pj,pjy=cu,cd,cl,cr,jc,(abs(jy)>700)
        time.sleep_ms(70)
