# 从机械零件到 Jaeger：harness 的工程路线

2026-11-03

**我们要做一个能随作品一起长大的机械设计环境：零件可以新建、修改和缓存，组件可以装配、联动、拆分和复用，动作可以执行、测量和观察。Codex / Claude Code 在这个环境中工作，最后产出好看的动态机械与 Jaeger 场景。成熟能力直接复用，我们补齐制作过程中缺少的连接。**

我的建议是：**第一条验证路线采用 FreeCAD 原生装配，加现成 FreeCAD MCP 执行桥。先做可修改、可复用的台虎钳，再做有造型的腕甲展开。** 这比一开始自己写一套装配运动求解器更贴近当前目标。build123d / CadQuery 保留为原生 Python 建模选项，先不同时维护两套装配真值。

详细实施见 [demo 计划](DEMO_PLAN.md)，工具和版本协议见 [工具工作流](TOOL_WORKFLOW.md)，长期方向见 [VISION](../../../VISION.md)。

## 1. 递进路线怎样形成积累

用户提出的路径很合适。板、轴、支架使尺寸与安装接口稳定；运动副和传动使组件之间产生确定的联动；台虎钳、千斤顶开始检验组合功能；电机与控制接上状态反馈；腕甲、开盖和折叠装置把这些能力放进有视觉要求的作品；Jaeger 再把多个机构组织成长动作。

这里应同时积累两类东西：**可执行组件**与**制作经验**。一个已经做好的滑台组件，应该能被装到台虎钳、腕甲和胸炮中；一次“盖板打开了但炮管仍过不去”的失败，应该指向尺寸、关节位置或时序中的具体修改。只有多存几个 STEP 文件，无法提供这种积累。

| 阶段 | 工程产物 | 应继续保留下来的能力 |
|---|---|---|
| 参数化零件 | 安装板、轴、孔、支架、甲片 | 参数、实体、安装 datum、尺寸与形状检查 |
| 运动副与传动 | 转轴、滑台、齿轮、丝杆、四杆联动 | 关节轴、限位、传动比、闭环条件、驱动接口 |
| 功能装配 | 台虎钳、千斤顶、夹持器 | 子装配接口、行程、功能与交互对象 |
| 驱动与控制 | 电机、传感器、简单车 | 控制输入、实际响应、反馈和资源条件 |
| 多状态装备 | 手甲、折叠玩具、开盖、组合模块 | 收纳/展开/锁定/释放，连接切换，外形与动作表达 |
| Jaeger | 腕甲到手臂，再到胸部、背包、整机 | 跨机构避让、长程动作、整体造型与重复运行 |

这条路径也适合形成 benchmark 的难度轴：增加组件数、关系跨越范围、闭环数、动作阶段、连接切换、修改波及范围与视觉设计要求。任务划分按这些实际复杂度记录，后续才能判断模型在哪种组合上变弱。

## 2. 成熟实现可以拿来做什么

此前已固定阅读 AgentCAD、CAD-Harness、CADCLAW 和 text-to-cad-assembly；本轮增加了 FreeCAD 原生装配、三套 FreeCAD MCP，以及零件/齿轮库。源码快照和哈希见 [manifest](mature-source-manifest.json)，前四套的证据在 [原报告](../cad-harness-audit-20261103/REPORT.md)。

