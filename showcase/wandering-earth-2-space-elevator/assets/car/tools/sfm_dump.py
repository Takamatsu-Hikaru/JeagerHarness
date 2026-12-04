"""Dump the hull SfM model (docs/research/r01_exp/sfm/1595/models/0) to an npz for car alignment."""
import numpy as np, pycolmap as pc, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
M = pc.Reconstruction(ROOT/"docs/research/r01_exp/sfm/1595/models/0")
out = Path(__file__).resolve().parents[1]/"sfm"; out.mkdir(exist_ok=True)
ids = sorted(M.points3D.keys())
xyz = np.array([M.points3D[i].xyz for i in ids]); rgb = np.array([M.points3D[i].color for i in ids])
idx = {pid: k for k, pid in enumerate(ids)}
cams = {}
obs = []
for im in M.images.values():
    f = int(Path(im.name).stem)
    T = im.cam_from_world() if callable(im.cam_from_world) else im.cam_from_world
    R = T.rotation.matrix(); t = T.translation
    cam = M.cameras[im.camera_id]
    cams[f] = (R, t, cam.params.copy(), cam.model.name)
    for p in im.points2D:
        if p.has_point3D():
            obs.append([f, idx[p.point3D_id], p.xy[0], p.xy[1]])
fr = sorted(cams)
np.savez_compressed(out/"hull_sfm.npz", xyz=xyz, rgb=rgb, obs=np.array(obs),
    frames=np.array(fr), R=np.array([cams[f][0] for f in fr]), t=np.array([cams[f][1] for f in fr]),
    params=np.array([cams[f][2] for f in fr]))
print(len(ids), "points", len(obs), "obs", fr[:3], cams[fr[0]][3], cams[fr[0]][2])
c = np.array([-cams[f][0].T @ cams[f][1] for f in fr])
print("cam centres range", c.min(0), c.max(0)); print("points pct", np.percentile(xyz, [2, 50, 98], axis=0))
