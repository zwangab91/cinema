"""Turn the skill's markdown into a small static site with the media shown inline.

Usage: python3 make_html.py SRC_DIR SITE_DIR   (needs python-markdown: pip install markdown)
SRC_DIR holds the playbook (SKILL.md, checks.md), reference/, case/ (with case/issues/ and case/appendix/) and media/.
SITE_DIR gets index.html (from SKILL.md), one page per markdown file in the same folders, and a copy of media/.
"""
import html, json, pathlib, re, shutil, sys
import markdown

SRC, SITE = map(pathlib.Path, sys.argv[1:3])
TITLE = "Film studio skill"

CSS = """
:root{color-scheme:light dark;--bg:light-dark(#ffffff,#0e151c);--ink:light-dark(#18212b,#e6eaee);
--soft:light-dark(#5a6672,#a3afba);--rule:light-dark(#dfe4e8,#26323d);--band:light-dark(#16303a,#0a1218);
--green:light-dark(#2c7a68,#5fb8a2);--blue:light-dark(#285a86,#7fb2dd);--seal:#c23b22;--tint:light-dark(#f2f6f5,#141e26)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
html{scroll-padding-top:72px}
body{margin:0;background:var(--bg);color:var(--ink);font:16.5px/1.62 "Noto Sans SC","PingFang SC",system-ui,sans-serif;overflow-x:clip}
a{color:var(--blue)}a:hover{color:var(--green)}
header{background:var(--band);color:#eef3f1;padding:14px max(4vw,16px);display:flex;gap:14px;align-items:center;flex-wrap:wrap}
header a{color:#eef3f1;text-decoration:none}
.seal{background:var(--seal);color:#fff;font:600 18px/1 "Noto Serif SC",serif;padding:7px 8px;border-radius:3px}
.brand{font:600 18px/1.2 "Noto Serif SC",serif}
nav.scroll{display:flex;gap:4px 14px;overflow-x:auto;padding:8px max(4vw,16px);border-bottom:1px solid var(--rule);font-size:14px;background:var(--tint)}
nav.scroll a{flex:none;text-decoration:none;color:var(--soft);padding:6px 0}
nav.scroll a.on{color:var(--ink);font-weight:600;border-bottom:2px solid var(--seal)}
main{max-width:1180px;margin:0 auto;padding:28px max(4vw,16px) 80px}
main :is(p,ul,ol,blockquote,h1,h2,h3,h4,pre,.pending){max-width:78ch}
h1,h2,h3,h4{font-family:"Noto Serif SC","Songti SC",serif;line-height:1.15;font-weight:600}
h1{font-size:clamp(32px,4.4vw,48px);margin:.2em 0 .5em;line-height:1.05}
h2{font-size:clamp(23px,2.6vw,30px);margin:2.1em 0 .6em;padding-top:.6em;border-top:1px solid var(--rule)}
h3{font-size:20px;margin:1.6em 0 .4em}
main.log h2{font-size:16px;line-height:1.4;font-weight:600;font-family:inherit;color:var(--soft);margin:1.6em 0 .3em;padding-top:.9em}
h4{font-size:17px;margin:1.3em 0 .3em}
blockquote{margin:1em 0;padding:.4em 1em;border-left:3px solid var(--green);background:var(--tint);border-radius:0 6px 6px 0}
code{font:14px/1.5 ui-monospace,SFMono-Regular,Menlo,monospace;overflow-wrap:anywhere;background:var(--tint);padding:1px 4px;border-radius:4px}
pre{overflow-x:auto;background:var(--tint);padding:12px 14px;border-radius:8px}
pre code{background:none;padding:0}
.tw{overflow-x:auto;margin:1em 0}
figure.hero{margin:0 0 1.6em;max-width:none}figure.hero img{width:100%;aspect-ratio:21/9;object-fit:cover;border-radius:8px;display:block}
table{border-collapse:collapse;font-size:14.5px;min-width:100%}
th,td{border-bottom:1px solid var(--rule);padding:7px 10px;text-align:left;vertical-align:top}
th{font-weight:600;background:var(--tint)}
img,video{max-width:100%;height:auto;border-radius:6px}
p:has(>a>img){display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,200px),1fr));gap:8px;max-width:none}
p>a>img{display:block;width:100%;height:170px;object-fit:cover;border:1px solid var(--rule)}
p>img{display:block;max-height:520px;margin:.6em 0;border:1px solid var(--rule)}
figure>img{max-height:560px;width:auto;border:1px solid var(--rule)}
figure{margin:1.6em 0;max-width:1100px}
figure .pair{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:10px}
figure .pair div{position:relative}
figure .pair span{position:absolute;left:0;top:0;background:#16262f;color:#fff;font-size:13px;line-height:1.5;padding:4px 10px;border-radius:8px 0 6px 0}  /* opaque, at the corner: covers the label burned into the jpg for md readers */
figcaption{font-size:14px;color:var(--soft);margin-top:6px}
.pending{border:1px dashed var(--rule);padding:10px 12px;color:var(--soft);font-size:14px;border-radius:6px}
a.cite{font-size:.86em;text-decoration:none;background:var(--tint);padding:0 4px;border-radius:4px;white-space:nowrap}
.lead{font-size:18px;color:var(--soft);max-width:70ch}
footer{color:var(--soft);font-size:13px;border-top:1px solid var(--rule);padding:20px max(4vw,16px)}
@media(max-width:600px){table{font-size:13px}}
"""

