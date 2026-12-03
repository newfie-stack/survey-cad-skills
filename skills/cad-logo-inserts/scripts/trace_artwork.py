"""Trace user-selected binary masks into an editable master DXF.
Usage: python trace_artwork.py plan.json output.dxf
See references/vector-toolkit.md. No segmentation or colour guessing.
"""
import argparse,json
from pathlib import Path
import numpy as np
from PIL import Image
from shapely.affinity import affine_transform
from contours import trace_mask
from dxf_tools import new_logo,add_regions,set_order,audit
import ezdxf


def run(plan_file,output):
    plan_file,output=Path(plan_file),Path(output)
    if output.exists(): raise ValueError('choose fresh output')
    plan=json.loads(plan_file.read_text()); doc=new_logo(plan.get('units',4)); regions=[]
    for r in plan['regions']:
        a=np.asarray(Image.open(plan_file.parent/r['mask']).convert('L'))
        if not set(np.unique(a))<={0,255}: raise ValueError('mask must be binary 0/255')
        matrix=r['transform']
        if len(matrix)!=6 or not np.isfinite(matrix).all() or abs(matrix[0]*matrix[3]-matrix[1]*matrix[2])<1e-15: raise ValueError('invalid affine transform')
        g=trace_mask(a==255,r.get('simplify',.5),r.get('min_area',1.0))
        regions.append((affine_transform(g,matrix),tuple(r['rgb'])))
    hs,ps=add_regions(doc,regions);set_order(doc,hs+ps)
    try:
        doc.saveas(output);return audit(ezdxf.readfile(output))
    except Exception:
        output.unlink(missing_ok=True);raise

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('plan');p.add_argument('output');a=p.parse_args();print(json.dumps(run(a.plan,a.output),indent=2))
