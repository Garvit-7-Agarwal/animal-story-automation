"""Layered, original cut-paper animation for Pip's Pocket, drawn at 540 × 960."""
from functools import lru_cache
import math
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 540, 960
INK, CREAM, GOLD = "#23373c", "#fff0cb", "#ffc675"
SIN = math.sin


def bezier(points, steps=22):
    a, b, c, d = points
    line = []
    for i in range(steps+1):
        t = i/steps
        line.append(tuple((1-t)**3*a[j]+3*(1-t)**2*t*b[j]+3*(1-t)*t*t*c[j]+t**3*d[j] for j in (0,1)))
    return line


def curve(draw, points, color, width=2):
    draw.line(bezier(points), fill=color, width=width, joint="curve")


@lru_cache(maxsize=16)
def font(size, kind="text", language="en"):
    env = os.getenv("MOUSE_HINDI_FONT", "") if language=="hi" else ""
    opts = ([env, "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
             "/usr/share/fonts/truetype/noto/NotoSerifDevanagari-Regular.ttf"] if language=="hi" else [])
    opts += (["DejaVuSerif-Bold.ttf", "LiberationSerif-Bold.ttf"] if kind=="title" else
             ["DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"])
    for name in opts:
        if name:
            try:
                return ImageFont.truetype(name, size)
            except OSError:
                continue
    return ImageFont.load_default(size=size)


def grad(top, bottom):
    a=np.array(top,dtype=float); b=np.array(bottom,dtype=float)
    col=np.linspace(a,b,H)[:,None,:]
    grain=np.random.default_rng(41).normal(0,1.8,(H,W,1))
    return Image.fromarray(np.clip(col+grain,0,255).astype('uint8'))


def stars(d, box, n):
    gen=np.random.default_rng(68)
    x,y,x2,y2=box
    for i in range(n):
        xx=int(gen.integers(x,x2)); yy=int(gen.integers(y,y2))
        d.ellipse((xx,yy,xx+(i%2),yy+(i%2)),fill="#d9d5a9")
        if i%13==0:
            d.line((xx-2,yy,xx+2,yy),fill="#e9dea8"); d.line((xx,yy-2,xx,yy+2),fill="#e9dea8")


def window(d, night=True):
    d.rounded_rectangle((32,163,245,373),12,fill="#29343a",outline="#997d60",width=5)
    d.rectangle((45,175,232,358), fill="#385570" if night else "#8db8bd")
    if night:
        stars(d,(47,178,230,333),40)
        d.ellipse((125,196,186,257),fill="#fbe3ac")
        d.ellipse((140,190,186,237),fill="#385570")
    else:
        d.ellipse((76,189,122,235),fill="#ffe4a2")
    for i in range(8):
        x=44+i*25; y=319+(i*13)%20
        d.rectangle((x,y,x+24,356), fill="#293d4c" if night else "#709294")
        d.polygon([(x-1,y),(x+12,y-13),(x+25,y)],fill="#304455" if night else "#658b8d")
        for j in range(2):
            d.rectangle((x+4+j*11,y+7,x+7+j*11,y+12),fill="#e4af72")
    d.rectangle((133,176,140,360),fill="#9e8673");d.rectangle((44,271,232,277),fill="#9e8673")
    d.rounded_rectangle((22,365,253,377),4,fill="#b2987c")


