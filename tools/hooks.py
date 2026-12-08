"""MkDocs hooks: link rule references.

References to rules in this event issue link within it. References to chapters it does
not include (e.g. Rule 3.24, Chapter 6, Appendix D) link to the SSR in force, which
applies for everything outside Chapters 2 and 16-18 (data/ssr-in-force.json).
"""
import json
import posixpath
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import linkrefs  # noqa: E402

_LOCAL = {}
IN_FORCE = json.loads((ROOT / "data/ssr-in-force.json").read_text(encoding="utf-8"))


def on_pre_build(config, **kwargs):
    rules, chapters, appendices = linkrefs.build_index(Path(config["docs_dir"]))
    _LOCAL.update(rule=rules, chapter=chapters, appendix=appendices)


def external(kind, key):
    page = IN_FORCE[kind if kind != "rule" else "rules"].get(key)
    if not page:
        return None
    return IN_FORCE["base"] + page + (f"#{key}" if kind == "rule" else "")


def on_page_content(html_text, page, config, **kwargs):
    if not page.file.src_uri.startswith("ssr/"):
        return html_text
    here_dir = posixpath.dirname(page.file.dest_uri) or "."

    def href_for(kind, key):
        rel = _LOCAL.get(kind, {}).get(key)
        if rel:
            target = rel[:-3] + ".html"
            if target == page.file.dest_uri:
                return f"#{key}" if kind == "rule" else "#"
            return posixpath.relpath(target, here_dir) + (f"#{key}" if kind == "rule" else "")
        return external(kind, key)

    out = linkrefs.link_html(html_text, href_for)
    # links into the published SSR: mark them, open in a new tab, no hover preview
    return out.replace('<a class="rule-ref" href="https://', '<a class="rule-ref-ext" target="_blank" rel="noopener" '
                       'href="https://')
