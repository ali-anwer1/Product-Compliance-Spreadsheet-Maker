"""Help menu (24 Nov, user): README.md and docs\\*.md shown as formatted pages in the default browser.

No Markdown package is installed, so this converts the subset the docs use: headings, paragraphs, bullet and
numbered lists (one nesting level, wrapped lines), tables, code blocks, `code`, **bold**, *italic*, links and
images. Pages are written to outputs\\logs\\gui\\help\\ on every open (they're small), links between the .md files
point to the other pages, images to the files in docs\\images\\.
"""
import html
import re
from pathlib import Path

PAGES = (("README.md", "User guide"), ("docs/window-reference.md", "Every screen"),
         ("docs/how-it-works.md", "How it works"), ("docs/commands.md", "Terminal commands"),
         ("docs/limitations.md", "Limitations"), ("docs/troubleshooting.md", "Troubleshooting"),
         ("docs/setup.md", "Setup"), ("docs/local-models.md", "Local AI models"),
         ("docs/developers.md", "For developers"))

CSS = """body{font:15px/1.55 'Segoe UI',sans-serif;max-width:980px;margin:24px auto;padding:0 24px;color:#222}
nav{font-size:13px;border-bottom:1px solid #ddd;padding-bottom:8px;margin-bottom:16px}nav a{margin-right:14px}
h1{font-size:28px;border-bottom:1px solid #ddd;padding-bottom:6px}h2{font-size:22px;border-bottom:1px solid #eee;
padding-bottom:4px;margin-top:32px}h3{font-size:18px;margin-top:24px}code{background:#f3f3f3;padding:1px 4px;
border-radius:3px;font:13px Consolas,monospace}pre{background:#f6f8fa;padding:12px;overflow:auto;border-radius:4px}
pre code{background:none;padding:0}table{border-collapse:collapse;margin:12px 0}th,td{border:1px solid #ccc;
padding:5px 9px;vertical-align:top}th{background:#eef2f8}img{max-width:100%;border:1px solid #ddd;margin:8px 0}
a{color:#0b5cad}blockquote{border-left:4px solid #ddd;margin:0;padding-left:12px;color:#555}"""


def slug(text: str) -> str:
    """GitHub-style heading anchor: lower case, punctuation dropped, spaces → '-'."""
    t = re.sub(r"<[^>]+>", "", text).strip().lower()
    t = re.sub(r"[^\w\- ]", "", t)
    return t.replace(" ", "-")


def page_name(md: str) -> str:
    return Path(md).stem.replace("README", "index") + ".html"


class _Ctx:
    def __init__(self, src: Path, root: Path):
        self.src, self.root = src, root
        self.known = {(root / p).resolve(): page_name(p) for p, _ in PAGES}

    def url(self, target: str, image: bool = False) -> str:
        if re.match(r"^[a-z]+:", target) or target.startswith("#"):
            return target
        path, _, anchor = target.partition("#")
        full = (self.src.parent / path).resolve()
        if image:
            return full.as_uri()
        if full in self.known:
            return self.known[full] + (f"#{anchor}" if anchor else "")
        return full.as_uri() + (f"#{anchor}" if anchor else "")


def inline(text: str, ctx: _Ctx) -> str:
    parts = re.split(r"(`[^`]+`)", text)
    out = []
    for p in parts:
        if p.startswith("`") and p.endswith("`") and len(p) > 1:
            out.append(f"<code>{html.escape(p[1:-1])}</code>")
            continue
        p = html.escape(p, quote=False)
        p = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)",
                   lambda m: f'<img alt="{m[1]}" src="{html.escape(ctx.url(m[2], True))}">', p)
        p = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: f'<a href="{html.escape(ctx.url(m[2]))}">{m[1]}</a>', p)
        p = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", p)
        p = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", p)
        out.append(p)
    return "".join(out)


LIST_RE = re.compile(r"^(\s*)([-*]|\d+\.)\s+(.*)$")


