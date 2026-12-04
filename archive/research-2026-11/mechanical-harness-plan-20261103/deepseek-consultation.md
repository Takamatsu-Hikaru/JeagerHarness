## 1. 路线选择：build123d 几何 + 关系执行薄层为主，FreeCAD 原生装配作为验证 oracle

我建议主线为：

**build123d 参数化零件 + 自维护关系图/状态机 + 轻量运动执行器 + 现有测量/预览链路**。FreeCAD 原生 Assembly 不作为日常可编辑装配源，而作为复杂关节与干涉的独立校验器。

理由来自现有代码事实：  
- CAD-Harness 的 geometry/component/measurement 工作流已经围绕 build123d/OCCT 建立，NEMA17 示例能直接测实际孔位、间隙和布尔交体积。  
- text-to-cad-assembly 的 STEP/GLB、几何引用、URDF 关节预览也更容易接 build123d 产物。  
- AgentCAD 的事务、版本、图片反馈可直接包在这一层外面。  
- 据材料，build123d `connect_to` 只是一次重新定位，不形成持久运动绑定；因此不能把它当运动真值。  
- FreeCAD 原生 Assembly 有 Revolute/Slider/Screw/Gears 和求解器，但如果把它作为主线，意味着 agent 要写 FreeCAD 装配 API，同时与现有 STEP/OCCT 测量、选择引用、渲染链路重新打通，成本和状态源都会变复杂。

更实际的是：第一版自实现少量闭式关节，如 fixed、revolute、slider、screw（位移 = 导程 × 转角）、gear ratio。这些足够台虎钳、腕甲、开盖等早期任务。齿轮组、丝杆、四杆等复杂约束，再把 FreeCAD 原生 Assembly 当作验证器，不把 FreeCAD 状态作为持久 truth。

### 最小 preflight

不要先搭平台。做一个三件式台虎钳：

- 底座、活动钳口、简化丝杆。  
- 关系图里定义 base fixed、jaw slider、screw joint。  
- 状态输入为丝杆转角或钳口位移，输出开/合位姿。  
- 测量：钳口平行度、导轨间隙、丝杆轴对中、开合极值、闭合时碰撞。  
- 再用 FreeCAD 对同一关系图做一次 assemble/solve，比较关节可达性和静态干涉。

这个 preflight 同时验证：几何重算、关系执行、状态驱动、测量、独立 FreeCAD 校验。

## 2. tree、关系、状态、缓存、稳定 ID 的协同

关键原则：**关系图是唯一运动/装配 truth；几何代码和缓存文件是派生 artifacts。**

建议形成三层独立但互相引用的数据：

1. **Containment tree**：`comp://vise/base`、`comp://vise/jaw`。只管零件归属，不直接包含运动关系。  
2. **Mechanical relation graph**：`joint://vise/guide_slide`、`joint://vise/screw` 连接跨树零件，描述自由度、方向、导程、齿轮比等。  
3. **State machine**：`state://vise/open`、`state://vise/closed`，存关节目标值和切换条件。切换条件独立表达，不塞进 tree。

稳定 ID 规则：

- 零件用语义 ID，不用文件路径或 OCC 拓扑序号。  
- 面/边引用用 `component ID + named datum/sketch/feature`，或几何谓词，如“法向 + 质心最近面”。  
- raw face ordinal 只能作为短期选择引用，重建后必须重新解析。材料中 text-to-cad-assembly 的 face/edge ordinal 也有同样限制。  
- 几何缓存 key 建议为 `part_id + param_hash + code_version`；位姿缓存 key 为 `state_id + relation_hash`。  
- 依赖变化只重算受影响零件和下游关节，不整树重建。

修改事务可借用 AgentCAD 模式：锁定工程 → 预验证 → 内存执行 → 独立重读几何 → 原子替换 → 返回 diff、版本、首次失败区段。Viewer 只读同一关系图和缓存，不在 viewer 里再存一套运动状态。

MCP 调用建议保持紧凑：`get_context(comp_id)` 返回局部 tree、连接关节、最近验收结果；`apply_change(expected_rev, changes)` 返回 diff + 失败定位；不要每次返回整棵树和所有图片。

