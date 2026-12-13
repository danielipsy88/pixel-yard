# Card / button textures (direction A: cream faces, burgundy-gold backs)
import sys, os
from PIL import Image, ImageDraw, ImageFont
OUT = sys.argv[1]
W, H = 630, 880
SER = "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"
SYM = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
CREAM = (244, 238, 226); RED = (176, 30, 40); BLK = (22, 22, 26); GOLD = (196, 152, 78)
SUITS = {"s": "♠", "h": "♥", "d": "♦", "c": "♣"}

def corner(img, rank, suit, col):
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(SER, 132); s = ImageFont.truetype(SYM, 96)
    txt = "10" if rank == "T" else rank
    bb = d.textbbox((0, 0), txt, font=f); w = bb[2] - bb[0]
    d.text((92 - w / 2 - bb[0], 34), txt, font=f, fill=col)
    bb = d.textbbox((0, 0), SUITS[suit], font=s); w = bb[2] - bb[0]
    d.text((92 - w / 2 - bb[0], 170), SUITS[suit], font=s, fill=col)

def face(rank, suit):
    col = RED if suit in "hd" else BLK
    img = Image.new("RGB", (W, H), CREAM)
    corner(img, rank, suit, col)
    img = Image.fromarray(__import__("numpy").array(img)) if False else img
    rot = img.rotate(180)
    # paste rotated corner (bottom-right) by compositing top-left region
    reg = img.crop((0, 0, 190, 300)).rotate(180)
    img.paste(reg, (W - 190, H - 300))
    d = ImageDraw.Draw(img)
    if rank in "KQJA":
        d.rounded_rectangle((150, 170, W - 150, H - 170), 18, outline=GOLD, width=6)
        d.rounded_rectangle((166, 186, W - 166, H - 186), 12, outline=GOLD, width=2)
        if rank != "A":
            f = ImageFont.truetype(SER, 300)
            bb = d.textbbox((0, 0), rank, font=f)
            d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], (H - (bb[3] - bb[1])) / 2 - bb[1] - 40), rank, font=f, fill=col)
            s = ImageFont.truetype(SYM, 110)
            bb = d.textbbox((0, 0), SUITS[suit], font=s)
            d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], H / 2 + 120), SUITS[suit], font=s, fill=col)
            return img
    s = ImageFont.truetype(SYM, 400 if rank == "A" else 330)
    bb = d.textbbox((0, 0), SUITS[suit], font=s)
    d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], (H - (bb[3] - bb[1])) / 2 - bb[1]), SUITS[suit], font=s, fill=col)
    return img

def back():
    img = Image.new("RGB", (W, H), (84, 16, 30))
    d = ImageDraw.Draw(img)
    for k in range(-H, W + H, 34):
        d.line((k, 0, k + H, H), fill=(104, 26, 40), width=3)
        d.line((k, H, k + H, 0), fill=(104, 26, 40), width=3)
    d.rounded_rectangle((26, 26, W - 26, H - 26), 30, outline=GOLD, width=8)
    d.rounded_rectangle((46, 46, W - 46, H - 46), 22, outline=GOLD, width=2)
    cx, cy = W / 2, H / 2
    d.ellipse((cx - 120, cy - 120, cx + 120, cy + 120), fill=(70, 12, 24), outline=GOLD, width=6)
    f = ImageFont.truetype(SER, 170)
    bb = d.textbbox((0, 0), "A", font=f)
    d.text((cx - (bb[2] - bb[0]) / 2 - bb[0], cy - (bb[3] - bb[1]) / 2 - bb[1]), "A", font=f, fill=GOLD)
    return img

def button():
    S = 512
    img = Image.new("RGB", (S, S), (236, 232, 222))
    d = ImageDraw.Draw(img)
    d.ellipse((30, 30, S - 30, S - 30), outline=(20, 20, 20), width=8)
    f = ImageFont.truetype(SER, 92)
    bb = d.textbbox((0, 0), "DEALER", font=f)
    d.text(((S - (bb[2] - bb[0])) / 2 - bb[0], (S - (bb[3] - bb[1])) / 2 - bb[1]), "DEALER", font=f, fill=(20, 20, 20))
    return img

for c in ["As", "Ks", "Qs", "Js", "4d", "9h", "7c", "Th"]:
    face(c[0], c[1]).save(os.path.join(OUT, f"card_{c}.png"))
back().save(os.path.join(OUT, "card_back.png"))
button().save(os.path.join(OUT, "button.png"))
print("ok")