| 实现 | 已有的可用能力 | 本项目的接法 |
|---|---|---|
| **FreeCAD 原生 Assembly / Ondsel Solver** | 组件链接、grounding、常见关节、齿轮/皮带/齿条/丝杆关系、装配求解和运动设置 | 首先调用这套原生能力，验证台虎钳与闭环机构；关系和状态反馈围绕真实求解结果建立 |
| **neka-nat/freecad-mcp** | FreeCAD 内代码执行、文档与对象检查、零件库插入、可选截图、后台任务、独立 `freecadcmd` 执行 | 第一候选执行桥；agent 直接编辑原生 Python，运行时调桥执行和取证 |
| **JakobThiessen/FreeCad_MCP_Server** | 原生 Assembly 创建、App::Link 组件、五类结构化关节、限位、静态接触/干涉；还有版本化选择与事务接口 | 借原生装配操作及检查协议，按需要移植小模块；齿轮/丝杆走 FreeCAD 原生代码入口 |
| **seansackowitz/mcp-freecad** | 小型结构化响应、独立截图工具、参数/表达式/草图工具、Python 执行出口 | 借返回策略与参数化操作设计，控制默认上下文量 |
| **AgentCAD** | 修改事务、实体引用、diff、检查点、持久日志、独立文件验证、按需工具发现 | 借版本/修改协议与错误结构；其当前二维工具面用作实现参考 |
| **CAD-Harness** | build123d 原生实体、命名组件、孔/间隙/厚度等测量、需求与证据、版本比较和经验证导出 | build123d 路线可直接运行；FreeCAD 路线借测量定义与版本绑定，调用 FreeCAD/OCC 对应测量 |
| **CADCLAW** | STEP 库、连接 frame、相对安装、装配检查、干涉结果和部件对定位 | 复用 connector 与实例/源件分离的思路，借装配检查输出 |
| **text-to-cad-assembly** | 参数代码、真实 STEP 零件目录、局部几何引用、截图、URDF 和查看器 | 借目录、局部选择和预览交互；选一种执行入口接入 |
| **FreeCAD Parts Library / Fasteners / FCGear** | 原生/STEP 标准件、紧固件、参数化齿轮；FCGear 还有部分齿轮连接计算 | 按 demo 所需选取小目录，锁定来源与参数，把安装接口加到缓存记录 |
| **bd_warehouse** | 参数化紧固件、轴承、管件与多种齿轮 | build123d 建模时直接引用，导出零件再进入选定装配链 |

