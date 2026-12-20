"""sandbox_game.py - the Sandbox game (Alice's brew pot) + shared theme/helpers/lesson data.

This file is the merged version of: lessons.py, function.py.
The code of each original file is kept in its own section below, in dependency order.
"""


# ====================================================================================================
# ===== SECTION: lessons.py
# ====================================================================================================
"""lessons.py - extra lesson categories (pure data, no imports so function.py can load it).

Every code line must run inside the garden sandbox on ONE line (statements joined by ';').
"""

EXTRA_LESSONS = {
    "Math & Operators": {
        "Operators": [
            ("Simple", "Floor & Remainder", "print(17 // 5, 17 % 5)",
             "// divides and drops the decimals (17 // 5 = 3). % gives what is left over (17 % 5 = 2)."),
            ("Average", "Power Up", "base = 3; print(base ** 2, base ** 3)",
             "** raises a number to a power: 3 ** 2 is 3 x 3 = 9 and 3 ** 3 is 3 x 3 x 3 = 27."),
            ("Complex", "Stacks of Coins", "coins = 47; print(coins // 10, 'stacks and', coins % 10, 'left')",
             "Floor division counts the full stacks of ten (4) and the remainder shows the coins left over (7)."),
        ],
        "Handy Functions": [
            ("Simple", "Absolute Value", "print(abs(-12))",
             "abs() throws away the minus sign, so -12 becomes 12."),
            ("Average", "Round It", "print(round(3.14159, 2), round(9.6))",
             "round(x, 2) keeps two decimals (3.14). round(x) with no second number gives the nearest whole number (10)."),
            ("Complex", "Min Max Sum", "scores = [7, 3, 9, 4]; print(min(scores), max(scores), sum(scores))",
             "min() finds the smallest (3), max() the biggest (9) and sum() adds everything up (23)."),
        ],
    },
    "Loops": {
        "For Loops": [
            ("Simple", "Meow Counter", "for i in range(3): print('Meow', i)",
             "range(3) hands out 0, 1, 2. The loop runs the print once for each number."),
            ("Average", "Greet the Cats", "for pet in ['Jiji', 'Lily', 'Oscar']: print('Hi', pet)",
             "A for loop can walk through the items of a list. pet holds the current item each time round."),
            ("Complex", "Sum of Squares", "print(sum(n * n for n in range(1, 5)))",
             "For each n from 1 to 4 the loop makes n * n (1, 4, 9, 16) and sum() adds them: 30."),
        ],
        "Quick Lists": [
            ("Simple", "Double Each", "print([n * 2 for n in range(5)])",
             "A list comprehension builds a whole list in one line: every n from 0 to 4 is doubled."),
            ("Average", "Only Evens", "print([n for n in range(10) if n % 2 == 0])",
             "Adding if at the end keeps only the items that pass the test. Here: the even numbers."),
            ("Complex", "Shout the Names", "pets = ['jiji', 'lily', 'oscar']; print([p.upper() for p in pets])",
             "The comprehension calls .upper() on every name in pets and collects the results in a new list."),
        ],
    },
    "Dicts & Sets": {
        "Dictionaries": [
            ("Simple", "Look It Up", "pet = {'name': 'Jiji', 'mood': 'snarky'}; print(pet['name'])",
             "A dictionary stores key: value pairs. pet['name'] looks up the value that belongs to the key 'name'."),
            ("Average", "Add a Key", "stock = {'bread': 3}; stock['egg'] = 5; print(stock)",
             "Assigning to a new key adds it to the dictionary. Assigning to an old key replaces its value."),
            ("Complex", "Safe Get", "stock = {'bread': 3}; print(stock.get('egg', 0), len(stock))",
             ".get(key, default) returns the default instead of crashing when the key is missing. len() counts the keys."),
        ],
        "Sets & Tuples": [
            ("Simple", "No Duplicates", "print(sorted(set([3, 1, 3, 2, 1])))",
             "A set keeps only one copy of each value. sorted() then lists them in order: [1, 2, 3]."),
            ("Average", "Tuple Unpack", "spot = (3, 7); x, y = spot; print('x =', x, 'y =', y)",
             "A tuple is a fixed group of values. Unpacking copies each one into its own variable."),
            ("Complex", "Shared Items", "a = {'bread', 'egg', 'leaf'}; b = {'egg', 'leaf', 'herb'}; print(sorted(a & b))",
             "& keeps only what both sets share: 'egg' and 'leaf'."),
        ],
    },
    "Functions": {
        "Tiny Functions": [
            ("Simple", "Lambda Double", "double = lambda n: n * 2; print(double(21))",
             "lambda makes a tiny function in one line. double takes n and gives back n * 2."),
            ("Average", "Two Inputs", "add = lambda a, b: a + b; print(add(4, 9))",
             "A function can take several inputs. add receives 4 and 9 and returns their sum."),
            ("Complex", "Pick a Greeting", "greet = lambda name, loud=False: name.upper() + '!' if loud else name; print(greet('jiji', True), greet('lily'))",
             "loud=False is a default value. When it is True the function shouts; otherwise it just returns the name."),
        ],
        "Built-in Helpers": [
            ("Simple", "Sorted", "print(sorted([5, 2, 9, 1]))",
             "sorted() gives back a new list in order and leaves the original alone."),
            ("Average", "Zip Pairs", "names = ['Jiji', 'Lily']; ages = [3, 2]; print(list(zip(names, ages)))",
             "zip() pairs up items from two lists, like closing a zipper. list() turns the pairs into a list."),
            ("Complex", "Count From One", "bag = ['bread', 'egg']; print(list(enumerate(bag, 1)))",
             "enumerate() numbers the items for you. The 1 tells it to start counting at 1 instead of 0."),
        ],
    },
}

EXTRA_WORD_HELP = {
    "range": "Makes a run of numbers: range(3) gives 0, 1, 2.",
    "for": "Starts a loop that repeats the indented/following code for each item.",
    "in": "Checks membership, or says which collection a for loop walks through.",
    "sum": "Adds up all the numbers in a list or range.",
    "abs": "Absolute value: removes the minus sign.",
    "round": "Rounds a number to the nearest whole number, or to a number of decimals.",
    "max": "Returns the biggest value.",
    "min": "Returns the smallest value.",
    "scores": "Variable holding a list of scores.",
    "coins": "Variable holding a number of coins.",
    "base": "Variable holding the number that gets raised to a power.",
    "pets": "List of pet names.",
    "pet": "A single pet (a name, or a dictionary describing it).",
    "stock": "Dictionary of how many of each item is in stock.",
    "get": "Dictionary method: looks up a key and returns a default if it is missing.",
    "set": "Builds a collection with no duplicate values.",
    "sorted": "Returns a new list with the items in order.",
    "list": "Turns something (like a zip or a range) into a list.",
    "zip": "Pairs up items from two or more lists.",
    "enumerate": "Pairs each item with its position number.",
    "lambda": "Builds a tiny nameless function in one line.",
    "double": "A little function that doubles a number.",
    "add": "A little function that adds two numbers.",
    "greet": "A little function that builds a greeting.",
    "loud": "Option that makes the greeting shout.",
    "name": "Variable (or dictionary key) holding a name.",
    "names": "List of names.",
    "ages": "List of ages.",
    "spot": "A tuple holding a position, like (3, 7).",
    "x": "Variable holding a value (often a horizontal position).",
    "y": "Variable holding a value (often a vertical position).",
    "n": "Variable holding a number, often a counter in a loop.",
    "i": "Variable holding the current loop number.",
    "p": "Variable holding the current pet in a loop.",
    "mood": "Dictionary key describing how someone feels.",
    "snarky": "Sassy. Jiji's main personality trait.",
    "oscar": "Warm traveling merchant cat with a supply cart who answers questions using your API key.",
    "marites": "The garden gossip who runs the quiz outside the bakery.",
}


# ====================================================================================================
# ===== SECTION: function.py
# ====================================================================================================
"""function.py - imports, theme, lesson data, helpers, Alice brew sandbox, code reviewer."""
import ast
import builtins
import datetime
import io
import json
import math
import os
import queue
import random
import re
import sys
import threading
import warnings
import time
import tkinter as tk
class _LazyAudio:
    """audio lives in code_garden.py; looked up on first use so the two files do not import each other at load time."""
    def __getattr__(self, n):
        import code_garden
        return getattr(code_garden.audio, n)


audio = _LazyAudio()
import tkinter.font as tkfont
import tkinter.simpledialog as simpledialog
import urllib.error
import urllib.parse
import urllib.request
from contextlib import redirect_stdout, redirect_stderr

try:
   from google import genai as _genai_mod
   from google.genai import types as _genai_types
except Exception:
   _genai_mod = None
   _genai_types = None

# ---------------------------------------------------------------- THEME ----
BG = "#1f3526"
PANEL = "#284430"
PANEL_DARK = "#17271c"
PANEL_CARD = "#213928"
CREAM = "#fff8e1"
OUT = "#24160e"
GOLD = "#ffd166"
MINT = "#95d5b2"
ACCENT = "#ef476f"
SKY_ACCENT = "#72efdd"
WITCH_BG = "#241736"
WITCH_PANEL = "#34214d"
UI_FONT = "Comic Sans MS"

# Game-menu style reviewer colors
WOOD = "#8a5a3c"        # panel frame
WOOD_DARK = "#6b4229"   # tab bar
PARCH = "#f3d9a4"       # list background
ROW = "#b8935f"         # row
ROW_SEL = "#d9b36f"     # selected row
ROW_EDGE = "#5e4a33"
ROW_TEXT = "#fff04d"
TAB_OFF = "#9a7650"
TAB_ON = "#ffb35c"

