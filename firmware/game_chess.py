# game_chess.py – chess against WizardBot Mini (native module wbm.mpy)
import hardware as hw
from settings_ui import show_settings
import framebuf, gc, machine, time
import wbm

START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

# Elo, nodes, time limit ms, evaluation noise in centipawns. Rated on the PC
# against Stockfish with limited strength, so only roughly comparable to people.
LEVELS = (("600", 100, 0, 1500), ("800", 100, 0, 650), ("1000", 100, 0, 330),
          ("1200", 280, 0, 190), ("1400", 600, 0, 137), ("1600", 1250, 0, 97),
          ("1800", 2750, 0, 66), ("2000", 7000, 0, 34), ("2200", 30000, 0, 10),
          ("2400", 120000, 9000, 4))
TOP = len(LEVELS) - 1

# 7x7 silhouettes. White pieces are lit, black ones are cut out of a lit tile.
SHAPES = {
    'P': (0x00, 0x10, 0x38, 0x10, 0x38, 0x7C, 0x00),
    'N': (0x18, 0x3C, 0x6C, 0xFC, 0x18, 0x7C, 0x00),
    'B': (0x10, 0x28, 0x6C, 0x38, 0x10, 0x7C, 0x00),
    'R': (0x00, 0x54, 0x7C, 0x38, 0x38, 0x7C, 0x00),
    'Q': (0x92, 0x92, 0xD6, 0xFE, 0x7C, 0x7C, 0x00),
    'K': (0x10, 0x38, 0x10, 0xD6, 0xFE, 0x7C, 0x00),
}

def _frame(rows):
    return framebuf.FrameBuffer(bytearray(rows), 8, 8, framebuf.MONO_HLSB)

def _sprites(letters):
    s = {}
    for kind, shape in SHAPES.items():
        white = _frame(shape + (0,))
        if letters:
            white.fill(0)
            white.text(kind, 0, 0, 1)
        # the black piece is the negative, one pixel short of the square
        black = _frame(bytes(8))
        black.fill_rect(0, 0, 8, 8 if letters else 7, 1)
        for y in range(8):
            for x in range(8):
                if white.pixel(x, y):
                    black.pixel(x, y, 0)
        s[kind], s[kind.lower()] = white, black
    return s

def _parse(fen):
    """Piece per square, a8 first."""
    board = []
    for c in fen.split()[0]:
        if c.isdigit():
            board += [None] * int(c)
        elif c != '/':
            board.append(c)
    return board

def _index(name):
    return (8 - int(name[1])) * 8 + ord(name[0]) - 97