FreeCAD 官方的装配教程直接搭台虎钳：固定钳体，活动钳口走 Slider，曲柄与活动件通过 Screw 耦合。这与我们的第一批任务高度吻合。[官方装配教程](https://github.com/FreeCAD/FreeCAD-documentation/blob/main/wiki/Assembly_Workbench.md)、[齿轮关系](https://github.com/FreeCAD/FreeCAD-documentation/blob/main/wiki/Assembly_CreateJointGears.md)、[丝杆关系](https://github.com/FreeCAD/FreeCAD-documentation/blob/main/wiki/Assembly_CreateJointScrew.md)。官方文档镜像已归档，本轮同时核对了当前上游装配源码中的相应关节与求解路径。[AssemblyObject.cpp](https://github.com/FreeCAD/FreeCAD/blob/219c9931212e48ffe12326d531c237857d80c62e/src/Mod/Assembly/App/AssemblyObject.cpp)

### 为什么第一条路线优先 FreeCAD

build123d 很适合 agent 写参数化零件，装配也有清楚的父子树和命名关节。但官方文档明确：`connect_to()` 做一次定位，不会持续绑定两个零件。后续齿轮联动、丝杆、四杆闭环若都从这层补起，会增加一套关系执行器。[装配树](https://build123d.readthedocs.io/en/stable/assemblies.html)、[关节语义](https://build123d.readthedocs.io/en/stable/joints.html)

FreeCAD 已有这些机械关系，现成 MCP 又覆盖代码、文档、库、任务和图片。**先用同一原生系统完成一个真实装配闭环，总代码与适配工作更少。** 自由造型仍可直接写 FreeCAD Python，或导入 build123d / CadQuery 生成的零件。

第一轮验证会测运行方式、装配 API、驱动响应、位姿导出和反馈成本。如果原生装配在目标机器上确实难以稳定执行，再换到 build123d + 限定关系执行层，并保留同一 demo 的验收。切换由实际依赖和行为决定。当前没有把第二套 CAD 设成必须常驻的 oracle。

### 执行桥应怎样用

neka-nat 的 MCP 已区分 GUI 执行、后台纯几何任务和独立 headless 进程。文档/GUI 的修改留在正确线程，耗时的几何计算可以单独运行。首个验证采用一套专属 FreeCAD 进程；服务器如需显示环境，可在同机虚拟显示中运行 GUI。原生装配与取图是否可纯 headless 完成，由 preflight 验证。[执行接口源码](https://github.com/neka-nat/freecad-mcp/blob/8babe9927ce8e6e8fe7dd6ae2ffa2c93776e845a/src/freecad_mcp/server.py)

Jakob 的实现直接调用 `assembly.solve(True)`，创建真实 App::Link 和原生 Joint，检查则对实体计算最近距离与布尔交体积。这是很有价值的可复用代码。其结构化 joint 工具目前只列 fixed/revolute/cylindrical/slider/ball；需要的传动关系可以通过 FreeCAD 原生 Python 创建。[assembly_ops.py](https://github.com/JakobThiessen/FreeCad_MCP_Server/blob/f1ca258fb1aa4cc60add294cf3b1090157073097/freecad_addon/freecad_ai_bridge/assembly_ops.py)

## 3. 部件树、关系与状态怎样协作

**树负责组织作品，关系负责机械作用，状态负责此刻的有效配置，动作负责它怎样随时间改变。** 它们引用相同的稳定 ID。

```text
Jaeger
├─ torso
│  ├─ chest_shell
│  ├─ left_door
│  ├─ right_door
│  └─ payload_slide
└─ arm
   ├─ forearm_shell
   └─ wrist_module

跨分支关系：左右门齿轮同步；门与滑台的避让；腕部模块与手臂的安装接口。
状态：stowed → unlocking → opening → deploying → deployed → recovering。
事件：door_clearance_met 才允许滑台前进；dock_aligned 才允许锁定模块。
```

包含树保持目录和身份稳定。运动求解得到的变换树是运行结果；需要闭环的机械关系可以跨分支成环。CADCLAW 相对放置的依赖链很适合安装定位，其拓扑排序规则不能直接用来拒绝四杆这样的合法机构环。

另一个值得借鉴的成熟区分来自 SDFormat：**一个位姿用哪个 frame 表示，与一个对象机械上附着于谁，是两件事。** 把这两者分清，组合和拆分时就不会因为改了目录或参考 frame 而使部件突然移动。[SDFormat frame semantics](https://sdformat.org/tutorials/specification/pose_frame_semantics/1.7/)

### 一个权威定义，多个可查询视图

首版由原生 Python 源码定义零件、实例、安装 datum、原生关节及参数；独立动作文件定义输入、状态和事件。运行后提取树、关节与端口索引，生成 FCStd、位姿轨迹、STEP/mesh 和检查结果。registry 是可查询的派生索引，agent 不再手抄一份同样的关节表。

agent 通过普通文件工具改源码，再调用 build/run/measure。原生会话中的临时试摆可以保留为候选；正式提交由相应源码重新构建并复测。这样保留原生 CAD 的表达能力，同时让新会话、缓存与后训练轨迹都能复现。

### 零件定义与实例

一个可复用组件应包含：参数化源、参数范围、安装 datum/端口、关节/驱动接口、有效活动范围、碰撞几何、检查和渲染资产。库里的版本固定，场景中的多个实例引用该版本。

例如 `slide_module@v3` 可以实例化为台虎钳活动座，也可以成为胸炮滑台。新建零件、使用已有件、把子装配抽成模块、把模块拆开修改，都是同一套定义/实例机制上的操作。tree 的路径是浏览位置，稳定 ID 单独保存，改名或移到另一分支不会更换身份。

### 缓存与修改波及

几何缓存绑定源码、参数、依赖和 CAD 版本；位姿缓存再绑定关系、驱动、初始状态与当前连接；检查缓存再绑定检查规则、容差和碰撞几何；画面缓存还绑定材质、相机和灯光。

改颜色通常只重渲染；改炮管直径会重建炮管并重查通道与展开过程；改齿数会影响关联齿轮、轴距、传动和外围运动；改一个共享零件定义，需要处理它的所有实例。**影响范围沿关系和构建依赖传播，不能只沿包含树向下找。** 首版用明确依赖声明和简单索引即可完成这些查询。

## 4. 让检查参与制作

测量的作用是提供可修改的反馈。一个有用的失败应该说明：哪个 revision、哪对部件、哪条关系、哪个状态/时间区间、预期什么、实际什么，以及可展开的局部图片和几何位置。

| 层次 | 反馈与证据 | 典型修改 |
|---|---|---|
| 零件 | 实际孔径、轴径、中心距、实体有效性、碰撞几何 | 参数、草图、特征、安装 datum |
| 装配 | 接口误差、约束残差、求解状态、静态间隙 | 配合、轴、初始位姿、过约束 |
| 联动 | 输入/输出关系、行程、分支、闭环误差 | 导程、传动比、连杆尺寸、驱动位置 |
| 动作 | 中间干涉、限位、事件条件、连接切换连续性 | 顺序、轨迹、机构通道、状态逻辑 |
| 功能 | 钳口开合、夹持目标、举升目标、复位 | 组合结构与动作 |
| 表达 | 轮廓、甲片层次、收纳与展开可读性、节奏 | 造型、比例、结构与动作曲线、材质/镜头 |

几何检查复用 CAD-Harness 的具体测量定义，换成所选后端的实体操作。它的“孔阵”有明确适用范围，“定向厚度”测指定方向材料弦，这些定义都可以直接借，返回歧义和不支持也能帮助 agent 选下一步。[测量源码](https://github.com/jasonshaw0/CAD-Harness/blob/6811d6a74e5ef66a9f92ac8decdd8cafd54025f9/src/cadharness/measurements.py)

动作验证先记录实际检查的时间点、部件对和精度，对高风险区间加密。连续碰撞需要接现成库并核对运动插值与几何支持；FCL 已提供距离、接触与连续碰撞查询，可作为后续候选。[FCL](https://github.com/flexible-collision-library/fcl)。检查结果应注明离散还是连续覆盖，不能从几张通过的截图推断全程通过。

接合/释放需要单独处理：事件时接口对齐，切换前后世界位姿连续；若验证动力学，还需考虑相对速度、冲量和约束稳定性。常规接触允许对按具体关系声明，避免把整对部件的非法穿透一起屏蔽。

## 5. GameCraft 的方法怎样进入这套环境

本轮详细读了用户的 [procedural-game-craft](C:/Users/user/.codex/skills/procedural-game-craft/SKILL.md)，以及 trajectory、character-animation 和 experience-qa。最有价值的是它把“想做的体验”持续对应到结构、动作和实际观察。

| GameCraft 方法 | 在机械项目里的落点 |
|---|---|
| 可执行目标：用户要看到和做到什么 | 台虎钳真正开合；腕甲有完整收纳/展开/复位；甲片轮廓与层次有目标 |
| 依赖树和分层诊断 | 组件 → 安装/运动副 → 联动 → 动作 → 整体表达，失败回到负责该问题的层 |
| 完整 trajectory | 解锁、让位、展开、锁定、回收，记录条件、事件、可取消分支和清理 |
| 事件驱动呈现 | 机械状态驱动模型、指示灯、声音和后续动作，避免独立时间线彼此漂移 |
| 实现与观察分开 | 写出关节/状态后采集真实位姿和画面；组合后的关键交互继续检查 |
| 先主形、比例与结构，再细节 | 腕甲先看体积、轮廓、铰接与收纳，再加螺栓、线缆和表面细节 |
| 受影响项重新观察 | 局部修改触发对应关系与动作复测，继续复用未失效的证据 |

制作判断和诊断经验进入 skill；身份、关系查询、任务执行、检查、取图、版本和缓存进入 runtime。动作表达既要看测量，也要看真实过程。我们的审美样例可以形成固定风格偏好，后续训练和比较继续沿用。

## 6. MCP 与多 agent 工作流

默认上下文返回一个组件的概要、直接子项、跨边界关系、接口、最近修改和当前问题；agent 要更多时再展开。大文件、完整轨迹和 mesh 存在产物里，图片按观察需求返回。MCP 有资源 URI、结构化结果和原生图片机制，足以承载这套接口；工具 schema 的实际加载方式仍由宿主决定，所以也要减少对外常驻的工具面。[MCP tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)、[resources](https://modelcontextprotocol.io/specification/2025-11-25/server/resources)

多 agent 直接使用 Codex / Claude Code 已有的分工能力。父任务给模块任务分配源码范围、连接接口、空间包络、动作要求和版本；子任务交回组件与测量/画面；父任务负责跨模块装配和动作集成。一个 FreeCAD 文档由一个提交者写入，其他任务在独立候选中工作。接口改动会重新打开对应集成检查。

这与组件递进路线一致：当腕甲已经成熟，可以作为一个模块交给整臂任务；整臂成熟后再接入整机。多 agent 是否有收益，留到模块确实可独立制作时比较。

## 7. 从台虎钳走到 JaegerBench

第一批 demo 的目的，是形成能继续放大的生产链。具体步骤与判据见 [DEMO_PLAN](DEMO_PLAN.md)。

1. **参数化零件与库。** 同一个支架创建、测量、修改、缓存、重复实例化，确认身份和更新传播。
2. **台虎钳与传动。** 驱动丝杆，观察活动钳口按导程移动；加入齿轮和闭环机构的小任务，覆盖跨分支关系。
3. **腕甲展开。** 新设计有主形和层次的甲片，复用机械组件，经历收纳、让位、展开、锁定、复位。它同时检验工具和视觉设计。
4. **胸部展开组件。** 对称门、滑台、内部载荷依次动作，再把组件接到躯干和手臂。Three.js 提供互动与诊断回放，Blender 提供更完整造型和演出。

台虎钳、千斤顶、齿轮装置和电机机构可以持续扩充为组件与任务库。车辆在驱动、接触和控制验证引入后加入。物理后端优先按需要接成熟库：Chrono 已有 gear/pulley/motor 示例；MuJoCo 提供 actuator、joint/tendon equality 和可切换约束。电机位置目标、受限电机响应和完整电路分别对应不同模型能力，任务说明中写清当前采用的驱动模型。[Chrono 示例](https://api.chrono.projectchrono.org/tutorial_demo_gears.html)、[MuJoCo 驱动计算](https://mujoco.readthedocs.io/en/latest/computation/)

Three.js / Blender 接收同一 revision 的部件 ID、几何与动作状态。Blender 的 Child Of 能切换父约束，USD 的 instancing 能组织共享资产，都是可借的成熟机制。首版先让当前树、关系与事件可追踪地导出，等作品规模需要时再引入更完整场景组合。[Blender Child Of](https://docs.blender.org/manual/en/latest/animation/constraints/relationship/child_of.html)、[USD instancing](https://openusd.org/dev/api/_usd__page__scenegraph_instancing.html)

后续组件也可以包含程序化 mesh 或 Blender 造型，沿用相同的身份、安装端口与活动包络。精确机械件保留适合测量的实体，复杂视觉造型提供对应的碰撞几何与映射，便于造型能力继续扩展。

## 8. bench、method 和 post-training 怎样接起来

JaegerBench 保留四类任务：**从零设计、从库组合、生成动作、联合修改设计与动作**。固定资产动作题可隔离运动能力，从零设计和组合题保留表达空间，修改题检验上下文和结构理解。

最值得先验证的方法假设是：**带接口和活动范围的可复用组件，配合局部关系反馈与按影响范围修订，能让模型更稳定地完成复杂机械作品。** agent 学会何时取已有组件、何时新建、怎样接起来、一次失败应改哪一部分，机制就落到了实际动作上。

建议比较四种设置：原生 CAD 代码与画面；加 GameCraft 制作方法；再加 harness 的关系/测量/局部反馈；最后在相同 harness 中比较后训练模型。使用同一基座模型与任务预算，记录模型 token、图片、执行时间和工具调用，分别观察功能、机械一致性、视觉偏好、修改保持与成本。

运行轨迹自然产生输入、源码、工具调用、测量、图片、状态/事件、修改和验收。先将完整高质量轨迹用于 SFT/蒸馏，再从可自动复测的约束与功能反馈开始 RL。视觉偏好使用认可风格的配对/分项反馈。无需把复刻唯一 mesh、图像相似度或单个 judge 总分当作统一目标。

已有 Articulate-Anything（ICLR 2025）提供了关节设计、渲染和反馈修正的实现，可以借观察与迭代组织方式。我们继续围绕用户想要的机械造型、复用、装配、联动和长动作推进作品。[官方实现](https://github.com/vlongle/articulate-anything)

## 9. 本轮判断

这件事值得做，而且最先要拿到的成果已经很具体：**一个可修改、可缓存、能真实联动的台虎钳，以及一个复用同一机制、造型和展开过程都值得看的腕甲。** 前者让工具链站稳，后者检验它是否真能支持我们想做的东西。它们完成后，胸甲、武装模块与整机的下一步会由实际瓶颈决定。

本轮完成公开文档与固定源码阅读、GameCraft 方法迁移、两次配置内模型咨询及实施计划；没有部署 CAD、运行上述 demo 或训练模型。咨询原文与取舍见 [工作记录](WORKLOG.md)。
