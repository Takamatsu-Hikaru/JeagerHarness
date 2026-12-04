"""Four true horizontal sections through the delivered Pink head and Green D pawl."""
import argparse
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.patches import PathPatch, Patch
from matplotlib.path import Path as MplPath
import numpy as np
import mating


def main(directory):
    manifest=mating.read_json(directory/"assembly_manifest.json")
    sc=directory/"scene";desc=mating.read_json(sc/"scene.json");animation=mating.read_json(sc/"animation.json")
    shapes=mating.pieces(sc,desc)
    site=np.asarray(manifest["female_D_head_face"])
    root=np.asarray(manifest["green_upper_to_studio_world"]);rootinv=np.linalg.inv(root)
    case=mating.feature("g_d__body",shapes,"g_upper").solid
    tip=mating.feature("p_shoulder_casting__grey_joint",shapes,"p_shoulder").solid
    tooth=mating.feature("g_arm_clip__copper",shapes,"g_arm_clip").solid
    from matplotlib import font_manager
    fontfile=Path("C:/Windows/Fonts/msyh.ttc")
    font_manager.fontManager.addfont(str(fontfile)); plt.rcParams["font.family"]=FontProperties(fname=fontfile).get_name()
    plt.rcParams["axes.unicode_minus"]=False
    colours={"green":"#4c7962","tip":"#727c8b","tooth":"#c57639","hit":"#b6144b","edge":"#253831","ink":"#233932"}
    fig,axes=plt.subplots(2,2,figsize=(12.6,8.2),facecolor="#f8f7f2")
    fig.subplots_adjust(top=.84,bottom=.095,left=.035,right=.965,hspace=.41,wspace=.14)
    fig.text(.045,.954,"粉车肩销如何扣进绿车 D 座",fontsize=23,color=colours["ink"],weight="bold",va="center")
    fig.text(.046,.910,"穿过八角头与铜齿的同一剖面，朝右是插入方向。颜色按零件标识。",fontsize=11.5,color="#485c53")
    labs=[Patch(color=colours["tip"],label="粉车灰色肩销"),Patch(color=colours["green"],label="绿车座及背止面"),Patch(color=colours["tooth"],label="铜色弹齿"),Patch(color=colours["hit"],label="受阻的体积交叠")]
    fig.legend(handles=labs,loc="lower center",bbox_to_anchor=(.5,.013),ncol=4,frameon=False,fontsize=10)
    motion=manifest["relative_motion"]; first_seated=next(e["frame"] for e in animation["events"] if e["name"]=="越过台肩，弹片回扣")
    opencam=max(motion[:first_seated+1],key=lambda v:v["clip_deg"])["frame"]
    free=min(motion[:first_seated+1],key=lambda v:abs(v["remaining_mm"]-8))["frame"]
    rows=[("对准 U 座","完整粉车处于展臂姿态，头部尚未接触弹齿。",free,0),
          ("前倒角推开弹齿","销头沿车侧压入，铜齿顺坡张开。",opencam,0),
          ("到背止面，弹齿回落","前端贴住座底，铜齿进入头后方的细轴区。",first_seated,0),
          ("闭扣试拔","关闭的铜齿挡住八角头的台肩。红色为试拔的相交区域。",first_seated,1.5)]
    clipvol=mating.box(site+[-9.3,-17.,-1],site+[9.75,5.3,1])
    def contour(ax,s,color,line=.75):
        paths=[]
        for a in (s^clipvol).slice(float(site[2]+.37)).to_polygons():
            a=np.asarray(a,dtype=float)
            if len(a)<3:continue
            a=np.column_stack([a[:,1]-site[1],a[:,0]-site[0]])
            pts=np.vstack([a,a[0]])
            paths.append(MplPath(pts,[MplPath.MOVETO]+[MplPath.LINETO]*(len(a)-1)+[MplPath.CLOSEPOLY]))
        if paths:
            ax.add_patch(PathPatch(MplPath.make_compound_path(*paths),facecolor=color,edgecolor=colours["edge"],lw=line))
    for ax,(label,remark,frame,back) in zip(axes.ravel(),rows):
        ax.set_facecolor("#fffdf8");ax.set_aspect("equal");ax.set_xlim(-17,5.3);ax.set_ylim(-7.3,9.1)
        ax.set_xticks([]);ax.set_yticks([])
        for spine in ax.spines.values():spine.set_color("#d8ded2")
        ax.set_title(label,fontsize=14,loc="left",pad=8,color=colours["ink"],weight="bold")
        ax.text(0,-.075,remark,transform=ax.transAxes,fontsize=9,color="#3f514c",va="top")
        a=mating.pose(tip,rootinv@mating.mat(animation["tracks"]["p_shoulder"],frame)).translate((0,-back,0))
        b=mating.pose(tooth,rootinv@mating.mat(animation["tracks"]["g_arm_clip"],frame))
        contour(ax,case,colours["green"]);contour(ax,a,colours["tip"]);contour(ax,b,colours["tooth"])
        if back:
            contour(ax,a^b,colours["hit"],.42)
            ax.annotate("挡在台肩处",xy=(-5.3,5.2),xytext=(-12.8,7.15),color=colours["hit"],fontsize=8,
                        arrowprops={"arrowstyle":"->","color":colours["hit"],"lw":1})
        if frame==free:
            ax.annotate("",xy=(-4,-3.25),xytext=(-7.8,-3.25),arrowprops={"arrowstyle":"->","lw":1.5,"color":colours["edge"]})
    output=directory/"实际扣合剖面.png";fig.savefig(output,dpi=150,bbox_inches="tight",facecolor=fig.get_facecolor());plt.close(fig)
    print(output)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--mating",type=Path,default=mating.DEFAULT_OUT)
    main(p.parse_args().mating)