def jar(d,x,y,w,h,col):
    d.rounded_rectangle((x,y+4,x+w,y+h),max(3,w//6),fill=col,outline="#3c4945",width=2)
    d.rounded_rectangle((x+2,y,x+w-2,y+7),3,fill="#c2ab83")
    d.rounded_rectangle((x+w*.19,y+h*.45,x+w*.81,y+h*.74),2,fill="#e9d9b7")
    d.line((x+5,y+13,x+5,y+h*.37),fill="#e1dbbc",width=2)


def floor(d, night=False):
    d.rectangle((0,626,W,960),fill="#425c62" if night else "#ab8968")
    for y in (657,701,770,870):
        d.line((0,y,W,y),fill="#314950" if night else "#856e5b",width=2)
        d.line((0,y+3,W,y+3),fill="#536f72" if night else "#ba9e7f")
    for end in range(-520,1100,164):
        d.line((272+(end-270)*.24,627,end,960),fill="#32494f" if night else "#8b735e",width=2)


@lru_cache(maxsize=10)
def setting(place):
    night=place=="kitchen"
    palettes={"kitchen":((25,43,63),(57,84,85)), "classroom":((201,170,126),(234,207,149)),
              "bakery":((192,125,90),(240,201,142)), "bus_stop":((96,134,147),(183,199,176)),
              "garden":((104,170,179),(226,213,153)), "library":((137,126,115),(206,177,131)),
              "workshop":((119,144,137),(221,198,148))}
    im=grad(*palettes[place]);d=ImageDraw.Draw(im)
    if place in ("kitchen","bakery"):
        window(d,night)
        d.rectangle((287,281,518,290),fill="#81705c")
        for i,c in enumerate(("#698a83","#aa795e","#738589","#ba976d")):
            jar(d,293+i*54,235+(i%2)*8,33,47-(i%2)*8,c)
        for x in (309,345,379):
            d.line((x,296,x,339),fill="#9b9b89",width=2);d.ellipse((x-7,330,x+7,352),fill="#818c83",outline="#707c78")
        d.rounded_rectangle((-26,447,327,625),7,fill="#456864" if night else "#9b654b",outline="#324d50",width=3)
        d.rounded_rectangle((-24,431,330,451),6,fill="#afa083" if night else "#c5996c")
        for x in (-14,89,195):
            d.rounded_rectangle((x,466,x+92,598),3,outline="#6c857c" if night else "#c38b62",width=3)
            d.line((x+34,480,x+57,480),fill="#d5c398",width=4)
        if night:
            d.rounded_rectangle((354,333,513,622),23,fill="#7f9e99",outline="#2d4b50",width=4)
            d.rounded_rectangle((364,345,500,415),15,outline="#aac4ad",width=2)
            d.line((355,422,510,422),fill="#456568",width=4)
            d.rounded_rectangle((370,440,378,487),4,fill="#d2cdb0")
            d.polygon([(454,360),(478,363),(474,391),(450,388)],fill="#ebdcb1")
            d.ellipse((464,361,472,369),fill="#ba6c5b")
        else:
            d.rounded_rectangle((349,355,515,611),15,fill="#cd8e65",outline="#7b5146",width=4)
            d.rounded_rectangle((363,413,504,553),26,fill="#4c4547",outline="#edc394",width=5)
            d.arc((379,467,486,532),185,350,fill="#ffbe68",width=7)
            for x in (380,428,478): d.ellipse((x-8,373,x+8,389),fill="#71554d")
    elif place in ("classroom","library","workshop"):
        if place=="library":
            for y in (150,273,398):
                d.rounded_rectangle((25,y,510,y+108),8,fill="#66554a")
                for b in range(18):
                    x=37+b*26;h=42+(b*17+y)%48
                    c=["#a66b59","#719791","#c29d5e","#7b839b"][b%4]
                    d.rounded_rectangle((x,y+96-h,x+16,y+96),3,fill=c)
                    d.line((x+2,y+85,x+14,y+85),fill=CREAM)
                d.rectangle((20,y+99,516,y+109),fill="#a5835b")
        else:
            d.rounded_rectangle((28,172,507,423),10,fill="#a37f55",outline="#795e45",width=3)
            d.rounded_rectangle((38,182,497,413),6,fill="#315f59" if place=="classroom" else "#59645d")
            for i in range(5):
                x=74+i*85;y=263+int(21*SIN(i*1.7))
                d.line((x,y+47,x,y+14),fill="#aac3a1",width=2)
                d.ellipse((x-11,y-4,x+10,y+17),outline="#d7d4a8",width=2)
                d.arc((x-18,y+22,x+1,y+38),172,350,fill="#c4cea7",width=2)
            d.line((70,363,453,363),fill="#86a18a",width=2)
            d.rectangle((270,413,345,418),fill="#e4d9b7")
        for x in (-50,161,373):
            d.rounded_rectangle((x,498,x+160,515),5,fill="#a67c55",outline="#735f47",width=3)
            for x1 in (x+12,x+134): d.polygon([(x1,515),(x1+8,515),(x1+11,616),(x1+3,616)],fill="#80654c")
    else:
        rng=np.random.default_rng(89)
        for i in range(24):
            x=i*26-32;y=361+int(rng.integers(-45,45))
            d.ellipse((x-46,y-55,x+55,y+85),fill=("#668e83","#719789","#779d8b")[i%3])
            d.rectangle((x+1,y+43,x+8,558),fill="#647b70")
        d.rectangle((0,537,W,636),fill="#879c77")
        if place=="bus_stop":
            for x in (73,453):d.rectangle((x,235,x+8,615),fill="#5f7476")
            d.polygon([(41,246),(85,197),(445,197),(488,246)],fill="#aa715c",outline="#695b50")
            d.line((54,239,476,239),fill="#e0ad80",width=4)
            d.rounded_rectangle((99,458,421,489),7,fill="#aa8262",outline="#705f50",width=3)
            d.rectangle((118,487,126,586),fill="#745f4e");d.rectangle((393,487,402,586),fill="#745f4e")
        else:
            for x in range(-15,556,40):
                d.polygon([(x,544),(x+10,530),(x+21,544),(x+21,605),(x,605)],fill="#e0c99b")
            d.rectangle((0,563,W,571),fill="#c0aa84")
            for x in range(22,525,63):
                d.line((x,626,x-2,585),fill="#597957",width=4)
                for ax,ay in ((-5,0),(4,-4),(4,4)): d.ellipse((x+ax-3,583+ay-3,x+ax+3,583+ay+3),fill="#f7c997")
    floor(d,night)
    if night:
        # The cheese sits under the edge of a full-size kitchen table.
        d.polygon([(326,486),(340,486),(334,636),(322,636)],fill="#594d46")
        d.polygon([(511,483),(524,483),(532,630),(520,630)],fill="#61534a")
        d.rounded_rectangle((313,473,551,491),5,fill="#99795d",outline="#4d4944",width=2)
        beam=Image.new("RGBA",(W,H));q=ImageDraw.Draw(beam)
        q.polygon([(82,378),(210,378),(540,708),(302,768),(165,608)],fill=(226,223,168,25))
        for x,y in ((177,419),(251,504),(292,544),(332,588),(196,520)):
            q.ellipse((x,y,x+2,y+2),fill=(255,236,178,131))
        im=Image.alpha_composite(im.convert("RGBA"),beam).convert("RGB");d=ImageDraw.Draw(im)
        d.ellipse((-33,531,67,670),fill="#253c43",outline="#68847b",width=4)
        d.rectangle((0,605,67,653),fill="#253c43")
        d.ellipse((-14,563,51,656),fill="#d29b62")
        d.ellipse((-7,579,35,653),fill="#916650")
    return im


@lru_cache(maxsize=1)
def pantry():
    im=grad((91,70,70),(202,157,109));d=ImageDraw.Draw(im)
    d.rounded_rectangle((52,151,489,449),45,fill="#806454",outline="#614f49",width=5)
    d.rounded_rectangle((66,166,475,427),35,fill="#bc976e",outline="#d4ae7b",width=3)
    for i in range(10):
        x=91+40*i;d.line((x,174,x-10,411),fill="#b28c65",width=2)
    d.rectangle((87,327,302,339),fill="#785a4c")
    for i,c in enumerate(("#b27763","#768e80","#e1b673")):
        jar(d,98+i*50,279+i%2*6,29,49-i%2*6,c)
    d.line((388,174,388,222),fill=INK,width=3)
    d.polygon([(351,248),(373,215),(404,215),(425,248)],fill="#668a7f",outline=INK)
    d.ellipse((362,243,415,257),fill="#ffe7aa")
    d.rounded_rectangle((68,473,270,573),8,fill="#a78065",outline="#765c50",width=3)
    d.rounded_rectangle((78,484,262,551),6,outline="#d3a37c",width=2)
    d.line((150,498,185,498),fill="#eac58c",width=4)
    floor(d)
    return im


def lunch_tin(d,x,y,scale=1):
    w,h=int(36*scale),int(17*scale)
    d.rounded_rectangle((x-w,y-h*2,x+w,y-h),5,fill="#829b91",outline=INK,width=2)
    d.rounded_rectangle((x-w,y-h,x+w,y+h),6,fill="#709e97",outline=INK,width=2)
    d.ellipse((x-w+2,y-h-3,x+w-2,y-h+7),fill="#405e60",outline="#bad0b8",width=2)
    d.line((x-w+7,y+h-5,x+w-7,y+h-5),fill="#a8c0ac",width=2)


def prop(d, kind, x, y, s=1):
    def p(xy): return tuple((x if i%2==0 else y)+n*s for i,n in enumerate(xy))
    def poly(xy,c): d.polygon([p(k) for k in xy],fill=c)
    def e(b,c): d.ellipse(p(b),fill=c)
    def line(a,b,c,w=2): d.line((p(a),p(b)),fill=c,width=max(1,int(w*s)))
    if kind=="cheese":
        poly([(-22,4),(-3,-15),(23,-3),(22,10),(-22,16)],"#bf792f")
        poly([(-22,1),(-3,-17),(23,-5),(5,5)],"#ffe099")
        poly([(-22,1),(5,5),(23,-5),(23,9),(-22,15)],"#efb650")
        for b in ((-14,4,-8,10),(3,4,9,9),(13,0,17,4)): e(b,"#c38b38")
    elif kind=="pencil":
        poly([(-27,7),(19,-12),(23,-4),(-23,14)],"#e9aa47")
        poly([(19,-12),(29,-12),(23,-4)],"#efd5aa");poly([(25,-12),(31,-13),(28,-9)],INK)
        poly([(-27,7),(-21,5),(-18,12),(-24,15)],"#de8c7e")
    elif kind=="bread":
        e((-25,-14,25,15),"#b86d3e");e((-24,-17,23,10),"#e7ae70")
        for dx in (-11,0,11): line((dx,-12),(dx-4,-5),"#fae0ac",3)
    elif kind=="seed":
        e((-9,-4,9,10),"#9d633c");line((0,0),(1,-14),"#52764f",2);e((0,-20,13,-10),"#88b26a")
    elif kind in ("ticket","book","letter"):
        color={"ticket":"#76b7bf","book":"#ac6c5b","letter":"#eee0b6"}[kind]
        d.rounded_rectangle(p((-22,-13,22,14)),max(1,int(3*s)),fill=color,outline=INK,width=max(1,int(s)))
        if kind=="letter":
            line((-20,-10),(0,3),"#b99f77");line((0,3),(20,-10),"#b99f77")
        else:
            line((-16,-9),(-16,9),CREAM);line((-8,-3),(13,-3),CREAM);line((-8,3),(6,3),CREAM)
    elif kind=="umbrella":
        e((-24,-23,24,12),"#d77d63"); d.rectangle(p((-25,-3,25,14)),fill="#b7705e");line((0,-3),(0,23),INK,3)
    else:
        e((-14,-14,14,14),"#dba958");e((-10,-10,10,10),"#f3c67b")
        if kind=="button":
            for dx in (-4,3): e((dx,-2,dx+3,2),INK)


def mouse(draw, x, feet, scale, pose, t, u, flip=1, friend=False):
    # Local coordinates are centered at the feet. Motion stays attached to the skeleton.
    walk=pose in ("arrive","carry")
    stride=SIN(t*8.5) if walk else 0
    bob=abs(stride)*4 if walk else 1.5*SIN(2.4*t)
    startled=pose=="startle"
    crouch=5 if pose in ("work","think") else 0
    s=scale
    def pt(v):
        return (round(x+flip*v[0]*s),round(feet+(v[1]+crouch-bob)*s))
    def ell(b,fill,outline=None,w=1):
        a,z=pt(b[:2]),pt(b[2:]); draw.ellipse((min(a[0],z[0]),min(a[1],z[1]),max(a[0],z[0]),max(a[1],z[1])),fill=fill,outline=outline,width=max(1,round(w*s)))
    def line(ps,c,w):
        draw.line([pt(v) for v in ps],fill=c,width=max(1,round(w*s)),joint="curve")
    def bz(ps,c,w):line(bezier(ps),c,w)
    def poly(ps,c):draw.polygon([pt(v) for v in ps],fill=c)
    fur="#adb4ae" if not friend else "#bda594"
    light="#c9cdc0" if not friend else "#d6bca7"
    dark="#788682" if not friend else "#958074"
    shade="#54686a"
    # Tail, feet and the far ear sit behind the coat.
    bz([(-29,-54),(-64,-29),(-104,-29),(-86,-70+6*SIN(t*2))],shade,6)
    bz([(-29,-54),(-64,-29),(-104,-29),(-86,-70+6*SIN(t*2))],"#d3a39c",3)
    for leg,dx in ((-1,-11),(1,11)):
        a=dx+leg*stride*10
        line([(dx,-37),(a,-17),(a+leg*stride*5,-5)],dark,9)
        ell((a-5,-11,a+15,0),"#976e59",INK,1)
    ell((-33,-107,28,-25),dark,INK,2)
    poly([(-30,-93),(15,-100),(28,-77),(23,-42),(-31,-43),(-37,-65)],"#438883" if not friend else "#ac895e")
    poly([(-30,-52),(24,-52),(24,-42),(-30,-42)],"#366c6d" if not friend else "#9b7750")
    bz([(-21,-92),(-13,-77),(0,-70),(18,-48)],"#dfb16d",5)
    ell((-37,-76,-13,-51),"#ad754f",INK,1)
    line([(-34,-69),(-17,-66)],"#dfb278",2)
    # Far ear, angled snout and the face silhouette.
    ell((1,-170,39,-130),dark,INK,2);ell((9,-161,32,-137),"#c79d93")
    head=[(-36,-109),(-42,-129),(-30,-146),(-13,-154),(6,-156),(25,-146),(36,-132),
          (44,-126),(59,-121),(55,-114),(39,-109),(29,-100),(8,-91),(-10,-94)]
    poly(head,fur);line(head+[head[0]],INK,2)
    poly([(5,-107),(28,-115),(53,-119),(53,-114),(37,-107),(22,-98),(10,-96)],light)
    ell((-51,-172,-4,-124),fur,INK,2);ell((-43,-164,-11,-131),"#dca89e")
    bz([(-38,-140),(-39,-157),(-25,-159),(-17,-149)],"#c38e88",2)
    ell((-44,-129,-16,-104),fur)
    ell((8,-119,25,-105),"#d4a59a")
    blink=t%3.9>3.74 and not startled
    if blink: bz([(18,-132),(21,-129),(24,-129),(27,-133)],INK,2)
    else:
        top=-140 if startled else -138
        ell((17,top,29,-123),INK);ell((20,top+2,24,top+6),"#fff5d6")
    bz([(14,-142),(18,-146-(2 if startled else 0)),(23,-145),(26,-144)],shade,2)
    ell((50,-125,62,-115),"#8f6163",INK,1)
    bz([(33,-106),(37,-104),(42,-107),(45,-110)],INK,1)
    for a,b in ((-3,-9),(1,-1),(4,6)):
        line([(37,-115+a),(63,-115+b)],"#5c7170",1)
    # Distinct red scarf with a loose end, two rows of stitches and a knot.
    scarf="#c95c4c" if not friend else "#ceaa55"
    poly([(-32,-107),(-5,-103),(18,-108),(24,-98),(0,-90),(-27,-94)],scarf)
    poly([(-22,-98),(-28,-77),(-38,-73+3*SIN(t*3)),(-36,-95)],scarf)
    line([(-25,-100),(-6,-98),(14,-102)],"#e99376" if not friend else "#edcc84",2)
    ell((-30,-104,-17,-93),"#aa4e43" if not friend else "#b59149")
    # The near paw reaches, works, offers or swings as the story calls for.
    if pose in ("share","meet"): hand=(44+6*u,-69-4*SIN(t*2))
    elif pose=="work": hand=(36,-72+5*SIN(t*5))
    elif pose in ("think","listen","startle"): hand=(25,-102+2*SIN(t*2))
    elif pose=="celebrate": hand=(34,-118-4*SIN(t*4))
    elif pose=="carry": hand=(32,-62)
    else: hand=(12+12*stride,-62)
    bz([(3,-84),(9,-68),(hand[0]-9,hand[1]+5),hand],dark,8)
    ell((hand[0]-5,hand[1]-4,hand[0]+6,hand[1]+4),"#d8b5a2")
    return pt(hand)


def wrap(draw, text, face, width):
    lines=[]; line=""
    for word in text.split():
        trial=(line+" "+word).strip()
        if line and draw.textlength(trial,font=face)>width:
            lines.append(line);line=word
        else:line=trial
    if line: lines.append(line)
    return lines


def center(d, y, text, face, color, mid=270):
    d.text((mid,y),text,font=face,fill=color,anchor="mm",stroke_width=0)


def caption_parts(line):
    words=line.split()
    if len(words)<=8:return [line]
    target=len(words)/2
    cut=min(range(3,len(words)-2),key=lambda i:abs(i-target)-(2.5 if words[i-1][-1] in ".,;!?।" else 0))
    return [" ".join(words[:cut])," ".join(words[cut:])]


def frame(ep, idx, t, duration, cumulative, speech_duration):
    b=ep.beats[idx]; u=min(1,max(0,t/duration)); move=b.move
    home=ep.place=="kitchen" and idx==len(ep.beats)-1 and move=="share"
    bg=(pantry() if home else setting(ep.place)).copy()
    night=ep.place=="kitchen"
    d=ImageDraw.Draw(bg)
    # The camera chooses a wide shot for entrances and a close reaction for a sound.
    zoom=move in ("listen","think","startle")
    if zoom:
        left=126 if night else 77; bg=bg.crop((left,205,left+360,845)).resize((W,H),Image.Resampling.BILINEAR)
        d=ImageDraw.Draw(bg)
    if ep.place=="bus_stop":
        for i in range(35):
            rx=(i*83-t*48)%560; ry=(i*67+t*210)%680
            d.line((rx,ry,rx-3,ry+10),fill="#9fbdc0",width=1)
    if move=="arrive": x=77+138*(1-(1-u)**2);scale=1.05+.12*u
    elif move=="carry": x=350-193*u;scale=1.19
    elif move in ("meet","share"): x=217+13*u;scale=1.18
    elif zoom: x=231;scale=1.70
    else:x=244;scale=1.34
    if move=="startle":x+=2.2*SIN(t*32)*math.exp(-max(0,t-0.45)*3) if t>0.45 else 0
    feet=660 if not zoom else 699
    if move in ("look","startle","listen","think","arrive") and idx<4:
        prop(d,ep.prop,364 if not zoom else 405,637 if not zoom else 675,1.18)
    d.ellipse((x-48*scale,feet-5,x+49*scale,feet+8),fill="#394f51" if night else "#8d7963")
    facing=-1 if move=="carry" else 1
    hand=mouse(d,x,feet,scale,move,t+idx*.37,u,facing)
    if move in ("share","meet","celebrate") and ep.place!="garden":
        xx=379 if move!="celebrate" else 355
        d.ellipse((xx-27,649,xx+28,660),fill="#394f51" if night else "#8d7963")
        other=mouse(d,xx,654,.83,"look" if move=="meet" else "share",t+.9,u,-1,True)
        if move=="share":
            prop(d,ep.prop,hand[0]+(other[0]-hand[0])*min(1,2*u),hand[1]+(other[1]-hand[1])*min(1,2*u),.68)
            if ep.prop=="cheese":prop(d,ep.prop,hand[0]-4,hand[1]-1,.52)
    if move in ("carry","work") or (move=="celebrate" and ep.place=="garden"):
        prop(d,ep.prop,hand[0]+facing*6,hand[1]-5,.88)
    if ep.place=="kitchen" and move=="carry" and u>.51:
        mouse(d,57,646,.54,"look",t,0)
        lunch_tin(d,76,642,.36)
    if home:
        lunch_tin(d,235,675,.73);lunch_tin(d,367,671,.63)
        for xx,yy in ((235,665),(367,662)):
            if u>.57:prop(d,"cheese",xx,yy,.47)
    if idx==0 and t<min(3.5,duration-.1):
        face=font(31,"title",ep.language)
        lines=wrap(d,ep.title,face,459)
        panel=Image.new("RGBA",(W,H));p=ImageDraw.Draw(panel)
        p.rounded_rectangle((24,43,516,99+37*(len(lines)-1)),12,fill=(24,44,48,232))
        bg=Image.alpha_composite(bg.convert("RGBA"),panel).convert("RGB");d=ImageDraw.Draw(bg)
        for j,line in enumerate(lines):center(d,71+j*37,line,face,CREAM)
    parts=caption_parts(b.line)
    pos=min(1,max(0,(t-.12)/max(.25,speech_duration)))
    split=(len(parts[0].split())/len(b.line.split())) if len(parts)>1 else 1
    chosen=parts[int(len(parts)>1 and pos>=split)]
    face=font(25,"text",ep.language);lines=wrap(d,chosen,face,415)
    height=27+len(lines)*34
    # Safe area above the Shorts title and below the action.
    panel=Image.new("RGBA",(W,H));q=ImageDraw.Draw(panel)
    q.rounded_rectangle((35,748,505,748+height),17,fill=(24,42,47,235))
    bg=Image.alpha_composite(bg.convert("RGBA"),panel).convert("RGB");d=ImageDraw.Draw(bg)
    for j,line in enumerate(lines):center(d,778+j*34,line,face,"#fff4da")
    return bg
