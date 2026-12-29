import argparse
import json
import random
from dataclasses import dataclass
from pathlib import Path

WORD = "hkyss"
GLYPHS = json.loads(Path(__file__).with_name("glyphs.json").read_text())
GLYPH_MIDDLE = 270
GLYPH_SCALE = 0.225

CARD, GAP, HINGE, CORNER = 240, 28, 4, 16
HALF = CARD / 2
NOTCH_WIDTH, NOTCH_HEIGHT = 8, 15
SPREAD = 28
MARGIN = 40
WIDTH = len(WORD) * (CARD + GAP) - GAP + 2 * MARGIN
HEIGHT = CARD + 2 * MARGIN

PAPER, PRINT = "#fff", "#f0ede6"
FLAP, WELL, SHADE = "#212020", "#060606", "#000"
STACK = ("#101010", "#3a3938", "#141414", "#3a3938", "#0c0c0c")
PIN = ("#2c2d2f", "#a4a6a8", "#66686b", "#1d1e1f")

LOOP = 30.0
FIRST_FLIP = (1.0, 2.6)
LAST_FLIP = 24.4
FALL = 0.42
UPRIGHT_SHARE = 0.757
REBOUND = 0.2
REBOUND_SCALE = 0.95
STEP = 0.5
STALL = (1.0, 1.7)
STALL_CHANCE = 0.3
INSTANT = 0.01
FADE = (0.08, 0.2)
REVEAL = (-0.015, 0.045)
NEARER = 1.035

DROP = "cubic-bezier(.52,.01,.76,.02)"
LANDING = "cubic-bezier(.71,.95,.75,.96)"
RISE = "cubic-bezier(.33,.67,.67,1)"
RETURN = "cubic-bezier(.33,0,.67,.33)"

BLANK, PLAIN = "blank", "plain"
DRUM_SIZE = 8


@dataclass
class Visit:
    char: str
    start: float
    end: float


def drum_of(rng, char):
    others = rng.sample([other for other in GLYPHS if other != char], DRUM_SIZE - 2)
    others.insert(rng.randint(2, 4), char)
    return [PLAIN, *others]


def visits_of(rng, char):
    drum = drum_of(rng, char)
    target = drum.index(char)
    clock = rng.uniform(*FIRST_FLIP)
    finish = rng.uniform(LAST_FLIP - 2, LAST_FLIP)
    visits = [Visit(BLANK, 0, clock)]

    def turn(flaps, chance):
        nonlocal clock
        for flap in flaps:
            dwell = STEP + (rng.uniform(*STALL) if flap != PLAIN and rng.random() < chance else 0)
            visits.append(Visit(flap, clock, clock + dwell))
            clock += dwell

    def hold(until):
        nonlocal clock
        visits.append(Visit(char, clock, until))
        clock = until

    turn(drum[1:target], STALL_CHANCE)
    away = drum[target + 1 :] + drum[:target]
    longest = len(away) * STEP + 3 * STALL[1]
    pause = clock + 3 + rng.expovariate(1 / 5)
    if pause + longest + 4 < finish:
        hold(pause)
        turn(away, STALL_CHANCE)
    hold(finish)
    turn(drum[target + 1 :], 0)
    visits.append(Visit(BLANK, clock, LOOP))
    return visits


def percent(seconds):
    return f"{seconds / LOOP * 100:.2f}".rstrip("0").rstrip(".") + "%"


def animation(name, stops):
    frames = "".join(
        f"{percent(moment)}{{{value}{f';animation-timing-function:{easing}' if easing else ''}}}"
        for moment, value, easing in stops
    )
    return f"@keyframes {name}{{{frames}}}#{name}{{animation-name:{name}}}"


def pose(height, width=1):
    return "transform:none" if height == width == 1 else f"transform:scale({width:g},{height:g})"


FLAT, UPRIGHT, GONE = pose(1), pose(0, NEARER), pose(0)


