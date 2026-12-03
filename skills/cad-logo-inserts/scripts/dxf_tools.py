"""DXF writer and explicit selective region replacement; modelspace R2013 only.
Use polygon boolean operations to rebuild adjoining colour regions from shared edges.
"""
from pathlib import Path
import hashlib
import ezdxf
from ezdxf.lldxf.tagwriter import TagCollector
from shapely.geometry import Polygon
from shapely.ops import unary_union
from contours import polygons


def signature(e):
    # Exact serialized entity tags, including handle, colour, paths and all geometry.
    return tuple((t.code, str(t.value)) for t in TagCollector.dxftags(e, dxfversion='AC1027'))


def snapshot(doc):
    return {e.dxf.handle: signature(e) for e in doc.modelspace()}


def ordered(doc):
    m=doc.modelspace(); order=dict(m.get_redraw_order())
    return sorted((e.dxf.handle for e in m),key=lambda h:int(order.get(h,h),16))


def ring_key(vertices):
    a=tuple((float(v[0]),float(v[1])) for v in vertices)
    if not a: raise ValueError('empty ring')
    # rotation and reversal invariant, but preserve actual edge connectivity
    def rotate(v):
        i=min(range(len(v)),key=v.__getitem__); return v[i:]+v[:i]
    return min(rotate(a),rotate(a[::-1]))


def audit(doc, *, strict_boundaries=True):
    if doc.dxfversion!='AC1027' or doc.header['$CLAYER']!='0':
        raise ValueError('expected R2013 and current layer 0')
    report=doc.audit()
    if report.errors or report.fixes:
        raise ValueError('DXF audit errors or fixes')
    m=doc.modelspace(); outlines=set(); hatches=set(); hatch_footprints=[]
    for e in m:
        if e.dxf.linetype.lower()!='continuous': raise ValueError('noncontinuous geometry')
        if e.dxftype()=='LWPOLYLINE':
            if not e.closed or e.dxf.layer!='LOGO-OUTLINE' or e.dxf.color!=7 or e.dxf.hasattr('true_color') or e.dxf.elevation!=0 or tuple(e.dxf.extrusion)!=(0,0,1) or any(p[2] or p[3] or p[4] for p in e.get_points('xyseb')) or e.dxf.const_width:
                raise ValueError('invalid outline')
            xy=e.get_points('xy'); p=Polygon(xy)
            if not p.is_valid or p.area<=0: raise ValueError('invalid outline topology')
            key=ring_key(xy)
            if key in outlines: raise ValueError('duplicate outline')
            outlines.add(key)
        elif e.dxftype()=='HATCH':
            if e.dxf.layer!='LOGO-COLOR' or not e.dxf.solid_fill or e.rgb is None or e.dxf.associative or tuple(e.dxf.extrusion)!=(0,0,1) or tuple(e.dxf.elevation)!=(0,0,0):
                raise ValueError('invalid hatch')
            loops=[]
            for p in e.paths:
                if not hasattr(p,'vertices') or not p.is_closed or any(v[2] for v in p.vertices): raise ValueError('invalid hatch path')
                loops.append([(v[0],v[1]) for v in p.vertices]);hatches.add(ring_key(p.vertices))
            if not loops or not (e.paths[0].path_type_flags&1) or any(p.path_type_flags&1 for p in list(e.paths)[1:]): raise ValueError('expected one exterior then holes')
            poly=Polygon(loops[0],loops[1:])
            if not poly.is_valid or poly.area<=0: raise ValueError('invalid hatch topology')
            if any(poly.intersection(other).area>0 for other in hatch_footprints):
                raise ValueError('overlapping hatch footprints')
            hatch_footprints.append(poly)
        else: raise ValueError('unexpected entity: '+e.dxftype())
    if not outlines or not hatches: raise ValueError('empty artwork')
    if strict_boundaries and outlines!=hatches: raise ValueError('outline/hatch boundaries differ')
    seq=[doc.entitydb[h].dxftype() for h in ordered(doc)]
    if seq!=sorted(seq,key=lambda t:t!='HATCH'): raise ValueError('outlines must draw above hatches')
    return {'outlines':len(m.query('LWPOLYLINE')),'hatches':len(m.query('HATCH')),'audit_errors':0,'audit_fixes':0}


def new_logo(units=4):
    doc=ezdxf.new('R2013');doc.units=units;doc.header['$INSBASE']=(0,0,0);doc.header['$CLAYER']='0'
    for name in ['LOGO-OUTLINE','LOGO-COLOR']:
        doc.layers.new(name,dxfattribs={'color':7,'linetype':'Continuous','lineweight':0})
    return doc


