"""Deterministic artistic 3-D number card renderer."""
import random
import math
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps, ImageColor

SIZE = (1200, 1200)
# Each scheme contains its own background, material, edge, shadow and text.
SCHEMES = (
    ("ice", "#a2bcc9", "#486f86", ["#71838d","#f6fbff","#a5b9c8","#25323b","#b6d2df"], "#e5f3fa", "#526f7a", "#1a3039", "#182e3b", "radial"),
    ("gold", "#3e303f", "#15121f", ["#7c4314","#fff3b9","#ffdd69","#b87521","#ffe8a0"], "#fff0a5", "#ab6c22", "#120b18", "#f7e8bd", "radial"),
    ("ruby", "#f6c1b8", "#ad435e", ["#6b1e36","#ffefdf","#f0a6ad","#85243d","#ffc4a8"], "#ffd9cb", "#aa4860", "#522335", "#4a1830", "linear"),
    ("emerald", "#104946", "#061e28", ["#084839","#a8ffe5","#67dfbd","#086350","#98ffe0"], "#d0ffef", "#237f70", "#051c23", "#c6f6e7", "radial"),
    ("sapphire", "#3b3680", "#0e1439", ["#283ba2","#c0e9ff","#7194ff","#262878","#c6dfff"], "#dae7ff", "#5b64d0", "#10152c", "#ecf3ff", "diagonal"),
    ("bronze", "#f2e5bd", "#b99a69", ["#693719","#ffeb9a","#d69a4c","#82441d","#ffdd91"], "#fff4c4", "#9b612b", "#533a25", "#59381f", "linear"),
    ("violet", "#dfcbf8", "#8b6dba", ["#52357e","#fbebff","#b499e8","#513272","#f0cbff"], "#f9eaff", "#8064b1", "#49346b", "#33234f", "diagonal"),
    ("black", "#f1f1ee", "#9fa6ab", ["#343c40","#d2d9dc","#68747a","#141a1e","#d2d7db"], "#f3f3f1", "#566065", "#222b30", "#1e292e", "radial"),
)
FACES = ("DejaVuSerif-Bold.ttf", "DejaVuSans-Bold.ttf", "DejaVuSerif-BoldItalic.ttf", "DejaVuSans-BoldOblique.ttf")
SUBFACES = ("DejaVuSerif-Bold.ttf", "DejaVuSans-Bold.ttf")

def palette_order(round_no):
    order = list(range(len(SCHEMES)))
    random.Random(f"art-cards:palette:{round_no}").shuffle(order)
    return order

def selection(variant):
    count = len(SCHEMES)
    round_no, slot = divmod(variant, count)
    # Each group uses all styles in a randomized order rather than falling
    # back to repetitive flat cards. Prevent repeat across group boundaries.
    order = palette_order(round_no)
    if round_no and order[0] == palette_order(round_no - 1)[-1]:
        order[0], order[1] = order[1], order[0]
    scheme = SCHEMES[order[slot]]
    face = FACES[(slot + round_no) % len(FACES)]
    return scheme, face

def gradient_strip(colors, y0, y1):
    strip = Image.new("RGB", (1, SIZE[1]), colors[0])
    d = ImageDraw.Draw(strip)
    for y in range(SIZE[1]):
        pos = max(0., min(1., (y - y0) / max(1, y1-y0))) * (len(colors)-1)
        i = min(len(colors)-2, int(pos))
        a, b = ImageColor.getrgb(colors[i]), ImageColor.getrgb(colors[i+1])
        f = pos-i
        d.point((0,y), tuple(round(x+(z-x)*f) for x,z in zip(a,b)))
    return strip.resize(SIZE)

def render(path, title, subtitle, variant):
    scheme, face = selection(int(variant))
    name, light, dark, metal, edge, side, shadow, ink, kind = scheme
    rng = random.Random(f"art-cards:detail:{variant}")
    if kind == "radial":
        mask = Image.radial_gradient("L").resize(SIZE)
    elif kind == "diagonal":
        mask = Image.linear_gradient("L").resize((1700,1700)).rotate(32, resample=Image.Resampling.BICUBIC, expand=False).crop((250,250,1450,1450))
    else:
        mask = Image.linear_gradient("L").resize(SIZE)
    bg = ImageOps.colorize(mask, light, dark)
    d = ImageDraw.Draw(bg)
    # Fit the actual glyph bounds, including broad and italic styles.
    f = ImageFont.truetype(face, 440)
    box = f.getbbox(title)
    scale = min(1., 960 / max(1, box[2]-box[0]))
    f = ImageFont.truetype(face, max(40, int(440 * scale)))
    left, top, right, bottom = f.getbbox(title)
    x = round(600-(left+right)/2)
    y = round(500-(top+bottom)/2)
    height = bottom-top
    dx = rng.choice([7,10,13])
    depth = rng.choice([17,22,28])
    # Cast shadow and genuine layered extrusion.
    cast = Image.new("L", SIZE)
    ImageDraw.Draw(cast).text((x+dx+7, y+depth+12),title,font=f,fill=205,stroke_width=11)
    bg.paste(shadow, mask=cast.filter(ImageFilter.GaussianBlur(18)))
    for k in range(depth,0,-1):
        d.text((x+round(dx*k/depth),y+k), title,font=f,fill=shadow,stroke_width=10,stroke_fill=shadow)
        if k < depth * .65:
            d.text((x+round(dx*k/depth),y+k),title,font=f,fill=side,stroke_width=8,stroke_fill=side)
    # Distinct rim and beveled contour, plus a polished material gradient.
    d.text((x,y),title,font=f,fill=edge,stroke_width=11,stroke_fill=edge)
    d.text((x,y),title,font=f,fill=side,stroke_width=6,stroke_fill=side)
    d.text((x,y),title,font=f,fill=edge,stroke_width=2,stroke_fill=edge)
    core=Image.new("L", SIZE)
    ImageDraw.Draw(core).text((x,y),title,font=f,fill=255)
    bg.paste(gradient_strip(metal, y+top,y+bottom),mask=core)
    # A clean, understated divider, subtitle, and the blue verification mark.
    rule_y = 735
    d.line((180,rule_y+4,1020,rule_y+4), fill=side,width=3)
    d.line((180,rule_y,1020,rule_y), fill=edge,width=3)
    sf = ImageFont.truetype(SUBFACES[(variant//2)%2], 64)
    sw=sf.getlength(subtitle)
    tx=(1200-sw-78)/2
    d.text((tx+1,819+2),subtitle,font=sf,anchor="lm",fill=shadow)
    d.text((tx,819),subtitle,font=sf,anchor="lm",fill=ink)
    cx,cy,r=round(tx+sw+39),819,29
    points=[(cx+(r if i%2==0 else r*.86)*math.cos(i*math.pi/8-math.pi/2),
             cy+(r if i%2==0 else r*.86)*math.sin(i*math.pi/8-math.pi/2)) for i in range(16)]
    d.polygon([(x+1,y+3) for x,y in points],fill="#09558c")
    d.polygon(points,fill="#1689df")
    d.line([(cx-13,cy),(cx-3,cy+9),(cx+15,cy-11)],fill="white",width=6,joint="curve")
    bg.save(path)