def blank_top(name, visit):
    lit, clear = f"opacity:1;{FLAT}", f"opacity:0;{FLAT}"
    stops = [(0, clear, ""), (visit.start + FADE[0], clear, ""), (visit.start + FADE[1], lit, "")] if visit.start else [(0, lit, "")]
    if visit.end == LOOP:
        return animation(name, stops + [(LOOP, lit, "")])
    upright = visit.end + FALL * UPRIGHT_SHARE
    hidden = f"opacity:0;{UPRIGHT}"
    fall = [(visit.end, lit, DROP), (upright, f"opacity:1;{UPRIGHT}", ""), (upright + INSTANT, hidden, "")]
    return animation(name, stops + fall + [(LOOP, hidden, "")])


def blank_bottom(name, visit):
    lit, clear = f"opacity:1;{FLAT}", f"opacity:0;{FLAT}"
    stops = [(0, lit, "")]
    if visit.start:
        hinge = visit.start + FALL * UPRIGHT_SHARE
        stops = [(0, GONE, ""), (hinge, UPRIGHT, LANDING), (visit.start + FALL, lit, "")]
    if visit.end == LOOP:
        return animation(name, stops + [(LOOP, lit, "")])
    landed = visit.end + FALL
    reveal = [(landed + REVEAL[0], lit, ""), (landed + REVEAL[1], clear, "")]
    return animation(name, stops + reveal + [(LOOP, clear, "")])


def letter_top(name, visit):
    upright = visit.end + FALL * UPRIGHT_SHARE
    stops = [
        (0, GONE, ""),
        (visit.start - INSTANT, GONE, ""),
        (visit.start, FLAT, ""),
        (visit.end, FLAT, DROP),
        (upright, UPRIGHT, ""),
        (upright + INSTANT, GONE, ""),
        (LOOP, GONE, ""),
    ]
    return animation(name, stops)


def letter_bottom(name, visit):
    landed = visit.start + FALL
    covered = visit.end + FALL + REBOUND
    stops = [
        (0, GONE, ""),
        (visit.start + FALL * UPRIGHT_SHARE, UPRIGHT, LANDING),
        (landed, FLAT, RISE),
        (landed + REBOUND / 2, pose(REBOUND_SCALE), RETURN),
        (landed + REBOUND, FLAT, ""),
        (covered, FLAT, ""),
        (covered + INSTANT, GONE, ""),
        (LOOP, GONE, ""),
    ]
    return animation(name, stops)


def dimming(name, visit):
    upright = visit.end + FALL * UPRIGHT_SHARE
    return animation(name, [(0, "opacity:0", ""), (visit.end, "opacity:0", DROP), (upright, "opacity:1", ""), (LOOP, "opacity:0", "")])


def cast_shadow(name, visit):
    upright = visit.end + FALL * UPRIGHT_SHARE
    settled = visit.end + FALL + REBOUND
    return animation(
        name,
        [
            (0, "opacity:0", ""),
            (visit.end, "opacity:0", DROP),
            (upright, "opacity:1", ""),
            (visit.end + FALL, "opacity:.45", ""),
            (settled, "opacity:.2", ""),
            (settled + INSTANT, "opacity:0", ""),
            (LOOP, "opacity:0", ""),
        ],
    )


def half_outline(direction):
    seam, notch = HINGE / 2 * direction, (HINGE / 2 + NOTCH_HEIGHT) * direction
    rim, bend = HALF * direction, (HALF - CORNER) * direction
    inner = HALF - NOTCH_WIDTH
    return (
        f"M{-inner:g} {seam:g}V{notch:g}H{-HALF:g}V{bend:g}Q{-HALF:g} {rim:g} {-HALF + CORNER:g} {rim:g}"
        f"H{HALF - CORNER:g}Q{HALF:g} {rim:g} {HALF:g} {bend:g}V{notch:g}H{inner:g}V{seam:g}z"
    )


def gradient(name, start, end, stops, horizontal=False):
    axis = f'x1="{start:g}" x2="{end:g}" y1="0" y2="0"' if horizontal else f'x1="0" x2="0" y1="{start:g}" y2="{end:g}"'
    marks = "".join(f'<stop offset="{offset:g}" stop-color="{color}" stop-opacity="{alpha:g}"/>' for offset, color, alpha in stops)
    return f'<linearGradient id="{name}" gradientUnits="userSpaceOnUse" {axis}>{marks}</linearGradient>'


