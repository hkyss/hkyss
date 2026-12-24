import argparse
import math
import random
from pathlib import Path

LETTERS = {
    "h": ["####........."] * 6
    + ["####.######..", "############.", "######.######", "#####...#####"]
    + ["####.....####"] * 11,
    "k": ["####........."] * 6
    + [
        "####....#####",
        "####...#####.",
        "####..#####..",
        "####.#####...",
        "#########....",
        "########.....",
        "########.....",
        "#########....",
        "##########...",
        "#####.#####..",
        "####..#####..",
        "####...#####.",
        "####...#####.",
        "####....#####",
        "####....#####",
    ],
    "y": [""] * 6
    + ["####......####"] * 2
    + [".####....####."] * 3
    + ["..####..####.."] * 3
    + ["...########..."] * 3
    + ["....######...."] * 2
    + [".....####....."] * 3
    + ["....#####", ".#######", ".######", ".#####"],
    "s": [""] * 6
    + [
        "..#########..",
        ".###########.",
        "#####...#####",
        "####.....####",
        "####.........",
        "######.......",
        "##########...",
        ".###########.",
        "...##########",
        ".......######",
        ".........####",
        "####.....####",
        "#####...#####",
        ".###########.",
        "..#########..",
    ],
}
KERNING = {"hk": 3, "ky": 2, "ys": 1, "ss": 3}

PITCH, SQUARE = 13, 10
COLS, ROWS = 92, 40
WIDTH, HEIGHT = COLS * PITCH, ROWS * PITCH

LOOP = 24.0
BLANK, ASSEMBLED = 1.0, 7.0
SCATTER = LOOP - 3.4
FLIP = 0.36

BLACK, WHITE = "#000", "#fff"
SHADE = {BLACK: "#777", WHITE: "#ccc"}


def word_cells(word):
    cells, column = set(), 0
    for index, char in enumerate(word):
        if index:
            column += KERNING.get(word[index - 1 : index + 1], 3)
        rows = LETTERS[char]
        cells |= {(column + x, y) for y, row in enumerate(rows) for x, mark in enumerate(row) if mark == "#"}
        column += max(map(len, rows))
    left = (COLS - column) // 2
    top = (ROWS - 1 - max(y for _, y in cells)) // 2
    return {(left + x, top + y) for x, y in cells}


def gusts(rng, ink):
    centers = sorted(ink)
    clock, found = ASSEMBLED + 0.6, []
    while clock < SCATTER - 3:
        found.append((clock, rng.choice(centers), rng.uniform(9, 24)))
        clock += rng.uniform(1.1, 2)
    return found


def clatter(rng, landing, color, most):
    flips = [(landing, color)]
    for _ in range(rng.randint(0, most)):
        flips.insert(0, (flips[0][0] - FLIP - rng.uniform(0.02, 0.2), rng.choice([BLACK, WHITE])))
    return [flip for flip in flips if flip[0] >= BLANK]


def settle(flips):
    ordered, clock = [], 0
    for start, color in sorted(flips):
        start = max(start, clock)
        ordered.append((start, color))
        clock = start + FLIP + 0.02
    return ordered


def ink_schedule(rng, cell, winds):
    landing = BLANK + 0.3 + (ASSEMBLED - BLANK - 0.8) * rng.betavariate(1.9, 1.3)
    flips = clatter(rng, landing, BLACK, 3)
    for start, center, radius in winds:
        distance = math.dist(cell, center)
        if distance < radius and rng.random() < 1.05 - distance / radius:
            moment = start + distance * 0.055 + rng.uniform(0, 0.12)
            if rng.random() < 0.25:
                flips += [(moment, WHITE), (moment + rng.uniform(0.4, 0.9), BLACK)]
            else:
                flips.append((moment, BLACK))
    flips = [flip for flip in settle(flips) if flip[0] < SCATTER - 1]
    if flips[-1][1] == WHITE:
        flips.append((SCATTER - 0.6, BLACK))
    return flips + [(SCATTER + (LOOP - SCATTER - 0.6) * rng.betavariate(1.4, 1.6), WHITE)]


def stray_schedule(rng, distance):
    windows = [
        (BLANK, ASSEMBLED - 1.6, 0.9),
        (ASSEMBLED, SCATTER - 2, 0.8 if distance < 4 else 0.15),
        (SCATTER, LOOP - 1.6, 0.55),
    ]
    flips = []
    for begin, end, chance in windows:
        if rng.random() < chance:
            moment = begin + (end - begin) * rng.betavariate(1.2, 1.5)
            flips += [(moment, BLACK), (moment + FLIP + rng.uniform(0.05, 0.6), WHITE)]
    return settle(flips)


def percent(seconds):
    return f"{seconds / LOOP * 100:.2f}".rstrip("0").rstrip(".") + "%"


def keyframes(index, flips):
    frames, current = [f"0%{{fill:{WHITE}}}"], WHITE
    for start, color in flips:
        middle = start + FLIP / 2
        frames += [
            f"{percent(start)}{{transform:none;fill:{current}}}",
            f"{percent(middle)}{{transform:scaleY(0);fill:{SHADE[current]};animation-timing-function:step-end}}",
            f"{percent(middle + LOOP / 5000)}{{transform:scaleY(0);fill:{SHADE[color]};animation-timing-function:ease-out}}",
            f"{percent(start + FLIP)}{{transform:none;fill:{color}}}",
        ]
        current = color
    return f"@keyframes a{index}{{{''.join(frames)}to{{fill:{current}}}}}g #q{index}{{animation-name:a{index}}}"


def render(word, seed):
    rng = random.Random(seed)
    ink = word_cells(word)
    winds = gusts(rng, ink)
    styles, squares = [], []
    half = SQUARE / 2
    outline = f"M-{half:g}-{half:g}h{SQUARE}v{SQUARE}h-{SQUARE}z"
    for index, cell in enumerate((x, y) for y in range(1, ROWS - 1) for x in range(1, COLS - 1)):
        if cell in ink:
            fill, flips = BLACK, ink_schedule(rng, cell, winds)
        else:
            distance = min(math.dist(cell, other) for other in ink)
            if rng.random() > 0.34 / distance**0.55:
                continue
            fill, flips = WHITE, stray_schedule(rng, distance)
        if not flips:
            continue
        x, y = (cell[0] + 0.5) * PITCH, (cell[1] + 0.5) * PITCH
        styles.append(keyframes(index, flips))
        squares.append(f'<g transform="translate({x:g} {y:g})"><path id="q{index}" fill="{fill}" d="{outline}"/></g>')
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-label="{word}">'
        f"<title>{word}</title><style>g path{{animation:{LOOP:g}s ease-in infinite}}{''.join(styles)}"
        "@media(prefers-reduced-motion:reduce){g path{animation:none!important}}"
        f'</style><path fill="{WHITE}" d="M0 0h{WIDTH}v{HEIGHT}H0z"/>{"".join(squares)}</svg>\n'
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--word", default="hkyss")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--out", type=Path, default=Path("hkyss.svg"))
    args = parser.parse_args()
    args.out.write_text(render(args.word, args.seed))


if __name__ == "__main__":
    main()
