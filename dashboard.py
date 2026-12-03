"""Render a self-contained local view. User data is displayed as text."""
from html import escape

SECTIONS = {
    "overview": "Overview", "questions": "Questions", "candidates": "Candidates",
    "missing": "Missing records", "provenance": "Provenance",
}


def text(value):
    return escape(str(value), quote=True)


def render_dashboard(state, issues, coverage, batches):
    state = state if isinstance(state, dict) else {}
    title = text(state.get("title", "Research topic"))
    nav = "".join(f'<a href="#{key}">{label}</a>' for key, label in SECTIONS.items())
    counts = {"search": 0, "citation": 0, "zotero": 0}
    provenance = []
    candidates = []
    for filename, batch in batches:
        if not isinstance(batch, dict):
            provenance.append(f"<li>{text(filename)} | invalid batch</li>")
            continue
        status = batch.get("status")
        kind = filename.split("-", 1)[0]
        rows = batch.get("candidates")
        count = (len(rows) if status == "completed" and isinstance(rows, list)
                 and kind in counts else 0)
        if count:
            counts[kind] += count
            titles = "".join(f"<li>{text(row.get('title', ''))}</li>"
                             for row in rows if isinstance(row, dict))
            candidates.append(f"<details><summary>{text(filename)}"
                              f" ({count})</summary><ul>{titles}</ul></details>")
        fields = ("provider", "seed", "direction", "run", "at", "status", "error")
        details = " | ".join(f"{key}: {text(batch[key])}" for key in fields if key in batch)
        provenance.append(f"<li>{text(filename)} | {details}</li>")
    questions = []
    verified = sum(item["verified"] for item in coverage.values())
    counters = sum(item["counter_found"] for item in coverage.values())
    rows = state.get("questions")
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        key = row.get("id")
        item = coverage.get(key) if isinstance(key, str) else None
        status = ""
        if item:
            status = "verified" if item["verified"] else "unknown"
            if item["counter_found"]:
                status += " | counter found"
                if not item["counter_reviewed"]:
                    status += " | counter review pending"
            elif item["counter_reviewed"]:
                status += " | reviewed, none recorded"
            else:
                status += " | counter review pending"
            status = f"<small>{status}</small>"
        questions.append(f"<li><strong>{text(key)}</strong> {text(row.get('text', ''))}{status}</li>")
    content = {
        "overview": f"<p>Question coverage: {verified}/{len(coverage)} leaf questions. "
                    f"Verified: {verified} | Unknown: {len(coverage) - verified} | "
                    f"Counter found: {counters}.</p><p>Structural gate: "
                    f"{'incomplete' if issues else 'passed'}. "
                    "Coverage reflects eligible human records and requires source review.</p>",
        "questions": "<ul>" + "".join(questions) + "</ul>",
        "candidates": f"<p>Search: {counts['search']} | Citation: {counts['citation']} | "
                      f"Zotero: {counts['zotero']}. Retained rows across batches, before cross-batch "
                      "deduplication. Candidates require human selection and review.</p>" + "".join(candidates),
        "missing": "<ul>" + "".join(f"<li>{text(issue)}</li>" for issue in issues) + "</ul>"
                   if issues else "<p>All structural checks passed.</p>",
        "provenance": "<ul>" + ("".join(provenance) or "<li>No batches recorded.</li>") + "</ul>",
    }
    sections = "".join(f'<section id="{key}"><h2>{label}</h2>{content[key]}</section>'
                       for key, label in SECTIONS.items())
    return f"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>{title}</title>
<style>
* {{ box-sizing: border-box }}
body {{ margin: auto; max-width: 72rem; padding: 2rem; background: #edf4f2;
       color: #162d29; font: 1rem/1.55 system-ui, sans-serif; overflow-wrap: anywhere }}
h1, h2 {{ line-height: 1.2 }}
nav {{ display: flex; flex-wrap: wrap; gap: .7rem }}
a {{ color: #07594e; padding: .35rem }}
main {{ display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 1rem; margin-top: 1rem }}
section {{ background: #fff; border: 1px solid #bccfc9; border-radius: .6rem; padding: 1rem }}
#overview {{ grid-column: 1 / -1 }}
small {{ display: block; color: #33584f }}
summary {{ cursor: pointer }}
@media (max-width: 44rem) {{ body {{ padding: .8rem }} main {{ grid-template-columns: 1fr }} }}
</style>
<header><h1>{title}</h1><nav aria-label="Sections">{nav}</nav></header>
<main>{sections}</main>
</html>
"""
