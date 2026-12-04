# 绿烈车 F 端装配

在机构工作台打开 `export/scene_green_N3C`。Blender 文件 `notes/nose3/N3C/assembly/Green_F_train.blend` 自含整车网格、材质和变形动画。帧 0 为列车，40 为脚壳翻至 45°，55 为 90°，391 回到列车。

## 重建

建模脚本使用 NumPy、SciPy、trimesh 和 manifold3d。渲染和可编辑场景使用 Blender 4.5。以项目根目录为当前目录运行下列命令。相邻工作区 `../toq-oh-wt-E5/export/scene_green` 提供原装配，`../toq-oh/export/scene_green_N3C` 是工作台发布目录。每次修订使用新版本号，以便运行中的工作台更新网格。

```powershell
python nose3/assembled/build.py --version r9
& 'C:/Program Files/Blender Foundation/Blender 4.5/blender.exe' -b --python-exit-code 1 --python nose3/assembled/studio.py -- r9
python nose3/assembled/validate.py
& 'C:/Program Files/Blender Foundation/Blender 4.5/blender.exe' -b notes/nose3/N3C/assembly/Green_F_train.blend --python-exit-code 1 --python nose3/assembled/verify_blend.py
```

## R9 复核

脚端包含 41 个带材质的建模对象。左右白楔分别由车门缝分为三段。其余七个机构组使用 E5 的原网格。脚壳、黑裙和前靴随原横销翻起，轴、核心、滚轮留在 A 车。固定件的逆向扫掠为壳腔留出空间，靠横销的位置另作轴孔和沉台。

对原动画 392 帧逐帧检查脚端与其他机构的空间包围范围，剔除可直接排除的组合。对近邻在各个实际相对姿态核查零件间距和相交体积，共 1,694 组。未发现脚端件与其他组相交。横销处最小间距约 0.13 mm，车身外壳处约 0.25 mm。以实心塞代替轴孔得到约 6.08 mm³ 的相交体积，可检出干涉。Blender 文件重新加载后，41 个脚端对象的顶点和逐面材质、8 组机构的全部 392 帧、14 个事件标记均与导出数据相符。这些结论覆盖数字装配。

照片 700 与 R9 的近正面并排时，实物下窗前弧更平，灯带下缘的阴影更厚。斜拍角度有差异。侧面灰唇在渲染光线下偏暗。完整对照与两项机器检查位于 `notes/nose3/N3C/assembly/r9`。
