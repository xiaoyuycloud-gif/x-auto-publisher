"""Offline 1200px poster designs. Keep seeds stable for reservation replay."""
import math
import random
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

STYLES = ('metal', 'gold', 'glass', 'neon', 'minimal', 'dawn', 'orbit', 'social')
SIZE = (1200, 1200)


def gradient(a, b):
    return ImageOps.colorize(Image.linear_gradient('L').resize(SIZE), a, b)


def typeface(size, face='Sans-Bold'):
    return ImageFont.truetype(f'DejaVu{face}.ttf', size)


def label(d, y, text, size, color, face='Sans'):
    d.text((600,y),text,font=typeface(size,face),fill=color,anchor='mm')


def sparkle(d, x, y, r, ink):
    points = [(x+int(a*r),y+int(b*r)) for a,b in
              [(0,-1),(.16,-.16),(1,0),(.16,.16),(0,1),(-.16,.16),(-1,0),(-.16,-.16)]]
    d.polygon(points, ink)


def typeset(text, face, cy):
    f = typeface(200,face)
    size = min(308, int(200*996/f.getlength(text)))
    lines = [text]
    if size < 122 and ' ' in text:
        words = text.split()
        lines = min([[' '.join(words[:i]),' '.join(words[i:])] for i in range(1,len(words))],
                    key=lambda pair:max(map(f.getlength,pair)))
        size = min(157, int(200*996/max(map(f.getlength,lines))))
    f = typeface(size,face)
    mask = Image.new('L',SIZE)
    d = ImageDraw.Draw(mask)
    for i,line in enumerate(lines):
        l,t,r,b = f.getbbox(line)
        y = cy + (i-(len(lines)-1)/2)*size*1.1
        d.text((round(600-(l+r)/2),round(y-(b+t)/2)),line,255,font=f)
    return mask


def tint(img, mask, ink, blur=0, dx=0, dy=0):
    if blur:
        mask = mask.filter(ImageFilter.GaussianBlur(blur))
    img.paste(ink,(dx,dy,1200+dx,1200+dy),mask)