def _name(i):
    return "abcdefgh"[i % 8] + str(8 - i // 8)


KEEP_TABLE, WATCH_BUTTONS, INFO = 1, 2, 4

class Game:
    def __init__(self, human_white, level, hints, show_eval=True, letters=False):
        self.sprites = _sprites(letters)
        self.show_eval = show_eval
        self.score = None      # centipawns for white, from the pondering
        self.human_white = human_white
        self.level = level
        self.hints = hints
        self.cursor = _index("e2" if human_white else "e7")
        self.selected = None
        self.last = None
        self.seen = {}
        self.takebacks = False
        self.history = []
        self._set(START)

    def _set(self, fen):
        fields = fen.split()
        self.fen = fen
        self.board = _parse(fen)
        self.white = fields[1] == "w"
        self.legal = wbm.moves(fen).split()
        self.check = wbm.check(fen)
        # nothing before a capture or pawn move can repeat
        if fields[4] == "0":
            self.start, self.played = fen, []
            self.seen = {}
        key = " ".join(fields[:4])
        self.seen[key] = self.seen.get(key, 0) + 1

    def move(self, uci):
        self.history.append((self.fen, self.start, self.played[:], self.seen.copy(), self.last))
        self.last = (_index(uci[:2]), _index(uci[2:4]))
        self.played.append(uci)
        self.selected = None
        self._set(wbm.play(self.fen, uci))

    def _turn_before(self):
        """Index of the last position in the history where the player moved."""
        side = "w" if self.human_white else "b"
        for k in range(len(self.history) - 1, -1, -1):
            if self.history[k][0].split()[1] == side:
                return k
        return None

    def can_take_back(self):
        return self.takebacks and self._turn_before() is not None

    def take_back(self):
        k = self._turn_before()
        fen, self.start, self.played, self.seen, self.last = self.history[k]
        del self.history[k:]
        self.fen = fen
        self.board = _parse(fen)
        self.white = fen.split()[1] == "w"
        self.legal = wbm.moves(fen).split()
        self.check = wbm.check(fen)
        self.selected = None
        self.score = None
        self.depth = 0

    def result(self):
        if not self.legal:
            if not self.check:
                return "Stalemate"
            return "You lost" if self.white == self.human_white else "You win!"
        if int(self.fen.split()[4]) >= 100:
            return "50 moves"
        if max(self.seen.values()) >= 3:
            return "Repetition"
        pieces = [p.upper() for p in self.board if p and p not in "Kk"]
        if not pieces or pieces in (["B"], ["N"]):
            return "No mate left"
        return None

    def targets(self):
        if self.selected is None:
            return ()
        name = _name(self.selected)
        return [_index(m[2:4]) for m in self.legal if m[:2] == name]

    def origin(self, i):
        """Top left pixel of a square, with the player's side at the bottom."""
        row, col = i // 8, i % 8
        if not self.human_white:
            row, col = 7 - row, 7 - col
        return col * 8, row * 8

    def draw(self, status=None, hidden=None, flying=None, cursor=True):
        d = hw.display
        d.fill(0)
        self._board(hidden, flying, cursor)
        if self.show_eval:
            self._bar()
        self._panel(status or ("CHECK!" if self.check else "YOU"), cursor)
        d.show()

    def _board(self, hidden, flying, cursor):
        d = hw.display
        targets = self.targets() if self.hints else ()
        frames = []
        for i in range(64):
            x, y = self.origin(i)
            piece = self.board[i]
            if piece and i != hidden:
                d.blit(self.sprites[piece], x, y, 0)
            elif (i // 8 + i % 8) & 1:
                d.pixel(x + 3, y + 3, 1)   # dark square
            if i in targets:
                if piece:
                    frames.append((x, y))
                else:
                    d.fill_rect(x + 2, y + 2, 3, 3, 1)
            if i == self.selected:
                frames.append((x, y))
        # the last move: a small box where the piece left, a frame where it went
        if self.last and self.selected is None and flying is None:
            x, y = self.origin(self.last[0])
            d.rect(x + 2, y + 2, 4, 4, 1)
            frames.append(self.origin(self.last[1]))
        for x, y in frames:
            d.rect(x - 1, y - 1, 10, 10, 1)
        if flying:
            sprite, x, y = flying
            d.fill_rect(x - 1, y - 1, 10, 10, 0)
            d.blit(sprite, x, y, 0)
        if cursor:
            self._cursor(*self.origin(self.cursor))

    def _cursor(self, x, y):
        """Thick corner brackets around the square."""
        d = hw.display
        for cx, sx in ((x - 2, 1), (x + 9, -1)):
            for cy, sy in ((y - 2, 1), (y + 9, -1)):
                for k in (0, 1):
                    d.hline(min(cx, cx + 4 * sx), cy + k * sy, 5, 1)
                    d.vline(cx + k * sx, min(cy, cy + 4 * sy), 5, 1)

    def _bar(self):
        """White's share of the game grows from White's side of the board."""
        d = hw.display
        d.rect(66, 0, 6, 64, 1)
        score = self.score or 0
        white = 31 + 31 * score // (abs(score) + 250)
        if self.human_white:
            d.fill_rect(67, 63 - white, 4, white, 1)
        else:
            d.fill_rect(67, 1, 4, white, 1)
        d.hline(64, 31, 2, 1)
        d.hline(72, 31, 2, 1)

    def eval_text(self):
        if self.score is None:
            return "..."
        if abs(self.score) > 29000:
            return "+MATE" if self.score > 0 else "-MATE"
        return "{:+.1f}".format(self.score / 100)

    def _panel(self, status, cursor):
        # 6 characters fit from x = 76
        d = hw.display
        d.text(LEVELS[self.level][0], 76, 0)
        d.hline(76, 10, 52, 1)
        d.text(status, 76, 14)
        if self.last:
            d.text(_name(self.last[0]) + _name(self.last[1]), 92 - 16, 25)
        piece = self.board[self.cursor] if cursor else None
        if piece:
            src = self.sprites[piece]
            for y in range(8):
                for x in range(8):
                    if src.pixel(x, y):
                        d.fill_rect(76 + x * 2, 36 + y * 2, 2, 2, 1)
        if cursor:
            d.text(_name(self.cursor), 100, 40)
        if self.show_eval:
            d.text(self.eval_text(), 76, 56)

    def animate(self, uci):
        """Slides the piece over the board, then lets it blink where it landed."""
        start, end = _index(uci[:2]), _index(uci[2:4])
        sprite = self.sprites[self.board[start]]
        (x0, y0), (x1, y1) = self.origin(start), self.origin(end)
        for step in range(9):
            flying = (sprite, x0 + (x1 - x0) * step // 8, y0 + (y1 - y0) * step // 8)
            self.draw("BOT", start, flying, False)
        self.move(uci)
        for _ in range(3):
            self.draw("BOT", end, None, False)
            time.sleep_ms(120)
            self.draw("BOT", None, None, False)
            time.sleep_ms(180)


def _step(game, key):
    row, col = game.cursor // 8, game.cursor % 8
    flip = 1 if game.human_white else -1
    if key == "up":
        row -= flip
    elif key == "down":
        row += flip
    elif key == "left":
        col -= flip
    else:
        col += flip
    game.cursor = (row % 8) * 8 + col % 8

def _promotion(game, moves, keys):
    order = [m for k in "qrbn" for m in moves if m[4] == k]
    names = {"q": "Queen", "r": "Rook", "b": "Bishop", "n": "Knight"}
    pick = 0
    while True:
        game.draw(names[order[pick][4]])
        hits = keys.poll()
        while not hits:
            time.sleep_ms(15)
            hits = keys.poll()
        if "ok" in hits:
            return order[pick]
        if "menu" in hits:
            return None
        if "left" in hits:
            pick = (pick - 1) % len(order)
        if "right" in hits:
            pick = (pick + 1) % len(order)

def _ponder(game, arena, ms):
    """One slice of full-strength search on the player's turn, cut short by any
    button. Fills the table for the bot's next move. False when it's enough."""
    speed = machine.freq()
    machine.freq(200_000_000)
    flags = WATCH_BUTTONS | INFO
    # don't judge from a table a weaker level filled with its noisy scores
    if game.depth or game.level == TOP:
        flags |= KEEP_TABLE
    try:
        found = wbm.best(game.start, " ".join(game.played), 0x3FFFFFFF, ms, 0, 0, arena, flags)
    finally:
        machine.freq(speed)
    _, score, depth = found.split()
    # a slice that was interrupted early says less than the one before
    if int(depth) >= game.depth:
        game.depth = int(depth)
        game.score = int(score) if game.white else -int(score)
    return game.depth < 30

def _pause(game, keys):
    """The menu button with takebacks on. Returns "undo", "back" or "quit"."""
    options = (["undo"] if game.can_take_back() else []) + ["back", "quit"]
    pick = 0
    while True:
        d = hw.display
        d.fill_rect(30, 6, 68, 12 + 11 * len(options), 0)
        d.rect(30, 6, 68, 12 + 11 * len(options), 1)
        for i, name in enumerate(options):
            y = 12 + 11 * i
            if i == pick:
                d.fill_rect(33, y - 1, 62, 10, 1)
            d.text(name.upper(), 48, y, 0 if i == pick else 1)
        d.show()
        hits = keys.poll()
        while not hits:
            time.sleep_ms(15)
            hits = keys.poll()
        if "menu" in hits:
            return "back"
        if "ok" in hits:
            return options[pick]
        if "up" in hits:
            pick = (pick - 1) % len(options)
        if "down" in hits:
            pick = (pick + 1) % len(options)

def _human_turn(game, arena):
    """Returns False if the player left."""
    keys = hw.Keys()
    game.draw()
    ponder = game.show_eval or game.level == TOP
    game.depth = 0
    since = time.ticks_ms()
    while True:
        hits = keys.poll()
        if not hits:
            # give up after a while to save power
            if ponder and not hw.any_key() and time.ticks_diff(time.ticks_ms(), since) < 60000:
                shown = game.score
                # a short first look, so the bar moves soon
                ponder = _ponder(game, arena, 1500 if game.depth else 500)
                if game.show_eval and game.score != shown:
                    game.draw()
            else:
                time.sleep_ms(15)
            continue
        since = time.ticks_ms()
        for key in hits:
            if key == "menu":
                if game.selected is not None:
                    game.selected = None
                    continue
                if not game.takebacks:
                    return False
                choice = _pause(game, keys)
                if choice == "quit":
                    return False
                if choice == "undo":
                    game.take_back()
                    ponder = game.show_eval or game.level == TOP
                    since = time.ticks_ms()
            elif key == "ok":
                piece = game.board[game.cursor]
                if piece and piece.isupper() == game.human_white:
                    game.selected = None if game.selected == game.cursor else game.cursor
                elif game.selected is not None:
                    wanted = _name(game.selected) + _name(game.cursor)
                    moves = [m for m in game.legal if m[:4] == wanted]
                    if moves:
                        uci = moves[0] if len(moves) == 1 else _promotion(game, moves, keys)
                        if uci:
                            game.move(uci)
                            return True
            else:
                _step(game, key)
        game.draw()

def _bot_turn(game, arena):
    game.draw("THINK", cursor=False)
    name, nodes, ms, noise = LEVELS[game.level]
    speed = machine.freq()
    machine.freq(200_000_000)
    try:
        # the weaker levels must not profit from what was pondered
        uci = wbm.best(game.start, " ".join(game.played), nodes, ms, noise,
                       time.ticks_us() & 0x3FFFFFFF, arena, KEEP_TABLE if game.level == TOP else 0)
    finally:
        machine.freq(speed)
    hw.touch()
    game.animate(uci)

def _arena():
    gc.collect()
    for kb in (48, 32, 24):
        try:
            return bytearray(kb * 1024)
        except MemoryError:
            pass
    return None

def run():
    cfg = show_settings("CHESS", [["Color", ["White", "Black"], 0],
                                  ["Elo", [l[0] for l in LEVELS], 3],
                                  ["Hints", ["Off", "On"], 1],
                                  ["Eval", ["Off", "On"], 1],
                                  ["Pieces", ["Icons", "Letters"], 0],
                                  ["Undo", ["Off", "On"], 0]])
    if cfg is None:
        return 0
    color, level, hints, show_eval, letters, takebacks = cfg
    arena = _arena()
    if arena is None:
        hw.oled_msg("CHESS", "Out of memory,", "please restart")
        time.sleep_ms(3000)
        return 0

    game = Game(color == 0, level, hints == 1, show_eval == 1, letters == 1)
    game.takebacks = takebacks == 1
    while True:
        result = game.result()
        if result is None:
            if game.white == game.human_white:
                if not _human_turn(game, arena):
                    break
            else:
                _bot_turn(game, arena)
            continue

        game.draw("END", cursor=False)
        time.sleep_ms(2500)
        undo = game.can_take_back()
        hw.oled_msg("GAME OVER", result, "JOY = take back" if undo else "", "MENU = leave")
        keys = hw.Keys()
        hits = keys.poll()
        while "menu" not in hits and "ok" not in hits:
            time.sleep_ms(30)
            hits = keys.poll()
        if not (undo and "ok" in hits):
            break
        game.take_back()

    hw.wait_release()
    return 0
