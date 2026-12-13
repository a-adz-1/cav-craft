#!/usr/bin/env python3
"""Show-and-tell printables: a picture book (A4 landscape, one landmark a page, two short sentences to read
out), a poster and a landmark-hunt flyer (A4 portrait), each with the QR code to the GitHub page.

    .venv/bin/python tools/showtell.py      -> docs/showtell/book.pdf, poster.pdf, flyer.pdf

Pictures are Minecraft screenshots in docs/showtell/photos/<key>.png. The flyer's checklist is read from the
README's places, so the two can't drift apart. Checks itself: the QR code on each finished page must decode
(zbarimg) to the URL, or it stops.
"""
import os
import random
import re
import subprocess

from PIL import Image, ImageDraw, ImageFont

from card import BOLD, GREENS, REG, URL, block, creeper_qr, word

OUT = "docs/showtell"
INK = (30, 34, 30)
# (photo, title, the two sentences read aloud). Same shape on every page: "This is ...", then one fact.
PAGES = [
    ("town", "My town in Minecraft", "This is Caversham in Minecraft.", "It was made from real maps of our town."),
    ("school", "The Heights Primary School", "This is The Heights Primary School.",
     "It has a big playground and a games court."),
    ("wonderland", "Winter Wonderland", "This is Winter Wonderland.", "It has a big wheel and an ice rink."),
    ("lock", "Caversham Lock", "This is Caversham Lock.", "It lifts boats up and down the river."),
    ("centre", "Caversham centre", "This is the middle of Caversham.", "It has shops and a clock tower."),
    ("park", "Albert Road Park", "This is Albert Road Park.", "It has a playground and tennis courts."),
    ("well", "St Anne's Well", "This is St Anne's Well.",
     "People once thought its water made them better."),
    ("street", "Our clever helper", "AI is a clever computer helper.", "Our AI helper is called Claude."),
    ("heights", "How tall is it?", "A plane measured our hills and houses.", "Claude used that to build Caversham."),
]


def font(size, bold=True):
    return ImageFont.truetype(BOLD if bold else REG, size)


def grass(d, w, s):
    rng = random.Random(5)
    for x in range(0, w, s):
        block(d, x, 0, s, None, rng.choice(GREENS))
        block(d, x, s, s, None, rng.choice([(134, 96, 67), (121, 85, 58)]))


def fit(d, text, size, width):
    """The largest font up to size at which text fits width."""
    while d.textlength(text, font=font(size)) > width:
        size -= 4
    return font(size)


def photo(key, w, h):
    """The picture cropped to w x h about its middle, with a dark frame."""
    im = Image.open(f"{OUT}/photos/{key}.png").convert("RGB")
    k = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * k) + 1, round(im.height * k) + 1), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    im = im.crop((x, y, x + w, y + h))
    ImageDraw.Draw(im).rectangle([0, 0, w - 1, h - 1], outline=INK, width=6)
    return im


