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
_MAX_VIS  = 5                # max settings rows visible at once
_TOOLTIP_Y = 56


def _draw(title, items, sel, scroll):
    d = hw.display
    d.fill(0)
    # Yellow zone: game name + START hint
    d.text(title[:9], 0, 1)
    d.text("JOY=GO", 80, 1)

    # long lists give up the footer to show five rows
    rows = min(_MAX_VIS, len(items))
    height = _ITEM_H if rows <= 3 else 9
    for i in range(rows):
        name, opts, cur = items[scroll + i]
        y = _ITEMS_Y + i * height - (0 if rows <= 3 else 1)
        value = opts[cur][:7]
        col = 1
        if scroll + i == sel:
            d.fill_rect(0, y - 1, 128, height - (2 if rows <= 3 else 0), 1)
            value = "<" + value + ">"
            col = 0
        d.text(name[:6], 1, y, col)
        d.text(value, 128 - 8 * len(value), y, col)

    if rows <= 3:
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
    dirty  = True
    keys   = hw.Keys()

    while True:
        if dirty:
            _draw(title, items, sel, scroll)
            dirty = False
        elif hw.idle():
            dirty = True
            keys = hw.Keys()

        for key in keys.poll():
            name, opts, cur = items[sel]
            if key == "up":
                sel = (sel - 1) % len(items)
            elif key == "down":
                sel = (sel + 1) % len(items)
            elif key == "left":
                items[sel][2] = (cur - 1) % len(opts)
            elif key == "right":
                items[sel][2] = (cur + 1) % len(opts)
            elif key == "ok":
                hw.wait_release()
                return [item[2] for item in items]
            elif key == "menu":
                hw.wait_release()
                return None
            scroll = min(max(scroll, sel - _MAX_VIS + 1), sel)
            dirty = True
        time.sleep_ms(15)
