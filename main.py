#!/bin/python3
"""Draw and post sketches to a feed stored on this phone."""
import violet
from violet import ACCENT, BACKGROUND, INK, MUTED, PANEL, rgb

TITLE = "Sketch Feed"
DRAW = (36, 235, 314, 120)
FEED = (370, 235, 314, 120)
PAPER = (36, 370, 648, 768)
LEFT = (36, 1335, 314, 120)
RIGHT = (370, 1335, 314, 120)
PALETTE = (rgb(35, 37, 49), rgb(92, 67, 209), rgb(210, 52, 83), rgb(0, 126, 113))
PAPER_COLOR = rgb(255, 252, 245)
POST_LIMIT = 12
POINT_LIMIT = 4088
STROKE_START = 255
CANVAS_TOP = PAPER[1] + 8


def slot(index):
    return f"/data/sketch.{index}"


def load_posts():
    posts = []
    for index in range(POST_LIMIT):
        try:
            with open(slot(index), "rb") as file:
                data = file.read(4097)
        except OSError:
            continue
        if 12 <= len(data) <= 4096 and len(data) % 2 == 0:
            posts.append((int.from_bytes(data[:8], "little"), data[8:]))
    return sorted(posts, reverse=True)


def publish(posts, draft):
    # The original Rust app used an 8-byte sequence followed by packed points.
    sequence = posts[0][0] + 1 if posts else 0
    points = bytes(draft)
    with open(slot(sequence % POST_LIMIT), "wb") as file:
        file.write(sequence.to_bytes(8, "little") + points)
    posts.insert(0, (sequence, points))
    del posts[POST_LIMIT:]


def swatch(index):
    return (36 + index * 166, 1175, 150, 120)


def encode_point(x, y):
    x = min(max(x - 44, 0), 631)
    y = min(max(y - CANVAS_TOP, 0), 751)
    return x * 239 // 631, y * 255 // 751


def pixels(point):
    x, y = point
    return 44 + x * 631 // 239, CANVAS_TOP + y * 751 // 255


def stroke(screen, previous, point, color):
    x, y = pixels(point)
    old_y = y
    if previous is not None:
        old_x, old_y = pixels(previous)
        screen.line(old_x, old_y, x, y, color, width=10)
    screen.circle(x, y, 5, color)
    return min(y, old_y) - 6, abs(y - old_y) + 13


def replay(screen, points):
    color = PALETTE[0]
    previous = None
    for x, y in zip(points[::2], points[1::2]):
        if x == STROKE_START:
            color = PALETTE[min(y, len(PALETTE) - 1)]
            previous = None
        elif x <= 239:
            point = (x, y)
            stroke(screen, previous, point, color)
            previous = point


def redraw(screen, posts, draft, color, page, status):
    screen.fill(BACKGROUND)
    screen.header(TITLE)
    for box, label, active in ((DRAW, "Draw", page is None), (FEED, "Feed", page is not None)):
        screen.button(*box, label, bg=ACCENT if active else PANEL, ink=BACKGROUND if active else INK)
    screen.rect(*PAPER, PAPER_COLOR)
    if page is None:
        replay(screen, draft)
        for index, ink in enumerate(PALETTE):
            box = swatch(index)
            screen.rect(*box, PANEL, radius=24)
            x = box[0] + 75
            if color == index:
                screen.circle(x, 1235, 40, ACCENT)
                screen.circle(x, 1235, 35, PANEL)
            screen.circle(x, 1235, 28, ink)
        screen.button(*LEFT, "Undo")
        screen.button(*RIGHT, "Post", bg=ACCENT, ink=BACKGROUND)
    elif posts:
        replay(screen, posts[page][1])
        screen.text_center(36, 1205, 648, f"{page + 1} of {len(posts)} · Latest 12", bold=True)
        if page > 0:
            screen.button(*LEFT, "Newer")
        if page + 1 < len(posts):
            screen.button(*RIGHT, "Older")
    else:
        screen.text_center(36, 725, 648, "No drawings posted yet", color=PALETTE[0], bg=PAPER_COLOR)
    screen.text_center(36, 1480, 648, status, color=MUTED)
    screen.show()


def main():
    screen = violet.Screen()
    posts = load_posts()
    draft = bytearray()
    color = 0
    previous = None
    page = None
    status = ""
    redraw(screen, posts, draft, color, page, status)
    for event in violet.events():
        if event.kind in ("up", "blur", "focus"):
            previous = None
            if event.focus:
                redraw(screen, posts, draft, color, page, status)
            continue
        if event.move and previous is not None:
            point = encode_point(event.x, event.y)
            if point != previous and len(draft) + 2 <= POINT_LIMIT:
                draft.extend(point)
                screen.show(*stroke(screen, previous, point, PALETTE[color]))
                previous = point
            continue
        if not event.down:
            continue
        previous = None
        status = ""
        if event.inside(*DRAW):
            page = None
        elif event.inside(*FEED):
            page = 0
        elif page is not None:
            if event.inside(*LEFT) and page > 0:
                page -= 1
            elif event.inside(*RIGHT) and page + 1 < len(posts):
                page += 1
        elif event.inside(*PAPER):
            if len(draft) + 4 <= POINT_LIMIT:
                previous = encode_point(event.x, event.y)
                draft.extend((STROKE_START, color, *previous))
                screen.show(*stroke(screen, None, previous, PALETTE[color]))
                continue
            status = "Post or undo to keep drawing"
        elif event.inside(*LEFT):
            for offset in range(len(draft) - 2, -1, -2):
                if draft[offset] == STROKE_START:
                    del draft[offset:]
                    break
        elif event.inside(*RIGHT) and draft:
            try:
                publish(posts, draft)
            except OSError:
                status = "Could not save drawing"
            else:
                draft.clear()
                page = 0
                status = "Posted on this phone"
        else:
            for index in range(len(PALETTE)):
                if event.inside(*swatch(index)):
                    color = index
                    break
        redraw(screen, posts, draft, color, page, status)


if __name__ == "__main__":
    main()