def book():
    W, H = 2339, 1654                                          # A4 landscape at 200 dpi
    pages = []
    cover = Image.new("RGB", (W, H), (244, 241, 230))
    d = ImageDraw.Draw(cover)
    grass(d, W, 40)
    s = 40
    word(d, "CAV", (W - 49 * s) // 2, 150, s, random.Random(3))
    word(d, "CRAFT", (W - 49 * s) // 2 + 19 * s, 150, s, random.Random(4))
    cover.paste(photo("town", 1500, 760), ((W - 1500) // 2, 520))
    d.text((W // 2, 1390), "Caversham in Minecraft", font=font(110), fill=INK, anchor="mm")
    d.text((W // 2, 1540), "By ____________________", font=font(80, False), fill=INK, anchor="mm")
    pages.append(cover)
    for n, (key, title, one, two) in enumerate(PAGES, 1):
        p = Image.new("RGB", (W, H), "white")
        d = ImageDraw.Draw(p)
        grass(d, W, 40)
        d.text((W // 2, 170), title, font=fit(d, title, 120, W - 200), fill=(27, 94, 32), anchor="mm")
        p.paste(photo(key, 1760, 990), ((W - 1760) // 2, 260))
        d.text((W // 2, 1345), one, font=fit(d, one, 96, W - 160), fill=INK, anchor="mm")
        d.text((W // 2, 1480), two, font=fit(d, two, 96, W - 160), fill=INK, anchor="mm")
        d.text((W - 70, H - 60), str(n), font=font(44, False), fill=(120, 120, 120), anchor="mm")
        pages.append(p)
    end = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(end)
    grass(d, W, 40)
    d.text((W // 2, 200), "You can play it too!", font=font(140), fill=(27, 94, 32), anchor="mm")
    qr = creeper_qr(900)
    end.paste(qr, ((W - qr.width) // 2, 330))
    d.text((W // 2, 1340), "Scan the code to get it.", font=font(96), fill=INK, anchor="mm")
    d.text((W // 2, 1480), "Thank you for listening!", font=font(96), fill=INK, anchor="mm")
    pages.append(end)
    return pages


def poster():
    W, H = 2480, 3508                                          # A4 portrait at 300 dpi (prints fine at A3)
    rng = random.Random(3)
    p = Image.new("RGB", (W, H), (24, 26, 30))
    d = ImageDraw.Draw(p)
    for y in range(0, H, 62):                                  # faint stone texture, as on the card
        for x in range(0, W, 62):
            g = rng.randint(28, 40)
            d.rectangle([x, y, x + 61, y + 61], fill=(g, g + 2, g + 6))
    s = 44
    word(d, "CAV", (W - 49 * s) // 2, 220, s, rng)
    word(d, "CRAFT", (W - 49 * s) // 2 + 19 * s, 220, s, rng)
    d.text((W // 2, 760), "Caversham in Minecraft", font=font(170), fill=(240, 240, 240), anchor="mm")
    p.paste(photo("wonderland", 2160, 1215), (160, 900))
    qr = creeper_qr(1000)
    p.paste(qr, (160, 2260))
    x = 160 + qr.width + 90
    d.text((x, 2360), "Scan me!", font=font(230), fill=(126, 211, 33))
    for k, line in enumerate(("Every street, the river,", "the lock, your school,", "Winter Wonderland", "and more.")):
        d.text((x, 2760 + k * 100), line, font=font(64, False), fill=(215, 222, 215))
    d.text((W // 2, 3390), URL.replace("https://", "") + "    Minecraft Java Edition", font=font(60),
           fill=(200, 210, 200), anchor="mm")
    return p


def places():
    """(name, teleport) from the README: the lock and beach lines, then the places table."""
    out = []
    for line in open("README.md"):
        m = re.match(r"- (Caversham Lock|Caversham Lakes beach).*?`/tp ([-\d ]+)`", line) or \
            re.match(r"\| (.+?) \| `/tp ([-\d ]+)` \|", line)
        if m:
            out.append((m.group(1), "/tp " + m.group(2)))
    assert len(out) >= 15, "README places table not found"
    return out


def flyer():
    W, H = 2480, 3508
    p = Image.new("RGB", (W, H), (244, 241, 230))
    d = ImageDraw.Draw(p)
    grass(d, W, 60)
    qr = creeper_qr(640)
    p.paste(qr, (W - qr.width - 130, 190))
    s = 30
    word(d, "CAV", 130, 220, s, random.Random(3))
    word(d, "CRAFT", 130 + 19 * s, 220, s, random.Random(4))
    d.text((130, 520), "Landmark hunt", font=font(150), fill=(27, 94, 32))
    d.text((130, 710), "Caversham in Minecraft. Scan the code.", font=font(58, False), fill=INK)
    d.text((130, 900), "Tick each place when you find it.", font=font(72), fill=INK)
    d.text((130, 1000), "To fly there, press T and type the teleport.", font=font(58, False), fill=INK)
    rows = places()
    step = min(108, (H - 1150 - 190) // len(rows))
    for i, (name, tp) in enumerate(rows):
        y = 1150 + i * step
        d.rectangle([130, y + 8, 130 + 66, y + 74], outline=(40, 90, 40), width=6)
        d.text((240, y + 40), name, font=fit(d, name, 58, 1400), fill=INK, anchor="lm")
        d.text((W - 130, y + 40), tp, font=font(54), fill=(27, 94, 32), anchor="rm")
    d.text((W // 2, H - 90), URL.replace("https://", "") + "    Map: OpenStreetMap, EA LiDAR", font=font(46, False),
           fill=(90, 100, 90), anchor="mm")
    return p


def scans(img, name):
    path = f"{OUT}/.check.png"
    img.save(path)
    got = subprocess.run(["zbarimg", "-q", "--raw", path], capture_output=True, text=True).stdout.strip()
    os.remove(path)
    assert got == URL, f"{name}: QR code doesn't scan: {got!r}"


def main():
    b, po, fl = book(), poster(), flyer()
    for img, name in ((b[-1], "book"), (po, "poster"), (fl, "flyer")):
        scans(img, name)
    b[0].save(f"{OUT}/book.pdf", save_all=True, append_images=b[1:], resolution=200)
    po.save(f"{OUT}/poster.pdf", resolution=300)
    fl.save(f"{OUT}/flyer.pdf", resolution=300)
    print("QR scans on all three ->", OUT, f"({len(b)} book pages, {len(places())} places on the flyer)")


if __name__ == "__main__":
    main()
