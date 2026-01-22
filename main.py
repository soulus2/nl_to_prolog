import os
import re
import sys
import tkinter as tk
from tkinter import ttk
from tkinter import filedialog, messagebox
from tkinter import font as tkfont

FACTS_FILE = "facts.pl"

# ---------- Basic NLP helpers ----------
VOWELS = set("aeiou")
DETERMINERS = {"a", "an", "the"}
POSSESSIVES = {"my", "your", "his", "her", "our", "their", "its"}
BE_VERBS = {"is", "are", "was", "were"}
COMMON_VERBS = {
    "be",
    "love",
    "like",
    "hate",
    "eat",
    "drink",
    "see",
    "know",
    "have",
    "own",
    "want",
    "need",
    "use",
    "play",
    "live",
    "work",
    "read",
    "write",
    "chase",
    "hunt",
    "fly",
    "swim",
    "run",
    "walk",
    "sleep",
    "think",
    "say",
    "tell",
    "call",
    "make",
    "take",
    "give",
    "help",
    "include",
    "contain",
    "prefer",
    "follow",
    "visit",
    "teach",
    "learn",
    "build",
}

THEMES = {
    "light": {
        "bg": "#F5F7FB",
        "panel": "#FFFFFF",
        "text": "#111827",
        "muted": "#6B7280",
        "accent": "#2563EB",
        "accent_hover": "#1D4ED8",
        "accent_text": "#FFFFFF",
        "input_bg": "#F3F4F6",
    },
    "dark": {
        "bg": "#0F1117",
        "panel": "#151925",
        "text": "#E5E7EB",
        "muted": "#9CA3AF",
        "accent": "#22C55E",
        "accent_hover": "#16A34A",
        "accent_text": "#0B0F14",
        "input_bg": "#1C2230",
    },
}


def resource_path(relative_path: str) -> str:
    base_path = getattr(sys, "_MEIPASS", os.path.abspath(os.path.dirname(__file__)))
    return os.path.join(base_path, relative_path)


