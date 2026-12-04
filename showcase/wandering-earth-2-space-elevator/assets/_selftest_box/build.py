# Self-test asset for the sr framework: a small hull module with a label, truss mast and ring.
# bash tools/bl.sh assets/_selftest_box/build.py
import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr

ASSET = "_selftest_box"
sr.scene.reset()


def hull():
    return sr.geo.box("stb_hull", (6.0, 3.0, 2.4), bevel=0.08, mat=sr.mat.hull_white(wear=0.5, panel=0.9))


def marking():
    return sr.geo.label("SEV-02", 0.5, loc=(0, -1.501, 0.3), rot=(90, 0, 0), mat=sr.mat.paint("stb_red", (0.6, 0.05, 0.03)))


def window():
    return sr.geo.box("stb_window", (1.6, 0.05, 0.5), loc=(-1.8, -1.5, 0.6), mat=sr.mat.glass_dark())


def mast():
    return sr.geo.truss("stb_mast", (2.5, 0, 1.2), (2.5, 0, 6.0), 0.6, 6, mat=sr.mat.metal_bright())


def collar():
    return sr.geo.ring("stb_collar", 1.3, 0.12, loc=(0, 0, 1.3), mat=sr.mat.metal_dark())


parts = [hull(), marking(), window(), mast(), collar()]
coll = sr.geo.collection(ASSET, parts)
sr.asset.save(coll, ASSET)
