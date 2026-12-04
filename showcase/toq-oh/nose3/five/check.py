"""Validate the released five-car world, with the complete arm meshes in each test."""
from pathlib import Path
import argparse
import hashlib
import itertools
import sys

import numpy as np
from scipy.spatial import ConvexHull

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'nose3/triple'))
import verify
from verify import motion

OUT=ROOT/'notes/five/checks'
SOURCES={'p':('g','scene_green_pink_C5'),'y':('b','scene_blue_yellow_B1')}


def sha(path):
    with path.open('rb') as fp:
        return hashlib.file_digest(fp,'sha256').hexdigest()


def arm_floor(parts,tracks,arm):
    matrices=[]
    geometry={}
    for group,pp in parts.items():
        if not group.startswith(arm+'_'):
            continue
        vertices=np.concatenate([p.v for p in pp])
        hull=vertices[ConvexHull(vertices).vertices]
        geometry[group]=hull
        mats=tracks[group]
        zz=mats[:,2,:3]
        matrices.append((hull@zz.T).min(axis=0)+mats[:,2,3])
    heights=np.stack(matrices).min(axis=0)
    def body_center(group):
        group=arm+'_'+group
        v=geometry[group]
        m=tracks[group][0]
        world=v@m[:3,:3].T+m[:3,3]
        return (world.max(0)+world.min(0))*.5
    vector=body_center('nose_car')-body_center('rear_car')
    length=np.linalg.norm(vector)
    return dict(min_z_mm=float(heights.min()),min_frame=int(heights.argmin()),start_z_mm=float(heights[0]),
                final_z_mm=float(heights[-1]),start_nose_minus_rear_mm=vector.tolist(),
                start_nose_unit=(vector/length).tolist(),start_pitch_deg=float(np.rad2deg(np.arcsin(vector[2]/length))),
                below_floor_frames=np.flatnonzero(heights<-.01).tolist())


def check_core(folder,spec):
    donor=verify.EXPORT/'scene_triple_RGB'
    core_spec=verify.read(donor/'scene.json')
    timeline=verify.read(ROOT/'notes/five/registration.json')['core_frames']
    old=motion.tracks(verify.read(donor/'animation.json'))
    new=motion.tracks(verify.read(folder/'animation.json'))
    def pieces(scene,base):
        return {p['name']:(p['material'],sha(base/p['mesh'])) for g in scene['parts']
                if g['id'].startswith(('g_','b_','r_')) for p in g['pieces']}
    one,two=pieces(spec,folder),pieces(core_spec,donor)
    changes=sorted(k for k in set(one)|set(two) if one.get(k)!=two.get(k))
    errors={k:float(np.abs(new[k]-arr[timeline]).max()) for k,arr in old.items() if not k.endswith('_arm_clip')}
    return dict(core_meshes=len(two),changed_meshes=changes,red_groups=sum(k.startswith('r_') for k in errors),
                motion_groups=len(errors),maximum_mapped_matrix_error=max(errors.values()),
                red_max_matrix_error=max(e for k,e in errors.items() if k.startswith('r_')),
                passed=not changes and max(errors.values())<1.e-8)


