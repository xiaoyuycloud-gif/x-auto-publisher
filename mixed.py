"""Generate a paired caption and poster for each turn in the rotation."""
import styles
import hashlib
import json
from pathlib import Path
from itertools import product
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

COLORS = ['#ffcd91','#ffbacb','#bfe2ff','#d7c3ff','#ade4cd','#d7b883','#ece8df','#ffac92']
LINES = [
    ("Small steps", "One day at a time 🌱"),
    ("Show up", "Even five minutes count ⏳"),
    ("Stay curious", "Ask one more question 💡"),
    ("Start today", "Make the first draft messy ✍️"),
    ("Keep going", "Celebrate the little wins 🏆"),
    ("Take a breath", "Rest is part of the work 🌙"),
    ("Try again", "Give that idea another shot 🎯"),
    ("Be kind", "Cheer on a new creator 💛"),
]
QUESTIONS = [
    ("Your next goal", "What are you aiming for this month? 🎯"),
    ("Small wins", "What went right today? 🌟"),
    ("Day one", "What made you start creating? 🌱"),
    ("Your craft", "What are you learning this week? 📚"),
    ("In progress", "What are you building right now? 🛠️"),
    ("Inspiration", "Who inspired your latest post? 💡"),
    ("Say hello", "Where are you posting from? 🌍"),
    ("Your routine", "What helps you stay consistent? ☀️"),
]
CLOSERS = ["Glad you're here 💛", "Thanks for reading 🌻", "Onward together 🚀",
           "See you tomorrow ☀️", "Here's to small wins 🥂", "Enjoy the journey 🌿",
           "One step closer ✨", "Keep creating 🎨"]
KINDS = ('goal','quote','question')


def options(state, cfg, folder, recent):
    history = [v for v in state['items'].values()
               if v['status'] == 'sent' and v.get('file') in KINDS]
    n = len(history)
    kind = KINDS[n % 3]
    visual_index = n + cfg.get("style_offset", 0)
    target = f"{int(cfg['goal']):,}"
    bank = Path(__file__).parent / "content" / "captions.json"
    for mode, label, body, closing in json.loads(bank.read_text(encoding="utf-8")):
        if mode != kind:
            continue
        if kind == "goal":
            heading = f"Road to {target} verified followers 🎯"
            title, subtitle = target, "Verified Followers"
        else:
            heading = title = label
            subtitle = "A daily reminder" if kind == "quote" else "Over to you"
        text = f"{heading}\n\n{body}\n\n{closing}"
        if hashlib.sha256(text.encode()).hexdigest() in state["items"]:
            continue
        return paired(text, title, subtitle, kind, visual_index, folder, recent)
    # Continue with the original captions once this category is exhausted.
    turn = n // 3
    edition = turn // 64 + 1
    def rotate(seq, offset):
        k = offset % len(seq)
        return seq[k:] + seq[:k]
    starts = QUESTIONS if kind == 'question' else LINES
    for (title, line), ending, (_, extra) in product(
            rotate(starts, turn + (3 if kind == "quote" else 0)), rotate(CLOSERS, turn + turn//8 + KINDS.index(kind)*2), rotate(LINES, turn+5+turn//8)):
        if kind == 'goal':
            line = f"{title} — {line[0].lower()}{line[1:]}"
            title = target
            heading = f"Road to {target} verified followers 🎯"
            subtitle = "Verified Followers"
        elif kind == 'quote':
            heading, subtitle = title, "A daily reminder"
            if extra == line:
                continue
            ending = extra + " " + ending
        else:
            heading, subtitle = title, "Over to you"
            ending = "Tell me below 👇 " + ending
        text = f"{heading}\n\n{line}\n\n{ending}"
        if edition > 1:
            text += f" · Vol. {edition}"
        key = hashlib.sha256(text.encode()).hexdigest()
        if key in state['items']:
            continue

        return paired(text, title, subtitle, kind, visual_index, folder, recent)
    return []


def paired(text, title, subtitle, kind, n, folder, recent):
    key = hashlib.sha256(text.encode()).hexdigest()
    for i in range(len(styles.STYLES)):
        index = n + i
        style = styles.STYLES[index % len(styles.STYLES)]
        variant = index // len(styles.STYLES)
        path = folder / f"card-{style}-{variant}-{key}.png"
        poster(path, title, subtitle, kind)
        h = hashlib.sha256(path.read_bytes()).hexdigest()
        if h not in recent:
            return [(key, text, [(path, h)], kind)]
    return []


def poster(path, title, subtitle, kind):
    # The original card-{color}-{hash}.png filenames remain replayable.
    _, style, variant, *_ = path.name.split("-")
    if style.isdigit():
        render(path, title, subtitle, kind, int(style))
    elif style == "metal":
        render(path, title, subtitle, kind, int(variant) % len(COLORS))
    else:
        styles.draw_card(path, title, subtitle, kind, style, int(variant))


def render(path, title, subtitle, kind, color):
    bg = ImageOps.colorize(Image.radial_gradient('L').resize((1200,1200)),
                           '#fff6e9', COLORS[color])
    draw = ImageDraw.Draw(bg)
    def font(size, bold=False):
        return ImageFont.truetype('DejaVuSerif-Bold.ttf' if bold else 'DejaVuSerif.ttf', size)
    def centered(y, text, size):
        draw.text((600,y),text,font=font(size),anchor='mm',fill='#272633')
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
    title = heading.split()[2] if kind == "goal" else heading
    subtitle = dict(goal="Verified Followers", quote="A daily reminder", question="Over to you")[kind]
    poster(path, title, subtitle, kind)
