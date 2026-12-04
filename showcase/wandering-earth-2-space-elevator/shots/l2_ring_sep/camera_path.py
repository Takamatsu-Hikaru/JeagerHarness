"""Smooth the merged SfM trajectory in translation, quaternion and viewing ray."""
import math

import numpy as np
from mathutils import Euler, Quaternion, Vector


def smooth(keys, targets):
    # Each solve follows a different subject. During the sharper orbits the
    # translation and orientation errors cancel when projected onto that subject.
    # Smooth its local viewing ray as well, preserving this correlation.
    frames = np.array([key["f"] for key in keys])
    positions = np.array([key["loc"] for key in keys])
    attitudes = np.array([Euler(tuple(map(math.radians, key["rot"]))).to_quaternion() for key in keys])
    for i in range(1, len(keys)):
        if attitudes[i] @ attitudes[i-1] < 0:
            attitudes[i] *= -1
    rays = np.array([[Quaternion(q).inverted() @ (Vector(target) - Vector(p)).normalized()
                      for p, q in zip(positions, attitudes)] for target in targets])
    result = []
    for i, frame in enumerate(frames):
        # The end views are shared with the adjacent shots.
        sigma = 1.7 + sum(amplitude * math.exp(-.5*((frame-centre)/width)**2)
                          for centre, width, amplitude in [(1836, 7, 1.5), (1869, 6, 2.4), (1924, 5, 1.3)])
        sigma = min(sigma, (i+.01)/2, (len(keys)-i-.99)/2)
        weights = np.exp(-.5*((frames-frame)/sigma)**2)
        weights /= weights.sum()
        position = Vector(weights @ positions)
        orientation = Quaternion(weights @ attitudes).normalized()
        # Cross-dissolve the measurement reference over the model transitions.
        car_weight = np.clip((1848-frame)/18, 0, 1)
        far_weight = np.clip((frame-1917)/12, 0, 1)
        blend = (car_weight, 1-car_weight-far_weight, far_weight)
        corrections = np.zeros(3)
        for w, target, local in zip(blend, targets, rays):
            if w <= 0:
                continue
            direction = orientation @ Vector(weights @ local).normalized()
            correction = direction.rotation_difference((Vector(target)-position).normalized())
            corrections += w*np.array(correction.to_exponential_map())
        orient = Quaternion(Vector(corrections)) @ orientation
        result.append(dict(keys[i], loc=list(position), rot=list(map(math.degrees, orient.to_euler()))))
    return result
