"""Read actual nozzle transforms from the saved scene and compare to film observations.
bash tools/bl.sh --blend shots/l3_ring2/scene.blend shots/l3_ring2/check_car_fix.py
"""
from pathlib import Path
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

# Four port-pair centres, left/right across the upper row then the lower row.
# Holdouts are sampled from warm engine pixels in frames absent from fit_car.TRACES.
FIT = {
    2045:((649,408),(810,398),(652,522),(813,512)),
    2060:((522,294),(649,277),(539,385),(666,368)),
    2075:((445,158),(541,134),(462,228),(558,204)),
    2090:((399,-9),(474,-39),(413,47),(488,17)),
}
HOLDOUT = {
    2044:((660,413),(825,404),(658,533),(833,517)),
    2046:((649,408),(810,399),(651,524),(817,506)),
    2048:((624,395),(780,384),(626,507),(787,489)),
    2052:((590,367),(742,356),(603,470),(750,456)),
    2054:((571,352),(712,335),(581,452),(730,439)),
    2056:((559,340),(697,325),(568,441),(715,423)),
    2058:((540,317),(672,300),(550,413),(692,394)),
    2064:((500,261),(618,241),(513,347),(636,326)),
    2072:((458,184),(557,161),(473,255),(573,231)),
}
sc=bpy.context.scene
body=sc.objects['Departing elevator']
bells={o.name.split('.')[0]:o for o in body.children_recursive if o.name.startswith('nozzle_') and o.type=='EMPTY'}
assert body.get('sr_asset')=='car' and body.parent is None and len(bells)==8
report=['World-space departing elevator, actual evaluated nozzle-pair centroids (1280 x 564).',
        'frame  set      centre_error_px  max_pair_error_px']
for label,traces in [('fit',FIT),('holdout',HOLDOUT)]:
    for f,record in traces.items():
        sc.frame_set(f)
        offsets=[]
        for tag,expected in zip(('C','D','B','A'),record):
            rays=[]
            for suffix in ('1','2'):
                bell=bells[f'nozzle_{tag}{suffix}']
                ndc=world_to_camera_view(sc,sc.camera,bell.matrix_world.translation)
                rays.append(Vector((1280*ndc.x,564*(1-ndc.y))))
            offsets.append((rays[0]+rays[1])*.5-Vector(expected))
        err=(sum(offsets,Vector((0,0)))/4).length
        report.append(f'{f}   {label:<8} {err:>8.2f}           {max(v.length for v in offsets):>8.2f}')
report.extend(['Upper pair off-screen at 2090. Its coordinates are extrapolated from the preceding silhouettes.',
               'One real car with '+str(len(bells))+' nozzle empties.'])
path=Path(__file__).resolve().parent/'cmp'/'car_projection_fix.txt'
path.write_text('\n'.join(report)+'\n',encoding='utf-8')
print('\n'.join(report))

