# settings_ui.py  –  reusable pre-game settings screen
#
# Usage:
#   from settings_ui import show_settings
#   result = show_settings("SNAKE", [
#       ("Cell",   ["Small","Med","Large"], 1),
#       ("Speed",  ["Slow","Med","Fast"],   1),
#       ("Fruits", ["1","2","3"],           0),
#   ])
#   if result is None: return 0   # menu pressed, go back
#   cell_idx, speed_idx, fruit_idx = result
#
# Controls:
#   Up / Down      → navigate between settings
#   Left / Right   → cycle value for selected setting
#   Joy / Right    → confirm and start
#   Menu           → cancel (returns None)

import hardware as hw
import time

_ITEM_H   = 12
_ITEMS_Y  = hw.Y_PLAY + 2   # 18
_MAX_VIS  = 3                # max settings rows visible at once
_TOOLTIP_Y = 56


def _draw(title, items, sel, scroll):
    d = hw.display
    d.fill(0)
    # Yellow zone: game name + START hint
    d.text(title[:10], 0, 1)
    d.text("JOY=START", 72, 1)

    visible = min(_MAX_VIS, len(items))
    for i in range(visible):
        idx = scroll + i
        if idx >= len(items): break
        name, opts, cur = items[idx]
        y = _ITEMS_Y + i * _ITEM_H
        if idx == sel:
            d.fill_rect(0, y-1, 128, 10, 1)
            # show  < value >  for selected row
            val_str = "< {} >".format(opts[cur])
            # truncate if needed
            d.text(name[:6], 2, y, 0)
            d.text(val_str[:8], 66, y, 0)
        else:
            d.text(name[:6], 2, y)
            d.text(opts[cur][:8], 66, y)

    # scroll arrows
    if scroll > 0:
        d.text("^", 120, _ITEMS_Y)
    if scroll + _MAX_VIS < len(items):
        d.text("v", 120, _ITEMS_Y + (_MAX_VIS-1)*_ITEM_H)

    d.hline(0, _TOOLTIP_Y - 2, 128, 1)
    d.text("MNU=back", 0, _TOOLTIP_Y)
    d.show()


def show_settings(title, items):
    """
    items: list of [name, [option_strs], current_idx]
           (pass mutable lists so indices are updated in place)
    Returns list of chosen indices, or None if cancelled.
    """
    sel    = 0
    scroll = 0
    pu = pd = pl = pr = pc = pm = False

    while True:
        _draw(title, items, sel, scroll)

        cu = hw.btn(hw.btn_up)
        cd = hw.btn(hw.btn_down)
        cl = hw.btn(hw.btn_left)
        cr = hw.btn(hw.btn_right)
        cc = hw.btn(hw.btn_joy)
        cm = hw.btn(hw.btn_menu)

        # Navigate rows
        if cu and not pu:
            sel = (sel - 1) % len(items)
            if sel < scroll: scroll = sel
            if sel == len(items)-1: scroll = max(0, len(items)-_MAX_VIS)
        if cd and not pd:
            sel = (sel + 1) % len(items)
            if sel >= scroll + _MAX_VIS: scroll = sel - _MAX_VIS + 1
            if sel == 0: scroll = 0

        # Change value of selected setting
        name, opts, cur = items[sel]
        if cl and not pl:
            items[sel][2] = (cur - 1) % len(opts)
        if cr and not pr:
            items[sel][2] = (cur + 1) % len(opts)

        # Confirm → start
        if cc and not pc:
            hw.wait_release()
            return [item[2] for item in items]

        # Cancel
        if cm and not pm:
            hw.wait_release()
            return None

        pu,pd,pl,pr,pc,pm = cu,cd,cl,cr,cc,cm
        time.sleep_ms(60)
