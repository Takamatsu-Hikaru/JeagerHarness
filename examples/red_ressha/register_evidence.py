"""Register the supplied photos through the same Runtime used by mechanical MCP."""
from pathlib import Path
import json,sys,hashlib,subprocess
from mechharness.runtime import Runtime

root=Path(sys.argv[1]);rt=Runtime(root)
manifest=json.loads((root/'references.json').read_text(encoding='utf-8'))
folder=Path('C:/Users/user/Documents/xwechat_files/wxid_td8eenqj23b632_2c64/temp/RWTemp/2026-11/b79b518847c80f4c0b861f2f5849abcb')
extra=[folder/n for n in ['f80e97e0f7a0bd796dd8c2422081c9b1.jpg','bd917684c37b464618cb924ab10ff61d.jpg','8fea945969844e0c5acc1969c5aa71d9.jpg']]
extra += [Path('D:/Temp')/('codex-clipboard-'+n+'.jpg') for n in ['6aceb6d0-cbb6-49a3-bbdf-6b7be8492254','021365c2-b87a-4155-859b-b7ce3b6c2626','ed215cd2-21d4-4638-b7dd-107eb1b89239']]
extra += [folder/'2fe74a976349b93e9ad2d40862ce04e2.jpg']
extra += [Path('D:/Temp')/('codex-clipboard-'+n+'.jpg') for n in [
    '0d4de12e-9def-4573-be8b-8c1262c45b44','4629f777-fc7d-4250-8c78-4e45da1bddb3',
    'c36fdcea-6a9d-463c-8b60-9654774501c3','8278a87a-162e-4cb0-86db-98f9cefca80d',
    '01b59be6-9bb4-42d4-aedb-4b02a58a5069','14bf0aa3-27ce-4be0-b3be-5c9c436dd751',
    '70820013-5994-4671-ab2c-8922eb21d060','505978ae-60f5-42d4-8666-fca10d51fdd6',
    'd3bbb275-7713-4c74-957d-96fc9b93d606','18bcebde-0bd0-4cef-b7c2-22a136484ea7']]
known={Path(r['image_path']).resolve() for r in manifest['references']}
for index,path in enumerate(extra,15):
    if path.resolve() in known:continue
    result=rt.reference('register',{'image_path':str(path)})
    if not result['ok']:raise RuntimeError(result)
    manifest['references'].append(dict(image_number=index,**result['result']))
video=Path('C:/Users/user/Documents/xwechat_files/wxid_td8eenqj23b632_2c64/msg/video/2026-11/f87d5b20c6d92a5cb930639c278ce2c2.mp4')
probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration:stream=width,height,r_frame_rate','-of','json',str(video)]))
manifest['video']={'path':str(video),'sha256':hashlib.sha256(video.read_bytes()).hexdigest(),'probe':probe}
front_video=video.with_name('c1bd94c623255c5d5ec7388a8c5b6815.mp4')
front_probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration:stream=width,height,r_frame_rate','-of','json',str(front_video)]))
manifest['front_video']={'path':str(front_video),'sha256':hashlib.sha256(front_video.read_bytes()).hexdigest(),'probe':front_probe,
    'purpose':'front locomotive shared support and pivot, additional reference; preserves head validation camera'}
(root/'references.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding='utf-8')
print(json.dumps({'registered_photos':len(manifest['references']),'video':probe}))
