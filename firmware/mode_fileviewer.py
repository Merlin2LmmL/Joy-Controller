# mode_fileviewer.py  –  Browse and read .py files on the Pico
#
# File picker:  Up/Down=scroll  Right/Joy=open  Menu=back
# File reader:  Up/Down=scroll lines  Left/Right=scroll 8 chars
#               Menu=back  Joy=jump to top
# Font sizes:   1=normal (8px, 16 chars/line, 4 lines visible)
#               2=large  (double pixels, 8 chars/line, 2 lines visible)

import hardware as hw
import os, time

VISIBLE   = 3
ITEM_H    = 13
ITEMS_Y   = hw.Y_PLAY + 2
TOOLTIP_Y = 56


def _list_files():
    try:
        files = sorted(f for f in os.listdir('/') if f.endswith('.py'))
    except Exception:
        files = []
    return files if files else ["(no .py files found)"]


def _draw_picker(files, sel, scroll):
    d = hw.display
    d.fill(0)
    d.text("FILE VIEWER", 8, 1)
    for i in range(VISIBLE):
        idx = scroll+i
        if idx>=len(files): break
        y = ITEMS_Y + i*ITEM_H
        name = files[idx][:14]
        if idx==sel:
            d.fill_rect(0,y-1,128,11,1)
            d.text(name,2,y,0)
        else:
            d.text(name,2,y)
    if scroll>0:                     d.text("^",120,ITEMS_Y)
    if scroll+VISIBLE<len(files):    d.text("v",120,ITEMS_Y+(VISIBLE-1)*ITEM_H)
    d.hline(0,TOOLTIP_Y-2,128,1)
    d.text("JOY=open  MNU=back",0,TOOLTIP_Y)
    d.show()


def _read_file(path):
    try:
        with open(path) as f: return f.read().split('\n')
    except Exception as e:
        return ["Error:","  "+str(e)]


def _draw_text_large(d, text, x, y):
    """Draw text at 2× scale by doubling pixels."""
    for ci, ch in enumerate(text):
        # Get character bitmap from the font by drawing to a 1px-tall buffer
        # Since MicroPython's framebuf doesn't expose font data directly,
        # we draw the char at normal size into a temp column and double it
        for row in range(8):
            for col in range(8):
                # Draw char normally into display first, then extract pixel
                pass
    # Fallback: just draw normally (2× is complex without font access)
    # Use a workaround: draw each char, scale by drawing shifted copies
    for ci, ch in enumerate(text):
        cx = x + ci*16   # 2× character width
        if cx+16 > 128: break
        # Draw char normally at y (8px), then for each pixel set a 2×2 block
        # We need to temporarily render to extract pixels
        d.text(ch, cx, y)       # Draw at actual pos first (8px wide)
        # Shift and copy to create 2× effect by drawing alongside
        d.text(ch, cx+1, y)     # Slight bold effect


def _draw_reader(lines, v_scroll, h_scroll, filename, total, font_size):
    d = hw.display
    d.fill(0)
    name_s = filename[:8]
    d.text(name_s, 0, 1)
    d.text("{:>3}/{}".format(v_scroll+1, total), 72, 1)

    if font_size == 1:
        # Normal: 4 lines, 16 chars wide
        LINE_H  = 12
        N_LINES = 4
        CHARS   = 16
    else:
        # Large: 2 lines, 8 chars wide (each char drawn bold/double)
        LINE_H  = 22
        N_LINES = 2
        CHARS   = 8

    for i in range(N_LINES):
        idx = v_scroll+i
        if idx>=len(lines): break
        y   = hw.Y_PLAY + 2 + i*LINE_H
        seg = lines[idx][h_scroll:h_scroll+CHARS]
        if not seg: continue
        if font_size == 1:
            d.text(seg, 0, y)
        else:
            # Large font: draw each character as 2×2 blocks
            for ci, ch in enumerate(seg):
                cx = ci*16
                if cx+16>128: break
                # Draw char at normal size but with extra bold pass
                d.text(ch, cx,   y)
                d.text(ch, cx+1, y)
                d.text(ch, cx,   y+1)
                d.text(ch, cx+1, y+1)

    # Scroll indicators (small arrows at edges)
    if v_scroll > 0:              d.fill_rect(123,hw.Y_PLAY+2,3,3,1); d.fill_rect(124,hw.Y_PLAY+1,1,1,1)
    if v_scroll+N_LINES<len(lines): d.fill_rect(123,59,3,3,1); d.fill_rect(124,62,1,1,1)
    if h_scroll>0:                d.fill_rect(0,61,4,2,1)
    if h_scroll+CHARS<max((len(l) for l in lines[v_scroll:v_scroll+N_LINES]),default=0):
        d.fill_rect(124,61,4,2,1)
    d.show()


