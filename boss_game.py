"""boss_game.py - the Boss game: out-program Elleir (engine, hero data, animations, window).

This file is the merged version of: hrm.py, heroes.py, bossfx.py, boss.py.
The code of each original file is kept in its own section below, in dependency order.
"""

class _Section:
    """Lets `hrm.X`-style attribute access keep working after modules were merged into this one file."""
    def __init__(self, g):
        object.__setattr__(self, "_g", g)
    def __getattr__(self, n):
        try:
            return self._g[n]
        except KeyError:
            raise AttributeError(n)
    def __setattr__(self, n, v):
        self._g[n] = v



# ====================================================================================================
# ===== SECTION: hrm.py
# ====================================================================================================
"""hrm.py - the Human-Resource-Machine-style engine and the 40 levels of the fight against Elleir.

A program is a list of instruction dicts: {"op": "copyto", "arg": 0}
  ops without argument : inbox, outbox
  tile ops (arg = tile) : copyfrom, copyto, add, sub, bump+, bump-
  jump ops (arg = label): jump, jumpz (jump if hand == 0), jumpn (jump if hand < 0)
  label (arg = letter)  : a spot to jump to
The worker holds at most one value in their hand. No imports: pure logic, easy to test.
"""
import copy

TILE_OPS = ("copyfrom", "copyto", "add", "sub", "bump+", "bump-")
JUMP_OPS = ("jump", "jumpz", "jumpn")
BASE_OPS = ("inbox", "outbox", "copyfrom", "copyto", "add", "sub", "jump", "jumpz", "jumpn")
BUMP_OPS = ("bump+", "bump-")
LETTERS = "ABCDEFGH"
MAX_STEPS = 1500
MAX_PROGRAM = 30


def make(op, arg=None):
    return {"op": op, "arg": arg}


def parse(text):
    """Tiny assembler used by the reference solutions: 'inbox', 'copyto 0', 'jumpz B', 'A:'."""
    prog = []
    for raw in text.strip().splitlines():
        line = raw.split(";")[0].strip()
        if not line:
            continue
        if line.endswith(":"):
            prog.append(make("label", line[:-1]))
            continue
        parts = line.split()
        op = parts[0]
        arg = parts[1] if len(parts) > 1 else None
        if op in TILE_OPS:
            arg = int(arg)
        prog.append(make(op, arg))
    return prog


def to_text(ins):
    op, arg = ins["op"], ins["arg"]
    if op == "label":
        return f"{arg}:"
    if op in TILE_OPS:
        return f"{op} [{arg}]"
    if op in JUMP_OPS:
        return f"{op} {arg}"
    return op


def program_size(prog):
    """Labels are free (like in the original game); only real instructions count."""
    return sum(1 for i in prog if i["op"] != "label")


def validate(prog, n_tiles):
    """Returns (line_index, message) for the first static problem, or None."""
    labels = {i["arg"] for i in prog if i["op"] == "label"}
    seen = set()
    for n, ins in enumerate(prog):
        if ins["op"] == "label":
            if ins["arg"] in seen:
                return n, f"label {ins['arg']} is used twice"
            seen.add(ins["arg"])
        if ins["op"] in JUMP_OPS and ins["arg"] not in labels:
            return n, "this jump has no label to land on"
        if ins["op"] in TILE_OPS and not (isinstance(ins["arg"], int) and 0 <= ins["arg"] < n_tiles):
            return n, "that floor tile does not exist"
    return None


class Machine:
    """Steppable worker. step() runs exactly one instruction and returns an event dict (or None when done)."""

    def __init__(self, prog, inbox, tiles):
        self.prog = prog
        self.labels = {i["arg"]: n for n, i in enumerate(prog) if i["op"] == "label"}
        self.inbox = list(inbox)
        self.floor = list(tiles)
        self.outbox = []
        self.hand = None
        self.pc = 0
        self.steps = 0
        self.finished = False
        self.error = None          # human readable reason, or None
        self.error_line = None
        self.note = ""

    def snapshot(self):
        return copy.deepcopy((self.inbox, self.floor, self.outbox, self.hand, self.pc, self.steps,
                              self.finished, self.error, self.error_line, self.note))

    def restore(self, snap):
        (self.inbox, self.floor, self.outbox, self.hand, self.pc, self.steps,
         self.finished, self.error, self.error_line, self.note) = copy.deepcopy(snap)

    def _fail(self, line, msg):
        self.error, self.error_line, self.finished = msg, line, True
        return dict(line=line, where=None, error=msg)

    def step(self):
        if self.finished:
            return None
        # skip label pseudo-lines
        while self.pc < len(self.prog) and self.prog[self.pc]["op"] == "label":
            self.pc += 1
        if self.pc >= len(self.prog):
            self.finished = True
            self.note = "The program reached its end."
            return None
        if self.steps >= MAX_STEPS:
            return self._fail(self.pc, "Your program ran for too long (an endless loop?)")
        line = self.pc
        ins = self.prog[line]
        op, arg = ins["op"], ins["arg"]
        self.steps += 1
        self.pc += 1
        where = None
        if op == "inbox":
            if not self.inbox:
                self.finished = True
                self.note = "The inbox is empty: you are done!"
                return dict(line=line, where="in", ended=True)
            self.hand = self.inbox.pop(0)
            where = "in"
        elif op == "outbox":
            if self.hand is None:
                return self._fail(line, "outbox needs something in your hand")
            self.outbox.append(self.hand)
            self.hand = None
            where = "out"
        elif op in TILE_OPS:
            if not (0 <= arg < len(self.floor)):
                return self._fail(line, "that floor tile does not exist")
            where = ("tile", arg)
            if op == "copyto":
                if self.hand is None:
                    return self._fail(line, "copyto needs something in your hand")
                self.floor[arg] = self.hand
            elif op == "copyfrom":
                if self.floor[arg] is None:
                    return self._fail(line, f"tile {arg} is empty")
                self.hand = self.floor[arg]
            elif op in ("add", "sub"):
                if self.hand is None:
                    return self._fail(line, f"{op} needs something in your hand")
                if self.floor[arg] is None:
                    return self._fail(line, f"tile {arg} is empty")
                self.hand = self.hand + self.floor[arg] if op == "add" else self.hand - self.floor[arg]
            else:  # bump+ / bump-
                if self.floor[arg] is None:
                    return self._fail(line, f"tile {arg} is empty")
                self.floor[arg] += 1 if op == "bump+" else -1
                self.hand = self.floor[arg]
        elif op in JUMP_OPS:
            take = True
            if op in ("jumpz", "jumpn"):
                if self.hand is None:
                    return self._fail(line, f"{op} needs something in your hand")
                take = (self.hand == 0) if op == "jumpz" else (self.hand < 0)
            if take:
                if arg not in self.labels:
                    return self._fail(line, "this jump has no label to land on")
                self.pc = self.labels[arg]
        return dict(line=line, where=where)


def run_silent(prog, test, tiles):
    """Runs a whole test. Returns dict(ok, outbox, steps, error, error_line, expected)."""
    m = Machine(prog, test["inbox"], tiles)
    while not m.finished:
        m.step()
    ok = m.error is None and m.outbox == test["out"]
    return dict(ok=ok, outbox=m.outbox, steps=m.steps, error=m.error, error_line=m.error_line,
                expected=test["out"], inbox=test["inbox"])


# ------------------------------------------------------------------ LEVELS
def T(inbox, out):
    return dict(inbox=list(inbox), out=list(out))


ALL_LEVELS = [
    dict(
        name="Mail Room", par_note="loop forever",
        task="Drop every item from the INBOX into the OUTBOX.",
        taunt="Emotional decisions are for the weak. Sorting mail? Even weaker.",
        tiles=[None],
        tests=[T([1, 2, 3], [1, 2, 3]), T([7, -2, 5, 0], [7, -2, 5, 0]), T([9], [9]), T([], [])],
        ref="""
A:
inbox
outbox
jump A
"""),
    dict(
        name="Scrambler", par_note="use a floor tile",
        task="Take the inbox in pairs. For each pair, output the SECOND item first, then the first.",
        taunt="Scrambled. Like your thoughts when you look at my reactor.",
        tiles=[None],
        tests=[T([1, 2, 3, 4], [2, 1, 4, 3]), T([5, -1], [-1, 5]), T([0, 7, 8, 9], [7, 0, 9, 8])],
        ref="""
A:
inbox
copyto 0
inbox
outbox
copyfrom 0
outbox
jump A
"""),
    dict(
        name="Rainy Summer", par_note="add and loop",
        task="Add each PAIR of inbox items together and output the sum.",
        taunt="Addition. A primitive Earth ritual.",
        tiles=[None],
        tests=[T([1, 2, 3, 4], [3, 7]), T([5, -5, 10, 2], [0, 12]), T([0, 0, 9, 1], [0, 10])],
        ref="""
A:
inbox
copyto 0
inbox
add 0
outbox
jump A
"""),
    dict(
        name="Zero Exterminator", par_note="jump if zero",
        task="Output only the items that are NOT zero. Throw the zeros away.",
        taunt="Zero is my favourite number. It is how much I care.",
        tiles=[None],
        tests=[T([0, 3, 0, 0, 5, -2], [3, 5, -2]), T([0, 0, 0], []), T([4, 0, 1], [4, 1])],
        ref="""
A:
inbox
jumpz A
outbox
jump A
"""),
    dict(
        name="Tripler Room", par_note="add to yourself",
        task="Output THREE times each inbox item.",
        taunt="Triple the items, triple the radiation.",
        tiles=[None],
        tests=[T([1, 2, 3], [3, 6, 9]), T([-1, 0, 4], [-3, 0, 12]), T([5], [15])],
        ref="""
A:
inbox
copyto 0
add 0
add 0
outbox
jump A
"""),
    dict(
        name="Absolute Positivity", par_note="jump if negative",
        task="Output the ABSOLUTE value of each item (turn negatives positive). Tile 0 already holds a 0.",
        taunt="Negative thoughts? I recommend a meltdown.",
        tiles=[0, None],
        tests=[T([-1, 2, -3, 0], [1, 2, 3, 0]), T([5, -9], [5, 9]), T([0, -4, 4], [0, 4, 4])],
        ref="""
A:
inbox
jumpn B
outbox
jump A
B:
copyto 1
copyfrom 0
sub 1
outbox
jump A
"""),
    dict(
        name="Equalizer", par_note="subtract to compare",
        task="Take the inbox in pairs. If the two items are EQUAL, output one of them. Otherwise output nothing.",
        taunt="Equal? In my reactor, nothing is equal.",
        tiles=[None],
        tests=[T([1, 1, 2, 3, 4, 4], [1, 4]), T([5, 6, 7, 7], [7]), T([0, 0, -1, -1], [0, -1])],
        ref="""
A:
inbox
copyto 0
inbox
sub 0
jumpz B
jump A
B:
copyfrom 0
outbox
jump A
"""),
    dict(
        name="Maximizer", par_note="compare pairs",
        task="Take the inbox in pairs and output the BIGGER item of each pair.",
        taunt="The bigger one wins. I am bigger. Always.",
        tiles=[None, None],
        tests=[T([1, 2, 5, 3], [2, 5]), T([-1, -3, 0, 4], [-1, 4]), T([7, 7, 2, 9], [7, 9])],
        ref="""
A:
inbox
copyto 0
inbox
copyto 1
sub 0
jumpn B
copyfrom 1
outbox
jump A
B:
copyfrom 0
outbox
jump A
"""),
    dict(
        name="Reactor Core", par_note="running total",
        task="The inbox holds groups of numbers, each group ends with a 0. For each group output the SUM (not counting the 0). Tile 0 holds a 0.",
        taunt="Running totals? My accountant cat does that. Badly.",
        tiles=[0, None],
        tests=[T([3, 4, 5, 0, 2, 2, 0], [12, 4]), T([9, 0], [9]), T([1, 1, 1, 1, 0, 6, -2, 0], [4, 4])],
        ref="""
A:
copyfrom 0
copyto 1
B:
inbox
jumpz C
add 1
copyto 1
jump B
C:
copyfrom 1
outbox
jump A
"""),
    dict(
        name="Countdown Core", par_note="count down with a tile",
        task="For each inbox number N (1 or more), output N, N-1, ... down to 1. Tile 0 holds a 1.",
        taunt="NO! Not my core! I built that with my own tentacles!",
        tiles=[1, None],
        tests=[T([3, 2], [3, 2, 1, 2, 1]), T([1], [1]), T([4], [4, 3, 2, 1]), T([2, 1, 3], [2, 1, 1, 3, 2, 1]), T([], [])],
        ref="""
A:
inbox
copyto 1
B:
outbox
copyfrom 1
sub 0
copyto 1
jumpz A
jump B
"""),
]

