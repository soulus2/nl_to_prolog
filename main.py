import stanza
import tkinter as tk
from tkinter import scrolledtext

nlp = stanza.Pipeline(lang='en', processors='tokenize,pos,lemma,depparse')


def analyze_sentence(sentence):
    doc = nlp(sentence)

    subjects = []
    objects = []
    verbs = []
    negated_verbs = set()

    for sent in doc.sentences:
        for word in sent.words:

            # Verb detection
            if word.upos in ("VERB", "AUX") and word.deprel == "root":
                verbs.append(word.lemma.lower())

                # check negation
                for child in sent.words:
                    if child.head == word.id and child.text.lower() in ("not", "no", "never", "n't", "dont", "don't", "doesnt", "doesn't"):
                        negated_verbs.add(word.lemma.lower())

            # Subjects
            if word.deprel in ("nsubj", "nsubj:pass"):
                subjects.append(word.lemma.lower())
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

    # negated verbs
    for v in negated_verbs:
        lines.append(f"neg({v}).")

    # relations
    for v in verbs:
        for s in subjects:
            for o in objects:
                if v in negated_verbs:
                    # negative relation
                    lines.append(f"{v}({s},{o},false).")
                else:
                    lines.append(f"{v}({s},{o}).")

    return "\n".join(lines)

# =========================
# Tkinter UI
# =========================

def on_analyze():
    text = input_box.get("1.0", tk.END).strip()
    if not text:
        return
    result = analyze_sentence(text)
    output_box.delete("1.0", tk.END)
    output_box.insert(tk.END, result)


root = tk.Tk()
root.title("English → Prolog Converter")

tk.Label(root, text="Enter a sentence:").pack()
input_box = scrolledtext.ScrolledText(root, height=4, width=60)
input_box.pack()

tk.Button(root, text="Analyze", command=on_analyze).pack(pady=5)

tk.Label(root, text="Prolog Facts:").pack()
output_box = scrolledtext.ScrolledText(root, height=15, width=60)
output_box.pack()

root.mainloop()