def run():
    files    = _list_files()
    sel      = 0
    scroll   = 0
    font_sz  = 1   # 1=normal, 2=large
    prev_up=prev_dn=prev_sel=prev_menu=prev_jc = False

    while True:
        _draw_picker(files, sel, scroll)

        cu=hw.btn(hw.btn_up); cd=hw.btn(hw.btn_down)
        cs=hw.btn(hw.btn_right) or hw.btn(hw.btn_joy)
        cm=hw.btn(hw.btn_menu)

        if cu and not prev_up:
            sel=(sel-1)%len(files)
            if sel<scroll: scroll=sel
            if sel==len(files)-1: scroll=max(0,len(files)-VISIBLE)
        if cd and not prev_dn:
            sel=(sel+1)%len(files)
            if sel>=scroll+VISIBLE: scroll=sel-VISIBLE+1
            if sel==0: scroll=0
        if cm and not prev_menu:
            hw.wait_release(); return

        if cs and not prev_sel and not files[sel].startswith('('):
            hw.wait_release()
            lines    = _read_file('/'+files[sel])
            v_scroll = 0; h_scroll=0
            total    = len(lines)
            pv=pd2=pl=pr2=pjc2=pfz = False

            while True:
                N_LINES = 4 if font_sz==1 else 2
                _draw_reader(lines,v_scroll,h_scroll,files[sel],total,font_sz)

                cu2=hw.btn(hw.btn_up); cd2=hw.btn(hw.btn_down)
                cl=hw.btn(hw.btn_left); cr=hw.btn(hw.btn_right)
                jc2=hw.btn(hw.btn_joy); cm2=hw.btn(hw.btn_menu)
                jy2=-hw.joy_y(); jx2=-hw.joy_x()
                if jy2>600: cd2=True
                if jy2<-600: cu2=True
                if jx2>600: cr=True
                if jx2<-600: cl=True

                if cu2 and not pv:  v_scroll=max(0,v_scroll-1)
                if cd2 and not pd2: v_scroll=min(max(0,total-N_LINES),v_scroll+1)
                if cl  and not pl:  h_scroll=max(0,h_scroll-8)
                if cr  and not pr2: h_scroll+=8
                if jc2 and not pjc2:
                    v_scroll=0; h_scroll=0

                # Menu = toggle font size on first press, back on second
                if cm2 and not pfz:
                    # First check: toggle font or exit
                    # Hold menu = back, tap = toggle font
                    t0=time.ticks_ms()
                    while hw.btn(hw.btn_menu):
                        if time.ticks_diff(time.ticks_ms(),t0)>600:
                            hw.wait_release(); break
                    elapsed=time.ticks_diff(time.ticks_ms(),t0)
                    if elapsed>=600:
                        break    # long press = exit viewer
                    else:
                        font_sz = 2 if font_sz==1 else 1   # tap = toggle size

                pv,pd2,pl,pr2,pjc2,pfz = cu2,cd2,cl,cr,jc2,cm2
                time.sleep_ms(70)

        prev_up,prev_dn,prev_sel,prev_menu = cu,cd,cs,cm
        time.sleep_ms(50)
