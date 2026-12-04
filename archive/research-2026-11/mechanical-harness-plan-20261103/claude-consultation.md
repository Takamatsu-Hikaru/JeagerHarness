已读毕 brief、REPORT、SKILL 与三份 playbook，并抽查 CAD-Harness `measurements.py`/`workflow/runner.py`/`operations.py`/`ARCHITECTURE.md` 与 CADCLAW `assembly_compiler.py`/`assembly-spec.md`/`harness.py`，另做了两次有限联网核查。下面按"源码事实 vs 我的建议"分开表述。

## 0. 先钉死的事实（有路径/链接依据）

- **CAD-Harness 只提供四类有界几何测量**（解析圆柱选择、平行孔阵、两体最近距离+布尔交体积、定向材料弦），不做通用特征识别，也不做运动学。空样本/歧义样本不能 pass（`measurements.py:337-540`、`ARCHITECTURE.md` "Geometry measurements"）。
- **CAD-Harness 的 export 会重放校验并比对 BREP fingerprint 再交付**，杜绝"验一版、交另一版"（`workflow/runner.py:408-424`）；`compare` 把每个变更叶子标为 significant/tolerated/accepted。
- **CADCLAW 的装配语义是 connector frame + `place_relative_to` 的 datum 链求解**：`lock: frame`=三轴座位、`lock: axis`=单轴交接，拓扑序求解，环/缺 frame 以 finding 报出而非抛错（`assembly_compiler.py:648-811`、`assembly-spec.md`）。它输入 STEP 零件、不生成几何；`kinematics.py` 是梁挠度/电机预算/皮带张力等静态计算，`disassembly.py` 是按类别优先级+径向/主轴分离的爆炸图启发式，二者都不是运动规划。
- **text-to-cad-assembly 的 face/edge ordinal 是当前拓扑句柄**，拓扑重建后失效，不能当持久语义 ID（`prompt-refs.md`）。
- **FreeCAD 原生 Assembly 官方确实具备 Fixed/Revolute/Cylindrical/Slider/Ball/Distance/Parallel/Perpendicular/Angle/RackPinion/Screw/Gears/Belt 及求解**，官方 wiki 的台虎钳教程直接演示 Screw 关节（pitch radius 5mm）+ Slider 限位（−77/−7mm）。**build123d 官方文档明确 `connect_to()` 是一次性重定位、不形成持久绑定**；Rigid/Revolute/Linear/Cylindrical/Ball 关节要放进 Compound 才随父级保持层级。

## 1. GameCraft：进 skill 还是进 runtime

**进 skill（方法/诊断清单，文字即可）**
- `trajectory.md` 的"阶段→事件→状态/呈现/分支/证据问题/失败回退点"表：直接改写为"展开/开盖/拆装/组合"的机械动作轨迹模板。
- `character-animation.md` 的"失败→回哪层"表（比例轮廓 / 支撑接触 / 准备-发力-恢复 / 方向性响应）：映射成机械的"底座→运动副→驱动参数→状态切换→造型"层级诊断表。
- `experience-qa.md` 的**四个判断分开**（功能/因果/呈现/性能）与"匹配信号与结论"表：作为 harness 的验收口径，写进 MCP 工具的 usage 说明。
- `SKILL.md` 的节点协议 **diagnose→implement→observe→revise/pass，实现≠通过，未观察节点保持 open，父节点只在关键子节点+组合体验通过后 pass**：这是工作流约定，进 agent 指令。

**进 runtime（需要可执行、可回放、可给模型反馈，文档做不到）**
- "actual observation"：同步多视角截图/序列、部件位姿、接合事件、连续碰撞区间——必须有证据通道。
- 节点/证据/版本绑定：requirement→观察条件→哈希→结果（对应 CAD-Harness 的 brief/requirements/evidence）。
- fail-closed 状态门：checked / not_checked / error 三态、空 gate 显式 fail（`harness.no_gates_configured`、"无空样本可 pass"）。
- 修改保护与回退点：AgentCAD 的事务 + CAD-Harness 的 revise 冻结/比对。

