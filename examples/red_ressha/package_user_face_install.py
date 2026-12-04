"""Package reviewed installed assets and refresh the existing checkpoint board."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import sys
import zipfile

REPO=Path(__file__).resolve().parents[2]
OUT=REPO/'workspaces/red-ressha-final-20261106'
FEEDBACK=Path('D:/cadjeagerbench-runtime/workspaces/default/.mechanical/visual/feedback-65992d0a67b5414c954bb1792d9ed7ed/session.json')
TRIAL=Path('D:/cadjeagerbench-runtime/workspaces/default/.mechanical/visual/feedback-5c5d648f3cdd439b918cc22ee779f1be')

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def write(path,data):path.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')

def main():
    session=json.loads(FEEDBACK.read_text(encoding='utf-8'))
    assert session['revision']==2 and session['last_review']['decision']=='accept'
    assert sha(OUT/'head-installed.blend')==session['current']['sha256']
    for source,dest in [('reference-before-candidate.png','reference-before-after.png'),
                        ('after/clay_reference.png','head-clay-front.png'),
                        ('after/oblique_clay.png','head-clay-oblique.png')]:
        shutil.copyfile(TRIAL/source,OUT/dest)
    review={
      'date':'2026-11-06','decision':'accept requested component integration',
      'head':{'path':str(OUT/'head-installed.blend'),'sha256':sha(OUT/'head-installed.blend')},
      'train':{'path':str(OUT/'red-ressha-final.blend'),'sha256':sha(OUT/'red-ressha-final.blend')},
      'user_face':'Eight objects from the user-supplied face-assembly-no-helmet.blend; previous face replaced.',
      'helmet':'Accepted helmet-final-20261105 retained, including continuous red/silver lower covers and doors.',
      'checks':['8 imported meshes unchanged; zero evaluated displacement in head coordinates',
                '50 non-target head/scene objects unchanged, independently audited by feedback tool',
                'Silver/blue front seam 175 samples: zero separation',
                'Eye/face support passes; minimum eye/lens projected gap 0.9158 authoring mm',
                'Face and both eyes versus lens: zero surface crossing pairs',
                '81 door poses across 0–100 degrees: no incoming component/door surface crossings',
                '200 original joint poses retained exactly; maximum world-matrix delta zero',
                '1433 non-head train objects unchanged; original head mounting scale 0.82 retained',
                'Saved head and train reopened for actual renders'],
      'visual_review':'Original/before/after, lens-hidden front/oblique clay, installed head closeup and poses1/153/174/190/200 inspected. Components fit without new visible seam breaks. Source face shape retained.',
      'independent_review':'final_install_review: ACCEPT head assembly; confirmed source parts and visual fit.',
      'diagnostic_retained':'Strict 0.001mm symmetry diagnostic fails at max0.05772mm in the supplied sculpt. Preserved as source geometry; no unauthorized symmetry editing.',
      'coverage':'Component installation and sampled head/door fit. No claim of improved likeness/IoU or continuous whole-train collision validation.',
      'feedback_session':str(FEEDBACK),'feedback_trial':'5d4707a1e72a','feedback_revision':2,
    }
    write(OUT/'acceptance.json',review)
    (OUT/'README.txt').write_text('''红色烈车 · 最终装配版（2026-11-06）

head-installed.blend：你的新版脸部组件 + 已认可的头盔和门片。
red-ressha-final.blend：已接回整车，保留原有翻折关节及动画。
打开整车后停在第200帧（展开）；第1帧为直车收纳，时间轴1–200保留变形。

你的脸、眼睛、镜片、眉梁、蓝下巴和两枚固定片原样导入。
旧面雕已从新成品中替换，源文件作为历史备份保留。
头盔、材质分区、门片及黑色转轴保持认可版本。

head-front.png / head-oblique.png：头部成品预览。
installed-head-closeup.png / installed-on-train.png：装车近景与全景。
head-pose-*.png：收纳及展开中间状态静态检查图，没有制作视频。
reference-before-after.png、head-clay-*.png：固定相机原图对照及灰模。

checks与acceptance记录：源网格保持、接缝、眼镜间隙、81个门片姿态、200帧关节变换。
用户源雕刻的极小不对称保留；不以自动对称检查改动认可造型。
本次完成组件装配，不把离散检查表述为整车连续碰撞验证。
''',encoding='utf-8')
    checkpoint=REPO/'examples/red_ressha/head_checkpoints.json'
    data=json.loads(checkpoint.read_text(encoding='utf-8'))
    data['scope']='本轮收口完成：用用户单独认可的新脸部组件替换旧面雕，保留认可头盔，接回整车；无进一步五官雕刻、无视频。'
    data['current_candidate']={**review['head'],'status':'accepted user face + reviewed helmet assembly'}
    data['progress_snapshot']={
        'date':'2026-11-06','summary':'装配完成。用户提供的8件脸部组件原位替换，认可头盔和门片保留；已接回整车，完成81个门片姿态及200帧原关节变换核对。',
        'feedback_revision':2,'feedback_current':session['current']['path'],
        'feedback_note':'新装配反馈会话已接受，无待审候选。严格对称阈值失败为源雕刻特征，原样保留。',
        'candidates':[{'title':'最终头雕 · 用户脸 + 认可头盔','path':review['head']['path'],'image':str(OUT/'head-front.png'),'note':'脸部网格和材质原样导入；头盔不再改造型。'},
                      {'title':'接回整车 · 保留原关节','path':review['train']['path'],'image':str(OUT/'installed-head-closeup.png'),'note':'第1–200帧原动画保留，200帧为展开状态。'}]}
    for node in data['nodes']:
        if node['id']=='C6':
            node.update(name='用户脸部组件装配与最终交付',status='accepted',
                        progress_note='用户提供新面雕替换旧版；头盔保留，整车安装完成。接受组件装配，不重开历史面部精修。',
                        checks=review['checks'],evidence=[str(OUT/'acceptance.json'),str(OUT/'reference-before-after.png')])
    data['reviews'].append({'stage':'final user-face integration','decision':'accepted','reviewer':'root + final_install_review',
                            'trial':'5d4707a1e72a','evidence':str(OUT/'acceptance.json')})
    data['scope_decision']={'date':'2026-11-06','user':'用户的新面雕替换原面雕；认可头盔保留，完成装配收口。',
                            'deferred':['further face sculpting','upper helmet redesign','new videos']}
    write(checkpoint,data)
    subprocess.run([sys.executable,str(REPO/'examples/red_ressha/checkpoint_board.py'),'--out',str(OUT/'checkpoints.html')],check=True)
    files=['head-installed.blend','red-ressha-final.blend','head-front.png','head-oblique.png',
           'installed-head-closeup.png','installed-on-train.png','reference-before-after.png',
           'head-clay-front.png','head-clay-oblique.png','head-pose-001.png','head-pose-153.png',
           'head-pose-174.png','head-pose-190.png','head-install-checks.json','face-fit-checks.json',
           'fit-and-door-checks.json','train-install-checks.json','acceptance.json','README.txt']
    write(OUT/'manifest.json',{'files':{name:{'sha256':sha(OUT/name),'bytes':(OUT/name).stat().st_size} for name in files}})
    archive=OUT/'red-ressha-final-package.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in files+['manifest.json']:z.write(OUT/name,name)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        assert set(z.namelist())==set(files+['manifest.json'])
    print(json.dumps({'zip':str(archive),'bytes':archive.stat().st_size,'files':len(files)+1,'review':review},ensure_ascii=False))

if __name__=='__main__':main()
