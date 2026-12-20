"""quiz_game.py - Marites' Gossip Quiz game.

This file is the merged version of: questions.py, quiz.py.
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

from code_garden import audio, winfx, CharactersMixin, ai_quiz_questions, GeminiError


# ====================================================================================================
# ===== SECTION: questions.py
# ====================================================================================================
"""questions.py - Marites' question bank.

Three sources feed every quiz:
  1. a hand-written bank (multiple choice, true/false and type-the-answer),
  2. generated "what does this code print?" questions whose answers come from really
     running the code in the sandbox (so they are always correct and never run out),
  3. AI questions from Gemini (handled in ai.py, merged in by build_session).
"""
import ast
import copy
import random
import re

from sandbox_game import CURRICULUM, execute_python_snippet

# id, label, colour
TOPICS = [
    ("print", "Print & Output", "#4cc9f0"),
    ("variables", "Variables", "#80ed99"),
    ("numbers", "Numbers & Math", "#ffd166"),
    ("strings", "Text (Strings)", "#ff8fab"),
    ("input", "Input & Types", "#a2d2ff"),
    ("booleans", "True / False Logic", "#c77dff"),
    ("conditions", "If / Elif / Else", "#ffb347"),
    ("loops", "Loops", "#06d6a0"),
    ("lists", "Lists", "#ef476f"),
    ("tuples_sets", "Tuples & Sets", "#72efdd"),
    ("dicts", "Dictionaries", "#f4a261"),
    ("functions", "Functions", "#b5179e"),
    ("errors", "Errors & Debugging", "#e63946"),
    ("modules", "Modules & Imports", "#2a9d8f"),
    ("oop", "Classes & Objects", "#9d4edd"),
    ("files", "Files", "#8ecae6"),
    ("trivia", "Python Trivia", "#e9c46a"),
    ("tkinter", "Tkinter & GUIs", "#4895ef"),
    ("gossip", "Garden Gossip", "#ff6fa5"),
    ("cs", "Computer Basics", "#adb5bd"),
]
TOPIC_LABEL = {t: n for t, n, _c in TOPICS}
TOPIC_COLOR = {t: c for t, _n, c in TOPICS}
ALL_TOPIC_IDS = [t for t, _n, _c in TOPICS]

# lesson sub-category (in function.CURRICULUM) -> quiz topic
SUB_TO_TOPIC = {
    "Basic Print": "print", "Math Output": "numbers", "Saving Values": "variables",
    "Updating Counts": "variables", "Case & Length": "strings",
    "Joining & Repeating": "strings", "Conditions": "conditions", "Lists": "lists",
    "Operators": "numbers", "Handy Functions": "numbers", "For Loops": "loops",
    "Quick Lists": "loops", "Dictionaries": "dicts", "Sets & Tuples": "tuples_sets",
    "Tiny Functions": "functions", "Built-in Helpers": "functions",
}


def topics_for_category(cat):
    out = []
    for sub in CURRICULUM.get(cat, {}):
        t = SUB_TO_TOPIC.get(sub)
        if t and t not in out:
            out.append(t)
    return out or ["print"]


# ------------------------------------------------------------------ CURATED --
# (topic, level, question, right answer, [3 wrong answers], why[, code])
MC = [
    # print
    ("print", 1, "Which function shows text on the screen?", "print()", ["show()", "echo()", "display()"], "print() sends whatever is inside the parentheses to the screen."),
    ("print", 1, "What does print('Hi', 'Jiji') display?", "Hi Jiji", ["HiJiji", "'Hi' 'Jiji'", "Hi,Jiji"], "Items are separated by one space by default."),
    ("print", 1, "Which symbol starts a comment?", "#", ["//", "--", "/*"], "Everything after # on a line is ignored by Python."),
    ("print", 2, "What does the sep argument of print() control?", "What goes between the items", ["How many times it prints", "The text colour", "What goes at the end of the line"], "sep= replaces the default space between items."),
    ("print", 2, "How do you stop print() from starting a new line afterwards?", "end=''", ["stop=True", "newline=False", "sep=''"], "end= sets what is printed after the items; end='' means nothing, so no new line."),
    ("print", 2, "What does print('a\\nb') show?", "a and b on two lines", ["a\\nb on one line", "ab", "An error"], "\\n inside a string means 'new line'."),
    ("print", 2, "What does print(2, 3, sep='-') show?", "2-3", ["2 3", "2-3-", "-2-3"], "sep='-' puts a dash between the items."),
    ("print", 3, "What does print('Go', end='!') followed by print('Cat') show in total?", "Go!Cat", ["Go!", "Go! Cat", "Go and Cat on two lines"], "end='!' replaces the new line with '!', so the next print continues on the same line."),
    # variables
    ("variables", 1, "What does = do in x = 5?", "Stores 5 in x", ["Checks if x equals 5", "Prints 5", "Adds 5 to x"], "A single = is assignment: it puts a value into a named box."),
    ("variables", 1, "Which is a valid variable name?", "my_cat", ["2cats", "my-cat", "my cat"], "Names can use letters, digits and underscores but can't start with a digit."),
    ("variables", 1, "After a = 3 and then a = a + 2, what is a?", "5", ["3", "2", "32"], "a + 2 is worked out first (3 + 2), then saved back into a."),
    ("variables", 1, "What type is the value in name = 'Jiji'?", "str (text)", ["int", "float", "bool"], "Anything in quotes is a string."),
    ("variables", 2, "What does xp += 10 do?", "Adds 10 to xp", ["Sets xp to 10", "Compares xp to 10", "Multiplies xp by 10"], "+= is a shortcut for xp = xp + 10."),
    ("variables", 2, "What does a, b = b, a do?", "Swaps the two values", ["Makes both equal to a", "Makes both equal to b", "Deletes both variables"], "Python can swap two variables in one line."),
    ("variables", 2, "Which name follows Python's usual snake_case style?", "cat_count", ["CatCount", "cat-count", "Cat Count"], "Python variables are usually lowercase words joined by underscores."),
    ("variables", 3, "What does print(type(3.0)) show?", "<class 'float'>", ["<class 'int'>", "<class 'str'>", "3.0"], "A number with a decimal point is a float."),
    # numbers
    ("numbers", 1, "What is 7 // 2?", "3", ["3.5", "4", "2"], "// is floor division: it drops the decimal part."),
    ("numbers", 1, "What is 7 % 3?", "1", ["2", "0", "3"], "% gives the remainder: 7 = 2 x 3 + 1."),
    ("numbers", 1, "What is 2 ** 5?", "32", ["10", "25", "7"], "** is the power operator: 2 x 2 x 2 x 2 x 2."),
    ("numbers", 1, "What is 10 / 4?", "2.5", ["2", "3", "2.0"], "/ always does real division and returns a float."),
    ("numbers", 2, "What is 2 + 3 * 4?", "14", ["20", "24", "9"], "Multiplication happens before addition."),
    ("numbers", 2, "What does round(3.7) return?", "4", ["3", "3.7", "5"], "round() gives the nearest whole number."),
    ("numbers", 2, "What type does 10 / 2 give?", "float (5.0)", ["int (5)", "str", "bool"], "Division with / always returns a float."),
    ("numbers", 2, "What does abs(-5) return?", "5", ["-5", "0", "An error"], "abs() removes the minus sign."),
    ("numbers", 3, "What is -7 // 2?", "-4", ["-3", "-3.5", "4"], "Floor division rounds down toward negative infinity, so -3.5 becomes -4."),
    # strings
    ("strings", 1, "What does 'meow'.upper() return?", "'MEOW'", ["'Meow'", "'meow'", "'mEOW'"], ".upper() makes every letter a capital."),
    ("strings", 1, "What does len('garden') return?", "6", ["5", "7", "'garden'"], "len() counts the characters."),
    ("strings", 1, "What does 'ab' * 3 give?", "'ababab'", ["'ab3'", "6", "An error"], "Multiplying a string repeats it."),
    ("strings", 2, "What does ' hi '.strip() return?", "'hi'", ["' hi '", "'h i'", "'HI'"], ".strip() trims spaces from both ends."),
    ("strings", 2, "What does 'witch brew'.title() return?", "'Witch Brew'", ["'WITCH BREW'", "'Witch brew'", "'witch brew'"], ".title() capitalises each word."),
    ("strings", 2, "What is 'python'[0]?", "'p'", ["'y'", "'n'", "'python'"], "Counting starts at 0, so index 0 is the first letter."),
    ("strings", 2, "What does 'a,b,c'.split(',') return?", "['a', 'b', 'c']", ["'abc'", "['a,b,c']", "('a', 'b', 'c')"], ".split() cuts a string into a list."),
    ("strings", 3, "What does 'python'[-1] give?", "'n'", ["'p'", "'o'", "An error"], "Negative indexes count from the end."),
    ("strings", 3, "What makes print(f'{x} cats') work?", "The f before the quote", ["The curly braces alone", "Using double quotes", "Adding a comma"], "The f prefix tells Python to fill {x} with the value."),
    # input & types
    ("input", 1, "What type does input() always return?", "str (text)", ["int", "float", "bool"], "Even if you type digits, input() gives text."),
    ("input", 1, "How do you turn '5' into the number 5?", "int('5')", ["num('5')", "'5' + 0", "number('5')"], "int() converts text into a whole number."),
    ("input", 1, "What does int('3') + int('4') give?", "7", ["'34'", "34", "An error"], "Both are converted to numbers first, then added."),
    ("input", 2, "What does str(12) + '!' give?", "'12!'", ["13", "An error", "'12 !'"], "str() turns the number into text so it can be joined."),
    ("input", 2, "What happens with int('cat')?", "ValueError", ["It returns 0", "It returns None", "SyntaxError"], "'cat' can't become a number, so Python raises ValueError."),
    ("input", 2, "What does float('2.5') return?", "2.5 (a float)", ["'2.5'", "25", "An error"], "float() converts text to a decimal number."),
    ("input", 2, "What does bool(0) give?", "False", ["True", "0", "An error"], "0, empty text and empty lists count as False."),
    ("input", 3, "What does int(3.9) give?", "3", ["4", "3.9", "3.0"], "int() chops off the decimals; it does not round."),
    # booleans
    ("booleans", 1, "What does 5 == 5 give?", "True", ["False", "5", "An error"], "== asks 'are these equal?' and answers True or False."),
    ("booleans", 1, "Which operator means 'not equal'?", "!=", ["=!", "<>", "=/="], "!= is Python's not-equal check."),
    ("booleans", 1, "What is True and False?", "False", ["True", "None", "An error"], "'and' needs both sides to be True."),
    ("booleans", 1, "What is True or False?", "True", ["False", "None", "An error"], "'or' needs only one side to be True."),
    ("booleans", 2, "What is not True?", "False", ["True", "None", "0"], "not flips True to False."),
    ("booleans", 2, "What does 5 > 3 and 2 > 4 give?", "False", ["True", "None", "An error"], "5 > 3 is True but 2 > 4 is False, so 'and' gives False."),
    ("booleans", 2, "Which values count as False?", "0, '', [] and None", ["Only the word False", "Any negative number", "Anything inside quotes"], "Empty or zero-like values are 'falsy'."),
    ("booleans", 2, "What is the difference between = and ==?", "= stores a value, == compares", ["They are identical", "= compares, == stores", "== adds two values"], "One equals sign assigns; two equals signs compare."),
    ("booleans", 3, "What does 'a' < 'b' give?", "True", ["False", "An error", "None"], "Letters compare alphabetically."),
    # conditions
    ("conditions", 1, "What must end an if line?", "A colon :", ["A semicolon ;", "A period .", "Nothing"], "The colon tells Python an indented block follows."),
    ("conditions", 1, "What does elif mean?", "else if", ["end if", "equal if", "error if"], "elif checks another condition when the first one failed."),
    ("conditions", 1, "How does Python know what is inside an if block?", "Indentation", ["Curly braces", "The word end", "Parentheses"], "Indented lines belong to the block above them."),
    ("conditions", 2, "Which part runs when no if or elif matched?", "else", ["otherwise", "default", "then"], "else is the fallback."),
    ("conditions", 2, "Which line is correct?", "if x == 3:", ["if x = 3:", "if x === 3:", "if x equals 3:"], "Use == to compare; = would be assignment."),
    ("conditions", 2, "How many else blocks can one if chain have?", "One", ["Two", "As many as you like", "None"], "A chain ends with at most one else."),
    ("conditions", 2, "Are parentheses required around an if condition?", "No, they're optional", ["Yes, always", "Only for numbers", "Only with else"], "if x > 3: works fine without parentheses."),
    ("conditions", 3, "What does this print?", "B", ["A", "C", "Nothing"], "15 is not above 20, but it is above 10, so the elif runs.",
     "x = 15\nif x > 20:\n    print('A')\nelif x > 10:\n    print('B')\nelse:\n    print('C')"),
    # loops
    ("loops", 1, "What does range(3) produce?", "0, 1, 2", ["1, 2, 3", "0, 1, 2, 3", "3"], "range starts at 0 and stops before the number."),
    ("loops", 1, "What does range(1, 4) produce?", "1, 2, 3", ["1, 2, 3, 4", "0, 1, 2, 3", "2, 3, 4"], "It starts at 1 and stops before 4."),
    ("loops", 1, "Which loop repeats while a condition is True?", "while", ["for", "repeat", "until"], "while keeps going as long as its condition holds."),
    ("loops", 2, "How do you leave a loop early?", "break", ["stop", "exit", "leave"], "break jumps out of the loop immediately."),
    ("loops", 2, "What does continue do?", "Skips to the next round", ["Ends the loop", "Restarts the program", "Does nothing"], "continue skips the rest of this round and starts the next."),
    ("loops", 2, "What does range(0, 10, 2) give?", "0, 2, 4, 6, 8", ["2, 4, 6, 8, 10", "0, 2, 4, 6, 8, 10", "0, 10"], "The third number is the step."),
    ("loops", 2, "What causes an infinite loop?", "The condition never becomes False", ["Using range()", "Using break", "Using print()"], "If nothing changes the condition, the loop never ends."),
    ("loops", 3, "What is the last number range(2, 20, 5) gives?", "17", ["20", "15", "22"], "2, 7, 12, 17 - the next would be 22, which is past 20."),
    # lists
    ("lists", 1, "Which method adds an item to the end of a list?", ".append()", [".add()", ".push()", ".insert_end()"], ".append() puts the item at the end."),
    ("lists", 1, "What is the index of the first item?", "0", ["1", "-1", "first"], "Python counts from 0."),
    ("lists", 1, "What does bag[-1] give?", "The last item", ["The first item", "An error", "The second item"], "Negative indexes count from the end."),
    ("lists", 1, "What does len(['a', 'b', 'c']) return?", "3", ["2", "4", "'abc'"], "len() counts the items."),
    ("lists", 2, "What does [1, 2, 3, 4][1:3] return?", "[2, 3]", ["[1, 2, 3]", "[2, 3, 4]", "[1, 2]"], "Slices include the start index but stop before the end index."),
    ("lists", 2, "Which method removes and returns the last item?", ".pop()", [".remove()", ".delete()", ".cut()"], ".pop() takes the last item off the list."),
    ("lists", 2, "What does sorted([3, 1, 2]) return?", "[1, 2, 3]", ["[3, 2, 1]", "[3, 1, 2]", "None"], "sorted() returns a new sorted list."),
    ("lists", 2, "What does 'x' in ['x', 'y'] give?", "True", ["False", "'x'", "0"], "in checks membership."),
    ("lists", 3, "What does [1, 2, 3][::-1] give?", "[3, 2, 1]", ["[1, 2, 3]", "[2, 1]", "An error"], "A step of -1 walks backwards."),
    # tuples & sets
    ("tuples_sets", 1, "How is a tuple different from a list?", "It can't be changed", ["It can't hold numbers", "It uses {} brackets", "It is always empty"], "Tuples are immutable."),
    ("tuples_sets", 1, "Which brackets usually make a tuple?", "( )", ["[ ]", "{ }", "< >"], "Tuples use round brackets."),
    ("tuples_sets", 1, "What does len(set([1, 1, 2])) give?", "2", ["3", "1", "0"], "A set removes duplicates, leaving {1, 2}."),
    ("tuples_sets", 2, "Sets are...", "Unordered with no duplicates", ["Ordered with duplicates", "Sorted automatically", "Fixed like tuples"], "A set keeps only unique items and has no fixed order."),
    ("tuples_sets", 2, "How do you make an empty set?", "set()", ["{}", "[]", "()"], "{} makes an empty dictionary, so use set()."),
    ("tuples_sets", 2, "What does {1, 2} | {2, 3} give?", "{1, 2, 3}", ["{2}", "{1, 3}", "{1, 2, 2, 3}"], "| is union: everything from both sets."),
    ("tuples_sets", 3, "How do you write a tuple with one item?", "(5,)", ["(5)", "[5]", "{5}"], "The trailing comma is what makes it a tuple."),
    ("tuples_sets", 3, "What does {1, 2, 3} & {2, 3, 4} give?", "{2, 3}", ["{1, 4}", "{1, 2, 3, 4}", "{2, 3, 4}"], "& is intersection: only what both sets share."),
    # dicts
    ("dicts", 1, "How do you read the value for key 'name' in d?", "d['name']", ["d.name", "d(name)", "d->name"], "Put the key in square brackets."),
    ("dicts", 1, "Which brackets create a dictionary?", "{ }", ["[ ]", "( )", "< >"], "Dictionaries use curly braces with key: value pairs."),
    ("dicts", 2, "What does d.get('x', 0) return if 'x' is missing?", "0", ["An error", "None", "'x'"], ".get() returns the default instead of raising an error."),
    ("dicts", 2, "What does len({'a': 1, 'b': 2}) return?", "2", ["1", "3", "4"], "len() counts the keys."),
    ("dicts", 2, "What does d['hp'] = 10 do?", "Adds or updates the key 'hp'", ["Deletes hp", "Prints hp", "Only works if hp already exists"], "Assigning to a key creates or replaces it."),
    ("dicts", 2, "What does a for loop over a dict give you by default?", "The keys", ["The values", "Key-value pairs", "Nothing"], "Use .values() or .items() for the others."),
    ("dicts", 2, "Which method gives all the values?", ".values()", [".items()", ".keys()", ".all()"], ".values() returns the values."),
    ("dicts", 3, "What does d['missing'] do if the key isn't there?", "Raises KeyError", ["Returns None", "Returns 0", "Adds the key"], "Use .get() if you want a safe lookup."),
    # functions
    ("functions", 1, "Which keyword defines a function?", "def", ["func", "function", "define"], "def starts a function definition."),
    ("functions", 1, "What does return do?", "Sends a value back and ends the function", ["Prints the value", "Restarts the function", "Deletes the function"], "return hands a result back to the caller."),
    ("functions", 1, "In def f(a, b): what are a and b?", "Parameters", ["Returns", "Modules", "Loops"], "Parameters are the inputs a function expects."),
    ("functions", 2, "What does a function without return give back?", "None", ["0", "An empty string", "An error"], "No return means Python returns None."),
    ("functions", 2, "What does def hi(name='friend') mean?", "name has a default value", ["name is required", "name is a constant", "name can't change"], "If you don't pass name, it will be 'friend'."),
    ("functions", 2, "How do you call a function named brew?", "brew()", ["call brew", "brew", "run(brew)"], "Parentheses call the function."),
    ("functions", 2, "Why write functions?", "To reuse code", ["To make code slower", "To hide errors", "To avoid variables"], "Write once, use many times."),
    ("functions", 3, "What is lambda x: x + 1?", "A tiny unnamed function", ["A loop", "A class", "A list"], "lambda makes a small one-line function."),
    # errors
    ("errors", 1, "print(cat) with no variable named cat raises...", "NameError", ["TypeError", "ValueError", "KeyError"], "Python doesn't know the name cat."),
    ("errors", 1, "'5' + 5 raises...", "TypeError", ["ValueError", "NameError", "SyntaxError"], "You can't add text and a number."),
    ("errors", 1, "[1, 2][5] raises...", "IndexError", ["KeyError", "ValueError", "NameError"], "There is no item at position 5."),
    ("errors", 1, "Forgetting the colon after if gives...", "SyntaxError", ["NameError", "TypeError", "IndexError"], "Python can't even read the line."),
    ("errors", 2, "Which block catches errors so the program doesn't crash?", "try / except", ["if / else", "for / in", "def / return"], "Put risky code in try and the rescue in except."),
    ("errors", 2, "What does a traceback show?", "Where the error happened", ["Your score", "A fixed version of the code", "Nothing useful"], "Read it from the bottom: the last line names the error."),
    ("errors", 2, "d['x'] with no key 'x' raises...", "KeyError", ["IndexError", "NameError", "ValueError"], "The key isn't in the dictionary."),
    ("errors", 2, "What is a bug?", "A mistake in a program", ["A tiny insect in the computer", "A fast computer", "A comment"], "Finding and fixing them is called debugging."),
    ("errors", 3, "What does 10 / 0 raise?", "ZeroDivisionError", ["ValueError", "OverflowError", "TypeError"], "You can't divide by zero."),
    # modules
    ("modules", 1, "Which keyword brings in a module?", "import", ["include", "using", "require"], "import math lets you use the math module."),
    ("modules", 1, "After import math, what does math.sqrt(16) return?", "4.0", ["4", "8", "16"], "sqrt gives the square root as a float."),
    ("modules", 1, "What does random.choice(['a', 'b']) do?", "Picks one item at random", ["Sorts the list", "Returns both items", "Always returns 'a'"], "It chooses one item by chance."),
    ("modules", 2, "What is a module?", "A file of Python code you can reuse", ["A kind of loop", "A type of number", "A comment"], "Modules package code so many programs can share it."),
    ("modules", 2, "After from math import pi, how do you use pi?", "Just write pi", ["math.pi only", "import pi", "pi()"], "from ... import brings the name in directly."),
    ("modules", 2, "Which module reads and writes JSON?", "json", ["jsn", "data", "text"], "import json."),
    ("modules", 2, "What does pip do?", "Installs Python packages", ["Prints text", "Deletes files", "Runs a loop"], "pip install name downloads a package."),
    ("modules", 3, "Which standard module works with dates like today's date?", "datetime", ["calendar_utils", "clock", "dates"], "from datetime import date."),
    # oop
    ("oop", 1, "Which keyword creates a class?", "class", ["def", "object", "new"], "class Cat: starts a class."),
    ("oop", 1, "A class is like a...", "Blueprint", ["Loop", "Comment", "Number"], "Objects are built from it."),
    ("oop", 2, "What is __init__?", "The method that runs when an object is created", ["A loop", "A comment", "A module"], "It sets up a new object."),
    ("oop", 2, "What does self refer to inside a method?", "The object itself", ["The class name", "A global variable", "The module"], "It lets a method reach its own data."),
    ("oop", 2, "An object made from a class is called...", "An instance", ["A module", "A tuple", "A function"], "jiji = Cat() makes an instance."),
    ("oop", 2, "What is a method?", "A function inside a class", ["A variable outside", "A kind of loop", "A module"], "Methods describe what objects can do."),
    ("oop", 2, "What does jiji.name do?", "Reads the name attribute of jiji", ["Calls jiji", "Deletes name", "Creates a class"], "Dot notation reaches inside an object."),
    ("oop", 3, "If class Cat has __init__(self, name), how do you make one?", "Cat('Jiji')", ["new Cat('Jiji')", "Cat.make('Jiji')", "create Cat 'Jiji'"], "Call the class like a function."),
    # files
    ("files", 1, "Which mode opens a file for reading?", "'r'", ["'w'", "'a'", "'x'"], "r = read."),
    ("files", 1, "What does mode 'w' do?", "Writes, erasing old content", ["Adds to the end", "Only reads", "Closes the file"], "Careful: it wipes the file first."),
    ("files", 2, "What does mode 'a' do?", "Appends to the end", ["Erases the file", "Only reads", "Renames the file"], "a = append."),
    ("files", 2, "Why use with open(...) as f?", "It closes the file automatically", ["It makes the file faster", "It encrypts the file", "It copies the file"], "No need to remember f.close()."),
    ("files", 2, "What does f.read() return?", "The whole file as one string", ["A list of lines", "The file name", "Nothing"], "Use readlines() for a list."),
    ("files", 2, "What does f.readlines() return?", "A list of lines", ["One string", "A number", "A dictionary"], "Each line becomes an item."),
    ("files", 2, "What does a .py file contain?", "Python code", ["Pictures", "A zipped folder", "A spreadsheet"], ".py is the Python script extension."),
    ("files", 3, "When is FileNotFoundError raised?", "The file doesn't exist", ["The file is empty", "The file is too big", "The file has a long name"], "Check the path and spelling."),
    # trivia
    ("trivia", 1, "Who created Python?", "Guido van Rossum", ["Linus Torvalds", "Bill Gates", "James Gosling"], "Guido van Rossum started Python in the late 1980s."),
    ("trivia", 1, "Python is named after...", "Monty Python (a comedy group)", ["The snake", "A programmer's pet", "A Greek god"], "Guido was a fan of Monty Python's Flying Circus."),
    ("trivia", 1, "What file ending do Python scripts use?", ".py", [".pt", ".python", ".pyt"], "script.py"),
    ("trivia", 1, "How does Python group blocks of code?", "By indentation", ["With curly braces", "With begin/end", "With semicolons"], "Indentation is part of the syntax."),
    ("trivia", 2, "What does import this show?", "The Zen of Python", ["Python's version", "A joke generator", "Nothing"], "It's an Easter egg with Python's guiding principles."),
    ("trivia", 2, "What is PEP 8?", "Python's style guide", ["A Python version", "A type of loop", "A web framework"], "It describes how to format tidy Python."),
    ("trivia", 2, "Python was first released in...", "1991", ["1975", "2008", "2015"], "Python 0.9.0 came out in 1991."),
    ("trivia", 3, "Which of these is a built-in Python type?", "dict", ["hashmap", "vector", "struct"], "dict is Python's dictionary type."),
    # tkinter
    ("tkinter", 1, "Which module is Python's standard GUI toolkit?", "tkinter", ["pygui", "windowpy", "guilib"], "import tkinter as tk."),
    ("tkinter", 1, "What does mainloop() do?", "Starts the event loop that keeps the window alive", ["Closes the window", "Draws a circle", "Saves the file"], "Without it the window would flash and vanish."),
    ("tkinter", 1, "Which widget is best for drawing shapes?", "Canvas", ["Label", "Entry", "Checkbutton"], "This very garden is one big Canvas!"),
    ("tkinter", 2, "How do you make a Button run a function?", "command=function_name", ["onclick=function_name", "run=function_name", "action(function_name)"], "Pass the function without parentheses."),
    ("tkinter", 2, "What does root.after(25, f) do?", "Calls f after 25 ms without freezing the window", ["Waits 25 seconds and freezes", "Calls f 25 times", "Closes the window in 25 ms"], "It's how this garden animates every frame."),
    ("tkinter", 2, "pack, grid and place are...", "Geometry managers", ["Event types", "Colour names", "Fonts"], "They decide where widgets go."),
    ("tkinter", 2, "Which widget lets the user type one line of text?", "Entry", ["Label", "Canvas", "Frame"], "Entry is a one-line text box."),
    ("tkinter", 3, "Why is time.sleep(5) inside a button callback bad?", "It freezes the window", ["It crashes Python", "It deletes widgets", "It is faster"], "Use after() or a thread instead."),
    # gossip (game lore)
    ("gossip", 1, "Which cat sells things from a wooden cart?", "Oscar", ["Jiji", "Lily", "Alice"], "Oscar is the travelling merchant cat."),
    ("gossip", 1, "Who is the snarky black cat?", "Jiji", ["Lily", "Oscar", "Marites"], "Jiji runs your code and delivers the output."),
    ("gossip", 1, "Who flies on a broom and brews code?", "Alice", ["Lily", "Marites", "Oscar"], "Click her to open the brew pot."),
    ("gossip", 1, "Which cat shows the code line in her bubble?", "Lily", ["Jiji", "Oscar", "Alice"], "Lily reads the code line out."),
    ("gossip", 1, "What do you collect by tapping the bakery?", "Bread", ["Wishes", "Eggs", "Fireflies"], "Fresh bread!"),
    ("gossip", 1, "What happens when you tap the sun or the moon?", "Day and night flip", ["It rains", "A witch appears", "The game ends"], "Try it."),
    ("gossip", 2, "What do you get from the little well?", "A wish", ["Bread", "An egg", "A level"], "Toss a coin in."),
    ("gossip", 2, "What does Marites love most?", "Gossip and asking questions", ["Sleeping all day", "Chasing fireflies", "Baking bread"], "Psst... she knows everything."),
    ("gossip", 2, "Which secret key sequence gives bonus XP?", "Up Up Down Down Left Right Left Right B A", ["A B A B Up Down", "Left Left Right Right A A", "Down Down Up Up B B"], "That's the Konami code."),
    # cs
    ("cs", 1, "How many bits are in a byte?", "8", ["4", "16", "10"], "1 byte = 8 bits."),
    ("cs", 1, "What does CPU stand for?", "Central Processing Unit", ["Computer Personal Unit", "Central Program Utility", "Core Power Unit"], "It's the computer's brain."),
    ("cs", 1, "What is an algorithm?", "A step-by-step recipe to solve a problem", ["A kind of computer", "A programming language", "A type of error"], "Every program is built from algorithms."),
    ("cs", 1, "What does debugging mean?", "Finding and fixing mistakes", ["Adding more features", "Deleting a program", "Making code longer"], "Every coder does it daily."),
    ("cs", 2, "What is binary 101 in decimal?", "5", ["3", "6", "101"], "1 x 4 + 0 x 2 + 1 x 1 = 5."),
    ("cs", 2, "What does RAM do?", "Holds data the computer is using right now", ["Stores files forever", "Draws the screen", "Cools the CPU"], "It's short-term memory."),
    ("cs", 2, "What is binary 1010 in decimal?", "10", ["8", "12", "1010"], "8 + 2 = 10."),
    ("cs", 2, "What is HTML used for?", "Structuring web pages", ["Doing maths", "Training pets", "Compressing files"], "HTML is the skeleton of a web page."),
    ("cs", 3, "What is the largest number 8 bits can hold?", "255", ["256", "128", "127"], "2 to the power 8, minus 1."),
]

# (topic, level, statement, is_true, why)
TF = [
    ("print", 1, "print() can show several values at once.", True, "Separate them with commas."),
    ("print", 1, "Text in Python must always use double quotes.", False, "Single or double quotes both work."),
    ("variables", 1, "A variable can change its value later.", True, "That's why it's called a variable!"),
    ("variables", 1, "Variable names can contain spaces.", False, "Use underscores instead: my_cat."),
    ("variables", 2, "Cat and cat are the same variable in Python.", False, "Names are case-sensitive."),
    ("numbers", 1, "7 / 2 gives 3 in Python 3.", False, "It gives 3.5; use // to get 3."),
    ("numbers", 1, "** is the power operator.", True, "2 ** 3 is 8."),
    ("strings", 1, "You can change one letter of a string in place.", False, "Strings are immutable - build a new string instead."),
    ("strings", 1, "'5' + '5' equals '55'.", True, "+ glues strings together."),
    ("input", 1, "input() returns a number if you type digits.", False, "It always returns text."),
    ("input", 2, "int(3.9) gives 3.", True, "int() chops the decimal part."),
    ("booleans", 1, "None means the same as 0.", False, "None means 'nothing here'."),
    ("booleans", 2, "'a' < 'b' is True.", True, "Letters compare alphabetically."),
    ("conditions", 1, "An if chain can have many elif blocks.", True, "Add as many as you need."),
    ("conditions", 2, "else needs a condition.", False, "else has no condition."),
    ("loops", 1, "A for loop can go through the letters of a string.", True, "for ch in 'cat': works."),
    ("loops", 1, "range(5) includes the number 5.", False, "It stops at 4."),
    ("lists", 1, "A list can hold different types of values.", True, "Numbers, text and more can mix."),
    ("lists", 1, "Lists use curly braces { }.", False, "Lists use square brackets [ ]."),
    ("tuples_sets", 2, "You can append to a tuple.", False, "Tuples can't be changed."),
    ("tuples_sets", 1, "A set keeps duplicate values.", False, "Sets keep only unique values."),
    ("dicts", 1, "A dictionary stores key-value pairs.", True, "Like a real dictionary: word -> meaning."),
    ("dicts", 2, "d['missing'] returns None if the key is absent.", False, "It raises KeyError; d.get('missing') returns None."),
    ("functions", 1, "The code inside a function runs when it is defined.", False, "It runs when the function is called."),
    ("functions", 2, "A function can return several values at once.", True, "They come back as a tuple."),
    ("errors", 1, "Getting errors means you're bad at coding.", False, "Every programmer sees errors all the time."),
    ("errors", 2, "10 / 0 raises a ZeroDivisionError.", True, "Dividing by zero isn't allowed."),
    ("modules", 1, "You must import print before using it.", False, "print is built in."),
    ("modules", 2, "random.randint(1, 6) can return 6.", True, "randint includes both ends."),
    ("oop", 1, "One class can make many objects.", True, "A blueprint can build many houses."),
    ("oop", 3, "self is a reserved keyword in Python.", False, "It's a strong convention, not a keyword."),
    ("files", 2, "Opening a file with 'w' keeps its old content.", False, "'w' erases it first; use 'a' to add."),
    ("files", 1, "with open(...) closes the file for you.", True, "That's the point of with."),
    ("trivia", 1, "Python is only used to build websites.", False, "It's used for data, games, AI, robots and more."),
    ("trivia", 1, "Python 3 is the current major version of Python.", True, "Python 2 is retired."),
    ("tkinter", 1, "tkinter comes with most Python installs.", True, "It's part of the standard library."),
    ("tkinter", 3, "Calling time.sleep() inside a Tk callback keeps the window responsive.", False, "It freezes the window; use after() instead."),
    ("gossip", 1, "Fireflies come out at night.", True, "Tap them for a Firefly!"),
    ("gossip", 1, "Alice rides a skateboard.", False, "She rides a broom!"),
    ("cs", 1, "Binary uses only the digits 0 and 1.", True, "Bits are on or off."),
    ("cs", 2, "A compiler and an interpreter work in exactly the same way.", False, "A compiler translates everything first; an interpreter runs line by line."),
]

# (topic, level, prompt, answer, [other accepted answers], why, case_sensitive)
TYPE = [
    ("print", 1, "Type the function that shows text on the screen:", "print", ["print()"], "print() is how Python talks to you.", False),
    ("variables", 1, "Type the symbol that stores a value in a variable:", "=", [], "x = 5 stores 5 in x.", True),
    ("numbers", 2, "Type the operator for 'to the power of':", "**", [], "2 ** 3 is 8.", True),
    ("strings", 1, "Type the method (name only) that makes text UPPERCASE:", "upper", [".upper()", "upper()", ".upper"], "'meow'.upper() gives 'MEOW'.", False),
    ("input", 1, "Type the function that reads what the user types:", "input", ["input()"], "name = input('Name? ')", False),
    ("booleans", 1, "Type the keyword that flips True to False:", "not", [], "not True is False.", False),
    ("conditions", 1, "Type the keyword that means 'else if':", "elif", [], "elif checks another condition.", False),
    ("loops", 1, "Type the keyword that exits a loop early:", "break", [], "break jumps out of the loop.", False),
    ("lists", 1, "Type the list method (name only) that adds to the end:", "append", [".append()", "append()", ".append"], "bag.append('leaf')", False),
    ("tuples_sets", 2, "Type the function that makes a set from a list:", "set", ["set()"], "set([1, 1, 2]) gives {1, 2}.", False),
    ("dicts", 2, "Type the dictionary method (name only) that reads a key with a safe default:", "get", [".get()", "get()", ".get"], "d.get('x', 0)", False),
    ("functions", 1, "Type the keyword that defines a function:", "def", [], "def brew(): ...", False),
    ("errors", 1, "Type the name of the error you get from int('cat'):", "ValueError", [], "The text isn't a valid number.", False),
    ("errors", 1, "Type the name of the error for using a variable that doesn't exist:", "NameError", [], "Python doesn't know that name.", False),
    ("modules", 1, "Type the keyword that brings in a module:", "import", [], "import math", False),
    ("oop", 1, "Type the keyword that creates a class:", "class", [], "class Cat:", False),
    ("files", 2, "Type the mode letter for reading a file:", "r", ["'r'", '"r"'], "open('notes.txt', 'r')", False),
    ("trivia", 2, "Type the last name of Python's creator:", "van Rossum", ["rossum", "guido van rossum", "guido"], "Guido van Rossum.", False),
    ("tkinter", 2, "Type the method (name only) that starts Tk's event loop:", "mainloop", ["mainloop()", ".mainloop()", "root.mainloop()"], "root.mainloop()", False),
    ("gossip", 1, "Type the name of the witch cat who brews code:", "Alice", [], "Alice and her broom!", False),
    ("cs", 1, "Type how many bits are in a byte (a number):", "8", ["eight"], "1 byte = 8 bits.", False),
]


def _build_curated():
    out = {t: [] for t in ALL_TOPIC_IDS}
    for row in MC:
        topic, lv, q, right, wrong, why = row[:6]
        code = row[6] if len(row) > 6 else ""
        out[topic].append(dict(topic=topic, level=lv, type="mc", q=q, code=code, why=why,
                               options=[right] + list(wrong), answer=0))
    for topic, lv, stmt, truth, why in TF:
        out[topic].append(dict(topic=topic, level=lv, type="tf", q=stmt, code="", why=why,
                               options=["True", "False"], answer=0 if truth else 1))
    for topic, lv, prompt, ans, alts, why, cs in TYPE:
        out[topic].append(dict(topic=topic, level=lv, type="type", q=prompt, code="", why=why,
                               answer=ans, alts=alts, exact=cs))
    return out


CURATED = _build_curated()


def curated_count():
    return sum(len(v) for v in CURATED.values())


# ---------------------------------------------------------------- GENERATORS --
WORDS = ["garden", "kitten", "bakery", "witch", "lantern", "meadow", "pumpkin", "moonlight",
         "cauldron", "whisker", "sparkle", "dragon", "cookie", "python", "jiji", "lily",
         "oscar", "marites", "potion", "feather"]
ITEMS = ["bread", "egg", "leaf", "herb", "moss", "dew", "star", "coin"]


def _ints(rng, n, lo=1, hi=9):
    return [rng.randint(lo, hi) for _ in range(n)]


def _structured_distractors(s):
    """Wrong answers for list / tuple / dict / set outputs that look like real mistakes."""
    try:
        val = ast.literal_eval(s)
    except Exception:
        return None
    out = []

    def add(v):
        r = repr(v)
        if r != s and r not in out:
            out.append(r)

    if isinstance(val, (list, tuple)) and val:
        L, ctor = list(val), type(val)
        if len(L) >= 2:
            add(ctor(L[::-1]))
            add(ctor(L[1:]))
            add(ctor(L[:-1]))
        for i, x in enumerate(L):
            if isinstance(x, int) and not isinstance(x, bool):
                add(ctor(L[:i] + [x + 1] + L[i + 1:]))
                break
        try:
            add(ctor(sorted(L)))
        except Exception:
            pass
        add(ctor(L + L[:1]))
    elif isinstance(val, dict) and val:
        ks = list(val)
        d2 = dict(val)
        d2.pop(ks[-1])
        add(d2)
        d3 = dict(val)
        d3[ks[0]] = d3[ks[0]] + 1 if isinstance(d3[ks[0]], int) else d3[ks[0]]
        add(d3)
        add(list(val.values()))
        add(ks)
    elif isinstance(val, set) and val:
        L = sorted(val, key=str)
        add(set(L[1:]) or {0})
        add(set(L) | {"extra"} if isinstance(L[0], str) else set(L) | {max(L) + 1})
    return out


def make_distractors(out, rng):
    """Plausible wrong answers for an output string `out`."""
    cands = []

    def add(x):
        x = str(x)
        if x and x != out and x not in cands:
            cands.append(x)

    if out in ("True", "False"):
        return ["False" if out == "True" else "True", "None", "It raises an error"]
    if out == "None":
        return ["0", "It raises an error", "Nothing is printed"]
    s = out
    structured = s[:1] in "[{(" and s[-1:] in "]})"
    if structured:
        for d in (_structured_distractors(s) or []):
            add(d)
    elif re.fullmatch(r"-?\d+", s):
        n = int(s)
        for v in (n + 1, n - 1, n + 2, n * 2, -n, n + 10, n - 2):
            add(v)
    elif re.fullmatch(r"-?\d+\.\d+", s):
        f = float(s)
        for v in (round(f + 1, 2), round(f - 1, 2), int(f), round(f * 2, 2), round(f / 2, 2), int(f) + 1):
            add(v)
    else:
        toks = s.split(" ")
        if len(toks) > 1 and "\n" not in s:
            add(" ".join(reversed(toks)))
            add(" ".join(toks[:-1]))
            add("".join(toks))
        if "\n" in s:
            lines = s.split("\n")
            add("\n".join(reversed(lines)))
            add("\n".join(lines[:-1]))
            add(" ".join(lines))
        if re.search(r"[A-Za-z]", s) and "\n" not in s and not s.startswith("<class"):
            add(s.upper())
            add(s.lower())
            add(s.title())
            add(s[::-1] if len(s) <= 12 else s[1:])
            add(s[:-1])
            add(s + s[-1])
        if s.startswith("<class"):
            for t in ("int", "float", "str", "bool", "list"):
                add(f"<class '{t}'>")
    rng.shuffle(cands)
    out_list = cands[:3]
    for p in ["It raises an error", "None", "0", "Nothing is printed"]:
        if len(out_list) >= 3:
            break
        if p != out and p not in out_list:
            out_list.append(p)
    return out_list


def _tidy_output(out):
    lines = [ln.rstrip() for ln in out.strip("\n").split("\n")]
    return "\n".join(lines).strip()


def _out_q(topic, lv, code, rng, intro="What does this code print?", why=None):
    out, ok = execute_python_snippet(code)
    if not ok:
        return None
    out = _tidy_output(out)
    if not out or len(out) > 48 or len(out.split("\n")) > 4:
        return None
    base = dict(topic=topic, level=lv, q=intro, code=code, gen=True)
    explain = why or ("Python prints: " + out.replace("\n", "  /  "))
    if lv >= 2 and "\n" not in out and 1 <= len(out) <= 12 and rng.random() < 0.3:
        base.update(type="type", answer=out, alts=[], exact=True, why=explain,
                    q="Type exactly what this code prints:")
        return base
    disp = lambda t: t.replace("\n", "  /  ")
    options = [disp(out)] + [disp(d) for d in make_distractors(out, rng)]
    options = list(dict.fromkeys(options))
    while len(options) < 4:
        options.append(rng.choice(["Nothing", "Garden", "Meow", "It raises an error"]) + " " * len(options))
    base.update(type="mc", options=options[:4], answer=0, why=explain)
    return base


# --- print
def g_print_sep(rng, lv):
    items = rng.sample(WORDS, 2 + (lv > 1))
    sep = rng.choice([" * ", "-", "/", " + ", "|", ", "])
    return _out_q("print", lv, "print(" + ", ".join(repr(i) for i in items) + ", sep=%r)" % sep, rng)


def g_print_end(rng, lv):
    a, b = rng.sample(WORDS, 2)
    return _out_q("print", lv, "print(%r, end=%r)\nprint(%r)" % (a, rng.choice(["!", "?", "...", "-"]), b), rng)


def g_print_math(rng, lv):
    a, b, c = _ints(rng, 3, 2, 12)
    expr = (f"{a} + {b}", f"{a} * {b} + {c}", f"({a} + {b}) * {c} - {a}")[lv - 1]
    return _out_q("print", lv, "print(%r, %s)" % (rng.choice(WORDS), expr), rng)


def g_print_repeat(rng, lv):
    return _out_q("print", lv, "print(%r * %d)" % (rng.choice(WORDS), rng.randint(2, 3)), rng)


# --- variables
def g_var_chain(rng, lv):
    a, b, c = _ints(rng, 3, 2, 9)
    lines = [f"n = {a}", f"n += {b}"]
    if lv >= 2:
        lines.append(f"n *= {c}")
    if lv >= 3:
        lines.append(f"n -= {rng.randint(1, 5)}")
    lines.append("print(n)")
    return _out_q("variables", lv, "\n".join(lines), rng)


def g_var_swap(rng, lv):
    x, y = rng.sample(WORDS, 2)
    return _out_q("variables", lv, "a = %r\nb = %r\na, b = b, a\nprint(a, b)" % (x, y), rng)


def g_var_copy(rng, lv):
    a, b = rng.sample(range(1, 50), 2)
    return _out_q("variables", max(lv, 2), f"n = {a}\nm = n\nn = {b}\nprint(m, n)", rng)


def g_var_fstring(rng, lv):
    return _out_q("variables", lv, "item = %r\nqty = %d\nprint(f'{qty}x {item}')" % (rng.choice(WORDS), rng.randint(2, 9)), rng)


# --- numbers
def g_num_expr(rng, lv):
    a, b, c = _ints(rng, 3, 2, 12)
    if lv < 3:
        expr = rng.choice([f"{a} + {b} * {c}", f"({a} + {b}) * {c}", f"{a * b} - {c}"])
    else:
        expr = rng.choice([f"{a} + {b} * {c} - {a}", f"({a} + {b}) * {c} - {b}", f"{a * c} // {b} + {c}"])
    return _out_q("numbers", lv, f"print({expr})", rng)


def g_num_ops(rng, lv):
    a, b = rng.randint(10, 60), rng.randint(3, 9)
    ops = ["//", "%"] + (["/"] if lv >= 2 else [])
    return _out_q("numbers", lv, f"print({a} {rng.choice(ops)} {b})", rng)


def g_num_round(rng, lv):
    x = round(rng.uniform(1, 20), 3)
    return _out_q("numbers", max(lv, 2), f"print(round({x}, {rng.choice([0, 1, 2])}))", rng)


def g_num_agg(rng, lv):
    lst = _ints(rng, 4, 1, 50)
    return _out_q("numbers", lv, f"print({rng.choice(['max', 'min', 'sum'])}({lst}))", rng)


def g_num_pow(rng, lv):
    return _out_q("numbers", lv, f"print({rng.randint(2, 9)} ** {rng.randint(2, 4)})", rng)


# --- strings
def g_str_method(rng, lv):
    w = rng.choice(WORDS)
    ex = [f"{w!r}.upper()", f"{w!r}.title()", f"len({w!r})", f"{w!r}[0]", f"{w!r}[-1]", f"{w!r} * 2"]
    if lv >= 2:
        ex += [f"{w!r}[1:4]", f"{w!r}.replace({w[0]!r}, '*')", f"{w!r}.count({w[1]!r})",
               f"{w!r}[::-1]", f"{w!r}.startswith({w[:2]!r})"]
    if lv >= 3:
        ex += [f"{w!r}[1:-1].upper()", f"{w!r}.find({w[-1]!r})", f"'-'.join({w!r}[:3])"]
    return _out_q("strings", lv, f"print({rng.choice(ex)})", rng)


def g_str_concat(rng, lv):
    a, b = rng.sample(WORDS, 2)
    if lv == 1:
        code = f"print({a!r} + ' ' + {b!r})"
    else:
        code = f"raw = '  {a} {b}  '\nprint(raw.strip().title())"
    return _out_q("strings", lv, code, rng)


def g_str_split(rng, lv):
    ws = rng.sample(WORDS, 3)
    expr = rng.choice([f"{' '.join(ws)!r}.split()", f"len({' '.join(ws)!r}.split())"])
    return _out_q("strings", lv, f"print({expr})", rng)


# --- input & types
def g_in_conv(rng, lv):
    a, b = rng.randint(2, 40), rng.randint(2, 40)
    opts = [f"print(int('{a}') + int('{b}'))", f"print('{a}' + '{b}')", f"print(str({a}) + str({b}))",
            f"print(float('{a}.5') + 1)", f"print(int({a}.9))", f"print(type({a}))",
            f"print(type('{a}'))", f"print(type({a}.0))"]
    if lv >= 3:
        opts.append("print(bool(%s))" % rng.choice(["0", "1", "''", "'cat'", "[]", "[0]", "None", "0.0"]))
    return _out_q("input", lv, rng.choice(opts), rng)


# --- booleans
def g_bool_cmp(rng, lv):
    a, b = rng.randint(1, 20), rng.randint(1, 20)
    expr = f"{a} {rng.choice(['==', '!=', '<', '>', '<=', '>='])} {b}"
    if lv >= 2:
        expr += f" {rng.choice(['and', 'or'])} {rng.randint(1, 20)} {rng.choice(['<', '>'])} {rng.randint(1, 20)}"
    if lv >= 3:
        expr = f"not ({expr})"
    return _out_q("booleans", lv, f"print({expr})", rng)


def g_bool_truthy(rng, lv):
    val = rng.choice(["0", "1", "''", "'cat'", "[]", "[0]", "None", "0.0", "-1"])
    return _out_q("booleans", max(lv, 2), f"print(bool({val}))", rng)


def g_bool_logic(rng, lv):
    x, y = rng.choice([True, False]), rng.choice([True, False])
    expr = rng.choice(["a and b", "a or b", "not a", "a and not b", "not (a or b)"])
    return _out_q("booleans", lv, f"a = {x}\nb = {y}\nprint({expr})", rng)


# --- conditions
def g_cond_ternary(rng, lv):
    n, t = rng.randint(1, 100), rng.randint(20, 80)
    if lv == 1:
        code = f"score = {n}\nprint('Pass' if score >= {t} else 'Try again')"
    elif lv == 2:
        code = f"score = {n}\nprint('Gold' if score >= 90 else ('Silver' if score >= {t} else 'Bronze'))"
    else:
        code = (f"n = {n}\nif n % 2 == 0:\n    print('even')\nelif n > {t}:\n    print('big odd')\n"
                "else:\n    print('small odd')")
    return _out_q("conditions", lv, code, rng)


def g_cond_chain(rng, lv):
    x = rng.randint(1, 30)
    a, b = sorted(rng.sample(range(5, 28), 2))
    code = (f"x = {x}\nif x > {b}:\n    print('high')\nelif x > {a}:\n    print('mid')\nelse:\n    print('low')")
    return _out_q("conditions", lv, code, rng)


# --- loops
def g_loop_range(rng, lv):
    a = rng.randint(0, 5)
    b = a + rng.randint(3, 7)
    s = rng.choice([1, 2, 3]) if lv > 1 else 1
    return _out_q("loops", lv, f"print(*range({a}, {b}, {s}))" if s != 1 else f"print(*range({a}, {b}))", rng)


def g_loop_sum(rng, lv):
    n = rng.randint(3, 8)
    if lv == 1:
        code = f"print(sum(range({n})))"
    else:
        code = f"total = 0\nfor i in range({n}):\n    total += i\nprint(total)"
    return _out_q("loops", lv, code, rng)


def g_loop_count(rng, lv):
    a = rng.randint(0, 4)
    return _out_q("loops", lv, f"print(len(range({a}, {a + rng.randint(5, 12)}, {rng.choice([1, 2, 3])})))", rng)


def g_loop_chars(rng, lv):
    return _out_q("loops", lv, "for ch in %r: print(ch, end='-')" % rng.choice(WORDS)[:4], rng)


def g_loop_while(rng, lv):
    return _out_q("loops", max(lv, 2), f"n = {rng.randint(3, 9)}\nwhile n > 0:\n    n -= {rng.choice([2, 3])}\nprint(n)", rng)


def g_loop_comp(rng, lv):
    k, n = rng.randint(2, 5), rng.randint(3, 5)
    if lv < 3:
        code = f"print([i * {k} for i in range({n})])"
    else:
        code = f"print([i for i in range({n * 2}) if i % {k} == 0])"
    return _out_q("loops", lv, code, rng)


# --- lists
def g_list_index(rng, lv):
    items = rng.sample(WORDS, 4)
    idx = rng.choice([0, 1, 2, 3, -1, -2])
    return _out_q("lists", lv, f"bag = {items!r}\nprint(bag[{idx}])", rng)


def g_list_append(rng, lv):
    items = rng.sample(WORDS, 4)
    return _out_q("lists", lv, f"bag = {items[:3]!r}\nbag.append({items[3]!r})\nprint(len(bag), bag[-1])", rng)


def g_list_slice(rng, lv):
    nums = sorted(rng.sample(range(1, 30), 5))
    a = rng.randint(0, 2)
    b = rng.randint(a + 1, 5)
    return _out_q("lists", max(lv, 2), f"nums = {nums}\nprint(nums[{a}:{b}])", rng)


def g_list_ops(rng, lv):
    nums = rng.sample(range(1, 30), 4)
    ex = ["sorted(nums)", "nums[::-1]", "max(nums)", "min(nums)", "sum(nums)", "len(nums)"]
    return _out_q("lists", lv, f"nums = {nums}\nprint({rng.choice(ex)})", rng)


def g_list_pop(rng, lv):
    items = rng.sample(WORDS, 3)
    return _out_q("lists", max(lv, 2), f"bag = {items!r}\nx = bag.pop()\nprint(x, len(bag))", rng)


def g_list_in(rng, lv):
    items = rng.sample(WORDS, 3)
    probe = rng.choice(items + [w for w in WORDS if w not in items][:2])
    return _out_q("lists", lv, f"print({probe!r} in {items!r})", rng)


# --- tuples & sets
def g_ts_set(rng, lv):
    nums = [rng.randint(1, 5) for _ in range(6)]
    ex = [f"len(set({nums}))", f"sorted(set({nums}))"]
    return _out_q("tuples_sets", lv, f"print({rng.choice(ex)})", rng)


def g_ts_tuple(rng, lv):
    t = tuple(_ints(rng, 3, 1, 9))
    ex = [f"spot[{rng.choice([0, 1, 2, -1])}]", "sum(spot)", "len(spot)", "max(spot)"]
    return _out_q("tuples_sets", lv, f"spot = {t!r}\nprint({rng.choice(ex)})", rng)


def g_ts_ops(rng, lv):
    a, b = set(rng.sample(range(1, 8), 4)), set(rng.sample(range(1, 8), 4))
    return _out_q("tuples_sets", max(lv, 2), f"a = {a!r}\nb = {b!r}\nprint(sorted(a {rng.choice(['&', '|', '-'])} b))", rng)


# --- dicts
def g_dict_get(rng, lv):
    keys = rng.sample(ITEMS, 3)
    d = {k: rng.randint(1, 9) for k in keys}
    q = rng.choice(keys)
    miss = rng.choice([i for i in ITEMS if i not in keys])
    ex = [f"d[{q!r}]", f"d.get({q!r}, 0)", f"d.get({miss!r}, 0)", "len(d)", "sum(d.values())", f"{q!r} in d"]
    if lv >= 2:
        ex += ["list(d.keys())", "max(d.values())"]
    return _out_q("dicts", lv, f"d = {d!r}\nprint({rng.choice(ex)})", rng)


def g_dict_update(rng, lv):
    keys = rng.sample(ITEMS, 3)
    d = {k: rng.randint(1, 9) for k in keys[:2]}
    return _out_q("dicts", max(lv, 2), f"d = {d!r}\nd[{keys[2]!r}] = {rng.randint(1, 9)}\nprint(len(d))", rng)


# --- functions
def g_fn_def(rng, lv):
    a, b, k = _ints(rng, 3, 2, 9)
    forms = [f"def f(x):\n    return x * {k}\nprint(f({a}))",
             f"def add(a, b):\n    return a + b\nprint(add({a}, {b}))",
             f"double = lambda n: n * 2\nprint(double({a}))"]
    if lv >= 2:
        forms += [f"def f(x, y={k}):\n    return x + y\nprint(f({a}), f({a}, {b}))"]
    if lv >= 3:
        forms += ["def hi():\n    print('hi')\nx = hi()\nprint(x)",
                  f"def f(n):\n    if n > {b}:\n        return 'big'\n    return 'small'\nprint(f({a}))"]
    return _out_q("functions", lv, rng.choice(forms), rng)


# --- errors: run the code, name the exception it really raises
ERR_NAMES = ["NameError", "TypeError", "ValueError", "KeyError", "IndexError", "ZeroDivisionError",
             "AttributeError", "SyntaxError"]


def g_err_kind(rng, lv):
    w = rng.choice(WORDS)
    n = rng.randint(3, 9)
    snippets = [
        f"bag = [1, 2, 3]\nprint(bag[{n}])",
        f"stock = {{'bread': 2}}\nprint(stock[{w!r}])",
        f"print({n} / 0)",
        f"print(int({w!r}))",
        f"print({w!r} + {n})",
        f"print({w})",
        f"x = None\nprint(x.upper())",
        f"print(len({n}))",
        f"print({w!r}.fly())",
        f"print({n} % 0)",
    ]
    if lv >= 2:
        snippets += [f"print(float({w!r}))", f"print([1, 2][{w!r}])", f"print({n} + [1])"]
    code = rng.choice(snippets)
    out, ok = execute_python_snippet(code)
    if ok:
        return None
    name = out.split(":")[0].strip()
    if name not in ERR_NAMES:
        return None
    wrong = rng.sample([e for e in ERR_NAMES if e != name], 3)
    return dict(topic="errors", level=lv, type="mc", q="Which error does this code raise?", code=code,
                options=[name] + wrong, answer=0, gen=True,
                why=f"Python reports: {out}")


# --- modules
def g_mod_math(rng, lv):
    x = round(rng.uniform(2, 40), 1)
    sq = rng.choice([4, 9, 16, 25, 36, 49, 64])
    ex = [f"math.floor({x})", f"math.ceil({x})", f"math.sqrt({sq})", f"round(math.pi, {rng.choice([1, 2, 3])})",
          f"math.factorial({rng.randint(3, 6)})"]
    return _out_q("modules", lv, f"import math\nprint({rng.choice(ex)})", rng)


def g_mod_misc(rng, lv):
    nums = _ints(rng, 4, 1, 30)
    ex = [f"import statistics\nprint(statistics.mean({nums}))", "import string\nprint(string.ascii_lowercase[:5])",
          f"import random\nprint(random.choice([{nums[0]}]))", f"import math\nprint(math.gcd({nums[0] * 3}, {nums[0] * 6}))"]
    return _out_q("modules", lv, rng.choice(ex), rng)


# --- classes and objects
def g_oop_cat(rng, lv):
    a, b = rng.sample(WORDS, 2)
    n = rng.randint(2, 9)
    lines = ["class Cat:", "    def __init__(self, name, lives=9):", "        self.name = name",
             "        self.lives = lives", "    def lose(self):", f"        self.lives -= {rng.randint(1, 3)}"]
    code = "\n".join(lines) + f"\nc = Cat({a!r})\nc.lose()\nprint(c.name, c.lives)"
    if lv >= 2:
        code += f"\nd = Cat({b!r}, {n})\nprint(d.lives)"
    return _out_q("oop", lv, code, rng)


# --- computer basics: binary
def g_cs_binary(rng, lv):
    n = rng.randint(3, 15 if lv == 1 else 63)
    if rng.random() < 0.5:
        q, right = f"What is binary {bin(n)[2:]} in decimal?", str(n)
        wrong = [str(n + d) for d in rng.sample([-3, -2, -1, 1, 2, 3, 4], 3)]
    else:
        q, right = f"What is decimal {n} in binary?", bin(n)[2:]
        wrong = set()
        while len(wrong) < 3:
            m = n + rng.choice([-3, -2, -1, 1, 2, 3])
            if m > 0 and bin(m)[2:] != right:
                wrong.add(bin(m)[2:])
        wrong = list(wrong)
    return dict(topic="cs", level=lv, type="mc", q=q, code="", options=[right] + wrong, answer=0, gen=True,
                why=f"{n} in binary is {bin(n)[2:]}.")


GENERATORS = {
    "print": [g_print_sep, g_print_end, g_print_math, g_print_repeat],
    "variables": [g_var_chain, g_var_swap, g_var_copy, g_var_fstring],
    "numbers": [g_num_expr, g_num_ops, g_num_round, g_num_agg, g_num_pow],
    "strings": [g_str_method, g_str_concat, g_str_split],
    "input": [g_in_conv],
    "booleans": [g_bool_cmp, g_bool_truthy, g_bool_logic],
    "conditions": [g_cond_ternary, g_cond_chain],
    "loops": [g_loop_range, g_loop_sum, g_loop_count, g_loop_chars, g_loop_while, g_loop_comp],
    "lists": [g_list_index, g_list_append, g_list_slice, g_list_ops, g_list_pop, g_list_in],
    "tuples_sets": [g_ts_set, g_ts_tuple, g_ts_ops],
    "dicts": [g_dict_get, g_dict_update],
    "functions": [g_fn_def],
    "errors": [g_err_kind],
    "modules": [g_mod_math, g_mod_misc],
    "oop": [g_oop_cat],
    "cs": [g_cs_binary],
}


def _lesson_gen(topic):
    """Questions built from the actual lesson examples of this topic."""
    pool = []
    for cat, subs in CURRICULUM.items():
        for sub, items in subs.items():
            if SUB_TO_TOPIC.get(sub) == topic:
                pool.extend(items)
    if not pool:
        return None

    def gen(rng, lv):
        tier, title, code, desc = rng.choice(pool)
        lvl = {"Simple": 1, "Average": 2, "Complex": 3}.get(tier, lv)
        q = _out_q(topic, lvl, code.replace("; ", "\n"), rng, why=desc)
        if q:
            q["q"] = f"Lesson '{title}' - what does this print?" if q["type"] == "mc" else q["q"]
        return q
    return gen


for _t in ALL_TOPIC_IDS:
    _g = _lesson_gen(_t)
    if _g:
        GENERATORS.setdefault(_t, []).append(_g)


def lesson_question(info, rng=None):
    """A 'what does the lesson on screen print?' question for the current lesson."""
    rng = rng or random.Random()
    code = (info or {}).get("code", "")
    if not code:
        return None
    topics = topics_for_category(info.get("category", ""))
    q = _out_q(topics[0], 1, code.replace("; ", "\n"), rng,
               intro="Warm-up from your lesson: what does this print?",
               why=info.get("explanation") or None)
    if q and q["type"] == "type":
        q = None
    return q


# ----------------------------------------------------------------- SESSIONS --
def finalize(q, rng):
    """Copy a question and shuffle its options (the right answer moves with its text)."""
    q = copy.deepcopy(q)
    if q["type"] == "mc":
        right = q["options"][q["answer"]]
        opts = q["options"][:]
        rng.shuffle(opts)
        q["options"] = opts
        q["answer"] = opts.index(right)
    return q


def check_typed(q, text):
    text = (text or "").strip()
    if not text:
        return False
    accepted = [q["answer"]] + list(q.get("alts", []))
    if q.get("exact"):
        return any(text == a for a in accepted)
    norm = lambda s: re.sub(r"\s+", " ", s.strip().lower())
    return any(norm(text) == norm(a) for a in accepted)


def correct_text(q):
    return q["answer"] if q["type"] == "type" else q["options"][q["answer"]]


def _pick_level(rng, target):
    if target is None:
        return rng.choices([1, 2, 3], weights=[30, 45, 25])[0]
    r = rng.random()
    if r < 0.7:
        return target
    return max(1, min(3, target + rng.choice([-1, 1])))


def _topic_stream(topic, rng, target):
    cur = CURATED.get(topic, [])[:]
    rng.shuffle(cur)
    if target:
        cur.sort(key=lambda q: abs(q["level"] - target))
    gens = GENERATORS.get(topic, [])
    ci = 0
    while True:
        took = False
        if ci < len(cur):
            yield cur[ci]
            ci += 1
            took = True
        if gens:
            for _ in range(10):
                q = rng.choice(gens)(rng, _pick_level(rng, target))
                if q:
                    yield q
                    took = True
                    break
        if not took:
            return


def build_session(topics, n, difficulty="mixed", rng=None, extra=None, first=None):
    """Return up to n finalised question dicts for the chosen topics.

    extra: ready-made questions (e.g. from Gemini) mixed in at random positions.
    first: questions that must open the quiz (e.g. the current-lesson warm-up).
    """
    rng = rng or random.Random()
    topics = [t for t in (topics or []) if t in CURATED] or ALL_TOPIC_IDS[:]
    target = {"easy": 1, "medium": 2, "hard": 3}.get(difficulty)
    extra = list(extra or [])[:n]
    first = list(first or [])
    want = max(0, n - len(extra) - len(first))
    seen, picked = set(), []

    def push(q):
        k = (q["q"], q.get("code", ""))
        if k in seen:
            return False
        seen.add(k)
        picked.append(q)
        return True

    for q in first + extra:
        seen.add((q["q"], q.get("code", "")))

    streams = [_topic_stream(t, rng, target) for t in topics]
    pulls, limit = 0, max(60, want * 40)
    while len(picked) < want and streams and pulls < limit:
        for st in streams[:]:
            if len(picked) >= want:
                break
            try:
                q = next(st)
            except StopIteration:
                streams.remove(st)
                continue
            pulls += 1
            push(q)
    if len(picked) < want:  # not enough in the chosen topics: top up from every other topic
        more = [_topic_stream(t, rng, target) for t in ALL_TOPIC_IDS if t not in topics]
        rng.shuffle(more)
        while len(picked) < want and more and pulls < limit * 2:
            for st in more[:]:
                if len(picked) >= want:
                    break
                try:
                    q = next(st)
                except StopIteration:
                    more.remove(st)
                    continue
                pulls += 1
                push(q)
    rng.shuffle(picked)
    body = [finalize(q, rng) for q in picked]
    for q in extra:
        body.insert(rng.randint(0, len(body)), finalize(q, rng))
    return [finalize(q, rng) for q in first] + body


# ====================================================================================================
# ===== SECTION: quiz.py
# ====================================================================================================
"""quiz.py - Marites' Gossip Quiz: a Kahoot-style game window.

