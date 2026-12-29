"""Generate a paired caption and poster for each turn in the rotation."""
import styles
import art_cards
import dashboard_cards
import rewards_mock
import colorsys
import re
import random
import hashlib
import json
from pathlib import Path
from itertools import product
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

COLORS = ['#ffcd91','#ffbacb','#bfe2ff','#d7c3ff','#ade4cd','#d7b883','#ece8df','#ffac92']
LINES = ["New Beginnings 🌅", "Stay Curious 💡", "Keep Going 🔥", "Look Ahead 🌈",
         "Find Your Spark ✨", "Stay Kind 💛", "Make Today Count ☀️", "Stay Open 🌿"]
QUESTIONS = ["Your Next Step? 👣", "What’s Your Goal? 🎯", "What Inspires You? 💡",
             "One Win Today? 🏆", "What’s Next? 🚀", "Any Advice? 💬", "Your Best Tip? 📝", "What’s New? 👋"]
CLOSERS = ["Better Together 🤝", "Onward Together 🚀", "Keep Growing 🌱", "Enjoy the Ride 🌈",
           "One Day at a Time 🌻", "Bright Days Ahead ✨", "Dream Big 💫", "Shine On 💛"]
KINDS = ('goal','quote','question')


SUBTITLES = dict(goal="Verified Followers", quote="A daily reminder", question="Over to you")


