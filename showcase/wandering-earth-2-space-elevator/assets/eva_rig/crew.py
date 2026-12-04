import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr

import json
import math
import struct
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
SUIT = HERE.parent / "_downloads" / "astronaut-in-spacesuit-rigged.glb"
REST_HEIGHT = 1.90


def external_maps(material):
    """Keep the original CC0 UV, normal and packed roughness maps as external images."""
    data = SUIT.read_bytes()
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    start = 28 + length
    directory = HERE / "crew_textures"
    directory.mkdir(exist_ok=True)
    paths = {}
    for entry in doc["images"]:
        path = directory / (entry["name"] + ".jpg")
        segment = doc["bufferViews"][entry["bufferView"]]
        if not path.exists() or path.stat().st_size != segment["byteLength"]:
            pos = start + segment.get("byteOffset", 0)
            path.write_bytes(data[pos:pos + segment["byteLength"]])
        paths[entry["name"]] = path
    for node in material.node_tree.nodes:
        if node.type != "TEX_IMAGE" or node.image is None:
            continue
        source = node.image
        key = next((k for k in paths if source.name.startswith(k)), None)
        if key:
            external = bpy.data.images.load(str(paths[key]), check_existing=True)
            external.colorspace_settings.name = source.colorspace_settings.name
            node.image = external


def suit_material(material):
    material.name = "EVA | woven pressure suit, smoked visor and ID bands"
    external_maps(material)
    nt = material.node_tree
    nodes, wire = nt.nodes, nt.links.new
    skin = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    base = skin.inputs["Base Color"].links[0].from_socket
    hsv = nodes.new("ShaderNodeSeparateColor")
    hsv.mode = "HSV"
    wire(base, hsv.inputs[0])
    tint = nodes.new("ShaderNodeValToRGB")
    tint.color_ramp.elements[0].position = .31
    tint.color_ramp.elements[1].position = .59
    wire(hsv.outputs[1], tint.inputs[0])
    graphite = nodes.new("ShaderNodeMixRGB")
    wire(tint.outputs[0], graphite.inputs[0])
    wire(base, graphite.inputs[1])
    graphite.inputs[2].default_value = (.042,.052,.052,1)
    geom = nodes.new("ShaderNodeTexCoord")
    axis = nodes.new("ShaderNodeSeparateXYZ")
    wire(geom.outputs["Generated"],axis.inputs[0])
    tones=nodes.new("ShaderNodeValToRGB")
    tones.color_ramp.interpolation="EASE"
    tones.color_ramp.elements[0].color=(.077,.088,.085,1)
    tones.color_ramp.elements[1].color=(.112,.079,.049,1)
    for h,c in ((.136,(.08,.085,.08)),(.175,(.40,.418,.40)),(.327,(.40,.418,.40)),
                (.390,(.13,.145,.136)),(.474,(.13,.145,.136)),(.54,(.055,.064,.063)),
                (.795,(.055,.064,.063)),(.857,(.112,.079,.049))):
        tones.color_ramp.elements.new(h).color=(*c,1)
    wire(axis.outputs["Z"],tones.inputs[0])
    wire(tones.outputs[0],graphite.inputs[2])
    dirt=nodes.new("ShaderNodeValToRGB")
    dirt.color_ramp.interpolation="EASE"
    dirt.color_ramp.elements[0].color=(1,1,1,1)
    for h,c in ((.516,1),(.56,.45),(.765,.55),(.827,1)):
        dirt.color_ramp.elements.new(h).color=(c,c,c,1)
    wire(axis.outputs["Z"],dirt.inputs[0])
    cloth=nodes.new("ShaderNodeMixRGB")
    cloth.blend_type="MULTIPLY"
    cloth.inputs[0].default_value=1
    wire(graphite.outputs[0],cloth.inputs[1])
    wire(dirt.outputs[0],cloth.inputs[2])
    band = nodes.new("ShaderNodeValToRGB")
    band.color_ramp.interpolation = "CONSTANT"
    survey=HERE.parents[1]/'shots/l5_eva/tools/detail_dimensions.json'
    stripe=json.loads(survey.read_text())['band_height']
    band.color_ramp.elements[1].position = stripe-.009
    band.color_ramp.elements.new(stripe+.009).color = (0,0,0,1)
    wire(axis.outputs["Z"],band.inputs[0])
    patch = nodes.new("ShaderNodeMixRGB")
    wire(band.outputs[0], patch.inputs[0])
    wire(cloth.outputs[0], patch.inputs[1])
    patch.inputs[2].default_value = (.245,.022,.017,1)
    wire(patch.outputs[0], skin.inputs["Base Color"])
    skin.inputs["Alpha"].default_value = 1


