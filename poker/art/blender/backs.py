import sys, os
from PIL import Image, ImageDraw, ImageFont
W, H = 630, 880
SER = "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"
THEMES = {
  "emerald":  dict(felt=(0.004,0.032,0.015), leather=(0.016,0.010,0.007), lrough=0.38, lcoat=0.35,
                   wood=((0.035,0.013,0.006),(0.09,0.038,0.017)), metal=(0.95,0.66,0.30), mrough=0.22,
                   carpet=(0.014,0.004,0.005), wall=(0.022,0.006,0.007), lamp=(1.0,0.80,0.60),
                   bokeh=[(1.0,0.62,0.30),(1.0,0.62,0.30),(0.95,0.80,0.45),(1.0,0.18,0.10)],
                   strip=(1.0,0.55,0.15), strip_on=1.2, rim=(1.0,0.72,0.42),
                   back=((84,16,30),(104,26,40),(196,152,78))),
  "midnight": dict(felt=(0.003,0.010,0.045), leather=(0.005,0.007,0.013), lrough=0.32, lcoat=0.45,
                   wood=((0.010,0.009,0.009),(0.028,0.024,0.022)), metal=(0.80,0.82,0.86), mrough=0.16,
                   carpet=(0.003,0.005,0.014), wall=(0.005,0.007,0.018), lamp=(0.86,0.90,1.0),
                   bokeh=[(0.55,0.70,1.0),(0.85,0.90,1.0),(0.30,0.50,1.0),(1.0,0.75,0.5)],
                   strip=(0.30,0.60,1.0), strip_on=2.0, rim=(0.60,0.75,1.0),
                   back=((16,24,56),(28,38,78),(190,196,212))),
  "bordeaux": dict(felt=(0.050,0.004,0.011), leather=(0.11,0.038,0.013), lrough=0.45, lcoat=0.25,
                   wood=((0.05,0.012,0.006),(0.13,0.035,0.016)), metal=(0.95,0.60,0.47), mrough=0.22,
                   carpet=(0.007,0.004,0.003), wall=(0.016,0.009,0.005), lamp=(1.0,0.76,0.55),
                   bokeh=[(1.0,0.55,0.30),(1.0,0.30,0.18),(1.0,0.70,0.45),(1.0,0.15,0.12)],
                   strip=(1.0,0.28,0.20), strip_on=1.2, rim=(1.0,0.60,0.40),
                   back=((20,50,34),(30,66,46),(214,150,120))),
  "onyx":     dict(felt=(0.0055,0.0055,0.006), leather=(0.007,0.007,0.007), lrough=0.30, lcoat=0.5,
                   wood=((0.005,0.005,0.005),(0.012,0.011,0.010)), metal=(0.86,0.60,0.26), mrough=0.30,
                   carpet=(0.006,0.005,0.004), wall=(0.010,0.009,0.008), lamp=(1.0,0.78,0.55),
                   bokeh=[(1.0,0.60,0.25),(1.0,0.70,0.35),(1.0,0.50,0.20),(1.0,0.80,0.50)],
                   strip=(1.0,0.60,0.20), strip_on=1.5, rim=(1.0,0.70,0.38),
                   back=((14,14,16),(26,26,28),(200,150,70))),
  "royal":    dict(felt=(0.006,0.025,0.13), leather=(0.17,0.008,0.012), lrough=0.30, lcoat=0.6,
                   wood=((0.09,0.045,0.018),(0.19,0.10,0.04)), metal=(1.0,0.72,0.28), mrough=0.14,
                   carpet=(0.06,0.004,0.006), wall=(0.018,0.007,0.028), lamp=(1.0,0.86,0.70),
                   bokeh=[(1.0,0.80,0.40),(1.0,0.90,0.70),(1.0,0.70,0.30),(0.9,0.85,1.0)],
                   strip=(1.0,0.75,0.30), strip_on=2.0, rim=(1.0,0.80,0.50),
                   back=((150,18,30),(170,36,46),(230,180,80))),
  "neon":     dict(felt=(0.020,0.004,0.055), leather=(0.62,0.62,0.66), lrough=0.25, lcoat=0.8,
                   wood=((0.004,0.004,0.005),(0.008,0.008,0.010)), metal=(0.92,0.92,0.95), mrough=0.08,
                   carpet=(0.004,0.003,0.010), wall=(0.006,0.003,0.012), lamp=(0.90,0.86,1.0),
                   bokeh=[(1.0,0.10,0.70),(0.10,0.80,1.0),(0.60,0.20,1.0),(1.0,0.10,0.70)],
                   strip=(1.0,0.08,0.65), strip_on=10.0, rim=(0.25,0.80,1.0),
                   back=((16,10,28),(32,20,54),(60,220,255))),
}
for name, t in THEMES.items():
    bg, ln, gd = t["back"]
    img = Image.new("RGB", (W, H), bg); d = ImageDraw.Draw(img)
    for k in range(-H, W + H, 34):
        d.line((k, 0, k + H, H), fill=ln, width=3); d.line((k, H, k + H, 0), fill=ln, width=3)
    d.rounded_rectangle((26, 26, W - 26, H - 26), 30, outline=gd, width=8)
    d.rounded_rectangle((46, 46, W - 46, H - 46), 22, outline=gd, width=2)
    cx, cy = W / 2, H / 2
    d.ellipse((cx - 120, cy - 120, cx + 120, cy + 120), fill=tuple(int(c * 0.8) for c in bg), outline=gd, width=6)
    f = ImageFont.truetype(SER, 170); bb = d.textbbox((0, 0), "A", font=f)
    d.text((cx - (bb[2] - bb[0]) / 2 - bb[0], cy - (bb[3] - bb[1]) / 2 - bb[1]), "A", font=f, fill=gd)
    img.save(os.path.join(sys.argv[1], f"back_{name}.png"))
print("ok")
