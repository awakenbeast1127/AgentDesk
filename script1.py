"""
============================================================
 3-MONTH CODING ROADMAP + QUIZ TRACKER
============================================================
HOW TO RUN (Pydroid 3):
    Open this file in Pydroid 3 and tap the Run (▶) button.

HOW TO RUN (regular computer):
    python3 roadmap.py

WHAT THIS DOES:
    1. Shows your full 12-week roadmap
    2. Runs a short quiz for whichever month you're on
    3. Saves your scores to progress.json in the same folder,
       so you can track improvement across sessions

Feel free to read the code itself, not just run it — it's a
working example of functions, dictionaries, loops, file I/O,
and error handling: everything on your Month 1-2 roadmap,
used for real.
============================================================
"""

import json
import os
import time

PROGRESS_FILE = "progress.json"

ROADMAP = {
    1: {
        "title": "Month 1 — Foundations",
        "weeks": [
            "Week 1: Variables, data types, operators, input/output",
            "Week 2: Conditionals (if/elif/else), loops (for/while)",
            "Week 3: Functions, scope, parameters & return values",
            "Week 4: Data structures — lists, dicts, tuples, sets",
        ],
    },
    2: {
        "title": "Month 2 — Building Blocks",
        "weeks": [
            "Week 5: String manipulation, file I/O",
            "Week 6: Error handling (try/except), debugging habits",
            "Week 7: OOP — classes, objects, inheritance",
            "Week 8: Libraries, intro to Git & GitHub",
        ],
    },
    3: {
        "title": "Month 3 — Real Projects",
        "weeks": [
            "Week 9-10: Build 2-3 small projects",
            "Week 11: Intro to APIs and external data",
            "Week 12: Polish one project, write a README, ship it",
        ],
    },
}

# Add your own questions later as you learn more — same shape:
# q / options / answer (index of correct option) / why
QUIZZES = {
    1: [
        {
            "q": "What does this print?\n\n    x = 5\n    y = '5'\n    print(x == y)",
            "options": ["True", "False", "Error", "5"],
            "answer": 1,
            "why": "x is an int and y is a str — different types, so Python "
                   "says they're not equal even though they 'look' the same.",
        },
        {
            "q": "Which statement about Python loops is TRUE?",
            "options": [
                "for loops always run at least once",
                "while loops always run at least once",
                "Neither is guaranteed — it depends on the condition or sequence",
                "Both always run exactly once",
            ],
            "answer": 2,
            "why": "A for loop runs zero times over an empty sequence, and a "
                   "while loop checks its condition BEFORE the first run. "
                   "Python has no built-in do-while.",
        },
        {
            "q": "What's the output?\n\n    def add(a, b=10):\n        return a + b\n    print(add(5))",
            "options": ["Error — missing argument", "15", "5", "None"],
            "answer": 1,
            "why": "b has a default value of 10, so add(5) uses a=5, b=10 → 15.",
        },
        {
            "q": "Which data type stores unique values with no duplicates?",
            "options": ["list", "tuple", "set", "string"],
            "answer": 2,
            "why": "A set automatically drops duplicates — that's its whole job.",
        },
        {
            "q": "What's the key difference between a list and a tuple?",
            "options": [
                "Lists can hold numbers, tuples can't",
                "Tuples are immutable (can't be changed), lists are mutable",
                "Lists are always faster",
                "There is no real difference",
            ],
            "answer": 1,
            "why": "Immutability is the core distinction — once a tuple exists, "
                   "you can't add, remove, or change its items.",
        },
    ],
    2: [
        {
            "q": "What happens if risky code (like file reading) isn't wrapped in try/except?",
            "options": [
                "Nothing, Python ignores errors by default",
                "The program crashes and stops at that line",
                "Python auto-fixes the error",
                "It logs a warning but keeps going",
            ],
            "answer": 1,
            "why": "An unhandled exception crashes the program immediately — "
                   "that's exactly what try/except protects against.",
        },
        {
            "q": "In OOP, what is inheritance mainly used for?",
            "options": [
                "Making code run faster",
                "Letting one class reuse and extend another class's behavior",
                "Converting a class into a function",
                "Deleting unused classes",
            ],
            "answer": 1,
            "why": "A child class reuses a parent's methods/attributes and can "
                   "override or add new ones, instead of duplicating code.",
        },
        {
            "q": "What does self refer to inside a class method?",
            "options": [
                "The class itself",
                "The specific instance (object) the method is called on",
                "A keyword with no real function",
                "The parent class",
            ],
            "answer": 1,
            "why": "self is how an instance refers to itself — it's how "
                   "account.deposit(10) knows to update account's own balance.",
        },
        {
            "q": "What's the safest way to open a file so it always closes?",
            "options": [
                "f = open('file.txt') then remember to call f.close()",
                "with open('file.txt') as f:",
                "file.read('file.txt')",
                "import file.txt",
            ],
            "answer": 1,
            "why": "'with' is a context manager — it auto-closes the file even "
                   "if an error happens inside the block.",
        },
        {
            "q": "What's the point of Git commits?",
            "options": [
                "To permanently delete old code",
                "To save labeled checkpoints of your project you can return to",
                "To make your code run faster",
                "To automatically deploy your app",
            ],
            "answer": 1,
            "why": "Commits are snapshots in time — good messages let future "
                   "you (or teammates) understand and roll back history.",
        },
    ],
    3: [
        {
            "q": "What is an API, in the simplest terms?",
            "options": [
                "A programming language",
                "A way for two programs to talk to each other over defined rules",
                "A type of database",
                "A code editor",
            ],
            "answer": 1,
            "why": "API = Application Programming Interface — a contract that "
                   "lets your code request data or actions from another system.",
        },
        {
            "q": "Why write a README for your project?",
            "options": [
                "It's required for the code to run",
                "It explains what the project does and how to run it — for others and future you",
                "It makes the code run faster",
                "GitHub deletes projects without one",
            ],
            "answer": 1,
            "why": "A README is documentation — the first thing anyone (including "
                   "you in six months) reads to understand the project.",
        },
        {
            "q": "You're debugging someone else's code. What's usually the FIRST move?",
            "options": [
                "Rewrite the whole thing from scratch",
                "Read the error message / traceback carefully",
                "Assume it's a Python bug",
                "Delete random lines until it works",
            ],
            "answer": 1,
            "why": "Tracebacks tell you the exact line and type of error — most "
                   "beginners skip reading them and miss the answer that's right there.",
        },
        {
            "q": "What's a reasonable definition of 'done' for a portfolio project?",
            "options": [
                "It compiled once on your machine",
                "It works, has a README, clean commits, and someone else could run it",
                "It has 1000+ lines of code",
                "You never touch it again",
            ],
            "answer": 1,
            "why": "Portfolio value comes from usability and clarity, not size — "
                   "a small polished project beats a big messy one.",
        },
    ],
}


