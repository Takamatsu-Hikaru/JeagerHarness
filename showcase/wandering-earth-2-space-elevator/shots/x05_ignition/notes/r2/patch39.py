p = 'shots/x05_ignition/build.py'
s = open(p, encoding='utf-8').read()


def rep(a, b, n=1):
    global s
    if a not in s:
        print('MISS:', a[:110])
        return
    s = s.replace(a, b, n)


# ---------- strip the cloud cards back to the teal sky only ----------
start = s.index('def build_cloud_cards():')
end = s.index('# ---------------------------------------------------------------------------------------------\n# smoke / haze volumes')
new_block = '''def build_cloud_cards():
    cards = []

    def c(name, rect, depth, rgb, alpha, scale=2.0, seed=0.0, soft=(0.6, 0.55), warp=0.6,
          warm=None):
        cards.append(cloud_card(name, rect, depth, rgb, alpha, scale, seed, soft, warp, warm))
    # clear teal sky patch in the upper right (the grade warms the backdrop)
    c("cl_sky_teal", (0.70 * W, -0.06 * H, 1.02 * W, 0.31 * H), 40.0,
      (0.15, 0.35, 0.30), 0.60, 3.4, 0.5, (0.46, 0.42), warp=0.5)
    return cards


'''
s = s[:start] + new_block + s[end:]

# ---------- bells: cream lip (not white), smaller throat ----------
rep('    me.materials.append(M["rim2"])', '    me.materials.append(M["rim"])')
rep('    objs.append(_disc_at(f"noz_throat_{nm}", R * 0.70, M0 - axis * 0.070, axis,\n                         M["throat_grad"], 48))',
    '    objs.append(_disc_at(f"noz_throat_{nm}", R * 0.60, M0 - axis * 0.070, axis,\n                         M["throat_grad"], 48))')
rep('    objs.append(curve_tube(f"noz_lipwave_{nm}", pts, R * 0.060, M["rim"], cyclic=True, res=4))',
    '    objs.append(curve_tube(f"noz_lipwave_{nm}", pts, R * 0.050, M["rim"], cyclic=True, res=4))')
# less bloom
rep('GLOW = 1.05', 'GLOW = 0.85')

# ---------- smoke volumes take over the atmosphere again ----------
rep('''    # a few real puffs give depth in front of the cards
    vol("smoke_right_puff", (0.92, 0.50), 18.0, (7.5, 5.5, 5), 0.17, (0.66, 0.64, 0.60),
        ns=1.25, ms=0.06, seed=11, drift=(0.9, 0.0, 0.25))
    vol("smoke_right_lowpuff", (0.88, 0.80), 12.0, (7, 5, 4.5), 0.22, (0.46, 0.41, 0.35),
        ns=1.40, ms=0.0, seed=22, drift=(1.0, 0.0, 0.30))
    vol("smoke_left_puff", (0.10, 0.68), 12.0, (6, 4.5, 5), 0.17, (0.32, 0.30, 0.27),
        ns=1.35, ms=0.0, seed=31, drift=(1.0, 0.0, 0.2))
    vol("smoke_fire_puff", (0.52, 0.85), 10.0, (4.5, 3.2, 2.6), 0.03, (1.0, 0.52, 0.24),
        ns=1.3, ms=0.0, seed=34, drift=(0.5, 0.0, 0.3))''',
'''    # billowing banks: right pale, right lower warm, left grey, warm fire base
    vol("smoke_right_mid", (0.92, 0.38), 22.0, (8.5, 6, 5.5), 0.20, (0.66, 0.65, 0.62),
        ns=1.2, ms=0.10, seed=11, drift=(0.8, 0.0, 0.25))
    vol("smoke_right_mid2", (0.80, 0.52), 16.0, (6, 4.5, 4), 0.16, (0.60, 0.58, 0.54),
        ns=1.35, ms=0.06, seed=12, drift=(0.7, 0.1, 0.2))
    vol("smoke_right_low", (0.90, 0.72), 13.0, (7, 5, 4.5), 0.26, (0.50, 0.45, 0.39),
        ns=1.35, ms=0.0, seed=22, drift=(1.0, 0.0, 0.30))
    vol("smoke_right_low2", (0.76, 0.86), 10.0, (6, 4.5, 4), 0.24, (0.42, 0.37, 0.31),
        ns=1.45, ms=0.0, seed=23, drift=(1.0, 0.0, 0.3))
    vol("smoke_left_mid", (0.08, 0.52), 13.0, (6.5, 4.5, 5), 0.18, (0.38, 0.36, 0.32),
        ns=1.3, ms=0.02, seed=31, drift=(1.0, 0.0, 0.2))
    vol("smoke_left_low", (0.06, 0.82), 9.5, (6, 4, 4), 0.22, (0.34, 0.32, 0.29),
        ns=1.4, ms=0.0, seed=32, drift=(1.1, 0.0, 0.25))
    vol("smoke_fire_puff", (0.52, 0.85), 10.0, (4.5, 3.2, 2.6), 0.04, (1.0, 0.52, 0.24),
        ns=1.3, ms=0.0, seed=34, drift=(0.5, 0.0, 0.3))''')

# ---------- wall edge wider/cream, fins darker ----------
rep('''    objs.append(screen_bar("left_wall_edge", (0.226, 0.282, 11.30), (0.252, 1.02, 4.98),
                           16.0, 0.30, M["rim2"]))''',
'''    objs.append(screen_bar("left_wall_edge", (0.224, 0.282, 11.30), (0.250, 1.02, 4.98),
                           21.0, 0.30, M["rim2"]))''')
rep('        objs.append(screen_bar(f"pod_fin_{i}", p0, p1, 2.6, 0.04, M["metal"]))',
    '        objs.append(screen_bar(f"pod_fin_{i}", p0, p1, 2.2, 0.04, M["soot"]))')

open(p, 'w', encoding='utf-8').write(s)
print('done')
