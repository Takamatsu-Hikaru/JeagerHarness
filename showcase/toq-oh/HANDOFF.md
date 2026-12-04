# 交接：绿车脚端车头，一块一块做

**2026-12-03　五车首次完整合体。** Studio 场景 `export/scene_five_ToQOh`，632 帧，从五列车出发，到黄蓝红绿粉正面站立。粉扣绿肩、黄扣蓝肩，两拳内转，最后红车面门展开。红车沿用本次三车装配副本，单体另轮处理。[五车规格](nose3/five/SPEC.md) · [运动核验](notes/five/checks/five_motion.json) · [成片、Blender 和实物对照](notes/five/delivery/)

**蓝烈车 B1 · 两端装车与黄臂扣合，2026-12-02。** 工作台打开 `export/scene_blue_B1` 看蓝车，`export/scene_blue_yellow_B1` 看黄臂扣合。绿车沿用下列 C5。 [蓝车规格](nose3/blue/SPEC.md) · [实物与建模多视图](notes/nose3/Blue/boards/) · [运动、止挡与回拉复验](notes/nose3/Blue/checks/)

**2026-12-02　最新整车为 C5。** 工作台打开 `export/scene_green_C5` 看绿车，打开 `export/scene_green_pink_C5` 看粉臂扣合。C5 集成 R9 脚端、S4 胸甲端及肩扣，并按实物两侧完成车厢和屋顶饰面。[车厢规格](nose3/carriage/SPEC.md) · [实物与整车对照](notes/nose3/N3C/carriage/c5/) · [逐帧复查](notes/nose3/N3C/carriage/checks/scene_green_C5.json)

脚端阶段版本 R9 保存在 `export/scene_green_N3C`。规格在 [SPEC_F_TRAIN.md](SPEC_F_TRAIN.md)，建模、重建与检查见 [nose3/assembled](nose3/assembled/README.md)，实物与整车对照在 [脚端记录](notes/nose3/N3C/assembly/r9/实物与模型对照.jpg)。下文保留最初的带做方案。

2026-12-02 晚，Claude 交给 Codex。工作区：`D:/Craft/projects/toq-oh-wt-N3C`，分支 `build/N3C`。

## 用户的做法（最重要）

用户和你一块一块地推进。每一步都按这个顺序：

1. 用户给出这一块的相对关系、比例和大概在哪里折。
2. 你先用一两句话复述一遍你的理解。比例从照片上量，用百分比或几分之几表示，并说明是从哪张照片读的。
3. 用最直接的构造来做：拉伸、切削、斜面。**只做用户这一步说的那一件事**，不要顺手改别处，不上色，不加细节，除非用户要求。
4. 做完后：
   - 出侧面图（必要时加正面、斜视），和照片并排；
   - 重新导出工作台场景，用户会在工作台里盯着看；
   - 用几句话报告做了什么、对照片看哪里对、哪里还不对。
5. 改坏了或者没把握，就停下来问，不要自己往上叠补丁。

用户对表达方式的要求：
- 用相对关系、比例、几何关系来描述；
- 不追毫米，不拟合相机，不跑一堆测试再报一串数值；
- 像不像，用眼睛对着照片看。

## 已经定下的读数

坐标：沿车长，0% 是壳后缘那道分界弧落到绿灰线高度的点，100% 是鼻尖。

| 读数 | 来源 |
|---|---|
| 车头全长约为车高（轨面到顶）的 1.67 倍 | n02、n03 |
| 门：从约 8% 到 29%（前门的前框在 29%） | n03、n02 |
| 圆顶最高点：约 20%–25% | n03、n02 |
| 绿灰线在 29% 开始往下折 | n03 |
| 约 50%：顶轮廓开始变陡 | n03、n02 |
| **约 70%：斜率突变**，陡坡（车窗、车灯那张脸）落到扁鼻子上；70%–100% 的斜率约 0.45 | n03、n02 |
| 车灯约在 70%–72% | n02 |

截面：和车厢一样，来自 master 的 `cad_bg/body.py` 的 `foundation()`，Y 是成品尺寸，Z 要乘 1.16。用户要求侧面不内缩，所以白条和灰带已经补到和绿色侧墙齐平（±19.5）；黑底 ±20.5 保持不动，要不要收齐，等用户定。

