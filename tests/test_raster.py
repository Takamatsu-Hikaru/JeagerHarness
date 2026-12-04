import numpy as np
from PIL import Image
import pytest

from mechharness.raster import rasterize, rasterize_silhouette


def test_occlusion_is_independent_of_triangle_submission_order(tmp_path):
    # A small near triangle overlaps a large far one. Centroid sorting cannot
    # generally resolve such overlap; the center must always show the near face.
    triangles = np.array([[[-2,-2,0],[2,-2,0],[0,2,0]],
                          [[-.7,-.7,2],[.7,-.7,2],[0,.7,2]]], dtype=float)
    colors = [(0,0,1,1),(1,0,0,1)]
    a, b = tmp_path/'a.png', tmp_path/'b.png'
    rasterize(triangles, colors, [0,0,1], a, size=64, supersample=1)
    rasterize(triangles[::-1], colors[::-1], [0,0,1], b, size=64, supersample=1)
    first, second = np.array(Image.open(a)), np.array(Image.open(b))
    assert np.array_equal(first, second)
    assert tuple(first[32,32]) == (255,0,0)


def test_empty_background_and_supersampled_output(tmp_path):
    path = tmp_path/'edge.png'
    rasterize([[[-1,-1,0],[1,-1,0],[0,1,0]]], [(0,1,0,1)], [0,0,1], path, size=40)
    image = np.array(Image.open(path))
    assert image.shape == (40,40,3)
    assert tuple(image[0,0]) == (255,255,255)
    assert image[:,:,1].min() > 200


def test_fixed_frame_distinguishes_scale_that_auto_framing_hides(tmp_path):
    triangle = np.array([[[-4, -3, 0], [4, -3, 0], [0, 3, 0]]], dtype=float)
    fixed = {"center_mm": [0, 0, 0], "size_px": [96, 72], "mm_per_px": .25}
    colors = [(0, 0, 0, 1)]
    paths = [tmp_path / f"view-{i}.png" for i in range(4)]
    for i, frame in enumerate((None, fixed)):
        expected_dims = (72, 96, 3) if frame else (72, 72, 3)
        widths = []
        for j, scale in enumerate((1, 2)):
            out = paths[2 * i + j]
            framing = rasterize(triangle * scale, colors, (0, 0, 1), out, size=72, supersample=1,
                                frame=frame, up_world=(0, 1, 0))
            pixels = np.asarray(Image.open(out))
            assert pixels.shape == expected_dims
            widths.append(np.ptp(np.nonzero(pixels[:, :, 0] < 127)[1]) + 1)
        if frame is None:
            assert np.array_equal(Image.open(paths[0]), Image.open(paths[1]))
        else:
            assert widths[0] == 32
            assert widths[1] == 64
            assert framing["mode"] == "fixed"
            assert framing["basis_world"] == [[1, 0, 0], [0, 1, 0], [0, 0, 1]]


def test_fixed_frame_refuses_clipped_or_unoriented_geometry(tmp_path):
    triangle = [[[-7, -2, 0], [7, -2, 0], [0, 2, 0]]]
    frame = {"center_mm": [0, 0, 0], "size_px": [16, 16], "mm_per_px": .5}
    path = tmp_path / "clipped.png"
    with pytest.raises(ValueError, match="exceeds the declared fixed frame"):
        rasterize_silhouette(triangle, (0, 0, 1), path, frame=frame)
    assert not path.exists()
    with pytest.raises(ValueError, match="up_world must not be parallel"):
        rasterize_silhouette(triangle, (0, 0, 1), path, frame=frame, up_world=(0, 0, 1))
    with pytest.raises(ValueError, match="needs center_mm"):
        rasterize_silhouette(triangle, (0, 0, 1), path, frame={"mm_per_px": .5})