Pick topics -> answer against the clock (faster = more points) -> race the garden cats on a
leaderboard -> earn XP. Questions come from the built-in bank, from code that is really run in the
sandbox, and (optionally) from Gemini through Oscar's API key.
"""
import math
import queue
import random
import threading
import time
import tkinter as tk

import sandbox_game as _fn
from sandbox_game import OUT, GOLD, CREAM, MINT, SKY_ACCENT, mix, rrect, outlined
Q = _Section(globals())

BG = "#2a1233"
PANEL = "#3d1c4a"
PANEL_LT = "#552766"
PINK = "#ff6fa5"
INK = "#1d0c24"
ANS_COLORS = ["#e8384f", "#2f80ed", "#e0a100", "#2a9d3f"]
ANS_NAMES = ["A", "B", "C", "D"]
COUNTS = [5, 10, 20, 50, 100]
DIFFS = [("easy", "Easy"), ("medium", "Medium"), ("hard", "Hard"), ("mixed", "Mixed")]
SPEEDS = [("chill", "Chill", 1.6), ("normal", "Normal", 1.0), ("blitz", "Blitz", 0.6)]
RIVALS = [
    dict(name="Jiji", color="#3a3a52", acc=0.80, speed=0.38),
    dict(name="Lily", color="#fffaf2", acc=0.86, speed=0.62),
    dict(name="Oscar", color="#f4a259", acc=0.72, speed=0.50),
    dict(name="Alice", color="#c77dff", acc=0.92, speed=0.46),
]
RIGHT_LINES = ["Ay, galing! You know your stuff!", "Tea! That's the right answer!", "Wow, sis! Spot on!",
               "Correct! The gossip is true!", "Sana all matalino!", "Ding ding! Nice one!"]
FAST_LINES = ["So fast! Grabe!", "Lightning paws! Zoom!"]
STREAK_LINES = ["{n} in a row! You're on fire!", "{n} straight! Hot hot hot!"]
WRONG_LINES = ["Ay naku, not that one.", "Close, but no cookie.", "Even Jiji misses some. Don't tell him!",
               "Oops! Read the answer, then we move on.", "Charot... that was tricky."]
TIME_LINES = ["Time's up! I was waiting, sis.", "Tick tock! The gossip got cold."]
IDLE_LINES = ["Psst... think carefully!", "Hmm, juicy question, no?", "Take your time. Joke! Hurry up!",
              "I know the answer. I won't tell. Charot!"]


def short(txt, n):
    txt = str(txt)
    return txt if len(txt) <= n else txt[: n - 1] + "…"


class QuizWindow(tk.Toplevel):
    def __init__(self, master, field, save, info_fn=None, on_reward=None, on_close=None):
        super().__init__(master)
        winfx.prepare(self)
        self.title("Marites' Gossip Quiz")
        self.configure(bg=BG)
        self.geometry("1000x700")
        self.minsize(780, 600)
        self.field, self.save = field, save
        self.info_fn = info_fn if callable(info_fn) else (lambda: {})
        self.on_reward, self.on_close = on_reward, on_close
        self.rng = random.Random()
        self.cv = tk.Canvas(self, bg=BG, highlightthickness=0)
        self.cv.pack(fill="both", expand=True)
        self.cv.bind("<Button-1>", self._click)
        self.cv.bind("<Motion>", self._motion)
        self.bind("<Key>", self._key)
        self.protocol("WM_DELETE_WINDOW", self.close)
        audio.scene_push("quiz")

        self.t = 0
        self.mouse = (-1, -1)
        self.hits = []
        self.state = "menu"
        self.state_t = 0
        self.confetti = []
        self.menu_note = ""
        self.quip = random.choice(IDLE_LINES)
        self.quip_t = 0

        prefs = dict(self.save.data.get("quiz_prefs", {}))
        self.n_q = prefs.get("n", 10) if prefs.get("n") in COUNTS else 10
        self.diff = prefs.get("diff", "mixed") if prefs.get("diff") in [d for d, _ in DIFFS] else "mixed"
        self.speed = prefs.get("speed", "normal") if prefs.get("speed") in [s for s, _, _ in SPEEDS] else "normal"
        self.use_ai = bool(prefs.get("ai", False))
        self.warm = bool(prefs.get("warm", True))
        self.sel = set(t for t in prefs.get("topics", []) if t in Q.TOPIC_LABEL)
        if not self.sel:
            self.sel = set(Q.topics_for_category(self.info_fn().get("category", "")))
        self.ai_entry = tk.Entry(self.cv, bg="#fff0f6", fg=INK, insertbackground=INK, relief="flat",
                                 font=(_fn.UI_FONT, 10, "bold"), highlightthickness=2,
                                 highlightbackground=PINK, highlightcolor=GOLD)
        self.ai_entry.insert(0, prefs.get("ai_topic", ""))
        self.ai_entry.bind("<Return>", lambda _e: self.cv.focus_set())
        self.type_entry = tk.Entry(self.cv, bg="#fffdf5", fg=INK, insertbackground=INK, relief="flat",
                                   font=("Consolas", 14, "bold"), justify="center", highlightthickness=3,
                                   highlightbackground=GOLD, highlightcolor=PINK)
        self.type_entry.bind("<Return>", lambda _e: self._submit_typed())
        self.ai_q = queue.Queue()
        self.ai_token = 0
        self._job = None
        self._reset_game()
        self._loop()
        winfx.present(self, master, size=(1000, 700))

    # ================================================================ lifecycle
    def close(self):
        audio.scene_pop("quiz")
        if self._job is not None:
            try:
                self.after_cancel(self._job)
            except Exception:
                pass
            self._job = None
        self.ai_token += 1  # ignore any AI answer that is still on its way
        self._save_prefs()
        self.save.save()
        if callable(self.on_close):
            self.on_close()
        winfx.dismiss(self)

    def _save_prefs(self):
        self.save.data["quiz_prefs"] = dict(
            n=self.n_q, diff=self.diff, speed=self.speed, ai=self.use_ai, warm=self.warm,
            topics=sorted(self.sel), ai_topic=self.ai_entry.get().strip()[:60])
        self.save.touch()

    def _reset_game(self):
        self.qs, self.qi = [], 0
        self.records = []
        self.score = 0
        self.streak = 0
        self.best_streak = 0
        self.correct = 0
        self.rivals = [dict(r, score=0, streak=0, last=0) for r in RIVALS]
        self.lifelines = {"fifty": True, "time": True, "skip": True}
        self.hidden = set()
        self.chosen = None
        self.last_gain = 0
        self.last_ok = False
        self.xp_gain = 0
        self.rank = 0
        self.review_i = 0
        self.reward_done = False

    def _set_state(self, st):
        self.state = st
        self.state_t = 0
        self.type_entry.place_forget()
        if st != "menu":
            self.ai_entry.place_forget()

    def say(self, text):
        self.quip, self.quip_t = text, self.t

    # ================================================================ main loop
    def _loop(self):
        if not self.winfo_exists():
            return
        try:
            self.t += 1
            self.state_t += 1
            self._update()
            self._draw()
        except Exception:
            import traceback
            traceback.print_exc()
        self._job = self.after(33, self._loop)

    def _update(self):
        if self.state == "loading":
            try:
                token, result = self.ai_q.get_nowait()
            except queue.Empty:
                return
            if token == self.ai_token:
                self._launch(result)
        elif self.state == "intro":
            if self.state_t > 78:
                self._begin_question()
        elif self.state == "question":
            rem = int(self.remaining()) if self.remaining() > 0 else 0
            if rem <= 5 and rem != getattr(self, "_last_tick_s", 99):
                self._last_tick_s = rem
                audio.sfx("tick_urgent" if rem <= 3 else "tick", 0.8, gap=0.2)
            if self.remaining() <= 0:
                self._answer(None, timeout=True)
            elif self.t - self.quip_t > 200 and self.t % 150 == 0:
                self.say(random.choice(IDLE_LINES))
        for c in self.confetti:
            c["x"] += c["vx"]
            c["y"] += c["vy"]
            c["vy"] += 0.25
            c["life"] -= 1
        self.confetti = [c for c in self.confetti if c["life"] > 0]

    # ================================================================ menu actions
    def _weak_topics(self):
        scored = []
        for t, (c, n) in self.save.data["quiz"]["topics"].items():
            if t in Q.TOPIC_LABEL and n >= 3:
                scored.append((c / n, t))
        scored.sort()
        return [t for acc, t in scored if acc < 0.85][:3]

    def _start(self):
        topics = sorted(self.sel)
        custom = self.ai_entry.get().strip()
        if not topics and not custom:
            self.menu_note = "Pick at least one topic first, sis!"
            return
        self._save_prefs()
        self._reset_game()
        want_ai = self.use_ai or bool(custom)
        key = (self.field.oscar_api_key or "").strip()
        if want_ai and not key:
            if self.field.prompt_api_key("Marites borrows Oscar's key for AI questions. "):
                key = (self.field.oscar_api_key or "").strip()
        if want_ai and key:
            n_ai = max(4, min(15, self.n_q // 2)) if custom else max(2, min(10, self.n_q // 5))
            n_ai = min(n_ai, self.n_q)
            label = custom or ", ".join(Q.TOPIC_LABEL[t] for t in topics[:4])
            ctx = ""
            info = self.info_fn()
            if info.get("title") and not custom:
                ctx = f"The learner is studying: {info.get('title')} ({info.get('category', '')})."
            self.ai_token += 1
            token = self.ai_token
            self._set_state("loading")
            threading.Thread(target=self._ai_worker, args=(token, key, label, n_ai, ctx), daemon=True).start()
            return
        if want_ai:
            self.menu_note = "No API key, so this round uses built-in questions only."
        self._launch([])

    def _ai_worker(self, token, key, label, n, ctx):
        try:
            qs = ai_quiz_questions(key, label, n, self.diff, ctx)
            self.ai_q.put((token, qs))
        except GeminiError as exc:
            self.ai_q.put((token, []))
            self.menu_note = ("Gemini rejected the API key - using built-in questions." if exc.kind == "key"
                              else "Couldn't reach Gemini - using built-in questions.")
        except Exception:
            self.ai_q.put((token, []))

    def _launch(self, ai_qs):
        topics = sorted(self.sel) or Q.ALL_TOPIC_IDS[:]
        first = []
        if self.warm:
            lq = Q.lesson_question(self.info_fn(), self.rng)
            if lq:
                first = [lq]
        self.qs = Q.build_session(topics, self.n_q, self.diff, self.rng, extra=ai_qs, first=first)
        if not self.qs:
            self.menu_note = "Hmm, I couldn't make any questions. Try other topics!"
            self._set_state("menu")
            return
        self.say("Okay okay, here we go! Psst... no peeking!")
        self.field.quiz_active = True
        self._set_state("intro")

    # ================================================================ question flow
    def remaining(self):
        return self.q_limit - (time.monotonic() - self.q_t0)

    def _limit_for(self, q):
        base = {1: 14, 2: 20, 3: 28}.get(q.get("level", 2), 20)
        if q.get("code"):
            base += 6
        if q["type"] == "type":
            base += 10
        base += min(14, len(q["q"]) / 18)
        mult = {s: m for s, _l, m in SPEEDS}[self.speed]
        return max(8, min(75, base * mult))

    def _begin_question(self):
        audio.sfx("q_start")
        self._last_tick_s = 99
        self.hidden = set()
        self.chosen = None
        self.q = self.qs[self.qi]
        self.q_limit = self._limit_for(self.q)
        self.q_t0 = time.monotonic()
        self.type_entry.delete(0, "end")
        self._set_state("question")
        self.say(random.choice(IDLE_LINES))
        if self.q["type"] == "type":
            self.after(60, lambda: self.type_entry.focus_set() if self.state == "question" else None)
        else:
            self.focus_set()

    def _submit_typed(self):
        if self.state == "question" and self.q["type"] == "type":
            self._answer(self.type_entry.get())

    def _use_lifeline(self, which):
        if self.state != "question" or not self.lifelines.get(which):
            return
        audio.sfx("lifeline")
        if which == "fifty":
            if self.q["type"] != "mc":
                return
            wrong = [i for i in range(len(self.q["options"])) if i != self.q["answer"]]
            self.hidden = set(self.rng.sample(wrong, 2))
            self.say("Two gone! Don't waste my help.")
        elif which == "time":
            self.q_limit += 10
            self.say("Plus ten seconds. You're welcome, sis.")
        elif which == "skip":
            self.lifelines[which] = False
            self._answer(None, skipped=True)
            return
        self.lifelines[which] = False

    def _answer(self, choice, timeout=False, skipped=False):
        if self.state != "question":
            return
        q = self.q
        elapsed = time.monotonic() - self.q_t0
        frac = max(0.0, min(1.0, elapsed / max(1.0, self.q_limit)))
        if skipped or timeout or choice is None:
            ok = False
        elif q["type"] == "type":
            ok = Q.check_typed(q, choice)
        else:
            ok = int(choice) == q["answer"]
        gain = 0
        audio.sfx("wrong" if not ok else ("streak" if self.streak >= 2 else "correct"))
        if ok:
            self.streak += 1
            self.correct += 1
            gain = int(1000 * (1 - frac / 2)) + 100 * min(self.streak - 1, 5)
        elif not skipped:
            self.streak = 0
        self.best_streak = max(self.best_streak, self.streak)
        self.score += gain
        self.last_gain, self.last_ok, self.chosen = gain, ok, choice
        self.records.append(dict(q=q, chosen=choice, ok=ok, skipped=skipped, timeout=timeout,
                                 gain=gain, secs=elapsed))
        self._sim_rivals(q)
        self._record_stats(q, ok, skipped)
        if ok:
            self._pop(self.cv.winfo_width() / 2, 160, 26)
            if frac < 0.25:
                self.say(random.choice(FAST_LINES))
            elif self.streak >= 3:
                self.say(random.choice(STREAK_LINES).format(n=self.streak))
            else:
                self.say(random.choice(RIGHT_LINES))
        elif skipped:
            self.say("Skipped! No points, no shame.")
        elif timeout:
            self.say(random.choice(TIME_LINES))
        else:
            self.say(random.choice(WRONG_LINES))
        self._set_state("reveal")
        self.type_entry.place_forget()
        self.focus_set()
        self.field.check_trophies()

    def _sim_rivals(self, q):
        lvl = q.get("level", 2)
        for r in self.rivals:
            if self.rng.random() < r["acc"] - 0.07 * (lvl - 1):
                f = max(0.08, min(0.95, self.rng.gauss(r["speed"], 0.14)))
                r["streak"] += 1
                r["last"] = int(1000 * (1 - f / 2)) + 100 * min(r["streak"] - 1, 5)
            else:
                r["streak"], r["last"] = 0, 0
            r["score"] += r["last"]

    def _record_stats(self, q, ok, skipped):
        if skipped:
            return
        st = self.save.data["quiz"]
        st["answered"] += 1
        st["correct"] += 1 if ok else 0
        st["best_streak"] = max(st["best_streak"], self.streak)
        t = q.get("topic")
        if t in Q.TOPIC_LABEL:
            c, n = st["topics"].get(t, [0, 0])
            st["topics"][t] = [c + (1 if ok else 0), n + 1]
        if q.get("ai"):
            self.save.stat("ai_answered")
        self.save.touch()

    def _next(self):
        if self.state != "reveal":
            return
        self.qi += 1
        if self.qi >= len(self.qs):
            self._finish()
        else:
            self._begin_question()

    # ================================================================ finish
    def board(self):
        rows = [dict(name="You", color=PINK, score=self.score, me=True)]
        rows += [dict(name=r["name"], color=r["color"], score=r["score"], me=False) for r in self.rivals]
        rows.sort(key=lambda r: (-r["score"], not r["me"]))
        return rows

    def _finish(self):
        rows = self.board()
        self.rank = next(i for i, r in enumerate(rows) if r["me"]) + 1
        n = max(1, len(self.records))
        answered = [r for r in self.records if not r["skipped"]]
        perfect = len(answered) >= 5 and all(r["ok"] for r in answered) and len(answered) == len(self.records)
        audio.sfx("win" if self.rank <= 3 else "meh")
        if not self.reward_done:
            self.reward_done = True
            xp = self.correct * 4 + {1: 30, 2: 20, 3: 10}.get(self.rank, 0) + (25 if perfect else 0)
            self.xp_gain = min(250, xp)
            st = self.save.data["quiz"]
            st["played"] += 1
            st["best_score"] = max(st["best_score"], self.score)
            if self.rank == 1:
                st["wins"] += 1
            if perfect:
                self.save.stat("perfect_quizzes")
            if len(self.qs) >= 50:
                self.save.stat("marathons")
            self.save.touch()
            if callable(self.on_reward):
                self.on_reward(self.xp_gain)
            self.field.check_trophies()
            self.save.save()
        self.field.quiz_active = False
        accuracy = self.correct / n
        if self.rank == 1:
            self._pop(self.cv.winfo_width() / 2, 120, 90)
            self.say("First place! I'm telling EVERYONE!")
        elif accuracy >= 0.7:
            self.say("Not bad at all! Chika time is over.")
        else:
            self.say("Don't worry, sis. Practice makes purr-fect.")
        self._set_state("results")

    def _pop(self, x, y, n):
        for _ in range(n):
            self.confetti.append(dict(x=x + self.rng.uniform(-40, 40), y=y, vx=self.rng.uniform(-5, 5),
                                      vy=self.rng.uniform(-9, -2), life=self.rng.randint(40, 80),
                                      col=self.rng.choice(["#ef476f", "#ffd166", "#80ed99", "#4cc9f0", "#c77dff", "#ffffff"]),
                                      s=self.rng.randint(4, 8)))

    # ================================================================ input
    def _motion(self, e):
        self.mouse = (e.x, e.y)

    def _click(self, e):
        self.mouse = (e.x, e.y)
        for kind, (x1, y1, x2, y2), data in reversed(self.hits):
            if x1 <= e.x <= x2 and y1 <= e.y <= y2:
                self._hit(kind, data)
                return

    def _key(self, e):
        if isinstance(self.focus_get(), tk.Entry):
            return
        k = e.keysym.lower()
        if self.state == "question" and self.q["type"] != "type":
            n = len(self.q["options"])
            idx = {"1": 0, "2": 1, "3": 2, "4": 3, "a": 0, "b": 1, "c": 2, "d": 3, "t": 0, "f": 1}.get(k)
            if self.q["type"] == "tf":
                idx = {"1": 0, "2": 1, "t": 0, "f": 1}.get(k)
            if idx is not None and idx < n and idx not in self.hidden:
                self._answer(idx)
        elif self.state == "reveal" and k in ("return", "space", "right"):
            self._next()
        elif self.state == "menu" and k == "escape":
            self.close()

    def _hit(self, kind, data):
        audio.sfx("click")
        if kind == "topic":
            self.sel ^= {data}
        elif kind == "all":
            self.sel = set(Q.ALL_TOPIC_IDS)
        elif kind == "none":
            self.sel = set()
        elif kind == "lesson":
            self.sel = set(Q.topics_for_category(self.info_fn().get("category", "")))
            self.warm = True
        elif kind == "weak":
            weak = self._weak_topics()
            if weak:
                self.sel = set(weak)
                self.menu_note = "Practising your weak spots: " + ", ".join(Q.TOPIC_LABEL[t] for t in weak)
            else:
                self.menu_note = "No weak spots yet - play a few rounds first!"
        elif kind == "count":
            self.n_q = data
        elif kind == "diff":
            self.diff = data
        elif kind == "speed":
            self.speed = data
        elif kind == "ai":
            self.use_ai = not self.use_ai
        elif kind == "warm":
            self.warm = not self.warm
        elif kind == "start":
            self._start()
        elif kind == "close":
            self.close()
        elif kind == "ans":
            self._answer(data)
        elif kind == "submit":
            self._submit_typed()
        elif kind == "life":
            self._use_lifeline(data)
        elif kind == "next":
            self._next()
        elif kind == "again":
            self._reset_game()
            self._set_state("menu")
        elif kind == "review":
            self.review_i = 0
            self._set_state("review")
        elif kind == "results":
            self._set_state("results")
        elif kind == "rev_prev":
            self.review_i = max(0, self.review_i - 1)
        elif kind == "rev_next":
            self.review_i = min(len(self._missed()) - 1, self.review_i + 1)
        elif kind == "cancel_ai":
            self.ai_token += 1
            self.menu_note = "Skipped the AI questions."
            self._launch([])

    def _missed(self):
        return [r for r in self.records if not r["ok"]]

    # ================================================================ drawing helpers
    def _btn(self, box, label, kind, data=None, bg=GOLD, fg=INK, size=11, enabled=True, outline=INK):
        x1, y1, x2, y2 = box
        hov = enabled and x1 <= self.mouse[0] <= x2 and y1 <= self.mouse[1] <= y2
        fill = mix(bg, "#ffffff", 0.25) if hov else bg
        if not enabled:
            fill = mix(bg, BG, 0.6)
        rrect(self.cv, x1, y1 + 3, x2, y2 + 3, 10, fill="#12061a", outline="")
        rrect(self.cv, x1, y1, x2, y2, 10, fill=fill, outline=outline, width=3)
        self.cv.create_text((x1 + x2) / 2, (y1 + y2) / 2, text=label, fill=fg if enabled else mix(fg, BG, 0.4),
                            font=(_fn.UI_FONT, size, "bold"), width=max(20, x2 - x1 - 10), justify="center")
        if enabled:
            self.hits.append((kind, box, data))

    def _chip(self, box, label, on, kind, data=None, color=PINK, size=9):
        x1, y1, x2, y2 = box
        hov = x1 <= self.mouse[0] <= x2 and y1 <= self.mouse[1] <= y2
        fill = color if on else PANEL
        if hov:
            fill = mix(fill, "#ffffff", 0.2)
        rrect(self.cv, x1, y1, x2, y2, 9, fill=fill, outline=color if not on else INK, width=2)
        self.cv.create_text((x1 + x2) / 2, (y1 + y2) / 2, text=label, fill=INK if on else CREAM,
                            font=(_fn.UI_FONT, size, "bold"), width=max(20, x2 - x1 - 8), justify="center")
        self.hits.append((kind, box, data))

    def _shape(self, i, cx, cy, r, fill="white"):
        c = self.cv
        if i == 0:
            c.create_polygon(cx, cy - r, cx + r, cy + r * 0.8, cx - r, cy + r * 0.8, fill=fill, outline="")
        elif i == 1:
            c.create_polygon(cx, cy - r, cx + r, cy, cx, cy + r, cx - r, cy, fill=fill, outline="")
        elif i == 2:
            c.create_oval(cx - r, cy - r, cx + r, cy + r, fill=fill, outline="")
        else:
            c.create_rectangle(cx - r * 0.85, cy - r * 0.85, cx + r * 0.85, cy + r * 0.85, fill=fill, outline="")

    def _marites(self, cx, cy, s):
        """Marites' face (cat head + scarf + glasses) drawn straight onto the quiz canvas."""
        bob = math.sin(self.t * 0.12) * 2
        cy += bob
        T = ("mface",)
        CharactersMixin._draw_cat_head(self.cv, cx, cy, s, T, fur="#aab4d4", inner="#ffb3c6", eye="#7bdff2",
                                       shade="#8793b8", stripes="#6f7ba3")
        c = self.cv
        c.create_polygon(cx - 12 * s, cy - 11 * s, cx + 12 * s, cy - 11 * s, cx + 10 * s, cy - 17 * s,
                         cx - 10 * s, cy - 17 * s, fill="#ff5d8f", outline=OUT, width=1)
        c.create_oval(cx + 9 * s, cy - 20 * s, cx + 19 * s, cy - 12 * s, fill="#ff5d8f", outline=OUT, width=1)
        for sg in (-1, 1):
            c.create_oval(cx + sg * 5 * s - 6.6 * s, cy - 6.6 * s, cx + sg * 5 * s + 6.6 * s, cy + 6.6 * s,
                          outline="#5a2a46", width=max(2, int(2 * s)))
        c.create_line(cx - 1.6 * s, cy - 1.2 * s, cx + 1.6 * s, cy - 1.2 * s, fill="#5a2a46", width=max(2, int(2 * s)))

    def _speech(self, x1, y1, x2, y2, text, tail_x=None):
        rrect(self.cv, x1, y1, x2, y2, 12, fill="#fff0f6", outline=INK, width=3)
        if tail_x is not None:
            self.cv.create_polygon(tail_x, y1 + 8, tail_x + 14, y1 + 22, tail_x + 2, y1 + 24,
                                   fill="#fff0f6", outline=INK, width=3)
            self.cv.create_polygon(tail_x + 2, y1 + 6, tail_x + 16, y1 + 20, tail_x + 4, y1 + 26,
                                   fill="#fff0f6", outline="")
        self.cv.create_text((x1 + x2) / 2, (y1 + y2) / 2, text=text, fill="#5a1f3d", width=x2 - x1 - 20,
                            font=(_fn.UI_FONT, 10, "bold"), justify="center")

    def _backdrop(self, w, h):
        c = self.cv
        for i in range(9):
            x = (i * 173 + self.t * (0.25 + i % 3 * 0.1)) % (w + 120) - 60
            y = (i * 97) % (h - 40) + 20 + math.sin(self.t * 0.02 + i) * 8
            c.create_text(x, y, text="?" if i % 2 else "✦", fill=mix(BG, PINK, 0.12),
                          font=(_fn.UI_FONT, 34 + (i % 3) * 14, "bold"))

    # ================================================================ drawing: main
    def _draw(self):
        cv = self.cv
        w = max(780, cv.winfo_width())
        h = max(560, cv.winfo_height())
        cv.delete("all")
        self.hits = []
        self._backdrop(w, h)
        getattr(self, "_draw_" + self.state)(w, h)
        for c in self.confetti:
            cv.create_rectangle(c["x"], c["y"], c["x"] + c["s"], c["y"] + c["s"], fill=c["col"], outline="")
        over = any(x1 <= self.mouse[0] <= x2 and y1 <= self.mouse[1] <= y2 for _k, (x1, y1, x2, y2), _d in self.hits)
        cv.configure(cursor="hand2" if over else "")

    # ---------------------------------------------------------------- menu
    def _draw_menu(self, w, h):
        cv = self.cv
        pad = 22
        cv.create_text(pad + 70, 40, text="MARITES' GOSSIP QUIZ", anchor="w", fill="#ffd1e3",
                       font=(_fn.UI_FONT, 24, "bold"))
        self._marites(pad + 30, 42, 1.25)
        sub = "Pick your topics, race the garden cats, earn XP!"
        q = self.save.data["quiz"]
        if q["answered"]:
            sub += f"   Best {q['best_score']}  -  played {q['played']}  -  {int(100 * q['correct'] / max(1, q['answered']))}% right"
        cv.create_text(pad + 70, 72, text=sub, anchor="w", fill=MINT, font=(_fn.UI_FONT, 10, "bold"))
        self._btn((w - pad - 90, 16, w - pad, 48), "Close", "close", bg="#7b2d4e", fg="white", size=10)

        left_w = int(w * 0.57)
        top = 100
        cv.create_text(pad, top, text="TOPICS", anchor="w", fill=SKY_ACCENT, font=(_fn.UI_FONT, 11, "bold"))
        qx = pad + 70
        for label, kind in (("All", "all"), ("None", "none"), ("This lesson", "lesson"), ("My weak spots", "weak")):
            wd = 36 + 7 * len(label)
            self._btn((qx, top - 13, qx + wd, top + 13), label, kind, bg=PANEL_LT, fg=CREAM, size=8)
            qx += wd + 8
        cols = 4
        gx0, gy0 = pad, top + 22
        cw = (left_w - pad - 8 * (cols - 1)) / cols
        rows = math.ceil(len(Q.TOPICS) / cols)
        rh = min(52, (h - gy0 - 130) / rows - 8)
        for i, (tid, name, col) in enumerate(Q.TOPICS):
            r, c = divmod(i, cols)
            x1 = gx0 + c * (cw + 8)
            y1 = gy0 + r * (rh + 8)
            self._chip((x1, y1, x1 + cw, y1 + rh), name, tid in self.sel, "topic", tid, color=col, size=9)
            tc, tn = q["topics"].get(tid, [0, 0])
            if tn:
                acc = tc / tn
                cv.create_rectangle(x1 + 8, y1 + rh - 9, x1 + cw - 8, y1 + rh - 5, fill="#1d0c24", outline="")
                cv.create_rectangle(x1 + 8, y1 + rh - 9, x1 + 8 + (cw - 16) * acc, y1 + rh - 5,
                                    fill=mix("#ef476f", "#80ed99", acc), outline="")
        sel_txt = f"{len(self.sel)} topic{'s' if len(self.sel) != 1 else ''} selected  -  {Q.curated_count()} hand-written questions + endless generated ones"
        cv.create_text(pad, gy0 + rows * (rh + 8) + 8, text=sel_txt, anchor="w", fill=CREAM, font=(_fn.UI_FONT, 8, "bold"))

        rx = left_w + 14
        rw = w - rx - pad
        y = top
        cv.create_text(rx, y, text="QUESTIONS", anchor="w", fill=SKY_ACCENT, font=(_fn.UI_FONT, 11, "bold"))
        bw = (rw - 6 * (len(COUNTS) - 1)) / len(COUNTS)
        for i, n in enumerate(COUNTS):
            self._chip((rx + i * (bw + 6), y + 14, rx + i * (bw + 6) + bw, y + 46), str(n), self.n_q == n, "count", n, size=11)
        y += 64
        cv.create_text(rx, y, text="DIFFICULTY", anchor="w", fill=SKY_ACCENT, font=(_fn.UI_FONT, 11, "bold"))
        bw = (rw - 6 * (len(DIFFS) - 1)) / len(DIFFS)
        for i, (did, dl) in enumerate(DIFFS):
            self._chip((rx + i * (bw + 6), y + 14, rx + i * (bw + 6) + bw, y + 44), dl, self.diff == did, "diff", did, size=9)
        y += 62
        cv.create_text(rx, y, text="TIMER", anchor="w", fill=SKY_ACCENT, font=(_fn.UI_FONT, 11, "bold"))
        bw = (rw - 6 * (len(SPEEDS) - 1)) / len(SPEEDS)
        for i, (sid, sl, _m) in enumerate(SPEEDS):
            self._chip((rx + i * (bw + 6), y + 14, rx + i * (bw + 6) + bw, y + 44), sl, self.speed == sid, "speed", sid, size=9)
        y += 62
        self._chip((rx, y, rx + rw, y + 34), ("[x] " if self.use_ai else "[  ] ") + "AI bonus questions (uses Oscar's API key)",
                   self.use_ai, "ai", color="#72efdd", size=9)
        y += 42
        self._chip((rx, y, rx + rw, y + 34), ("[x] " if self.warm else "[  ] ") + "Start with a question about my lesson",
                   self.warm, "warm", color=GOLD, size=9)
        y += 44
        cv.create_text(rx, y, text="OR TYPE ANY TOPIC FOR AI (e.g. decorators)", anchor="w", fill=SKY_ACCENT,
                       font=(_fn.UI_FONT, 9, "bold"))
        self.ai_entry.place(x=rx, y=y + 14, width=rw, height=30)
        y += 56
        self._btn((rx, y, rx + rw, y + 52), "START THE GOSSIP!", "start", bg="#ff6fa5", fg="white", size=15)
        if self.menu_note:
            cv.create_text(rx, y + 62, text=self.menu_note, anchor="nw", fill="#ffd166", width=rw,
                           font=(_fn.UI_FONT, 9, "bold"))
        cv.create_text(pad, h - 18, text="Tip: press 1-4 (or A-D) to answer, Enter for next. Faster answers earn more points!",
                       anchor="w", fill=mix(BG, CREAM, 0.5), font=(_fn.UI_FONT, 8, "bold"))

    # ---------------------------------------------------------------- loading / intro
    def _draw_loading(self, w, h):
        dots = "." * (1 + (self.t // 10) % 3)
        self._marites(w / 2, h / 2 - 50, 3.0)
        self.cv.create_text(w / 2, h / 2 + 40, text="Marites is gathering fresh gossip" + dots, fill="white",
                            font=(_fn.UI_FONT, 18, "bold"))
        self.cv.create_text(w / 2, h / 2 + 72, text="(asking Gemini for brand new questions)", fill=MINT,
                            font=(_fn.UI_FONT, 10, "bold"))
        self._btn((w / 2 - 110, h / 2 + 100, w / 2 + 110, h / 2 + 140), "Skip the AI ones", "cancel_ai",
                  bg=PANEL_LT, fg=CREAM, size=10)

    def _draw_intro(self, w, h):
        n = 3 - min(2, self.state_t // 26)
        s = 1 + (1 - (self.state_t % 26) / 26) * 0.5
        self.cv.create_text(w / 2, h / 2 - 20, text=str(n), fill=GOLD, font=(_fn.UI_FONT, int(80 * s), "bold"))
        self.cv.create_text(w / 2, h / 2 + 70, text=f"{len(self.qs)} questions - get ready!", fill="white",
                            font=(_fn.UI_FONT, 16, "bold"))
        self._marites(w / 2, 120, 2.2)

    # ---------------------------------------------------------------- question + reveal
    def _top_bar(self, w):
        cv = self.cv
        cv.create_rectangle(0, 0, w, 46, fill=INK, outline="")
        cv.create_text(16, 23, text=f"Question {self.qi + 1} / {len(self.qs)}", anchor="w", fill="white",
                       font=(_fn.UI_FONT, 12, "bold"))
        tid = self.q.get("topic")
        label = "AI question" if self.q.get("ai") else Q.TOPIC_LABEL.get(tid, "Gossip")
        col = "#72efdd" if self.q.get("ai") else Q.TOPIC_COLOR.get(tid, PINK)
        cv.create_text(w / 2, 23, text=label, fill=col, font=(_fn.UI_FONT, 11, "bold"))
        s = f"Score {self.score}"
        if self.streak >= 2:
            s += f"   {self.streak} streak"
        cv.create_text(w - 16, 23, text=s, anchor="e", fill=GOLD, font=(_fn.UI_FONT, 12, "bold"))

    def _draw_question(self, w, h):
        self._question_common(w, h, reveal=False)

    def _draw_reveal(self, w, h):
        self._question_common(w, h, reveal=True)

    def _question_common(self, w, h, reveal):
        cv = self.cv
        q = self.q
        # card first (under the text): draw background rect via two-pass layout
        self._top_bar(w)
        frac = max(0.0, min(1.0, self.remaining() / max(1.0, self.q_limit))) if not reveal else 0
        if not reveal:
            bar_col = mix("#ef476f", "#80ed99", min(1, frac * 1.6))
            cv.create_rectangle(0, 46, w, 58, fill="#12061a", outline="")
            cv.create_rectangle(0, 46, w * frac, 58, fill=bar_col, outline="")
            cv.create_text(w - 12, 70, text=f"{max(0, int(math.ceil(self.remaining())))}s", anchor="e",
                           fill=bar_col, font=(_fn.UI_FONT, 14, "bold"))
        txt = cv.create_text(w / 2, 94, text=q["q"], width=w - 100, fill="white", anchor="n",
                             font=(_fn.UI_FONT, 17 if len(q["q"]) < 90 else 14, "bold"), justify="center")
        card_bottom = cv.bbox(txt)[3] + 16
        code_box = None
        if q.get("code"):
            lines = q["code"].split("\n")
            cy1 = card_bottom + 2
            ch = 20 * len(lines) + 16
            code_box = (cy1, ch)
            card_bottom = cy1 + ch + 8
        card_id = rrect(cv, 24, 78, w - 24, card_bottom, 14, fill=PANEL, outline=INK, width=3)
        cv.tag_lower(card_id, txt)
        if code_box:
            cy1, ch = code_box
            rrect(cv, w / 2 - 260, cy1, w / 2 + 260, cy1 + ch, 10, fill="#12061a", outline=PINK, width=2)
            cv.create_text(w / 2 - 246, cy1 + 8, text="\n".join(lines), anchor="nw", fill="#a7f3d0",
                           font=("Consolas", 13, "bold"), justify="left")

        reserve = 160
        ay0 = card_bottom + 14
        ay1 = h - reserve
        if q["type"] == "type":
            self._draw_type_area(w, ay0, ay1, reveal)
        else:
            self._draw_options(w, ay0, ay1, reveal)
        if reveal:
            self._draw_reveal_panel(w, h, ay1 + 10)
        else:
            self._draw_lifelines_and_marites(w, h, ay1 + 10)

    def _draw_options(self, w, ay0, ay1, reveal):
        q = self.q
        n = len(q["options"])
        cols = 2
        rows = math.ceil(n / cols)
        gap = 12
        bw = (w - 48 - gap * (cols - 1)) / cols
        bh = max(50, min(130, (ay1 - ay0 - gap * (rows - 1)) / rows))
        cv = self.cv
        for i, opt in enumerate(q["options"]):
            r, c = divmod(i, cols)
            if q["type"] == "tf":
                r, c = 0, i
                bh2 = max(60, min(150, ay1 - ay0))
            else:
                bh2 = bh
            x1 = 24 + c * (bw + gap)
            y1 = ay0 + r * (bh2 + gap)
            box = (x1, y1, x1 + bw, y1 + bh2)
            col = ANS_COLORS[i] if q["type"] != "tf" else (ANS_COLORS[2] if i == 0 else ANS_COLORS[1])
            if i in self.hidden:
                continue
            is_right = i == q["answer"]
            enabled = not reveal
            if reveal:
                if is_right:
                    fill, mark = "#2a9d3f", "OK"
                elif self.chosen is not None and self.chosen == i:
                    fill, mark = "#9b1c31", "X"
                else:
                    fill, mark = mix(col, BG, 0.75), ""
            else:
                fill, mark = col, ""
            hov = enabled and box[0] <= self.mouse[0] <= box[2] and box[1] <= self.mouse[1] <= box[3]
            if hov:
                fill = mix(fill, "#ffffff", 0.22)
            rrect(cv, box[0], box[1] + 4, box[2], box[3] + 4, 12, fill="#12061a", outline="")
            rrect(cv, *box, 12, fill=fill, outline=INK, width=3)
            self._shape(i if q["type"] != "tf" else (2 if i == 0 else 1), box[0] + 34, (box[1] + box[3]) / 2, 14)
            size = 16 if len(opt) <= 18 else 13 if len(opt) <= 40 else 11 if len(opt) <= 80 else 9
            cv.create_text(box[0] + 62, (box[1] + box[3]) / 2, text=opt, anchor="w", fill="white",
                           width=bw - 120, font=(_fn.UI_FONT, size, "bold"))
            cv.create_text(box[2] - 14, box[1] + 12, text=ANS_NAMES[i] if q["type"] != "tf" else ("T" if i == 0 else "F"),
                           anchor="e", fill=mix(fill, "#ffffff", 0.5), font=(_fn.UI_FONT, 10, "bold"))
            if mark:
                cv.create_text(box[2] - 34, (box[1] + box[3]) / 2, text="✔" if mark == "OK" else "✘",
                               fill="white", font=(_fn.UI_FONT, 26, "bold"))
            if enabled:
                self.hits.append(("ans", box, i))

    def _draw_type_area(self, w, ay0, ay1, reveal):
        cv = self.cv
        q = self.q
        mid = (ay0 + ay1) / 2
        if not reveal:
            ew = min(520, w - 200)
            self.type_entry.place(x=w / 2 - ew / 2, y=mid - 24, width=ew, height=48)
            self._btn((w / 2 - 110, mid + 44, w / 2 + 110, mid + 88), "Submit", "submit", bg="#2a9d3f", fg="white", size=13)
            cv.create_text(w / 2, mid - 46, text="Type your answer, then press Enter", fill=MINT,
                           font=(_fn.UI_FONT, 10, "bold"))
        else:
            right = self.last_ok
            cv.create_text(w / 2, mid - 40, text="You typed: " + short(self.chosen if self.chosen else "(nothing)", 40),
                           fill="#a7f3d0" if right else "#ff9aa2", font=("Consolas", 15, "bold"))
            cv.create_text(w / 2, mid + 8, text="Answer: " + q["answer"], fill=GOLD, font=("Consolas", 17, "bold"))

    def _draw_lifelines_and_marites(self, w, h, y0):
        cv = self.cv
        labels = [("fifty", "50 / 50", self.q["type"] == "mc"), ("time", "+10 s", True), ("skip", "Skip", True)]
        cv.create_text(24, y0 + 2, text="LIFELINES (once each)", anchor="w", fill=SKY_ACCENT, font=(_fn.UI_FONT, 9, "bold"))
        x = 24
        for key, label, usable in labels:
            on = self.lifelines.get(key) and usable
            self._btn((x, y0 + 16, x + 112, y0 + 56), label, "life", key, bg="#ffb347" if on else PANEL,
                      fg=INK if on else CREAM, size=11, enabled=bool(on))
            x += 124
        self._marites(w - 70, y0 + 56, 1.55)
        self._speech(w - 360, y0 + 8, w - 130, y0 + 70, self.quip, tail_x=w - 134)
        cv.create_text(24, y0 + 84, text="Keys: 1-4 / A-D to answer", anchor="w", fill=mix(BG, CREAM, 0.5),
                       font=(_fn.UI_FONT, 8, "bold"))

    def _draw_reveal_panel(self, w, h, y0):
        cv = self.cv
        q = self.q
        ok = self.last_ok
        rec = self.records[-1]
        head = ("Correct!  +%d" % self.last_gain) if ok else ("Skipped" if rec["skipped"] else "Time's up!" if rec["timeout"] else "Not quite")
        cv.create_text(24, y0 + 14, text=head, anchor="w", fill="#80ed99" if ok else "#ff9aa2" if not rec["skipped"] else GOLD,
                       font=(_fn.UI_FONT, 18, "bold"))
        if not ok and q["type"] != "type":
            cv.create_text(24, y0 + 42, text="Answer: " + short(Q.correct_text(q), 70), anchor="w", fill=GOLD,
                           font=(_fn.UI_FONT, 11, "bold"))
        cv.create_text(24, y0 + 62, text=q.get("why", ""), anchor="nw", fill=CREAM, width=int(w * 0.50),
                       font=(_fn.UI_FONT, 10, "bold"))
        # mini leaderboard
        rows = self.board()
        bx = w - 290
        rrect(cv, bx, y0 - 2, w - 24, y0 + 102, 10, fill=PANEL, outline=INK, width=2)
        for i, r in enumerate(rows[:5]):
            yy = y0 + 4 + i * 19
            cv.create_text(bx + 12, yy + 8, text=str(i + 1), fill=GOLD, anchor="w", font=(_fn.UI_FONT, 9, "bold"))
            cv.create_oval(bx + 30, yy + 2, bx + 42, yy + 14, fill=r["color"], outline=INK, width=2)
            cv.create_text(bx + 52, yy + 8, text=r["name"], fill=PINK if r["me"] else "white", anchor="w",
                           font=(_fn.UI_FONT, 9, "bold"))
            cv.create_text(w - 36, yy + 8, text=str(r["score"]), fill=PINK if r["me"] else CREAM, anchor="e",
                           font=(_fn.UI_FONT, 9, "bold"))
        last = self.qi + 1 >= len(self.qs)
        self._btn((w - 290, y0 + 108, w - 24, y0 + 142), "See results" if last else "Next  >", "next",
                  bg="#ff6fa5", fg="white", size=12)
        cv.create_text(24, y0 + 128, text=self.quip, anchor="w", fill=PINK, font=(_fn.UI_FONT, 10, "bold"),
                       width=int(w * 0.5))

    # ---------------------------------------------------------------- results + review
    def _draw_results(self, w, h):
        cv = self.cv
        cv.create_text(w / 2, 42, text="RESULTS", fill="#ffd1e3", font=(_fn.UI_FONT, 24, "bold"))
        rows = self.board()
        # podium
        base = h * 0.58
        order = [1, 0, 2]  # silver, gold, bronze positions
        heights = [110, 150, 80]
        cols = ["#c0c7d1", "#ffd166", "#cd7f32"]
        px = w * 0.30
        for slot, idx in enumerate(order):
            if idx >= len(rows):
                continue
            r = rows[idx]
            x1 = px + slot * 118 - 54
            hh = heights[slot] * min(1, self.state_t / 20)
            cv.create_rectangle(x1, base - hh, x1 + 108, base, fill=cols[slot], outline=INK, width=3)
            cv.create_text(x1 + 54, base - hh / 2, text=str(idx + 1), fill=INK, font=(_fn.UI_FONT, 30, "bold"))
            cv.create_oval(x1 + 34, base - hh - 44, x1 + 74, base - hh - 4, fill=r["color"], outline=INK, width=3)
            cv.create_text(x1 + 54, base - hh - 58, text=r["name"], fill=PINK if r["me"] else "white",
                           font=(_fn.UI_FONT, 11, "bold"))
            cv.create_text(x1 + 54, base + 14, text=str(r["score"]), fill=CREAM, font=(_fn.UI_FONT, 10, "bold"))
        self._marites(70, h - 160, 1.7)
        self._speech(124, h - 196, 124 + 330, h - 134, self.quip, tail_x=108)
        # stats panel
        n = len(self.records)
        answered = [r for r in self.records if not r["skipped"]]
        acc = int(100 * self.correct / max(1, len(answered)))
        sx = w * 0.60
        sw = w - sx - 24
        rrect(cv, sx, 90, sx + sw, 90 + 250, 14, fill=PANEL, outline=INK, width=3)
        lines = [("Your place", f"{self.rank} of {len(rows)}"), ("Score", str(self.score)),
                 ("Correct", f"{self.correct} / {len(answered)}  ({acc}%)"), ("Best streak", str(self.best_streak)),
                 ("XP earned", f"+{self.xp_gain}")]
        for i, (a, b) in enumerate(lines):
            yy = 112 + i * 44
            cv.create_text(sx + 20, yy, text=a, anchor="w", fill=MINT, font=(_fn.UI_FONT, 11, "bold"))
            cv.create_text(sx + sw - 20, yy, text=b, anchor="e", fill="white", font=(_fn.UI_FONT, 15, "bold"))
        stars = 3 if acc >= 90 else 2 if acc >= 70 else 1 if acc >= 40 else 0
        for i in range(3):
            cv.create_text(sx + sw / 2 - 50 + i * 50, 90 + 232, text="★", fill=GOLD if i < stars else "#5b3a68",
                           font=(_fn.UI_FONT, 24, "bold"))
        by = h - 90
        missed = len(self._missed())
        bw = (w - 48 - 24) / 3
        self._btn((24, by, 24 + bw, by + 52), "Play again", "again", bg="#ff6fa5", fg="white", size=13)
        self._btn((36 + bw, by, 36 + 2 * bw, by + 52), f"Review mistakes ({missed})", "review",
                  bg="#ffb347", fg=INK, size=12, enabled=missed > 0)
        self._btn((48 + 2 * bw, by, 48 + 3 * bw, by + 52), "Close", "close", bg=PANEL_LT, fg=CREAM, size=12)

    def _draw_review(self, w, h):
        cv = self.cv
        missed = self._missed()
        if not missed:
            self._set_state("results")
            return
        self.review_i = max(0, min(len(missed) - 1, self.review_i))
        rec = missed[self.review_i]
        q = rec["q"]
        cv.create_text(w / 2, 36, text=f"REVIEW  {self.review_i + 1} / {len(missed)}", fill="#ffd1e3",
                       font=(_fn.UI_FONT, 20, "bold"))
        txt = cv.create_text(w / 2, 80, text=q["q"], width=w - 120, fill="white", anchor="n",
                             font=(_fn.UI_FONT, 16, "bold"), justify="center")
        y = cv.bbox(txt)[3] + 14
        if q.get("code"):
            lines = q["code"].split("\n")
            ch = 20 * len(lines) + 16
            rrect(cv, w / 2 - 260, y, w / 2 + 260, y + ch, 10, fill="#12061a", outline=PINK, width=2)
            cv.create_text(w / 2 - 246, y + 8, text="\n".join(lines), anchor="nw", fill="#a7f3d0", font=("Consolas", 13, "bold"))
            y += ch + 14
        if rec["skipped"]:
            mine = "(skipped)"
        elif rec["chosen"] is None:
            mine = "(no answer - time ran out)"
        elif q["type"] == "type":
            mine = str(rec["chosen"])
        else:
            mine = q["options"][int(rec["chosen"])]
        cv.create_text(w / 2, y + 14, text="You answered:  " + short(mine, 80), fill="#ff9aa2", font=(_fn.UI_FONT, 13, "bold"))
        cv.create_text(w / 2, y + 48, text="Right answer:  " + short(Q.correct_text(q), 80), fill="#80ed99",
                       font=(_fn.UI_FONT, 14, "bold"))
        cv.create_text(w / 2, y + 90, text=q.get("why", ""), fill=CREAM, width=w - 160, anchor="n",
                       font=(_fn.UI_FONT, 12, "bold"), justify="center")
        by = h - 80
        self._btn((24, by, 150, by + 48), "< Prev", "rev_prev", bg=PANEL_LT, fg=CREAM, enabled=self.review_i > 0)
        self._btn((w - 150, by, w - 24, by + 48), "Next >", "rev_next", bg=PANEL_LT, fg=CREAM,
                  enabled=self.review_i < len(missed) - 1)
        self._btn((w / 2 - 110, by, w / 2 + 110, by + 48), "Back to results", "results", bg="#ff6fa5", fg="white", size=12)
        self._marites(w - 80, 90, 1.3)