def mountains(d, rng, y, ink, amp):
    heights = [rng.uniform(-amp,amp) for _ in range(9)]
    pts = [(0,1200)]
    for x in range(0,1201,4):
        i = min(7,x//150)
        h = heights[i]+(heights[i+1]-heights[i])*(x-150*i)/150
        pts.append((x,y+int(h+9*math.sin(x/23)+rng.uniform(-4,4))))
    d.polygon(pts+[(1200,1200)],ink)


def draw_card(path, title, subtitle, kind, style, variant, number_only=False):
    rng = random.Random(variant)
    top = '' if number_only else dict(goal='ROAD TO',quote='DAILY NOTE',question='COMMUNITY')[kind]
    face = 'Sans-Bold'
    cy = 550
    if style == 'gold':
        img = ImageOps.colorize(Image.radial_gradient('L').resize(SIZE),'#392c22','#09080c')
        d = ImageDraw.Draw(img)
        for pad in [54,65]:
            d.rectangle((pad,pad,1200-pad,1200-pad),outline='#bc9659',width=2)
        for x in (65,1135):
            for y in (65,1135):
                sparkle(d,x,y,29,'#ffe9a9')
        for i in range(90):
            x,y = rng.randrange(90,1110),rng.choice([rng.randrange(100,285),rng.randrange(940,1100)])
            d.ellipse((x,y,x+3,y+3),fill='#b89151')
        for x in (572,600,628):
            sparkle(d,x,185,24 if x==600 else 9,'#efc683')
        label(d,270,' '.join(top),37,'#f8dcaa','Serif')
        face = 'Serif-Bold'
        mask = typeset(title,face,cy)
        tint(img,mask,'#000000',12,4,17)
        tint(img,mask,'#905522',0,0,7)
        fill = Image.new('RGB',SIZE,'#deac58')
        for a,b,c,e in [(300,501,'#a9641d','#fffac0'),(501,560,'#fffac0','#f8cb75'),
                        (560,715,'#b77326','#ffe19b')]:
            fill.paste(gradient(c,e).resize((1200,b-a)),(0,a))
        tint(img,mask,fill)
        for a,b in [(245,555),(645,955)]:
            d.line((a,818,b,818),'#bf985a',2)
        sparkle(d,600,818,23,'#ffdf8a')
        label(d,901,subtitle,64,'#ffde9e','Serif')
    elif style == 'glass':
        img = gradient('#a5ceff','#f2e4ff')
        d = ImageDraw.Draw(img)
        for x,y,r in [(rng.randrange(100,380),165,235),(1010,960,298),(968,212,66),(112,852,90)]:
            box = (x-r,y-r,x+r,y+r)
            globe = gradient('#ffffff','#749be2').resize((2*r,2*r))
            circle = Image.new('L',globe.size)
            ImageDraw.Draw(circle).ellipse((0,0,2*r-1,2*r-1),fill=190)
            img.paste(globe,(x-r,y-r),circle)
            d.ellipse(box,outline='white',width=3)
            d.arc((x-r+15,y-r+15,x+r-15,y+r-15),205,270,'white',6)
        pane = Image.new('L',SIZE)
        ImageDraw.Draw(pane).rounded_rectangle((56,235,1144,965),74,255)
        img.paste(Image.blend(img.filter(ImageFilter.GaussianBlur(27)),Image.new('RGB',SIZE,'white'),.3),mask=pane)
        d.rounded_rectangle((56,235,1144,965),74,outline='white',width=4)
        label(d,325,' '.join(top),34,'#2a5285')
        mask = typeset(title,face,565)
        tint(img,mask,'#578ccb',16,0,17)
        tint(img,mask.filter(ImageFilter.MaxFilter(9)),'white')
        tint(img,mask,gradient('#589fc6','#22295a'))
        tint(img,mask.filter(ImageFilter.MinFilter(11)),gradient('#144488','#78baff'))
        label(d,840,subtitle,56,'#21427c')
        sparkle(d,1075,280,49,'white')
    elif style == 'neon':
        img = gradient('#080721','#310957')
        d = ImageDraw.Draw(img)
        for i in range(-15,16):
            d.line((600+i*51,912,600+i*215,1200),'#7234ac',2)
        for i in range(11):
            y=912+i*i*3
            d.line((0,y,1200,y),'#7135a8',2)
        accent = ['#47f6ff','#ff68ed','#70ffd0'][variant%3]
        d.line((0,912,1200,912),accent,4)
        for i in range(3):
            d.line((516+i*51,180,550+i*51,121),accent,14)
        label(d,266,' '.join(top),36,'#f7bcff','SansMono')
        mask = typeset(title,face,cy)
        tint(img,mask,'#8435ff',38)
        tint(img,mask,'#fa2eda',6,8,9)
        tint(img,mask.filter(ImageFilter.MaxFilter(11)),accent)
        tint(img,mask,'#fbfaff')
        tint(img,mask.filter(ImageFilter.MinFilter(9)),'#201344')
        label(d,814,subtitle,55,accent,'SansMono')
    elif style == 'minimal':
        img = Image.new('RGB',SIZE,'#faf7ef')
        d = ImageDraw.Draw(img)
        ink='#1e2d28'
        accent=['#ed5634','#187864','#365abd'][variant%3]
        d.line((90,165,1110,165),ink,3)
        d.ellipse((90,78,146,134),fill=accent)
        d.text((1110,105),top,font=typeface(37),anchor='rm',fill=ink)
        mask=typeset(title,'Serif',554)
        tint(img,mask,ink)
        d.rectangle((90,934,1110,939),fill=ink)
        d.text((90,1026),subtitle,font=typeface(55,'Sans'),fill=ink,anchor='lm')
        d.line([(1030,1060),(1105,985),(1043,985)],accent,10)
        d.line((1105,985,1105,1047),accent,10)
    elif style == 'dawn':
        img = gradient('#ffd2ae','#fff1b2')
        d = ImageDraw.Draw(img)
        x=rng.randrange(420,780)
        d.ellipse((x-174,595,x+174,943),'#fffce1')
        for i,c in enumerate(['#e99c76','#cf7063','#9e525c','#5a364a','#29273c']):
            mountains(d,rng,840+i*73,c,77)
        for i in range(3):
            x=802+i*55
            y=685-i*17
            d.line([(x-20,y-7),(x,y),(x+18,y-12)],'#4e3234',4)
        label(d,147,' '.join(top),38,'#793736')
        tint(img,typeset(title,'Serif-Bold',390),'#4c2732')
        label(d,1096,subtitle,55,'#fff6e9','Serif')
    elif style == 'orbit':
        img = gradient('#090c25','#482c73')
        d = ImageDraw.Draw(img)
        for i in range(650):
            x,y = rng.randrange(1200),rng.randrange(1200)
            r = rng.choice([1,1,2,3])
            d.ellipse((x-r,y-r,x+r,y+r),fill=rng.choice(['#716ab4','#b0a0da','#e2daff']))
        for i in range(14):
            sparkle(d,rng.randrange(80,1120),rng.choice([rng.randrange(60,350),rng.randrange(900,1150)]),rng.randrange(8,24),'#ffebcd')
        d.ellipse((518,109,682,273),'#fff2d2')
        d.ellipse((554,88,700,234),'#14112f')
        label(d,333,' '.join(top),32,'#ffe0a7')
        mask=typeset(title,'Serif',582)
        tint(img,mask,'#b485ff',24)
        tint(img,mask,'#fff9ef')
        label(d,824,subtitle,56,'#e8e1ff')
        d.ellipse((-308,993,1508,2115),fill='#19143b',outline='#d5bbff',width=6)
        d.arc((-315,1009,1515,2140),200,340,'#8558bd',8)
    elif style == 'social':
        img = gradient('#1956d3','#12235b')
        d=ImageDraw.Draw(img)
        for i,c in enumerate(['#80deef','#ffc767','#fc938a']):
            x=462+138*i
            y=152+int(rng.uniform(-13,13))
            d.ellipse((x-80,y-80,x+80,y+80),fill=c,outline='#1849b5',width=8)
            d.ellipse((x-26,y-48,x+26,y+4),fill='#152959')
            d.chord((x-48,y+10,x+48,y+78),180,360,fill='#152959')
        d.rounded_rectangle((48,285,1152,930),89,'#f9fcff')
        d.polygon([(175,900),(175,1050),(360,900)],'#f9fcff')
        label(d,370,top,37,'#1c62e7')
        tint(img,typeset(title,face,603),'#102251')
        label(d,842,subtitle,55,'#1f54bd')
        d.ellipse((904,892,1064,1052),fill='#238fff',outline='#f9fcff',width=8)
        d.line([(945,970),(975,998),(1024,944)],'white',15)
    else:
        raise ValueError('Unknown poster style')
    img.save(path)