# ---- floors 11-40: Elleir's colour decides how many of these you must climb
ALL_LEVELS += [
    dict(
        name='Doubler', par_note='add to yourself',
        task='Output TWO times each inbox item.',
        taunt='Twice the items, twice the fun. Not for you.',
        tiles=[None],
        tests=[T([1, 2, 3], [2, 4, 6]), T([-4, 0, 5], [-8, 0, 10]), T([7], [14])],
        ref="""
A:
inbox
copyto 0
add 0
outbox
jump A
"""),
    dict(
        name='Negator', par_note='zero minus it',
        task='Output the NEGATIVE of each inbox item (5 becomes -5, -3 becomes 3). Tile 0 holds a 0.',
        taunt='Negativity is my love language.',
        tiles=[0, None],
        tests=[T([1, -2, 3], [-1, 2, -3]), T([0, 5], [0, -5]), T([-9], [9])],
        ref="""
A:
inbox
copyto 1
copyfrom 0
sub 1
outbox
jump A
"""),
    dict(
        name='Subtractor', par_note='order matters',
        task='Take the inbox in pairs. Output FIRST minus SECOND for each pair.',
        taunt='Subtraction. Taking things away. My favourite hobby.',
        tiles=[None, None],
        tests=[T([5, 3, 2, 7], [2, -5]), T([0, 0, 9, 1], [0, 8]), T([-3, -3], [0])],
        ref="""
A:
inbox
copyto 0
inbox
copyto 1
copyfrom 0
sub 1
outbox
jump A
"""),
    dict(
        name='Distance', par_note='absolute difference',
        task='Take the inbox in pairs. Output how FAR APART the two items are (always positive).',
        taunt='Distance? You are very far from beating me.',
        tiles=[None, None],
        tests=[T([2, 9, 9, 2], [7, 7]), T([4, 4, -1, 3], [0, 4]), T([0, -6], [6])],
        ref="""
A:
inbox
copyto 0
inbox
copyto 1
sub 0
jumpn B
outbox
jump A
B:
copyfrom 0
sub 1
outbox
jump A
"""),
    dict(
        name='Minimizer', par_note='compare pairs',
        task='Take the inbox in pairs and output the SMALLER item of each pair.',
        taunt='The small ones always lose. Like you.',
        tiles=[None, None],
        tests=[T([1, 2, 5, 3], [1, 3]), T([-1, -3, 0, 4], [-3, 0]), T([7, 7, 9, 2], [7, 2])],
        ref="""
A:
inbox
copyto 0
inbox
copyto 1
sub 0
jumpn B
copyfrom 0
outbox
jump A
B:
copyfrom 1
outbox
jump A
"""),
    dict(
        name='Negatives Only', par_note='jump if negative',
        task='Output only the items that are NEGATIVE. Throw away zeros and positives.',
        taunt='Be negative. It suits you.',
        tiles=[None],
        tests=[T([3, -1, 0, -8, 5], [-1, -8]), T([1, 2, 3], []), T([-2, -2], [-2, -2])],
        ref="""
A:
inbox
jumpn B
jump A
B:
outbox
jump A
"""),
    dict(
        name='Triple Sum', par_note='chain the adds',
        task='Add each TRIPLE of inbox items together and output the sum.',
        taunt='Three at once? My reactor does a thousand.',
        tiles=[None],
        tests=[T([1, 2, 3, 4, 5, 6], [6, 15]), T([0, 0, 0, 9, -9, 4], [0, 4]), T([5, 5, 5], [15])],
        ref="""
A:
inbox
copyto 0
inbox
add 0
copyto 0
inbox
add 0
outbox
jump A
"""),
    dict(
        name='Echo', par_note='say it twice',
        task='Output EACH inbox item twice in a row.',
        taunt='Echo... echo... you will lose... you will lose...',
        tiles=[None],
        tests=[T([1, 2], [1, 1, 2, 2]), T([0, -3, 4], [0, 0, -3, -3, 4, 4]), T([8], [8, 8])],
        ref="""
A:
inbox
copyto 0
outbox
copyfrom 0
outbox
jump A
"""),
    dict(
        name='Positives Only', par_note='skip zero and below',
        task='Output only items that are GREATER than zero. Throw away zeros and negatives.',
        taunt='Positive thinking? Disgusting.',
        tiles=[None],
        tests=[T([3, -1, 0, 8, -5], [3, 8]), T([-1, -2], []), T([0, 0, 4], [4])],
        ref="""
A:
inbox
jumpn A
jumpz A
outbox
jump A
"""),
    dict(
        name='Sign Check', par_note='three roads',
        task='For each item output -1 if it is negative, 0 if it is zero, and 1 if it is positive. Tile 0 holds 0, tile 1 holds 1 and tile 2 holds -1.',
        taunt='NO! My yellow core! ...You are very annoying, you know that?',
        tiles=[0, 1, -1],
        tests=[T([5, -3, 0], [1, -1, 0]), T([0, 0], [0, 0]), T([-9, 4, -1, 2], [-1, 1, -1, 1])],
        ref="""
A:
inbox
jumpz Z
jumpn N
copyfrom 1
outbox
jump A
Z:
outbox
jump A
N:
copyfrom 2
outbox
jump A
"""),
    dict(
        name='Quadrupler', par_note='double the double',
        task='Output FOUR times each inbox item.',
        taunt='Four times the radiation. Four times the pain.',
        tiles=[None],
        tests=[T([1, 2], [4, 8]), T([-3, 0, 5], [-12, 0, 20]), T([6], [24])],
        ref="""
A:
inbox
copyto 0
add 0
copyto 0
add 0
outbox
jump A
"""),
    dict(
        name='Times Five', par_note='build it up',
        task='Output FIVE times each inbox item.',
        taunt='Five fingers. Five tentacles. Five reasons you will lose.',
        tiles=[None, None],
        tests=[T([1, 2], [5, 10]), T([-2, 0, 3], [-10, 0, 15]), T([7], [35])],
        ref="""
A:
inbox
copyto 0
add 0
copyto 1
add 1
add 0
outbox
jump A
"""),
    dict(
        name='Even Finder', par_note='subtract twos',
        task='The inbox holds only positive numbers. Output only the EVEN ones. Tile 0 holds a 2.',
        taunt='Even odds? I rigged them.',
        tiles=[2, None],
        tests=[T([1, 2, 3, 4], [2, 4]), T([5, 7, 9], []), T([6, 8, 3, 10], [6, 8, 10])],
        ref="""
A:
inbox
copyto 1
B:
sub 0
jumpz C
jumpn A
jump B
C:
copyfrom 1
outbox
jump A
"""),
    dict(
        name='Odd Finder', par_note='subtract twos',
        task='The inbox holds only positive numbers. Output only the ODD ones. Tile 0 holds a 2.',
        taunt='Odd that you are still here.',
        tiles=[2, None],
        tests=[T([1, 2, 3, 4], [1, 3]), T([6, 8], []), T([5, 7, 10, 9], [5, 7, 9])],
        ref="""
A:
inbox
copyto 1
B:
sub 0
jumpz A
jumpn C
jump B
C:
copyfrom 1
outbox
jump A
"""),
    dict(
        name='Group Counter', par_note='count with a tile',
        task='The inbox holds groups, each group ends with a 0. For each group output HOW MANY items it has (not counting the 0). Tile 0 holds a 1 and tile 1 holds a 0.',
        taunt='Counting is for cats with nothing better to do.',
        tiles=[1, 0, None],
        tests=[T([5, 5, 5, 0, 9, 0], [3, 1]), T([0, 4, 4, 0], [0, 2]), T([2, 2, 2, 2, 2, 0], [5])],
        ref="""
A:
copyfrom 1
copyto 2
B:
inbox
jumpz C
copyfrom 2
add 0
copyto 2
jump B
C:
copyfrom 2
outbox
jump A
"""),
    dict(
        name='Counting Up', par_note='count with a tile',
        task='For each inbox number N (1 or more) output 1, 2, 3, ... up to N. Tile 0 holds a 1.',
        taunt='Up, up, up. Like my power bill.',
        tiles=[1, None, None],
        tests=[T([3], [1, 2, 3]), T([1, 2], [1, 1, 2]), T([4, 1], [1, 2, 3, 4, 1])],
        ref="""
A:
inbox
copyto 1
copyfrom 0
copyto 2
B:
copyfrom 2
outbox
copyfrom 1
sub 2
jumpz A
copyfrom 2
add 0
copyto 2
jump B
"""),
    dict(
        name='Triangle Sum', par_note='loop and add',
        task='For each inbox number N (1 or more) output N + (N-1) + ... + 1. Tile 0 holds a 1 and tile 4 holds a 0.',
        taunt='Triangles are the shape of my evil plans.',
        tiles=[1, None, None, None, 0],
        tests=[T([3], [6]), T([1, 4], [1, 10]), T([5], [15])],
        ref="""
A:
inbox
copyto 1
copyfrom 0
copyto 2
copyfrom 4
copyto 3
B:
copyfrom 3
add 2
copyto 3
copyfrom 1
sub 2
jumpz C
copyfrom 2
add 0
copyto 2
jump B
C:
copyfrom 3
outbox
jump A
"""),
    dict(
        name='Group Biggest', par_note='keep the best',
        task='The inbox holds groups of positive numbers, each group ends with a 0. For each group output the BIGGEST number. Tile 0 holds a 0.',
        taunt='Biggest? That is ME. Ahem. And my ego.',
        tiles=[0, None, None],
        tests=[T([3, 9, 2, 0, 5, 0], [9, 5]), T([1, 1, 1, 0], [1]), T([4, 8, 6, 12, 3, 0, 7, 0], [12, 7])],
        ref="""
A:
copyfrom 0
copyto 1
B:
inbox
jumpz E
copyto 2
sub 1
jumpn B
copyfrom 2
copyto 1
jump B
E:
copyfrom 1
outbox
jump A
"""),
    dict(
        name='Reverse Sub', par_note='flip then take',
        task='Take the inbox in pairs. Output SECOND minus FIRST, then FIRST minus SECOND.',
        taunt='Backwards and forwards. Like your failed attempts.',
        tiles=[None, None],
        tests=[T([5, 3], [-2, 2]), T([0, 4, 1, 1], [4, -4, 0, 0]), T([-2, 6], [8, -8])],
        ref="""
A:
inbox
copyto 0
inbox
copyto 1
sub 0
outbox
copyfrom 0
sub 1
outbox
jump A
"""),
    dict(
        name='Multiplier', par_note='repeat the add',
        task='Take the inbox in pairs of positive numbers. Output FIRST times SECOND. Tile 3 holds a 0 and tile 4 holds a 1.',
        taunt='NOOO! My red core! It took me a thousand years to build!',
        tiles=[None, None, None, 0, 1],
        tests=[T([3, 4], [12]), T([2, 5, 6, 1], [10, 6]), T([1, 1, 7, 3], [1, 21])],
        ref="""
A:
inbox
copyto 0
inbox
copyto 1
copyfrom 3
copyto 2
B:
copyfrom 2
add 0
copyto 2
copyfrom 1
sub 4
copyto 1
jumpz C
jump B
C:
copyfrom 2
outbox
jump A
"""),
    dict(
        name='Squarer', par_note='multiply by itself',
        task='For each inbox number N (1 or more) output N times N. Tile 3 holds a 0 and tile 4 holds a 1.',
        taunt='Squares. The only shape I trust.',
        tiles=[None, None, None, 0, 1],
        tests=[T([3], [9]), T([1, 4], [1, 16]), T([5, 2], [25, 4])],
        ref="""
A:
inbox
copyto 0
copyto 1
copyfrom 3
copyto 2
B:
copyfrom 2
add 0
copyto 2
copyfrom 1
sub 4
copyto 1
jumpz C
jump B
C:
copyfrom 2
outbox
jump A
"""),
    dict(
        name='Group Smallest', par_note='keep the least',
        task='The inbox holds groups of positive numbers, each group ends with a 0. For each group output the SMALLEST number. Tile 0 holds a 100.',
        taunt='Small is what you are about to be.',
        tiles=[100, None, None],
        tests=[T([3, 9, 2, 0, 5, 0], [2, 5]), T([8, 8, 8, 0], [8]), T([9, 4, 6, 12, 3, 0, 7, 0], [3, 7])],
        ref="""
A:
copyfrom 0
copyto 1
B:
inbox
jumpz E
copyto 2
sub 1
jumpn S
jump B
S:
copyfrom 2
copyto 1
jump B
E:
copyfrom 1
outbox
jump A
"""),
    dict(
        name='Sorter', par_note='smaller first',
        task='Take the inbox in pairs. Output the SMALLER item first, then the BIGGER one.',
        taunt="Sorting? I sort my enemies into 'defeated' and 'about to be'.",
        tiles=[None, None],
        tests=[T([5, 2], [2, 5]), T([1, 9, 8, 3], [1, 9, 3, 8]), T([4, 4, -1, 0], [4, 4, -1, 0])],
        ref="""
A:
inbox
copyto 0
inbox
copyto 1
sub 0
jumpn B
copyfrom 0
outbox
copyfrom 1
outbox
jump A
B:
copyfrom 1
outbox
copyfrom 0
outbox
jump A
"""),
    dict(
        name='Running Sum', par_note='remember the total',
        task='Output a RUNNING TOTAL: for each inbox item, output the sum of all items so far. Tile 0 holds a 0.',
        taunt='Totals? My total is: you losing.',
        tiles=[0, None],
        tests=[T([1, 2, 3, 4], [1, 3, 6, 10]), T([5, -5, 2], [5, 0, 2]), T([9], [9])],
        ref="""
copyfrom 0
copyto 1
A:
inbox
add 1
copyto 1
outbox
jump A
"""),
    dict(
        name='Countdown Zero', par_note='count to zero',
        task='For each inbox number N (0 or more) output N, N-1, ... down to 0. Tile 0 holds a 1.',
        taunt='Counting down to your defeat. 3... 2... 1...',
        tiles=[1, None],
        tests=[T([3], [3, 2, 1, 0]), T([0, 2], [0, 2, 1, 0]), T([1, 1], [1, 0, 1, 0])],
        ref="""
A:
inbox
copyto 1
B:
outbox
copyfrom 1
jumpz A
sub 0
copyto 1
jump B
"""),
    dict(
        name='Fibonacci', par_note='two running values',
        task='For each inbox number N (2 or more) output the first N Fibonacci numbers: 1, 1, 2, 3, 5, ... Tile 0 holds a 1.',
        taunt='Fibonacci? Even my spaceship is spiral-shaped.',
        tiles=[1, None, None, None, None],
        tests=[T([3], [1, 1, 2]), T([5], [1, 1, 2, 3, 5]), T([2, 4], [1, 1, 1, 1, 2, 3])],
        ref="""
A:
inbox
copyto 1
copyfrom 0
copyto 2
copyto 3
outbox
copyfrom 0
outbox
copyfrom 1
sub 0
copyto 1
sub 0
copyto 1
B:
copyfrom 1
jumpz A
copyfrom 2
add 3
copyto 4
outbox
copyfrom 3
copyto 2
copyfrom 4
copyto 3
copyfrom 1
sub 0
copyto 1
jump B
"""),
    dict(
        name='Sum Of Squares', par_note='square then add',
        task='Take the inbox in pairs of positive numbers. Output FIRST squared plus SECOND squared. Tile 5 holds a 0 and tile 6 holds a 1.',
        taunt='Squares, squares, everywhere. Welcome to my nightmare.',
        tiles=[None, None, None, None, None, 0, 1],
        tests=[T([3, 4], [25]), T([1, 1, 2, 2], [2, 8]), T([5, 1], [26])],
        ref="""
A:
inbox
copyto 0
copyto 1
copyfrom 5
copyto 3
B:
copyfrom 3
add 0
copyto 3
copyfrom 1
sub 6
copyto 1
jumpz C
jump B
C:
inbox
copyto 0
copyto 1
D:
copyfrom 3
add 0
copyto 3
copyfrom 1
sub 6
copyto 1
jumpz E
jump D
E:
copyfrom 3
outbox
jump A
"""),
    dict(
        name='Remainder Three', par_note='mod by subtracting',
        task='For each inbox number N (0 or more) output the REMAINDER when N is divided by 3. Tile 0 holds a 3.',
        taunt='Leftovers. Like the scraps of your hopes.',
        tiles=[3, None],
        tests=[T([7], [1]), T([3, 0, 5, 9], [0, 0, 2, 0]), T([10, 11], [1, 2])],
        ref="""
A:
inbox
copyto 1
B:
sub 0
jumpn C
copyto 1
jump B
C:
copyfrom 1
outbox
jump A
"""),
    dict(
        name='Divide By Two', par_note='count the halves',
        task='For each inbox number N (even, 0 or more) output N divided by 2. Tile 0 holds a 2, tile 1 holds a 1 and tile 4 holds a 0.',
        taunt='Divide and conquer. I invented that.',
        tiles=[2, 1, None, None, 0],
        tests=[T([8], [4]), T([0, 6, 2], [0, 3, 1]), T([10, 4], [5, 2])],
        ref="""
A:
inbox
copyto 2
copyfrom 4
copyto 3
B:
copyfrom 2
jumpz C
sub 0
copyto 2
copyfrom 3
add 1
copyto 3
jump B
C:
copyfrom 3
outbox
jump A
"""),
    dict(
        name='GCD Reactor', par_note='the grand finale',
        task='Take the inbox in pairs of positive numbers. Output the GREATEST COMMON DIVISOR of each pair (subtract the smaller from the bigger until they are equal).',
        taunt='NOOO! Not the final reactor! I put EVERYTHING into it!!',
        tiles=[None, None],
        tests=[T([12, 8], [4]), T([9, 6, 7, 7], [3, 7]), T([5, 1, 10, 15], [1, 5]), T([21, 14], [7])],
        ref="""
A:
inbox
copyto 0
inbox
copyto 1
L:
copyfrom 0
sub 1
jumpz D
jumpn S
copyto 0
jump L
S:
copyfrom 1
sub 0
copyto 1
jump L
D:
copyfrom 0
outbox
jump A
"""),
]

for _lv in ALL_LEVELS:
    _lv["ref_prog"] = parse(_lv["ref"])

# the floors of the CURRENT fight (the boss window fills this in from Elleir's colour: 10 / 20 / 30 / 40)
LEVELS = list(ALL_LEVELS[:10])


def use_levels(n):
    """Green = 10 floors, yellow = 20, red = 30, violet = 40."""
    n = max(1, min(len(ALL_LEVELS), int(n)))
    LEVELS[:] = ALL_LEVELS[:n]


def par_for(level):
    """(par_steps, par_size) taken from the reference solution on the first (visible) test."""
    prog = level["ref_prog"]
    r = run_silent(prog, level["tests"][0], level["tiles"])
    return r["steps"], program_size(prog)


def judge(level, prog, extra_tiles=0):
    """Runs a program against every test of the level.

    Returns dict(ok, results, first_fail) where results[i] is run_silent's dict.
    """
    tiles = list(level["tiles"]) + [None] * extra_tiles
    results = [run_silent(prog, t, tiles) for t in level["tests"]]
    first_fail = next((i for i, r in enumerate(results) if not r["ok"]), None)
    return dict(ok=first_fail is None, results=results, first_fail=first_fail)


def stars_for(level, prog, steps):
    par_steps, par_size = par_for(level)
    stars = 1
    if steps <= par_steps:
        stars += 1
    if program_size(prog) <= par_size:
        stars += 1
    return stars


# ====================================================================================================
# ===== SECTION: heroes.py
# ====================================================================================================
"""heroes.py - shared data for the Elleir fight: hero rangers and the five meltdown outcomes."""
import random

HEROES = {
    "jiji": dict(name="Jiji", color="#e63946", role="Red Ranger", power="Shadow Hint", sym="★",
                 desc="Reveals up to 3 lines of the model answer on every level.",
                 quote="Leave the sneaking to me. I'll shadow the answer!", catch="SHADOW STRIKE!",
                 fur="#3a3a52", hearts=5),
    "lily": dict(name="Lily", color="#ff6fa5", role="Pink Ranger", power="Heart Light", sym="♥",
                 desc="7 hearts instead of 5, plus one full heal per level.",
                 quote="Nobody gets left behind. I'll keep our hearts glowing!", catch="HEART LIGHT!",
                 fur="#fffaf2", hearts=7),
    "oscar": dict(name="Oscar", color="#3a86ff", role="Blue Ranger", power="Cart Shortcut", sym="◆",
                  desc="Unlocks bump+ / bump- blocks. Can skip ONE level in the whole fight.",
                  quote="I know a shortcut. My cart has a turbo button!", catch="TURBO CART!",
                  fur="#f4a259", hearts=5),
    "marites": dict(name="Marites", color="#ffd60a", role="Yellow Ranger", power="Total Gossip", sym="✦",
                    desc="Sees every hidden test, and failures show the exact input, expected and got.",
                    quote="Sis, I know EVERYTHING. Even the secret tests!", catch="TOTAL GOSSIP!",
                    fur="#b5838d", hearts=5),
    "alice": dict(name="Alice", color="#9d4edd", role="Violet Ranger", power="Spell Check", sym="✧",
                  desc="Errors point to the exact line. Time Rewind steps backwards.",
                  quote="Mistakes are just spells cast wrong. I can rewind them.", catch="TIME REWIND!",
                  fur="#c77dff", hearts=5),
}
HERO_ORDER = ["jiji", "lily", "oscar", "marites", "alice"]

# the 1% meltdown: which outcome? (weights are percent of the 1%)
KINDS = {
    "green": dict(name="Green", color="#39ff14", weight=50.0, mult=1.0, levels=10, hearts_off=0, tag="EASY"),
    "yellow": dict(name="Yellow", color="#ffe600", weight=25.0, mult=1.5, levels=20, hearts_off=1, tag="HARD"),
    "red": dict(name="Red", color="#ff3b3b", weight=12.5, mult=2.0, levels=30, hearts_off=2, tag="DIFFICULT"),
    "violet": dict(name="Violet", color="#b44cff", weight=6.25, mult=3.0, levels=40, hearts_off=3, tag="IMPOSSIBLE"),
    "leave": dict(name="Scared", color="#ffffff", weight=6.25, mult=1.0, levels=0, hearts_off=0, tag="SCARED"),
}
# how wild the heroes' transformations and Elleir's aura get (0 = calm ... 3 = wild)
KIND_TIER = {"green": 0, "yellow": 1, "red": 2, "violet": 3, "leave": 2}
KIND_ORDER = ["green", "yellow", "red", "violet", "leave"]