def point_bone(rig, joint, child, target):
    """Rotate a segment towards a world-space control, including its inherited pose."""
    pose = rig.pose.bones
    b = pose[joint]
    matrix = rig.matrix_world @ b.matrix
    pivot = matrix.translation
    current = rig.matrix_world @ pose[child].head - pivot
    wanted = Vector(target)-pivot
    rot = current.rotation_difference(wanted).to_matrix().to_4x4()
    b.matrix = rig.matrix_world.inverted() @ Matrix.Translation(pivot) @ rot @ Matrix.Translation(-pivot) @ matrix
    bpy.context.view_layer.update()


def prepare_suits():
    objects = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(SUIT))
    imported = set(bpy.data.objects)-objects
    rig = next(o for o in imported if o.type == "ARMATURE")
    source = next(o for o in imported if o.type == "MESH" and any(m.type=="ARMATURE" for m in o.modifiers))
    rig.animation_data_clear()
    source.animation_data_clear()
    suit_material(source.data.materials[0])
    # Preserve garment folds and the UV atlas through the armature and simplification.
    simplify = source.modifiers.new("Visible garment folds", "DECIMATE")
    simplify.ratio = .28
    for i in range(3):
        simplify.show_viewport=False
        for b in rig.pose.bones:
            b.matrix_basis = Matrix.Identity(4)
        bpy.context.view_layer.update()
        for sign, side in ((1, "Left"), (-1, "Right")):
            point_bone(rig, side+"Arm", side+"ForeArm", (sign*.385,-.055,1.255))
            point_bone(rig, side+"ForeArm", side+"Hand", (sign*(.23+.018*i),-.246,1.35+sign*.028*i))
            point_bone(rig, side+"UpLeg", side+"Leg", (sign*.153,-.038,.539))
            point_bone(rig, side+"Leg", side+"Foot", (sign*.177,.012,.14))
        simplify.show_viewport=True
        bpy.context.view_layer.update()
        deps=bpy.context.evaluated_depsgraph_get()
        evaluated=source.evaluated_get(deps)
        mesh=bpy.data.meshes.new_from_object(evaluated,preserve_all_data_layers=True,depsgraph=deps)
        mesh.transform(evaluated.matrix_world)
        low,high=(fun(v.co.z for v in mesh.vertices) for fun in (min,max))
        mesh.transform(Matrix.Scale(REST_HEIGHT/(high-low),4) @ Matrix.Translation((0,0,-low)))
        mesh.name="EVA standing pressure suit %d"%i
        mesh.update()
    for obj in imported:
        bpy.data.objects.remove(obj, do_unlink=True)


def suited_operator(name, variant):
    mesh_name = "EVA standing pressure suit %d" % (variant % 3)
    if not bpy.data.meshes.get(mesh_name):
        prepare_suits()
    obj = bpy.data.objects.new(name + " | operator", bpy.data.meshes[mesh_name])
    bpy.context.scene.collection.objects.link(obj)
    return obj


def palette():
    return dict(
        pale=sr.mat.paint("EVA ceramic fairing",(.43,.49,.46),.43,.36),
        white=sr.mat.hull_white("EVA bladder insulation",.27,.65),
        dark=sr.mat.paint("EVA graphite structure",(.067,.082,.087),.38,.45),
        rubber=sr.mat.paint("EVA hoses and tread",(.019,.026,.027),.73,.3),
        liner=sr.mat.paint("EVA dark oxide steel",(.115,.135,.132),.36,.29),
        steel=sr.mat.metal_bright("EVA hydraulic rods",.27),
    )


