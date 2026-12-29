"""Deterministic, illustrative creator-goal analytics cards (not measured stats)."""
import math
import random
from PIL import Image, ImageDraw, ImageFont

SIZE = (1200, 1200)

def values(variant):
    rng = random.Random(f"creator-goals-v1:{variant}")
    total = rng.randrange(25, 46) * 1000
    verified = rng.randrange(85, 161) * 100
    active = rng.randrange(175, 236) * 100
    impressions = rng.randrange(120, 330) * 100000
    rate = rng.randrange(28, 42) / 10
    interactions = round(impressions * rate / 100)
    likes = round(interactions * rng.uniform(.53, .64) / 100) * 100
    replies = round(interactions * rng.uniform(.12, .23) / 100) * 100
    visits = round(impressions * rng.uniform(.012, .026) / 100) * 100
    return dict(total=total, verified=verified, active=active, impressions=impressions,
                rate=rate, interactions=interactions, likes=likes, replies=replies,
                visits=visits)

def human(n):
    if n >= 1000000:
        return f"{n / 1000000:.1f}M"
    if n >= 1000:
        return f"{n / 1000:.1f}K"
    return str(n)

def caption(variant):
    vals = values(variant)
    endings = ("Keep Building 🚀", "Aim Higher 💪", "Stay Consistent 🔥",
               "One Step at a Time ✨", "Make It Your Goal 🎯")
    return (f"Goal: {human(vals['impressions'])} impressions 🎯\n\n"
            f"Aim for {human(vals['verified'])} verified followers\n\n"
            f"{endings[variant % len(endings)]}")

def render(path, variant, version=1):
    v = values(variant)
    im = Image.new("RGB", SIZE, "#0a0c0f")
    d = ImageDraw.Draw(im)
    def font(n, bold=False):
        return ImageFont.truetype("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", n)
    def text(x, y, s, size, fill="#eff1f5", bold=False):
        d.text((x, y), s, font=font(size,bold), fill=fill, anchor="lt")
    total = "/ " + human(v["total"])
    items = [
        ("Verified followers", human(v["verified"]), total, True),
        ("Active followers", human(v["active"]), total, False),
        ("Impressions", human(v["impressions"]), "", False),
        ("Engagement rate", f"{v['rate']:.1f}%", "", False),
        ("Interactions", human(v["interactions"]), "", False),
        ("Profile visits", human(v["visits"]), "", False),
        ("Replies", human(v["replies"]), "", False),
        ("Likes", human(v["likes"]), "", False),
    ]
    # No heading above the grid. The small footer states these are targets,
    # avoiding a misleading imitation of actual platform analytics.
    w, h, gap, left, top = 546, 250, 25, 40, 23
    if version == 2:
        # Put the target status in ordinary card labels, without a footer.
        labels = ("Verified follower goal", "Active follower goal",
                  "Impression goal", "Engagement rate goal",
                  "Interaction goal", "Profile visit goal",
                  "Reply goal", "Like goal")
        items = [(labels[i], *entry[1:]) for i, entry in enumerate(items)]
        w, h, gap, left, top = 548, 270, 24, 40, 24
    for i, (label, num, extra, badge) in enumerate(items):
        x, y = left + (i % 2) * (w + gap), top + (i // 2) * (h + gap)
        d.rounded_rectangle((x, y, x+w, y+h), radius=31,
                            fill="#26282f", outline="#3e414b", width=2)
        text(x+30, y+38, label, 31)
        if badge:
            bx = x+30+d.textlength(label,font=font(31))+23
            by = y+54
            pts=[(bx+(16 if j%2==0 else 13)*math.cos(j*math.pi/8),
                  by+(16 if j%2==0 else 13)*math.sin(j*math.pi/8)) for j in range(16)]
            d.polygon(pts,fill="#1d9bf0")
            d.line([(bx-7,by),(bx-2,by+5),(bx+7,by-6)],fill="white",width=4,joint="curve")
        d.line([(x+w-36,y+43),(x+w-26,y+54),(x+w-36,y+65)],
               fill="#717581",width=3,joint="curve")
        text(x+30,y+125,num,60,bold=True)
        if extra:
            text(x+45+d.textlength(num,font=font(60,True)),y+151,extra,29,fill="#c6c9d1")
    if version == 1:
        d.text((600, 1157), "Illustrative goals · not actual analytics",
               font=font(25), fill="#b6bbc5", anchor="mm")
    im.save(path)