一句话：GameCraft 的"制作判断与分层诊断"进 skill，其"证据采集、状态门、版本绑定、回退"必须进 runtime。

## 2. 成熟实现：直接用 vs 借设计；FreeCAD Assembly vs build123d

**可直接用/薄封装**
- CAD-Harness `measurements.py` + `operations.py` 的 measure/snapshot/compare/verify/export：作为**零件级静态几何证据层**直接用；`measure_shape_clearance`（距离+交体积+最近点）和 hole-pattern 尤其对口。
- CAD-Harness `workflow/runner.py` 的"冻结 brief、修订哈希、需求漂移检测、父子修订、export 重放比对 fingerprint"：整套借，其 build123d factory 契约已定义清楚。
- CADCLAW 的 interference（bbox 粗筛 + OCCT 布尔交）与 findings 结构化：直接借思路和 gate 分级。

**只借设计、要自写**
- `place_relative_to`/connector frame 语义：照搬（它输入 STEP，我们要生成零件，执行层换成 build123d 或自写薄层）。
- 运动学/轨迹/连续碰撞/状态切换：四套都没有真运动绑定，这是我们要补的"关系执行薄层"。
- 好看造型/材质/动作节奏/镜头/VFX：不在 CAD harness，属 Three.js/Blender 层。

**FreeCAD 原生 Assembly vs build123d（建议）**
不二选一，而是分层：**build123d 作为零件几何与静态测量的主内核**（纯 Python、agent 好写、CAD-Harness 已打通身份/测量/修订）；**FreeCAD 原生 Assembly 作为运动副与传动的第二内核/oracle**（求解器与齿轮/丝杆/齿条副 agent 手写不稳，适合当关系正确性的裁判，尤其台虎钳正落在你的能力路径上）。递进路线：Demo1 单零件静态测量（build123d）→ Demo2 关系薄层做 revolute/slider/screw 采样验证（build123d 几何 + 自写执行）→ Demo3 用 FreeCAD 台虎钳/齿轮做跨内核回归锚点。**不要**把两个 B-Rep 内核在同一进程混用（双身份、双导出、双测量），AgentCAD ADR 也提示额外封装层会改变调用成本。

## 3. 最小一致性协议

- **身份**：stable `component_id` + role + parameter，跨修订不变；身份是语义 ID，绝不用拓扑序号（text-to-cad 的 face ordinal 是反例）。
- **tree**：parent/child + 绝对或相对放置，所有实例最终解析为绝对 transform 再落几何；禁止同时给 transform 又给相对放置（单一真相源，见 assembly-spec 的 `lock` 约束）。
- **跨支关系**：与 tree 分离的关系表 `{id, type, frames/axes, params(pitch/limits), state}`，引用 component_id 与 frame id。树管"谁属于谁"，关系表管"谁约束谁"。
- **状态切换**：state=离散配置（闭合/展开/锁定）+ 参数进度（angle/position）；状态只能由关系/事件驱动，呈现层从同一状态采样位姿（trajectory 的"游戏状态拥有规则，呈现采样"）。
- **零件缓存**：以 `(source 内容哈希, variant, 参数)` 为 key；CADCLAW `SourceGeometryContext`/`GeometryShapeCache` 与 CAD-Harness 的 BREP fingerprint 可借鉴。缓存命中≠有效，验证前重读源哈希；局部修改只失效受影响分支（父变→子树失效），不全局重建。
- **局部修改**：一次 revision=一次事务：冻结 brief+source 哈希→执行→只重测受影响组件/关系→diff 落组件/关系/参数三层→export 只交付刚验证的实体。

## 4. 三个递进 demo（实际发生 / 怎么测 / 错误回哪层）

