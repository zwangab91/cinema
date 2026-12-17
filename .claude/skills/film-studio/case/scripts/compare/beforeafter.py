"""beforeafter.py <model> <out.jpg> <ids...>: old web copy (keyreview/k) beside the folder's current still."""
import sys
from PIL import Image, ImageDraw, ImageFont
S='/tmp/claude-0/s/793216429093/scratchpad/compare'
m, out, ids = sys.argv[1], sys.argv[2], sys.argv[3:]
F=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',22)
W,H=640,360
sheet=Image.new('RGB',(110+2*(W+6),36+len(ids)*(H+6)),'white'); d=ImageDraw.Draw(sheet)
d.text((115,6),'before',fill='black',font=F); d.text((115+W+6,6),'after',fill='black',font=F)
for i,n in enumerate(ids):
    y=36+i*(H+6); d.text((6,y+4),n,fill='black',font=F)
    for j,p in enumerate([f'{S}/keyreview/k/{m}_{n}.jpg', f'{S}/full/{m}/tianmu/stills/{n}.png']):
        im=Image.open(p).convert('RGB'); im.thumbnail((W,H)); sheet.paste(im,(110+j*(W+6),y))
sheet.save(out,quality=85)
