"""
Run this whenever you update the source data files:

    python build_kb.py

Reads everything in ./data (CSVs, .md files) and rebuilds kb_chunks.json.
Commit the new kb_chunks.json and redeploy to Vercel.
"""
import csv
import json
import re
import os
from pathlib import Path

# ── Paths ─────────────────────────────────────────────────────────────────────
DATA_DIR    = Path(__file__).parent / "data"
OUTPUT_PATH = Path(__file__).parent / "kb_chunks.json"

chunks   = []
chunk_id = 0


def clean(text: str) -> str:
    if not isinstance(text, str):
        return ""
    text = re.sub(r"\\-",  "-",  text)
    text = re.sub(r"\\\(", "(",  text)
    text = re.sub(r"\\\)", ")",  text)
    text = re.sub(r"\s+",  " ",  text)
    return text.strip()


def add(text: str, source: str, category: str = ""):
    global chunk_id
    text = clean(text)
    if len(text) < 20:
        return
    chunks.append({"id": str(chunk_id), "text": text,
                   "source": source, "category": category})
    chunk_id += 1


# ── 1. Macros ─────────────────────────────────────────────────────────────────
def load_macros():
    path = DATA_DIR / "macros.csv"
    if not path.exists():
        return
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            name = (row.get("name") or "").strip()
            body = (row.get("body_text") or "").strip()
            if name and body and body.lower() != "nan":
                add(f"[{name}]\n{body}", f"macros/{name}", "macros")
    print(f"  macros: {chunk_id} chunks")


# ── 2. Shortcuts (main) ───────────────────────────────────────────────────────
def load_shortcuts_main():
    path = DATA_DIR / "shortcuts_main.csv"
    if not path.exists():
        return
    before = chunk_id
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            name = (row.get("name") or "").strip()
            body = (row.get("Unnamed: 2") or "").strip()
            if name and body and body.lower() != "nan":
                add(f"[{name}]\n{body}", f"shortcuts/{name}", "shortcuts")
    print(f"  shortcuts_main: {chunk_id - before} chunks")


# ── 3. Shortcuts (extra Q&A) ──────────────────────────────────────────────────
def load_shortcuts_extra():
    path = DATA_DIR / "shortcuts_extra.csv"
    if not path.exists():
        return
    before = chunk_id
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        for row in reader:
            if len(row) < 2:
                continue
            q, a = row[0].strip(), row[1].strip()
            if q.lower() in ("nan", "") or a.lower() in ("nan", ""):
                continue
            add(f"Q: {q}\nA: {a}", f"shortcuts_extra/{q[:60]}", "shortcuts_extra")
    print(f"  shortcuts_extra: {chunk_id - before} chunks")


# ── 4. Shortcuts (recommendations) ───────────────────────────────────────────
def load_shortcuts_recommendations():
    path = DATA_DIR / "shortcuts_recommendations.csv"
    if not path.exists():
        return
    before = chunk_id
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        for row in reader:
            if len(row) < 3:
                continue
            q, a = row[1].strip(), row[2].strip()
            if q.lower() in ("nan", "question", "") or a.lower() in ("nan", "answer", ""):
                continue
            add(f"Concern: {q}\nRecommendation: {a}",
                f"recommendations/{q[:60]}", "recommendations")
    print(f"  shortcuts_recs: {chunk_id - before} chunks")


# ── 5. Skincare regimens ──────────────────────────────────────────────────────
def load_regimens():
    import csv as csv_mod
    path = DATA_DIR / "skincare_regimens.csv"
    if not path.exists():
        return
    before = chunk_id

    CONCERN_COLS = ["Toner", "Hydrator", "Acne / Acne-Prone", "Hyperpigmentation",
                    "Niacinamide", "Anti-Aging", "Exfoliator", "Brightening",
                    "Squalane", "Moisturizer"]

    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv_mod.DictReader(f)
        for row in reader:
            rows.append(row)

    # 5a. Unique products per concern
    products_by_concern: dict = {c: set() for c in CONCERN_COLS}
    for row in rows:
        for col in CONCERN_COLS:
            val = (row.get(col) or "").strip()
            if val and val.lower() != "nan":
                products_by_concern[col].add(val)
    for col, products in products_by_concern.items():
        if products:
            add(f"Minimalist products for {col}: {' | '.join(sorted(products))}",
                f"regimens/products_for_{col}", "regimens")

    # 5b. Routines with special notes
    seen_notes = set()
    for row in rows:
        note = (row.get("Notes") or "").strip()
        am   = (row.get("AM Routine") or "").strip()
        pm   = (row.get("PM Routine") or "").strip()
        if not note or note.lower() == "nan" or note in seen_notes:
            continue
        if not am or am.lower() == "nan":
            continue
        seen_notes.add(note)
        concerns = [f"{c}: {row.get(c,'').strip()}" for c in CONCERN_COLS
                    if (row.get(c) or "").strip() and row.get(c, "").strip().lower() != "nan"]
        text = f"Skincare routine ({note}):\n"
        if concerns:
            text += "Products: " + " | ".join(concerns) + "\n"
        text += f"AM: {am}\nPM: {pm}"
        add(text, f"regimens/special_{note[:40]}", "regimens")

    # 5c. Sample of diverse complete routines
    step = max(1, len(rows) // 200)
    for i, row in enumerate(rows[::step][:200]):
        am = (row.get("AM Routine") or "").strip()
        pm = (row.get("PM Routine") or "").strip()
        if not am or am.lower() == "nan" or not pm or pm.lower() == "nan":
            continue
        concerns = [f"{c}: {row.get(c,'').strip()}" for c in CONCERN_COLS
                    if (row.get(c) or "").strip() and row.get(c, "").strip().lower() != "nan"]
        if not concerns:
            continue
        text = f"Complete routine for: {' | '.join(concerns)}\nAM: {am}\nPM: {pm}"
        add(text, f"regimens/routine_{i}", "regimens")

    print(f"  regimens: {chunk_id - before} chunks")


# ── 6. CX documentation (.md files) ──────────────────────────────────────────
def load_md_files():
    before = chunk_id
    for md_file in sorted(DATA_DIR.glob("*.md")):
        content = md_file.read_text(encoding="utf-8")
        paragraphs = [p.strip() for p in re.split(r"\n\n+", content) if p.strip()]
        current = ""
        for para in paragraphs:
            if len(current) + len(para) < 1000:
                current += ("\n" if current else "") + para
            else:
                if current:
                    add(current, md_file.name, "policies")
                current = para
        if current:
            add(current, md_file.name, "policies")
    print(f"  md_files: {chunk_id - before} chunks")


# ── Run ───────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("Building knowledge base...")
    load_macros()
    load_shortcuts_main()
    load_shortcuts_extra()
    load_shortcuts_recommendations()
    load_regimens()
    load_md_files()

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(chunks, f, ensure_ascii=False, indent=2)

    from collections import Counter
    cats = Counter(c["category"] for c in chunks)
    print(f"\n✅ {len(chunks)} total chunks → {OUTPUT_PATH}")
    for cat, n in sorted(cats.items()):
        print(f"   {cat}: {n}")