**Demo1 参数化零件（安装板/甲片）**：agent 写 build123d factory，载入后测量孔数/孔径/孔位/间隙/厚度。应发生：组件身份稳定，测量返回 success/no-match/ambiguous 三态带 features+diagnostics。测：真实几何检查（孔数、bolt circle、间隙>0），不比对 Python 参数；改一个参数后 compare 只在对应组件/参数变化。错误回层：NO_MATCH/AMBIGUOUS→回"选择器过宽或特征非解析圆柱"，改选择器或模型，不许调阈值把失败洗成通过；fingerprint 不一致→回源重建，不手改导出物。

**Demo2 运动副（转轴+滑轨/丝杆，或开盖铰链）**：关系表声明 revolute/slider，关系薄层采样全程位姿，用 clearance/连续碰撞扫全行程。应发生：全程无干涉或给出首次失败区间+部件对+最近点；极限位有明确限位。测：多采样帧多视角图+距离序列。错误回层：joint 引用不存在 frame 或有环→CADCLAW 式 finding 回关系表；布尔交报错→当 error，不当"无碰撞"；"铰链转 90° 两块板穿模"→回碰撞/限位层；"运动对但难看"→回造型层（character-animation 回退表）。

**Demo3 功能装配（台虎钳/齿轮-齿条开合）**：多件按 FreeCAD 台虎钳语义装配，Screw 副带动 MovableJaw 在 Slider 限位内平移。应发生：驱动 crank 时 jaw 平移且受 −77/−7 限位，齿轮/丝杆按传动比同步。测：FreeCAD Assembly 求解作 oracle（或自写采样核对传动比）；多视角+动画+接合事件。错误回层：传动比不对→回 Screw pitch；限位被穿透→回 Slider limits；拆装顺序错→disassembly 只作爆炸图启发，回真实轨迹采样。

三个 demo 的"测"都落到：什么证据、什么判定、未观察项显式 pending，不自动 pass。

## 5. 过度架构 / 弱验收 / 回到 JaegerBench

**过度架构风险**：双内核同进程混用；把 CADCLAW STEP 库、text-to-cad 的 cad_asm、FreeCAD pipeline 三条入口全接；提前做通用特征识别/全局壁厚/通用约束求解器/PDM（CAD-Harness 明列 out of scope）；给 agent 加规划模型（AgentCAD discovery 只是词项检索）。
**弱验收风险**：只看返回 ok 不看 `validation.passed`（AgentCAD 的坑）；把"参数写对"当几何通过（CAD-Harness 坚持重算几何）；把静态单帧当运动验证、把 bbox 移动建议当可行路径（CADCLAW 局限）；把"有图/有 viewer 页面"当模型看过图；用打分饱和当完成（GameCraft：scorer saturation 不是完成）。
**对策**：每项验收绑定证据类型，未观察项显式 pending，失败必须给出回哪层。

**回到 JaegerBench 本位**：好看模型 + 动态机械设计 + 后训练是目标，harness 只负责"稳定身份、几何/运动证据、版本与回退"；造型、材质、节奏、镜头、VFX 不能被测量替代。后训练轨迹自然产生的前提是：把（输入→代码→执行反馈→图片/位姿/接合事件→修改→最终验收）按版本关联成完整记录——CAD-Harness runner 的 brief/revision/evidence 已给出骨架。最小闭环先跑 Demo2/3 的"武装展开片段"，用同一个 coding agent 修改重跑、验证造型与动作未回归，再谈 SFT/RL 样本。

Sources:
- [FreeCAD Assembly Workbench（含台虎钳教程）](https://wiki.freecad.org/Assembly_Workbench)
- [build123d Joints 文档](https://build123d.readthedocs.io/en/stable/joints.html)
- [build123d issue #151：父关节更新时子件位置](https://github.com/gumyr/build123d/issues/151)
- [CAD-Harness](https://github.com/jasonshaw0/CAD-Harness)、[CADCLAW](https://github.com/sunnyday-technologies/CADCLAW)、[text-to-cad-assembly](https://github.com/MountainClimberJiwen/text-to-cad-assembly)、[AgentCAD](https://github.com/lizaixi01/AgentCAD)