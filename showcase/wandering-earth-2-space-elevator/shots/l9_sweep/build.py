import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
from pathlib import Path
import bpy
from shots.l9_sweep.optics import window_flare
from shots.l9_sweep.foreground import build_dock, build_cabin
from shots.l9_sweep.camera import make_camera, add_anchors
from shots.l9_sweep.hub import build_hub_services
from shots.l10_ark_reveal import build as reveal
from shots.l10_ark_reveal import earth
from assets.ark_disc.guide import annulus, at, SPINES

HERE = Path(__file__).resolve().parent
BANDS = [(68,81),(185,215),(268,285),(326,476),(495,577),(639,735),(774,795),(970,1000)]


def layout():
    hull = sr.mat.paint("layout_ivory", (.58,.60,.56))
    foil = sr.mat.paint("layout_amber", (.35,.17,.05))
    for idx,(inner,outer) in enumerate(BANDS):
        annulus(f"band_{idx}",inner,outer,-8,16,0,360,foil if idx in (3,5) else hull,120)
    for deg in SPINES:
        sr.geo.box(f"bridge_{deg}", (710,60,45), at(450,deg,25),rot=(0,0,deg),mat=hull)


def background(scene, cam):
    # The sub-metre near plane loses the distant side of the station in
    # EEVEE's frustum at the solved Earth range. The nearest dock is much farther.
    cam.data.clip_start, cam.data.clip_end = 10, earth.SKY_CLIP_END
    reference_cam = reveal.reveal_camera()
    reveal.upper_cables(reference_cam)
    scene.frame_end = 3321
    scene.frame_set(3321)
    scale = earth.CELESTIAL_DISTANCE*36/(1280*reference_cam.data.lens)
    anchor = earth.celestial_frame(scene,reference_cam)
    earth.add_earth(scene)
    earth.add_stars(scene,anchor,scale)
    bpy.data.objects.remove(reference_cam, do_unlink=True)
    scene.camera = cam
    scene.frame_end = 3089


def main():
    scene = sr.scene.reset("l9_sweep")
    cam = make_camera()
    if "--blockout" in sys.argv:
        layout()
    else:
        station = sr.asset.load("ark_disc")
        build_hub_services(station)
        build_dock()
        build_cabin(station)
        background(scene, cam)
    add_anchors()
    reveal.lighting(scene)
    if "--blockout" not in sys.argv:
        window_flare(scene, cam)
    scene.frame_set(scene.frame_start)
    sr.scene.save(HERE/"scene.blend")


if __name__ == "__main__":
    main()


