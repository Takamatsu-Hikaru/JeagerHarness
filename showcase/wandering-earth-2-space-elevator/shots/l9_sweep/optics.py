import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr


def window_flare(scene, cam):
    # Focus on the station; the close passing cabin racks through deep defocus.
    cam.data.dof.use_dof=True
    cam.data.dof.focus_distance=1000
    for f,stop in [(2985,2.8),(2997,1.1),(2999,.085),(3001,.075),(3003,.11),
                   (3005,1.4),(3008,1.8),(3015,1.4),(3025,4),(3089,12)]:
        cam.data.dof.aperture_fstop=stop
        cam.data.dof.keyframe_insert('aperture_fstop',frame=f)
    scene.eevee.motion_blur_max=15
    scene.eevee.motion_blur_steps=4
    # The entry face is in a brighter part of the working yard. Hold the
    # reveal exposure as the elevated camera passes into its shadow.
    sun=scene.objects["look_sun"].data
    for f,energy,tint in [(2985,9.0,(.98,1,.88)),(3010,7.3,(.98,1,.89)),
                          (3060,7.8,(.97,1,.89)),(3089,5.7,(1,.975,.88))]:
        sun.energy=energy
        sun.color=tint
        sun.keyframe_insert("energy",frame=f)
        sun.keyframe_insert("color",frame=f)
    # Window bloom now comes from the lit world-space panes through the
    # shared glare compositor. Its source follows the projected cabin.