def materials():
    dark, light = SHADE, PAPER
    seam = HINGE / 2
    return "".join(
        [
            gradient("tg", -HALF, -seam, [(0, light, 0.1), (0.62, light, 0.015), (0.62, dark, 0), (1, dark, 0.15)]),
            gradient("bg", seam, HALF, [(0, dark, 0.2), (0.14, dark, 0.06), (0.4, dark, 0), (1, dark, 0.12)]),
            gradient("tr", -HALF, -HALF + CORNER, [(0, light, 0.34), (1, light, 0)]),
            gradient("br", HALF - CORNER, HALF, [(0, light, 0), (1, light, 0.13)]),
            gradient("dg", -HALF, -seam, [(0, dark, 0.5), (1, dark, 0.3)]),
            gradient("cg", seam, HALF, [(0, dark, 0.62), (0.5, dark, 0.4), (1, dark, 0.15)]),
            gradient("pg", -NOTCH_HEIGHT, NOTCH_HEIGHT, [(0, PIN[0], 1), (0.3, PIN[1], 1), (0.6, PIN[2], 1), (1, PIN[3], 1)]),
            f'<path id="to" d="{half_outline(-1)}"/><path id="bo" d="{half_outline(1)}"/>',
            '<clipPath id="tc"><use href="#to"/></clipPath><clipPath id="bc"><use href="#bo"/></clipPath>',
        ]
    )


def rims(side):
    reach = HALF - CORNER
    if side == "t":
        edge = f"M{-HALF:g} {-reach:g}Q{-HALF:g} {-HALF:g} {-reach:g} {-HALF:g}H{reach:g}Q{HALF:g} {-HALF:g} {HALF:g} {-reach:g}"
        return f'<path clip-path="url(#tc)" fill="none" stroke="url(#tr)" stroke-width="3" d="{edge}"/>'
    edge = f"M{-HALF:g} {reach:g}Q{-HALF:g} {HALF:g} {-reach:g} {HALF:g}H{reach:g}Q{HALF:g} {HALF:g} {HALF:g} {reach:g}"
    lip = f"M{-HALF + NOTCH_WIDTH:g} {HINGE / 2 + 0.75:g}H{HALF - NOTCH_WIDTH:g}"
    return (
        f'<path clip-path="url(#bc)" fill="none" stroke="url(#br)" stroke-width="2.5" d="{edge}"/>'
        f'<path stroke="{PAPER}" stroke-opacity=".2" stroke-width="1.5" d="{lip}"/>'
    )


def print_on(side, char):
    if char == PLAIN:
        return ""
    glyph = GLYPHS[char]
    x = -(glyph["left"] + glyph["right"]) / 2 * GLYPH_SCALE
    y = GLYPH_MIDDLE * GLYPH_SCALE
    return (
        f'<g clip-path="url(#{side}c)"><path fill="{PRINT}" transform="translate({x:g} {y:g})scale({GLYPH_SCALE})" '
        f'd="{glyph["outline"]}"/></g>'
    )


def face(side, char):
    return (
        f'<g id="{side}-{char}"><use href="#{side}o" fill="{FLAP}"/>{print_on(side, char)}'
        f'<use href="#{side}o" fill="url(#{side}g)"/>{rims(side)}</g>'
    )


def rounded(grow, drop, fill, opacity=1):
    size, corner = CARD + 2 * grow, CORNER + grow
    alpha = "" if opacity == 1 else f' fill-opacity="{opacity:g}"'
    return (
        f'<rect x="{-size / 2:g}" y="{-size / 2 + drop:g}" width="{size:g}" height="{size:g}" '
        f'rx="{corner:g}" fill="{fill}"{alpha}/>'
    )


