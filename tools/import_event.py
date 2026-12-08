"""Import the WPFG 2027 event issue PDF into rule pages (docs/ssr/*.md).

    python tools/import_event.py docs/source/NRAA_WPFG_2027_Standard_Shooting_Rules_FINAL.pdf

Produces the same markup as the main SSR library: one anchor per rule number, so every
rule can be linked to (e.g. chapter-16-...#16.5.11). The text is taken as issued; changes
are made afterwards in Markdown, through pull requests.
"""
import re
import sys
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "ssr"
NUM = re.compile(r"^(\d{1,2}(?:\.\d{1,2}){1,5})\.?$")
CHAPTER_HEAD = re.compile(r"^(\d{1,2})\.\s+(.+)$")
BANNER = "LLIIMMIITTEEDD"
PARTS = {2: "Part 1 — Safety and Control of Competitions", 16: "Part 3 — Service Shooting Disciplines",
         17: "Part 3 — Service Shooting Disciplines", 18: "Part 3 — Service Shooting Disciplines"}


def slug(s):
    s = re.sub(r"\[.*?\]|\(.*?\)", "", s).lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def is_bold(font):
    return "Bold" in font


def is_command(font):
    return "BoldItalic" in font or "ExtraBoldItalic" in font


def line_markup(words):
    """Rebuild a line from words, marking commands (bold italic) and bold runs."""
    out, run, kind = [], [], None

    def flush():
        if not run:
            return
        text = " ".join(run)
        if kind == "cmd":
            out.append(f"***{text}***")
        elif kind == "bold":
            out.append(f"**{text}**")
        else:
            out.append(text)

    for w in words:
        k = "cmd" if is_command(w["fontname"]) else "bold" if is_bold(w["fontname"]) else None
        if k != kind:
            flush()
            run, kind = [], k
        run.append(w["text"])
    flush()
    s = " ".join(out)
    s = re.sub(r"\*\*\* ?([.,;:])", r"***\1", s)
    return s


def table_md(rows, field_table=False):
    def cell(c):
        lines = [l.strip() for l in (c or "").strip().split("\n") if l.strip()]
        out = []
        for l in lines:
            if out:
                prev = out[-1]
                starts_cmd = bool(re.match(r"^([A-Z]{2,}|Detail\b|Is\b|Are\b|Standby\b|Spotters\b|\d+\.|\[|-)", l))
                prev_open = not re.search(r"[.?!:]$", prev)
                prev_cmd = bool(re.match(r"^[A-Z]{2,}[A-Z ,\-–/]*$", prev)) or prev.startswith(("DETAIL", "Detail"))
                if re.search(r"\w-$", prev):          # a word split at a hyphen
                    out[-1] = prev + l
                    continue
                if re.search(r"\b(AND|MOVE|WATCH|STANDBY|,)$", prev) and re.match(r"^[A-Z]", l):
                    out[-1] = prev + " " + l           # a command wrapped onto two lines
                    continue
                if (l[:1].islower() or (prev_open and not starts_cmd and not prev_cmd)):
                    out[-1] = prev + " " + l
                    continue
            out.append(l)
        return "<br>".join(out).replace("|", "\\|")
    rows = [[cell(c) for c in r] for r in rows if any((c or "").strip() for c in r)]
    if not rows:
        return ""
    n = max(len(r) for r in rows)
    rows = [r + [""] * (n - len(r)) for r in rows]
    if field_table:
        head, body = ["Item", "Detail"][:n] + [""] * max(0, n - 2), rows
    else:
        head, body = rows[0], rows[1:]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * n]
    lines += ["| " + " | ".join(r) + " |" for r in body]
    return "\n".join(lines)


def items(pdf):
    """Text lines and tables, in reading order across all pages."""
    seq = []
    for pno, page in enumerate(pdf.pages):
        if pno == 0:
            continue  # cover
        tables = page.find_tables()
        boxes = [t.bbox for t in tables]

        def outside(obj):
            if obj.get("object_type") != "char":
                return True
            for x0, top, x1, bottom in boxes:
                if x0 - 1 <= obj["x0"] <= x1 + 1 and top - 1 <= obj["top"] <= bottom + 1:
                    return False
            return True
        body = page.filter(outside)
        words = body.extract_words(extra_attrs=["fontname", "size"], keep_blank_chars=False, use_text_flow=False)
        words = [w for w in words if w["size"] >= 7]  # drop the footer
        # group into lines by the words' vertical middle: bold italic sits a little higher than plain text
        words.sort(key=lambda w: (w["top"] + w["bottom"]) / 2)
        groups = []
        for w in words:
            mid = (w["top"] + w["bottom"]) / 2
            if groups and abs(groups[-1][0] - mid) <= 3.5:
                groups[-1][1].append(w)
            else:
                groups.append([mid, [w]])
        for _, gw in groups:
            ws = sorted(gw, key=lambda w: w["x0"])
            text = " ".join(w["text"] for w in ws)
            if re.match(r"^Page \d+ of \d+$", text):
                continue
            seq.append(("line", pno, ws[0]["top"], ws, text))
        for t in tables:
            seq.append(("table", pno, t.bbox[1], t.extract(), t.bbox))
    seq.sort(key=lambda it: (it[1], it[2]))
    # stitch tables that continue at the top of the next page
    merged = []
    for it in seq:
        if it[0] == "table" and merged:
            prev = merged[-1]
            if (prev[0] == "table" and it[1] == prev[1] + 1 and it[2] < 110
                    and len(it[3][0]) == len(prev[3][0])):
                prev[3].extend(it[3])
                continue
            if (prev[0] == "line" and prev[4].startswith(BANNER)) and len(merged) > 1 and merged[-2][0] == "table":
                pass
        merged.append(list(it))
    return merged