class Frame:
    def __init__(self, material):
        self.material=material
        self.parts=[]

    def box(self,name,dims,at,mat="dark",bevel=.016,rot=(0,0,0)):
        obj=sr.geo.box(name,dims,at,rot,bevel,self.material[mat])
        self.parts.append(obj)
        return obj

    def tube(self,name,a,b,r,mat="dark",n=12):
        obj=sr.geo.tube(name,a,b,r,n,self.material[mat])
        self.parts.append(obj)
        return obj

    def bar(self,name,a,b,width,depth,mat,bevel=.018):
        a,b=Vector(a),Vector(b)
        obj=self.box(name,(width,depth,(a-b).length),(a+b)/2,mat,bevel)
        obj.rotation_mode="QUATERNION"
        obj.rotation_quaternion=(b-a).to_track_quat("Z","Y")
        return obj

    def pivot(self,name,at,r,length):
        x,y,z=at
        self.tube(name,(x-length/2,y,z),(x+length/2,y,z),r,"dark",24)
        for sign in (-1,1):
            x1=x+sign*(length/2-.004)
            self.tube(name+" rim",(x1,y,z),(x1+sign*.02,y,z),r*.89,"liner",24)
            self.tube(name+" bolt",(x1+sign*.018,y,z),(x1+sign*.03,y,z),r*.47,"pale",10)

    def serial(self,code,point,height):
        self.parts.append(sr.geo.label(code,height,point,rot=(90,0,0),mat=self.material["pale"],extrude=.0003))

    def finish(self,name):
        bpy.context.view_layer.update()
        return sr.geo.join(self.parts,name)


def sole_stirrup(f,x):
    """Twin profiled runners, with open daylight between the toe and heel bridges."""
    outline=[(-.093,-.235),(-.110,-.188),(-.116,.068),(-.098,.148),
             (-.065,.184),(.065,.184),(.098,.148),(.116,.068),
             (.110,-.188),(.093,-.235),(.060,-.256),(-.060,-.256)]
    inner=[(px*.68,py*.75) for px,py in outline]
    n=len(outline)
    vertices=[(x+px,py,z) for z in (-.043,.005) for contour in (outline,inner) for px,py in contour]
    faces=[]
    for i in range(n):
        j=(i+1)%n
        faces.extend([(i,j,2*n+j,2*n+i),(n+j,n+i,3*n+i,3*n+j),
                      (i,n+i,n+j,j),(2*n+j,3*n+j,3*n+i,2*n+i)])
    mesh=bpy.data.meshes.new("Boot stirrup")
    mesh.from_pydata(vertices,[],[tuple(reversed(face)) for face in faces])
    mesh.update()
    obj=bpy.data.objects.new("Rounded boot stirrup",mesh)
    bpy.context.scene.collection.objects.link(obj)
    mesh.materials.append(f.material["liner"])
    f.parts.append(obj)
    for y in (-.164,.011,.130):
        f.box("Sole plate inset",(.145,.056,.027),(x,y,-.008),"rubber",.01)
    f.box("Black toe guard",(.202,.073,.058),(x,-.207,.032),"rubber",.023)
    f.tube("Heel bearing",(x-.115,.134,-.002),(x+.115,.134,-.002),.034,"steel",16)


def drive_nose(f,sign):
    """Broad ceramic cheeks and chamfered cover in front of the dark drive body."""
    x=sign*.55
    f.box("Upper pod / behind ceramic",(.311,.31,.284),(x,.018,.945),"liner",.038)
    f.box("Upper pod / front armour",(.30,.090,.283),(x,-.163,.967),"pale",.030)
    f.box("Upper pod / raised lid",(.22,.022,.181),(x,-.213,.991),"pale",.015)
    f.box("Upper pod / face socket",(.083,.014,.108),(x+sign*.046,-.229,1.005),"dark",.008)
    f.box("Upper pod / silver catch",(.041,.018,.033),(x+sign*.045,-.238,1.012),"steel",.005)
    f.bar("Bevelled forward cheek",(x,-.148,.864),(x,-.055,.748),.284,.086,"pale",.021)
    for k in (-1,1):
        f.bar("Drive cheeks around actuator",(x+k*.117,.013,.748),(x+k*.117,.018,.170),
              .047,.072,"pale",.011)
    f.box("Lower pod / skid",(.303,.353,.143),(x,.18,.045),"dark",.029)
    f.box("Lower pod / protective endcap",(.302,.070,.08),(x,.003,.099),"pale",.012)
    f.tube("Swivel lower bearing",(x-.122,.060,.146),(x+.122,.060,.146),.083,"liner",18)
    f.pivot("Toe reaction link",(x+sign*.119,.008,.145),.048,.065)


