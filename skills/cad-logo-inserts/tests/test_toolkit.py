import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import numpy as np
import pytest,ezdxf
from PIL import Image
from shapely.geometry import Polygon,box,Point,LineString
from contours import trace_mask,smooth_edge,smooth_ring
from dxf_tools import *
from trace_artwork import run
from verify_geometry import proof

PARAMS=dict(rms=.05,input_step=.08,output_step=.04,lock_length=.25,max_deviation=.16)


def test_mask_nested_hole_and_island():
    a=np.zeros((40,40),bool);a[3:36,3:36]=1;a[8:30,8:30]=0;a[14:20,14:20]=1
    p=trace_mask(a,0,0)
    assert p.is_valid and p.contains(Point(16,16)) and not p.contains(Point(11,11)) and p.contains(Point(4,4))
    assert len(polygons(p))==2 and sum(len(x.interiors) for x in polygons(p))==1


def test_subpixel_mask_touches_image_edge():
    a=np.ones((8,8),bool);p=trace_mask(a,0,0)
    assert p.bounds==(-.5,-.5,7.5,7.5) and p.is_valid


def test_fine_branch_and_opening():
    a=np.zeros((25,25),bool);a[2:22,11:14]=1;a[4:7,4:12]=1;a[12:15,13:22]=1
    p=trace_mask(a,0,0);assert p.contains(Point(5,5)) and p.contains(Point(20,13)) and not p.contains(Point(8,10))


def test_wavy_edge_smoothed_and_corners_locked():
    x=np.linspace(0,10,101);y=.06*np.sin(x*20)+.2*np.sin(x*.5);a=np.c_[x,y]
    b=smooth_edge(a,**PARAMS)
    assert np.array_equal(b[0],a[0]) and np.array_equal(b[-1],a[-1])
    # independent second-difference metric at equal x sampling
    before=np.diff(y,2);after=np.diff(np.interp(x,b[:,0],b[:,1]),2)
    assert np.sqrt(np.mean(after**2))<.35*np.sqrt(np.mean(before**2))
    assert LineString(a).hausdorff_distance(LineString(b))<=PARAMS['max_deviation']


def test_ring_tips_and_straight_edge():
    x=np.linspace(0,10,101);a=np.c_[x,.05*np.sin(x*20)];a=np.vstack([a,[[10,5],[0,5]]]);b=smooth_ring(a,[0,100,101,102],straight=[100,101,102],**PARAMS)
    assert Polygon(b).is_valid and all(any(np.array_equal(v,a[i]) for v in b) for i in [0,100,101,102]);assert np.array_equal(b[-2:],a[-2:])

@pytest.mark.parametrize('bad', [np.array([[0,0],[0,0]]),np.array([[0,0],[np.nan,2]])])
def test_invalid_vertices(bad):
    with pytest.raises(ValueError):smooth_edge(bad,**PARAMS)


def test_refuse_large_straightening():
    with pytest.raises(ValueError):smooth_ring([[0,0],[1,-2],[2,0],[2,2],[0,2]],[0,2,3,4],straight=[0,2,3,4],**PARAMS)


def sample(tmp_path):
    d=new_logo();hs,ps=add_regions(d,[(box(0,0,4,4).difference(box(1,1,3,3)),(220,150,20)),(box(1,1,3,3),(3,3,3)),(box(9,0,12,3),(0,80,20))]);set_order(d,hs+ps)
    f=tmp_path/'base.dxf';d.saveas(f);return f,hs,ps


def test_export_and_unchanged_selection(tmp_path):
    f,hs,ps=sample(tmp_path);out=tmp_path/'new.dxf';before=ezdxf.readfile(f); original=f.read_bytes()
    # Shared inner ring must be generated from one geometry for both adjoining regions.
    inner=box(1.1,1.1,2.9,2.9);outer=box(0,0,4,4)
    result=replace_regions(f,out,remove_hatches=hs[:2],remove_outlines=ps[:2],regions=[(outer.difference(inner),(220,150,20)),(inner,(3,3,3))]);after=ezdxf.readfile(out)
    assert result['unchanged_entities']==2 and f.read_bytes()==original
    assert signature(before.entitydb[hs[2]])==signature(after.entitydb[hs[2]]) and signature(before.entitydb[ps[2]])==signature(after.entitydb[ps[2]])
    proof(after,tmp_path/'proof.png',400);assert Image.open(tmp_path/'proof.png').getpixel((40,40)) is not None
    with pytest.raises(ValueError):replace_regions(f,out,remove_hatches=hs[:2],remove_outlines=ps[:2],regions=[])