## 形体（用户的说法）

车头是上下两个"圆角棱台"嵌合在一起：
- **下体**：扁、宽，侧面斜着往里收；
- **上体**：车窗、车灯那部分，更高，而且往里收；
- 两个体都是"收"出来的，平滑过渡，有一条交接线，**没有任何地方是被挖掉或刨掉的**。

用户的原话："烈车车头的黑底和车头鼻子的灰是扁一点的，车窗灯的部分是高一点、内收的，然后他们自然地对成了一个嵌合体"；"侧面基本上还是一样宽，带轻微内收，内收就到车灯下部和车鼻子的交界，线都是连到那里的"。

## 块 1：门这一段（0%–29%），已完成，用户正在看

代码在 `nose3/blocks/door_block.py`：
- 车厢截面直接拉伸。
- 后端是分界弧，用三个位置定圆：约 8% 处碰到顶面、0% 处在窗中部高度、约 −4.7% 处到白条上沿。弧左边（车厢那一侧）削掉。
- 下半部分往后伸出：
  - 拐点在白条上沿到绿灰线之间、从下往上约 1/4 的位置，落在弧上，约 −4%；
  - 上沿是一道往后下方斜的边，斜到约 −17% 的白条上沿；
  - 然后竖直切到底。
- 侧面不内缩（见上一节）。

**还没解决的**：
- 照片里分界弧的上端是圆圆地和顶面相切的，现在是斜着撞上顶面；
- 黑底那一级要不要和侧墙收齐，等用户定。

**常用命令**（在 worktree 根目录运行）：

```sh
# 生成几何 -> D:/Temp/claude/door_block.stl
OPENBLAS_NUM_THREADS=1 D:/Craft/runtime/venv/Scripts/python.exe nose3/blocks/door_block.py
# 渲侧面、正面、斜视 -> D:/Temp/claude/door_block_{side,front,34}.png（参数：stl 输出前缀 x0 x1 车高，x0 = -0.22*全长）
"C:/Program Files/Blender Foundation/Blender 4.5/blender.exe" -b --factory-startup --python nose3/blocks/render_block.py -- D:/Temp/claude/door_block.stl D:/Temp/claude/door_block -14.5 19.11 39.44
# 和照片 n03 并排（参数：侧面图 起点% 终点% 输出）
D:/Craft/runtime/venv/Scripts/python.exe nose3/blocks/compare_block.py D:/Temp/claude/door_block_side.png -22 29 notes/nose3/N3C/block1_doors.jpg
# 导出工作台场景 -> D:/Craft/projects/toq-oh/export/scene_nose3_block1
D:/Craft/runtime/venv/Scripts/python.exe nose3/blocks/export_block_scene.py
```

工作台地址：http://127.0.0.1:8765/#observe?project=0&tab=model&scene=export/scene_nose3_block1

下一块做法一样：新建 `nose3/blocks/<块名>.py`，导出成新的场景，或者和块 1 合在同一个场景里。具体听用户的。

## 背景和其他分支（需要时再看）

- **规格和规则**：`SPEC_NOSE3.md`（第 0 节原则，第 6 节警惕清单），`AGENTS.md`，`notes/nose3/parts.md`（件树、线的含义），`notes/nose3/HUMAN_MODELLING.md`。
- **过程记录**：`D:/Craft/projects/toq-oh-wt-nose3/notes/nose3/LOG.md`，包括用户的原话和每轮的决定。
- **之前的整车头尝试**（都是"整个车头一次做"，用户觉得大形对，细节和比例不对）：
  - N1A：先拼几何体再贴线，侧面最顺；
  - N1B：刻线连线，正面最好；
  - N1X：自由探索，有 U 坑；
  - N1R：独立评审；
  - N1C：Claude 逐条按关系改侧面；
  - N2：astra 按扁底加隆起两体相交来做，已经跑完，还没有审。
  - 这些都在 `D:/Craft/projects/toq-oh-wt-N1*` 和 `-N2` 下。
- **本工作区 `notes/nose3/N3C/` 里的 t1–t4、y1–y4**：Claude 试的"两体截面"做法，是**反例**。交接线处往里凹，看起来像刨掉了一块；t4 还把网格弄破了。已经回退，不要沿着它继续做。
