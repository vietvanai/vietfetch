"""Build outlined VietFetch artwork from the approved A concept; development only."""
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
import cairosvg
from PIL import Image, ImageDraw, ImageFont
import os
import io
ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'branding/masters'; I=ROOT/'branding/icons'; Q=ROOT/'branding/qa'; A=ROOT/'flowdown/assets'
for p in (M,I,Q,A): p.mkdir(parents=True,exist_ok=True)
# Broad, sharp shoulders; a tapered open sweep; tightly rounded lower return.
LEFT='M18 56 H76 Q91 56 100 72 L136.95 136 C109 151 94 167 94 181 Q94 196 113 204 C99 202 93 192 88.44 178 Z'
UPPER='M126 110 L149.09 70 Q160 54 176 54 H238 L226.45 74 C202 96 169 115 138.7 132 Z'
LOWER='M238 54 L159.48 190 Q150 204 135 204 H116 C100 196 104 180 121 162 C151 132 197 107 226.45 74 Z'
FOLD='M226.45 74 C197 107 151 132 121 162 C104 180 100 196 116 204 H135 C119 192 125 176 144 152 C166 127 201 102 226.45 74 Z'
# Open cut is actual transparency rather than white paint. Dark lower fold shares contour.
COLORS={'light':('#0DADA2','#07585C'), 'dark':('#42D8CA','#D3F5F1'),'black':('#111111','#111111'),'white':('#FFFFFF','#FFFFFF')}
def mark(theme='light'):
    a,b=COLORS[theme]
    return f'<path fill="{a}" d="{LEFT}"/><path fill="{b}" d="{UPPER}"/><path fill="{b}" d="{LOWER}"/><path fill="{a}" d="{FOLD}"/>'
FONT_DIR=Path(os.environ.get('VIETFETCH_INTER_FONT_DIR','/usr/share/fonts/opentype/inter'))
font=TTFont(FONT_DIR/'InterDisplay-ExtraBold.otf'); glyphs=font.getGlyphSet(); cmap=font.getBestCmap(); units=font['head'].unitsPerEm

def word(theme='light',size=100):
    a,b=COLORS[theme]; x=0; out=[]; scale=size/units
    for i,ch in enumerate('VietFetch'):
        g=cmap[ord(ch)]; pen=SVGPathPen(glyphs,ntos=lambda n: str(round(n,2))); glyphs[g].draw(TransformPen(pen,(scale,0,0,-scale,x,0)))
        out.append(f'<path fill="{b if i<4 else a}" d="{pen.getCommands()}"/>')
        x+=glyphs[g].width*scale-1.8
    return ''.join(out),x+1.8

def svg(w,h,body,label): return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}"><title>{label}</title>{body}</svg>\n'
def write(name,data): (M/name).write_text(data)
def render(source,dest,w,h=None): cairosvg.svg2png(bytestring=source.encode(),write_to=str(dest),output_width=w,output_height=h or w)
for theme in COLORS:
    symbol=svg(256,256,mark(theme),f'VietFetch symbol - {theme}')
    write(f'symbol-{theme}.svg',symbol)
    lettering,w=word(theme)
    write(f'wordmark-{theme}.svg',svg(round(w+10),100,f'<g transform="translate(5 80)">{lettering}</g>','VietFetch wordmark'))
    write(f'horizontal-{theme}.svg',svg(round(w+180),150,f'<g transform="translate(0 -3) scale(.61)">{mark(theme)}</g><g transform="translate(170 109)">{lettering}</g>','VietFetch horizontal logo'))
    write(f'stacked-{theme}.svg',svg(round(w+40),350,f'<g transform="translate({(w+40-330)/2:.2f} -35) scale(1.2890625)">{mark(theme)}</g><g transform="translate(20 330)">{lettering}</g>','VietFetch stacked logo'))
    render(symbol,M/f'symbol-{theme}-1024.png',1024)
    # Actual full horizontal assets, not raster images embedded in SVG.
    render((M/f'horizontal-{theme}.svg').read_text(),M/f'horizontal-{theme}.png',1200,round(1200*150/(w+180)))
    render((M/f'stacked-{theme}.svg').read_text(),M/f'stacked-{theme}.png',1000,round(1000*350/(w+40)))
    render(symbol,A/f'brand-{theme}.png',42)
    if theme in ('light','dark'): render((M/f'horizontal-{theme}.svg').read_text(),A/f'lockup-{theme}.png',168,40)
