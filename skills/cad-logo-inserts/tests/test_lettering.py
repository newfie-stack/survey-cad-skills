"""Synthetic lettering tests; no actual logo or client geometry."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import pytest
import ezdxf
from verify_lettering import check_edge,check_pair,verify


def test_bowed_and_stair_step_edges_fail():
    for points in [[(0,0),(.02,5),(0,10)],[(0,0),(0,5),(.01,5),(0,10)],[(0,0),(0,5),(0,10)]]:
        with pytest.raises(ValueError,match='noncrisp'):
            check_edge(points,[(0,0),(0,10)],.05,1)


def test_straight_diagonal_and_reversed_edge_pass():
    assert check_edge([(4,4),(0,0)],[(0,0),(4,4)],0,0)==((4,4),(0,0))


def test_straight_but_moved_or_tilted_edge_fails():
    for points in [[(.2,0),(.2,10)],[(0,0),(.1,10)]]:
        with pytest.raises(ValueError):check_edge(points,[(0,0),(0,10)],.05,.1)


def test_parallel_stem_with_different_end_lengths():
    assert check_pair([(0,0),(0,10)],[(2,8),(2,2)],(0,1),2,.01,.01)==[2,2]


def test_taper_wrong_width_and_nonoverlap_fail():
    for other in [[(2,0),(2.1,10)],[(3,0),(3,10)],[(2,11),(2,12)]]:
        with pytest.raises(ValueError):check_pair([(0,0),(0,10)],other,(0,1),2,.01,2)


def test_reopened_dxf_and_wraparound(tmp_path):
    d=ezdxf.new('R2013');d.layers.new('LOGO-OUTLINE');e=d.modelspace().add_lwpolyline([(0,0),(2,0),(2,10),(0,10)],close=True,dxfattribs={'layer':'LOGO-OUTLINE'})
    f=tmp_path/'synthetic.dxf';d.saveas(f)
    plan={'endpoint_tol':0,'angle_tol':0,'edges':[{'id':'a','handle':e.dxf.handle,'start':3,'end':0,'reference':[(0,10),(0,0)]},{'id':'b','handle':e.dxf.handle,'start':1,'end':2,'reference':[(2,0),(2,10)]}], 'pairs':[{'first':'a','second':'b','axis':[0,1],'width':2,'width_tol':0}]}
    assert verify(f,plan)['selected_pairs_passed']==1
    plan['edges'][0]['end']=1
    with pytest.raises(ValueError):verify(f,plan)
    plan['edges']=[]
    with pytest.raises(ValueError):verify(f,plan)


def test_nonfinite_tolerances_fail():
    with pytest.raises(ValueError):check_edge([(0,0),(0,1)],[(0,0),(0,1)],float('nan'),1)
