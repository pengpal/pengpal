"""Draws the line, the avatar and the repo headers, then writes README.md.

Edit projects.json (oldest project first), then run:  python3 tools/build.py
Needs fonttools, because the lettering is turned into shapes.
"""
import json, math, re
from pathlib import Path
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ART = ROOT / "art"
USER = "https://github.com/pengpal"
GREEN, BLUSH = "#4FB783", "#FFA9C0"
THEMES = {
    "light": dict(ink="#000", soft="#59636e", green=GREEN),
    "dark": dict(ink="#f0f6fc", soft="#9198a1", green=GREEN),
}


def num(v):
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


# ---------- lettering

class Font:
    def __init__(self, name):
        f = TTFont(HERE / "font" / name)
        self.glyphs, self.cmap, self.units = f.getGlyphSet(), f.getBestCmap(), f["head"].unitsPerEm

    def width(self, text, size):
        return sum(self.glyphs[self.cmap[ord(c)]].width for c in text) * size / self.units

    def path(self, x, y, size, text, color, center=False):
        k, out = size / self.units, ""
        if center:
            x -= self.width(text, size) / 2
        for c in text:
            glyph = self.glyphs[self.cmap[ord(c)]]
            pen = SVGPathPen(self.glyphs, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
            glyph.draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
            out += pen.getCommands()
            x += glyph.width * k
        return f'<path fill="{color}" d="{out}"/>'


MEDIUM, BOLD = Font("Mali-Medium.ttf"), Font("Mali-Bold.ttf")


# ---------- hand-drawn strokes

def flatten(d):
    """SVG path (M L H V C Q, absolute) to lists of points, one per M."""
    subs, pts, cmd, i, x, y = [], None, "", 0, 0, 0
    tokens = re.findall(r"[A-Za-z]|-?\d*\.?\d+", d)

    def take(n):
        nonlocal i
        got = [float(v) for v in tokens[i:i + n]]
        i += n
        return got

    while i < len(tokens):
        if tokens[i].isalpha():
            cmd = tokens[i]
            i += 1
        if cmd == "M":
            x, y = take(2)
            pts = [(x, y)]
            subs.append(pts)
            cmd = "L"
            continue
        if cmd in "CQ":
            c = [(x, y)]
            v = take(6 if cmd == "C" else 4)
            c += list(zip(v[::2], v[1::2]))
            n = len(c) - 1
            for s in range(1, 25):
                t = s / 24
                w = [math.comb(n, k) * (1 - t) ** (n - k) * t ** k for k in range(n + 1)]
                pts.append((sum(a * p[0] for a, p in zip(w, c)), sum(a * p[1] for a, p in zip(w, c))))
            x, y = c[-1]
            continue
        if cmd == "L":
            x, y = take(2)
        elif cmd == "H":
            x, = take(1)
        elif cmd == "V":
            y, = take(1)
        else:
            raise ValueError(f"{cmd!r} is not supported in {d!r}")
        pts.append((x, y))
    return subs


def length(pts):
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))


def wobble(pts, seed=None):
    """Bend a stroke a little, as if by hand. Both ends stay where they were."""
    total = length(pts)
    seed = total * .37 if seed is None else seed
    noise = lambda a, s: math.sin(a * .071 + s) + .6 * math.sin(a * .163 + s * 2.3)
    n, out, j, done = max(3, round(total / 3)), [], 0, 0
    for i in range(n + 1):
        at = total * i / n
        while j < len(pts) - 2 and done + math.dist(pts[j], pts[j + 1]) < at:
            done += math.dist(pts[j], pts[j + 1])
            j += 1
        a, b = pts[j], pts[j + 1]
        step = math.dist(a, b)
        t = min(1, (at - done) / step) if step else 0
        k = .75 * max(0, min(1, at / 14, (total - at) / 14))
        out.append((a[0] + (b[0] - a[0]) * t + k * noise(at, seed), a[1] + (b[1] - a[1]) * t + k * noise(at, seed + 4)))
    d = f"M{num(out[0][0])} {num(out[0][1])}"
    for p, q in zip(out[1:-1], out[2:]):
        d += f"Q{num(p[0])} {num(p[1])} {num((p[0] + q[0]) / 2)} {num((p[1] + q[1]) / 2)}"
    return d + f"L{num(out[-1][0])} {num(out[-1][1])}"