def options(state, cfg, folder, recent):
    n = sum(v['status'] == 'sent' and v.get('file') in KINDS
            for v in state['items'].values())
    kind = KINDS[n % len(KINDS)]
    visual_index = n + cfg.get("style_offset", 0)
    if cfg.get("rewards_mock_cards", False):
        visual = rotation_style(n, cfg.get("style_offset", 0),
                                dashboard=cfg.get("dashboard_cards", False))
        if visual == "rewards":
            result = rewards_options(state, kind, n * 100 + cfg.get("style_offset",0) % 100, folder, recent)
            if result:
                return result
        elif visual == "dashboard":
            result = dashboard_options(state, kind, n * 100 + cfg.get("style_offset",0) % 100, folder, recent, step=100)
            if result:
                return result
    elif cfg.get("dashboard_cards", False) and visual_index % 4 == 0:
        result = dashboard_options(state, kind, visual_index, folder, recent)
        if result:
            return result
    target = pick_target(state, n, cfg.get("style_offset", 0))
    for heading, body, closing in captions(kind, target, n // len(KINDS)):
        text = f"{heading}\n\n{body}\n\n{closing}"
        if hashlib.sha256(text.encode()).hexdigest() in state["items"]:
            continue
        return paired(text, target, "Verified Followers", kind, visual_index, folder, recent)
    return []


def rotation_style(n, offset, dashboard=True):
    # Shuffle one of each visual per group. The variant is stable for retries,
    # account-specific and never repeats the immediately previous style.
    styles = ("art", "dashboard", "rewards") if dashboard else ("art", "rewards")
    count = len(styles)
    batch, slot = divmod(n, count)
    def raw_order(b):
        result = list(styles)
        random.Random(f"visual-rotation-v1:{offset}:{b}").shuffle(result)
        return result
    order = raw_order(batch)
    if batch and count == 3 and order[0] == raw_order(batch-1)[-1]:
        order[0], order[1] = order[1], order[0]
    return order[slot]


def rewards_options(state, kind, n, folder, recent):
    for variant in range(n, n+12800, 100):
        text = rewards_mock.caption(variant)
        key = hashlib.sha256(text.encode()).hexdigest()
        if key in state["items"]:
            continue
        path = folder / f"card-rewards_mock-{variant}-{key}.png"
        rewards_mock.render(path, variant)
        h = hashlib.sha256(path.read_bytes()).hexdigest()
        if h not in recent:
            return [(key, text, [(path, h)], kind)]
    return []


def dashboard_options(state, kind, n, folder, recent, step=1):
    # One dashboard per four publishing turns; deterministic replay by variant.
    for variant in range(n, n + 64 * step, step):
        text = dashboard_cards.caption(variant)
        key = hashlib.sha256(text.encode()).hexdigest()
        if key in state["items"]:
            continue
        path = folder / f"card-dashboard_v2-{variant}-{key}.png"
        dashboard_cards.render(path, variant, version=2)
        h = hashlib.sha256(path.read_bytes()).hexdigest()
        if h not in recent:
            return [(key, text, [(path, h)], kind)]
    return []


def pick_target(state, n, offset):
    # Deterministically random for one publish turn so reserve/retry remains
    # reproducible. Avoid repeating the latest nine targets where possible.
    recent = set()
    sent = [v for v in state["items"].values() if v.get("status") == "sent"][-9:]
    for item in sent:
        match = re.match(r"^\+(\d+) verified followers", item.get("text", ""))
        if match:
            recent.add(int(match.group(1)))
    eligible = [v for v in range(500, 3001, 10) if v not in recent]
    rng = random.Random(f"numeric-target-v1:{n}:{offset}")
    return str(rng.choice(eligible))


TARGET_CLOSERS = (
    "Make It Your Goal 🎯", "Keep Aiming Higher 🚀",
    "Your Goal Is Within Reach 💪", "Aim High, Keep Going 🔥",
    "Work Toward It 🌱", "Your Next Milestone Awaits ✨",
    "Keep Your Goal In Sight 🌟", "One Goal, One Step ⏳",
    "Set Your Sights Higher 🏆", "Go After Your Goal ⚡",
    "Keep Chasing Your Goal 💫", "Aim For The Next Milestone 🚀",
)


def captions(kind, target, start=0):
    bank = Path(__file__).parent / "content" / "captions.json"
    # The first line follows the requested plus-number format; the closing
    # makes clear this is an aspirational target, not a measured count.
    emojis = ["🎯", "🎯🚀", "🎯💪", "🎯✨", "🎯🔥", "🎯🌱", "🎯🏆", "🎯🌟"]
    labels = [f"+{target} verified followers {emoji}" for emoji in emojis]
    rows = [row for row in json.loads(bank.read_text(encoding="utf-8")) if row[0] == kind]
    def bank_caption(pos, row):
        _, _, body, closing = row
        ci = int(hashlib.sha256(closing.encode()).hexdigest()[:8], 16) % len(TARGET_CLOSERS)
        return labels[pos % len(labels)], body, TARGET_CLOSERS[ci]

    # Advance through the original bank even though each turn has a fresh
    # number. Otherwise the first body would repeat on every new number.
    for pos in range(start, len(rows)):
        yield bank_caption(pos, rows[pos])

    bodies = QUESTIONS if kind == "question" else LINES
    fallback = list(product(bodies, TARGET_CLOSERS, labels))
    skip = min(max(0, start - len(rows)), len(fallback))
    for line, ending, heading in fallback[skip:]:
        yield heading, line, ending
    for pos, row in enumerate(rows[:start]):
        yield bank_caption(pos, row)
    for line, ending, heading in fallback[:skip]:
        yield heading, line, ending


def paired(text, title, subtitle, kind, n, folder, recent):
    key = hashlib.sha256(text.encode()).hexdigest()
    # Approved clean artistic layout with varied metal, color and fonts.
    # The variant is persisted in the filename for deterministic replay.
    for i in range(len(art_cards.SCHEMES) * 8):
        variant = n + i
        path = folder / f"card-art-{variant}-{key}.png"
        poster(path, title, subtitle, kind)
        h = hashlib.sha256(path.read_bytes()).hexdigest()
        if h not in recent:
            return [(key, text, [(path, h)], kind)]
    return []


def render_number(path, title, subtitle, variant):
    size = (1200, 1200)
    # Steel-blue palette, with deterministic subtle color variations.
    hue = 0.52 + ((variant * 0.61803398875) % 1.0) * 0.08
    sat = 0.23 + ((variant * 0.38196601125) % 1.0) * 0.16
    value = 0.64 + ((variant * 0.14159265359) % 1.0) * 0.14
    base = tuple(round(x * 255) for x in colorsys.hsv_to_rgb(hue, sat, value))
    top = tuple(min(255, c + 18) for c in base)
    bottom = tuple(max(0, c - 13) for c in base)
    bg = ImageOps.colorize(Image.linear_gradient("L").resize(size), top, bottom)
    d = ImageDraw.Draw(bg)
    f = ImageFont.truetype("DejaVuSerif.ttf", 390)
    f = ImageFont.truetype("DejaVuSerif.ttf", min(390, int(990 * 390 / f.getlength(title))))
    # Centre the real glyph bounds, not the font's ascender/descender box.
    left, top_y, right, bottom_y = f.getbbox(title)
    x = round(600 - (left + right) / 2)
    y = round(510 - (top_y + bottom_y) / 2)
    mask = Image.new("L", size)
    ImageDraw.Draw(mask).text((x + 9, y + 21), title, font=f, fill=255, stroke_width=11)
    bg.paste("#26353c", mask=mask.filter(ImageFilter.GaussianBlur(15)))
    for offset, width, color in [(13, 13, "#32444d"), (7, 11, "#657782"),
                                 (0, 10, "#e6edf1"), (0, 6, "#75848d"),
                                 (0, 3, "#e1e9f0")]:
        d.text((x, y + offset), title, font=f, fill=color,
               stroke_width=width, stroke_fill=color)
    core = Image.new("L", size)
    ImageDraw.Draw(core).text((x, y), title, font=f, fill=255)
    metal = Image.new("RGB", (1, 1200), "#252f37")
    stops = [(0, "#182129"), (330, "#28343b"), (445, "#657781"),
             (505, "#28343d"), (610, "#161f26"), (690, "#71818a"), (1200, "#27343b")]
    for (a, c), (b, e) in zip(stops, stops[1:]):
        metal.paste(ImageOps.colorize(Image.linear_gradient("L").resize((1, b-a)), c, e), (0, a))
    bg.paste(metal.resize(size), mask=core)
    # Fine silver rule, followed by the one subtitle (and a small check icon).
    d.line((165, 731, 1035, 731), fill="#344650", width=6)
    d.line((165, 727, 1035, 727), fill="#dce6ed", width=4)
    subfont = ImageFont.truetype("DejaVuSerif-Bold.ttf", 68)
    subw = subfont.getlength(subtitle)
    text_x = (1200 - subw - 74) / 2
    d.text((text_x, 815), subtitle, font=subfont, anchor="lm", fill="#1c272e")
    cx, cy, r = int(text_x + subw + 39), 815, 28
    d.ellipse((cx-r, cy-r, cx+r, cy+r), fill="#1789d4")
    d.line([(cx-12, cy), (cx-3, cy+9), (cx+15, cy-11)],
           fill="white", width=6, joint="curve")
    bg.save(path)

def poster(path, title, subtitle, kind):
    _, style, variant, _ = path.name.split("-")
    if style == "art":
        art_cards.render(path, title, subtitle, int(variant))
    elif style.startswith("num_"):
        original = style.removeprefix("num_")
        if original == "metal":
            render(path, title, subtitle, "goal", int(variant) % len(COLORS), number_only=True)
        else:
            styles.draw_card(path, title, subtitle, kind, original, int(variant), number_only=True)
    elif style == "number":
        render_number(path, title, subtitle, int(variant))
    elif style == "metal":
        render(path, title, subtitle, kind, int(variant) % len(COLORS))
    else:
        styles.draw_card(path, title, subtitle, kind, style, int(variant))


def render(path, title, subtitle, kind, color, number_only=False):
    bg = ImageOps.colorize(Image.radial_gradient('L').resize((1200,1200)),
                           '#fff6e9', COLORS[color])
    draw = ImageDraw.Draw(bg)
    def font(size, bold=False):
        return ImageFont.truetype('DejaVuSerif-Bold.ttf' if bold else 'DejaVuSerif.ttf', size)
    def centered(y, text, size):
        draw.text((600,y),text,font=font(size),anchor='mm',fill='#272633')
    if not number_only:
        centered(230, {'goal':'R O A D   T O','quote':'D A I L Y   N O T E',
                       'question':'C O M M U N I T Y'}[kind], 38)
    f = font(400, True)
    f = font(min(340, int(400*1010/f.getlength(title))), True)
    mask = Image.new('L',bg.size)
    ImageDraw.Draw(mask).text((600,530),title,font=f,anchor='mm',fill=255)
    box = mask.getbbox()
    mask = mask.transform(bg.size, Image.Transform.AFFINE,
                          (1,0,0,0,1,(box[1]+box[3])//2-530))
    bg.paste('#755b50',(6,26,1206,1226),mask.filter(ImageFilter.GaussianBlur(14)))
    for y, border, fill in [(12,8,'#463b37'),(6,8,'#8f8581'),(0,8,'#fffefa'),(0,4,'#666672')]:
        draw.text((600,1060+y-(box[1]+box[3])//2),title,font=f,anchor="mm",fill=fill,stroke_width=border,stroke_fill=fill)
    metal = Image.new('RGB',(1,1200),'#252832')

    stops = [(0,'black'),(375,'#161c27'),(483,'#abb3bb'),(525,'#edf3fe'),
             (540,'#454956'),(620,'#161b22'),(704,'#929ba4'),(1200,'black')]
    for (a,c),(b,d) in zip(stops,stops[1:]):
        metal.paste(ImageOps.colorize(Image.linear_gradient('L').resize((1,b-a)),c,d),(0,a))
    bg.paste(metal.resize(bg.size),(0,0),mask)
    for y,c in enumerate(['#41434a','#fff','#89878a','#252731']):
        draw.line((185,774+y*3,1015,774+y*3),fill=c,width=3)
    for x in [185,1015]:
        draw.ellipse((x-12,768,x+12,792),fill='#535258',outline='white',width=2)
    centered(876,subtitle,77)
    if kind == 'goal':
        draw.ellipse((1010,843,1076,909),fill='#2586db')
        draw.line([(1026,876),(1038,888),(1061,863)],fill='white',width=8)
    bg.save(path)

def restore(item, folder):
    name, = item["images"]
    path = folder / name
    if path.exists():
        return
    heading = item["text"].splitlines()[0]
    kind = item["file"]
    if name.startswith("card-rewards_mock-"):
        variant = int(name.split("-")[2])
        rewards_mock.render(path, variant)
    elif name.startswith(("card-dashboard-", "card-dashboard_v2-")):
        variant = int(name.split("-")[2])
        dashboard_cards.render(path, variant, version=2 if name.startswith("card-dashboard_v2-") else 1)
    elif name.startswith(("card-number-", "card-num_", "card-art-")):
        match = re.search(r"[0-9][0-9,]*", heading)
        if not match:
            raise ValueError("Numeric goal missing from reserved caption")
        poster(path, match.group(), "Verified Followers", kind)
    else:
        title = heading.split()[-4] if kind == "goal" else heading
        poster(path, title, SUBTITLES[kind], kind)