## 3. 首个 demo 与第二个 demo

### 第一个：简化台虎钳

选台虎钳而不是齿轮组，因为它同时含 slider 和 screw，能直接覆盖“参数化零件 → 运动副 → 装配 → 修改”的最小闭环。

关键实测：

- 钳口开合行程是否满足目标。  
- 活动钳口与导轨的实际间隙，用 `measure_shape_clearance` 一类几何函数，不只看参数写没写对。  
- 丝杆轴与螺母孔轴是否重合。  
- 闭合/最大开状态是否有碰撞或分离。  
- 修改导程后，开合极值是否正确更新。

故意错误设计：

1. 导程符号写反，使钳口反向运动。  
2. 导轨偏移，导致半行程干涉。  
3. 把 `connect_to` 当持久运动绑定，只初始位置正确，状态切换后不变。  
4. 面法向错，导致钳口不平行，但 STEP 看起来没问题。  
5. 改底座尺寸后未声明依赖，活动钳口没有重新生成。

这些错误能直接检验：局部修改是否只重算相关零件、测量是否能定位、反馈是否给出具体 joint/component。

### 第二个：腕甲展开

从台虎钳自然演进：底座换成前臂环/腕座，活动钳口换成两片弧形甲叶，丝杆驱动改成拨片/齿扇或四杆机构。关系图继续复用 slider/revolute/gear 这些节点，新增 `state://wrist_armor/closed`、`open`、`deploying`。

新增关键验证：

- 闭合时甲叶无自交。  
- 两片甲叶铰链轴左右对齐。  
- 展开轨迹扫过区域与手腕/手背无碰撞。  
- 齿轮或拨片传动误差在可接受范围。  
- 三/四分之一视角动作截图，给多模态模型做视觉反馈。

造型和演出可以延续 GameCraft 的 actor/attachment/state 思路，但几何尺寸、干涉、运动范围仍走 CAD 测量。

## 4. 如何验证 harness 增益

同模型、同预算条件下做对照组：

- 组 A：只给 build123d 代码入口 + 最终截图。  
- 组 B：给关系图、局部 context、独立测量、失败定位、版本恢复。  
- 任务相同，都用同一个模型版本、相同温度、相同 token 预算上限。  
- 指标不只看“是否完成”，而是：首次成功次数、失败定位精度、达到可验收几何所需迭代数、修改 A 后对 B 的回归数、最终独立复测通过率、token/call 消耗。

用上述故意错误作为标准任务，例如“修正导程方向，并保持闭合无碰撞”。如果 harness 组没有显著降低定位成本或减少回归，就削减工具面，而不是继续加测量、物理或 agent 协作。这样能区分是 harness 增益，还是靠多做工程掩盖问题。

## 5. 五个最容易走弯路的设计选择

1. **把 FreeCAD 原生 Assembly 变成第二个可编辑装配源**  
   替代：FreeCAD 只做验证/导出，关系图是唯一装配 truth。

2. **用 OCC face/edge ordinal 做永久引用**  
   替代：永久 ID 用 `component + named feature/datum/geometric predicate`，ordinal 只做短期选择，重建后重新解析。

3. **一开始做全物理模拟、PDM、多 agent 平台**  
   替代：先做一个机制 + 轻量关系执行器 + 几何测量；力和电机预算以后只作为显式约束加入，不引入完整物理引擎。

4. **每次 MCP 调用返回整棵树、所有状态和所有截图**  
   替代：discovery/local context 模式，先给局部关系图和最近 diff；图片按需返回，报告首次失败区段。

5. **把 `ok:true`、参数写对、viewer 动画当验收通过**  
   替代：每次 solve 后重新从 STEP/BREP 读几何，独立运行测量、干涉和约束检查；返回 expected/actual/deviation 与责任 joint/component。

这样最终产生的 journal 会自然包含：输入、关系图版本、修改、测量结果、视觉反馈、是否接受。这正是以后转 SFT/RL 轨迹的基础，不必现在另设计整套标注体系。