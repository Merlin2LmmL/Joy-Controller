# game_chess.py
import hardware as hw
from settings_ui import show_settings
import time, random

TOP=hw.Y_PLAY; CS=16; VIS=3; BX=0

W_BMP={'P':[0x0000,0x03C0,0x07E0,0x07E0,0x03C0,0x07E0,0x0FF0,0x0FF0,0x07E0,0x1FF8,0x1FF8,0x3FFC,0x3FFC,0x0000,0x0000,0x0000],
       'N':[0x01C0,0x03C0,0x07C0,0x0FC0,0x3FE0,0x3FF0,0x1FF0,0x1FE0,0x3FE0,0x3FF0,0x7FF8,0x7FF8,0x3FF0,0x0000,0x0000,0x0000],
       'B':[0x0180,0x03C0,0x07E0,0x07E0,0x0FF0,0x1FF8,0x1FF8,0x0FF0,0x1FF8,0x3FFC,0x3FFC,0x3FFC,0x1FF8,0x0000,0x0000,0x0000],
       'R':[0x6DB6,0x7FFE,0x3FFC,0x1FF8,0x1FF8,0x1FF8,0x1FF8,0x3FFC,0x7FFE,0x7FFE,0x7FFE,0x7FFE,0x0000,0x0000,0x0000,0x0000],
       'Q':[0x5554,0x7FFE,0x3FFC,0x1FF8,0x0FF0,0x1FF8,0x1FF8,0x3FFC,0x3FFC,0x7FFE,0x3FFC,0x1FF8,0x0000,0x0000,0x0000,0x0000],
       'K':[0x03C0,0x0FF0,0x03C0,0x3FFC,0x1FF8,0x0FF0,0x0FF0,0x0FF0,0x1FF8,0x3FFC,0x3FFC,0x1FF8,0x0000,0x0000,0x0000,0x0000]}
B_BMP={'P':[0x0000,0x03C0,0x0660,0x0660,0x0240,0x07E0,0x0810,0x0810,0x07E0,0x1008,0x1008,0x37EC,0x3FFC,0x0000,0x0000,0x0000],
       'N':[0x01C0,0x0220,0x0440,0x0840,0x2020,0x2010,0x1010,0x1020,0x2020,0x2010,0x4008,0x4008,0x3FF0,0x0000,0x0000,0x0000],
       'B':[0x0180,0x0240,0x0420,0x0420,0x0810,0x1008,0x1008,0x0810,0x1008,0x2004,0x2004,0x2004,0x1FF8,0x0000,0x0000,0x0000],
       'R':[0x6DB6,0x4002,0x2004,0x1008,0x1008,0x1008,0x1008,0x2004,0x4002,0x4002,0x4002,0x7FFE,0x0000,0x0000,0x0000,0x0000],
       'Q':[0x5554,0x4002,0x2004,0x1008,0x0810,0x1008,0x1008,0x2004,0x2004,0x4002,0x2004,0x1FF8,0x0000,0x0000,0x0000,0x0000],
       'K':[0x03C0,0x0C30,0x03C0,0x3004,0x1008,0x0810,0x0810,0x0810,0x1008,0x2004,0x2004,0x1FF8,0x0000,0x0000,0x0000,0x0000]}

def _draw_piece(d,piece,bx,by,dark):
    if dark: d.fill_rect(bx,by,CS,CS,1)
    if piece is None: return
    white=piece.isupper()
    bm=W_BMP[piece.upper()] if white else B_BMP[piece.upper()]
    for r in range(16):
        row=bm[r]
        for c in range(16):
            if (row>>(15-c))&1:
                d.pixel(bx+c,by+r,0 if dark else 1)

