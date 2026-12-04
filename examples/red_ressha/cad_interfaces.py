"""Native B-rep fit coupons for the toy's shared pin/knuckle dimensions.

This source checks four transverse interfaces and the head yaw, not a replacement for the
ornamental Blender meshes. Positions spread the coupons out for STEP inspection.
The locomotive's internal shared bearing uses a 24 mm transverse interface.
"""
from pathlib import Path
import sys,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build123d import Cylinder, Pos, Rot, Compound
from interfaces import HINGES,PIN_RADIUS,BORE_RADIUS,NECK_RADIUS,NECK_BORE_RADIUS

def cyl(r,h):return Rot(90,0,0)*Cylinder(r,h)

def build():
    definitions=[];instances=[];relations=[];drivers={}
    for i,(name,spec) in enumerate(HINGES.items()):
        w=spec['width'];r=spec['radius']
        outer=cyl(r,w*.22)-cyl(BORE_RADIUS,w*.22+2)
        pin=cyl(PIN_RADIUS,w+1)
        support=Compound(children=[pin,Pos(0,-w*.39,0)*outer,Pos(0,w*.39,0)*outer])
        inner=cyl(r,w*.42)-cyl(BORE_RADIUS,w*.42+2)
        for suffix,shape in [('support',support),('knuckle',inner)]:
            ident=name+'.'+suffix
            definitions.append({'id':ident,'name':'Red Ressha '+name+' '+suffix,'shape':shape,
                'parameters':dict(spec,pin_radius=PIN_RADIUS,bore_radius=BORE_RADIUS),
                'ports':{'axis':{'position':[0,0,0],'axis':[0,1,0]}}})
            instances.append({'id':ident,'definition_id':ident,'parent_id':None if suffix=='support' else name+'.support',
                'pose':{'position':[i*20,0,0] if suffix=='support' else [0,0,0],'rotation':[0,0,0]}})
        relations.append({'id':name+'.rotation','type':'revolute','parent':name+'.support','child':name+'.knuckle',
            'origin':[0,0,0],'axis':[0,1,0],'limits':[-math.pi,math.pi]})
        drivers[name+'.rotation']=0.
    for suffix,shape in [('support',Cylinder(5,1.8)-Cylinder(NECK_BORE_RADIUS,4)),('knuckle',Cylinder(NECK_RADIUS,3.6))]:
        ident='head.'+suffix
        definitions.append({'id':ident,'name':'Head yaw '+suffix,'shape':shape,
            'parameters':{'pin_radius':NECK_RADIUS,'bore_radius':NECK_BORE_RADIUS},
            'ports':{'axis':{'position':[0,0,0],'axis':[0,0,1]}}})
        instances.append({'id':ident,'definition_id':ident,'parent_id':None if suffix=='support' else 'head.support',
            'pose':{'position':[80,0,0] if suffix=='support' else [0,0,0],'rotation':[0,0,0]}})
    relations.append({'id':'head.rotation','type':'revolute','parent':'head.support','child':'head.knuckle',
        'origin':[0,0,0],'axis':[0,0,1],'limits':[-math.pi,math.pi]})
    drivers['head.rotation']=0.
    return {'definitions':definitions,'instances':instances,'relations':relations,'drivers':drivers,
       'states':{'scope':{'note':'native dimensional pin/knuckle interfaces; ornamental mesh motion checked separately'}}}
