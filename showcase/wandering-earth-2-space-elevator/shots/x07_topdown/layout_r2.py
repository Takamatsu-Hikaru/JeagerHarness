"""First-pass silhouette and ground-depth study, rendered with build.py -- --layout."""
import bpy
from mathutils import Vector, geometry
import sr


def build_layout(cam, sc, cloud, roof=True):
    bpy.context.view_layer.update()
    sea = sr.mat.paint("study_water", (.025,.115,.135), rough=.48)
    sr.geo.box("sea_level", (480,480,.15), loc=(0,0,-24), mat=sea)
    mesh = cloud.data
    xyz = [v.co.copy() for v in mesh.vertices]
    xy = [v.to_2d() for v in xyz]
    # Stitch triangles only across nearby observed surfaces; leave unobserved water open.
    _, _, tris, idx, _, _ = geometry.delaunay_2d_cdt(xy, [], [], 0, .0002)
    faces = []
    for tri in tris:
        ids = [idx[i][0] for i in tri]
        if max((xyz[ids[i]]-xyz[ids[i-1]]).length for i in range(3)) < 5:
            faces.append(ids)
    shell = bpy.data.meshes.new("ground relief")
    shell.from_pydata(xyz, [], faces)
    terrain = bpy.data.objects.new("landmark surface study", shell)
    sc.collection.objects.link(terrain)
    shell.materials.append(sr.mat.paint("study_concrete", (.48,.45,.36), rough=.8))
    if not roof:
        return
    for name, poly, depth, color in (
        ("roof shell", [(237,108),(561,-48),(648,0),(804,186),(812,260),(495,497),(398,468),(248,226)],8.25,(.59,.58,.46)),
        ("pad",[(293,161),(570,-4),(721,175),(409,393)],8.0,(.069,.076,.061)),
        ("glass",[(496,391),(699,241),(727,298),(541,443)],7.96,(.042,.082,.080)),
        ("right fan shell",[(810,246),(876,252),(955,298),(951,367),(910,391),(827,360)],7.89,(.38,.38,.32)),
        ("interlock",[(142,41),(160,23),(285,72),(261,143),(228,138),(217,92)],7.9,(.23,.23,.18)),
    ):
        # Camera-local proxy, separate from the static ground scaffold.
        verts = [((x-640)*depth/1316.27,(282-y)*depth/1316.27,-depth) for x,y in poly]
        proxy = bpy.data.meshes.new(name)
        proxy.from_pydata(verts, [], [list(range(len(poly)))[::-1]])
        o = bpy.data.objects.new(name,proxy)
        sc.collection.objects.link(o)
        o.parent = cam
        proxy.materials.append(sr.mat.paint("study_"+name,color,rough=.75))
