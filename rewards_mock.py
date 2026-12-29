"""Illustrative entertainment mockup for a 500K creator-rewards goal."""
from PIL import Image, ImageDraw, ImageFont
import random

def progress(variant):
    return random.Random(f"mock-progress-v1:{variant}").randrange(4400, 4901) / 10

def caption(variant):
    rng = random.Random(f"mock-caption-v1:{variant}")
    middle = ("Imagine reaching this milestone ✨", "A goal worth chasing 💪",
              "A little closer each day 🌱", "Picture the next milestone 🔭",
              "One step closer in spirit 🚀", "Keep your milestone in sight 🎯",
              "Visualize the goal 💡", "The target is 500K 🎯")
    end = ("Keep Building 🚀", "Keep Believing 💪", "Aim High 🔥", "Stay Consistent 🌟",
           "Stay Focused ⚡", "Make It Your Goal 🎯", "Keep Moving 🌱", "Dream Big ✨")
    return (f"Mock progress: {progress(variant):.1f}K / 500K 🎯\n\n"
            f"{rng.choice(middle)}\n\n{rng.choice(end)}")

def render(path, variant):
    W,H=1200,1415
    im=Image.new("RGB",(W,H),"#000000"); d=ImageDraw.Draw(im)
    def font(n,bold=False):return ImageFont.truetype("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",n)
    def text(x,y,s,n,bold=False,color="#f8f8f8"):d.text((x,y),s,font=font(n,bold),fill=color,anchor="lt")
    def check(cx,cy,done):
        r=30
        if done:
            d.ellipse((cx-r,cy-r,cx+r,cy+r),fill="white")
            d.line([(cx-13,cy),(cx-4,cy+9),(cx+13,cy-12)],fill="black",width=6,joint="curve")
        else:
            d.ellipse((cx-r,cy-r,cx+r,cy+r),outline="#686b6e",width=5)
            d.line([(cx-10,cy-10),(cx+10,cy+10)],fill="#686b6e",width=6)
            d.line([(cx-10,cy+10),(cx+10,cy-10)],fill="#686b6e",width=6)
    d.text((600,73),"Check back later",font=font(52,True),fill="white",anchor="mm")
    text(48,213,"You're a few steps away from joining the Original",39,color="#9e9e9e")
    text(48,270,"Content Rewards Program and getting paid for",39,color="#9e9e9e")
    text(48,327,"posting original content. To enroll, you must:",39,color="#9e9e9e")
    check(84,506,True);text(168,479,"Subscribe to a paid X Subscription plan or",40,True);text(168,536,"Premium Business",40,True)
    check(84,719,True); text(168,693,"Be at least 18 years old",44,True)
    check(84,886,True); text(168,860,"Have at least 500 Verified followers",43,True)
    check(84,1054,False);text(168,1024,"Have at least 500K Verified Home Timeline",40,True);text(168,1082,"impressions in the last 90 days",40,True)
    v=progress(variant)
    d.rounded_rectangle((168,1174,1018,1198),12,fill="#272727")
    d.rounded_rectangle((168,1174,168+850*v/500,1198),12,fill="white")
    d.text((1158,1186),f"{v:.1f}K",font=font(35),fill="#b7b7b7",anchor="rm")
    text(168,1250,"Does not include replies",34,color="#9b9b9b")
    # A legible, contrasting mockup badge at bottom left.
    text(48,1344,"MOCK",34,color="#9b9b9b")
    im.save(path)