def to_html(md: str, ctx: _Ctx) -> str:
    lines = md.replace("\r\n", "\n").split("\n")
    out, para, i = [], [], 0

    def flush():
        if para:
            out.append(f"<p>{inline(' '.join(para), ctx)}</p>")
            para.clear()

    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            flush()
            code = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                code.append(lines[i])
                i += 1
            out.append(f"<pre><code>{html.escape(chr(10).join(code))}</code></pre>")
            i += 1
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            flush()
            n, text = len(m[1]), m[2].strip()
            out.append(f'<h{n} id="{slug(text)}">{inline(text, ctx)}</h{n}>')
            i += 1
            continue
        if line.strip() in ("---", "***"):
            flush()
            out.append("<hr>")
            i += 1
            continue
        if line.lstrip().startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]):
            flush()
            def cells(s):
                return [c.strip() for c in s.strip().strip("|").split("|")]
            head = cells(line)
            rows = []
            i += 2
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                rows.append(cells(lines[i]))
                i += 1
            out.append("<table><tr>" + "".join(f"<th>{inline(c, ctx)}</th>" for c in head) + "</tr>" +
                       "".join("<tr>" + "".join(f"<td>{inline(c, ctx)}</td>" for c in r) + "</tr>" for r in rows) +
                       "</table>")
            continue
        if line.startswith(">"):
            flush()
            quote = []
            while i < len(lines) and lines[i].startswith(">"):
                quote.append(lines[i].lstrip("> ").rstrip())
                i += 1
            out.append(f"<blockquote>{inline(' '.join(quote), ctx)}</blockquote>")
            continue
        m = LIST_RE.match(line)
        if m and not m[1]:
            flush()
            i = _list(lines, i, out, ctx)
            continue
        if not line.strip():
            flush()
        else:
            para.append(line.strip())
        i += 1
    flush()
    return "\n".join(out)


def _list(lines: list[str], i: int, out: list[str], ctx: _Ctx) -> int:
    """A list from line i: items at indent 0, wrapped lines appended, one nested level (indent ≥ 2)."""
    tag = "ol" if LIST_RE.match(lines[i])[2][0].isdigit() else "ul"
    items: list[dict] = []
    while i < len(lines):
        line = lines[i]
        m = LIST_RE.match(line)
        if m and not m[1]:
            items.append({"text": [m[3]], "sub": [], "subtag": "ul"})
        elif m and len(m[1]) >= 2 and items:
            items[-1]["sub"].append([m[3]])
            items[-1]["subtag"] = "ol" if m[2][0].isdigit() else "ul"
        elif line.startswith((" ", "\t")) and line.strip() and items:
            (items[-1]["sub"][-1] if items[-1]["sub"] else items[-1]["text"]).append(line.strip())
        else:
            break
        i += 1
    out.append(f"<{tag}>")
    for it in items:
        sub = ""
        if it["sub"]:
            sub = f"<{it['subtag']}>" + "".join(f"<li>{inline(' '.join(s), ctx)}</li>" for s in it["sub"]) + \
                  f"</{it['subtag']}>"
        out.append(f"<li>{inline(' '.join(it['text']), ctx)}{sub}</li>")
    out.append(f"</{tag}>")
    return i


def render_all(root: Path, out_dir: Path) -> dict[str, Path]:
    """Every page in PAGES that exists → out_dir\\<name>.html. Returns {md path: html file}."""
    out_dir.mkdir(parents=True, exist_ok=True)
    nav = " ".join(f'<a href="{page_name(p)}">{t}</a>' for p, t in PAGES if (root / p).exists())
    done = {}
    for p, title in PAGES:
        src = root / p
        if not src.exists():
            continue
        body = to_html(src.read_text(encoding="utf-8"), _Ctx(src, root))
        dest = out_dir / page_name(p)
        dest.write_text(f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{title} – Compliance Agent"
                        f"</title><style>{CSS}</style></head><body><nav>{nav}</nav>{body}</body></html>",
                        encoding="utf-8")
        done[p] = dest
    return done