def carriage(name, mats,variant):
    f = Frame(mats)
    if variant==0:
        f.tube("Common spindle",(-.575,.20,.043),(.575,.20,.043),.041,"liner",18)
        f.tube("Rear brake unit",(-.145,.20,.043),(.145,.20,.043),.077,"dark",20)
        for side in (-1,1):
            f.tube("Brake hub",(side*.156,.20,.043),(side*.213,.20,.043),.098,"rubber",20)
    else:
        f.box("Rear crossmember",(1.31,.19,.116),(0,.19,.031))
    for sign in (-1,1):
        x=sign*.178
        if variant==0:
            sole_stirrup(f,x)
        else:
            f.box("Sole carrier",(.30,.50,.125),(x,-.046,-.052),"rubber",.034)
            f.box("Floating shoe plate",(.29,.45,.039),(x,-.06,.016),"liner")
            for y in (-.225,-.15,-.075,0,.075,.15):
                f.box("Sole tread",(.245,.024,.023),(x,y,-.119),"rubber",.005)
        f.tube("Sole hinge",(x,.145,.068),(sign*.555,.145,.068),.051,"steel")
        x=sign*.565
        f.bar("Shin outrigger",(x,.13,.08),(x,.125,.735),.156,.184,"liner")
        f.box("Motor cover",(.182,.21,.33),(x,.10,.63),"pale",.036)
        f.box("Black access hatch",(.112,.014,.207),(x,-.011,.641),"rubber",.019)
        f.box("Hatch pull",(.05,.02,.013),(x,-.024,.69),"steel",.003)
        f.box("Shin outer sleeve",(.176,.195,.35),(x,.09,.31),"dark",.034)
        f.box("Shin service door",(.146,.020,.242),(x,-.014,.33),"liner",.012)
        f.serial("0%d" % (1 if sign<0 else 2),(x,-.026,.385),.054)
        for cy in (-.056,.056):
            f.tube("Counterbore fastener",(x+cy,-.023,.223),(x+cy,-.030,.223),.010,"steel",10)
        f.bar("Tendon guide",(x+sign*.08,.023,.13),(x+sign*.08,.023,.47),.037,.044,"pale")
        f.tube("Piston cylinder",(x,.17,.46),(x,.18,.75),.057,"dark")
        f.tube("Exposed piston",(x,.18,.72),(sign*.497,.21,1.018),.030,"steel")
        f.tube("Guard rail",(x+sign*.085,.15,.68),(sign*.532,.215,.976),.018,"liner")
        f.pivot("Stirrup cam",(x,.09,.11),.109,.183)
        f.bar("Ankle latch",(x,.06,.09),(x+sign*.142,-.115,.095),.07,.082,"pale")
        f.pivot("Ankle latch rivet",(x+sign*.134,-.115,.095),.048,.056)
        f.box("Heel retainer",(.247,.06,.083),(sign*.184,.171,.07),"dark")
        first=len(f.parts)
        side_housing(f,sign)
        if variant==0:
            drive_nose(f,sign)
        if variant==1:
            # The following sled carries a shorter shin case: the leading corner
            # enters below the red thigh band in the 2474 side profile.
            bpy.context.view_layer.update()
            narrow=Matrix.Translation((0,-.012,-.045))@Matrix.Diagonal(Vector((1,.54,.49,1)))
            for o in f.parts[first:]:
                o.matrix_world=narrow@o.matrix_world
    return f.finish(name+" | sled and shin motors")