def interface(folder,spec,parts,track,arm):
    leg,name=SOURCES[arm]
    seed=verify.EXPORT/name
    donor=verify.read(seed/'scene.json')
    reference=motion.tracks(verify.read(seed/'animation.json'))
    upper=leg+'_upper';clip=leg+'_arm_clip';shoulder=arm+'_shoulder'
    ref_pose={k:np.linalg.inv(reference[upper])@m for k,m in reference.items()}
    mid=arm+'_mid_car';nose=arm+'_nose_car'
    wrist=np.linalg.inv(np.linalg.inv(reference[mid])@reference[nose])
    ref_pose[nose]=ref_pose[mid]@wrist
    actual={k:np.linalg.inv(track[upper])@m for k,m in track.items() if k.startswith(arm+'_') or k==clip}
    seat_errors={k:float(np.abs(m[-1]-ref_pose[k][149]).max()) for k,m in actual.items()}
    pair_frames=verify.read(ROOT/'notes/five/registration.json')['arms'][arm]['pair_frames']
    wrist_error=float(np.abs(np.linalg.inv(track[mid])@track[nose]-wrist[pair_frames]).max())
    names={p.name:p for items in parts.values() for p in items}
    def terminal_world_midpoint(part):
        center=names[arm+'_'+part].b.mean(axis=0)
        return track[nose][-1,:3,:3]@center+track[nose][-1,:3,3]
    underside=terminal_world_midpoint('nose_underframe__black')
    roof=terminal_world_midpoint('nose_upper__body')
    center_y=(track['b_upper'][-1,1,3]+track['g_upper'][-1,1,3])*.5
    inward_distance=abs(roof[1]-center_y)-abs(underside[1]-center_y)
    probe=names[arm+'_shoulder_casting__grey_joint'].shape.transform(actual[shoulder][-1,:3])
    tooth=names[leg+'_arm_clip__copper'].shape
    shut=tooth.transform(actual[clip][-1,:3]);open_tooth=tooth.transform(ref_pose[clip][180,:3])
    shell=names[leg+'_d__body'].shape
    select=lambda s:{p['name']:p for g in s['parts'] for p in g['pieces'] if g['id'].startswith(arm+'_') or p['name'] in (leg+'_arm_clip__copper',leg+'_d__body')}
    old=select(donor);new=select(spec)
    mismatches=sorted(set(old)^set(new))
    for key in sorted(set(old)&set(new)):
        if sha(seed/old[key]['mesh'])!=sha(folder/new[key]['mesh']):
            mismatches.append(key)
    axis=ref_pose[shoulder][282,:3,3]-ref_pose[shoulder][149,:3,3]
    axis/=np.linalg.norm(axis)
    rows=[]
    for distance in (0,.15,.35,.75,1.,1.5,2.5,4.,6.,8.):
        trial=probe.translate(axis*distance)
        rows.append([distance,max(0.,(trial^shut).volume()),max(0.,(trial^open_tooth).volume())])
    over=max(0.,(probe.translate(-axis*.35)^shell).volume())
    angle=lambda R:np.rad2deg(np.arccos(np.clip((np.trace(R,axis1=-2,axis2=-1)-1)/2,-1,1)))
    near=np.linalg.norm(actual[shoulder][:,:3,3]-actual[shoulder][-1,:3,3],axis=1)<30.15
    close=actual[clip][-1,:3,:3]
    real_angle=angle(actual[clip][:,:3,:3]@np.linalg.inv(close))
    peak=int(np.argmax(np.where(near,real_angle,0)))
    casting=names[arm+'_shoulder_casting__grey_joint'].shape
    moving=casting.transform(actual[shoulder][peak,:3])
    dynamic_tooth=tooth.transform(actual[clip][peak,:3])
    frozen_collision=max(0.,(moving^shut).volume())
    actual_collision=max(0.,(moving^dynamic_tooth).volume())
    locked=max(x[1] for x in rows);released=max(x[2] for x in rows)
    # Repeat the donor's withdrawal with this entire robot in its terminal posture.
    n=len(reference[upper])-149
    test={k:np.repeat(m[-1:,:,:],n,axis=0) for k,m in track.items()}
    test.update({k:track[upper][-1]@ref_pose[k][149:] for k in actual})
    exit_wrist_error=float(np.abs(np.linalg.inv(test[mid])@test[nose]-wrist[149:]).max())
    exit_scans={peer:verify.full_scan(parts,test,arm,peer) for peer in 'rgbyp' if peer!=arm}
    return dict(reference=name,seated_reference_frame=149,final_pose_errors=seat_errors,
                wrist_relative_inverse_error_all_frames=wrist_error,release_wrist_inverse_error=exit_wrist_error,
                inward_underframe_distance_relative_roof_mm=float(inward_distance),
                world_y_black_underframe=float(underside[1]),world_y_painted_upper=float(roof[1]),
                surface_files_checked=len(old),surface_hash_mismatches=mismatches,
                measured_clip_angle_deg_in_approach=float(real_angle[peak]),peak_frame=peak,
                peak_angle_frozen_tooth_mm3=frozen_collision,peak_angle_actual_tooth_mm3=actual_collision,
                clip_final_angle_relative_to_reference_closed_deg=float(angle(actual[clip][-1,:3,:3]@np.linalg.inv(ref_pose[clip][149,:3,:3]))),
                release_pose_reference_frame=180,pull_direction_in_upper=axis.tolist(),
                pull_probes_mm_locked_mm3_released_mm3=rows,locked_pull_peak_mm3=locked,
                released_pull_peak_mm3=released,hard_stop_0p35_mm3=over,release_all_vehicles=exit_scans,
                passed=(max(seat_errors.values())<1.e-5 and wrist_error<1.e-5 and exit_wrist_error<1.e-5
                        and inward_distance>1 and not mismatches and real_angle[peak]>1.
                        and frozen_collision>.1 and actual_collision<.002
                        and locked>.1 and released<.002 and over>.1 and not any(r['contacts'] for r in exit_scans.values())))


def validate(folder):
    spec=verify.read(folder/'scene.json')
    parts,track,head_signatures=verify.scene(folder)
    n=len(track['g_upper'])
    results=dict(scene_sha256=sha(folder/'scene.json'),animation_sha256=sha(folder/'animation.json'),
                 frames=n,groups=len(parts),source_nose_signatures=head_signatures,
                 intersections={},arm_floor={},shoulders={})
    results['core']=check_core(folder,spec)
    verify.write(OUT/'core_unchanged.json',results['core'])
    for arm in SOURCES:
        results['arm_floor'][arm]=arm_floor(parts,track,arm)
    verify.write(OUT/'floor.json',results['arm_floor'])
    for a,b in itertools.combinations('pyrgb',2):
        r=verify.full_scan(parts,track,a,b)
        results['intersections'][a+b]=r
        print(a+b,n,r['distinct_narrow_phase_tests'],len(r['contacts']),flush=True)
        verify.write(OUT/(a+b+'.json'),r)
    for arm in SOURCES:
        results['shoulders'][arm]=interface(folder,spec,parts,track,arm)
        verify.write(OUT/(arm+'_interface.json'),results['shoulders'][arm])
    results['passed']=(results['core']['passed'] and not any(r['contacts'] for r in results['intersections'].values())
                       and all(r['passed'] for r in results['shoulders'].values())
                       and all(not r['below_floor_frames'] for r in results['arm_floor'].values()))
    verify.write(OUT/'five_motion.json',results)
    print('five-motion',results['passed'],flush=True)
    if not results['passed']:
        raise SystemExit(1)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('scene',nargs='?',type=Path,default=verify.EXPORT/'scene_five_ToQOh')
    validate(cli.parse_args().scene)
