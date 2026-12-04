p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()
orig = s

def rep(a, b):
    global s
    if a not in s:
        print('MISS:', a.splitlines()[0][:90])
        return
    s = s.replace(a, b, 1)

# ---- remove the milky foreground veils ----
rep('''    vol("smoke_front_1", (0.40, 0.52), 6.2, (4, 3, 4), 0.025, (1.0, 0.72, 0.52),
        ns=1.1, ms=0.35, seed=17)
    vol("smoke_front_2", (0.55, 0.75), 6.8, (5, 3, 3), 0.030, (1.0, 0.66, 0.44),
        ns=1.2, ms=0.30, seed=18)
''', '')
rep('''    cards.append(glow_card("halo_front", [(0.24 * W, 0.40 * H), (0.66 * W, 0.40 * H),
                                          (0.70 * W, 1.06 * H), (0.20 * W, 1.06 * H)],
                           5.2, (1.0, 0.55, 0.28), 0.03, y_soft=0.95, seed=4.0))
''', '')

# ---- darker shadow smoke (no self-emission, denser) ----
rep('vol("smoke_left_mid", (0.14, 0.52), 12.0, (6, 4, 4.5), 0.18, (0.55, 0.40, 0.30),\n        ns=1.15, seed=15)',
    'vol("smoke_left_mid", (0.14, 0.52), 12.0, (6, 4, 4.5), 0.22, (0.42, 0.30, 0.22),\n        ns=1.25, ms=0.0, seed=15)')
rep('vol("smoke_left_low", (0.10, 0.82), 8.0, (7, 5, 4.5), 0.34, (0.30, 0.20, 0.14),\n        ns=1.25, seed=16)',
    'vol("smoke_left_low", (0.10, 0.82), 8.0, (7, 5, 4.5), 0.45, (0.24, 0.16, 0.11),\n        ns=1.3, ms=0.0, seed=16)')
rep('vol("smoke_bottom_left", (0.16, 0.95), 5.2, (7, 5, 4), 0.28, (0.26, 0.18, 0.12),\n        ns=1.3, seed=19)',
    'vol("smoke_bottom_left", (0.16, 0.95), 5.2, (7, 5, 4), 0.5, (0.20, 0.14, 0.09),\n        ns=1.35, ms=0.0, seed=19)')
rep('vol("smoke_right_low", (0.90, 0.70), 11.5, (6, 4, 4), 0.28, (0.55, 0.50, 0.45),\n        ns=1.4, ms=0.30, seed=13)',
    'vol("smoke_right_low", (0.90, 0.70), 11.5, (6, 4, 4), 0.38, (0.42, 0.38, 0.34),\n        ns=1.45, ms=0.0, seed=13)')

# ---- hotter nozzle mouths ----
rep('disc2 = _disc_at(f"noz_glow_{nm}", R * 0.55, M0 - axis * 0.03, axis, glow_mat)',
    'disc2 = _disc_at(f"noz_glow_{nm}", R * 0.66, M0 - axis * 0.03, axis, glow_mat)')
rep('disc3 = _disc_at(f"noz_core_{nm}", R * 0.30, M0 - axis * 0.035, axis, M["hot2"])',
    'disc3 = _disc_at(f"noz_core_{nm}", R * 0.36, M0 - axis * 0.035, axis, M["hot2"])')
rep('M["hot"] = sr.mat.emit("x05_nozzle_hot", (1.0, 0.66, 0.42), 6.0)',
    'M["hot"] = sr.mat.emit("x05_nozzle_hot", (1.0, 0.62, 0.38), 10.0)')
rep('M["hot2"] = sr.mat.emit("x05_nozzle_white", (1.0, 0.82, 0.66), 12.0)',
    'M["hot2"] = sr.mat.emit("x05_nozzle_white", (1.0, 0.80, 0.62), 18.0)')

# ---- rim/strut brighter cream ----
rep('M["rim2"] = sr.mat.paint("x05_rim_cream2", (0.50, 0.47, 0.42), rough=0.40, wear=0.3)',
    'M["rim2"] = sr.mat.paint("x05_rim_cream2", (0.58, 0.55, 0.49), rough=0.40, wear=0.3)')

# ---- extra light on the rim/strut and wall edge ----
rep('''    # warm light on the left machine / wall so it reads orange-lit like the reference''',
'''    # small warm light on the rim loop and the diagonal strut
    L = sr.light.point("rim_light", world((0.47, 0.33, 11.3)), 1500.0,
                       (1.0, 0.70, 0.50), radius=1.6)
    L.data.use_shadow = False
    lights.append(L)
    # warm light on the left machine / wall so it reads orange-lit like the reference''')

# ---- slightly stronger vignette to darken corners ----
rep('VIGNETTE = 0.22', 'VIGNETTE = 0.28')

open(p, 'w', encoding='utf-8').write(s)
print('patched13, changed:', s != orig)