def build(pdf_path):
    pdf = pdfplumber.open(pdf_path)
    seq = items(pdf)
    chapters = {}  # n -> dict(title, blocks)
    cur_ch = None
    blocks = None   # list of [kind, num, text] for current chapter
    pending_heading = None
    for it in seq:
        if it[0] == "table":
            if blocks is None:
                continue
            rows = it[3]
            if blocks and blocks[-1][0] == "table" and len(blocks[-1][3][0]) == len(rows[0]) \
                    and (rows[0][0] or "").strip()[:1].isdigit() and (blocks[-1][3][-1][0] or "").strip()[:1].isdigit():
                blocks[-1][3].extend(rows)  # a numbered table continuing on the next page
                continue
            blocks.append(["table", None, "", rows])
            continue
        _, pno, top, ws, text = it
        fonts = {w["fontname"] for w in ws}
        size = max(w["size"] for w in ws)
        if text.startswith(BANNER):
            if not any(b[0] == "banner" for b in blocks):
                blocks.append(["banner", None, "Limited distribution chapter – not for wide publication"])
            continue
        heading_font = all("Tahoma" in f for f in fonts)
        m = CHAPTER_HEAD.match(text)
        if heading_font and size >= 12.5 and m:
            cur_ch = int(m.group(1))
            chapters[cur_ch] = {"title": m.group(2).strip(), "blocks": []}
            blocks = chapters[cur_ch]["blocks"]
            continue
        if blocks is None:
            continue
        first = ws[0]["text"]
        nm = NUM.match(first)
        if heading_font and nm and first.count(".") >= 1 and len(nm.group(1).split(".")) == 2:
            blocks.append(["section", nm.group(1), " ".join(w["text"] for w in ws[1:])])
            continue
        if heading_font and blocks and blocks[-1][0] == "section":
            blocks[-1][2] += " " + text
            continue
        if nm and ws[0]["x0"] < 80 and nm.group(1).split(".")[0] == str(cur_ch):
            blocks.append(["rule", nm.group(1), line_markup(ws[1:])])
            continue
        if text.upper().startswith(("WARNING", "NOTE:")) and blocks and blocks[-1][0] in ("section", "warning", "rule") and (
                blocks[-1][0] != "rule" or text.upper().startswith("WARNING")):
            blocks.append(["warning", None, line_markup(ws)])
            continue
        # continuation of the previous block
        if blocks and blocks[-1][0] in ("rule", "warning"):
            blocks[-1][2] += " " + line_markup(ws)
        else:
            blocks.append(["para", None, line_markup(ws)])
    return chapters


def render(n, ch):
    title = ch["title"]
    out = [f'---\ntitle: "Chapter {n} — {title}"\nedition: "WPFG 2027 event issue"\npart: "{PARTS.get(n, "")}"\n---\n',
           f"# Chapter {n} — {title}\n"]
    for b in ch["blocks"]:
        kind, num, text = b[0], b[1], b[2]
        if kind == "table":
            rows = b[3]
            field = len(rows[0]) == 2 and (rows[0][0] or "").strip().endswith(":")
            text = table_md(rows, field_table=field)
        if kind != "table":
            text = re.sub(r"\s+", " ", text).strip()
        if kind == "section":
            out.append(f"## {num} {text} {{ #{num} }}\n")
        elif kind == "rule":
            depth = num.count(".")
            out.append(f'<a class="rule-num" id="{num}" href="#{num}" data-depth="{depth}">{num}</a> {text}\n')
        elif kind == "banner":
            out.append(f'!!! warning "{text}"\n    Issued only for the 2027 World Police & Fire Games and associated '
                       f"WARA-approved preparation and practice at Pinjar. Not for broader NRAA implementation.\n")
        elif kind == "warning":
            body = re.sub(r"^\**WARNING[:.]?\**\s*:?\s*", "", text, flags=re.I)
            out.append(f'!!! danger "Warning"\n    {body}\n')
        elif kind == "table":
            out.append(text + "\n")
        else:
            out.append(text + "\n")
    return "\n".join(out)


if __name__ == "__main__":
    chs = build(sys.argv[1] if len(sys.argv) > 1 else ROOT / "docs/source/NRAA_WPFG_2027_Standard_Shooting_Rules_FINAL.pdf")
    OUT.mkdir(parents=True, exist_ok=True)
    for n, ch in chs.items():
        p = OUT / f"chapter-{n:02d}-{slug(ch['title'])}.md"
        p.write_text(render(n, ch), encoding="utf-8")
        nrules = sum(1 for b in ch["blocks"] if b[0] == "rule")
        print(f"{p.relative_to(ROOT)}: {nrules} rules, {sum(1 for b in ch['blocks'] if b[0]=='table')} tables")