CYCLE_SECONDS = 300.0
NIGHT = dict(
   sky="#101d3f",
   hill="#132e26",
   meadow="#183d2d",
   meadow_alt="#204d39",
   path="#694d34",
   path_edge="#3d2a19",
   tree="#143324",
   tree_hi="#23543c",
   cloud="#384975",
   water="#16365c",
   wave="#37699e",
   sail="#e8e1c9",
   win_glow="#ffbe0b",
)
DAY = dict(
   sky="#69c5ff",
   hill="#4ea854",
   meadow="#63bf44",
   meadow_alt="#4fa834",
   path="#e7be89",
   path_edge="#bf8e54",
   tree="#2a864a",
   tree_hi="#4cb364",
   cloud="#ffffff",
   water="#3595e6",
   wave="#b8e4ff",
   sail="#ffffff",
   win_glow="#ffe8a3",
)
PAL_TAGS = list(NIGHT.keys())
FLOWER_COLORS = ["#ff8fab", "#ffd166", "#cdb4db", "#ffffff", "#ff6b6b", "#a2d2ff", "#ffbe0b"]
SPARK_COLORS = ["#fff3b0", "#ffd166", "#ff8fab", "#95d5b2", "#a2d2ff", "#ffffff"]
KONAMI = ["Up", "Up", "Down", "Down", "Left", "Right", "Left", "Right", "b", "a"]

# Structured strictly as:
# CATEGORY -> SUB-CATEGORY -> list of (level, title, code, plain_explanation)
CURRICULUM = {
   "Print & Output": {
       "Basic Print": [
           (
               "Simple",
               "Hello World",
               "print('Hello, Jiji!')",
               "print() takes whatever is inside the parentheses and displays it as output. Single quotes mark text (a string)."
           ),
           (
               "Average",
               "Multiple Items",
               "print('Jiji', 'and', 'Lily', 'play')",
               "Passing several comma-separated values to print() prints them in order with a single space between each item."
           ),
           (
               "Complex",
               "Custom Separator",
               "print('Sun', 'Moon', 'Stars', sep=' * ')",
               "The sep= argument changes what sits between printed items from a space to a custom joiner like ' * '."
           ),
       ],
       "Math Output": [
           (
               "Simple",
               "Addition",
               "print(12 + 8)",
               "Python calculates 12 + 8 first to get 20, then print() outputs the number 20."
           ),
           (
               "Average",
               "Labeled Math",
               "print('Total petals:', 6 + 9 + 5)",
               "You can print a text label alongside a math calculation so the output clearly explains what the number means."
           ),
           (
               "Complex",
               "Order of Operations",
               "print('Brew batch:', (4 + 2) * 3 - 5)",
               "Parentheses run first (4 + 2 = 6), then multiplication (6 * 3 = 18), and subtraction last (18 - 5 = 13)."
           ),
       ],
   },
   "Variables": {
       "Saving Values": [
           (
               "Simple",
               "Save Cat Name",
               "cat = 'Jiji'; print(cat)",
               "The = sign stores 'Jiji' inside a named box called cat. Calling print(cat) reads out what is stored inside."
           ),
           (
               "Average",
               "Two Variables",
               "cat = 'Lily'; loaves = 3; print(cat, 'has', loaves)",
               "Variables keep different values separate so you can combine them cleanly in one print() call."
           ),
           (
               "Complex",
               "Swap Values",
               "a = 'Bread'; b = 'Egg'; a, b = b, a; print(a, 'and', b)",
               "Python can swap two variables in one line (a, b = b, a) without losing either value."
           ),
       ],
       "Updating Counts": [
           (
               "Simple",
               "Add Bread",
               "bread = 2; bread = bread + 1; print(bread)",
               "Start bread at 2, add 1 to it, save the new total (3) back into bread, and print it."
           ),
           (
               "Average",
               "Plus-Equals",
               "xp = 25; xp += 15; print('XP:', xp)",
               "xp += 15 is a clean shortcut for xp = xp + 15. It increases xp by 15 to reach 40."
           ),
           (
               "Complex",
               "Combo Streak",
               "streak = 2; streak *= 2; streak += 1; print('Streak:', streak)",
               "Doubles the streak (2 * 2 = 4) and adds a bonus 1 to get 5, showing how step-by-step updates build up."
           ),
       ],
   },
   "Text (Strings)": {
       "Case & Length": [
           (
               "Simple",
               "Uppercase",
               "print('meow'.upper())",
               ".upper() turns every letter in the string into CAPITAL letters before print() shows it."
           ),
           (
               "Average",
               "Lowercase & Length",
               "word = 'GARDEN'; print(word.lower(), len(word))",
               ".lower() makes the text lowercase, while len(word) counts how many characters are in 'GARDEN' (6)."
           ),
           (
               "Complex",
               "Clean & Title",
               "raw = '  witch brew pot  '; print(raw.strip().title())",
               ".strip() removes extra spaces at the start and end, and .title() capitalizes the first letter of each word."
           ),
       ],
       "Joining & Repeating": [
           (
               "Simple",
               "Repeat Sound",
               "print('purr ' * 3)",
               "Multiplying a string by a number repeats the text that many times in a row."
           ),
           (
               "Average",
               "Join Words",
               "print('Star' + 'light' + '!')",
               "The + operator glues strings together directly into one combined string."
           ),
           (
               "Complex",
               "Formatted Line",
               "item = 'Potion'; qty = 2; print(f'{qty}x {item} ready')",
               "An f-string lets you drop variables directly inside {curly braces} inside a template string."
           ),
       ],
   },
   "Logic & Lists": {
       "Conditions": [
           (
               "Simple",
               "Moisture Check",
               "water = 80; print('Happy' if water >= 50 else 'Thirsty')",
               "Because water (80) is at least 50, the condition is true and it prints 'Happy'."
           ),
           (
               "Average",
               "Night Mode Check",
               "stars = 12; print('Night Sky' if stars > 5 else 'Daylight')",
               "Compares stars (12) against 5 using >. Since 12 > 5 is true, it picks 'Night Sky'."
           ),
           (
               "Complex",
               "Tier Rating",
               "pts = 92; print('Master' if pts >= 90 else ('Good' if pts >= 70 else 'Starter'))",
               "A chained conditional picks 'Master' for 90+, 'Good' for 70-89, or 'Starter' below 70."
           ),
       ],
       "Lists": [
           (
               "Simple",
               "First Item",
               "bag = ['bread', 'egg', 'leaf']; print(bag[0])",
               "A list holds multiple items in square brackets. Counting starts at 0, so bag[0] is the first item ('bread')."
           ),
           (
               "Average",
               "Last Item & Size",
               "bag = ['bread', 'egg', 'leaf']; print(bag[-1], len(bag))",
               "Index -1 grabs the last item ('leaf'), and len(bag) tells you there are 3 items in the list."
           ),
           (
               "Complex",
               "Slice & Join",
               "items = ['herb', 'dew', 'spark', 'moss']; print(', '.join(items[1:3]))",
               "items[1:3] slices items at index 1 and 2 ('dew', 'spark'), and ', '.join(...) turns them into one comma-separated line."
           ),
       ],
   },
}

CURRICULUM.update(EXTRA_LESSONS)

WITCH_POTIONS = [
   ("Spark Fizz", "print('Fizzle * Sparkle!')"),
   ("Moon Math", "print('Brew power:', 7 * 6 + 8)"),
   ("Cat Name", "pet = 'Jiji'; print(pet.upper() + '!')"),
   ("Herb Count", "herbs = ['mint', 'fern', 'star']; print(len(herbs), herbs[-1])"),
   ("Mood Check", "mana = 85; print('Overflowing!' if mana >= 80 else 'Simmering')"),
   ("Cat Parade", "for cat in ['Jiji', 'Lily', 'Oscar']: print(cat.upper())"),
   ("Square Dance", "print([n * n for n in range(1, 6)])"),
   ("Bakery Stock", "stock = {'bread': 4, 'egg': 2}; print(sum(stock.values()))"),
   ("Wish Maker", "wishes = ['moon', 'star', 'cake']; print(', '.join(wishes))"),
]

CART_TOPICS = [
   ("Syntax Scroll", "print / syntax", "Tap to ask Oscar how Python reads syntax and statements."),
   ("Variable Flask", "variables / =", "Tap to ask Oscar how variables store and update values."),
   ("String Prism", "strings / text", "Tap to ask Oscar how text, quotes, and methods work."),
   ("Logic Compass", "if / else / loops", "Tap to ask Oscar how conditions and loops make choices."),
   ("List Satchel", "lists / indexing", "Tap to ask Oscar how lists, indexes, and slices work."),
]

WORD_HELP = {
   "print": "Function that sends output to the screen or speech bubble.",
   "hello": "Friendly greeting text.",
   "jiji": "Snarky, loyal black cat companion who reads out code results.",
   "lily": "Gentle, observant white cat companion who displays code lines.",
   "oscar": "Warm traveling merchant cat with a supply cart who answers questions using your API key.",
   "alice": "Witch cat who brews Python code in her cauldron.",
   "witch": "Alice, the flying brewer who mixes code potions.",
   "play": "Action word inside the text.",
   "sun": "Daytime orb in the sky.",
   "moon": "Nighttime orb in the sky.",
   "stars": "Twinkling lights visible at night.",
   "sep": "Parameter in print() that sets what separates printed values.",
   "total": "Label text describing a sum.",
   "petals": "Flower parts mentioned in the example.",
   "brew": "Magical mixing action in Alice's pot.",
   "batch": "A single round of ingredients or code.",
   "cat": "Variable holding a cat's name.",
   "loaves": "Variable holding a count of bread loaves.",
   "has": "Connecting word in the printed sentence.",
   "bread": "Baked loaf item.",
   "egg": "Spotted egg item.",
   "and": "Joining word.",
   "xp": "Variable holding experience points.",
   "streak": "Variable tracking a row of wins or actions.",
   "meow": "Cat sound text.",
   "upper": "Method that converts text to UPPERCASE.",
   "word": "Variable holding a text word.",
   "lower": "Method that converts text to lowercase.",
   "len": "Function returning the length (count of characters or list items).",
   "garden": "The open meadow scene.",
   "raw": "Variable storing unformatted text.",
   "pot": "Cauldron where code is stirred.",
   "strip": "Method that trims spaces from ends of a string.",
   "title": "Method that capitalizes each word.",
   "purr": "Soft cat sound.",
   "starlight": "Combined word from star + light.",
   "item": "Variable naming a single thing.",
   "qty": "Short for quantity; variable holding a count.",
   "ready": "Status word.",
   "water": "Variable holding moisture level.",
   "happy": "Result when moisture is high enough.",
   "thirsty": "Result when moisture is low.",
   "night": "Nighttime state.",
   "sky": "Upper part of the scene.",
   "daylight": "Daytime state.",
   "pts": "Short for points; variable holding a score.",
   "master": "Top rank label.",
   "good": "Middle rank label.",
   "starter": "Beginner rank label.",
   "bag": "List storing items.",
   "leaf": "Tree leaf item.",
   "items": "List storing multiple entries.",
   "join": "String method that combines list items using a separator.",
   "pet": "Variable holding a pet name.",
   "herbs": "List of brewing ingredients.",
   "mana": "Variable holding magic energy.",
   "overflowing": "Result when mana is high.",
   "simmering": "Result when mana is lower.",
   "if": "Starts a choice: runs the first value when the condition is true.",
   "else": "The value used when the condition is false.",
   "a": "Variable holding a value.",
   "b": "Variable holding a value.",
}

