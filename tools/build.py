"""Draws the line, the avatar and the repo headers, then writes README.md.

Edit projects.json (oldest project first; "also" lists more repos of the same project), then run:  python3 tools/build.py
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
    "light": dict(ink="#000", paper="#fff", soft="#59636e", green=GREEN),
    "dark": dict(ink="#f0f6fc", paper="#0d1117", soft="#9198a1", green=GREEN),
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


def wobble(pts, amount=.9):
    """Bend a stroke a little, as if by hand. Both ends stay where they were.

    The bend depends on where a point is, so a stroke that goes back over itself still looks like one line."""
    def noise(x, y, s):
        return math.sin(x * .061 + y * .043 + s) + .5 * math.sin(x * .113 - y * .127 + s * 2.3)

    total = length(pts)
    n, out, j, done = max(3, round(total / 2)), [], 0, 0
    for i in range(n + 1):
        at = total * i / n
        while j < len(pts) - 2 and done + math.dist(pts[j], pts[j + 1]) < at:
            done += math.dist(pts[j], pts[j + 1])
            j += 1
        a, b = pts[j], pts[j + 1]
        step = math.dist(a, b)
        t = min(1, (at - done) / step) if step else 0
        x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        k = amount * max(0, min(1, at / 14, (total - at) / 14))
        out.append((x + k * noise(x, y, 1), y + k * noise(x, y, 5)))
    d = f"M{num(out[0][0])} {num(out[0][1])}"
    for p, q in zip(out[1:-1], out[2:]):
        d += f"Q{num(p[0])} {num(p[1])} {num((p[0] + q[0]) / 2)} {num((p[1] + q[1]) / 2)}"
    return d + f"L{num(out[-1][0])} {num(out[-1][1])}"


def soften(pts, turn=3.2):
    """Round every corner the way a moving pen does. Both ends stay where they were."""
    total, step = length(pts), .8
    n, even, j, done = max(2, round(total / step)), [], 0, 0
    for i in range(n + 1):
        at = total * i / n
        while j < len(pts) - 2 and done + math.dist(pts[j], pts[j + 1]) < at:
            done += math.dist(pts[j], pts[j + 1])
            j += 1
        a, b = pts[j], pts[j + 1]
        d = math.dist(a, b)
        t = min(1, (at - done) / d) if d else 0
        even.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    out = []
    for i in range(n + 1):
        w = min(turn, i * step / 2.5, (n - i) * step / 2.5) / step
        k = min(int(w * 2.5), i, n - i)
        near = [(math.exp(-.5 * (q / w) ** 2) if w else 1, even[i + q]) for q in range(-k, k + 1)]
        whole = sum(g for g, _ in near)
        out.append((sum(g * p[0] for g, p in near) / whole, sum(g * p[1] for g, p in near) / whole))
    return out


def shape(project):
    return soften(flatten(project["line"])[0])


def hand(d):
    return "".join(wobble(p) for p in flatten(d))


def stroke(d, width, color, fill="none"):
    return f'<path d="{hand(d)}" fill="{fill}" stroke="{color}" stroke-width="{width}"/>'


def place(pts, x, y, s):
    return [(x + a * s, y + b * s) for a, b in pts]


def extra(project, theme, key="extra"):
    """The small parts: "extra" goes over the line, "under" is color laid down behind it."""
    s = project.get(key, "").replace("'", '"')
    for k, v in theme.items():
        s = s.replace("{" + k + "}", v)
    return re.sub(r'<path d="([^"]*)"', lambda m: f'<path d="{hand(m[1])}"', s)


def under(project, theme, x, y, s):
    art = extra(project, theme, "under")
    return art and f'<g transform="translate({num(x)} {num(y)}) scale({s})">{art}</g>'


def pencil(theme):
    return stroke("M0 0L6 -14L44 -52L54 -42L16 -4", 3.2, theme["ink"], GREEN) \
        + stroke("M16 -4L0 0M6 -14L16 -4", 3.2, theme["ink"])


# ---------- pictures

STYLE = """svg{fill:none;stroke-linecap:round;stroke-linejoin:round}
.e{transform-box:fill-box;transform-origin:center;animation:e 5.2s infinite}@keyframes e{0%,95%,to{transform:none}97.5%{transform:scaleY(.08)}}
.glow{animation:glow 3.6s ease-in-out WAITs infinite}@keyframes glow{50%{opacity:.35}}
.rays>*{animation:rays 4.4s ease-in-out WAITs infinite}@keyframes rays{0%,60%,to{opacity:1}30%{opacity:.25}}
.snow>*{animation:snow 7s ease-in-out WAITs infinite}@keyframes snow{0%,50%,to{transform:none;opacity:1}74%{transform:translateY(7px);opacity:0}75%{transform:translateY(-6px);opacity:0}}
"""
# Two soft blinks and a rest, like someone trying to get your attention.
CALL = ".call{transform-box:fill-box;transform-origin:center;animation:call 4s ease-in-out WAITs infinite}@keyframes call{0%,24%,48%,to{transform:none;opacity:1}12%,36%{transform:scale(.6);opacity:.25}}\n"
TUNE = ".tune>*{animation:tune .35s ease-out both}@keyframes tune{from{opacity:0;transform:translateY(7px)}60%{opacity:1;transform:translateY(-4px)}}\n"
DRAW = """.l{stroke-dasharray:1 1.1;animation:l DURs linear both}@keyframes l{from{stroke-dashoffset:1}}
.x{animation:x .2s both}@keyframes x{from{opacity:0}}
.m{animation:m .01s DURs both}@keyframes m{to{visibility:hidden}}
"""
STILL = "@media (prefers-reduced-motion:reduce){*{animation:none!important}.m{display:none}}"


def stagger(kind, count, wait, gap):
    """Start each small part a little after the one before it."""
    return "".join(f".{kind}>:nth-child({i + 1}){{animation-delay:{wait + i * gap:.2f}s}}" for i in range(count))


def svg(w, h, body, title, dur=None, top=0):
    """top adds room above, so the pencil is not cut off while it draws the tall parts."""
    wait = dur or 0  # the gentle movement begins once the line is drawn
    css = STYLE.replace("WAIT", f"{wait:.2f}")
    css += CALL.replace("WAIT", f"{wait:.2f}") if 'class="call"' in body else ""
    css += TUNE + stagger("tune", 3, wait, .4) if 'class="tune"' in body else ""
    css += stagger("rays", 3, wait, .35) if 'class="rays"' in body else ""
    css += stagger("snow", 5, wait, 1.3) if 'class="snow"' in body else ""
    css += (DRAW.replace("DUR", f"{dur:.2f}") if dur else "") + STILL
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h + top}" viewBox="0 {-top} {w} {h + top}" role="img">'
            f"<title>{title}</title><style>{css}</style>{body}</svg>\n")


def drawn(pts, stops, theme, width, dur, facing):
    """One unbroken stroke, a pencil that follows it, and things that appear once it has passed them.

    stops is a list of (points drawn so far, svg over the line, svg under it)."""
    total = length(pts)
    body = f'<path id="l" class="l" pathLength="1" d="{wobble(pts)}" stroke="{theme["ink"]}" stroke-width="{width}"/>'
    for n, art, under in stops:
        if under:
            body = f'<g class="x" style="animation-delay:{dur * length(pts[:n]) / total:.2f}s">{under}</g>' + body
        body += f'<g class="x" style="animation-delay:{dur * length(pts[:n]) / total:.2f}s">{art}</g>'
    x, y = pts[-1]
    pen = pencil(theme)
    body += (f'<g class="m">{pen}<animateMotion dur="{dur:.2f}s" fill="freeze" calcMode="paced"><mpath href="#l"/></animateMotion></g>'
             f'<g class="x" style="animation-delay:{dur:.2f}s;animation-duration:.01s"><g transform="translate({num(x)} {num(y)}) scale({facing} 1)">{pen}</g></g>')
    return body


# The letter p is a music note with its stem down: a solid, tilted head. The logo and the avatar use the same shape.
HEAD = dict(x=10, y=-21.3, rx=26, ry=20.4, tilt=-20)


def head_at(degrees):
    """A point on the edge of the head. 180 is the left end, 270 the top, 90 the bottom, before the tilt."""
    a, t = math.radians(degrees), math.radians(HEAD["tilt"])
    x, y = HEAD["rx"] * math.cos(a), HEAD["ry"] * math.sin(a)
    return HEAD["x"] + x * math.cos(t) - y * math.sin(t), HEAD["y"] + x * math.sin(t) + y * math.cos(t)


def p_line():
    """Up the stem, once around the head, back along its lower edge, and out along the ground."""
    left = min(range(120, 240), key=lambda a: head_at(a)[0])
    low = max(range(30, 150), key=lambda a: head_at(a)[1])
    around = [head_at(a) for a in range(left, left + 361, 5)]
    back = [head_at(a) for a in range(left, low, -5)]
    return [(around[0][0], 38), *around, *back, head_at(low), (HEAD["x"] + 16, 0), (50, 0)]


def p_face(theme):
    ink, paper = theme["ink"], theme["paper"]
    return (f'<ellipse cx="{HEAD["x"]}" cy="{HEAD["y"]}" rx="{HEAD["rx"]}" ry="{HEAD["ry"]}" transform="rotate({HEAD["tilt"]} {HEAD["x"]} {HEAD["y"]})" fill="{ink}"/>'
            f'<g transform="translate({HEAD["x"]} {HEAD["y"]}) scale(.72)">{smile(paper)}</g>')


def smile(color):
    """Eyes, mouth and cheeks around 0,0, leaning a little with the head."""
    return (f'<g transform="rotate(-8)"><g class="e" fill="{color}"><circle cx="-14.6" cy="-4.9" r="5.6"/><circle cx="14.6" cy="-4.9" r="5.6"/></g>'
            f'<path d="{wobble(flatten("M-8 8.5Q0 15.8 8 8.5")[0], .3)}" stroke="{color}" stroke-width="4.9"/>'
            f'<g fill="{BLUSH}"><circle cx="-25.6" cy="7.3" r="5.6"/><circle cx="25.6" cy="7.3" r="5.6"/></g></g>')


# The end of the line: it winds back and forth into the five lines of a staff, then comes down like a bar line.
STAFF = {
    "width": 230, "label": "",
    "line": "M0 0H194C205 0 205 -16 194 -16H24C13 -16 13 -32 24 -32H194C205 -32 205 -48 194 -48H24C13 -48 13 -64 24 -64H204"
            "C212 -64 215 -61 215 -53V-11C215 -3 218 0 225 0H230",
}


def tune(theme):
    """Three notes on the staff: one alone, then a pair joined by a beam. They come in one by one, as if played."""
    color = theme["green"]
    head = lambda x, y: f'<ellipse cx="{x}" cy="{y}" rx="10.5" ry="8" transform="rotate(-18 {x} {y})" fill="{color}"/>'
    notes = [stroke("M61 -19V-62C64 -51 77 -50 73 -38", 4.6, color) + head(52, -16),
             stroke("M115 -27V-74", 4.6, color) + head(106, -24),
             stroke("M161 -35V-82", 4.6, color) + stroke("M115 -72L161 -80", 9, color) + head(152, -32)]
    return '<g class="tune">' + "".join(f"<g>{n}</g>" for n in notes) + "</g>"


def line(projects, w, theme):
    s, gap, x, y, facing = .88, 122, 76, 88, 1
    pts = place(soften(p_line(), 1.6), 26, y, 1)
    stops = [(len(pts), f'<g transform="translate(26 {y})">{p_face(theme)}</g>', "")]
    for p in [*projects, STAFF]:
        size = p["width"] * s
        if (facing > 0 and x + size > w - 50) or (facing < 0 and x - size < 50):
            edge = w - 46 if facing > 0 else 46
            bend = f"M{x} {y}H{edge}C{edge + facing * 56} {y} {edge + facing * 56} {y + gap} {edge} {y + gap}"
            pts += flatten(bend)[0][1:]
            x, y, facing = edge, y + gap, -facing
        left = x if facing > 0 else x - size
        drawn_shape = place(shape(p), left, y, s)
        pts += drawn_shape if facing > 0 else drawn_shape[::-1]
        stops.append((len(pts), f'<g transform="translate({num(left)} {y}) scale({s})">{tune(theme) if p is STAFF else extra(p, theme)}</g>'
                      + MEDIUM.path(left + size / 2, y + 20, 11.5, p["label"], theme["soft"], center=True),
                      under(p, theme, left, y, s)))
        x += facing * size
    pts.append((x + facing * 18, y))
    dur = min(6, length(pts) / 760)
    body = drawn(pts, stops, theme, 4, dur, facing)
    return svg(w, y + 34, body, "pengpal: " + ", ".join(p["label"] for p in projects), dur, 20)


def still(s):
    """The finished picture, for people who ask their device for less motion."""
    s = re.sub(r'<g class="m">.*?</g>(?=<g class="x")', "", s)
    return s.replace(STILL, "*{animation:none!important}")


def header(p, theme):
    """As wide as a README, so the line runs from edge to edge."""
    s, end, y = 1.6, 772, 130
    left = (end - p["width"] * s) / 2
    pts = [(2, y)] + place(shape(p), left, y, s)
    stops = [(len(pts), f'<g transform="translate({num(left)} {y}) scale({s})">{extra(p, theme)}</g>', under(p, theme, left, y, s))]
    pts.append((end, y))
    return again(svg(830, 154, drawn(pts, stops, theme, 5, 2.4, 1), p["label"], 2.4, 24), 2.4)


HOLD, FADE = 10, 1  # seconds the finished picture stays, then takes to fade before the next round


def again(s, dur):
    """Draw, hold, fade and start over. A README picture can't tell when someone scrolls to it,
    so it repeats and whoever stops at the end of the page gets to see it drawn."""
    cycle = dur + HOLD + FADE + .3
    at = lambda t: f"{100 * t / cycle:.2f}%"
    frames = []

    def appear(m):
        t = float(m[1])
        frames.append(f".x{len(frames)}{{animation:x{len(frames)} {cycle:.2f}s linear infinite}}"
                      f"@keyframes x{len(frames)}{{0%,{at(t)}{{opacity:0}}{at(t + (.01 if m[2] else .2))},to{{opacity:1}}}}")
        return f'<g class="x{len(frames) - 1}">'

    s = re.sub(r'<g class="x" style="animation-delay:([\d.]+)s(;animation-duration:\.01s)?">', appear, s)
    loop = (f".l{{stroke-dasharray:1 1.1;animation:l {cycle:.2f}s linear infinite}}@keyframes l{{0%{{stroke-dashoffset:1}}{at(dur)},to{{stroke-dashoffset:0}}}}\n"
            f".m{{animation:m {cycle:.2f}s linear infinite}}@keyframes m{{0%,{at(dur)}{{visibility:visible}}{at(dur + .01)},to{{visibility:hidden}}}}\n"
            f".c{{animation:c {cycle:.2f}s linear infinite}}@keyframes c{{0%,{at(dur + HOLD)}{{opacity:1}}{at(dur + HOLD + FADE)},to{{opacity:0}}}}\n"
            + "\n".join(frames) + "\n")
    s = s.replace(DRAW.replace("DUR", f"{dur:.2f}"), loop)
    s = s.replace(f'<animateMotion dur="{dur:.2f}s" fill="freeze" calcMode="paced">',
                  f'<animateMotion dur="{cycle:.2f}s" repeatCount="indefinite" calcMode="linear" keyPoints="0;1;1" keyTimes="0;{dur / cycle:.4f};1">')
    return s.replace("</style>", '</style><g class="c">').replace("</svg>", "</g></svg>")


def drawing(p, theme, w, h, x, y, s, width):
    return f'<g transform="translate({x} {y}) scale({s})">{extra(p, theme, "under")}<path d="{wobble(shape(p))}" stroke="{theme["ink"]}" stroke-width="{width}"/>{extra(p, theme)}</g>'


def work(p, theme):
    body = drawing(p, theme, 250, 152, 2, 82, 1.12, 3.6) + BOLD.path(2, 112, 18, p["repo"], theme["ink"])
    for i, t in enumerate(p["about"]):
        body += MEDIUM.path(2, 131 + i * 16, 13, t, theme["soft"])
    return svg(250, 152, body, p["repo"])


def featured_art(p, theme):
    return svg(int(p["width"] * 1.8 + 20), 150, drawing(p, theme, 0, 0, 4, 136, 1.8, 3.2), p["repo"])


def featured_text(p, theme):
    body = MEDIUM.path(0, 40, 15, "This one's looking out for you", theme["soft"]) + BOLD.path(0, 76, 30, p["repo"], theme["ink"])
    for i, t in enumerate(p["about"]):
        body += MEDIUM.path(0, 104 + i * 20, 15, t, theme["soft"])
    return svg(300, 150, body, p["repo"])


def words(text, size, theme):
    return svg(math.ceil(BOLD.width(text, size)) + 4, round(size * 1.4), BOLD.path(0, size, size, text, theme["ink"]), text)


def avatar():
    """The first p of the logo, close up and smiling."""
    ink, s, x, y = "#000", 2.1, 4, -6
    stem = x - 16.75 * s  # its outer edge meets the left end of the head
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="1000" viewBox="-64 -64 128 128" fill="none" stroke-linecap="round" stroke-linejoin="round">'
            f'<title>pengpal</title><rect x="-64" y="-64" width="128" height="128" fill="{GREEN}"/>'
            f'<ellipse cx="{x}" cy="{y}" rx="{num(21 * s)}" ry="{num(16.5 * s)}" transform="rotate(-20 {x} {y})" fill="{ink}"/>'
            f'<path d="M{num(stem)} {num(y + 4 * s)}V72" stroke="{ink}" stroke-width="{7.5 * s}"/>'
            f'<g transform="translate({x} {y})">{smile("#fff")}</g></svg>\n')


# ---------- README

def img(name, theme, alt):
    return f'<img src="art/{name}-{theme}.svg" alt="{alt}">'


def picture(name, alt, narrow=None):
    dark, small, calm = "(prefers-color-scheme: dark)", "(max-width: 600px)", "(prefers-reduced-motion: reduce)"
    rows = [([dark], f"{name}-dark")]
    if narrow:
        # When someone fixes GitHub to dark, it drops every other condition and takes the first dark row,
        # so the full-width drawing has to come first.
        rows = [([dark, "(min-width: 601px)", "(prefers-reduced-motion: no-preference)"], f"{name}-dark"),
                ([calm, dark, small], f"{narrow}-still-dark"), ([calm, small], f"{narrow}-still-light"),
                ([calm, dark], f"{name}-still-dark"), ([calm], f"{name}-still-light"),
                ([dark, small], f"{narrow}-dark"), ([small], f"{narrow}-light")] + rows
    sources = "".join(f'  <source media="{" and ".join(m)}" srcset="art/{f}.svg">\n' for m, f in rows)
    return f"<picture>\n{sources}  {img(name, 'light', alt)}\n</picture>"


def linked(p, names, alts):
    """One plain link around the drawings. Theme switching stays in <picture>, so nothing is added to the address."""
    drawings = "".join(f'<picture><source media="(prefers-color-scheme: dark)" srcset="art/{n}-dark.svg">{img(n, "light", a)}</picture>' for n, a in zip(names, alts))
    return f'<a href="{USER}/{p["repo"]}">{drawings}</a>'


def main():
    data = json.loads((HERE / "projects.json").read_text())
    projects = data["projects"]
    by_repo = {p["repo"]: p for p in projects}
    star = by_repo[data["featured"]]
    newest = [by_repo[r] for r in data["newest"]] or [p for p in reversed(projects) if p is not star][:3]
    (ART / "headers").mkdir(parents=True, exist_ok=True)
    made = {ART / "avatar.svg"}
    for name, theme in THEMES.items():
        files = {"line": line(projects, 880, theme), "line-narrow": line(projects, 350, theme),
                 "hi": words("Hi, I'm pengpal.", 34, theme), "newest": words("Newest on the line", 20, theme),
                 "featured": featured_art(star, theme), "featured-text": featured_text(star, theme)}
        files |= {f"{f}-still": still(files[f]) for f in ("line", "line-narrow")}
        files |= {f"work-{p['repo']}": work(p, theme) for p in newest}
        files |= {f"headers/{repo}": header(p, theme) for p in projects for repo in [p["repo"], *p.get("also", [])]}
        for f, s in files.items():
            made.add(ART / f"{f}-{name}.svg")
            (ART / f"{f}-{name}.svg").write_text(s)
    (ART / "avatar.svg").write_text(avatar())
    for old in set(ART.rglob("*.svg")) - made:
        old.unlink()
    about = lambda p: f"{p['repo']}: {' '.join(p['about'])}"
    readme = [picture("line", "One line that draws a letter p, then " + ", ".join(p["label"] for p in projects) + ", then turns into a music staff with three notes and ends at a pencil", "line-narrow"),
              picture("hi", "Hi, I'm pengpal."), "That's me, humming at the start of the line.<br>The first stretch is from my student days, when I'd show up with an idea and friends would jump in.<br>I still like making little things with code, and every time I finish one, the line gets longer.",
              "<br>", "<p>\n" + linked(star, ["featured", "featured-text"], ["", "This one's looking out for you. " + about(star)]) + "\n</p>",
              "<br>", picture("newest", "Newest on the line"),
              "<p>\n" + "\n".join(linked(p, [f"work-{p['repo']}"], [about(p)]) for p in newest) + "\n</p>"]
    (ROOT / "README.md").write_text("\n\n".join(readme) + "\n")
    print(f"{len(projects)} projects, {sum(f.stat().st_size for f in ART.rglob('*.svg')) // 1024} KB of drawings")


if __name__ == "__main__":
    main()
