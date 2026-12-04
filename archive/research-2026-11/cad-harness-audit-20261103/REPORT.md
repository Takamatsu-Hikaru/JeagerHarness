# CAD harness 源码拆解：AgentCAD 与三套可借的实现

2026-11-03 · 阅读公开源码与保留的实验记录，未安装依赖、运行 CAD 或调用实验模型。

## 结论

用户给的账号下，对应项目是 [lizaixi01/AgentCAD](https://github.com/lizaixi01/AgentCAD)。它是一套供外部 coding agent 调用的 CAD runtime。任务推理、选工具和修改方案由 Codex／Claude 等宿主完成；运行时把 CAD 操作、文件状态、测量与视觉反馈组织起来。

**当前版本已移除 3D 建模工具层，专注 2D DXF／可选 DWG。** 3D 查看器仍会显示 agent 自己生成的 STEP／FCStd／STL，并记录版本。这次变化很值得我们借鉴：保留直接写代码的自由度，把 harness 的投入集中在测量、反馈、定位修改和版本管理上。

本轮还读了三种不同路线：jasonshaw0/CAD-Harness 的 3D 实体测量工作台、CADCLAW 的 STEP 装配编译与检查、text-to-cad-assembly 的代码生成／几何引用／URDF 预览。四者适合补上不同环节。

## 1. AgentCAD 实际怎样工作

### 1.1 模型与工具的分工

调用链为：

```text
用户要求
  → Codex / Claude 等外部 agent 判断和生成操作
  → MCP / CLI / HTTP / Python 接口
  → service.Runtime（共用业务层）
  → engine.execute + ops（类型化几何操作）
  → ezdxf 文档与磁盘文件
  → 独立验证、变更报告、渲染图、历史
  → 外部 agent 决定下一次修改
```

`mcp_server.py` 中工具主要转发至 Runtime；`get_metrics` 也明确说明服务器自身不做模型调用。full 模式暴露完整工具；discovery 模式仅先给 `search_tools`、`tool_schema`、`call_tool`，按需展开 schema。后者解决工具描述占上下文的问题，没有新增一个规划模型。源码中的搜索主要是名称、别名和描述的词项匹配。

源码入口：[MCP 工具与 discovery](https://github.com/lizaixi01/AgentCAD/blob/0b8a5a0c50af707782cc340c2596a785bce4575f/src/agentcad/mcp_server.py)、[命令检索](https://github.com/lizaixi01/AgentCAD/blob/0b8a5a0c50af707782cc340c2596a785bce4575f/src/agentcad/discovery.py)。

### 1.2 怎样让修改有可靠状态

一次 `apply_operations` 的实际过程：

1. 锁住图纸，载入文件，记录哈希；校验期望版本和实体前置条件。
2. `engine.prevalidate` 检查整批操作的名称、参数、单位、操作权限和预算。
3. 操作在内存文档上执行，记录新增、修改、删除的实体。中途出错，丢弃内存结果。
4. 序列化为 DXF 字节。开启 `strict` 时，先独立校验该快照；未通过则保留失败现场，不提交候选结果。
5. 再核对源版本，建检查点、写 pending、原子替换文件、保留提交副本和 journal。
6. 返回同一候选版本的验证、diff、checkpoint、journal 序号、哈希和工具开销。

两个会影响 agent 行为的细节：普通模式可以提交带验证问题的结果，`ok=true` 说明调用执行成功，`validation.passed` 才是检查结论；`create=` 会先独立创建空图纸，因此随后批操作失败时，空图纸仍保留。不能把所有返回成功都解释成设计合格。

图纸实体用 DXF handle 定位，并附语义 tag；规格级 `revise_drawing` 能尽量就地更新同 tag 实体。journal 和检查点落盘，支持下一会话读取历史和撤销。它保存的是可追踪的操作经验，并未因此发生模型参数学习。

源码入口：[Runtime.apply_operations](https://github.com/lizaixi01/AgentCAD/blob/0b8a5a0c50af707782cc340c2596a785bce4575f/src/agentcad/service.py#L435)、[批操作引擎](https://github.com/lizaixi01/AgentCAD/blob/0b8a5a0c50af707782cc340c2596a785bce4575f/src/agentcad/engine.py#L30)、[存储与恢复](https://github.com/lizaixi01/AgentCAD/blob/0b8a5a0c50af707782cc340c2596a785bce4575f/src/agentcad/store.py)。

### 1.3 验证与视觉反馈具体提供什么

独立验证器从文件／提交快照重新读取几何，检查轮廓、孔、实体、标注、布局与指定需求。尺寸核对会重算几何测量，避免只相信模型填的尺寸文字。需求结果有 expected、actual、deviation、tolerance 和相关实体，适合 agent 定位修改。

PNG 通过 MCP 的原生 Image 返回，使外部多模态模型能直接看到结果；查看器和时间线供人检查。需要由宿主实际把图片交给模型，图片路径或 viewer 页面存在本身不会产生视觉反馈。

两个名称容易造成误解：`constraints.enforce` 是依次直接修改操作数，最后重查全部约束，并非通用联立约束求解；`refine_drawing` 的当前自动修复主要是删除重复实体，并非内部有一个通用设计优化模型。

源码入口：[独立校验](https://github.com/lizaixi01/AgentCAD/blob/0b8a5a0c50af707782cc340c2596a785bce4575f/src/agentcad/validate/__init__.py#L40)、[约束实现](https://github.com/lizaixi01/AgentCAD/blob/0b8a5a0c50af707782cc340c2596a785bce4575f/src/agentcad/constraints.py)、[自动 refine 范围](https://github.com/lizaixi01/AgentCAD/blob/0b8a5a0c50af707782cc340c2596a785bce4575f/src/agentcad/service.py#L1350)。

### 1.4 为什么它把 3D 拿掉了

作者的 ADR-003 日期为 2026-11-02。其保留的同 agent 对照中，3D 封装对 Claude Code 有收益，对 Codex 则更弱；BenchCAD 2 的九个开发样例也没有观察到该封装的收益，因此移除了建模层，保留历史结果。3D viewer 随后恢复，职责是读取和展示外部代码生成的模型。

ADR-004 进一步提出让 agent 自选操作或脚本，把运行时集中在修改保护、视觉／验证、查看器和格式转换。**该条在所读版本标为“已采纳，尚未实现”**；当前代码仍有流程型工具，脚本也仍需显式开启。比较架构时要以已运行的入口为准。

我的理解是：这些对照提示额外的 DSL／工具层会改变模型的设计空间和调用成本，收益需要按任务检查。它支持我们保留原生建模代码入口，不能据此推出所有 CAD 工具封装都无用。

来源：[ADR-003 与 ADR-004](https://github.com/lizaixi01/AgentCAD/blob/0b8a5a0c50af707782cc340c2596a785bce4575f/docs/decision-record.md#adr-003移除三维零件)、[保留的作者实验](https://github.com/lizaixi01/AgentCAD/blob/0b8a5a0c50af707782cc340c2596a785bce4575f/docs/benchmarks.md)。这些是作者运行的对照，本轮未复现。

## 2. 其他三套 harness 的实现路线

### 2.1 jasonshaw0/CAD-Harness：代码为主，直接测生成的实体

它保留普通 build123d Python，`cadharness.toml` 指向返回 `CADDocument` 的 factory。文档包住原生 OCCT 实体、稳定 component ID、参数及检查。共享 operations 提供 inspect、measure、snapshot、compare、verify、preview、export；Studio/MCP 把这些能力交给宿主 assistant。

测量函数对实体运行：例如孔模式从解析圆柱面提取；`measure_shape_clearance` 计算两个实体的最近距离、最近点和布尔交体积。NEMA17 示例据此检查实际孔数、孔径、孔位及电缆间隙，不是只比较 Python 参数是否写对。

workflow 额外保存 brief 和候选修订，在子进程里 build，绑定要求、生成测量与预览。ready 要求检查和必选需求覆盖通过；导出时重新核对源、brief、BREP fingerprint，导出刚刚验证的实体，避免“验证一版、交付另一版”。

直接使用框架时，项目可自行定义 checks；做 benchmark 时应由评估端掌握任务要求和绑定。其 workflow 已有冻结 brief、覆盖检查和需求漂移检查，值得优先读这一层。

可复用：**保留原生代码＋component 语义层＋几何测量＋修订比较**。它当前的通用测量及示例主要给出静态或指定状态的证据；完整机甲动作仍需要接轨迹和事件评估。

源码：[架构](https://github.com/jasonshaw0/CAD-Harness/blob/6811d6a74e5ef66a9f92ac8decdd8cafd54025f9/docs/ARCHITECTURE.md)、[测量](https://github.com/jasonshaw0/CAD-Harness/blob/6811d6a74e5ef66a9f92ac8decdd8cafd54025f9/src/cadharness/measurements.py#L543)、[真实几何检查示例](https://github.com/jasonshaw0/CAD-Harness/blob/6811d6a74e5ef66a9f92ac8decdd8cafd54025f9/examples/nema17-mount/project.py)、[workflow worker](https://github.com/jasonshaw0/CAD-Harness/blob/6811d6a74e5ef66a9f92ac8decdd8cafd54025f9/src/cadharness/workflow/runner.py#L396)。

### 2.2 CADCLAW：已有 STEP 零件的装配编译与检验

它的主要输入是已建好的 STEP 零件，加上装配 spec、连接坐标与规则。编译器解析零件来源、相对放置与连接器，按依赖顺序形成装配。Harness 对结果运行 inventory、interference、adjacency、dimensional 等 gates，CLI 与 MCP 共用这一层。

干涉检测先用 bounding box 排除无关部件对，再对剩余部件运行 OCCT 布尔交并测体积。结果不仅包含碰撞部件，还可给包围盒、交体积及轴向移动建议。布尔计算出错会使 gate 失败，不当成“没有碰撞”。移动建议是局部几何诊断，不是整段运动的可行路径。

两个适用范围由源码写得很清楚：`kinematics.py` 实际是梁挠度、电机预算、皮带张力等静态计算；`disassembly.py` 的自动顺序主要按类别优先级和距中心远近排序，再沿径向／主轴分离。它们可做结构检查和爆炸图，不能据此认定已验证拔刀或无碰撞拆装路径。

可复用：**连接器放置、静态干涉、最近关系、结构化 findings**。对于我们自由生成装甲与武装的目标，零件生成和视觉演出仍由建模代码负责。

源码：[装配编译](https://github.com/sunnyday-technologies/CADCLAW/blob/d6d371b154abfa011f843ede9f6d150119ef42c4/cadclaw/assembly_compiler.py)、[Harness](https://github.com/sunnyday-technologies/CADCLAW/blob/d6d371b154abfa011f843ede9f6d150119ef42c4/cadclaw/harness.py#L70)、[干涉检测](https://github.com/sunnyday-technologies/CADCLAW/blob/d6d371b154abfa011f843ede9f6d150119ef42c4/cadclaw/interference.py#L162)、[kinematics](https://github.com/sunnyday-technologies/CADCLAW/blob/d6d371b154abfa011f843ede9f6d150119ef42c4/cadclaw/kinematics.py)、[disassembly](https://github.com/sunnyday-technologies/CADCLAW/blob/d6d371b154abfa011f843ede9f6d150119ef42c4/cadclaw/disassembly.py)。

### 2.3 text-to-cad-assembly：生成脚本、点选几何、URDF 预览

默认路线是 agent 写 `models/` 下的参数化 Python，再通过 CAD skill 的脚本显式生成 STEP 和 GLB／topology，React／Three.js viewer 显示它们。选中的实例、面、边和顶点可复制为 `@cad[...#o1.2.f12]`，再用 cadref 从 STEP 与派生选择数据取得几何事实，帮助定位后续编辑。

引用机制连接了“画面中选哪里”与“代码应该改什么”。不过 face／edge ordinal 是当前拓扑的句柄；官方 prompt-refs 文档明确要求拓扑改变后重新生成、重新解析，不能把它当作跨任意几何重建的永久语义 ID。

viewer 的 `jointAnimation.js` 实现关节值平滑与角度环绕，结合 URDF 运动学可预览各 link 的姿态。这提供了方便的动作观察入口；所读模块没有进行物理碰撞或受力验证。另一个具体例子是 `cad_asm/commands/verify.py`：它打印工作区 pending／done／error 和 checkpoint，最后返回 0；这个命令本身是进度汇总，并非几何正确性裁判。仓库还有其他 check／review 分支，需要按真实入口区分。

可复用：**生成代码→实体与可视资产→选取引用→局部编辑**，以及 URDF viewer。工程上应先选它的一条入口，不把默认 build123d skill、cad_asm 实验和另一套 FreeCAD pipeline 同时接进来。

源码：[默认工作流](https://github.com/MountainClimberJiwen/text-to-cad-assembly/blob/f0c768537e3d1ef6b9f8cd49618905ae5152f64d/README.md)、[引用有效期](https://github.com/MountainClimberJiwen/text-to-cad-assembly/blob/f0c768537e3d1ef6b9f8cd49618905ae5152f64d/skills/cad/references/prompt-refs.md)、[引用解析](https://github.com/MountainClimberJiwen/text-to-cad-assembly/blob/f0c768537e3d1ef6b9f8cd49618905ae5152f64d/viewer/lib/cadRefs.js)、[关节动画](https://github.com/MountainClimberJiwen/text-to-cad-assembly/blob/f0c768537e3d1ef6b9f8cd49618905ae5152f64d/viewer/lib/urdf/jointAnimation.js)、[verify 命令](https://github.com/MountainClimberJiwen/text-to-cad-assembly/blob/f0c768537e3d1ef6b9f8cd49618905ae5152f64d/cad_asm/commands/verify.py)。

## 3. 四者放在一起看

| 实现 | agent 主要写什么 | 执行与反馈 | 当前最适合借的部分 |
|---|---|---|---|
| AgentCAD | 2D 操作批次，或显式开启的 ezdxf 脚本 | DXF 事务、独立重读、结构化问题、图片、历史 | 修改原子性、回退、紧凑工具发现、状态与图片反馈 |
| CAD-Harness | build123d Python factory | 原生实体测量、需求覆盖、快照比较、Studio | 3D 代码、组件与测量的连接 |
| CADCLAW | 已有零件的装配 spec | STEP 编译、静态几何 gates、部件对诊断 | 连接器、装配放置与干涉检查 |
| text-to-cad-assembly | 参数化生成脚本与 URDF | STEP／GLB、几何引用、截图、关节预览 | 人和 agent 共享的几何定位与可视工作台 |

四套都可以由现成 coding agent 驱动。本文读到的这些运行路径本身没有更新生成模型权重；日志、检查与修订轨迹是以后组织训练数据的入口。

## 4. 对 cadjeagerbench 的实际建议

我建议先借 **CAD-Harness 的 source＋component＋measurement 思路**，加上 **text-to-cad-assembly 的几何引用／预览**；有精确装配问题时再用 CADCLAW 的连接器和检测。AgentCAD 最有价值的是运行时的状态、事务和反馈设计，其当前 2D 工具面不作为我们的 3D 主执行层。

保留 agent 直接写建模代码的入口，沿已有 GameCraft 制作经验继续追造型和演出质量。CAD 内核可负责需要精确布尔、孔、接口和间隙的部件；渲染和动作层负责装甲材质、动作节奏、镜头和 VFX。统一部件身份后，可以把几何测量反馈定位回对应生成函数。

最小验证选一个真正想做的武装展开片段：

1. 生成可编辑结构与动作代码，保留部件语义、参数与版本。
2. 原生执行并取得同步多视角画面、实际部件位姿与接合事件。
3. 对运动路径补连续／自适应碰撞检查，返回首次失败区间、部件对及局部观察。
4. 让同一个 coding agent 修改并重跑，检查造型和其他动作有没有被破坏。
5. 把输入、图片、执行反馈、代码修改和最终验收关联到同一版本；随后才转成 SFT／RL 样本。

这里新增的是我们需要的动态反馈，其他部分尽量用已有工具。先比较“直接写代码＋同样测量”与“通过额外操作层＋同样测量”，观察作品质量、成功率和调用成本，再决定需要包多厚的 harness。

## 阅读与复查记录

本轮固定了四个源码版本，所读关键文件保存在 `sources/`，提交号和文件哈希见 `source-manifest.json`。AgentCAD 文档中的操作数量与当前 README 有出入，本报告以实际调用路径解释行为，未拿文档数字当运行证据。作者实验仅用于理解其设计选择；这次交付属于源码分析，没有把它写成我们的部署或能力验证。