# ---------------------------------------------------- OSCAR (GEMINI AI) ----
GEMINI_MODELS = [
   "gemini-3.5-flash-lite",
   "gemini-3.6-flash",
   "gemini-3.5-flash",
   "gemini-3.1-flash-lite",
]
OSCAR_SYSTEM = (
   "You are Oscar, a warm and friendly traveling merchant cat in a cozy meadow who pulls "
   "a wooden supply cart and teaches Python to beginners. Answer the user's question or "
   "explain the tapped Python code in 2 to 3 short, encouraging, easy-to-understand "
   "sentences. You are told which lesson the learner is studying, so tie your answer to it. Never use markdown formatting like asterisks or backticks."
)
API_TIMEOUT_MS = 30000
API_RETRIES = 2

SYMBOL_HELP = {
   "=": "Assignment: stores the value on the right into the name on the left.",
   "==": "Equality check: True when both sides are the same.",
   "!=": "Not-equal check: True when the sides are different.",
   "+=": "Add-and-save: adds the right value to the variable.",
   "-=": "Subtract-and-save: subtracts the right value from the variable.",
   "*=": "Multiply-and-save: multiplies the variable by the right value.",
   "/=": "Divide-and-save: divides the variable by the right value.",
   ">=": "Greater-or-equal check.",
   "<=": "Less-or-equal check.",
   ">": "Greater-than check.",
   "<": "Less-than check.",
   "(": "Opens a call or a group. Whatever goes inside is handed to the function.",
   ")": "Closes the parentheses that were opened earlier.",
   "[": "Opens a list, or an index/slice when it follows a name.",
   "]": "Closes the square bracket.",
   "{": "Opens a placeholder inside an f-string.",
   "}": "Closes the f-string placeholder.",
   "'": "Quote mark: text between quotes is a string.",
   '"': "Quote mark: text between quotes is a string.",
   ",": "Comma: separates items or arguments.",
   ";": "Semicolon: ends one statement so another can follow on the same line.",
   ":": "Colon: in a slice (1:3) it means 'from, up to'.",
   "+": "Plus: adds numbers or glues strings together.",
   "-": "Minus: subtracts numbers (or counts from the end in an index).",
   "*": "Star: multiplies numbers or repeats a string.",
   "**": "Double star: raises a number to a power.",
   "/": "Slash: divides numbers.",
   "//": "Double slash: divides and drops the decimal part.",
   ".": "Dot: calls a method that belongs to the thing on its left.",
   "%": "Percent: remainder after dividing.",
}

JIJI_LINES = [
   "*flicks tail* Meow! ...I mean, hello. Try not to break the cauldron.",
   "*perks ears* Pick a category and sub-category, then hit Run!",
   "*stretches* Click Alice anytime to open her brew pot!",
   "*yawns* Tap the sun or moon to flip day and night.",
   "*purrs* Lily shows the code line; I deliver the output like a pro.",
   "*narrows eyes* Tap any symbol in the code and Oscar will explain it!",
]
LILY_LINES = [
   "*blinks softly* Here is the code line we are reading right now.",
   "*tilts head* Watch how each word and symbol builds the line.",
   "*swishes white tail* Notice the order of operations before we run it.",
   "*curls paws* Even one quote or comma changes how Python reads this.",
]
OSCAR_LINES = [
   "Tap any topic item in my cart to ask me about it.",
   "Tap me anytime to enter your API key and ask anything.",
   "Every item in my cart is a topic you can ask about.",
]
WITCH_LINES = [
   "*cackles cheerfully* Toss in a loop or condition - let's see what bubbles up!",
   "*swirls broom* Drag blocks into the tray, edit the white boxes, and stir!",
]

# ------------------------------------------------------------- HELPERS -----
WORD_HELP.update(EXTRA_WORD_HELP)


def pick_font(root):
   global UI_FONT
   try:
       fams = set(tkfont.families(root))
   except Exception:
       fams = set()
   for f in ("Lilita One", "Fredoka One", "Fredoka", "Baloo 2", "Chalkboard SE", "Comic Sans MS", "Trebuchet MS", "Verdana"):
       if f in fams:
           UI_FONT = f
           return

def mix(a, b, t):
   t = max(0.0, min(1.0, t))
   ra = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
   rb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
   return "#%02x%02x%02x" % tuple(int(x + (y - x) * t) for x, y in zip(ra, rb))

def rrect(cv, x1, y1, x2, y2, r=12, **kw):
   pts = [
       x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
       x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
       x1, y2, x1, y2 - r, x1, y1 + r, x1, y1
   ]
   return cv.create_polygon(pts, smooth=True, **kw)

def outlined(cv, x, y, text, size=12, fill="white", out=OUT, anchor="nw", tags=(), thick=2, weight="bold"):
   font = (UI_FONT, size, weight)
   ids = []
   for dx, dy in ((-thick, 0), (thick, 0), (0, -thick), (0, thick), (-thick, -thick), (thick, thick), (-thick, thick), (thick, -thick)):
       ids.append(cv.create_text(x + dx, y + dy, text=text, font=font, fill=out, anchor=anchor, tags=tags))
   ids.append(cv.create_text(x, y, text=text, font=font, fill=fill, anchor=anchor, tags=tags))
   return ids

_SAFE_NAMES = (
   "print len str int float bool min max sum abs round sorted reversed list dict set tuple frozenset "
   "enumerate zip map filter any all divmod pow chr ord repr bin hex oct isinstance type format slice iter next "
   "object super hasattr callable "
   "Exception ValueError TypeError KeyError IndexError NameError ZeroDivisionError AttributeError "
   "ArithmeticError StopIteration RuntimeError AssertionError LookupError "
).split()
_ALLOWED_IMPORTS = {"math", "random", "string", "statistics"}
_MAX_OUT = 4000
_MAX_RANGE = 3000000


class _StepLimit(BaseException):
   """Raised from the trace function when a snippet runs too long."""


class _OutputFull(BaseException):
   pass


class _LimitedOut(io.StringIO):
   def write(self, text):
       room = _MAX_OUT - self.tell()
       if len(text) > room:
           super().write(text[:max(0, room)])
           raise _OutputFull()
       return super().write(text)


def _safe_import(name, globals=None, locals=None, fromlist=(), level=0):
   if level or name.split(".")[0] not in _ALLOWED_IMPORTS:
       raise ImportError(f"'{name}' is not available in the garden sandbox (math and random are)")
   return builtins.__import__(name, globals, locals, fromlist, level)


def _safe_range(*args):
   r = range(*args)
   if len(r) > _MAX_RANGE:
       raise ValueError("that range is too long for the garden")
   return r


def _make_builtins():
   b = {n: getattr(builtins, n) for n in _SAFE_NAMES}
   b["range"] = _safe_range
   b["__import__"] = _safe_import
   b["__build_class__"] = builtins.__build_class__
   b["input"] = lambda prompt="": (print(prompt, end=""), "Jiji")[1]  # the garden always types "Jiji"
   return b


def _check_code(tree):
   """Reject the few things that could hang or escape the little sandbox."""
   for node in ast.walk(tree):
       if isinstance(node, ast.Attribute) and node.attr.startswith("__") and node.attr != "__init__":
           raise ValueError("names with double underscores are off-limits in the garden")
       if isinstance(node, ast.Name) and node.id.startswith("__") and node.id != "__name__":
           raise ValueError("names with double underscores are off-limits in the garden")
       if isinstance(node, ast.ExceptHandler) and (
               node.type is None or (isinstance(node.type, ast.Name) and node.type.id == "BaseException")):
           raise ValueError("name the error you want to catch, like: except ValueError:")
       if isinstance(node, ast.BinOp):
           if isinstance(node.op, ast.Pow) and isinstance(node.right, ast.Constant) \
                   and isinstance(node.right.value, int) and node.right.value > 1000:
               raise ValueError("that power is too big for the garden")
           if isinstance(node.op, ast.Mult):
               for side in (node.left, node.right):
                   if isinstance(side, ast.Constant) and isinstance(side.value, int) and side.value > 1000000:
                       raise ValueError("that repeat count is too big for the garden")


def execute_python_snippet(code_line, seconds=1.5):
   """Runs a Python snippet in a small sandbox and returns (output_text, ok).

   - one shared namespace, so def / lambda / comprehensions can see your variables
   - stops runaway loops after `seconds`, and caps the amount of output
   """
   buf = _LimitedOut()
   env = {"__builtins__": _make_builtins(), "__name__": "garden"}
   start = time.monotonic()
   ticks = [0]

   def local_trace(frame, event, arg):
       ticks[0] += 1
       if ticks[0] % 400 == 0 and time.monotonic() - start > seconds:
           raise _StepLimit()
       return local_trace

   def global_trace(frame, event, arg):
       return local_trace if frame.f_code.co_filename == "<garden>" else None

   try:
       with warnings.catch_warnings():
           warnings.simplefilter("ignore")
           tree = ast.parse(code_line, "<garden>", "exec")
           _check_code(tree)
           code_obj = compile(tree, "<garden>", "exec")
       old_trace = sys.gettrace()
       try:
           with redirect_stdout(buf), redirect_stderr(buf):
               sys.settrace(global_trace)
               exec(code_obj, env)
       finally:
           sys.settrace(old_trace)
       out_txt = buf.getvalue().rstrip("\r\n")
       return (out_txt if out_txt else " "), True
   except _StepLimit:
       return "Timeout: that code ran too long (is there a loop that never ends?)", False
   except _OutputFull:
       return buf.getvalue().rstrip("\r\n") + " ...", True
   except RecursionError:
       return "RecursionError: a function kept calling itself", False
   except Exception as exc:
       msg = re.sub(r"\(<garden>,\s*", "(", str(exc))
       return f"{type(exc).__name__}: {msg}", False