def side_housing(f,sign):
    """Extruded stepped fairing behind the leg actuator. YZ is the service face."""
    perimeter=[(-.20,1.105),(-.15,1.155),(.60,1.155),(.67,1.095),(.67,.09),
               (.612,.025),(.07,.025),(.012,.077),(.012,.612),(-.025,.660),
               (-.170,.712),(-.20,.752)]
    def plate(name,outline,x_inner,x_outer,mat):
        verts=[(sign*x,y,z) for x in (x_inner,x_outer) for y,z in outline]
        count=len(outline)
        faces=[tuple(range(count-1,-1,-1)),tuple(range(count,count*2))]
        faces += [(j,(j+1)%count,(j+1)%count+count,j+count) for j in range(count)]
        # The outline runs clockwise when seen from +X.
        if sign>0:
            faces=[tuple(reversed(face)) for face in faces]
        me=bpy.data.meshes.new(name)
        me.from_pydata(verts,[],faces)
        me.update()
        obj=bpy.data.objects.new(name,me)
        bpy.context.scene.collection.objects.link(obj)
        me.materials.append(f.material[mat])
        f.parts.append(obj)

    plate("Drive case / dark backing",perimeter,.502,.620,"dark")
    plate("Drive case / ceramic side",perimeter,.62,.659,"pale")
    upper=[(-.163,1.082),(-.134,1.118),(.576,1.118),(.626,1.072),
           (.626,.815),(.586,.776),(-.120,.776),(-.163,.808)]
    plate("Service panel / gasket",upper,.660,.666,"liner")
    inner=[(y*.980+.004,z*.944+.053) for y,z in upper]
    plate("Service panel / cover",inner,.666,.674,"pale")
    outer=sign*.678
    for y,z,w in ((-.094,1.064,.067),(.23,1.064,.125),(.531,1.064,.059),
                  (.109,.655,.088),(.505,.66,.097),(.457,.144,.13)):
        f.box("Service panel / slot",(.012,w,.023),(outer,y,z),"dark",.004)
    for yy in (.092,.535):
        f.box("Service panel / grab socket",(.018,.121,.064),(outer,yy,.429),"liner",.009)
        f.box("Service panel / recessed pull",(.020,.083,.023),(outer+sign*.009,yy,.437),"steel",.004)
    for yy in (.067,.608):
        for zz in (.096,.690,.875):
            f.tube("Service panel / screw",(outer,yy,zz),(outer+sign*.008,yy,zz),.012,"dark",10)
    for code,z,h in (("UEG",.335,.121),("EVA  /  04-12",.249,.028)):
        f.parts.append(sr.geo.label(code,h,(outer+sign*.009,.338,z),rot=(90,0,90*sign),
                                    mat=f.material["dark"],extrude=.0003))


def shoulders(name,mats,variant):
    f=Frame(mats)
    f.box("Rear saddle beam",(.84,.19,.175),(0,.30,1.23))
    f.box("Upper yoke bridge",(.93,.245,.17),(0,.22,1.985),"dark",.054)
    f.box("Yoke cap",(.68,.20,.074),(0,.222,2.083),"pale",.027)
    f.box("Yoke face insert",(.57,.025,.077),(0,.081,1.992),"liner",.012)
    for notch in range(7):
        f.box("Bridge vent",(.045,.014,.043),((notch-3)*.073,.065,1.990),"rubber",.006)
    for sign in (-1,1):
        x=sign*.495
        f.box("Top shoulder drive",(.27,.41,.20),(x,.146,1.903),"pale",.047)
        f.box("Shoulder face socket",(.17,.028,.108),(x,-.063,1.908),"dark",.014)
        f.box("Shoulder locking stud",(.055,.033,.06),(x,-.082,1.907),"liner",.008)
        for j in range(4):
            f.box("Drive cooling fins",(.039,.19,.115),(x+sign*.095,.26-j*.058,1.90),"liner",.01)
        f.bar("Yoke cheek",(sign*.45,.24,2.015),(sign*.62,.11,1.809),.17,.15,"dark",.032)
        f.bar("Vertical pack mount",(sign*.425,.27,1.85),(sign*.49,.26,1.04),.113,.119,"liner")
        f.bar("Hip yoke",(sign*.50,.22,1.0),(sign*.36,-.107,.99),.097,.117,"dark")
        f.pivot("Waist drive",(sign*.50,.20,1.02),.083,.112)
        f.bar("Chest control link",(sign*.49,.18,1.03),(sign*.28,-.225,1.318),.101,.09,"dark")
        f.bar("Control polished face",(sign*.46,.115,1.063),(sign*.287,-.233,1.298),.052,.094,"pale",.008)
        f.tube("Joystick",(sign*.235,-.252,1.298),(sign*.234,-.258,1.398),.019,"rubber")
        f.pivot("Shoulder axle",(sign*.58,.10,1.748),.148,.17)
        if variant==0:
            f.bar("Canopy cheek",(sign*.523,.17,1.990),(sign*.485,-.235,2.078),
                  .152,.145,"liner",.025)
            f.bar("Forward shoulder fairing",(sign*.52,.065,2.007),(sign*.48,-.187,2.06),
                  .166,.165,"pale",.025)
            f.box("Forward housing plate",(.150,.072,.127),(sign*.484,-.226,2.06),"pale",.018)
            f.box("Forward housing socket",(.066,.020,.065),(sign*.484,-.268,2.06),"dark",.007)
            f.bar("Canopy forward fold",(sign*.488,-.228,2.059),(sign*.335,-.277,2.154),
                  .097,.106,"liner",.015)
    if variant==0:
        f.box("Canopy brow",(.734,.109,.095),(0,-.269,2.145),"dark",.014)
        f.box("Canopy brow / upper rail",(.603,.077,.028),(0,-.269,2.200),"liner",.008)
    return f.finish(name+" | shoulder yoke and controls")