def test_refuse_shared_outline_deletion(tmp_path):
    f,hs,ps=sample(tmp_path)
    with pytest.raises(ValueError):replace_regions(f,tmp_path/'bad.dxf',remove_hatches=hs[:1],remove_outlines=ps[:2],regions=[(box(0,0,4,4),(1,2,3))])
    assert not (tmp_path/'bad.dxf').exists()


def test_failed_audit_removes_output(tmp_path):
    f,hs,ps=sample(tmp_path);out=tmp_path/'bad.dxf'
    with pytest.raises(ValueError):replace_regions(f,out,remove_hatches=hs[:2],remove_outlines=ps[:1],regions=[(box(0,0,4,4),(1,2,3))])
    assert not out.exists()


def test_self_intersecting_hatch_rejected():
    d=new_logo();hs,ps=add_regions(d,[(box(0,0,4,4),(10,20,30))]);set_order(d,hs+ps)
    d.entitydb[hs[0]].paths[0].vertices=[(0,0,0),(4,4,0),(0,4,0),(4,0,0)]
    with pytest.raises(ValueError,match='topology'):audit(d,strict_boundaries=False)


@pytest.mark.parametrize(('second','overlaps'), [
    (box(2,0,6,4), True),
    (box(0,0,4,4), True),
    (box(4,0,8,4), False),
])
def test_hatch_footprint_overlap_audit(second, overlaps):
    d=new_logo();hs,ps=add_regions(d,[(box(0,0,4,4),(10,20,30)),(second,(30,20,10))]);set_order(d,hs+ps)
    if overlaps:
        with pytest.raises(ValueError,match='overlapping hatch footprints'):audit(d)
    else:
        assert audit(d)['hatches']==2


def test_trace_cli_plan_and_reopen(tmp_path):
    a=np.zeros((30,30),np.uint8);a[3:27,3:27]=255;a[9:21,9:21]=0;Image.fromarray(a).save(tmp_path/'mask.png')
    plan={'regions':[{'mask':'mask.png','rgb':[0,80,20],'transform':[.1,0,0,-.1,0,3],'min_area':0}]};p=tmp_path/'plan.json';p.write_text(json.dumps(plan));out=tmp_path/'result.dxf';r=run(p,out);assert r['hatches']==1 and r['outlines']==2
    d=ezdxf.readfile(out);assert d.units==4 and d.dxfversion=='AC1027' and tuple(d.header['$INSBASE'])==(0,0,0)
    proof(d,tmp_path/'proof.png',300); im=Image.open(tmp_path/'proof.png'); assert im.getpixel((im.width//2,im.height//2))==(255,255,255)


def test_refuse_new_cover_over_retained_art(tmp_path):
    f,hs,ps=sample(tmp_path);out=tmp_path/'bad.dxf'
    with pytest.raises(ValueError,match='coverage'):
        replace_regions(f,out,remove_hatches=hs[:2],remove_outlines=ps[:2],regions=[(box(0,0,10,4),(1,2,3))])
    assert not out.exists()


def test_reject_noncontiguous_hatch_selection(tmp_path):
    f,hs,ps=sample(tmp_path)
    with pytest.raises(ValueError,match='contiguous'):
        replace_regions(f,tmp_path/'bad.dxf',remove_hatches=[hs[0],hs[2]],remove_outlines=[ps[0],ps[2]],regions=[(box(0,0,4,4),(1,2,3))])


def test_duplicate_outline_rejected():
    d=new_logo();hs,ps=add_regions(d,[(box(0,0,4,4),(10,20,30))]);e=d.modelspace().add_lwpolyline([(4,4),(4,0),(0,0),(0,4)],close=True,dxfattribs={'layer':'LOGO-OUTLINE','color':7,'linetype':'Continuous'});set_order(d,hs+ps+[e.dxf.handle])
    with pytest.raises(ValueError,match='duplicate'):audit(d)


def test_colour_and_hole_render(tmp_path):
    f,hs,ps=sample(tmp_path);doc=ezdxf.readfile(f);out=tmp_path/'proof.png';proof(doc,out,1200)
    im=Image.open(out); assert im.getpixel((212,212))==(3,3,3) and im.getpixel((62,62))==(220,150,20) and im.getpixel((1062,162))==(0,80,20)
