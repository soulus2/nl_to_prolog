import stanza
import tkinter as tk
from tkinter import scrolledtext

# -------------------------
# CONFIG
# -------------------------

FG = "#dddddd"
BG = "#2b2b2b"          # main window background (lighter)
INPUT_BG = "#1e1e1e"    # darker text field background
BUTTON_BG = "#ff7f2a"   # button background

INPUT_FG = "#55ff55"    # input text color
OUTPUT_FG = "#ffcc00"   # output text color

FONT = ("Helvetica", 16, "bold")


# -------------------------
# NLP SETUP
# -------------------------

nlp = stanza.Pipeline(lang='en', processors='tokenize,pos,lemma,depparse')


# -------------------------
# SENTENCE ANALYZER
# -------------------------

def analyze_sentence(sentence):
    doc = nlp(sentence)

    subjects = []
    objects = []
    verbs = []
    negated_verbs = set()

    for sent in doc.sentences:
        for word in sent.words:

            # Detect ROOT verb
            if word.upos in ("VERB", "AUX") and word.deprel == "root":
                verbs.append(word.lemma.lower())

                # Negation detection
                for child in sent.words:
                    if (
                        child.head == word.id
                        and child.text.lower() in (
                            "not", "no", "never", "n't", "dont", "don't",
                            "doesnt", "doesn't", "didnt", "didn't"
                        )
                    ):
                        negated_verbs.add(word.lemma.lower())

            # Subjects
            if word.deprel in ("nsubj", "nsubj:pass"):
                subjects.append(word.lemma.lower())

                # compound subjects
                for w2 in sent.words:
                    if w2.head == word.id and w2.deprel == "conj":
                        subjects.append(w2.lemma.lower())

            # Objects
            if word.deprel in ("obj", "obl", "iobj"):
                objects.append(word.lemma.lower())

    # Deduplicate
    subjects = list(set(subjects))
    objects = list(set(objects))
    verbs = list(set(verbs))

    # Build Prolog facts
    lines = []

    for s in subjects:
        lines.append(f"subject({s}).")
    for o in objects:
        lines.append(f"object({o}).")
    for v in verbs:
        lines.append(f"verb({v}).")

    # Negated verbs
    for v in negated_verbs:
        lines.append(f"neg({v}).")

    # Relations
    for v in verbs:
        for s in subjects:
            for o in objects:
                if v in negated_verbs:
                    lines.append(f"{v}({s},{o},false).")
                else:
                    lines.append(f"{v}({s},{o}).")

    return "\n".join(lines)


# -------------------------
# TKINTER UI
# -------------------------

def on_analyze():
    text = input_box.get("1.0", tk.END).strip()
    if not text:
        return
    result = analyze_sentence(text)
    output_box.delete("1.0", tk.END)
    output_box.insert(tk.END, result)


root = tk.Tk()

# Window title + icon
root.title("Sentence → Prolog Converter")
# root.iconbitmap("icon.png")   # Ensure icon.ico is in the same directory

root.configure(bg=BG)

root.option_add("*Foreground", FG)
root.option_add("*Background", BG)
root.option_add("*Font", FONT)

tk.Label(root, text="Enter a sentence:", bg=BG, fg=FG).pack()

input_box = scrolledtext.ScrolledText(
    root,
    height=4,
    width=60,
    bg=INPUT_BG,
    fg=INPUT_FG,
    bd=0,
    highlightthickness=0,
    insertbackground=INPUT_FG,
    font=FONT
)
input_box.pack()

tk.Button(
    root,
    text="Analyze",
    command=on_analyze,
    bg=BUTTON_BG,
    fg="black",     # looks best against #ff7f2a
    bd=0,
    activebackground=BUTTON_BG,
    activeforeground="black",
    highlightthickness=0,
    font=FONT
).pack(pady=5)

tk.Label(root, text="Prolog Facts:", bg=BG, fg=FG).pack()

output_box = scrolledtext.ScrolledText(
    root,
    height=15,
    width=60,
    bg=INPUT_BG,
    fg=OUTPUT_FG,
    bd=0,
    highlightthickness=0,
    insertbackground=OUTPUT_FG,
    font=FONT
)
output_box.pack()

root.mainloop()
