"""Synthetic shading checks, independent of any customer artwork."""
import sys
from pathlib import Path

import ezdxf
import numpy as np
import pytest
from shapely.geometry import box

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from dxf_tools import add_regions, audit, hatch_polygon, new_logo, ordered, set_order, signature
from highlight import add_highlight


def sample():
    doc = new_logo()
    hs, ps = add_regions(doc, [(box(-4,-4,4,4), (0,0,0)), (box(6,6,7,7), (12,45,80))])
    set_order(doc, hs+ps)
    y, x = np.mgrid[-2:2:81j, -2:2:81j]
    field = np.maximum(1 - (x-y*y/5)**2 - (y/1.5)**2, 0)
    return doc, [hs[0], box(-2,-2,2,2), field, (-2,-2,2,2), (144,144,144)]


def test_curved_highlight_round_trip(tmp_path):
    doc, args = sample()
    original = {h: signature(doc.entitydb[h]) for h in ordered(doc)}
    hs = add_highlight(doc, *args, sigma=.6, tolerance=.001)
    dest = tmp_path/'synthetic.dxf'
    doc.saveas(dest)
    final = ezdxf.readfile(dest)
    assert audit(final)['hatches'] == 146
    assert ordered(final)[1:145] == hs
    assert [tuple(final.entitydb[h].rgb) for h in hs] == [(v,)*3 for v in range(1,145)]
    assert {h: signature(final.entitydb[h]) for h in original} == original
    assert hatch_polygon(final.entitydb[args[0]]).area == 64
    assert sum(e.dxf.invisible for e in final.modelspace().query('LWPOLYLINE')) == 144


@pytest.mark.parametrize('error', ['outside','split','empty','invalid','hole'])
def test_reject_before_writing(error):
    doc, args = sample()
    if error == 'outside':
        args[1] = box(-5,-2,2,2)
    elif error == 'split':
        args[2][:,40] = 0
    elif error == 'empty':
        args[2][:] = 0
    elif error == 'invalid':
        args[2][15,20] = np.nan
    else:
        args[0] = add_regions(doc, [(box(-3,-3,3,3).difference(box(-1,-1,1,1)),(5,5,5))])[0][0]
    before = ordered(doc)
    with pytest.raises(ValueError):
        add_highlight(doc, *args)
    assert ordered(doc) == before


@pytest.mark.parametrize('error', ['order','visible','colour','missing'])
def test_detect_damage(error):
    doc, args = sample()
    args[-1] = (12,7,4)
    hs = add_highlight(doc, *args)
    assert len(hs) == 12
    audit(doc)
    if error == 'order':
        order = ordered(doc)
        order[2],order[3] = order[3],order[2]
        set_order(doc, order)
    elif error == 'visible':
        doc.entitydb[ordered(doc)[-1]].dxf.invisible = 0
    elif error == 'colour':
        doc.entitydb[hs[-1]].rgb = (15,15,15)
    else:
        doc.modelspace().delete_entity(doc.entitydb[hs[-1]])
    with pytest.raises(ValueError):
        audit(doc)


def test_protect_foreground_and_reject_second_stack():
    doc, args = sample()
    hs, ps = add_regions(doc, [(box(0,0,1,1), (0,40,50))])
    order = ordered(doc)
    with pytest.raises(ValueError, match='another region'):
        add_highlight(doc, *args)
    assert ordered(doc) == order
    # Move the unrelated swatch behind the opaque base.
    set_order(doc, hs+[h for h in order if h not in hs])
    add_highlight(doc, *args, levels=8)
    with pytest.raises(ValueError, match='already'):
        add_highlight(doc, *args, levels=8)
