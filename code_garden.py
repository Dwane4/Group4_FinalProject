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
    "boss": {},           # crashed, hero, level, stars{}, defeated, perfect, skipped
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
     lambda d: d["counts"].get("bread", 0) >= 10, lambda d: (d["counts"].get("bread", 0), 10)),
    ("wish_10", "#4cc9f0", "Wishful Thinker", "Collect 10 wishes.", 20,
     lambda d: d["counts"].get("wish", 0) >= 10, lambda d: (d["counts"].get("wish", 0), 10)),
    ("fly_10", "#d9ed3a", "Lantern Keeper", "Catch 10 fireflies.", 20,
     lambda d: d["counts"].get("fly", 0) >= 10, lambda d: (d["counts"].get("fly", 0), 10)),
    ("egg_10", "#ff9ecb", "Egg Hunter", "Pop 10 eggs.", 20,
     lambda d: d["counts"].get("egg", 0) >= 10, lambda d: (d["counts"].get("egg", 0), 10)),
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
            "jiji": [self._h_groom, self._h_nap, self._h_yawn, self._h_code, self._h_butterfly],
            "lily": [self._h_groom, self._h_nap, self._h_dance, self._h_flower],
            "oscar": [self._h_coins, self._h_polish, self._h_whistle],
            "marites": [self._h_phone, self._h_tea, self._h_fan],
        }[who]
        fn = random.choice(choices)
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
        self.hob_next[who] = self.t + random.randint(220, 520)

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
        outlined(self, mx, my + 16, "Marites", 8, "#ff9ecb", anchor="center", tags=T, thick=1)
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
from boss_game import HEROES, HERO_ORDER, KINDS, roll_kind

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
        outlined(self, ex, ey + 42, "Elleir", 8, "#b6ff6a", anchor="center", tags=T, thick=1)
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
        audio.sfx("rumble", 0.6)
        S = []
        at = lambda tick, fn: S.append((tick, fn))
        at(0, lambda: (self._cat_say("oscar", "Huh? What's that rumbling in the sky?", 3500), self._dim(0.2, "#1a0000")))
        at(8, lambda: self._title("UNIDENTIFIED OBJECT", "Something is falling from the sky...", "#ff6b6b", 120))
        at(20, lambda: self._spawn_ship())
        at(60, lambda: self._dim(0.33, "#2a0000"))
        at(70, lambda: self._cat_say("jiji", "What is THAT?! A spaceship?!", 3000))
        at(105, lambda: self._cat_say("lily", "It's coming right at us!!", 3000))
        at(138, lambda: self._cat_say("oscar", "EVERYBODY DUCK!", 2500))
        at(168, self._do_meltdown)                       # hidden behind the white-out
        at(182, lambda: (self._blind(0.0, 0.011), self._dim(0.0)))   # long, soft fade back to the new world
        at(275, lambda: self._title("ELLEIR", "Overlord of Planet Zorg  -  " + info["name"] + " radiation", rad_color(kind), 150))
        at(255, lambda: audio.sfx("alien_laugh"))
        at(260, lambda: self.elleir_say(
            f"Ahahaha! I am Elleir of Planet Zorg. This garden is MINE now. Radiation: {info['name'].upper()}!", 6500))
        at(380, lambda: self._cat_say("jiji", "An ALIEN?! He was an alien the whole time?!", 5000))
        at(480, lambda: self._cat_say("lily", "The trees... they turned into glowing crystals!", 5000))
        at(580, lambda: self._cat_say("marites", "Sis, this is NOT gossip. This is an INVASION!", 5000))
        at(680, lambda: self._cat_say("oscar", "He rules by machines. Only clever code can stop him!", 5200))
        at(790, lambda: self._cat_say("alice", "Then we need power. Everyone, transform with me!", 4500))
        at(880, lambda: self._dim(0.3, "#000014"))
        for n, who in enumerate(HERO_ORDER):
            at(900 + n * 80, lambda w=who: self._morph(w))
        at(1320, lambda: self._dim(0.0))
        at(1330, lambda: self.elleir_say("Hero cats?! Cute. Come to my Reactor Office, if you dare!", 6000))
        at(1400, lambda: (self._crash_done(), self._bars(False)))
        self._begin_script(S)

    def _leave_script(self):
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
            at(560 + n * 70, lambda w=who: self._morph(w))
        at(930, lambda: self._dim(0.0))
        at(960, lambda: self.elleir_say("...Wait. Those cats are SUPER-POWERED. That was not in my plan.", 5000))
        at(1080, lambda: self.elleir_say("Nope. Nope nope nope. I'm leaving!", 3000))
        at(1160, lambda: setattr(self, "ell_fly", 60))
        at(1240, lambda: self._cat_say("jiji", "Ha! He ran away! Nobody beats the Rangers!", 5000))
        at(1300, lambda: self._cat_say("marites", "Sis, I'm telling EVERYONE about this!", 4500))
        at(1430, lambda: (self._leave_done(), self._bars(False)))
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
        W, H = self.W, self.H
        x0, y0 = W * 0.98, -70.0
        x1, y1 = W * 0.56, H * 0.60
        steps = 125
        self.ship = dict(x=x0, y=y0, vx=(x1 - x0) / steps, vy=(y1 - y0) / steps, n=steps, steps=steps, on_land=on_land, landed=False)
        x, y = x0, y0
        T = ("ship",)
        self.create_polygon(x + 30, y - 6, x + 150, y - 100, x + 80, y - 12, x + 140, y - 30, x + 50, y + 8,
                            fill="#ff6a00", outline="", tags=T)
        self.create_polygon(x + 30, y - 4, x + 100, y - 60, x + 60, y - 6, x + 40, y + 4,
                            fill="#ffe066", outline="", tags=T)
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

    def _morph(self, who):
        audio.sfx("morph")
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
        self._spot(who, col, 64)
        self._jump_pose(who)
        self._title(h["role"].upper(), f"{h['name'] if 'name' in h else who.title()}  -  {h['power']}", col, 70)
        self._blind_pulse(col)
        cx, cy = self._cat_pos(who)
        cy += 40
        self.morph_fx.append(dict(x=cx, y=cy, col=col, age=0))
        tag = f"morphtxt_{who}"
        outlined(self, cx, cy - 92, "MORPH!", 14, col, anchor="center", tags=(tag,), thick=2)
        self.after(1100, lambda: self.delete(tag))
        # ability label stays under the cat for a few seconds
        atag = f"ability_{who}"
        self.delete(atag)
        lx, ly = cx, cy + 62
        self.create_polygon(lx - 62, ly - 11, lx + 62, ly - 11, lx + 68, ly + 11, lx - 68, ly + 11, fill=col,
                            outline=OUT, width=2, tags=(atag,))
        self.create_text(lx, ly - 1, text=h["power"].upper(), fill="white", font=(_fn.UI_FONT, 8, "bold"), tags=(atag,))
        self.create_text(lx, ly + 22, text=h["role"], fill=col, font=(_fn.UI_FONT, 8, "bold"), tags=(atag,))
        self.after(7000, lambda: self.delete(atag))
        self.spark(cx, cy - 20, 14, 2.5)
        self._cat_say(who, f"{h['sym']} {h['catch']}", 2600, bg=mix("#ffffff", col, 0.3))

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
        self.show_banner("Boss Battle unlocked!", "Press 'BOSS BATTLE' in the code panel to fight Elleir.",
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
                self.shake = max(self.shake, 26)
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


# ====================================================================================================
# ===== SECTION: place.py
# ====================================================================================================
import time
"""place.py - the meadow scene: sky, orb, field, HUD, particles, butterflies, tick loop."""


class GardenField(HobbyMixin, ElleirMixin, ExtrasMixin, CharactersMixin, tk.Canvas):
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
           rrect(self, x1, row_y, x, row_y + 26, 10, fill="#1f3a2a", outline=OUT, width=3, tags=H)
           rrect(self, x1 + 3, row_y + 3, x - 3, row_y + 23, 8, fill="", outline=GOLD, width=1, tags=H)
           self.create_oval(x1 + 6, row_y + 5, x1 + 22, row_y + 21, fill=col, outline=OUT, width=2, tags=H)
           self.create_oval(x1 + 9, row_y + 8, x1 + 14, row_y + 12, fill="white", outline="", tags=H)
           outlined(self, x - 8, row_y + 13, str(self.counts[key]), 10, "white",
                    anchor="e", tags=("hud", f"hud_{key}"), thick=1)
           x = x1 - gap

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
       self.counts[key] += 1
       self.toast(color, f"+1 {label}")
       self.add_xp(10)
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
       self.jiji_say("*sniffs air* Fresh bread from the bakery!")

   def window_click(self, _e=None):
       self.smoke(*self.chimney)
       self.jiji_say("Warm oven glowing inside...")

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
           self.witch_x += vx
           self.witch_y += dy
           self.move("witch", vx, dy)
           if self.t % 7 == 0:
               self.spark(self.witch_x - 28, self.witch_y + 6, 1, 0.6)
           if self.witch_x > self.W + 70:
               self.delete("witch")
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
