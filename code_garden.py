"""code_garden.py - the Code Garden: meadow scene, cats, Elleir invasion, audio, saving, AI helper, trophies.

This file is the merged version of: winfx.py, audio.py, save.py, ai.py, hobbies.py, characters.py, extras.py, elleir.py, trophies.py, place.py.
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

import sandbox_game as _fn
from sandbox_game import *
from sandbox_game import _genai_mod, _genai_types


# ====================================================================================================
# ===== SECTION: winfx.py
# ====================================================================================================
"""Smooth open / close for the game's pop-up windows.

A plain Toplevel appears at a random spot, empty, and then paints itself in front of you, which looks like a glitch.
Here the window is built hidden, painted once, centred over the game window and faded in with real alpha
(Windows / macOS / Linux with a compositor). Where alpha isn't available it just shows normally."""
import tkinter as tk


def prepare(win):
    """Call right after Toplevel.__init__: keep the window invisible while it is being built."""
    try:
        win.withdraw()
        win.attributes("-alpha", 0.0)
    except Exception:
        pass


def _winfx_ease(u):
    return 1 - (1 - u) ** 3


def present(win, master=None, size=None, ms=220):
    """Call at the END of __init__: centre, show, fade in."""
    try:
        win.update_idletasks()
        w = max(win.winfo_reqwidth(), win.winfo_width())
        h = max(win.winfo_reqheight(), win.winfo_height())
        sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
        if size:
            w, h = size
        w, h = min(w, sw - 40), min(h, sh - 100)
        if master is not None:
            top = master.winfo_toplevel()
            mx, my, mw, mh = top.winfo_rootx(), top.winfo_rooty(), top.winfo_width(), top.winfo_height()
            x, y = mx + (mw - w) // 2, my + (mh - h) // 2
        else:
            x, y = (sw - w) // 2, (sh - h) // 2
        x = max(0, min(sw - w, x))
        y = max(0, min(sh - 80 - h, y)) if sh - 80 - h > 0 else 0
        win.geometry(f"{w}x{h}+{x}+{y}")
        win.deiconify()
        win.lift()
        try:
            win.focus_force()
        except Exception:
            pass
    except Exception:
        try:
            win.attributes("-alpha", 1.0)
            win.deiconify()
        except Exception:
            pass
        return
    steps = max(2, ms // 16)

    def step(i=0):
        try:
            if not win.winfo_exists():
                return
            u = min(1.0, i / steps)
            win.attributes("-alpha", _winfx_ease(u))
            if u < 1.0:
                win.after(16, step, i + 1)
        except Exception:
            pass
    step()


def dismiss(win, ms=130):
    """Fade out, then destroy. Always ends with the window gone, even if alpha isn't supported."""
    steps = max(2, ms // 16)

    def step(i=0):
        try:
            if not win.winfo_exists():
                return
            u = min(1.0, i / steps)
            if u >= 1.0:
                win.destroy()
                return
            win.attributes("-alpha", 1.0 - _winfx_ease(u))
            win.after(16, step, i + 1)
        except Exception:
            try:
                win.destroy()
            except Exception:
                pass
    step()


# ====================================================================================================
# ===== SECTION: audio.py
# ====================================================================================================
"""audio.py - music and sound effects for Jiji's Code Garden.

Nothing is downloaded: every sound is synthesized with plain Python the first time the game runs and cached
as .wav files in ~/.jiji_garden/audio<ver>/. Playback backends, best first:
  1. pygame.mixer   (pip install pygame)  - mixing, looping music, crossfades
  2. Windows MCI    (built in, no install) - several sounds at once, music loops
  3. afplay / paplay / aplay / play / ffplay (macOS, Linux)
  4. silence        (if nothing works the game just runs quietly)
Every public function is safe: it never raises.
"""
import array
import math
import os
import random
import shutil
import subprocess
import sys
import threading
import time
import wave

RATE = 22050
VER = "v2"
TS = 2048

# ================================================================= synthesis
def _tables():
    sine = [math.sin(2 * math.pi * i / TS) for i in range(TS)]
    tri = [1 - 4 * abs(i / TS - 0.5) for i in range(TS)]
    sq = [0.6 if i < TS * 0.5 else -0.6 for i in range(TS)]
    pulse = [0.6 if i < TS * 0.25 else -0.6 for i in range(TS)]
    saw = [(2 * i / TS - 1) * 0.7 for i in range(TS)]
    return dict(sine=sine, tri=tri, sq=sq, pulse=pulse, saw=saw)


TABS = _tables()
NOTE_IDX = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def hz(n):
    """'A4' / 'C#5' / midi number -> Hz"""
    if isinstance(n, str):
        s = 1 if "#" in n else (-1 if "b" in n[1:] else 0)
        n = 12 * (int(n[-1]) + 1) + NOTE_IDX[n[0]] + s
    return 440.0 * 2 ** ((n - 69) / 12)


def voice(buf, t0, kind, f, dur, vol, a=0.004, d=0.0, s=1.0, r=0.04, slide=None, vib=0.0, wrap=False):
    """Mix one synthesized note into buf (a list of floats)."""
    tab = TABS[kind]
    f = float(f)
    n_total = max(1, int((dur + r) * RATE))
    i0 = int(t0 * RATE)
    N = len(buf)
    inc = f * TS / RATE
    mul = (slide / f) ** (1.0 / n_total) if slide else 1.0
    an, dn = max(1, int(a * RATE)), int(d * RATE)
    dur_n, rn = int(dur * RATE), max(1, int(r * RATE))
    ph = 0.0
    for k in range(n_total):
        if k < an:
            e = k / an
        elif k < an + dn:
            e = 1 - (1 - s) * ((k - an) / dn)
        elif k < dur_n:
            e = s
        else:
            e = s * (1 - (k - dur_n) / rn)
            if e < 0:
                break
        idx = i0 + k
        if idx >= N:
            if not wrap:
                break
            idx %= N
        buf[idx] += tab[int(ph) % TS] * e * vol
        ph += inc * (1 + vib * math.sin(k * 0.0009)) if vib else inc
        inc *= mul


def noise(buf, t0, dur, vol, decay=8.0, lp=0.0, rise=False, wrap=False):
    """Mix filtered noise (lp 0..0.98 = how dark) with an exponential decay (or a rise)."""
    n = max(1, int(dur * RATE))
    i0 = int(t0 * RATE)
    N = len(buf)
    y = 0.0
    for k in range(n):
        x = random.uniform(-1, 1)
        y = y + (x - y) * (1 - lp) if lp else x
        e = math.exp(-decay * (n - k) / RATE) if rise else math.exp(-decay * k / RATE)
        idx = i0 + k
        if idx >= N:
            if not wrap:
                break
            idx %= N
        buf[idx] += y * e * vol


def _write(path, buf, peak=0.92, fade=0.0, floor=0.0):
    """Write buf as a 16-bit wav. peak = loudest allowed, floor = boost very quiet sounds up to this level,
    fade = seconds of fade-out at the end (so one-shot sounds never click)."""
    if fade:
        n = int(fade * RATE)
        for i in range(min(n, len(buf))):
            buf[-1 - i] *= i / n
    m = max(0.0001, max(abs(x) for x in buf))
    g = peak / m if m > peak else (floor / m if m < floor else 1.0)
    a = array.array("h", (int(max(-1.0, min(1.0, x * g)) * 32767) for x in buf))
    if sys.byteorder == "big":
        a.byteswap()
    tmp = path + ".tmp"
    with wave.open(tmp, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(a.tobytes())
    os.replace(tmp, path)


# ================================================================= sound effects
def _arp(b, t, kind, notes, gap, dur, vol, **kw):
    for i, n in enumerate(notes):
        voice(b, t + i * gap, kind, hz(n), dur, vol, **kw)


def _sfx_recipes():
    R = {}

    def sfx(name, length):
        def deco(fn):
            R[name] = (length, fn)
            return fn
        return deco

    # ---- interface
    @sfx("click", 0.08)
    def _(b):
        voice(b, 0, "sq", 1500, 0.02, 0.35, r=0.02); voice(b, 0.012, "sine", 900, 0.03, 0.3, r=0.03)

    @sfx("hover", 0.05)
    def _(b): voice(b, 0, "tri", 1100, 0.012, 0.2, r=0.02)

    @sfx("pop", 0.16)
    def _(b): voice(b, 0, "sine", 380, 0.05, 0.6, slide=900, r=0.05)

    @sfx("blip", 0.09)
    def _(b): voice(b, 0, "sq", random.choice((660, 740, 830)), 0.035, 0.22, r=0.03)

    @sfx("sparkle", 0.7)
    def _(b):
        for i in range(7):
            voice(b, i * 0.06, "sine", random.choice((1568, 1760, 2093, 2349, 2637)), 0.05, 0.25, r=0.18)

    @sfx("xp", 0.4)
    def _(b):
        voice(b, 0, "sine", 1319, 0.08, 0.5, r=0.12); voice(b, 0.07, "sine", 1760, 0.18, 0.5, r=0.2)

    @sfx("levelup", 1.2)
    def _(b):
        _arp(b, 0, "tri", ["C5", "E5", "G5", "C6", "E6"], 0.1, 0.12, 0.5, r=0.1)
        voice(b, 0.5, "sine", hz("G5"), 0.5, 0.35, r=0.3); voice(b, 0.5, "sine", hz("C6"), 0.5, 0.35, r=0.3)

    @sfx("success", 0.6)
    def _(b): _arp(b, 0, "tri", ["E5", "G5", "C6"], 0.09, 0.12, 0.5, r=0.15)

    @sfx("error", 0.45)
    def _(b):
        voice(b, 0, "saw", 170, 0.12, 0.35, slide=110, r=0.05); voice(b, 0.14, "saw", 130, 0.18, 0.35, slide=80, r=0.08)

    @sfx("day", 0.9)
    def _(b): _arp(b, 0, "sine", ["G5", "C6", "E6", "G6"], 0.09, 0.2, 0.4, r=0.25)

    @sfx("night", 1.0)
    def _(b): _arp(b, 0, "sine", ["E6", "B5", "G5", "E5"], 0.13, 0.25, 0.4, r=0.3)

    @sfx("achieve", 1.5)
    def _(b):
        _arp(b, 0, "tri", ["G4", "C5", "E5", "G5"], 0.1, 0.14, 0.5, r=0.1)
        for n in ("C5", "E5", "G5", "C6"):
            voice(b, 0.45, "sq", hz(n), 0.7, 0.14, r=0.4)
        voice(b, 0.45, "sine", hz("C6"), 0.8, 0.3, r=0.5)

    @sfx("toast", 0.3)
    def _(b): voice(b, 0, "sine", 988, 0.06, 0.4, r=0.1); voice(b, 0.06, "sine", 1319, 0.1, 0.4, r=0.15)

    # ---- characters
    @sfx("meow_jiji", 0.45)
    def _(b):
        voice(b, 0, "tri", 330, 0.12, 0.6, slide=520, a=0.03, r=0.02)
        voice(b, 0.12, "tri", 520, 0.15, 0.6, slide=300, r=0.06, vib=0.02)
        noise(b, 0, 0.25, 0.04, decay=12, lp=0.9)

    @sfx("meow_lily", 0.4)
    def _(b):
        voice(b, 0, "tri", 640, 0.1, 0.5, slide=900, a=0.02, r=0.02)
        voice(b, 0.1, "tri", 900, 0.13, 0.5, slide=560, r=0.05, vib=0.03)

    @sfx("oscar", 0.5)
    def _(b):
        voice(b, 0, "sq", 392, 0.06, 0.3, r=0.02); voice(b, 0.08, "sq", 523, 0.06, 0.3, r=0.02)
        voice(b, 0.2, "sine", 1568, 0.05, 0.4, r=0.15)       # cash-register ting

    @sfx("chatter", 0.7)
    def _(b):
        for i in range(8):
            voice(b, i * 0.075, "tri", random.choice((520, 620, 700, 840, 940)), 0.045, 0.4, r=0.02)

    @sfx("witch", 0.9)
    def _(b):
        _arp(b, 0, "sine", ["A5", "E6", "C#6", "G#5", "B5", "F#6"], 0.07, 0.1, 0.35, r=0.3)
        voice(b, 0, "sine", 440, 0.7, 0.12, slide=880, r=0.2, vib=0.03)

    @sfx("egg", 0.5)
    def _(b):
        voice(b, 0, "sine", 260, 0.12, 0.6, slide=620, r=0.03); voice(b, 0.14, "sine", 620, 0.15, 0.55, slide=300, r=0.08)

    @sfx("firefly", 0.5)
    def _(b): voice(b, 0, "sine", 1760, 0.06, 0.35, r=0.2); voice(b, 0.09, "sine", 2349, 0.06, 0.3, r=0.25)

    @sfx("star", 1.1)
    def _(b):
        _arp(b, 0, "sine", ["C6", "E6", "G6", "C7", "E7"], 0.06, 0.1, 0.35, r=0.35)
        noise(b, 0, 0.3, 0.05, decay=10, lp=0.2)

    @sfx("shooting", 0.8)
    def _(b):
        noise(b, 0, 0.7, 0.12, decay=4, lp=0.6, rise=True); voice(b, 0, "sine", 2800, 0.5, 0.1, slide=600, r=0.2)

    @sfx("konami", 1.0)
    def _(b):
        _arp(b, 0, "sq", ["C5", "C5", "G5", "G5", "A5", "A5", "G5"], 0.09, 0.08, 0.25, r=0.04)

    @sfx("xmas", 1.4)
    def _(b):
        _arp(b, 0, "sine", ["E5", "E5", "E5", "E5", "E5", "E5", "E5", "G5", "C5", "D5", "E5"], 0.12, 0.1, 0.4, r=0.15)
        for i in range(11):
            voice(b, i * 0.12, "sine", 3520, 0.02, 0.1, r=0.1)

    @sfx("brew", 1.4)
    def _(b):
        for i in range(10):
            voice(b, i * 0.12, "sine", random.uniform(180, 380), 0.05, 0.35, slide=random.uniform(380, 700), r=0.05)
        voice(b, 1.0, "sine", 880, 0.3, 0.3, r=0.2); voice(b, 1.1, "sine", 1319, 0.25, 0.3, r=0.25)

    # ---- quiz
    @sfx("q_start", 0.5)
    def _(b): voice(b, 0, "sq", 523, 0.07, 0.25, r=0.03); voice(b, 0.08, "sq", 784, 0.12, 0.25, r=0.08)

    @sfx("tick", 0.06)
    def _(b): voice(b, 0, "sine", 1000, 0.01, 0.45, r=0.03)

    @sfx("tick_urgent", 0.08)
    def _(b): voice(b, 0, "sq", 1600, 0.02, 0.35, r=0.04)

    @sfx("correct", 0.7)
    def _(b):
        _arp(b, 0, "tri", ["C5", "E5", "G5"], 0.07, 0.09, 0.5, r=0.08)
        voice(b, 0.2, "sine", hz("C6"), 0.3, 0.45, r=0.25)

    @sfx("streak", 1.0)
    def _(b):
        _arp(b, 0, "tri", ["C5", "E5", "G5", "C6", "E6", "G6"], 0.065, 0.1, 0.5, r=0.1)
        voice(b, 0.4, "sine", hz("C7"), 0.4, 0.3, r=0.4)

    @sfx("wrong", 0.6)
    def _(b):
        voice(b, 0, "saw", 220, 0.18, 0.4, slide=170, r=0.04); voice(b, 0.2, "saw", 165, 0.3, 0.4, slide=110, r=0.1)

    @sfx("lifeline", 0.5)
    def _(b):
        voice(b, 0, "sq", 300, 0.2, 0.3, slide=1400, r=0.05); voice(b, 0.2, "sine", 1760, 0.15, 0.4, r=0.2)

    @sfx("reveal", 0.5)
    def _(b): noise(b, 0, 0.35, 0.18, decay=7, lp=0.8, rise=True); voice(b, 0.25, "sine", 660, 0.15, 0.3, r=0.1)

    @sfx("count", 0.25)
    def _(b): voice(b, 0, "sq", 660, 0.12, 0.3, r=0.06)

    @sfx("go", 0.6)
    def _(b): voice(b, 0, "sq", 880, 0.4, 0.3, r=0.15); voice(b, 0, "sine", 1760, 0.4, 0.2, r=0.15)

    @sfx("drumroll", 1.4)
    def _(b):
        for i in range(36):
            noise(b, i * 0.036, 0.05, 0.12 + i * 0.004, decay=40, lp=0.5)
        noise(b, 1.3, 0.1, 0.0, decay=20)

    @sfx("fanfare", 2.2)
    def _(b):
        for t, n, d in ((0, "C5", .15), (.17, "C5", .15), (.34, "C5", .15), (.51, "C5", .35), (.9, "G#4", .35), (1.25, "A#4", .35), (1.6, "C5", .5)):
            voice(b, t, "sq", hz(n), d, 0.22, r=0.08); voice(b, t, "saw", hz(n) / 2, d, 0.18, r=0.08)
        voice(b, 1.6, "sine", hz("C6"), 0.6, 0.25, r=0.3)

    @sfx("win", 3.0)
    def _(b):
        notes = [("C5", 0), ("E5", .15), ("G5", .3), ("C6", .45), ("G5", .75), ("C6", .9), ("E6", 1.05), ("G6", 1.35)]
        for n, t in notes:
            voice(b, t, "tri", hz(n), 0.28, 0.45, r=0.15); voice(b, t, "sq", hz(n) / 2, 0.28, 0.12, r=0.15)
        for n in ("C5", "E5", "G5", "C6"):
            voice(b, 1.6, "tri", hz(n), 1.0, 0.25, r=0.8)
        noise(b, 1.6, 0.8, 0.1, decay=3, lp=0.3)

    @sfx("meh", 1.4)
    def _(b): _arp(b, 0, "tri", ["G4", "E4", "C4"], 0.2, 0.25, 0.4, r=0.3)

    @sfx("lose", 2.0)
    def _(b):
        for i, (n, d) in enumerate((("G4", .3), ("F#4", .3), ("F4", .3), ("E4", .9))):
            voice(b, i * 0.35, "saw", hz(n), d, 0.25, r=0.1, vib=0.03 if i == 3 else 0)
            voice(b, i * 0.35, "sq", hz(n) / 2, d, 0.12, r=0.1)

    # ---- boss window
    @sfx("block", 0.12)
    def _(b): voice(b, 0, "sq", 700, 0.02, 0.35, r=0.02); voice(b, 0, "sine", 140, 0.05, 0.5, slide=90, r=0.04)

    @sfx("del", 0.2)
    def _(b): voice(b, 0, "sq", 600, 0.08, 0.3, slide=180, r=0.05)

    @sfx("step", 0.07)
    def _(b): voice(b, 0, "tri", 600, 0.02, 0.35, r=0.03)

    @sfx("inbox", 0.15)
    def _(b): voice(b, 0, "sine", 440, 0.07, 0.45, slide=760, r=0.05)

    @sfx("outbox", 0.3)
    def _(b): voice(b, 0, "sine", 130, 0.08, 0.6, slide=70, r=0.06); voice(b, 0.08, "sine", 1175, 0.1, 0.35, r=0.15)

    @sfx("tile", 0.1)
    def _(b): voice(b, 0, "sine", 300, 0.04, 0.45, r=0.04)

    @sfx("run_start", 0.5)
    def _(b): voice(b, 0, "saw", 120, 0.35, 0.22, slide=480, r=0.1); noise(b, 0, 0.3, 0.05, decay=6, lp=0.9)

    @sfx("heart_lose", 0.7)
    def _(b):
        voice(b, 0, "sq", 520, 0.3, 0.3, slide=140, r=0.1); noise(b, 0, 0.3, 0.2, decay=9, lp=0.5)
        voice(b, 0.05, "sine", 70, 0.4, 0.5, slide=40, r=0.15)

    @sfx("heal", 0.9)
    def _(b): _arp(b, 0, "sine", ["C5", "E5", "G5", "C6", "E6", "G6"], 0.08, 0.14, 0.4, r=0.3)

    @sfx("hint", 0.7)
    def _(b): _arp(b, 0, "sine", ["E5", "B5", "G#5"], 0.12, 0.18, 0.4, r=0.3, vib=0.01)

    @sfx("zip", 0.45)
    def _(b): voice(b, 0, "saw", 200, 0.25, 0.25, slide=2400, r=0.1); noise(b, 0, 0.25, 0.1, decay=6, lp=0.5, rise=True)

    @sfx("rewind", 0.7)
    def _(b):
        voice(b, 0, "sine", 1800, 0.5, 0.3, slide=200, r=0.1, vib=0.04); noise(b, 0, 0.5, 0.1, decay=5, lp=0.7)

    @sfx("star1", 0.6)
    def _(b): voice(b, 0, "sine", hz("E6"), 0.1, 0.5, r=0.4); voice(b, 0, "tri", hz("E5"), 0.1, 0.3, r=0.3)

    @sfx("star2", 0.6)
    def _(b): voice(b, 0, "sine", hz("G6"), 0.1, 0.5, r=0.4); voice(b, 0, "tri", hz("G5"), 0.1, 0.3, r=0.3)

    @sfx("star3", 0.9)
    def _(b):
        voice(b, 0, "sine", hz("C7"), 0.15, 0.5, r=0.6); voice(b, 0, "tri", hz("C6"), 0.15, 0.3, r=0.5)
        voice(b, 0, "sine", hz("E7"), 0.15, 0.25, r=0.6)

    @sfx("clear", 1.6)
    def _(b):
        for i, n in enumerate(["C5", "E5", "G5", "C6"]):
            voice(b, i * 0.09, "tri", hz(n), 0.15, 0.45, r=0.1)
        for n in ("E5", "G5", "C6"):
            voice(b, 0.45, "sq", hz(n), 0.8, 0.12, r=0.5)
        voice(b, 0.45, "sine", hz("C6"), 0.9, 0.3, r=0.6)

    @sfx("hero_hover", 0.07)
    def _(b): voice(b, 0, "tri", 900, 0.015, 0.3, r=0.03)

    @sfx("hero_pick", 1.8)
    def _(b):
        voice(b, 0, "saw", 110, 0.7, 0.25, slide=880, r=0.1)
        _arp(b, 0.5, "sq", ["C5", "E5", "G5", "C6"], 0.08, 0.12, 0.25, r=0.2)
        noise(b, 0.85, 0.9, 0.22, decay=3.5, lp=0.3)
        voice(b, 0.85, "sine", hz("C6"), 0.9, 0.35, r=0.7); voice(b, 0.85, "sine", hz("G5"), 0.9, 0.25, r=0.7)

    @sfx("victory", 4.0)
    def _(b):
        seq = [("C5", 0, .2), ("C5", .22, .2), ("C5", .44, .2), ("G5", .7, .6), ("E5", 1.4, .2), ("F5", 1.65, .2), ("G5", 1.9, .2),
               ("C6", 2.2, 1.4)]
        for n, t, d in seq:
            voice(b, t, "sq", hz(n), d, 0.22, r=0.1); voice(b, t, "tri", hz(n) / 2, d, 0.3, r=0.1)
        for n in ("C5", "E5", "G5", "C6"):
            voice(b, 2.2, "tri", hz(n), 1.4, 0.2, r=1.0)
        noise(b, 2.2, 1.2, 0.12, decay=2.5, lp=0.3)

    # ---- Elleir
    @sfx("ship_fall", 4.2)
    def _(b):
        voice(b, 0, "sine", 2200, 4.0, 0.35, slide=140, r=0.1, vib=0.01)
        voice(b, 0, "saw", 1100, 4.0, 0.12, slide=70, r=0.1)
        noise(b, 0, 4.0, 0.2, decay=0.7, lp=0.85, rise=True)

    @sfx("boom", 2.6)
    def _(b):
        noise(b, 0, 2.4, 0.9, decay=2.2, lp=0.93); noise(b, 0, 0.3, 0.6, decay=14, lp=0.4)
        voice(b, 0, "sine", 120, 1.8, 0.9, slide=26, r=0.3); voice(b, 0, "saw", 60, 0.8, 0.3, slide=30, r=0.2)

    @sfx("riser", 2.4)
    def _(b):
        voice(b, 0, "sine", 150, 2.2, 0.5, slide=3400, r=0.1); voice(b, 0, "saw", 150, 2.2, 0.18, slide=1700, r=0.1)
        noise(b, 0, 2.2, 0.3, decay=1.2, lp=0.5, rise=True)

    @sfx("rumble", 1.8)
    def _(b): noise(b, 0, 1.7, 0.7, decay=0.8, lp=0.97); voice(b, 0, "sine", 48, 1.7, 0.5, r=0.1, vib=0.05)

    @sfx("alien_laugh", 1.6)
    def _(b):
        for i, f in enumerate((520, 470, 420, 380, 330)):
            voice(b, i * 0.2, "sq", f, 0.12, 0.28, slide=f * 0.8, r=0.04, vib=0.06)
            voice(b, i * 0.2, "saw", f / 2, 0.12, 0.2, r=0.04)

    @sfx("morph", 1.5)
    def _(b):
        voice(b, 0, "saw", 200, 0.6, 0.2, slide=1000, r=0.05)
        _arp(b, 0.25, "sq", ["C5", "E5", "G5", "C6", "E6"], 0.07, 0.1, 0.22, r=0.15)
        for i in range(8):
            voice(b, 0.5 + i * 0.07, "sine", random.choice((1568, 2093, 2637, 3136)), 0.05, 0.25, r=0.25)
        noise(b, 0.7, 0.5, 0.15, decay=5, lp=0.3)

    @sfx("elleir_talk", 0.4)
    def _(b):
        for i in range(4):
            voice(b, i * 0.07, "sq", random.choice((900, 1100, 1300, 1500)), 0.04, 0.18,
                  slide=random.choice((600, 1900)), r=0.02)

    @sfx("fly_away", 1.4)
    def _(b):
        voice(b, 0, "saw", 250, 1.2, 0.25, slide=2600, r=0.1, vib=0.02); noise(b, 0, 1.2, 0.12, decay=2, lp=0.7, rise=True)

    @sfx("summon", 1.2)
    def _(b):
        voice(b, 0, "sine", 600, 1.1, 0.4, r=0.1, vib=0.4); voice(b, 0, "sine", 900, 1.1, 0.2, r=0.1, vib=0.3)

    @sfx("geiger", 0.05)
    def _(b): noise(b, 0, 0.012, 0.5, decay=250)

    @sfx("alarm", 1.2)
    def _(b):
        for i in range(4):
            voice(b, i * 0.3, "sq", 880 if i % 2 == 0 else 660, 0.25, 0.22, r=0.04)

    return R


# ================================================================= music
MAJOR = [0, 2, 4, 5, 7, 9, 11]
MINOR = [0, 2, 3, 5, 7, 8, 10]
PENT = [0, 2, 4, 7, 9]
MINPENT = [0, 3, 5, 7, 10]


def _track(name):
    """Returns (length_seconds, build_fn(buf)). Everything wraps around so the loop is seamless."""
    cfgs = dict(
        garden_day=dict(bpm=104, bars=16, root=60, prog=[0, 9, 5, 7], scale=PENT, minor=False, style="day", seed=3),
        garden_night=dict(bpm=70, bars=12, root=57, prog=[0, 8, 3, 10], scale=MINPENT, minor=True, style="night", seed=5),
        quiz=dict(bpm=126, bars=16, root=60, prog=[0, 7, 9, 5], scale=PENT, minor=False, style="quiz", seed=7),
        rad=dict(bpm=78, bars=8, root=45, prog=[0, 1, 0, 6], scale=MINPENT, minor=True, style="rad", seed=11),
        boss=dict(bpm=144, bars=16, root=45, prog=[0, 0, 8, 7], scale=MINPENT, minor=True, style="boss", seed=13),
    )
    c = cfgs[name]
    beat = 60.0 / c["bpm"]
    bar = beat * 4
    length = c["bars"] * bar

    def build(buf):
        rnd = random.Random(c["seed"])
        root, sc, minor, style = c["root"], c["scale"], c["minor"], c["style"]
        third = 3 if minor else 4

        def chord(bar_i):
            r = root + c["prog"][bar_i % len(c["prog"])]
            return [r, r + third, r + 7]

        # melody notes drawn from the scale, a gentle random walk, same each time (seeded)
        deg = 2
        for bi in range(c["bars"]):
            t0 = bi * bar
            ch = chord(bi)
            r = ch[0]
            if style == "day":
                voice(buf, t0, "sine", hz(r - 12), beat * 1.8, 0.30, a=0.01, r=0.2, wrap=True)
                voice(buf, t0 + beat * 2, "sine", hz(r - 12 + 7), beat * 1.8, 0.24, a=0.01, r=0.2, wrap=True)
                for n in ch:
                    voice(buf, t0, "sine", hz(n), bar * 0.95, 0.07, a=0.3, r=0.5, wrap=True)
                for k in range(8):
                    noise(buf, t0 + k * beat / 2, 0.05, 0.015, decay=70, lp=0.2, wrap=True)
                if bi % 2 == 0 or bi % 4 == 3:
                    t = 0.0
                    for ln in rnd.choice(([1, 1, 2], [1.5, .5, 1, 1], [1, .5, .5, 2], [2, 1, 1])):
                        deg = max(0, min(len(sc) * 2 - 1, deg + rnd.choice((-2, -1, 1, 2))))
                        note = root + 12 + sc[deg % len(sc)] + 12 * (deg // len(sc)) + c["prog"][bi % 4] * 0
                        voice(buf, t0 + t * beat, "tri", hz(note), ln * beat * 0.9, 0.22, a=0.01, r=0.12, wrap=True)
                        t += ln
            elif style == "night":
                for k in range(8):                           # music-box arpeggio
                    n = ch[k % 3] + 12 * (1 + (k % 3 == 2))
                    voice(buf, t0 + k * beat / 2, "sine", hz(n), 0.3, 0.2, a=0.003, d=0.25, s=0.0, r=0.4, wrap=True)
                voice(buf, t0, "sine", hz(r - 12), bar, 0.28, a=0.3, r=0.6, wrap=True)
                for n in ch:
                    voice(buf, t0, "tri", hz(n), bar, 0.05, a=0.8, r=1.0, wrap=True)
                if bi % 3 == 2:
                    deg = rnd.randrange(len(sc))
                    voice(buf, t0 + beat * 2, "sine", hz(root + 24 + sc[deg]), beat * 2, 0.16, a=0.02, d=0.5, s=0.2, r=0.8, wrap=True)
            elif style == "quiz":
                for k in range(8):
                    n = r - 12 + (0 if k % 4 != 3 else 7)
                    voice(buf, t0 + k * beat / 2, "saw", hz(n), beat * 0.4, 0.16, a=0.003, r=0.05, wrap=True)
                for k in range(4):
                    voice(buf, t0 + k * beat, "sine", 150, 0.1, 0.55, slide=45, r=0.05, wrap=True)       # kick
                    noise(buf, t0 + k * beat + beat / 2, 0.04, 0.07, decay=90, lp=0.1, wrap=True)       # hat
                for k in (1, 3):
                    noise(buf, t0 + k * beat, 0.12, 0.18, decay=28, lp=0.3, wrap=True)                  # snare
                t = 0.0
                while t < 4:
                    ln = rnd.choice((0.5, 0.5, 1.0, 0.75, 0.25))
                    if t + ln > 4:
                        ln = 4 - t
                    if rnd.random() < 0.8:
                        deg = max(0, min(len(sc) * 2 - 1, deg + rnd.choice((-2, -1, 0, 1, 2, 3))))
                        n = root + 12 + sc[deg % len(sc)] + 12 * (deg // len(sc))
                        voice(buf, t0 + t * beat, "pulse", hz(n), ln * beat * 0.85, 0.15, a=0.004, r=0.05, wrap=True)
                    t += ln
                if bi % 4 == 0:
                    for n in ch:
                        voice(buf, t0, "sq", hz(n), beat * 0.4, 0.05, r=0.1, wrap=True)
            elif style == "rad":
                voice(buf, t0, "saw", hz(r), bar, 0.10, a=0.8, r=1.2, vib=0.01, wrap=True)
                voice(buf, t0, "saw", hz(r + 1), bar, 0.07, a=0.8, r=1.2, vib=0.012, wrap=True)
                voice(buf, t0, "sine", hz(r - 12), bar, 0.28, a=0.4, r=0.8, wrap=True)
                if bi % 2 == 0:
                    voice(buf, t0 + beat, "sine", hz(root + 36 + rnd.choice(sc)), beat * 3, 0.12, a=0.6, r=1.2,
                          slide=hz(root + 36 + rnd.choice(sc)), vib=0.03, wrap=True)
                for k in (0, 2):                              # heartbeat
                    voice(buf, t0 + k * beat, "sine", 90, 0.14, 0.5, slide=40, r=0.08, wrap=True)
                    voice(buf, t0 + k * beat + 0.18, "sine", 80, 0.12, 0.35, slide=38, r=0.08, wrap=True)
                for _ in range(rnd.randint(4, 9)):            # geiger counter
                    noise(buf, t0 + rnd.random() * bar, 0.012, 0.35, decay=250, wrap=True)
            else:                                             # boss
                for k in range(16):
                    n = r - 12 + (12 if k % 8 == 6 else 0)
                    voice(buf, t0 + k * beat / 4, "saw", hz(n), beat * 0.2, 0.17, a=0.002, r=0.03, wrap=True)
                for k in range(4):
                    voice(buf, t0 + k * beat, "sine", 160, 0.12, 0.65, slide=40, r=0.05, wrap=True)
                for k in range(8):
                    noise(buf, t0 + k * beat / 2 + beat / 4, 0.03, 0.06, decay=100, lp=0.1, wrap=True)
                for k in (1, 3):
                    noise(buf, t0 + k * beat, 0.14, 0.22, decay=26, lp=0.25, wrap=True)
                    voice(buf, t0 + k * beat, "sine", 190, 0.08, 0.3, slide=110, r=0.04, wrap=True)
                for k in range(8):
                    n = ch[k % 3] + 12 * (1 + (k // 3 % 2))
                    voice(buf, t0 + k * beat / 2, "pulse", hz(n), beat * 0.3, 0.09, a=0.003, r=0.05, wrap=True)
                if bi % 2 == 1:
                    t = 0.0
                    for ln in rnd.choice(([1, 1, 2], [.5, .5, 1, 2], [1.5, 1.5, 1])):
                        deg = max(0, min(len(sc) * 2 - 1, deg + rnd.choice((-2, -1, 1, 2))))
                        n = root + 24 + sc[deg % len(sc)] + 12 * (deg // len(sc))
                        voice(buf, t0 + t * beat, "sq", hz(n), ln * beat * 0.9, 0.12, a=0.005, r=0.1, vib=0.01, wrap=True)
                        t += ln
            time.sleep(0)                                      # let the UI thread breathe

    return length, build


QUIET = {"hover", "tick", "step", "geiger", "tile", "blip", "hero_hover"}
TRACKS = ["garden_day", "garden_night", "quiz", "rad", "boss"]

# ================================================================= backends
class _Silent:
    name = "silent"

    def sfx(self, path, vol): pass
    def music(self, path, vol): pass
    def stop_music(self): pass
    def set_music_volume(self, vol): pass
    def poll(self): pass
    def close(self): pass


class _Pygame(_Silent):
    name = "pygame"

    def __init__(self):
        import pygame
        self.pg = pygame
        pygame.mixer.pre_init(RATE, -16, 1, 512)
        pygame.mixer.init()
        pygame.mixer.set_num_channels(20)
        pygame.mixer.set_reserved(1)
        self.mch = pygame.mixer.Channel(0)
        self.cache = {}
        self.cur = None
        self.mvol = 0.5

    def _snd(self, path):
        s = self.cache.get(path)
        if s is None:
            s = self.cache[path] = self.pg.mixer.Sound(path)
        return s

    def sfx(self, path, vol):
        s = self._snd(path)
        s.set_volume(vol)
        s.play()

    def music(self, path, vol):
        self.mvol = vol
        if path == self.cur:
            self.mch.set_volume(vol)
            return
        self.cur = path
        self.mch.fadeout(500)
        self.mch.set_volume(vol)
        self.mch.play(self._snd(path), loops=-1, fade_ms=900)

    def stop_music(self):
        self.cur = None
        self.mch.fadeout(600)

    def set_music_volume(self, vol):
        self.mvol = vol
        self.mch.set_volume(vol)

    def close(self):
        try:
            self.pg.mixer.quit()
        except Exception:
            pass


class _MCI(_Silent):
    """Windows built-in multimedia (winmm). Each sound gets its own alias so they overlap."""
    name = "windows-mci"

    def __init__(self):
        import ctypes
        self.mci = ctypes.windll.winmm.mciSendStringW
        self.n = 0
        self.live = []
        self.cur = None
        self.mvol = 0.5

    def _cmd(self, s):
        import ctypes
        buf = ctypes.create_unicode_buffer(128)
        err = self.mci(s, buf, 127, 0)
        return buf.value if err == 0 else None

    def _vol(self, alias, v):
        self._cmd(f"setaudio {alias} volume to {int(max(0.0, min(1.0, v)) * 1000)}")

    def sfx(self, path, vol):
        if len(self.live) > 18:
            return
        self.n += 1
        al = f"jgs{self.n}"
        if self._cmd(f'open "{path}" type waveaudio alias {al}') is None:
            return
        self._vol(al, vol)
        self._cmd(f"play {al}")
        self.live.append(al)

    def music(self, path, vol):
        self.mvol = vol
        if path == self.cur:
            self._vol("jgbgm", vol)
            return
        self._cmd("close jgbgm")
        self.cur = path
        if self._cmd(f'open "{path}" type waveaudio alias jgbgm') is not None:
            self._vol("jgbgm", vol)
            self._cmd("play jgbgm")

    def stop_music(self):
        self.cur = None
        self._cmd("stop jgbgm")
        self._cmd("close jgbgm")

    def set_music_volume(self, vol):
        self.mvol = vol
        self._vol("jgbgm", vol)

    def poll(self):
        for al in list(self.live):
            if self._cmd(f"status {al} mode") != "playing":
                self._cmd(f"close {al}")
                self.live.remove(al)
        if self.cur and self._cmd("status jgbgm mode") == "stopped":      # loop the music
            self._cmd("play jgbgm from 0")

    def close(self):
        self._cmd("close all")


class _Proc(_Silent):
    """Command-line players: afplay (mac), paplay / aplay / play / ffplay (linux)."""
    name = "command-line player"

    def __init__(self):
        self.cmd = None
        for exe, extra in (("afplay", []), ("paplay", []), ("aplay", ["-q"]), ("play", ["-q"]),
                           ("ffplay", ["-nodisp", "-autoexit", "-loglevel", "quiet"])):
            p = shutil.which(exe)
            if p:
                self.cmd = [p] + extra
                self.exe = exe
                break
        if not self.cmd:
            raise RuntimeError("no player")
        self.procs = []
        self.mproc = None
        self.cur = None
        self.mvol = 0.5
        self.gen = 0

    def _args(self, path, vol):
        if self.exe == "afplay":
            return self.cmd + ["-v", f"{vol:.2f}", path]
        if self.exe == "paplay":
            return self.cmd + [f"--volume={int(vol * 65536)}", path]
        if self.exe == "play":
            return self.cmd + ["-v", f"{vol:.2f}", path]
        return self.cmd + [path]

    def _spawn(self, path, vol):
        return subprocess.Popen(self._args(path, vol), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                stdin=subprocess.DEVNULL)

    def sfx(self, path, vol):
        self.poll()
        if len(self.procs) < 8:
            self.procs.append(self._spawn(path, vol))

    def music(self, path, vol):
        self.mvol = vol
        if path == self.cur:
            return
        self.stop_music()
        self.cur = path
        self.gen += 1
        gen = self.gen

        def loop():
            while self.gen == gen and self.cur == path:
                try:
                    self.mproc = self._spawn(path, self.mvol)
                    self.mproc.wait()
                except Exception:
                    return
        threading.Thread(target=loop, daemon=True).start()

    def stop_music(self):
        self.gen += 1
        self.cur = None
        p = self.mproc
        if p and p.poll() is None:
            try:
                p.terminate()
            except Exception:
                pass

    def poll(self):
        self.procs = [p for p in self.procs if p.poll() is None]

    def close(self):
        self.stop_music()
        for p in self.procs:
            try:
                p.terminate()
            except Exception:
                pass


# ================================================================= public API
MODES = ["all", "sfx", "music", "off"]
MODE_LABEL = {"all": "Sound: ON", "sfx": "Sound: FX", "music": "Sound: MUSIC", "off": "Sound: OFF"}
MUSIC_VOL = 0.5
SFX_VOL = 0.8

_backend = _Silent()
_dir = None
_mode = "all"
_save = None
_ready = set()          # names of generated files
_wanted = None          # music the game wants right now (None = silence)
_playing = None
_last = {}
_scenes = []
_gen_started = False
_lock = threading.Lock()


def _home():
    base = os.environ.get("JIJI_GARDEN_HOME") or os.path.join(os.path.expanduser("~"), ".jiji_garden")
    return os.path.join(base, "audio_" + VER)


def _path(name):
    return os.path.join(_dir, name + ".wav")


def _generate():
    """Background thread: synthesize anything missing, small sounds first, then the music tracks."""
    try:
        random.seed(99)
        recipes = _sfx_recipes()
        for name, (length, fn) in recipes.items():
            p = _path(name)
            if not os.path.exists(p):
                buf = [0.0] * int((length + 0.2) * RATE)
                fn(buf)
                _write(p, buf, 0.9, fade=0.03, floor=0.0 if name in QUIET else 0.55)
            _ready.add(name)
        for name in TRACKS:
            p = _path(name)
            if not os.path.exists(p):
                length, build = _track(name)
                buf = [0.0] * int(length * RATE)
                build(buf)
                _write(p, buf, 0.8)
            _ready.add(name)
    except Exception:
        pass


def _generate_offprocess():
    """Synthesize the sounds in a SEPARATE low-priority process so the game's UI thread never competes for the GIL.
    This thread only waits for files to appear. Falls back to in-process generation if a child can't be started."""
    try:
        import subprocess
        kw = {}
        if sys.platform.startswith("win"):
            kw["creationflags"] = 0x00004000 | 0x08000000      # BELOW_NORMAL priority, no console window
        else:
            kw["preexec_fn"] = lambda: os.nice(10)
        proc = subprocess.Popen([sys.executable, os.path.abspath(__file__), "--gen", _dir],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kw)
    except Exception:
        _generate()
        return
    names = list(_sfx_recipes().keys()) + list(TRACKS)
    waited = 0.0
    while names and waited < 240:
        time.sleep(0.4)
        waited += 0.4
        for n in list(names):
            if os.path.exists(_path(n)):
                try:
                    if os.path.getsize(_path(n)) > 44:
                        _ready.add(n)
                        names.remove(n)
                except OSError:
                    pass
        if proc.poll() is not None and names:
            for n in list(names):                       # child finished: take whatever exists
                if os.path.exists(_path(n)):
                    _ready.add(n)
                    names.remove(n)
            if names:
                _generate()                              # child died early: finish in-process
            return


def init(save=None):
    """Call once at startup. Chooses a backend and starts generating sound files in the background."""
    global _backend, _dir, _mode, _save, _gen_started
    try:
        _save = save
        if save is not None:
            m = save.data.setdefault("audio", {}).get("mode", "all")
            _mode = m if m in MODES else "all"
        _dir = _home()
        os.makedirs(_dir, exist_ok=True)
        for make in (_Pygame, _MCI if sys.platform.startswith("win") else None, _Proc):
            if make is None:
                continue
            try:
                _backend = make()
                break
            except Exception:
                _backend = _Silent()
        if not _gen_started:
            _gen_started = True
            threading.Thread(target=_generate_offprocess, daemon=True).start()
    except Exception:
        _backend = _Silent()


def backend_name():
    return _backend.name


def mode():
    return _mode


def mode_label():
    return MODE_LABEL[_mode]


def cycle_mode():
    """all -> fx only -> music only -> off. Returns the new label."""
    global _mode
    _mode = MODES[(MODES.index(_mode) + 1) % len(MODES)]
    if _save is not None:
        try:
            _save.data.setdefault("audio", {})["mode"] = _mode
            _save.dirty = True
        except Exception:
            pass
    _apply_music(force=True)
    if _mode in ("all", "sfx"):
        sfx("click")
    return mode_label()


def sfx(name, vol=1.0, gap=0.04):
    """Play a sound effect (ignored when muted, not generated yet, or repeated too fast)."""
    try:
        if _mode not in ("all", "sfx") or name not in _ready:
            return
        now = time.monotonic()
        if now - _last.get(name, 0) < gap:
            return
        _last[name] = now
        _backend.sfx(_path(name), SFX_VOL * vol)
    except Exception:
        pass


def _apply_music(force=False):
    global _playing
    try:
        want = _wanted if _mode in ("all", "music") else None
        if want is None:
            if _playing is not None or force:
                _backend.stop_music()
            _playing = None
            return
        if want not in _ready:
            return
        if want != _playing or force:
            _backend.music(_path(want), MUSIC_VOL)
            _playing = want
    except Exception:
        pass


def music(name):
    """Choose the background track (None = silence). Switching is smooth; repeating the same name is free."""
    global _wanted
    _wanted = name
    _apply_music()


def scene_push(name):
    """A window (quiz, boss fight...) takes over the music until scene_pop."""
    if name not in _scenes:
        _scenes.append(name)


def scene_pop(name):
    if name in _scenes:
        _scenes.remove(name)


def scene():
    return _scenes[-1] if _scenes else None


def poll():
    """Call a few times per second from the UI loop: keeps loops going and starts music once it is generated."""
    try:
        _backend.poll()
        _apply_music()
    except Exception:
        pass


def shutdown():
    try:
        _backend.close()
    except Exception:
        pass


if __name__ == "__main__" and len(sys.argv) >= 3 and sys.argv[1] == "--gen":
    _dir = sys.argv[2]
    os.makedirs(_dir, exist_ok=True)
    _generate()


# audio.xxx / winfx.xxx keep working for the other sections and files
winfx = _Section(globals())
audio = _Section(globals())


# ====================================================================================================
# ===== SECTION: save.py
# ====================================================================================================
"""save.py - progress saving, daily streak and achievements (trophies)."""
import datetime
import json
import os
import tempfile
import time
from pathlib import Path

SAVE_DIR = Path(os.environ.get("JIJI_GARDEN_HOME", Path.home() / ".jiji_garden"))
SAVE_PATH = SAVE_DIR / "save.json"

DEFAULTS = {
    "version": 2,
    "xp": 0,
    "level": 1,
    "counts": {"bread": 0, "wish": 0, "fly": 0, "egg": 0},
    "stats": {},          # simple counters: runs, brews, oscar_asks, stars_caught, ...
    "met": [],            # characters the player has talked to
    "achievements": {},   # id -> unlock timestamp
    "quiz": {"played": 0, "best_score": 0, "answered": 0, "correct": 0, "best_streak": 0,
             "wins": 0, "topics": {}},
    "daily": {"last": "", "streak": 0, "best": 0},
    "quiz_prefs": {},
    "api_key": "",
    "boss": {},           # crashed, hero, level, stars{}, defeated, perfect, skipped, won{}
    "perks": {},          # things bought at Oscar's Cart (oven, hearts, lanterns, pets ...)
}


def _merge(base, extra):
    out = {}
    for k, v in base.items():
        if isinstance(v, dict):
            got = extra.get(k) if isinstance(extra.get(k), dict) else {}
            out[k] = _merge(v, got) if k in ("counts", "quiz", "daily") else dict(got)
            if k in ("counts", "quiz", "daily"):
                for kk, vv in got.items():
                    out[k].setdefault(kk, vv)
        elif isinstance(v, list):
            out[k] = list(extra.get(k, v)) if isinstance(extra.get(k, v), list) else list(v)
        else:
            val = extra.get(k, v)
            out[k] = val if isinstance(val, type(v)) else v
    return out


class SaveData:
    """Tiny JSON save file. Never raises: a broken file just means a fresh start."""

    def __init__(self, path=None):
        self.path = Path(path) if path else SAVE_PATH
        self.data = _merge(DEFAULTS, {})
        self.dirty = False
        self.load_error = None
        self.load()

    # ---- disk
    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            if isinstance(raw, dict):
                self.data = _merge(DEFAULTS, raw)
        except FileNotFoundError:
            pass
        except Exception as exc:
            self.load_error = str(exc)
            try:  # keep the unreadable file instead of overwriting it
                self.path.replace(self.path.with_suffix(".broken"))
            except Exception:
                pass

    def save(self, force=False):
        if not (self.dirty or force):
            return True
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=str(self.path.parent), suffix=".tmp")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=1)
            try:
                os.chmod(tmp, 0o600)  # the file can hold the API key
            except Exception:
                pass
            os.replace(tmp, self.path)
            self.dirty = False
            return True
        except Exception:
            return False

    def touch(self):
        self.dirty = True

    # ---- helpers
    def stat(self, name, n=1):
        st = self.data["stats"]
        st[name] = st.get(name, 0) + n
        self.dirty = True
        return st[name]

    def get(self, name, default=0):
        return self.data["stats"].get(name, default)

    def meet(self, who):
        if who not in self.data["met"]:
            self.data["met"].append(who)
            self.dirty = True

    def daily_checkin(self, today=None):
        """Returns (streak, is_new_day)."""
        today = today or datetime.date.today()
        d = self.data["daily"]
        if d["last"] == today.isoformat():
            return d["streak"], False
        try:
            last = datetime.date.fromisoformat(d["last"]) if d["last"] else None
        except Exception:
            last = None
        if last and (today - last).days == 1:
            d["streak"] += 1
        else:
            d["streak"] = 1
        d["best"] = max(d["best"], d["streak"])
        d["last"] = today.isoformat()
        self.dirty = True
        return d["streak"], True


# --------------------------------------------------------------- ACHIEVEMENTS
# (id, icon colour, name, description, xp reward, predicate(data) -> bool, progress(data) -> (have, need) or None)
def _q(d):
    return d["quiz"]


def _earned(d, k):
    """Lifetime total of a collectable (spending it in the shop never lowers this)."""
    return max(d["stats"].get("earned_" + k, 0), d["counts"].get(k, 0))


def _topics_with(d, n):
    return sum(1 for c, _t in d["quiz"]["topics"].values() if c >= n)


ACHIEVEMENTS = [
    ("first_run", "#ffd166", "First Spell", "Run a line of code.", 10,
     lambda d: d["stats"].get("runs", 0) >= 1, lambda d: (d["stats"].get("runs", 0), 1)),
    ("runs_25", "#ffb347", "Code Tinkerer", "Run 25 lines of code.", 25,
     lambda d: d["stats"].get("runs", 0) >= 25, lambda d: (d["stats"].get("runs", 0), 25)),
    ("runs_100", "#ff8fab", "Code Wizard", "Run 100 lines of code.", 60,
     lambda d: d["stats"].get("runs", 0) >= 100, lambda d: (d["stats"].get("runs", 0), 100)),
    ("brew_1", "#c77dff", "Cauldron Cook", "Brew a recipe in Alice's pot.", 15,
     lambda d: d["stats"].get("brews", 0) >= 1, lambda d: (d["stats"].get("brews", 0), 1)),
    ("brew_10", "#9d4edd", "Potion Master", "Brew 10 recipes.", 40,
     lambda d: d["stats"].get("brews", 0) >= 10, lambda d: (d["stats"].get("brews", 0), 10)),
    ("ask_1", "#2a9d8f", "Curious Cat", "Ask Oscar a question.", 10,
     lambda d: d["stats"].get("oscar_asks", 0) >= 1, lambda d: (d["stats"].get("oscar_asks", 0), 1)),
    ("ask_10", "#4cc9f0", "Student of Oscar", "Ask Oscar 10 questions.", 40,
     lambda d: d["stats"].get("oscar_asks", 0) >= 10, lambda d: (d["stats"].get("oscar_asks", 0), 10)),
    ("bread_10", "#d08c3c", "Bread Winner", "Collect 10 loaves of bread.", 20,
     lambda d: _earned(d, "bread") >= 10, lambda d: (_earned(d, "bread"), 10)),
    ("wish_10", "#4cc9f0", "Wishful Thinker", "Collect 10 wishes.", 20,
     lambda d: _earned(d, "wish") >= 10, lambda d: (_earned(d, "wish"), 10)),
    ("fly_10", "#d9ed3a", "Lantern Keeper", "Catch 10 fireflies.", 20,
     lambda d: _earned(d, "fly") >= 10, lambda d: (_earned(d, "fly"), 10)),
    ("egg_10", "#ff9ecb", "Egg Hunter", "Pop 10 eggs.", 20,
     lambda d: _earned(d, "egg") >= 10, lambda d: (_earned(d, "egg"), 10)),
    ("level_5", "#ffd166", "Rising Star", "Reach level 5.", 30,
     lambda d: d["level"] >= 5, lambda d: (d["level"], 5)),
    ("level_10", "#ffb703", "Garden Legend", "Reach level 10.", 80,
     lambda d: d["level"] >= 10, lambda d: (d["level"], 10)),
    ("meet_all", "#ff8fab", "Social Butterfly", "Talk to Jiji, Lily, Oscar, Alice and Marites.", 30,
     lambda d: {"Jiji", "Lily", "Oscar", "Alice", "Marites"} <= set(d["met"]),
     lambda d: (len({"Jiji", "Lily", "Oscar", "Alice", "Marites"} & set(d["met"])), 5)),
    ("star_1", "#fff3b0", "Shooting Star", "Catch a shooting star at night.", 20,
     lambda d: d["stats"].get("stars_caught", 0) >= 1, lambda d: (d["stats"].get("stars_caught", 0), 1)),
    ("star_10", "#fff3b0", "Comet Chaser", "Catch 10 shooting stars.", 50,
     lambda d: d["stats"].get("stars_caught", 0) >= 10, lambda d: (d["stats"].get("stars_caught", 0), 10)),
    ("konami", "#ef476f", "Old School", "Enter the secret code.", 25,
     lambda d: d["stats"].get("konami", 0) >= 1, lambda d: (d["stats"].get("konami", 0), 1)),
    ("quiz_1", "#ff6fa5", "Chismis Starter", "Finish a quiz with Marites.", 15,
     lambda d: _q(d)["played"] >= 1, lambda d: (_q(d)["played"], 1)),
    ("quiz_10", "#ff6fa5", "Quiz Regular", "Finish 10 quizzes.", 60,
     lambda d: _q(d)["played"] >= 10, lambda d: (_q(d)["played"], 10)),
    ("quiz_win", "#ffd166", "Top of the Class", "Finish a quiz in first place.", 30,
     lambda d: _q(d)["wins"] >= 1, lambda d: (_q(d)["wins"], 1)),
    ("quiz_perfect", "#80ed99", "Flawless", "Answer every question right in a quiz of 5 or more.", 50,
     lambda d: d["stats"].get("perfect_quizzes", 0) >= 1, lambda d: (d["stats"].get("perfect_quizzes", 0), 1)),
    ("quiz_streak_10", "#ff595e", "On Fire", "Get 10 right answers in a row.", 40,
     lambda d: _q(d)["best_streak"] >= 10, lambda d: (_q(d)["best_streak"], 10)),
    ("quiz_100", "#4895ef", "Hundred Answers", "Answer 100 quiz questions in total.", 50,
     lambda d: _q(d)["answered"] >= 100, lambda d: (_q(d)["answered"], 100)),
    ("quiz_marathon", "#e63946", "Gossip Marathon", "Finish a quiz with 50 or more questions.", 80,
     lambda d: d["stats"].get("marathons", 0) >= 1, lambda d: (d["stats"].get("marathons", 0), 1)),
    ("quiz_ai", "#72efdd", "AI Challenger", "Answer a question written by AI.", 20,
     lambda d: d["stats"].get("ai_answered", 0) >= 1, lambda d: (d["stats"].get("ai_answered", 0), 1)),
    ("well_rounded", "#06d6a0", "Well Rounded", "Get 5 right answers in 8 different quiz topics.", 70,
     lambda d: _topics_with(d, 5) >= 8, lambda d: (_topics_with(d, 5), 8)),
    ("daily_3", "#ffb347", "Regular Visitor", "Visit the garden 3 days in a row.", 30,
     lambda d: d["daily"]["best"] >= 3, lambda d: (d["daily"]["best"], 3)),
    ("daily_7", "#ff8fab", "Garden Resident", "Visit the garden 7 days in a row.", 80,
     lambda d: d["daily"]["best"] >= 7, lambda d: (d["daily"]["best"], 7)),
]
ACHIEVEMENTS += [
    ("hero_chosen", "#ff4d6d", "Hero Chosen", "Pick your hero against Elleir.", 30,
     lambda d: bool(d["boss"].get("hero")), None),
    ("boss_half", "#4cc9f0", "Halfway Hero", "Clear 5 levels of the Elleir fight.", 40,
     lambda d: len(d["boss"].get("stars", {})) >= 5, lambda d: (len(d["boss"].get("stars", {})), 5)),
    ("elleir_defeated", "#7CFC00", "Elleir Defeated", "Beat Elleir and save the garden.", 150,
     lambda d: d["boss"].get("defeated", 0) >= 1, None),
    ("perfect_hero", "#ffd700", "Perfect Hero", "Get 3 stars on all 10 levels.", 100,
     lambda d: len(d["boss"].get("stars", {})) >= 10 and all(v >= 3 for v in d["boss"]["stars"].values()),
     lambda d: (sum(1 for v in d["boss"].get("stars", {}).values() if v >= 3), 10)),
]
ACHIEVEMENTS += [
    ("too_strong", "#ffffff", "Too Powerful", "Be so strong that Elleir runs away.", 60,
     lambda d: d["stats"].get("scared_elleir", 0) >= 1, None),
]
ACHIEVEMENTS += [
    # ---- collecting (lifetime totals, so spending in the shop never un-earns anything)
    ("bread_50", "#d08c3c", "Bread Baron", "Collect 50 loaves of bread.", 40,
     lambda d: _earned(d, "bread") >= 50, lambda d: (_earned(d, "bread"), 50)),
    ("bread_150", "#b5702a", "Bread Tycoon", "Collect 150 loaves of bread.", 90,
     lambda d: _earned(d, "bread") >= 150, lambda d: (_earned(d, "bread"), 150)),
    ("wish_50", "#4cc9f0", "Wishing Well", "Collect 50 wishes.", 40,
     lambda d: _earned(d, "wish") >= 50, lambda d: (_earned(d, "wish"), 50)),
    ("wish_150", "#2fa8d8", "Star Whisperer", "Collect 150 wishes.", 90,
     lambda d: _earned(d, "wish") >= 150, lambda d: (_earned(d, "wish"), 150)),
    ("fly_50", "#d9ed3a", "Lantern Parade", "Catch 50 fireflies.", 40,
     lambda d: _earned(d, "fly") >= 50, lambda d: (_earned(d, "fly"), 50)),
    ("egg_50", "#ff9ecb", "Egg Collector", "Pop 50 eggs.", 40,
     lambda d: _earned(d, "egg") >= 50, lambda d: (_earned(d, "egg"), 50)),
    ("hoarder", "#ffd166", "Little Hoarder", "Collect at least 25 of every kind of treasure.", 60,
     lambda d: min(_earned(d, k) for k in ("bread", "wish", "fly", "egg")) >= 25,
     lambda d: (min(_earned(d, k) for k in ("bread", "wish", "fly", "egg")), 25)),
    # ---- the shop
    ("shop_1", "#80ed99", "First Purchase", "Buy something at Oscar's Cart.", 20,
     lambda d: d["stats"].get("purchases", 0) >= 1, lambda d: (d["stats"].get("purchases", 0), 1)),
    ("shop_10", "#57cc99", "Regular Customer", "Buy 10 things at Oscar's Cart.", 50,
     lambda d: d["stats"].get("purchases", 0) >= 10, lambda d: (d["stats"].get("purchases", 0), 10)),
    ("shop_30", "#38a3a5", "Shopaholic", "Buy 30 things at Oscar's Cart.", 100,
     lambda d: d["stats"].get("purchases", 0) >= 30, lambda d: (d["stats"].get("purchases", 0), 30)),
    ("feed_10", "#f4a259", "Snack Time", "Hand out 10 cat snack plates.", 40,
     lambda d: d["stats"].get("feeds", 0) >= 10, lambda d: (d["stats"].get("feeds", 0), 10)),
    ("mystery_5", "#ff8fab", "Egg Gambler", "Crack open 5 mystery eggs.", 40,
     lambda d: d["stats"].get("mystery", 0) >= 5, lambda d: (d["stats"].get("mystery", 0), 5)),
    ("oven", "#ffb703", "Golden Oven", "Buy the Golden Oven.", 30,
     lambda d: bool(d["perks"].get("oven")), None),
    ("sparkle", "#e0aaff", "Glitter Garden", "Buy Everlasting Sparkles.", 30,
     lambda d: bool(d["perks"].get("sparkle")), None),
    ("hearts_3", "#ff4d6d", "Stout Hearts", "Buy Hero's Heart three times.", 80,
     lambda d: d["perks"].get("hearts", 0) >= 3, lambda d: (d["perks"].get("hearts", 0), 3)),
    ("lantern_1", "#ffe066", "Lamplighter", "Place your first garden lantern.", 25,
     lambda d: d["perks"].get("lantern", 0) >= 1, lambda d: (d["perks"].get("lantern", 0), 1)),
    ("lantern_6", "#ffd166", "Festival of Lights", "Place all 6 garden lanterns.", 80,
     lambda d: d["perks"].get("lantern", 0) >= 6, lambda d: (d["perks"].get("lantern", 0), 6)),
    ("pet_1", "#ffe066", "New Friend", "Hatch your first pet.", 30,
     lambda d: pets_hatched(d) >= 1, lambda d: (pets_hatched(d), 1)),
    ("pet_3", "#ffb347", "Little Zoo", "Hatch 3 pets.", 60,
     lambda d: pets_hatched(d) >= 3, lambda d: (pets_hatched(d), 3)),
    ("pet_5", "#ff7b00", "Zookeeper", "Hatch all 5 pets.", 120,
     lambda d: pets_hatched(d) >= 5, lambda d: (pets_hatched(d), 5)),
    ("pet_pat", "#ff9ecb", "Pet Lover", "Pet your pets 20 times.", 40,
     lambda d: d["stats"].get("pets_petted", 0) >= 20, lambda d: (d["stats"].get("pets_petted", 0), 20)),
    ("pet_chef", "#ffb703", "Little Chef", "Cook 5 dishes in the Bakery.", 40,
     lambda d: d["stats"].get("dishes_cooked", 0) >= 5, lambda d: (d["stats"].get("dishes_cooked", 0), 5)),
    ("pet_star", "#ffd166", "Marites's Pride", "Bake 3 PERFECT dishes.", 60,
     lambda d: d["stats"].get("perfect_dishes", 0) >= 3, lambda d: (d["stats"].get("perfect_dishes", 0), 3)),
    ("pet_teen", "#9ef01a", "Growing Up", "Raise a pet to adolescence.", 60,
     lambda d: pets_at_stage(d, "teen") >= 1, lambda d: (pets_at_stage(d, "teen"), 1)),
    ("pet_adult", "#ff7b00", "All Grown Up", "Raise a pet to adulthood.", 120,
     lambda d: pets_at_stage(d, "adult") >= 1, lambda d: (pets_at_stage(d, "adult"), 1)),
    ("pet_ride", "#4cc9f0", "Giddy Up!", "Ride an adult pet with one of the cats.", 80,
     lambda d: d["stats"].get("rides", 0) >= 1, lambda d: (d["stats"].get("rides", 0), 1)),
    # ---- the garden's little shows
    ("bookworm", "#e9c46a", "Bookworm", "Watch Jiji read 3 times.", 30,
     lambda d: d["stats"].get("act_h_read", 0) >= 3, lambda d: (d["stats"].get("act_h_read", 0), 3)),
    ("yarn", "#ff9ecb", "Yarn Master", "Watch Lily play with yarn 3 times.", 30,
     lambda d: d["stats"].get("act_h_yarn", 0) >= 3, lambda d: (d["stats"].get("act_h_yarn", 0), 3)),
    ("circus", "#ffd166", "Circus Cat", "Watch Oscar juggle 3 times.", 30,
     lambda d: d["stats"].get("act_h_juggle", 0) >= 3, lambda d: (d["stats"].get("act_h_juggle", 0), 3)),
    ("witch_show", "#c77dff", "Broomstick Show", "See 5 of Alice's flying tricks.", 50,
     lambda d: d["stats"].get("witch_tricks", 0) >= 5, lambda d: (d["stats"].get("witch_tricks", 0), 5)),
    # ---- Elleir
    ("morph_5", "#e63946", "Go Go Rangers!", "Watch a hero transformation.", 30,
     lambda d: d["stats"].get("morphs", 0) >= 5, lambda d: (d["stats"].get("morphs", 0), 5)),
    ("morph_25", "#9d4edd", "Veteran Rangers", "Watch 25 hero transformations.", 70,
     lambda d: d["stats"].get("morphs", 0) >= 25, lambda d: (d["stats"].get("morphs", 0), 25)),
    ("rainbow", "#ffffff", "Rainbow Invasion", "See Elleir arrive in all 4 radiation colors.", 120,
     lambda d: all(d["stats"].get("seen_" + k, 0) >= 1 for k in ("green", "yellow", "red", "violet")),
     lambda d: (sum(1 for k in ("green", "yellow", "red", "violet") if d["stats"].get("seen_" + k, 0) >= 1), 4)),
    ("won_green", "#39ff14", "Easy Does It", "Beat the Green Elleir (10 floors).", 100,
     lambda d: bool(d["boss"].get("won", {}).get("green")), None),
    ("won_yellow", "#ffe600", "Hard Hitter", "Beat the Yellow Elleir (20 floors).", 150,
     lambda d: bool(d["boss"].get("won", {}).get("yellow")), None),
    ("won_red", "#ff3b3b", "Red Alert", "Beat the Red Elleir (30 floors).", 220,
     lambda d: bool(d["boss"].get("won", {}).get("red")), None),
    ("won_violet", "#b44cff", "Impossible!", "Beat the Violet Elleir (40 floors).", 400,
     lambda d: bool(d["boss"].get("won", {}).get("violet")), None),
    ("deep_dive", "#4cc9f0", "Deep Dive", "Clear 20 floors in a single Elleir fight.", 80,
     lambda d: len(d["boss"].get("stars", {})) >= 20, lambda d: (len(d["boss"].get("stars", {})), 20)),
    ("reactor_floor", "#b44cff", "Bottom of the Reactor", "Clear 40 floors in a single Elleir fight.", 200,
     lambda d: len(d["boss"].get("stars", {})) >= 40, lambda d: (len(d["boss"].get("stars", {})), 40)),
]
ACH_BY_ID = {a[0]: a for a in ACHIEVEMENTS}


def check_achievements(save):
    """Unlock anything newly earned. Returns the list of newly unlocked achievement tuples."""
    got = []
    for a in ACHIEVEMENTS:
        aid, _c, _n, _d, _xp, pred, _prog = a
        if aid in save.data["achievements"]:
            continue
        try:
            ok = bool(pred(save.data))
        except Exception:
            ok = False
        if ok:
            save.data["achievements"][aid] = int(time.time())
            save.dirty = True
            got.append(a)
    return got


# ====================================================================================================
# ===== SECTION: ai.py
# ====================================================================================================
"""ai.py - one shared Gemini helper used by Oscar (chat) and Marites (AI quiz questions)."""
import json
import re
import time
import urllib.error
import urllib.request

from sandbox_game import GEMINI_MODELS, API_TIMEOUT_MS, API_RETRIES, _genai_mod, _genai_types


class GeminiError(Exception):
    """kind is 'key' (bad/missing API key) or 'offline' (network / quota / model trouble)."""

    def __init__(self, kind, message=""):
        super().__init__(message)
        self.kind = kind


_client_cache = {}


def _client(key):
    if _genai_mod is None or _genai_types is None:
        return None
    c = _client_cache.get(key)
    if c is None:
        c = _genai_mod.Client(api_key=key,
                              http_options=_genai_types.HttpOptions(timeout=API_TIMEOUT_MS))
        _client_cache.clear()
        _client_cache[key] = c
    return c


def _code_of(exc):
    for attr in ("code", "status_code", "status"):
        v = getattr(exc, attr, None)
        if isinstance(v, int):
            return v
    return None


def _is_key_error(exc):
    low = str(exc).lower()
    code = _code_of(exc)
    return (code in (401, 403) or "api key not valid" in low or "api_key_invalid" in low
            or "permission_denied" in low)


def _is_missing(exc):
    low = str(exc).lower()
    return _code_of(exc) == 404 or "not_found" in low or "is not found" in low


def _is_retryable(exc):
    code = _code_of(exc)
    if code in (429, 500, 502, 503, 504):
        return True
    return isinstance(exc, (urllib.error.URLError, TimeoutError, ConnectionError))


def _via_sdk(key, model, prompt, system, max_tokens, json_mode):
    client = _client(key)
    if client is None:
        raise RuntimeError("google-genai SDK not installed")
    kwargs = dict(max_output_tokens=max_tokens)
    if system:
        kwargs["system_instruction"] = system
    if json_mode:
        kwargs["response_mime_type"] = "application/json"
    resp = client.models.generate_content(
        model=model, contents=prompt,
        config=_genai_types.GenerateContentConfig(**kwargs))
    text = (resp.text or "").strip()
    if not text:
        raise ValueError("Empty response from Gemini SDK")
    return text


def _via_rest(key, model, prompt, system, max_tokens, json_mode):
    url = ("https://generativelanguage.googleapis.com/v1beta/models/"
           f"{model}:generateContent")
    gen = {"maxOutputTokens": max_tokens}
    if json_mode:
        gen["responseMimeType"] = "application/json"
    body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": gen}
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    req = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
        method="POST")
    with urllib.request.urlopen(req, timeout=API_TIMEOUT_MS / 1000) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    cands = data.get("candidates") or []
    parts = ((cands[0].get("content") or {}).get("parts") or []) if cands else []
    text = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
    if not text:
        raise ValueError("Empty response from Gemini REST API")
    return text


def gemini_text(key, prompt, system="", max_tokens=1200, json_mode=False):
    """Ask Gemini, trying each model in GEMINI_MODELS. Raises GeminiError on failure.

    max_tokens is generous on purpose: newer Gemini models spend part of the budget on
    hidden 'thinking', so a tiny limit can come back completely empty.
    """
    last = None
    for model in GEMINI_MODELS:
        for attempt in range(API_RETRIES):
            try:
                if _genai_mod is not None:
                    try:
                        return _via_sdk(key, model, prompt, system, max_tokens, json_mode)
                    except Exception as sdk_exc:
                        if _is_key_error(sdk_exc) or _is_missing(sdk_exc):
                            raise
                        return _via_rest(key, model, prompt, system, max_tokens, json_mode)
                return _via_rest(key, model, prompt, system, max_tokens, json_mode)
            except Exception as exc:
                last = exc
                if _is_key_error(exc):
                    raise GeminiError("key", str(exc)) from exc
                if _is_missing(exc):
                    break
                if _is_retryable(exc):
                    time.sleep(1.5 * (attempt + 1))
                    continue
                break
    note = f"{type(last).__name__}: {str(last)[:160]}" if last else "no response"
    raise GeminiError("offline", note)


def parse_json_loose(text):
    """Parse JSON even if the model wrapped it in ``` fences or added chatter."""
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.S).strip()
    try:
        return json.loads(t)
    except Exception:
        pass
    for open_c, close_c in (("[", "]"), ("{", "}")):
        a, b = t.find(open_c), t.rfind(close_c)
        if a != -1 and b > a:
            try:
                return json.loads(t[a:b + 1])
            except Exception:
                continue
    raise ValueError("Could not read JSON from the AI reply")


QUIZ_SYSTEM = (
    "You write multiple-choice Python quiz questions for beginners. "
    "Reply with JSON only - no markdown, no commentary."
)


def ai_quiz_questions(key, topic_label, count, difficulty="mixed", context=""):
    """Return a list of validated question dicts made by Gemini (may be shorter than count)."""
    count = max(1, min(int(count), 20))
    prompt = (
        f"Write {count} different multiple-choice questions about: {topic_label}.\n"
        f"Difficulty: {difficulty}. Audience: a beginner learning Python.\n"
        f"{context}\n"
        "Return a JSON array. Each item must be an object with exactly these keys:\n"
        '  "q": the question text (max 200 characters),\n'
        '  "code": a short code snippet to show, or "" if none (max 4 short lines),\n'
        '  "options": an array of exactly 4 different short answer strings,\n'
        '  "answer": the index (0-3) of the single correct option,\n'
        '  "why": one friendly sentence explaining the answer,\n'
        '  "level": 1 (easy), 2 (medium) or 3 (hard).\n'
        "Make every question different. Every answer must be factually correct. "
        "Put the correct answer at a random index."
    )
    raw = gemini_text(key, prompt, QUIZ_SYSTEM, max_tokens=8192, json_mode=True)
    data = parse_json_loose(raw)
    if isinstance(data, dict):
        for v in data.values():
            if isinstance(v, list):
                data = v
                break
    out = []
    if not isinstance(data, list):
        return out
    for item in data:
        try:
            q = str(item["q"]).strip()
            opts = [str(o).strip() for o in item["options"]]
            ans = int(item["answer"])
            if not q or len(opts) != 4 or len(set(opts)) != 4 or any(not o for o in opts):
                continue
            if not 0 <= ans < 4:
                continue
            out.append(dict(
                q=q[:300], type="mc", options=opts, answer=ans,
                code=str(item.get("code", "") or "").strip()[:400],
                why=str(item.get("why", "") or "").strip()[:300],
                level=max(1, min(3, int(item.get("level", 2) or 2))),
                topic="ai", ai=True))
        except Exception:
            continue
    return out


# ====================================================================================================
# ===== SECTION: hobbies.py
# ====================================================================================================
"""hobbies.py - the garden cats live their own little lives.

Instead of only talking, every cat now flicks its tail and, every few seconds, does a hobby on its own:
Jiji grooms, naps, yawns and daydreams in code; Lily naps, grooms and dances; Oscar tosses coins, polishes
the cart and whistles; Marites texts, sips tea and fans herself like crazy.
Each hobby is a Python generator: one `yield` = one frame; props it creates are deleted when it ends."""
import math
import random

from sandbox_game import OUT, GOLD, mix, rrect, outlined

CATS = ("jiji", "lily", "oscar", "marites")


def _ease(u):
    return 0.5 - 0.5 * math.cos(math.pi * max(0.0, min(1.0, u)))


class HobbyMixin:
    def init_hobbies(self):
        self.hob = {}                       # who -> dict(gen, tag, name)
        self.hob_next = {w: 60 + 70 * i + random.randint(0, 120) for i, w in enumerate(CATS)}
        self.flick = {w: [0.0, 0.0] for w in CATS}       # amplitude, phase
        self.flick_next = {w: 40 + random.randint(0, 160) for w in CATS}
        self.nap = {}
        self.hob_last = {}
        self.wt = None
        self.lily_tail = []
        self.mar_tail = []
        self._mar_extra = 0.0

    # ---------------------------------------------------------------- scheduling
    def _hobbies_allowed(self):
        return not (self.script or self.ell_fly or self.ship or self.rad or self.hero_set)

    def update_hobbies(self):
        if not hasattr(self, "hob"):
            return
        t = self.t
        ok = self._hobbies_allowed()
        # tail flicks (always, even while busy)
        for w in CATS:
            f = self.flick[w]
            f[0] *= 0.93
            f[1] += 0.95
            if t >= self.flick_next[w]:
                self.flick_next[w] = t + random.randint(70, 230)
                f[0] = random.choice((22.0, 30.0, 38.0))
                f[1] = 0.0
        self._animate_tails()
        # hobbies
        for w in CATS:
            h = self.hob.get(w)
            if h:
                try:
                    next(h["gen"])
                except StopIteration:
                    self._hobby_end(w)
                except Exception:
                    self._hobby_end(w)
            elif ok and t >= self.hob_next[w]:
                self._hobby_start(w)
        if not ok:
            for w in list(self.hob):
                self._hobby_end(w)

    def _hobby_start(self, who):
        if self.find_withtag(f"{who}_bubble"):
            self.hob_next[who] = self.t + 120
            return
        choices = {
            "jiji": [self._h_groom, self._h_nap, self._h_yawn, self._h_code, self._h_butterfly, self._h_read, self._h_read],
            "lily": [self._h_groom, self._h_nap, self._h_dance, self._h_flower, self._h_yarn, self._h_yarn],
            "oscar": [self._h_coins, self._h_polish, self._h_whistle, self._h_juggle, self._h_juggle],
            "marites": [self._h_phone, self._h_tea, self._h_fan],
        }[who]
        last = self.hob_last.get(who)
        fresh = [c for c in choices if c.__name__ != last] or choices      # never the same act twice in a row
        fn = random.choice(fresh)
        self.stat("act" + fn.__name__)
        tag = f"hob_{who}"
        self.delete(tag)
        self.hob[who] = dict(gen=fn(who, tag), tag=tag, name=fn.__name__)

    def _hobby_end(self, who):
        h = self.hob.pop(who, None)
        if h:
            try:
                h["gen"].close()
            except Exception:
                pass
            self.delete(h["tag"])
        self.nap.pop(who, None)
        self._eyes(who, True)
        name = h["name"] if h else None
        self.hob_last[who] = name
        # every act has its own personality: some come back soon, some are rare
        lo, hi = {"_h_read": (140, 420), "_h_yarn": (260, 640), "_h_juggle": (200, 560)}.get(name, (220, 520))
        self.hob_next[who] = self.t + random.randint(lo, hi)

    # ---------------------------------------------------------------- helpers
    def _base(self, who):
        if who == "jiji":
            return self.jx, self.jy
        if who == "lily":
            return self.lx, self.ly
        if who == "oscar":
            return self.ox, self.oy
        return self.marites_xy

    def _eyes(self, who, open_):
        tags = {"jiji": ("jiji_eye", "jiji_lid"), "lily": ("lily_eye", "lily_lid"), "oscar": ("oscar_eye", "oscar_eye_lid")}.get(who)
        if not tags:
            return
        self.itemconfig(tags[0], state="normal" if open_ else "hidden")
        self.itemconfig(tags[1], state="hidden" if open_ else "normal")

    def _zzz(self, who, tag, x, y, age):
        for n in range(3):
            u = ((age * 0.02) + n / 3.0) % 1.0
            sz = int(7 + 6 * u)
            col = mix("#ffffff", "#8fb8ff", u)
            outlined(self, x + 10 + u * 14 + math.sin(u * 6) * 3, y - 10 - u * 34, "z", sz, col,
                     anchor="center", tags=(tag,), thick=1)

    def _animate_tails(self):
        t = self.t
        if self.lily_tail:
            lx, ly = self.lx, self.ly
            sw = math.sin(t * 0.05) * 3 + self.flick["lily"][0] * math.sin(self.flick["lily"][1]) * 0.7
            a = (lx + 12, ly - 4, lx + 26 + sw * 0.4, ly - 14, lx + 30 + sw, ly - 28)
            self.coords(self.lily_tail[0], *a)
            if len(self.lily_tail) > 1:
                self.coords(self.lily_tail[1], a[2] * 0.5 + a[4] * 0.5 + 0, (a[3] + a[5]) / 2 - 2, a[4], a[5] - 1)
        if self.mar_tail:
            mx, my = self.marites_xy
            sw = math.sin(t * 0.06) * 3 + self.flick["marites"][0] * math.sin(self.flick["marites"][1]) * 0.7
            a = (mx - 12, my - 4, mx - 26 + sw * 0.4, my - 14, mx - 30 - sw, my - 28)
            for i in self.mar_tail:
                self.coords(i, *a)

    def flick_val(self, who):
        f = self.flick.get(who)
        return f[0] * math.sin(f[1]) if f else 0.0

    # ---------------------------------------------------------------- hobbies (generators; one yield = one frame)
    def _h_groom(self, who, tag):
        """Lick a paw and wash the face."""
        x, y = self._base(who)
        face_y = y - 33 if who == "lily" else y - 36
        col = "#fffaf2" if who == "lily" else "#f4efe6"
        edge = "#8c7a6b" if who == "lily" else "#c9c2b6"
        total = 110
        for age in range(total):
            u = age / total
            lift = _ease(min(1.0, age / 14)) * (1 - _ease(max(0.0, (age - total + 14) / 14)))
            rub = math.sin(age * 0.55) * 4 * lift
            px = x + 12 - 4 * lift + rub * 0.5
            py = y - 6 - (face_y - (y - 6)) * -lift + rub
            self.delete(tag)
            self.create_oval(px - 5, py - 6, px + 5, py + 6, fill=col, outline=edge, width=1, tags=(tag,))
            if lift > 0.8 and age % 9 == 0:
                self.create_text(px + 8, py - 8, text="✦", fill="#ffffff", font=("TkDefaultFont", 7), tags=(tag,))
            yield

    def _h_nap(self, who, tag):
        x, y = self._base(who)
        self.nap[who] = True
        self._eyes(who, False)
        for age in range(170):
            self.delete(tag)
            self._zzz(who, tag, x, y - 40, age)
            yield
        self.nap.pop(who, None)
        self._eyes(who, True)

    def _h_yawn(self, who, tag):
        x, y = self._base(who)
        total = 72
        for age in range(total):
            u = age / total
            o = math.sin(math.pi * u) ** 0.8
            self.delete(tag)
            self.create_oval(x - 4 * o - 1, y - 31 - 1, x + 4 * o + 1, y - 31 + 8 * o, fill="#7a1f33", outline=OUT, width=1, tags=(tag,))
            self.create_oval(x - 2 * o, y - 27 + 2 * o, x + 2 * o, y - 24 + 5 * o, fill="#ff8fa3", outline="", tags=(tag,))
            if 0.35 < u < 0.7:
                self.create_oval(x + 13, y - 42, x + 16, y - 38, fill="#bde0fe", outline="", tags=(tag,))   # sleepy tear
            if age in (30, 31):
                self._eyes(who, False)
            if age == 50:
                self._eyes(who, True)
            yield
        self._eyes(who, True)

    def _h_code(self, who, tag):
        """Jiji daydreams in code: little snippets float up from his head."""
        x, y = self._base(who)
        snips = ["print('hi')", "for i in range(3):", "x = 1 + 1", "def cat():", "if purr:", "{ }", "# meow"]
        picks = random.sample(snips, 3)
        for age in range(150):
            self.delete(tag)
            for n, s in enumerate(picks):
                u = (age - n * 28) / 70.0
                if 0 < u < 1:
                    sx = x - 6 + n * 22 - 22 + math.sin(u * 5 + n) * 5
                    sy = y - 68 - u * 36
                    w = 6.2 * len(s) + 10
                    rrect(self, sx - w / 2, sy - 8, sx + w / 2, sy + 8, 6, fill=mix("#0e1a14", "#2a9d8f", 0.4 * (1 - u)), outline="#66ffb2", width=1, tags=(tag,))
                    self.create_text(sx, sy, text=s, fill=mix("#14301f", "#caffdf", 1 - u * 0.5), font=("Consolas", 8, "bold"), tags=(tag,))
            yield

    def _h_butterfly(self, who, tag):
        """A butterfly circles his head; he hops after it."""
        x, y = self._base(who)
        for age in range(130):
            ang = age * 0.09
            bx = x + math.cos(ang) * 38
            by = y - 56 + math.sin(ang * 1.7) * 14
            flap = abs(math.sin(age * 0.8)) * 5 + 1
            self.delete(tag)
            for s in (-1, 1):
                self.create_oval(bx - 1 + s * 1, by - flap, bx + 1 + s * flap * 1.4, by + flap * 0.7, fill="#ffd166", outline=OUT, width=1, tags=(tag,))
            self.create_line(bx, by - 2, bx, by + 3, fill=OUT, width=1, tags=(tag,))
            if age in (40, 80) and self.jump == 0:
                self.jump = 14
            yield

    def _h_dance(self, who, tag):
        x, y = self._base(who)
        moved = 0.0
        for age in range(140):
            sway = math.sin(age * 0.22) * 5
            self.move("lily", sway - moved, 0)
            moved = sway
            if age % 30 == 12 and self.lily_hop == 0:
                self.lily_hop = 10
            self.delete(tag)
            for n in range(3):
                u = ((age * 0.014) + n / 3.0) % 1.0
                outlined(self, x + 18 + math.sin(u * 7 + n) * 10, y - 22 - u * 44, random.Random(n).choice("♪♫"), 11,
                         mix("#ffffff", "#ff9ecb", u), anchor="center", tags=(tag,), thick=1)
            yield
        self.move("lily", -moved, 0)

    def _h_flower(self, who, tag):
        """Lily finds a flower and sniffs it (little hearts)."""
        x, y = self._base(who)
        fx, fy = x - 30, y + 2
        for age in range(120):
            u = age / 120.0
            self.delete(tag)
            self.create_line(fx, fy, fx, fy - 12, fill="#2d8a3e", width=2, tags=(tag,))
            for k in range(5):
                a = k * 1.2566 + age * 0.02
                self.create_oval(fx + math.cos(a) * 4 - 3, fy - 14 + math.sin(a) * 4 - 3, fx + math.cos(a) * 4 + 3,
                                 fy - 14 + math.sin(a) * 4 + 3, fill="#ff9ecb", outline=OUT, width=1, tags=(tag,))
            self.create_oval(fx - 2, fy - 16, fx + 2, fy - 12, fill="#ffe066", outline="", tags=(tag,))
            if 40 < age < 100 and age % 16 == 0:
                outlined(self, x - 18, y - 34 - ((age - 40) % 32) * 0.5, "♥", 9, "#ff6f9a", anchor="center", tags=(tag,), thick=1)
            yield

    def _h_coins(self, who, tag):
        x, y = self._base(who)
        for age in range(120):
            self.delete(tag)
            ph = (age % 24) / 24.0
            cy = y - 18 - math.sin(math.pi * ph) * 30
            sq = abs(math.cos(ph * 9)) * 4 + 1
            self.create_oval(x + 6 - 5, cy - sq, x + 6 + 5, cy + sq, fill=GOLD, outline=OUT, width=1, tags=(tag,))
            if ph < 0.06 and age > 20:
                self.create_text(x + 6, y - 28, text="✦", fill="#fff3b0", font=("TkDefaultFont", 8), tags=(tag,))
            yield

    def _h_polish(self, who, tag):
        x, y = self._base(who)
        for age in range(130):
            self.delete(tag)
            a = age * 0.35
            cx, cy = x + 30 + math.cos(a) * 8, y - 8 + math.sin(a) * 5
            self.create_polygon(cx - 5, cy - 3, cx + 5, cy - 3, cx + 6, cy + 4, cx - 6, cy + 4, fill="#ffffff", outline="#9aa", width=1, tags=(tag,))
            if age % 7 == 0:
                self.create_text(x + 30 + random.uniform(-14, 14), y - 10 + random.uniform(-9, 9), text="✦", fill="#fff3b0",
                                 font=("TkDefaultFont", random.randint(7, 11)), tags=(tag,))
            yield

    def _h_whistle(self, who, tag):
        x, y = self._base(who)
        for age in range(110):
            self.delete(tag)
            for n in range(3):
                u = ((age * 0.02) + n / 3.0) % 1.0
                outlined(self, x + 16 + u * 26, y - 36 - u * 28 + math.sin(u * 9) * 4, "♪", 11, mix("#ffffff", "#ffe066", u),
                         anchor="center", tags=(tag,), thick=1)
            yield

    def _h_phone(self, who, tag):
        x, y = self._base(who)
        for age in range(140):
            self.delete(tag)
            px, py = x + 17, y - 14
            rrect(self, px - 5, py - 9, px + 5, py + 9, 2, fill="#26303a", outline=OUT, width=1, tags=(tag,))
            self.create_rectangle(px - 3, py - 7, px + 3, py + 6, fill=mix("#4cc9f0", "#ffffff", 0.5 * ((age // 6) % 2)), outline="", tags=(tag,))
            dots = (age // 8) % 4
            self.create_text(x + 28, y - 36, text="." * dots + " " * (3 - dots), fill="#ffffff", font=("Consolas", 14, "bold"), anchor="w", tags=(tag,))
            if age % 36 == 30:
                outlined(self, x + 24, y - 50, "💬", 9, "#ffffff", anchor="center", tags=(tag,), thick=1)
            yield

    def _h_tea(self, who, tag):
        x, y = self._base(who)
        total = 130
        for age in range(total):
            u = age / total
            lift = _ease(min(1.0, age / 20)) * (1 - _ease(max(0.0, (age - total + 20) / 20)))
            sip = math.sin(age * 0.4) * 1.5 * lift
            cx, cy = x + 16 - 8 * lift, y - 8 - 22 * lift + sip
            self.delete(tag)
            self.create_oval(cx - 6, cy - 4, cx + 6, cy + 5, fill="#fff3f8", outline=OUT, width=1, tags=(tag,))
            self.create_arc(cx + 3, cy - 3, cx + 10, cy + 4, start=270, extent=180, style="arc", outline=OUT, width=1, tags=(tag,))
            for k in range(3):
                su = ((age * 0.03) + k / 3.0) % 1.0
                self.create_oval(cx - 2 + math.sin(su * 8 + k) * 3 - 1, cy - 8 - su * 14, cx - 2 + math.sin(su * 8 + k) * 3 + 1,
                                 cy - 6 - su * 14, fill=mix("#ffffff", "#7a8a99", su), outline="", tags=(tag,))
            yield

    def _h_fan(self, who, tag):
        x, y = self._base(who)
        moved = 0.0
        for age in range(100):
            amp = 9 * math.sin(math.pi * age / 100)
            d = math.sin(age * 0.9) * amp
            self.move("marites_fan", d - moved, 0)
            moved = d
            self.delete(tag)
            for k in range(3):
                su = ((age * 0.05) + k / 3.0) % 1.0
                self.create_line(x + 22 + su * 24, y - 18 + k * 4, x + 32 + su * 24, y - 18 + k * 4, fill=mix("#ffffff", "#9ec5ff", su), width=1, tags=(tag,))
            yield
        self.move("marites_fan", -moved, 0)

    # ---------------------------------------------------------------- NEW acts (each has its own random length + cooldown)
    def _h_read(self, who, tag):
        """Jiji pulls out a little book, pushes his glasses up, turns pages and ponders."""
        x, y = self._base(who)
        total = random.randint(170, 270)
        flip_every = random.randint(34, 54)
        thought = random.choice(["hmm...", "ooh!", "?!", "ahh...", "so that's how"])
        for age in range(total):
            lift = _ease(min(1.0, age / 12)) * (1 - _ease(max(0.0, (age - total + 12) / 12)))
            bx, by = x + 5, y - 4 - 3 * lift
            w = 15 * lift
            self.delete(tag)
            self.create_polygon(bx - w - 2, by - 9, bx + w + 2, by - 9, bx + w + 2, by + 10, bx - w - 2, by + 10,
                                fill="#7b2d26", outline=OUT, width=1, tags=(tag,))
            self.create_polygon(bx - w, by - 8, bx - 1, by - 7, bx - 1, by + 9, bx - w, by + 8,
                                fill="#fffaf0", outline=OUT, width=1, tags=(tag,))
            self.create_polygon(bx + w, by - 8, bx + 1, by - 7, bx + 1, by + 9, bx + w, by + 8,
                                fill="#fffaf0", outline=OUT, width=1, tags=(tag,))
            if lift > 0.6:
                for r in range(3):
                    self.create_line(bx - w + 3, by - 4 + r * 4, bx - 4, by - 4 + r * 4, fill="#b9b2a4", tags=(tag,))
                    self.create_line(bx + 4, by - 4 + r * 4, bx + w - 3, by - 4 + r * 4, fill="#b9b2a4", tags=(tag,))
            ph = (age % flip_every) / 9.0
            if ph < 1.0 and age > 14 and lift > 0.9:                       # a page turns over the spine
                ex = bx + w * math.cos(ph * math.pi)
                self.create_polygon(bx, by - 8, ex, by - 9 - 4 * math.sin(ph * math.pi), ex, by + 9, bx, by + 8,
                                    fill="#ffffff", outline=OUT, width=1, tags=(tag,))
            # round glasses on his face (he looks very smart now)
            for sg in (-1, 1):
                self.create_oval(x + sg * 8 - 6, y - 45, x + sg * 8 + 6, y - 33, outline="#e9c46a", width=2, tags=(tag,))
            self.create_line(x - 2, y - 39, x + 2, y - 39, fill="#e9c46a", width=2, tags=(tag,))
            if age % 70 in (20, 21, 22):
                self.create_text(x + 11, y - 43, text="✦", fill="#ffffff", font=("TkDefaultFont", 8), tags=(tag,))
            if 50 <= age % 83 <= 58:                                        # pushes the glasses up
                self.create_oval(x + 9, y - 47, x + 17, y - 40, fill="#3a3a52", outline=OUT, width=1, tags=(tag,))
            if age % 95 > 62 and lift > 0.9:
                outlined(self, x + 30, y - 66 - ((age % 95) - 62) * 0.3, thought, 8, "#ffffff", anchor="center", tags=(tag,), thick=1)
            yield

    def _h_yarn(self, who, tag):
        """Lily bats a ball of yarn around and pounces on it."""
        x, y = self._base(who)
        total = random.randint(150, 235)
        col = random.choice(("#ff9ecb", "#9ad1ff", "#ffd166", "#b9fbc0"))
        pounce = random.randint(36, 58)
        for age in range(total):
            roll = math.sin(age * 0.07)
            bx, by = x - 34 + roll * 24, y + 3
            self.delete(tag)
            pts = []
            for i in range(7):
                pts += [bx - 8 - i * 9, by + 2 + math.sin(age * 0.2 + i) * 2 + i * 0.6]
            self.create_line(pts, fill=col, width=2, smooth=True, tags=(tag,))
            self.create_oval(bx - 7, by - 7, bx + 7, by + 7, fill=col, outline=OUT, width=1, tags=(tag,))
            for k in range(3):
                a = age * 0.25 * (1 if roll > 0 else -1) + k * 1.05
                self.create_arc(bx - 6, by - 6, bx + 6, by + 6, start=math.degrees(a), extent=100, style="arc",
                                outline=mix(col, "#ffffff", 0.5), width=1, tags=(tag,))
            if age % pounce == pounce // 2 and self.lily_hop == 0:
                self.lily_hop = 12
                self.create_text(x - 6, y - 58, text="!", fill="#ffe066", font=("TkDefaultFont", 14, "bold"), tags=(tag,))
            if age > total - 24 and age % 8 == 0:
                outlined(self, x - 20, y - 50 - (age - total + 24) * 0.8, "♥", 9, "#ff6f9a", anchor="center", tags=(tag,), thick=1)
            yield

    def _h_juggle(self, who, tag):
        """Oscar juggles three coins, shows off, then drops them."""
        x, y = self._base(who)
        total = random.randint(150, 240)
        drop_at = total - 30
        speed = random.uniform(0.05, 0.07)
        for age in range(total):
            self.delete(tag)
            for k in range(3):
                n = age * speed + k / 3.0
                seg = int(n)
                p = n - seg
                if age < drop_at:
                    side = 1 if seg % 2 == 0 else -1
                    cx = x + side * (-15 + 30 * p)
                    cy = y - 30 - 34 * 4 * p * (1 - p)
                else:
                    f = age - drop_at
                    cx = x + (k - 1) * 14 + f * (k - 1) * 0.4
                    cy = min(y + 4, y - 36 + f * f * 0.22)
                sq = abs(math.cos(age * 0.5 + k)) * 3 + 2
                self.create_oval(cx - 5, cy - sq, cx + 5, cy + sq, fill=GOLD, outline=OUT, width=1, tags=(tag,))
            if age in (12, 13):
                self.create_text(x + 24, y - 54, text="✦", fill="#fff3b0", font=("TkDefaultFont", 12), tags=(tag,))
            if age > drop_at + 8:
                outlined(self, x + 20, y - 54, "oops!", 8, "#ffffff", anchor="center", tags=(tag,), thick=1)
            yield

    # ---------------------------------------------------------------- the witch's flying tricks (ONE per arrival)
    WITCH_TRICKS = ("loop", "spell", "bats", "zigzag")

    def _plan_witch_trick(self):
        """Called every time Alice flies in: she picks one trick, a random place to do it and a random length."""
        self.delete("witch_fx")
        if self.script or self.rad or self.ell_fly or self.hero_set:
            self.wt = None
            return
        kind = random.choice(self.WITCH_TRICKS)
        dur = dict(loop=(58, 86), spell=(95, 150), bats=(90, 130), zigzag=(70, 110))[kind]
        self.wt = dict(kind=kind, trig=random.uniform(0.16, 0.6) * self.W, age=-1, done=False,
                       dur=random.randint(*dur), R=random.randint(30, 46), sgn=random.choice((-1, 1)),
                       vd=1 if self.witch_y < 100 else -1, last=(0.0, 0.0), amp=random.randint(22, 36))

    def witch_trick_step(self, vx, dy):
        wt = getattr(self, "wt", None)
        if not wt or wt["done"] or self.witch_x is None:
            return vx, dy
        if wt["age"] < 0:
            if self.witch_x < wt["trig"]:
                return vx, dy
            wt["age"] = 0
            audio.sfx("witch", 0.6)
        wt["age"] += 1
        a, d, k = wt["age"], float(wt["dur"]), wt["kind"]
        u = a / d
        x, y = self.witch_x, self.witch_y
        self.delete("witch_fx")
        T = ("witch_fx",)
        if u >= 1.0:
            wt["done"] = True
            self.stat("witch_tricks")
            self.burst(x, y)
            self.spark(x, y, 10, 3.0)
            if k == "spell":
                self.heart(x, y + 10, 6)
            return vx, dy
        env = min(1.0, u * 6, (1 - u) * 6)
        if k == "loop":
            th = 6.2832 * u
            off = (wt["R"] * math.sin(th) * wt["sgn"], wt["vd"] * wt["R"] * (1 - math.cos(th)))
            vx += off[0] - wt["last"][0]
            dy += off[1] - wt["last"][1]
            wt["last"] = off
            if a % 2 == 0:
                self.spark(x - 24, y + 6, 1, 0.5)
            self.create_oval(x - 4, y - 4, x + 4, y + 4, outline="#e0aaff", tags=T)
        elif k == "spell":
            vx = 1.65 * (1 - 0.92 * env)
            r = 20 + 22 * env
            self.create_oval(x - r, y - r * 0.85 - 6, x + r, y + r * 0.85 - 6, outline="#c77dff", width=2, tags=T)
            self.create_oval(x - r * 0.7, y - r * 0.6 - 6, x + r * 0.7, y + r * 0.6 - 6, outline="#e0aaff", width=1, tags=T)
            pts = []
            for i in range(5):
                an = a * 0.08 + i * 1.2566 - 1.57
                pts.append((x + r * 0.9 * math.cos(an), y - 6 + r * 0.75 * math.sin(an)))
            for i in range(5):
                p1, p2 = pts[i], pts[(i + 2) % 5]
                self.create_line(p1[0], p1[1], p2[0], p2[1], fill="#ffd6ff", width=1, tags=T)
            for i in range(8):
                an = -a * 0.1 + i * 0.785
                self.create_text(x + r * math.cos(an), y - 6 + r * 0.85 * math.sin(an), text="✧", fill="#e0aaff",
                                 font=("TkDefaultFont", 8), tags=T)
            if u > 0.5 and a % 3 == 0:
                self.spark(x + random.randint(-20, 20), y + 6, 1, 2.0)
            if u > 0.62 and a % 11 == 0:
                self.heart(x, y + 6, 1)
        elif k == "bats":
            vx = 1.65 * (1 - 0.5 * env)
            for i in range(5):
                s = (u - i * 0.07) / 0.6
                if s <= 0:
                    continue
                s = min(1.0, s)
                an = a * 0.16 * (1 if i % 2 else -1) + i * 1.3
                rad = 12 + 60 * s * (1 - 0.25 * math.sin(a * 0.1))
                bx, by = x + rad * math.cos(an), y - 4 + rad * 0.6 * math.sin(an)
                fl = math.sin(a * 0.9 + i) * 5
                for sg in (-1, 1):
                    self.create_polygon(bx, by, bx + sg * 10, by - 5 - fl, bx + sg * 7, by + 1, bx + sg * 4, by + 3,
                                        fill="#1b1030", outline="#c77dff", width=1, tags=T)
                self.create_oval(bx - 3, by - 3, bx + 3, by + 4, fill="#1b1030", outline="#c77dff", tags=T)
                self.create_oval(bx - 2, by - 1, bx - 1, by, fill="#ffd166", outline="", tags=T)
                self.create_oval(bx + 1, by - 1, bx + 2, by, fill="#ffd166", outline="", tags=T)
                if u > 0.82 and a % 3 == 0:
                    self.spark(bx, by, 1, 1.0)
        else:                                                              # zigzag slalom with a rainbow trail
            vx = 1.65 * (1 + 0.7 * env)
            off = (0.0, wt["amp"] * math.sin(6.2832 * 2.5 * u) * math.sin(math.pi * u))
            dy += off[1] - wt["last"][1]
            wt["last"] = off
            for _ in range(2):
                self.spark(x - 30, y + 6, 1, 0.4)
        return vx, dy


# ====================================================================================================
# ===== SECTION: characters.py
# ====================================================================================================
"""character.py - Jiji, Lily, Oscar (Gemini) and Alice the witch behaviour (mixin for GardenField)."""




class CharactersMixin:
   def _bubble_at(self, tag, job_attr, cx, cy, text, bg_fill="#fffdf5", fg_fill="#102016", ms=6000):
       audio.sfx("blip", 0.5, gap=0.15)
       self.delete(tag)
       getattr(self, "pops", {}).pop(tag, None)
       prev = getattr(self, job_attr)
       if prev:
           self.after_cancel(prev)
       wrap_w = min(290, max(130, int(self.W * 0.46)))
       tid = self.create_text(0, 0, text=text, width=wrap_w, anchor="nw", fill=fg_fill,
                              font=("Consolas", 9 if self.is_phone() else 10, "bold"),
                              tags=(tag,))
       bb = self.bbox(tid)
       w, h = bb[2] - bb[0], bb[3] - bb[1]
       x0 = max(8, min(self.W - w - 20, cx - w * 0.5))
       y0 = max(66 if self.is_phone() else 40, cy - h - 18)
       self.coords(tid, x0 + 8, y0 + 4)
       r = rrect(self, x0, y0, x0 + w + 16, y0 + h + 8, 9, fill=bg_fill,
                 outline=OUT, width=3, tags=(tag,))
       tl = self.create_polygon(x0 + w * 0.5 - 4, y0 + h + 6,
                                x0 + w * 0.5 + 8, y0 + h + 6,
                                x0 + w * 0.5, y0 + h + 16,
                                fill=bg_fill, outline=OUT, width=3, tags=(tag,))
       self.tag_lower(tl, tid)
       self.tag_lower(r, tid)
       self.tag_raise(tag)
       ax, ay = x0 + w * 0.5 + 2, y0 + h + 16                 # the tail tip: bubbles pop out of / shrink into it
       self._pop_start(tag, ax, ay, tid)
       setattr(self, job_attr, self.after(ms, lambda: self._pop_out(tag)))

   # ---- bubble pop animation (springy pop-in, quick shrink-out) -------------------------------------------
   def _pop_start(self, tag, ax, ay, tid):
       if not hasattr(self, "pops"):
           self.pops = {}
       self.scale(tag, ax, ay, 0.35, 0.35)
       self.itemconfig(tid, state="hidden")
       self.pops[tag] = dict(ax=ax, ay=ay, tid=tid, age=0, mode="in", cur=0.35)

   def _pop_out(self, tag):
       p = getattr(self, "pops", {}).get(tag)
       if p is None or not self.find_withtag(tag):
           self.delete(tag)
           return
       p["mode"], p["age"] = "out", 0
       self.itemconfig(p["tid"], state="hidden")

   def _update_pops(self):
       pops = getattr(self, "pops", None)
       if not pops:
           return
       dt = getattr(self, "dt", 1.0)
       for tag in list(pops):
           p = pops[tag]
           if not self.find_withtag(tag):
               del pops[tag]
               continue
           p["age"] += dt
           if p["mode"] == "in":
              u = min(1.0, p["age"] / 9.0)
              back = 1 + 2.70158 * (u - 1) ** 3 + 1.70158 * (u - 1) ** 2      # ease-out-back: overshoot, settle
              s = 0.35 + 0.65 * back
              if u > 0.55:
                 self.itemconfig(p["tid"], state="normal")
              if u >= 1.0:
                 s = 1.0
           else:
              u = min(1.0, p["age"] / 6.0)
              s = max(0.05, 1.0 - u * u)
           if abs(s - p["cur"]) > 0.001:
              r = s / p["cur"]
              self.scale(tag, p["ax"], p["ay"], r, r)
              p["cur"] = s
           if p["mode"] == "in" and p["age"] >= 9.0:
              del pops[tag]
           elif p["mode"] == "out" and p["age"] >= 6.0:
              self.delete(tag)
              del pops[tag]

   def lily_code_bubble(self, raw_code, ms=7000):
       self._bubble_at("lily_bubble", "lily_job",
                        self.lx, self.ly + self.lily_off - 54, raw_code,
                        bg_fill="#f3faff", fg_fill="#0f2942", ms=ms)

   def jiji_say(self, raw_text, ms=5000):
       self._bubble_at("jiji_bubble", "jiji_job",
                        self.jx, self.jy + self.jiji_off - 62, raw_text,
                        bg_fill="#fffdf5", fg_fill="#102016", ms=ms)

   def oscar_say(self, text, ms=14000):
       text = str(text).replace("**", "").replace("`", "").strip()
       if len(text) > 420:
           text = text[:417].rstrip() + "..."
       ms = max(ms, min(32000, 3500 + 55 * len(text)))
       self.spark(self.ox - 19, self.oy - 57, 4, 1.0)
       bubble_y = self.oy - 108 if self.oscar_chat_win else self.oy - 76
       self._bubble_at("oscar_bubble", "oscar_job", self.ox, bubble_y, text,
                        bg_fill="#e8fff8", fg_fill="#0d3b36", ms=ms)

   def _get_genai_client(self, key):
       if _genai_mod is None or _genai_types is None:
           return None
       if self._genai_client is None or self._genai_client_key != key:
           self._genai_client = _genai_mod.Client(
               api_key=key,
               http_options=_genai_types.HttpOptions(timeout=API_TIMEOUT_MS),
           )
           self._genai_client_key = key
       return self._genai_client

   # ---- secret cheats: typed to Oscar, work with or without an API key -----------------------------------
   OSCAR_CHEATS = ("help", "rich", "level", "pets", "grow", "god", "melt", "calm", "prime", "young")

   def oscar_cheat(self, text):
       """Runs a secret code such as !rich. Returns False for anything else, so normal questions still reach the AI."""
       words = str(text).strip().lower().split()
       if not words or len(words) > 2 or not words[0].startswith("!") or words[0][1:] not in self.OSCAR_CHEATS:
           return False
       cmd, arg = words[0][1:], words[1] if len(words) > 1 else ""
       audio.sfx("konami")
       self.oscar_say(getattr(self, "_cheat_" + cmd)(arg))
       return True

   def _cheat_help(self, _arg):
       return ("Psst! Secret menu:\n!rich  !level 5\n!pets  !grow  !prime  !young\n!god (boss hearts on/off)\n"
               "!melt green/yellow/red/violet/leave\n!calm")

   def _cheat_rich(self, _arg):
       self.shop_boot()
       for k in ("bread", "wish", "fly", "egg"):       # spendable only: lifetime totals (trophies) stay honest
           self.counts[k] += 999
       self.update_hud()
       self.save.touch()
       if self._shop_win is not None and self._shop_win.winfo_exists():
           self._shop_win.render()
       return "My cart overflows! +999 bread, wishes, fireflies and eggs."

   def _cheat_level(self, arg):
       n = max(1, min(100, int(arg))) if arg.isdecimal() else 5
       self.level += n
       self.update_hud()
       self.check_trophies()
       return f"A shortcut up the ladder! You are now Lv.{self.level}."

   def _cheat_pets(self, _arg):
       self.shop_boot()
       perks = self.save.data["perks"]
       store = pet_store(perks)
       new = [k for k in PET_IDS if k not in store]
       for k in new:
           store[k] = new_pet_record(k)
           store[k]["hatch_at"] = time.time()          # hatches on the next tick
           perks.setdefault("pets", []).append(k)
           self.pets.append(self._new_pet(k))
       self.save.touch()
       return f"Special delivery! {len(new)} new egg(s), hatching now." if new else "You already own every pet. Try !grow."

   def _cheat_grow(self, _arg):
       self.shop_boot()
       store = pet_store(self.save.data["perks"])
       now, grown = time.time(), 0
       for kind, rec in store.items():                 # set the clocks so pets_tick() moves each pet up one stage
           st = rec.get("stage", "egg")
           if st == "egg":
               rec["hatch_at"] = now
           elif st in ("baby", "teen"):
               rec.update(stage_meals=meals_needed(kind, st), fed_until=0.0)
           elif st == "adult":
               rec["adult_at"] = now - ADULT_TO_PRIME
           elif st == "prime":
               rec.update(prime_at=now - PRIME_TO_SUPER, prime_treats=PRIME_TREATS)
           else:
               continue
           grown += 1
       self.save.touch()
       if not store:
           return "No pets yet! Try !pets first."
       return f"Growth tonic! {grown} pet(s) grew a stage." if grown else "Your pets are already SUPER EVOLVED!"

   def _cheat_reset_pet(self, kind):
       """Drops whatever a pet is doing, so it can safely change stage."""
       if self._ride is not None and self._ride["kind"] == kind:
           self._ride_end(abort=True)
       p = self._pet_rt(kind)
       if p is not None:
           p.update(evo=None, eat=None, anim=None)
           p["y"] = p["ty"] = self._pet_y(kind)

   def _cheat_prime(self, _arg):
       self.shop_boot()
       store = pet_store(self.save.data["perks"])
       now, n = time.time(), 0
       for kind, rec in store.items():
           if rec.get("stage") == "prime":
               continue
           # an adult whose wait is already over: pets_tick() turns it PRIME with the usual fanfare
           rec.update(stage="adult", adult_at=now - ADULT_TO_PRIME, stage_meals=0, fed_until=0.0, want="", shiny=False)
           self._cheat_reset_pet(kind)
           n += 1
       self.save.touch()
       if not store:
           return "No pets yet! Try !pets first."
       return f"Time warp! {n} pet(s) reaching PRIME." if n else "Your pets are already in their PRIME."

   def _cheat_young(self, _arg):
       self.shop_boot()
       store = pet_store(self.save.data["perks"])
       now, n = time.time(), 0
       for kind, rec in store.items():
           i = STAGES.index(rec.get("stage", "egg"))
           if i == 0:
               continue
           st = STAGES[i - 1]
           rec.update(stage=st, stage_meals=0, fed_until=0.0, want="", shiny=False)
           if st == "egg":
               rec["hatch_at"] = now + PET_INFO[kind]["hatch"]
           elif st in ("baby", "teen"):
               rec["want"] = pick_want(kind, st, "")
           elif st == "adult":
               rec["adult_at"] = now                   # a fresh hour before PRIME
           elif st == "prime":
               rec.update(prime_at=now, prime_treats=0)
           self._cheat_reset_pet(kind)
           n += 1
       self.save.touch()
       if not store:
           return "No pets yet! Try !pets first."
       return f"Youth potion! {n} pet(s) went back a stage." if n else "They are all eggs already."

   def _cheat_god(self, _arg):
       perks = self.save.data["perks"]
       perks["god"] = 0 if perks.get("god") else 1
       self.save.touch()
       return ("God mode ON. Elleir can't take your hearts." if perks["god"]
               else "God mode OFF. Watch your hearts!")

   def _cheat_melt(self, arg):
       if self.rad or self.script or self.ell_fly or self.elleir_here:
           return "Elleir is already busy up there. Wait, or use !calm."
       self.close_oscar_chat()
       kind = arg if arg in KINDS else None
       self.after(1500, lambda: self.start_crash(kind))
       return "You really want him? ...LOOK AT THE SKY!"

   def _cheat_calm(self, _arg):
       if not self.rad:
           return "The garden is already calm. (Mid-cutscene? Try again when he lands.)"
       self.end_meltdown(victory=False)
       return "All clean! No more glowing."

   def prompt_api_key(self, reason_prefix=""):
       entered = simpledialog.askstring(
           "Oscar's API Key",
           f"{reason_prefix}Enter your Gemini API key:",
           initialvalue=self.oscar_api_key,
           show="*",
           parent=self.winfo_toplevel(),
       )
       if entered is None:
           return False
       cleaned = entered.strip()
       if self.oscar_cheat(cleaned):       # a secret code is never saved as the key
           return False
       self.oscar_api_key = cleaned
       self.save.data["api_key"] = cleaned
       self.save.touch()
       self.save.save()
       if cleaned:
           os.environ["GEMINI_API_KEY"] = cleaned
           self.oscar_say("API key saved. Ask me anything.")
           return True
       self.oscar_say("No API key entered. Tap me anytime to add your key.")
       return False

   def open_oscar_chat(self):
       if self.oscar_chat_win is not None:
           if self.oscar_entry:
               self.oscar_entry.focus_set()
           return
       self.oscar_say("Hello traveler! Ask me anything about Python or the code on screen.", ms=15000)
       box = tk.Frame(self, bg="#0d3b36", padx=4, pady=4, highlightbackground=SKY_ACCENT, highlightthickness=2)
       ent = tk.Entry(box, bg="#e8fff8", fg="#0d3b36", insertbackground="#0d3b36",
                      relief="flat", font=(_fn.UI_FONT, 9, "bold"), width=26)
       ent.pack(side="left", padx=(2, 4), ipady=2)
       ent.insert(0, "")
       ent.bind("<Return>", lambda _e: self._send_oscar_chat())
       ent.bind("<Escape>", lambda _e: self.close_oscar_chat())
       ask_btn = tk.Button(box, text="Ask", bg=GOLD, fg=OUT, relief="flat",
                           font=(_fn.UI_FONT, 8, "bold"), padx=6, cursor="hand2",
                           command=self._send_oscar_chat)
       ask_btn.pack(side="left", padx=(0, 2))
       cls_btn = tk.Button(box, text="✕", bg="#2a9d8f", fg="white", relief="flat",
                           font=(_fn.UI_FONT, 8, "bold"), padx=4, cursor="hand2",
                           command=self.close_oscar_chat)
       cls_btn.pack(side="left")
       cx = max(140, min(self.W - 140, self.ox + 10))
       cy = max(90, self.oy - 82)
       self.oscar_chat_win = self.create_window(cx, cy, window=box, tags=("oscar_chat",))
       self.oscar_entry = ent
       ent.focus_set()

   def close_oscar_chat(self):
       if self.oscar_chat_win is not None:
           self.delete(self.oscar_chat_win)
           self.oscar_chat_win = None
           self.oscar_entry = None

   def _send_oscar_chat(self):
       if not self.oscar_entry:
           return
       question = self.oscar_entry.get().strip()
       if not question:
           return
       self.oscar_entry.delete(0, "end")
       if self.oscar_cheat(question):
           return
       active_code = self.get_code() if callable(self.get_code) else ""
       self.chat_with_oscar(question, active_code)

   def chat_with_oscar(self, question, code_line=""):
       key = (self.oscar_api_key or os.environ.get("GEMINI_API_KEY", "")).strip()
       if not key:
           if not self.prompt_api_key("Enter your Gemini API key first. "):
               return
           key = (self.oscar_api_key or os.environ.get("GEMINI_API_KEY", "")).strip()
           if not key:
               return
       self.oscar_api_key = key
       self.stat("oscar_asks")
       self.oscar_say("Checking my cart...", ms=20000)
       prompt = self._topic_context() + f"Current code in garden: {code_line}\nUser says to Oscar: {question}"
       fallback = "I couldn't reach my merchant scrolls right now. Check your internet or GEMINI_API_KEY!"
       threading.Thread(target=self._oscar_worker,
                        args=(key, prompt, fallback), daemon=True).start()

   def prompt_question(self, topic_label):
       question = simpledialog.askstring(
           f"Ask Oscar - {topic_label}",
           f"Topic: {topic_label}\nAsk Oscar anything:",
           parent=self.winfo_toplevel(),
       )
       if question is None:
           return
       q_clean = question.strip()
       if not q_clean:
           return
       self.ask_oscar_question(q_clean, topic_label)

   def _oscar_clicked(self, _e=None):
       audio.sfx("oscar")
       self.meet("Oscar")
       self.open_oscar_chat()



   def _select_cart_topic(self, item_name, topic_tag):
       self.close_cart_shelf()
       if not self.oscar_api_key:
           if not self.prompt_api_key(f"Topic: {item_name} ({topic_tag}). "):
               return
       self.prompt_question(f"{item_name} - {topic_tag}")


   def ask_oscar_question(self, user_question, topic_context="General"):
       if self.oscar_cheat(user_question):
           return
       key = (self.oscar_api_key or os.environ.get("GEMINI_API_KEY", "")).strip()
       if not key:
           if not self.prompt_api_key("Enter your API key first. "):
               return
           key = (self.oscar_api_key or os.environ.get("GEMINI_API_KEY", "")).strip()
           if not key:
               return
       self.oscar_api_key = key
       self.stat("oscar_asks")
       self.oscar_say("Checking my cart...", ms=15000)
       prompt = self._topic_context() + f"Cart topic: {topic_context}\nUser question: {user_question}"
       threading.Thread(target=self._oscar_worker,
                        args=(key, prompt, f"Topic: {topic_context}"), daemon=True).start()

   def ask_oscar(self, token, code_line, local_info):
       key = (self.oscar_api_key or os.environ.get("GEMINI_API_KEY", "")).strip()
       if not key:
           self.oscar_say(local_info)
           return
       self.oscar_api_key = key
       self.oscar_say("Checking my cart...", ms=15000)
       prompt = self._topic_context() + f"Code line: {code_line}\nTapped token: {token}"
       threading.Thread(target=self._oscar_worker,
                        args=(key, prompt, local_info), daemon=True).start()

   def _oscar_worker(self, key, prompt, local_info):
       """Runs in a background thread: only talks to the queue, never to Tk."""
       try:
           text = gemini_text(key, prompt, OSCAR_SYSTEM, max_tokens=2048)
           self.oscar_q.put(text)
       except GeminiError as exc:
           if exc.kind == "key":
               self.oscar_q.put(f"{local_info} - check your API key (double-click me to change it)")
           else:
               note = str(exc)[:120]
               self.oscar_q.put(f"{local_info} - offline ({note})" if note else f"{local_info} - offline")
       except Exception as exc:  # never let the thread die silently
           self.oscar_q.put(f"{local_info} - offline ({type(exc).__name__})")

   def send_witch(self, start_x=None):
       if self.witch_x is not None:
           return
       self.witch_x = -50 if start_x is None else start_x
       self.witch_y = random.randint(34, max(50, int(self.H * 0.20)))
       self._plan_witch_trick()
       x, y = self.witch_x, self.witch_y
       tg = ("witch",)
       # magic glow
       self.create_oval(x - 44, y - 26, x + 40, y + 26, fill="#9d4edd", outline="", stipple="gray12", tags=tg)
       self.create_oval(x - 30, y - 16, x + 30, y + 18, fill="#c77dff", outline="", stipple="gray25", tags=tg)
       # flowing cape
       self.create_polygon(x - 4, y - 8, x - 30, y - 14, x - 44, y - 4, x - 28, y + 2, x - 6, y + 6,
                           fill="#5a189a", outline=OUT, width=2, smooth=True, tags=tg)
       self.create_polygon(x - 6, y - 4, x - 26, y - 6, x - 36, y - 1, x - 24, y + 2,
                           fill="#9d4edd", outline="", smooth=True, tags=tg)
       # broom: bristles, ribbon, handle
       for k, col in enumerate(("#e9c46a", "#f4a261", "#e9c46a", "#d4883a")):
           yy = y + 8 + (k - 1.5) * 3
           self.create_polygon(x - 28, y + 9, x - 52, yy - 2, x - 54, yy + 3, fill=col, outline=OUT, width=1, tags=tg)
       self.create_line(x - 58 + 30, y + 9, x + 38, y + 12, fill=OUT, width=6, capstyle="round", tags=tg)
       self.create_line(x - 28, y + 9, x + 38, y + 12, fill="#c98a4b", width=3, capstyle="round", tags=tg)
       self.create_rectangle(x - 31, y + 5, x - 26, y + 14, fill="#ef476f", outline=OUT, width=1, tags=tg)
       self.create_oval(x + 34, y + 8, x + 42, y + 16, fill=GOLD, outline=OUT, width=2, tags=tg)
       # Jiji passenger (black cat silhouette)
       self.create_polygon(x - 20, y + 1, x - 30, y - 12, x - 22, y - 6, fill="#14141d", outline=OUT, width=1, smooth=True, tags=tg)
       self.create_oval(x - 26, y - 6, x - 10, y + 6, fill="#14141d", outline=OUT, width=2, tags=tg)
       self.create_polygon(x - 24, y - 4, x - 23, y - 13, x - 19, y - 6, fill="#14141d", outline=OUT, width=1, tags=tg)
       self.create_polygon(x - 17, y - 5, x - 14, y - 13, x - 12, y - 4, fill="#14141d", outline=OUT, width=1, tags=tg)
       self.create_oval(x - 22, y - 3, x - 19, y, fill="#ffd166", outline="", tags=tg)
       self.create_oval(x - 16, y - 3, x - 13, y, fill="#ffd166", outline="", tags=tg)
       # Alice's dress + body
       self.create_polygon(x - 10, y - 6, x + 8, y - 6, x + 14, y + 10, x - 14, y + 9,
                           fill="#3c096c", outline=OUT, width=2, smooth=True, tags=tg)
       self.create_polygon(x - 6, y - 2, x + 6, y - 2, x + 9, y + 8, x - 8, y + 8,
                           fill="#7b2cbf", outline="", smooth=True, tags=tg)
       self.create_rectangle(x - 7, y + 1, x + 7, y + 3, fill=GOLD, outline="", tags=tg)
       self.create_oval(x + 6, y + 2, x + 14, y + 8, fill="#f8f4ff", outline=OUT, width=1, tags=tg)  # paw on broom
       # cat head with ears
       self._draw_cat_head(x + 1, y - 17, 0.66, tg, fur="#f8f4ff", inner="#ff8fab", eye="#ffd166",
                           shade="#d7ccf0", stripes="#cdbcf0")
       # witch hat sitting between the ears
       self.create_oval(x - 9, y - 27, x + 11, y - 21, fill="#240046", outline=OUT, width=2, tags=tg)
       self.create_polygon(x - 6, y - 25, x + 1, y - 46, x + 8, y - 25, fill="#240046", outline=OUT, width=2, tags=tg)
       self.create_polygon(x - 2, y - 38, x + 1, y - 46, x + 4, y - 38, fill="#3c096c", outline="", tags=tg)
       self.create_rectangle(x - 6, y - 29, x + 8, y - 25, fill="#9d4edd", outline=OUT, width=1, tags=tg)
       self.create_rectangle(x - 1, y - 30, x + 4, y - 25, fill=GOLD, outline=OUT, width=1, tags=tg)
       self.create_text(x + 1, y - 38, text="★", fill=GOLD, font=("TkDefaultFont", 7, "bold"), tags=tg)
       # hat polish: bent tip, moon buckle shine, sparkle
       self.create_line(x + 1, y - 46, x + 6, y - 49, x + 9, y - 47, smooth=True, fill="#240046", width=3, capstyle="round", tags=tg)
       self.create_line(x - 4, y - 28, x - 2, y - 40, fill="#7b2cbf", width=1, tags=tg)
       self.create_line(x - 9, y - 24.5, x + 11, y - 24.5, fill="#c77dff", width=1, tags=tg)
       self.create_oval(x - 11, y - 27.5, x - 9, y - 25.5, fill="#fff", outline="", tags=tg)
       self.create_text(x + 12, y - 36, text="✦", fill="#e0aaff", font=("TkDefaultFont", 6), tags=tg)
       outlined(self, x + 1, y - 54, "Alice", 8, "#e0aaff", anchor="center", tags=tg, thick=1)
       if "alice" in self.hero_set:
           self.draw_alice_hero(x, y)
       self.tag_bind("witch", "<Button-1>", self._witch_clicked)

   def _witch_clicked(self, _e=None):
       audio.sfx("witch")
       self.meet("Alice")
       self.spark(self.witch_x or 60, self.witch_y, 12)
       if callable(self.on_open_witch):
           self.on_open_witch()

   def jiji_click(self, _e=None):
       audio.sfx("meow_jiji")
       self.meet("Jiji")
       self.jump = 14
       self.heart(self.jx, self.jy - 58, 3)
       self.jiji_say(random.choice(JIJI_LINES))
       self.add_xp(5)

   def lily_hearts(self):
       audio.sfx("meow_lily")
       self.meet("Lily")
       self.lily_hop = 10
       self.heart(self.lx, self.ly - 50, 4)
       self.lily_code_bubble(random.choice(LILY_LINES))
       self.add_xp(10)

   def jiji_party(self):
       self.jump = 16
       self.burst(self.jx, self.jy - 40)
       self.heart(self.jx, self.jy - 58, 5)
       self.jiji_say("*leaps* Meow meow! Party time!")

   def purr(self):
       self.heart(self.jx, self.jy - 58, 4)
       self.jiji_say("*curls up* Purrrrr...")

   # ---------- cat drawing ----------
   def _draw_cat_head(self, cx, cy, s, tags, fur="#f4a259", inner="#ff8fab", eye="#95d5b2",
                      shade="#d9822b", stripes="#c9712a", eye_tag=None):
       """Shared cat head: fluffy cheeks, rim-lit fur, glossy slit-pupil eyes with lashes, puffy muzzle."""
       tags = tuple(tags)
       small = s < 0.9
       w = 1 if small else max(1, round(2 * s))
       lw = max(1, round(s))
       hi = mix(fur, "#ffffff", 0.38)
       pale = mix(inner, "#ffffff", 0.55)
       # ears: outline, inner ear, fur strokes, rim light
       for sg in (-1, 1):
           self.create_polygon(cx + sg * 11 * s, cy - 3 * s, cx + sg * 10 * s, cy - 21 * s, cx + sg * 1 * s, cy - 11 * s,
                               fill=fur, outline=OUT, width=w, tags=tags)
           self.create_polygon(cx + sg * 9 * s, cy - 6 * s, cx + sg * 9 * s, cy - 17 * s, cx + sg * 3.5 * s, cy - 10 * s,
                               fill=inner, outline="", tags=tags)
           for k in range(0 if small else 3):
               self.create_line(cx + sg * (4.6 + k * 1.7) * s, cy - 9 * s, cx + sg * (6.6 + k * 1.1) * s, cy - (12.5 + k * 1.6) * s,
                                fill=pale, width=1, tags=tags)
           self.create_line(cx + sg * 10.3 * s, cy - 5 * s, cx + sg * 9.7 * s, cy - 18.5 * s, fill=hi, width=lw, tags=tags)
       # fluffy cheek tufts (behind the head)
       for sg in (-1, 1):
           self.create_polygon(cx + sg * 10 * s, cy - 1.5 * s, cx + sg * 16.5 * s, cy + 2 * s, cx + sg * 11.5 * s, cy + 3.6 * s,
                               cx + sg * 15 * s, cy + 6.8 * s, cx + sg * 9 * s, cy + 8.4 * s,
                               fill=fur, outline=OUT, width=lw, tags=tags)
       # head + lower-face shading + outline
       self.create_oval(cx - 12 * s, cy - 12 * s, cx + 12 * s, cy + 11 * s, fill=fur, outline="", tags=tags)
       self.create_arc(cx - 12 * s, cy - 12 * s, cx + 12 * s, cy + 11 * s, start=205, extent=130,
                       style="chord", fill=shade, outline="", tags=tags)
       self.create_oval(cx - 12 * s, cy - 12 * s, cx + 12 * s, cy + 11 * s, fill="", outline=OUT, width=w, tags=tags)
       if not small:
           self.create_arc(cx - 9.5 * s, cy - 10.5 * s, cx + 9.5 * s, cy + 2 * s, start=55, extent=70, style="arc",
                           outline=hi, width=max(1, round(1.6 * s)), tags=tags)
       # forehead stripes (tapered) + blush
       for dx, ln in (((0, 5.0),) if small else ((-3.8, 4.6), (0, 6.2), (3.8, 4.6))):
           self.create_line(cx + dx * s, cy - 12 * s, cx + dx * s * 0.9, cy - (12 - ln) * s,
                            fill=stripes, width=max(1, round(1.3 * s)), capstyle="round", tags=tags)
       for sg in (-1, 1):
           if not small: self.create_oval(cx + sg * 8.6 * s - 3.2 * s, cy + 2.4 * s, cx + sg * 8.6 * s + 3.2 * s, cy + 6.8 * s,
                            fill=inner, outline="", stipple="gray50", tags=tags)
       # eyes: iris rim, bright lower glow, slit pupil, two highlights, lashes
       eye_tags = tags + ((eye_tag,) if eye_tag else ())
       rim = mix(eye, "#000000", 0.45)
       glow = mix(eye, "#ffffff", 0.55)
       for ex in (-5, 5):
           x = cx + ex * s
           self.create_oval(x - 3.9 * s, cy - 5.6 * s, x + 3.9 * s, cy + 3.9 * s, fill=eye, outline=rim, width=lw, tags=eye_tags)
           self.create_arc(x - 3.2 * s, cy - 1 * s, x + 3.2 * s, cy + 3.5 * s, start=200, extent=140,
                           style="chord", fill=glow, outline="", tags=eye_tags)
           self.create_oval(x - 1.15 * s, cy - 4.8 * s, x + 1.15 * s, cy + 3.1 * s, fill=OUT, outline="", tags=eye_tags)
           self.create_oval(x - 2.8 * s, cy - 4.8 * s, x - 0.6 * s, cy - 2.4 * s, fill="white", outline="", tags=eye_tags)
           self.create_oval(x + 1 * s, cy + 0.4 * s, x + 2.3 * s, cy + 1.7 * s, fill="white", outline="", tags=eye_tags)
           if not small:
               self.create_arc(x - 4.6 * s, cy - 6.6 * s, x + 4.6 * s, cy + 1.4 * s, start=22, extent=136, style="arc",
                               outline=OUT, width=max(1, round(1.7 * s)), tags=eye_tags)
           if eye_tag:
               self.create_line(x - 3.8 * s, cy - 0.6 * s, x + 3.8 * s, cy - 0.6 * s,
                                fill=OUT, width=max(2, w), capstyle="round", state="hidden",
                                tags=tags + (eye_tag + "_lid",))
       # puffy muzzle, nose with shine, little "w" mouth, whisker dots
       for sg in (-1, 1):
           self.create_oval(cx + (0 if sg > 0 else -6.4) * s, cy + 1.6 * s, cx + (6.4 if sg > 0 else 0) * s, cy + 9 * s,
                            fill="#fff3e0", outline="", tags=tags)
       self.create_polygon(cx - 2.2 * s, cy + 2 * s, cx + 2.2 * s, cy + 2 * s, cx, cy + 4.8 * s,
                           fill=inner, outline=OUT, width=1, smooth=True, tags=tags)
       self.create_oval(cx - 1 * s, cy + 2.4 * s, cx - 0.1 * s, cy + 3.1 * s, fill="white", outline="", tags=tags)
       self.create_line(cx, cy + 4.8 * s, cx, cy + 6 * s, fill=OUT, width=1, tags=tags)
       self.create_arc(cx - 4 * s, cy + 4.2 * s, cx, cy + 8.4 * s, start=200, extent=140,
                       style="arc", outline=OUT, width=1, tags=tags)
       self.create_arc(cx, cy + 4.2 * s, cx + 4 * s, cy + 8.4 * s, start=200, extent=140,
                       style="arc", outline=OUT, width=1, tags=tags)
       for sg in (-1, 1):
           for k in range(0 if small else 3):
               self.create_oval(cx + sg * (2.4 + k * 1.2) * s, cy + (5.2 + (k % 2) * 1.2) * s,
                                cx + sg * (2.4 + k * 1.2) * s + 0.7 * s, cy + (5.2 + (k % 2) * 1.2) * s + 0.7 * s,
                                fill=mix(fur, "#000000", 0.5), outline="", tags=tags)
       for sg in (-1, 1):
           for dy, ey in ((2.8, -0.6), (4.8, 4.6), (6.6, 9.4)):
               self.create_line(cx + sg * 8 * s, cy + dy * s, cx + sg * 14 * s, cy + (dy + ey) * s / 2 + 0.4 * s,
                                cx + sg * 20 * s, cy + (ey + 1.6) * s, smooth=True, fill="#fffaf0", width=1, tags=tags)

   # ---------- lesson awareness ----------
   def _lesson_info(self):
       fn = getattr(self, "get_topic", None)
       if callable(fn):
           try:
               return fn() or {}
           except Exception:
               return {}
       return {}

   def _topic_context(self):
       info = self._lesson_info()
       if not info:
           code = self.get_code() if callable(self.get_code) else ""
           return f"The learner's current code is: {code}\n" if code else ""
       bits = [f"The learner is studying {info.get('category', '?')} > {info.get('subcategory', '?')}"]
       if info.get("title"):
           bits.append(f"lesson '{info['title']}' ({info.get('tier', '')})")
       text = " - ".join(bits) + "."
       if info.get("code"):
           text += f" Code on screen: {info['code']}"
       if info.get("explanation"):
           text += f" Lesson note: {info['explanation']}"
       return text + "\n"

   # ---------- zoomed-in cart shop ----------
   def close_cart_shelf(self):
       job = getattr(self, "_shop_job", None)
       if job is not None:
           try:
               self.after_cancel(job)
           except Exception:
               pass
           self._shop_job = None
       fx = getattr(self, "_shop_fx_job", None)
       if fx is not None:
           try:
               self.after_cancel(fx)
           except Exception:
               pass
           self._shop_fx_job = None
       self.delete("shop")
       self.delete("cart_shelf")
       try:
           self.config(cursor="")
       except Exception:
           pass
       self.cart_open = False
       self.cart_items_drawn = False

   close_cart_shop = close_cart_shelf

   def _cart_clicked(self, _e=None):
       """Oscar's cart is the Garden Shop: tapping it opens the shop window."""
       if self.cart_open:
           self.close_cart_shelf()
       audio.sfx("oscar")
       self.meet("Oscar")
       self.oscar_say("Welcome to my cart! Spend your bread, wishes, fireflies and eggs.", ms=5000)
       self.open_shop()

   def open_lesson_shelf(self):
       """The old zoomed-in shelf of lesson topics (reached from the 'Lessons' button in Oscar's shop)."""
       if self.cart_open:
           self.close_cart_shelf()
           return
       self.cart_open = True
       self._shop_step(0)

   def _shop_target(self):
       mx = max(12, int(self.W * 0.05))
       my = max(8, int(self.H * 0.05))
       return (mx, my, self.W - mx, self.H - my)

   def _shop_step(self, n):
       if not self.cart_open:
           return
       steps = 12
       t = n / steps
       e = 1 - (1 - t) ** 3
       sx0, sy0, sx1, sy1 = self.ox + 6, self.oy - 54, self.ox + 64, self.oy + 6
       tx0, ty0, tx1, ty1 = self._shop_target()
       box = tuple(a + (b - a) * e for a, b in ((sx0, tx0), (sy0, ty0), (sx1, tx1), (sy1, ty1)))
       self.delete("shop")
       self.create_rectangle(0, 0, self.W, self.H, fill="#050a07", stipple="gray50",
                             outline="", tags=("shop", "shop_bg"))
       self.tag_bind("shop_bg", "<Button-1>", lambda _e: self.close_cart_shelf())
       rrect(self, box[0] - 3, box[1] - 3, box[2] + 3, box[3] + 3, 18, fill=OUT, outline="", tags=("shop",))
       rrect(self, *box, 16, fill=WOOD, outline=GOLD, width=3, tags=("shop",))
       if n < steps:
           self.tag_raise("shop")
           self._shop_job = self.after(18, lambda: self._shop_step(n + 1))
       else:
           self._shop_job = None
           self._draw_shop_contents(*box)
           self.tag_raise("shop")

   def _shop_icon(self, name, cx, cy, r, T):
       o = OUT
       if name == "THIS LESSON":
           self.create_polygon(cx - r, cy - r * 0.5, cx, cy - r * 0.2, cx, cy + r * 0.8, cx - r, cy + r * 0.5,
                               fill="#4cc9f0", outline=o, width=2, tags=T)
           self.create_polygon(cx + r, cy - r * 0.5, cx, cy - r * 0.2, cx, cy + r * 0.8, cx + r, cy + r * 0.5,
                               fill="#a2e4ff", outline=o, width=2, tags=T)
           for k in (0.0, 0.28):
               self.create_line(cx - r * 0.8, cy - r * 0.15 + r * k, cx - r * 0.15, cy + r * 0.05 + r * k, fill="white", width=2, tags=T)
               self.create_line(cx + r * 0.8, cy - r * 0.15 + r * k, cx + r * 0.15, cy + r * 0.05 + r * k, fill="#3a86a8", width=2, tags=T)
       elif name == "Syntax Scroll":
           self.create_rectangle(cx - r * 0.75, cy - r * 0.7, cx + r * 0.75, cy + r * 0.7, fill="#fff3c4", outline=o, width=2, tags=T)
           for yy in (-0.7, 0.7):
               self.create_oval(cx - r * 0.95, cy + yy * r - r * 0.2, cx + r * 0.95, cy + yy * r + r * 0.2,
                                fill="#e9c46a", outline=o, width=2, tags=T)
           for k in (-0.3, 0.0, 0.3):
               self.create_line(cx - r * 0.5, cy + k * r, cx + r * 0.5, cy + k * r, fill="#8a5a2b", width=2, tags=T)
       elif name == "Variable Flask":
           self.create_polygon(cx - r * 0.25, cy - r * 0.9, cx + r * 0.25, cy - r * 0.9, cx + r * 0.25, cy - r * 0.3,
                               cx + r * 0.8, cy + r * 0.7, cx - r * 0.8, cy + r * 0.7, cx - r * 0.25, cy - r * 0.3,
                               fill="#d8f3ff", outline=o, width=2, tags=T)
           self.create_polygon(cx - r * 0.55, cy + r * 0.05, cx + r * 0.55, cy + r * 0.05, cx + r * 0.8, cy + r * 0.7,
                               cx - r * 0.8, cy + r * 0.7, fill="#80ed99", outline="", tags=T)
           self.create_rectangle(cx - r * 0.3, cy - r * 1.05, cx + r * 0.3, cy - r * 0.85, fill="#a0522d", outline=o, width=2, tags=T)
           self.create_oval(cx - r * 0.2, cy + r * 0.25, cx - r * 0.02, cy + r * 0.43, fill="white", outline="", tags=T)
       elif name == "String Prism":
           self.create_polygon(cx, cy - r * 0.9, cx + r * 0.85, cy + r * 0.7, cx - r * 0.85, cy + r * 0.7,
                               fill="#a2d2ff", outline=o, width=2, tags=T)
           for k, col in enumerate(("#ef476f", "#ffd166", "#80ed99", "#4cc9f0", "#c77dff")):
               self.create_line(cx + r * 0.3, cy + r * (0.05 + k * 0.12), cx + r * 1.05, cy + r * (-0.05 + k * 0.2),
                                fill=col, width=2, tags=T)
       elif name == "Logic Compass":
           self.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#fff3c4", outline=o, width=3, tags=T)
           self.create_oval(cx - r * 0.82, cy - r * 0.82, cx + r * 0.82, cy + r * 0.82, fill="", outline="#c9a227", width=2, tags=T)
           self.create_polygon(cx, cy - r * 0.7, cx + r * 0.2, cy, cx - r * 0.2, cy, fill="#ef476f", outline=o, width=1, tags=T)
           self.create_polygon(cx, cy + r * 0.7, cx + r * 0.2, cy, cx - r * 0.2, cy, fill="#4cc9f0", outline=o, width=1, tags=T)
           self.create_oval(cx - r * 0.1, cy - r * 0.1, cx + r * 0.1, cy + r * 0.1, fill=GOLD, outline=o, width=1, tags=T)
       else:  # List Satchel
           self.create_polygon(cx - r * 0.9, cy - r * 0.1, cx - r * 0.55, cy - r * 0.75, cx + r * 0.55, cy - r * 0.75,
                               cx + r * 0.9, cy - r * 0.1, cx + r * 0.9, cy + r * 0.8, cx - r * 0.9, cy + r * 0.8,
                               fill="#b5651d", outline=o, width=2, smooth=True, tags=T)
           self.create_polygon(cx - r * 0.9, cy - r * 0.1, cx - r * 0.55, cy - r * 0.75, cx + r * 0.55, cy - r * 0.75,
                               cx + r * 0.9, cy - r * 0.1, cx, cy + r * 0.3, fill="#d08c3c", outline=o, width=2, tags=T)
           self.create_oval(cx - r * 0.15, cy + r * 0.15, cx + r * 0.15, cy + r * 0.45, fill=GOLD, outline=o, width=2, tags=T)

   def _draw_shop_contents(self, x0, y0, x1, y1):
       T = ("shop",)
       pw, ph = x1 - x0, y1 - y0
       info = self._lesson_info()
       lesson_title = info.get("title") or "Your current lesson"
       # wood planks + gold inlay + rivets
       for yy in range(int(y0 + 40), int(y1 - 6), 26):
           self.create_line(x0 + 6, yy, x1 - 6, yy, fill="#74482d", width=1, tags=T)
       rrect(self, x0 + 6, y0 + 36, x1 - 6, y1 - 6, 12, fill="", outline=GOLD, width=2, tags=T)
       for rx, ry in ((x0 + 14, y0 + 44), (x1 - 14, y0 + 44), (x0 + 14, y1 - 14), (x1 - 14, y1 - 14)):
           self.create_oval(rx - 4, ry - 4, rx + 4, ry + 4, fill="#e8c35b", outline=OUT, width=2, tags=T)
           self.create_oval(rx - 2, ry - 2, rx, ry, fill="white", outline="", tags=T)
       # striped awning with shadow underneath
       n = max(6, int(pw // 48))
       sw = pw / n
       self.create_rectangle(x0 + 4, y0 + 30, x1 - 4, y0 + 44, fill="#2d1a0c", outline="", stipple="gray50", tags=T)
       for i in range(n):
           col = "#e63946" if i % 2 == 0 else "#fff8e1"
           self.create_rectangle(x0 + i * sw, y0 + 2, x0 + (i + 1) * sw, y0 + 12, fill=col, outline="", tags=T)
           self.create_arc(x0 + i * sw, y0 - 12, x0 + (i + 1) * sw, y0 + 36, start=180, extent=180,
                           style="chord", fill=col, outline=OUT, width=2, tags=T)
       self.create_line(x0 + 4, y0 + 2, x1 - 4, y0 + 2, fill=OUT, width=3, tags=T)
       # title ribbon
       mx = (x0 + x1) / 2
       self.create_polygon(mx - 130, y0 + 50, mx - 112, y0 + 50, mx - 112, y0 + 82, mx - 130, y0 + 82, mx - 120, y0 + 66,
                           fill="#8b1e2d", outline=OUT, width=2, tags=T)
       self.create_polygon(mx + 130, y0 + 50, mx + 112, y0 + 50, mx + 112, y0 + 82, mx + 130, y0 + 82, mx + 120, y0 + 66,
                           fill="#8b1e2d", outline=OUT, width=2, tags=T)
       rrect(self, mx - 120, y0 + 46, mx + 120, y0 + 78, 8, fill="#c1272d", outline=OUT, width=3, tags=T)
       rrect(self, mx - 114, y0 + 50, mx + 114, y0 + 58, 4, fill="#e5535a", outline="", tags=T)
       outlined(self, mx, y0 + 63, "OSCAR'S CART", 13, GOLD, anchor="center", tags=T, thick=2)
       sub = f"{info.get('category', 'Python')}  >  {info.get('subcategory', '')}  >  {lesson_title}"
       self.create_text(mx, y0 + 92, text=sub, fill=MINT, font=(_fn.UI_FONT, 8, "bold"), tags=T)
       # status chips (level + coins) top-right
       chips = [(f"Lv.{self.level}", "#ffd166")] + [(str(v), c) for (k, c), v in zip(
           (("bread", "#d08c3c"), ("wish", "#4cc9f0"), ("fly", "#d9ed3a"), ("egg", "#ff9ecb")),
           [self.counts.get(k2, 0) for k2 in ("bread", "wish", "fly", "egg")])]
       cx_ = x1 - 20
       for label, col in reversed(chips):
           cw_ = 20 + 8 * len(label)
           rrect(self, cx_ - cw_, y0 + 52, cx_, y0 + 74, 8, fill="#1d1208", outline=GOLD, width=2, tags=T)
           self.create_oval(cx_ - cw_ + 4, y0 + 57, cx_ - cw_ + 15, y0 + 68, fill=col, outline=OUT, width=1, tags=T)
           self.create_text(cx_ - 6, y0 + 63, text=label, anchor="e", fill="white", font=(_fn.UI_FONT, 8, "bold"), tags=T)
           cx_ -= cw_ + 6

       top = y0 + 104
       bottom = y1 - 56
       # Oscar portrait on a spotlight
       lx0 = x0 + 18
       lw = int(pw * 0.27)
       lx1 = lx0 + lw
       rrect(self, lx0, top, lx1, bottom, 14, fill="#18301f", outline=OUT, width=4, tags=T)
       rrect(self, lx0 + 4, top + 4, lx1 - 4, bottom - 4, 11, fill="#22402b", outline=GOLD, width=1, tags=T)
       area = max(60, bottom - top)
       s = max(0.8, min(lw / 50.0, area / 120.0, 2.6))
       cx = (lx0 + lx1) / 2
       cy = top + area * 0.40
       self.create_oval(cx - 34 * s, cy - 30 * s, cx + 34 * s, cy + 48 * s, fill="#fff3b0", outline="", stipple="gray12", tags=T)
       self.create_oval(cx - 26 * s, cy - 20 * s, cx + 26 * s, cy + 46 * s, fill="#fff3b0", outline="", stipple="gray25", tags=T)
       self.create_line(cx + 14 * s, cy + 22 * s, cx + 38 * s, cy + 18 * s, cx + 40 * s, cy + 2 * s, cx + 30 * s, cy - 8 * s,
                        smooth=True, fill=OUT, width=max(5, 8 * s), capstyle="round", tags=T)
       self.create_line(cx + 14 * s, cy + 22 * s, cx + 38 * s, cy + 18 * s, cx + 40 * s, cy + 2 * s, cx + 30 * s, cy - 8 * s,
                        smooth=True, fill="#f4a259", width=max(3, 5 * s), capstyle="round", tags=T)
       self.create_oval(cx - 20 * s, cy + 6 * s, cx + 20 * s, cy + 46 * s, fill="#2a9d8f", outline=OUT, width=3, tags=T)
       self.create_oval(cx - 12 * s, cy + 12 * s, cx + 4 * s, cy + 32 * s, fill="#3fc1b0", outline="", tags=T)
       self.create_rectangle(cx - 7 * s, cy + 26 * s, cx + 7 * s, cy + 42 * s, fill="#6f4518", outline=OUT, width=1, tags=T)
       self.create_oval(cx - 15 * s, cy + 8 * s, cx + 15 * s, cy + 18 * s, fill="#e63946", outline=OUT, width=2, tags=T)
       self.create_oval(cx - 3 * s, cy + 16 * s, cx + 3 * s, cy + 22 * s, fill=GOLD, outline=OUT, width=1, tags=T)
       self._draw_cat_head(cx, cy, s * 1.5 if area > 190 else s * 1.2, T)
       rrect(self, lx0 + 10, bottom - 32, lx1 - 10, bottom - 10, 7, fill="#5e3b22", outline=GOLD, width=2, tags=T)
       self.create_text((lx0 + lx1) / 2, bottom - 21, text="Oscar - Merchant Cat", fill=CREAM,
                        font=(_fn.UI_FONT, 7, "bold"), tags=T)

       # shelves of goods
       rx0 = lx1 + 20
       rx1 = x1 - 18
       goods = [("THIS LESSON", lesson_title, "lesson")] + [(a, b, c) for a, b, c in CART_TOPICS]
       cols, rows, gap = 3, 2, 14
       cw = (rx1 - rx0 - gap * (cols - 1)) / cols
       row_h = (bottom - top - gap) / rows
       rarity = ["#ffd166", "#4cc9f0", "#80ed99", "#ffb347", "#c77dff", "#ff8fab"]
       self._shop_cards = []
       for idx, (name, tag, _tip) in enumerate(goods[:cols * rows]):
           col, row = idx % cols, idx // cols
           cx0 = rx0 + col * (cw + gap)
           ry = top + row * (row_h + gap)
           cy0, cy1 = ry, ry + row_h - 14
           cx1 = cx0 + cw
           rc = rarity[idx % len(rarity)]
           self.create_rectangle(cx0 - 8, cy1 - 2, cx1 + 8, ry + row_h, fill="#5e3b22", outline=OUT, width=3, tags=T)
           self.create_rectangle(cx0 - 8, cy1 - 2, cx1 + 8, cy1 + 3, fill="#8a5a3c", outline="", tags=T)
           itag = f"shop_item_{idx}"
           glow = rrect(self, cx0 - 3, cy0 - 3, cx1 + 3, cy1 + 3, 12, fill=rc, outline=OUT, width=2, tags=T + (itag,))
           card = rrect(self, cx0, cy0, cx1, cy1, 10, fill="#f3d9a4", outline=ROW_EDGE, width=2, tags=T + (itag,))
           ch = cy1 - cy0
           rrect(self, cx0 + 3, cy0 + 3, cx1 - 3, cy0 + ch * 0.46, 8, fill=rc, outline="", stipple="gray50", tags=T + (itag,))
           r = max(10, min(cw, ch) * 0.17)
           icx, icy = (cx0 + cx1) / 2, cy0 + ch * 0.25
           self.create_oval(icx - r * 1.25, icy - r * 1.25, icx + r * 1.25, icy + r * 1.25, fill="#fff8e1", outline=OUT, width=2, tags=T + (itag,))
           self._shop_icon(name, icx, icy, r, T + (itag,))
           self.create_text(icx, cy0 + ch * 0.62, text=name, fill="#3b2410", font=(_fn.UI_FONT, 9, "bold"),
                            width=cw - 14, tags=T + (itag,))
           self.create_text(icx, cy0 + ch * 0.76, text=tag, fill="#7a5a35", font=(_fn.UI_FONT, 7, "bold"),
                            width=cw - 14, tags=T + (itag,))
           pill_w = min(cw * 0.5, 84)
           rrect(self, icx - pill_w / 2, cy1 - 25, icx + pill_w / 2, cy1 - 7, 8, fill=GOLD, outline=OUT, width=2, tags=T + (itag,))
           rrect(self, icx - pill_w / 2 + 3, cy1 - 23, icx + pill_w / 2 - 3, cy1 - 17, 4, fill="#fff0a8", outline="", tags=T + (itag,))
           self.create_text(icx, cy1 - 16, text="ASK", fill=OUT, font=(_fn.UI_FONT, 8, "bold"), tags=T + (itag,))
           self._shop_cards.append((cx0, cy0, cx1, cy1))
           self.tag_bind(itag, "<Enter>", lambda _e, g=glow, c=card: (self.itemconfig(g, fill="#ffffff", outline=ACCENT), self.itemconfig(c, outline=ACCENT), self.config(cursor="hand2")))
           self.tag_bind(itag, "<Leave>", lambda _e, g=glow, c=card, k=rc: (self.itemconfig(g, fill=k, outline=OUT), self.itemconfig(c, outline=ROW_EDGE), self.config(cursor="")))
           self.tag_bind(itag, "<Button-1>", lambda _e, nm=name, tg=tag: self._shop_pick(nm, tg))

       # bottom bar: Oscar's line + buttons
       by0, by1 = y1 - 46, y1 - 14
       rrect(self, x0 + 14, by0, x1 - 300, by1, 10, fill="#2b1a0c", outline=GOLD, width=2, tags=T)
       msg = f"Welcome, traveler! I see you're on '{lesson_title}'. Pick something off my shelf and ask me about it."
       self.create_text(x0 + 26, (by0 + by1) / 2, text=msg, anchor="w", fill=CREAM,
                        font=(_fn.UI_FONT, 8, "bold"), width=max(120, pw - 340), tags=T)
       bx = x1 - 16
       rrect(self, bx - 72, by0, bx, by1, 9, fill="#ba2d4a", outline=OUT, width=3, tags=T + ("shop_close",))
       rrect(self, bx - 68, by0 + 3, bx - 4, by0 + 11, 5, fill="#ef476f", outline="", tags=T + ("shop_close",))
       self.create_text(bx - 36, (by0 + by1) / 2 + 1, text="Close", fill="white", font=(_fn.UI_FONT, 9, "bold"), tags=T + ("shop_close",))
       rrect(self, bx - 196, by0, bx - 82, by1, 9, fill="#e0a800", outline=OUT, width=3, tags=T + ("shop_chat",))
       rrect(self, bx - 192, by0 + 3, bx - 86, by0 + 11, 5, fill="#ffe08a", outline="", tags=T + ("shop_chat",))
       self.create_text(bx - 139, (by0 + by1) / 2 + 1, text="Ask anything", fill=OUT, font=(_fn.UI_FONT, 9, "bold"), tags=T + ("shop_chat",))
       self.tag_bind("shop_close", "<Button-1>", lambda _e: self.close_cart_shelf())
       self.tag_bind("shop_chat", "<Button-1>", lambda _e: (self.close_cart_shelf(), self.open_oscar_chat()))
       self._shop_sparkle()

   def _shop_sparkle(self):
       if not self.cart_open:
           return
       cards = getattr(self, "_shop_cards", [])
       if cards:
           a, b, c, d = random.choice(cards)
           px, py = random.uniform(a + 6, c - 6), random.uniform(b + 6, d - 6)
           i = self.create_text(px, py, text=random.choice("✦✧"), fill="white",
                                font=("TkDefaultFont", random.randint(9, 14)), tags=("shop", "shop_fx"))
           self.tag_raise("shop")
           self.after(380, lambda i=i: self.delete(i))
       self._shop_fx_job = self.after(260, self._shop_sparkle)

   def _shop_pick(self, name, tag):
       if name == "THIS LESSON":
           info = self._lesson_info()
           label = info.get("title") or "Current lesson"
           self._select_cart_topic(label, "this lesson")
       else:
           self._select_cart_topic(name, tag)

   def update_oscar_idle(self):
       if not getattr(self, "oscar_tail_ids", None):
           return
       t = self.t
       ox, oy = self.ox, self.oy
       sw = math.sin(t * 0.07) * 5 + self.flick_val("oscar") * 0.5
       pts = [ox - 14, oy - 4, ox - 30, oy - 4 + sw * 0.3, ox - 36 - sw * 0.4, oy - 16, ox - 28 - sw, oy - 28 + sw * 0.6]
       for i in self.oscar_tail_ids:
           self.coords(i, *pts)
       off = math.sin(t * 0.09) * 0.8
       self.move("oscar_head", 0, off - self._osc_off)
       self._osc_off = off
       blink = (t % 170) < 5
       if blink != self._osc_blink:
           self._osc_blink = blink
           self.itemconfig("oscar_eye", state="hidden" if blink else "normal")
           self.itemconfig("oscar_eye_lid", state="normal" if blink else "hidden")


# ====================================================================================================
# ===== SECTION: extras.py
# ====================================================================================================
"""extras.py - Marites the gossip cat, parol lights, shooting stars, trophy banners and saving.

Mixed into GardenField (see place.py).
"""
import datetime
import math
import random

from sandbox_game import OUT, GOLD, CREAM, rrect, outlined

MARITES_LINES = [
    "Psst! Did you hear? Jiji secretly loves it when it rains bread.",
    "Ay naku! Alice's broom is overdue for inspection. Chika lang!",
    "Sis, tap me for a quiz. I promise the questions are juicy!",
    "Oscar charges extra for ginger cats. Just saying.",
    "Lily stared at one line of code for ten whole minutes. Tell no one.",
    "I know ALL the Python facts. Quiz me, if you dare!",
    "Hot tea: the fireflies only come out at night. Suspicious, right?",
    "Fresh from the bakery AND fresh gossip. Best deal in the garden.",
    "Did you know a for loop is basically a gossip chain? One after another!",
    "Charot! But seriously, try a quiz on your weakest topic.",
    "Ang dami kong tanong! Come, let me test that big brain.",
    "I heard the sun and the moon are not even speaking to each other.",
]
SIMBANG_GABI = [
    "Simbang Gabi season! Bibingka and puto bumbong after the quiz?",
    "Ay, the parol is glowing already. Christmas in the garden!",
]
TROPHY_COLORS = ["#ff595e", "#ffd166", "#80ed99", "#4cc9f0", "#c77dff"]




class ExtrasMixin:
    # ------------------------------------------------------------ setup
    def init_extras(self):
        self.marites_job = None
        self.marites_xy = (0, 0)
        self._mar_off = 0.0
        self._mar_fan = 0.0
        self.shoot = None
        self.bulbs = []
        self.parol_ids = []
        self.banner_queue = []
        self.banner_life = 0
        self._ach_busy = False
        self.quiz_active = False
        self.christmas = datetime.date.today().month in (12, 1)
        self._tick_errors = 0

    def reset_extras_scene(self):
        """Called by rebuild(): everything drawn was deleted, so forget the handles."""
        self.shoot = None
        self.bulbs = []
        self.parol_ids = []
        self.banner_life = 0
        self._mar_off = 0.0
        self._mar_fan = 0.0
        self.jump = 0
        self.lily_hop = 0
        self.jiji_off = 0.0
        self.lily_off = 0.0

    # ------------------------------------------------------------ Marites
    def draw_marites(self, mx, my):
        """Gossip cat standing next to the bakery."""
        self.marites_xy = (mx, my)
        T = ("marites",)
        fur, fur_dark, dress = "#aab4d4", "#6f7ba3", "#ff8fab"
        self.create_oval(mx - 20, my - 1, mx + 20, my + 8, fill="#193620", outline="", tags=T)
        # tail
        self.mar_tail = [self.create_line(mx - 12, my - 4, mx - 26, my - 14, mx - 30, my - 28, smooth=True,
                                          fill=fur_dark, width=8, capstyle="round", tags=T),
                         self.create_line(mx - 12, my - 4, mx - 26, my - 14, mx - 30, my - 28, smooth=True,
                                          fill=fur, width=4, capstyle="round", tags=T)]
        # floral duster dress
        self.create_polygon(mx - 12, my - 24, mx + 12, my - 24, mx + 17, my + 3, mx - 17, my + 3,
                            fill=dress, outline="#7a3b52", width=2, smooth=True, tags=T)
        for dx, dy in ((-8, -14), (4, -17), (9, -6), (-4, -4), (-11, -3)):
            self.create_oval(mx + dx - 2, my + dy - 2, mx + dx + 2, my + dy + 2, fill="#fff3f8",
                             outline="", tags=T)
        for sg in (-1, 1):
            self.create_oval(mx + sg * 9 - 4, my - 1, mx + sg * 9 + 4, my + 5, fill=fur,
                             outline=fur_dark, width=2, tags=T)
        # dress details: scalloped collar, waist sash with bow, hem trim, soft highlight
        self.create_arc(mx - 10, my - 27, mx + 10, my - 15, start=200, extent=140, style="chord",
                        fill="#fff3f8", outline="#7a3b52", width=1, tags=T)
        self.create_line(mx - 12, my - 10, mx + 12, my - 10, fill="#ff5d8f", width=3, tags=T)
        self.create_polygon(mx, my - 10, mx - 6, my - 14, mx - 6, my - 6, fill="#ff5d8f", outline="#7a3b52", width=1, tags=T)
        self.create_polygon(mx, my - 10, mx + 6, my - 14, mx + 6, my - 6, fill="#ff5d8f", outline="#7a3b52", width=1, tags=T)
        self.create_line(mx - 15, my + 1, mx + 15, my + 1, fill="#fff3f8", width=2, dash=(3, 2), tags=T)
        self.create_line(mx - 9, my - 21, mx - 12, my - 6, fill="#ffc2d6", width=2, tags=T)
        # hand fan (abaniko), animated
        fan = ("marites", "marites_fan")
        fx, fy = mx + 17, my - 16
        self.create_arc(fx - 12, fy - 12, fx + 12, fy + 12, start=20, extent=110, style="pieslice",
                        fill="#ffd166", outline=OUT, width=2, tags=fan)
        for a in (35, 65, 95, 125):
            self.create_line(fx, fy, fx + 12 * math.cos(math.radians(a)), fy - 12 * math.sin(math.radians(a)),
                             fill="#c9a227", width=1, tags=fan)
        self.create_line(fx, fy, fx - 3, fy + 8, fill="#7f4f24", width=3, capstyle="round", tags=fan)
        # neck + shoulder fluff so the head is physically attached to the dress
        self.create_polygon(mx - 9, my - 36, mx + 9, my - 36, mx + 11, my - 22, mx - 11, my - 22,
                            fill=fur, outline=fur_dark, width=1, smooth=True, tags=T)
        self.create_oval(mx - 11, my - 29, mx + 11, my - 20, fill=fur, outline="", tags=T)
        for sg in (-1, 1):
            self.create_polygon(mx + sg * 4, my - 26, mx + sg * 9, my - 24, mx + sg * 5, my - 21, fill="#e8ecf8",
                                outline="", tags=T)
        # head, headscarf, glasses
        head = T + ("marites_head",)
        self._draw_cat_head(mx, my - 40, 0.8, head, fur=fur, inner="#ffb3c6", eye="#7bdff2",
                            shade="#98a3c8", stripes=fur_dark)
        self.create_polygon(mx - 11, my - 47, mx + 11, my - 47, mx + 9, my - 52, mx - 9, my - 52,
                            fill="#ff5d8f", outline=OUT, width=1, tags=head)
        self.create_oval(mx + 8, my - 55, mx + 17, my - 48, fill="#ff5d8f", outline=OUT, width=1, tags=head)
        for sg in (-1, 1):
            self.create_oval(mx + sg * 4.4 - 4.2, my - 43, mx + sg * 4.4 + 4.2, my - 35, outline="#c2185b",
                             width=1, tags=head)
        self.create_line(mx - 0.4, my - 39, mx + 0.4, my - 39, fill="#c2185b", width=1, tags=head)
        self.move("marites_head", 0, 7)
        outlined(self, mx, my + 16, "Aling Marites", 8, "#ff9ecb", anchor="center", tags=T, thick=1)
        self.tag_bind("marites", "<Button-1>", self.marites_clicked)

    def marites_say(self, text, ms=6000):
        mx, my = self.marites_xy
        self.spark(mx - 14, my - 58, 2, 1.0)
        self._bubble_at("marites_bubble", "marites_job", mx, my - 72, text,
                        bg_fill="#fff0f6", fg_fill="#5a1f3d", ms=ms)

    def marites_clicked(self, _e=None):
        audio.sfx("chatter")
        self.meet("Marites")
        mx, my = self.marites_xy
        self.heart(mx, my - 56, 3)
        if self.quiz_active:
            self.marites_say("We're already mid-quiz, sis! Focus!")
        else:
            self.marites_say("Ooh, a customer! Quiz time!", ms=2500)
        if callable(self.on_open_quiz):
            if self.quiz_active:
                self.on_open_quiz()
            else:
                try:
                    self._jump_pose("marites", 20)                 # a little hop of excitement first,
                except Exception:
                    pass
                self.after(300, self.on_open_quiz)                  # then the window fades in

    def marites_gossip(self, force_personal=False):
        d = self.save.data
        today = datetime.date.today()
        pool = list(MARITES_LINES)
        if today.month == 12 and 16 <= today.day <= 24:
            pool += SIMBANG_GABI * 2
        personal = [
            f"Level {self.level} already?! Jiji is SO jealous. Don't tell him I said that.",
            f"{d['stats'].get('runs', 0)} spells cast so far. The cauldron is gossiping about you.",
        ]
        q = d["quiz"]
        if q["played"]:
            personal.append(f"Your best quiz score is {q['best_score']}. Can you beat it? Come, come!")
        if d["daily"]["streak"] > 1:
            personal.append(f"{d['daily']['streak']} days in a row! Ang sipag mo, ha.")
        pool += personal * (3 if force_personal else 1)
        self.marites_say(random.choice(pool))

    def update_marites_idle(self):
        if not self.find_withtag("marites_head"):
            return
        off = math.sin(self.t * 0.07) * 1.1
        self.move("marites_head", 0, off - self._mar_off)
        self._mar_off = off
        fan = math.sin(self.t * 0.22) * 2.2
        self.move("marites_fan", fan - self._mar_fan, 0)
        self._mar_fan = fan

    # ------------------------------------------------------------ Christmas
    def draw_bakery_decor(self, bx0, by0):
        """String lights along the bakery roof and a hanging parol (Filipino star lantern)."""
        if not self.christmas:
            return
        pts = [(bx0 - 7, by0 - 38), (bx0 + 34, by0 - 66), (bx0 + 75, by0 - 38)]
        self.create_line(*[c for p in pts for c in p], fill="#2d2d2d", width=1, smooth=False, tags=("decor",))
        for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
            for k in range(1, 5):
                t = k / 5
                x, y = xa + (xb - xa) * t, ya + (yb - ya) * t + 3
                self.bulbs.append(self.create_oval(x - 2.6, y - 2.6, x + 2.6, y + 2.6,
                                                   fill=TROPHY_COLORS[k % 5], outline=OUT, width=1,
                                                   tags=("decor", "bulb")))
        px, py = bx0 - 16, by0 - 26
        self.create_line(px, by0 - 56, px, py - 14, fill="#2d2d2d", width=1, tags=("decor",))
        outer, inner = [], []
        for k in range(10):
            ang = -math.pi / 2 + k * math.pi / 5
            r = 14 if k % 2 == 0 else 6
            outer += [px + r * math.cos(ang), py + r * math.sin(ang)]
            r2 = 8 if k % 2 == 0 else 3.5
            inner += [px + r2 * math.cos(ang), py + r2 * math.sin(ang)]
        self.parol_ids.append(self.create_polygon(outer, fill="#ef476f", outline=OUT, width=2, tags=("decor", "parol")))
        self.parol_ids.append(self.create_polygon(inner, fill="#ffd166", outline="", tags=("decor", "parol")))
        for dx in (-5, 0, 5):
            self.create_line(px + dx, py + 12, px + dx * 1.6, py + 24, fill="#ffd166", width=2, tags=("decor",))
        self.tag_bind("parol", "<Button-1>", lambda _e: (
            self.spark(px, py, 8), self.jiji_say("*blinks at the glow* A parol! Christmas is coming, meow.")))

    def update_decor(self, L):
        if not self.bulbs:
            return
        if self.t % 14 == 0:
            for i, b in enumerate(self.bulbs):
                self.itemconfig(b, fill=TROPHY_COLORS[(i + self.t // 14) % 5])
        if self.parol_ids and self.t % 20 == 0:
            flip = (self.t // 20) % 2 == 0
            self.itemconfig(self.parol_ids[0], fill="#ef476f" if flip else "#ffb703")
            self.itemconfig(self.parol_ids[1], fill="#ffd166" if flip else "#ffffff")

    # ------------------------------------------------------------ shooting stars
    def update_shooting_star(self, L):
        if self.shoot is None:
            if L < 0.45 and not self.quiz_active and random.random() < 0.0035:
                self.spawn_shooting_star()
            return
        s = self.shoot
        s["life"] -= 1
        s["x"] += s["vx"]
        s["y"] += s["vy"]
        for i in s["ids"]:
            self.move(i, s["vx"], s["vy"])
        if s["x"] > self.W + 60 or s["life"] <= 0:
            self.delete("shooter")
            self.shoot = None

    def spawn_shooting_star(self):
        audio.sfx("shooting", 0.5)
        x = random.randint(int(self.W * 0.04), int(self.W * 0.5))
        y = random.randint(16, max(30, int(self.H * 0.17)))
        vx, vy = random.uniform(3.0, 4.2), random.uniform(0.6, 1.5)
        T = ("shooter",)
        ids = [
            self.create_oval(x - 13, y - 13, x + 13, y + 13, fill="#fff3b0", outline="", stipple="gray25", tags=T),
            self.create_line(x - vx * 16, y - vy * 16, x, y, fill="#fff8d6", width=3, capstyle="round", tags=T),
            self.create_text(x, y, text="✦", fill="#ffffff", font=("TkDefaultFont", 15), tags=T),
        ]
        self.tag_raise("shooter")
        self.shoot = dict(x=x, y=y, vx=vx, vy=vy, ids=ids, life=int(self.W / vx) + 120)
        self.tag_bind("shooter", "<Button-1>", self.catch_star)

    def catch_star(self, _e=None):
        audio.sfx("star")
        if self.shoot is None:
            return
        x, y = self.shoot["x"], self.shoot["y"]
        self.delete("shooter")
        self.shoot = None
        self.spark(x, y, 12, 2.4)
        self.stat("stars_caught")
        self.gain("wish", "Wish", "#4cc9f0")
        self.jiji_say("*gasp* A shooting star! Quick, make a wish!")

    # ------------------------------------------------------------ trophies, daily, save
    def meet(self, who):
        self.save.meet(who)
        self.check_trophies()

    def stat(self, name, n=1):
        v = self.save.stat(name, n)
        self.check_trophies()
        return v

    def sync_save(self):
        d = self.save.data
        d["xp"], d["level"] = self.xp, self.level
        d["counts"] = dict(self.counts)
        self.save.dirty = True

    def check_trophies(self):
        if self._ach_busy:
            return
        self._ach_busy = True
        try:
            for _ in range(4):
                fresh = check_achievements(self.save)
                if not fresh:
                    break
                for aid, col, name, desc, xp, _p, _g in fresh:
                    self.banner_queue.append((name, desc, col))
                    if xp:
                        self.add_xp(xp, check=False)
        finally:
            self._ach_busy = False

    def update_banner(self):
        if self.banner_life > 0:
            self.banner_life -= 1
            if self.banner_life == 0:
                self.delete("banner")
            return
        if self.banner_queue:
            name, desc, col = self.banner_queue.pop(0)
            self.show_banner(name, desc, col)

    def show_banner(self, name, desc, col):
        audio.sfx("achieve")
        self.delete("banner")
        w = min(380, self.W - 24)
        x0 = (self.W - w) / 2
        y0 = 74 if self.is_phone() else 66
        T = ("banner",)
        rrect(self, x0 + 2, y0 + 3, x0 + w + 2, y0 + 55, 14, fill="#07110a", outline="", tags=T)
        rrect(self, x0, y0, x0 + w, y0 + 52, 14, fill="#2b1a0c", outline=GOLD, width=3, tags=T)
        self.create_oval(x0 + 10, y0 + 8, x0 + 46, y0 + 44, fill=col, outline=OUT, width=3, tags=T)
        self.create_text(x0 + 28, y0 + 26, text="★", fill="white", font=("TkDefaultFont", 16, "bold"), tags=T)
        self.create_text(x0 + 56, y0 + 12, text="TROPHY UNLOCKED", anchor="w", fill=GOLD,
                         font=(_fn.UI_FONT, 7, "bold"), tags=T)
        self.create_text(x0 + 56, y0 + 27, text=name, anchor="w", fill="white",
                         font=(_fn.UI_FONT, 11, "bold"), tags=T)
        self.create_text(x0 + 56, y0 + 43, text=desc, anchor="w", fill=CREAM, width=w - 66,
                         font=(_fn.UI_FONT, 7, "bold"), tags=T)
        self.tag_raise("banner")
        self.tag_bind("banner", "<Button-1>", lambda _e: self.on_open_trophies() if callable(self.on_open_trophies) else None)
        self.burst(self.W * 0.5, y0 + 20)
        self.banner_life = 190

    def daily_welcome(self):
        streak, new_day = self.save.daily_checkin()
        if new_day:
            bonus = 5 * min(streak, 7)
            self.add_xp(bonus)
            if streak > 1:
                self.jiji_say(f"*flicks tail* Day {streak} in a row! +{bonus} XP for showing up.")
            else:
                self.jiji_say("*flicks tail* Welcome back! Ready to run some code?")
            self.burst(self.W * 0.5, 75)
        else:
            self.jiji_say("*flicks tail* Hello! Ready to run some code?")
        self.check_trophies()
        if self.christmas and new_day:
            self.after(5200, lambda: self.marites_say(random.choice(SIMBANG_GABI), ms=6500))

    def konami(self):
        audio.sfx("konami")
        first = self.save.get("konami", 0) == 0
        self.save.stat("konami")
        self.add_xp(50 if first else 5)
        self.burst(self.W * 0.5, self.H * 0.45)
        self.jiji_say("*jumps high* Konami secret unlocked! +50 XP!" if first
                      else "*smirks* The secret code again? Only +5 XP this time.")

    def trigger_toggle_christmas(self):
        audio.sfx("xmas")
        self.christmas = not self.christmas
        self.delete("decor")
        self.bulbs, self.parol_ids = [], []
        if self.christmas and getattr(self, "_decor_anchor", None):
            self.draw_bakery_decor(*self._decor_anchor)
        self.jiji_say("*ears perk* Festive lights ON!" if self.christmas else "Lights off. Back to normal.")

    # ------------------------------------------------------------ ambient life
    def update_extras(self, L):
        self.update_banner()
        self.update_shooting_star(L)
        self.update_decor(L)
        self.update_elleir(L)
        self.update_marites_idle()
        self.update_hobbies()
        if self.t % 800 == 0:
            self.save.save()
        if L > 0.7 and self.t % 420 == 0 and len(self.butterflies) < 4:
            self.butterfly(random.randint(40, max(80, self.W - 40)),
                           random.randint(int(self.H * 0.40), max(int(self.H * 0.5), self.H - 30)))
        quiet = not self.find_withtag("jiji_bubble")
        if self.t % 5100 == 2500 and quiet and not self.quiz_active:
            self.jiji_say(random.choice(_fn.JIJI_LINES))
        if self.t % 2700 == 1350 and not self.quiz_active and not self.find_withtag("marites_bubble"):
            self.marites_gossip()


# ====================================================================================================
# ===== SECTION: elleir.py
# ====================================================================================================
"""elleir.py - Elleir the alien cat, the 1% invasion, the crystal world and the hero morph.

The 1% roll has five outcomes (see heroes.KINDS): green 50%, yellow 25%, red 12.5%, violet 6.25% radioactive
worlds, and 6.25% where Elleir takes one look at the super-powered cats and flees.
State: self.rad (bool), self.rad_kind, self.hero_set. The meltdown persists in save.data["boss"].
"""
import math
import sys
import tkinter as tk
import random

from sandbox_game import OUT, GOLD, CREAM, MINT, mix, rrect, outlined
from boss_game import HEROES, HERO_ORDER, KINDS, KIND_TIER, roll_kind

ALIEN = "#7CFC00"

CALM_QUIPS = [
    "Beep boop. Just an experiment. Nothing can go wrong. Probably.",
    "I am NOT an alien. I am a... space-cat. Totally different.",
    "Your Earth fish are very small. I approve.",
    "Do not touch the glowing button. I will know.",
    "Calibrating my reactor... it says 99% stable. Only 99!",
    "Python is a snake? On my planet it is a sandwich.",
]
CLICK_QUIPS = [
    "Hey! Reactor stability: 99%. Do not poke me.",
    "Stop it. My core is sensitive. ...Very sensitive.",
    "One more poke and something might go BOOM. (1% chance!)",
    "Meow. In alien. It means 'go away'.",
]
EVIL_QUIPS = [
    "Welcome to my reactor office. Bring a program. Bring ten.",
    "Hahaha! Your garden glows so beautifully now!",
    "Think you can out-code me? Press the Boss Battle button.",
    "The heroes are cute. The radiation is cuter.",
]
FRIEND_QUIPS = [
    "I am sorry about the crystals. Mostly.",
    "Your code beat my reactor. I respect that. A little.",
    "Want to see my experiment? It's safer now. 99%!",
]


def rad_color(kind):
    return KINDS.get(kind, KINDS["green"])["color"]


def halo(cv, x, y, rx, ry, col, bg, tags, steps=8, peak=0.55):
    """Soft glow made of solid concentric ovals blended from the background up to the glow colour.
    Canvas stipple only gives dotted 12/25/50% patterns; this gives a smooth gradient instead."""
    for i in range(steps):
        k = (i + 1) / steps
        f = 1.0 - 0.72 * (i / max(1, steps - 1))
        cv.create_oval(x - rx * f, y - ry * f, x + rx * f, y + ry * f,
                       fill=mix(bg, col, (k ** 1.7) * peak), outline="", state="disabled", tags=tags)



class _Veil:
    """A true translucent fade layer: a borderless click-through window with real alpha, laid over the canvas.
    Tk canvas stipple can only do 4 dither levels (that is what looked like jerky, dotted fades), so on Windows we use
    a layered window instead. Anywhere that can't do it (or if anything goes wrong) set() returns False and the
    caller falls back to the old stipple overlay."""

    def __init__(self, cv):
        self.cv = cv
        self.tl = None
        self.ok = sys.platform == "win32"
        self.col = None
        self.geo = None
        self.shown = False

    def _kill(self):
        try:
            if self.tl is not None:
                self.tl.destroy()
        except Exception:
            pass
        self.tl = None
        self.shown = False

    def hide(self):
        if self.tl is not None and self.shown:
            try:
                self.tl.withdraw()
            except Exception:
                self.ok = False
                self._kill()
            self.shown = False

    def set(self, color, alpha):
        if not self.ok:
            return False
        try:
            cv = self.cv
            top = cv.winfo_toplevel()
            if alpha <= 0.01 or not cv.winfo_viewable() or top.state() == "iconic":
                self.hide()
                return True
            alpha = max(0.0, min(0.98, alpha))
            if self.tl is None:
                tl = tk.Toplevel(cv)
                tl.withdraw()
                tl.overrideredirect(True)
                tl.attributes("-alpha", 0.0)
                tl.configure(bg=color)
                tl.update_idletasks()
                try:                                   # click-through: the game stays playable under the fade
                    import ctypes
                    u = ctypes.windll.user32
                    hwnd = u.GetParent(tl.winfo_id()) or tl.winfo_id()
                    st = u.GetWindowLongW(hwnd, -20)
                    u.SetWindowLongW(hwnd, -20, st | 0x80000 | 0x20 | 0x08000000)   # layered|transparent|noactivate
                except Exception:
                    pass
                self.tl = tl
                self.col = color
                self.geo = None
            tl = self.tl
            if color != self.col:
                tl.configure(bg=color)
                self.col = color
            geo = f"{cv.winfo_width()}x{cv.winfo_height()}+{cv.winfo_rootx()}+{cv.winfo_rooty()}"
            if geo != self.geo:
                tl.geometry(geo)
                self.geo = geo
            tl.attributes("-alpha", alpha)
            if not self.shown:
                tl.deiconify()
                self.shown = True
                if abs(float(tl.attributes("-alpha")) - alpha) > 0.06:   # alpha not honoured -> never risk an opaque cover
                    raise RuntimeError("no alpha")
            tl.lift()
            return True
        except Exception:
            self.ok = False
            self._kill()
            return False


class ElleirMixin:
    # ------------------------------------------------------------ setup
    def init_elleir(self):
        b = self.save.data.setdefault("boss", {})
        # a meltdown never survives a restart: the garden always starts calm (also clears old stuck saves)
        if b.get("crashed"):
            b["crashed"] = False
            self.save.dirty = True
        self.rad = False
        self.rad_kind = b.get("rad_kind", "green") if b.get("rad_kind") in KINDS else "green"
        if self.rad_kind == "leave":
            self.rad_kind = "green"
        self.hero_set = set(HERO_ORDER) if self.rad else set()
        self.elleir_xy = (0, 0)
        self._ell_off = 0.0
        self.elleir_job = None
        self.alice_job = None
        self.script = []
        self.script_t = 0
        self.shake = 0
        self._shk = 0
        self.morph_fx = []
        self.pond_box = None
        self.sun_ids = []
        self.on_open_boss = None
        self.on_boss_state = None
        self.ship = None
        self.blind_a = 0.0
        self.blind_target = 0.0
        self.blind_rate = 0.05
        self.ell_fly = 0
        self.ell_away = 0
        # cinematic layer
        self.dt = 1.0
        self.tf_q = []                # queued hero transformations
        self.tf_gen = None            # the running transformation cinematic
        self.tf_who = None
        self.morph_tier = 0
        self.arrive_kind = "green"
        self.ell_scared = False
        self._ell_xoff = 0.0
        self.init_hobbies()
        self._veil_blind = _Veil(self)
        self._veil_dim = _Veil(self)
        try:
            self.configure(confine=False)
        except tk.TclError:
            pass
        self.cj = {}                 # per-cat vertical jump offsets (px)
        self.jumps = []              # active hero jump-poses
        self.cine = dict(bar=0.0, bar_t=0.0, dim=0.0, dim_t=0.0, dimcol="#000000", spot=None, flash=[], title=None)
        self.elleir_here = self.rad     # he only exists in the garden after his ship lands

    def _friend(self):
        return self.save.data.get("boss", {}).get("defeated", 0) >= 1

    # ------------------------------------------------------------ drawing: Elleir
    def draw_elleir_garden(self):
        W, H = self.W, self.H
        ex, ey = int(W * 0.50), int(H * 0.47)
        self.elleir_xy = (ex, ey)
        if not self.elleir_here:
            return
        self._ell_off = 0.0
        glow = rad_color(self.rad_kind) if self.rad else "#39ff14"
        T = ("elleir",)
        self.create_oval(ex - 28, ey + 52, ex + 28, ey + 62, fill="#193620", outline="", tags=T)
        if self.rad:
            halo(self, ex, ey - 3, 62, 58, glow, mix("#1a1a1a", glow, 0.14), T, steps=9, peak=0.5)
        for sg in (-1, 1):
            self.create_line(ex + sg * 4, ey - 14, ex + sg * 16, ey - 48, fill="#2f7d32", width=3, tags=T)
            self.create_oval(ex + sg * 16 - 5, ey - 53, ex + sg * 16 + 5, ey - 43, fill=glow, outline=OUT,
                             width=2, tags=T + ("elleir_glow",))
        self.create_oval(ex - 34, ey + 8, ex + 34, ey + 34, fill="#6c757d", outline=OUT, width=3, tags=T)
        ti = KIND_TIER.get(self.rad_kind, 0) if self.rad else 0
        if ti:
            fur_c = mix(ALIEN, glow, 0.55 + 0.05 * ti)
            self._draw_cat_head(ex, ey - 8, 0.85, T, fur=fur_c, inner=mix(fur_c, "#ffffff", 0.45), eye="#000000",
                                shade=mix(fur_c, "#000000", 0.2), stripes=mix(fur_c, "#000000", 0.4))
        else:
            self._draw_cat_head(ex, ey - 8, 0.85, T, fur=ALIEN, inner="#d8ff9a", eye="#000000",
                                shade="#58c800", stripes="#3da000")
        for sg in (-1, 1):
            self.create_oval(ex + sg * 7 - 5, ey - 15, ex + sg * 7 + 5, ey - 3, fill="#050505", outline="", tags=T)
            if self.rad:
                self.create_oval(ex + sg * 7 - 2, ey - 11, ex + sg * 7 + 2, ey - 5, fill="#ff2b2b", outline="", tags=T)
            else:
                self.create_oval(ex + sg * 7 - 3, ey - 13, ex + sg * 7 - 1, ey - 10, fill="white", outline="", tags=T)
        self.create_oval(ex - 26, ey - 36, ex + 26, ey + 16, fill="#bde0fe", outline="#e8f4ff", width=2,
                         stipple="gray25", tags=T)
        self.create_oval(ex - 34, ey + 6, ex + 34, ey + 22, fill="#adb5bd", outline=OUT, width=3, tags=T)
        for k in range(5):
            lx2 = ex - 24 + k * 12
            self.create_oval(lx2 - 3, ey + 11, lx2 + 3, ey + 17, fill=glow if k % 2 else GOLD, outline=OUT,
                             width=1, tags=T + ("elleir_glow",))
        label = "Elleir" if not self.rad else f"Elleir - {KINDS.get(self.rad_kind, KINDS['green'])['tag']}"
        outlined(self, ex, ey + 42, label, 8, mix("#b6ff6a", glow, 0.6) if self.rad else "#b6ff6a", anchor="center", tags=T, thick=1)
        self.tag_bind("elleir", "<Button-1>", self.elleir_clicked)

    def elleir_say(self, text, ms=5200):
        audio.sfx("elleir_talk", 0.6, gap=0.6)
        self._cat_say("elleir", text, ms, bg="#eaffd0", fg="#123b0a")

    def _cat_pos(self, who):
        W = self.W
        if who == "jiji":
            return self.jx, self.jy - 66
        if who == "lily":
            return self.lx, self.ly - 56
        if who == "oscar":
            return self.ox, self.oy - 64
        if who == "marites":
            mx, my = self.marites_xy
            return mx, my - 62
        if who == "alice":
            if self.witch_x is not None:
                return max(40, self.witch_x), self.witch_y - 50
            return W * 0.4, 70
        ex, ey = self.elleir_xy
        return ex, ey - 56

    def _cat_say(self, who, text, ms=5200, bg="#fffdf5", fg="#102016"):
        cx, cy = self._cat_pos(who)
        self._bubble_at(f"{who}_bubble", f"{who}_job", cx, cy, text, bg_fill=bg, fg_fill=fg, ms=ms)

    # ------------------------------------------------------------ drawing: heroes
    def draw_all_heroes(self):
        for who in list(self.hero_set):
            if who != "alice":
                self.draw_hero(who)

    def draw_hero(self, who):
        col, sym = HEROES[who]["color"], HEROES[who]["sym"]
        if who == "jiji":
            head, hw, hh, torso, tw, tg, hg = (self.jx, self.jy - 41), 20, 17, (self.jx, self.jy - 10), 17, ("jiji",), ("jiji",)
        elif who == "lily":
            head, hw, hh, torso, tw, tg, hg = (self.lx, self.ly - 32), 16, 12, (self.lx, self.ly - 9), 13, ("lily",), ("lily",)
        elif who == "oscar":
            head, hw, hh, torso, tw = (self.ox - 2, self.oy - 37), 10, 9, (self.ox - 2, self.oy - 14), 11
            tg, hg = ("oscar",), ("oscar", "oscar_head")
        elif who == "marites":
            mx, my = self.marites_xy
            head, hw, hh, torso, tw = (mx, my - 33), 10, 9, (mx, my - 12), 12
            tg, hg = ("marites",), ("marites", "marites_head")
        else:
            return
        self._hero_overlay(col, sym, head, hw, hh, torso, tw, tg, hg)

    def _hero_overlay(self, col, sym, head, hw, hh, torso, tw, tg, hg):
        hx, hy = head
        tx, ty = torso
        for sg in (-1, 1):
            self.create_polygon(tx + sg * tw * 0.8, ty - tw * 0.9, tx + sg * tw * 1.9, ty - tw * 0.1,
                                tx + sg * tw * 1.5, ty + tw * 0.9, tx + sg * tw * 0.7, ty + tw * 0.3,
                                fill=col, outline=OUT, width=2, smooth=True, tags=tg)
        self.create_oval(tx - tw * 0.8, ty - tw * 0.8, tx + tw * 0.8, ty + tw * 0.7, fill=col, outline=OUT,
                         width=2, stipple="gray75", tags=tg)
        self.create_rectangle(tx - tw * 0.8, ty + tw * 0.15, tx + tw * 0.8, ty + tw * 0.35, fill=GOLD, outline=OUT,
                              width=1, tags=tg)
        self.create_text(tx, ty - tw * 0.25, text=sym, fill="white",
                         font=("TkDefaultFont", max(6, int(tw * 0.7)), "bold"), tags=tg)
        self.create_arc(hx - hw, hy - hh - 2, hx + hw, hy + hh, start=30, extent=120, style="chord", fill=col,
                        outline=OUT, width=2, stipple="gray75", tags=hg)
        self.create_polygon(hx - 3, hy - hh, hx, hy - hh - hw * 0.55, hx + 3, hy - hh, fill=col, outline=OUT,
                            width=1, tags=hg)
        self.create_polygon(hx - hw * 0.85, hy - hh * 0.55, hx + hw * 0.85, hy - hh * 0.55, hx + hw * 0.7, hy + hh * 0.15,
                            hx - hw * 0.7, hy + hh * 0.15, fill="#101820", outline=col, width=2, stipple="gray50",
                            tags=hg)

    def draw_alice_hero(self, x, y):
        h = HEROES["alice"]
        self._hero_overlay(h["color"], h["sym"], (x + 1, y - 17), 9, 8, (x, y), 8, ("witch",), ("witch",))

    # ------------------------------------------------------------ radioactive crystal world
    def draw_tower(self, tx, ty, i):
        """A radioactive crystal cluster instead of a tree."""
        c = rad_color(self.rad_kind)
        tt = ("crystal", f"tree{i}")
        ct = ("crystal", f"tree{i}", f"canopy{i}")
        halo(self, tx, ty - 10, 34, 32, c, mix("#202020", c, 0.12), tt, steps=6, peak=0.45)
        self.create_oval(tx - 24, ty + 10, tx + 24, ty + 22, fill="#111111", outline="", tags=tt)
        # (cx, base y, half-width, height, tilt)
        for cx, by, hw, ht, tilt in ((tx - 15, ty + 14, 7, 30, -5), (tx + 16, ty + 14, 8, 38, 6),
                                     (tx, ty + 15, 10, 58, 0)):
            tags = ct if ht > 50 else tt
            top = (cx + tilt, by - ht)
            self.create_polygon(cx - hw, by, cx - hw + 1, by - ht * 0.72, top[0], top[1], cx + hw - 1, by - ht * 0.72,
                                cx + hw, by, fill=c, outline=OUT, width=2, tags=tags + ("crystal_a",))
            # lit facet + dark facet
            self.create_polygon(top[0], top[1], cx + hw - 1, by - ht * 0.72, cx + hw, by, cx + 1, by,
                                fill=c, outline="", tags=tags + ("crystal_dark",))
            self.create_polygon(cx - hw + 1, by - ht * 0.72, top[0], top[1], cx - 1, by - ht * 0.6,
                                fill="#ffffff", outline="", stipple="gray50", tags=tags + ("crystal_b",))
        self.create_text(tx, ty - 6, text="☢", fill=OUT, font=("TkDefaultFont", 9, "bold"), tags=tt)

    def draw_rad_ground(self, rnd, sky_h):
        W, H = self.W, self.H
        for _ in range(16):
            x = rnd.randint(20, W - 20)
            y = rnd.randint(sky_h + 24, H - 12)
            pts = [x, y]
            for _s in range(4):
                x += rnd.randint(-16, 16)
                y += rnd.randint(2, 12)
                pts += [x, y]
            self.create_line(pts, fill="#0d0d0d", width=2)
            self.create_line(pts, width=1, tags=("rad_glow",))
        for _ in range(7):
            x = rnd.randint(30, W - 30)
            y = rnd.randint(sky_h + 40, H - 14)
            self.create_oval(x - 14, y - 5, x + 14, y + 5, outline="#111111", width=2, tags=("rad_glow",))
        for _ in range(10):
            x = rnd.randint(30, W - 30)
            y = rnd.randint(sky_h + 36, H - 16)
            self.create_line(x, y, x, y - 9, fill="#1c1812", width=3)
            self.create_line(x, y - 5, x + 5, y - 10, fill="#1c1812", width=2)

    def rad_palette(self):
        c = rad_color(self.rad_kind)
        pulse = 0.5 + 0.5 * math.sin(self.t * 0.12)
        sky = mix("#0c0c0c", c, 0.26 + 0.08 * math.sin(self.t * 0.03))
        self.config(bg=sky)
        self.itemconfig("sky", fill=sky)
        pal = dict(hill=mix("#1b1b1b", c, 0.16), meadow=mix("#202020", c, 0.12), meadow_alt=mix("#181818", c, 0.10),
                   path=mix("#2a2a2a", c, 0.10), path_edge="#101010", tree="#444444", tree_hi="#555555",
                   cloud=mix("#555555", c, 0.35), water=mix("#000000", c, 0.72), wave=mix("#ffffff", c, 0.35),
                   sail=mix("#ffffff", c, 0.5), win_glow=c)
        for k, v in pal.items():
            self.itemconfig(k, fill=v)
        for k in ("star", "firefly"):
            self.itemconfig(k, state="hidden")
        self.stars_vis = False
        self.flies_vis = False
        self.itemconfig("sunglow", fill=mix(sky, c, 0.45))
        self.itemconfig("rad_glow", fill=mix(mix("#000000", c, 0.4), c, pulse))
        self.itemconfig("crystal_a", fill=mix(mix("#000000", c, 0.55), c, 0.4 + 0.5 * pulse))
        self.itemconfig("crystal_dark", fill=mix("#000000", c, 0.3 + 0.1 * pulse))
        for n, sid in enumerate(self.sun_ids):
            self.itemconfig(sid, fill=c if n == len(self.sun_ids) - 1 else mix("#000000", c, 0.7))

    # ------------------------------------------------------------ interaction
    def elleir_clicked(self, _e=None):
        ex, ey = self.elleir_xy
        self.spark(ex, ey - 20, 6)
        if self.script or self.ell_fly:
            return
        self.elleir_say(random.choice(EVIL_QUIPS if self.rad else CLICK_QUIPS))

    def summon_elleir(self):
        """Button: call his mothership on purpose. Starts the invasion with the normal outcome odds."""
        if self.script or self.ell_fly or self.ship or self.elleir_here:
            return
        audio.sfx("summon")
        self.start_crash()

    def _experiment(self):
        ex, ey = self.elleir_xy
        for _ in range(3):
            self.spark(ex + random.randint(-30, 30), ey + random.randint(-20, 20), 3)
        if random.random() < 0.01:          # the 1% chance
            self.start_crash()
            return
        pool = FRIEND_QUIPS + CALM_QUIPS if self._friend() else CALM_QUIPS
        self.elleir_say(random.choice(pool))

    # ------------------------------------------------------------ cinematic helpers
    def _bars(self, on):
        self.cine["bar_t"] = 1.0 if on else 0.0

    def _dim(self, amount, col="#000000"):
        self.cine["dim_t"] = amount
        self.cine["dimcol"] = col

    def _title(self, big, small="", col="#ffffff", ticks=110):
        self.cine["title"] = dict(big=big, small=small, col=col, age=0, life=ticks)

    def _spot(self, who, col, ticks=70):
        cx, cy = self._cat_pos(who)
        self.cine["spot"] = dict(x=cx, y=cy + 52, col=col, age=0, life=ticks)

    def _jump_pose(self, who, h=34):
        tag = {"jiji": "jiji", "lily": "lily", "oscar": "oscar", "marites": "marites"}.get(who)
        if tag:
            self.jumps.append(dict(who=who, tag=tag, age=0, dur=34, h=h, last=0.0))

    def _draw_cine(self):
        c = self.cine
        W, H = self.W, self.H
        # ease the sliders
        for k in ("bar", "dim"):
            tgt = c[k + "_t"]
            c[k] += (tgt - c[k]) * 0.08
            if abs(tgt - c[k]) < 0.004:
                c[k] = tgt
        self.delete("cine")                      # small dynamic pieces only (spot, title); big overlays persist below
        # dim / mood tint: one persistent full-screen item, restyled only when it changes (stipple fills are costly)
        d = c["dim"]
        if self._veil_dim.set(c["dimcol"], d * 1.25 if d > 0.03 else 0.0):
            if self.find_withtag("cine_dim"):
                self.delete("cine_dim")
        elif d > 0.03:
            st = "gray12" if d < 0.2 else "gray25" if d < 0.4 else "gray50" if d < 0.7 else "gray75"
            key = (st, c["dimcol"], W, H)
            if not self.find_withtag("cine_dim"):
                self.create_rectangle(-5, -5, W + 5, H + 5, fill=c["dimcol"], outline="", stipple=st,
                                      state="disabled", tags=("cine_dim",))
                self._dimkey = key
            elif key != getattr(self, "_dimkey", None):
                self.itemconfig("cine_dim", fill=c["dimcol"], stipple=st)
                self.coords("cine_dim", -5, -5, W + 5, H + 5)
                self._dimkey = key
            self.tag_raise("cine_dim")
        elif self.find_withtag("cine_dim"):
            self.delete("cine_dim")
        # light-beam spotlight on a hero while they transform
        s = c["spot"]
        if s:
            s["age"] += 1
            a = s["age"]
            if a > s["life"]:
                c["spot"] = None
            else:
                k = min(1.0, a / 12) * min(1.0, (s["life"] - a) / 14)
                half = 14 + 34 * k
                x, y = s["x"], s["y"]
                self.create_polygon(x - 6, -5, x + 6, -5, x + half, y, x - half, y, fill=mix(s["col"], "#ffffff", 0.7),
                                    outline="", stipple="gray12", state="disabled", tags=("cine",))
                self.create_oval(x - half * 1.3, y - 10, x + half * 1.3, y + 10, fill=s["col"], outline="",
                                 stipple="gray25", state="disabled", tags=("cine",))
                self.create_oval(x - half * 0.8, y - 6, x + half * 0.8, y + 6, fill="#ffffff", outline="",
                                 stipple="gray25", state="disabled", tags=("cine",))
        # letterbox bars (persistent items, only resized while they slide)
        if c["bar"] > 0.02:
            bh = round(H * 0.065 * c["bar"])
            if not self.find_withtag("cine_bar"):
                for nm in ("cine_bar", "cine_bar_b"):
                    self.create_rectangle(0, 0, 1, 1, fill="#000000", outline="", state="disabled", tags=("cine_bar", nm))
            if bh != getattr(self, "_barh", None):
                self.coords("cine_bar", 0, 0, 0, 0)
                top, bot = self.find_withtag("cine_bar")[:2]
                self.coords(top, -5, -5, W + 5, bh)
                self.coords(bot, -5, H - bh, W + 5, H + 5)
                self._barh = bh
            self.tag_raise("cine_bar")
        elif self.find_withtag("cine_bar"):
            self.delete("cine_bar")
            self._barh = None
        # lower-third title card, slides in from the left and fades out to the right
        t = c["title"]
        if t:
            t["age"] += 1
            a, life = t["age"], t["life"]
            if a > life:
                c["title"] = None
            else:
                x_in = min(1.0, a / 16)
                x_in = 1 - (1 - x_in) ** 3
                x_out = max(0.0, (a - (life - 14)) / 14)
                ox = -(1 - x_in) * 420 + x_out * 520
                bw = max(260, 17 * max(len(t["big"]), len(t["small"]) * 0.65) + 50)
                bw = min(bw, W - 60)
                y = H * 0.80
                x0 = 28 + ox
                self.create_polygon(x0, y - 4, x0 + bw, y - 4, x0 + bw - 18, y + 46, x0 - 10, y + 46,
                                    fill="#05060c", outline="", state="disabled", tags=("cine",))
                self.create_rectangle(x0 - 8, y - 4, x0, y + 46, fill=t["col"], outline="", state="disabled", tags=("cine",))
                self.create_text(x0 + 14, y + 14, text=t["big"], anchor="w", fill=t["col"],
                                 font=(_fn.UI_FONT, 17, "bold"), state="disabled", tags=("cine",))
                if t["small"]:
                    self.create_text(x0 + 16, y + 34, text=t["small"], anchor="w", fill="#e8e8f2",
                                     font=(_fn.UI_FONT, 9, "bold"), state="disabled", tags=("cine",))
        # hero jump-poses: arc up, hang, land with a stomp
        for j in list(self.jumps):
            j["age"] += 1
            u = j["age"] / j["dur"]
            if u >= 1.0:
                off = 0.0
                self.jumps.remove(j)
                self.spark(*self._cat_pos(j["who"]), 6, 1.5)
                self.set_shake_small()
            else:
                off = -j["h"] * 4 * u * (1 - u)
            self.move(j["tag"], 0, off - j["last"])
            j["last"] = off
            self.cj[j["who"]] = off
        # keep bubbles above the dim/bars so dialogue stays readable
        for who in ("jiji", "lily", "oscar", "marites", "alice", "elleir"):
            if self.find_withtag(f"{who}_bubble"):
                self.tag_raise(f"{who}_bubble")
        if self.find_withtag("morphtxt_x") or True:
            self.tag_raise("morphfx")

    def _shake_view(self, tx, ty):
        try:
            tx, ty = int(round(tx)), int(round(ty))
            cx, cy = int(round(self.canvasx(0))), int(round(self.canvasy(0)))
            self.scan_mark(0, 0)
            self.scan_dragto(cx - tx, cy - ty, gain=1)
            self._shk = 1 if (tx or ty) else 0
        except tk.TclError:
            self._shk = 0

    def set_shake_small(self):
        self.shake = max(self.shake, 5)

    # ------------------------------------------------------------ the invasion
    def _begin_script(self, S):
        self.script = S
        self.script_t = 0
        self._bars(True)

    def start_crash(self, kind=None):
        """kind: 'green'|'yellow'|'red'|'violet'|'leave' or None for the real 1% odds."""
        if self.rad or self.script or self.ell_fly or self.elleir_here:
            return
        kind = kind if kind in KINDS else roll_kind()
        if kind == "leave":
            self._leave_script()
            return
        info = KINDS[kind]
        self.rad_kind = kind
        self.stat("seen_" + kind)
        self.arrive_kind = kind
        self.morph_tier = KIND_TIER.get(kind, 0)
        self.tf_q, self.tf_gen = [], None
        dk1 = mix("#000000", info["color"], 0.16)
        dk2 = mix("#000000", info["color"], 0.26)
        audio.sfx("rumble", 0.6)
        S = []
        at = lambda tick, fn: S.append((tick, fn))
        at(0, lambda: (self._cat_say("oscar", "Huh? What's that rumbling in the sky?", 3500), self._dim(0.2, dk1)))
        at(8, lambda: self._title("UNIDENTIFIED OBJECT", "Something is falling from the sky...", "#ff6b6b", 120))
        at(20, lambda: self._spawn_ship())
        at(60, lambda: self._dim(0.33, dk2))
        at(70, lambda: self._cat_say("jiji", "What is THAT?! A spaceship?!", 3000))
        at(105, lambda: self._cat_say("lily", "It's coming right at us!!", 3000))
        at(138, lambda: self._cat_say("oscar", "EVERYBODY DUCK!", 2500))
        at(168, self._do_meltdown)                       # hidden behind the white-out
        at(182, lambda: (self._blind(0.0, 0.011), self._dim(0.0)))   # long, soft fade back to the new world
        at(275, lambda: self._title("ELLEIR", "Overlord of Planet Zorg  -  " + info["name"] + " radiation  -  " + info["tag"] + "  (" + str(info["levels"]) + " floors)", rad_color(kind), 150))
        at(255, lambda: audio.sfx("alien_laugh"))
        at(260, lambda: self.elleir_say(
            f"Ahahaha! I am Elleir of Planet Zorg. This garden is MINE now. Radiation: {info['name'].upper()} - {info['tag']}! {info['levels']} floors of pain!", 6500))
        at(380, lambda: self._cat_say("jiji", "An ALIEN?! He was an alien the whole time?!", 5000))
        at(480, lambda: self._cat_say("lily", "The trees... they turned into glowing crystals!", 5000))
        at(580, lambda: self._cat_say("marites", "Sis, this is NOT gossip. This is an INVASION!", 5000))
        at(680, lambda: self._cat_say("oscar", "He rules by machines. Only clever code can stop him!", 5200))
        at(790, lambda: self._cat_say("alice", "Then we need power. Everyone, transform with me!", 4500))
        at(880, lambda: self._dim(0.3, "#000014"))
        for n, who in enumerate(HERO_ORDER):
            at(900 + n * 130, lambda w=who: self._morph(w))
        at(1580, lambda: self._dim(0.0))
        at(1590, lambda: self.elleir_say("Hero cats?! Cute. Come to my Reactor Office, if you dare!", 6000))
        at(1660, lambda: (self._crash_done(), self._bars(False)))
        self._begin_script(S)

    def _leave_script(self):
        self.arrive_kind = "leave"
        self.morph_tier = KIND_TIER.get("leave", 2)
        self.tf_q, self.tf_gen = [], None
        S = []
        at = lambda tick, fn: S.append((tick, fn))
        at(0, lambda: (self._cat_say("oscar", "Huh? What's that rumbling in the sky?", 3500), self._dim(0.2, "#10101a")))
        at(8, lambda: self._title("UNIDENTIFIED OBJECT", "Something is landing...", "#9ad1ff", 120))
        at(20, lambda: self._spawn_ship(self._ship_lands_elleir))
        at(70, lambda: self._cat_say("jiji", "A spaceship?! It's landing!", 3000))
        at(158, lambda: (self._blind(0.0, 0.016), self._dim(0.0)))
        at(200, lambda: self.elleir_say("Heh heh heh. Surprise! I am an ALIEN. This garden is MINE!", 5000))
        at(210, lambda: setattr(self, "shake", 20))
        at(310, lambda: self._cat_say("jiji", "WHAT?! An alien?!", 3000))
        at(390, lambda: self._cat_say("lily", "Stay calm everyone! We can do this together.", 4000))
        at(490, lambda: self._cat_say("alice", "Hero power... ACTIVATE!", 3000))
        at(545, lambda: self._dim(0.3, "#000014"))
        for n, who in enumerate(HERO_ORDER):
            at(560 + n * 130, lambda w=who: self._morph(w))
        at(1230, lambda: self._dim(0.0))
        at(1260, lambda: (self.elleir_say("...Wait. Those cats are SUPER-POWERED. That was not in my plan.", 5000),
                          setattr(self, "ell_scared", True)))
        at(1380, lambda: self.elleir_say("Nope. Nope nope nope. I'm leaving!", 3000))
        at(1460, lambda: (setattr(self, "ell_fly", 60), setattr(self, "ell_scared", False)))
        at(1540, lambda: self._cat_say("jiji", "Ha! He ran away! Nobody beats the Rangers!", 5000))
        at(1600, lambda: self._cat_say("marites", "Sis, I'm telling EVERYONE about this!", 4500))
        at(1730, lambda: (self._leave_done(), self._bars(False)))
        self._begin_script(S)

    def _ship_lands_elleir(self):
        self.ship = None
        self.delete("ship")
        self.elleir_here = True
        self.draw_elleir_garden()
        self.burst(self.W * 0.5, self.H * 0.5)

    def _leave_done(self):
        self.hero_set = set()
        self._blind(1.0, 0.1)
        self.after(500, lambda: (self.rebuild(self.W, self.H, force=True), self._blind(0.0, 0.05)))
        self.add_xp(50)
        self.stat("scared_elleir")
        self.after(900, self.check_trophies)
        self.after(1200, lambda: self.show_banner("Elleir fled!", "The Rangers were too powerful. +50 XP", "#ffffff"))

    def _blind(self, target, rate):
        if target >= 1.0 and self.blind_target < 1.0:
            audio.sfx("boom")
        self.blind_target, self.blind_rate = target, rate

    def _spawn_ship(self, on_land=None):
        audio.sfx("ship_fall")
        kcol = KINDS.get(self.arrive_kind, KINDS["green"])["color"]
        fl1 = "#ff6a00" if self.arrive_kind == "green" else mix("#ff6a00", kcol, 0.75)
        fl2 = "#ffe066" if self.arrive_kind == "green" else mix("#ffe066", kcol, 0.45)
        W, H = self.W, self.H
        x0, y0 = W * 0.98, -70.0
        x1, y1 = W * 0.56, H * 0.60
        steps = 125
        self.ship = dict(x=x0, y=y0, vx=(x1 - x0) / steps, vy=(y1 - y0) / steps, n=steps, steps=steps, on_land=on_land, landed=False)
        x, y = x0, y0
        T = ("ship",)
        self.create_polygon(x + 30, y - 6, x + 150, y - 100, x + 80, y - 12, x + 140, y - 30, x + 50, y + 8,
                            fill=fl1, outline="", tags=T)
        self.create_polygon(x + 30, y - 4, x + 100, y - 60, x + 60, y - 6, x + 40, y + 4,
                            fill=fl2, outline="", tags=T)
        self.create_oval(x - 52, y - 12, x + 52, y + 22, fill="#8d99ae", outline=OUT, width=3, tags=T)
        self.create_oval(x - 26, y - 34, x + 26, y + 4, fill="#bde0fe", outline=OUT, width=2, tags=T)
        self.create_oval(x - 52, y - 6, x + 52, y + 8, fill="#adb5bd", outline=OUT, width=3, tags=T)
        for k in range(7):
            self.create_oval(x - 42 + k * 14 - 3, y - 2, x - 42 + k * 14 + 3, y + 4,
                             fill="#ff3b3b" if k % 2 else GOLD, outline=OUT, width=1, tags=T)
        self.create_text(x, y - 14, text="☢", fill="#4d1d1d", font=("TkDefaultFont", 12, "bold"), tags=T)

    def _set_shake(self, n):
        self.shake = n

    def _do_meltdown(self):
        self.rad = True
        self.ship = None
        self.elleir_here = True
        self.rebuild(self.W, self.H, force=True)
        self.burst(self.W * 0.5, self.H * 0.4)

    # ------------------------------------------------------------ hero transformation cinematics
    # Every hero has an OWN power-ranger style sequence (charge-up -> signature effect -> suit-on flash -> pose).
    TF_LEN = 118          # frames per transformation
    TF_SUIT = 58          # the frame where the suit appears

    def _morph(self, who):
        """Queue a cinematic transformation (they are spaced out by the invasion script, the queue is just a safety net)."""
        self.tf_q.append(who)
        if self.tf_gen is None:
            self._tf_next()

    def _tf_next(self):
        if not self.tf_q:
            self.tf_gen = None
            self.delete("tf")
            return
        self.tf_who = self.tf_q.pop(0)
        self.tf_gen = self._tf_run(self.tf_who)

    def _tf_center(self, who):
        cx, cy = self._cat_pos(who)
        return cx, cy + 42

    def _tf_run(self, who):
        col = HEROES[who]["color"]
        tier = getattr(self, "morph_tier", 0)
        tr = 1.0 + 0.4 * tier
        fn = dict(jiji=self._tf_jiji, lily=self._tf_lily, oscar=self._tf_oscar,
                  marites=self._tf_marites, alice=self._tf_alice)[who]
        if who == "alice" and self.witch_x is not None:      # she stops flying and hovers for her transformation
            self.delete("witch")
            self.delete("witch_fx")
            self.witch_x = None
            self.wt = None
        audio.sfx("riser", 0.8)
        self._dim(0.38, mix("#000010", col, 0.22))
        self._spot(who, col, self.TF_LEN - 6)
        for a in range(self.TF_LEN):
            self.delete("tf")
            x, y = self._tf_center(who)
            if a == self.TF_SUIT:
                self._tf_suit(who, tier)
            fn(x, y, a, col, tr)
            yield
        self.delete("tf")
        self._dim(0.3, "#000014")

    def _tf_suit(self, who, tier):
        """The moment the suit snaps on: flash, shake, title card, jump pose, catch phrase."""
        audio.sfx("morph")
        self.stat("morphs")
        if tier >= 2:
            audio.sfx("boom", 0.5)
        h = HEROES[who]
        col = h["color"]
        if who == "alice":
            x = self.witch_x if self.witch_x is not None else int(self.W * 0.42)
            self.hero_set.add("alice")
            self.delete("witch")
            self.witch_x = None
            self.send_witch(start_x=int(x))
        else:
            self.hero_set.add(who)
            self.draw_hero(who)
        self._jump_pose(who)
        self._title(h["role"].upper(), f"{h['name'] if 'name' in h else who.title()}  -  {h['power']}", col, 70)
        self.blind_a = max(self.blind_a, 0.55 + 0.1 * tier)       # quick white flash that melts away
        self._blind(0.0, 0.07)
        self.shake = max(self.shake, 8 + 4 * tier)
        self.burst(*self._cat_pos_xy_for_burst())
        cx, cy = self._cat_pos(who)
        cy += 40
        self.morph_fx.append(dict(x=cx, y=cy, col=col, age=0))
        tag = f"morphtxt_{who}"
        outlined(self, cx, cy - 92, "MORPH!", 14, col, anchor="center", tags=(tag,), thick=2)
        self.after(1100, lambda: self.delete(tag))
        atag = f"ability_{who}"
        self.delete(atag)
        lx, ly = cx, cy + 62
        self.create_polygon(lx - 62, ly - 11, lx + 62, ly - 11, lx + 68, ly + 11, lx - 68, ly + 11, fill=col,
                            outline=OUT, width=2, tags=(atag,))
        self.create_text(lx, ly - 1, text=h["power"].upper(), fill="white", font=(_fn.UI_FONT, 8, "bold"), tags=(atag,))
        self.create_text(lx, ly + 22, text=h["role"], fill=col, font=(_fn.UI_FONT, 8, "bold"), tags=(atag,))
        self.after(7000, lambda: self.delete(atag))
        self.spark(cx, cy - 20, 14 + 4 * tier, 2.5)
        self._cat_say(who, f"{h['sym']} {h['catch']}", 2600, bg=mix("#ffffff", col, 0.3))

    # ---- little drawing helpers (everything lands on the "tf" tag, cleared every frame)
    def _tf_star(self, x, y, r, col, spin=0.0, pts=4):
        ps = []
        for i in range(pts * 2):
            rr = r if i % 2 == 0 else r * 0.28
            an = spin + i * math.pi / pts
            ps += [x + rr * math.cos(an), y + rr * math.sin(an)]
        self.create_polygon(ps, fill=col, outline="", tags=("tf",))

    def _tf_heart(self, x, y, s, fill="", outline="", width=1, stipple=""):
        pts = []
        for i in range(24):
            th = i * 6.2832 / 24
            pts += [x + 16 * math.sin(th) ** 3 * s / 16.0,
                    y - (13 * math.cos(th) - 5 * math.cos(2 * th) - 2 * math.cos(3 * th) - math.cos(4 * th)) * s / 16.0]
        kw = dict(fill=fill, outline=outline, width=width, tags=("tf",))
        if stipple:
            kw["stipple"] = stipple
        self.create_polygon(pts, smooth=True, **kw)

    def _tf_bolt(self, x0, y0, x1, y1, col, w=3, seg=6, jit=14):
        pts = [x0, y0]
        for i in range(1, seg):
            u = i / float(seg)
            pts += [x0 + (x1 - x0) * u + random.uniform(-jit, jit), y0 + (y1 - y0) * u + random.uniform(-jit * 0.5, jit * 0.5)]
        pts += [x1, y1]
        self.create_line(pts, fill=col, width=w + 3, tags=("tf",))
        self.create_line(pts, fill="#ffffff", width=max(1, w - 1), tags=("tf",))

    def _tf_gear(self, x, y, r, rot, col):
        pts = []
        for i in range(16):
            rr = r if (i // 2) % 2 == 0 else r * 0.74
            an = rot + i * math.pi / 8
            pts += [x + rr * math.cos(an), y + rr * math.sin(an)]
        self.create_polygon(pts, fill=col, outline=OUT, width=2, tags=("tf",))
        self.create_oval(x - r * 0.32, y - r * 0.32, x + r * 0.32, y + r * 0.32, fill="#101820", outline=OUT, width=1, tags=("tf",))

    def _tf_flame(self, x, y, h, w, c1, c2):
        self.create_polygon(x - w, y, x - w * 0.5, y - h * 0.55, x, y - h, x + w * 0.5, y - h * 0.55, x + w, y,
                            smooth=True, fill=c1, outline="", tags=("tf",))
        self.create_polygon(x - w * 0.5, y, x, y - h * 0.65, x + w * 0.5, y, smooth=True, fill=c2, outline="", tags=("tf",))

    def _tf_ring(self, x, y, r, col, w=2, flat=0.38):
        self.create_oval(x - r, y - r * flat, x + r, y + r * flat, outline=col, width=w, tags=("tf",))

    # ---- JIJI / Red Ranger: shadow clones, slashes and a pillar of fire
    def _tf_jiji(self, x, y, a, col, tr):
        dark = "#16080c"
        T = ("tf",)
        if a < 58:
            k = min(1.0, a / 24.0)
            self.create_oval(x - 70 * k, y + 34 - 14 * k, x + 70 * k, y + 34 + 14 * k, fill=dark, outline=col, width=2, tags=T)
            for i in range(int((2 + a // 6) * tr)):
                u = ((a * 0.03) + i * 0.37) % 1.0
                self._tf_flame(x + math.sin(i * 2.7) * (26 + 22 * u), y + 34 - u * 80, 7 + 6 * (1 - u), 3 + 3 * (1 - u), col, "#ffe066")
        if 14 <= a < 50:                                      # three shadow clones dash through him, slashing
            for c in range(3):
                u = (a - 14 - c * 7) / 20.0
                if 0 <= u <= 1:
                    d = 1 if c % 2 == 0 else -1
                    cx, cy = x + d * (-95 + 190 * u), y - 8 + (c - 1) * 24
                    for tt in range(4):
                        tx = cx - d * tt * 15
                        self.create_oval(tx - 11, cy - 11, tx + 11, cy + 10, fill=mix(col, "#000000", 0.62 + 0.09 * tt), outline="", tags=T)
                    self.create_oval(cx - 12, cy - 12, cx + 12, cy + 10, fill="#0a0a12", outline=col, width=2, tags=T)
                    for sg in (-1, 1):
                        self.create_polygon(cx + sg * 10, cy - 6, cx + sg * 9, cy - 19, cx + sg * 2, cy - 11, fill="#0a0a12", outline=col, tags=T)
                    self.create_oval(cx - 6, cy - 3, cx - 2, cy + 1, fill=col, outline="", tags=T)
                    self.create_oval(cx + 2, cy - 3, cx + 6, cy + 1, fill=col, outline="", tags=T)
                    if 0.35 < u < 0.75:
                        self.create_line(x - 44 * d, y - 40 + c * 8, x + 44 * d, y + 28 - c * 6, fill=col, width=9, tags=T)
                        self.create_line(x - 44 * d, y - 40 + c * 8, x + 44 * d, y + 28 - c * 6, fill="#ffffff", width=3, tags=T)
        if 44 <= a < 58:                                      # embers spiral in
            for i in range(int(12 * tr)):
                an = a * 0.4 + i * 0.52
                rad = (58 - a) * 5.5 + (i % 4) * 6
                self.create_oval(x + rad * math.cos(an) - 3, y + rad * math.sin(an) * 0.7 - 3,
                                 x + rad * math.cos(an) + 3, y + rad * math.sin(an) * 0.7 + 3, fill=col, outline="", tags=T)
        if a >= 58:                                           # pillar of fire + giant star
            u = (a - 58) / 60.0
            if u < 1:
                for i in range(int(8 * tr)):
                    uu = ((a * 0.05) + i / 8.0) % 1.0
                    self._tf_flame(x + math.sin(i * 1.9) * 40 * (0.4 + uu), y + 36 - uu * 130, 18 * (1 - uu) + 6, 7 * (1 - uu) + 2,
                                   col, "#ffe066")
                self.create_text(x, y - 10, text="★", fill=mix(col, "#14080c", u * 0.85), font=("TkDefaultFont", int(30 + 50 * u), "bold"), tags=T)
            self._tf_ring(x, y + 34, 30 + (a - 58) * 3.2, mix(col, "#ffffff", 0.4), 3)

    # ---- LILY / Pink Ranger: petal helix, a heart blooming, a rain of hearts
    def _tf_lily(self, x, y, a, col, tr):
        T = ("tf",)
        pale = "#ffd0e6"
        if a < 70:
            n = int(9 * tr)
            for i in range(n):
                th = a * 0.14 + i * 6.2832 / n
                rad = 18 + 40 * min(1.0, a / 40.0)
                py = y + 34 - ((a * 1.6 + i * 9) % 90)
                px = x + rad * math.cos(th)
                self.create_oval(px - 4, py - 2, px + 4, py + 2, fill=mix(pale, col, i / float(n)), outline="", tags=T)
        if 14 <= a < 58:
            k = min(1.0, (a - 14) / 30.0)
            self._tf_heart(x, y - 6, 12 + 34 * k, outline=mix("#ffffff", col, k), width=3)
            self._tf_heart(x, y - 6, 8 + 22 * k, fill=mix(pale, col, 0.5), stipple="gray25")
            for i in range(3):
                an = a * 0.12 + i * 2.09
                self._tf_heart(x + 56 * math.cos(an), y - 6 + 30 * math.sin(an), 5 + 2 * math.sin(a * 0.3 + i), fill=col)
        if a >= 58:
            u = (a - 58) / 60.0
            if u < 1:
                self._tf_heart(x, y - 6, 30 + 70 * u, fill=col, stipple="gray25")
                self._tf_heart(x, y - 6, 20 + 46 * u, outline="#ffffff", width=3)
                n = int(8 * tr)
                for i in range(n):
                    an = i * 6.2832 / n + 0.3
                    rr = 10 + 100 * u
                    self._tf_heart(x + rr * math.cos(an), y - 6 + rr * math.sin(an) * 0.8, 2 + 6 * (1 - u), fill=col)
            for i in range(6):
                uu = ((a * 0.028) + i / 6.0) % 1.0
                self._tf_heart(x + math.sin(uu * 7 + i) * 34, y + 34 - uu * 100, 4 + 4 * (1 - uu), fill=mix(col, "#ffffff", 0.35))

    # ---- OSCAR / Blue Ranger: speed lines, spinning gears, lightning, turbo shockwave
    def _tf_oscar(self, x, y, a, col, tr):
        T = ("tf",)
        if a < 56:
            for i in range(int(11 * tr)):
                ly = y - 56 + (i * 13) % 112 + math.sin(i) * 4
                lx = ((a * 15 + i * 59) % 380) + x - 190
                self.create_line(lx, ly, lx + 38 + (i % 3) * 12, ly, fill=mix("#ffffff", col, (i % 3) / 3.0), width=2, tags=T)
        k = min(1.0, a / 18.0)
        if a < 100:
            if a < 58:
                spots = ((x - 52, y - 6, 16, 0.22), (x + 52, y + 12, 12, -0.3))
                for gx, gy, gr, sp in spots:
                    self._tf_gear(gx, gy, gr * k, a * sp, mix("#9ec5ff", col, 0.5))
            else:
                for j in range(2):
                    an = a * 0.12 + j * 3.14
                    self._tf_gear(x + 58 * math.cos(an), y + 22 * math.sin(an), 15 - 3 * j, a * (0.3 if j else -0.3), mix("#9ec5ff", col, 0.5))
        if 18 <= a < 58:
            for _ in range(1 + int(tr * 1.2)):
                self._tf_bolt(x + random.uniform(-80, 80), 2, x + random.uniform(-6, 6), y - 22, col, 3, 7, 16)
            r = 10 + random.randint(0, 8)
            self.create_oval(x - r, y - 22 - r, x + r, y - 22 + r, fill="#ffffff", outline=col, width=3, tags=T)
        if a >= 58:
            u = (a - 58) / 42.0
            if u < 1:
                for kk in range(3):
                    self._tf_ring(x, y + 30, (a - 58) * 5.5 + kk * 20, mix(col, "#ffffff", kk * 0.3), 3, 0.35)
                for _ in range(int(5 * tr)):
                    an = random.uniform(0, 6.28)
                    self._tf_bolt(x, y - 10, x + 95 * math.cos(an), y - 10 + 60 * math.sin(an), col, 2, 4, 9)
            for i in range(int(6 * tr)):                      # turbo streaks
                ly = y - 40 + i * 14
                lx = ((a * 18 + i * 71) % 300) + x - 150
                self.create_line(lx, ly, lx + 46, ly, fill=mix("#ffffff", col, 0.4), width=2, tags=T)

    # ---- MARITES / Yellow Ranger: gossip bubbles, a closing camera viewfinder, paparazzi flashes
    def _tf_marites(self, x, y, a, col, tr):
        T = ("tf",)
        words = ["OMG!", "tea?", "!?", "psst", "wow", "sis!", "spill", "gasp"]
        if a < 58:
            for i in range(min(8, int(5 * tr))):
                st = i * 5
                if a >= st:
                    u = min(1.0, (a - st) / 8.0)
                    ang = i * 2.4 + 0.5
                    rad = 46 + (i % 3) * 16
                    bx, by = x + rad * math.cos(ang), y - 10 + rad * math.sin(ang) * 0.8
                    w, hh = (14 + 4 * len(words[i])) * u, 10 * u
                    if u > 0.3:
                        rrect(self, bx - w, by - hh, bx + w, by + hh, 6, fill="#fffdf0", outline=OUT, width=2, tags=T)
                        self.create_polygon(bx - 3, by + hh, bx + 4, by + hh, bx - 6, by + hh + 7, fill="#fffdf0", outline=OUT, tags=T)
                        self.create_text(bx, by, text=words[i], fill="#4a3000", font=(_fn.UI_FONT, 8, "bold"), tags=T)
        if 24 <= a < 58:                                      # viewfinder closes in on her
            k = 1 - (a - 24) / 34.0
            half = 20 + 80 * k
            for sx in (-1, 1):
                for sy in (-1, 1):
                    cx, cy = x + sx * half, y - 8 + sy * half * 0.8
                    self.create_line(cx, cy - sy * 20, cx, cy, cx - sx * 20, cy, fill=col, width=4, tags=T)
            self.create_line(x - 9, y - 8, x + 9, y - 8, fill="#ffffff", width=2, tags=T)
            self.create_line(x, y - 17, x, y + 1, fill="#ffffff", width=2, tags=T)
        if 8 <= a < 58 and a % 5 < 3:                         # paparazzi flashes
            for _ in range(1 + int(tr)):
                fx, fy = x + random.uniform(-80, 80), y + random.uniform(-60, 40)
                self._tf_star(fx, fy, random.randint(10, 22), "#ffffff", random.uniform(0, 1.5), 4)
        if a >= 58:
            u = (a - 58) / 60.0
            if u < 0.5:
                self._tf_star(x, y - 8, 120 * (1 - u * 2) + 10, "#ffffff", a * 0.1, 4)
                for k in range(6):                            # camera shutter blades
                    an = a * 0.2 + k * 1.047
                    self.create_line(x, y - 8, x + 70 * math.cos(an), y - 8 + 70 * math.sin(an), fill=col, width=3, tags=T)
            for i in range(int(9 * tr)):
                uu = ((a * 0.03) + i / 9.0) % 1.0
                self._tf_star(x + math.sin(i * 3.1) * 70, y - 70 + uu * 120, 4 + 5 * (1 - uu), mix(col, "#ffffff", 0.3), a * 0.1 + i, 4)

    # ---- ALICE / Violet Ranger: summoning circle, a rewinding clock that shatters, orbiting runes
    def _tf_alice(self, x, y, a, col, tr):
        T = ("tf",)
        k = min(1.0, a / 26.0)
        R = 66 * k
        if a < 112:
            self._tf_ring(x, y + 34, R, col, 3)
            self._tf_ring(x, y + 34, R * 0.72, "#e0aaff", 2)
            for i in range(12):
                an = a * 0.05 + i * 0.5236
                self.create_text(x + R * 0.86 * math.cos(an), y + 34 + R * 0.86 * 0.38 * math.sin(an),
                                 text="✧" if i % 2 else "✦", fill="#e0aaff", font=("TkDefaultFont", 9), tags=T)
        if 18 <= a < 58:
            k2 = min(1.0, (a - 18) / 12.0)
            r = 40 * k2
            self.create_oval(x - r, y - 8 - r, x + r, y - 8 + r, outline=col, width=3, fill=mix("#10061f", col, 0.2), tags=T)
            for i in range(12):
                an = i * 0.5236
                self.create_line(x + r * 0.82 * math.cos(an), y - 8 + r * 0.82 * math.sin(an),
                                 x + r * math.cos(an), y - 8 + r * math.sin(an), fill="#e0aaff", width=2, tags=T)
            ang = -(a - 18) * 0.55
            self.create_line(x, y - 8, x + r * 0.78 * math.cos(ang), y - 8 + r * 0.78 * math.sin(ang), fill="#ffffff", width=3, tags=T)
            self.create_line(x, y - 8, x + r * 0.5 * math.cos(ang / 12.0), y - 8 + r * 0.5 * math.sin(ang / 12.0), fill=col, width=4, tags=T)
            for i in range(int(8 * tr)):                      # sand flows BACKWARDS (rewind)
                uu = ((a * 0.04) + i * 0.13) % 1.0
                self.create_oval(x + 60 * (1 - uu) * math.cos(i * 1.7) - 2, y - 8 + 40 * (1 - uu) * math.sin(i * 1.7) - 2,
                                 x + 60 * (1 - uu) * math.cos(i * 1.7) + 2, y - 8 + 40 * (1 - uu) * math.sin(i * 1.7) + 2,
                                 fill=mix("#ffffff", col, uu), outline="", tags=T)
        if a >= 58:
            u = (a - 58) / 60.0
            if u < 1:
                for i in range(int(10 * tr)):                 # the clock shatters
                    an = i * 6.2832 / int(10 * tr) + 0.2
                    d = (a - 58) * 4.6
                    cx, cy = x + d * math.cos(an), y - 8 + d * math.sin(an) * 0.8
                    self.create_polygon(cx, cy - 8, cx + 7, cy + 5, cx - 6, cy + 6, fill=mix(col, "#ffffff", 0.3 + 0.4 * u), outline=OUT, tags=T)
                if u < 0.6:                                   # beam of violet light
                    self.create_rectangle(x - 10 * (1 - u), 0, x + 10 * (1 - u), y + 34, fill=mix(col, "#ffffff", 0.5), outline="",
                                          stipple="gray25", tags=T)
                self._tf_ring(x, y - 8, (a - 58) * 3.5, "#ffffff", 3, 1.0)
            for j in range(int(4 * tr)):
                an = a * 0.09 + j * 6.2832 / int(4 * tr)
                self.create_text(x + 52 * math.cos(an), y - 8 + 22 * math.sin(an), text="✧", fill="#e0aaff", font=("TkDefaultFont", 14), tags=T)

    def _blind_pulse(self, col):
        self.shake = max(self.shake, 8)
        self.burst(*self._cat_pos_xy_for_burst())

    def _cat_pos_xy_for_burst(self):
        return self.W * 0.5, self.H * 0.45

    def _crash_done(self):
        audio.sfx("alarm")
        # only now is the meltdown saved, so quitting in the middle of the cutscene can't skip it
        b = self.save.data["boss"]
        b["crashed"] = True
        b["rad_kind"] = self.rad_kind
        b["level"] = 0
        b["stars"] = {}
        b["skipped"] = 0
        self.save.dirty = True
        self.save.save()
        kinfo = KINDS.get(self.rad_kind, KINDS["green"])
        self.show_banner("Boss Battle unlocked!  " + kinfo["name"] + " - " + kinfo["tag"],
                         f"{kinfo['levels']} floors to climb. Press 'BOSS BATTLE' in the code panel to fight Elleir.",
                         rad_color(self.rad_kind))
        if callable(self.on_boss_state):
            self.on_boss_state(True)
        self.stat("meltdowns")
        self.check_trophies()

    def end_meltdown(self, victory=True):
        """Restore the garden. Called after the player beats Elleir (or by the 'cooldown' word)."""
        b = self.save.data["boss"]
        mult = KINDS.get(self.rad_kind, KINDS["green"])["mult"]
        b["crashed"] = False
        self.save.dirty = True
        self.script = []
        self.tf_q, self.tf_gen = [], None
        self.delete("tf")
        self.ell_scared = False
        self.ship = None
        self.rad = False
        self.hero_set = set()
        self.elleir_here = victory      # on victory he stays just long enough to say goodbye
        self.rebuild(self.W, self.H, force=True)
        if callable(self.on_boss_state):
            self.on_boss_state(False)
        self.burst(self.W * 0.5, self.H * 0.4)
        if victory:
            self.add_xp(int(100 * mult))
            self.after(300, lambda: self.elleir_say("You win! I will clean up. ...After a nap. Bye, cats!", 4500))
            self.after(4200, lambda: setattr(self, "ell_fly", 60))
            self.after(400, self.check_trophies)

    # ------------------------------------------------------------ per-frame
    def update_elleir(self, L):
        if getattr(self, 'W', 0) == 0:
            return
        # blinding light (drawn on top of everything, redrawn each frame)
        if self.blind_a != self.blind_target:
            step = self.blind_rate * getattr(self, "dt", 1.0)
            if self.blind_target < self.blind_a:
                step *= 0.35 + 1.3 * self.blind_a          # ease-out: quick at first, long soft tail
            if abs(self.blind_target - self.blind_a) <= step:
                self.blind_a = self.blind_target
            else:
                self.blind_a += step if self.blind_target > self.blind_a else -step
        self._update_pops()
        self._draw_cine()
        if not self.script and self.cine["bar_t"] > 0:
            self._bars(False)
        for nm, per, ph in (("jiji", 190, 40), ("lily", 230, 120)):
            if self.nap.get(nm):
                continue
            bl = ((self.t + ph) % per) < 5
            if bl != getattr(self, "_bl_" + nm, False):
                setattr(self, "_bl_" + nm, bl)
                self.itemconfig(nm + "_eye", state="hidden" if bl else "normal")
                self.itemconfig(nm + "_lid", state="normal" if bl else "hidden")
        a = self.blind_a
        if self._veil_blind.set("#ffffff", a if a > 0.02 else 0.0):
            if self.find_withtag("blind"):
                self.delete("blind")
        elif a > 0.02:
            st = "gray12" if a < 0.2 else "gray25" if a < 0.45 else "gray50" if a < 0.75 else "gray75" if a < 0.97 else ""
            if not self.find_withtag("blind"):
                self.create_rectangle(-5, -5, self.W + 5, self.H + 5, fill="#ffffff", outline="", state="disabled", tags=("blind",))
                self._blindst = None
            if st != getattr(self, "_blindst", None):
                self.itemconfig("blind", stipple=st)
                self._blindst = st
            self.tag_raise("blind")
        elif self.find_withtag("blind"):
            self.delete("blind")
        # falling mothership
        if self.ship:
            s = self.ship
            dt = getattr(self, "dt", 1.0)
            self.move("ship", s["vx"] * dt, s["vy"] * dt)
            s["x"] += s["vx"] * dt
            s["y"] += s["vy"] * dt
            s["n"] -= dt
            if self.t % 2 == 0 and len(self.particles) < 140:
                for _ in range(2):
                    r = random.choice((5, 8, 11))
                    px = s["x"] + random.randint(30, 90)
                    py = s["y"] - random.randint(10, 60)
                    i = self.create_oval(px - r, py - r, px + r, py + r, fill=random.choice(("#555555", "#ff8c00", "#ffd23f")),
                                         outline="", state="disabled", tags=("fx",))
                    self.add_particle([i], 0.9, -0.5, 0.0, random.randint(20, 40), 0.0)
            self.tag_raise("ship")
            if s["n"] > 0:
                p = 1.0 - s["n"] / s["steps"]                 # the light swells as the ship gets close...
                if p > 0.55 and self.blind_target < 1.0:
                    self.blind_target = max(self.blind_target, 0.45 * ((p - 0.55) / 0.45) ** 2)
                    self.blind_rate = 0.04
            elif not s["landed"]:                              # ...and peaks EXACTLY at the moment of impact
                s["landed"] = True
                s["vx"] = s["vy"] = 0
                self.shake = max(self.shake, 26 + 7 * KIND_TIER.get(self.arrive_kind, 0))
                self._blind(1.0, 0.7)
                audio.sfx("rumble")
                if s["on_land"]:
                    s["on_land"]()
        # Elleir flying away
        if self.ell_fly > 0:
            if self.ell_fly == 60:
                audio.sfx("fly_away")
            self.ell_fly -= 1
            self.move("elleir", 11 * getattr(self, "dt", 1.0), -9 * getattr(self, "dt", 1.0))
            if self.ell_fly == 0:
                self.delete("elleir")
                self.elleir_here = False
        elif self.elleir_here and self.find_withtag("elleir"):
            dy = math.sin(self.t * 0.07) * 3
            self.move("elleir", 0, dy - self._ell_off)
            self._ell_off = dy
            if self.ell_scared:                          # shivering with fear + cold sweat
                jx = random.uniform(-3.5, 3.5)
                self.move("elleir", jx - self._ell_xoff, 0)
                self._ell_xoff = jx
                if self.t % 6 == 0 and len(self.particles) < 200:
                    ex, ey = self.elleir_xy
                    i = self.create_oval(ex + random.choice((-24, 22)), ey - 34, ex + random.choice((-18, 28)), ey - 24,
                                         fill="#bde0fe", outline=OUT, tags=("fx",))
                    self.add_particle([i], 0.3, -0.2, 0.14, 26)
            elif self._ell_xoff:
                self.move("elleir", -self._ell_xoff, 0)
                self._ell_xoff = 0.0
            if self.t % 30 == 0:
                c = rad_color(self.rad_kind) if self.rad else "#39ff14"
                self.itemconfig("elleir_glow", fill=c if (self.t // 30) % 2 else GOLD)
        # screen shake: scroll the canvas view (O(1)) instead of moving hundreds of items
        if self.shake > 0:
            self.shake -= 1
            amp = min(6, 1 + self.shake // 4)
            tx, ty = random.uniform(-amp, amp), random.uniform(-amp * 0.6, amp * 0.6)
            if self.shake == 0:
                tx = ty = 0.0
            self._shake_view(tx, ty)
        elif self._shk:
            self._shake_view(0.0, 0.0)
        # scripted scene
        if self.script:
            self.script_t += 1
            due = [s for s in self.script if s[0] <= self.script_t]
            self.script = [s for s in self.script if s[0] > self.script_t]
            for _t, fn in due:
                try:
                    fn()
                except Exception:
                    import traceback
                    traceback.print_exc()
        # hero transformation cinematic (one generator step per frame)
        if self.tf_gen is not None:
            try:
                next(self.tf_gen)
            except StopIteration:
                self.delete("tf")
                self._tf_next()
            except Exception:
                import traceback
                traceback.print_exc()
                self.delete("tf")
                self.tf_gen = None
            else:
                self.tag_raise("tf")
                for who in ("jiji", "lily", "oscar", "marites", "alice", "elleir"):
                    if self.find_withtag(f"{who}_bubble"):
                        self.tag_raise(f"{who}_bubble")
        # morph rings
        self.delete("morphfx")
        for fx in list(self.morph_fx):
            fx["age"] += 1
            a = fx["age"]
            if a > 40:
                self.morph_fx.remove(fx)
                continue
            for k, r in enumerate((a * 3, a * 3 - 14)):
                if r > 0:
                    self.create_oval(fx["x"] - r, fx["y"] - r * 0.5, fx["x"] + r, fx["y"] + r * 0.5,
                                     outline=fx["col"] if k == 0 else "white", width=4 - k * 2, tags=("morphfx",))
            for _ in range(2):
                ang = random.uniform(0, 6.28)
                rr = random.uniform(10, 50)
                self.create_text(fx["x"] + rr * math.cos(ang), fx["y"] - 40 + rr * math.sin(ang) * 0.8, text="✦",
                                 fill=fx["col"], font=("TkDefaultFont", random.choice((8, 11, 14))), tags=("morphfx",))
        if self.morph_fx:
            self.tag_raise("morphfx")
        # radioactive atmosphere
        if self.rad:
            c = rad_color(self.rad_kind)
            if random.random() < 0.04:
                audio.sfx("geiger", 0.6, gap=0.05)
            if self.pond_box and self.t % 4 == 0 and len(self.particles) < 110:
                px, py, pw, ph = self.pond_box
                bx = px + random.uniform(-pw * 0.8, pw * 0.8)
                by = py + random.uniform(-ph * 0.6, ph * 0.6)
                r = random.choice((2, 3, 4))
                i = self.create_oval(bx - r, by - r, bx + r, by + r, fill=mix(c, "#ffffff", 0.6), outline=mix(c, "#000000", 0.5),
                                     width=1, state="disabled", tags=("fx",))
                self.add_particle([i], 0.0, -0.35, 0.0, random.randint(14, 30), 0.0)
            if self.t % 9 == 0 and len(self.particles) < 110:
                x = random.randint(10, self.W - 10)
                y = random.randint(int(self.H * 0.45), self.H - 6)
                r = random.choice((6, 9, 12))
                i = self.create_oval(x - r, y - r, x + r, y + r, fill=c, outline="", stipple="gray25",
                                     state="disabled", tags=("fx",))
                self.add_particle([i], random.uniform(-0.2, 0.2), -0.6, 0.0, random.randint(60, 110), 0.3)
        elif not self.script and not self.elleir_here and not self.ell_fly and self.t % 1200 == 600:
            if random.random() < 0.01:          # the 1% chance: his mothership comes down
                self.start_crash()
        if self.rad and not self.script and self.t % 1500 == 700 and not self.find_withtag("elleir_bubble"):
            self.elleir_say(random.choice(EVIL_QUIPS))


# ====================================================================================================
# ===== SECTION: trophies.py
# ====================================================================================================
"""trophies.py - the trophy room: every achievement, with progress bars and dates."""
import datetime
import math
import tkinter as tk

from sandbox_game import OUT, GOLD, CREAM, MINT, mix, rrect

_TROPHY_BG = "#1d2b22"
CARD = "#2a4033"
LOCKED = "#3a4a40"


class TrophyWindow(tk.Toplevel):
    def __init__(self, master, save, on_close=None):
        super().__init__(master)
        winfx.prepare(self)
        self.title("Trophy Room")
        self.configure(bg=_TROPHY_BG)
        self.geometry("760x640")
        self.minsize(520, 420)
        self.save = save
        self.on_close = on_close
        self.cv = tk.Canvas(self, bg=_TROPHY_BG, highlightthickness=0)
        self.sb = tk.Scrollbar(self, orient="vertical", command=self.cv.yview)
        self.cv.configure(yscrollcommand=self.sb.set)
        self.sb.pack(side="right", fill="y")
        self.cv.pack(side="left", fill="both", expand=True)
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.cv.bind(seq, self._wheel)
        self.cv.bind("<Configure>", lambda _e: self.render())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.render()
        winfx.present(self, master, size=(760, 640))

    def close(self):
        if callable(self.on_close):
            self.on_close()
        winfx.dismiss(self)

    def _wheel(self, e):
        step = -1 if (getattr(e, "num", 0) == 4 or getattr(e, "delta", 0) > 0) else 1
        self.cv.yview_scroll(step * 2, "units")

    def render(self):
        cv = self.cv
        cv.delete("all")
        w = max(480, cv.winfo_width())
        d = self.save.data
        got = d["achievements"]
        cv.create_text(w / 2, 32, text="TROPHY ROOM", fill=GOLD, font=(_fn.UI_FONT, 22, "bold"))
        cv.create_text(w / 2, 62, text=f"{len(got)} of {len(ACHIEVEMENTS)} unlocked", fill=MINT,
                       font=(_fn.UI_FONT, 11, "bold"))
        stats = [f"Level {d['level']}", f"{d['stats'].get('runs', 0)} spells run",
                 f"{d['quiz']['answered']} quiz answers", f"day streak {d['daily']['streak']}"]
        cv.create_text(w / 2, 86, text="   -   ".join(stats), fill=CREAM, font=(_fn.UI_FONT, 9, "bold"))
        cols = 2 if w < 900 else 3
        gap = 12
        cw = (w - 40 - gap * (cols - 1)) / cols
        ch = 84
        y0 = 112
        for i, (aid, col, name, desc, xp, _pred, prog) in enumerate(ACHIEVEMENTS):
            r, c = divmod(i, cols)
            x1 = 20 + c * (cw + gap)
            y1 = y0 + r * (ch + gap)
            done = aid in got
            rrect(cv, x1, y1, x1 + cw, y1 + ch, 12, fill=CARD if done else LOCKED, outline=GOLD if done else OUT, width=3)
            cx, cy = x1 + 36, y1 + ch / 2
            cv.create_oval(cx - 26, cy - 26, cx + 26, cy + 26, fill=col if done else "#56655b", outline=OUT, width=3)
            cv.create_text(cx, cy, text="★" if done else "?", fill="white" if done else "#2b362f",
                           font=(_fn.UI_FONT, 20, "bold"))
            cv.create_text(x1 + 70, y1 + 16, text=name, anchor="w", fill="white" if done else "#b9c6bd",
                           font=(_fn.UI_FONT, 11, "bold"))
            cv.create_text(x1 + 70, y1 + 36, text=desc, anchor="nw", fill=CREAM if done else "#92a398", width=cw - 84,
                           font=(_fn.UI_FONT, 8, "bold"))
            if done:
                when = datetime.datetime.fromtimestamp(got[aid]).strftime("%d %b %Y")
                cv.create_text(x1 + 70, y1 + ch - 12, text=f"Unlocked {when}   +{xp} XP", anchor="w", fill=GOLD,
                               font=(_fn.UI_FONT, 8, "bold"))
            else:
                try:
                    have, need = prog(d)
                except Exception:
                    have, need = 0, 1
                frac = max(0.0, min(1.0, have / max(1, need)))
                bx1, bx2, by = x1 + 70, x1 + cw - 14, y1 + ch - 14
                cv.create_rectangle(bx1, by - 5, bx2, by + 5, fill="#1b261f", outline=OUT)
                cv.create_rectangle(bx1, by - 5, bx1 + (bx2 - bx1) * frac, by + 5, fill=col, outline="")
                cv.create_text(bx2, by - 12, text=f"{min(have, need)} / {need}", anchor="e", fill="#92a398",
                               font=(_fn.UI_FONT, 7, "bold"))
        rows = math.ceil(len(ACHIEVEMENTS) / cols)
        cv.configure(scrollregion=(0, 0, w, y0 + rows * (ch + gap) + 20))


# =====================================================================================================
#  Garden Shop: bread, wishes, fireflies and eggs are CURRENCY now.
#  Click the resource chips (top right) or type "shop" to open it.
#    bread  -> snacks for the cats, the Golden Oven (bonus XP on every pickup)
#    wishes -> shooting stars, everlasting sparkles, +hearts for every hero in the Elleir fight
#    flies  -> firefly swarms and garden lanterns that glow at night (and give a little XP)
#    eggs   -> mystery eggs and 5 pets that really live in the garden
# =====================================================================================================
RES_INFO = {"bread": ("Bread", "#d08c3c"), "wish": ("Wishes", "#4cc9f0"),
            "fly": ("Fireflies", "#d9ed3a"), "egg": ("Eggs", "#ff9ecb")}

# ====================================================================== ===============================
#  PETS 2.0
#    * a pet starts as an EGG that needs real time to hatch (10 to 60 minutes, depending on the pet)
#    * babies and teenagers only grow while they are FULL. Every meal keeps them growing for 5 minutes,
#      then they ask for another dish (a different one each time). While they are hungry the timer is paused.
#    * the food is cooked in the Bakery (like a little cooking game) from ingredients bought in the shop
#    * baby -> teenager (new look, 3 tricks) -> adult (new look, big tricks, can carry a cat on its back)
# ====================================================================== ===============================
GROW_SEC = 300              # one meal keeps a young pet growing for 5 minutes
TREAT_CD = 20               # adults may snack every 20 s (optional, just for fun)
STAGES = ("egg", "baby", "teen", "adult", "prime", "super")
STAGE_LABEL = {"egg": "Egg", "baby": "Baby", "teen": "Teenager", "adult": "Adult", "prime": "Prime", "super": "SUPER EVOLVED"}
PET_K = {"egg": 1.25, "baby": 1.0, "teen": 1.55, "adult": 2.25, "prime": 2.65, "super": 3.15}   # drawing scale per stage (super = about 1.4x an adult: big, but not huge)
GROWN = ("adult", "prime", "super")            # stages that eat treats, do the big tricks and can carry a cat

# ---- after adulthood it takes DAYS:  Adult --(1 hour)--> PRIME --(2 more days + 6 evolution treats)--> SUPER EVOLVED
ADULT_TO_PRIME = 3600
PRIME_TO_SUPER = 48 * 3600
PRIME_TREATS = 6
SHINY_CHANCE = 1 / 12                           # 1 in 12 super pets is SHINY (a rainbow shimmer)
if os.environ.get("CODE_GARDEN_FAST_EVOLVE"):   # for testing: one "day" = 90 seconds
    ADULT_TO_PRIME //= 40
    PRIME_TO_SUPER //= 960

PET_INFO = {
    # hatch = seconds until the egg hatches; meals = (meals as a baby, meals as a teen); each meal = 5 minutes
    "chick":   dict(name="Chick", adult_name="Golden Rooster", hatch=10 * 60, meals=(3, 5), eggs=30,
                    col="#ffe066", spot="#ffb703", speed=1.1, p1=("cookie", "tart"), p2=("tart", "pudding", "cake")),
    "bunny":   dict(name="Bunny", adult_name="Moon Bunny", hatch=20 * 60, meals=(4, 6), eggs=60,
                    col="#fffaf2", spot="#ff9ecb", speed=1.5, p1=("tart", "pudding"), p2=("pudding", "cake")),
    "duck":    dict(name="Duckling", adult_name="Royal Duck", hatch=30 * 60, meals=(5, 8), eggs=100,
                    col="#bde0fe", spot="#4cc9f0", speed=0.8, p1=("cookie", "pudding"), p2=("cake", "pie")),
    "dragon":  dict(name="Baby Dragon", adult_name="Emerald Dragon", hatch=45 * 60, meals=(6, 10), eggs=150,
                    col="#95d5b2", spot="#2d6a4f", speed=0.9, p1=("cake", "tart"), p2=("pie", "stew")),
    "phoenix": dict(name="Phoenix", adult_name="Great Phoenix", hatch=60 * 60, meals=(8, 12), eggs=250,
                    col="#ffb347", spot="#e63946", speed=1.8, p1=("pie", "cake"), p2=("stew", "pie")),
}
PET_IDS = ("chick", "bunny", "duck", "dragon", "phoenix")
PET_BACK = {"chick": 20, "bunny": 21, "duck": 21, "dragon": 23, "phoenix": 34}   # where a rider sits (relative units)

for _k, _n in (("chick", "Celestial Rooster"), ("bunny", "Eclipse Bunny"), ("duck", "Tidal Emperor Duck"),
               ("dragon", "Storm Sovereign Dragon"), ("phoenix", "Azure Phoenix")):
    PET_INFO[_k]["super_name"] = _n


def pet_name(kind, stg):
    i = PET_INFO[kind]
    return i["super_name"] if stg == "super" else (i["adult_name"] if stg in ("adult", "prime") else i["name"])


SUPER_TOP = {"chick": -48, "bunny": -60, "duck": -38, "dragon": -68, "phoenix": -68}      # how tall a super pet is (relative units)

# ingredient id -> (name, currency, price, colour)
INGREDIENTS = {
    "flour": ("Flour", "bread", 2, "#f1e3c6"),
    "milk": ("Milk", "bread", 2, "#f4f9ff"),
    "berry": ("Berries", "fly", 2, "#d6336c"),
    "honey": ("Honey", "fly", 3, "#ffb703"),
    "sugar": ("Star Sugar", "wish", 2, "#caf0f8"),
    "ember": ("Ember Pepper", "wish", 4, "#ff4d00"),
}
ING_ORDER = tuple(INGREDIENTS)

# dish id -> recipe. bake = how fast the oven runs (higher = harder to time)
DISHES = {
    "cookie":  dict(name="Seed Cookie", ing={"flour": 2, "honey": 1}, col="#d9a066", bake=0.0040, tip="Golden and crunchy!"),
    "tart":    dict(name="Berry Tart", ing={"flour": 1, "berry": 2}, col="#d6336c", bake=0.0045, tip="Don't squish the berries, sis."),
    "pudding": dict(name="Milk Pudding", ing={"milk": 2, "sugar": 1}, col="#fff3c4", bake=0.0048, tip="Smooth like silk."),
    "cake":    dict(name="Honey Cake", ing={"flour": 2, "milk": 1, "honey": 2}, col="#ffb703", bake=0.0052, tip="Aling Marites's famous cake!"),
    "pie":     dict(name="Star Pie", ing={"flour": 2, "berry": 1, "sugar": 2}, col="#9d4edd", bake=0.0058, tip="Sprinkle the star sugar!"),
    "stew":    dict(name="Ember Stew", ing={"milk": 1, "ember": 2, "honey": 1}, col="#e63946", bake=0.0064, tip="Hot hot hot! Watch the oven."),
}
DISH_ORDER = tuple(DISHES)


def fmt_time(sec):
    sec = max(0, int(sec + 0.999))
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def fmt_long(sec):
    """Days / hours for the long waits: 1d 4h, 3h 12m, 12:30."""
    sec = max(0, int(sec + 0.999))
    d, r = divmod(sec, 86400)
    h, r = divmod(r, 3600)
    m, s = divmod(r, 60)
    if d:
        return f"{d}d {h}h"
    if h:
        return f"{h}h {m:02d}m"
    return f"{m}:{s:02d}"


def pet_store(perks):
    return perks.setdefault("pet_data", {})


def pets_hatched(d):
    return sum(1 for r in d["perks"].get("pet_data", {}).values() if r.get("stage") != "egg")


def pets_at_stage(d, stage):
    need = STAGES.index(stage)
    return sum(1 for r in d["perks"].get("pet_data", {}).values() if STAGES.index(r.get("stage", "egg")) >= need)


# ---- after adulthood: PRIME, SUPER EVOLVED (one trophy per pet) and the 8 secrets
SECRETS = ("sneeze", "tickle", "friends", "perch", "nap", "coma", "gift", "shiny")


def _pet_is(d, kind, stage):
    r = d["perks"].get("pet_data", {}).get(kind)
    return bool(r) and r.get("stage") == stage


def _supers(d):
    return sum(1 for k in ("chick", "bunny", "duck", "dragon", "phoenix") if _pet_is(d, k, "super"))


def _secrets(d):
    return sum(1 for s in SECRETS if d["stats"].get("secret_" + s, 0) >= 1)


ACHIEVEMENTS.append(("pet_prime", "#ffd166", "In Its Prime", "Raise a pet until its PRIME awakens (an hour after adulthood).", 150,
                     lambda d: pets_at_stage(d, "prime") >= 1, lambda d: (pets_at_stage(d, "prime"), 1)))
for _kind, _col, _nm, _desc in (
        ("chick", "#ffd23f", "Sun Rooster Rising", "Super Evolve a Chick into the Celestial Rooster."),
        ("bunny", "#a5b4fc", "Eclipse!", "Super Evolve a Bunny into the Eclipse Bunny."),
        ("duck", "#4cc9f0", "Long Live the Emperor", "Super Evolve a Duckling into the Tidal Emperor Duck."),
        ("dragon", "#22d3ee", "Storm Sovereign", "Super Evolve a Baby Dragon into the Storm Sovereign Dragon."),
        ("phoenix", "#38bdf8", "Reborn in Blue", "Super Evolve a Phoenix into the Azure Phoenix.")):
    ACHIEVEMENTS.append(("super_" + _kind, _col, _nm, _desc, 300,
                         (lambda d, k=_kind: _pet_is(d, k, "super")), (lambda d, k=_kind: (1 if _pet_is(d, k, "super") else 0, 1))))
ACHIEVEMENTS += [
    ("super_all", "#ffffff", "Super Garden", "Have all 5 pets SUPER EVOLVED at the same time.", 800,
     lambda d: _supers(d) >= 5, lambda d: (_supers(d), 5)),
    ("secret_3", "#ff9ecb", "Easter Egg Hunter", "Find 3 secrets of your Super pets.", 120,
     lambda d: _secrets(d) >= 3, lambda d: (_secrets(d), 3)),
    ("secret_all", "#9d4edd", "Secret Master", "Find all 8 secrets of your Super pets.", 500,
     lambda d: _secrets(d) >= 8, lambda d: (_secrets(d), 8)),
]
ACH_BY_ID.update({a[0]: a for a in ACHIEVEMENTS})


def new_pet_record(kind, now=None, hatched=False):
    now = time.time() if now is None else now
    rec = dict(stage="egg", hatch_at=now + PET_INFO[kind]["hatch"], last=now, stage_meals=0,
               fed_until=0.0, want="", last_dish="", fed_total=0, treat_until=0.0)
    if hatched:
        rec.update(stage="baby", hatch_at=now)
        rec["want"] = pick_want(kind, "baby", "")
    return rec


def pick_want(kind, stage, avoid):
    pool = PET_INFO[kind]["p1" if stage == "baby" else "p2"]
    opts = [x for x in pool if x != avoid] or list(pool)
    return random.choice(opts)


def meals_needed(kind, stage):
    return PET_INFO[kind]["meals"][0 if stage == "baby" else 1]


def pet_advance(kind, rec, now):
    """Moves one pet's clock forward. Returns the events that happened: 'hatched', 'teen', 'adult', 'prime', 'super'."""
    ev = []
    st = rec.get("stage", "egg")
    if st == "egg":
        if now >= rec["hatch_at"]:
            rec.update(stage="baby", stage_meals=0, fed_until=0.0)
            rec["want"] = pick_want(kind, "baby", "")
            ev.append("hatched")
        return ev
    if st == "adult":
        if not rec.get("adult_at"):                      # an old save: the one-day clock starts now
            rec["adult_at"] = now
        if now >= rec["adult_at"] + ADULT_TO_PRIME:
            rec.update(stage="prime", prime_at=rec["adult_at"] + ADULT_TO_PRIME, prime_treats=0)
            ev.append("prime")
        return ev
    if st == "prime":
        if not rec.get("prime_at"):
            rec["prime_at"] = now
        if now >= rec["prime_at"] + PRIME_TO_SUPER and rec.get("prime_treats", 0) >= PRIME_TREATS:
            rec.update(stage="super", super_at=now, shiny=random.random() < SHINY_CHANCE)
            ev.append("super")
        return ev
    if st == "super":
        return ev
    need = meals_needed(kind, st)
    if rec["stage_meals"] >= need and now >= rec["fed_until"]:
        nxt = "teen" if st == "baby" else "adult"
        rec.update(stage=nxt, stage_meals=0, fed_until=0.0, want="")
        if nxt == "teen":
            rec["want"] = pick_want(kind, "teen", rec.get("last_dish", ""))
        else:
            rec["adult_at"] = now
        ev.append(nxt)
    elif rec["stage_meals"] < need and now >= rec["fed_until"] and not rec["want"]:
        rec["want"] = pick_want(kind, st, rec.get("last_dish", ""))
    return ev


def pet_status(kind, rec, now):
    """One line for the care window: (text, colour)."""
    st = rec["stage"]
    if st == "egg":
        return f"Hatches in {fmt_time(rec['hatch_at'] - now)}", "#ffe066"
    if st == "adult":
        left = rec.get("adult_at", now) + ADULT_TO_PRIME - now
        return f"Fully grown! Its PRIME awakens in {fmt_long(left)}.", "#95d5b2"
    if st == "prime":
        left = rec.get("prime_at", now) + PRIME_TO_SUPER - now
        got = min(PRIME_TREATS, rec.get("prime_treats", 0))
        if left > 0:
            return f"In its PRIME! Super evolves in {fmt_long(left)}. Treats {got}/{PRIME_TREATS}.", "#ffd166"
        if got < PRIME_TREATS:
            return f"Ready to SUPER EVOLVE! Needs {PRIME_TREATS - got} more treats.", "#ffd166"
        return "SUPER EVOLUTION is about to begin!", "#ffd166"
    if st == "super":
        return ("SHINY and SUPER EVOLVED! Enormous. Ticklish." if rec.get("shiny") else "SUPER EVOLVED! Enormous. Ticklish."), "#ffd166"
    need = meals_needed(kind, st)
    if now < rec["fed_until"]:
        left = rec["fed_until"] - now
        if rec["stage_meals"] >= need:
            return f"Almost grown up... {fmt_time(left)}", "#95d5b2"
        return f"Full and growing! Next meal in {fmt_time(left)}", "#95d5b2"
    if rec["want"]:
        return f"HUNGRY! Wants {DISHES[rec['want']]['name']}. Growth is paused.", "#ff8a80"
    return "Growing...", "#95d5b2"


def treat_label(rec):
    st = rec["stage"]
    if st == "prime":
        return f"Evolution treats {min(PRIME_TREATS, rec.get('prime_treats', 0))}/{PRIME_TREATS}:"
    return "Optional treat:" if st == "adult" else "Treats keep it happy:"


def dish_inv(perks):
    inv = perks.setdefault("dishes", {})
    for k in DISH_ORDER:
        v = inv.get(k)
        if not (isinstance(v, list) and len(v) == 2):
            inv[k] = [0, 0]
    return inv


def pantry(perks):
    p = perks.setdefault("pantry", {})
    for k in ING_ORDER:
        p[k] = int(p.get(k, 0))
    return p


SHOP_ITEMS = [
    dict(id="feed", name="Cat Snack Plate", res="bread", price=[3], type="use",
         desc="Feed Jiji, Lily, Oscar and Marites. They hop for joy. +25 XP."),
    dict(id="oven", name="Golden Oven", res="bread", price=[20], type="once",
         desc="Every bread, wish, firefly or egg you collect gives +5 bonus XP. Forever."),
    dict(id="star", name="Call a Shooting Star", res="wish", price=[3], type="use",
         desc="Make a shooting star fly across the sky. Catch it for more wishes!"),
    dict(id="hearts", name="Hero's Heart", res="wish", price=[10, 15, 20], type="stack",
         desc="+1 heart for EVERY hero in the Elleir fight. Stacks up to 3 times."),
    dict(id="sparkle", name="Everlasting Sparkles", res="wish", price=[8], type="once",
         desc="The garden glitters with magic all the time."),
    dict(id="swarm", name="Firefly Swarm", res="fly", price=[4], type="use",
         desc="A glowing swarm drifts through the garden. +15 XP."),
    dict(id="lantern", name="Garden Lantern", res="fly", price=[5, 6, 7, 8, 9, 10], type="stack",
         desc="Glows at night and gives 1 XP every ~40 seconds of darkness. Up to 6."),
    dict(id="mystery", name="Mystery Egg", res="egg", price=[5], type="use",
         desc="Crack it open: bonus XP or a handful of goodies!"),
]
SHOP_ITEMS.extend(
    dict(id=k, name=f"{PET_INFO[k]['name']} Egg", res="egg", price=[PET_INFO[k]["eggs"]], type="pet",
         desc=f"Hatches in {fmt_time(PET_INFO[k]['hatch'])}. Then it must be fed cooked food to grow into a {PET_INFO[k]['adult_name']}.")
    for k in PET_IDS)
SHOP_ITEMS.extend(
    dict(id="ing_" + k, name=INGREDIENTS[k][0], res=INGREDIENTS[k][1], price=[INGREDIENTS[k][2]], type="ing",
         desc="Bakery ingredient. Used in: " + ", ".join(DISHES[d]["name"] for d in DISH_ORDER if k in DISHES[d]["ing"]) + ".")
    for k in ING_ORDER)
SHOP_BY_ID = {i["id"]: i for i in SHOP_ITEMS}
LANTERN_X = (0.07, 0.22, 0.38, 0.62, 0.78, 0.93)


def shop_owned(perks, it):
    t = it["type"]
    if t == "use":
        return 0
    if t == "ing":
        return int(perks.get("pantry", {}).get(it["id"][4:], 0))
    if t == "once":
        return 1 if perks.get(it["id"]) else 0
    if t == "stack":
        return int(perks.get(it["id"], 0))
    return 1 if it["id"] in perks.get("pets", []) else 0


def shop_price(perks, it):
    n = shop_owned(perks, it)
    if it["type"] == "ing":
        return it["price"][0]
    if it["type"] in ("once", "pet") and n:
        return None
    if it["type"] == "stack" and n >= len(it["price"]):
        return None
    return it["price"][min(n, len(it["price"]) - 1)]


# ---------------------------------------------------------------------- ------------------- pet art
def draw_dish(cv, x, y, did, s=1.0, star=False, tags=()):
    """A little plated dish. (x, y) is the middle of the plate."""
    col = DISHES[did]["col"]
    T = tuple(tags)
    cv.create_oval(x - 15 * s, y + 1 * s, x + 15 * s, y + 10 * s, fill="#f8f9fa", outline=OUT, width=2, tags=T)
    if did == "cookie":
        cv.create_oval(x - 10 * s, y - 8 * s, x + 10 * s, y + 4 * s, fill=col, outline=OUT, width=2, tags=T)
        for dx, dy in ((-4, -4), (3, -5), (-1, 0), (5, 0)):
            cv.create_oval(x + (dx - 1.5) * s, y + (dy - 1.5) * s, x + (dx + 1.5) * s, y + (dy + 1.5) * s, fill="#5e3a1b", outline="", tags=T)
    elif did == "tart":
        cv.create_oval(x - 11 * s, y - 8 * s, x + 11 * s, y + 4 * s, fill="#e0a458", outline=OUT, width=2, tags=T)
        cv.create_oval(x - 8 * s, y - 6 * s, x + 8 * s, y + 2 * s, fill="#fff1d6", outline="", tags=T)
        for dx, dy in ((-4, -3), (1, -4), (4, -1), (-1, 0)):
            cv.create_oval(x + (dx - 2.4) * s, y + (dy - 2.4) * s, x + (dx + 2.4) * s, y + (dy + 2.4) * s, fill=col, outline=OUT, width=1, tags=T)
    elif did == "pudding":
        cv.create_polygon(x - 9 * s, y + 3 * s, x - 6 * s, y - 10 * s, x + 6 * s, y - 10 * s, x + 9 * s, y + 3 * s,
                          fill=col, outline=OUT, width=2, tags=T)
        cv.create_oval(x - 6 * s, y - 13 * s, x + 6 * s, y - 7 * s, fill="#a1662f", outline=OUT, width=1, tags=T)
        cv.create_oval(x - 1.5 * s, y - 16 * s, x + 1.5 * s, y - 12 * s, fill="#d6336c", outline=OUT, width=1, tags=T)
    elif did == "cake":
        cv.create_rectangle(x - 11 * s, y - 5 * s, x + 11 * s, y + 4 * s, fill=col, outline=OUT, width=2, tags=T)
        cv.create_rectangle(x - 8 * s, y - 11 * s, x + 8 * s, y - 5 * s, fill="#ffe08a", outline=OUT, width=2, tags=T)
        cv.create_line(x - 11 * s, y - 1 * s, x + 11 * s, y - 1 * s, fill="#fff3c4", width=2, tags=T)
        cv.create_oval(x - 2.5 * s, y - 16 * s, x + 2.5 * s, y - 11 * s, fill="#e63946", outline=OUT, width=1, tags=T)
    elif did == "pie":
        cv.create_oval(x - 13 * s, y - 8 * s, x + 13 * s, y + 4 * s, fill="#e0a458", outline=OUT, width=2, tags=T)
        cv.create_oval(x - 9 * s, y - 6 * s, x + 9 * s, y + 2 * s, fill=col, outline="", tags=T)
        cv.create_text(x, y - 2 * s, text="\u2605", fill="#fff3b0", font=("TkDefaultFont", max(6, int(11 * s)), "bold"), tags=T)
    else:  # stew
        cv.create_arc(x - 12 * s, y - 12 * s, x + 12 * s, y + 8 * s, start=180, extent=180, style="chord",
                      fill="#6d4c41", outline=OUT, width=2, tags=T)
        cv.create_oval(x - 11 * s, y - 5 * s, x + 11 * s, y - 1 * s, fill=col, outline=OUT, width=1, tags=T)
        for dx in (-5, 0, 5):
            cv.create_oval(x + (dx - 1.4) * s, y - 4.5 * s, x + (dx + 1.4) * s, y - 2 * s, fill="#ffd166", outline="", tags=T)
        for dx in (-4, 4):
            cv.create_line(x + dx * s, y - 7 * s, x + (dx + 2) * s, y - 11 * s, x + (dx - 1) * s, y - 15 * s,
                           smooth=True, fill="#e9ecef", width=2, tags=T)
    if star:
        cv.create_text(x + 12 * s, y - 11 * s, text="\u2605", fill=GOLD, font=("TkDefaultFont", max(7, int(12 * s)), "bold"), tags=T)


def draw_ing(cv, x, y, key, s=1.0, tags=()):
    """A little jar of an ingredient. (x, y) is the middle of the jar."""
    T = tuple(tags)
    name, _res, _price, col = INGREDIENTS[key]
    cv.create_rectangle(x - 10 * s, y - 14 * s, x + 10 * s, y + 14 * s, fill="#dff3ff", outline=OUT, width=2, tags=T)
    cv.create_rectangle(x - 8 * s, y - 4 * s, x + 8 * s, y + 12 * s, fill=col, outline="", tags=T)
    cv.create_rectangle(x - 8 * s, y - 19 * s, x + 8 * s, y - 14 * s, fill="#a0522d", outline=OUT, width=2, tags=T)
    cv.create_rectangle(x - 6 * s, y + 1 * s, x + 6 * s, y + 8 * s, fill="#fffdf5", outline="", tags=T)
    cv.create_text(x, y + 4.5 * s, text=name[0], fill="#102016", font=("TkDefaultFont", max(6, int(8 * s)), "bold"), tags=T)


class _PB:
    """A tiny brush: coordinates are relative to the pet's feet, scaled by k and mirrored by the facing d.
    sx squashes sideways (spins), sy squashes vertically (flips, landings)."""
    __slots__ = ("cv", "T", "x", "y", "k", "d", "sx", "sy", "rm", "shiny", "tt", "prime", "sup", "ph")

    def __init__(self, cv, T, x, y, k, d, sx=1.0, sy=1.0):
        self.cv, self.T, self.x, self.y, self.k, self.d, self.sx, self.sy = cv, T, x, y, k, d, sx, sy
        self.rm = None          # optional colour remap (used by the super forms)
        self.shiny = False
        self.tt = 0
        self.prime = False      # True while a PRIME form is being drawn (adds its unique parts)
        self.sup = False        # True while a SUPER form is drawn (3D wings, shading, extra details)
        self.ph = 0.0           # the pet's waddle phase (for details that follow the head)

    def X(self, v):
        return self.x + self.d * v * self.k * self.sx

    def Y(self, v):
        return self.y + ((v + 10) * self.sy - 10) * self.k

    def _kw(self, kw):
        if self.rm is not None:
            for key in ("fill", "outline"):
                v = kw.get(key)
                if v:
                    kw[key] = self.rm(v)
        w = kw.get("width")
        if w:
            kw["width"] = max(1, int(round(w * (0.55 + 0.45 * self.k))))
        kw.setdefault("tags", self.T)
        return kw

    def oval(self, a, b, c, d, **kw):
        xa, xb = sorted((self.X(a), self.X(c)))
        ya, yb = sorted((self.Y(b), self.Y(d)))
        return self.cv.create_oval(xa, ya, xb, yb, **self._kw(kw))

    def poly(self, *pts, **kw):
        co = []
        for i in range(0, len(pts), 2):
            co += [self.X(pts[i]), self.Y(pts[i + 1])]
        return self.cv.create_polygon(*co, **self._kw(kw))

    def line(self, *pts, **kw):
        co = []
        for i in range(0, len(pts), 2):
            co += [self.X(pts[i]), self.Y(pts[i + 1])]
        return self.cv.create_line(*co, **self._kw(kw))

    def text(self, x, y, s, size, **kw):
        kw.setdefault("tags", self.T)
        return self.cv.create_text(self.X(x), self.Y(y), text=s, font=("TkDefaultFont", max(6, int(size * self.k)), "bold"), **kw)


def _art_egg(B, kind, t, crack=0):
    info = PET_INFO[kind]
    B.oval(-9, -22, 9, 0, fill=info["col"], outline=OUT, width=2)
    for a, b, c, d in ((-5, -17, -1, -12), (2, -11, 6, -6), (-6, -8, -3, -4), (1, -19, 3, -16)):
        B.oval(a, b, c, d, fill=info["spot"], outline="")
    B.oval(-6.5, -19, -3.5, -14, fill="#ffffff", outline="", stipple="gray50")
    if crack >= 1:
        B.line(-6, -12, -2, -15, 0, -10, 3, -14, 6, -10, fill=OUT, width=2)
    if crack >= 2:
        B.line(-3, -21, -1, -17, -4, -15, fill=OUT, width=2)
        B.line(4, -20, 2, -16, 5, -13, fill=OUT, width=2)


def _leaf(B, x0, y0, x1, y1, w, col, outline=OUT, width=1):
    """A pointed leaf / feather from (x0, y0) to (x1, y1)."""
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L * w, dx / L * w
    mx, my = x0 + dx * 0.45, y0 + dy * 0.45
    B.poly(x0, y0, mx + nx, my + ny, x1, y1, mx - nx, my - ny, fill=col, outline=outline, width=width)


def _wing(B, rx, ry, s, f, mem, bone, claw=None):
    """A bat-style wing with three fingers and a scalloped skin. (rx, ry) is the shoulder, s the size, f the flap."""
    if B.sup:
        return _wing3d(B, rx, ry, s, f, mem, bone, claw)
    t1 = (rx - 0.30 * s, ry - 1.00 * s - f)
    t2 = (rx - 0.95 * s, ry - 0.62 * s - f * 0.75)
    t3 = (rx - 1.05 * s, ry - 0.12 * s - f * 0.4)
    n1 = (rx - 0.52 * s, ry - 0.46 * s - f * 0.5)
    n2 = (rx - 0.78 * s, ry - 0.20 * s - f * 0.35)
    end = (rx - 0.45 * s, ry + 0.30 * s)
    B.poly(rx, ry, *t1, *n1, *t2, *n2, *t3, *end, fill=mem, outline=OUT, width=2)
    for tp in (t1, t2, t3):
        B.line(rx, ry, *tp, fill=bone, width=2)
    if claw:
        B.poly(t1[0] - 0.8, t1[1] + 1.2, t1[0] + 0.4, t1[1] - 3.2, t1[0] + 1.6, t1[1] + 1.0, fill=claw, outline=OUT, width=1)


def _art_chick(B, st, t, ph, mouth, blink):
    col = ("#ffe066", "#ffd23f", "#ffc300")[st]
    wing = ("#ffd23f", "#ffb703", "#f48c06")[st]
    bb = (0, -1.5, -3.5)[st]                      # bottom of the body (legs show below it)
    sway = math.sin(t * 0.1)
    if st == 1:
        for i, c in enumerate(("#e85d04", "#f48c06", "#ffb703")):
            _leaf(B, -8, bb - 11, -15 - i, bb - 14 - i * 4 + sway, 3, c)
    elif st == 2 and B.prime:                      # PRIME: a long emerald rooster tail with golden eye spots
        cols = ("#064e3b", "#0f9d6a", "#2ec4b6", "#1d4ed8", "#10b981", "#0f766e", "#3b82f6")
        for i, c in enumerate(cols):
            a = math.radians(12 + i * 12)
            ex = -8 - (25 + (i % 2) * 4) * math.cos(a) - sway * 0.6
            ey = bb - 12 - (29 + (i % 2) * 4) * math.sin(a)
            _leaf(B, -8, bb - 12, ex, ey, 4.4, c)
            B.oval(ex - 1.7, ey - 1.7, ex + 1.7, ey + 1.7, fill="#ffd166", outline=OUT, width=1)
            B.oval(ex - 0.7, ey - 0.7, ex + 0.7, ey + 0.7, fill="#1d4ed8", outline="")
    elif st == 2:
        cols = ("#e63946", "#ff9f1c", "#2ec4b6", "#9d4edd", "#4cc9f0")
        for i, c in enumerate(cols):
            a = math.radians(30 + i * 15)
            _leaf(B, -8, bb - 12, -8 - 21 * math.cos(a) - sway * 0.6, bb - 12 - 26 * math.sin(a), 4.2, c)
    legc = "#ff9f1c"
    for sx_ in (-3.5, 3.5):
        B.line(sx_, bb - 1, sx_, 0, fill=legc, width=2 if st < 2 else 3)
        for tx in (-2, 0, 2):
            B.line(sx_, 0, sx_ + tx + 2, 1, fill=legc, width=2)
        if st == 2:
            B.poly(sx_ - 2.5, bb - 3, sx_ - 5.5, bb - 2, sx_ - 2.5, bb - 1, fill="#e9ecef", outline=OUT, width=1)
    w = 8 + st * 1.6
    B.oval(-w, bb - 14 - st * 3, w, bb, fill=col, outline=OUT, width=2)
    B.oval(-w * 0.55, bb - 7 - st, w * 0.6, bb - 0.5, fill=("#fff3b0", "#ffe08a", "#ffe8a3")[st], outline="")
    B.oval(-w + 1.5, bb - 11 - st * 2, 1.5 + st, bb - 3, fill=wing, outline=OUT, width=1)
    if st == 2:                                    # puffed chest feathers
        for i in range(3):
            B.poly(w - 1, bb - 12 + i * 3, w + 3, bb - 9 + i * 3, w - 2, bb - 8 + i * 3, fill=col, outline=OUT, width=1)
    hx = 2 + st * 1.5
    hy = bb - 15 - st * 4
    r = 5.6 + st * 0.5
    if B.prime and st == 2:                         # golden hackle feathers flaring round the neck
        for i, c in enumerate(("#f77f00", "#ffb703", "#ffd166", "#ffb703", "#f77f00")):
            _leaf(B, hx - 3 + i * 2.2, hy + r - 2, hx - 10 + i * 4.2, hy + r + 9 - abs(i - 2) * 1.2 + sway * 0.5, 2.6, c)
    B.oval(hx - r, hy - r, hx + r, hy + r, fill=col, outline=OUT, width=2)
    if st == 0:                                     # baby fluff
        B.poly(hx - 1, hy - r + 0.5, hx, hy - r - 4, hx + 1.5, hy - r + 0.5, fill=col, outline=OUT, width=1)
        B.poly(hx + 1, hy - r + 0.5, hx + 3, hy - r - 3, hx + 3.5, hy - r + 1, fill=col, outline=OUT, width=1)
    elif st == 1:
        for cx in (-1, 2):
            B.oval(hx + cx - 1.7, hy - r - 3.5, hx + cx + 1.7, hy - r + 1, fill="#e63946", outline=OUT, width=1)
    else:
        for i, cx in enumerate((-2.5, 0, 2.5, 5)):
            B.oval(hx + cx - 2, hy - r - 5 + abs(i - 1.5) * 1.2, hx + cx + 2, hy - r + 1, fill="#e63946", outline=OUT, width=1)
        B.oval(hx + r - 0.5, hy + 1.5, hx + r + 3, hy + 8, fill="#e63946", outline=OUT, width=1)      # wattle
    bx = hx + r - 0.5
    B.poly(bx, hy - 1.7, bx + 5, hy - 0.8 - mouth * 0.5, bx, hy + 0.3, fill="#ff9f1c", outline=OUT, width=1)
    B.poly(bx, hy + 0.5, bx + 4, hy + 1.6 + mouth * 0.7, bx, hy + 2.4, fill="#ff9f1c", outline=OUT, width=1)
    if st == 0:
        B.oval(hx + 0.5, hy + 1, hx + 3.2, hy + 3.4, fill="#ff9ecb", outline="", stipple="gray50")
    if blink:
        B.line(hx + 1, hy - 1.5, hx + 4, hy - 1.5, fill="#000000", width=2)
    else:
        B.oval(hx + 1.2, hy - 3, hx + 3.8, hy - 0.4, fill="#000000", outline="")
        B.oval(hx + 1.2 + 1, hy - 2.6, hx + 2.1 + 1, hy - 1.7, fill="#ffffff", outline="")
    if st == 2:                                     # golden crown of a rooster king
        B.poly(hx - 3, hy - r - 4.5, hx - 3, hy - r - 9, hx - 1, hy - r - 6, hx + 0.5, hy - r - 10, hx + 2, hy - r - 6,
               hx + 4, hy - r - 9, hx + 4, hy - r - 4.5, fill="#ffd166", outline=OUT, width=1)


def _art_bunny(B, st, t, ph, mouth, blink):
    fur = ("#fffaf2", "#f1e9dc", "#e8efff")[st]
    shade = ("#ece3d4", "#ddd2c0", "#cbd8f5")[st]
    sway = math.sin(t * 0.05) * 1.5
    el = (13, 17, 21)[st]                           # ear length
    s2 = st * 1.2
    B.oval(-(15 + st), -11 - st, -8, -2, fill="#ffffff", outline=OUT, width=1)               # fluffy tail
    B.oval(-11 - s2, -4, -1, 1, fill=fur, outline=OUT, width=2)                              # hind foot
    B.oval(-10 - s2, -15 - st, 10 + s2, -1, fill=fur, outline=OUT, width=2)
    B.oval(-6, -9, 6, -1, fill=shade, outline="")
    B.oval(5, -4, 12, 1, fill=fur, outline=OUT, width=2)                                     # front paw
    hy = -19 - st
    B.oval(-3, hy - 6.5, 10.5, hy + 6.5, fill=fur, outline=OUT, width=2)
    for ex in (-1, 4.5):
        top = hy - 5 - el
        B.oval(ex - 2.6 + sway * 0.3, top, ex + 2.8, hy - 4, fill=fur, outline=OUT, width=2)
        B.oval(ex - 1.2 + sway * 0.3, top + 3, ex + 1.5, hy - 6, fill="#ff9ecb", outline="")
    if st >= 1:
        B.poly(-1.5, hy + 5.2, 9.5, hy + 6, 9.5, hy + 9, -1.5, hy + 8.2, fill="#e63946", outline=OUT, width=1)   # scarf
        B.poly(1, hy + 8, -1.5, hy + 14, 3.5, hy + 12.5, fill="#e63946", outline=OUT, width=1)
    if st == 2:
        B.poly(-4, -14, -14, -2 + math.sin(t * 0.12) * 2, -5, -1, fill="#3a0ca3", outline=OUT, width=1)  # little cape
        B.oval(0.5, hy - 9.5 - el * 0.0, 5, hy - 5, fill="#ffd166", outline=OUT, width=1)
        B.oval(1.9, hy - 10, 6.4, hy - 5.4, fill=fur, outline="")
        for i in range(3):
            a = t * 0.06 + i * 2.094
            B.text(4 + 17 * math.cos(a), hy - 9 + 7 * math.sin(a), "\u2726", 6, fill="#ffe066")
    if B.prime and st == 2:                         # cherry blossoms in the ears
        for fx, fy, fr in ((4.6, hy - 15, 2.3), (-1, hy - 19, 1.8)):
            for k in range(5):
                a = k * 1.2566 + 0.4
                px, py = fx + math.cos(a) * fr, fy + math.sin(a) * fr
                B.oval(px - fr * 0.75, py - fr * 0.75, px + fr * 0.75, py + fr * 0.75, fill="#ffb3c6", outline=OUT, width=1)
            B.oval(fx - fr * 0.4, fy - fr * 0.4, fx + fr * 0.4, fy + fr * 0.4, fill="#ffd166", outline="")
    if blink:
        B.line(4.8, hy - 1.5, 8, hy - 1.5, fill="#000000", width=2)
    else:
        B.oval(4.8, hy - 3, 7.5, hy - 0.3, fill="#000000", outline="")
        B.oval(5.8, hy - 2.6, 6.7, hy - 1.7, fill="#ffffff", outline="")
    B.oval(8.6, hy + 0.5, 11, hy + 2.8, fill="#ff6f9a", outline="")
    B.oval(2, hy + 1.5, 5.5, hy + 4, fill="#ffb3c6", outline="", stipple="gray50")
    if mouth:
        B.oval(7.5, hy + 3, 10.5, hy + 6.2, fill="#7a1f3d", outline="")


def _art_duck(B, st, t, ph, mouth, blink):
    sw = math.sin(ph) * 1.5
    body = ("#ffd166", "#fff3c4", "#fffffe")[st]
    head = ("#ffd166", "#fff3c4", "#2a9d8f")[st]
    wing = ("#f4b942", "#8ecae6", "#219ebc")[st]
    if st == 2:                                     # royal red cape
        B.poly(-9 + sw, -13, -17 + sw, -7, -13 + sw, -1, 0 + sw, -3, fill="#c1121f", outline=OUT, width=1)
    if B.prime and st == 2:                         # a fan of golden tail plumes
        for i, c in enumerate(("#f2a900", "#ffd23f", "#fff0a6")):
            _leaf(B, -10 + sw, -8, -21 + sw - i, -12 - i * 5, 3.0, c, width=1)
    B.poly(-10 + sw, -9, -17 + sw, -15 - st * 2, -11 + sw, -3, fill=body, outline=OUT, width=2)      # tail tuft
    for dx in (-3, 3):
        B.oval(dx - 2.5 + sw, -2, dx + 3 + sw, 1, fill="#ff9f1c", outline=OUT, width=1)               # webbed feet
    B.oval(-11 + sw, -13, 11 + sw, -1, fill=body, outline=OUT, width=2)
    B.oval(-6 + sw, -10, 3 + sw, -3, fill=wing, outline=OUT, width=1)
    if B.prime and st == 2:                         # polished metal shine
        B.oval(-9 + sw, -12.4, 5 + sw, -10.2, fill="#fff0a6", outline="", stipple="gray50")
        for i in range(3):
            B.line(-5 + i * 2.4 + sw, -9, -4 + i * 2.4 + sw, -4.4, fill="#fff0a6", width=1)
    if st >= 1:
        for i in range(3):
            B.oval(-8 + i * 2.6 + sw, -5, -4.2 + i * 2.6 + sw, -1.5, fill=wing, outline=OUT, width=1)
    if st == 2:                                     # fluffy white ermine collar
        B.oval(0 + sw, -16, 11 + sw, -9, fill="#fffffd", outline=OUT, width=1)
        for i in range(4):
            B.oval(1.5 + i * 2.4 + sw, -13.5, 3.5 + i * 2.4 + sw, -11.5, fill="#212529", outline="")
    hx = 1 + sw
    B.oval(hx, -24 - st, hx + 11, -12 - st, fill=head, outline=OUT, width=2)
    if B.prime and st == 2:
        B.oval(hx + 1.5, -23.2 - st, hx + 7, -20.6 - st, fill="#fff0a6", outline="", stipple="gray50")
    B.poly(hx + 10, -20 - st, hx + 17, -19.2 - st - mouth * 0.5, hx + 10, -17.5 - st, fill="#ff9f1c", outline=OUT, width=1)
    B.poly(hx + 10, -17.2 - st, hx + 16, -16 - st + mouth * 0.6, hx + 10, -15 - st, fill="#ff9f1c", outline=OUT, width=1)
    if st == 2:
        B.oval(hx + 1, -20, hx + 5, -16.5, fill="#ffffff", outline="", stipple="gray25")
    if st == 1:
        B.poly(hx + 4, -24 - st, hx + 6, -29.5 - st, hx + 8, -24 - st, fill=head, outline=OUT, width=1)
    if st == 2:
        B.poly(hx + 2, -25, hx + 2.5, -31, hx + 4.5, -27, hx + 6, -31.5, hx + 7.5, -27, hx + 9.5, -30.5, hx + 9.5, -25,
               fill="#ffd166", outline=OUT, width=1)
        B.oval(hx + 5.2, -29.5, hx + 6.8, -28, fill="#e63946", outline="")
    if blink:
        B.line(hx + 5, -20 - st, hx + 8, -20 - st, fill="#000000", width=2)
    else:
        B.oval(hx + 5.2, -21.4 - st, hx + 7.8, -18.8 - st, fill="#000000", outline="")
        B.oval(hx + 6.2, -21 - st, hx + 7, -20.2 - st, fill="#ffffff", outline="")


def _art_dragon(B, st, t, ph, mouth, blink):
    body = ("#52b788", "#2ec4b6", "#1b7a4d")[st]
    dark = ("#2d6a4f", "#168f86", "#0b3d26")[st]
    belly = ("#d8f3dc", "#caf0f8", "#ffd166")[st]
    mem = ("#95d5b2", "#74c69d", "#c1121f")[st]
    farm = ("#74c69d", "#52b788", "#8f0e18")[st]
    flap = math.sin(t * 0.35) * (3 + 2 * st)
    sw = math.sin(t * 0.1) * (2 + st)
    tl = (11, 16, 22)[st]
    ws = (11, 16, 24)[st]
    if B.sup:
        ws *= 1.25                                   # a super dragon has a bigger, stronger wingspan
        flap *= 1.25
    # tail
    B.poly(-8, -12, -8 - tl * 0.5, -11 + sw * 0.4, -8 - tl, -8 + sw, -8 - tl - (4 + st), -11 + sw, -8 - tl - (1 + st), -6.5 + sw,
           -8 - tl - (4 + st), -3 + sw, -8 - tl, -5 + sw, -8 - tl * 0.5, -3.5 + sw * 0.4, -8, -2, fill=body, outline=OUT, width=2)
    if B.prime and st == 2:                          # spines running down the tail
        for u in (0.12, 0.3, 0.48, 0.66, 0.84):
            if u < 0.5:
                tx, ty = -8 - 11 * u / 0.5, -12 + (1 + sw * 0.4) * u / 0.5
            else:
                tx, ty = -19 - 11 * (u - 0.5) / 0.5, -11 + sw * 0.4 + (3 + sw * 0.6) * (u - 0.5) / 0.5
            sz_ = 4.2 - u * 1.8
            B.poly(tx - 1.6, ty + 0.8, tx - 0.4, ty - sz_, tx + 1.6, ty + 0.6, fill="#ffd167", outline=OUT, width=1)
    # far wing
    _wing(B, 4, -14, ws * 0.8, flap * 0.8, farm, dark)
    # legs
    B.oval(-8.5, -7, -2.5, 0, fill=dark, outline=OUT, width=2)
    B.oval(2.5, -7, 9, 0, fill=dark, outline=OUT, width=2)
    for fx in (-4, -1.5, 5.5, 8):
        B.poly(fx - 0.8, -0.5, fx + 0.2, 1.8, fx + 1.2, -0.5, fill="#fff3b0", outline="")
    # body
    B.oval(-12, -17, 12, -2, fill=body, outline=OUT, width=2)
    B.oval(-6.5, -12, 8, -2, fill=belly, outline="")
    if st:
        for i in range(2 + st):
            yy = -10 + i * 2.6
            B.line(-4, yy, 6, yy, fill="#e0a458" if st == 2 else "#9bdeac", width=1)
    if B.prime and st == 2:                          # rows of overlapping scales
        for row, yy in enumerate((-15.2, -12.8)):
            for x in range(-9, 10, 3):
                x += 1.5 * (row % 2)
                B.line(x - 1.4, yy - 0.9, x, yy + 0.8, x + 1.4, yy - 0.9, fill="#8d0213", width=1)
        for x in (-10, 10):
            for yy in (-9.5, -6.5):
                B.line(x - 1.4, yy - 0.9, x, yy + 0.8, x + 1.4, yy - 0.9, fill="#8d0213", width=1)
    # back spines
    n = 3 + st * 2 + (4 if B.prime else 0)
    for i in range(n):
        x0 = -9 + i * (15 / max(1, n - 1))
        top = -17 + (x0 / 12) ** 2 * 3.5
        B.poly(x0 - 1.8, top + 1.2, x0, top - 3.5 - st * 1.2 - (2.5 if B.prime else 0), x0 + 1.8, top + 1.2, fill="#ffd167", outline=OUT, width=1)
    # near wing
    _wing(B, -3, -15, ws, flap, mem, dark, claw="#fff3b0" if st else None)
    # neck + head
    B.oval(2, -24, 11, -10, fill=body, outline=OUT, width=2)
    hx, hy = 3, -30 - st
    B.oval(hx, hy, hx + 14 + st, hy + 13 + st, fill=body, outline=OUT, width=2)
    B.oval(hx + 9, hy + 5, hx + 20 + st * 2, hy + 12 + st, fill=body, outline=OUT, width=2)       # snout
    B.oval(hx + 16 + st * 2, hy + 7, hx + 17.8 + st * 2, hy + 8.8, fill=dark, outline="")           # nostril
    if mouth > 0:
        B.oval(hx + 12, hy + 10.5, hx + 20 + st * 2, hy + 14.5 + st, fill="#ff6d00", outline=OUT, width=1)
        B.oval(hx + 14, hy + 11.5, hx + 18 + st * 2, hy + 13.8 + st, fill="#ffd23f", outline="")
    else:
        B.line(hx + 12, hy + 11, hx + 19 + st * 2, hy + 11.5, fill=OUT, width=1)
    hc = "#fff3b0"
    B.poly(hx + 2, hy + 1.5, hx - 2 - st * 2, hy - 7 - st * 3, hx + 6.5, hy + 0.5, fill=hc, outline=OUT, width=1)
    if st:
        B.poly(hx + 7, hy + 0.5, hx + 6.5 - st, hy - 8 - st * 3, hx + 11, hy + 1.5, fill=hc, outline=OUT, width=1)
    if B.prime and st == 2:                          # long swept-back horns and a spiked snout ridge
        B.poly(hx - 4.5, hy - 10.5, hx - 13, hy - 17, hx - 3, hy - 14.5, fill=hc, outline=OUT, width=1)
        B.poly(hx + 4.5, hy - 11.5, hx - 1.5, hy - 20, hx + 7, hy - 14.5, fill=hc, outline=OUT, width=1)
        for i in range(3):
            sx0 = hx + 12 + i * 3.6
            B.poly(sx0 - 1.1, hy + 5.8, sx0 + 0.2, hy + 2.6, sx0 + 1.5, hy + 5.6, fill="#ffd167", outline=OUT, width=1)
    if st == 2:                                      # cheek spikes and glowing eye
        B.poly(hx + 1, hy + 8, hx - 4, hy + 11, hx + 3, hy + 12, fill="#ffd167", outline=OUT, width=1)
    ec = ("#000000", "#000000", "#ffd60a")[st]
    if blink:
        B.line(hx + 7, hy + 6, hx + 11, hy + 6, fill="#000000", width=2)
    else:
        B.oval(hx + 7, hy + 3.5, hx + 11, hy + 8, fill=ec, outline=OUT, width=1)
        B.oval(hx + 8.7, hy + 4.3, hx + 9.7, hy + 7, fill="#000000", outline="")
    B.oval(hx + 3.5, hy + 8, hx + 6.5, hy + 10.5, fill="#ff9ecb", outline="", stipple="gray50")


def _art_phoenix(B, st, t, ph, mouth, blink):
    yy = -26 + math.sin(t * 0.08) * 4
    flap = math.sin(t * 0.3) * (7 + st * 2)
    cols = ("#ff3b3b", "#ff8c00", "#ffd23f")
    sz = (1.0, 1.25, 1.55)[st]
    if st == 2:                                      # blazing aura
        B.oval(-34, yy - 30, 34, yy + 22, fill="#ff7b00", outline="", stipple="gray12")
        B.oval(-22, yy - 20, 24, yy + 14, fill="#ffb703", outline="", stipple="gray12")
    # long streaming tail feathers
    nt = (3, 5, 7)[st]
    for i in range(nt):
        a = (i - (nt - 1) / 2) * 0.17
        ln = (20 + i % 2 * 5) * sz
        _leaf(B, -8, yy + 1, -8 - ln * math.cos(a) - math.sin(t * 0.2 + i) * 1.5, yy + 4 + ln * math.sin(a) * 0.9 + i * 0.5 + math.sin(t * 0.2 + i) * 2.5,
              2.8 * sz, cols[i % 3], width=1)
    # far wing then body then near wing
    wl = 22 * sz
    for sg, c1, c2 in ((1, "#e8590c", "#ffa94d"), (-1, "#ff8c00", "#ffd23f")):
        pass
    def wing(far):
        k = 0.78 if far else 1.0
        dx = 5 if far else 0
        c = ("#e8590c", "#ff8c00") if far else ("#ff8c00", "#ffd23f")
        if B.sup:
            _feather_wing(B, dx, yy, wl, flap, far, t)
            return
        for j in range(4 + st):
            a = -0.2 + j * 0.34
            L = (wl - j * 2.2) * k
            tx = dx - 2 - L * math.cos(a + 0.55) - 1
            ty = yy - 4 - L * math.sin(a + 0.55) - flap * (0.4 + j * 0.15) * k
            _leaf(B, dx + 0, yy - 3, tx, ty, 4.2 * sz * k, c[j % 2] if j % 3 else cols[0], width=1)
    wing(True)
    B.oval(-11, yy - 8, 10, yy + 6, fill="#ff5d2a", outline=OUT, width=2)
    B.oval(-6, yy - 3, 8, yy + 5, fill="#ffb347", outline="")
    for i in range(2 + st):
        B.poly(-3 + i * 3.4, yy + 5, -2 + i * 3.4, yy + 10 + math.sin(t * 0.3 + i), -1 + i * 3.4 + 1.5, yy + 5, fill="#ffb703", outline=OUT, width=1)  # talons / flame feet
    wing(False)
    B.oval(2, yy - 17, 14, yy - 5, fill="#ff5d2a", outline=OUT, width=2)
    for i in range(2 + st):
        _leaf(B, 5 + i * 2.2, yy - 16, 3 - i * 2.4 + math.sin(t * 0.3 + i) * 1.2, yy - 23 - i * 3 - st * 2, 2.3, cols[i % 3], width=1)
    B.poly(13, yy - 13, 19, yy - 11.5 + mouth * 0.4, 13, yy - 9.5, fill="#ffd23f", outline=OUT, width=1)
    if blink:
        B.line(7.5, yy - 12, 11, yy - 12, fill="#000000", width=2)
    else:
        B.oval(7.5, yy - 14, 11, yy - 10.5, fill="#fff3b0" if st == 2 else "#ffffff", outline=OUT, width=1)
        B.oval(9, yy - 13.2, 10.6, yy - 11.2, fill="#000000", outline="")
    if B.prime and st == 2:                          # blue fire licking off the crest and the belly
        for i, c in enumerate(("#1d4ed8", "#38bdf8", "#e0f2fe", "#7dd3fc")):
            fl = math.sin(t * 0.3 + i * 1.3)
            _leaf(B, 5 + i * 2.2, yy - 16, 1 + i * 3.6 + fl * 1.5, yy - 30 - i * 2.2 + fl * 1.5, 2.3, c, width=1)
        for i, c in enumerate(("#38bdf8", "#e0f2fe", "#38bdf8")):
            fl = math.sin(t * 0.35 + i * 1.7)
            _leaf(B, -4 + i * 4.5, yy + 5, -5 + i * 4.5 + fl, yy + 15 + fl * 1.5, 2.0, c, width=1)



PET_ART = {"chick": _art_chick, "bunny": _art_bunny, "duck": _art_duck, "dragon": _art_dragon, "phoenix": _art_phoenix}


# ======================================================================================================
#   PRIME and SUPER EVOLVED pets. A Prime pet is an adult with its own evolved look (see the PRIME section). A Super pet is the final
#   form: 3x the size of an adult, with its own colours, an aura, a halo and a pile of tricks.
#   (The body is the adult art re-coloured by _remap, with a new back layer and front layer on top.)
# ======================================================================================================
import colorsys
from functools import lru_cache

SUPER_COL = {                                     # effect colours per pet
    "chick": ("#ffd23f", "#ff9f1c", "#fff3b0", "#e63946"),
    "bunny": ("#c7d2fe", "#a5b4fc", "#fef08a", "#f9a8d4"),
    "duck": ("#4cc9f0", "#caf0f8", "#60a5fa", "#ffffff"),
    "dragon": ("#52b788", "#ffd167", "#c1121f", "#fff3b0"),
    "phoenix": ("#ff8c00", "#ffd23f", "#fff3b0", "#e63946"),
}
_CENTER = {"chick": (0, -17), "bunny": (0, -20), "duck": (0, -14), "dragon": (0, -19), "phoenix": (0, -26)}
_HEAD = {"chick": (6, -27), "bunny": (4, -21), "duck": (6.5, -20), "dragon": (11, -25), "phoenix": (9, -37)}
_RAD = {"chick": 22, "bunny": 30, "duck": 22, "dragon": 30, "phoenix": 36}


def _rgbhex(r, g, b):
    return "#%02x%02x%02x" % tuple(int(max(0.0, min(1.0, v)) * 255 + 0.5) for v in (r, g, b))


def _hue(t, off=0.0, s=0.55, v=1.0):
    return _rgbhex(*colorsys.hsv_to_rgb((t * 0.004 + off) % 1.0, s, v))


def _sc(B, c, i=0):
    """A colour, or a rainbow colour when the pet is SHINY."""
    return _hue(B.tt, i * 0.17) if B.shiny else c


@lru_cache(maxsize=8192)
def _remap(kind, shiny, hq, c):
    """A normal super pet keeps its ADULT colours. A SHINY one gets a rainbow hue shift on top of them."""
    if not shiny or len(c) != 7 or c[0] != "#" or c in ("#000000", "#ffffff", "#fffffe", "#fffffd"):
        return c
    try:
        r, g, b = (int(c[i:i + 2], 16) / 255.0 for i in (1, 3, 5))
    except ValueError:
        return c
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    if v < 0.2:
        return c
    if s > 0.15:
        h = (h + hq / 48.0) % 1.0
    elif v > 0.45:
        h, s = hq / 48.0, 0.28
    return _rgbhex(*colorsys.hsv_to_rgb(h % 1.0, min(1.0, s), v))


def _super_rm(kind, shiny, t):
    hq = int((t * 0.004 % 1.0) * 48)
    return lambda c: _remap(kind, shiny, hq, c)


def _aura(B, cx, cy, rx, ry, cols, t):
    pulse = 1 + 0.05 * math.sin(t * 0.11)
    for i, c in enumerate(cols):
        s = pulse * (1 - i * 0.24)
        B.oval(cx - rx * s, cy - ry * s, cx + rx * s, cy + ry * s, fill=_sc(B, c, i), outline="", stipple=("gray12", "gray25", "gray12")[i % 3])


def _rays(B, cx, cy, r0, r1, n, t, col, spin=0.01, w=0.1):
    for i in range(n):
        a = t * spin + i * 2 * math.pi / n
        B.poly(cx + math.cos(a - w) * r0, cy + math.sin(a - w) * r0, cx + math.cos(a) * r1, cy + math.sin(a) * r1,
               cx + math.cos(a + w) * r0, cy + math.sin(a + w) * r0, fill=col, outline="", stipple="gray25")


def _sparkle(B, x, y, r, col, w=0.28):
    B.poly(x, y - r, x + r * w, y - r * w, x + r, y, x + r * w, y + r * w, x, y + r, x - r * w, y + r * w, x - r, y, x - r * w, y - r * w,
           fill=col, outline="")


def _orbit(B, cx, cy, rx, ry, n, t, col, core, r=2.2, spin=0.035):
    for i in range(n):
        a = t * spin + i * 2 * math.pi / n
        x, y = cx + math.cos(a) * rx, cy + math.sin(a) * ry
        B.oval(x - r * 1.9, y - r * 1.9, x + r * 1.9, y + r * 1.9, fill=col, outline="", stipple="gray25")
        B.oval(x - r, y - r, x + r, y + r, fill=core, outline=OUT, width=1)
        _sparkle(B, x, y, r * 1.5, "#ffffff")


def _crescent(B, cx, cy, r, dx, col):
    """A crescent moon that opens to the right. dx is how far the inner circle is pushed right."""
    n = 18
    pts = []
    for i in range(n + 1):
        a = math.pi / 2 + i / n * math.pi
        pts += [cx + r * math.cos(a), cy + r * math.sin(a)]
    r2 = math.hypot(dx, r)
    b1 = math.atan2(r, -dx)
    for i in range(n + 1):
        a = b1 + i / n * (2 * math.pi - 2 * b1)
        pts += [cx + dx + r2 * math.cos(a), cy + r2 * math.sin(a)]
    B.poly(*pts, fill=col, outline="")


def _bolt(B, x0, y0, x1, y1, rng, col, glow, w=2):
    pts = [x0, y0]
    for i in range(1, 5):
        u = i / 5
        pts += [x0 + (x1 - x0) * u + rng.uniform(-5, 5), y0 + (y1 - y0) * u]
    pts += [x1, y1]
    B.line(*pts, fill=glow, width=w * 2.6)
    B.line(*pts, fill=col, width=w)


# ---------------------------------------------------------------- PRIME: each pet's own evolved look
#   chick -> Sunrise Rooster (ember plumage, emerald tail)      bunny   -> Sakura Spirit (blossom pink, falling petals)
#   duck  -> Golden Duck (solid gold, sparkling)                dragon  -> Scarlet Dragon (scales, dark red horns + spines)
#   phoenix -> Blue Flame Phoenix (blue fire)
# The adult art is drawn with a colour swap (B.rm) and B.prime=True, which makes the art functions add the extra parts.
_PRIME_MAP = {
    "chick": {"#ffc300": "#ff8c1a", "#f48c06": "#c1121f", "#ff9f1c": "#ffd23f", "#e63946": "#9d0208"},
    "bunny": {"#e8efff": "#ffd1e3", "#cbd8f5": "#f4a6c6", "#3a0ca3": "#b5179e", "#e63946": "#9d4edd"},
    "duck": {"#fffffe": "#ffcb2e", "#2a9d8f": "#f2a900", "#219ebc": "#b97a00", "#fffffd": "#fff0a6",
             "#ffd166": "#fff7c2", "#c1121f": "#8b1e3f", "#ff9f1c": "#f07c00"},
    "dragon": {"#1b7a4d": "#d90429", "#0b3d26": "#5c0a14", "#ffd166": "#f6b26b", "#c1121f": "#a4161a",
               "#8f0e18": "#6a0d14", "#fff3b0": "#5a0a12", "#ffd167": "#5a0a12", "#ff9ecb": "#ff758f"},
}


@lru_cache(maxsize=2048)
def _phoenix_prime_color(c):
    """Fire colours -> blue fire (reds go deep blue, yellows go icy white-blue)."""
    if len(c) != 7 or c[0] != "#" or c in ("#000000", "#ffffff"):
        return c
    try:
        r, g, b = (int(c[i:i + 2], 16) / 255.0 for i in (1, 3, 5))
    except ValueError:
        return c
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    if v < 0.2 or s < 0.25:
        return c
    hh = h if h < 0.5 else h - 1.0
    if -0.08 <= hh < 0.2:
        if hh > 0.1:
            s, v = s * 0.45, 1.0
        elif hh > 0.05:
            s *= 0.8
        return _rgbhex(*colorsys.hsv_to_rgb((0.60 - hh * 0.5) % 1.0, s, v))
    return c


def _prime_rm(kind):
    if kind == "phoenix":
        return _phoenix_prime_color
    mp = _PRIME_MAP.get(kind, {})
    return lambda c: mp.get(c, c)


def _glow(B, cx, cy, rx, ry, c1, c2, t):
    p = 1 + 0.05 * math.sin(t * 0.09)
    B.oval(cx - rx * p, cy - ry * 0.95 * p, cx + rx * p, cy + ry * 0.95 * p, fill=c1, outline="", stipple="gray12")
    B.oval(cx - rx * 0.72 * p, cy - ry * 0.7 * p, cx + rx * 0.72 * p, cy + ry * 0.7 * p, fill=c2, outline="", stipple="gray12")


def _fire_licks(B, cx, cy, r, n, t, cols):
    for i in range(n):
        a = i * 2 * math.pi / n + 0.3
        L = r * (0.42 + 0.18 * math.sin(t * 0.2 + i * 1.7))
        x0, y0 = cx + math.cos(a) * r * 0.62, cy + math.sin(a) * r * 0.62 * 0.9
        x1, y1 = cx + math.cos(a) * (r * 0.62 + L), cy + math.sin(a) * (r * 0.62 + L) * 0.9 - 2
        _leaf(B, x0, y0, x1, y1, 2.6, cols[i % len(cols)], width=1)


def _rise(B, n, t, x0, dx, rise, col, core, r=1.6, sway=3.0, speed=0.5):
    """Little embers drifting upward."""
    for i in range(n):
        y = -4 - ((t * speed + i * rise / n) % rise)
        x = x0 + i * dx + math.sin(t * 0.15 + i * 1.9) * sway
        B.oval(x - r * 1.6, y - r * 1.6, x + r * 1.6, y + r * 1.6, fill=col, outline="", stipple="gray25")
        B.oval(x - r * 0.7, y - r * 0.7, x + r * 0.7, y + r * 0.7, fill=core, outline="")


def _pb_chick(B, t):
    cx, cy = _CENTER["chick"]
    _glow(B, cx, cy, 24, 24, "#ff9f1c", "#ffd23f", t)


def _pb_bunny(B, t):
    cx, cy = _CENTER["bunny"]
    _glow(B, cx, cy, 30, 30, "#ffc2d9", "#ffe5ee", t)


def _pb_duck(B, t):
    cx, cy = _CENTER["duck"]
    _glow(B, cx, cy, 25, 24, "#ffd23f", "#fff3b0", t)
    _rays(B, cx, cy, 14, 32, 10, t, "#fff3b0", spin=0.012, w=0.08)


def _pb_dragon(B, t):
    cx, cy = _CENTER["dragon"]
    _glow(B, cx, cy, 30, 30, "#9d0208", "#ff6d00", t)


def _pb_phoenix(B, t):
    cx, cy = _CENTER["phoenix"]
    _glow(B, cx, cy, 40, 38, "#1d4ed8", "#7dd3fc", t)
    _fire_licks(B, cx - 2, cy - 4, 36, 11, t, ("#1d4ed8", "#38bdf8", "#7dd3fc"))


def _pf_chick(B, t):
    _orbit(B, 0, -20, 24, 16, 3, t, "#ff9f1c", "#fff3b0", r=1.5, spin=0.05)


def _pf_bunny(B, t):
    for i in range(6):                                        # blossom petals drifting down
        ph = (t * 0.012 + i / 6.0) % 1.0
        x = -24 + i * 9.5 + math.sin(t * 0.06 + i * 1.9) * 5
        y = -54 + ph * 54
        B.oval(x - 1.9, y - 1.2, x + 1.9, y + 1.2, fill="#ffb3c6", outline="")
        B.oval(x - 0.8, y - 0.5, x + 0.9, y + 0.5, fill="#fff0f5", outline="")


def _pf_duck(B, t):
    for i, (x, y, r) in enumerate(((-18, -30, 4.2), (16, -36, 3.6), (20, -12, 3.2), (-22, -12, 3.8), (2, -47, 3.4))):
        _sparkle(B, x, y, r * (0.45 + 0.55 * abs(math.sin(t * 0.1 + i * 1.3))), "#fff7b0")


def _pf_dragon(B, t):
    _rise(B, 5, t, -14, 7, 48, "#ff6d00", "#ffd23f", r=1.5)


def _pf_phoenix(B, t):
    _rise(B, 6, t, -22, 8, 56, "#38bdf8", "#e0f2fe", r=1.7, sway=4.0, speed=0.6)


PRIME_BACK = {"chick": _pb_chick, "bunny": _pb_bunny, "duck": _pb_duck, "dragon": _pb_dragon, "phoenix": _pb_phoenix}
PRIME_FRONT = {"chick": _pf_chick, "bunny": _pf_bunny, "duck": _pf_duck, "dragon": _pf_dragon, "phoenix": _pf_phoenix}


# ---------------------------------------------------------------- SUPER 3D helpers (volume shading, layered wings, details)
def _hx(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def _mixc(a, b, u):
    """Blend two #rrggbb colours (u = 0 -> a, u = 1 -> b)."""
    ra, rb = _hx(a), _hx(b)
    return "#%02x%02x%02x" % tuple(int(ra[i] + (rb[i] - ra[i]) * u) for i in range(3))


def _lit(c, u):
    return _mixc(c, "#ffffff", u)


def _drk(c, u):
    return _mixc(c, "#000000", u)


def _lp(a, b, u):
    return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)


def _shade3d(B, cx, cy, rx, ry):
    """Fake volume on a rounded body: a soft shadow low down, a rim of bounce light and a highlight up-front."""
    B.oval(cx - rx * 0.86, cy + ry * 0.28, cx + rx * 0.9, cy + ry * 0.98, fill="#000000", outline="", stipple="gray12")
    B.oval(cx - rx * 0.70, cy + ry * 0.52, cx + rx * 0.72, cy + ry * 0.98, fill="#000000", outline="", stipple="gray12")
    B.oval(cx - rx * 0.55, cy - ry * 0.92, cx + rx * 0.35, cy - ry * 0.32, fill="#ffffff", outline="", stipple="gray25")
    B.oval(cx - rx * 0.30, cy - ry * 0.85, cx + rx * 0.05, cy - ry * 0.55, fill="#ffffff", outline="", stipple="gray50")


def _wing3d(B, rx, ry, s, f, mem, bone, claw=None):
    """A bat wing with real structure: an arm (shoulder-elbow-wrist), four fingers, membrane panels in layered tones,
    veins, a rippling scalloped edge, tube-shaped bones with a highlight and knuckles. (rx, ry) shoulder, s size, f flap."""
    t = B.tt
    bone = "#e9cf86"                                        # armoured ivory-gold bones (the skin keeps the adult colour)
    sh = (rx, ry)
    E = (rx - 0.22 * s, ry - 0.50 * s - f * 0.35)
    W = (rx - 0.55 * s, ry - 0.80 * s - f * 0.75)
    tips = [(rx - 0.16 * s, ry - 1.20 * s - f * 1.05),
            (rx - 0.82 * s, ry - 1.00 * s - f * 0.90),
            (rx - 1.14 * s, ry - 0.52 * s - f * 0.55),
            (rx - 1.04 * s, ry + 0.02 * s - f * 0.25),
            (rx - 0.66 * s, ry + 0.34 * s)]
    sc = []
    for i in range(len(tips) - 1):                        # scalloped edge between fingertips, rippling along the wing
        mid = _lp(tips[i], tips[i + 1], 0.5)
        sc.append(_lp(mid, W, 0.40 + 0.05 * math.sin(t * 0.3 - i * 0.9)))
    sil = [sh, E, W, tips[0]]
    for i in range(len(sc)):
        sil += [sc[i], tips[i + 1]]
    pts = []
    for p in sil:
        pts += [p[0], p[1]]
    B.poly(*pts, fill=_drk(mem, 0.38), outline=OUT, width=2)             # darkest layer = the whole silhouette
    B.poly(sh[0], sh[1], E[0], E[1], W[0], W[1], tips[0][0], tips[0][1], fill=_mixc(mem, "#ffffff", 0.08), outline="")   # leading-edge membrane
    # the arm membrane (between arm, body and the trailing finger)
    B.poly(sh[0], sh[1], E[0], E[1], W[0], W[1], tips[4][0], tips[4][1], fill=_mixc(mem, "#000000", 0.12), outline="")
    for i in range(len(sc)):                                              # membrane panels, one tone each
        a, b, m = tips[i], tips[i + 1], sc[i]
        tone = _mixc(mem, "#ffffff", 0.02 + 0.16 * (i % 2)) if i % 2 else _mixc(mem, "#000000", 0.10)
        B.poly(W[0], W[1], a[0], a[1], m[0], m[1], b[0], b[1], fill=tone, outline="")
        a2, m2, b2 = _lp(W, a, 0.62), _lp(W, m, 0.62), _lp(W, b, 0.62)   # lit inner part = a gradient toward the wrist
        B.poly(W[0], W[1], a2[0], a2[1], m2[0], m2[1], b2[0], b2[1], fill=_lit(mem, 0.45), outline="", stipple="gray50")
        a3, m3, b3 = _lp(W, a, 0.30), _lp(W, m, 0.30), _lp(W, b, 0.30)
        B.poly(W[0], W[1], a3[0], a3[1], m3[0], m3[1], b3[0], b3[1], fill=_lit(mem, 0.65), outline="", stipple="gray50")
        # shadow hugging the trailing edge = depth
        B.poly(a[0], a[1], m[0], m[1], b[0], b[1], *_lp(m, W, 0.22), fill=_drk(mem, 0.5), outline="", stipple="gray25")
        v = _lp(W, m, 0.92)
        B.line(W[0], W[1], v[0], v[1], fill=_drk(mem, 0.42), width=1)     # vein
    dk = _drk(bone, 0.45)
    lt = _lit(bone, 0.45)
    B.line(sh[0], sh[1], E[0], E[1], W[0], W[1], fill=dk, width=3)        # arm: dark tube, bone, highlight
    B.line(sh[0], sh[1], E[0], E[1], W[0], W[1], fill=bone, width=2)
    B.line(sh[0] - 0.5, sh[1] - 0.6, E[0] - 0.5, E[1] - 0.6, W[0] - 0.4, W[1] - 0.5, fill=lt, width=1)
    for i, tp in enumerate(tips[:4]):
        w0 = 3 if i < 2 else 2
        B.line(W[0], W[1], tp[0], tp[1], fill=dk, width=w0)
        B.line(W[0], W[1], tp[0], tp[1], fill=bone, width=max(1, w0 - 1))
        B.line(W[0] - 0.3, W[1] - 0.4, tp[0] - 0.3, tp[1] - 0.4, fill=lt, width=1)
    for kx, ky, kr in ((E[0], E[1], 0.055), (W[0], W[1], 0.075)):          # knuckles
        r = kr * s
        B.oval(kx - r, ky - r, kx + r, ky + r, fill=_lit(bone, 0.2), outline=OUT, width=1)
        B.oval(kx - r * 0.5, ky - r * 0.6, kx + r * 0.1, ky - r * 0.1, fill="#ffffff", outline="", stipple="gray50")
    if claw:                                                              # finger-tip claws + a thumb claw at the wrist
        for tp in tips[:3]:
            B.poly(tp[0] - 0.9, tp[1] + 1.0, tp[0] + 0.2, tp[1] - 3.0, tp[0] + 1.5, tp[1] + 0.8, fill=claw, outline=OUT, width=1)
        B.poly(W[0] - 1.2, W[1] + 0.4, W[0] + 0.4, W[1] - 4.2, W[0] + 1.8, W[1] + 0.2, fill=claw, outline=OUT, width=1)


def _feather_wing(B, dx, yy, wl, flap, far, t):
    """A layered feathered wing: long primaries behind, shorter secondaries and short coverts on top. Every feather has a
    centre shaft and a lit strip, and a ripple of motion runs along the wing as it flaps."""
    root = (dx, yy - 3)
    k = 0.8 if far else 1.0
    pal = (("#9a3412", "#c2410c", "#e8590c"), ("#e8590c", "#ff8c00", "#ffb347"), ("#ff8c00", "#ffb347", "#ffd23f"))
    if far:
        pal = tuple(tuple(_drk(c, 0.22) for c in row) for row in pal)
    layers = ((8, 1.00, 0.095, 0.18, 1.30, 0.5, pal[0]),      # count, length, width, theta from, to, flap share, colours
              (7, 0.68, 0.115, 0.30, 1.22, 0.38, pal[1]),
              (6, 0.36, 0.125, 0.42, 1.14, 0.22, pal[2]))
    for li, (n, lf, wf, a0, a1, fs, cols) in enumerate(layers):
        for j in range(n):
            u = j / (n - 1)
            th = a0 + (a1 - a0) * u + math.sin(t * 0.3 - j * 0.55 - li * 0.6) * 0.055
            L = wl * k * lf * (1.0 - 0.10 * abs(u - 0.35))
            tx = root[0] - 2 - L * math.cos(th)
            ty = root[1] - 1 - L * math.sin(th) - flap * (0.25 + 0.75 * u) * fs * 1.6 * k
            c = cols[j % 3]
            _leaf(B, root[0], root[1], tx, ty, wl * wf * k, c, width=1)
            sx, sy = _lp(root, (tx, ty), 0.92)
            B.line(root[0], root[1], sx, sy, fill=_lit(c, 0.5), width=1)                       # shaft
            if li < 2:
                a_, b_ = _lp(root, (tx, ty), 0.28), _lp(root, (tx, ty), 0.82)
                _leaf(B, a_[0], a_[1], b_[0], b_[1], wl * wf * k * 0.36, _lit(c, 0.38), outline="", width=0)   # lit strip
            if li == 0 and not far:                                                            # ember glow at the primary tips
                g = 1.1 + 0.6 * math.sin(t * 0.35 + j)
                B.oval(tx - g * 1.8, ty - g * 1.8, tx + g * 1.8, ty + g * 1.8, fill="#ffd23f", outline="", stipple="gray25")
                B.oval(tx - g * 0.7, ty - g * 0.7, tx + g * 0.7, ty + g * 0.7, fill="#fff3b0", outline="")
    r = 2.0 * k                                                                                # wing joint
    B.oval(root[0] - r, root[1] - r, root[0] + r, root[1] + r, fill="#ffb347", outline=OUT, width=1)


# ---------------------------------------------------------------- SUPER: extra details drawn on top of the (adult-coloured) body
def _sd_chick(B, t):
    hx, hy, r = 5, -26.5, 6.6
    _shade3d(B, 0, -13.5, 11, 10)
    for i in range(3):                                        # golden chest armour chevrons
        y = -18.5 + i * 3.4
        B.line(3.4, y - 1.5, 7.0, y + 1.4, 10.4, y - 1.5, fill=_sc(B, "#b8860b"), width=3)
        B.line(3.4, y - 1.9, 7.0, y + 1.0, 10.4, y - 1.9, fill=_sc(B, "#ffd166", i), width=2)
        B.line(4.2, y - 2.3, 6.4, y - 0.7, fill="#fff7c2", width=1)
    for i in range(4):                                        # armoured feather fringe along the wing
        sw = math.sin(t * 0.12 + i) * 0.7
        _leaf(B, -1.5 - i * 2.4, -9.5, -6.5 - i * 2.6 + sw, -3.0 + i * 0.15, 1.6, _sc(B, ("#ff9f1c", "#ffd166")[i % 2], i), width=1)
    for i, c in enumerate(("#e63946", "#ff7b00", "#ffd23f")):                  # a living flame crest
        fl = math.sin(t * 0.25 + i * 1.6)
        _leaf(B, hx + (i - 1) * 2.4, hy - r - 8, hx + (i - 1) * 3.4 + fl * 1.5, hy - r - 15 - (i % 2) * 3 + fl, 1.7, _sc(B, c, i), width=1)
    p = 0.5 + 0.5 * math.sin(t * 0.12)                        # a glowing eye
    B.oval(hx + 0.2, hy - 3.8, hx + 4.8, hy + 0.8, fill="", outline=_sc(B, "#ffd23f"), width=1)
    B.oval(hx + 1.2 - p, hy - 3.1 - p, hx + 3.8 + p, hy - 0.4 + p, fill="#ffd23f", outline="", stipple="gray12")
    B.oval(hx + r - 3, hy - 3.8, hx + r + 0.8, hy - 2.4, fill="#ffffff", outline="", stipple="gray50")
    _rise(B, 6, t, -13, 5.2, 50, _sc(B, "#ff9f1c"), "#fff3b0", r=1.1, sway=3.0, speed=0.45)


def _sd_bunny(B, t):
    hy = -21
    _shade3d(B, 0, -9, 12, 8)
    for i in range(3):                                        # chest fur tufts
        sw = math.sin(t * 0.1 + i) * 0.5
        _leaf(B, 6.5, -12 + i * 2.5, 12.6 + sw, -10 + i * 2.5, 1.5, "#ffffff", outline="#b8c4e6", width=1)
    for i in range(2):                                        # cheek fur
        sw = math.sin(t * 0.09 + i) * 0.5
        _leaf(B, 0.5, hy + 4 + i * 1.4, -3.8 + sw, hy + 7 + i * 1.8, 1.2, "#f1f5ff", outline="#b8c4e6", width=1)
    p = 0.5 + 0.5 * math.sin(t * 0.1)                         # glowing moon mark on the forehead
    B.oval(1.4 - p, hy - 8.6 - p, 6.4 + p, hy - 3.6 + p, fill=_sc(B, "#fef08a"), outline="", stipple="gray12")
    _crescent(B, 3.4, hy - 6.1, 2.1, 0.8, _sc(B, "#fde047"))
    B.oval(5.7, hy + 6.4, 8.3, hy + 9.0, fill=_sc(B, "#fde047"), outline=OUT, width=1)     # brooch on the scarf
    B.oval(6.2, hy + 6.8, 7.2, hy + 7.8, fill="#ffffff", outline="", stipple="gray50")
    for i in range(3):                                        # stardust falling from the ear tips
        ph = (t * 0.018 + i / 3.0) % 1.0
        _sparkle(B, 1.5 + math.sin(t * 0.07 + i * 2) * 6, -47 - (1 - ph) * 9, 0.8 + ph * 1.6, _sc(B, "#fef08a", i))
    B.oval(8.6, hy - 3.9, 11.4, hy - 1.0, fill="", outline=_sc(B, "#a5b4fc"), width=1)
    _rise(B, 6, t, -12, 5, 52, _sc(B, "#a5b4fc"), "#fef08a", r=1.0, sway=3.5, speed=0.4)


def _sd_duck(B, t):
    sw = math.sin(B.ph) * 1.5
    hx = 1 + sw
    _shade3d(B, sw, -7, 11, 6)
    for row, y in enumerate((-9.2, -5.6)):                    # overlapping feather scallops
        for x in range(-8, 9, 3):
            xx = x + 1.5 * row + sw
            B.line(xx - 1.5, y - 0.9, xx, y + 0.9, xx + 1.5, y - 0.9, fill=_sc(B, "#cfd8e3"), width=1)
    for i in range(4):                                        # blue wing feathers
        fl = math.sin(t * 0.12 + i) * 0.6
        _leaf(B, -1.5 - i * 2.4 + sw, -6.2, -7.5 - i * 2.4 + sw + fl, -1.8 + i * 0.1, 1.6, _sc(B, ("#219ebc", "#48cae4")[i % 2], i), width=1)
    p = 0.5 + 0.5 * math.sin(t * 0.13)                        # crown gem glow, eye ring, beak shine
    B.oval(hx + 3.6 - p, -31.2 - p, hx + 8.4 + p, -26.6 + p, fill=_sc(B, "#ff6b81"), outline="", stipple="gray12")
    B.oval(hx + 4.2, -23.2, hx + 8.6, -18.8, fill="", outline=_sc(B, "#caf0f8"), width=1)
    B.oval(hx + 12.2, -21.0, hx + 14.8, -20.2, fill="#ffffff", outline="", stipple="gray50")
    for i in range(3):                                        # droplets that peel off its wings
        ph = (t * 0.025 + i / 3.0) % 1.0
        x = -9 - i * 2.4 + sw
        y = -9 + ph * 12
        B.oval(x - 0.9, y - 1.3, x + 0.9, y + 1.0, fill=_sc(B, "#7dd3fc", i), outline="", stipple="gray50")
    _rise(B, 5, t, -10, 5, 46, _sc(B, "#7dd3fc"), "#ffffff", r=1.0, sway=3.0, speed=0.4)


def _sd_dragon(B, t):
    hx, hy = 3, -32
    _shade3d(B, 0, -9.5, 12, 7.5)
    gold = _sc(B, "#ffd167")
    for i in range(5):                                        # armoured belly plates
        y = -12.5 + i * 1.9
        B.line(-6 + i * 0.4, y, 0.5, y + 0.9, 7 - i * 0.4, y, smooth=True, fill=_sc(B, "#a8741a"), width=2)
        B.line(-6 + i * 0.4, y - 0.4, 0.5, y + 0.5, 7 - i * 0.4, y - 0.4, smooth=True, fill=_sc(B, "#ffe9a8"), width=1)
    for sx_, hh in ((-6.5, 7.0), (-1.5, 8.5)):                # shoulder spikes
        B.poly(sx_ - 2.2, -16.5, sx_ - 0.5 + math.sin(t * 0.1) * 0.3, -16.5 - hh, sx_ + 1.8, -17, fill=gold, outline=OUT, width=1)
        B.poly(sx_ - 0.6, -16.8, sx_ - 0.1, -16.8 - hh * 0.8, sx_ + 0.5, -17, fill="#fff3b0", outline="")
    for i in range(4):                                        # neck ridge
        y = -22 + i * 3.2
        B.poly(2.9, y - 1.2, -1.0, y + 0.2, 3.3, y + 1.5, fill=gold, outline=OUT, width=1)
    p = 0.5 + 0.5 * math.sin(t * 0.14)
    for hxx, hyy in ((-3, -45), (4.5, -46)):                  # glowing horn tips
        B.oval(hxx - 2.2 - p, hyy - 2.2 - p, hxx + 2.2 + p, hyy + 2.2 + p, fill=_sc(B, "#ff6d00"), outline="", stipple="gray25")
        B.oval(hxx - 0.9, hyy - 0.9, hxx + 0.9, hyy + 0.9, fill="#fff3b0", outline="")
    ex, ey = hx + 9, hy + 5.7                                 # fiery eye
    B.oval(ex - 3.2 - p, ey - 3.2 - p, ex + 3.2 + p, ey + 3.2 + p, fill=_sc(B, "#ff6d00"), outline="", stipple="gray12")
    B.oval(ex - 2.0, ey - 2.4, ex - 0.2, ey - 0.8, fill="#ffffff", outline="", stipple="gray50")
    for i in range(3):                                        # smoke curling from the nostril
        ph = (t * 0.022 + i / 3.0) % 1.0
        x, y, r = 24 + ph * 7 + math.sin(t * 0.1 + i) * 0.8, -24 - ph * 10, 0.9 + ph * 2.4
        B.oval(x - r, y - r, x + r, y + r, fill="#cbd5e1", outline="", stipple="gray25" if ph < 0.6 else "gray12")
    _rise(B, 6, t, -14, 5, 54, _sc(B, "#ff6d00"), "#ffd23f", r=1.1, sway=3.2, speed=0.5)


def _sd_phoenix(B, t):
    yy = -26 + math.sin(t * 0.08) * 4
    sway = math.sin(t * 0.18)
    _shade3d(B, -0.5, yy - 1, 10.5, 7)
    for row in range(3):                                      # layered breast scales
        y = yy - 3 + row * 2.5
        for x in range(-7 + row, 8, 3):
            B.line(x - 1.5, y - 0.9, x, y + 0.9, x + 1.5, y - 0.9, fill=_sc(B, "#c2410c"), width=1)
    for i in range(5):                                        # a collar of golden neck feathers
        _leaf(B, 3 + i * 2, yy - 6, 1 + i * 2.6 + sway * 0.6, yy + 3.5 - abs(i - 2) * 0.7, 1.9, _sc(B, ("#ffb703", "#ffd23f")[i % 2], i), width=1)
    for i, c in enumerate(("#ffd23f", "#fff3b0", "#ff8c00")):                  # long plumes streaming off the crest
        w1 = math.sin(t * 0.2 + i * 1.4)
        _leaf(B, 6 + i * 2, yy - 16, -5 - i * 5 + w1 * 2, yy - 26 - i * 2.2 + w1 * 1.6, 1.8, _sc(B, c, i), width=1)
    p = 0.5 + 0.5 * math.sin(t * 0.15)
    B.oval(6.6 - p, yy - 15.4 - p, 11.8 + p, yy - 9.2 + p, fill=_sc(B, "#ffd23f"), outline="", stipple="gray12")
    B.oval(7.4, yy - 14.4, 9.0, yy - 13.0, fill="#ffffff", outline="", stipple="gray50")
    for i in range(3):                                        # heat shimmer rising behind the head
        ph = (t * 0.02 + i / 3.0) % 1.0
        _sparkle(B, -3 - i * 4 + math.sin(t * 0.1 + i) * 2, yy - 4 - ph * 20, 0.8 + (1 - ph) * 1.6, _sc(B, "#fff3b0", i))
    _rise(B, 6, t, -16, 5.5, 58, _sc(B, "#ff8c00"), "#fff3b0", r=1.2, sway=3.8, speed=0.55)


SUPER_DETAIL = {"chick": _sd_chick, "bunny": _sd_bunny, "duck": _sd_duck, "dragon": _sd_dragon, "phoenix": _sd_phoenix}


# ---------------------------------------------------------------- SUPER: back layers (behind the body)
def _sb_chick(B, t):
    _aura(B, 0, -20, 40, 40, ("#ff9f1c", "#ffd23f", "#fff3b0"), t)
    _rays(B, -1, -22, 30, 58, 14, t, _sc(B, "#fff3b0"), spin=0.012, w=0.09)
    cols = ("#e63946", "#ff7b00", "#ffd23f", "#fff3b0")
    for i in range(9):                                        # a sun-peacock tail fan with eye spots
        th = 0.15 + i * 0.17
        L = 30 + (i % 2) * 5 + math.sin(t * 0.1 + i) * 1.5
        ex, ey = -8 - L * math.cos(th), -14 - L * math.sin(th)
        _leaf(B, -8, -14, ex, ey, 3.2, _sc(B, cols[i % 4], i), width=1)
        px, py = -8 + (ex + 8) * 0.78, -14 + (ey + 14) * 0.78
        B.oval(px - 2, py - 1.6, px + 2, py + 1.6, fill=_sc(B, "#4cc9f0", i + 2), outline=OUT, width=1)
        B.oval(px - 0.9, py - 0.6, px + 0.9, py + 0.6, fill="#1d3557", outline="")


def _sb_bunny(B, t):
    _aura(B, 0, -22, 40, 42, ("#4338ca", "#a5b4fc", "#e0e7ff"), t)
    _crescent(B, -2, -30, 30, 9, _sc(B, "#fef08a"))
    cols = ("#c7d2fe", "#a5b4fc", "#f9a8d4")
    for i in range(6):                                        # a comet tail
        L = 18 + (i % 3) * 6
        y0 = -8 - i * 2.2
        _leaf(B, -12, y0, -12 - L, y0 + 6 + math.sin(t * 0.12 + i) * 2.5, 2.6, _sc(B, cols[i % 3], i), width=1)


def _sb_duck(B, t):
    _aura(B, 0, -14, 36, 30, ("#4cc9f0", "#caf0f8", "#ffffff"), t)
    for i in range(3):                                        # ripples spreading from its feet
        ph = (t * 0.03 + i / 3.0) % 1.0
        r = 10 + ph * 26
        B.oval(-r, -3 - r * 0.18, r, 1 + r * 0.18, fill="", outline=_sc(B, "#7dd3fc", i), width=1)
    for i in range(3):                                        # tidal arches of water above it
        pts = []
        for j in range(11):
            ang = math.pi * (0.1 + 0.8 * j / 10)
            rr = 26 + i * 5 + math.sin(t * 0.1 + j * 0.9 + i) * 2
            pts += [math.cos(ang) * rr, -14 - math.sin(ang) * rr * 0.8]
        B.line(*pts, smooth=True, fill=_sc(B, ("#60a5fa", "#4cc9f0", "#caf0f8")[i], i), width=2)


def _sb_dragon(B, t):
    _aura(B, 2, -20, 42, 38, ("#14532d", "#52b788", "#ffe9a8"), t)
    for i, (cx, cy, r) in enumerate(((-14, -60, 10), (-2, -64, 13), (12, -61, 11), (2, -57, 10), (-8, -56, 8))):   # a storm cloud
        B.oval(cx - r, cy - r * 0.65, cx + r, cy + r * 0.65, fill=_sc(B, ("#475569", "#64748b", "#94a3b8")[i % 3], i), outline=OUT, width=1)
    rng = random.Random(t // 6)
    for i in range(2):
        if (t // 6 + i * 3) % 7 < 2:
            x = -12 + rng.uniform(0, 28)
            _bolt(B, x, -55, x + rng.uniform(-8, 8), -2, rng, _sc(B, "#fde047"), _sc(B, "#fff3b0", 1))


def _sb_phoenix(B, t):
    yy = -26 + math.sin(t * 0.08) * 4
    _aura(B, -2, yy - 6, 48, 42, ("#c2410c", "#ff8c00", "#fff3b0"), t)
    _rays(B, 2, yy - 8, 34, 62, 12, t, _sc(B, "#fff3b0"), spin=-0.006, w=0.07)
    tail_c = ("#e63946", "#ff8c00", "#ffd23f", "#fff3b0")
    for i in range(7):                                        # long streaming tail ribbons
        a = (i - 3) * 0.16
        ln = 32 + (i % 3) * 7
        sw = math.sin(t * 0.12 + i * 0.8) * 3.5
        ex = -9 - ln * math.cos(a)
        ey = yy + 6 + ln * math.sin(a) + abs(i - 3) * 1.5 + sw
        _leaf(B, -8, yy + 1, ex, ey, 3.4, _sc(B, tail_c[i % 4], i), width=1)
        B.oval(ex - 1.8, ey - 1.8, ex + 1.8, ey + 1.8, fill=_sc(B, "#fff3b0", i), outline="")


# ---------------------------------------------------------------- SUPER: front layers (in front of the body)
def _sf_chick(B, t):
    hx, hy = _HEAD["chick"]
    B.oval(hx - 9, hy - 21, hx + 9, hy - 13, fill="", outline=_sc(B, "#ffd23f"), width=2)           # sun halo
    B.oval(hx - 7, hy - 20, hx + 7, hy - 14, fill="", outline=_sc(B, "#fff7b0", 1), width=1)
    _orbit(B, 0, -20, 36, 26, 3, t, _sc(B, "#ff9f1c"), "#fff3b0", r=2.4)


def _sf_bunny(B, t):
    hx, hy = _HEAD["bunny"]
    B.oval(hx - 11, hy - 11, hx + 11, hy + 11, fill="", outline=_sc(B, "#fef08a"), width=2)         # eclipse ring
    B.oval(hx - 13, hy - 13, hx + 13, hy + 13, fill="", outline=_sc(B, "#c7d2fe", 1), width=1)
    _orbit(B, 0, -24, 38, 30, 5, t, _sc(B, "#a5b4fc"), "#fef08a", r=2.0, spin=0.03)


def _sf_duck(B, t):
    hx, hy = _HEAD["duck"]
    for i in range(7):                                        # pearl necklace
        x = 1.5 + i * 1.7
        y = -11.5 + math.sin(i / 6 * math.pi) * 2.5
        B.oval(x - 1.1, y - 1.1, x + 1.1, y + 1.1, fill=_sc(B, "#ffffff", i), outline=OUT, width=1)
    B.oval(hx - 8, hy - 18, hx + 8, hy - 11, fill="", outline=_sc(B, "#ffd166"), width=2)           # halo over the crown
    B.line(-21, -4, -21, -34, fill=_sc(B, "#ffd166"), width=2)                                       # a floating trident
    B.line(-25, -34, -17, -34, fill=_sc(B, "#ffd166"), width=2)
    for tx in (-25, -21, -17):
        B.line(tx, -34, tx, -40, fill=_sc(B, "#ffd166"), width=2)
    for i in range(4):                                        # bubbles
        yb = -((t * 0.4 + i * 14) % 52)
        xb = 14 + math.sin(t * 0.05 + i * 2) * 5 + i * 3
        B.oval(xb - 2, yb - 2, xb + 2, yb + 2, fill="", outline=_sc(B, "#caf0f8", i), width=1)


def _sf_dragon(B, t):
    B.oval(-1, -11, 3.5, -6.5, fill=_sc(B, "#ffd166"), outline=OUT, width=1)                         # chest gem
    _sparkle(B, 1.2, -8.7, 3.4 + math.sin(t * 0.2), "#ffffff")
    _orbit(B, 4, -20, 34, 24, 4, t, _sc(B, "#ffd167"), "#ffffff", r=1.8, spin=-0.05)


def _sf_phoenix(B, t):
    yy = -26 + math.sin(t * 0.08) * 4
    B.oval(2, yy - 48, 26, yy - 40, fill="", outline=_sc(B, "#fde047"), width=2)                     # halo
    B.oval(5, yy - 47, 23, yy - 41.5, fill="", outline=_sc(B, "#fff7b0", 1), width=1)
    for i in range(5):                                        # blue flame wisps rising off the wings
        yw = yy - 6 - ((t * 0.7 + i * 9) % 26)
        xw = -6 - i * 5 + math.sin(t * 0.2 + i) * 2
        B.oval(xw - 2, yw - 2.5, xw + 2, yw + 2.5, fill=_sc(B, ("#ff8c00", "#ffd23f")[i % 2], i), outline="", stipple="gray50")
    _orbit(B, 2, yy - 8, 50, 30, 3, t, _sc(B, "#ff8c00"), "#fff3b0", r=3.0)


SUPER_BACK = {"chick": _sb_chick, "bunny": _sb_bunny, "duck": _sb_duck, "dragon": _sb_dragon, "phoenix": _sb_phoenix}
SUPER_FRONT = {"chick": _sf_chick, "bunny": _sf_bunny, "duck": _sf_duck, "dragon": _sf_dragon, "phoenix": _sf_phoenix}


# ======================================================================================================
#   WEATHER: click a SUPER pet and it calls the weather that matches its looks (5 minute cooldown).
#   While it casts, the pet changes into a small "weather form" (adult size) and changes back afterwards.
#     chick -> Golden Sunshine     bunny -> Moonlit Night     duck -> Rain & Rainbow
#     dragon -> Thunderstorm       phoenix -> Aurora & Blue Embers
# ======================================================================================================
WX_DUR = 640          # frames of weather (about 16 seconds)
WX_CD = 300           # seconds before the same pet can call the weather again (5 minutes)
WX_SHRINK = 26        # frames a pet needs to change into (and back out of) its adult-sized weather form
WX_INFO = {
    "chick": ("SUNSHINE!", "#ffd23f"),
    "bunny": ("MOONLIGHT!", "#a5b4fc"),
    "duck": ("RAIN & RAINBOW!", "#4cc9f0"),
    "dragon": ("THUNDERSTORM!", "#22d3ee"),
    "phoenix": ("AURORA!", "#38bdf8"),
}
WX_CAT = {
    "chick": ("Sunbathing time. Do not disturb.", "A warm spot! I claim it."),
    "bunny": ("Moonlight... purr-fect.", "So many stars. I only counted nine lives."),
    "duck": ("*hides under a leaf* I am NOT a duck.", "Rain! ...and a rainbow. Okay, fine."),
    "dragon": ("THUNDER! I was not scared.", "*fur puffs up* I meant to do that."),
    "phoenix": ("The sky is wearing glitter!", "Ooh, the lights are dancing."),
}
_WX_PROP = {"chick": (6, -46), "bunny": (3, -63), "duck": (7, -42), "dragon": (10, -47), "phoenix": (12, -60)}


def _wx_level(a):
    """How see-through a veil is (0..1) -> the nearest Tk stipple, or None when it would be invisible."""
    if a < 0.10:
        return None
    if a < 0.30:
        return "gray12"
    if a < 0.55:
        return "gray25"
    if a < 0.80:
        return "gray50"
    return "gray75"


def _wx_ease(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def _crescent_pts(cx, cy, r, dx, n=22):
    pts = []
    for i in range(n + 1):
        a = math.pi / 2 + i / n * math.pi
        pts += [cx + r * math.cos(a), cy + r * math.sin(a)]
    r2 = math.hypot(dx, r)
    b1 = math.atan2(r, -dx)
    for i in range(n + 1):
        a = b1 + i / n * (2 * math.pi - 2 * b1)
        pts += [cx + dx + r2 * math.cos(a), cy + r2 * math.sin(a)]
    return pts


class WeatherFX:
    """Full-garden weather drawn on the canvas (everything on the 'wxfx' tag, redrawn every frame)."""
    TAG = "wxfx"

    def __init__(self, cv):
        self.cv = cv
        self.kind = None
        self.t = 0
        self.dur = 0
        self.rng = random.Random()
        self._reset()

    def _reset(self):
        self.drops, self.ripples, self.flies, self.bits, self.shoots, self.stars = [], [], [], [], [], []
        self.bolt = None
        self.next_bolt = 60
        self.flash = 0

    @property
    def active(self):
        return self.kind is not None

    def start(self, kind, W, H, dur=WX_DUR):
        self.kind, self.t, self.dur = kind, 0, dur
        self._reset()
        sky = H * 0.22
        self.stars = [(self.rng.uniform(10, W - 10), self.rng.uniform(6, max(20, sky - 6)), self.rng.random() * 6.28)
                      for _ in range(max(26, int(W // 20)))]
        self.flies = [(self.rng.uniform(20, W - 20), self.rng.uniform(sky + 14, H - 12), self.rng.random() * 6.28) for _ in range(20)]

    def stop(self):
        self.kind = None
        self.bolt = None
        try:
            self.cv.delete(self.TAG)
        except Exception:
            pass

    def env(self):
        return max(0.0, min(1.0, self.t / 70.0, (self.dur - self.t) / 90.0))

    # ---------------------------------------------------------------- tiny drawing helpers
    def _veil(self, y0, y1, W, col, a):
        st = _wx_level(a)
        if st:
            self.cv.create_rectangle(-4, y0, W + 4, y1, fill=col, outline="", stipple=st, tags=self.TAG)

    def _o(self, x0, y0, x1, y1, **kw):
        kw.setdefault("outline", "")
        return self.cv.create_oval(x0, y0, x1, y1, tags=self.TAG, **kw)

    def _p(self, pts, **kw):
        kw.setdefault("outline", "")
        return self.cv.create_polygon(pts, tags=self.TAG, **kw)

    def _l(self, pts, **kw):
        return self.cv.create_line(pts, tags=self.TAG, **kw)

    def _tx(self, x, y, s, size, col):
        return self.cv.create_text(x, y, text=s, fill=col, font=("TkDefaultFont", int(size), "bold"), tags=self.TAG)

    def _cloud(self, x, y, s, fill, shade, edge):
        self._o(x - 1.05 * s, y - 0.2 * s, x + 1.05 * s, y + 0.5 * s, fill=shade, outline=edge, width=2)
        for a, b, c, d in ((-0.75, -0.6, 0.15, 0.3), (-0.2, -0.9, 0.75, 0.25), (0.35, -0.55, 1.1, 0.35)):
            self._o(x + a * s, y + b * s, x + c * s, y + d * s, fill=fill, outline=edge, width=2)
        for a, b, c, d in ((-0.7, -0.5, 0.1, 0.28), (-0.2, -0.85, 0.7, 0.22), (0.3, -0.5, 1.05, 0.32), (-0.9, -0.1, 0.95, 0.4)):
            self._o(x + a * s, y + b * s, x + c * s, y + d * s, fill=fill)

    def _rain(self, W, H, sky, n, vxr, vyr, cols, ripple_col):
        rng = self.rng
        while len(self.drops) < n:
            self.drops.append([rng.uniform(-30, W + 30), rng.uniform(sky * 0.4, H), rng.uniform(*vxr), rng.uniform(*vyr),
                               rng.uniform(sky + 18, H - 6), rng.choice(cols)])
        del self.drops[n:]
        for d in self.drops:
            d[0] += d[2]
            d[1] += d[3]
            if d[1] >= d[4]:
                if len(self.ripples) < 34 and rng.random() < 0.55:
                    self.ripples.append([d[0], d[4], 1.0])
                d[0], d[1] = rng.uniform(-30, W + 30), sky * 0.55
                d[4] = rng.uniform(sky + 18, H - 6)
            w = 2 if d[4] > H * 0.62 else 1
            self._l([d[0] - d[2] * 1.5, d[1] - d[3] * 1.5, d[0], d[1]], fill=d[5], width=w)
        keep = []
        for r in self.ripples:
            r[2] += 0.55
            if r[2] < 10:
                self._o(r[0] - r[2], r[1] - r[2] * 0.35, r[0] + r[2], r[1] + r[2] * 0.35, outline=ripple_col, width=1)
                keep.append(r)
        self.ripples = keep

    def _bits(self, W, H, sky, n, up, cols, glyph=None, size=(9, 14), core=None):
        rng = self.rng
        while len(self.bits) < n:
            self.bits.append([rng.uniform(10, W - 10), rng.uniform(sky, H), rng.uniform(0.3, 1.0), rng.random() * 6.28, rng.choice(cols),
                              rng.randint(*size)])
        del self.bits[n:]
        for b in self.bits:
            b[1] -= b[2] * up
            b[0] += math.sin(self.t * 0.05 + b[3]) * 0.7
            if b[1] < sky * 0.4:
                b[0], b[1] = rng.uniform(10, W - 10), H - rng.uniform(0, 20)
            if glyph:
                self._tx(b[0], b[1], glyph, b[5], b[4])
            else:
                r = b[5] * 0.22
                self._o(b[0] - r * 2.2, b[1] - r * 2.2, b[0] + r * 2.2, b[1] + r * 2.2, fill=b[4], stipple="gray25")
                self._o(b[0] - r, b[1] - r, b[0] + r, b[1] + r, fill=core or "#ffffff")

    # ---------------------------------------------------------------- the five weathers
    def _fx_chick(self, W, H, sky, e):
        t = self.t
        self._veil(0, sky, W, "#ffd166", e * 0.55)
        self._veil(sky, H + 4, W, "#ffe58a", e * 0.28)
        R = max(22, min(44, sky * 0.30))
        sx, sy = W * 0.82, sky * 0.50 - (1 - e) * 90
        for i, (m, st) in enumerate(((3.1, "gray12"), (2.3, "gray12"), (1.65, "gray25"))):
            r = R * m * (1 + 0.03 * math.sin(t * 0.1 + i))
            self._o(sx - r, sy - r, sx + r, sy + r, fill="#ffe066", stipple=st)
        ty = sy + (H * 0.98 - sy) * e
        for i in range(5):                                   # slanting sunbeams
            if math.sin(t * 0.05 + i * 1.3) < -0.55:
                continue
            tx = sx - (0.10 + 0.17 * i) * W + math.sin(t * 0.02 + i) * 18
            w = 34 + 26 * i
            self._p([sx - 6, sy + R * 0.5, sx + 6, sy + R * 0.5, tx + w, ty, tx - w, ty], fill="#fff3b0", stipple="gray12")
        for i in range(14):                                  # rays
            a = t * 0.012 + i * 2 * math.pi / 14
            L = R * (1.85 + 0.2 * math.sin(t * 0.12 + i))
            self._p([sx + math.cos(a - 0.13) * R * 1.12, sy + math.sin(a - 0.13) * R * 1.12, sx + math.cos(a) * L, sy + math.sin(a) * L,
                     sx + math.cos(a + 0.13) * R * 1.12, sy + math.sin(a + 0.13) * R * 1.12], fill="#ffcb2e" if i % 2 else "#ffa62b")
        self._o(sx - R, sy - R, sx + R, sy + R, fill="#ffd23f", outline="#ff9f1c", width=3)
        self._o(sx - R * 0.7, sy - R * 0.78, sx + R * 0.1, sy - R * 0.1, fill="#fff3b0", stipple="gray50")
        blink = (t % 170) < 6
        for ex in (-0.36, 0.36):                             # a happy sun face
            if blink:
                self._l([sx + ex * R - 4, sy - R * 0.1, sx + ex * R + 4, sy - R * 0.1], fill="#7a3e00", width=2)
            else:
                self._o(sx + ex * R - 2.6, sy - R * 0.22, sx + ex * R + 2.6, sy + R * 0.08, fill="#7a3e00")
            self._o(sx + ex * R * 1.55 - 4, sy + R * 0.12, sx + ex * R * 1.55 + 4, sy + R * 0.34, fill="#ff9ecb", stipple="gray50")
        self.cv.create_arc(sx - R * 0.45, sy - R * 0.05, sx + R * 0.45, sy + R * 0.5, start=200, extent=140, style="arc",
                           outline="#7a3e00", width=2, tags=self.TAG)
        self._bits(W, H, sky, int(34 * e), 0.9, ("#ffd23f", "#ffffff", "#ffe066", "#ffb703"), glyph="\u2726")

    def _fx_bunny(self, W, H, sky, e):
        t = self.t
        self._veil(0, sky, W, "#1e1b4b", e * 0.85)
        self._veil(sky, H + 4, W, "#312e81", e * 0.38)
        for i, (x, y, ph) in enumerate(self.stars):         # twinkling stars
            if i > len(self.stars) * e:
                break
            a = 0.5 + 0.5 * math.sin(t * 0.07 + ph)
            if a > 0.12:
                self._tx(x, y, "\u2726", 6 + a * 6, ("#ffffff", "#fef9c3", "#c7d2fe")[i % 3])
        R = max(20, min(40, sky * 0.30))
        mx, my = W * 0.18, sky * 0.50 - (1 - e) * 70
        for m, st in ((2.5, "gray12"), (1.8, "gray25")):
            r = R * m * (1 + 0.03 * math.sin(t * 0.08))
            self._o(mx - r, my - r, mx + r, my + r, fill="#fef9c3", stipple=st)
        self._p(_crescent_pts(mx, my, R, R * 0.38), fill="#fef08a", outline="#fde047", width=1)
        if e > 0.6 and self.rng.random() < 0.02 and len(self.shoots) < 3:   # shooting stars
            self.shoots.append([self.rng.uniform(W * 0.35, W * 0.98), self.rng.uniform(4, max(10, sky * 0.45)), -(7 + self.rng.random() * 4),
                                3 + self.rng.random() * 2, 30])
        keep = []
        for s in self.shoots:
            s[0] += s[2]
            s[1] += s[3]
            s[4] -= 1
            if s[4] > 0:
                self._l([s[0] - s[2] * 5, s[1] - s[3] * 5, s[0], s[1]], fill="#a5b4fc", width=5)
                self._l([s[0] - s[2] * 4, s[1] - s[3] * 4, s[0], s[1]], fill="#ffffff", width=2)
                self._tx(s[0], s[1], "\u2726", 12, "#ffffff")
                keep.append(s)
        self.shoots = keep
        for i, (x, y, ph) in enumerate(self.flies):          # fireflies
            if i > len(self.flies) * e:
                break
            fx, fy = x + math.sin(t * 0.02 + ph) * 30, y + math.cos(t * 0.027 + ph) * 14
            a = 0.5 + 0.5 * math.sin(t * 0.08 + ph * 2)
            if a > 0.3:
                self._o(fx - 9, fy - 9, fx + 9, fy + 9, fill="#f7fca0", stipple="gray25")
            self._o(fx - 2.2, fy - 2.2, fx + 2.2, fy + 2.2, fill="#d9ed3a")

    def _fx_duck(self, W, H, sky, e):
        t = self.t
        rp = _wx_ease((t - 0.42 * self.dur) / (0.20 * self.dur)) * max(0.0, min(1.0, (self.dur - t) / 55.0))
        dens = 1.0 - _wx_ease((t - 0.50 * self.dur) / (0.20 * self.dur))
        self._veil(0, sky, W, "#4a6a8a", e * 0.5 * (1 - rp * 0.6))
        self._veil(sky, H + 4, W, "#5b7fa6", e * 0.22 * (1 - rp * 0.8))
        self._rain(W, H, sky, int(95 * e * dens), (-3.2, -2.2), (11, 15), ("#b8dcff", "#cde8ff", "#9ad1ff"), "#d6ecff")
        for i in range(6):                                   # soft clouds drifting in
            cx = (i + 0.5) * W / 6 + math.sin(t * 0.008 + i) * 26
            cy = sky * 0.36 - (1 - e) * 80 + (i % 2) * 8 - rp * 30
            self._cloud(cx, cy, 30 + (i % 3) * 6, "#d4dde8", "#a9b8c9", "#7c92a8")
        if rp > 0.01:                                        # a rainbow sweeps across
            cx, cy, Rm = W * 0.40, H * 0.84, min(W * 0.36, H * 0.60)
            for j, c in enumerate(("#e63946", "#ff9f1c", "#ffd23f", "#52b788", "#4cc9f0", "#4361ee", "#9d4edd")):
                r = Rm - j * 7
                self.cv.create_arc(cx - r, cy - r, cx + r, cy + r, start=180 * (1 - rp), extent=180 * rp, style="arc", outline=c, width=7,
                                   tags=self.TAG)
            if self.t % 4 == 0 and self.rng.random() < 0.8:
                self.cv.spark(cx + self.rng.uniform(-Rm, Rm), cy - self.rng.uniform(Rm * 0.2, Rm), 1, 0.8)

    def _fx_dragon(self, W, H, sky, e):
        t = self.t
        self._veil(0, sky, W, "#0f172a", e * 0.78)
        self._veil(sky, H + 4, W, "#1e293b", e * 0.36)
        self._rain(W, H, sky, int(125 * e), (-6.2, -4.2), (15, 21), ("#7dd3fc", "#a5f3fc", "#67e8f9"), "#a5f3fc")
        for i in range(7):                                   # heavy storm clouds
            cx = (i + 0.3) * W / 6.2 + math.sin(t * 0.01 + i * 1.7) * 28
            cy = sky * 0.30 - (1 - e) * 90 + (i % 2) * 10
            self._cloud(cx, cy, 38 + (i % 3) * 8, ("#475569", "#3d4a5e", "#556377")[i % 3], "#2b3646", "#1e293b")
        if self.bolt is None and e > 0.55 and t >= self.next_bolt:
            self.next_bolt = t + self.rng.randint(45, 115)
            x0, y1 = self.rng.uniform(W * 0.1, W * 0.9), self.rng.uniform(H * 0.58, H * 0.95)
            y0, pts = sky * 0.42, []
            for i in range(13):
                u = i / 12.0
                pts += [x0 + self.rng.uniform(-34, 34) * (1 if 0 < i < 12 else 0), y0 + (y1 - y0) * u]
            br = []
            for _ in range(2):
                k = self.rng.randint(2, 6)
                bx, by = pts[k * 2], pts[k * 2 + 1]
                br.append([bx, by, bx + self.rng.uniform(-70, 70), by + self.rng.uniform(30, 90)])
            self.bolt = dict(pts=pts, br=br, life=11)
            self.flash = 6
            try:
                self.cv.shake = max(self.cv.shake, 9)
                self.cv.spark(pts[-2], pts[-1], 8, 3.0)
                audio.sfx("rumble", 0.45)
            except Exception:
                pass
        if self.bolt is not None:
            b = self.bolt
            b["life"] -= 1
            if b["life"] <= 0:
                self.bolt = None
            elif b["life"] % 3 != 1:
                self._l(b["pts"], fill="#7dd3fc", width=11)
                for q in b["br"]:
                    self._l(q, fill="#7dd3fc", width=6)
                self._l(b["pts"], fill="#e0f2fe", width=5)
                self._l(b["pts"], fill="#ffffff", width=2)
                for q in b["br"]:
                    self._l(q, fill="#e0f2fe", width=2)
                gx, gy = b["pts"][-2], b["pts"][-1]
                self._o(gx - 26, gy - 8, gx + 26, gy + 8, fill="#e0f2fe", stipple="gray50")
        if self.flash > 0:
            self.flash -= 1
            self._veil(-4, H + 4, W, "#e0f2fe", 0.3 if self.flash > 2 else 0.12)

    def _fx_phoenix(self, W, H, sky, e):
        t = self.t
        self._veil(0, sky + H * 0.12, W, "#020617", e * 0.72)
        self._veil(sky, H + 4, W, "#0c1a3a", e * 0.30)
        for i, (x, y, ph) in enumerate(self.stars):
            if i > len(self.stars) * e:
                break
            a = 0.5 + 0.5 * math.sin(t * 0.06 + ph)
            if a > 0.2:
                self._tx(x, y, "\u2726", 6 + a * 5, "#e0f2fe")
        cols = (("#34d399", "#a7f3d0"), ("#22d3ee", "#cffafe"), ("#818cf8", "#e0e7ff"), ("#a78bfa", "#ede9fe"))
        n = 28
        for j in range(max(1, int(math.ceil(4 * e)))):       # curtains of northern lights
            base = sky * (0.22 + 0.17 * j) + H * 0.02
            amp = (12 + 4 * j) * e
            pts = []
            for i in range(n + 1):
                x = -10 + (W + 20) * i / n
                y0 = base + amp * math.sin(x * 0.008 * (1 + 0.2 * j) + t * 0.02 * (1 + 0.3 * j) + j) + 8 * math.sin(x * 0.021 - t * 0.03)
                hh = (sky * 0.5 + H * 0.07 + 14 * j) * (0.7 + 0.3 * math.sin(x * 0.013 + t * 0.025 + j)) * e
                pts.append((x, y0, hh))
            outer = [v for x, y0, hh in pts for v in (x, y0)] + [v for x, y0, hh in reversed(pts) for v in (x, y0 + hh)]
            inner = [v for x, y0, hh in pts for v in (x, y0)] + [v for x, y0, hh in reversed(pts) for v in (x, y0 + hh * 0.45)]
            self._p(outer, fill=cols[j][0], stipple="gray25")
            self._p(inner, fill=cols[j][1], stipple="gray12")
        self._bits(W, H, sky, int(38 * e), 1.0, ("#38bdf8", "#7dd3fc", "#e0f2fe"), size=(9, 15), core="#e0f2fe")

    def step(self, W, H):
        if self.kind is None:
            return
        self.cv.delete(self.TAG)
        self.t += 1
        if self.t >= self.dur:
            self.stop()
            return
        e = self.env()
        sky = H * 0.22 + 18
        getattr(self, "_fx_" + self.kind)(W, H, sky, e)
        try:
            self.cv.tag_lower(self.TAG, "pet_ring")
        except Exception:
            pass


def _weather_prop(B, kind, t):
    """The little weather symbol floating above a pet while it casts."""
    x, y = _WX_PROP[kind]
    y += math.sin(t * 0.09) * 1.5
    if kind == "chick":
        for i in range(8):
            a = t * 0.04 + i * math.pi / 4
            B.poly(x + math.cos(a - 0.2) * 5, y + math.sin(a - 0.2) * 5, x + math.cos(a) * 9.5, y + math.sin(a) * 9.5,
                   x + math.cos(a + 0.2) * 5, y + math.sin(a + 0.2) * 5, fill="#ffd23f", outline="")
        B.oval(x - 5, y - 5, x + 5, y + 5, fill="#ffd23f", outline=OUT, width=1)
        B.oval(x - 3.2, y - 3.6, x + 0.4, y - 0.4, fill="#fff3b0", outline="")
    elif kind == "bunny":
        _crescent(B, x, y, 7, 2.6, "#fef08a")
        _sparkle(B, x + 9, y - 4, 3, "#ffffff")
        _sparkle(B, x - 9, y + 3, 2.2, "#c7d2fe")
    elif kind in ("duck", "dragon"):
        col = "#cbd5e1" if kind == "duck" else "#64748b"
        for cx_, cy_, r in ((x - 5, y, 5), (x + 1, y - 2.5, 6.5), (x + 7, y, 5)):
            B.oval(cx_ - r, cy_ - r * 0.7, cx_ + r, cy_ + r * 0.7, fill=col, outline=OUT, width=1)
        if kind == "duck":
            for i in range(4):
                ph = (t * 0.08 + i * 0.25) % 1.0
                B.line(x - 6 + i * 4.2, y + 4 + ph * 9, x - 6.8 + i * 4.2, y + 7 + ph * 9, fill="#4cc9f0", width=1)
        elif (t // 7) % 5 < 2:
            B.line(x + 1, y + 3, x - 1.5, y + 8, x + 2, y + 9, x - 1, y + 15, fill="#fde047", width=2)
    else:
        for i, c in enumerate(("#34d399", "#22d3ee", "#a78bfa")):
            pts = []
            for j in range(7):
                pts += [x - 12 + j * 4, y + i * 3 - 2 + math.sin(t * 0.12 + j * 0.9 + i) * 2.2]
            B.line(*pts, smooth=True, fill=c, width=2)


def _weather_form(B, kind, t, ph, mouth, blink):
    """The temporary adult-sized form a super pet takes while it calls the weather: the PRIME look plus a weather symbol."""
    PRIME_BACK[kind](B, t)
    B.prime, B.rm = True, _prime_rm(kind)
    PET_ART[kind](B, 2, t, ph, mouth, blink)
    B.prime, B.rm = False, None
    PRIME_FRONT[kind](B, t)
    _weather_prop(B, kind, t)


def _draw_pet(B, kind, stg, t, ph, mouth, blink, shiny=False):
    """Draws a hatched pet of any stage (eggs have their own art)."""
    if stg == "prime":
        PRIME_BACK[kind](B, t)
        B.prime, B.rm = True, _prime_rm(kind)
        PET_ART[kind](B, 2, t, ph, mouth, blink)
        B.prime, B.rm = False, None
        PRIME_FRONT[kind](B, t)
    elif stg == "weather":
        _weather_form(B, kind, t, ph, mouth, blink)
    elif stg == "super":
        B.shiny, B.tt, B.ph, B.sup = shiny, t, ph, True
        sy0 = B.sy
        try:
            SUPER_BACK[kind](B, t)
            B.rm = _super_rm(kind, shiny, t) if shiny else None      # normal super pets keep the adult colours
            B.sy = sy0 * (1.0 + 0.016 * math.sin(t * 0.07))          # slow breathing
            PET_ART[kind](B, 2, t, ph, mouth, blink)
            SUPER_DETAIL[kind](B, t)
            B.sy = sy0
            B.rm = None
            B.sup = False
            SUPER_FRONT[kind](B, t)
        finally:
            B.sy, B.rm, B.sup = sy0, None, False
    else:
        PET_ART[kind](B, STAGES.index(stg) - 1, t, ph, mouth, blink)


def draw_pet_portrait(cv, x, y, kind, stage, t, scale=None, tags=(), shiny=False):
    """Draws a pet into any canvas (used by the care window). (x, y) is where its feet are."""
    k = scale if scale else PET_K[stage]
    B = _PB(cv, tuple(tags), x, y, k, 1)
    if stage == "egg":
        _art_egg(B, kind, t, 0)
    else:
        _draw_pet(B, kind, stage, t, t * 0.2, 0, (t % 140) < 5, shiny)


# ---------------------------------------------------------------------- ------------------- Bakery (cooking game)
MAMA_LINES = {
    "pick": "Sis, what are we cooking today? Pick a recipe!",
    "add": "Add the ingredients, one jar at a time. Check the list!",
    "mix": "Now stir! Hold the mouse button and go around and around the bowl.",
    "bake": "Watch the oven! Take it out when the marker is in the GOLD zone.",
}


class BakeryWindow(tk.Toplevel):
    """Aling Marites's little cooking game: pick a recipe -> add the ingredients -> stir the batter -> bake it just right."""

    def __init__(self, master, field, on_close=None):
        super().__init__(master)
        winfx.prepare(self)
        self.title("Aling Marites's Bakery")
        self.configure(bg=_TROPHY_BG)
        self.geometry("860x660")
        self.minsize(700, 560)
        self.field = field
        self.on_close = on_close
        self.cv = tk.Canvas(self, bg=_TROPHY_BG, highlightthickness=0)
        self.cv.pack(fill="both", expand=True)
        self.cv.bind("<Button-1>", self._click)
        self.cv.bind("<B1-Motion>", self._drag)
        self.cv.bind("<ButtonRelease-1>", self._release)
        self.bind("<space>", lambda _e: self._take_out())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.hits = []
        self.t = 0
        self.phase = "pick"
        self.recipe = None
        self.bowl = {}
        self.fly = []                      # ingredients flying into the bowl
        self.shake = 0
        self.stir = 0.0
        self.stir_last = None
        self.bake = 0.0
        self.bake_last = 0.0
        self.result = None                 # (quality, text) after baking
        self.msg, self.msg_col = MAMA_LINES["pick"], MINT
        self._job = None
        self._last = time.perf_counter()
        self._loop()
        winfx.present(self, master, size=(860, 660))

    # ------------------------------------------------------------------ plumbing
    def close(self):
        self._refund()
        if self._job is not None:
            try:
                self.after_cancel(self._job)
            except Exception:
                pass
        if callable(self.on_close):
            self.on_close()
        winfx.dismiss(self)

    def _perks(self):
        return self.field.save.data["perks"]

    def _refund(self):
        """Leaving before the oven: the jars you already emptied go back on the shelf."""
        if self.phase in ("add", "mix") and self.bowl:
            pan = pantry(self._perks())
            for k, n in self.bowl.items():
                pan[k] += n
            self.bowl = {}
            self.field.save.dirty = True

    def _say(self, text, col=MINT):
        self.msg, self.msg_col = text, col

    def _loop(self):
        try:
            if not self.winfo_exists():
                return
        except Exception:
            return
        now = time.perf_counter()
        dt = min(0.1, now - self._last)
        self._last = now
        self.t += 1
        if self.shake > 0:
            self.shake -= 1
        for f in list(self.fly):
            f["u"] += 0.08
            if f["u"] >= 1.0:
                self.fly.remove(f)
        if self.phase == "add" and not self.fly and self.recipe and all(self.bowl.get(k, 0) >= n for k, n in DISHES[self.recipe] ["ing"].items()):
            self.phase = "mix"
            self.stir, self.stir_last = 0.0, None
            self._say(MAMA_LINES["mix"])
            audio.sfx("success", 0.5)
        if self.phase == "bake":
            self.bake += DISHES[self.recipe]["bake"] * (dt / 0.033)
            if self.bake >= 1.0:
                self.bake = 1.0
                self._finish()
        try:
            self.render()
        except tk.TclError:
            return
        self._job = self.after(33, self._loop)

    # ------------------------------------------------------------------ input
    def _click(self, e):
        for x1, y1, x2, y2, act in self.hits:
            if x1 <= e.x <= x2 and y1 <= e.y <= y2:
                self._act(act)
                return
        if self.phase == "mix":
            self.stir_last = None

    def _release(self, _e):
        self.stir_last = None

    def _drag(self, e):
        if self.phase != "mix":
            return
        cx, cy = self.bowl_c
        dx, dy = e.x - cx, e.y - cy
        dist = math.hypot(dx, dy)
        if dist < 18 or dist > 150:
            self.stir_last = None
            return
        ang = math.atan2(dy, dx)
        if self.stir_last is not None:
            d = ang - self.stir_last
            while d > math.pi:
                d -= 2 * math.pi
            while d < -math.pi:
                d += 2 * math.pi
            self.stir += abs(d) / (2 * math.pi)
            if self.t % 3 == 0:
                audio.sfx("tick", 0.15, gap=0.05)
            if self.stir >= 4.0:
                self.phase = "bake"
                self.bake = 0.0
                self._say(MAMA_LINES["bake"], "#ffd166")
                audio.sfx("pop", 0.6)
        self.stir_last = ang

    def _act(self, act):
        if act == "close":
            self.close()
        elif act == "pets":
            self.field.open_pets()
        elif act == "shop":
            self.field.open_shop()
        elif act == "back":
            self._refund()
            self.phase, self.recipe = "pick", None
            self._say(MAMA_LINES["pick"])
        elif act == "again":
            self.phase, self.recipe, self.result = "pick", None, None
            self._say(MAMA_LINES["pick"])
        elif act == "takeout":
            self._take_out()
        elif act.startswith("rec:"):
            self._choose(act[4:])
        elif act.startswith("jar:"):
            self._jar(act[4:])

    def _choose(self, did):
        pan = pantry(self._perks())
        if any(pan[k] < n for k, n in DISHES[did]["ing"].items()):
            self._say("You are missing ingredients! Buy them at Oscar's cart.", "#ff8a80")
            audio.sfx("error", 0.4)
            return
        self.recipe, self.bowl, self.phase = did, {}, "add"
        self._say(MAMA_LINES["add"])
        audio.sfx("pop", 0.4)

    def _jar(self, key):
        if self.phase != "add" or self.fly and len(self.fly) > 3:
            return
        need = DISHES[self.recipe]["ing"]
        pan = pantry(self._perks())
        if key not in need or self.bowl.get(key, 0) >= need[key]:
            self.shake = 14
            self._say(f"Oops! The recipe doesn't need more {INGREDIENTS[key][0]}.", "#ff8a80")
            audio.sfx("wrong", 0.3)
            return
        if pan[key] <= 0:
            self._say("The jar is empty!", "#ff8a80")
            return
        pan[key] -= 1
        self.bowl[key] = self.bowl.get(key, 0) + 1
        self.field.save.dirty = True
        self.fly.append(dict(key=key, u=0.0))
        self._say("Plop! Good.", MINT)
        audio.sfx("pop", 0.5)

    def _take_out(self):
        if self.phase != "bake":
            return
        b = self.bake
        if b < 0.5:
            self._say("Too early! It's still raw. Keep baking...", "#ffd166")
            audio.sfx("wrong", 0.3)
            return
        self._finish()

    def _finish(self):
        b, did = self.bake, self.recipe
        name = DISHES[did]["name"]
        f = self.field
        perks = self._perks()
        if b > 0.88:
            self.result = (-1, f"BURNT! The {name} is charcoal. The ingredients are gone...")
            audio.sfx("lose", 0.5)
            self._say("Burnt! Hala, sis... I won't tell anyone. (I will.)", "#ff8a80")
        else:
            q = 1 if b >= 0.72 else 0
            dish_inv(perks)[did][q] += 1
            f.save.stat("dishes_cooked")
            if q:
                f.save.stat("perfect_dishes")
                self.result = (1, f"PERFECT {name}!  It gives a pet a 2 minute head start.")
                f.add_xp(12, check=False)
                audio.sfx("fanfare", 0.6)
                self._say("Chef's kiss! Perfect! Sis, I'm telling EVERYONE!", GOLD)
            else:
                self.result = (0, f"Nicely baked {name}! Take it to your pet.")
                f.add_xp(6, check=False)
                audio.sfx("success", 0.6)
                self._say("Yummy! Good job.", MINT)
        f.save.dirty = True
        f.check_trophies()
        self.phase = "done"

    # ------------------------------------------------------------------ drawing
    def _btn(self, x1, y1, x2, y2, label, act, col="#2a9d3f", size=10):
        rrect(self.cv, x1, y1, x2, y2, 9, fill=col, outline=OUT, width=2)
        self.cv.create_text((x1 + x2) / 2, (y1 + y2) / 2, text=label, fill="white", font=(_fn.UI_FONT, size, "bold"))
        self.hits.append((x1, y1, x2, y2, act))

    def render(self):
        cv = self.cv
        cv.delete("all")
        self.hits = []
        w = max(700, cv.winfo_width())
        h = max(560, cv.winfo_height())
        self.w, self.h = w, h
        perks = self._perks()
        pan = pantry(perks)
        inv = dish_inv(perks)
        cv.create_text(w / 2, 28, text="ALING MARITES'S BAKERY", fill=GOLD, font=(_fn.UI_FONT, 18, "bold"))
        cv.create_text(w / 2, 56, text=self.msg, fill=self.msg_col, font=(_fn.UI_FONT, 10, "bold"))
        self._btn(16, 14, 96, 40, "Close", "close", "#56655b", 9)
        self._btn(w - 210, 14, w - 126, 40, "Pets", "pets", "#c77dff", 9)
        self._btn(w - 116, 14, w - 16, 40, "Oscar's Cart", "shop", "#e76f51", 9)
        if self.phase in ("add", "mix"):
            self._btn(16, 46, 96, 70, "Cancel", "back", "#7a4a4a", 9)
        # pantry shelf: always visible
        shelf_y = h - 78
        rrect(cv, 14, shelf_y - 28, w - 14, h - 12, 12, fill="#3b2a1d", outline=OUT, width=2)
        cv.create_text(26, shelf_y - 18, text="PANTRY", anchor="w", fill=CREAM, font=(_fn.UI_FONT, 8, "bold"))
        gap = (w - 60) / len(ING_ORDER)
        for i, key in enumerate(ING_ORDER):
            jx = 30 + gap * i + gap / 2
            name = INGREDIENTS[key][0]
            need = DISHES[self.recipe]["ing"].get(key, 0) if self.recipe else 0
            lit = self.phase == "add" and need > self.bowl.get(key, 0)
            if lit:
                cv.create_oval(jx - 30, shelf_y - 12, jx + 30, shelf_y + 36, fill="#ffe066", outline="", stipple="gray25")
            draw_ing(cv, jx, shelf_y + 12, key, 1.0)
            cv.create_text(jx, shelf_y + 38, text=f"{name} x{pan[key]}", fill="white" if pan[key] else "#92a398", font=(_fn.UI_FONT, 8, "bold"))
            if self.phase == "add":
                self.hits.append((jx - 28, shelf_y - 12, jx + 28, shelf_y + 44, "jar:" + key))
        top = 80
        bottom = shelf_y - 40
        getattr(self, "_draw_" + self.phase)(cv, w, top, bottom, pan, inv)

    # ---- phase: pick
    def _draw_pick(self, cv, w, top, bottom, pan, inv):
        cols = 3
        gap = 12
        cw = (w - 32 - gap * (cols - 1)) / cols
        ch = (bottom - top - gap) / 2
        for n, did in enumerate(DISH_ORDER):
            r, c = divmod(n, cols)
            x1 = 16 + c * (cw + gap)
            y1 = top + r * (ch + gap)
            D = DISHES[did]
            ok = all(pan[k] >= q for k, q in D["ing"].items())
            rrect(cv, x1, y1, x1 + cw, y1 + ch, 12, fill=CARD, outline=D["col"] if ok else OUT, width=3)
            draw_dish(cv, x1 + 40, y1 + 46, did, 1.5)
            cv.create_text(x1 + 82, y1 + 20, text=D["name"], anchor="w", fill="white", font=(_fn.UI_FONT, 11, "bold"))
            have = inv[did]
            cv.create_text(x1 + 82, y1 + 40, text=f"You have: {have[0]}   \u2605 {have[1]}", anchor="w", fill=GOLD, font=(_fn.UI_FONT, 8, "bold"))
            yy = y1 + 62
            for k, q in D["ing"].items():
                good = pan[k] >= q
                cv.create_text(x1 + 82, yy, text=f"{INGREDIENTS[k][0]} {pan[k]}/{q}", anchor="w",
                               fill=CREAM if good else "#ff8a80", font=(_fn.UI_FONT, 8, "bold"))
                yy += 14
            by1, by2 = y1 + ch - 32, y1 + ch - 10
            self._btn(x1 + cw - 96, by1, x1 + cw - 12, by2, "Cook!" if ok else "Missing", "rec:" + did,
                      "#2a9d3f" if ok else "#56655b", 9)

    # ---- phase: add
    def _draw_add(self, cv, w, top, bottom, pan, inv):
        D = DISHES[self.recipe]
        cx, cy = w * 0.58, (top + bottom) / 2 + 20
        self.bowl_c = (cx, cy)
        # checklist
        rrect(cv, 16, top, 16 + 230, top + 40 + 26 * len(D["ing"]), 12, fill=CARD, outline=D["col"], width=3)
        cv.create_text(30, top + 18, text=D["name"], anchor="w", fill="white", font=(_fn.UI_FONT, 12, "bold"))
        yy = top + 44
        for k, q in D["ing"].items():
            got = self.bowl.get(k, 0)
            draw_ing(cv, 38, yy, k, 0.6)
            cv.create_text(58, yy, text=f"{INGREDIENTS[k][0]}  {got}/ {q}", anchor="w", fill=MINT if got >= q else "white", font=(_fn.UI_FONT, 10, "bold"))
            yy += 26
        cv.create_text(30, yy + 8, text=D["tip"], anchor="nw", width=200, fill=CREAM, font=(_fn.UI_FONT, 8, "bold"))
        self._draw_bowl(cv, cx, cy, 1.0)
        for f in self.fly:
            gap = (w - 60) / len(ING_ORDER)
            i = ING_ORDER.index(f["key"])
            x0, y0 = 30 + gap * i + gap / 2, self.h - 66
            u = f["u"]
            xx = x0 + (cx - x0) * u
            yy2 = y0 + (cy - 20 - y0) * u - math.sin(u * math.pi) * 90
            draw_ing(cv, xx, yy2, f["key"], 0.8)

    def _draw_bowl(self, cv, cx, cy, s, swirl=0.0, fill=None):
        sh = math.sin(self.t * 1.7) * 5 if self.shake else 0
        cx += sh
        cv.create_oval(cx - 120 * s, cy + 52 * s, cx + 120 * s, cy + 78 * s, fill="#193620", outline="")
        cv.create_arc(cx - 110 * s, cy - 70 * s, cx + 110 * s, cy + 70 * s, start=180, extent=180, style="chord",
                      fill="#c8d6e5", outline=OUT, width=4)
        cv.create_oval(cx - 110 * s, cy - 86 * s, cx + 110 * s, cy - 54 * s, fill="#e8eef5", outline=OUT, width=4)
        batter = fill or self._batter_col()
        cv.create_oval(cx - 100 * s, cy - 82 * s, cx + 100 * s, cy - 58 * s, fill=batter, outline="")
        if swirl:
            for i in range(3):
                a = swirl * 6.28 * 2 + i * 2.1
                cv.create_arc(cx - 80 * s, cy - 80 * s, cx + 80 * s, cy - 60 * s, start=math.degrees(a) % 360, extent=70,
                              style="arc", outline=mix(batter, "#ffffff", 0.5), width=3)

    def _batter_col(self):
        if not self.recipe:
            return "#fff3c4"
        D = DISHES[self.recipe]
        total = sum(D["ing"].values())
        got = sum(self.bowl.values())
        return mix("#f6ecd2", D["col"], 0.25 + 0.4 * got / max(1, total))

    # ---- phase: mix
    def _draw_mix(self, cv, w, top, bottom, pan, inv):
        cx, cy = w / 2, (top + bottom) / 2 + 36
        self.bowl_c = (cx, cy - 70)
        prog = min(1.0, self.stir / 4.0)
        self._draw_bowl(cv, cx, cy, 1.25, swirl=self.stir)
        # the ring the mouse should follow
        cv.create_oval(cx - 100, cy - 70 - 100 * 0.35 - 20, cx + 100, cy - 70 + 100 * 0.35 + 20, outline="#ffe066", width=2, dash=(4, 6))
        # progress bar
        bx1, bx2 = w / 2 - 180, w / 2 + 180
        rrect(cv, bx1, top + 4, bx2, top + 28, 8, fill="#14231a", outline=OUT, width=2)
        if prog > 0.01:
            rrect(cv, bx1 + 3, top + 7, bx1 + 3 + (bx2 - bx1 - 6) * prog, top + 25, 6, fill="#ffd166", outline="")
        cv.create_text(w / 2, top + 16, text=f"STIR  {int(prog * 100)} %", fill="white", font=(_fn.UI_FONT, 9, "bold"))
        # a wooden spoon that follows the swirl
        a = self.stir * 6.28
        sx = cx + math.cos(a) * 60
        sy = cy - 70 + math.sin(a) * 18
        cv.create_line(sx + 30, sy - 70, sx, sy, fill="#a0522d", width=8, capstyle="round")
        cv.create_oval(sx - 10, sy - 6, sx + 10, sy + 8, fill="#c98b3a", outline=OUT, width=2)

    # ---- phase: bake
    def _draw_bake(self, cv, w, top, bottom, pan, inv):
        D = DISHES[self.recipe]
        ox1, oy1, ox2, oy2 = w / 2 - 200, top + 6, w / 2 + 200, top + 220
        rrect(cv, ox1, oy1, ox2, oy2, 18, fill="#5b6770", outline=OUT, width=4)
        rrect(cv, ox1 + 26, oy1 + 26, ox2 - 26, oy2 - 26, 12, fill="#2a1a0f", outline=OUT, width=3)
        glow = mix("#7a2f0c", "#ff8c1a", 0.5 + 0.5 * math.sin(self.t * 0.2))
        cv.create_rectangle(ox1 + 36, oy2 - 50, ox2 - 36, oy2 - 36, fill=glow, outline="")
        b = self.bake
        col = mix(mix("#f6ecd2", D["col"], 0.35), "#2b1b10", max(0.0, (b - 0.72) / 0.28))
        draw_dish(cv, w / 2, oy1 + 112, self.recipe, 2.6 + 0.08 * math.sin(self.t * 0.1))
        if b > 0.88:
            for i in range(3):
                sx = w / 2 - 30 + i * 30 + math.sin(self.t * 0.2 + i) * 4
                cv.create_oval(sx - 8, oy1 + 40 - (self.t * 2 + i * 15) % 40, sx + 8, oy1 + 56 - (self.t * 2 + i * 15) % 40,
                               fill="#555a60", outline="", stipple="gray50")
        # the gauge
        gx1, gx2, gy1, gy2 = w / 2 - 260, w / 2 + 260, oy2 + 34, oy2 + 62
        zones = ((0.0, 0.5, "#4a7fb5"), (0.5, 0.72, "#7bc96f"), (0.72, 0.88, "#ffd166"), (0.88, 1.0, "#e63946"))
        for z1, z2, zc in zones:
            cv.create_rectangle(gx1 + (gx2 - gx1) * z1, gy1, gx1 + (gx2 - gx1) * z2, gy2, fill=zc, outline=OUT, width=2)
        for z, lbl in ((0.25, "RAW"), (0.61, "GOOD"), (0.8, "PERFECT"), (0.94, "BURNT")):
            cv.create_text(gx1 + (gx2 - gx1) * z, gy2 + 12, text=lbl, fill=CREAM, font=(_fn.UI_FONT, 7, "bold"))
        mx = gx1 + (gx2 - gx1) * b
        cv.create_polygon(mx - 9, gy1 - 14, mx + 9, gy1 - 14, mx, gy1 + 2, fill="white", outline=OUT, width=2)
        cv.create_line(mx, gy1, mx, gy2, fill="white", width=3)
        self._btn(w / 2 - 110, gy2 + 36, w / 2 + 110, gy2 + 78, "TAKE IT OUT!  (Space)", "takeout", "#e76f51", 12)

    # ---- phase: done
    def _draw_done(self, cv, w, top, bottom, pan, inv):
        q, text = self.result
        cx, cy = w / 2, top + 150
        if q >= 0:
            if q == 1:
                for i in range(10):
                    a = self.t * 0.05 + i * 0.628
                    cv.create_text(cx + math.cos(a) * 150, cy + math.sin(a) * 70, text="\u2726", fill=GOLD, font=(_fn.UI_FONT, 16, "bold"))
            draw_dish(cv, cx, cy, self.recipe, 4.2, star=(q == 1))
        else:
            cv.create_oval(cx - 70, cy - 30, cx + 70, cy + 50, fill="#2b2b30", outline=OUT, width=4)
            for i in range(3):
                sx = cx - 30 + i * 30
                cv.create_oval(sx - 10, cy - 60 - (self.t * 2 + i * 15) % 50, sx + 10, cy - 40 - (self.t * 2 + i * 15) % 50,
                               fill="#6c6f75", outline="", stipple="gray50")
        cv.create_text(cx, cy + 110, text=text, fill=GOLD if q == 1 else ("#ff8a80" if q < 0 else MINT), width=w - 120,
                       font=(_fn.UI_FONT, 13, "bold"))
        self._btn(cx - 190, cy + 150, cx - 10, cy + 192, "Cook again", "again", "#2a9d3f", 11)
        self._btn(cx + 10, cy + 150, cx + 190, cy + 192, "Feed my pets", "pets", "#c77dff", 11)


# ---------------------------------------------------------------------- ------------------- Pet care window
class PetCareWindow(tk.Toplevel):
    def __init__(self, master, field, on_close=None):
        super().__init__(master)
        winfx.prepare(self)
        self.title("My Pets")
        self.configure(bg=_TROPHY_BG)
        self.geometry("820x680")
        self.minsize(620, 440)
        self.field = field
        self.on_close = on_close
        self.msg, self.msg_col = "Hungry pets only grow when they are fed. Feed them what they ask for!", MINT
        self.hits = []
        self.t = 0
        self.cv = tk.Canvas(self, bg=_TROPHY_BG, highlightthickness=0)
        self.sb = tk.Scrollbar(self, orient="vertical", command=self.cv.yview)
        self.cv.configure(yscrollcommand=self.sb.set)
        self.sb.pack(side="right", fill="y")
        self.cv.pack(side="left", fill="both", expand=True)
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.cv.bind(seq, self._wheel)
        self.cv.bind("<Button-1>", self._click)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self._job = None
        self._loop()
        winfx.present(self, master, size=(820, 680))

    def close(self):
        if self._job is not None:
            try:
                self.after_cancel(self._job)
            except Exception:
                pass
        if callable(self.on_close):
            self.on_close()
        winfx.dismiss(self)

    def _wheel(self, e):
        step = -1 if (getattr(e, "num", 0) == 4 or getattr(e, "delta", 0) > 0) else 1
        self.cv.yview_scroll(step * 2, "units")

    def _loop(self):
        try:
            if not self.winfo_exists():
                return
            self.t += 3
            self.render()
        except tk.TclError:
            return
        self._job = self.after(100, self._loop)

    def _click(self, e):
        x, y = self.cv.canvasx(e.x), self.cv.canvasy(e.y)
        for x1, y1, x2, y2, act in self.hits:
            if x1 <= x <= x2 and y1 <= y <= y2:
                if act == "bakery":
                    self.field.open_bakery()
                elif act == "shop":
                    self.field.open_shop()
                elif act == "close":
                    self.close()
                elif act.startswith("feed:"):
                    _, kind, did, q = act.split(":")
                    ok, text = self.field.pet_feed(kind, did, int(q))
                    self.msg, self.msg_col = text, (MINT if ok else "#ff8a80")
                return

    def render(self):
        cv = self.cv
        cv.delete("all")
        self.hits = []
        w = max(600, cv.winfo_width())
        f = self.field
        perks = f.save.data["perks"]
        store = pet_store(perks)
        inv = dish_inv(perks)
        now = time.time()
        cv.create_text(w / 2, 28, text="MY PETS", fill=GOLD, font=(_fn.UI_FONT, 22, "bold"))
        cv.create_text(w / 2, 56, text=self.msg, fill=self.msg_col, font=(_fn.UI_FONT, 10, "bold"), width=w - 40)
        for x1, x2, label, act, col in ((16, 100, "Close", "close", "#56655b"), (w - 210, w - 126, "Bakery", "bakery", "#e76f51"),
                                         (w - 116, w - 16, "Oscar's Cart", "shop", "#2a9d3f")):
            rrect(cv, x1, 14, x2, 40, 9, fill=col, outline=OUT, width=2)
            cv.create_text((x1 + x2) / 2, 27, text=label, fill="white", font=(_fn.UI_FONT, 9, "bold"))
            self.hits.append((x1, 14, x2, 40, act))
        y = 82
        owned = [k for k in PET_IDS if k in store]
        if not owned:
            cv.create_text(w / 2, 200, text="You have no pets yet. \nBuy an egg at Oscar's cart and keep it warm!", fill=CREAM,
                           font=(_fn.UI_FONT, 13, "bold"), justify="center")
        dishes_have = [(did, q) for did in DISH_ORDER for q in (0, 1) if inv[did][q] > 0]
        for kind in owned:
            rec = store[kind]
            info = PET_INFO[kind]
            stg = rec["stage"]
            ch = 168 if stg != "egg" else 118
            rrect(cv, 16, y, w - 16, y + ch, 14, fill=CARD, outline=info["spot"], width=3)
            # portrait
            cv.create_oval(34, y + 14, 134, y + ch - 14, fill="#1f3a2a", outline=OUT, width=2)
            scale = {"egg": 2.4, "baby": 2.3, "teen": 2.0, "adult": 1.6, "prime": 1.5, "super": 1.15}[stg]
            draw_pet_portrait(cv, 84, y + ch - 36, kind, stg, self.t, scale, shiny=bool(rec.get("shiny")))
            nm = pet_name(kind, stg)
            cv.create_text(150, y + 20, text=f"{nm}", anchor="w", fill="white", font=(_fn.UI_FONT, 13, "bold"))
            cv.create_text(w - 34, y + 20, text=STAGE_LABEL[stg].upper(), anchor="e", fill=info["spot"] if stg != "egg" else GOLD,
                           font=(_fn.UI_FONT, 10, "bold"))
            text, col = pet_status(kind, rec, now)
            cv.create_text(150, y + 42, text=text, anchor="w", fill=col, font=(_fn.UI_FONT, 10, "bold"))
            # progress bar
            bx1, bx2, by = 150, w - 34, y + 58
            rrect(cv, bx1, by, bx2, by + 14, 6, fill="#14231a", outline=OUT, width=2)
            if stg == "egg":
                frac = 1 - (rec["hatch_at"] - now) / info["hatch"]
                lbl = "hatching"
            elif stg == "adult":
                frac, lbl = (now - rec.get("adult_at", now)) / ADULT_TO_PRIME, "maturing"
            elif stg == "prime":
                tfrac = (now - rec.get("prime_at", now)) / PRIME_TO_SUPER
                ofrac = rec.get("prime_treats", 0) / PRIME_TREATS
                frac = min(tfrac, ofrac)
                lbl = f"evolving   treats {min(PRIME_TREATS, rec.get('prime_treats', 0))}/{PRIME_TREATS}"
            elif stg == "super":
                frac, lbl = 1.0, "SUPER EVOLVED" + ("   (SHINY!)" if rec.get("shiny") else "")
            else:
                need = meals_needed(kind, stg)
                part = 0.0
                if now < rec["fed_until"]:
                    part = 1 - (rec["fed_until"] - now) / GROW_SEC
                frac = (rec["stage_meals"] + max(0.0, min(1.0,
part))) / need
                lbl = f"meals {rec['stage_meals']}/{need}"
            frac = max(0.0, min(1.0, frac))
            if frac > 0.01:
                rrect(cv, bx1 + 2, by + 2, bx1 + 2 + (bx2 - bx1 - 4) * frac, by + 12, 5, fill=info["spot"] if stg != "egg" else "#ffe066", outline="")
            cv.create_text((bx1 + bx2) / 2, by + 7, text=lbl, fill="white", font=(_fn.UI_FONT, 7, "bold"))
            if stg == "egg":
                y += ch + 12
                continue
            # food row
            want = rec.get("want") if stg in ("baby", "teen") and now >= rec["fed_until"] else ""
            if want:
                draw_dish(cv, 172, y + 102, want, 1.1)
                cv.create_text(196, y + 94, text=f"Wants: {DISHES[want]['name']}", anchor="w", fill="#ffd166", font=(_fn.UI_FONT, 10, "bold"))
            else:
                cv.create_text(150, y + 94, text=(treat_label(rec) if stg in GROWN else "Not hungry right now."),
                               anchor="w", fill=CREAM, font=(_fn.UI_FONT, 9, "bold"))
            cx = 150
            cy = y + ch - 36
            if not dishes_have:
                cv.create_text(150, cy + 6, text="No food yet. Cook something in the Bakery!", anchor="w", fill="#92a398", font=(_fn.UI_FONT, 9, "bold"))
            for did, q in dishes_have:
                if cx + 90 > w - 20:
                    break
                can = (stg in GROWN) or (want == did)
                rrect(cv, cx, cy - 4, cx + 86, cy + 28, 8, fill="#2a9d3f" if can else "#3d4f44", outline=GOLD if (can and q) else OUT, width=2)
                draw_dish(cv, cx + 22, cy + 16, did, 0.8, star=bool(q))
                cv.create_text(cx + 76, cy + 12, text=f"x{inv[did] [q]}", anchor="e", fill="white", font=(_fn.UI_FONT, 9, "bold"))
                self.hits.append((cx, cy - 4, cx + 86, cy + 28, f"feed:{kind}:{did}:{q}"))
                cx += 92
            y += ch + 12
        cv.configure(scrollregion=(0, 0, w, y + 20))


# ---------------------------------------------------------------------- ------------------- PetMixin
ANIM_DUR = dict(jump=44, spin=40, dance=80, breath=100, roar=64, soar=170, party=110, power=90, stomp=54)
TEEN_ANIMS = ("jump", "spin", "dance")
# 3 tricks as a teenager
ADULT_ANIMS = ("breath", "roar", "soar", "party", "power", "stomp")
# 6 big tricks (plus riding!) as an adult
ANIM_DUR.update(nova=120, meteor=170, aurora=150, wink=60, sneeze=70, zzz=170)
SUPER_ANIMS = ADULT_ANIMS + ("nova", "meteor", "aurora", "wink", "sneeze", "zzz")
# 12 tricks as a SUPER EVOLVED pet. Some are rare easter eggs (sneeze, zzz, wink), and poking it a lot does more...
SUPER_POOL = ADULT_ANIMS + ("nova", "meteor", "aurora", "aurora", "wink", "wink", "zzz", "sneeze")
SUPER_FLAME = {"dragon": ("#22d3ee", "#a5f3fc", "#ffffff"), "phoenix": ("#1d4ed8", "#38bdf8", "#e0f2fe")}
METEOR_TEXT = {"chick": "SUNFALL!", "bunny": "STAR SHOWER!", "duck": "TIDE RAIN!", "dragon": "STORM CALL!", "phoenix": "BLUE METEORS!"}
EVO_FLASH, EVO_GROW, EVO_END = 100, 70, 190              # the evolution cutscene (in frames)
SUPER_QUIPS = {
    "chick": ("Cock-a-doodle... SUN!", "I AM the sunrise.", "Bow before the fluff.", "*preens an entire sunset*", "Seen my tail? Of course you have."),
    "bunny": ("*stares at the moon. the moon blinks first*", "Moon says hi.", "Carrots taste better in orbit.", "I ate a star. Crunchy.", "Thump. (That was my whole speech.)"),
    "duck": ("Quack. Respectfully.", "Every pond is MY pond.", "The crown is NOT optional.", "*dignified bubbling*", "Make way for the Emperor!"),
    "dragon": ("*static crackles*", "I summoned this weather. Probably.", "ROAR. But gently.", "Do NOT call me a lizard.", "Thunder? Just me clearing my throat."),
    "phoenix": ("I've done this before.", "Reborn. Again. Fashionably.", "Blue flames are cooler. Literally.", "*molts glitter*", "Ash is just feathers having a nap."),
}
CAT_AWE = {
    "jiji": ("...It used to fit in my paw.", "I am not impressed. (I am slightly impressed.)", "*pretends its shadow is a cloud*"),
    "lily": ("Wowwww! So BIG!", "Can I pet it? Can I pet it?!", "It's like a mountain but it likes me!"),
    "oscar": ("That is a LOT of delivery capacity.", "Does it deliver? I'd tip. Heavily.", "Wide load! Wide load coming through!"),
    "marites": ("Sis!! Did you SEE the size?!", "Hala! Breaking news, it's HUGE!", "Sis, take a photo. No wait, I need a wider lens."),
}
SUPER_RIDE_LINES = {
    "jiji": ("I can see the whole garden. I'm in charge now.", "...Highest cat in the land. Don't tell the others."),
    "lily": ("I'm on top of the WORLD!", "Wheee, it's SO tall!"),
    "oscar": ("Aerial delivery service!", "Penthouse view, no rent!"),
    "marites": ("Sis!! I can see my house from here!", "Hala, breaking news from the clouds!"),
}


def anim_pool(stg):
    if stg == "super":
        return SUPER_POOL
    return TEEN_ANIMS if stg == "teen" else ADULT_ANIMS


ROAR_TEXT = {"chick": "PEEP!!", "bunny": "THUMP!", "duck": "QUACK!!", "dragon": "ROAAAR!", "phoenix": "SCREEEE!"}
SEAT_X = {"chick": -4.5, "bunny": -3.5, "duck": -4.5, "dragon": -2.5, "phoenix": -3.5}          # where on the back the saddle sits
PET_MOUTH = {"chick": (11, -20), "bunny": (10, -17), "duck": (16, -19), "dragon": (20, -19), "phoenix": (16, -37)}
RIDE_LINES = {
    "jiji": ("*claws in* Not the fur! GO GO GO!", "Giddy up, I am the captain now.", "This is dignified. Totally."),
    "lily": ("Wheee!! Faster, faster!", "I'm flying! Look at me, Jiji!", "Yay yay yay!"),
    "oscar": ("Hold the cart!! Wait, no cart. Whoa!", "Best delivery route EVER!", "Free ride! Tip not included."),
    "marites": ("Sis!! I'm riding it! Tell EVERYONE!", "Hala! This is breaking news!", "Sis, hold my tea, we're flying!"),
}


def pet_top(kind, si):
    """How tall a pet is (relative units) for putting bubbles above it. si: 0 egg, 1 baby, 2 teen, 3 adult."""
    if si == 0:
        return -23
    if si >= 5:
        return SUPER_TOP[kind] - 6
    si = min(si, 3)
    return {"chick": -31, "bunny": (-40, -47, -56)[si - 1], "duck": -30, "dragon": (-33, -36, -38)[si - 1], "phoenix": -56}[kind]


class PetMixin:
    # ------------------------------------------------------------------ windows
    def open_bakery(self):
        self.shop_boot()
        audio.sfx("toast")
        w = getattr(self, "_bakery_win", None)
        if w is not None and w.winfo_exists():
            w.lift()
            return
        self._bakery_win = BakeryWindow(self.winfo_toplevel(), self, on_close=lambda: setattr(self, "_bakery_win", None))

    def open_pets(self):
        self.shop_boot()
        audio.sfx("toast")
        w = getattr(self, "_pets_win", None)
        if w is not None and w.winfo_exists():
            w.lift()
            return
        self._pets_win = PetCareWindow(self.winfo_toplevel(), self, on_close=lambda: setattr(self, "_pets_win", None))

    # ------------------------------------------------------------------ boot
    def pet_boot(self):
        perks = self.save.data["perks"]
        store = pet_store(perks)
        for k in list(perks.get("pets", [])):                  # pets from the old shop: already hatched babies
            if k in PET_INFO and k not in store:
                store[k] = new_pet_record(k, hatched=True)
        perks["pets"] = [k for k in PET_IDS if k in store]
        pantry(perks)
        dish_inv(perks)
        self.pets = []
        self._pet_rings = []
        self._catoff = {}
        self._off_home = None
        self._cd = None
        self._ride = None
        self.wxfx = WeatherFX(self)
        for who in CATS:                                        # grab a cat and drop it on an adult pet to ride
            self.tag_bind(who, "<B1-Motion>", lambda e, w=who: self._cat_drag(w, e), add="+")
            self.tag_bind(who, "<ButtonRelease-1>", lambda e, w=who: self._cat_drop(w, e), add="+")
        self.tag_bind("pet", "<Button-1>", self._pet_clicked)
        self.tag_bind("pet", "<Double-Button-1>", lambda _e: self.open_pets())

    def _new_pet(self, kind):
        x = random.uniform(self.W * 0.15, self.W * 0.85)
        y = self._pet_y(kind)
        return dict(kind=kind, x=x, y=y, tx=x, ty=y, d=1, wait=random.randint(10, 80), ph=0.0, anim=None,
                    anim_next=random.randint(250, 700), eat=None, cx=x, cy=y, rider=None, sd=1)

    def _pet_y(self, kind):
        lo, hi = (self.H * 0.3, self.H * 0.5) if kind == "phoenix" else (self.H * 0.62, self.H - 26)
        rec = pet_store(self.save.data["perks"]).get(kind)
        if rec and rec.get("stage") == "super":                  # a giant keeps its head on screen
            lo = max(lo, -SUPER_TOP[kind] * self._k(kind, "super") + 24)
            hi = max(hi, lo + 4)
        return random.uniform(lo, max(lo + 4, hi))

    def _pet_rt(self, kind):
        for p in getattr(self, "pets", []):
            if p["kind"] == kind:
                return p
        return None

    # ------------------------------------------------------------------ PRIME and SUPER EVOLVED pets
    def _k(self, kind, stg):
        """Drawing scale of a pet. A super pet is about 1.4x an adult, but never taller than the garden."""
        if stg != "super":
            return PET_K[stg]
        return max(2.7, min(PET_K["super"], self.H * 0.78 / -SUPER_TOP[kind]))

    def _pet_evolve_event(self, p, rec, ev):
        kind = p["kind"]
        info = PET_INFO[kind]
        x, y = p["x"], p["y"]
        if ev == "prime":
            audio.sfx("levelup", 0.7)
            for i in range(4):
                self._ring(x, y - 30, 6 + i * 6, 150 + i * 30, 28 + i * 4, ("#ffd166", "#fff3b0", "#ff9ecb", "#4cc9f0")[i], 5)
            self.burst(x, y - 40)
            self.heart(x, y - 50, 6)
            self._pop_text(x, y - 130, "PRIME!", 18, "#ffd166", 100)
            self._pet_banner(f"{pet_name(kind, 'prime')} is in its PRIME!", f"Aura awakened. Give it {PRIME_TREATS} treats and 2 days.", info["spot"])
            self._anim_start(p, "power")
        else:                                                   # "super": the cutscene plays in _evo_step
            p["evo"] = dict(t=0)
            p["anim"] = None
            p["eat"] = None
            self.save.stat("pets_super")
            if rec.get("shiny"):
                self.save.stat("secret_shiny")
        self.check_trophies()
        self.update_hud()
        self.save.dirty = True

    def _evo_step(self, p, rec, k, ox, oy, sx, sy):
        """The SUPER EVOLUTION cutscene: it shakes and glows, a flash, then it grows (and bounces) to 3x its size."""
        kind = p["kind"]
        e = p["evo"]
        n = e["t"]
        e["t"] += 1
        p["anim"] = None
        p["eat"] = None
        p["freeze"] = 1
        p["anim_next"] = max(p["anim_next"], 300)
        kp = PET_K["prime"]
        ks = self._k(kind, "super")
        cols = SUPER_COL[kind]
        cx_, cy_ = p["cx"], p["cy"] - 36 * kp / 1.3
        T2 = (f"pet_{kind}",)
        dstg = "prime"
        if n < EVO_FLASH:
            u = n / EVO_FLASH
            ox = math.sin(n * 1.7) * (0.5 + u * 3.5)
            k = kp * (1 + 0.1 * math.sin(n * 0.3) * u)
            if n == 0:
                audio.sfx("riser", 0.7)
                self._pop_text(cx_, cy_ - 80, "...something is happening...", 11, "#ffffff", 80)
            if n % 3 == 0:                                      # light streams in from all around
                ang = random.uniform(0, 6.28)
                r = random.uniform(90, 160)
                px, py = cx_ + math.cos(ang) * r, cy_ + math.sin(ang) * r * 0.7
                i = self.create_text(px, py, text=random.choice("\u2726\u2727"), fill=random.choice(cols),
                                     font=("TkDefaultFont", random.randint(10, 16), "bold"), tags=("fx",))
                self.add_particle([i], (cx_ - px) / 14, (cy_ - py) / 14, 0.0, 14, 0.0)
            if n % 25 == 0:
                self._ring(cx_, cy_, 130, 12, 24, cols[(n // 25) % 4], 4)
            gl = 20 + u * 60
            self.create_oval(cx_ - gl, cy_ - gl * 0.9, cx_ + gl, cy_ + gl * 0.9, fill="#ffffff", outline="",
                             stipple="gray12" if u < 0.6 else "gray25", tags=T2)
        else:
            dstg = "super"
            if n == EVO_FLASH:
                audio.sfx("fanfare", 0.8)
                audio.sfx("boom", 0.7)
                for st_, life in (("gray50", 7), ("gray75", 3)):
                    i = self.create_rectangle(0, 0, self.W, self.H, fill="#ffffff", outline="", stipple=st_, tags=("fx",))
                    self.add_particle([i], 0, 0, 0, life, 0)
                for j in range(4):
                    self._ring(cx_, cy_, 10, 320 + j * 60, 30 + j * 6, cols[j], 6)
                self.burst(cx_, cy_)
                self.heart(cx_, cy_, 8)
                self._pop_text(cx_, cy_ - 110, "SUPER EVOLUTION!", 20, "#ffd166", 120)
                shiny = " SHINY!!" if rec.get("shiny") else ""
                self._pet_banner(f"{pet_name(kind, 'super')}!", "SUPER EVOLVED! Enormous and full of secrets." + shiny, PET_INFO[kind]["spot"])
                try:
                    self.jump = max(self.jump, 16)
                except Exception:
                    pass
                who = random.choice(CATS)
                if who in CAT_AWE:
                    self._cat_say(who, random.choice(CAT_AWE[who]), 4200)
            u = min(1.0, (n - EVO_FLASH) / EVO_GROW)
            c1 = 1.70158
            ease = 1 + (c1 + 1) * (u - 1) ** 3 + c1 * (u - 1) ** 2        # grows with a little bounce at the end
            k = kp + (ks - kp) * ease
            if n % 5 == 0 and u < 1.0:
                self.spark(cx_ + random.uniform(-60, 60), cy_ - random.uniform(0, 120), 1, 1.5)
            if n >= EVO_END:
                p["evo"] = None
                p["wait"] = 60
        need = -SUPER_TOP[kind] * ks + 24                       # glide down so the head stays on screen
        if n >= EVO_FLASH - 40 and p["y"] < need:
            p["y"] = min(need, p["y"] + 3.0)
        p["tx"], p["ty"] = p["x"], p["y"]
        return k, dstg, ox, oy, sx, sy

    def _grown_fx(self, p, rec, k, stg):
        """Ambient effects for Prime and Super pets, a super pet's gifts, and keeping it on screen."""
        kind = p["kind"]
        cx, cy = p["cx"], p["cy"]
        if stg == "prime":
            if self.t % 14 == 0:
                self.spark(cx + random.uniform(-28, 28), cy - random.uniform(5, 60), 1, 0.6)
            return
        need = -SUPER_TOP[kind] * k + 24
        if p["y"] < need:
            p["y"] += min(3.0, need - p["y"])
        p["ty"] = max(p["ty"], need)
        if self.t % 10 == 0:
            self._flavor(kind, cx + random.uniform(-40, 40) * k / 3, cy - random.uniform(0, 50) * k / 3, 1)
        if rec.get("shiny") and self.t % 6 == 0:
            i = self.create_text(cx + random.uniform(-60, 60) * k / 3, cy - random.uniform(0, 80) * k / 3, text="\u2726",
                                 fill=_hue(self.t, random.random(), 0.6), font=("TkDefaultFont", random.randint(9, 14), "bold"), tags=("fx",))
            self.add_particle([i], random.uniform(-0.8, 0.8), random.uniform(-1.6, -0.3), 0.0, 30, 0.4)
        if rec.get("wx_ready", 0.0) <= time.time() and not p.get("wx") and self.t % 160 == 0:       # "tap me!" twinkle when the weather is ready
            self.spark(cx + random.uniform(-30, 30) * k / 3, cy - random.uniform(30, 90) * k / 3, 1, 0.5)
        if p["anim"] is None and p["eat"] is None and not p.get("rider") and not p.get("evo") and not p.get("wx"):
            p["gift_t"] = p.get("gift_t", random.randint(5400, 12000)) - 1
            if p["gift_t"] <= 0:
                p["gift_t"] = random.randint(6000, 14000)
                self._pet_gift(p, k)

    def _pet_gift(self, p, k):
        """SECRET: now and then a super pet coughs up a present."""
        mx, my = self._mouth_xy(p, k)
        col = random.choice(("#e63946", "#4cc9f0", "#9d4edd", "#52b788"))
        ids = [self.create_rectangle(mx - 7, my - 7, mx + 7, my + 7, fill=col, outline=OUT, width=2, tags=("fx",)),
               self.create_line(mx - 7, my, mx + 7, my, fill="#ffd166", width=2, tags=("fx",)),
               self.create_line(mx, my - 7, mx, my + 7, fill="#ffd166", width=2, tags=("fx",))]
        self.add_particle(ids, p["d"] * 1.5, -4.0, 0.25, 50, 0.0)
        self._pop_text(mx, my - 40, "A GIFT!", 13, "#ffd166", 80)
        self.heart(p["cx"], p["cy"] - 60, 3)
        self.add_xp(10, check=False)
        try:
            key = random.choice(("bread", "wish", "fly"))
            self.counts[key] += 2
            self.sync_save()
            self._pop_text(mx, my - 18, f"+2 {RES_INFO[key][0]}", 10, RES_INFO[key][1], 80)
        except Exception:
            pass
        audio.sfx("success", 0.5)
        self.stat("secret_gift")

    def _super_anim(self, p, name, n, dur, k, u):
        """The six extra super tricks. Returns the pose: (dx, dy, squash_x, squash_y, mouth_open)."""
        kind, d = p["kind"], p["d"]
        cx, cy = p["cx"], p["cy"]
        cols = SUPER_COL[kind]
        kk = k / 3.0
        top = -SUPER_TOP[kind] * k
        ox = oy = 0.0
        sx = sy = 1.0
        mouth = 0.0
        if name == "nova":
            cx_, cy_ = cx, cy - 30 * kk
            if n < 50:
                oy = -min(1.0, n / 30) * 8 * kk
                sy = 1.0 - 0.05 * math.sin(n * 0.4)
                mouth = 2.0
                for _ in range(2):
                    ang = random.uniform(0, 6.28)
                    r = random.uniform(80, 140) * kk
                    px, py = cx_ + math.cos(ang) * r, cy_ + math.sin(ang) * r * 0.6
                    i = self.create_text(px, py, text=random.choice("\u2726\u2727"), fill=random.choice(cols),
                                         font=("TkDefaultFont", random.randint(10, 16), "bold"), tags=("fx",))
                    self.add_particle([i], (cx_ - px) / 14, (cy_ - py) / 14, 0.0, 14, 0.0)
                if n % 12 == 0:
                    self._ring(cx_, cy_, 120 * kk, 10, 14, cols[(n // 12) % 4], 3)
            elif n == 50:
                audio.sfx("boom", 0.6)
                audio.sfx("levelup", 0.5)
                for j in range(4):
                    self._ring(cx_, cy_, 10, (170 + j * 50) * kk, 26 + j * 4, cols[j], 6)
                for j in range(20):
                    ang = j * 2 * math.pi / 20
                    i = self.create_oval(cx_ - 4, cy_ - 4, cx_ + 4, cy_ + 4, fill=cols[j % 4], outline="", tags=("fx",))
                    self.add_particle([i], math.cos(ang) * 6, math.sin(ang) * 4.2, 0.0, 30, 0.0)
                self._pop_text(cx_, cy_ - top * 0.6, "SUPERNOVA!", 20, "#ffffff", 80)
                self.burst(cx_, cy_)
                try:
                    self.jump = max(self.jump, 14)
                except Exception:
                    pass
                self.add_xp(5, check=False)
            else:
                oy = -max(0.0, 1 - (n - 50) / 16) * 8 * kk
        elif name == "meteor":
            mouth = 2.0 if n < 30 else 0.0
            if n == 0:
                audio.sfx("shooting", 0.5)
                self._pop_text(cx, cy - top - 24, METEOR_TEXT[kind], 17, cols[0], 70)
            if 12 < n < dur - 40 and n % 3 == 0:
                px = random.uniform(30, self.W - 30)
                r = random.uniform(3, 6)
                head = self.create_oval(px - r, -10 - r, px + r, -10 + r, fill=random.choice(cols), outline="#ffffff", tags=("fx",))
                tail = self.create_line(px, -10, px + 14, -34, fill=random.choice(cols), width=3, tags=("fx",))
                self.add_particle([head, tail], -3.4, 8.0, 0.05, int((self.H + 40) / 8.0), 0.0)
        elif name == "aurora":
            mouth = 1.0
            if n == 0:
                audio.sfx("sparkle", 0.5)
                self._pop_text(cx, cy - top - 24, "AURORA!", 17, "#86efac", 70)
            if n % 2 == 0 and n < dur - 20:
                for _ in range(3):
                    px = random.uniform(self.W * 0.05, self.W * 0.95)
                    py = random.uniform(self.H * 0.04, self.H * 0.3)
                    w_, h_ = random.uniform(6, 14), random.uniform(24, 60)
                    i = self.create_oval(px - w_, py - h_, px + w_, py + h_, fill=random.choice(("#34d399", "#22d3ee", "#a78bfa", "#f472b6", "#86efac")),
                                         outline="", stipple="gray25", tags=("fx",))
                    self.add_particle([i], random.uniform(-0.3, 0.3), 0.25, 0.0, 40, 1.0)
        elif name == "wink":
            hx, hy = _HEAD[kind]
            mouth = 1.0
            if n == 22:
                ex, ey = cx + d * (hx + 3) * k, cy + (hy - 2) * k
                self.spark(ex, ey, 4, 1.8)
                self._pop_text(ex, ey - 40, "*wink*", 12, "#ffffff", 60)
                self.heart(cx, cy - top * 0.7, 3)
        elif name == "sneeze":
            mx, my = self._mouth_xy(p, k)
            if n < 40:
                ox = -d * (n / 40) * 3 * kk
                oy = -(n / 40) * 2 * kk
                sy = 1.0 + 0.06 * (n / 40)
                mouth = 0.5 + n / 40 * 2.5
                if n == 6:
                    self._pop_text(cx + d * 20 * kk, cy - top * 0.8, "ah... ah...", 12, "#ffffff", 50)
            else:
                if n == 40:
                    audio.sfx("boom", 0.4)
                    self._pop_text(cx + d * 20 * kk, cy - top * 0.8, "ACHOO!", 18, "#ffffff", 70)
                    for _ in range(14):
                        i = self.create_oval(mx - 3, my - 3, mx + 3, my + 3, fill=random.choice(cols), outline="", tags=("fx",))
                        self.add_particle([i], d * random.uniform(3, 9), random.uniform(-3, 1.5), 0.1, 30, 0.2)
                    self.leaves(cx, cy, 12)
                    try:
                        self.jump = max(self.jump, 12)
                    except Exception:
                        pass
                    self.stat("secret_sneeze")
                ox = -d * max(0.0, 1 - (n - 40) / 16) * 5 * kk
                mouth = 3.0 if n < 54 else 0.0
        elif name == "zzz":
            sy = 0.93 + 0.02 * math.sin(n * 0.12)
            if n == 0:
                p["zpoke"] = 0
                self._pop_text(cx, cy - top - 10, "*yawn*", 12, "#cdeaff", 60)
            if n % 24 == 8:
                hx, hy = _HEAD[kind]
                self._pop_text(cx + d * hx * k, cy + hy * k - 30, random.choice(("z", "Z", "Zz")), 14 + ((n // 24) % 3) * 3, "#cdeaff", 70)
            if n == dur - 1:
                self.heart(cx, cy - top * 0.6, 2)
                self.stat("secret_nap")
        return ox, oy, sx, sy, mouth

    def _wx_cancel(self):
        for q in getattr(self, "pets", []):
            q["wx"] = None
        w = getattr(self, "wxfx", None)
        if w is not None:
            w.stop()

    def _weather_try(self, p, rec, kind):
        """Clicking a super pet calls the weather that suits it (5 minute cooldown). True if the click was used for that."""
        if p.get("wx"):
            return True
        an = p["anim"]
        if p.get("evo") or p.get("rider") or p["eat"] is not None or (an is not None and an["n"] == "zzz"):
            return False
        k = self._k(kind, "super")
        top = -SUPER_TOP[kind] * k
        now = time.time()
        left = rec.get("wx_ready", 0.0) - now
        if left > 0:
            if self.t >= p.get("wx_msg", 0):
                p["wx_msg"] = self.t + 120
                m, s = divmod(int(left) + 1, 60)
                self._pop_text(p["cx"], p["cy"] - top - 44, f"Weather ready in {m}:{s:02d}", 10, "#cdeaff", 80)
            return False
        if self.wxfx.active:
            self._pop_text(p["cx"], p["cy"] - top - 44, "The sky is busy!", 11, "#cdeaff", 70)
            return True
        rec["wx_ready"] = now + WX_CD
        self.save.dirty = True
        p["anim"] = None
        p["eat"] = None
        p["wx"] = dict(t=0)
        self.wxfx.start(kind, self.W, self.H)
        title, col = WX_INFO[kind]
        audio.sfx("levelup", 0.6)
        self._pop_text(p["cx"], p["cy"] - top - 44, title, 18, col, 110)
        for i in range(3):
            self._ring(p["cx"], p["cy"] - top * 0.4, 10 + i * 8, 120 + i * 30, 26 + i * 4, col, 4)
        try:
            self.jiji_say(random.choice(WX_CAT[kind]))
        except Exception:
            pass
        return True

    def _wx_pet(self, p, rec, k, ox, oy, sx, sy, mouth):
        """While the weather is out, the super pet shrinks to adult size, wears its weather form, then grows back."""
        w = p["wx"]
        n = w["t"]
        w["t"] += 1
        kind = p["kind"]
        ka = PET_K["adult"]
        ks = k
        sh = WX_SHRINK
        col = WX_INFO[kind][1]
        if n < sh:
            k, dstg = ks + (ka - ks) * _wx_ease(n / sh), "super"
        elif n < WX_DUR - sh:
            k, dstg = ka, "weather"
            oy -= abs(math.sin(n * 0.1)) * 2.0 * ka
            mouth = 2.0 if (n // 40) % 3 == 1 else 0.0
            if n % 9 == 0:
                self.spark(p["cx"] + random.uniform(-26, 26), p["cy"] - random.uniform(20, 70), 1, 0.8)
        else:
            k, dstg = ka + (ks - ka) * _wx_ease((n - (WX_DUR - sh)) / sh), "super"
        if n in (sh, WX_DUR - sh):                          # the change itself
            for i in range(3):
                self._ring(p["cx"], p["cy"] - 30, 8 + i * 6, 90 + i * 22, 20 + i * 3, col, 4)
            self.burst(p["cx"], p["cy"] - 40)
            audio.sfx("pop", 0.5)
        if n >= WX_DUR - 1:
            p["wx"] = None
            self.wxfx.stop()
            audio.sfx("success", 0.4)
        return k, dstg, ox, oy, sx, sy, mouth

    def _super_poke(self, p, rec, kind):
        """Clicking a super pet: quips, and two secrets (tickling it, and trying to wake it up)."""
        if rec["stage"] != "super" or p.get("evo"):
            return
        k = self._k(kind, "super")
        top = -SUPER_TOP[kind] * k
        pokes = [x for x in p.get("pokes", []) if self.t - x < 100] + [self.t]
        p["pokes"] = pokes
        an = p["anim"]
        if an is not None and an["n"] == "zzz":                   # SECRET: it is fast asleep
            p["zpoke"] = p.get("zpoke", 0) + 1
            self._pop_text(p["cx"], p["cy"] - top - 20, "...zzz...", 11, "#cdeaff", 60)
            if p["zpoke"] == 3:
                self._pop_text(p["cx"], p["cy"] - top * 0.6, "Nothing can wake it!", 12, "#ffd166", 90)
                self.stat("secret_coma")
            return
        if len(pokes) >= 7:                                       # SECRET: tickle it
            p["pokes"] = []
            self._pop_text(p["cx"], p["cy"] - top - 20, "HEHE! TICKLISH!", 14, "#ff9ecb", 90)
            self.heart(p["cx"], p["cy"] - top * 0.6, 6)
            if p["anim"] is None and p["eat"] is None and not p.get("rider"):
                self._anim_start(p, "spin")
            self.stat("secret_tickle")
        elif random.random() < 0.5:
            self._pop_text(p["cx"], p["cy"] - top - 24, random.choice(SUPER_QUIPS[kind]), 10, PET_INFO[kind]["spot"], 110)

    def _super_social(self):
        """SECRET: two super pets that meet become best friends."""
        if self.t < getattr(self, "_friend_cd", 0):
            return
        store = pet_store(self.save.data["perks"])
        sup = [p for p in self.pets if (store.get(p["kind"]) or {}).get("stage") == "super" and not p.get("evo")]
        for i in range(len(sup)):
            for j in range(i + 1, len(sup)):
                a, b = sup[i], sup[j]
                if (abs(a["x"] - b["x"]) < 150 and abs(a["y"] - b["y"]) < 50 and a["anim"] is None and b["anim"] is None
                        and a["eat"] is None and b["eat"] is None):
                    self._friend_cd = self.t + 900
                    a["d"] = 1 if a["x"] < b["x"] else -1
                    b["d"] = -a["d"]
                    for q in (a, b):
                        self.heart(q["cx"], q["cy"] - 80, 4)
                    self._pop_text((a["cx"] + b["cx"]) / 2, min(a["cy"], b["cy"]) - 120, "BEST FRIENDS!", 15, "#ff9ecb", 90)
                    self.stat("secret_friends")
                    return

    # ------------------------------------------------------------------ feeding
    def pet_feed(self, kind, did, q):
        self.shop_boot()
        perks = self.save.data["perks"]
        store = pet_store(perks)
        rec = store.get(kind)
        if not rec:
            return False, "You don't have that pet."
        inv = dish_inv(perks)
        if did not in DISHES:
            return False, "Pick a dish to feed first."
        q = 1 if q else 0
        if inv[did][q] <= 0:
            return False, "You don't have that dish."
        now = time.time()
        stg = rec["stage"]
        info = PET_INFO[kind]
        nm = pet_name(kind, stg)
        if stg == "egg":
            return False, "Eggs can't eat. Wait for it to hatch!"
        if stg in GROWN:
            if now < rec.get("treat_until", 0):
                return False, f"{nm} is stuffed. Try again in a moment."
            rec["treat_until"] = now + TREAT_CD
            msg = f"{nm} munches the {DISHES[did]['name']}. So happy!"
            if stg == "prime":
                if rec.get("prime_treats", 0) < PRIME_TREATS:
                    rec["prime_treats"] = rec.get("prime_treats", 0) + 1
                    msg = f"{nm} loves it! Evolution treats {rec['prime_treats']}/{PRIME_TREATS}."
                else:
                    msg = f"{nm} munches the {DISHES[did]['name']}. It already has all its evolution treats!"
        else:
            need = meals_needed(kind, stg)
            if rec["stage_meals"] >= need:
                return False, f"{nm} has eaten enough and is about to grow up!"
            if now < rec["fed_until"]:
                return False, f"{nm} is still full. Come back when it's hungry."
            if rec["want"] and did != rec["want"]:
                return False, f"{nm} wants {DISHES[rec['want']]['name']}, not {DISHES[did]['name']}!"
            rec["stage_meals"] += 1
            rec["fed_until"] = now + GROW_SEC - (120 if q else 0)
            rec["last_dish"] = did
            rec["want"] = ""
            msg = f"Yum! {nm} is full and growing. ({rec['stage_meals']}/{need} meals)"
        inv[did][q] -= 1
        rec["fed_total"] = rec.get("fed_total", 0) + 1
        self.save.stat("pet_meals")
        self.save.dirty = True
        p = self._pet_rt(kind)
        if p is not None:
            p["eat"] = dict(t=0, did=did, star=bool(q))
            p["anim"] = None
        self.add_xp(4 if stg not in GROWN else 2, check=False)
        self.check_trophies()
        return True, msg

    # ------------------------------------------------------------------ clock
    def pets_tick(self, now):
        store = pet_store(self.save.data["perks"])
        changed = False
        for p in self.pets:
            rec = store.get(p["kind"])
            if rec is None:
                continue
            before = (rec["stage"], rec.get("want"))
            for ev in pet_advance(p["kind"], rec, now):
                self._pet_event(p, rec, ev)
                changed = True
            if before != (rec["stage"], rec.get("want")):
                changed = True
        if changed:
            self.save.dirty = True

    def _pet_event(self, p, rec, ev):
        kind = p["kind"]
        info = PET_INFO[kind]
        x, y = p["x"], p["y"]
        if ev == "hatched":
            audio.sfx("fanfare", 0.6)
            self.burst(x, y - 14)
            self._ring(x, y - 14, 8, 90, 24, "#ffffff", 4)
            for _ in range(12):
                sx_ = random.uniform(-3, 3)
                i = self.create_polygon(x, y - 14, x + 5, y - 17, x + 4, y - 10, fill=random.choice(("#ffffff", info["col"], info["spot"])),
                                        outline=OUT, tags=("fx",))
                self.add_particle([i], sx_, random.uniform(-4, -1.5), 0.2, 36, 0)
            self._pop_text(x, y - 60, "HATCHED!", 16, "#ffe066", 80)
            self._pet_banner(f"{info['name']} hatched!", "Feed it what it asks for so it can grow.", info["spot"])
            self.save.stat("pets_hatched")
            self._anim_start(p, "jump")
        elif ev in ("prime", "super"):
            self._pet_evolve_event(p, rec, ev)
            return
        else:
            audio.sfx("levelup", 0.6)
            for i in range(3):
                self._ring(x, y - 20, 6 + i * 6, 120 + i * 30, 26 + i * 4, ("#ffd166", "#ff9ecb", "#4cc9f0")[i], 4)
            self.burst(x, y - 30)
            self.heart(x, y - 40, 5)
            self._pop_text(x, y - 90, "GREW UP!", 16, "#ffd166", 90)
            if ev == "teen":
                self._pet_banner(f"{info['name']} is a teenager!", "New look and 3 new tricks. Keep feeding it!", info["spot"])
                self._anim_start(p, "spin")
            else:
                self._pet_banner(f"{info['adult_name']}!", "Fully grown! Try fire, flying... and riding!", info["spot"])
                self._anim_start(p, "power")
        self.check_trophies()
        self.update_hud()
        self.save.dirty = True

    def _pet_banner(self, title, desc, col):
        self.delete("petbanner")
        w = min(400, self.W - 24)
        x0 = (self.W - w) / 2
        y0 = 74 if self.is_phone() else 66
        T = ("petbanner",)
        rrect(self, x0 + 2, y0 + 3, x0 + w + 2, y0 + 55, 14, fill="#07110a", outline="", tags=T)
        rrect(self, x0, y0, x0 + w, y0 + 52, 14, fill="#2b1a0c", outline=col, width=3, tags=T)
        self.create_oval(x0 + 10, y0 + 8, x0 + 46, y0 + 44, fill=col, outline=OUT, width=3, tags=T)
        self.create_text(x0 + 28, y0 + 26, text="\u2665", fill="white", font=("TkDefaultFont", 16, "bold"), tags=T)
        self.create_text(x0 + 56, y0 + 12, text="PET NEWS", anchor="w", fill=GOLD, font=(_fn.UI_FONT, 7, "bold"), tags=T)
        self.create_text(x0 + 56, y0 + 28, text=title, anchor="w", fill="white", font=(_fn.UI_FONT, 11, "bold"), tags=T)
        self.create_text(x0 + 56, y0 + 43, text=desc, anchor="w", fill=CREAM, font=(_fn.UI_FONT, 8, "bold"), tags=T)
        self.tag_raise("petbanner")
        job = getattr(self, "_pb_job", None)
        if job:
            try:
                self.after_cancel(job)
            except Exception:
                pass
        self._pb_job = self.after(4500, lambda: self.delete("petbanner"))

    # ------------------------------------------------------------------ little effects
    def _pop_text(self, x, y, text, size=14, col="#ffffff", life=50, vy=-0.5):
        f = (_fn.UI_FONT, size, "bold")
        ids = [self.create_text(x + 1.5, y + 1.5, text=text, font=f, fill=OUT, tags=("fx",)),
               self.create_text(x, y, text=text, font=f, fill=col, tags=("fx",))]
        self.add_particle(ids, 0, vy, 0, life, 0)

    def _flame(self, x, y, vx, vy, life, size, ay=-0.03, cols=None):
        cols = cols or getattr(self, "_fc", None) or ("#ff3b3b", "#ff8c00", "#ffd23f")
        s = max(2.0, size)
        i = self.create_oval(x - s, y - s, x + s, y + s, fill=random.choice(cols), outline="", tags=("fx",))
        self.add_particle([i], vx, vy, ay, life, 0.2)

    def _note(self, x, y):
        i = self.create_text(x, y, text=random.choice("\u266a\u266b"), fill=random.choice(("#ffd166", "#ff9ecb", "#4cc9f0", "#95d5b2")),
                             font=("TkDefaultFont", random.randint(11, 15), "bold"), tags=("fx",))
        self.add_particle([i], random.uniform(-0.5, 0.5), -1.0, 0, 42, 0.5)

    def _ring(self, x, y, r, rmax, life, col, w=3):
        self._pet_rings.append(dict(x=x, y=y, r=r, vr=(rmax - r) / max(1, life), life=life, max=life, col=col, w=w))

    def _draw_rings(self):
        self.delete("pet_ring")
        keep = []
        for g in self._pet_rings:
            g["r"] += g["vr"]
            g["life"] -= 1
            if g["life"] <= 0:
                continue
            keep.append(g)
            wd = max(1, int(g["w"] * g["life"] / g["max"] + 0.5))
            self.create_oval(g["x"] - g["r"], g["y"] - g["r"] * 0.55, g["x"] + g["r"], g["y"] + g["r"] * 0.55,
                             outline=g["col"], width=wd, tags=("pet_ring",))
        self._pet_rings = keep[-40:]
        if self._cd is not None:                                # hint: drop the cat on an adult pet
            for p in self.pets:
                rec = pet_store(self.save.data["perks"]).get(p["kind"])
                if rec and rec["stage"] in GROWN and not p.get("rider"):
                    k = self._k(p["kind"], rec["stage"])
                    pulse = 4 * math.sin(self.t * 0.2)
                    self.create_oval(p["cx"] - 34 * k - pulse, p["cy"] - 40 * k - pulse, p["cx"] + 34 * k + pulse, p["cy"] + 6 + pulse,
                                     outline="#ffe066", width=3, dash=(6, 4), tags=("pet_ring",))
                    self.create_text(p["cx"], p["cy"] - 46 * k - 10, text="RIDE!", fill="#ffe066", font=(_fn.UI_FONT, 11, "bold"), tags=("pet_ring",))
        self.tag_raise("pet_ring")

    def _flavor(self, kind, x, y, n=1):
        """A little shower that fits the pet: feathers, petals, bubbles, smoke, embers."""
        for _ in range(n):
            px, py = x + random.uniform(-14, 14), y + random.uniform(-6, 6)
            if kind == "chick":
                i = self.create_oval(px - 3, py - 1.5, px + 3, py + 1.5, fill="#ffe066", outline=OUT, tags=("fx",))
                self.add_particle([i], random.uniform(-0.4, 0.4), 0.5, 0.0, 44, 0.8)
            elif kind == "bunny":
                i = self.create_oval(px - 3, py - 2, px + 3, py + 2, fill=random.choice(("#ffb3c6", "#fff0f3")), outline="", tags=("fx",))
                self.add_particle([i], random.uniform(-0.4, 0.4), 0.45, 0.0, 46, 0.9)
            elif kind == "duck":
                i = self.create_oval(px - 3, py - 3, px + 3, py + 3, fill="", outline="#9ad1ff", width=2, tags=("fx",))
                self.add_particle([i], random.uniform(-0.3, 0.3), -0.8, 0.0, 36, 0.6)
            elif kind == "dragon":
                self.smoke(px, py)
                self._flame(px, py, random.uniform(-0.4, 0.4), -0.6, 18, 2.5)
            else:
                self._flame(px, py, random.uniform(-0.6, 0.6), random.uniform(-1.4, -0.4), 26, 3)

    def _mouth_xy(self, p, k):
        rx, ry = PET_MOUTH[p["kind"]]
        return p["cx"] + p["d"] * rx * k, p["cy"] + ry * k

    # ------------------------------------------------------------------ animations
    def _anim_start(self, p, name):
        p["anim"] = dict(n=name, t=0, dur=ANIM_DUR[name])
        p["eat"] = None
        if name == "soar":
            p["sd"] = 1 if p["x"] < self.W / 2 else -1
            p["d"] = p["sd"]

    def _anim_step(self, p, stg):
        """Advances the running trick. Returns the pose: (dx, dy, squash_x, squash_y, mouth_open)."""
        a = p["anim"]
        n = a["t"]
        a["t"] += 1
        name, dur = a["n"], a["dur"]
        kind, d = p["kind"], p["d"]
        k = self._k(kind, stg)
        self._fc = SUPER_FLAME.get(kind) if stg == "super" else None
        u = n / dur
        x, y = p["x"], p["y"]
        ox = oy = 0.0
        sx = sy = 1.0
        mouth = 0.0
        if name == "jump":
            h = abs(math.sin(u * math.pi * 2))
            oy = -h * 26 * k
            sy = 1.0 + 0.12 * h - (0.16 if h < 0.1 else 0.0)
            if kind == "bunny" and u < 0.5:
                sy = math.cos(u * 4 * math.pi)                       # a backflip
            if n % 6 == 0 and h > 0.4:
                self._flavor(kind, x, y + oy - 10 * k, 1)
            if n == 0:
                audio.sfx("pop", 0.4)
        elif name == "spin":
            sx = math.cos(u * math.pi * 2 * 3)
            if abs(sx) < 0.18:
                sx = 0.18 if sx >= 0 else -0.18
            oy = -abs(math.sin(u * math.pi)) * 10 * k
            if n % 3 == 0:
                self.spark(x, y - 20 * k + oy, 1, 1.8)
            if n % 8 == 0:
                self._flavor(kind, x, y - 10 * k, 1)
        elif name == "dance":
            ox = math.sin(u * math.pi * 8) * 5 * k
            oy = -abs(math.sin(u * math.pi * 16)) * 4 * k
            if n % 18 == 0:
                p["d"] = -p["d"]
            if n % 14 == 0:
                self._note(x + ox, y - 36 * k)
            if n % 28 == 14:
                self.heart(x, y - 30 * k, 1)
        elif name == "breath":
            charge = 28
            mx, my = self._mouth_xy(p, k)
            if n < charge:
                mouth = 2.5 * min(1.0, n / 10)
                ox = -d * (n / charge) * 3
                if n % 3 == 0:
                    self.spark(mx, my, 1, 0.8)
                if kind == "bunny" and n == 2:
                    self._pop_text(p["cx"], p["cy"] - 70 * k / 1.4, "\u263e", 30, "#cdeaff", 60)
            elif n < dur - 14:
                mouth = 3.0
                if kind == "dragon":
                    for _ in range(3):
                        self._flame(mx, my, d * random.uniform(4.0, 7.5), random.uniform(-0.8, 0.5), random.randint(16, 28), random.uniform(4, 8) * k / 1.6)
                    if n % 4 == 0:
                        self.spark(mx + d * 40, my, 1, 2.0)
                elif kind == "phoenix":
                    if n % 3 == 0:
                        cx_, cy_ = p["cx"], p["cy"] - 28 * k / 1.3
                        for i in range(16):
                            ang = i * 2 * math.pi / 16 + n * 0.2
                            self._flame(cx_, cy_, math.cos(ang) * 3.6, math.sin(ang) * 3.6, 24, 4.5 * k / 1.5, ay=0.0)
                        self._ring(cx_, cy_, 10, 110 * k / 1.5, 24, "#ff8c00", 4)
                elif kind == "chick":
                    if n == charge:
                        self._pop_text(p["cx"], p["cy"] - 66 * k / 1.4, "COCK-A-DOODLE-DOO!", 13, "#ffd166", 70)
                    if n % 2 == 0:
                        i = self.create_text(mx, my, text="\u2726", fill=random.choice(("#ffd166", "#ffffff", "#ff9f1c")),
                                             font=("TkDefaultFont", random.randint(10, 16), "bold"), tags=("fx",))
                        self.add_particle([i], d * random.uniform(3, 5.5), random.uniform(-2.2, 1.0), 0.02, 26, 0.3)
                    if n % 12 == 0:
                        self._ring(p["cx"], p["cy"] - 30 * k / 1.4, 12, 100 * k / 1.5, 22, "#ffd166", 4)
                elif kind == "bunny":
                    if n % 2 == 0:
                        px = p["cx"] + random.uniform(-70, 70) * k / 1.6
                        i = self.create_text(px, p["cy"] - 120 * k / 1.5, text=random.choice("\u2727\u2726"), fill=random.choice(("#cdeaff", "#ffffff", "#bde0fe")),
                                             font=("TkDefaultFont", random.randint(10, 16), "bold"), tags=("fx",))
                        self.add_particle([i], 0, random.uniform(2.5, 4.0), 0.0, 36, 0.3)
                    if n % 14 == 0:
                        self._ring(p["cx"], p["cy"] - 8, 10, 120 * k / 1.5, 22, "#bde0fe", 4)
                else:  # duck: a fountain and a rainbow
                    for _ in range(3):
                        i = self.create_oval(mx - 3, my - 3, mx + 3, my + 3, fill="#4cc9f0", outline="#caf0f8", tags=("fx",))
                        self.add_particle([i], d * random.uniform(1.2, 3.5), random.uniform(-8.5, -5.5), 0.3, 38, 0.1)
                    if n == charge + 22:
                        cx_ = p["cx"] + d * 46 * k / 1.5
                        base = p["cy"] - 4
                        ids = []
                        for j, c in enumerate(("#e63946", "#ff9f1c", "#ffd23f", "#52b788", "#4cc9f0", "#9d4edd")):
                            r = (78 - j * 7) * k / 1.6
                            ids.append(self.create_arc(cx_ - r, base - r, cx_ + r, base + r, start=0, extent=180, style="arc", outline=c, width=5, tags=("fx",)))
                        self.add_particle(ids, 0, 0, 0, 50, 0)
            if n == dur - 15:
                self._flavor(kind, p["cx"], p["cy"] - 20 * k / 1.4, 4)
        elif name == "roar":
            mouth = 3.0
            if n == 0:
                self._pop_text(p["cx"], p["cy"] - 70 * k / 1.4, ROAR_TEXT[kind], 17, "#ffffff", 60)
                try:
                    self.jump = max(self.jump, 10)
                    self.lily_hop = max(getattr(self, "lily_hop", 0), 8)
                except Exception:
                    pass
                audio.sfx("rumble", 0.5)
            if n in (3, 13, 23, 33):
                self._ring(p["cx"], p["cy"] - 14 * k / 1.4, 12, 150 * k / 1.5, 26, "#ffffff" if n % 2 else "#ffd166", 5)
            if n < 44:
                ox = random.uniform(-2, 2)
                sy = 1.0 + 0.05 * math.sin(n * 1.5)
            if n % 5 == 0:
                self._flavor(kind, p["cx"], p["cy"] - 10 * k / 1.4, 2)
        elif name == "soar":
            sd = p["sd"]
            p["d"] = sd
            p["x"] += sd * (self.W * 0.72 / dur)
            if p["x"] < 30 or p["x"] > self.W - 30:
                p["sd"] = -sd
                p["d"] = -sd
            oy = -math.sin(u * math.pi) * (min(self.H * 0.45, 190) if stg != "super" else max(10.0, min(190.0, y - (-SUPER_TOP[kind]) * k - 6)))
            sy = 1.0 - 0.06 * math.sin(n * 0.5)
            if n % 2 == 0:
                self._flavor(kind, p["x"] - sd * 14 * k, y + oy - 14 * k, 1)
                self.spark(p["x"] - sd * 10 * k, y + oy - 18 * k, 1, 1.0)
            if n == 0:
                audio.sfx("zip", 0.5)
        elif name == "party":
            ox = math.sin(u * math.pi * 10) * 6 * k / 1.5
            oy = -abs(math.sin(u * math.pi * 20)) * 5 * k / 1.5
            if n % 17 == 0:
                p["d"] = -p["d"]
            if n % 6 == 0:
                hue = ("#ff3b3b", "#ff9f1c", "#ffd23f", "#52b788", "#4cc9f0", "#9d4edd")[(n // 6) % 6]
                self._ring(p["cx"], p["cy"] - 14 * k / 1.4, 8, 90 *
k / 1.5, 18, hue, 4)
            for _ in range(2):
                i = self.create_oval(0, 0, 5, 3, fill=random.choice(("#ff3b3b", "#ffd23f", "#52b788", "#4cc9f0", "#ff9ecb", "#9d4edd")), outline="", tags=("fx",))
                self.move(i, p["cx"] + random.uniform(-80, 80), p["cy"] - 110 * k / 1.6)
                self.add_particle([i], random.uniform(-0.3, 0.3), random.uniform(1.6, 2.6), 0.0, 44, 0.9)
            if n % 14 == 0:
                self._note(p["cx"] + random.uniform(-30, 30), p["cy"] - 40 * k / 1.4)
        elif name == "power":
            cx_, cy_ = p["cx"], p["cy"] - 20 * k / 1.4
            if n < 48:
                oy = -min(1.0, n / 30) * 12 * k
                sy = 1.0 - 0.05 * math.sin(n * 0.4)
                for _ in range(2):
                    ang = random.uniform(0, 6.28)
                    r = random.uniform(70, 100) * k / 1.5
                    px, py = cx_ + math.cos(ang) * r, cy_ + math.sin(ang) * r * 0.6
                    i = self.create_text(px, py, text=random.choice("\u2726\u2727"), fill=random.choice(("#ffd166", "#ffffff", "#ff9ecb")),
                                         font=("TkDefaultFont", random.randint(9, 14), "bold"), tags=("fx",))
                    self.add_particle([i], (cx_ - px) / 16, (cy_ -
py) / 16, 0.0, 16, 0.0)
                if n % 10 == 0:
                    self._ring(cx_, cy_, 90 * k / 1.5, 10, 16, "#ffd166", 3)
            elif n == 48:
                audio.sfx("levelup", 0.5)
                for j in range(3):
                    self._ring(cx_, cy_, 8, 140 * k / 1.5 + j * 30, 24 + j * 4, ("#ffffff", "#ffd166", "#ff9ecb")[j], 5)
                self.burst(cx_, cy_)
                self.heart(cx_, cy_ - 10, 6)
                self._pop_text(cx_, cy_ - 60 * k / 1.5, "POWER UP!", 16, "#ffd166", 70)
                self.add_xp(2, check=False)
            else:
                oy = -max(0.0, 1 - (n - 48) / 14) * 12 * k
        elif name == "stomp":
            if n < 16:
                oy = -math.sin(n / 16 * math.pi) * 32 * k
                sy = 1.0 + 0.1 * math.sin(n / 16 * math.pi)
            elif n == 16:
                audio.sfx("boom", 0.5)
                for _ in range(10):
                    self.smoke(p["cx"] + random.uniform(-30, 30) * k / 1.5, p["cy"] + 2)
                self.leaves(p["cx"], p["cy"], 14)
                for j in range(2):
                    self._ring(p["cx"], p["cy"], 10, 130 * k / 1.5 + j * 30, 22, "#d9c9a3", 5)
                self._pop_text(p["cx"], p["cy"] - 60 * k / 1.5, "THUD!", 16, "#ffffff", 50)
                try:
                    self.jump = max(self.jump, 12)
                    self.lily_hop = max(getattr(self, "lily_hop", 0), 10)
                except Exception:
                    pass
            if 16 <= n < 24:
                sy = 0.82 + (n - 16) * 0.022
                ox = random.uniform(-2, 2)
        if name in ("nova", "meteor", "aurora", "wink", "sneeze", "zzz"):
            ox, oy, sx, sy, mouth = self._super_anim(p, name, n, dur, k, u)
        if n + 1 >= dur:
            p["anim"] = None
            p["tx"], p["ty"] = p["x"], p["y"]
            p["wait"] = max(p["wait"], 40)
        self._fc = None
        return ox, oy, sx, sy, mouth

    # ------------------------------------------------------------------ the garden loop
    def update_pets(self):
        perks = self.save.data["perks"]
        store = pet_store(perks)
        kinds = [k for k in PET_IDS if k in store]
        if [p["kind"] for p in self.pets] != kinds:
            have = {p["kind"]: p for p in self.pets}
            self.pets = [have.get(k) or self._new_pet(k) for k in kinds]
        now = time.time()
        if self.t % 15 == 0:
            self.pets_tick(now)
        self.wxfx.step(self.W, self.H)                       # the weather a super pet called (drawn under the pets)
        for p in self.pets:
            kind = p["kind"]
            rec = store[kind]
            stg = rec["stage"]
            si = STAGES.index(stg)
            info = PET_INFO[kind]
            k = self._k(kind, stg)
            tag = f"pet_{kind}"
            self.delete(tag)
            T = (tag, "pet")
            riding = bool(p.get("rider"))
            eat, anim = p["eat"], p["anim"]
            ox = oy = 0.0
            sx = sy = 1.0
            mouth = 0.0
            blink = (self.t + si * 37 + len(kind) * 11) % 150 < 5
            crack = 0
            moving = False
            if stg == "egg":
                left = rec["hatch_at"] - now
                if left < 15:
                    ox = math.sin(self.t * 1.3) * (3.0 + (15 - left) * 0.3)
                elif left < 120 and self.t % 90 < 14:
                    ox = math.sin(self.t * 1.0) * 2.5
                crack = 2 if left < 5 else (1 if left < 15 else 0)
                if left < 8 and self.t % 5 == 0:
                    self.spark(p["x"], p["y"] - 14, 1, 1.0)
            else:
                if eat is None and anim is None and not p.get("wx"):
# walk about
                    speed = info["speed"] * (0.85 if stg == "baby" else 1.0) * (2.2 if riding else 1.0)
                    if p.get("freeze"):
                        p["freeze"] = 0
                    elif p["wait"] > 0 and not riding:
                        p["wait"] -= 1
                    else:
                        dx, dy = p["tx"] - p["x"], p["ty"] - p["y"]
                        dist = math.hypot(dx, dy)
                        if dist < 3:
                            p["wait"] = 0 if riding else random.randint(40, 200)
                            p["tx"] = random.uniform(40, max(80, self.W - 40))
                            p["ty"] = self._pet_y(kind)
                        else:
                            p["x"] += dx / dist * speed
                            p["y"] += dy / dist * speed * 0.6
                            if abs(dx) > 1:
                                p["d"] = 1 if dx > 0 else -1
                            moving = True
                    if not riding and stg != "egg":
                        p["anim_next"] -= 1
                        if p["anim_next"] <= 0:
                            p["anim_next"] = random.randint(420, 1100)
                            pool = ("jump",) if stg == "baby" else anim_pool(stg)
                            self._anim_start(p, random.choice(pool))
                elif anim is not None and eat is None:
                    ox, oy, sx, sy, mouth = self._anim_step(p, stg)
                p["ph"] += (0.55 if riding else 0.35) if moving else 0.0
                if moving:
                    oy -= abs(math.sin(p["ph"])) * (9 if riding else 5) * k * (0.3 if kind == "phoenix" else 1.0)
                    if riding:
                        sx = 1.0 + 0.035 * math.sin(p["ph"] * 2)
                        sy = 1.0 - 0.035 * math.sin(p["ph"] * 2)
                if eat is not None:
# nom nom nom
                    eat["t"] += 1
                    t_ = eat["t"]
                    if t_ >= 28:
                        chomp = (t_ // 4) % 2 == 0
                        mouth = 3.0 if chomp else 0.0
                        sy = 0.94 if chomp else 1.0
                        blink = blink or not chomp
                        if t_ in (34, 46, 58):
                            self.heart(p["cx"], p["cy"] - 30 * k / 1.3, 1)
                            audio.sfx("pop", 0.25, gap=0.1)
                            mx_, my_ = self._mouth_xy(p, k)
                            for _ in range(3):
                                i = self.create_oval(mx_ - 1.5, my_ - 1.5, mx_ + 1.5, my_ + 1.5, fill="#c98b3a", outline="", tags=("fx",))
                                self.add_particle([i], random.uniform(-1, 1), random.uniform(-1.5, -0.2), 0.15, 22, 0)
                    else:
                        mouth = 2.0
                    if t_ >= 66:
                        p["eat"] = None
                        self.heart(p["cx"], p["cy"] - 30 * k / 1.3, 4)
                        if eat["star"]:
                            self.burst(p["cx"], p["cy"] - 30 * k / 1.3)
                        if stg in GROWN and random.random() < 0.6:
                            self._anim_start(p, random.choice(anim_pool(stg)))
                        elif stg in ("baby", "teen"):
                            self._anim_start(p, "jump")
            dstg = stg
            if p.get("evo"):
                k, dstg, ox, oy, sx, sy = self._evo_step(p, rec, k, ox, oy, sx, sy)
            elif stg in ("prime", "super"):
                self._grown_fx(p, rec, k, stg)
            if p.get("wx") and not p.get("evo"):
                if stg != "super":
                    p["wx"] = None
                else:
                    k, dstg, ox, oy, sx, sy, mouth = self._wx_pet(p, rec, k, ox, oy, sx, sy, mouth)
            an_ = p["anim"]
            if an_ is not None and ((an_["n"] == "wink" and 14 <= an_["t"] <= 40) or an_["n"] == "zzz"):
                blink = True
            x, y = p["x"], p["y"]
            lift = max(0.0, -oy)
            shw = 10 * k * max(0.5, 1 - lift / 240)
            self.create_oval(x - shw, y - 2 * k / 1.3, x + shw, y + 3 * k / 1.3, fill="#1d3a26", outline="", tags=T)
            B = _PB(self, T, x + ox, y + oy, k, p["d"], sx, sy)
            if stg == "egg":
                _art_egg(B, kind, self.t, crack)
            else:
                _draw_pet(B, kind, dstg, self.t, p["ph"], mouth, blink, bool(rec.get("shiny")))
                if riding and stg in GROWN:
                    self._draw_saddle(B, kind)
            p["cx"], p["cy"] = x + ox, y + oy
            if eat is not None and eat["t"] < 28:
# the dish flies to the mouth
                u = eat["t"] / 28
                mx_, my_ = self._mouth_xy(p, k)
                fx = mx_ + p["d"] * 40 * (1 - u)
                fy = my_ - 70 * (1 - u) - math.sin(u * math.pi) * 18
                draw_dish(self, fx, fy, eat["did"], 0.55 + 0.25 * (k / 1.5), star=eat["star"], tags=T)
            if stg in ("baby", "teen") and rec.get("want") and now >= rec["fed_until"] and eat is None:
                by = y + oy + pet_top(kind, si) * k - 22 + math.sin(self.t * 0.15) * 2
                bx = x + ox
                rrect(self, bx - 20, by - 15, bx + 20, by + 15, 9, fill="#fffdf5", outline=OUT, width=2, tags=T)
                self.create_polygon(bx - 5, by + 14, bx + 5, by + 14, bx, by + 22, fill="#fffdf5", outline=OUT, width=2, tags=T)
                self.create_rectangle(bx - 4, by + 12, bx + 4, by + 15, fill="#fffdf5", outline="", tags=T)
                draw_dish(self, bx, by + 3, rec["want"], 0.7, tags=T)
            self.tag_raise(tag)
        self._super_social()
        self._draw_rings()
        self._ride_step()
        self._cats_return()

    def _pet_clicked(self, e=None):
        kind = None
        try:
            cur = self.find_withtag("current")
            for tg in (self.gettags(cur[0]) if cur else ()):
                if tg.startswith("pet_") and tg[4:] in PET_INFO:
                    kind = tg[4:]
        except Exception:
            pass
        audio.sfx("pop", 0.5)
        self.stat("pets_petted")
        store = pet_store(self.save.data["perks"])
        p = self._pet_rt(kind) if kind else None
        rec = store.get(kind) if kind else None
        if p is None or rec is None:
            self.heart(random.uniform(self.W * 0.2, self.W * 0.8), self.H * 0.6, 2)
            return
        k = self._k(kind, rec["stage"])
        self.heart(p["cx"], p["cy"] - 30 * k / 1.3, 2)
        text, col = pet_status(kind, rec, time.time())
        short = text.split(".")[0]
        self._pop_text(p["cx"], p["cy"] - (pet_top(kind, STAGES.index(rec["stage"])) * -k) - 40, short, 9, col, 90)
        if rec["stage"] == "super":
            if not self._weather_try(p, rec, kind):
                self._super_poke(p, rec, kind)
        if rec["stage"] in ("teen",) + GROWN and p["anim"] is None and p["eat"] is None and not p.get("rider") and not p.get("evo") and not p.get("wx"):
            self._anim_start(p, random.choice(anim_pool(rec["stage"])))
        elif rec["stage"] == "egg":
            self.jiji_say(random.choice(["*presses ear to the egg* Something is in there...", "Patience, little egg. Take your time.", "*guards the egg*"]))

    # ------------------------------------------------------------------ riding: grab a cat and drop it on an adult pet
    def _home_snap(self):
        return (self.jx, self.jy, self.lx, self.ly, self.ox, self.oy, tuple(self.marites_xy))

    def _cat_home(self, who):
        if who == "jiji":
            return self.jx, self.jy
        if who == "lily":
            return self.lx, self.ly
        if who == "oscar":
            return self.ox, self.oy
        return tuple(self.marites_xy)

    def _cat_tails(self, who, show):
        ids = []
        if who == "jiji":
            ids = [getattr(self, "tail", None)]
        elif who == "lily":
            ids = list(getattr(self, "lily_tail", []) or [])
        elif who == "oscar":
            ids = list(getattr(self, "oscar_tail_ids", []) or [])
        else:
            ids = list(getattr(self, "mar_tail", []) or [])
        for i in ids:
            if i:
                try:
                    self.itemconfig(i, state="normal" if show else "hidden")
                except Exception:
                    pass

    def _cat_drag(self, who, e):
        if self._ride is not None or self.rad:
            return
        cd = self._cd
        if cd is None or cd["who"] != who:
            self._cd = dict(who=who, x=e.x, y=e.y)
            if not self._catoff:
                self._off_home = self._home_snap()
            self._catoff.setdefault(who, [0.0, 0.0])
            self._cat_tails(who, False)
            return
        dx, dy = e.x - cd["x"], e.y - cd["y"]
        cd["x"], cd["y"] = e.x, e.y
        self.move(who, dx, dy)
        off = self._catoff[who]
        off[0] += dx
        off[1] += dy
        self.tag_raise(who)

    def _cat_drop(self, who, e):
        cd = self._cd
        if cd is None or cd["who"] != who:
            return
        self._cd = None
        store = pet_store(self.save.data["perks"])
        best = None
        for p in self.pets:
            rec = store.get(p["kind"])
            if not rec or rec["stage"] not in GROWN or p.get("rider") or p.get("evo"):
                continue
            k = self._k(p["kind"], rec["stage"])
            dist = math.hypot(e.x - p["cx"], e.y - (p["cy"] - 20 * k))
            if dist < 34 * k + 20 and (best is None or dist < best[0]):
                best = (dist, p)
        if best is not None:
            self._ride_start(who, best[1])

    def _draw_saddle(self, B, kind):
        pb = PET_BACK[kind]
        rx, ry = PET_MOUTH[kind]
        sx = SEAT_X[kind]
        B.line(sx + 7, -pb + 1, (sx + 7 + rx) / 2, (-pb + ry) / 2 + 3, rx - 1, ry + 1, fill="#5a3416", width=1)   # reins
        B.oval(sx - 8, -pb - 1, sx + 8, -pb + 4, fill="#c1121f", outline=OUT, width=2)                            # saddle blanket
        B.line(sx - 6, -pb + 1.5, sx + 6, -pb + 1.5, fill="#ffd166", width=1)
        B.line(sx - 3, -pb + 3.5, sx - 4, -pb + 10, fill="#5a3416", width=2)                                      # stirrup strap
        B.oval(sx - 6, -pb + 9, sx - 2, -pb + 12, fill="#ffd166", outline=OUT, width=1)

    def _ride_start(self, who, p):
        kind = p["kind"]
        off = self._catoff.setdefault(who, [0.0, 0.0])
        self._ride = dict(who=who, kind=kind, t=0, dur=560, home=self._home_snap(), off0=list(off))
        p["rider"] = who
        p["anim"] = None
        p["eat"] = None
        p["wait"] = 0
        self.save.stat("rides")
        self.add_xp(8, check=False)
        audio.sfx("zip", 0.5)
        self.burst(p["cx"], p["cy"] - 40)
        rec_ = pet_store(self.save.data["perks"]).get(kind)
        if rec_ and rec_.get("stage") == "super":                 # SECRET: a cat perched on a giant
            self._cat_say(who, random.choice(SUPER_RIDE_LINES[who]), 3600)
            self.save.stat("secret_perch")
        else:
            self._cat_say(who, random.choice(RIDE_LINES[who]), 3600)
        self.check_trophies()

    def _ride_step(self):
        r = self._ride
        if r is None:
            return
        p = self._pet_rt(r["kind"])
        rec = pet_store(self.save.data["perks"]).get(r["kind"])
        if p is None or rec is None or rec["stage"] not in GROWN or self.rad or r["home"] != self._home_snap():
            self._ride_end(abort=True)
            return
        who, kind = r["who"], r["kind"]
        r["t"] += 1
        t = r["t"]
        k = self._k(kind, rec["stage"])
        kk = k / 1.5
        d = p["d"]
        hx, hy = self._cat_home(who)
        off = self._catoff.setdefault(who, [0.0, 0.0])
        MOUNT, OUTT = 22, 26
        seat_x, seat_y = p["cx"] + d * SEAT_X[kind] * k, p["cy"] - PET_BACK[kind] * k * 0.92
        if t <= MOUNT:                                          # leap onto the saddle in an arc
            p["freeze"] = 1
            u = t / MOUNT
            e_ = u * u * (3 - 2 * u)
            tx = r["off0"][0] + ((seat_x - hx) - r["off0"][0]) * e_
            ty = r["off0"][1] + ((seat_y - hy) - r["off0"][1]) * e_ - math.sin(u * math.pi) * 40
            ddx, ddy = tx - off[0], ty - off[1]
        elif t >= r["dur"] - OUTT:                              # hop off onto the grass
            p["freeze"] = 1
            if "off1" not in r:
                r["off1"] = list(off)
                self._cat_say(who, random.choice(("Whee! Thank you!", "Phew, what a ride!", "Best seat in the garden!")), 1800)
            u = (t - (r["dur"] - OUTT)) / OUTT
            e_ = u * u * (3 - 2 * u)
            gx, gy = p["x"] - d * 40 * kk, p["y"] + 4
            tx = r["off1"][0] + ((gx - hx) - r["off1"][0]) * e_
            ty = r["off1"][1] + ((gy - hy) - r["off1"][1]) * e_ - math.sin(u * math.pi) * 34
            ddx, ddy = tx - off[0], ty - off[1]
        else:                                                   # riding: stay in the saddle and bounce with the gait
            bounce = math.sin(t * 0.55) * 1.8
            ddx = (seat_x - hx - off[0]) * 0.6
            ddy = (seat_y - hy + bounce - off[1]) * 0.6
        self.move(who, ddx, ddy)
        off[0] += ddx
        off[1] += ddy
        self.tag_raise(who)
        if t == MOUNT:
            audio.sfx("pop", 0.5)
            self.burst(seat_x, seat_y)
            self._ring(p["cx"], p["y"], 10, 70, 18, "#ffd166", 4)
            self._pop_text(seat_x, seat_y - 46 * kk, "GIDDY UP!", 15, "#ffd166", 54)
            p["jump_t"] = 0
        if MOUNT < t < r["dur"] - OUTT:
            flying = p["anim"] is not None and p["anim"]["n"] == "soar"
            if t % 3 == 0:                                      # speed lines streaming behind
                bx = p["cx"] - d * 26 * kk
                by = p["cy"] - random.uniform(8, 60) * kk
                i = self.create_line(bx, by, bx - d * random.uniform(14, 26), by, fill="#ffffff", width=2, tags=("fx",))
                self.add_particle([i], -d * 1.4, 0.0, 0.0, 10, 0.0)
            if kind in ("dragon", "phoenix"):                    # a trail of embers
                if t % 2 == 0:
                    self._flame(p["cx"] - d * 28 * kk, p["cy"] - random.uniform(6, 30) * kk, -d * random.uniform(0.6, 1.6),
                                random.uniform(-0.3, 0.3), 22, random.uniform(2.5, 4.5))
            elif not flying and t % 8 == 0:                      # dust kicked up by the paws
                self.smoke(p["x"] - d * 14 * kk, p["y"])
                self.leaves(p["x"] - d * 10 * kk, p["y"], 2)
            if t in (150, 340) and p["anim"] is None:
                self._anim_start(p, "soar")
            if t == 250 and p["anim"] is None:                   # every pet has its own showpiece
                self._anim_start(p, {"dragon": "breath", "phoenix": "power"}.get(kind, "party"))
                self._cat_say(who, random.choice(("Do the thing!", "WOOOO!", "Faster, faster!")), 2200)
            if t % 30 == 0:
                self.heart(p["cx"], p["cy"] - 70 * kk, 1)
            if t == 300:
                self._cat_say(who, random.choice(RIDE_LINES[who]), 3200)
        if t == r["dur"]:
            self.smoke(p["x"] - d * 40 * kk, p["y"] + 4)
            self._ring(p["x"] - d * 40 * kk, p["y"] + 4, 6, 36, 14, "#d9c9a3", 3)
        if t >= r["dur"]:
            self._ride_end()

    def _ride_end(self, abort=False):
        r = self._ride
        self._ride = None
        if r is None:
            return
        p = self._pet_rt(r["kind"])
        if p is not None:
            p["rider"] = None
            p["wait"] = 30
        if not abort:
            who = r["who"]
            if p is not None:
                self.burst(p["cx"], p["cy"] - 50)
                self.heart(p["cx"], p["cy"] - 70, 4)
            self._cat_say(who, random.choice(("That was AMAZING!", "Again! Again!", "*wobbly legs* Worth it.")), 3000)

    def _cats_return(self):
        """Cats that were dropped somewhere (or finished riding) slide back to their own spot."""
        if not self._catoff:
            return
        if self._off_home != self._home_snap():            # the garden was rebuilt: cats are already home
            self._catoff.clear()
            self._cd = None
            for who in CATS:
                self._cat_tails(who, True)
            return
        for who in list(self._catoff):
            if (self._cd and self._cd["who"] == who) or (self._ride and self._ride["who"] == who):
                continue
            off = self._catoff[who]
            if abs(off[0]) < 1.5 and abs(off[1]) < 1.5:
                self.move(who, -off[0], -off[1])
                del self._catoff[who]
                self._cat_tails(who, True)
            else:
                dx, dy = -off[0] * 0.22, -off[1] * 0.22
                self.move(who, dx, dy)
                off[0] += dx
                off[1] += dy

    def pets_reset_cats(self):
        """Used when the meltdown starts: end any ride and put every cat back right away."""
        self._ride = None
        self._cd = None
        for who in list(getattr(self, "_catoff", {})):
            off = self._catoff[who]
            self.move(who, -off[0], -off[1])
            self._cat_tails(who, True)
        self._catoff = {}


class ShopWindow(tk.Toplevel):
    def __init__(self, master, field, on_close=None):
        super().__init__(master)
        winfx.prepare(self)
        self.title("Oscar's Cart")
        self.configure(bg=_TROPHY_BG)
        self.geometry("780x660")
        self.minsize(560, 420)
        self.field = field
        self.on_close = on_close
        self.msg = "Psst! Spend what you collect. Click Buy."
        self.msg_col = MINT
        self.hits = []
        self.cv = tk.Canvas(self, bg=_TROPHY_BG, highlightthickness=0)
        self.sb = tk.Scrollbar(self, orient="vertical", command=self.cv.yview)
        self.cv.configure(yscrollcommand=self.sb.set)
        self.sb.pack(side="right", fill="y")
        self.cv.pack(side="left", fill="both", expand=True)
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.cv.bind(seq, self._wheel)
        self.cv.bind("<Configure>", lambda _e: self.render())
        self.cv.bind("<Button-1>", self._click)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.render()
        winfx.present(self, master, size=(780, 660))

    def close(self):
        if callable(self.on_close):
            self.on_close()
        winfx.dismiss(self)

    def _wheel(self, e):
        step = -1 if (getattr(e, "num", 0) == 4 or getattr(e, "delta", 0) > 0) else 1
        self.cv.yview_scroll(step * 2, "units")

    def _click(self, e):
        x, y = self.cv.canvasx(e.x), self.cv.canvasy(e.y)
        for x1, y1, x2, y2, iid in self.hits:
            if x1 <= x <= x2 and y1 <= y <= y2:
                if iid == "__bakery":
                    self.field.open_bakery()
                    return
                if iid == "__lessons":
                    self.field.open_lesson_shelf()
                    self.close()
                    return
                if iid == "__pets":
                    self.field.open_pets()
                    return
                ok, text = self.field.shop_buy(iid)
                self.msg, self.msg_col = text, (MINT if ok else "#ff8a80")
                self.render()
                return

    def render(self):
        cv = self.cv
        cv.delete("all")
        self.hits = []
        w = max(520, cv.winfo_width())
        f = self.field
        perks = f.save.data["perks"]
        cv.create_text(w / 2, 30, text="OSCAR'S CART", fill=GOLD, font=(_fn.UI_FONT, 17, "bold"))
        for bx1, bx2, label, key, bcol in ((16, 106, "Bakery", "__bakery", "#e76f51"), (112, 188, "Lessons", "__lessons", "#2a9d8f"),
                                           (w - 106, w - 16, "My Pets", "__pets", "#c77dff")):
            rrect(cv, bx1, 16, bx2, 44, 9, fill=bcol, outline=OUT, width=2)
            cv.create_text((bx1 + bx2) / 2, 30, text=label, fill="white", font=(_fn.UI_FONT, 9, "bold"))
            self.hits.append((bx1, 16, bx2, 44, key))
        cv.create_text(w / 2, 58, text=self.msg, fill=self.msg_col, font=(_fn.UI_FONT, 10, "bold"))
        cw = (w - 40 - 3 * 8) / 4
        for i, key in enumerate(("bread", "wish", "fly", "egg")):
            name, col = RES_INFO[key]
            x1 = 20 + i * (cw + 8)
            rrect(cv, x1, 76, x1 + cw, 112, 10, fill=CARD, outline=OUT, width=2)
            cv.create_oval(x1 + 8, 84, x1 + 28, 104, fill=col, outline=OUT, width=2)
            cv.create_text(x1 + 36, 94, text=name, anchor="w", fill=CREAM, font=(_fn.UI_FONT, 9, "bold"))
            cv.create_text(x1 + cw - 10, 94, text=str(f.counts[key]), anchor="e", fill="white", font=(_fn.UI_FONT, 14, "bold"))
        cols = 2 if w < 900 else 3
        gap = 12
        cw = (w - 40 - gap * (cols - 1)) / cols
        ch = 112
        y0 = 130
        for n, it in enumerate(SHOP_ITEMS):
            r, c = divmod(n, cols)
            x1 = 20 + c * (cw + gap)
            y1 = y0 + r * (ch + gap)
            name, col = RES_INFO[it["res"]]
            price = shop_price(perks, it)
            have = f.counts[it["res"]]
            owned = shop_owned(perks, it)
            maxed = price is None
            afford = (not maxed) and have >= price
            rrect(cv, x1, y1, x1 + cw, y1 + ch, 12, fill=CARD if not maxed else "#334a3b", outline=col if afford else OUT, width=3)
            cv.create_oval(x1 + 10, y1 + 12, x1 + 44, y1 + 46, fill=col, outline=OUT, width=3)
            cv.create_text(x1 + 27, y1 + 29, text=it["name"][0] if it["type"] != "pet" else "♥", fill="white", font=(_fn.UI_FONT, 14, "bold"))
            title = it["name"]
            if it["type"] == "stack":
                title += f"  ({owned}/{len(it['price'])})"
            elif it["type"] == "ing":
                title += f"  (have {owned})"
            cv.create_text(x1 + 54, y1 + 18, text=title, anchor="w", fill="white", font=(_fn.UI_FONT, 10, "bold"))
            cv.create_text(x1 + 54, y1 + 34, text=it["desc"], anchor="nw", fill=CREAM, width=cw - 66, font=(_fn.UI_FONT, 8, "bold"))
            by1, by2 = y1 + ch - 32, y1 + ch - 10
            if maxed:
                cv.create_text(x1 + 14, (by1 + by2) / 2, text="OWNED" if it["type"] != "stack" else "MAXED", anchor="w", fill=GOLD,
                               font=(_fn.UI_FONT, 10, "bold"))
            else:
                cv.create_oval(x1 + 12, by1 + 2, x1 + 28, by1 + 18, fill=col, outline=OUT, width=2)
                cv.create_text(x1 + 34, (by1 + by2) / 2, text=f"x {price}", anchor="w",
                               fill="white" if afford else "#92a398", font=(_fn.UI_FONT, 11, "bold"))
                bx1, bx2 = x1 + cw - 86, x1 + cw - 12
                rrect(cv, bx1, by1, bx2, by2, 8, fill="#2a9d3f" if afford else "#56655b", outline=OUT, width=2)
                cv.create_text((bx1 + bx2) / 2, (by1 + by2) / 2, text="Buy" if afford else f"Need {price - have}",
                               fill="white", font=(_fn.UI_FONT, 9, "bold"))
                if afford:
                    self.hits.append((bx1, by1, bx2, by2, it["id"]))
        rows = math.ceil(len(SHOP_ITEMS) / cols)
        cv.configure(scrollregion=(0, 0, w, y0 + rows * (ch + gap) + 20))


class ShopMixin(PetMixin):
    # ------------------------------------------------------------------ boot (lazy, so it works with any init order)
    def shop_boot(self):
        if getattr(self, "_shop_ready", False):
            return
        self._shop_ready = True
        st = self.save.data["stats"]
        for k in ("bread", "wish", "fly", "egg"):          # lifetime totals: they never go down when you spend
            st.setdefault("earned_" + k, int(self.counts.get(k, 0)))
        perks = self.save.data["perks"]
        perks.setdefault("pets", [])
        self._shop_win = None
        self.pet_boot()
        if perks.get("sparkle"):
            self.magic = True

    def open_shop(self):
        self.shop_boot()
        audio.sfx("toast")
        w = self._shop_win
        if w is not None and w.winfo_exists():
            w.render()
            w.lift()
            return
        self._shop_win = ShopWindow(self.winfo_toplevel(), self, on_close=lambda: setattr(self, "_shop_win", None))

    def shop_buy(self, iid):
        self.shop_boot()
        it = SHOP_BY_ID.get(iid)
        perks = self.save.data["perks"]
        if not it:
            return False, "Unknown item."
        price = shop_price(perks, it)
        if price is None:
            return False, "You already have everything of this one."
        if self.counts[it["res"]] < price:
            return False, f"Not enough {RES_INFO[it['res']][0].lower()}."
        self.counts[it["res"]] -= price
        self.save.stat("purchases")
        self.save.stat("spent_" + it["res"], price)
        t = it["type"]
        text = f"Bought {it['name']}!"
        if t == "once":
            perks[iid] = 1
            if iid == "sparkle":
                self.magic = True
                self.burst(self.W * 0.5, self.H * 0.45)
        elif t == "stack":
            perks[iid] = int(perks.get(iid, 0)) + 1
            if iid == "lantern":
                self.burst(self.W * LANTERN_X[min(5, perks[iid] - 1)], self.H * 0.6)
        elif t == "pet":
            perks.setdefault("pets", []).append(iid)
            pet_store(perks)[iid] = new_pet_record(iid)
            self.pets.append(self._new_pet(iid))
            self.burst(self.W * 0.5, self.H * 0.6)
            text = f"{it['name']} bought! It hatches in {fmt_time(PET_INFO[iid]['hatch'])}."
        elif t == "ing":
            pantry(perks)[iid[4:]] += 1
            text = f"Bought 1 {it['name']}. Cook with it in the Bakery!"
        else:
            text = self._shop_use(iid) or text
        audio.sfx("achieve" if t != "use" else "success", 0.6)
        self.save.dirty = True
        self.update_hud()
        self.check_trophies()
        return True, text

    def _shop_use(self, iid):
        if iid == "feed":
            for who in ("jiji", "lily", "oscar", "marites"):
                try:
                    x, y = self._base(who)
                    self.heart(x, y - 40, 2)
                except Exception:
                    pass
            self.jump = 14
            self.lily_hop = 12
            self.add_xp(25, check=False)
            self.stat("feeds")
            self.jiji_say("*purrs loudly* Best snack ever!")
            return "Everybody is full and happy! +25 XP"
        if iid == "star":
            self.spawn_shooting_star()
            return "Look up! A shooting star is coming."
        if iid == "swarm":
            for _ in range(14):
                x, y = random.randint(20, max(40, self.W - 20)), random.randint(int(self.H * 0.3), max(int(self.H * 0.4), self.H - 20))
                i = self.create_oval(x - 3, y - 3, x + 3, y + 3, fill="#d9ed3a", outline="#fffbb0", tags=("fx",))
                self.add_particle([i], random.uniform(-0.5, 0.5), random.uniform(-0.4, 0.2), 0.0, random.randint(220, 420), 0.6)
            self.add_xp(15, check=False)
            return "A glowing swarm fills the garden! +15 XP"
        if iid == "mystery":
            self.stat("mystery")
            roll = random.random()
            self.burst(self.W * 0.5, self.H * 0.4)
            if roll < 0.45:
                xp = random.choice((30, 40, 60))
                self.add_xp(xp, check=False)
                return f"A sparkling prize inside! +{xp} XP"
            key = random.choice(("bread", "wish", "fly"))
            n = random.randint(2, 4)
            self.counts[key] += n
            self.save.stat("earned_" + key, n)
            return f"Inside were {n} {RES_INFO[key][0].lower()}!"
        return None

    # ------------------------------------------------------------------ lanterns
    def update_lanterns(self, L):
        n = int(self.save.data["perks"].get("lantern", 0))
        if n <= 0:
            return
        gy = int(self.H * 0.66)
        if len(self.find_withtag("lantern")) < 1 or getattr(self, "_lantern_n", -1) != n:
            self.delete("lantern")
            self._lantern_n = n
            for i in range(n):
                x = int(self.W * LANTERN_X[i])
                T = ("lantern",)
                self.create_line(x, gy, x, gy - 30, fill="#4a3b2a", width=3, tags=T)
                self.create_oval(x - 20, gy - 52, x + 20, gy - 12, fill="#ffe9a0", outline="", stipple="gray25", state="hidden", tags=("lantern", "lantern_glow"))
                rrect(self, x - 7, gy - 46, x + 7, gy - 28, 4, fill="#ffd166", outline=OUT, width=2, tags=T)
                self.create_line(x, gy - 50, x, gy - 46, fill=OUT, width=2, tags=T)
                self.create_line(x - 5, gy - 37, x + 5, gy - 37, fill="#ff9f1c", width=1, tags=T)
        if self.t % 20 == 0:
            glow = max(0.0, min(1.0, (0.6 - L) / 0.6))
            self.itemconfig("lantern_glow", state="normal" if glow > 0.15 else "hidden")
            self.tag_raise("lantern")
        if self.t % 1500 == 700 and L < 0.5:
            self.add_xp(n, check=False)

    def update_shop(self, L):
        if not getattr(self, "_shop_ready", False):
            self.shop_boot()
        if self.rad:
            self._wx_cancel()
            self.pets_reset_cats()
            self.delete("pet")
            self.delete("pet_ring")
            self.delete("lantern")
            self._lantern_n = -1
            return
        self.update_pets()
        self.update_lanterns(L)




# ====================================================================================================
# ===== SECTION: place.py
# ====================================================================================================
import time
"""place.py - the meadow scene: sky, orb, field, HUD, particles, butterflies, tick loop."""


# =====================================================================================================
#  PlayMixin: extra things to poke at in the garden (all inside this file, no extra modules)
#    pond frog, jumping fish, pinwheel, beehive, scarecrow tips, mailbox letters,
#    seeds you plant with a right click, and a yarn ball you can drag and throw.
# =====================================================================================================
PLAY_TIPS = [
    "print() shows things on the screen. Try print('meow')!",
    "A variable is a labelled box: age = 7",
    "Indentation matters in Python. Four spaces after a colon.",
    "for i in range(3): repeats the indented lines 3 times (0, 1, 2).",
    "A list holds many things: toys = ['yarn', 'fish', 'bell']",
    "len(toys) tells you how many things are in the list.",
    "if x > 5: runs the lines under it only when x is bigger than 5.",
    "A function is a recipe: def greet(name): return 'Hi ' + name",
    "== compares two values. = stores a value. Don't mix them up!",
    "'cat' * 3 gives 'catcatcat'. Strings can be multiplied!",
    "Use # to leave a comment. Python ignores it.",
    "while loops keep going until the condition turns False.",
    "A dict looks things up by name: cat = {'name': 'Jiji', 'lives': 9}",
    "input() asks the user to type something and gives it back as text.",
    "int('5') turns text into a number. str(5) turns a number into text.",
    "Errors are clues, not failures. Read the last line first.",
]


class PlayMixin:
    GROUND_TOP_F = 0.22

    # ------------------------------------------------------------------ setup
    def init_play(self):
        self.pg_plants = []
        self.pg_job = None
        self.pg_spin = 0.0
        self.pg_ang = 0.0
        self.pg_blades = []
        self.pg_hub = (0, 0)
        self.pg_rage = 0
        self.pg_bees = []
        self.pg_hive = (0, 0)
        self.pg_fish = None
        self.pg_fish_next = 260
        self.pg_frog = None
        self.pg_frog_next = 500
        self.pg_ball = None
        self.pg_ball_xy = None
        self.pg_rings = []
        self.pg_letters = 0
        self.pg_flag_up = True
        self.pg_flag_ids = ()
        self.pg_flag_t = 0
        self.pg_tip_i = random.randrange(len(PLAY_TIPS))
        self.pg_hint = False
        self.pg_cool = {}
        self.pg_sc_t = 0
        self.pg_sc_arms = []
        self.bind("<Button-3>", self._pg_plant)
        self.bind("<Button-2>", self._pg_plant)

    def reset_play_scene(self):
        for p in self.pg_plants:
            p["ids"] = []
        self.pg_blades = []
        self.pg_bees = []
        self.pg_fish = None
        self.pg_frog = None
        self.pg_rings = []
        if self.pg_ball:
            self.pg_ball_xy = (self.pg_ball["x"] / max(1, self._pg_lastW), self.pg_ball["g"] / max(1, self._pg_lastH))
        self.pg_ball = None
        self._pg_lastW, self._pg_lastH = self.W, self.H

    _pg_lastW = 1
    _pg_lastH = 1

    def build_play(self):
        if self.rad:
            return
        W, H = self.W, self.H
        self._pg_pinwheel(int(W * 0.38), int(H * 0.80))
        self._pg_hive_build(int(W * 0.60), int(H * 0.82))
        self._pg_scarecrow(int(W * 0.84), int(H * 0.80))
        self._pg_mailbox(int(W * 0.25), int(H * 0.84))
        self._pg_frog_build()
        self._pg_plants_draw()
        self._pg_ball_build()
        self.tag_bind("pg_fish", "<Button-1>", self._pg_fish_click)
        self.tag_bind("pg_frog", "<Button-1>", self._pg_frog_click)
        self.tag_bind("pg_pw", "<Button-1>", self._pg_pw_click)
        self.tag_bind("pg_hive", "<Button-1>", self._pg_hive_click)
        self.tag_bind("pg_sc", "<Button-1>", self._pg_sc_click)
        self.tag_bind("pg_mail", "<Button-1>", self._pg_mail_click)
        self.tag_bind("pg_plant", "<Button-1>", self._pg_plant_click)
        self.tag_bind("pg_yarn", "<ButtonPress-1>", self._pg_yarn_press)
        self.tag_bind("pg_yarn", "<B1-Motion>", self._pg_yarn_drag)
        self.tag_bind("pg_yarn", "<ButtonRelease-1>", self._pg_yarn_release)
        for tg in ("pg_yarn", "pg_pw", "pg_hive", "pg_sc", "pg_mail", "pg_plant", "pg_frog", "pg_fish"):
            self.tag_bind(tg, "<Enter>", lambda _e: self.config(cursor="hand2"))
            self.tag_bind(tg, "<Leave>", lambda _e: self.config(cursor=""))
        if not self.pg_hint:
            self.pg_hint = True
            self.after(5000, lambda: self.toast("#95d5b2", "Right-click the grass to plant a seed"))

    # ------------------------------------------------------------------ helpers
    def _pg_ground(self):
        return int(self.H * self.GROUND_TOP_F) + 30, self.H - 16

    def _pg_ptext(self, x, y, text, color="#fff8e1"):
        i = self.create_text(x, y, text=text, fill=color, font=("Consolas", 10, "bold"), tags=("fx",))
        self.add_particle([i], 0, -0.7, 0, 42, 0.3)

    def _pg_drops(self, x, y, n=6, color="#9ad1ff"):
        for _ in range(n):
            i = self.create_oval(x - 2, y - 2, x + 2, y + 2, fill=color, outline="", tags=("fx",))
            self.add_particle([i], random.uniform(-1.4, 1.4), random.uniform(-3.0, -1.6), 0.2, 22)

    def _pg_ring(self, x, y):
        i = self.create_oval(x - 2, y - 1, x + 2, y + 1, outline="#e0f4ff", width=2, tags=("fx",))
        self.pg_rings.append(dict(id=i, x=x, y=y, r=2.0))

    def _pg_splash(self, x, y):
        audio.sfx("blip", 0.5, gap=0.1)
        self._pg_drops(x, y, 7)
        self._pg_ring(x, y)

    def _pg_say(self, x, y, text, bg="#fff4d6", fg="#3a2a10", ms=6000):
        self._bubble_at("pg_bubble", "pg_job", x, y, text, bg_fill=bg, fg_fill=fg, ms=ms)

    def _pg_cool(self, key, frames):
        if self.t < self.pg_cool.get(key, 0):
            return False
        self.pg_cool[key] = self.t + frames
        return True

    # ------------------------------------------------------------------ pinwheel
    def _pg_pinwheel(self, x, y):
        T = ("pg_pw",)
        self.create_oval(x - 10, y - 3, x + 10, y + 4, fill="#193620", outline="", tags=T)
        self.create_line(x, y, x, y - 48, fill="#a47148", width=4, tags=T)
        self.pg_hub = (x, y - 50)
        self.pg_blades = []
        for col in ("#ef476f", "#ffd166", "#4cc9f0", "#80ed99"):
            self.pg_blades.append(self.create_polygon(0, 0, 0, 0, 0, 0, fill=col, outline=OUT, width=1, tags=T))
        self.create_oval(x - 3, y - 53, x + 3, y - 47, fill="#fff8e1", outline=OUT, width=1, tags=T)
        self._pg_pw_draw()

    def _pg_pw_draw(self):
        hx, hy = self.pg_hub
        for k, bid in enumerate(self.pg_blades):
            a = self.pg_ang + k * math.pi / 2
            r = 20
            self.coords(bid, hx, hy,
                        hx + r * math.cos(a), hy + r * math.sin(a),
                        hx + r * 0.75 * math.cos(a + 0.9), hy + r * 0.75 * math.sin(a + 0.9))

    def _pg_pw_click(self, _e=None):
        self.pg_spin = min(0.9, self.pg_spin + 0.35)
        audio.sfx("sparkle", 0.3, gap=0.25)
        self.spark(self.pg_hub[0], self.pg_hub[1], 3, 1.2)
        if self.pg_spin > 0.8 and self._pg_cool("pw_xp", 400):
            self.toast("#4cc9f0", "Wheee! +5 XP")
            self.add_xp(5)

    # ------------------------------------------------------------------ beehive and bees
    def _pg_hive_build(self, x, y):
        T = ("pg_hive",)
        self.pg_hive = (x, y - 28)
        self.create_oval(x - 18, y - 3, x + 18, y + 5, fill="#193620", outline="", tags=T)
        for sx in (-12, 12):
            self.create_line(x + sx, y, x + sx, y - 14, fill="#7f4f24", width=4, tags=T)
        for k, (w, h, col) in enumerate(((17, 9, "#e9b23b"), (15, 9, "#f4c542"), (12, 8, "#f9d65c"), (8, 6, "#fbe08a"))):
            yy = y - 14 - k * 8
            self.create_oval(x - w, yy - h, x + w, yy + h * 0.6, fill=col, outline=OUT, width=2, tags=T)
        self.create_oval(x - 4, y - 18, x + 4, y - 10, fill="#4a2c0f", outline=OUT, width=1, tags=T)
        self.pg_bees = []
        for k in range(4):
            a = self.create_oval(0, 0, 1, 1, fill="#ffd23f", outline=OUT, width=1, tags=("pg_hive", "pg_bee"))
            self.pg_bees.append(dict(id=a, ph=k * 1.6, r=14 + k * 4))

    def _pg_bees_update(self):
        if not self.pg_bees:
            return
        hx, hy = self.pg_hive
        rage = self.pg_rage > 0
        if rage:
            self.pg_rage -= 1
        sp = 0.28 if rage else 0.07
        for b in self.pg_bees:
            b["ph"] += sp
            rr = b["r"] * (1.7 if rage else 1.0)
            bx = hx + math.cos(b["ph"]) * rr
            by = hy + math.sin(b["ph"] * 2) * rr * 0.5
            self.coords(b["id"], bx - 3, by - 2, bx + 3, by + 2)

    def _pg_hive_click(self, e=None):
        hx, hy = self.pg_hive
        if self.pg_rage > 0:
            self._pg_ptext(hx, hy - 24, "BZZZ!", "#ffd23f")
            return
        self.pg_rage = 110
        audio.sfx("chatter", 0.4, gap=0.3)
        i = self.create_oval(hx - 4, hy, hx + 4, hy + 9, fill="#e09f1f", outline=OUT, width=1, tags=("fx",))
        self.add_particle([i], 0, 0.4, 0.12, 34)
        self._pg_ptext(hx, hy - 26, "+Honey", "#ffd23f")
        self.toast("#ffd23f", "+1 Honey")
        self.add_xp(8)
        if random.random() < 0.5:
            self.jiji_say("*sniff* Is that honey? ...there are BEES. Hard pass.")

    # ------------------------------------------------------------------ scarecrow
    def _pg_scarecrow(self, x, y):
        T = ("pg_sc",)
        self.create_oval(x - 14, y - 3, x + 14, y + 4, fill="#193620", outline="", tags=T)
        self.create_line(x, y, x, y - 54, fill="#7f4f24", width=5, tags=T)
        self.pg_sc_arms = [self.create_line(x - 28, y - 40, x + 28, y - 40, fill="#7f4f24", width=5, capstyle="round", tags=T)]
        self.create_polygon(x - 9, y - 40, x + 9, y - 40, x + 12, y - 18, x - 12, y - 18, fill="#4c78c9", outline=OUT, width=2, tags=T)
        self.create_rectangle(x - 4, y - 32, x + 4, y - 24, fill="#ffd166", outline=OUT, width=1, tags=T)
        for sx in (-1, 1):
            self.create_line(x + sx * 28, y - 40, x + sx * 34, y - 34, x + sx * 31, y - 31, fill="#e9c46a", width=2, tags=T)
        self.create_oval(x - 12, y - 66, x + 12, y - 42, fill="#e9c46a", outline=OUT, width=2, tags=T)
        for sx in (-4, 4):
            self.create_oval(x + sx - 2, y - 58, x + sx + 2, y - 54, fill=OUT, outline="", tags=T)
        self.create_line(x - 5, y - 49, x - 2, y - 47, x + 2, y - 47, x + 5, y - 49, fill=OUT, width=2, tags=T)
        self.create_polygon(x - 17, y - 63, x + 17, y - 63, x + 8, y - 66, x + 8, y - 80, x - 8, y - 80, x - 8, y - 66,
                            fill="#6b4226", outline=OUT, width=2, tags=T)
        self.create_rectangle(x - 8, y - 70, x + 8, y - 66, fill="#ef476f", outline=OUT, width=1, tags=T)
        self.pg_sc_xy = (x, y)

    def _pg_sc_click(self, _e=None):
        x, y = self.pg_sc_xy
        tip = PLAY_TIPS[self.pg_tip_i % len(PLAY_TIPS)]
        self.pg_tip_i += 1
        self._pg_say(x, y - 90, "Scarecrow says:\n" + tip, ms=7500)
        self.spark(x, y - 70, 5, 1.4)
        self.pg_sc_t = 24
        if self._pg_cool("sc_xp", 500):
            self.add_xp(3)

    def _pg_scarecrow_update(self):
        if self.pg_sc_t > 0:
            self.pg_sc_t -= 1
            x, y = self.pg_sc_xy
            w = math.sin(self.pg_sc_t * 0.9) * 10 * (self.pg_sc_t / 24.0)
            self.coords(self.pg_sc_arms[0], x - 28, y - 40 + w, x + 28, y - 40 - w)

    # ------------------------------------------------------------------ mailbox
    def _pg_mailbox(self, x, y):
        T = ("pg_mail",)
        self.pg_mail_xy = (x, y)
        self.create_oval(x - 12, y - 3, x + 12, y + 4, fill="#193620", outline="", tags=T)
        self.create_rectangle(x - 3, y - 30, x + 3, y, fill="#8b5e34", outline=OUT, width=2, tags=T)
        self.create_rectangle(x - 15, y - 48, x + 15, y - 28, fill="#4c78c9", outline=OUT, width=2, tags=T)
        self.create_arc(x - 15, y - 56, x + 15, y - 38, start=0, extent=180, style="chord", fill="#4c78c9", outline=OUT, width=2, tags=T)
        self.create_rectangle(x - 8, y - 40, x + 8, y - 36, fill="#0b1d3a", outline="", tags=T)
        self.pg_flag_ids = (self.create_line(x + 15, y - 40, x + 15, y - 62, fill=OUT, width=3, tags=T),
                            self.create_rectangle(x + 15, y - 62, x + 26, y - 54, fill="#ef476f", outline=OUT, width=1, tags=T))
        self._pg_flag_set(self.pg_flag_up)

    def _pg_flag_set(self, up):
        self.pg_flag_up = up
        if not self.pg_flag_ids:
            return
        x, y = self.pg_mail_xy
        if up:
            self.coords(self.pg_flag_ids[0], x + 15, y - 40, x + 15, y - 62)
            self.coords(self.pg_flag_ids[1], x + 15, y - 62, x + 26, y - 54)
        else:
            self.coords(self.pg_flag_ids[0], x + 15, y - 40, x + 24, y - 40)
            self.coords(self.pg_flag_ids[1], x + 24, y - 40, x + 30, y - 34)

    def _pg_mail_click(self, _e=None):
        x, y = self.pg_mail_xy
        if not self.pg_flag_up:
            self._pg_say(x, y - 60, "The mailbox is empty. New letters arrive every minute or so.", ms=3500)
            return
        self._pg_flag_set(False)
        self.pg_flag_t = self.t + 2400
        tip = PLAY_TIPS[self.pg_tip_i % len(PLAY_TIPS)]
        self.pg_tip_i += 3
        self._pg_say(x, y - 66, "A letter from Alice:\n" + tip, bg="#fff8e1", ms=8000)
        audio.sfx("sparkle", 0.4, gap=0.3)
        self.spark(x, y - 40, 6, 1.6)
        self.pg_letters += 1
        if self.pg_letters <= 5:
            self.toast("#a2d2ff", "+1 Letter")
            self.add_xp(6)

    # ------------------------------------------------------------------ pond: frog and fish
    def _pg_pads(self):
        px, py, pw, ph = self.pond_box
        return [(px + dx, py + dy - 3) for dx, dy in ((-pw + 24, 10), (pw - 26, -8), (-pw + 42, -16))]

    def _pg_frog_build(self):
        pads = self._pg_pads()
        i = random.randrange(len(pads))
        fx, fy = pads[i]
        self.pg_frog = dict(pad=i, x=fx, y=fy, hop=0, n=0, sx=fx, sy=fy, ex=fx, ey=fy)
        self._pg_frog_draw(fx, fy)

    def _pg_frog_draw(self, x, y):
        T = ("pg_frog",)
        self.create_oval(x - 7, y - 9, x + 7, y + 1, fill="#57cc99", outline=OUT, width=2, tags=T)
        for sx in (-4, 4):
            self.create_oval(x + sx - 3, y - 13, x + sx + 3, y - 7, fill="#80ed99", outline=OUT, width=1, tags=T)
            self.create_oval(x + sx - 1, y - 11, x + sx + 1, y - 8, fill=OUT, outline="", tags=T)
        self.create_arc(x - 4, y - 7, x + 4, y - 1, start=200, extent=140, style="arc", outline=OUT, width=1, tags=T)

    def _pg_frog_hop(self, to=None):
        f = self.pg_frog
        if not f or f["hop"] > 0:
            return
        pads = self._pg_pads()
        choices = [k for k in range(len(pads)) if k != f["pad"]]
        k = to if to is not None else random.choice(choices)
        f.update(pad=k, sx=f["x"], sy=f["y"], ex=pads[k][0], ey=pads[k][1], hop=22, n=22)
        audio.sfx("egg", 0.3, gap=0.2)

    def _pg_frog_click(self, _e=None):
        f = self.pg_frog
        if not f:
            return
        self._pg_ptext(f["x"], f["y"] - 22, "Ribbit!", "#b7efc5")
        self._pg_frog_hop()
        if self._pg_cool("frog_xp", 300):
            self.add_xp(4)

    def _pg_frog_update(self):
        f = self.pg_frog
        if not f:
            return
        if f["hop"] > 0:
            f["hop"] -= 1
            u = 1.0 - f["hop"] / f["n"]
            nx = f["sx"] + (f["ex"] - f["sx"]) * u
            ny = f["sy"] + (f["ey"] - f["sy"]) * u - 4 * 24 * u * (1 - u)
            self.move("pg_frog", nx - f["x"], ny - f["y"])
            f["x"], f["y"] = nx, ny
            if f["hop"] == 0:
                self._pg_ring(f["ex"], f["ey"] + 2)
        elif self.t >= self.pg_frog_next:
            self.pg_frog_next = self.t + random.randint(500, 1100)
            self._pg_frog_hop()

    def _pg_fish_spawn(self):
        px, py, pw, ph = self.pond_box
        x0 = px + random.uniform(-pw * 0.55, pw * 0.55)
        y0 = py + random.uniform(-ph * 0.3, ph * 0.45)
        d = random.choice((-1, 1)) * random.uniform(22, 40)
        T = ("pg_fish",)
        body = self.create_oval(x0 - 8, y0 - 4, x0 + 8, y0 + 4, fill="#ff9f43", outline=OUT, width=2, tags=T)
        self.create_polygon(x0 - 8 * (1 if d > 0 else -1), y0, x0 - 14 * (1 if d > 0 else -1), y0 - 5,
                            x0 - 14 * (1 if d > 0 else -1), y0 + 5, fill="#ff7b00", outline=OUT, width=1, tags=T)
        self.create_oval(x0 + 3 * (1 if d > 0 else -1) - 1, y0 - 2, x0 + 3 * (1 if d > 0 else -1) + 1, y0, fill=OUT, outline="", tags=T)
        self.pg_fish = dict(x0=x0, y0=y0, x=x0, y=y0, dx=d, k=0, n=34)
        self._pg_splash(x0, y0)
        audio.sfx("firefly", 0.35, gap=0.2)

    def _pg_fish_click(self, _e=None):
        f = self.pg_fish
        if not f:
            return
        self.delete("pg_fish")
        self.pg_fish = None
        self._pg_splash(f["x"], f["y"] + 8)
        self.toast("#ff9f43", "+1 Fish")
        self.add_xp(10)
        self.jiji_say("*ears perk up* FISH?! Where?! ...oh, you caught it. Fine.")

    def _pg_fish_update(self):
        f = self.pg_fish
        if f:
            f["k"] += 1
            u = f["k"] / f["n"]
            nx = f["x0"] + f["dx"] * u
            ny = f["y0"] - 4 * 36 * u * (1 - u)
            self.move("pg_fish", nx - f["x"], ny - f["y"])
            f["x"], f["y"] = nx, ny
            if f["k"] >= f["n"]:
                self.delete("pg_fish")
                self.pg_fish = None
                self._pg_splash(nx, f["y0"])
                self.pg_fish_next = self.t + random.randint(260, 600)
        elif self.t >= self.pg_fish_next and self.pg_frog:
            self._pg_fish_spawn()
        rr = []
        for r in self.pg_rings:
            r["r"] += 0.9
            x, y, k = r["x"], r["y"], r["r"]
            if k > 16:
                self.delete(r["id"])
                continue
            self.coords(r["id"], x - k, y - k * 0.45, x + k, y + k * 0.45)
            rr.append(r)
        self.pg_rings = rr

    # ------------------------------------------------------------------ seeds and plants
    def _pg_plant(self, e):
        if self.rad or self.quiz_active:
            return
        top, bot = self._pg_ground()
        if not (top <= e.y <= bot and 12 <= e.x <= self.W - 12):
            return
        px, py, pw, ph = self.pond_box
        if ((e.x - px) / (pw + 10)) ** 2 + ((e.y - py) / (ph + 10)) ** 2 < 1:
            self._pg_ptext(e.x, e.y - 10, "too wet!", "#a2d2ff")
            return
        for it in self.find_overlapping(e.x - 7, e.y - 7, e.x + 7, e.y + 7):
            tg = set(self.gettags(it))
            if tg - {"meadow", "meadow_alt", "current"}:
                self._pg_ptext(e.x, e.y - 10, "no room", "#fff3b0")
                return
        if any(abs(p["x"] - e.x) < 24 and abs(p["y"] - e.y) < 14 for p in self.pg_plants):
            return
        if len(self.pg_plants) >= 14:
            self.toast("#ffd166", "Garden is full! Harvest some blooms")
            return
        p = dict(x=e.x, y=e.y, grow=0.0, stage=0, ids=[], col=random.choice(FLOWER_COLORS), cool=0)
        self.pg_plants.append(p)
        self._pg_plant_draw(p)
        audio.sfx("blip", 0.4, gap=0.1)
        self._pg_ptext(e.x, e.y - 12, "planted!", "#95d5b2")
        self.leaves(e.x, e.y - 4, 4)

    def _pg_plants_draw(self):
        for p in self.pg_plants:
            self._pg_plant_draw(p)

    def _pg_plant_draw(self, p):
        for i in p["ids"]:
            self.delete(i)
        p["ids"] = []
        x, y, s = p["x"], p["y"], p["stage"]
        T = ("pg_plant",)

        def add(i):
            p["ids"].append(i)
            return i

        add(self.create_oval(x - 8, y - 3, x + 8, y + 4, fill="#7f4f24", outline=OUT, width=1, tags=T))
        if s == 0:
            add(self.create_oval(x - 2, y - 3, x + 2, y, fill="#e9c46a", outline="", tags=T))
        if s >= 1:
            h = (10, 20, 28)[s - 1]
            add(self.create_line(x, y, x, y - h, fill="#2d6a4f", width=3, tags=T))
            add(self.create_oval(x - 8, y - h * 0.7 - 3, x, y - h * 0.7 + 3, fill="#52b788", outline=OUT, width=1, tags=T))
            add(self.create_oval(x, y - h * 0.5 - 3, x + 8, y - h * 0.5 + 3, fill="#74c69d", outline=OUT, width=1, tags=T))
        if s == 2:
            add(self.create_oval(x - 4, y - 25, x + 4, y - 17, fill="#95d5b2", outline=OUT, width=1, tags=T))
        if s == 3:
            for k in range(5):
                a = k * 2 * math.pi / 5
                px, py = x + math.cos(a) * 6, y - 32 + math.sin(a) * 6
                add(self.create_oval(px - 4.5, py - 4.5, px + 4.5, py + 4.5, fill=p["col"], outline=OUT, width=1, tags=T))
            add(self.create_oval(x - 3, y - 35, x + 3, y - 29, fill="#f9c74f", outline=OUT, width=1, tags=T))

    def _pg_plant_at(self, ex, ey):
        best, bd = None, 30.0
        for p in self.pg_plants:
            d = math.hypot(p["x"] - ex, p["y"] - 12 - ey)
            if d < bd:
                best, bd = p, d
        return best

    def _pg_plant_click(self, e):
        p = self._pg_plant_at(e.x, e.y)
        if not p:
            return
        if p["stage"] >= 3:
            self.pg_plants.remove(p)
            for i in p["ids"]:
                self.delete(i)
            self.burst(p["x"], p["y"] - 30)
            self.heart(p["x"], p["y"] - 40, 2)
            self.toast("#ff8fab", "+1 Bloom")
            self.add_xp(15)
            return
        if self.t < p["cool"]:
            return
        p["cool"] = self.t + 20
        audio.sfx("blip", 0.3, gap=0.1)
        for k in range(5):
            self.drop(p["x"] + random.randint(-8, 8), p["y"] - 30 - k * 3)
        self._pg_grow(p, 24.0)

    def _pg_grow(self, p, amt):
        p["grow"] += amt
        ns = 0 if p["grow"] < 30 else 1 if p["grow"] < 65 else 2 if p["grow"] < 100 else 3
        if ns != p["stage"]:
            p["stage"] = ns
            self._pg_plant_draw(p)
            self.spark(p["x"], p["y"] - 14, 4, 1.2)
            if ns == 3:
                audio.sfx("star", 0.4, gap=0.3)
                self._pg_ptext(p["x"], p["y"] - 46, "bloomed!", "#ffc2d6")

    # ------------------------------------------------------------------ yarn ball
    def _pg_ball_build(self):
        top, bot = self._pg_ground()
        if self.pg_ball_xy:
            x, g = self.pg_ball_xy[0] * self.W, self.pg_ball_xy[1] * self.H
        else:
            x, g = self.W * 0.46, self.H * 0.74
        g = max(top, min(bot, g))
        self.pg_ball = dict(x=x, g=g, z=0.0, vx=0.0, vg=0.0, vz=0.0, drag=False, ang=0.0,
                            lx=x, lg=g, hit=0)
        self.pg_ball["sh"] = self.create_oval(0, 0, 1, 1, fill="#1d3a22", outline="", tags=("pg_ysh",))
        self.pg_ball["b"] = self.create_oval(0, 0, 1, 1, fill="#ff6b8b", outline=OUT, width=2, tags=("pg_yarn",))
        self.pg_ball["l1"] = self.create_line(0, 0, 1, 1, fill="#ffc2d1", width=2, smooth=True, tags=("pg_yarn",))
        self.pg_ball["l2"] = self.create_line(0, 0, 1, 1, fill="#d6336c", width=2, smooth=True, tags=("pg_yarn",))
        self.pg_ball["tail"] = self.create_line(0, 0, 1, 1, fill="#ff6b8b", width=2, smooth=True, tags=("pg_yarn",))
        self._pg_ball_draw()

    def _pg_ball_draw(self):
        b = self.pg_ball
        x, y = b["x"], b["g"] - b["z"] - 9
        s = max(0.5, 1.0 - b["z"] / 140.0)
        self.coords(b["sh"], x - 9 * s, b["g"] - 2, x + 9 * s, b["g"] + 3)
        self.coords(b["b"], x - 9, y - 9, x + 9, y + 9)
        a = b["ang"]
        ca, sa = math.cos(a), math.sin(a)
        self.coords(b["l1"], x - 8 * ca, y - 8 * sa, x + 2 * sa, y - 3 * ca, x + 8 * ca, y + 8 * sa)
        self.coords(b["l2"], x + 8 * sa, y - 8 * ca, x - 2 * ca, y + 2 * sa, x - 8 * sa, y + 8 * ca)
        self.coords(b["tail"], x + 7, y + 6, x + 14, y + 10, x + 18, y + 6)
        self.tag_raise("pg_ysh")
        self.tag_raise("pg_yarn")

    def _pg_yarn_press(self, e):
        b = self.pg_ball
        if not b:
            return
        b.update(drag=True, vx=0.0, vg=0.0, vz=0.0, lx=e.x, lg=e.y)
        audio.sfx("blip", 0.3, gap=0.1)

    def _pg_yarn_drag(self, e):
        b = self.pg_ball
        if not b or not b["drag"]:
            return
        top, bot = self._pg_ground()
        nx = max(12, min(self.W - 12, e.x))
        ng = max(top, min(bot, e.y + 26))
        b["vx"] = 0.6 * b["vx"] + 0.4 * (nx - b["x"])
        b["vg"] = 0.6 * b["vg"] + 0.4 * (ng - b["g"])
        b["x"], b["g"], b["z"] = nx, ng, 26.0
        b["ang"] += b["vx"] * 0.1
        self._pg_ball_draw()

    def _pg_yarn_release(self, _e=None):
        b = self.pg_ball
        if not b:
            return
        b["drag"] = False
        b["vx"] = max(-14, min(14, b["vx"] * 0.9))
        b["vg"] = max(-9, min(9, b["vg"] * 0.9))
        b["vz"] = 1.5 + min(5.0, math.hypot(b["vx"], b["vg"]) * 0.3)
        if math.hypot(b["vx"], b["vg"]) > 6:
            self.toast("#ff6b8b", "Nice throw!")

    def _pg_ball_update(self):
        b = self.pg_ball
        if not b or b["drag"]:
            return
        top, bot = self._pg_ground()
        moving = abs(b["vx"]) > 0.05 or abs(b["vg"]) > 0.05 or b["z"] > 0 or abs(b["vz"]) > 0.05
        if not moving:
            return
        b["z"] += b["vz"]
        b["vz"] -= 0.5
        if b["z"] <= 0:
            b["z"] = 0.0
            if abs(b["vz"]) > 1.6:
                b["vz"] = -b["vz"] * 0.55
                audio.sfx("blip", 0.25, gap=0.12)
            else:
                b["vz"] = 0.0
            b["vx"] *= 0.965
            b["vg"] *= 0.965
        b["x"] += b["vx"]
        b["g"] += b["vg"]
        if b["x"] < 12 or b["x"] > self.W - 12:
            b["x"] = max(12, min(self.W - 12, b["x"]))
            b["vx"] *= -0.6
        if b["g"] < top or b["g"] > bot:
            b["g"] = max(top, min(bot, b["g"]))
            b["vg"] *= -0.6
        b["ang"] += b["vx"] * 0.12
        if abs(b["vx"]) < 0.05:
            b["vx"] = 0.0
        if abs(b["vg"]) < 0.05:
            b["vg"] = 0.0
        # the cats can't resist it
        sp = math.hypot(b["vx"], b["vg"])
        if b["hit"] > 0:
            b["hit"] -= 1
        elif sp > 1.4:
            for nm, cx, cy, line in (("jiji", self.jx, self.jy, "*bat bat bat* Mine now."),
                                     ("lily", self.lx, self.ly, "*pounce!* Mrrp!")):
                if abs(b["x"] - cx) < 26 and abs(b["g"] - cy) < 16:
                    b["hit"] = 40
                    b["vx"] = -b["vx"] * 0.8 + random.uniform(-1, 1)
                    b["vz"] = 3.0
                    self.spark(b["x"], b["g"] - 12, 4, 1.4)
                    self.heart(cx, cy - 40, 1)
                    if nm == "jiji":
                        self.jump = max(self.jump, 12)
                        if self._pg_cool("yarn_say", 200):
                            self.jiji_say(line)
                    else:
                        self.lily_hop = max(self.lily_hop, 12)
                    break
        self._pg_ball_draw()

    # ------------------------------------------------------------------ per frame
    def update_play(self, L):
        if self.rad:
            return
        if self.pg_spin > 0.004 or self.pg_blades:
            idle = 0.02 + 0.015 * math.sin(self.t * 0.01)
            if self.rain_active:
                idle += 0.12
            self.pg_spin = max(idle, self.pg_spin * 0.985)
            self.pg_ang += self.pg_spin
            if self.pg_blades:
                self._pg_pw_draw()
        self._pg_bees_update()
        self._pg_scarecrow_update()
        self._pg_frog_update()
        self._pg_fish_update()
        self._pg_ball_update()
        if not self.pg_flag_up and self.t >= self.pg_flag_t and self.pg_flag_ids:
            self._pg_flag_set(True)
        if self.pg_plants:
            rain = 0.08 if self.rain_active else 0.0
            for p in self.pg_plants:
                if p["stage"] < 3:
                    self._pg_grow(p, 0.012 + rain)


class GardenField(ShopMixin, PlayMixin, HobbyMixin, ElleirMixin, ExtrasMixin, CharactersMixin, tk.Canvas):
   """Lush chibi meadow with Jiji, Lily, Oscar and his cart, Marites at the bakery, and Alice."""

   def __init__(self, master, width=1280, height=480, on_gain=None, on_open_witch=None, get_code=None, get_topic=None,
                save=None, on_open_quiz=None, on_open_trophies=None):
       super().__init__(master, width=width, height=height,
                        highlightthickness=0, bg=NIGHT["sky"])
       self.W = max(320, width)
       self.H = max(160, height)
       self.on_gain = on_gain
       self.on_open_witch = on_open_witch
       self.get_code = get_code
       self.get_topic = get_topic
       self.save = save if save is not None else SaveData()
       self.on_open_quiz = on_open_quiz
       self.on_open_trophies = on_open_trophies
       self.init_extras()
       self.init_play()
       self.init_elleir()
       self._shop_job = None
       self.phase0 = 0.56
       self.clock0 = time.time()
       self.stars_vis = None
       self.flies_vis = None
       self.orb_moon = None
       self.orb_xy = (self.W * 0.5, 52.0)
       self.magic = False
       self.t = 0
       sd = self.save.data
       self.counts = {k: int(sd["counts"].get(k, 0)) for k in ("bread", "wish", "fly", "egg")}
       self.xp = int(sd["xp"]) % 100
       self.level = max(1, int(sd["level"]))
       self.toasts = []
       self.toast_id = 0
       self.particles = []
       self.butterflies = []
       self.birds = []
       self.rain_active = False
       self.rain_timer = 0
       self.jiji_job = None
       self.lily_job = None
       self.oscar_job = None
       self.oscar_q = queue.Queue()
       self.oscar_api_key = (os.environ.get("GEMINI_API_KEY", "") or self.save.data.get("api_key", "")).strip()
       self._genai_client = None
       self._genai_client_key = None
       self.oscar_chat_win = None
       self.oscar_entry = None
       self.cart_open = False
       self.cart_items_drawn = False
       self.jiji_off = 0.0
       self.lily_off = 0.0
       self.jump = 0
       self.lily_hop = 0
       self.witch_x = None
       self.witch_y = 0
       self.boat_x = 0
       self.boat_dir = 1
       self.clouds = []
       self.flies = []
       self.trees = []
       self.bush_spots = []
       self._last_size = (0, 0)
       self.words = {
           "meow": self.paws,
           "jiji": self.jiji_party,
           "rain": self.rain_all,
           "bread": self.bread_rain,
           "leaf": self.leaf_storm,
           "witch": self.send_witch,
           "alice": self.send_witch,
           "night": self.go_night,
           "day": self.go_day,
           "magic": self.toggle_magic,
           "lily": self.lily_hearts,
           "wish": self.wish,
           "shop": self.open_shop,
           "bakery": self.open_bakery,
           "pets": self.open_pets,
           "purr": self.purr,
           "egg": self.egg_pop,
           "oscar": lambda: self.open_oscar_chat(),
           "marites": self.marites_clicked,
           "gossip": lambda: self.marites_gossip(True),
           "quiz": lambda: self.on_open_quiz() if callable(self.on_open_quiz) else None,
           "comet": self.spawn_shooting_star,
           "parol": self.trigger_toggle_christmas,
           "meltdown": self.start_crash,
           "mute": audio.cycle_mode,
           "meltgreen": lambda: self.start_crash("green"),
           "meltyellow": lambda: self.start_crash("yellow"),
           "meltred": lambda: self.start_crash("red"),
           "meltviolet": lambda: self.start_crash("violet"),
           "meltleave": lambda: self.start_crash("leave"),
           "elleir": self.summon_elleir,
           "cooldown": lambda: self.end_meltdown(victory=False),
           "trophies": lambda: self.on_open_trophies() if callable(self.on_open_trophies) else None,
       }
       self.rebuild(self.W, self.H)
       self.after(900, self.daily_welcome)
       self.tick()

   def is_phone(self):
       return self.W < 680

   def rebuild(self, new_w, new_h, force=False):
       new_w = max(320, int(new_w))
       new_h = max(150, int(new_h))
       if not force and (new_w, new_h) == self._last_size:
           return
       self._last_size = (new_w, new_h)
       self.W = new_w
       self.H = new_h
       self.config(width=new_w, height=new_h)
       self.close_oscar_chat()
       self.delete("all")
       self.clouds.clear()
       self.flies.clear()
       self.trees.clear()
       self.bush_spots.clear()
       self.particles.clear()
       self.butterflies.clear()
       self.birds.clear()
       self.toasts.clear()
       self.reset_extras_scene()
       self.reset_play_scene()
       self._shk = 0
       self.morph_fx = []
       self.witch_x = None
       self.stars_vis = None
       self.flies_vis = None
       self.orb_moon = None
       self.cart_open = False
       self.cart_items_drawn = False
       self.orb_xy = (new_w * 0.5, 52.0)
       self.build_field()
       self.build_hud()
       self.apply_palette(self.daylight(self.phase()))
       self.update_hud()
       self.send_witch(start_x=int(self.W * 0.42))

   def phase(self):
       return (self.phase0 + (time.time() - self.clock0) / CYCLE_SECONDS) % 1.0

   def set_phase(self, p):
       self.phase0 = p
       self.clock0 = time.time()

   @staticmethod
   def daylight(ph):
       return max(0.0, min(1.0, 0.5 + 0.9 * math.sin(2 * math.pi * (ph - 0.5))))

   def update_audio(self, L):
       sc = audio.scene()
       if sc:
           want = sc
       elif self.rad:
           want = "rad"
       elif self.script or self.ship:
           want = None              # the invasion cutscene plays with effects only
       else:
           want = "garden_day" if L > 0.45 else "garden_night"
       audio.music(want)
       audio.poll()

   def go_day(self):
       audio.sfx("day")
       self.set_phase(0.56)
       self.jiji_say("*squints* Sunny meadow! Even my whiskers look brighter.")
       self.burst(self.W * 0.5, 75)

   def go_night(self):
       audio.sfx("night")
       self.set_phase(0.08)
       self.jiji_say("*twitches ears* Night & fireflies! My favorite time to prowl.")
       self.burst(self.W * 0.5, 75)

   def tap_orb(self, _e=None):
       if self.orb_moon:
           self.go_day()
       else:
           self.go_night()

   def build_field(self):
       W, H = self.W, self.H
       phone = self.is_phone()
       rnd = random.Random(19)
       sky_h = int(H * (0.20 if phone else 0.22))
       pond_x0 = int(W * (0.76 if phone else 0.74))
       pond_y0 = int(H * (0.37 if phone else 0.34))

       self.create_rectangle(0, 0, W + 10, sky_h + 18, outline="", tags=("sky",))
       self.star_ids = []
       for _ in range(max(14, W // (24 if phone else 30))):
           sid = self.create_text(
               rnd.randint(12, W - 12), rnd.randint(8, max(14, sky_h - 8)),
               text="✦", fill="#fff8d6", font=("TkDefaultFont", rnd.choice([8, 10])),
               tags=("star",)
           )
           self.star_ids.append(sid)
       self.tag_bind("star", "<Button-1>", self.star_click)

       self.build_orb(*self.orb_xy)
       self.tag_bind("celestial", "<Button-1>", self.tap_orb)

       cloud_count = 3 if phone else 5
       for i in range(cloud_count):
           cx = rnd.randint(50, max(90, W - 50))
           cy = rnd.randint(18, max(30, sky_h - 10))
           tg = ("cloud", f"cloud{i}")
           self.create_oval(cx - 28, cy - 7, cx + 28, cy + 10, outline=OUT, width=2, tags=tg)
           self.create_oval(cx - 15, cy - 16, cx + 13, cy + 5, outline="", tags=tg)
           self.create_oval(cx + 2, cy - 13, cx + 30, cy + 7, outline="", tags=tg)
           self.clouds.append(dict(x=cx, y=cy, v=rnd.uniform(0.20, 0.45)))
           self.tag_bind(f"cloud{i}", "<Button-1>", lambda _e, idx=i: self.cloud_click(idx))

       hill_pts = [-20, sky_h + 25]
       steps = 6 if phone else 10
       for s in range(steps + 1):
           hx = int((W + 40) * s / steps) - 20
           hy = sky_h - (10 if s % 2 == 0 else -4)
           hill_pts.extend([hx, hy])
       hill_pts.extend([W + 20, sky_h + 25])
       self.create_polygon(hill_pts, smooth=True, outline=OUT, width=2, tags=("hill",))

       self.create_rectangle(0, sky_h, W + 10, H + 10, outline=OUT, width=2, tags=("meadow",))
       for _ in range(max(9, W // 130)):
           px = rnd.randint(36, max(76, W - 36))
           py = rnd.randint(sky_h + 22, max(sky_h + 38, H - 20))
           rw = rnd.randint(38, 92)
           rh = rnd.randint(18, 36)
           self.create_oval(px - rw, py - rh, px + rw, py + rh, outline="", tags=("meadow_alt",))

       fence_y = sky_h + 12
       fence_x1 = int(W * 0.28)
       fence_x2 = int(W * 0.62)
       if fence_x2 > fence_x1 + 40:
           self.create_line(fence_x1, fence_y - 6, fence_x2, fence_y - 6, fill="#a47148", width=3)
           self.create_line(fence_x1, fence_y + 2, fence_x2, fence_y + 2, fill="#a47148", width=3)
           for fx in range(fence_x1, fence_x2 + 1, 14):
               self.create_rectangle(fx - 2, fence_y - 12, fx + 2, fence_y + 8,
                                     fill="#d4a373", outline=OUT, width=1)

       bush_coords = [(int(W * 0.62), sky_h + 42), (int(W * 0.85), sky_h + 52)]
       for bi, (bx, by) in enumerate(bush_coords):
           btag = f"bush{bi}"
           self.create_oval(bx - 16, by - 8, bx + 16, by + 8, fill="#2d6a4f", outline=OUT, width=2, tags=(btag,))
           self.create_oval(bx - 10, by - 13, bx + 6, by + 2, fill="#52b788", outline="", tags=(btag,))
           self.create_oval(bx - 5, by - 6, bx - 1, by - 2, fill="#ff5d8f", outline="", tags=(btag,))
           self.create_oval(bx + 5, by - 3, bx + 9, by + 1, fill="#ffd166", outline="", tags=(btag,))
           self.bush_spots.append((bx, by))
           self.tag_bind(btag, "<Button-1>", lambda _e, x=bx, y=by: (
               self.butterfly(x, y - 6),
               self.spark(x, y - 6, 5),
               self.jiji_say("*sniffs berries* Sweet wild bushes!")
           ))

       path_pts = [
           -20, int(H * 0.76),
           int(W * 0.24), int(H * 0.65),
           int(W * 0.50), int(H * 0.78),
           int(W * 0.78), int(H * 0.62),
           W + 20, int(H * 0.68),
       ]
       self.create_line(path_pts, smooth=True, width=28 if phone else 34, capstyle="round", tags=("path_edge",))
       self.create_line(path_pts, smooth=True, width=20 if phone else 24, capstyle="round", tags=("path",))
       for sx_frac, sy_frac in ((0.10, 0.72), (0.20, 0.67), (0.35, 0.70), (0.44, 0.75),
                                (0.62, 0.72), (0.72, 0.66), (0.86, 0.65), (0.94, 0.67)):
           stx, sty = int(W * sx_frac), int(H * sy_frac)
           self.create_oval(stx - 8, sty - 4, stx + 8, sty + 4, fill="#ced4da", outline=OUT, width=2)

       sgx = int(W * 0.40)
       sgy = int(H * 0.68)
       self.create_rectangle(sgx - 2, sgy - 24, sgx + 2, sgy + 4, fill="#7f4f24", outline=OUT, width=2, tags=("sign",))
       self.create_polygon(sgx - 14, sgy - 22, sgx + 12, sgy - 22, sgx + 18, sgy - 17,
                           sgx + 12, sgy - 12, sgx - 14, sgy - 12,
                           fill="#dda15e", outline=OUT, width=2, tags=("sign",))
       self.tag_bind("sign", "<Button-1>", lambda _e: self.jiji_say("<- Bakery | Pond ->"))

       wx0 = int(W * 0.20)
       wy0 = int(H * 0.36)
       self.create_oval(wx0 - 18, wy0 + 4, wx0 + 18, wy0 + 14, fill="#193620", outline="", tags=("well",))
       self.create_rectangle(wx0 - 15, wy0 - 6, wx0 + 15, wy0 + 8, fill="#8d99ae", outline=OUT, width=2, tags=("well",))
       self.create_line(wx0 - 15, wy0 + 1, wx0 + 15, wy0 + 1, fill=OUT, width=1, tags=("well",))
       self.create_line(wx0 - 11, wy0 - 6, wx0 - 11, wy0 - 22, fill="#6f4518", width=3, tags=("well",))
       self.create_line(wx0 + 11, wy0 - 6, wx0 + 11, wy0 - 22, fill="#6f4518", width=3, tags=("well",))
       self.create_polygon(wx0 - 19, wy0 - 20, wx0, wy0 - 34, wx0 + 19, wy0 - 20,
                           fill="#bc4749", outline=OUT, width=2, tags=("well",))
       self.tag_bind("well", "<Button-1>", lambda _e: self.wish())

       pw = min(138 if phone else 170, max(64, int(W * (0.18 if phone else 0.13))))
       ph = min(46 if phone else 62, max(28, int(H * 0.10)))
       self.create_oval(pond_x0 - pw - 4, pond_y0 - ph - 3, pond_x0 + pw + 4, pond_y0 + ph + 3,
                        fill="#386641", outline="", tags=("pond_rim",))
       self.create_oval(pond_x0 - pw, pond_y0 - ph, pond_x0 + pw, pond_y0 + ph,
                        outline=OUT, width=3, tags=("water",))
       self.pond_box = (pond_x0, pond_y0, pw, ph)
       self.create_line(pond_x0 - pw + 16, pond_y0 - 6, pond_x0 + pw - 16, pond_y0 - 6,
                        smooth=True, width=2, tags=("wave",))
       self.create_line(pond_x0 - pw + 24, pond_y0 + 11, pond_x0 + pw - 24, pond_y0 + 11,
                        smooth=True, width=2, tags=("wave",))
       for ldx, ldy in ((-pw + 24, 10), (pw - 26, -8), (-pw + 42, -16)):
           lx_p, ly_p = pond_x0 + ldx, pond_y0 + ldy
           self.create_oval(lx_p - 8, ly_p - 4, lx_p + 8, ly_p + 4,
                            fill="#52b788", outline=OUT, width=2)
           self.create_oval(lx_p - 3, ly_p - 3, lx_p + 3, ly_p + 1,
                            fill="#ff8fab", outline=OUT, width=1)
       for rx, ry in ((pond_x0 - pw + 6, pond_y0 - ph + 8), (pond_x0 + pw - 8, pond_y0 + ph - 6)):
           for dx in (-3, 0, 3):
               self.create_line(rx + dx, ry, rx + dx * 1.5, ry - 14, fill="#2d6a4f", width=2)
           self.create_oval(rx - 2, ry - 15, rx + 2, ry - 9, fill="#7f4f24", outline=OUT, width=1)
       self.boat_x = pond_x0 - 8
       self.boat_dir = 1
       by = pond_y0 + 2
       bx = self.boat_x
       self.create_polygon(bx - 13, by, bx + 13, by, bx + 9, by + 7, bx - 9, by + 7,
                           fill="#a0522d", outline=OUT, width=2, tags=("boat",))
       self.create_line(bx, by, bx, by - 22, fill=OUT, width=3, tags=("boat",))
       self.create_polygon(bx + 2, by - 19, bx + 2, by - 3, bx + 15, by - 3,
                           outline=OUT, width=2, tags=("boat", "sail"))
       self.create_polygon(bx, by - 22, bx - 7, by - 20, bx, by - 18,
                           fill="#ef476f", outline="", tags=("boat",))
       self.tag_bind("boat", "<Button-1>", lambda e: (
           self.jiji_say("*swishes tail* Ahoy! Catching a cool pond breeze!"),
           self.spark(e.x, e.y, 6)
       ))

       tree_spots = (
           [(int(W * 0.14), sky_h + 44), (int(W * 0.88), H - 48)]
           if phone
           else [
               (int(W * 0.28), sky_h + 32),
               (int(W * 0.48), sky_h + 26),
               (int(W * 0.08), H - 56),
               (int(W * 0.91), H - 62),
               (int(W * 0.62), sky_h + 36),
           ]
       )
       for i, (tx, ty) in enumerate(tree_spots):
           if self.rad:
              self.draw_tower(tx, ty, i)
           else:
              self.create_oval(tx - 22, ty + 12, tx + 22, ty + 22, fill="#193620", outline="", tags=(f"tree{i}",))
              self.create_rectangle(tx - 5, ty - 10, tx + 5, ty + 14, fill="#7a4b2a", outline=OUT, width=2, tags=(f"tree{i}",))
              ct = ("tree", f"tree{i}", f"canopy{i}")
              self.create_oval(tx - 25, ty - 41, tx + 25, ty - 5, outline=OUT, width=3, tags=ct)
              self.create_oval(tx - 15, ty - 45, tx + 12, ty - 23, outline="", tags=("tree_hi", f"tree{i}"))
              for fx, fy in ((-10, -20), (9, -16), (0, -31)):
                  self.create_oval(tx + fx - 2, ty + fy - 2, tx + fx + 2, ty + fy + 2,
                                   fill="#ef476f", outline="", tags=(f"tree{i}", f"canopy{i}"))
           self.trees.append(dict(ph=rnd.random() * 6, off=0.0))
           self.tag_bind(f"tree{i}", "<Button-1>", lambda e, x=tx, y=ty: (
               self.leaves(x, y - 24, 10),
               self.jiji_say("*perks ears* Leaf rustle! Something is hiding in the canopy.")
           ))

       bx0 = int(W * (0.04 if phone else 0.08))
       by0 = sky_h + (76 if phone else 88)
       self.chimney = (bx0 + 46, by0 - 64)
       self.create_oval(bx0 - 6, by0 - 4, bx0 + 74, by0 + 9, fill="#193620", outline="")
       self.create_rectangle(bx0 + 40, by0 - 62, bx0 + 52, by0 - 38, fill="#9e2a2b", outline=OUT, width=2)
       self.create_rectangle(bx0 + 38, by0 - 65, bx0 + 54, by0 - 60, fill="#6a040f", outline=OUT, width=2)
       self.create_rectangle(bx0, by0 - 38, bx0 + 68, by0, fill="#f6cb65", outline=OUT, width=3, tags=("bakery",))
       self.create_polygon(bx0 - 7, by0 - 38, bx0 + 34, by0 - 66, bx0 + 75, by0 - 38,
                           fill="#e63946", outline=OUT, width=3, tags=("bakery",))
       self.create_rectangle(bx0 + 40, by0 - 22, bx0 + 57, by0, fill="#8a5a2b", outline=OUT, width=2, tags=("bakery",))
       self.create_oval(bx0 + 52, by0 - 12, bx0 + 55, by0 - 9, fill=GOLD, outline="", tags=("bakery",))
       self.create_rectangle(bx0 + 8, by0 - 26, bx0 + 28, by0 - 12, outline=OUT, width=2, tags=("bwindow", "win_glow"))
       self.create_line(bx0 + 18, by0 - 26, bx0 + 18, by0 - 12, fill=OUT, width=2, tags=("bwindow",))
       self.create_line(bx0 + 8, by0 - 19, bx0 + 28, by0 - 19, fill=OUT, width=2, tags=("bwindow",))
       for si in range(4):
           sx1 = bx0 + 6 + si * 6
           col = "#ff595e" if si % 2 == 0 else "#ffffff"
           self.create_rectangle(sx1, by0 - 30, sx1 + 6, by0 - 25, fill=col, outline=OUT, width=1, tags=("bakery",))
       self.create_rectangle(bx0 + 7, by0 - 12, bx0 + 29, by0 - 8, fill="#7f4f24", outline=OUT, width=1)
       for fx in (bx0 + 11, bx0 + 18, bx0 + 25):
           self.create_oval(fx - 2, by0 - 15, fx + 2, by0 - 11, fill="#ff8fab", outline="")
       outlined(self, bx0 + 34, by0 - 44, "BAKERY", 6, "white", anchor="center", tags=("bakery",), thick=1)
       outlined(self, bx0 + 34, by0 + 17, "Aling Marites's Bakery", 7, "#ff9ecb", anchor="center", tags=("bakery",), thick=1)
       self.tag_bind("bakery", "<Button-1>", self.bakery_click)
       self.tag_bind("bwindow", "<Button-1>", self.window_click)
       self._decor_anchor = (bx0, by0)
       self.draw_marites(bx0 + 112, by0 + 2)
       self.draw_bakery_decor(bx0, by0)

       ex = int(W * (0.50 if phone else 0.52))
       ey = int(H * (0.56 if phone else 0.50))
       self.egg_xy = (ex, ey)
       self.create_oval(ex - 14, ey - 5, ex + 14, ey + 6, fill="#a47148", outline=OUT, width=2)
       self.create_oval(ex - 9, ey - 22, ex + 9, ey, fill="#ff9ecb", outline=OUT, width=3, tags=("egg",))
       for dx, dy in ((-3, -14), (3, -8), (-3, -5)):
           self.create_oval(ex + dx - 2, ey + dy - 2, ex + dx + 2, ey + dy + 2, fill="white", outline="", tags=("egg",))
       self.tag_bind("egg", "<Button-1>", lambda _e: self.egg_pop())

       if self.rad:
           self.draw_rad_ground(rnd, sky_h)
       for _ in range(0 if self.rad else (5 if phone else 8)):
           mx = rnd.randint(24, max(60, W - 24))
           my = rnd.randint(sky_h + 30, max(sky_h + 44, H - 18))
           if abs(mx - ex) < 30 and abs(my - ey) < 30:
               continue
           self.create_rectangle(mx - 2, my - 4, mx + 2, my + 2, fill="#f8edeb", outline=OUT, width=1)
           self.create_arc(mx - 6, my - 9, mx + 6, my + 1, start=0, extent=180,
                           style="chord", fill="#e63946", outline=OUT, width=1)
           self.create_oval(mx - 2, my - 7, mx, my - 5, fill="white", outline="")

       for _ in range(0 if self.rad else (12 if phone else 20)):
           gx = rnd.randint(16, max(40, W - 16))
           gy = rnd.randint(sky_h + 24, max(sky_h + 40, H - 14))
           self.create_line(gx - 3, gy, gx - 5, gy - 6, fill="#2d6a4f", width=2)
           self.create_line(gx, gy, gx, gy - 8, fill="#40916c", width=2)
           self.create_line(gx + 3, gy, gx + 5, gy - 6, fill="#2d6a4f", width=2)

       for i in range(0 if self.rad else (12 if phone else 18)):
           fx = rnd.randint(int(W * 0.10), max(int(W * 0.20), int(W * 0.90)))
           fy = rnd.randint(sky_h + 42, max(sky_h + 56, H - 20))
           if abs(fx - ex) < 28 and abs(fy - ey) < 28:
               continue
           head = self.create_oval(fx - 5, fy - 5, fx + 5, fy + 5,
                                   fill=rnd.choice(FLOWER_COLORS), outline=OUT, width=2, tags=(f"fl{i}",))
           self.create_oval(fx - 2, fy - 2, fx + 2, fy + 2, fill="#f9c74f", outline="", tags=(f"fl{i}",))
           self.tag_bind(f"fl{i}", "<Button-1>", lambda _e, h=head, x=fx, y=fy: self.flower_click(h, x, y))

       # Lily (detailed white cat)
       lx = int(W * (0.76 if phone else 0.72))
       ly = int(H * (0.58 if phone else 0.54))
       self.lx, self.ly = lx, ly
       Wc, Lo = "#fffaf2", "#8c7a6b"
       self.create_oval(lx - 19, ly - 1, lx + 19, ly + 8, fill="#193620", outline="")
       self.lily_tail = [self.create_line(lx + 12, ly - 4, lx + 26, ly - 14, lx + 30, ly - 28,
                                          smooth=True, fill=Lo, width=8, capstyle="round", tags=("lily",))]
       self.create_line(lx + 12, ly - 4, lx + 26, ly - 14, lx + 30, ly - 28,
                        smooth=True, fill=Wc, width=4, capstyle="round", tags=("lily",))
       self.create_oval(lx - 16, ly - 22, lx + 16, ly + 4, fill=Wc, outline=Lo, width=3, tags=("lily",))
       self.create_oval(lx - 11, ly - 1, lx - 3, ly + 5, fill=Wc, outline=Lo, width=2, tags=("lily",))
       self.create_oval(lx + 3, ly - 1, lx + 11, ly + 5, fill=Wc, outline=Lo, width=2, tags=("lily",))
       self.create_line(lx - 11, ly - 21, lx + 11, ly - 21, fill="#ff758f", width=4, tags=("lily",))
       self.create_oval(lx - 3, ly - 21, lx + 3, ly - 15, fill="#ff4d6d", outline=OUT, width=1, tags=("lily",))
       self.create_polygon(lx - 14, ly - 34, lx - 11, ly - 54, lx - 2, ly - 43,
                           fill=Wc, outline=Lo, width=2, tags=("lily",))
       self.create_polygon(lx - 11, ly - 37, lx - 10, ly - 48, lx - 5, ly - 42,
                           fill="#ffb3c1", outline="", tags=("lily",))
       self.create_polygon(lx + 14, ly - 34, lx + 11, ly - 54, lx + 2, ly - 43,
                           fill=Wc, outline=Lo, width=2, tags=("lily",))
       self.create_polygon(lx + 11, ly - 37, lx + 10, ly - 48, lx + 5, ly - 42,
                           fill="#ffb3c1", outline="", tags=("lily",))
       self.create_oval(lx - 16, ly - 45, lx + 16, ly - 20, fill=Wc, outline=Lo, width=3, tags=("lily",))
       for ex2 in (lx - 6, lx + 6):
           self.create_oval(ex2 - 3, ly - 36, ex2 + 3, ly - 30, fill="#3a86ff", outline=OUT, width=1, tags=("lily",))
           self.create_oval(ex2 - 1, ly - 35, ex2 + 1, ly - 33, fill="white", outline="", tags=("lily",))
       self.create_oval(lx - 11, ly - 30, lx - 7, ly - 27, fill="#ffb3c1", outline="", tags=("lily",))
       self.create_oval(lx + 7, ly - 30, lx + 11, ly - 27, fill="#ffb3c1", outline="", tags=("lily",))
       self.create_polygon(lx - 2, ly - 29, lx + 2, ly - 29, lx, ly - 26, fill="#ff8fab", outline="", tags=("lily",))
       for s in (-1, 1):
           self.create_line(lx + s * 12, ly - 29, lx + s * 20, ly - 31, fill=Lo, width=1, tags=("lily",))
           self.create_line(lx + s * 12, ly - 26, lx + s * 20, ly - 26, fill=Lo, width=1, tags=("lily",))
       # --- Lily polish: glossy eyes + lashes, fluffy cheeks, chest ruff, bow, pink tail tip, paw toes
       LT = ("lily",)
       SH = "#e9dccd"
       self.create_arc(lx - 14, ly - 20, lx + 14, ly + 4, start=200, extent=140, style="chord", fill=SH, outline="", tags=LT)
       for s in (-1, 1):
           self.create_polygon(lx + s * 15, ly - 34, lx + s * 21, ly - 30, lx + s * 16.5, ly - 28, lx + s * 20, ly - 24,
                               lx + s * 14, ly - 22, fill=Wc, outline=Lo, width=1, tags=LT)
           ex2 = lx + s * 6
           self.create_oval(ex2 - 4.5, ly - 38, ex2 + 4.5, ly - 28, fill="#4cc9f0", outline="#1d4e89", width=1, tags=LT + ("lily_eye",))
           self.create_arc(ex2 - 3.6, ly - 33, ex2 + 3.6, ly - 28.5, start=200, extent=140, style="chord",
                           fill="#bdf2ff", outline="", tags=LT + ("lily_eye",))
           self.create_oval(ex2 - 1.4, ly - 36, ex2 + 1.4, ly - 30, fill="#12213f", outline="", tags=LT + ("lily_eye",))
           self.create_oval(ex2 - 3.4, ly - 37.4, ex2 - 0.6, ly - 34.6, fill="white", outline="", tags=LT + ("lily_eye",))
           self.create_oval(ex2 + 1, ly - 32.2, ex2 + 2.6, ly - 30.6, fill="white", outline="", tags=LT + ("lily_eye",))
           self.create_arc(ex2 - 5.2, ly - 40, ex2 + 5.2, ly - 29, start=30, extent=120, style="arc", outline="#5b4a3f", width=2, tags=LT)
           self.create_line(ex2 - 4, ly - 33, ex2 + 4, ly - 33, fill="#5b4a3f", width=2, capstyle="round", state="hidden", tags=LT + ("lily_lid",))
           self.create_line(ex2 + s * 4.4, ly - 36.5, ex2 + s * 7, ly - 39, fill="#5b4a3f", width=1, tags=LT)
           self.create_line(ex2 + s * 4.6, ly - 34.5, ex2 + s * 7.4, ly - 36, fill="#5b4a3f", width=1, tags=LT)
           self.create_oval(lx + s * 13 - 3, ly - 30, lx + s * 13 + 3, ly - 25, fill="#ffc2d1", outline="", stipple="gray50", tags=LT)
       self.create_polygon(lx - 5, ly - 21, lx, ly - 15, lx + 5, ly - 21, lx + 3, ly - 11, lx, ly - 9, lx - 3, ly - 11,
                           fill="#ffffff", outline=SH, smooth=True, tags=LT)
       self.create_arc(lx - 3.5, ly - 27, lx, ly - 23, start=200, extent=140, style="arc", outline=Lo, width=1, tags=LT)
       self.create_arc(lx, ly - 27, lx + 3.5, ly - 23, start=200, extent=140, style="arc", outline=Lo, width=1, tags=LT)
       self.create_arc(lx - 13, ly - 44, lx + 13, ly - 22, start=60, extent=60, style="arc", outline="#ffffff", width=2, tags=LT)
       self.lily_tail.append(self.create_line(lx + 29, ly - 24, lx + 30, ly - 29, fill="#ffb3c1", width=5, capstyle="round", tags=LT))
       for px in (-7, 7):
           self.create_line(lx + px - 1.5, ly + 1, lx + px - 1.5, ly + 4.5, fill=Lo, width=1, tags=LT)
           self.create_line(lx + px + 1.5, ly + 1, lx + px + 1.5, ly + 4.5, fill=Lo, width=1, tags=LT)
       # bow on the left ear
       bx, by = lx - 11, ly - 48
       for s in (-1, 1):
           self.create_polygon(bx, by, bx + s * 8, by - 4.5, bx + s * 8, by + 4.5, fill="#ff4d8d", outline="#a2185a", width=1, tags=LT)
       self.create_oval(bx - 2.2, by - 2.2, bx + 2.2, by + 2.2, fill="#ff9ec4", outline="#a2185a", width=1, tags=LT)
       outlined(self, lx, ly + 15, "Lily", 8, "#fff0f3", anchor="center", tags=("lily",), thick=1)
       self.tag_bind("lily", "<Button-1>", lambda _e: self.lily_hearts())

       # Jiji (detailed black cat)
       jx = int(W * (0.26 if phone else 0.30))
       jy = int(H * (0.58 if phone else 0.54))
       self.jx, self.jy = jx, jy
       K, KO = "#14141d", "#24160e"
       self.create_oval(jx - 22, jy, jx + 22, jy + 9, fill="#193620", outline="")
       self.tail = self.create_line(0, 0, 1, 1, 2, 2, smooth=True, fill=KO, width=8,
                                    capstyle="round", tags=("jiji",))
       self.create_oval(jx - 20, jy - 26, jx + 20, jy + 5, fill=K, outline=KO, width=3, tags=("jiji",))
       self.create_oval(jx - 13, jy - 1, jx - 4, jy + 5, fill=K, outline=KO, width=2, tags=("jiji",))
       self.create_oval(jx + 4, jy - 1, jx + 13, jy + 5, fill=K, outline=KO, width=2, tags=("jiji",))
       self.create_line(jx - 13, jy - 24, jx + 13, jy - 24, fill="#e63946", width=4, tags=("jiji",))
       self.create_oval(jx - 4, jy - 24, jx + 4, jy - 16, fill=GOLD, outline=OUT, width=1, tags=("jiji",))
       for s in (-1, 1):
           self.create_polygon(jx + s * 16, jy - 42, jx + s * 14, jy - 66, jx + s * 3, jy - 53,
                               fill=K, outline=KO, width=3, tags=("jiji",))
           self.create_polygon(jx + s * 12, jy - 46, jx + s * 11, jy - 58, jx + s * 5, jy - 52,
                               fill="#ff9aa2", outline="", tags=("jiji",))
       self.create_oval(jx - 20, jy - 58, jx + 20, jy - 24, fill=K, outline=KO, width=3, tags=("jiji",))
       self.eyes = []
       for s in (-1, 1):
           ex2, ey2 = jx + s * 7, jy - 42
           eye = self.create_oval(ex2 - 4, ey2 - 5, ex2 + 4, ey2 + 5, fill="#fdf5c9", outline="", tags=("jiji", "jiji_eye"))
           pup = self.create_oval(ex2 - 2, ey2 - 3, ex2 + 2, ey2 + 3, fill=K, outline="", tags=("jiji", "jiji_eye"))
           self.eyes.append((s, eye, pup))
           self.create_line(jx + s * 15, jy - 36, jx + s * 24, jy - 38, fill="#5c5c70", width=1, tags=("jiji",))
           self.create_line(jx + s * 15, jy - 33, jx + s * 24, jy - 33, fill="#5c5c70", width=1, tags=("jiji",))
       self.create_polygon(jx - 2, jy - 35, jx + 2, jy - 35, jx, jy - 32, fill="#ff9aa2", outline="", tags=("jiji",))
       # --- Jiji polish: vivid eyes, rim light, blaze, bib, socks, cheek fluff, glasses
       JT = ("jiji",)
       RIM = "#3b3f66"
       for s, eye, pup in self.eyes:
           self.itemconfig(eye, fill="#b8f04a", outline="#4a7a12", width=1)
           ex2, ey2 = jx + s * 7, jy - 42
           self.create_arc(ex2 - 4, ey2 - 3, ex2 + 4, ey2 + 6, start=200, extent=140, style="chord",
                           fill="#e9ff9c", outline="", tags=JT + ("jiji_eye",))
           self.create_oval(ex2 - 3, ey2 - 4.5, ex2 - 0.5, ey2 - 1.5, fill="white", outline="", tags=JT + ("jiji_eye",))
           self.create_oval(ex2 + 1, ey2 + 1.5, ex2 + 2.6, ey2 + 3, fill="white", outline="", tags=JT + ("jiji_eye",))
           self.create_arc(ex2 - 5, ey2 - 7, ex2 + 5, ey2 + 2, start=25, extent=130, style="arc",
                           outline=RIM, width=2, tags=JT)
           self.create_line(ex2 - 4, ey2, ex2 + 4, ey2, fill="#0a0a12", width=2, capstyle="round", state="hidden", tags=JT + ("jiji_lid",))
           self.create_polygon(jx + s * 20, jy - 44, jx + s * 26, jy - 40, jx + s * 21, jy - 38, jx + s * 25, jy - 34,
                               jx + s * 19, jy - 31, fill=K, outline=KO, width=1, tags=JT)
           self.create_polygon(jx + s * 15, jy - 62, jx + s * 14.5, jy - 65, jx + s * 11, jy - 56, fill=RIM, outline="", tags=JT)
       self.create_arc(jx - 17, jy - 55, jx + 17, jy - 30, start=60, extent=60, style="arc", outline=RIM, width=2, tags=JT)
       self.create_arc(jx - 17, jy - 24, jx + 17, jy + 2, start=70, extent=50, style="arc", outline=RIM, width=2, tags=JT)
       # white star blaze + chest bib + sock paws
       self.create_polygon(jx, jy - 56, jx + 1.8, jy - 52.5, jx + 5, jy - 52, jx + 2.4, jy - 50, jx + 3.4, jy - 46.5,
                           jx, jy - 48.5, jx - 3.4, jy - 46.5, jx - 2.4, jy - 50, jx - 5, jy - 52, jx - 1.8, jy - 52.5,
                           fill="#fff6d6", outline="", tags=JT)
       self.create_polygon(jx - 6, jy - 20, jx, jy - 14, jx + 6, jy - 20, jx + 4, jy - 6, jx, jy - 3, jx - 4, jy - 6,
                           fill="#f4efe6", outline="#c9c2b6", smooth=True, tags=JT)
       for px in (-8.5, 8.5):
           self.create_arc(jx + px - 5, jy - 1, jx + px + 5, jy + 6, start=180, extent=180, style="chord",
                           fill="#f4efe6", outline="#c9c2b6", tags=JT)
       # puffy muzzle, "w" mouth, bell shine, round gold glasses
       self.create_oval(jx - 6, jy - 36, jx, jy - 29, fill="#2d2d3d", outline="", tags=JT)
       self.create_oval(jx, jy - 36, jx + 6, jy - 29, fill="#2d2d3d", outline="", tags=JT)
       self.create_arc(jx - 4, jy - 32, jx, jy - 27, start=200, extent=140, style="arc", outline="#ff9aa2", width=1, tags=JT)
       self.create_arc(jx, jy - 32, jx + 4, jy - 27, start=200, extent=140, style="arc", outline="#ff9aa2", width=1, tags=JT)
       self.create_oval(jx - 1.6, jy - 36, jx + 0.4, jy - 34.6, fill="#ffd0d6", outline="", tags=JT)
       self.create_oval(jx - 2.5, jy - 22.5, jx - 0.5, jy - 20.5, fill="white", outline="", tags=JT)
       self.create_line(jx - 11, jy - 24, jx - 8, jy - 25.5, fill="#ff6b78", width=1, tags=JT)
       for s in (-1, 1):
           self.create_oval(jx + s * 7 - 7, jy - 49, jx + s * 7 + 7, jy - 35, fill="", outline=GOLD, width=2, tags=JT)
           self.create_arc(jx + s * 7 - 5, jy - 47, jx + s * 7 + 5, jy - 37, start=110, extent=50, style="arc",
                           outline="#fffbe0", width=1, tags=JT)
       self.create_line(jx - 1, jy - 43, jx + 1, jy - 43, fill=GOLD, width=2, tags=JT)
       outlined(self, jx, jy + 16, "Jiji", 8, GOLD, anchor="center", tags=("jiji",), thick=1)
       self.tag_bind("jiji", "<Button-1>", self.jiji_click)
       self.tag_bind("jiji", "<Double-Button-1>", lambda _e: self.purr())

       # Oscar + interactive cart
       ox = int(W * (0.52 if not phone else 0.50))
       oy = int(H * 0.80 if not phone else H * 0.82)
       self.ox, self.oy = ox, oy
       O = ("oscar",)
       C = ("oscar_cart",)
       self.create_oval(ox - 48, oy, ox + 56, oy + 10, fill="#193620", outline="", tags=O + C)
       self.create_rectangle(ox + 10, oy - 26, ox + 54, oy - 6, fill="#a0522d", outline=OUT, width=3, tags=C)
       self.create_line(ox + 10, oy - 16, ox + 54, oy - 16, fill="#6f3718", width=2, tags=C)
       self.create_line(ox + 12, oy - 26, ox + 12, oy - 44, fill="#5e4a33", width=3, tags=C)
       self.create_line(ox + 52, oy - 26, ox + 52, oy - 44, fill="#5e4a33", width=3, tags=C)
       self.create_arc(ox + 6, oy - 54, ox + 58, oy - 30, start=0, extent=180,
                       style="chord", fill="#f4e3b2", outline=OUT, width=2, tags=C)
       self.create_arc(ox + 18, oy - 54, ox + 46, oy - 30, start=0, extent=180,
                       style="chord", fill="#e76f51", outline=OUT, width=1, tags=C)
       self.create_oval(ox + 16, oy - 33, ox + 24, oy - 25, fill="#4cc9f0", outline=OUT, width=1, tags=C)
       self.create_oval(ox + 26, oy - 32, ox + 33, oy - 25, fill="#ff8fab", outline=OUT, width=1, tags=C)
       self.create_rectangle(ox + 36, oy - 31, ox + 48, oy - 26, fill="#fff3b0", outline=OUT, width=1, tags=C)
       self.create_line(ox + 54, oy - 40, ox + 60, oy - 34, fill=OUT, width=2, tags=C)
       self.create_oval(ox + 57, oy - 34, ox + 64, oy - 25, fill="#ffd166", outline=OUT, width=2, tags=C)
       self.create_oval(ox + 22, oy - 12, ox + 40, oy + 6, fill="#5e4a33", outline=OUT, width=2, tags=C)
       self.create_oval(ox + 27, oy - 7, ox + 35, oy + 1, fill="#c9a97a", outline=OUT, width=1, tags=C)
       self.create_line(ox + 10, oy - 14, ox - 6, oy - 16, fill=OUT, width=3, tags=C)
       outlined(self, ox + 32, oy + 16, "CART", 7, GOLD, anchor="center", tags=C, thick=1)

       _tp = (ox - 14, oy - 4, ox - 30, oy - 4, ox - 36, oy - 16, ox - 28, oy - 28)
       self.oscar_tail_ids = [
           self.create_line(*_tp, smooth=True, fill=OUT, width=10, capstyle="round", tags=O),
           self.create_line(*_tp, smooth=True, fill="#f4a259", width=6, capstyle="round", tags=O),
           self.create_line(*_tp, smooth=True, fill="#d9822b", width=2, capstyle="round", tags=O),
       ]
       self._osc_off = 0.0
       self._osc_blink = False
       self.create_oval(ox - 24, oy - 30, ox - 12, oy - 10, fill="#8a5a2b", outline=OUT, width=2, tags=O)
       self.create_oval(ox - 17, oy - 32, ox + 9, oy + 2, fill="#2a9d8f", outline=OUT, width=3, tags=O)
       self.create_rectangle(ox - 10, oy - 28, ox + 3, oy - 4, fill="#6f4518", outline=OUT, width=1, tags=O)
       self.create_oval(ox - 13, oy - 33, ox + 7, oy - 25, fill="#e63946", outline=OUT, width=2, tags=O)
       self.create_polygon(ox + 1, oy - 27, ox + 8, oy - 16, ox + 2, oy - 14, fill="#e63946", outline=OUT, width=1, tags=O)
       for k in range(3):
           self.create_line(ox - 17 + 1, oy - 20 + k * 6, ox - 11, oy - 19 + k * 6, fill="#1d7a6f", width=2, tags=O)
       self.create_oval(ox + 2, oy - 12, ox + 14, oy + 1, fill="#c98b3a", outline=OUT, width=2, tags=O)
       self.create_line(ox + 5, oy - 12, ox + 11, oy - 12, fill="#7a4a12", width=3, tags=O)
       outlined(self, ox + 8, oy - 5, "$", 7, "#fff3b0", anchor="center", tags=O, thick=1)
       self.create_polygon(ox - 9, oy - 38, ox + 5, oy - 38, ox + 7, oy - 27, ox - 11, oy - 27,
                           fill="#f4a259", outline="#d9822b", width=1, smooth=True, tags=O)
       self._draw_cat_head(ox - 2, oy - 41, 0.85, O + ("oscar_head",), eye_tag="oscar_eye")
       self.move("oscar_head", 0, 4)
       self.create_oval(ox - 6, oy - 32, ox + 2, oy - 27, fill=GOLD, outline=OUT, width=2, tags=O)
       self.create_oval(ox - 3, oy - 30, ox - 1, oy - 28, fill="white", outline="", tags=O)
       outlined(self, ox - 4, oy + 16, "Oscar", 8, SKY_ACCENT, anchor="center", tags=O, thick=1)
       self.tag_bind("oscar", "<Button-1>", self._oscar_clicked)
       self.tag_bind("oscar", "<Double-Button-1>", lambda _e: self.prompt_api_key("Update key: "))
       self.tag_bind("oscar_cart", "<Button-1>", self._cart_clicked)

       for _ in range(16):
           fx = rnd.randint(24, max(60, W - 24))
           fy = rnd.randint(sky_h + 14, max(sky_h + 32, H - 18))
           fid = self.create_oval(fx - 3, fy - 3, fx + 3, fy + 3, fill="#f9f871",
                                  outline="#fff6a8", width=2, tags=("firefly",))
           self.flies.append(dict(id=fid, x=fx, y=fy, vx=0.0, vy=0.0))
       self.tag_bind("firefly", "<Button-1>", self.firefly_click)
       self.draw_all_heroes()
       self.draw_elleir_garden()
       self.build_play()

   def build_orb(self, cx, cy):
       self.sun_ids = []
       M, S = ("moon", "celestial"), ("sun", "celestial")
       self.create_oval(cx - 34, cy - 34, cx + 34, cy + 34, outline="", tags=M + ("moonglow",))
       self.create_oval(cx - 20, cy - 20, cx + 20, cy + 20, fill="#fff3b0", outline=OUT, width=3, tags=M)
       self.face(cx, cy, M, sleepy=True)
       self.create_oval(cx - 42, cy - 42, cx + 42, cy + 42, outline="", tags=S + ("sunglow",))
       for k in range(8):
           a = k * math.pi / 4
           p = []
           for r, da in ((22, -0.22), (35, 0), (22, 0.22)):
               p += [cx + r * math.cos(a + da), cy + r * math.sin(a + da)]
           self.sun_ids.append(self.create_polygon(p, fill="#ffb703", outline=OUT, width=2, tags=S))
       self.sun_ids.append(self.create_oval(cx - 21, cy - 21, cx + 21, cy + 21, fill="#ffd23f", outline=OUT, width=3, tags=S))
       self.face(cx, cy, S, sleepy=False)

   def face(self, cx, cy, tags, sleepy):
       for s in (-1, 1):
           if sleepy:
               self.create_arc(cx + s * 7 - 3, cy - 5, cx + s * 7 + 3, cy + 1,
                               start=20, extent=140, style="arc", outline=OUT, width=2, tags=tags)
           else:
               self.create_oval(cx + s * 7 - 2, cy - 4, cx + s * 7 + 2, cy + 1,
                                fill=OUT, outline="", tags=tags)
       self.create_arc(cx - 3, cy + 1, cx + 3, cy + 7, start=200, extent=140,
                       style="arc", outline=OUT, width=2, tags=tags)

   def build_hud(self):
       W = self.W
       phone = self.is_phone()
       self.build_polish()
       H = ("hud",)
       pw = 190 if phone else 236
       # main plate: shadow, frame, inner glass
       rrect(self, 5, 6, pw + 2, 52, 14, fill="#07110a", outline="", tags=H)
       rrect(self, 4, 4, pw, 48, 14, fill="#12241a", outline=OUT, width=4, tags=H)
       rrect(self, 7, 7, pw - 3, 45, 11, fill="#1f3a2a", outline=GOLD, width=2, tags=H)
       rrect(self, 11, 10, pw - 7, 20, 6, fill="#2b5039", outline="", tags=H)
       # Jiji portrait medallion
       self.create_oval(9, 8, 47, 46, fill=GOLD, outline=OUT, width=3, tags=H)
       for s in (-1, 1):
           self.create_polygon(28 + s * 13, 20, 28 + s * 11, 8, 28 + s * 4, 14,
                               fill="#14141d", outline=OUT, width=2, tags=H)
       self.create_oval(13, 12, 43, 42, fill="#14141d", outline=OUT, width=2, tags=H)
       for ex in (22, 34):
           self.create_oval(ex - 3, 24, ex + 3, 31, fill="#ffd23f", outline="", tags=H)
           self.create_oval(ex - 1, 24, ex + 1, 31, fill=OUT, outline="", tags=H)
       self.create_polygon(26, 33, 30, 33, 28, 36, fill="#ff8fab", outline="", tags=H)
       title_txt = "Jiji Garden" if phone else "Jiji's Code Garden"
       outlined(self, 54, 9, title_txt, 11 if phone else 13, "white", tags=("hud", "title"), thick=2)
       # XP bar (inset, glossy)
       bar_x0 = 54
       bar_x1 = pw - 46
       self._bar_coords = (bar_x0, 31, bar_x1, 41)
       rrect(self, bar_x0 - 2, 29, bar_x1 + 2, 43, 6, fill="#07110a", outline=OUT, width=2, tags=H)
       self.xpbar = self.create_rectangle(bar_x0 + 1, 32, bar_x0 + 1, 40, fill="#4cc9f0", outline="", tags=H)
       self.xpshine = self.create_rectangle(bar_x0 + 1, 33, bar_x0 + 1, 35, fill="#c9f6ff", outline="", tags=H)
       # level badge
       bx, by = pw - 24, 28
       self.create_oval(bx - 19, by - 19, bx + 19, by + 19, fill=OUT, outline="", tags=H)
       self.create_oval(bx - 17, by - 17, bx + 17, by + 17, fill=GOLD, outline=OUT, width=3, tags=H)
       self.create_oval(bx - 12, by - 12, bx + 12, by + 12, fill="#ffb703", outline="#fff0a8", width=2, tags=H)
       outlined(self, bx, by, f"Lv.{self.level}", 7, "white", anchor="center", tags=("hud", "lvl"), thick=1)
       self.tag_bind("title", "<Button-1>", lambda _e: self.jiji_say("*flicks tail* Meow! Ready when you are."))

       # resource chips
       chip_w = 54 if phone else 80
       gap = 5 if phone else 7
       x = W - 8
       row_y = 58 if phone else 8
       for key, col in (("bread", "#d08c3c"), ("wish", "#4cc9f0"), ("fly", "#d9ed3a"), ("egg", "#ff9ecb")):
           x1 = x - chip_w
           if x1 < 8:
               break
           rrect(self, x1 + 1, row_y + 2, x + 1, row_y + 28, 10, fill="#07110a", outline="", tags=H)
           rrect(self, x1, row_y, x, row_y + 26, 10, fill="#1f3a2a", outline=OUT, width=3, tags=H + ("hud_chip",))
           rrect(self, x1 + 3, row_y + 3, x - 3, row_y + 23, 8, fill="", outline=GOLD, width=1, tags=H)
           self.create_oval(x1 + 6, row_y + 5, x1 + 22, row_y + 21, fill=col, outline=OUT, width=2, tags=H)
           self.create_oval(x1 + 9, row_y + 8, x1 + 14, row_y + 12, fill="white", outline="", tags=H)
           outlined(self, x - 8, row_y + 13, str(self.counts[key]), 10, "white",
                    anchor="e", tags=("hud", f"hud_{key}", "hud_chip"), thick=1)
           x = x1 - gap
       self.tag_bind("hud_chip", "<Button-1>", lambda _e: self.oscar_say("Want to spend those? Come see my cart!", ms=4000))

   def build_polish(self):
       """Vignette, sun shafts: purely visual, disabled so they never block clicks."""
       # (the old dotted vignette and full-height stippled sun rays were removed: they only ever drew dither
       #  patterns over everything, which looked like glitchy banding rather than light)
       return

   def ambient(self, L):
       if self.t % 24 == 0:
           self.itemconfig("rays", state="disabled" if L > 0.6 else "hidden")
       if L > 0.5 and self.t % 16 == 0 and len(self.particles) < 70:
           x = random.randint(8, max(20, self.W - 8))
           y = random.randint(int(self.H * 0.35), max(int(self.H * 0.4), self.H - 12))
           r = random.choice((1.5, 2, 2.5))
           i = self.create_oval(x - r, y - r, x + r, y + r, fill=random.choice(("#fff3b0", "#ffffff", "#ffd166")),
                                outline="", state="disabled", tags=("fx",))
           self.add_particle([i], random.uniform(0.1, 0.5), random.uniform(-0.5, -0.1), 0.0, random.randint(70, 130), 0.5)

   def apply_palette(self, L):
       tint = 1 - abs(2 * L - 1)
       sky = mix(mix(NIGHT["sky"], DAY["sky"], L), "#ff9966", tint * 0.4)
       self.config(bg=sky)
       self.itemconfig("sky", fill=sky)
       for k in PAL_TAGS:
           if k != "sky":
               self.itemconfig(k, fill=mix(NIGHT[k], DAY[k], L))
       self.itemconfig("moonglow", fill=mix(sky, "#fff3b0", 0.2))
       self.itemconfig("sunglow", fill=mix(sky, "#fff3b0", 0.4))
       self.itemconfig("bird", fill=mix("#e8e1c9", "#1b1b2f", L))
       sv = L < 0.55
       if sv != self.stars_vis:
           self.stars_vis = sv
           self.itemconfig("star", state="normal" if sv else "hidden")
       fv = L < 0.5
       if fv != self.flies_vis:
           self.flies_vis = fv
           self.itemconfig("firefly", state="normal" if fv else "hidden")
       if self.rad:
           self.rad_palette()

   def update_orb(self, ph):
       moon = ph < 0.5
       u = (ph if moon else ph - 0.5) * 2
       x = self.W * (0.10 + 0.80 * u)
       y = max(30, int(self.H * 0.19) - 18 * math.sin(math.pi * u))
       if moon != self.orb_moon:
           self.orb_moon = moon
           self.itemconfig("moon", state="normal" if moon else "hidden")
           self.itemconfig("sun", state="hidden" if moon else "normal")
       self.move("celestial", x - self.orb_xy[0], y - self.orb_xy[1])
       self.orb_xy = (x, y)

   def update_hud(self):
       for key, n in self.counts.items():
           self.itemconfig(f"hud_{key}", text=str(n))
       self.itemconfig("lvl", text=f"Lv.{self.level}")
       x0, y0, x1, y1 = self._bar_coords
       span = max(2, (x1 - x0) - 2)
       self.coords(self.xpbar, x0 + 1, y0 + 1, x0 + 1 + span * (self.xp / 100.0), y1 - 1)
       sx = x0 + 1 + span * (self.xp / 100.0)
       self.coords(self.xpshine, x0 + 1, y0 + 2, max(x0 + 1, sx - 1), y0 + 4)
       self.sync_save()

   def add_xp(self, n, check=True):
       if n > 0:
           audio.sfx("xp", 0.7, gap=0.12)
       self.xp += n
       while self.xp >= 100:
           self.xp -= 100
           self.level += 1
           audio.sfx("levelup")
           self.burst(self.jx, self.jy - 40)
           self.jiji_say(f"*puffs chest* Level {self.level}! Not bad for a human.")
       self.update_hud()
       if check:
           self.check_trophies()

   def toast(self, color, text):
       self.toast_id += 1
       tag = f"toast{self.toast_id}"
       if len(self.toasts) >= 2:
           old = self.toasts.pop(0)
           self.delete(old["tag"])
           for tt in self.toasts:
               self.move(tt["tag"], 0, -24)
       y = 84 if self.is_phone() else 60
       y += len(self.toasts) * 24
       rrect(self, 10, y, 114, y + 20, 7, fill="#243238", outline=OUT, width=2, tags=(tag,))
       self.create_oval(16, y + 4, 26, y + 16, fill=color, outline=OUT, width=2, tags=(tag,))
       outlined(self, 32, y + 10, text, 9, "white", anchor="w", tags=(tag,), thick=1)
       self.toasts.append(dict(tag=tag, life=85))

   def update_toasts(self):
       for tt in list(self.toasts):
           tt["life"] -= 1
           if tt["life"] <= 0:
               idx = self.toasts.index(tt)
               self.delete(tt["tag"])
               self.toasts.remove(tt)
               for later in self.toasts[idx:]:
                   self.move(later["tag"], 0, -24)

   def gain(self, key, label, color):
       self.shop_boot()
       self.counts[key] += 1
       self.save.stat("earned_" + key)
       oven = 5 if self.save.data["perks"].get("oven") else 0
       self.toast(color, f"+1 {label}" + (f"  +{oven} XP" if oven else ""))
       self.add_xp(10 + oven)
       if callable(self.on_gain):
           self.on_gain(key, label)

   def add_particle(self, ids, vx=0.0, vy=0.0, ay=0.0, life=60, sway=0.0):
       if len(self.particles) > 300:
           for i in ids:
               self.delete(i)
           return
       self.particles.append(dict(ids=ids, vx=vx, vy=vy, ay=ay, life=life,
                                  sway=sway, ph=random.random() * 6.28))

   def spark(self, x, y, n=1, spread=1.5):
       for _ in range(n):
           i = self.create_text(x, y, text=random.choice("✦✧★"), fill=random.choice(SPARK_COLORS),
                                font=("TkDefaultFont", random.randint(9, 13)), tags=("fx",))
           self.add_particle([i], random.uniform(-spread, spread), random.uniform(-1.8, 0.3),
                             0.07, random.randint(18, 32))

   def heart(self, x, y, n=1):
       for _ in range(n):
           i = self.create_text(x + random.randint(-10, 10), y, text="♥",
                                fill=random.choice(["#ff5d8f", "#ff8fab", "#ff4d6d"]),
                                font=("TkDefaultFont", random.randint(11, 16)), tags=("fx",))
           self.add_particle([i], 0, random.uniform(-1.2, -0.7), 0, 60, 0.6)

   def leaves(self, x, y, n=10):
       for _ in range(n):
           px, py = x + random.randint(-18, 18), y + random.randint(-8, 8)
           i = self.create_oval(px, py, px + 7, py + 4, outline=OUT, tags=("fx",),
                                fill=random.choice(["#95d5b2", "#e9c46a", "#f4a261", "#74c69d"]))
           self.add_particle([i], random.uniform(-0.4, 0.4), random.uniform(0.6, 1.2), 0.0, 90, 0.7)

   def drop(self, x, y):
       i = self.create_line(x, y, x - 1, y + 7, fill="#9ad1ff", width=2, tags=("fx",))
       self.add_particle([i], -0.1, 7.0, 0, 35)

   def bread(self, x, y):
       a = self.create_oval(x - 7, y - 4, x + 7, y + 4, fill="#d08c3c", outline=OUT, width=2, tags=("fx",))
       self.add_particle([a], 0.2, 0.8, 0.12, 50)

   def smoke(self, x, y):
       i = self.create_oval(x - 4, y - 4, x + 4, y + 4, fill="#e3e3ec", outline="", tags=("fx",))
       self.add_particle([i], 0.3, -0.5, 0, 65, 0.2)

   def paw(self, x, y):
       ids = [self.create_oval(x - 4, y - 2, x + 4, y + 4, fill=CREAM, outline=OUT, tags=("fx",))]
       for dx in (-6, -2, 2, 6):
           ids.append(self.create_oval(x + dx - 2, y - 8 + abs(dx) * 0.4,
                                       x + dx + 2, y - 4 + abs(dx) * 0.4,
                                       fill=CREAM, outline=OUT, tags=("fx",)))
       self.add_particle(ids, 0, 0, 0, 65)

   def burst(self, x, y):
       audio.sfx("sparkle", 0.5, gap=0.3)
       self.spark(x, y, 14, 2.8)

   def update_particles(self):
       alive = []
       for p in self.particles:
           p["ph"] += 0.15
           dx = p["vx"] + math.sin(p["ph"]) * p["sway"]
           for i in p["ids"]:
               self.move(i, dx, p["vy"])
           p["vy"] += p["ay"]
           p["life"] -= 1
           if p["life"] <= 0:
               for i in p["ids"]:
                   self.delete(i)
           else:
               alive.append(p)
       self.particles = alive

   def butterfly(self, x, y):
       col = random.choice(FLOWER_COLORS[:3] + ["#ff9e00"])
       l = self.create_oval(x - 5, y - 3, x - 1, y + 3, fill=col, outline=OUT, tags=("fx",))
       r = self.create_oval(x + 1, y - 3, x + 5, y + 3, fill=col, outline=OUT, tags=("fx",))
       self.butterflies.append(dict(l=l, r=r, x=x, y=y, ph=random.random() * 6,
                                    vx=random.choice([-1, 1]) * random.uniform(0.7, 1.2), life=220))

   def update_butterflies(self):
       alive = []
       for bf in self.butterflies:
           bf["ph"] += 0.25
           bf["x"] += bf["vx"]
           vy = math.sin(bf["ph"] * 0.5) * 0.6
           bf["y"] += vy
           wing_w = max(1.5, abs(math.cos(bf["ph"])) * 4.5)
           self.coords(bf["l"], bf["x"] - 1 - wing_w, bf["y"] - 3, bf["x"] - 1, bf["y"] + 3)
           self.coords(bf["r"], bf["x"] + 1, bf["y"] - 3, bf["x"] + 1 + wing_w, bf["y"] + 3)
           bf["life"] -= 1
           if bf["life"] <= 0:
               self.delete(bf["l"])
               self.delete(bf["r"])
           else:
               alive.append(bf)
       self.butterflies = alive

   def flock(self):
       y0 = random.randint(18, max(28, int(self.H * 0.18)))
       col = mix("#e8e1c9", "#1b1b2f", self.daylight(self.phase()))
       for k in range(4):
           i = self.create_line(0, 0, 1, 1, 2, 2, fill=col, width=3, tags=("bird",))
           self.birds.append(dict(id=i, x=-24 - k * 22, y=y0 + (k % 3) * 7, vx=1.6, vy=0.0, f=k))
       self.tag_bind("bird", "<Button-1>", self.scare)

   def scare(self, _e=None):
       for b in self.birds:
           b["vx"] = 3.8
           b["vy"] = -1.2
       self.jiji_say("*ears flatten* Shoo, noisy birds!")

   def star_click(self, e):
       self.spark(e.x, e.y, 7)
       self.wish()

   def wish(self):
       self.gain("wish", "Wish", "#4cc9f0")
       self.spark(self.W * 0.5, 50, 8)
       self.jiji_say("*twitches whiskers* Wish granted! Don't waste it.")

   def cloud_click(self, idx):
       c = self.clouds[idx]
       for _ in range(14):
           self.drop(c["x"] + random.randint(-22, 22), c["y"] + 8)
       self.jiji_say("Pitter-patter! Care for a shower?")

   def bakery_click(self, _e=None):
       self.gain("bread", "Bread", "#d08c3c")
       self.smoke(*self.chimney)
       self.marites_say("Welcome to my bakery, sis! Let's cook!", ms=3500)
       self.open_bakery()

   def window_click(self, _e=None):
       self.smoke(*self.chimney)
       self.jiji_say("Warm oven glowing inside... Aling Marites is baking!")
       self.open_bakery()

   def egg_pop(self):
       audio.sfx("egg")
       self.gain("egg", "Egg", "#ff9ecb")
       self.burst(*self.egg_xy)
       self.jiji_say("*tilts head* Spotted egg! Wonder what's inside?")

   def firefly_click(self, _e=None):
       audio.sfx("firefly")
       self.gain("fly", "Firefly", "#d9ed3a")
       self.jiji_say("Glow! Little night lanterns.")

   def flower_click(self, head, x, y):
       self.itemconfig(head, fill=random.choice(FLOWER_COLORS))
       self.butterfly(x, y)
       self.spark(x, y, 4)

   def paws(self):
       for _ in range(5):
           self.paw(random.randint(40, max(80, self.W - 40)),
                    random.randint(int(self.H * 0.34), max(int(self.H * 0.44), self.H - 22)))
       self.jiji_say("*taps paw* Meow!")

   def rain_all(self):
       self.rain_active = True
       self.rain_timer = 120
       self.jiji_say("*shakes fur* Rain! Quick, find shelter.")

   def bread_rain(self):
       for _ in range(10):
           self.bread(random.randint(40, max(80, self.W - 40)), 20)
       self.gain("bread", "Bread", "#d08c3c")
       self.jiji_say("Bread rain! Best weather ever.")

   def leaf_storm(self):
       for _ in range(22):
           self.leaves(random.randint(30, max(70, self.W - 30)), 30, 1)
       self.jiji_say("Leaves swirling everywhere!")

   def toggle_magic(self):
       self.magic = not self.magic
       self.burst(self.W * 0.5, self.H * 0.45)
       self.jiji_say("*eyes glint* Sparkles!" if self.magic else "Calm meadow again.")

   def trigger_word(self, word):
       w = word.lower()
       if w in self.words:
           self.words[w]()
           return True
       return False

   def tick(self):
      """Runs every frame. One bad frame must never freeze the whole garden.
      Drift-compensated: the next frame is scheduled against a fixed 25 ms grid (not 'after 25 ms of work'),
      and self.dt tells moving things how many nominal frames really passed, so speed stays constant."""
      now = time.perf_counter()
      last = getattr(self, "_tick_last", None)
      self.dt = 1.0 if last is None else max(0.5, min(3.0, (now - last) / 0.025))
      self._tick_last = now
      try:
         self._tick_body()
      except Exception:
         self._tick_errors += 1
         if self._tick_errors <= 3:
            import traceback
            traceback.print_exc()
      nxt = getattr(self, "_tick_next", now) + 0.025
      if nxt < time.perf_counter() - 0.1:      # fell far behind (window drag, busy machine): resync, don't spiral
         nxt = time.perf_counter()
      self._tick_next = nxt
      delay = max(1, int((nxt - time.perf_counter()) * 1000))
      try:
         self.after(delay, self.tick)
      except tk.TclError:
         pass  # window closed

   def _tick_body(self):
       self.t += 1
       ph = self.phase()
       L = self.daylight(ph)
       if self.t % 4 == 1:
           self.apply_palette(L)
       if self.t % 10 == 3:
           self.update_audio(L)
       self.update_orb(ph)
       self.update_toasts()
       self.update_particles()
       self.update_butterflies()
       while not self.oscar_q.empty():
           self.oscar_say(self.oscar_q.get())
           self.add_xp(5)
       for i, c in enumerate(self.clouds):
           c["x"] += c["v"] * self.dt
           if c["x"] > self.W + 40:
               self.move(f"cloud{i}", -(self.W + 80), 0)
               c["x"] = -40
           else:
               self.move(f"cloud{i}", c["v"] * self.dt, 0)
       self.boat_x += self.boat_dir * 0.30
       pond_center = int(self.W * (0.76 if self.is_phone() else 0.74))
       if abs(self.boat_x - pond_center) > 26:
           self.boat_dir *= -1
       self.move("boat", self.boat_dir * 0.30, 0)
       for i, tr in enumerate(self.trees):
           tr["ph"] += 0.04
           noff = math.sin(tr["ph"]) * 1.2
           self.move(f"canopy{i}", noff - tr["off"], 0)
           tr["off"] = noff
       sw = math.sin(self.t * 0.08) * 12 + self.flick_val("jiji")
       cjy = self.cj.get("jiji", 0.0) + self.jiji_off
       self.coords(self.tail,
                   self.jx - 12, self.jy - 4 + cjy,
                   self.jx - 28 + sw * 0.4, self.jy - 14 + cjy,
                   self.jx - 32 + sw, self.jy - 30 + cjy)
       if self.jump > 0:
           self.jump -= 1
           dy = -2.0 if self.jump > 7 else 2.0
           self.jiji_off += dy
           self.move("jiji", 0, dy)
       elif abs(self.jiji_off) > 0.1:
           self.move("jiji", 0, -self.jiji_off)
           self.jiji_off = 0.0
       if self.lily_hop > 0:
           self.lily_hop -= 1
           dy = -1.5 if self.lily_hop > 5 else 1.5
           self.lily_off += dy
           self.move("lily", 0, dy)
       elif abs(self.lily_off) > 0.1:
           self.move("lily", 0, -self.lily_off)
           self.lily_off = 0.0
       if L < 0.5:
           for f in self.flies:
               f["vx"] = max(-1.0, min(1.0, f["vx"] + random.uniform(-0.16, 0.16)))
               f["vy"] = max(-0.8, min(0.8, f["vy"] + random.uniform(-0.16, 0.16)))
               f["x"] += f["vx"]
               f["y"] += f["vy"]
               self.move(f["id"], f["vx"], f["vy"])
       if self.t % 420 == 120 and not self.birds:
           self.flock()
       for b in list(self.birds):
           b["x"] += b["vx"]
           b["y"] += b["vy"] + math.sin(self.t * 0.12 + b["f"]) * 0.4
           flap = math.sin(self.t * 0.25 + b["f"]) * 4
           x, y = b["x"], b["y"]
           self.coords(b["id"], x - 6, y - flap, x, y, x + 6, y - flap)
           if b["x"] > self.W + 30 or b["y"] < -20:
               self.delete(b["id"])
               self.birds.remove(b)
       if self.witch_x is not None:
           vx = 1.65
           dy = math.sin(self.t * 0.1) * 0.55
           vx, dy = self.witch_trick_step(vx, dy)
           self.witch_x += vx
           self.witch_y += dy
           self.move("witch", vx, dy)
           if self.t % 7 == 0:
               self.spark(self.witch_x - 28, self.witch_y + 6, 1, 0.6)
           if self.witch_x > self.W + 70:
               self.delete("witch")
               self.delete("witch_fx")
               self.witch_x = None
       elif self.t % 300 == 100:
           self.send_witch()
       if self.t % 45 == 0:
           self.smoke(*self.chimney)
       if self.rain_active:
           for _ in range(4):
               self.drop(random.randint(16, max(32, self.W - 16)), int(self.H * 0.20))
           self.rain_timer -= 1
           if self.rain_timer <= 0:
               self.rain_active = False
       if self.magic and self.t % 8 == 0:
           self.spark(random.randint(30, max(60, self.W - 30)),
                      random.randint(int(self.H * 0.28), max(int(self.H * 0.36), self.H - 25)), 2, 1.4)
       self.update_oscar_idle()
       self.ambient(L)
       self.update_extras(L)
       self.update_play(L)
       self.update_shop(L)
