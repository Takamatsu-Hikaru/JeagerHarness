"""1280 x 564 reference-pixel geometry of the L5 camera (also works inside Blender).

Camera(0) uses cam_dense.json when available. Camera(1) and Camera(2) give the
independent later/earlier background reconstructions. Their world coordinates differ.
"""
from pathlib import Path
from functools import lru_cache
import json

import numpy as np

SHOT = Path(__file__).resolve().parents[1]
BLENDER_TO_CV = np.diag([1., -1., -1.])


def rotation(key):
    x, y, z = np.deg2rad(key["rot"])
    cx, cy, cz = np.cos([x, y, z])
    sx, sy, sz = np.sin([x, y, z])
    return np.array([[cz*cy, cz*sy*sx - sz*cx, cz*sy*cx + sz*sx],
                     [sz*cy, sz*sy*sx + cz*cx, sz*sy*cx - cz*sx],
                     [-sy, cy*sx, cy*cx]])


class Camera:
    def __init__(self, model=0, dense=True):
        path = SHOT / "sfm" / f"keys_{model}.json"
        if model == 0 and dense and (SHOT / "cam_dense.json").is_file():
            path = SHOT / "cam_dense.json"
        self.keys = {k["f"]: k for k in json.loads(path.read_text())}
        self.frames = np.array(sorted(self.keys))
        self.focal = self.keys[self.frames[0]]["lens"] * 1280 / 36
        self.K = np.array([[self.focal, 0, 640], [0, self.focal, 282], [0, 0, 1.]])

    @lru_cache(maxsize=1024)
    def pose(self, f):
        """Return camera centre and OpenCV camera-to-world rotation."""
        j = int(np.searchsorted(self.frames, f))
        if f in self.keys or j == 0 or j == len(self.frames):
            k = self.keys[self.frames[min(j, len(self.frames)-1)]]
            return np.array(k["loc"]), rotation(k) @ BLENDER_TO_CV
        a, b = self.frames[j-1:j+1]
        t = (f-a)/(b-a)
        k, l = self.keys[a], self.keys[b]
        R, S = rotation(k), rotation(l)
        D = R.T @ S
        angle = np.arccos(np.clip((np.trace(D)-1)/2, -1, 1))
        if angle > 1e-8:
            skew = (D - D.T) / (2*np.sin(angle))
            R = R @ (np.eye(3) + np.sin(t*angle)*skew + (1-np.cos(t*angle))*(skew@skew))
        return (1-t)*np.array(k["loc"]) + t*np.array(l["loc"]), R @ BLENDER_TO_CV

    def projection_matrix(self, f):
        C, Q = self.pose(f)
        return self.K @ np.column_stack([Q.T, -Q.T @ C])

    def project(self, f, xyz):
        """Return (x,y,depth) as a 3-vector, or Nx3 for an Nx3 input."""
        C, Q = self.pose(f)
        view = (np.asarray(xyz)-C) @ Q
        uv = self.focal*view[..., :2]/view[..., 2:3] + [640., 282.]
        return np.concatenate((uv, view[..., 2:3]), axis=-1)

    def unproject(self, f, xy, depth):
        C, Q = self.pose(f)
        return C + depth * (Q @ np.r_[(np.array(xy)-[640., 282.])/self.focal, 1.])

    def triangulate(self, observations):
        """Triangulate a named feature manually tracked in two or more frames."""
        if len(observations) < 2:
            raise ValueError("triangulate requires at least two image observations")
        rows = []
        for f, (x, y) in observations.items():
            P = self.projection_matrix(int(f))
            rows.extend([x*P[2]-P[0], y*P[2]-P[1]])
        homogeneous = np.linalg.svd(rows, full_matrices=False)[2][-1]
        return homogeneous[:3]/homogeneous[3]