def roll_kind(rng=random):
    return rng.choices(KIND_ORDER, weights=[KINDS[k]["weight"] for k in KIND_ORDER])[0]


# ====================================================================================================
# ===== SECTION: bossfx.py
# ====================================================================================================
"""bossfx.py - the animated half of the boss fight.

The hero is an actual worker now: pressing Play makes them WALK to the inbox, pick the item up, carry it over a floor
tile, add/subtract in their hands and walk to the outbox to put it down. Also holds the instruction tooltips and
the one-off animations for each hero's special ability."""
import math
import random

import sandbox_game as _fn
from sandbox_game import OUT, GOLD, CREAM, mix, rrect, outlined

TOP = 345

OP_INFO = {
    "inbox": ("INBOX", "Take the NEXT item from the IN belt and hold it in your hand. When the belt is empty your shift is over.",
              "Your hand must be empty-handed or you drop what you held."),
    "outbox": ("OUTBOX", "Put the item in your hand onto the OUT belt. Your hand is empty afterwards.",
               "Needs something in your hand."),
    "copyfrom": ("COPYFROM [tile]", "Copy the number lying on that floor tile into your hand. The tile keeps its number.",
                 "Click the number box to pick the tile. Right-click goes backwards."),
    "copyto": ("COPYTO [tile]", "Copy the number in your hand onto a floor tile so you can remember it. Your hand keeps it too.",
               "Floor tiles are your memory."),
    "add": ("ADD [tile]", "Add the number on that tile to your hand:  hand = hand + tile.",
            "Needs a number in your hand AND on the tile."),
    "sub": ("SUB [tile]", "Subtract the tile from your hand:  hand = hand - tile.",
            "Great for testing: hand - tile = 0 when they match."),
    "bump+": ("BUMP+ [tile]", "Oscar's shortcut: add 1 to the tile, and the new number also goes into your hand.",
              "One block instead of three."),
    "bump-": ("BUMP- [tile]", "Oscar's shortcut: subtract 1 from the tile; the new number also goes into your hand.",
              "Perfect for countdowns."),
    "jump": ("JUMP [label]", "Always go to the matching LABEL. Put it at the end to repeat your program again and again.",
             "The loop stops when INBOX finds the belt empty."),
    "jumpz": ("JUMP IF ZERO [label]", "Go to the LABEL only if the number in your hand is 0. Otherwise keep going down.",
              "Needs something in your hand."),
    "jumpn": ("JUMP IF NEG [label]", "Go to the LABEL only if the number in your hand is below 0 (negative).",
              "Needs something in your hand."),
    "label": ("LABEL [letter]", "A named spot in your program. JUMP blocks come back here. It costs no step.",
              "Click the letter to rename it."),
}