def normalize_text(s: str) -> str:
    s = s.strip().lower()
    s = re.sub(r"[\?\.!]+$", "", s)
    s = s.replace(",", " , ")
    s = re.sub(r"[^a-z0-9\s'-,]", " ", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def singularize(noun: str) -> str:
    # Naive singularization good enough for simple cases
    if noun.endswith("ies") and len(noun) > 3:
        return noun[:-3] + "y"
    if noun.endswith("ses") and len(noun) > 3:
        return noun[:-2]
    if noun.endswith("s") and not noun.endswith("ss"):
        return noun[:-1]
    return noun


def normalize_verb(verb: str) -> str:
    v = verb
    if v == "does":
        return "do"
    if v.endswith("ies") and len(v) > 3:
        v = v[:-3] + "y"
    elif v.endswith(("ses", "xes", "zes", "ches", "shes")) and len(v) > 3:
        v = v[:-2]
    elif v.endswith("s") and not v.endswith("ss"):
        v = v[:-1]
    return v.replace("-", "_")


def strip_possessive(word: str) -> str:
    if word.endswith("'s"):
        return word[:-2]
    if word.endswith("s'"):
        return word[:-1]
    return word


def normalize_words(words, drop_possessive: bool = True) -> str:
    cleaned = [strip_possessive(w) for w in words if w and w != ","]
    while cleaned and cleaned[0] in DETERMINERS:
        cleaned.pop(0)
    if drop_possessive and cleaned and cleaned[0] in POSSESSIVES:
        cleaned.pop(0)
    if not cleaned:
        return ""
    cleaned[-1] = singularize(cleaned[-1])
    return "_".join(cleaned).replace("-", "_")


def normalize_noun_phrase(phrase: str, drop_possessive: bool = True) -> str:
    return normalize_words(phrase.split(), drop_possessive=drop_possessive)


def pretty_term(term: str) -> str:
    return term.replace("_", " ")


def article_for(word: str) -> str:
    pretty = pretty_term(word)
    return "an" if pretty and pretty[0] in VOWELS else "a"


# ---------- Facts store ----------

def load_facts(path: str):
    unary_facts = {}
    unary_neg_facts = {}
    binary_facts = {}
    binary_neg_facts = {}
    if not os.path.exists(path):
        return unary_facts, unary_neg_facts, binary_facts, binary_neg_facts
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("%"):
                continue
            m = re.match(r"^(not_)?([a-z][a-z0-9_]*)\(([^)]*)\)\.$", line)
            if not m:
                continue
            is_neg = m.group(1) is not None
            pred = m.group(2)
            args = [a.strip() for a in m.group(3).split(",") if a.strip()]
            if len(args) == 1:
                if is_neg:
                    unary_neg_facts.setdefault(args[0], set()).add(pred)
                else:
                    unary_facts.setdefault(args[0], set()).add(pred)
            elif len(args) == 2:
                key = (args[0], args[1])
                if is_neg:
                    binary_neg_facts.setdefault(pred, set()).add(key)
                else:
                    binary_facts.setdefault(pred, set()).add(key)
    return unary_facts, unary_neg_facts, binary_facts, binary_neg_facts


def append_fact(path: str, pred: str, args, negative: bool = False):
    if not isinstance(args, (list, tuple)):
        args = [args]
    args_str = ", ".join(args)
    with open(path, "a", encoding="utf-8") as f:
        if negative:
            f.write(f"not_{pred}({args_str}).\n")
        else:
            f.write(f"{pred}({args_str}).\n")


def format_fact(pred: str, args, negative: bool = False) -> str:
    if not isinstance(args, (list, tuple)):
        args = [args]
    args_str = ", ".join(args)
    if negative:
        return f"not_{pred}({args_str})"
    return f"{pred}({args_str})"


# ---------- Parsing ----------

STATEMENT_RE = re.compile(
    r"^(?P<subj>[a-z0-9][a-z0-9\s'-,]*)\s+\b(?P<be>is|are|was|were)\b\s+(?P<neg>not\s+)?(?:(?P<det>a|an|the)\s+)?(?P<pred>[a-z0-9][a-z0-9\s'-,]*)$"
)

VERB_STATEMENT_RE = re.compile(
    r"^(?P<subj>[a-z0-9][a-z0-9\s'-,]*)\s+(?P<neg>do not|don't|does not|doesn't)?\s*(?P<verb>(?!(?:and|or|is|are|was|were)\b)[a-z][a-z'-]*)\s+(?P<obj>[a-z0-9][a-z0-9\s'-,]*)$"
)

QUESTION_RE = re.compile(
    r"^what\s+(is|are)\s+(?:(?P<det>a|an|the)\s+)?(?P<subj>[a-z0-9][a-z0-9\s'-,]*)$"
)

WHO_POSSESSIVE_RE = re.compile(
    r"^who\s+(is|are)\s+my\s+(?P<group>[a-z0-9][a-z0-9\s'-,]*)$"
)

WHO_PREDICATE_RE = re.compile(
    r"^who\s+(is|are)\s+(?P<pred>[a-z0-9][a-z0-9\s'-,]*)$"
)

WHAT_DO_RE = re.compile(
    r"^what\s+do\s+(?P<subj>[a-z0-9][a-z0-9\s'-,]*)\s+(?P<verb>[a-z][a-z'-]*)$"
)

WHAT_DOES_RE = re.compile(
    r"^what\s+does\s+(?P<subj>[a-z0-9][a-z0-9\s'-,]*)\s+(?P<verb>[a-z][a-z'-]*)$"
)

WHO_DO_RE = re.compile(
    r"^who\s+do\s+(?P<subj>[a-z0-9][a-z0-9\s'-,]*)\s+(?P<verb>[a-z][a-z'-]*)$"
)

WHO_DOES_RE = re.compile(
    r"^who\s+does\s+(?P<subj>[a-z0-9][a-z0-9\s'-,]*)\s+(?P<verb>[a-z][a-z'-]*)$"
)

WHO_VERB_RE = re.compile(
    r"^who\s+(?P<verb>[a-z][a-z'-]*)\s+(?P<obj>[a-z0-9][a-z0-9\s'-,]*)$"
)


def parse_verb_statement(text: str):
    tokens = [t for t in text.split() if t != ","]
    if len(tokens) < 3:
        return None

    # do/does not forms
    for i in range(1, len(tokens) - 2):
        if tokens[i] in ("do", "does") and tokens[i + 1] == "not":
            subj_tokens = tokens[:i]
            verb_token = tokens[i + 2]
            obj_tokens = tokens[i + 3 :]
            if subj_tokens and verb_token and obj_tokens:
                return (" ".join(subj_tokens), verb_token, " ".join(obj_tokens), True)

    for i in range(1, len(tokens) - 1):
        if tokens[i] in ("don't", "doesn't"):
            subj_tokens = tokens[:i]
            if i + 1 >= len(tokens):
                continue
            verb_token = tokens[i + 1]
            obj_tokens = tokens[i + 2 :]
            if subj_tokens and verb_token and obj_tokens:
                return (" ".join(subj_tokens), verb_token, " ".join(obj_tokens), True)

    def valid_object(obj_tokens):
        if not obj_tokens:
            return False
        if obj_tokens[0] in ("and", "or", ","):
            return False
        for t in obj_tokens:
            if t in ("and", "or"):
                continue
            if t not in DETERMINERS and not t.endswith("ly"):
                return True
        return False

    # Prefer known verbs
    for i in range(1, len(tokens) - 1):
        verb_token = tokens[i]
        if verb_token in ("and", "or"):
            continue
        obj_tokens = tokens[i + 1 :]
        if not valid_object(obj_tokens):
            continue
        if normalize_verb(verb_token) in COMMON_VERBS:
            return (" ".join(tokens[:i]), verb_token, " ".join(obj_tokens), False)

    # Fallback: choose the split with the longest subject
    best = None
    for i in range(1, len(tokens) - 1):
        verb_token = tokens[i]
        if verb_token in ("and", "or"):
            continue
        obj_tokens = tokens[i + 1 :]
        if not valid_object(obj_tokens):
            continue
        if best is None or i > best[0]:
            best = (i, verb_token, obj_tokens)

    if best:
        i, verb_token, obj_tokens = best
        return (" ".join(tokens[:i]), verb_token, " ".join(obj_tokens), False)

    return None


def parse_input(text: str):
    text = normalize_text(text)
    if not text:
        return ("empty", {})

    wmatch = WHO_POSSESSIVE_RE.match(text)
    if wmatch:
        group = wmatch.group("group").strip()
        return ("who_possessive", {"group": group})

    who_does = WHO_DOES_RE.match(text)
    if who_does:
        subj = who_does.group("subj").strip()
        verb = who_does.group("verb").strip()
        return ("who_object", {"subj": subj, "verb": verb})

    who_do = WHO_DO_RE.match(text)
    if who_do:
        subj = who_do.group("subj").strip()
        verb = who_do.group("verb").strip()
        return ("who_object", {"subj": subj, "verb": verb})

    what_does = WHAT_DOES_RE.match(text)
    if what_does:
        subj = what_does.group("subj").strip()
        verb = what_does.group("verb").strip()
        return ("what_object", {"subj": subj, "verb": verb})

    what_do = WHAT_DO_RE.match(text)
    if what_do:
        subj = what_do.group("subj").strip()
        verb = what_do.group("verb").strip()
        return ("what_object", {"subj": subj, "verb": verb})

    who_pred = WHO_PREDICATE_RE.match(text)
    if who_pred:
        pred = who_pred.group("pred").strip()
        return ("who_predicate", {"pred": pred})

    who_verb = WHO_VERB_RE.match(text)
    if who_verb:
        verb = who_verb.group("verb").strip()
        obj = who_verb.group("obj").strip()
        return ("who_subject", {"verb": verb, "obj": obj})

    qmatch = QUESTION_RE.match(text)
    if qmatch:
        subj = qmatch.group("subj").strip()
        return ("question", {"subj": subj})

    smatch = STATEMENT_RE.match(text)
    if smatch:
        subj = smatch.group("subj").strip()
        pred = smatch.group("pred").strip()
        is_neg = smatch.group("neg") is not None
        be = smatch.group("be")
        return ("statement", {"subj": subj, "pred": pred, "neg": is_neg, "be": be})

    verb_parsed = parse_verb_statement(text)
    if verb_parsed:
        subj, verb, obj, neg = verb_parsed
        return ("verb_statement", {"subj": subj, "verb": verb, "obj": obj, "neg": neg})

    return ("unknown", {})


def predicate_from_phrase(phrase: str) -> str:
    return normalize_noun_phrase(phrase)


def split_list_items(phrase: str):
    phrase = phrase.replace(" , ", ",")
    items = []
    for chunk in phrase.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        if " and " in chunk:
            parts = [p.strip() for p in chunk.split(" and ") if p.strip()]
            items.extend(parts)
        else:
            items.append(chunk)
    return items


def normalize_list_items(phrase: str, drop_possessive: bool = True):
    raw_items = split_list_items(phrase)
    items = [
        normalize_noun_phrase(item, drop_possessive=drop_possessive)
        for item in raw_items
    ]
    return [item for item in items if item]


def is_plural_phrase(phrase: str) -> bool:
    words = [strip_possessive(w) for w in phrase.split() if w not in DETERMINERS and w not in POSSESSIVES and w != ","]
    if not words:
        return False
    last = words[-1]
    return last.endswith("s") and not last.endswith("ss")


def starts_with_possessive(phrase: str) -> bool:
    words = [w for w in phrase.split() if w != ","]
    return bool(words) and words[0] in POSSESSIVES


def normalize_possessive_group(phrase: str) -> str:
    return normalize_noun_phrase(phrase, drop_possessive=True)


# ---------- Core logic ----------


def handle_statement(data, facts_path):
    subj_phrase = data["subj"]
    pred_phrase = data["pred"]
    is_neg = data["neg"]
    be = data.get("be")

    if not subj_phrase or not pred_phrase:
        return "Couldn't understand that statement."

    if starts_with_possessive(subj_phrase) and be in BE_VERBS:
        group = normalize_possessive_group(subj_phrase)
        owner = "me"
        items = normalize_list_items(pred_phrase)
        stored = []
        for item in items:
            append_fact(facts_path, group, [owner, item], negative=is_neg)
            stored.append(format_fact(group, [owner, item], negative=is_neg))
        if stored:
            return "Stored: " + ", ".join(stored) + "."
        return "Couldn't understand that statement."

    raw_subj_items = split_list_items(subj_phrase)
    raw_pred_items = split_list_items(pred_phrase)
    subj_items = [normalize_noun_phrase(item) for item in raw_subj_items]
    pred_items = [predicate_from_phrase(item) for item in raw_pred_items]
    subj_items = [s for s in subj_items if s]
    pred_items = [p for p in pred_items if p]

    if not subj_items or not pred_items:
        return "Couldn't understand that statement."

    stored = []
    if (
        len(raw_subj_items) == 1
        and len(raw_pred_items) >= 1
        and is_plural_phrase(raw_subj_items[0])
        and all(not is_plural_phrase(item) for item in raw_pred_items)
    ):
        category = normalize_noun_phrase(raw_subj_items[0])
        for item in pred_items:
            append_fact(facts_path, category, [item], negative=is_neg)
            stored.append(format_fact(category, [item], negative=is_neg))
    else:
        for subj in subj_items:
            for pred in pred_items:
                append_fact(facts_path, pred, [subj], negative=is_neg)
                stored.append(format_fact(pred, [subj], negative=is_neg))

    if stored:
        return "Stored: " + ", ".join(stored) + "."
    return "Couldn't understand that statement."


def handle_verb_statement(data, facts_path):
    subj_phrase = data["subj"]
    verb = normalize_verb(data["verb"])
    obj_phrase = data["obj"]
    is_neg = data["neg"]

    subj_items = normalize_list_items(subj_phrase)
    obj_items = normalize_list_items(obj_phrase)

    if not subj_items or not verb or not obj_items:
        return "Couldn't understand that statement."

    stored = []
    for subj in subj_items:
        for obj in obj_items:
            append_fact(facts_path, verb, [subj, obj], negative=is_neg)
            stored.append(format_fact(verb, [subj, obj], negative=is_neg))

    return "Stored: " + ", ".join(stored) + "."


def handle_question(data, facts_path):
    subj = normalize_noun_phrase(data["subj"])
    if not subj:
        return "Couldn't understand that question."

    unary_facts, unary_neg_facts, _, _ = load_facts(facts_path)
    preds = sorted(unary_facts.get(subj, set()))
    negs = sorted(unary_neg_facts.get(subj, set()))

    if not preds and not negs:
        return "I don't know."

    parts = []
    for p in preds:
        parts.append(f"{article_for(p)} {pretty_term(p)}")
    for p in negs:
        parts.append(f"not {article_for(p)} {pretty_term(p)}")

    if len(parts) == 1:
        return parts[0]
    return ", ".join(parts)


def handle_who_possessive(data, facts_path):
    group = normalize_possessive_group(data["group"])
    owner = "me"
    _, _, binary_facts, binary_neg_facts = load_facts(facts_path)
    pairs = sorted(binary_facts.get(group, set()))
    neg_pairs = sorted(binary_neg_facts.get(group, set()))

    results = [pretty_term(obj) for subj, obj in pairs if subj == owner]
    neg_results = [pretty_term(obj) for subj, obj in neg_pairs if subj == owner]

    if not results and not neg_results:
        return "I don't know."

    parts = []
    if results:
        parts.append(", ".join(results))
    if neg_results:
        parts.append("not " + ", ".join(neg_results))
    return "; ".join(parts)


def handle_who_predicate(data, facts_path):
    pred = normalize_noun_phrase(data["pred"])
    if not pred:
        return "Couldn't understand that question."

    unary_facts, unary_neg_facts, _, _ = load_facts(facts_path)
    results = sorted([subj for subj, preds in unary_facts.items() if pred in preds])
    neg_results = sorted([subj for subj, preds in unary_neg_facts.items() if pred in preds])

    if not results and not neg_results:
        return "I don't know."

    parts = []
    if results:
        parts.append(", ".join(pretty_term(r) for r in results))
    if neg_results:
        parts.append("not " + ", ".join(pretty_term(r) for r in neg_results))
    return "; ".join(parts)


def handle_object_query(data, facts_path):
    subj = normalize_noun_phrase(data["subj"])
    verb = normalize_verb(data["verb"])
    if not subj or not verb:
        return "Couldn't understand that question."

    _, _, binary_facts, binary_neg_facts = load_facts(facts_path)
    pairs = sorted(binary_facts.get(verb, set()))
    neg_pairs = sorted(binary_neg_facts.get(verb, set()))

    results = [pretty_term(obj) for s, obj in pairs if s == subj]
    neg_results = [pretty_term(obj) for s, obj in neg_pairs if s == subj]

    if not results and not neg_results:
        return "I don't know."

    parts = []
    if results:
        parts.append(", ".join(results))
    if neg_results:
        parts.append("not " + ", ".join(neg_results))
    return "; ".join(parts)


def handle_who_subject(data, facts_path):
    verb = normalize_verb(data["verb"])
    obj = normalize_noun_phrase(data["obj"])
    if not verb or not obj:
        return "Couldn't understand that question."

    _, _, binary_facts, binary_neg_facts = load_facts(facts_path)
    pairs = sorted(binary_facts.get(verb, set()))
    neg_pairs = sorted(binary_neg_facts.get(verb, set()))

    results = [pretty_term(subj) for subj, o in pairs if o == obj]
    neg_results = [pretty_term(subj) for subj, o in neg_pairs if o == obj]

    if not results and not neg_results:
        return "I don't know."

    parts = []
    if results:
        parts.append(", ".join(results))
    if neg_results:
        parts.append("not " + ", ".join(neg_results))
    return "; ".join(parts)


def process_text(text: str, facts_path: str):
    kind, data = parse_input(text)
    if kind == "empty":
        return "Enter a sentence or question."
    if kind == "statement":
        return handle_statement(data, facts_path)
    if kind == "verb_statement":
        return handle_verb_statement(data, facts_path)
    if kind == "question":
        return handle_question(data, facts_path)
    if kind == "who_possessive":
        return handle_who_possessive(data, facts_path)
    if kind == "who_predicate":
        return handle_who_predicate(data, facts_path)
    if kind == "what_object":
        return handle_object_query(data, facts_path)
    if kind == "who_object":
        return handle_object_query(data, facts_path)
    if kind == "who_subject":
        return handle_who_subject(data, facts_path)
    return (
        "Try 'Dogs and cats are animals.', 'Cats love fish.', "
        "'What is a cat?', 'Who are animals?', or 'What do cats love?'"
    )


# ---------- UI ----------

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self._set_app_icon()
        self.title("Prologger")
        self.geometry("820x520")
        self.minsize(680, 440)

        self.style = ttk.Style(self)
        self.style.theme_use("clam")

        self.theme_mode = "light"
        self._init_fonts()

        self.input_var = tk.StringVar()

        container = ttk.Frame(self, padding=0)
        container.pack(fill=tk.BOTH, expand=True)

        layout = ttk.Frame(container, padding=0)
        layout.pack(fill=tk.BOTH, expand=True, padx=18, pady=18)
        layout.columnconfigure(0, weight=0)
        layout.columnconfigure(1, weight=1)
        layout.rowconfigure(0, weight=1)

        sidebar = ttk.Frame(layout, style="Sidebar.TFrame", padding=12)
        sidebar.grid(row=0, column=0, sticky="ns")

        card = ttk.Frame(layout, style="Card.TFrame", padding=16)
        card.grid(row=0, column=1, sticky="nsew", padx=(14, 0))

        header = ttk.Frame(card, style="Card.TFrame")
        header.pack(fill=tk.X)
        title = ttk.Label(header, text="Prologger", style="Title.TLabel")
        title.pack(side=tk.LEFT)
        self.theme_btn = ttk.Button(
            header, text="Dark mode", style="Ghost.TButton", command=self.toggle_theme
        )
        self.theme_btn.pack(side=tk.RIGHT)

        facts_title = ttk.Label(sidebar, text="Facts", style="SidebarTitle.TLabel")
        facts_title.pack(anchor="w")

        list_frame = ttk.Frame(sidebar, style="Sidebar.TFrame")
        list_frame.pack(fill=tk.BOTH, expand=True, pady=(8, 8))
        self.facts_list = tk.Listbox(list_frame, height=12, activestyle="none")
        self.facts_list.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        facts_scroll = ttk.Scrollbar(list_frame, orient="vertical")
        facts_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.facts_list.config(yscrollcommand=facts_scroll.set)
        facts_scroll.config(command=self.facts_list.yview)

        facts_actions = ttk.Frame(sidebar, style="Sidebar.TFrame")
        facts_actions.pack(fill=tk.X)
        self.import_btn = ttk.Button(
            facts_actions, text="Import", style="Ghost.TButton", command=self.import_facts
        )
        self.import_btn.pack(side=tk.LEFT, padx=(0, 6))
        self.export_btn = ttk.Button(
            facts_actions, text="Export", style="Ghost.TButton", command=self.export_facts
        )
        self.export_btn.pack(side=tk.LEFT)

        self.input_label = ttk.Label(
            card, text="Enter a sentence or question", style="Muted.TLabel"
        )
        self.input_label.pack(anchor="w", pady=(12, 4))

        self.entry = ttk.Entry(card, textvariable=self.input_var, style="Modern.TEntry")
        self.entry.pack(fill=tk.X, pady=(0, 10))
        self.entry.bind("<Return>", self.on_submit)

        self.submit_btn = ttk.Button(
            card, text="Submit", style="Accent.TButton", command=self.on_submit
        )
        self.submit_btn.pack(anchor="w")

        self.output_label = ttk.Label(card, text="Output", style="Muted.TLabel")
        self.output_label.pack(anchor="w", pady=(16, 4))
        self.output = tk.Text(card, height=12, wrap="word")
        self.output.pack(fill=tk.BOTH, expand=True)
        self.output.configure(state="disabled")

        self.info = ttk.Label(
            card, text=f"Facts file: {os.path.abspath(FACTS_FILE)}", style="Muted.TLabel"
        )
        self.info.pack(anchor="w", pady=(10, 0))

        self.apply_theme(self.theme_mode)
        self.entry.focus_set()
        self.refresh_facts_list()

    def _set_app_icon(self):
        icon_png = resource_path("icon.png")
        icon_ico = resource_path("icon.ico")
        try:
            if os.path.exists(icon_png):
                self._icon_image = tk.PhotoImage(file=icon_png)
                self.iconphoto(True, self._icon_image)
        except tk.TclError:
            pass
        try:
            if os.name == "nt" and os.path.exists(icon_ico):
                self.iconbitmap(icon_ico)
        except tk.TclError:
            pass

    def on_submit(self, event=None):
        text = self.input_var.get()
        response = process_text(text, FACTS_FILE)
        self.append_output(f"> {text}\n{response}\n\n")
        self.input_var.set("")
        self.refresh_facts_list()

    def append_output(self, text):
        self.output.configure(state="normal")
        self.output.insert("end", text)
        self.output.configure(state="disabled")
        self.output.see("end")

    def refresh_facts_list(self):
        self.facts_list.delete(0, tk.END)
        if not os.path.exists(FACTS_FILE):
            return
        try:
            with open(FACTS_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    self.facts_list.insert(tk.END, line)
        except OSError:
            self.facts_list.insert(tk.END, "Unable to read facts file")

    def import_facts(self):
        path = filedialog.askopenfilename(
            title="Import facts",
            filetypes=[("Prolog facts", "*.pl"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = f.read()
            if not data.strip():
                return
            with open(FACTS_FILE, "a", encoding="utf-8") as out:
                if not data.endswith("\n"):
                    data += "\n"
                out.write(data)
            self.append_output(f"Imported facts from {path}\n\n")
            self.refresh_facts_list()
        except OSError as exc:
            messagebox.showerror("Import failed", str(exc))

    def export_facts(self):
        path = filedialog.asksaveasfilename(
            title="Export facts",
            defaultextension=".pl",
            filetypes=[("Prolog facts", "*.pl"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            with open(FACTS_FILE, "r", encoding="utf-8") as f:
                data = f.read()
            with open(path, "w", encoding="utf-8") as out:
                out.write(data)
            self.append_output(f"Exported facts to {path}\n\n")
        except OSError as exc:
            messagebox.showerror("Export failed", str(exc))

    def _init_fonts(self):
        default_font = tkfont.nametofont("TkDefaultFont")
        available = set(tkfont.families(self))
        if "Segoe UI" in available:
            family = "Segoe UI"
        elif "Helvetica" in available:
            family = "Helvetica"
        else:
            family = default_font.cget("family")
        default_font.configure(family=family, size=11)
        self.text_font = tkfont.Font(self, family=family, size=11)
        self.title_font = tkfont.Font(self, family=family, size=18, weight="bold")

    def toggle_theme(self):
        self.theme_mode = "dark" if self.theme_mode == "light" else "light"
        self.apply_theme(self.theme_mode)

    def apply_theme(self, mode: str):
        colors = THEMES.get(mode, THEMES["light"])
        self.configure(bg=colors["bg"])

        self.style.configure("TFrame", background=colors["bg"])
        self.style.configure("Card.TFrame", background=colors["panel"])
        self.style.configure("Sidebar.TFrame", background=colors["panel"])

        self.style.configure(
            "TLabel", background=colors["panel"], foreground=colors["text"]
        )
        self.style.configure(
            "Muted.TLabel", background=colors["panel"], foreground=colors["muted"]
        )
        self.style.configure(
            "SidebarTitle.TLabel",
            background=colors["panel"],
            foreground=colors["text"],
            font=self.title_font,
        )
        self.style.configure(
            "Title.TLabel",
            background=colors["panel"],
            foreground=colors["text"],
            font=self.title_font,
        )

        self.style.configure(
            "Modern.TEntry",
            fieldbackground=colors["input_bg"],
            foreground=colors["text"],
            background=colors["input_bg"],
            borderwidth=0,
            relief="flat",
            padding=8,
        )

        self.style.configure(
            "Accent.TButton",
            background=colors["accent"],
            foreground=colors["accent_text"],
            borderwidth=0,
            padding=(16, 8),
        )
        self.style.map(
            "Accent.TButton",
            background=[("active", colors["accent_hover"])],
            foreground=[("active", colors["accent_text"])],
        )

        self.style.configure(
            "Ghost.TButton",
            background=colors["panel"],
            foreground=colors["muted"],
            borderwidth=0,
            padding=(10, 6),
        )
        self.style.map(
            "Ghost.TButton",
            background=[("active", colors["input_bg"])],
            foreground=[("active", colors["text"])],
        )

        self.entry.configure(style="Modern.TEntry", font=self.text_font)
        self.entry.configure(foreground=colors["text"])

        self.facts_list.configure(
            bg=colors["input_bg"],
            fg=colors["text"],
            selectbackground=colors["accent"],
            selectforeground=colors["accent_text"],
            borderwidth=0,
            highlightthickness=0,
            relief="flat",
            font=self.text_font,
        )

        self.output.configure(
            bg=colors["input_bg"],
            fg=colors["text"],
            insertbackground=colors["text"],
            selectbackground=colors["accent"],
            borderwidth=0,
            highlightthickness=0,
            relief="flat",
            padx=10,
            pady=8,
            font=self.text_font,
        )

        self.theme_btn.configure(
            text="Dark mode" if mode == "light" else "Light mode"
        )


if __name__ == "__main__":
    app = App()
    app.mainloop()
