import argparse
import random
from pathlib import Path

GLYPHS = {
    "h": ["#....", "#....", "#.##.", "##..#", "#...#", "#...#", "#...#", ".....", "....."],
    "k": ["#....", "#....", "#..#.", "#.#..", "##...", "#.#..", "#..#.", ".....", "....."],
    "y": [".....", ".....", "#...#", "#...#", "#...#", "#...#", ".####", "....#", ".###."],
    "s": [".....", ".....", ".####", "#....", ".###.", "....#", "####.", ".....", "....."],
}

WIDTH, HEIGHT = 1200, 480
PITCH = 30
TILE = 27
RADIUS = 3
COLS, ROWS = 39, 15
LOOP = 24.0
BLANK = 1.0
ASSEMBLED = 6.5
SCATTER = LOOP - 2.8
FLIP = 0.34

BLACK, WHITE = "#0a0a0a", "#fff"
SHADE = {BLACK: "#5a5a5a", WHITE: "#c4c4c4"}


def word_cells(word):
    width = sum(len(GLYPHS[c][0]) + 1 for c in word) - 1
    column = (COLS - width) // 2
    top = (ROWS - 9) // 2
    cells = set()
    for char in word:
        rows = GLYPHS[char]
        for y, row in enumerate(rows):
            cells |= {(column + x, top + y) for x, mark in enumerate(row) if mark == "#"}
        column += len(rows[0]) + 1
    return cells


def burst(rng, start, colors):
    flips = []
    for color in colors:
        flips.append((start, color))
        start += FLIP + rng.uniform(0.02, 0.12)
    return flips


def ink_schedule(rng):
    flips = burst(rng, rng.uniform(BLANK, ASSEMBLED - 1.2), rng.choice([[BLACK], [BLACK, WHITE, BLACK], [BLACK, BLACK]]))
    clock = flips[-1][0] + rng.uniform(0.6, 5)
    while clock < SCATTER - 1.6:
        colors = rng.choices([[BLACK], [BLACK, BLACK, BLACK], [WHITE, BLACK]], [5, 2, 2])[0]
        flips += burst(rng, clock, colors)
        clock = flips[-1][0] + rng.uniform(1.5, 6)
    return flips + [(rng.uniform(SCATTER, LOOP - 0.5), WHITE)]


def stray_schedule(rng):
    windows = [(BLANK, ASSEMBLED - 1), (ASSEMBLED, 13), (13, SCATTER - 1), (SCATTER - 0.4, LOOP - 1.2)]
    moments = [rng.uniform(*window) for window in windows]
    kept = [moment for moment in moments if rng.random() < 0.5]
    flips = []
    for moment in kept or [moments[1]]:
        flips += burst(rng, moment, rng.choice([[BLACK, WHITE], [WHITE, WHITE], [WHITE]]))
    return flips


def percent(seconds):
    return f"{seconds / LOOP * 100:.2f}".rstrip("0").rstrip(".") + "%"


def keyframes(name, flips):
    tick = LOOP / 5000
    top, bottom, flap = [f"0%{{fill:{WHITE}}}"], [f"0%{{fill:{WHITE}}}"], [f"0%{{transform:scaleY(-1);fill:{WHITE}}}"]
    current = WHITE
    for start, color in flips:
        middle, end = start + FLIP * 0.55, start + FLIP
        top.append(f"{percent(start)}{{fill:{color}}}")
        bottom.append(f"{percent(end)}{{fill:{color}}}")
        flap += [
            f"{percent(start - tick)}{{transform:scaleY(-1);fill:{current}}}",
            f"{percent(start)}{{transform:scaleY(1);fill:{current}}}",
            f"{percent(middle)}{{transform:scaleY(0);fill:{SHADE[current]}}}",
            f"{percent(middle + tick)}{{transform:scaleY(0);fill:{SHADE[color]};animation-timing-function:linear}}",
            f"{percent(end)}{{transform:scaleY(-1);fill:{color}}}",
        ]
        current = color
    top.append(f"to{{fill:{current}}}")
    bottom.append(f"to{{fill:{current}}}")
    flap.append(f"to{{transform:scaleY(-1);fill:{current}}}")
    tracks = zip("tbf", (top, bottom, flap))
    return "".join(
        f"@keyframes {part}{name}{{{''.join(frames)}}}.{part}{name}{{animation-name:{part}{name}}}"
        for part, frames in tracks
    )


def render(word, seed):
    rng = random.Random(seed)
    ink = word_cells(word)
    left = (WIDTH - COLS * PITCH) / 2 + PITCH / 2
    top = (HEIGHT - ROWS * PITCH) / 2 + PITCH / 2
    half = TILE / 2

    def nearness(cell):
        return min(abs(cell[0] - x) + abs(cell[1] - y) for x, y in ink)

    blank = [(x, y) for y in range(ROWS) for x in range(COLS) if (x, y) not in ink]
    strays = {cell for cell in blank if rng.random() < 0.62 / nearness(cell) ** 0.75}

    styles, tiles, seams = [], [], []
    for index, cell in enumerate(sorted(ink | strays)):
        x, y = left + cell[0] * PITCH, top + cell[1] * PITCH
        lit = cell in ink
        styles.append(keyframes(index, ink_schedule(rng) if lit else stray_schedule(rng)))
        fill = BLACK if lit else WHITE
        tiles.append(
            f'<g transform="translate({x:g} {y:g})" fill="{fill}">'
            f'<use href="#u" class="t{index}"/><use href="#d" class="b{index}"/>'
            f'<use href="#u" class="f f{index}"/></g>'
        )
        seams.append(
            f"M{x - half:g} {y - 0.5:g}h{TILE}v1h-{TILE}z"
            f"M{x - half:g} {y - 2:g}h1.5v4h-1.5zM{x + half - 1.5:g} {y - 2:g}h1.5v4h-1.5z"
        )

    flap = (
        f"M{-half} 0V{RADIUS - half}Q{-half} {-half} {RADIUS - half} {-half}"
        f"H{half - RADIUS}Q{half} {-half} {half} {RADIUS - half}V0z"
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-label="{word}">'
        f"<title>{word}</title><style>"
        f"use{{animation:{LOOP:g}s step-end infinite}}.f{{animation-timing-function:ease-in}}"
        f"{''.join(styles)}"
        "@media(prefers-reduced-motion:reduce){use{animation:none!important}}"
        f'</style><defs><path id="u" d="{flap}"/><path id="d" d="{flap}" transform="scale(1 -1)"/></defs>'
        f'<rect width="{WIDTH}" height="{HEIGHT}" fill="{WHITE}"/>'
        f'{"".join(tiles)}<path d="{"".join(seams)}" fill="{WHITE}"/></svg>\n'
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
