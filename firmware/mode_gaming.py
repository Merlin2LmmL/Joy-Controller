# mode_gaming.py
import hardware as hw
import time

GAMES=[
    ("SNAKE",    "Classic snake"),
    ("PONG",     "vs AI  first to 7"),
    ("TETRIS",   "Clear lines"),
    ("INVADERS", "Shoot em up"),
    ("BREAKOUT", "Smash the bricks"),
    ("FLAPPY",   "Tap to fly"),
    ("ASTEROIDS","Rotate thrust shoot"),
    ("2048",     "Slide & merge tiles"),
    ("LUNAR",    "Land the ship"),
    ("SAND",     "Falling sand tetris"),
    ("CHESS",    "vs AI negamax"),
    ("SUDOKU",   "Fill the grid"),
    ("PACMAN",   "Eat dots avoid ghosts"),
    ("DK",       "Donkey Kong!"),
    ("MARIO",    "Super Mario Bros 1-1"),
]

VISIBLE=3; ITEM_H=13; ITEMS_Y=hw.Y_PLAY+2; TOOLTIP_Y=56

def _draw(sel,scroll):
    d=hw.display; d.fill(0)
    d.text("GAMING MODE",12,1)
    for i in range(VISIBLE):
        idx=scroll+i
        if idx>=len(GAMES): break
        name,_=GAMES[idx]; y=ITEMS_Y+i*ITEM_H
        if idx==sel:
            d.fill_rect(0,y-1,128,11,1); d.text("> "+name,2,y,0)
        else:
            d.text("  "+name,2,y)
    if scroll>0:              d.text("^",120,ITEMS_Y)
    if scroll+VISIBLE<len(GAMES): d.text("v",120,ITEMS_Y+(VISIBLE-1)*ITEM_H)
    d.hline(0,TOOLTIP_Y-2,128,1); d.text(GAMES[sel][1],0,TOOLTIP_Y)
    d.show()

def run():
    sel=0; scroll=0
    pu=pd=ps=pm=False
    while True:
        _draw(sel,scroll)
        cu=hw.btn(hw.btn_up); cd=hw.btn(hw.btn_down)
        cs=hw.btn(hw.btn_right) or hw.btn(hw.btn_joy)
        cm=hw.btn(hw.btn_menu)
        if cu and not pu:
            sel=(sel-1)%len(GAMES)
            if sel<scroll: scroll=sel
            if sel==len(GAMES)-1: scroll=max(0,len(GAMES)-VISIBLE)
        if cd and not pd:
            sel=(sel+1)%len(GAMES)
            if sel>=scroll+VISIBLE: scroll=sel-VISIBLE+1
            if sel==0: scroll=0
        if cm and not pm: hw.wait_release(); return
        if cs and not ps:
            hw.wait_release(); name=GAMES[sel][0]; score=0
            if   name=="SNAKE":    import game_snake;     score=game_snake.run()
            elif name=="PONG":     import game_pong;      score=game_pong.run()
            elif name=="TETRIS":   import game_tetris;    score=game_tetris.run()
            elif name=="INVADERS": import game_invaders;  score=game_invaders.run()
            elif name=="BREAKOUT": import game_breakout;  score=game_breakout.run()
            elif name=="FLAPPY":   import game_flappy;    score=game_flappy.run()
            elif name=="ASTEROIDS":import game_asteroids; score=game_asteroids.run()
            elif name=="2048":     import game_2048;      score=game_2048.run()
            elif name=="LUNAR":    import game_lunar;     score=game_lunar.run()
            elif name=="SAND":     import game_sand;      score=game_sand.run()
            elif name=="CHESS":    import game_chess;     score=game_chess.run()
            elif name=="SUDOKU":   import game_sudoku;    score=game_sudoku.run()
            elif name=="PACMAN":   import game_pacman;    score=game_pacman.run()
            elif name=="DK":       import game_donkey;    score=game_donkey.run()
            elif name=="MARIO":    import game_mario;     score=game_mario.run()
            hw.display.fill(0)
            hw.display.text("GAME OVER",18,1)
            hw.display.text(name[:10],(128-len(name[:10])*8)//2,20)
            hw.display.text("Score: {}".format(score),24,36)
            hw.display.text("Any key = menu",4,56)
            hw.display.show()
            while not hw.any_key(): time.sleep_ms(50)
            hw.wait_release()
        pu,pd,ps,pm=cu,cd,cs,cm
        time.sleep_ms(40)
