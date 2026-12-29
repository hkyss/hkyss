import argparse
import json
import random
from dataclasses import dataclass
from pathlib import Path

WORD = "hkyss"
GLYPHS = json.loads(Path(__file__).with_name("glyphs.json").read_text())
GLYPH_MIDDLE = 270
GLYPH_SCALE = 0.225

CARD, GAP, HINGE, CORNER, EDGE = 240, 16, 4, 18, 5
REACH = CARD / 2 + EDGE
MARGIN = 28
WIDTH = len(WORD) * (CARD + GAP) - GAP + 2 * MARGIN
HEIGHT = CARD + 2 * MARGIN

PAPER, INK = "#fff", "#e2e4e7"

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

DROP = "cubic-bezier(.52,.01,.76,.02)"
LANDING = "cubic-bezier(.71,.95,.75,.96)"
RISE = "cubic-bezier(.33,.67,.67,1)"
RETURN = "cubic-bezier(.33,0,.67,.33)"

BLANK = "blank"
DRUM_SIZE = 8


@dataclass
class Visit:
    char: str
    start: float
    end: float


def drum_of(rng, char):
    others = rng.sample([other for other in GLYPHS if other != char], DRUM_SIZE - 2)
    others.insert(rng.randint(2, 4), char)
    return [BLANK, *others]


def visits_of(rng, char):
    drum = drum_of(rng, char)
    target = drum.index(char)
    clock = rng.uniform(*FIRST_FLIP)
    finish = rng.uniform(LAST_FLIP - 2, LAST_FLIP)
    visits = [Visit(BLANK, 0, clock)]

    def turn(flaps, chance):
        nonlocal clock
        for flap in flaps:
            dwell = STEP + (rng.uniform(*STALL) if flap != BLANK and rng.random() < chance else 0)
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


def keyframes(name, stops):
    frames = "".join(
        f"{percent(moment)}{{transform:{'none' if scale == 1 else f'scaleY({scale:g})'}"
        f"{f';animation-timing-function:{easing}' if easing else ''}}}"
        for moment, scale, easing in stops
    )
    return f"@keyframes {name}{{{frames}}}#{name}{{animation-name:{name}}}"


def top_leaf(name, visit):
    appear = [(0, 0, ""), (visit.start - INSTANT, 0, ""), (visit.start, 1, "")] if visit.start else [(0, 1, "")]
    if visit.end == LOOP:
        return keyframes(name, appear + [(LOOP, 1, "")])
    upright = visit.end + FALL * UPRIGHT_SHARE
    return keyframes(name, appear + [(visit.end, 1, DROP), (upright, 0, ""), (LOOP, 0, "")])


def bottom_leaf(name, visit):
    if not visit.start:
        return keyframes(name, [(0, 0, ""), (LOOP, 0, "")])
    landed = visit.start + FALL
    fall = [
        (0, 0, ""),
        (visit.start + FALL * UPRIGHT_SHARE, 0, LANDING),
        (landed, 1, RISE),
        (landed + REBOUND / 2, REBOUND_SCALE, RETURN),
        (landed + REBOUND, 1, ""),
    ]
    if visit.end == LOOP:
        return keyframes(name, fall + [(LOOP, 1, "")])
    covered = visit.end + FALL + REBOUND
    return keyframes(name, fall + [(covered, 1, ""), (covered + INSTANT, 0, ""), (LOOP, 0, "")])


def face(char):
    glyph = GLYPHS[char]
    x = -(glyph["left"] + glyph["right"]) / 2 * GLYPH_SCALE
    y = GLYPH_MIDDLE * GLYPH_SCALE
    return (
        f'<g id="{char}"><rect x="{-CARD / 2:g}" y="{-CARD / 2:g}" width="{CARD}" height="{CARD}" rx="{CORNER}" '
        f'fill="{INK}" stroke="{PAPER}" stroke-width="{EDGE}"/><path fill="{PAPER}" '
        f'transform="translate({x:g} {y:g})scale({GLYPH_SCALE})" d="{glyph["outline"]}"/></g>'
    )


def leaf(side, char):
    if char == BLANK:
        top = -REACH if side == "t" else 0
        return f'<path fill="{PAPER}" d="M{-REACH:g} {top:g}h{2 * REACH:g}v{REACH:g}h{-2 * REACH:g}z"/>'
    return f'<g clip-path="url(#{side}-)"><use href="#{char}"/></g>'


def card(index, visits):
    resting = next(position for position, visit in enumerate(visits) if visit.char == WORD[index])
    styles, tops, bottoms = [], [], []
    for position, visit in enumerate(visits):
        hidden = "" if position == resting else " h"
        for side, leaves, animate in (("t", tops, top_leaf), ("b", bottoms, bottom_leaf)):
            name = f"{side}{index}-{position}"
            styles.append(animate(name, visit))
            leaves.append(f'<g id="{name}" class="l{hidden}">{leaf(side, visit.char)}</g>')
    x = MARGIN + CARD / 2 + index * (CARD + GAP)
    return styles, f'<g transform="translate({x:g} {HEIGHT / 2:g})">{"".join(tops[::-1] + bottoms)}</g>'


def render(seed):
    rng = random.Random(seed)
    schedule = [visits_of(rng, char) for char in WORD]
    styles, cards = [], []
    for index, visits in enumerate(schedule):
        rules, markup = card(index, visits)
        styles += rules
        cards.append(markup)
    faces = "".join(face(char) for char in sorted({visit.char for visits in schedule for visit in visits} - {BLANK}))
    half = f'x="{-REACH:g}" width="{2 * REACH:g}" height="{REACH - HINGE / 2:g}"/>'
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-label="{WORD}">'
        f"<title>{WORD}</title><style>.l{{animation:{LOOP:g}s linear infinite}}.h{{transform:scaleY(0)}}"
        f"{''.join(styles)}@media(prefers-reduced-motion:reduce){{.l{{animation:none!important}}}}</style><defs>"
        f'<clipPath id="t-"><rect y="{-REACH:g}" {half}</clipPath>'
        f'<clipPath id="b-"><rect y="{HINGE / 2:g}" {half}</clipPath>{faces}</defs>'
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