def split_statements(code):
   """Split on ';' but not inside quotes."""
   parts, cur, quote, i = [], [], None, 0
   while i < len(code):
       ch = code[i]
       if quote:
           cur.append(ch)
           if ch == "\\" and i + 1 < len(code):
               cur.append(code[i + 1])
               i += 1
           elif ch == quote:
               quote = None
       elif ch in "'\"":
           quote = ch
           cur.append(ch)
       elif ch == ";":
           parts.append("".join(cur))
           cur = []
       else:
           cur.append(ch)
       i += 1
   parts.append("".join(cur))
   return [p.strip() for p in parts if p.strip()]


# --------------------------------------------------- ALICE BREW SANDBOX ----
END_BLOCK = "⤴ end block"
TEMPLATES = {
   "set":    dict(parts=[(0, "name"), " = ", (1, "value")], defaults=["score", "7"]),
   "change": dict(parts=[(0, "name"), " += ", (1, "amount")], defaults=["score", "1"]),
   "print":  dict(parts=["print(", (0, "what to show"), ")"], defaults=["'Meow!'"]),
   "print2": dict(parts=["print(", (0, "a"), ", ", (1, "b"), ")"], defaults=["'Score:'", "score"]),
   "if":     dict(parts=["if ", (0, "condition"), ":"], defaults=["score > 5"]),
   "elif":   dict(parts=["elif ", (0, "condition"), ":"], defaults=["score > 2"]),
   "else":   dict(parts=["else:"], defaults=[]),
   "end":    dict(parts=[END_BLOCK], defaults=[]),
   "for":    dict(parts=["for ", (0, "i"), " in range(", (1, "times"), "):"], defaults=["i", "3"]),
   "while":  dict(parts=["while ", (0, "condition"), ":"], defaults=["score < 10"]),
   "custom": dict(parts=[(0, "type any code here")], defaults=[""]),
}
BLOCK_GROUPS = [
   ("Var", "#4cc9f0", ["set", "change"]),
   ("Print", "#80ed99", ["print", "print2"]),
   ("If", "#ffb347", ["if", "elif", "else", "end"]),
   ("Loop", "#c77dff", ["for", "while", "end"]),
   ("Type", "#f4a1ff", ["custom"]),
]

def new_block(kind):
   return dict(kind=kind, vals=list(TEMPLATES[kind]["defaults"]))

def block_text(blk):
   out = ""
   for part in TEMPLATES[blk["kind"]]["parts"]:
       out += part if isinstance(part, str) else blk["vals"][part[0]]
   return out

def block_from_text(text):
   t = text.strip()
   if t == END_BLOCK:
       return dict(kind="end", vals=[])
   if t == "else:":
       return dict(kind="else", vals=[])
   m = re.fullmatch(r"print\((.*)\)", t)
   if m and "," not in m.group(1):
       return dict(kind="print", vals=[m.group(1)])
   m = re.fullmatch(r"([A-Za-z_]\w*)\s*=\s*([^=].*)", t)
   if m:
       return dict(kind="set", vals=[m.group(1), m.group(2)])
   m = re.fullmatch(r"([A-Za-z_]\w*)\s*\+=\s*(.+)", t)
   if m:
       return dict(kind="change", vals=[m.group(1), m.group(2)])
   m = re.fullmatch(r"if (.+):", t)
   if m:
       return dict(kind="if", vals=[m.group(1)])
   m = re.fullmatch(r"elif (.+):", t)
   if m:
       return dict(kind="elif", vals=[m.group(1)])
   m = re.fullmatch(r"while (.+):", t)
   if m:
       return dict(kind="while", vals=[m.group(1)])
   m = re.fullmatch(r"for (\w+) in range\((.+)\):", t)
   if m:
       return dict(kind="for", vals=[m.group(1), m.group(2)])
   return dict(kind="custom", vals=[t])

def block_color(text):
   s = text.strip()
   if s == END_BLOCK:
       return "#cfcfe0"
   if re.match(r"(if|elif|else)\b", s):
       return "#ffb347"
   if s.startswith(("for ", "while ")):
       return "#c77dff"
   if s.startswith("print"):
       return "#80ed99"
   return "#4cc9f0"