def hand(d):
    return "".join(wobble(p) for p in flatten(d))


def stroke(d, width, color, fill="none"):
    return f'<path d="{hand(d)}" fill="{fill}" stroke="{color}" stroke-width="{width}"/>'


def place(pts, x, y, s):
    return [(x + a * s, y + b * s) for a, b in pts]


def extra(project, theme):
    s = project["extra"].replace("'", '"')
    for k, v in theme.items():
        s = s.replace("{" + k + "}", v)
    return re.sub(r'<path d="([^"]*)"', lambda m: f'<path d="{hand(m[1])}"', s)


def pencil(theme):
    return stroke("M0 0L6 -14L44 -52L54 -42L16 -4", 3.2, theme["ink"], GREEN) \
        + stroke("M16 -4L0 0M6 -14L16 -4", 3.2, theme["ink"])


# ---------- pictures

STYLE = """svg{fill:none;stroke-linecap:round;stroke-linejoin:round}
.e{transform-box:fill-box;transform-origin:center;animation:e 5.2s infinite}@keyframes e{0%,95%,to{transform:none}97.5%{transform:scaleY(.08)}}
"""
DRAW = """.l{stroke-dasharray:1 1.1;animation:l DURs linear both}@keyframes l{from{stroke-dashoffset:1}}
.x{animation:x .2s both}@keyframes x{from{opacity:0}}
.m{animation:m .01s DURs both}@keyframes m{to{visibility:hidden}}
.n{animation:n 4s ease-in-out infinite}@keyframes n{50%{transform:translateY(-2.5px) rotate(9deg)}}
"""
STILL = "@media (prefers-reduced-motion:reduce){*{animation:none!important}.m{display:none}}"


def svg(w, h, body, title, dur=None, top=0):
    """top adds room above, so the pencil is not cut off while it draws the tall parts."""
    css = STYLE + (DRAW.replace("DUR", f"{dur:.2f}") if dur else "") + STILL
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h + top}" viewBox="0 {-top} {w} {h + top}" role="img">'
            f"<title>{title}</title><style>{css}</style>{body}</svg>\n")


def drawn(pts, stops, theme, width, dur, facing):
    """One unbroken stroke, a pencil that follows it, and things that appear once it has passed them.

    stops is a list of (points drawn so far, svg)."""
    total = length(pts)
    body = f'<path id="l" class="l" pathLength="1" d="{wobble(pts)}" stroke="{theme["ink"]}" stroke-width="{width}"/>'
    for n, art in stops:
        body += f'<g class="x" style="animation-delay:{dur * length(pts[:n]) / total:.2f}s">{art}</g>'
    x, y = pts[-1]
    pen = pencil(theme)
    body += (f'<g class="m">{pen}<animateMotion dur="{dur:.2f}s" fill="freeze" calcMode="paced"><mpath href="#l"/></animateMotion></g>'
             f'<g class="x" style="animation-delay:{dur:.2f}s;animation-duration:.01s"><g transform="translate({num(x)} {num(y)}) scale({facing} 1)">{pen}</g></g>')
    return body


def p_head(theme):
    ink = theme["ink"]
    return (stroke("M-14 -23C-14 -53 32 -53 32 -23C32 7 -14 7 -14 -23", 4, ink) + stroke("M-14 -50V28", 4, ink)
            + f'<g class="e" fill="{ink}"><circle cx="2" cy="-25" r="2.8"/><circle cx="16" cy="-25" r="2.8"/></g>'
            + stroke("M4 -15Q9 -11 14 -15", 2.4, ink)
            + f'<g fill="{BLUSH}"><circle cx="-1.500" cy="-20.500" r="2.700"/><circle cx="19.500" cy="-20.500" r="2.700"/></g>')