def _overlay(d,bx,by,dark,s):
    col=0 if dark else 1
    if s=='cur':  d.rect(bx,by,CS,CS,col); d.rect(bx+1,by+1,CS-2,CS-2,col)
    elif s=='sel': d.rect(bx+2,by+2,CS-4,CS-4,col)
    elif s=='hint':d.fill_rect(bx+CS//2-2,by+CS//2-2,5,5,col)

def _sq(r,c): return r*8+c
def _iw(p): return p is not None and p.isupper()
def _fr(p,w): return _iw(p) if w else (p is not None and p.islower())
def _en(p,w): return (p is not None and p.islower()) if w else _iw(p)

def _new_board():
    b=[None]*64; order=['R','N','B','Q','K','B','N','R']
    for c in range(8): b[_sq(7,c)]=order[c]; b[_sq(0,c)]=order[c].lower()
    for c in range(8): b[_sq(6,c)]='P'; b[_sq(1,c)]='p'
    return b

def _slide(b,r,c,dirs,w,mv):
    for dr,dc in dirs:
        nr,nc=r+dr,c+dc
        while 0<=nr<8 and 0<=nc<8:
            p=b[_sq(nr,nc)]
            if _fr(p,w): break
            mv.append((_sq(r,c),_sq(nr,nc),0))
            if _en(p,w): break
            nr+=dr; nc+=dc

def _pawn(b,r,c,w,ep,mv):
    dd=-1 if w else 1; st=6 if w else 1; nr=r+dd
    if 0<=nr<8 and b[_sq(nr,c)] is None:
        mv.append((_sq(r,c),_sq(nr,c),4 if(w and nr==0)or(not w and nr==7)else 0))
        if r==st and b[_sq(nr+dd,c)] is None: mv.append((_sq(r,c),_sq(nr+dd,c),0))
    for dc in[-1,1]:
        nc=c+dc
        if 0<=nc<8 and 0<=nr<8:
            if _en(b[_sq(nr,nc)],w): mv.append((_sq(r,c),_sq(nr,nc),4 if(w and nr==0)or(not w and nr==7)else 0))
            if ep is not None and ep==_sq(nr,nc): mv.append((_sq(r,c),_sq(nr,nc),3))

def _pseudo_moves(b,w,ep):
    """Generate pseudo-legal moves (may leave own king in check)."""
    mv=[]; KN=[(2,1),(2,-1),(-2,1),(-2,-1),(1,2),(1,-2),(-1,2),(-1,-2)]
    RD=[(0,1),(0,-1),(1,0),(-1,0)]; BD=[(1,1),(1,-1),(-1,1),(-1,-1)]
    for r in range(8):
        for c in range(8):
            p=b[_sq(r,c)]
            if p is None or _iw(p)!=w: continue
            pt=p.upper()
            if pt=='P': _pawn(b,r,c,w,ep,mv)
            elif pt=='N':
                for dr,dc in KN:
                    nr,nc=r+dr,c+dc
                    if 0<=nr<8 and 0<=nc<8 and not _fr(b[_sq(nr,nc)],w): mv.append((_sq(r,c),_sq(nr,nc),0))
            elif pt=='B': _slide(b,r,c,BD,w,mv)
            elif pt=='R': _slide(b,r,c,RD,w,mv)
            elif pt=='Q': _slide(b,r,c,RD+BD,w,mv)
            elif pt=='K':
                for dr,dc in RD+BD:
                    nr,nc=r+dr,c+dc
                    if 0<=nr<8 and 0<=nc<8 and not _fr(b[_sq(nr,nc)],w): mv.append((_sq(r,c),_sq(nr,nc),0))
    return mv

def in_check(b,w):
    king='K' if w else 'k'
    ksq=next((i for i,p in enumerate(b) if p==king),None)
    if ksq is None: return True   # king missing = in check (should not happen)
    return any(mv[1]==ksq for mv in _pseudo_moves(b,not w,None))

def apply_move(b,mv):
    fr,to,sp=mv; piece=b[fr]
    if sp==3:   # en passant: captured pawn is NOT at 'to'
        cap_sq=to+(8 if piece=='P' else -8)
        cap_piece=b[cap_sq]; b[cap_sq]=None
    else:
        cap_sq=to; cap_piece=b[to]
    b[fr]=None
    if sp==4: piece='Q' if piece.isupper() else 'q'
    b[to]=piece
    ep=((fr+to)//2) if piece in('P','p') and abs(fr-to)==16 else None
    return (cap_piece,cap_sq),ep

def undo_move(b,mv,cap):
    fr,to,sp=mv; cap_piece,cap_sq=cap
    piece=b[to]
    if sp==4: piece='P' if piece.isupper() else 'p'
    b[fr]=piece; b[to]=None if sp==3 else cap_piece
    if sp==3: b[cap_sq]=cap_piece

def legal_moves(b,w,ep):
    """Only moves that don't leave own king in check."""
    result=[]
    for mv in _pseudo_moves(b,w,ep):
        cap,nep=apply_move(b,mv)
        ok=not in_check(b,w)
        undo_move(b,mv,cap)
        if ok: result.append(mv)
    return result

VALS={'P':100,'N':300,'B':320,'R':500,'Q':900,'K':20000}
# Piece-square tables for positional variety (prevents repetition)
_PST_P=[0,0,0,0,0,0,0,0,50,50,50,50,50,50,50,50,10,10,20,30,30,20,10,10,
        5,5,10,25,25,10,5,5,0,0,0,20,20,0,0,0,5,-5,-10,0,0,-10,-5,5,
        5,10,10,-20,-20,10,10,5,0,0,0,0,0,0,0,0]

def evaluate(b):
    s=0
    for i,p in enumerate(b):
        if p is None: continue
        v=VALS[p.upper()]
        if p.isupper():
            if p=='P' and i<64: v+=_PST_P[i]//3
            s+=v
        else:
            r,c=i//8,i%8
            if p=='p': v+=_PST_P[(7-r)*8+c]//3
            s-=v
    return s

def negamax(b,depth,a,be,w,ep):
    if depth==0: return evaluate(b)*(1 if w else -1)
    mvs=legal_moves(b,w,ep)   # only legal moves in search too
    if not mvs:
        return (-9000 if in_check(b,w) else 0)*(1 if w else 1)
    for mv in mvs:
        cap,nep=apply_move(b,mv)
        sc=-negamax(b,depth-1,-be,-a,not w,nep)
        undo_move(b,mv,cap)
        if sc>a: a=sc
        if a>=be: break
    return a

def find_best(b,depth,w,ep):
    bm=None; bs=-99999
    for mv in legal_moves(b,w,ep):
        cap,nep=apply_move(b,mv)
        sc=-negamax(b,depth-1,-99999,99999,not w,nep)
        undo_move(b,mv,cap)
        # Small noise to break ties and prevent repetition
        sc+=random.randint(-3,3)
        if sc>bs: bs=sc; bm=mv
    return bm

MVALS={'P':1,'N':3,'B':3,'R':5,'Q':9,'K':0}
def _mat(b,w): return sum(MVALS[p.upper()] for p in b if p and _iw(p)==w and p.upper()!='K')

def _draw(d,board,cur_r,cur_c,v_cam,sel_sq,hints,wt,status,show_hints):
    d.fill(0)
    wm=_mat(board,True); bm=_mat(board,False)
    chk=" CHK!" if in_check(board,wt) else ""
    d.text(("WHITE" if wt else "BLACK")+" W:{} B:{}{}".format(wm,bm,chk),0,1)
    if status: d.text(status[:14],0,9)
    for vi in range(VIS):
        r=v_cam+vi
        if r>7: break
        by2=TOP+vi*CS
        for c in range(8):
            bx2=BX+c*CS; dark=(r+c)%2==1
            _draw_piece(d,board[_sq(r,c)],bx2,by2,dark)
            if r==cur_r and c==cur_c:       _overlay(d,bx2,by2,dark,'cur')
            if sel_sq is not None and sel_sq==_sq(r,c): _overlay(d,bx2,by2,dark,'sel')
            if show_hints and sel_sq is not None:
                for mv in hints:
                    if mv[0]==sel_sq and mv[1]==_sq(r,c): _overlay(d,bx2,by2,dark,'hint')
    if v_cam>0:     d.fill_rect(124,TOP+2,3,5,1); d.pixel(125,TOP+1,1)
    if v_cam+VIS<8: d.fill_rect(124,TOP+42,3,5,1); d.pixel(125,TOP+47,1)
    d.show()

def run():
    cfg=show_settings("CHESS",[["Color",["White","Black"],0],["AI",["Easy(d1)","Hard(d2)"],0],["Hints",["Off","On"],1]])
    if cfg is None: return 0
    col_i,ai_i,hint_i=cfg
    player_w=col_i==0; ai_depth=[1,2][ai_i]; show_hints=hint_i==1
    board=_new_board(); cur_r=7 if player_w else 0; cur_c=4
    v_cam=max(0,min(5,cur_r-1)); sel_sq=None; ep=None; wt=True; status=""; hints=[]
    pu=pd=pl=pr=pj=False

    while True:
        if hw.btn(hw.btn_menu): return 0
        is_player=(wt==player_w)

        if is_player:
            _draw(hw.display,board,cur_r,cur_c,v_cam,sel_sq,hints,wt,status,show_hints)
            cu=hw.btn(hw.btn_up); cd=hw.btn(hw.btn_down)
            cl=hw.btn(hw.btn_left); cr=hw.btn(hw.btn_right); jc=hw.btn(hw.btn_joy)
            if cu and not pu:
                cur_r=max(0,cur_r-1)
                if cur_r<v_cam: v_cam=cur_r
            if cd and not pd:
                cur_r=min(7,cur_r+1)
                if cur_r>=v_cam+VIS: v_cam=cur_r-VIS+1
            v_cam=max(0,min(5,v_cam))
            if cl and not pl: cur_c=max(0,cur_c-1)
            if cr and not pr: cur_c=min(7,cur_c+1)
            if jc and not pj:
                sq=_sq(cur_r,cur_c)
                if sel_sq is None:
                    p=board[sq]
                    if p and _iw(p)==player_w:
                        sel_sq=sq; hints=legal_moves(board,wt,ep)
                else:
                    done=False
                    for mv in legal_moves(board,wt,ep):
                        if mv[0]==sel_sq and mv[1]==sq:
                            cap,nep=apply_move(board,mv); ep=nep; wt=not wt; done=True; break
                    sel_sq=None; hints=[]
                    if not done:
                        p=board[sq]
                        if p and _iw(p)==player_w: sel_sq=sq; hints=legal_moves(board,wt,ep)
                time.sleep_ms(150)
            pu,pd,pl,pr,pj=cu,cd,cl,cr,jc
            time.sleep_ms(25)
        else:
            _draw(hw.display,board,cur_r,cur_c,v_cam,None,[],wt,"AI thinking..",False)
            mv=find_best(board,ai_depth,wt,ep)
            if mv is None:
                status="You win!" if player_w==wt else "AI wins!"
                _draw(hw.display,board,cur_r,cur_c,v_cam,None,[],wt,status,False)
                time.sleep_ms(3000); return 0
            cap,nep=apply_move(board,mv); ep=nep; wt=not wt
            tr=mv[1]//8
            if tr<v_cam: v_cam=tr
            elif tr>=v_cam+VIS: v_cam=tr-VIS+1
            v_cam=max(0,min(5,v_cam))
            _draw(hw.display,board,cur_r,cur_c,v_cam,None,[],wt,"",False)
            time.sleep_ms(500)

        mvs=legal_moves(board,wt,ep)
        if not mvs:
            if in_check(board,wt):
                status="Checkmate! {}".format("You win!" if wt!=player_w else "AI wins!")
            else:
                status="Stalemate - Draw"
            _draw(hw.display,board,cur_r,cur_c,v_cam,None,[],wt,status,False)
            time.sleep_ms(4000); return 0
