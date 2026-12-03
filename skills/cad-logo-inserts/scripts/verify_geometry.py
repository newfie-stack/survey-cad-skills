"""Reopen and verify R2013 standalone modelspace logo; optional fill-only proof."""
import argparse,json
from pathlib import Path
import ezdxf
from PIL import Image,ImageDraw
from dxf_tools import audit,ordered


def proof(doc,output,width=1600):
    if not 100<=width<=5000: raise ValueError('width outside supported bounds')
    h=[doc.entitydb[k] for k in ordered(doc) if doc.entitydb[k].dxftype()=='HATCH']
    points=[v for e in h for p in e.paths for v in p.vertices]
    x0,y0=min(v[0] for v in points),min(v[1] for v in points)
    x1,y1=max(v[0] for v in points),max(v[1] for v in points)
    scale=width/max(x1-x0,y1-y0);pad=12;ss=2
    im=Image.new('RGB',(int((x1-x0)*scale+2*pad+1)*ss,int((y1-y0)*scale+2*pad+1)*ss),'white')
    def pix(v): return ((v[0]-x0)*scale*ss+pad*ss,(y1-v[1])*scale*ss+pad*ss)
    for e in h:
        xy=[list(map(pix,p.vertices)) for p in e.paths];xs,ys=zip(*xy[0]);left,top=int(min(xs)),int(min(ys));right,bottom=int(max(xs))+2,int(max(ys))+2
        mask=Image.new('L',(right-left,bottom-top));dr=ImageDraw.Draw(mask)
        for i,r in enumerate(xy):dr.polygon([(x-left,y-top) for x,y in r],fill=255 if i==0 else 0)
        im.paste(tuple(e.rgb),(left,top,right,bottom),mask)
    im.resize((im.width//ss,im.height//ss),Image.Resampling.LANCZOS).save(output)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('dxf');p.add_argument('--proof');p.add_argument('--allow-unmatched-tone-outlines',action='store_true');a=p.parse_args()
    doc=ezdxf.readfile(a.dxf);print(json.dumps(audit(doc,strict_boundaries=not a.allow_unmatched_tone_outlines),indent=2))
    if a.proof:
        if Path(a.proof).exists():raise ValueError('choose fresh proof path')
        proof(doc,a.proof)