# White single-colour cut on a deep teal tile keeps contrast at 16px.
app_svg=svg(256,256,'<rect x="5" y="5" width="246" height="246" rx="55" fill="#07585C"/>'+f'<g transform="translate(26 26) scale(.8)">{mark("white")}</g>','VietFetch app icon')
(I/'app-icon.svg').write_text(app_svg)
# Tiny sizes: remove fold overlay, strengthen the open sweep and preserve the V silhouette.
small_mark='<path fill="#FFFFFF" d="M18 56 H76 Q91 56 100 72 L130 129 C100 151 87 176 99 195 Q89 187 80 171 Z M126 105 L149 70 Q160 54 176 54 H238 L226 74 C193 103 166 111 140 126 Z M238 54 L159 190 Q150 204 135 204 H120 C106 194 110 179 126 163 C159 129 202 104 238 54 Z"/>'
small_svg=svg(256,256,'<rect x="5" y="5" width="246" height="246" rx="55" fill="#07585C"/>'+f'<g transform="translate(26 26) scale(.8)">{small_mark}</g>','VietFetch small icon')
(I/'app-icon-small.svg').write_text(small_svg)
for size in (16,24,32,48,64,128,256,512,1024):render(small_svg if size<=32 else app_svg,I/f'icon-{size}.png',size)
import struct
def make_ico(name,sizes):
    blobs=[(I/f'icon-{s}.png').read_bytes() for s in sizes]; offset=6+16*len(sizes); entries=[]
    for s,blob in zip(sizes,blobs):
        entries.append(struct.pack('<BBBBHHII',s%256,s%256,0,0,1,32,len(blob),offset)); offset+=len(blob)
    (I/name).write_bytes(struct.pack('<HHH',0,1,len(sizes))+b''.join(entries)+b''.join(blobs))
make_ico('VietFetch.ico',(16,24,32,48,64,128,256));make_ico('favicon.ico',(16,32,48))
for name in ('VietFetch.ico','icon-32.png','icon-64.png','icon-128.png'):
    (A/name).write_bytes((I/name).read_bytes())
# QA sheet: actual-size pixel ladder, mono, dark, app icon, lockups.
board=Image.new('RGB',(1200,840),'#F5F8F7'); d=ImageDraw.Draw(board)
f=str(FONT_DIR/'InterDisplay-Regular.otf'); b=str(FONT_DIR/'InterDisplay-SemiBold.otf')
def label(x,y,t,size=20,bold=False,fill='#243D3E'): d.text((x,y),t,font=ImageFont.truetype(b if bold else f,size),fill=fill)
def paste(src,x,y,w,h=None):
    im=Image.open(src).convert('RGBA'); h=h or round(im.height*w/im.width); im=im.resize((w,h),Image.Resampling.LANCZOS); board.paste(im,(x,y),im)
label(44,30,'VietFetch / Concept A',34,True); label(44,80,'Identity master • digital applications • v0.4',19)
d.rounded_rectangle((44,125,735,410),radius=18,fill='white');paste(M/'horizontal-light.png',76,209,622);label(68,148,'01 / Primary lockup',18,True)
d.rounded_rectangle((755,125,1156,410),radius=18,fill='#132427');paste(M/'stacked-dark.png',809,185,294);label(779,148,'02 / Dark surfaces',18,True,'#D3F5F1')
d.rounded_rectangle((44,430,430,784),radius=18,fill='white');label(68,452,'03 / Application icon',18,True);paste(I/'icon-512.png',103,499,264)
d.rounded_rectangle((450,430,1156,784),radius=18,fill='white');label(474,452,'04 / Monochrome and size checks',18,True);paste(M/'symbol-black-1024.png',492,482,180);d.rounded_rectangle((690,486,866,662),radius=12,fill='#132427');paste(M/'symbol-white-1024.png',690,486,176)
for s,x in zip((16,24,32,48,64),(484,568,660,766,902)):
    paste(I/f'icon-{s}.png',x,684,s,s);label(x,754,f'{s}px',14)
board.save(Q/'identity-board.png')