def note(color, head=(4.8, 3.8), stem="M4 0V-17C6 -11 13 -11 10 -4", width=2.6):
    return (f'<path d="{stem}" stroke="{color}" stroke-width="{width}"/>'
            f'<ellipse cy="1" rx="{head[0]}" ry="{head[1]}" transform="rotate(-18 0 1)" fill="{color}"/>')


def line(projects, w, theme):
    s, gap, x, y, facing = .88, 122, 76, 88, 1
    pts, stops = [(35, y), (x, y)], []
    for p in projects:
        size = p["width"] * s
        if (facing > 0 and x + size > w - 50) or (facing < 0 and x - size < 50):
            edge = w - 46 if facing > 0 else 46
            bend = f"M{x} {y}H{edge}C{edge + facing * 56} {y} {edge + facing * 56} {y + gap} {edge} {y + gap}"
            pts += flatten(bend)[0][1:]
            x, y, facing = edge, y + gap, -facing
        left = x if facing > 0 else x - size
        shape = place(flatten(p["line"])[0], left, y, s)
        pts += shape if facing > 0 else shape[::-1]
        stops.append((len(pts), f'<g transform="translate({num(left)} {y}) scale({s})">{extra(p, theme)}</g>'
                      + MEDIUM.path(left + size / 2, y + 20, 11.5, p["label"], theme["soft"], center=True)))
        x += facing * size
    pts.append((x + facing * 18, y))
    stops.append((len(pts), f'<g transform="translate(67 38) rotate(8)"><g class="n">{note(GREEN)}</g></g>'))
    dur = min(6, length(pts) / 620)
    body = f'<g transform="translate(26 88)">{p_head(theme)}</g>' + drawn(pts, stops, theme, 4, dur, facing)
    return svg(w, y + 34, body, "pengpal: " + ", ".join(p["label"] for p in projects), dur, 20)


def still(s):
    """The finished picture, for people who ask their device for less motion."""
    s = re.sub(r'<g class="m">.*?</g>(?=<g class="x")', "", s)
    return s.replace(STILL, "*{animation:none!important}")


def header(p, theme):
    s, end, y = 1.3, 420, 108
    left = (end - p["width"] * s) / 2
    pts = [(2, y)] + place(flatten(p["line"])[0], left, y, s)
    stops = [(len(pts), f'<g transform="translate({num(left)} {y}) scale({s})">{extra(p, theme)}</g>')]
    pts.append((end, y))
    return svg(480, 132, drawn(pts, stops, theme, 4.4, 1.8, 1), p["repo"], 1.8, 24)


def drawing(p, theme, w, h, x, y, s, width):
    return f'<g transform="translate({x} {y}) scale({s})">{stroke(p["line"], width, theme["ink"])}{extra(p, theme)}</g>'


def work(p, theme):
    body = drawing(p, theme, 250, 152, 2, 82, 1.12, 3.6) + BOLD.path(2, 112, 18, p["repo"], theme["ink"])
    for i, t in enumerate(p["about"]):
        body += MEDIUM.path(2, 131 + i * 16, 13, t, theme["soft"])
    return svg(250, 152, body, p["repo"])


def featured_art(p, theme):
    return svg(int(p["width"] * 1.9 + 20), 150, drawing(p, theme, 0, 0, 4, 140, 1.9, 2.3), p["repo"])


def featured_text(p, theme):
    body = MEDIUM.path(0, 40, 15, "Try this one first", theme["soft"]) + BOLD.path(0, 76, 30, p["repo"], theme["ink"])
    for i, t in enumerate(p["about"]):
        body += MEDIUM.path(0, 104 + i * 20, 15, t, theme["soft"])
    return svg(300, 150, body, p["repo"])


def words(text, size, theme):
    return svg(math.ceil(BOLD.width(text, size)) + 4, round(size * 1.4), BOLD.path(0, size, size, text, theme["ink"]), text)


