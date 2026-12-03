"""Render research records as inert Markdown data with generated internal links."""
import json


def literal(row):
    # Indented code with dangerous syntax and control characters represented as escapes.
    escapes = {ord(char): f"\\u{ord(char):04x}" for char in "![]<>&`"}
    escapes.update({code: f"\\u{code:04x}" for code in (
        0x85, 0x2028, 0x2029, 0x202A, 0x202B, 0x202C, 0x202D, 0x202E,
        0x2066, 0x2067, 0x2068, 0x2069,
    )})
    data = json.dumps(row, ensure_ascii=False, indent=2).translate(escapes)
    return "\n".join("    " + line for line in data.split("\n"))


def render(state, issues):
    notes = {}
    edges = {}
    questions = {}
    papers = {}

    def add(name, row):
        notes[name] = row
        edges[name] = []

    def link(name, target):
        if target and target != name and target not in edges[name]:
            edges[name].append(target)

    add("Index", {"title": state.get("title"), "zotero_status": state.get("zotero_status"),
                  "open_checks": issues})
    for index, row in enumerate(state["questions"], 1):
        name = f"Question-{index}"
        add(name, row)
        questions[row["id"]] = name
    for row in state["questions"]:
        key = row["id"]
        if "." in key:
            parent = questions.get(key.rsplit(".", 1)[0])
            if parent:
                link(questions[key], parent)
                link(parent, questions[key])
    for index, (key, row) in enumerate(state["selected"].items(), 1):
        name = f"Paper-{index}"
        add(name, {"citekey": key, **row})
        papers[key] = name
    for section, label in (
        ("evidence", "Evidence"), ("counter", "Counter"), ("gaps", "Gap"),
        ("reproduction", "Reproducibility"),
    ):
        for index, row in enumerate(state[section], 1):
            name = f"{label}-{index}"
            add(name, row)
            for target in (questions.get(row.get("question")), papers.get(row.get("citekey"))):
                if target:
                    link(name, target)
                    link(target, name)
    for name in notes:
        link("Index", name)
        link(name, "Index")
    gate = "incomplete" if issues else "passed"
    index_intro = (f"Structural gate: {gate}.\n\n"
                   "This gate checks human records and structure. Scientific conclusions "
                   "require human review.\n\n")
    return {
        f"{name}.md": f"# {name}\n\n" + (index_intro if name == "Index" else "")
        + literal(row) + "\n\n"
        + "".join(f"- [[{target}]]\n" for target in edges[name])
        for name, row in notes.items()
    }
