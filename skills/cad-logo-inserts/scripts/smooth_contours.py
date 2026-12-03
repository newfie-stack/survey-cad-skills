"""CLI for bounded smoothing of an explicitly selected closed ring.
Use dxf_tools.replace_regions for the final DXF replacement, including all
adjacent colour regions. This CLI does not directly modify a drawing.
"""
import argparse,json
from pathlib import Path
from contours import smooth_edge,smooth_ring

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('plan');p.add_argument('output');a=p.parse_args()
    plan=json.loads(Path(a.plan).read_text());output=Path(a.output)
    result=smooth_ring(**plan)
    with output.open('x') as f:json.dump(result.tolist(),f,indent=2)
