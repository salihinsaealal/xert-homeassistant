"""Metal that looks like metal: a sky with bright and dark bands that only reflections see. The light on everything else stays the same."""
import kit
def studio(strength=1.0,signs=False):
    w=kit.S.world.node_tree;n,l=w.nodes,w.links;out=next(x for x in n if x.type=='OUTPUT_WORLD');flat=n['Background']
    t=n.new('ShaderNodeTexCoord');s=n.new('ShaderNodeSeparateXYZ');l.new(t.outputs['Generated'],s.inputs[0]);r=n.new('ShaderNodeValToRGB');e=r.color_ramp;e.elements[0].position=0;e.elements[0].color=(.10,.085,.06,1);e.elements[1].position=1;e.elements[1].color=(.55,.62,.7,1)
    for p,c in((.40,(.12,.10,.07,1)),(.49,(.28,.23,.15,1)),(.53,(1.5,1.35,1.1,1)),(.62,(1.1,1.05,1,1)),(.68,(.24,.25,.27,1)),(.80,(.30,.32,.34,1)),(.86,(1.9,1.85,1.75,1)),(.93,(1.2,1.2,1.2,1))):x=e.elements.new(p);x.color=c
    if signs: # Flat faces that stand up only see what is below the horizon: light it, in stripes, so they flash when they turn.
        for p,c in((.18,(.25,.22,.18,1)),(.26,(.95,.9,.82,1)),(.36,(.75,.7,.62,1))):x=e.elements.new(p);x.color=c
    m=n.new('ShaderNodeMapRange');m.inputs['From Min'].default_value=-1;m.inputs['From Max'].default_value=1;l.new(s.outputs['Z'],m.inputs['Value']);l.new(m.outputs['Result'],r.inputs['Fac'])
    b=n.new('ShaderNodeBackground');b.name='studio';b.inputs[1].default_value=strength;
    if signs:
        a=n.new('ShaderNodeValToRGB');q=a.color_ramp;q.elements[0].position=0;q.elements[0].color=(.55,.55,.55,1);q.elements[1].position=1;q.elements[1].color=(.6,.6,.6,1)
        for u,v in((.22,.55),(.30,2.2),(.36,.7),(.5,.75),(.58,1.3),(.70,.7),(.76,2.4),(.83,.6)):x=q.elements.new(u);x.color=(v,v,v,1)
        mx=n.new('ShaderNodeMapRange');mx.inputs['From Min'].default_value=-1;mx.inputs['From Max'].default_value=1;l.new(s.outputs['X'],mx.inputs['Value']);l.new(mx.outputs['Result'],a.inputs['Fac'])
        z=n.new('ShaderNodeVectorMath');z.operation='MULTIPLY';l.new(r.outputs['Color'],z.inputs[0]);l.new(a.outputs['Color'],z.inputs[1]);l.new(z.outputs['Vector'],b.inputs[0])
    else:l.new(r.outputs['Color'],b.inputs[0])
    p=n.new('ShaderNodeLightPath');x=n.new('ShaderNodeMixShader');l.new(p.outputs['Is Glossy Ray'],x.inputs[0]);l.new(flat.outputs[0],x.inputs[1]);l.new(b.outputs[0],x.inputs[2]);l.new(x.outputs[0],out.inputs[0])
def studio_light(s):kit.S.world.node_tree.nodes['studio'].inputs[1].default_value={'day':1.0,'dusk':.8,'night':.5}[s]
def metal(m,c,r=.22,coat=.3):
    b=m.node_tree.nodes['Principled BSDF']
    for k in('Base Color','Normal'):
        for l in list(b.inputs[k].links):m.node_tree.links.remove(l)
    b.inputs['Base Color'].default_value=kit.hexc(c);b.inputs['Metallic'].default_value=1;b.inputs['Roughness'].default_value=r;b.inputs['Coat Weight'].default_value=coat;b.inputs['Coat Roughness'].default_value=.06;return m
