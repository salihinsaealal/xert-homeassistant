"""How the riders look in both cards. The gold is satin, and only on the jersey and helmet: a kit, not a statue."""
import kit,shine
GREY=dict(jersey='#a3aab0',trim='#5d656c',accent='#7d868d',second='#7d868d',helmet='#b9c0c5',frame='#8b949b',rim='#4c5359')
LOOK={'white':{},'neutral':dict(jersey='#f3f3f1',second='#f3f3f1',accent='#f3f3f1'),'behind':dict(jersey='#dc3344',second='#f3f3f1',accent='#f3f3f1'),'pace':dict(jersey='#43b04a',second='#f3f3f1',accent='#f3f3f1'),'ahead':dict(jersey='#efc25c',helmet='#f3c65a',accent='#f3f3f1',second='#f3f3f1'),'grey':GREY,'mask':dict(jersey='#ffffff',helmet='#fffffe')}
LOOK['champion']=LOOK['ahead'];GOLD=('ahead','champion')
KEY=None
def key(at,energy):
    """A soft light from the viewer's side, so a face is never dark."""
    global KEY
    KEY=kit.light('AREA',energy,'#ffe9d2',(at[0]+3,at[1]-7,at[2]+3.6),(-3,7,-2.9),(3.5,3.5));return KEY
def rider(who,at,crank,scale,fresh=.7,**more):
    c=kit.cyclist(at,0,0,crank,fresh,scale=scale,name=who,**LOOK[who],**more);kit.M['skin'].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=kit.hexc('#dba482')
    for n,m in kit.M.items():
        if who in GOLD and n.startswith(('jersey'+who,'helmet'+who)):
            j=n[0]=='j';shine.metal(m,'#efc25c' if j else '#f3d078',.38 if j else .3,.12);b=m.node_tree.nodes['Principled BSDF'];b.inputs['Metallic'].default_value=.8
        if who=='mask': # White where it can shine, black elsewhere, without any light.
            nt=m.node_tree;o=next(x for x in nt.nodes if x.type=='OUTPUT_MATERIAL');e=nt.nodes.get('E') or nt.nodes.new('ShaderNodeEmission');e.name='E';v=float(n.startswith('jerseymask'));e.inputs[0].default_value=(v,v,v,1);nt.links.new(e.outputs[0],o.inputs[0])
    return c
