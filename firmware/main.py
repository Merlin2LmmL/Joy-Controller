# main.py – Boot entry point & main menu
import hid
import hardware as hw
import time
import mode_screensaver

# Register screensaver callback into the display.show() hook.
# From this point on, check_idle() fires on EVERY display.show() call
# in every game, mode, menu, and settings screen automatically.
hw.register_screensaver(mode_screensaver.check_idle)

MENU = [
    ("CONTROLLER",   "Xbox / Gamepad / FPS"),
    ("GAMING",       "15 games to play"),
    ("STREAM DECK",  "Macro keyboard"),
    ("FILE VIEWER",  "Browse .py files"),
    ("SCREENSAVER",  "Idle effects & settings"),
]

VISIBLE=3; ITEM_H=13; ITEMS_Y=hw.Y_PLAY+2; TOOLTIP_Y=56

def draw_menu(sel, scroll):
    d=hw.display; d.fill(0)
    d.text("* MAIN MENU *",10,1)
    for i in range(VISIBLE):
        idx=scroll+i
        if idx>=len(MENU): break
        name,_=MENU[idx]; y=ITEMS_Y+i*ITEM_H
        if idx==sel:
            d.fill_rect(0,y-1,128,11,1); d.text("> "+name,2,y,0)
        else:
            d.text("  "+name,2,y)
    if scroll>0:                 d.text("^",120,ITEMS_Y)
    if scroll+VISIBLE<len(MENU): d.text("v",120,ITEMS_Y+(VISIBLE-1)*ITEM_H)
    d.hline(0,TOOLTIP_Y-2,128,1); d.text(MENU[sel][1],0,TOOLTIP_Y)
    d.show()   # ← check_idle() fires here automatically via hook

# Splash
hw.display.fill(0)
hw.display.text("PICO CTRL",24,1)
hw.display.text("v4.0  ready",16,24)
hw.display.show()
hw.touch()
time.sleep_ms(700)

sel=0; scroll=0; prev_up=prev_down=prev_sel=False

while True:
    draw_menu(sel, scroll)

    cu  = hw.btn(hw.btn_up)
    cd  = hw.btn(hw.btn_down)
    cse = hw.btn(hw.btn_right) or hw.btn(hw.btn_joy) or hw.btn(hw.btn_menu)

    if cu and not prev_up:
        sel=(sel-1)%len(MENU)
        if sel<scroll: scroll=sel
        if sel==len(MENU)-1: scroll=max(0,len(MENU)-VISIBLE)
    if cd and not prev_down:
        sel=(sel+1)%len(MENU)
        if sel>=scroll+VISIBLE: scroll=sel-VISIBLE+1
        if sel==0: scroll=0

    if cse and not prev_sel:
        hw.wait_release()
        if sel==0:
            import mode_controller;  mode_controller.run()
        elif sel==1:
            import mode_gaming;      mode_gaming.run()
        elif sel==2:
            import mode_streamdeck;  mode_streamdeck.run()
        elif sel==3:
            import mode_fileviewer;  mode_fileviewer.run()
        elif sel==4:
            mode_screensaver.run()
            mode_screensaver.invalidate_cache()
        hw.touch()
        hw.wait_release()

    prev_up,prev_down,prev_sel=cu,cd,cse
    time.sleep_ms(40)