def chassis():
    shadow = "".join(rounded(grow, 11, SHADE, 0.02) for grow in range(-4, 14, 2))
    layers = zip((-1.8, -1.5, -1.1, -0.8, -0.4), (7.6, 6.2, 4.6, 3.2, 1.6), STACK)
    stack = "".join(rounded(grow, drop, tone) for grow, drop, tone in layers)
    cut = f'<clipPath id="kc"><path d="M{-HALF:g} {HALF - CORNER * 2:g}h{CARD}v{2 * CORNER + SPREAD:g}h{-CARD}z"/></clipPath>'
    stack = f'{cut}<g clip-path="url(#kc)">{stack}</g>'
    depth = NOTCH_HEIGHT + HINGE
    well = f'<path fill="{WELL}" d="M{-HALF + 0.5:g} {-depth:g}h{CARD - 1}v{2 * depth:g}h{1 - CARD}z"/>'
    pins = "".join(
        f'<rect x="{x:g}" y="{-NOTCH_HEIGHT + 1}" width="{NOTCH_WIDTH - 1.5:g}" height="{2 * NOTCH_HEIGHT - 2}" rx="2" fill="url(#pg)"/>'
        for x in (-HALF, HALF - NOTCH_WIDTH + 1.5)
    )
    return f'<g id="k">{shadow}{stack}{well}{pins}</g>'


def leaf(side, char):
    if char == BLANK:
        half, height, overlap = (CARD + GAP) / 2, HALF + SPREAD, HINGE
        top = -height if side == "t" else -overlap
        return f'<path fill="{PAPER}" d="M{-half:g} {top:g}h{2 * half:g}v{height + overlap:g}h{-2 * half:g}z"/>'
    return f'<use href="#{side}-{char}"/>'


def card(index, visits):
    resting = next(position for position, visit in enumerate(visits) if visit.char == WORD[index])
    styles, tops, bottoms = [], [], []
    for position, visit in enumerate(visits):
        hidden = "" if position == resting else " h"
        tag = f"{index}-{position}"
        dim, top, bottom = "", blank_top, blank_bottom
        if visit.char != BLANK:
            top, bottom = letter_top, letter_bottom
            styles.append(dimming(f"d{tag}", visit))
            dim = f'<use id="d{tag}" class="l s" href="#to" fill="url(#dg)"/>'
        styles += [top(f"t{tag}", visit), bottom(f"b{tag}", visit)]
        tops.append(f'<g id="t{tag}" class="l{hidden}">{leaf("t", visit.char)}{dim}</g>')
        bottoms.append(f'<g id="b{tag}" class="l{hidden}">{leaf("b", visit.char)}</g>')
        if visit.char != BLANK:
            styles.append(cast_shadow(f"c{tag}", visit))
            bottoms.append(f'<use id="c{tag}" class="l s" href="#bo" fill="url(#cg)"/>')
    x = MARGIN + HALF + index * (CARD + GAP)
    return styles, f'<g transform="translate({x:g} {HEIGHT / 2:g})"><use href="#k"/>{"".join(tops[::-1] + bottoms)}</g>'


def render(seed):
    rng = random.Random(seed)
    schedule = [visits_of(rng, char) for char in WORD]
    styles, cards = [], []
    for index, visits in enumerate(schedule):
        rules, markup = card(index, visits)
        styles += rules
        cards.append(markup)
    letters = sorted({visit.char for visits in schedule for visit in visits} - {BLANK})
    faces = "".join(face(side, char) for char in letters for side in "tb")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-label="{WORD}">'
        f"<title>{WORD}</title><style>.l{{animation:{LOOP:g}s linear infinite}}.h{{transform:scaleY(0)}}.s{{opacity:0}}"
        f"{''.join(styles)}@media(prefers-reduced-motion:reduce){{.l{{animation:none!important}}}}</style>"
        f"<defs>{materials()}{faces}{chassis()}</defs>"
        f'<path fill="{PAPER}" d="M0 0h{WIDTH}v{HEIGHT}H0z"/>{"".join(cards)}</svg>\n'
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=907)
    parser.add_argument("--out", type=Path, default=Path("hkyss.svg"))
    args = parser.parse_args()
    args.out.write_text(render(args.seed))


if __name__ == "__main__":
    main()
