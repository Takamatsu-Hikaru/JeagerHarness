"""Actual B-rep carrier/pin and horizontal-slot interfaces, shared with Blender.

The red guide plates are a local clearance envelope, not the full sculpted
helmet. The two carriers use the same polygon and bore as the visual model.
"""
from pathlib import Path
import sys,math
sys.path.insert(0,str(Path(__file__).parent))
from build123d import Polygon,extrude,Cylinder,Box,Pos,Compound
import door_mechanism as d

def build():
    definitions=[];instances=[];relations=[]
    guides=Compound(children=[Pos(0,-4,d.SLOT_BOTTOM-.5)*Box(32,24,1),Pos(0,-4,d.SLOT_TOP+.5)*Box(32,24,1)])
    definitions.append({'id':'guide','name':'horizontal helmet slot clearance envelope','shape':guides})
    instances.append({'id':'guide','definition_id':'guide','parent_id':None})
    for sign,label in [(-1,'L'),(1,'R')]:
        pivot=(sign*d.PIVOT_X,d.PIVOT_Y,0)
        poly=Polygon(*[(sign*(x-d.PIVOT_X),y-d.PIVOT_Y) for x,y in d.ARM_OUTLINE],align=None)
        arm=Pos(0,0,d.ARM_BOTTOM)*extrude(poly,amount=d.ARM_TOP-d.ARM_BOTTOM,dir=(0,0,1))
        arm-=Pos(0,0,20.7)*Cylinder(d.BORE_RADIUS,7)
        pin=Pos(0,0,20.35)*Cylinder(d.PIN_RADIUS,5.8)
        for suffix,shape in [('pin',pin),('arm',arm)]:
            ident=label+'.'+suffix
            definitions.append({'id':ident,'name':ident,'shape':shape,'parameters':{'pivot':pivot,'pin_radius':d.PIN_RADIUS,'bore_radius':d.BORE_RADIUS}})
            instances.append({'id':ident,'definition_id':ident,'parent_id':None if suffix=='pin' else label+'.pin',
                              'pose':{'position':list(pivot) if suffix=='pin' else [0,0,0],'rotation':[0,0,0]}})
        relations.append({'id':label+'.swing','type':'revolute','parent':label+'.pin','child':label+'.arm',
                          'origin':[0,0,0],'axis':[0,0,1],'limits':[-math.radians(d.CLOSED_DEGREES),math.radians(d.CLOSED_DEGREES)]})
    return {'definitions':definitions,'instances':instances,'relations':relations,'drivers':{'L.swing':0,'R.swing':0},
            'states':{'scope':{'note':'exact carrier polygon and pin/bore; local horizontal clearance envelope; hidden pivot dimensions inferred from video'}}}