class BossFX:
    # ------------------------------------------------------------------ state
    def fx_init(self):
        self.wpos = None
        self.tasks = []            # queue of things the worker still has to do (walk / reach / wait / call)
        self.cur = None
        self.ov = {}               # what the SCREEN shows while an action plays (hand value, hidden tile ...)
        self.slide = 0.0
        self.pop = None
        self.hop = 0.0
        self.fxs = []
        self.hover_op = None
        self.flash_tile = None
        self.facing = 1
        self.help_tab = 0
        self.moving = False
        self.walk_dir = "h"

    def fx_reset(self):
        self.tasks = []
        self.cur = None
        self.ov = {}
        self.slide = 0.0
        self.pop = None
        self.hop = 0.0
        self.flash_tile = None
        self.fx_go_home()

    def fx_busy(self):
        return bool(self.cur or self.tasks)

    def fx_go_home(self):
        """Walk back to the middle of the room (only along straight left/right/up/down lines)."""
        if self.wpos is None:
            return
        r = self._rest()
        if abs(self.wpos[0] - r[0]) > 1 or abs(self.wpos[1] - r[1]) > 1:
            self.tasks.append(dict(kind="walk", to=r))

    def _lw(self):
        return getattr(self, "W", 1100) - 330

    def _rest(self):
        return (self._lw() / 2 + 10, TOP + 140)

    # ------------------------------------------------------------------ places
    def _pos_inbox(self):
        return (65, TOP + 30)

    def _pos_tile(self, i):
        n = len(self.machine.floor) if self.machine else len(self.level["tiles"])
        cx0 = self._lw() / 2 - (n * 66) / 2 + 20
        return (cx0 + i * 66 + 29, TOP + 49)

    def _pos_out(self, k):
        ox = self._lw() - 130
        return (ox + 19, TOP + 16 + k * 34 + 14)

    def _st_in(self):
        return (128, TOP + 54)

    def _st_tile(self, i):
        return (self._pos_tile(i)[0], TOP + 112)

    def _st_out(self, k):
        ox = self._lw() - 130
        return (ox - 48, max(TOP + 62, min(TOP + 150, TOP + 16 + k * 34 + 14)))

    def _stand(self, where):                    # kept for the fast mode's "jump straight there"
        if where == "in":
            return self._st_in()
        if where == "out":
            return self._st_out(len(self.machine.outbox) - 1 if self.machine and self.machine.outbox else 0)
        if isinstance(where, tuple):
            return self._st_tile(where[1])
        return None

    CORRIDOR = TOP + 158                        # the walkway below the tiles: everything long-distance goes along it

    def _manhattan(self, a, b):
        """Waypoints from a to b made ONLY of horizontal and vertical legs: down to the walkway, along it, up again."""
        pts, cur = [], a

        def add(p):
            nonlocal cur
            if abs(p[0] - cur[0]) > 0.5 or abs(p[1] - cur[1]) > 0.5:
                pts.append(p)
                cur = p
        same_row = abs(a[1] - b[1]) < 0.5 and a[1] >= TOP + 100
        same_col = abs(a[0] - b[0]) < 0.5
        if same_row or same_col:
            add(b)
        else:
            add((a[0], self.CORRIDOR))
            add((b[0], self.CORRIDOR))
            add(b)
        return pts

    # ------------------------------------------------------------------ events from the machine
    def fx_event(self, ev, before=None):
        """After every machine step: queue what the worker does (walk, reach, grab / drop) for it."""
        m = self.machine
        if not m or not ev:
            return
        self.fx_ell("tap")
        where = ev.get("where")
        try:
            op = m.prog[ev["line"]]["op"]
        except Exception:
            op = None
        before_hand = before[0] if before else None
        before_floor = before[1] if before else list(m.floor)
        if self.mode == "fast":                       # no theatre in fast mode: just stand where the work happens
            st = self._stand(where)
            if st and self.wpos:
                self.wpos = st
            self.ov = {}
            self.tasks = []
            self.cur = None
            return
        if self.wpos is None:
            self.wpos = self._rest()
        T = self.tasks
        ov = self.ov
        ov.clear()
        ov["hand"] = before_hand

        def walk(p):
            T.append(dict(kind="walk", to=p))

        def reach(target, mode, act=None):
            T.append(dict(kind="reach", target=target, mode=mode, act=act, age=0, done=False))

        def call(fn):
            T.append(dict(kind="call", fn=fn))

        def wait(n):
            T.append(dict(kind="wait", n=n))

        if where == "in":
            if ev.get("ended"):
                walk(self._st_in())
                call(lambda: (setattr(self, "pop", dict(text="Inbox empty!", col="#9ee6a8", age=0)), setattr(self, "hop", 1.0)))
                wait(14)
            else:
                v = m.hand
                ov["ghost"] = v                       # the item is still lying on the belt until the hands close on it
                self.slide = 1.0

                def grab_in(v=v):
                    ov["hand"] = v
                    ov.pop("ghost", None)
                walk(self._st_in())
                reach(self._pos_inbox(), "grab", grab_in)
        elif where == "out":
            k = len(m.outbox) - 1
            ov["out_hide"] = k

            def drop_out():
                ov["hand"] = None
                ov.pop("out_hide", None)
                self._spark_out(k)
            walk(self._st_out(k))
            reach(self._pos_out(k), "drop", drop_out)
        elif isinstance(where, tuple):
            i = where[1]
            ov["tile"] = (i, before_floor[i])
            newhand, newtile = m.hand, m.floor[i]
            tp = self._pos_tile(i)

            def flash():
                self.flash_tile = [i, 0]
                ov.pop("tile", None)
            if op == "copyto":
                def act():
                    flash()
                walk(self._st_tile(i))
                reach(tp, "stay", act)
            elif op == "copyfrom":
                ov.pop("tile", None)

                def act():
                    ov["hand"] = newhand
                    self.flash_tile = [i, 0]
                walk(self._st_tile(i))
                reach(tp, "grab", act)
            elif op in ("add", "sub"):
                ov.pop("tile", None)
                sign = "+" if op == "add" else "-"
                tv = m.floor[i]

                def act():
                    ov["hand"] = newhand
                    self.flash_tile = [i, 0]
                    self.pop = dict(text=f"{sign}{tv} = {newhand}", col="#ffcf70", age=0)
                walk(self._st_tile(i))
                reach(tp, "stay", act)
            else:                                      # bump+ / bump-
                def act():
                    ov["hand"] = newhand
                    flash()
                    self.pop = dict(text=("+1" if op == "bump+" else "-1"), col="#ffe066", age=0, at="tile", idx=i)
                walk(self._st_tile(i))
                reach(tp, "stay", act)
        else:
            if op in ("jump", "jumpz", "jumpn"):
                call(lambda: (setattr(self, "hop", 1.0), setattr(self, "pop", dict(text="\u21ba jump!", col="#8fb8ff", age=0))))
                wait(10)
        wait(2)
        call(lambda: self.ov.clear())

    def _spark_out(self, k):
        try:
            self._spark(self._pos_out(k), "#58b368")
        except Exception:
            pass

    # ------------------------------------------------------------------ per-frame update
    WALK_H = 9.0
    WALK_V = 7.5
    R_OUT, R_HOLD, R_BACK = 9, 5, 9

    def fx_tick(self):
        if self.wpos is None:
            self.wpos = self._rest()
        self.moving = False
        guard = 0
        while guard < 8:
            guard += 1
            if self.cur is None:
                if not self.tasks:
                    break
                self.cur = self.tasks.pop(0)
                c = self.cur
                if c["kind"] == "walk":
                    c["pts"] = self._manhattan(self.wpos, c["to"])
                elif c["kind"] == "reach":
                    c["age"] = 0
            c = self.cur
            k = c["kind"]
            if k == "call":
                try:
                    c["fn"]()
                except Exception:
                    pass
                self.cur = None
                continue
            if k == "wait":
                c["n"] -= 1
                if c["n"] <= 0:
                    self.cur = None
                break
            if k == "walk":
                if not c["pts"]:
                    self.cur = None
                    continue
                tx, ty = c["pts"][0]
                x, y = self.wpos
                dx, dy = tx - x, ty - y
                if abs(dx) > 0.5:                       # horizontal leg
                    step = min(abs(dx), self.WALK_H)
                    x += step if dx > 0 else -step
                    y = ty if abs(dy) < 0.5 else y
                    self.facing = 1 if dx > 0 else -1
                    self.walk_dir = "h"
                else:                                   # vertical leg
                    step = min(abs(dy), self.WALK_V)
                    y += step if dy > 0 else -step
                    x = tx
                    self.walk_dir = "v"
                self.wpos = (x, y)
                self.moving = True
                if abs(tx - x) < 0.5 and abs(ty - y) < 0.5:
                    self.wpos = (tx, ty)
                    c["pts"].pop(0)
                break
            if k == "reach":
                c["age"] += 1
                if c["age"] == self.R_OUT + 1 and not c["done"]:
                    c["done"] = True
                    if c["act"]:
                        try:
                            c["act"]()
                        except Exception:
                            pass
                if c["age"] >= self.R_OUT + self.R_HOLD + self.R_BACK:
                    self.cur = None
                break
        if "ghost" not in self.ov:
            self.slide *= 0.62
        if self.slide < 0.02:
            self.slide = 0.0
        if self.pop:
            self.pop["age"] += 1
            if self.pop["age"] > 26:
                self.pop = None
        if self.hop > 0:
            self.hop = max(0.0, self.hop - 0.09)
        if self.flash_tile:
            self.flash_tile[1] += 1
            if self.flash_tile[1] > 10:
                self.flash_tile = None
        for e in self.fxs:
            e["age"] += 1
        self.fxs = [e for e in self.fxs if e["age"] < e["life"]]

    # ------------------------------------------------------------------ drawing the pieces
    def fx_hidden(self):
        return dict(hand=False, out=self.ov.get("out_hide", -1), tile=-1)

    def fx_tile_value(self, i, v):
        t = self.ov.get("tile")
        if t and t[0] == i:
            return t[1]
        return v

    def _hand_center(self):
        x, y = self.wpos
        return (x, y + 62 + self._bob())

    def _bob(self):
        if self.moving:
            return -abs(math.sin(self.t * 0.9)) * 5
        b = 2 * ((self.t // 5) % 2)
        if self.hop > 0:
            b -= math.sin(math.pi * (1 - self.hop)) * 16
        return b

    def _reach_state(self):
        """(e, mode, box_moves_with_hands) for the reach that is playing right now, e = how far the arms are out 0..1."""
        c = self.cur
        if not c or c["kind"] != "reach":
            return None
        a = c["age"]
        o, h, b = self.R_OUT, self.R_HOLD, self.R_BACK
        ease = lambda u: 0.5 - 0.5 * math.cos(math.pi * max(0.0, min(1.0, u)))
        if a <= o:
            e = ease(a / o)
        elif a <= o + h:
            e = 1.0
        else:
            e = 1.0 - ease((a - o - h) / b)
        return e, c["mode"], c["done"], c["target"]

    def fx_draw_worker(self, hand=None):
        cv = self.cv
        m = self.machine
        x, y = self.wpos
        bob = self._bob()
        hv = self.ov["hand"] if "hand" in self.ov else (m.hand if m else None)
        hero = HEROES[self.hero]
        cv.create_oval(x - 26, y + 50, x + 26, y + 60, fill=mix("#000000", "#1d2f3d", 0.5), outline="")
        # feet that really step while walking
        step = math.sin(self.t * 0.9) * 5 if self.moving else 0
        for sx, ph in ((-9, 1), (9, -1)):
            cv.create_oval(x + sx - 6, y + 44 + bob * 0.3 + (step * ph if self.walk_dir == "h" else abs(step) * ph * 0.5),
                           x + sx + 6, y + 53 + bob * 0.3, fill=hero["fur"], outline=OUT, width=2)
        self._cat(x, y + bob, 1.7, self.hero)
        sw = math.sin(self.t * 0.35) * 8
        cv.create_line(x - 18 * self.facing * -1, y + 30 + bob, x - 30 * self.facing * -1, y + 26 + bob + sw * 0.4,
                       x - 34 * self.facing * -1, y + 12 + bob + sw, smooth=True, fill=hero["fur"],
                       width=5, capstyle="round")
        rest = (x, y + 62 + bob)
        rs = self._reach_state()
        hp, both, box_at_hands = rest, True, hv is not None
        if rs:
            e, mode, done, target = rs
            hp = (rest[0] + (target[0] - rest[0]) * e, rest[1] + (target[1] - rest[1]) * e)
            if mode == "stay":
                both = False
                hp_arm = hp
                hp = rest
            if mode == "drop":
                box_at_hands = hv is not None          # the box travels in the hands until it is let go
            elif mode == "grab":
                box_at_hands = hv is not None and done  # only after the hands closed on it
            else:
                box_at_hands = hv is not None
        else:
            hp_arm = None
        # arms: shoulders -> hands
        col = hero["color"]
        sh_l, sh_r = (x - 22, y + 36 + bob), (x + 22, y + 36 + bob)
        if both:
            hl, hr = (hp[0] - 15, hp[1] - 8), (hp[0] + 15, hp[1] - 8)
        else:
            hl, hr = (x - 24, y + 56 + bob), hp_arm
        for sh, hd in ((sh_l, hl), (sh_r, hr)):
            cv.create_line(sh[0], sh[1], hd[0], hd[1], fill=OUT, width=9, capstyle="round")
            cv.create_line(sh[0], sh[1], hd[0], hd[1], fill=col, width=5, capstyle="round")
            cv.create_oval(hd[0] - 5, hd[1] - 5, hd[0] + 5, hd[1] + 5, fill="#ffffff", outline=OUT, width=2)
        if hv is not None:
            bp = hp if (rs and rs[1] in ("drop", "grab") and box_at_hands) else rest
            self._box(bp[0] - 20, bp[1] - 14, hv, "#fff1a8", small=True)
        elif not rs and not self.fx_busy():
            cv.create_text(x, y + 82, text="(hand empty)", fill="#7e93a3", font=(_fn.UI_FONT, 9))

    def fx_draw_flight(self):
        """The item that is still lying on the inbox belt until the worker's hands close on it."""
        g = self.ov.get("ghost")
        if g is not None:
            self._box(46, TOP + 16, g, "#d8c8a0")

    def fx_draw_pop(self):
        p = self.pop
        if not p:
            return
        age = p["age"]
        if p.get("at") == "tile":
            x, y = self._pos_tile(p["idx"])
            y -= 34
        else:
            x, y = self.wpos
            y -= 40
        y -= age * 1.6
        scale = 1.0 + max(0.0, 0.5 - age / 6.0)
        col = mix(p["col"], "#14202b", max(0.0, (age - 14) / 12.0))
        outlined(self.cv, x, y, p["text"], int(12 * scale), col, anchor="center", thick=2)

    def fx_draw_tile_flash(self, i, x, y):
        ft = self.flash_tile
        if ft and ft[0] == i:
            a = 1 - ft[1] / 10.0
            self.cv.create_rectangle(x - 3, y - 3, x + 61, y + 61, fill="", outline=mix("#14202b", "#ffe066", a), width=3)

    # ------------------------------------------------------------------ hero abilities
    def fx_ability(self, kind):
        life = dict(hint=60, heal=70, skip=46, rewind=44, gossip=60).get(kind, 50)
        self.fx_ell("startle")
        seed = random.random() * 10
        self.fxs.append(dict(kind=kind, age=0, life=life, seed=seed))

    def fx_draw_abilities(self):
        cv = self.cv
        W, H = getattr(self, "W", 1100), getattr(self, "H", 720)
        wx, wy = self.wpos if self.wpos else self._rest()
        for e in self.fxs:
            a, life, k = e["age"], e["life"], e["kind"]
            u = a / life
            fade = 1 - u
            if k == "heal":
                col = "#ff9ecb"
                for r in range(3):
                    ru = (u * 1.4 - r * 0.22)
                    if 0 < ru < 1:
                        rad = 18 + ru * 120
                        cv.create_oval(wx - rad, wy + 20 - rad * 0.5, wx + rad, wy + 20 + rad * 0.5, outline=mix("#14202b", col, 1 - ru),
                                       width=4 - int(ru * 3), fill="")
                rnd = random.Random(int(e["seed"] * 100))
                for n in range(9):
                    t0 = n * 0.07
                    hu = u - t0
                    if 0 < hu < 0.7:
                        hx = wx + rnd.uniform(-46, 46) + math.sin(hu * 9 + n) * 8
                        hy = wy + 40 - hu * 170
                        outlined(cv, hx, hy, "♥", int(10 + 8 * rnd.random()), mix("#14202b", "#ff6f9a", 1 - hu / 0.7), anchor="center", thick=1)
                # hearts HUD bursts
                if a < 20:
                    for i in range(self._max_hearts()):
                        hx = 30 + i * 26 + 9
                        cv.create_oval(hx - 14, 200 - 14 - a, hx + 14, 200 + 14 - a, outline=mix("#14202b", "#ff9ecb", 1 - a / 20),
                                       width=2, fill="")
            elif k == "hint":
                lw = self._lw()
                tx, ty = lw + 150, 210
                # a shadow cat silhouette swells behind the worker, eyes glowing
                s = min(1.0, a / 8) * (1 - max(0, (a - 44) / 16))
                for rr in (46, 36):
                    cv.create_oval(wx - rr * s, wy + 8 - rr * s * 0.9, wx + rr * s, wy + 8 + rr * s * 0.9,
                                   outline=mix("#14202b", "#2b0b1f", 0.9 - (46 - rr) / 40), width=3, fill="")
                for sx in (-1, 1):
                    ex, ey = wx + sx * 13, wy - 6
                    cv.create_oval(ex - 5 * s, ey - 4 * s, ex + 5 * s, ey + 4 * s, fill="#ff4d6d", outline="")
                    n = 7
                    for j in range(n):
                        bu = ((a * 0.06) + j / n) % 1.0
                        bx = ex + (tx - ex) * bu
                        by = ey + (ty - ey) * bu - math.sin(math.pi * bu) * 24
                        cv.create_oval(bx - 3, by - 3, bx + 3, by + 3, fill=mix("#14202b", "#ff8fa3", fade), outline="")
                if 20 < a < 56:
                    pulse = (a - 20) / 36
                    cv.create_rectangle(lw + 8, 36, W - 8, H - 100, outline=mix("#1a2a36", "#ff8fa3", 1 - pulse), width=3, fill="")
                outlined(cv, wx, wy - 62 - a * 0.6, "HINT!", 13, mix("#14202b", "#ffd6dd", fade), anchor="center", thick=2)
            elif k == "skip":
                x = -80 + (W + 160) * min(1.0, u * 1.15)
                y = wy + 30
                for n in range(8):
                    cv.create_line(x - 70 - n * 14, y - 14 + n * 4, x - 20 - n * 14, y - 14 + n * 4, fill=mix("#14202b", "#ffe066", fade * 0.9), width=2)
                cv.create_rectangle(x - 34, y - 26, x + 22, y + 10, fill="#c98b3a", outline=OUT, width=3)
                cv.create_rectangle(x - 34, y - 26, x + 22, y - 18, fill="#e0a850", outline=OUT, width=2)
                for wxx in (-20, 8):
                    cv.create_oval(x + wxx - 9, y + 2, x + wxx + 9, y + 20, fill="#37414d", outline=OUT, width=3)
                outlined(cv, x - 6, y - 44, "SHORTCUT!", 12, "#fff3b0", anchor="center", thick=2)
            elif k == "rewind":
                col = "#c77dff"
                for r in range(3):
                    rad = 30 + r * 18
                    st = -(a * 22) % 360
                    cv.create_arc(wx - rad, wy + 10 - rad, wx + rad, wy + 10 + rad, start=st + r * 70, extent=250,
                                  style="arc", outline=mix("#14202b", col, fade), width=4 - r)
                for g in range(1, 5):                         # ghost trail sliding backwards
                    gx = wx + g * 18 * (1 - u)
                    cv.create_oval(gx - 14, wy - 14, gx + 14, wy + 14, fill="", outline=mix("#14202b", col, fade * (1 - g / 5)), width=2)
                outlined(cv, wx, wy - 62, "<< REWIND", 12, mix("#14202b", "#e6ccff", fade), anchor="center", thick=2)
            elif k == "gossip":
                rnd = random.Random(int(e["seed"] * 100))
                for n, word in enumerate(("psst!", "alam mo ba?", "sis!")):
                    bu = u * 1.5 - n * 0.2
                    if 0 < bu < 1:
                        bx = wx + (n - 1) * 70
                        by = wy - 40 - bu * 80
                        w = 11 * len(word) + 14
                        rrect(cv, bx - w / 2, by - 12, bx + w / 2, by + 12, 8, fill="#fff3b0", outline=OUT, width=2)
                        cv.create_text(bx, by, text=word, fill="#5a2a00", font=(_fn.UI_FONT, 9, "bold"))

    # ------------------------------------------------------------------ instruction tooltips
    def fx_tooltip(self, w, h):
        op = self.hover_op
        if not op or op not in OP_INFO:
            return
        title, body, tip = OP_INFO[op]
        mx, my = self.mouse
        bw, bh = 300, 118
        x = max(8, min(w - bw - 8, mx - bw - 14))
        y = max(8, min(h - bh - 8, my - 10))
        cv = self.cv
        rrect(cv, x + 3, y + 4, x + bw + 3, y + bh + 4, 10, fill="#05080c", outline="")
        rrect(cv, x, y, x + bw, y + bh, 10, fill="#f6f1de", outline=OUT, width=3)
        cv.create_rectangle(x + 3, y + 3, x + bw - 3, y + 26, fill=OP_COLORS.get(op, "#cfd8dc"), outline="")
        cv.create_text(x + 12, y + 15, anchor="w", text=title, fill="#101820" if op in ("label", "bump+", "bump-", "inbox", "outbox") else "white",
                       font=(_fn.UI_FONT, 10, "bold"))
        cv.create_text(x + 12, y + 34, anchor="nw", width=bw - 24, text=body, fill="#1d2630", font=(_fn.UI_FONT, 9))
        cv.create_text(x + 12, y + bh - 8, anchor="sw", width=bw - 24, text="Tip: " + tip, fill="#6a4a00",
                       font=(_fn.UI_FONT, 8, "bold"))

    def fx_draw_guide(self, w, h):
        """Help tab 2: every block explained."""
        cv = self.cv
        pw, ph = 720, h - 110
        x, y = w / 2 - pw / 2, 24
        rrect(cv, x, y, x + pw, y + ph, 14, fill=self.PANEL_BG if hasattr(self, "PANEL_BG") else "#1d2f3d", outline=OUT, width=3)
        cv.create_text(x + 20, y + 16, anchor="w", text="Every block, explained", fill=GOLD, font=(_fn.UI_FONT, 14, "bold"))
        rows = list(OP_INFO.items())
        rh = (ph - 56) / len(rows)
        for n, (op, (title, body, tip)) in enumerate(rows):
            yy = y + 42 + n * rh
            rrect(cv, x + 16, yy + 2, x + 190, yy + rh - 4, 7, fill=OP_COLORS[op], outline=OUT, width=1)
            cv.create_text(x + 26, yy + rh / 2 - 1, anchor="w", text=title, fill="#101820" if op in ("label", "bump+", "bump-", "inbox", "outbox") else "white",
                           font=(_fn.UI_FONT, 9, "bold"))
            cv.create_text(x + 204, yy + rh / 2 - 1, anchor="w", width=pw - 224, text=body + "  " + tip, fill="#e8eef2",
                           font=(_fn.UI_FONT, 8))


# ====================================================================================================
# ===== SECTION: boss.py
# ====================================================================================================
"""boss.py - the final fight: out-program Elleir, Human-Resource-Machine style.

Pick a hero, then clear 10 office levels by building a program from instruction blocks. Every level you
clear shoves Elleir back; clear them all and the garden is saved.
"""
import math
import random
import tkinter as tk

import sandbox_game as _fn
from sandbox_game import OUT, GOLD, CREAM, MINT, mix, rrect, outlined
from code_garden import audio, winfx
from code_garden import audio, winfx
hrm = _Section(globals())

BG = "#14202b"
PANEL = "#1d2f3d"
PANEL_LT = "#2b4358"
FLOOR_A = "#7fc6a0"
FLOOR_B = "#6db58f"
ALIEN = "#7CFC00"


OP_COLORS = {"inbox": "#58b368", "outbox": "#58b368", "copyfrom": "#d9534f", "copyto": "#d9534f",
             "add": "#e8923a", "sub": "#e8923a", "bump+": "#d4b020", "bump-": "#d4b020",
             "jump": "#4f7fd9", "jumpz": "#8a63d2", "jumpn": "#b24fa8", "label": "#cfd8dc"}
OP_LABEL = {"inbox": "INBOX", "outbox": "OUTBOX", "copyfrom": "COPYFROM", "copyto": "COPYTO", "add": "ADD",
            "sub": "SUB", "bump+": "BUMP+", "bump-": "BUMP-", "jump": "JUMP", "jumpz": "JUMP IF ZERO",
            "jumpn": "JUMP IF NEG", "label": "LABEL"}
BASE_PALETTE = ["inbox", "outbox", "copyfrom", "copyto", "add", "sub", "jump", "jumpz", "jumpn", "label"]
ROW_H = 26
MAX_ROWS = 16


def boss_state(save):
    b = save.data["boss"]
    b.setdefault("crashed", False)
    b.setdefault("hero", "")
    b.setdefault("level", 0)
    b.setdefault("stars", {})
    b.setdefault("defeated", 0)
    b.setdefault("skipped", 0)
    return b


class BossWindow(BossFX, tk.Toplevel):
    def __init__(self, master, field, save, on_victory=None, on_close=None):
        super().__init__(master)
        winfx.prepare(self)
        self.title("Elleir's Reactor Office")
        self.configure(bg=BG)
        self.geometry("1100x720")
        self.minsize(900, 640)
        self.field, self.save = field, save
        self.on_victory, self.on_close = on_victory, on_close
        self.b = boss_state(save)
        self.fx_init()
        k = self.b.get('rad_kind', 'green')
        self.kc = KINDS[k]['color'] if k in KINDS else KINDS['green']['color']
        self.kind = k if k in KINDS and k != "leave" else "green"
        use_levels(KINDS[self.kind]["levels"])
        self.ell = None
        self.pick = None
        self.hover = None
        self.hover_t = 0
        self.prev_state = 'level'
        self.tut = None
        self.tut_tick = 0
        self.tut_pause = 0
        self.tut_last = None
        self.cv = tk.Canvas(self, bg=BG, highlightthickness=0)
        self.cv.pack(fill="both", expand=True)
        self.cv.bind("<Button-1>", self._click)
        self.cv.bind("<Button-3>", self._rclick)
        self.cv.bind("<Motion>", self._motion)
        self.cv.bind("<MouseWheel>", lambda e: self._scroll(-1 if e.delta > 0 else 1))
        self.cv.bind("<Button-4>", lambda e: self._scroll(-1))
        self.cv.bind("<Button-5>", lambda e: self._scroll(1))
        self.protocol("WM_DELETE_WINDOW", self.close)
        audio.scene_push("boss")
        self.hits = []
        self.mouse = (-1, -1)
        self.t = 0
        self.state = "select" if not self.b["hero"] else "level"
        self.hero = self.b["hero"]
        self.lv = min(self.b["level"], len(LEVELS) - 1)
        self.prog = []
        self.sel = -1
        self.scroll = 0
        self.hearts = 5
        self.healed = False
        self.hints_used = 0
        self.machine = None
        self.snaps = []
        self.mode = "idle"        # idle | step | play | fast
        self.run_official = False
        self.speed_ms = 380
        self.run_job = None
        self.msg = ""
        self.msg_col = CREAM
        self.fail_info = None
        self.err_line = None
        self.hint_lines = set()
        self.hand_anim = (0.0, 0.0)
        self.sparks = []
        self.elleir_say = ""
        self.result = None
        self._start_level(self.lv)
        self.after(33, self._tick)
        winfx.present(self, master, size=(1100, 720))

    # ------------------------------------------------------------ helpers
    @property
    def level(self):
        return LEVELS[self.lv]

    def _palette(self):
        ops = list(BASE_PALETTE)
        if self.hero == "oscar":
            ops += ["bump+", "bump-"]
        return ops

    def _max_hearts(self):
        base = HEROES[self.hero]["hearts"] if self.hero in HEROES else 5
        bonus = int(self.save.data.get("perks", {}).get("hearts", 0))          # bought with wishes in the Garden Shop
        return max(2, base + bonus - KINDS.get(getattr(self, "kind", "green"), KINDS["green"])["hearts_off"])

    def _n_tiles(self):
        return len(self.level["tiles"])

    def _start_level(self, i):
        self.lv = i
        self.b["level"] = i
        self.save.dirty = True
        self.prog = []
        self.sel = -1
        self.scroll = 0
        self.hearts = self._max_hearts()
        self.healed = False
        self.hints_used = 0
        self.hint_lines = set()
        self.err_line = None
        self.fail_info = None
        self._reset_machine()
        self.msg = self.level["task"]
        self.msg_col = CREAM
        self.elleir_say = self.level["taunt"]
        deeper = {9: "You broke my GREEN core?! Hah. The reactor goes DEEPER.",
                  19: "You broke my YELLOW core?! The RED floors will crush you.",
                  29: "You broke my RED core?! Nobody has ever seen the VIOLET floors."}
        if i in deeper and len(LEVELS) > i + 1:
            self.elleir_say = deeper[i]
        self.result = None
        self.fx_ell("gloat")
        if self.hero == "marites" and self.state == "level":
            self.fx_ability("gossip")

    def _visible_test(self):
        return self.level["tests"][0]

    def _reset_machine(self):
        self._stop_run()
        self.fx_reset()
        t = self._visible_test()
        self.machine = Machine(self.prog, t["inbox"], self.level["tiles"])
        self.snaps = []
        self.mode = "idle"
        self.err_line = None

    def _stop_run(self):
        if self.run_job is not None:
            try:
                self.after_cancel(self.run_job)
            except Exception:
                pass
        self.run_job = None
        if self.mode in ("play", "fast", "step"):
            self.mode = "idle"

    def close(self):
        audio.scene_pop("boss")
        self._stop_run()
        try:
            self.save.save(force=True)
        except Exception:
            pass
        if self.on_close:
            self.on_close()
        winfx.dismiss(self)

    # ------------------------------------------------------------ program editing
    def _add_op(self, op):
        if self.state != "level" or self.mode != "idle":
            return
        if len(self.prog) >= hrm.MAX_PROGRAM:
            self.msg, self.msg_col = "Program is full (30 lines max).", "#ff8a80"
            return
        arg = None
        if op in TILE_OPS:
            arg = 0
        elif op == "label":
            used = {i["arg"] for i in self.prog if i["op"] == "label"}
            arg = next((c for c in hrm.LETTERS if c not in used), "A")
        elif op in JUMP_OPS:
            labels = [i["arg"] for i in self.prog if i["op"] == "label"]
            arg = labels[0] if labels else "A"
        at = self.sel + 1 if 0 <= self.sel < len(self.prog) else len(self.prog)
        self.prog.insert(at, hrm.make(op, arg))
        self.sel = at
        self._after_edit()

    def _after_edit(self):
        self.hint_lines = set(i for i in self.hint_lines if i < len(self.prog))
        self._reset_machine()
        mx = max(0, len(self.prog) - MAX_ROWS)
        self.scroll = min(self.scroll, mx)
        if self.sel >= 0:
            if self.sel < self.scroll:
                self.scroll = self.sel
            elif self.sel >= self.scroll + MAX_ROWS:
                self.scroll = self.sel - MAX_ROWS + 1

    def _cycle_arg(self, idx, step=1):
        if self.mode != "idle" or not (0 <= idx < len(self.prog)):
            return
        ins = self.prog[idx]
        if ins["op"] in TILE_OPS:
            ins["arg"] = (ins["arg"] + step) % self._n_tiles()
        elif ins["op"] in JUMP_OPS:
            labels = sorted({i["arg"] for i in self.prog if i["op"] == "label"})
            if labels:
                k = labels.index(ins["arg"]) if ins["arg"] in labels else -1
                ins["arg"] = labels[(k + step) % len(labels)]
        elif ins["op"] == "label":
            k = hrm.LETTERS.index(ins["arg"]) if ins["arg"] in hrm.LETTERS else 0
            ins["arg"] = hrm.LETTERS[(k + step) % len(hrm.LETTERS)]
        self._after_edit()

    def _move(self, d):
        i = self.sel
        j = i + d
        if self.mode != "idle" or not (0 <= i < len(self.prog) and 0 <= j < len(self.prog)):
            return
        self.prog[i], self.prog[j] = self.prog[j], self.prog[i]
        self.sel = j
        self._after_edit()

    def _delete(self):
        if self.mode != "idle" or not (0 <= self.sel < len(self.prog)):
            return
        del self.prog[self.sel]
        self.sel = min(self.sel, len(self.prog) - 1)
        self._after_edit()

    def _clear(self):
        if self.mode != "idle":
            return
        self.prog = []
        self.sel = -1
        self._after_edit()

    def _scroll(self, d):
        self.scroll = max(0, min(max(0, len(self.prog) - MAX_ROWS), self.scroll + d))

    # ------------------------------------------------------------ running
    def _run(self, mode):
        if self.state != "level":
            return
        if self.mode in ("play", "fast"):
            self._stop_run()
            return
        err = hrm.validate(self.prog, self._n_tiles())
        if not self.prog:
            self.msg, self.msg_col = "Add some blocks to the program first!", "#ff8a80"
            return
        if err:
            self.err_line = err[0] if self._shows_lines() else None
            self.msg, self.msg_col = (f"Line {err[0] + 1}: {err[1]}" if self._shows_lines() else err[1]), "#ff8a80"
            return
        self._reset_machine()
        self.fx_ell("startle")
        self.mode = mode
        self.run_official = True
        self.speed_ms = 25 if mode == "play" else 30
        self._loop()

    def _loop(self):
        if self.mode not in ("play", "fast"):
            return
        if self.mode == "play" and self.fx_busy():              # the worker is still walking / grabbing: don't rush him
            self.run_job = self.after(30, self._loop)
            return
        if self.machine.finished:
            self.mode = "idle"
            self._finish_visible_run()
            return
        self._do_step()
        if self.mode in ("play", "fast"):
            self.run_job = self.after(self.speed_ms, self._loop)

    def _step_once(self):
        if self.state != "level" or self.mode in ("play", "fast") or self.fx_busy():
            return
        if not self.prog:
            self.msg, self.msg_col = "Add some blocks to the program first!", "#ff8a80"
            return
        err = hrm.validate(self.prog, self._n_tiles())
        if err:
            self.err_line = err[0] if self._shows_lines() else None
            self.msg, self.msg_col = (f"Line {err[0] + 1}: {err[1]}" if self._shows_lines() else err[1]), "#ff8a80"
            return
        if self.machine.finished:
            self._reset_machine()
        self.run_official = False
        self.mode = "step"
        self._do_step()
        if self.machine.finished:
            self.mode = "idle"
            self._finish_visible_run(free=True)

    def _rewind(self):
        if self.hero != "alice" or not self.snaps or self.mode in ("play", "fast"):
            return
        self.machine.restore(self.snaps.pop())
        audio.sfx("rewind")
        self.fx_ability("rewind")
        self.err_line = None
        self.msg, self.msg_col = "Time rewound one step.", "#c77dff"

    def _do_step(self):
        m = self.machine
        if self.hero == "alice":
            self.snaps.append(m.snapshot())
            self.snaps = self.snaps[-200:]
        before = (m.hand, list(m.floor))
        ev = m.step()
        if ev and self.mode != "fast":
            w = ev.get("where")
            audio.sfx("inbox" if w == "in" else "outbox" if w == "out" else "tile" if isinstance(w, tuple) else "step", gap=0.03)
        if ev:
            self.hand_anim = (1.0, 0.0)
            if ev.get("where") == "out":
                self._spark(self._out_xy(), "#58b368")
            self.hand_pos = ev.get("where")
            self.fx_event(ev, before)

    def _shows_lines(self):
        return self.hero == "alice"

    def _finish_visible_run(self, free=False):
        self.after(900, lambda: self.fx_go_home() if self.mode == "idle" and not self.fx_busy() else None)
        m = self.machine
        vis = self._visible_test()
        if m.error:
            if self._shows_lines():
                self.err_line = m.error_line
                self.msg = f"Spell Check: line {m.error_line + 1} - {m.error}"
            else:
                self.msg = f"Oops! {m.error}"
            self.msg_col = "#ff8a80"
            if not free:
                self._lose_heart()
            return
        if m.outbox == vis["out"]:
            if free:
                self.msg, self.msg_col = "Looks right on this test! Press Play for the official run.", MINT
                return
            self._official_judge()
        else:
            self.msg = "The outbox doesn't match what the boss wants."
            self.msg_col = "#ff8a80"
            if not free:
                self._lose_heart()

    def _official_judge(self):
        res = hrm.judge(self.level, self.prog)
        if res["ok"]:
            steps = res["results"][0]["steps"]
            stars = hrm.stars_for(self.level, self.prog, steps)
            self._win_level(steps, stars)
            return
        i = res["first_fail"]
        r = res["results"][i]
        if self.hero == "marites":
            got = r["outbox"] if not r["error"] else f"error: {r['error']}"
            self.fail_info = f"Test {i + 1}: inbox {r['inbox']} -> expected {r['expected']}, got {got}"
            self.msg = "Hidden test failed! Marites saw it: " + self.fail_info
        else:
            self.msg = f"A hidden test failed! (test {i + 1} of {len(self.level['tests'])}) Think about edge cases."
            if self._shows_lines() and r["error"]:
                self.err_line = r["error_line"]
                self.msg = f"Spell Check: hidden test {i + 1} - line {r['error_line'] + 1}: {r['error']}"
        self.msg_col = "#ff8a80"
        self._lose_heart()

    def _lose_heart(self):
        audio.sfx("heart_lose")
        self.hearts -= 1
        self._spark((900, 60), "#ff4d6d")
        self.elleir_say = random.choice(["Hahaha! Try again, little cat.", "My reactor is flawless!",
                                         "Emotional damage!", "Beep boop. Wrong."])
        self.fx_ell("laugh")
        if self.hearts <= 0:
            self.state = "lose"
            self.after(450, lambda: audio.sfx("lose"))

    def _win_level(self, steps, stars):
        best = self.b["stars"].get(str(self.lv), 0)
        self.b["stars"][str(self.lv)] = max(best, stars)
        self.save.dirty = True
        psteps, psize = hrm.par_for(self.level)
        xp = 20 + 10 * stars
        try:
            self.field.add_xp(xp)
        except Exception:
            pass
        self.result = dict(steps=steps, stars=stars, size=hrm.program_size(self.prog),
                           psteps=psteps, psize=psize, xp=xp, last=self.lv == len(LEVELS) - 1)
        self.state = "clear"
        self.fx_ell("boom" if self.lv == len(LEVELS) - 1 else "hurt")
        self._confetti()
        audio.sfx("clear")
        for i in range(stars):
            self.after(500 + i * 330, lambda i=i: audio.sfx(f"star{i + 1}"))
        try:
            self.field.check_trophies()
        except Exception:
            pass
        if self.result["last"]:
            self.b["defeated"] = self.b.get("defeated", 0) + 1
            self.save.dirty = True

    def _confetti(self):
        for _ in range(60):
            self.sparks.append([random.uniform(100, 900), random.uniform(0, 200), random.uniform(-2, 2),
                                random.uniform(1, 5), random.choice([GOLD, MINT, "#ff6fa5", "#4cc9f0"]), 80])

    def _spark(self, xy, col):
        for _ in range(10):
            self.sparks.append([xy[0], xy[1], random.uniform(-3, 3), random.uniform(-3, 1), col, 24])

    # ------------------------------------------------------------ powers
    def _use_hint(self):
        if self.hero != "jiji" or self.state != "level":
            return
        if self.hints_used >= 3:
            self.msg, self.msg_col = "Shadow Hint is used up on this level.", "#ff8a80"
            return
        ref = [i for i in self.level["ref_prog"] if i["op"] != "label"]
        k = self.hints_used
        self.hints_used += 1
        audio.sfx("hint")
        self.fx_ability("hint")
        if k < len(ref):
            self.msg = f"Shadow Hint {self.hints_used}/3: model answer line {k + 1} is  {hrm.to_text(ref[k])}"
        else:
            self.msg = "Shadow Hint: that's the whole model answer!"
        self.msg_col = "#ff8fa3"

    def _use_heal(self):
        if self.hero != "lily" or self.healed or self.state != "level":
            return
        self.healed = True
        audio.sfx("heal")
        self.fx_ability("heal")
        self.hearts = self._max_hearts()
        self.msg, self.msg_col = "Heart Light! All hearts restored.", "#ff9ecb"
        self._spark((120, 60), "#ff9ecb")

    def _use_skip(self):
        if self.hero != "oscar" or self.state != "level" or self.b.get("skipped", 0) >= 1:
            return
        self.b["skipped"] = 1
        audio.sfx("zip")
        self.fx_ability("skip")
        self.b["stars"][str(self.lv)] = max(1, self.b["stars"].get(str(self.lv), 0))
        self.save.dirty = True
        self.result = dict(steps=0, stars=1, size=0, psteps=0, psize=0, xp=10, skipped=True,
                           last=self.lv == len(LEVELS) - 1)
        self.state = "clear"
        if self.result["last"]:
            self.b["defeated"] = self.b.get("defeated", 0) + 1
        self._confetti()

    def _next(self):
        if self.result and self.result.get("last"):
            self.b.setdefault("won", {})[getattr(self, "kind", "green")] = 1
            self.save.dirty = True
            try:
                self.field.check_trophies()
            except Exception:
                pass
            self.state = "victory"
            audio.sfx("victory")
            self._confetti()
            if self.on_victory:
                self.on_victory()
            return
        self.state = "level"
        self._start_level(self.lv + 1)

    # ------------------------------------------------------------ input
    def _motion(self, e):
        self.mouse = (e.x, e.y)

    def _rclick(self, e):
        for (x1, y1, x2, y2, kind, val) in self.hits:
            if x1 <= e.x <= x2 and y1 <= e.y <= y2 and kind == "arg":
                self._cycle_arg(val, -1)
                return

    def _click(self, e):
        if self.state == "help":
            for (x1, y1, x2, y2, kind, val) in reversed(self.hits):
                if kind in ("helptab", "helpclose") and x1 <= e.x <= x2 and y1 <= e.y <= y2:
                    self._act(kind, val)
                    return
            return
        for (x1, y1, x2, y2, kind, val) in reversed(self.hits):
            if x1 <= e.x <= x2 and y1 <= e.y <= y2:
                self._act(kind, val)
                return

    SFX_MAP = {"op": "block", "row": "click", "arg": "click", "up": "click", "down": "click", "del": "del",
               "clear": "del", "reset": "click", "play": "run_start", "fast": "run_start", "swap": "click",
               "next": "click", "retry": "click", "again": "click", "help": "click", "helpclose": "click", "helptab": "click",
               "lvl": "click", "finish": "click"}

    def _act(self, kind, val):
        if kind in self.SFX_MAP:
            audio.sfx(self.SFX_MAP[kind], 0.8)
        if kind == "hero":
            if self.pick is None:
                audio.sfx("hero_pick")
                self.pick = [val, self.t]
        elif kind == "help":
            self.prev_state = self.state
            self.state = "help"
            self.tut = None
        elif kind == "helptab":
            self.help_tab = val
        elif kind == "helpclose":
            self.state = self.prev_state if self.prev_state in ("level", "select") else "level"
        elif kind == "swap":
            self._stop_run()
            self.state = "select"
        elif kind == "op":
            self._add_op(val)
        elif kind == "row":
            if self.mode == "idle":
                self.sel = val
        elif kind == "arg":
            self._cycle_arg(val)
        elif kind == "up":
            self._move(-1)
        elif kind == "down":
            self._move(1)
        elif kind == "del":
            self._delete()
        elif kind == "clear":
            self._clear()
        elif kind == "reset":
            self._reset_machine()
            self.msg, self.msg_col = self.level["task"], CREAM
        elif kind == "step":
            self._step_once()
        elif kind == "play":
            self._run("play")
        elif kind == "fast":
            self._run("fast")
        elif kind == "power":
            {"jiji": self._use_hint, "lily": self._use_heal, "oscar": self._use_skip,
             "alice": self._rewind}.get(self.hero, lambda: None)()
        elif kind == "next":
            self._next()
        elif kind == "retry":
            self.state = "level"
            self._start_level(self.lv)
        elif kind == "again":
            self.state = "level"
            self._start_level(self.lv)
        elif kind == "finish":
            self.close()
        elif kind == "lvl":
            if val <= self._unlocked():
                self.state = "level"
                self._start_level(val)

    def _apply_hero(self, val):
        self.hero = val
        self.b["hero"] = val
        self.save.dirty = True
        try:
            self.field.check_trophies()
        except Exception:
            pass
        self.state = "level"
        self._start_level(self.lv)

    def _unlocked(self):
        n = 0
        while str(n) in self.b["stars"] and n < len(LEVELS) - 1:
            n += 1
        return n

    # ------------------------------------------------------------ drawing
    def _tick(self):
        if not self.winfo_exists():
            return
        self.t += 1
        try:
            self._draw()
        except Exception as exc:  # never kill the window loop
            self.msg = f"(draw error: {exc})"
        self.after(33, self._tick)

    def _btn(self, x1, y1, x2, y2, text, kind, val=None, col=PANEL_LT, fg=CREAM, size=11, enabled=True):
        hover = enabled and x1 <= self.mouse[0] <= x2 and y1 <= self.mouse[1] <= y2
        if hover and kind == "op":
            self.hover_op = val
        fill = mix(col, "#ffffff", 0.18) if hover else col
        if not enabled:
            fill, fg = mix(col, BG, 0.6), mix(fg, BG, 0.55)
        rrect(self.cv, x1, y1, x2, y2, r=8, fill=fill, outline=OUT, width=2)
        self.cv.create_text((x1 + x2) / 2, (y1 + y2) / 2, text=text, fill=fg,
                            font=(_fn.UI_FONT, size, "bold"))
        if enabled:
            self.hits.append((x1, y1, x2, y2, kind, val))

    def _out_xy(self):
        return (560, 380)

    def _draw(self):
        cv = self.cv
        self.hits = []
        w = max(900, cv.winfo_width())
        h = max(640, cv.winfo_height())
        self.W, self.H = w, h
        playing = self.state not in ("select", "victory")
        key = (w, h, self.lv, self.kc) if playing else None
        if key is None or key != getattr(self, "_bg_key", None):
            cv.delete("all")
            self._bg_key = key
            self._bg_last = 0
            if playing:
                d = self.lv / max(1, len(LEVELS) - 1)
                self._draw_ship_room(w - 330, h, d)
                ids = cv.find_all()
                self._bg_last = ids[-1] if ids else 0
        else:
            stale = [i for i in cv.find_all() if i > self._bg_last]
            if stale:
                cv.delete(*stale)
        if self.state == "select":
            self._draw_select(w, h)
        elif self.state == "help":
            self._draw_level(w, h)
            self._draw_help(w, h)
        elif self.state == "victory":
            self._draw_victory(w, h)
        else:
            self._draw_level(w, h)
            if self.state == "clear":
                self._draw_clear(w, h)
            elif self.state == "lose":
                self._draw_lose(w, h)
        self._draw_sparks()
        if self.state == "level":
            self.fx_tooltip(w, h)

    def _draw_sparks(self):
        for s in self.sparks:
            s[0] += s[2]
            s[1] += s[3]
            s[3] += 0.12
            s[5] -= 1
            self.cv.create_rectangle(s[0], s[1], s[0] + 5, s[1] + 5, fill=s[4], outline="")
        self.sparks = [s for s in self.sparks if s[5] > 0]

    # ---- a little cat for hero portraits (re-uses the garden's cat head)
    def _cat(self, cx, cy, s, key, bob=0):
        from code_garden import CharactersMixin
        hero = HEROES[key]
        CharactersMixin._draw_cat_head(self.cv, cx, cy + bob, s, ("portrait",), fur=hero["fur"],
                                       inner="#ff8fab", eye="#ffffff", shade=mix(hero["fur"], "#000000", 0.15),
                                       stripes=mix(hero["fur"], "#000000", 0.25))
        c = hero["color"]
        # helmet band + visor + cape colour (power-ranger look)
        self.cv.create_arc(cx - 13 * s, cy + bob - 14 * s, cx + 13 * s, cy + bob + 9 * s, start=0, extent=180,
                           fill=c, outline=OUT, width=max(1, round(s)), stipple="gray50")
        self.cv.create_rectangle(cx - 10 * s, cy + bob - 5 * s, cx + 10 * s, cy + bob + 1 * s, fill="#101820",
                                 outline=OUT, stipple="gray75")
        rrect(self.cv, cx - 11 * s, cy + bob + 11 * s, cx + 11 * s, cy + bob + 28 * s, r=5, fill=c, outline=OUT, width=2)
        self.cv.create_polygon(cx - 3 * s, cy + bob + 15 * s, cx + 3 * s, cy + bob + 15 * s, cx, cy + bob + 22 * s,
                               fill=GOLD, outline=OUT)

    # ---------------------------------------------------------- tutorial "video"
    TIPS = ["Goal: make the OUT belt match what the boss wants.",
            "INBOX grabs the next item from the belt into your hand.",
            "OUTBOX drops the item in your hand onto the OUT belt.",
            "JUMP goes back to a LABEL, so the program repeats.",
            "Floor tiles remember numbers: COPYTO saves, COPYFROM loads, ADD / SUB do math.",
            "Play = official run (a mistake costs a heart). Step = free practice."]
    OP_CAPTION = {"inbox": "INBOX: picked up the next item", "outbox": "OUTBOX: dropped it on the belt",
                  "jump": "JUMP: back to LABEL A, repeat!"}

    def _tut_step(self):
        if self.tut is None:
            self.tut = Machine(hrm.parse("A:\ninbox\noutbox\njump A"), [3, 7, 5, 2], [None])
            self.tut_tick = 0
            self.tut_pause = 0
            self.tut_last = None
        self.tut_tick += 1
        if self.tut_pause > 0:
            self.tut_pause -= 1
            if self.tut_pause == 0:
                self.tut = None
            return
        if self.tut_tick % 14 == 0:
            ev = self.tut.step()
            if ev:
                self.tut_last = ev
            if self.tut.finished:
                self.tut_pause = 60

    def _draw_tutorial(self, x, y, w, h):
        cv = self.cv
        self._tut_step()
        m = self.tut
        if m is None:
            return
        rrect(cv, x, y, x + w, y + h, r=14, fill="#0b141c", outline=self.kc, width=3)
        cv.create_text(x + 16, y + 14, anchor="w", text="\u25b6  HOW IT WORKS", fill=GOLD, font=(_fn.UI_FONT, 11, "bold"))
        loop = 660
        secs = (self.t % loop) // 25
        cv.create_text(x + w - 14, y + 14, anchor="e", text=f"0:{secs:02d} / 0:26", fill="#7e93a3", font=(_fn.UI_FONT, 9))
        # the little office
        sx, sy, sw, sh = x + 12, y + 32, w - 24, int(168 + min(110, max(0, h - 440) * 0.4))
        cv.create_rectangle(sx, sy, sx + sw, sy + sh, fill="#243746", outline=OUT, width=2)
        for i in range(0, sw, 40):
            cv.create_rectangle(sx + i, sy + sh - 30, sx + i + 40, sy + sh, fill=FLOOR_A if (i // 40) % 2 else FLOOR_B, outline="")
        cv.create_text(sx + 30, sy + 12, text="IN", fill=MINT, font=(_fn.UI_FONT, 9, "bold"))
        cv.create_text(sx + sw - 30, sy + 12, text="OUT", fill="#ffd166", font=(_fn.UI_FONT, 9, "bold"))
        for n, v in enumerate(m.inbox[:4]):
            self._box(sx + 12, sy + 22 + n * 32, v, "#d8c8a0")
        for n, v in enumerate(m.outbox[-4:]):
            self._box(sx + sw - 52, sy + 22 + n * 32, v, "#8be28b")
        hero = self.hero if self.hero in HEROES else "jiji"
        cx = sx + sw / 2
        bob = 2 * ((self.t // 5) % 2)
        # the worker walks toward IN / OUT depending on the last instruction
        last = self.tut_last["where"] if self.tut_last else None
        tx = cx - 40 if last == "in" else cx + 40 if last == "out" else cx
        self.tut_x = getattr(self, "tut_x", cx) + (tx - getattr(self, "tut_x", cx)) * 0.25
        self._cat(self.tut_x, sy + 70 + bob, 1.6, hero)
        if m.hand is not None:
            self._box(self.tut_x - 20, sy + 112, m.hand, "#fff1a8", small=True)
        # program list
        py = sy + sh + 10
        cv.create_text(x + 16, py + 2, anchor="w", text="PROGRAM", fill="#7e93a3", font=(_fn.UI_FONT, 8, "bold"))
        cur = self.tut_last["line"] if self.tut_last and not m.finished else -1
        for n, ins in enumerate(m.prog):
            yy = py + 14 + n * 22
            if n == cur:
                cv.create_rectangle(x + 12, yy - 2, x + w - 12, yy + 20, fill="", outline="white", width=2)
            rrect(cv, x + 22, yy, x + w - 22, yy + 17, r=5, fill=OP_COLORS[ins["op"]], outline=OUT, width=1)
            txt = f"LABEL {ins['arg']}" if ins["op"] == "label" else OP_LABEL[ins["op"]] + (f" {ins['arg']}" if ins["op"] in JUMP_OPS else "")
            cv.create_text(x + 32, yy + 9, anchor="w", text=txt, fill="#101820" if ins["op"] in ("label", "inbox", "outbox") else "white",
                           font=(_fn.UI_FONT, 8, "bold"))
        # captions
        cy = py + 14 + len(m.prog) * 22 + 6
        cap = self.OP_CAPTION.get(self.tut_last["line"] is not None and m.prog[self.tut_last["line"]]["op"], "Press play on the program...") if self.tut_last else "Watch the worker run the program..."
        if m.finished:
            cap = "Inbox empty: program ends. The OUT belt matches!"
        cv.create_text(x + w / 2, cy + 8, text=cap, fill=MINT, font=(_fn.UI_FONT, 9, "bold"), width=w - 24)
        tip = self.TIPS[(self.t // 110) % len(self.TIPS)]
        rrect(cv, x + 12, cy + 24, x + w - 12, cy + 84, r=8, fill="#14202b", outline="#2b4358", width=1)
        cv.create_text(x + w / 2, cy + 54, text=tip, fill=CREAM, font=(_fn.UI_FONT, 10), width=w - 40, justify="center")
        # scrubber
        by = y + h - 18
        cv.create_rectangle(x + 14, by, x + w - 14, by + 5, fill="#2b4358", outline="")
        cv.create_rectangle(x + 14, by, x + 14 + (w - 28) * ((self.t % loop) / loop), by + 5, fill=self.kc, outline="")

    def _draw_help(self, w, h):
        cv = self.cv
        cv.create_rectangle(0, 0, w, h, fill="#0a1117", outline="")
        if self.help_tab == 0:
            pw = 420
            x = w / 2 - pw / 2
            self._draw_tutorial(x, 24, pw, h - 100)
        else:
            self.fx_draw_guide(w, h)
        self._btn(w / 2 - 230, h - 60, w / 2 - 100, h - 24, "Video", "helptab", 0,
                  col="#3a6ea5" if self.help_tab == 0 else "#2b4358", size=11)
        self._btn(w / 2 - 90, h - 60, w / 2 + 40, h - 24, "Blocks", "helptab", 1,
                  col="#3a6ea5" if self.help_tab == 1 else "#2b4358", size=11)
        self._btn(w / 2 + 60, h - 60, w / 2 + 230, h - 24, "Got it!", "helpclose", col="#2a9d3f", size=12)

    # ---------------------------------------------------------- hero select (Bowmasters style)
    def _draw_select(self, w, h):
        cv = self.cv
        pw = 346
        gw = w - pw - 40
        cv.create_rectangle(0, 0, w, h, fill=mix(BG, self.kc, 0.06), outline="")
        # moving radioactive dust
        for n in range(14):
            px = (n * 97 + self.t * (0.4 + n % 3 * 0.2)) % gw
            py = (n * 61 - self.t * (0.3 + n % 4 * 0.15)) % h
            cv.create_oval(px, py, px + 4, py + 4, fill=mix(BG, self.kc, 0.4), outline="")
        outlined(cv, gw / 2 + 12, 12, "CHOOSE YOUR HERO", size=24, fill=self.kc, anchor="n", thick=3)
        # dialogue box
        hv = self.hover if self.pick is None else None
        if hv:
            hd = HEROES[hv]
            who, text, col = hd["name"], hd["quote"], hd["color"]
        else:
            who, text, col = "Alice", "Elleir's reactor office is no place for ordinary cats. Pick the Ranger whose power fits you!", "#9d4edd"
        n = int((self.t - self.hover_t) * 1.6)
        rrect(cv, 24, 58, gw, 112, r=12, fill="#f5f5f0", outline=col, width=4)
        cv.create_text(40, 66, anchor="nw", text=who, fill=col, font=(_fn.UI_FONT, 11, "bold"))
        cv.create_text(40, 86, anchor="nw", text=text[:n], width=gw - 60, fill="#1d1d1d", font=(_fn.UI_FONT, 10, "bold"))
        # cards
        cw = (gw - 24 - 4 * 10) / 5
        top, bot = 130, h - 84
        hovered = None
        for i, key in enumerate(HERO_ORDER):
            hero = HEROES[key]
            x = 24 + i * (cw + 10)
            hover = self.pick is None and x <= self.mouse[0] <= x + cw and top <= self.mouse[1] <= bot
            if hover:
                hovered = key
            lift = -8 if hover else 0
            y1, y2 = top + lift, bot + lift
            rrect(cv, x, y1, x + cw, y2, r=14, fill=mix(PANEL, hero["color"], 0.3 if hover else 0.12),
                  outline=GOLD if (key == self.b.get("hero")) else hero["color"], width=5 if hover else 2)
            jump = -abs(math.sin(self.t * 0.3)) * 14 if hover else 0
            self._cat(x + cw / 2, y1 + 78 + jump, 2.3, key, bob=0)
            if hover:
                for k in range(3):
                    a = self.t * 0.2 + k * 2.1
                    cv.create_text(x + cw / 2 + math.cos(a) * 46, y1 + 60 + math.sin(a) * 30, text=hero["sym"],
                                   fill=hero["color"], font=(_fn.UI_FONT, 12, "bold"))
            cv.create_text(x + cw / 2, y1 + 150, text=hero["name"], fill="white", font=(_fn.UI_FONT, 15, "bold"))
            cv.create_text(x + cw / 2, y1 + 174, text=hero["role"], fill=hero["color"], font=(_fn.UI_FONT, 10, "bold"))
            cv.create_text(x + cw / 2, y1 + 204, text=hero["power"].upper(), fill=GOLD, font=(_fn.UI_FONT, 10, "bold"))
            cv.create_text(x + cw / 2, y1 + 222, text=hero["desc"], fill=CREAM, font=(_fn.UI_FONT, 9),
                           width=cw - 16, anchor="n", justify="center")
            cv.create_text(x + cw / 2, y2 - 18, text="\u2665" * min(hero["hearts"], 7), fill="#ff8fa3",
                           font=(_fn.UI_FONT, 9, "bold"))
            if self.pick is None:
                self.hits.append((x, top, x + cw, bot, "hero", key))
        if hovered != self.hover and self.pick is None:
            if hovered:
                audio.sfx("hero_hover")
            self.hover = hovered
            self.hover_t = self.t
        if self.pick is None:
            if self.b.get("hero"):
                self._btn(24, h - 66, 184, h - 30, "Back to fight", "retry", col="#2a9d3f")
            cv.create_text(gw, h - 48, anchor="e", fill="#7e93a3", font=(_fn.UI_FONT, 9),
                           text="Hover a hero to hear them out. Click to choose!")
        # tutorial video on the right
        self._draw_tutorial(w - pw - 14, 14, pw, h - 28)
        if self.pick:
            self._draw_pick(gw, h)

    def _draw_pick(self, gw, h):
        cv = self.cv
        key, t0 = self.pick
        age = self.t - t0
        hero = HEROES[key]
        col = hero["color"]
        cv.create_rectangle(0, 0, gw + 20, h, fill="#000000", stipple="gray50", outline="")
        cx, cy = gw / 2 + 10, h / 2 - 20
        for k in range(3):
            r = (age * 9 + k * 70) % 260
            cv.create_oval(cx - r, cy - r * 0.45, cx + r, cy + r * 0.45, outline=col, width=3)
        jump = -abs(math.sin(age * 0.22)) * 40
        self._cat(cx, cy - 20 + jump, 6.0, key)
        for k in range(6):
            a = age * 0.25 + k * 1.05
            cv.create_text(cx + math.cos(a) * 130, cy + math.sin(a) * 60, text=hero["sym"], fill=col,
                           font=(_fn.UI_FONT, 20, "bold"))
        _fn.outlined(cv, cx, cy + 120, f"{hero['name'].upper()} {hero['role'].split()[0].upper()} RANGER", size=20,
                     fill=col, anchor="center", thick=3)
        if age > 12:
            _fn.outlined(cv, cx, cy + 156, hero["catch"], size=16, fill="white", anchor="center", thick=2)
        if age > 30:
            cv.create_text(cx, cy + 188, text=f"Power: {hero['power']}", fill=GOLD, font=(_fn.UI_FONT, 12, "bold"))
        if age % 4 == 0:
            self._spark((cx + random.uniform(-90, 90), cy + random.uniform(-80, 40)), col)
        if age == 1:
            self._confetti()
        if age > 62:
            self.pick = None
            self._apply_hero(key)

    def _draw_victory(self, w, h):
        cv = self.cv
        cv.create_rectangle(0, 0, w, h, fill="#10331f", outline="")
        _fn.outlined(cv, w / 2, 90, "ELLEIR IS DEFEATED!", size=32, fill=GOLD, anchor="n", thick=3)
        for n, key in enumerate(HERO_ORDER):
            self._cat(w / 2 + (n - 2) * 140, 280, 3.0, key, bob=((self.t // 5 + n) % 2) * 4)
        cv.create_text(w / 2, 420, width=640, fill=CREAM, font=(_fn.UI_FONT, 14), justify="center",
                       text="The reactor cools down, the glow fades, and Elleir apologises (a little).\n"
                            "The garden is yours again. Close this window to see it bloom!")
        self._btn(w / 2 - 110, 520, w / 2 + 110, 566, "Save the garden", "finish", col="#2a9d3f", size=14)

    def _draw_ship_room(self, left_w, h, d):
        """STATIC layer of Elleir's bridge. Drawn once per (size, level, colour) and cached on the canvas."""
        cv = self.cv
        kc = self.kc
        dk = 0.62 * d
        hull = mix(mix("#2b3440", kc, 0.07), "#000000", 0.08 + dk)
        cv.create_rectangle(0, 0, left_w, h, fill=hull, outline="")
        seam = mix(hull, "#000000", 0.45)
        lite = mix(hull, "#ffffff", 0.10)
        for x in range(0, left_w, 110):
            cv.create_line(x, 156, x, h, fill=seam, width=2)
            cv.create_line(x + 2, 156, x + 2, h, fill=lite, width=1)
        for y in range(156, h, 92):
            cv.create_line(0, y, left_w, y, fill=seam, width=2)
            cv.create_line(0, y + 2, left_w, y + 2, fill=lite, width=1)
        for x in range(0, left_w, 110):
            for y in range(156, h, 92):
                for dx, dy in ((8, 10), (96, 10), (8, 80), (96, 80)):
                    if x + dx < left_w and y + dy < h:
                        cv.create_oval(x + dx - 2, y + dy - 2, x + dx + 2, y + dy + 2, fill=lite, outline=seam)
        for yy in (300, h - 84):
            cv.create_line(0, yy, left_w, yy, fill=mix(hull, "#000000", 0.6), width=9)
            for x in range(40, left_w, 220):
                cv.create_rectangle(x, yy - 8, x + 14, yy + 8, fill=seam, outline=OUT)
        cv.create_rectangle(0, 156, 12, h, fill=mix(kc, "#000000", 0.5 - 0.2 * d), outline=OUT, width=2)
        vp = (14, 8, left_w - 14, 152)
        cv.create_rectangle(vp[0] - 8, vp[1] - 6, vp[2] + 8, vp[3] + 6, fill=mix("#4a5563", "#000000", dk), outline=OUT, width=3)
        cv.create_rectangle(*vp, fill=mix("#04050d", kc, 0.05), outline=OUT, width=3)
        rnd = random.Random(7)
        for _ in range(70):
            sx = rnd.randint(vp[0] + 3, vp[2] - 3)
            sy = rnd.randint(vp[1] + 3, vp[3] - 3)
            r = 1 if rnd.random() < 0.8 else 2
            cv.create_rectangle(sx, sy, sx + r, sy + r, fill=mix("#ffffff", "#3a4560", 0.35), outline="")
        pxc, pyc, pr = vp[2] - 90, vp[1] + 78, 46
        cv.create_oval(pxc - pr - 8, pyc - pr - 8, pxc + pr + 8, pyc + pr + 8, fill=mix(kc, "#04050d", 0.8), outline="")
        cv.create_oval(pxc - pr, pyc - pr, pxc + pr, pyc + pr, fill=mix("#3b7d2a", kc, 0.25), outline=mix(kc, "#000000", 0.4), width=2)
        for ox, oy, rr in ((-14, -10, 14), (16, 14, 10), (-6, 22, 7)):
            cv.create_oval(pxc + ox - rr, pyc + oy - rr, pxc + ox + rr, pyc + oy + rr, fill=mix("#3b7d2a", "#000000", 0.35), outline="")
        cv.create_arc(pxc - 78, pyc - 14, pxc + 78, pyc + 14, start=200, extent=140, style="arc", outline=mix(kc, "#ffffff", 0.3), width=3)
        cv.create_text(pxc, pyc + pr + 14, text="PLANET ZORG", fill=mix(kc, "#ffffff", 0.3), font=(_fn.UI_FONT, 7, "bold"))
        for x in (vp[0] + (vp[2] - vp[0]) * 0.34, vp[0] + (vp[2] - vp[0]) * 0.67):
            cv.create_rectangle(x - 4, vp[1], x + 4, vp[3], fill=mix("#4a5563", "#000000", dk), outline=OUT, width=2)
        cv.create_line(vp[0] + 10, vp[1] + 14, vp[0] + 70, vp[1] + 6, fill=mix("#ffffff", "#04050d", 0.8), width=3)
        for x in range(0, int(left_w), 24):
            cv.create_polygon(x, 152, x + 12, 152, x + 24, 160, x + 12, 160, fill="#e0b400" if dk < 0.5 else "#7a6200", outline="")
            cv.create_polygon(x, h - 10, x + 12, h - 10, x + 24, h - 2, x + 12, h - 2,
                              fill="#e0b400" if dk < 0.5 else "#7a6200", outline="")
        cv.create_rectangle(0, 160, left_w, 163, fill=seam, outline="")

    def _ship_dynamic(self, left_w, h, d):
        """Small animated layer: pulsing conduits, twinkles, drifting craft, beacons."""
        cv = self.cv
        kc = self.kc
        vp = (14, 8, left_w - 14, 152)
        pulse = 0.5 + 0.5 * math.sin(self.t * 0.12)
        glow = mix(kc, "#000000", 0.55 - 0.3 * pulse - 0.15 * d)
        for yy in (300, h - 84):
            cv.create_line(0, yy, left_w, yy, fill=glow, width=3)
            sp = (self.t * 6) % 220
            for x in range(-220, left_w, 220):
                cv.create_oval(x + sp - 4, yy - 4, x + sp + 4, yy + 4, fill=mix(kc, "#ffffff", 0.6), outline="")
        rnd = random.Random(11)
        for _ in range(12):
            sx = rnd.randint(vp[0] + 3, vp[2] - 3)
            sy = rnd.randint(vp[1] + 3, vp[3] - 3)
            tw = 0.5 + 0.5 * math.sin(self.t * 0.08 + sx)
            cv.create_rectangle(sx, sy, sx + 2, sy + 2, fill=mix("#ffffff", "#3a4560", 0.7 - 0.7 * tw), outline="")
        cx0 = (self.t * 2) % (vp[2] - vp[0] + 160) - 80 + vp[0]
        cv.create_line(cx0 - 26, vp[1] + 30, cx0, vp[1] + 24, fill="#808080", width=1)
        cv.create_oval(cx0 - 3, vp[1] + 21, cx0 + 3, vp[1] + 27, fill="#ffffff", outline="")
        sx2 = vp[2] - ((self.t * 1) % (vp[2] - vp[0] + 100)) + 20
        cv.create_polygon(sx2 - 10, vp[1] + 120, sx2 + 10, vp[1] + 120, sx2 + 5, vp[1] + 126, sx2 - 5, vp[1] + 126,
                          fill="#6c7a89", outline=OUT)
        cv.create_oval(sx2 - 2, vp[1] + 122, sx2 + 2, vp[1] + 125, fill=kc if (self.t // 8) % 2 else "#ffffff", outline="")
        if d > 0.55:
            on = (self.t // 10) % 2
            for bx in (left_w - 30, 30):
                cv.create_oval(bx - 8, 168, bx + 8, 184, fill="#ff2b2b" if on else "#5a1010", outline=OUT, width=2)

    def _draw_level(self, w, h):
        cv = self.cv
        self.fx_tick()
        self.hover_op = None
        lvl = self.level
        left_w = w - 330
        # ---------- office
        d = self.lv / max(1, len(LEVELS) - 1)
        self.dark = d
        self._ship_dynamic(left_w, h, d)
        self._draw_elleir(90, 90)
        self._bubble(160, 26, left_w - 50, 82, self.elleir_say)
        # captain's console under Elleir
        rrect(cv, 20, 118, 300, 146, r=6, fill=mix("#37414d", "#000000", 0.5 * d), outline=OUT, width=2)
        for k in range(14):
            on = ((self.t // 9) + k * 5) % 7 < 3
            c = self.kc if on else mix(self.kc, "#000000", 0.75)
            cv.create_rectangle(150 + k * 10, 124, 156 + k * 10, 130, fill=c, outline="")
        for k, c in enumerate(("#ff4d4d", "#ffd23f", "#4dff88")):
            cv.create_oval(32 + k * 16, 125, 42 + k * 16, 135, fill=c if (self.t // 14 + k) % 3 else mix(c, "#000000", 0.7), outline=OUT)
        cv.create_text(316, 132, anchor="w", fill=self.kc,
                       text=f"Elleir HP {max(0, 100 * (len(LEVELS) - len(self.b['stars'])))}/{100 * len(LEVELS)}"
                            f"   [{KINDS[self.kind]['name'].upper()} - {KINDS[self.kind]['tag']}]", font=(_fn.UI_FONT, 10, "bold"))
        self._draw_elleir_front()
        # level title + progress
        cv.create_text(30, 170, anchor="w", fill=GOLD, font=(_fn.UI_FONT, 16, "bold"),
                       text=f"Level {self.lv + 1}/{len(LEVELS)}: {lvl['name']}")
        nL = len(LEVELS)
        dx0 = 250
        step = max(10.0, min(26.0, (left_w - 24 - dx0) / max(1, nL)))
        dsz = max(7, min(18, int(step) - 3))
        dy0 = 200 - dsz / 2
        for n in range(nL):
            st = self.b["stars"].get(str(n), 0)
            col = GOLD if st else (MINT if n == self.lv else PANEL_LT)
            x = dx0 + n * step
            cv.create_oval(x, dy0, x + dsz, dy0 + dsz, fill=col, outline=OUT, width=2 if dsz >= 12 else 1)
            if (n + 1) % 10 == 0:          # colour mark at the end of every 10 floors: green, yellow, red, violet
                tk_col = KINDS[KIND_ORDER[(n + 1) // 10 - 1]]["color"]
                cv.create_line(x - 1, dy0 + dsz + 4, x + dsz + 1, dy0 + dsz + 4, fill=tk_col, width=3)
            if n <= self._unlocked():
                self.hits.append((x, dy0, x + dsz, dy0 + dsz, "lvl", n))
        hero = HEROES[self.hero]
        cv.create_text(left_w - 30, 170, anchor="e", fill=hero["color"], font=(_fn.UI_FONT, 11, "bold"),
                       text=f"{hero['name']} - {hero['power']}")
        # hearts
        for i in range(self._max_hearts()):
            x = 30 + i * 26
            full = i < self.hearts
            cv.create_text(x, 200, text="♥", font=(_fn.UI_FONT, 18, "bold"),
                           fill="#ff4d6d" if full else "#4a3a44", anchor="w")
        # task text
        rrect(cv, 24, 222, left_w - 24, 290, r=10, fill=PANEL, outline=OUT, width=2)
        cv.create_text(36, 230, anchor="nw", width=left_w - 72, fill=CREAM, font=(_fn.UI_FONT, 11), text=lvl["task"])
        if self.msg != lvl["task"]:
            rrect(cv, 24, 296, left_w - 24, 330, r=8, fill=mix(PANEL, self.msg_col, 0.15), outline=OUT, width=1)
            cv.create_text(36, 300, anchor="nw", width=left_w - 72, fill=self.msg_col, font=(_fn.UI_FONT, 10, "bold"),
                           text=self.msg[:230])
        # belts + floor
        self._draw_belts(left_w)
        # buttons
        by = h - 64
        busy = self.mode in ("play", "fast")
        self._btn(24, by, 104, by + 40, "Reset", "reset", col="#6b4a4a")
        self._btn(112, by, 192, by + 40, "Step", "step", col="#3a6ea5", enabled=not busy)
        self._btn(200, by, 300, by + 40, "Stop" if self.mode == "play" else "Play", "play", col="#2a9d3f")
        self._btn(308, by, 408, by + 40, "Stop" if self.mode == "fast" else "Fast", "fast", col="#d9822b")
        self._btn(416, by, 506, by + 40, "Swap hero", "swap", col="#7a4fa3", enabled=not busy)
        self._btn(w - 330 - 74, by, w - 330 - 10, by + 40, "How to", "help", col="#3d566a", enabled=not busy)
        key = self.hero
        if key == "jiji":
            self._btn(514, by, 640, by + 40, f"Hint ({3 - self.hints_used})", "power", col=hero["color"])
        elif key == "lily":
            self._btn(514, by, 640, by + 40, "Heart Light", "power", col=hero["color"], enabled=not self.healed)
        elif key == "oscar":
            self._btn(514, by, 640, by + 40, "Skip level", "power", col=hero["color"],
                      enabled=self.b.get("skipped", 0) < 1)
        elif key == "alice":
            self._btn(514, by, 640, by + 40, "Rewind", "power", col=hero["color"], enabled=bool(self.snaps))
        else:
            cv.create_text(514, by + 20, anchor="w", fill=hero["color"], font=(_fn.UI_FONT, 10, "bold"),
                           text="Seeing all hidden tests")
        # ---------- right: program editor
        self._draw_editor(left_w, w, h)
        self.fx_draw_abilities()

    def _bubble(self, x1, y1, x2, y2, text):
        rrect(self.cv, x1, y1, x2, y2, r=10, fill="#f5f5f0", outline=OUT, width=2)
        self.cv.create_polygon(x1 - 12, y2 - 14, x1 + 2, y2 - 26, x1 + 2, y2 - 8, fill="#f5f5f0", outline=OUT)
        self.cv.create_text((x1 + x2) / 2, (y1 + y2) / 2, text=text, width=x2 - x1 - 20, fill="#1d1d1d",
                            font=(_fn.UI_FONT, 11, "bold"), justify="center")

    # ------------------------------------------------------------ Elleir's moods (idle / watching / laugh / hurt ...)
    _ELL_DUR = dict(tap=8, startle=22, gloat=50, laugh=48, hurt=56, boom=100)
    _ELL_RANK = dict(tap=1, startle=2, gloat=3, laugh=4, hurt=5, boom=6)

    def fx_ell(self, mode):
        """Start an Elleir reaction. Big moods (laugh, hurt, boom) are not cut short by small ones (tap, startle)."""
        cur = getattr(self, "ell", None)
        if cur and cur["age"] < cur["dur"] and self._ELL_RANK.get(cur["mode"], 0) > self._ELL_RANK.get(mode, 0):
            return
        self.ell = dict(mode=mode, age=0, dur=self._ELL_DUR.get(mode, 30))

    def _ell_pose(self, cx, cy):
        t = self.t
        P = dict(dx=0.0, dy=3.0 * math.sin(t * 0.09), sc=1.0, eyes="open", mouth=0.0, grin=False, arms="rest",
                 look=(0.0, 1.0), flash=False, mode="idle", age=0, u=0.0)
        wp = getattr(self, "wpos", None)
        if wp:                                           # his eyes follow your worker around the room
            P["look"] = (max(-1.0, min(1.0, (wp[0] - cx) / 380.0)) * 2.6,
                         max(-0.5, min(1.0, (wp[1] - cy) / 320.0)) * 2.4)
        else:
            P["look"] = (math.sin(t * 0.03) * 1.4, 1.0)
        m = self.machine
        if self.mode in ("play", "fast", "step") and m and not m.finished:
            P.update(eyes="narrow", arms="tap", dx=1.8 * math.sin(t * 0.22))
        elif (t % 130) < 4:
            P["eyes"] = "blink"
        e = self.ell
        if e and e["age"] < e["dur"]:
            e["age"] += 1
        elif self.state == "lose":                       # keeps cackling over the defeated cats
            e = dict(mode="laugh", age=t, dur=10 ** 9)
        else:
            e = None
        if e and e["age"] < e["dur"]:
            md, a, d = e["mode"], e["age"], e["dur"]
            u = min(1.0, a / float(d))
            P.update(mode=md, age=a, u=u)
            if md == "tap":
                P["arms"] = "tap"
            elif md == "startle":
                P.update(dy=P["dy"] - 12 * math.sin(math.pi * u), eyes="wide", mouth=0.3)
            elif md == "gloat":
                P.update(dy=P["dy"] - 9 * math.sin(math.pi * u), sc=1 + 0.07 * math.sin(math.pi * u), arms="up",
                         eyes="narrow", grin=True, mouth=0.3 + 0.2 * abs(math.sin(a * 0.5)))
            elif md == "laugh":
                b = abs(math.sin(a * 0.55))
                P.update(dy=P["dy"] - 8 * b, dx=2.5 * math.sin(a * 1.1), eyes="happy", mouth=0.45 + 0.55 * b, arms="belly")
            elif md == "hurt":
                back = (1 - u) ** 2
                P.update(dx=-22 * back + 2 * math.sin(a * 1.4) * back, dy=P["dy"] + 6 * back,
                         eyes="x" if a < 40 else "open", mouth=0.55 if a < 40 else 0.0, arms="head",
                         flash=(a < 16 and a % 4 < 2))
            elif md == "boom":
                P.update(dx=random.uniform(-7, 7) * (1 - 0.4 * u), dy=random.uniform(-5, 5), eyes="x", mouth=1.0,
                         arms="up", sc=1 + 0.1 * math.sin(a * 0.9), flash=(a % 6 < 3))
        return P

    def _draw_elleir(self, cx, cy):
        cv = self.cv
        P = self._ell_pose(cx, cy)
        self._ep = P
        ti = KIND_TIER.get(getattr(self, "kind", "green"), 0)
        kc, t = self.kc, self.t
        hx, hy = cx + P["dx"], cy + P["dy"]
        sc = P["sc"]
        self._ep_xy = (hx, hy)
        from code_garden import CharactersMixin
        # tinted fur: green stays green, yellow / red / violet Elleirs are visibly that colour
        if ti == 0:
            fur, inner, shade, stripes = "#7CFC00", "#c7f464", "#5fd400", "#3ea800"
        else:
            fur = mix(ALIEN, kc, (0.0, 0.62, 0.72, 0.68)[ti])
            inner, shade, stripes = mix(fur, "#ffffff", 0.45), mix(fur, "#000000", 0.18), mix(fur, "#000000", 0.38)
        if P["flash"]:
            fur, inner, shade, stripes = "#ffffff", "#ffffff", "#dddddd", "#bbbbbb"
        P["fur"] = fur
        # aura rings: more of them for the nastier colours
        for i in range(2 + ti):
            r = 50 + i * 11 + 3 * math.sin(t * 0.11 + i)
            cv.create_oval(hx - r, hy - r * 0.9 + 6, hx + r, hy + r * 0.9 + 6,
                           outline=mix(kc, BG, 0.5 + 0.12 * i), width=2 if i == 0 else 1)
        if P["mode"] in ("gloat", "laugh", "boom"):      # expanding shock ring
            r = 30 + (P["age"] * 3.4) % 80
            cv.create_oval(hx - r, hy - r * 0.9, hx + r, hy + r * 0.9, outline=mix(kc, BG, (r - 30) / 90.0), width=3)
        # orbiting energy orbs (yellow 1, red 2, violet 3)
        orbs = []
        for i in range(ti):
            a = t * 0.05 + i * 6.2832 / max(1, ti)
            ox, oy = hx + 66 * math.cos(a), hy - 2 + 30 * math.sin(a)
            orbs.append((ox, oy))
            cv.create_oval(ox - 5, oy - 5, ox + 5, oy + 5, fill=mix(kc, "#ffffff", 0.35), outline=OUT, width=2)
        if ti == 3 and len(orbs) == 3 and (t // 3) % 2 == 0:       # violet: lightning between the orbs
            for k in range(3):
                (x1, y1), (x2, y2) = orbs[k], orbs[(k + 1) % 3]
                cv.create_line(x1, y1, (x1 + x2) / 2 + random.uniform(-9, 9), (y1 + y2) / 2 + random.uniform(-9, 9),
                               x2, y2, fill=kc, width=2)
        # antennae with a colour-specific tip
        for sg in (-1, 1):
            sw = 3 * math.sin(t * 0.13 + sg) + (6 * math.sin(P["age"] * 1.2) if P["mode"] in ("laugh", "hurt", "boom") else 0)
            ax, ay = hx + sg * (20 + sw) * sc, hy - 56 * sc
            cv.create_line(hx + sg * 8, hy - 30 * sc, ax, ay, fill="#2f7d32", width=3)
            if ti == 2:                                   # red: little flames
                fh = 10 + 5 * math.sin(t * 0.5 + sg)
                cv.create_polygon(ax - 5, ay - 2, ax, ay - fh - 4, ax + 5, ay - 2, fill="#ff8c00", outline="", smooth=True)
                cv.create_polygon(ax - 3, ay - 2, ax, ay - fh + 2, ax + 3, ay - 2, fill="#ffe066", outline="", smooth=True)
            elif ti == 1 and (t + sg) % 5 < 2:            # yellow: crackling sparks
                for _ in range(2):
                    cv.create_line(ax, ay, ax + random.uniform(-9, 9), ay + random.uniform(-12, -3), fill="#ffffff", width=1)
            elif ti == 3:                                 # violet: spinning halo
                cv.create_oval(ax - 9, ay - 4, ax + 9, ay + 4, outline=kc, width=2)
            cv.create_oval(ax - 5, ay - 5, ax + 5, ay + 5, fill=kc if ti else ALIEN, outline=OUT, width=2)
        # body + chest lamp
        rrect(cv, hx - 28, hy + 30, hx + 28, hy + 62, r=8, fill="#b0bec5", outline=OUT, width=2)
        cv.create_rectangle(hx - 28, hy + 33, hx + 28, hy + 38, fill=kc, outline="")
        lamp = 0.5 + 0.5 * math.sin(t * (0.25 if P["mode"] == "idle" else 0.7))
        cv.create_oval(hx - 6, hy + 44, hx + 6, hy + 56, fill=mix(mix(kc, "#000000", 0.5), kc, lamp), outline=OUT, width=2)
        # head
        CharactersMixin._draw_cat_head(cv, hx, hy, 2.6 * sc, ("elleir",), fur=fur, inner=inner, eye="#000000",
                                       shade=shade, stripes=stripes)
        # eyes
        lx, ly = P["look"]
        for sg in (-1, 1):
            ex, ey = hx + sg * 14 * sc, hy + 1 * sc
            kind = P["eyes"]
            if kind == "blink":
                cv.create_line(ex - 9, ey + 2, ex + 9, ey + 2, fill="#050505", width=4, capstyle="round")
            elif kind == "happy":
                cv.create_arc(ex - 9, ey - 4, ex + 9, ey + 12, start=0, extent=180, style="arc", outline="#050505", width=4)
            elif kind == "x":
                cv.create_oval(ex - 9, ey - 8, ex + 9, ey + 10, fill="#050505", outline=OUT)
                cv.create_line(ex - 5, ey - 4, ex + 5, ey + 6, fill=kc, width=3)
                cv.create_line(ex + 5, ey - 4, ex - 5, ey + 6, fill=kc, width=3)
            else:
                top, bot = (ey - 11, ey + 12) if kind == "wide" else ((ey - 3, ey + 8) if kind == "narrow" else (ey - 8, ey + 10))
                cv.create_oval(ex - 9, top, ex + 9, bot, fill="#050505", outline=OUT)
                if kind != "narrow" or ti:
                    pr = 3.5 if kind != "wide" else 2.5
                    cv.create_oval(ex + lx - pr - 1, (top + bot) / 2 + ly - pr, ex + lx + pr + 1, (top + bot) / 2 + ly + pr,
                                   fill=kc if ti else "#ffffff", outline="")
                cv.create_oval(ex + lx - 1, (top + bot) / 2 + ly - 2, ex + lx + 1, (top + bot) / 2 + ly + 1, fill="#ffffff", outline="")
                if kind == "narrow":                      # angry brows
                    cv.create_line(ex + sg * 11, ey - 10, ex - sg * 9, ey - 4, fill="#050505", width=4, capstyle="round")
        # mouth
        mo = P["mouth"]
        my = hy + 18 * sc
        if mo > 0.05:
            wdt, hgt = 9 + 11 * mo + (6 if P["grin"] else 0), 2 + 15 * mo
            cv.create_oval(hx - wdt, my - 2, hx + wdt, my - 2 + hgt, fill="#3a0a14", outline=OUT, width=2)
            for sg in (-1, 1):
                cv.create_polygon(hx + sg * (wdt - 3), my - 1, hx + sg * (wdt - 8), my - 1, hx + sg * (wdt - 6), my + 5,
                                  fill="#ffffff", outline="")
            if mo > 0.4:
                cv.create_oval(hx - wdt * 0.5, my + hgt - 8, hx + wdt * 0.5, my + hgt - 1, fill="#ff6f91", outline="")

    def _draw_elleir_front(self):
        """Arms, sweat, dizzy stars and laughter, drawn ABOVE the console so his hands really hit the keys."""
        cv = self.cv
        P = getattr(self, "_ep", None)
        if not P:
            return
        hx, hy = self._ep_xy
        kc, t, a = self.kc, self.t, P["age"]
        fur = P.get("fur", "#7CFC00")
        for sg in (-1, 1):
            sx, sy = hx + sg * 26, hy + 40
            arms = P["arms"]
            tap_down = False
            if arms == "tap":
                tap_down = ((t // 3) + (1 if sg > 0 else 0)) % 2 == 0
                gx, gy = hx + sg * 44, 104 + (13 if tap_down else 0)
            elif arms == "up":
                gx, gy = hx + sg * (50 + 4 * math.sin(t * 0.4)), hy - 30 + 5 * math.sin(t * 0.5 + sg)
            elif arms == "head":
                gx, gy = hx + sg * 24, hy - 4 + 3 * math.sin(t * 0.8)
            elif arms == "belly":
                gx, gy = hx + sg * 34, hy + 30 + 3 * math.sin(t * 1.1)
            else:
                gx, gy = hx + sg * 40, 111
            ex, ey = (sx + gx) / 2 + sg * 9, (sy + gy) / 2 + 3
            cv.create_line(sx, sy, ex, ey, gx, gy, smooth=True, width=10, fill=OUT, capstyle="round")
            cv.create_line(sx, sy, ex, ey, gx, gy, smooth=True, width=6, fill="#b0bec5", capstyle="round")
            cv.create_oval(gx - 7, gy - 7, gx + 7, gy + 7, fill=fur, outline=OUT, width=2)
            if arms == "up":
                for k in (-1, 0, 1):
                    cv.create_line(gx + k * 4, gy - 5, gx + k * 6, gy - 12, fill=OUT, width=2)
            if tap_down:
                cv.create_oval(gx - 4, 116, gx + 4, 122, fill="#ffffff", outline=kc, width=2)
        md = P["mode"]
        if md == "laugh":                                  # HA HA HA
            for k in range(3):
                u = ((a * 0.045) + k / 3.0) % 1.0
                outlined(cv, hx + 40 + k * 22, hy - 46 - u * 20 - k * 4, "HA!", 12 + k * 2, kc,
                         anchor="center", thick=2)
        elif md == "hurt" and a < 50:
            for k in range(3):                             # sweat
                u = ((a * 0.05) + k / 3.0) % 1.0
                cv.create_oval(hx + 30 + k * 6, hy - 22 + u * 40, hx + 36 + k * 6, hy - 12 + u * 40, fill="#bde0fe", outline=OUT)
            if a > 10:
                for k in range(3):                         # dizzy stars
                    an = a * 0.2 + k * 2.09
                    cv.create_text(hx + 34 * math.cos(an), hy - 46 + 9 * math.sin(an), text="✦", fill=kc, font=("TkDefaultFont", 13))
        elif md == "boom":
            for k in range(4):
                r = (a * 3 + k * 22) % 90
                cv.create_oval(hx - r, hy - r, hx + r, hy + r, outline=mix(kc, "#ffffff", (k % 2) * 0.6), width=3)
        elif md == "startle":
            outlined(cv, hx + 38, hy - 52, "!", 20, "#ffe066", anchor="center", thick=2)
        elif md == "gloat" and a < 36:
            outlined(cv, hx + 44, hy - 44, "heh", 11, kc, anchor="center", thick=2)

    def _draw_belts(self, left_w):
        cv = self.cv
        top = 345
        # inbox belt (left column)
        cv.create_text(70, top, text="IN", fill=MINT, font=(_fn.UI_FONT, 12, "bold"))
        m = self.machine
        inbox = m.inbox if m else self._visible_test()["inbox"]
        off = self.slide * 34
        for n, v in enumerate(inbox[:9]):
            self._box(46, top + 16 + n * 34 + off, v, "#d8c8a0")
        # floor tiles
        tiles = m.floor if m else self.level["tiles"]
        n = len(tiles)
        cx0 = left_w / 2 - (n * 66) / 2 + 20
        cv.create_text(left_w / 2 + 10, top, text="FLOOR TILES", fill="#9ec5b0", font=(_fn.UI_FONT, 10, "bold"))
        for i, v in enumerate(tiles):
            x = cx0 + i * 66
            cv.create_rectangle(x, top + 20, x + 58, top + 78, fill=mix(FLOOR_A if i % 2 else FLOOR_B, '#000000', 0.55 * getattr(self, 'dark', 0)), outline=OUT, width=2)
            cv.create_text(x + 5, top + 24, text=str(i), anchor="nw", fill="#2d5a44", font=(_fn.UI_FONT, 9, "bold"))
            tv = self.fx_tile_value(i, v)
            if tv is not None:
                self._box(x + 8, top + 34, tv, "#d8c8a0", small=True)
            self.fx_draw_tile_flash(i, x, top + 20)
        # worker
        self.fx_draw_worker(m.hand if m else None)
        self.fx_draw_flight()
        self.fx_draw_pop()
        # outbox: expected ghost + actual
        ox = left_w - 130
        cv.create_text(ox + 24, top, text="OUT", fill="#ffd166", font=(_fn.UI_FONT, 12, "bold"))
        exp = self._visible_test()["out"]
        act = m.outbox if m else []
        for k, v in enumerate(exp[:9]):
            y = top + 16 + k * 34
            self._box(ox - 60, y, v, mix("#d8c8a0", BG, 0.55), ghost=True)
        hid_out = self.fx_hidden()["out"]
        for k, v in enumerate(act[:9]):
            if k == hid_out:
                continue
            y = top + 16 + k * 34
            good = k < len(exp) and exp[k] == v
            self._box(ox, y, v, "#8be28b" if good else "#ff8a80")
        cv.create_text(ox - 30, top + 16 + min(9, max(len(exp), len(act))) * 34 + 6, text="wanted | yours",
                       fill="#9ec5b0", font=(_fn.UI_FONT, 9))
        if self.hero == "marites":
            tests = self.level["tests"]
            y = top + 112
            cv.create_text(left_w / 2 + 10, y + 130, fill="#ffe066", font=(_fn.UI_FONT, 9), width=left_w - 330,
                           text="Marites sees all tests: " + "  |  ".join(f"{t['inbox']}->{t['out']}" for t in tests)[:250])

    def _box(self, x, y, v, col, small=False, ghost=False):
        s = 38 if not small else 40
        self.cv.create_rectangle(x, y, x + s, y + 28, fill=col, outline=OUT if not ghost else "#5a6a78", width=2)
        self.cv.create_text(x + s / 2, y + 14, text=str(v), fill="#222" if not ghost else "#8da0ae",
                            font=(_fn.UI_FONT, 12, "bold"))

    def _worker(self, x, y, hand):
        cv = self.cv
        hero = HEROES[self.hero]
        bob = 2 * ((self.t // 5) % 2)
        self._cat(x, y + bob, 1.7, self.hero)
        if hand is not None:
            self._box(x - 20, y + 48 + bob, hand, "#fff1a8", small=True)
        else:
            cv.create_text(x, y + 80, text="(hand empty)", fill="#7e93a3", font=(_fn.UI_FONT, 9))

    def _draw_editor(self, x0, w, h):
        cv = self.cv
        cv.create_rectangle(x0, 0, w, h, fill="#1a2a36", outline="")
        cv.create_text(x0 + 14, 14, anchor="nw", fill=GOLD, font=(_fn.UI_FONT, 12, "bold"), text="YOUR PROGRAM")
        size = hrm.program_size(self.prog)
        psteps, psize = hrm.par_for(self.level)
        cv.create_text(w - 12, 16, anchor="ne", fill=CREAM, font=(_fn.UI_FONT, 9),
                       text=f"{size} lines  (par {psize})")
        # palette
        ops = self._palette()
        px, py = x0 + 12, 40
        col_w = (w - x0 - 24) / 2 - 3
        for n, op in enumerate(ops):
            r, c = divmod(n, 2)
            x = px + c * (col_w + 6)
            y = py + r * 27
            self._btn(x, y, x + col_w, y + 23, OP_LABEL[op], "op", op, col=OP_COLORS[op],
                      fg="#101820" if op in ("label", "bump+", "bump-", "inbox", "outbox") else "white", size=9)
        rows = (len(ops) + 1) // 2
        ly = py + rows * 27 + 10
        # list
        cv.create_rectangle(x0 + 10, ly, w - 10, ly + MAX_ROWS * ROW_H + 6, fill="#101c26", outline=OUT, width=2)
        shown = self.prog[self.scroll: self.scroll + MAX_ROWS]
        for k, ins in enumerate(shown):
            idx = self.scroll + k
            y = ly + 4 + k * ROW_H
            col = OP_COLORS[ins["op"]]
            is_pc = (self.machine and self.mode in ("play", "fast", "step") and not self.machine.finished
                     and self._pc_line() == idx)
            if idx == self.sel:
                cv.create_rectangle(x0 + 13, y - 1, w - 13, y + ROW_H - 3, fill="", outline="#ffffff", width=2)
            if idx == self.err_line:
                cv.create_rectangle(x0 + 13, y - 1, w - 13, y + ROW_H - 3, fill="", outline="#ff4d4d", width=3)
            if is_pc:
                cv.create_polygon(x0 + 12, y + 2, x0 + 22, y + 10, x0 + 12, y + 18, fill=GOLD, outline="")
            lx = x0 + 28
            cv.create_text(lx - 2, y + 10, text=str(idx + 1), anchor="e", fill="#5d7487", font=(_fn.UI_FONT, 8))
            if idx in self.hint_lines:
                pass
            rrect(cv, lx + 6, y, w - 62, y + ROW_H - 5, r=6, fill=col, outline=OUT, width=1)
            txt = OP_LABEL[ins["op"]] if ins["op"] != "label" else f"LABEL {ins['arg']}"
            cv.create_text(lx + 14, y + 10, anchor="w", text=txt,
                           fill="#101820" if ins["op"] in ("label", "bump+", "bump-", "inbox", "outbox") else "white",
                           font=(_fn.UI_FONT, 9, "bold"))
            self.hits.append((lx + 6, y, w - 62, y + ROW_H - 5, "row", idx))
            if lx + 6 <= self.mouse[0] <= w - 62 and y <= self.mouse[1] <= y + ROW_H - 5:
                self.hover_op = ins["op"]
            if ins["op"] in TILE_OPS or ins["op"] in JUMP_OPS:
                a = f"[{ins['arg']}]" if ins["op"] in TILE_OPS else str(ins["arg"])
                rrect(cv, w - 58, y, w - 14, y + ROW_H - 5, r=6, fill="#f5f5f0", outline=OUT, width=1)
                cv.create_text(w - 36, y + 10, text=a, fill="#1d1d1d", font=(_fn.UI_FONT, 10, "bold"))
                self.hits.append((w - 58, y, w - 14, y + ROW_H - 5, "arg", idx))
        if not self.prog:
            cv.create_text((x0 + w) / 2, ly + 60, text="Click blocks above\nto build your program.\n(Right-click a number\nto go backwards.)",
                           fill="#5d7487", font=(_fn.UI_FONT, 10), justify="center")
        if len(self.prog) > MAX_ROWS:
            cv.create_text(w - 16, ly + MAX_ROWS * ROW_H + 12, anchor="ne", fill="#5d7487", font=(_fn.UI_FONT, 8),
                           text="scroll for more")
        by = ly + MAX_ROWS * ROW_H + 14
        bw = (w - x0 - 24 - 12) / 4
        for n, (t, k) in enumerate((("Up", "up"), ("Down", "down"), ("Delete", "del"), ("Clear", "clear"))):
            x = x0 + 12 + n * (bw + 4)
            self._btn(x, by, x + bw, by + 26, t, k, col="#3d566a", size=9)

    def _pc_line(self):
        m = self.machine
        pc = m.pc
        while pc < len(self.prog) and self.prog[pc]["op"] == "label":
            pc += 1
        return pc

    def _draw_clear(self, w, h):
        cv = self.cv
        r = self.result
        cv.create_rectangle(0, 0, w, h, fill="#000000", stipple="gray50", outline="")
        x1, y1, x2, y2 = w / 2 - 250, h / 2 - 170, w / 2 + 250, h / 2 + 170
        rrect(cv, x1, y1, x2, y2, r=18, fill=PANEL, outline=GOLD, width=4)
        _fn.outlined(cv, w / 2, y1 + 16, "LEVEL CLEARED!" if not r.get("skipped") else "SKIPPED!", size=22,
                     fill=GOLD, anchor="n")
        for i in range(3):
            cv.create_text(w / 2 + (i - 1) * 54, y1 + 90, text="★", font=(_fn.UI_FONT, 36, "bold"),
                           fill=GOLD if i < r["stars"] else "#3b4b58")
        if not r.get("skipped"):
            cv.create_text(w / 2, y1 + 150, fill=CREAM, font=(_fn.UI_FONT, 12),
                           text=f"Steps: {r['steps']}  (par {r['psteps']})        Lines: {r['size']}  (par {r['psize']})")
            cv.create_text(w / 2, y1 + 176, fill=MINT, font=(_fn.UI_FONT, 11),
                           text=f"+{r['xp']} XP   |   Elleir loses 100 HP")
        else:
            cv.create_text(w / 2, y1 + 150, fill=CREAM, font=(_fn.UI_FONT, 12), text="Oscar's cart shortcut was used (one per fight).")
        self._btn(x1 + 30, y2 - 70, x1 + 160, y2 - 24, "Retry for stars", "again", col="#3a6ea5")
        self._btn(x2 - 190, y2 - 70, x2 - 30, y2 - 24, "Final blow!" if r["last"] else "Next level", "next",
                  col="#2a9d3f", size=13)

    def _draw_lose(self, w, h):
        cv = self.cv
        cv.create_rectangle(0, 0, w, h, fill="#000000", stipple="gray50", outline="")
        x1, y1, x2, y2 = w / 2 - 240, h / 2 - 120, w / 2 + 240, h / 2 + 120
        rrect(cv, x1, y1, x2, y2, r=18, fill="#3a1d24", outline="#ff4d6d", width=4)
        _fn.outlined(cv, w / 2, y1 + 18, "OUT OF HEARTS!", size=22, fill="#ff8a80", anchor="n")
        cv.create_text(w / 2, y1 + 90, fill=CREAM, font=(_fn.UI_FONT, 12), width=420, justify="center",
                       text="Elleir laughs. Take a breath, check the edge cases, and try again.\n(Your program is cleared.)")
        self._btn(w / 2 - 190, y2 - 66, w / 2 - 20, y2 - 22, "Try again", "retry", col="#2a9d3f")
        self._btn(w / 2 + 20, y2 - 66, w / 2 + 190, y2 - 22, "Swap hero", "swap", col="#7a4fa3")