class WitchBrewWindow(tk.Toplevel):
   """Alice the Witch's block-by-block brewing cauldron with top-view output."""
   ROW_H = 32
   TRAY_TOP = 84
   STEP = 9
   FLIGHT = 22
   STIR = 36
   ZOOM = 26
   MAX_BLOCKS = 12

   def __init__(self, master, initial_code, on_reward=None):
       super().__init__(master)
       self.title("Alice's Code Brew Sandbox")
       self.configure(bg=WITCH_BG)
       self.geometry("980x600")
       self.minsize(720, 480)
       self.on_reward = on_reward
       self.font = tkfont.Font(family="Consolas", size=9, weight="bold")
       self.editor = None
       self.mode = "build"
       self.t = 0
       self.mode_t = 0
       self.tray = []
       self.pal_group = 0
       self.drag = None
       self.mouse = (0, 0)
       self.hits = []
       self.row_pos = []
       self.fly = []
       self.fly_from_tray = False
       self.bubbles = []
       self.out_text = ""
       self.out_ok = True
       self.code_text = ""
       self.stir_phase = 0.0
       self.land_end = 0
       self.stir_end = 0
       self.max_rows = 8
       self.pot_xy = (0, 0)
       self.pot_bbox = (0, 0, 0, 0)
       self.tray_box = (0, 0, 0, 0)
       self.witch_quip = random.choice(WITCH_LINES)
       self.potion_off = 0
       self.canvas = tk.Canvas(self, bg="#191029", highlightthickness=2,
                               highlightbackground=OUT)
       self.canvas.pack(fill="both", expand=True)
       self.canvas.bind("<ButtonPress-1>", self._press)
       self.canvas.bind("<B1-Motion>", self._motion)
       self.canvas.bind("<ButtonRelease-1>", self._release)
       self.canvas.bind("<Button-3>", self._right_click)
       self.canvas.bind("<Button-2>", self._right_click)
       self.canvas.bind("<Control-Button-1>", self._right_click)
       self._set_potion_code(initial_code, auto_brew=False)
       self._animate()

   @staticmethod
   def _levels(blocks):
       level = 0
       out = []
       for t in blocks:
           s = t.strip()
           if s == END_BLOCK:
               level = max(0, level - 1)
               out.append(level)
               continue
           lv = max(0, level - 1) if re.match(r"(else|elif)\b", s) else level
           out.append(lv)
           level = lv + 1 if s.endswith(":") else lv
       return out

   def _assemble(self, blocks):
       lv = self._levels(blocks)
       return "\n".join("    " * l + t for l, t in zip(lv, blocks) if t != END_BLOCK)

   def _texts(self):
       return [block_text(b) for b in self.tray]

   def _set_potion_code(self, code_str, auto_brew=False):
       self._cancel_edit()
       parts = split_statements(code_str)
       self.tray = [block_from_text(p) for p in parts[: self.MAX_BLOCKS]]
       self.mode = "build"
       self.mode_t = 0
       if auto_brew:
           self.brew_code()

   def clear_pot(self):
       self.tray = []
       self.mode = "build"

   def brew_code(self):
       self._start_brew(self._texts(), True)

   def _begin_edit(self, blk, fi, rect):
       self._commit_edit()
       x1, y1, x2, y2 = rect
       ent = tk.Entry(self.canvas, font=("Consolas", 9, "bold"), bg="#fffdf5",
                      fg="#160d24", insertbackground="#160d24", relief="flat",
                      highlightthickness=2, highlightbackground=GOLD,
                      highlightcolor=GOLD)
       ent.insert(0, blk["vals"][fi])
       ent.place(x=x1 + 2, y=y1 + 2, width=max(110, x2 - x1 + 14), height=y2 - y1)
       ent.focus_set()
       ent.select_range(0, "end")
       ent.bind("<Return>", lambda _e: self._commit_edit())
       ent.bind("<Escape>", lambda _e: self._cancel_edit())
       ent.bind("<FocusOut>", lambda _e: self._commit_edit())
       self.editor = (ent, blk, fi)

   def _commit_edit(self):
       if not self.editor:
           return
       ent, blk, fi = self.editor
       self.editor = None
       blk["vals"][fi] = ent.get()
       ent.destroy()

   def _cancel_edit(self):
       if not self.editor:
           return
       ent = self.editor[0]
       self.editor = None
       ent.destroy()

   def _start_brew(self, blocks, from_tray, origin=None):
       self._commit_edit()
       if self.mode == "brewing" or not blocks:
           return
       self.code_text = self._assemble(blocks)
       out_txt, ok = execute_python_snippet(self.code_text)
       self.out_text, self.out_ok = out_txt, ok
       self.witch_quip = (
           "*beams proudly* Sparkling brew! The cauldron liked that spell."
           if ok
           else "*coughs purple smoke* Oops - check that syntax!"
       )
       if ok and callable(self.on_reward):
           self.on_reward()
       self.fly = []
       for i, t in enumerate(blocks):
           if from_tray and i < len(self.row_pos):
               x1, y, x2 = self.row_pos[i]
               self.fly.append(dict(text=t, sx=(x1 + x2) / 2, sy=y + 14, w=x2 - x1))
           else:
               ox, oy = origin or self.mouse
               self.fly.append(dict(text=t, sx=ox, sy=oy, w=150))
       self.fly_from_tray = from_tray
       n = len(self.fly)
       self.land_end = (n - 1) * self.STEP + self.FLIGHT
       self.stir_end = self.land_end + self.STIR
       self.mode = "brewing"
       self.mode_t = 0

   def _press(self, e):
       self.mouse = (e.x, e.y)
       self._commit_edit()
       for kind, (x1, y1, x2, y2), data in reversed(self.hits):
           if x1 <= e.x <= x2 and y1 <= e.y <= y2:
               self._hit(kind, data, e)
               return

   def _hit(self, kind, data, e):
       if kind == "back":
           self.mode = "build"
           return
       if kind == "again":
           self.mode = "build"
           self.brew_code()
           return
       if kind == "witch_talk":
           self.witch_quip = random.choice(WITCH_LINES)
           return
       if kind == "more_recipes":
           self.potion_off = (self.potion_off + 3) % len(WITCH_POTIONS)
           return
       if kind == "preset":
           _pname, pcode = data
           self._set_potion_code(pcode, auto_brew=False)
           self.witch_quip = f"*taps wand* Loaded '{_pname}' into the tray!"
           return
       if self.mode != "build":
           return
       if kind == "tab":
           self.pal_group = data
       elif kind == "pal":
           self.drag = dict(kind="pal", blk=new_block(data))
       elif kind == "field":
           blk, fi, rect = data
           self._begin_edit(blk, fi, rect)
       elif kind == "tray":
           self.drag = dict(kind="tray", blk=self.tray.pop(data))
       elif kind == "stack":
           if self.tray:
               self.drag = dict(kind="stack")
       elif kind == "clear":
           self.tray = []
       elif kind == "brew":
           self.brew_code()

   def _motion(self, e):
       self.mouse = (e.x, e.y)

   def _inside(self, box, x, y, m=0):
       x1, y1, x2, y2 = box
       return x1 - m <= x <= x2 + m and y1 - m <= y <= y2 + m

   def _slot_at(self, y):
       n = len(self.tray)
       idx = int((y - self.TRAY_TOP + self.ROW_H / 2) // self.ROW_H)
       return max(0, min(n, idx))

   def _release(self, e):
       d = self.drag
       self.drag = None
       if not d:
           return
       x, y = e.x, e.y
       in_tray = self._inside(self.tray_box, x, y)
       in_pot = self._inside(self.pot_bbox, x, y, 30)
       room = len(self.tray) < min(self.MAX_BLOCKS, self.max_rows)
       if d["kind"] == "pal":
           if in_tray and room:
               self.tray.insert(self._slot_at(y), d["blk"])
           elif in_pot:
               self._start_brew([block_text(d["blk"])], False, origin=(x, y))
       elif d["kind"] == "tray":
           if in_tray:
               self.tray.insert(self._slot_at(y), d["blk"])
       elif d["kind"] == "stack":
           if in_pot:
               self.brew_code()

   def _right_click(self, e):
       if self.mode != "build":
           return
       for kind, (x1, y1, x2, y2), data in self.hits:
           if kind == "tray" and x1 <= e.x <= x2 and y1 <= e.y <= y2:
               self.tray.pop(data)
               return

   def _button(self, x1, y1, x2, y2, label, kind, data=None, bg=GOLD, fg=OUT, size=10):
       rrect(self.canvas, x1, y1, x2, y2, 8, fill=bg, outline=OUT, width=3)
       self.canvas.create_text((x1 + x2) / 2, (y1 + y2) / 2, text=label, fill=fg,
                               font=(UI_FONT, size, "bold"))
       self.hits.append((kind, (x1, y1, x2, y2), data))

   def _block_rich(self, x1, y1, x2, blk, h=28):
       cv = self.canvas
       text = block_text(blk)
       rrect(cv, x1, y1, x2, y1 + h, 7, fill=block_color(text), outline=OUT, width=2)
       cv.create_oval(x1 + 6, y1 + h / 2 - 3, x1 + 12, y1 + h / 2 + 3,
                      fill="#ffffff", outline="")
       x = x1 + 18
       cy = y1 + h / 2
       rects = []
       for part in TEMPLATES[blk["kind"]]["parts"]:
           if isinstance(part, str):
               cv.create_text(x, cy, text=part, anchor="w", fill="#1a1026",
                              font=("Consolas", 9, "bold"))
               x += self.font.measure(part)
               continue
           fi, hint = part
           val = blk["vals"][fi]
           shown = val if val != "" else hint
           fx2 = min(x + max(34, self.font.measure(shown) + 14), x2 - 6)
           if fx2 - x < 16:
               break
           chars = max(1, int((fx2 - x - 12) / 7))
           if len(shown) > chars:
               shown = shown[: max(1, chars - 1)] + "…"
           rrect(cv, x, y1 + 4, fx2, y1 + h - 4, 5, fill="#fffdf5",
                 outline="#1a1026", width=1)
           cv.create_text(x + 6, cy, text=shown, anchor="w",
                          fill="#160d24" if val != "" else "#9b8fb0",
                          font=("Consolas", 9, "bold"))
           rects.append((fi, (x, y1 + 4, fx2, y1 + h - 4)))
           x = fx2 + 3
       return rects

   def _draw(self):
       cv = self.canvas
       w = max(640, cv.winfo_width())
       h = max(420, cv.winfo_height())
       cv.delete("all")
       self.hits = []
       if self.mode == "top":
           self._draw_top(w, h)
           return
       self._draw_build(w, h)

   def _draw_build(self, w, h):
       cv = self.canvas
       pad = 12
       cv.create_text(w / 2, 18,
                      text="Drag blocks into the tray, click the white boxes to type, or load a potion recipe",
                      fill=GOLD, font=(UI_FONT, 10, "bold"))
       pal_w = int(w * 0.29)
       tray_w = int(w * 0.28)
       pal = (pad, 40, pad + pal_w, h - pad)
       tray = (pal[2] + pad, 40, pal[2] + pad + tray_w, h - pad)
       self.tray_box = tray
       ax0, ax1 = tray[2] + pad, w - pad
       rrect(cv, *pal, 12, fill=WITCH_PANEL, outline=OUT, width=3)
       n = len(BLOCK_GROUPS)
       tw = (pal_w - 16) / n
       for gi, (gname, gcol, _blocks) in enumerate(BLOCK_GROUPS):
           x1 = pal[0] + 8 + gi * tw
           on = gi == self.pal_group
           self._button(x1, 48, x1 + tw - 4, 74, gname, "tab", gi,
                        bg=gcol if on else "#4e3570", fg=OUT if on else CREAM, size=9)
       y = 84
       for kind in BLOCK_GROUPS[self.pal_group][2]:
           if y + 28 > pal[3] - 4:
               break
           self._block_rich(pal[0] + 10, y, pal[2] - 10, new_block(kind))
           self.hits.append(("pal", (pal[0] + 10, y, pal[2] - 10, y + 28), kind))
           y += 34
       py_btn = pal[3] - 36
       if py_btn > y + 8:
           cv.create_text(pal[0] + 12, py_btn - 12, text="RECIPES", anchor="w",
                          fill=SKY_ACCENT, font=(UI_FONT, 8, "bold"))
           pw = (pal_w - 28) / 3
           self._button(pal[2] - 74, py_btn - 24, pal[2] - 10, py_btn - 4, "more", "more_recipes",
                        bg="#4e3570", fg=CREAM, size=7)
           shown_potions = [WITCH_POTIONS[(self.potion_off + k) % len(WITCH_POTIONS)] for k in range(3)]
           for pi, (pname, pcode) in enumerate(shown_potions):
               bx1 = pal[0] + 10 + pi * (pw + 4)
               self._button(bx1, py_btn, bx1 + pw, py_btn + 26, pname, "preset",
                            (pname, pcode), bg="#4e3570", fg=CREAM, size=7)
       rrect(cv, *tray, 12, fill="#2b1a44", outline=OUT, width=3)
       cv.create_text(tray[0] + 12, 58, text="CODE TRAY", anchor="w", fill=SKY_ACCENT,
                      font=(UI_FONT, 10, "bold"))
       self._button(tray[2] - 118, 46, tray[2] - 8, 72, "≡ drag to pot", "stack", None,
                    bg=GOLD, size=8)
       self.max_rows = max(1, (tray[3] - self.TRAY_TOP - 46) // self.ROW_H)
       levels = self._levels(self._texts())
       self.row_pos = []
       for i, (blk, lv) in enumerate(zip(self.tray, levels)):
           ry = self.TRAY_TOP + i * self.ROW_H
           x1 = tray[0] + 10 + lv * 18
           x2 = tray[2] - 10
           self.row_pos.append((x1, ry, x2))
           if self.mode == "brewing" and self.fly_from_tray and self.mode_t >= i * self.STEP:
               continue
           rects = self._block_rich(x1, ry, x2, blk)
           self.hits.append(("tray", (x1, ry, x2, ry + 28), i))
           for fi, rect in rects:
               self.hits.append(("field", rect, (blk, fi, rect)))
       if not self.tray and not self.drag:
           cv.create_text((tray[0] + tray[2]) / 2, self.TRAY_TOP + 50,
                          text="Drop blocks here\n(right-click a block\nto remove it)",
                          fill="#8f78b8", font=(UI_FONT, 9, "bold"), justify="center")
       if self.drag and self.drag["kind"] in ("pal", "tray") and \
               self._inside(tray, self.mouse[0], self.mouse[1]):
           ly = self.TRAY_TOP + self._slot_at(self.mouse[1]) * self.ROW_H - 3
           cv.create_line(tray[0] + 10, ly, tray[2] - 10, ly, fill=GOLD, width=4)
       if self.mode == "build":
           self._button(tray[0] + 10, tray[3] - 38, tray[0] + 90, tray[3] - 10,
                        "Clear", "clear", bg="#4e3570", fg=CREAM, size=9)
           cv.create_text(tray[2] - 10, tray[3] - 24, text="click a white box to type",
                          anchor="e", fill="#8f78b8", font=(UI_FONT, 8, "bold"))
       px = int((ax0 + ax1) / 2) + 10
       py = int(h * 0.72)
       self.pot_xy = (px, py)
       self.pot_bbox = (px - 62, py - 44, px + 62, py + 48)
       wx = int(ax0 + (ax1 - ax0) * 0.25)
       wy = int(max(h * 0.50, 215) + math.sin(self.t * 0.08) * 3)
       shown = self._assemble(self._texts()) if self.tray else "(tray is empty)"
       lines = shown.split("\n")
       if len(lines) > 4:
           lines = lines[:4] + ["..."]
       bw = min(ax1 - ax0, 250)
       by1, bh = 40, 14 * len(lines) + 14
       by2 = by1 + bh
       rrect(cv, ax0, by1, ax0 + bw, by2, 10, fill="#fffdf5", outline=OUT, width=3)
       tx = max(ax0 + 14, min(ax0 + bw - 14, wx))
       cv.create_polygon(tx - 6, by2, tx + 8, by2, tx, by2 + 12,
                         fill="#fffdf5", outline=OUT, width=3)
       cv.create_text(ax0 + 8, by1 + 7, text="\n".join(lines), anchor="nw",
                      fill="#160d24", font=("Consolas", 9, "bold"), justify="left")

       # Alice character with broom, cloak, cat familiar & speech bubble
       cv.create_line(wx - 26, wy + 8, wx + 28, wy + 11, fill="#8a5a2b", width=4)
       cv.create_polygon(wx - 28, wy + 7, wx - 18, wy + 4, wx - 18, wy + 12,
                         fill="#e9c46a", outline=OUT, width=2)
       cv.create_polygon(wx - 12, wy - 6, wx + 8, wy - 6, wx + 13, wy + 12, wx - 15, wy + 10,
                         fill="#3a0ca3", outline=OUT, width=3)
       cv.create_oval(wx - 7, wy - 16, wx + 4, wy - 5, fill="#f7cfa8", outline=OUT, width=2)
       cv.create_polygon(wx - 12, wy - 13, wx - 1, wy - 33, wx + 10, wy - 13,
                         fill="#281642", outline=OUT, width=3)
       cv.create_line(wx - 14, wy - 13, wx + 12, wy - 13, fill=GOLD, width=3)
       cv.create_oval(wx + 14, wy - 10, wx + 24, wy, fill="#14141d", outline=OUT, width=2)
       cv.create_text(wx + 19, wy - 5, text="✦", fill=GOLD, font=("TkDefaultFont", 7, "bold"))
       q_y1 = wy - 66
       rrect(cv, ax0, q_y1, ax0 + bw, q_y1 + 26, 8, fill="#2e1c47", outline=GOLD, width=2)
       cv.create_text(ax0 + 8, q_y1 + 13, text=self.witch_quip, anchor="w",
                      fill=CREAM, font=(UI_FONT, 8, "bold"))
       self.hits.append(("witch_talk", (wx - 28, wy - 34, wx + 26, wy + 14), None))

       over_pot = bool(self.drag) and self._inside(self.pot_bbox, self.mouse[0], self.mouse[1], 30)
       if over_pot:
           cv.create_oval(px - 76, py - 56, px + 76, py + 52, outline=GOLD, width=3, dash=(6, 4))
       cv.create_oval(px - 44, py - 34, px + 44, py - 18, fill="#2e1c47", outline=OUT, width=3)
       cv.create_oval(px - 38, py - 30, px + 38, py - 21, fill="#56cfe1", outline="")
       for b in self.bubbles:
           cv.create_oval(b["x"] - b["r"], b["y"] - b["r"], b["x"] + b["r"], b["y"] + b["r"],
                          fill=b["col"], outline=OUT)
       cv.create_oval(px - 46, py - 24, px + 46, py + 38, fill="#221436", outline=OUT, width=3)
       for s in (-1, 1):
           cv.create_oval(px + s * 28 - 7, py + 32, px + s * 28 + 7, py + 43,
                          fill="#180d26", outline=OUT, width=2)
           cv.create_arc(px + s * 42 - 8, py - 12, px + s * 42 + 8, py + 8,
                         start=270 if s > 0 else 90, extent=180, style="arc", outline=OUT, width=3)
       cv.create_text(px, py + 8, text="ALICE'S POT", fill=GOLD, font=(UI_FONT, 8, "bold"))
       stirring = self.mode == "brewing" and self.mode_t >= self.land_end - 6
       angle = math.sin(self.stir_phase) * (0.75 if stirring else 0.12)
       sx = px + math.sin(angle) * 24
       sy = py - 26 - abs(math.cos(angle)) * 18
       cv.create_line(px, py - 24, sx, sy - 26, fill="#c98a4b", width=4)
       cv.create_oval(sx - 6, sy - 32, sx + 6, sy - 20, fill=GOLD, outline=OUT, width=2)
       if self.mode == "build":
           self._button(px - 62, py + 52, px + 62, py + 84, "Stir & Brew", "brew", size=10)
       if self.mode == "brewing":
           self._draw_flights()
           if self.mode_t > self.stir_end:
               z = min(1.0, (self.mode_t - self.stir_end) / self.ZOOM)
               r = z * z * math.hypot(w, h)
               cv.create_oval(px - r, py - 10 - r, px + r, py - 10 + r,
                              fill="#1d3557", outline=SKY_ACCENT, width=4)
       if self.drag and self.mode == "build":
           mx, my = self.mouse
           if self.drag["kind"] == "stack":
               for i, blk in enumerate(self.tray[:4]):
                   self._block_rich(mx - 90 + i * 6, my - 14 + i * 8, mx + 90 + i * 6, blk)
           else:
               self._block_rich(mx - 90, my - 14, mx + 90, self.drag["blk"])

   def _draw_flights(self):
       cv = self.canvas
       px, py = self.pot_xy
       mx, my = px, py - 26
       for i, f in enumerate(self.fly):
           p = (self.mode_t - i * self.STEP) / self.FLIGHT
           if p <= 0 or p >= 1:
               continue
           e = p * p * (3 - 2 * p)
           x = f["sx"] + (mx - f["sx"]) * e
           y = f["sy"] + (my - f["sy"]) * e - math.sin(math.pi * p) * 50
           sc = 1 - 0.75 * e
           wd = f["w"] * sc
           hh = 14 * sc
           rrect(cv, x - wd / 2, y - hh, x + wd / 2, y + hh, 6,
                 fill=block_color(f["text"]), outline=OUT, width=2)
           if sc > 0.55:
               label = f["text"] if len(f["text"]) < 18 else f["text"][:17] + "…"
               cv.create_text(x, y, text=label, fill="#1a1026",
                              font=("Consolas", max(6, int(9 * sc)), "bold"))

   def _draw_top(self, w, h):
       cv = self.canvas
       cv.create_text(w / 2, 18, text="TOP VIEW OF ALICE'S POT - OUTPUT", fill=SKY_ACCENT,
                      font=(UI_FONT, 11, "bold"))
       lines = self.code_text.split("\n") if self.code_text else [""]
       if len(lines) > 5:
           lines = lines[:5] + ["..."]
       cw = min(w - 40, 460)
       ch = 14 * len(lines) + 16
       cx0 = (w - cw) / 2
       rrect(cv, cx0, 36, cx0 + cw, 36 + ch, 10, fill="#2b1a44", outline=OUT, width=3)
       cv.create_text(cx0 + 12, 44, text="\n".join(lines), anchor="nw", fill=GOLD,
                      font=("Consolas", 9, "bold"), justify="left")
       top = 36 + ch + 14
       bottom = h - 64
       cy = (top + bottom) / 2
       rad = max(50, min(int(w * 0.28), int((bottom - top) / 2) - 14))
       cx = w / 2
       for s in (-1, 1):
           cv.create_oval(cx + s * (rad + 8) - 14, cy - 12, cx + s * (rad + 8) + 14, cy + 12,
                          fill="#241538", outline=OUT, width=3)
       cv.create_oval(cx - rad - 12, cy - rad - 12, cx + rad + 12, cy + rad + 12,
                      fill="#241538", outline=OUT, width=4)
       cv.create_oval(cx - rad, cy - rad, cx + rad, cy + rad,
                      fill="#1d3557" if self.out_ok else "#4a1f2e",
                      outline=SKY_ACCENT if self.out_ok else "#ff8fab", width=3)
       for r_idx, frac in enumerate((0.84, 0.62, 0.40)):
           rr = rad * frac
           ph = self.stir_phase * 0.8 + r_idx * 1.4
           ox, oy = math.cos(ph) * 5, math.sin(ph) * 5
           cv.create_oval(cx + ox - rr, cy + oy - rr, cx + ox + rr, cy + oy + rr,
                          outline=SKY_ACCENT if r_idx == 0 else MINT, width=2, dash=(6, 4))
       text = self.out_text if self.out_text.strip() else "(no output)"
       shown = text[: int(self.mode_t * 1.3) + 1]
       cv.create_text(cx, cy, text=shown, width=int(rad * 1.5),
                      fill="white" if self.out_ok else "#ff8fab",
                      font=("Consolas", 11, "bold"), justify="center")
       self._button(w / 2 - 190, h - 50, w / 2 - 10, h - 14, "<- Back to bench", "back",
                    bg="#4e3570", fg=CREAM, size=10)
       self._button(w / 2 + 10, h - 50, w / 2 + 190, h - 14, "▶ Brew again", "again", size=10)

   def _splash(self, col, n=7):
       px, py = self.pot_xy
       for _ in range(n):
           self.bubbles.append(dict(x=px + random.uniform(-26, 26), y=py - 24,
                                    vx=random.uniform(-0.8, 0.8),
                                    vy=random.uniform(-3.2, -1.2),
                                    life=random.randint(22, 34), col=col,
                                    r=random.uniform(3, 6)))

   def _animate(self):
       if not self.winfo_exists():
           return
       self.t += 1
       self.mode_t += 1
       fast = self.mode == "brewing" and self.mode_t >= self.land_end - 6
       self.stir_phase += 0.34 if fast or self.mode == "top" else 0.07
       if self.mode == "brewing":
           for i, f in enumerate(self.fly):
               if self.mode_t == i * self.STEP + self.FLIGHT:
                   self._splash(block_color(f["text"]))
           if self.land_end <= self.mode_t < self.stir_end and self.mode_t % 4 == 0:
               self._splash(GOLD, 2)
           if self.mode_t >= self.stir_end + self.ZOOM:
               self.mode = "top"
               self.mode_t = 0
               self.bubbles.clear()
       alive = []
       for b in self.bubbles:
           b["x"] += b["vx"]
           b["y"] += b["vy"]
           b["vy"] += 0.18
           b["life"] -= 1
           if b["life"] > 0:
               alive.append(b)
       self.bubbles = alive
       self._draw()
       self.after(30, self._animate)


# ------------------------------------------- GAME-MENU STYLE CODE REVIEWER --
class CodeReviewerPanel(tk.Frame):
   ROW_ORDER = [(0, "Simple", "S"), (1, "Average", "SS"), (2, "Complex", "SSS")]
   LIST_H = 150

   def __init__(self, master, field, on_toggle_size=None, on_open_witch=None, on_open_quiz=None, on_open_trophies=None, on_open_boss=None):
       super().__init__(master, bg=WOOD, padx=0, pady=0,
                        highlightbackground=OUT, highlightthickness=2)
       self.field = field
       self.on_toggle_size = on_toggle_size
       self.on_open_witch = on_open_witch
       self.on_open_quiz = on_open_quiz
       self.on_open_trophies = on_open_trophies
       self.on_open_boss = on_open_boss
       self.konami_buf = []
       self.type_buf = ""
       self.expanded = False
       self._base_tip = ""

       categories = list(CURRICULUM.keys())
       self.cat_name = categories[0]
       self.subcat_name = list(CURRICULUM[self.cat_name].keys())[0]
       self.ex_idx = 0
       self.active_code = CURRICULUM[self.cat_name][self.subcat_name][0][2]

       self.cat_buttons = {}
       self.sub_buttons = {}
       self.row_widgets = {}
       self.tier_buttons = {}

       self.tab_bar = tk.Frame(self, bg=WOOD_DARK, padx=6, pady=4)
       for cname in categories:
           b = tk.Button(
               self.tab_bar, text=cname, bg=TAB_OFF, fg="#e8d3a8",
               activebackground=TAB_ON, activeforeground=OUT, relief="flat",
               font=(UI_FONT, 8, "bold"), pady=4, cursor="hand2",
               command=lambda c=cname: self.select_category(c)
           )
           b.pack(side="left", fill="x", expand=True, padx=2)
           self.cat_buttons[cname] = b

       self.detail = tk.Frame(self, bg=PANEL_DARK, padx=8, pady=4)
       self.token_frame = tk.Frame(self.detail, bg=PANEL_DARK)
       self.tip_lbl = tk.Label(
           self.detail, text="", bg=PANEL_DARK, fg=MINT, anchor="nw",
           justify="left", font=(UI_FONT, 9, "bold"), wraplength=760
       )
       self.entry_row = tk.Frame(self.detail, bg=PANEL_DARK)
       self.run_btn = tk.Button(
           self.entry_row, text="▶ Run", bg=GOLD, fg=OUT,
           activebackground="#ffe08a", activeforeground=OUT, relief="flat",
           font=(UI_FONT, 9, "bold"), padx=10, pady=2, cursor="hand2",
           command=self.run_code
       )
       self.run_btn.pack(side="right", padx=(6, 0))
       self.code_entry = tk.Entry(
           self.entry_row, bg="#101c14", fg=CREAM, insertbackground=CREAM,
           relief="flat", font=("Consolas", 9, "bold")
       )
       self.code_entry.pack(side="left", fill="x", expand=True, ipady=3)
       self.code_entry.bind("<KeyRelease>", self._on_code_edit)
       self.code_entry.bind("<Return>", lambda _e: self.run_code())

       self.header = tk.Frame(self, bg=WOOD, padx=8, pady=5)
       icon = tk.Label(self.header, text="</>", bg="#c9a97a", fg=OUT, width=3,
                       font=("Consolas", 9, "bold"))
       icon.pack(side="left", padx=(0, 6))
       self.title_lbl = tk.Label(self.header, text="", bg=WOOD, fg="white",
                                 font=(UI_FONT, 12, "bold"))
       self.title_lbl.pack(side="left")

       self.witch_btn = tk.Button(
           self.header, text="Alice's Brew", bg="#6a3fa0", fg="white",
           activebackground="#9d6be0", activeforeground="white", relief="flat",
           font=(UI_FONT, 8, "bold"), padx=7, pady=2, cursor="hand2",
           command=self._open_witch
       )
       self.witch_btn.pack(side="right", padx=2)

       self.quiz_btn = tk.Button(
           self.header, text="Marites Quiz", bg="#d6457f", fg="white",
           activebackground="#ff7fb0", activeforeground="white", relief="flat",
           font=(UI_FONT, 8, "bold"), padx=7, pady=2, cursor="hand2",
           command=lambda: self.on_open_quiz() if callable(self.on_open_quiz) else None
       )
       self.quiz_btn.pack(side="right", padx=2)

       self.trophy_btn = tk.Button(
           self.header, text="Trophies", bg="#c98a1b", fg="white",
           activebackground="#ffd166", activeforeground=OUT, relief="flat",
           font=(UI_FONT, 8, "bold"), padx=7, pady=2, cursor="hand2",
           command=lambda: self.on_open_trophies() if callable(self.on_open_trophies) else None
       )
       self.trophy_btn.pack(side="right", padx=2)

       self.summon_btn = tk.Button(
           self.header, text="Summon Elleir", bg="#5a8f1f", fg="white",
           activebackground="#7CFC00", activeforeground=OUT, relief="flat",
           font=(UI_FONT, 8, "bold"), padx=7, pady=2, cursor="hand2",
           command=lambda: self.field.summon_elleir()
       )
       self.summon_btn.pack(side="right", padx=2)
       self.sound_btn = tk.Button(
           self.header, text=audio.mode_label(), bg="#3d566a", fg="white",
           activebackground="#5a7d96", activeforeground="white", relief="flat",
           font=(UI_FONT, 8, "bold"), padx=7, pady=2, cursor="hand2",
           command=lambda: self.sound_btn.config(text=audio.cycle_mode())
       )
       self.sound_btn.pack(side="right", padx=2)

       self.boss_btn = tk.Button(
           self.header, text="BOSS BATTLE", bg="#39a800", fg="white",
           activebackground="#7CFC00", activeforeground=OUT, relief="flat",
           font=(UI_FONT, 8, "bold"), padx=7, pady=2, cursor="hand2",
           command=lambda: self.on_open_boss() if callable(self.on_open_boss) else None
       )

       self.oscar_btn = tk.Button(
           self.header, text="Ask Oscar", bg="#2a9d8f", fg="white",
           activebackground="#4cc9f0", activeforeground=OUT, relief="flat",
           font=(UI_FONT, 8, "bold"), padx=7, pady=2, cursor="hand2",
           command=self.field.open_oscar_chat
       )
       self.oscar_btn.pack(side="right", padx=2)

       self.size_btn = tk.Button(
           self.header, text="▲ Expand", bg="#457b9d", fg="white",
           activebackground=MINT, activeforeground=OUT, relief="flat",
           font=(UI_FONT, 8, "bold"), padx=7, pady=2, cursor="hand2",
           command=self.toggle_expand
       )
       self.size_btn.pack(side="right", padx=2)

       self.sub_bar = tk.Frame(self, bg=WOOD, padx=8)
       self.tier_bar = tk.Frame(self, bg=WOOD, padx=8)
       for idx, tier_name, rank in self.ROW_ORDER:
           tb = tk.Button(
               self.tier_bar, text=f"{rank} {tier_name}", bg="#a47c54", fg=CREAM,
               activebackground=GOLD, activeforeground=OUT, relief="flat",
               font=(UI_FONT, 9, "bold"), padx=6, pady=3, cursor="hand2",
               command=lambda i=idx: self.select_example(i)
           )
           tb.pack(side="left", fill="x", expand=True, padx=2)
           self.tier_buttons[idx] = tb

       self.list_wrap = tk.Frame(self, bg=PARCH, highlightbackground=ROW_EDGE,
                                 highlightthickness=2)
       self.list_cv = tk.Canvas(self.list_wrap, bg=PARCH, highlightthickness=0,
                                height=self.LIST_H)
       self.list_sb = tk.Scrollbar(self.list_wrap, orient="vertical",
                                   command=self.list_cv.yview)
       self.list_inner = tk.Frame(self.list_cv, bg=PARCH)
       self.list_inner.bind(
           "<Configure>",
           lambda _e: self.list_cv.configure(scrollregion=self.list_cv.bbox("all"))
       )
       self.list_win = self.list_cv.create_window((0, 0), window=self.list_inner,
                                                  anchor="nw")
       self.list_cv.bind(
           "<Configure>",
           lambda e: self.list_cv.itemconfig(self.list_win, width=e.width)
       )
       self.list_cv.configure(yscrollcommand=self.list_sb.set)
       self.list_sb.pack(side="right", fill="y")
       self.list_cv.pack(side="left", fill="both", expand=True)
       self.list_wrap.bind("<Enter>", self._wheel_on)
       self.list_wrap.bind("<Leave>", self._wheel_maybe_off)

       self._layout()
       self.select_category(self.cat_name)

   def _layout(self):
       for wdg in (self.tab_bar, self.detail, self.header, self.sub_bar,
                   self.tier_bar, self.list_wrap):
           wdg.pack_forget()
       for wdg in (self.token_frame, self.tip_lbl, self.entry_row):
           wdg.pack_forget()
       self.tab_bar.pack(side="bottom", fill="x")
       self.detail.pack(side="bottom", fill="x")
       if self.expanded:
           self.token_frame.pack(fill="x")
           self.tip_lbl.pack(fill="x", pady=(3, 3))
       self.entry_row.pack(fill="x")
       self.header.pack(side="top", fill="x")
       self.sub_bar.pack(side="top", fill="x", pady=(0, 4))
       if self.expanded:
           self.list_wrap.pack(side="top", fill="both", expand=True, padx=6, pady=(0, 4))
       else:
           self.tier_bar.pack(side="top", fill="x", padx=6, pady=(0, 4))

   def set_boss_button(self, on):
       if on:
           self.boss_btn.pack(side="right", padx=2, before=self.trophy_btn)
       else:
           self.boss_btn.pack_forget()

   def fit(self, total_w, total_h):
       n = max(1, len(self.cat_buttons))
       for b in self.cat_buttons.values():
           b.config(wraplength=max(44, total_w // n - 26), font=(UI_FONT, 7 if total_w < 760 else 8, "bold"))
       self.tip_lbl.config(wraplength=max(200, total_w - 60))
       cap = int(total_h * 0.55)
       self.list_cv.config(height=self.LIST_H)
       self.update_idletasks()
       req = self.winfo_reqheight()
       if self.expanded and req > cap:
           self.list_cv.config(height=max(40, self.LIST_H - (req - cap)))
           self.update_idletasks()
           req = self.winfo_reqheight()
       return min(req, cap) if self.expanded else req

   def _wheel_on(self, _e=None):
       self.list_cv.bind_all("<MouseWheel>", self._wheel)
       self.list_cv.bind_all("<Button-4>", self._wheel)
       self.list_cv.bind_all("<Button-5>", self._wheel)

   def _wheel_maybe_off(self, _e=None):
       # <Leave> also fires when the pointer moves onto a row inside the list; only stop for real exits
       try:
           x, y = self.winfo_pointerxy()
           w = self.winfo_containing(x, y)
       except Exception:
           w = None
       if w is not None and str(w).startswith(str(self.list_wrap)):
           return
       for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
           self.list_cv.unbind_all(seq)

   def _wheel(self, e):
       if getattr(e, "num", 0) == 4:
           step = -1
       elif getattr(e, "num", 0) == 5:
           step = 1
       else:
           step = -1 if e.delta > 0 else 1
       self.list_cv.yview_scroll(step, "units")

   def _open_witch(self):
       if callable(self.on_open_witch):
           self.on_open_witch(self.active_code)

   def toggle_expand(self):
       self.expanded = not self.expanded
       self.size_btn.config(text="▼ Squeeze" if self.expanded else "▲ Expand")
       self._layout()
       if callable(self.on_toggle_size):
           self.on_toggle_size()

   def select_category(self, cname):
       self.cat_name = cname
       self.title_lbl.config(text=cname)
       for name, btn in self.cat_buttons.items():
           on = name == cname
           btn.config(bg=TAB_ON if on else TAB_OFF, fg=OUT if on else "#e8d3a8")
       for child in self.sub_bar.winfo_children():
           child.destroy()
       self.sub_buttons.clear()
       subcats = list(CURRICULUM[cname].keys())
       for sname in subcats:
           sb = tk.Button(
               self.sub_bar, text=sname, bg="#a47c54", fg=CREAM,
               activebackground=GOLD, activeforeground=OUT, relief="flat",
               font=(UI_FONT, 9, "bold"), padx=10, pady=3, cursor="hand2",
               command=lambda s=sname: self.select_subcategory(s)
           )
           sb.pack(side="left", padx=(0, 4))
           self.sub_buttons[sname] = sb
       self.select_subcategory(subcats[0])
       self._polish_widgets()

   def select_subcategory(self, sname):
       self.subcat_name = sname
       for name, btn in self.sub_buttons.items():
           on = name == sname
           btn.config(bg=GOLD if on else "#a47c54", fg=OUT if on else CREAM)
       self._build_rows()
       self.select_example(0)
       self._polish_widgets()

   def _build_rows(self):
       for child in self.list_inner.winfo_children():
           child.destroy()
       self.row_widgets.clear()
       items = CURRICULUM[self.cat_name][self.subcat_name]
       for idx, tier_name, rank in self.ROW_ORDER:
           if idx >= len(items):
               continue
           _tier, title, _code, _desc = items[idx]
           row = tk.Frame(self.list_inner, bg=ROW, highlightthickness=2,
                          highlightbackground=ROW_EDGE, cursor="hand2",
                          padx=8, pady=5)
           row.pack(fill="x", padx=6, pady=3)
           badge = tk.Label(row, text=rank, bg="#ffd166", fg=OUT, width=4,
                            font=(UI_FONT, 11, "bold"), relief="solid", bd=2)
           badge.pack(side="left")
           text_box = tk.Frame(row, bg=ROW)
           text_box.pack(side="left", padx=10, fill="x", expand=True)
           name_lbl = tk.Label(text_box, text=tier_name, bg=ROW, fg=ROW_TEXT,
                               anchor="w", font=(UI_FONT, 12, "bold"))
           name_lbl.pack(fill="x")
           sub_lbl = tk.Label(text_box, text=title, bg=ROW, fg=CREAM,
                              anchor="w", font=(UI_FONT, 8, "bold"))
           sub_lbl.pack(fill="x")
           go = tk.Label(row, text="▶", bg=ROW, fg=OUT, font=(UI_FONT, 12, "bold"))
           go.pack(side="right")
           for w in (row, badge, text_box, name_lbl, sub_lbl):
               w.bind("<Button-1>", lambda _e, i=idx: self.select_example(i))
           go.bind("<Button-1>", lambda _e, i=idx: (self.select_example(i), self.run_code()))
           self.row_widgets[idx] = (row, text_box, name_lbl, sub_lbl, go)
       self.list_cv.yview_moveto(0)

   def _highlight(self):
       for idx, (row, text_box, name_lbl, sub_lbl, go) in self.row_widgets.items():
           on = idx == self.ex_idx
           bg = ROW_SEL if on else ROW
           row.config(bg=bg, highlightbackground=GOLD if on else ROW_EDGE)
           for w in (text_box, name_lbl, sub_lbl, go):
               w.config(bg=bg)
       for idx, tb in self.tier_buttons.items():
           on = idx == self.ex_idx
           tb.config(bg=GOLD if on else "#a47c54", fg=OUT if on else CREAM)

   def select_example(self, idx):
       items = CURRICULUM[self.cat_name][self.subcat_name]
       self.ex_idx = max(0, min(len(items) - 1, idx))
       tier, title, code_line, desc = items[self.ex_idx]
       self.active_code = code_line
       self._highlight()
       for child in self.token_frame.winfo_children():
           child.destroy()
       tokens = re.findall(
           r"[A-Za-z_][A-Za-z0-9_]*|\d+|\+=|-=|\*=|/=|==|!=|>=|<=|//|\*\*|\s+|.",
           code_line)
       self._base_tip = f"[{tier} - {title}] {desc}"
       for tok in tokens:
           if tok.isspace():
               tk.Label(self.token_frame, text=" ", bg=PANEL_DARK,
                        font=("Consolas", 9, "bold")).pack(side="left")
               continue
           is_word = bool(re.fullmatch(r"[A-Za-z_]\w*", tok))
           b = tk.Button(
               self.token_frame, text=tok, bg="#243b2a",
               fg=CREAM if is_word else GOLD,
               activebackground=MINT, activeforeground=OUT, relief="flat",
               bd=0, padx=3, pady=2, cursor="hand2",
               font=("Consolas", 9, "bold"),
               command=lambda t=tok, d=desc, c=code_line: self.tap_token(t, d, c)
           )
           b.pack(side="left", pady=1)
           b.bind("<Enter>", lambda _e, t=tok, d=desc: self.hover_token(t, d))
       self.token_frame.bind("<Leave>", lambda _e: self.tip_lbl.config(text=self._base_tip))
       self.tip_lbl.config(text=self._base_tip)
       self.code_entry.delete(0, "end")
       self.code_entry.insert(0, code_line)
       self.field.lily_code_bubble(code_line)
       self._polish_widgets()

   def _on_code_edit(self, _e):
       edited = self.code_entry.get()
       self.active_code = edited
       self.field.lily_code_bubble(edited)

   def _token_info(self, tok, fallback):
       if tok in SYMBOL_HELP:
           return SYMBOL_HELP[tok]
       if tok.isdigit():
           return "A number. Python can do math with it."
       return WORD_HELP.get(tok.lower(), fallback)

   def hover_token(self, tok, fallback):
       self.tip_lbl.config(text=f"{tok}  ->  {self._token_info(tok, fallback)}")

   def tap_token(self, tok, fallback, code_line):
       self.hover_token(tok, fallback)
       self.field.lily_code_bubble(code_line)
       if re.fullmatch(r"[A-Za-z_]\w*", tok):
           self.field.trigger_word(tok.lower())
       self.field.ask_oscar(tok, code_line, self._token_info(tok, fallback))

   def run_code(self):
       code_line = self.code_entry.get().strip() or self.active_code
       self.active_code = code_line
       self.field.lily_code_bubble(code_line)
       out_txt, ok = execute_python_snippet(code_line)
       self.field.stat("runs")
       if ok:
           audio.sfx("success")
           self.field.add_xp(15)
           self.field.spark(self.field.jx, self.field.jy - 48, 8)
           self.field.jiji_say(f"*flicks tail* {out_txt}")
       else:
           audio.sfx("error")
           self.field.jiji_say(f"*ears droop* Uh oh: {out_txt}")

   def _polish_widgets(self):
       def walk(w):
           for c in w.winfo_children():
               yield c
               yield from walk(c)
       for w in walk(self):
           if not isinstance(w, tk.Button) or getattr(w, "_hov", False):
               continue
           w._hov = True
           w.configure(cursor="hand2", bd=0, highlightthickness=0)

           def enter(_e, b=w):
               try:
                   cur = str(b.cget("bg"))
                   if re.fullmatch(r"#[0-9a-fA-F]{6}", cur):
                       b._hov_from = cur
                       b._hov_to = mix(cur, "#ffffff", 0.22)
                       b.configure(bg=b._hov_to)
               except Exception:
                   pass

           def leave(_e, b=w):
               try:
                   if getattr(b, "_hov_to", None) and str(b.cget("bg")) == b._hov_to:
                       b.configure(bg=b._hov_from)
                   b._hov_to = None
               except Exception:
                   pass
           w.bind("<Enter>", enter, add="+")
           w.bind("<Leave>", leave, add="+")

   def topic_info(self):
       try:
           tier, title, code_line, desc = CURRICULUM[self.cat_name][self.subcat_name][getattr(self, "ex_idx", 0)]
       except Exception:
           tier, title, code_line, desc = "", "", self.active_code, ""
       return dict(category=self.cat_name, subcategory=self.subcat_name, tier=tier,
                   title=title, code=self.active_code or code_line, explanation=desc)

   def handle_key(self, event):
       try:
           focus = self.focus_get()
       except Exception:  # focus_get can raise KeyError for popup widgets
           focus = None
       if isinstance(focus, (tk.Entry, tk.Text)):
           return
       key = event.keysym.lower() if len(event.keysym) == 1 else event.keysym
       self.konami_buf.append(key)
       self.konami_buf = self.konami_buf[-len(KONAMI):]
       if self.konami_buf == KONAMI:
           self.konami_buf.clear()
           self.field.konami()
           return
       if event.char and event.char.isalpha():
           self.type_buf = (self.type_buf + event.char.lower())[-12:]
           for w in sorted(self.field.words, key=len, reverse=True):
               if self.type_buf.endswith(w):
                   self.type_buf = ""
                   self.field.trigger_word(w)
                   break