def load_progress():
    if os.path.exists(PROGRESS_FILE):
        try:
            with open(PROGRESS_FILE, "r") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            pass
    return {"1": [], "2": [], "3": []}


def save_progress(progress):
    try:
        with open(PROGRESS_FILE, "w") as f:
            json.dump(progress, f, indent=2)
    except OSError:
        print("(Couldn't save progress to disk this time — the score above still counts.)")


def show_roadmap():
    print("\n" + "=" * 60)
    print("YOUR 3-MONTH ROADMAP")
    print("=" * 60)
    for data in ROADMAP.values():
        print(f"\n{data['title']}")
        for week in data["weeks"]:
            print(f"   {week}")
    print("\n" + "=" * 60)


def ask_question(q):
    print(f"\n{q['q']}\n")
    for idx, opt in enumerate(q["options"]):
        print(f"   {idx + 1}. {opt}")
    while True:
        raw = input("\nYour answer (1-4): ").strip()
        try:
            return int(raw) - 1
        except ValueError:
            print("Please enter a number from 1 to 4.")


def run_quiz(month, progress):
    questions = QUIZZES[month]
    score = 0
    print(f"\n--- Month {month} Quiz ({len(questions)} questions) ---")

    for i, q in enumerate(questions, 1):
        print(f"\nQ{i} of {len(questions)}")
        choice = ask_question(q)
        if choice == q["answer"]:
            print("Correct!")
            score += 1
        else:
            print(f"Not quite — correct answer: {q['options'][q['answer']]}")
        print(f"Why: {q['why']}")
        print("-" * 60)
        time.sleep(0.2)

    pct = round((score / len(questions)) * 100)
    print(f"\nScore: {score}/{len(questions)} ({pct}%)")

    progress.setdefault(str(month), []).append(
        {"score": score, "total": len(questions), "pct": pct}
    )
    save_progress(progress)

    if pct >= 80:
        print("Solid — you're ready to move on.")
    elif pct >= 50:
        print("Decent, but revisit what you missed before moving on.")
    else:
        print("Worth re-reading this month's material before continuing.")


def show_history(progress):
    print("\n--- Your Quiz History ---")
    has_data = False
    for month in ("1", "2", "3"):
        attempts = progress.get(month, [])
        if attempts:
            has_data = True
            print(f"\nMonth {month}:")
            for i, a in enumerate(attempts, 1):
                print(f"   Attempt {i}: {a['score']}/{a['total']} ({a['pct']}%)")
    if not has_data:
        print("No quiz attempts yet — take one from the main menu first.")


def main():
    progress = load_progress()

    while True:
        print("\n\n" + "=" * 60)
        print("  CODING ROADMAP + PROGRESS TRACKER")
        print("=" * 60)
        print("\n1. View roadmap")
        print("2. Take Month 1 quiz")
        print("3. Take Month 2 quiz")
        print("4. Take Month 3 quiz")
        print("5. View quiz history")
        print("6. Exit")

        choice = input("\nChoose an option (1-6): ").strip()

        if choice == "1":
            show_roadmap()
        elif choice in ("2", "3", "4"):
            run_quiz(int(choice) - 1, progress)
        elif choice == "5":
            show_history(progress)
        elif choice == "6":
            print("\nKeep building. See you next session.")
            break
        else:
            print("Invalid option — pick a number from 1 to 6.")


if __name__ == "__main__":
    main()