def avatar():
    ink = "#000"
    head = stroke("M-34 9C-34 -26.640 28 -26.640 28 9C28 44.640 -34 44.640 -34 9", 8.5, ink, "#fff")
    face = (f'<g transform="translate(-3 9) scale(.95)"><g fill="{ink}"><circle cx="-11" cy="-3" r="4.200"/><circle cx="11" cy="-3" r="4.200"/></g>'
            + stroke("M-6 7Q0 13 6 7", 3.6, ink) + f'<g fill="{BLUSH}"><circle cx="-18.500" cy="6" r="3.900"/><circle cx="18.500" cy="6" r="3.900"/></g></g>')
    tune = f'<g transform="translate(30 -22) rotate(8)">{note(ink, (7.5, 6), "M5 0V-22C8 -13 18 -13 14 -3", 5)}</g>'
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="1000" viewBox="-64 -64 128 128" fill="none" stroke-linecap="round" stroke-linejoin="round">'
            f'<title>pengpal</title><rect x="-64" y="-64" width="128" height="128" fill="{GREEN}"/>{stroke("M-34 -30V70", 8.5, ink)}{head}{face}{tune}</svg>\n')


# ---------- README

def img(name, theme, alt):
    return f'<img src="art/{name}-{theme}.svg" alt="{alt}">'


def picture(name, alt, narrow=None):
    dark, small, calm = "(prefers-color-scheme: dark)", "(max-width: 600px)", "(prefers-reduced-motion: reduce)"
    rows = [([dark], f"{name}-dark")]
    if narrow:
        rows = [([calm, dark, small], f"{narrow}-still-dark"), ([calm, small], f"{narrow}-still-light"),
                ([calm, dark], f"{name}-still-dark"), ([calm], f"{name}-still-light"),
                ([dark, small], f"{narrow}-dark"), ([small], f"{narrow}-light")] + rows
    sources = "".join(f'  <source media="{" and ".join(m)}" srcset="art/{f}.svg">\n' for m, f in rows)
    return f"<picture>\n{sources}  {img(name, 'light', alt)}\n</picture>"


def linked(p, names, alts):
    """GitHub drops links around <picture>, so a linked drawing is written once per theme."""
    return "\n".join(f'<a href="{USER}/{p["repo"]}#gh-{t}-mode-only">' + "".join(img(n, t, a) for n, a in zip(names, alts)) + "</a>" for t in THEMES)


def main():
    data = json.loads((HERE / "projects.json").read_text())
    projects = data["projects"]
    by_repo = {p["repo"]: p for p in projects}
    star = by_repo[data["featured"]]
    newest = [by_repo[r] for r in data["newest"]] or [p for p in reversed(projects) if p is not star][:3]
    (ART / "headers").mkdir(parents=True, exist_ok=True)
    for old in ART.rglob("*.svg"):
        old.unlink()
    for name, theme in THEMES.items():
        files = {"line": line(projects, 880, theme), "line-narrow": line(projects, 350, theme),
                 "hi": words("Hi, I'm pengpal.", 34, theme), "newest": words("Newest on the line", 20, theme),
                 "featured": featured_art(star, theme), "featured-text": featured_text(star, theme)}
        files |= {f"{f}-still": still(files[f]) for f in ("line", "line-narrow")}
        files |= {f"work-{p['repo']}": work(p, theme) for p in newest}
        files |= {f"headers/{p['repo']}": header(p, theme) for p in projects}
        for f, s in files.items():
            (ART / f"{f}-{name}.svg").write_text(s)
    (ART / "avatar.svg").write_text(avatar())
    about = lambda p: f"{p['repo']}: {' '.join(p['about'])}"
    readme = [picture("line", "One line that draws a letter p, then " + ", ".join(p["label"] for p in projects) + ", and ends at a pencil", "line-narrow"),
              picture("hi", "Hi, I'm pengpal."), "I make small things with code. This line is what I've made so far.",
              "<br>", "<p>\n" + linked(star, ["featured", "featured-text"], ["", "Try this one first. " + about(star)]) + "\n</p>",
              "<br>", picture("newest", "Newest on the line"),
              "<p>\n" + "\n".join(linked(p, [f"work-{p['repo']}"], [about(p)]) for p in newest) + "\n</p>"]
    (ROOT / "README.md").write_text("\n\n".join(readme) + "\n")
    print(f"{len(projects)} projects, {sum(f.stat().st_size for f in ART.rglob('*.svg')) // 1024} KB of drawings")


if __name__ == "__main__":
    main()