def insulated(f,a,b,r):
    a,b=Vector(a),Vector(b)
    d=b-a
    f.tube("Insulation bladder",a,b,r,"white",28)
    # Compressed bellows make discrete edge highlights along the blanket contour.
    for i in range(15):
        t=(i+1)/16
        p=a+d*t
        f.tube("Blanket lap",p-d*.012,p+d*.012,r*(1.042+.035*math.sin(i*1.54)),"pale",28)
    for t in (.01,.96):
        f.tube("Insulation cuff",a+d*t,a+d*(t+.034),r*1.09,"liner",24)


def manipulators(name,mats,variant):
    f=Frame(mats)
    for sign in (-1,1):
        if sign>0 and variant==0:
            continue  # The near rig's releasing claw has its own animated assembly.
        shoulder=Vector((sign*.585,.075,1.76))
        elbow=Vector((sign*(.87 if sign<0 else .74),-.32,1.88 if sign<0 else 1.58))
        reach=Vector((sign*1.10,-1.49+.09*variant,1.56+.045*variant)) if sign<0 else Vector((.54,-.49,1.27))
        if sign<0 and variant==0:
            # At the first close pass the blanket crosses the frame sideways.
            elbow=Vector((-.91,-.045,2.02))
            reach=Vector((-1.32,.095,1.56))
        elif sign<0 and variant==1:
            elbow=Vector((-.776,.15,1.702))
            reach=Vector((-.923,-.444,1.007))
        f.bar("Forked upper link",shoulder,elbow,.167,.179,"liner",.039)
        for offset in (-.077,.077):
            a=shoulder+Vector((offset,0,.037))
            b=elbow+Vector((offset,0,.037))
            f.bar("Fork cheek",a,b,.041,.143,"pale",.015)
        f.pivot("Service arm elbow",elbow,.134,.187)
        span=reach-elbow
        if sign<0:
            insulated(f,elbow+.105*span,elbow+.88*span,.124)
        else:
            f.bar("Short wrist link",elbow,reach,.121,.129,"pale")
        f.tube("Axial piston",elbow+.015*span,elbow+.99*span,.077,"liner",20)
        off=Vector((.02,0,-.145))
        f.tube("Actuator barrel",elbow+off,elbow+span*.53+off,.032,"dark")
        f.tube("Hydraulic piston",elbow+span*.53+off,reach+off,.017,"steel")
        f.pivot("Manipulator head",reach,.122 if sign<0 else .084,.179)
        tip=span.normalized()*.146
        if sign<0 and variant==1:
            tip=(Vector((-.577,-.730,.582))-reach)/2.07
        f.bar("Gripper jaw base",reach,reach+tip,.137,.123,"dark")
        for finger in (-1,1):
            root=reach+tip+Vector((finger*.05,0,0))
            fore=root+tip*.72+Vector((finger*.038,0,0))
            f.bar("Finger proximal",root,fore,.043,.063,"pale",.009)
            f.bar("Finger distal",fore,fore+tip*.36+Vector((-finger*.038,0,0)),.040,.047,"dark",.007)
    return f.finish(name+" | bilateral manipulators")


def crew(name,foot,up,front,height,variant=0):
    """Create a posed operator and three editable equipment meshes in solved space."""
    z=Vector(up).normalized()
    y=-Vector(front)
    y=(y-z*y.dot(z)).normalized()
    if y.length < .99 or height <= 0:
        raise ValueError("Crew orientation needs independent up and front vectors and positive height")
    x=y.cross(z)
    basis=Matrix((x,y,z)).transposed().to_4x4()
    place=Matrix.Translation(Vector(foot)) @ basis @ Matrix.Scale(height/REST_HEIGHT,4)
    mats=palette()
    objects=[suited_operator(name,variant),carriage(name,mats,variant),shoulders(name,mats,variant),manipulators(name,mats,variant)]
    bpy.context.view_layer.update()
    for obj in objects:
        obj.matrix_world=place@obj.matrix_world
    bpy.context.view_layer.update()
    return objects