PAGES = []  # (md path relative to SRC, html path relative to SITE, short label)


def html_name(rel):
    rel = str(rel)
    if rel == "SKILL.md":
        return "index.html"
    return re.sub(r"\.md$", ".html", rel)


def collect():
    order = ["SKILL.md", "checks.md"]
    order += [f"reference/{p.name}" for p in sorted((SRC / "reference").glob("*.md"))]
    order += ["case/README.md"] + [f"case/{p.name}" for p in sorted((SRC / "case").glob("[0-9][0-9]-*.md"))]
    for sub in ("case/issues", "case/appendix"):
        d = SRC / sub
        if d.is_dir():
            order += [f"{sub}/{p.name}" for p in sorted(d.glob("*.md"), key=lambda p: (p.name != "INDEX.md", p.name))]
    order += ["case/scripts/README.md"]  # round 12: the map of Tianmu's helper scripts (the scripts are not pages)
    for name in order:
        if (SRC / name).exists():
            PAGES.append((name, html_name(name)))


def label(rel):
    first = (SRC / rel).read_text().split("\n", 1)[0]
    t = re.sub(r"^#\s*", "", first).strip()
    if rel == "SKILL.md":
        return "Playbook"
    return t


ISSUE_HOME = {}  # OWN-### -> html page holding it


def index_issues():
    for rel, out in PAGES:
        if rel.startswith("case/issues/") and not rel.endswith("INDEX.md"):
            for m in re.finditer(r"(?m)^#{2,4} .*?(OWN-\d{3})", (SRC / rel).read_text()):
                ISSUE_HOME.setdefault(m.group(1), out)


def up(out):
    return "../" * out.count("/")


TOKEN = r"(?:O\d{3}|OWN-\d{3}|QA1)"


def link_token(tok, out):
    if tok.startswith("OWN-"):
        page = ISSUE_HOME.get(tok)
        return f'<a class="cite" href="{up(out)}{page}#{tok.lower()}">{tok}</a>' if page else tok
    return f'<a class="cite" href="{up(out)}case/appendix/owner-voice.html#{tok.lower()}">{tok}</a>'


def cite(text, out):
    def rep(m):
        inner = m.group(1)
        return re.sub(TOKEN, lambda t: link_token(t.group(0), out), inner)
    pat = r"\[((?:" + TOKEN + r")(?:\s*[,;–—-]\s*" + TOKEN + r")*)\](?!\()"
    # leave code alone: a citation written as an example (`[O123]`) is shown as written, not as a link
    parts = re.split(r"(```.*?```|`[^`\n]+`)", text, flags=re.S)
    return "".join(x if i % 2 else re.sub(pat, rep, x) for i, x in enumerate(parts))


LABELS = json.loads((SRC / "media/gen/labels.json").read_text()) if (SRC / "media/gen/labels.json").exists() else {}


def media_block(attrs, out):
    a = {k: v1 or v2 for k, v1, v2 in re.findall(r'(\w+)=(?:"([^"]*)"|(\S+))', attrs)}
    mid, cap = a.get("id", ""), html.escape(a.get("caption", ""))
    base = up(out) + "media/"
    if a.get("kind") == "owner-picture" and a.get("file"):
        f = a["file"]
        if (SRC / "media/owner" / f).exists():
            return f'<figure><img src="{base}owner/{f}" alt="{cap}" loading="lazy"><figcaption>{cap}</figcaption></figure>'
    gen = SRC / "media/gen"
    if (gen / f"{mid}.mp4").exists():
        return (f'<figure><video controls preload="metadata" src="{base}gen/{mid}.mp4"'
                + (f' poster="{base}gen/{mid}.jpg"' if (gen / f"{mid}.jpg").exists() else "")
                + f'></video><figcaption>{cap}</figcaption></figure>')
    if (gen / f"{mid}-before.jpg").exists() and (gen / f"{mid}-after.jpg").exists():
        lab = LABELS.get(mid, {})
        lb = html.escape(lab.get("before") or ("Before · " + a.get("before", ""))).rstrip(" ·")
        la = html.escape(lab.get("after") or ("After · " + a.get("after", ""))).rstrip(" ·")
        return (f'<figure><div class="pair"><div><img src="{base}gen/{mid}-before.jpg" alt="before" loading="lazy">'
                f'<span>{lb}</span></div><div><img src="{base}gen/{mid}-after.jpg" alt="after" loading="lazy">'
                f'<span>{la}</span></div></div><figcaption>{cap}</figcaption></figure>')
    if (gen / f"{mid}.jpg").exists():
        return f'<figure><img src="{base}gen/{mid}.jpg" alt="{cap}" loading="lazy"><figcaption>{cap}</figcaption></figure>'
    return f'<div class="pending">Media not yet rendered: {cap or html.escape(mid)}</div>'