def add_regions(doc, regions):
    """Ordered (Shapely geometry, RGB) pairs. One exterior per hatch; hole loops.
    Explicit true colour. Coincident outline rings deduplicated by actual edges.
    """
    m=doc.modelspace(); seen={ring_key(e.get_points('xy')) for e in m.query('LWPOLYLINE')};hs=[];ps=[]
    for geom,rgb in regions:
        if not geom.is_valid or geom.is_empty or not polygons(geom): raise ValueError('invalid region')
        if len(rgb)!=3 or any(not isinstance(c,int) or not 0<=c<=255 for c in rgb): raise ValueError('invalid RGB')
        for p in polygons(geom):
            h=m.add_hatch(dxfattribs={'layer':'LOGO-COLOR','linetype':'Continuous'});h.set_solid_fill(color=7,style=0,rgb=rgb);hs.append(h.dxf.handle)
            for i,r in enumerate([p.exterior,*p.interiors]):
                xy=list(r.coords)[:-1];h.paths.add_polyline_path(xy,is_closed=True,flags=1 if i==0 else 0)
                key=ring_key(xy)
                if key not in seen:
                    seen.add(key);q=m.add_lwpolyline(xy,close=True,dxfattribs={'layer':'LOGO-OUTLINE','color':7,'linetype':'Continuous','lineweight':0});ps.append(q.dxf.handle)
    return hs,ps


def set_order(doc, handles):
    doc.modelspace().set_redraw_order([(h,f'{i+1:X}') for i,h in enumerate(handles)])


def hatch_polygon(e):
    rings=[[(v[0],v[1]) for v in p.vertices] for p in e.paths]
    return Polygon(rings[0],rings[1:])


def replace_regions(source, output, *, remove_hatches, remove_outlines, regions, strict_boundaries=True):
    """Replace only explicitly selected handles. New regions must already incorporate
    shared-boundary boolean reconstruction. All retained entity tags and relative
    order must survive save/reopen. Select a contiguous hatch slot to avoid changing
    compositing order. Never overwrite source or an existing output.
    """
    source,output=Path(source),Path(output)
    if output.exists() or source.resolve()==output.resolve(): raise ValueError('use a fresh output path')
    doc=ezdxf.readfile(source);audit(doc,strict_boundaries=strict_boundaries)
    old=snapshot(doc);order=ordered(doc);m=doc.modelspace(); rh=set(remove_hatches);rp=set(remove_outlines);removed=rh|rp
    if not rh or rh&rp or not removed<=old.keys() or any(doc.entitydb[h].dxftype()!='HATCH' for h in rh) or any(doc.entitydb[h].dxftype()!='LWPOLYLINE' for h in rp): raise ValueError('invalid selection')
    indices=[i for i,h in enumerate(order) if h in rh]
    if indices!=list(range(min(indices),max(indices)+1)): raise ValueError('select contiguous hatch slot')
    # Only remove outline rings belonging to selected hatches, never retained ones.
    selected_keys={ring_key(p.vertices) for h in rh for p in doc.entitydb[h].paths}
    retained_keys={ring_key(p.vertices) for e in m.query('HATCH') if e.dxf.handle not in rh for p in e.paths}
    for h in rp:
        k=ring_key(doc.entitydb[h].get_points('xy'))
        if k not in selected_keys or k in retained_keys: raise ValueError('outline selection touches unselected region')
    regions=list(regions)
    if not regions or any(not g.is_valid or g.is_empty or not polygons(g) for g,_ in regions):
        raise ValueError('replacement regions must be nonempty valid polygons')
    # A retained entity can be geometrically identical yet visually obscured by new fills.
    # Reject any change in the selected footprint within a retained colour region.
    old_footprint=unary_union([hatch_polygon(doc.entitydb[h]) for h in rh])
    new_footprint=unary_union([g for g,_ in regions])
    delta=old_footprint.symmetric_difference(new_footprint)
    for e in m.query('HATCH'):
        if e.dxf.handle not in rh and delta.intersection(hatch_polygon(e)).area>1e-8:
            raise ValueError('replacement changes coverage of unselected artwork')
    for h in removed: m.delete_entity(doc.entitydb[h])
    hs,ps=add_regions(doc,regions)
    kept=[h for h in order if h not in removed]; at=sum(h not in removed for h in order[:min(indices)])
    set_order(doc,kept[:at]+hs+kept[at:]+ps)
    try:
        doc.saveas(output);reopened=ezdxf.readfile(output);result=audit(reopened,strict_boundaries=strict_boundaries)
        now=snapshot(reopened)
        if any(now.get(h)!=old[h] for h in kept) or [h for h in ordered(reopened) if h in kept]!=kept:
            raise ValueError('unselected geometry, attributes or draw order changed')
        return dict(result,unchanged_entities=len(kept),replaced_entities=len(removed),new_entities=len(hs)+len(ps),sha256=hashlib.sha256(output.read_bytes()).hexdigest())
    except Exception:
        output.unlink(missing_ok=True);raise