def render(rel, out, nav):
    text = (SRC / rel).read_text()
    text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)      # a skill's front matter is for agents only
    text = re.sub(r"(?m)^.*<!-- media-links -->\s*$\n?", "", text)   # the markdown's link lines; the figure replaces them
    text = re.sub(r"(?m)^<!--\s*media:(.*?)-->\s*$", lambda m: "\n" + media_block(m.group(1), out) + "\n", text)
    text = re.sub(r"\]\(((?!https?:|#)[^)\s]+?)\.md(#[^)]*)?\)",
                  lambda m: "](" + html_name(m.group(1) + ".md") + (m.group(2) or "") + ")", text)
    text = re.sub(r"\]\(SKILL\.html", "](index.html", text)
    text = cite(text, out)
    md = markdown.Markdown(extensions=["tables", "fenced_code", "attr_list", "sane_lists", "toc"],
                           extension_configs={"toc": {"permalink": False}})
    body = md.convert(text)
    # a | inside code in a table row is written \| so the row keeps its columns; the code shows a plain |
    body = re.sub(r"<code>(.*?)</code>", lambda m: "<code>" + m.group(1).replace("\\|", "|") + "</code>", body,
                  flags=re.S)
    body = re.sub(r"<table>", '<div class="tw"><table>', body).replace("</table>", "</table></div>")
    if rel == "case/README.md" and (SRC / "media/gen/hero.jpg").exists():
        hero = (f'<figure class="hero"><img src="{up(out)}media/gen/hero.jpg" alt="Mount Tianmu above a sea of cloud, '
                'from the finished film"><figcaption>天姥连天向天横 — Mount Tianmu, shot A05 of the finished film '
                '(film v19)</figcaption></figure>')
        body = body.replace("</h1>", "</h1>" + hero, 1)
    title = label(rel)
    links = "".join(
        f'<a href="{up(out)}{o}"{" class=on" if o == out else ""}>{html.escape(l)}</a>' for o, l in nav)
    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(TITLE if rel == 'SKILL.md' else title)}</title>
<meta name="claude:search" content="A playbook for making photoreal films of classical Chinese poems with AI models: the stages, the checks a film must pass, and the full case record of a Li Bai film (Tianmu), with before and after pictures of every issue the reviewer flagged.">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@400;600&family=Noto+Serif+SC:wght@600&display=swap" rel="stylesheet">
<style>{CSS}</style></head><body>
<header><span class="seal">影</span><a class="brand" href="{up(out)}index.html">{TITLE}</a></header>
<nav class="scroll">{links}</nav>
<main{' class="log"' if rel.startswith("case/appendix/") else ""}>{body}</main>
<footer>Written from the Tianmu session, 12–17 Dec 2026. The markdown copy is the source; this page is generated from it.</footer>
</body></html>"""
    dest = SITE / out
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(page)


def main():
    collect()
    index_issues()
    # the playbook first, then the case's front page, its issues and the owner's messages, then the reference pages;
    # the case's stage pages are reached from the case's front page
    top = ["SKILL.md", "checks.md", "case/README.md", "case/issues/INDEX.md", "case/appendix/owner-voice.md"]
    names = {"SKILL.md": "Playbook", "checks.md": "Checks", "case/README.md": "Tianmu case",
             "case/issues/INDEX.md": "Issues", "case/appendix/owner-voice.md": "Owner's messages"}
    nav = [(html_name(r), names[r]) for r in top if any(r == p for p, _ in PAGES)]
    nav += [(out, re.sub(r"^\d\d\s*·\s*", "", label(rel))) for rel, out in PAGES if rel.startswith("reference/")]
    for rel, out in PAGES:
        render(rel, out, nav)
    if (SRC / "media").is_dir():
        shutil.copytree(SRC / "media", SITE / "media", dirs_exist_ok=True)
    print(len(PAGES), "pages")


main()
