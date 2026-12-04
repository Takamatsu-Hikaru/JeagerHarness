# Mechanical harness → JaegerBench：本轮任务

用户希望以成熟开源 CAD、机械计算和已有 harness 为底座，形成供 Codex / Claude Code 使用的外部机械设计环境。成熟能力直接复用，有缺口的环节再实现。

能力路径：参数化零件 → 转轴/滑轨/齿轮/丝杆等运动副与传动 → 台虎钳/千斤顶等功能装配 → 电机/控制/车辆 → 手甲、袖箭外形道具、折叠玩具、开盖、武装展开、组合拆分 → Jaeger 场景。

第一目标同时包含新建、修改、拆分、复用、逐步组装、好看的造型与动态表达。包含关系 tree、跨组件机械关系、状态与切换条件需要独立表达。缓存零件、稳定身份、测量、视觉反馈、修改追踪、局部上下文和多 agent 模块协作都服务这条制作过程。Three.js 与 Blender 是后续展示/制作 scope。最终接回多模态 coding 后训练；本轮不启动训练，不设计完整数据标注体系。

本轮可只做调研和落地计划，不要求部署 CAD。不要为了新颖性反复声明已有工作没做什么；说明可以拿什么、怎么接、还需实现什么。用户认可审美偏好可以有 bias。不要把宏大新 agent 平台、全套工业 PDM 或全物理模拟作为起点。

已读四套 harness 的固定版本在 ../cad-harness-audit-20261103/；REPORT.md 有源码链接。当前 AgentCAD 主要 2D；CAD-Harness 是 build123d / OCCT 测量与版本工作台；CADCLAW 是 STEP 零件连接器装配与检查；text-to-cad-assembly 有参数代码、零件目录、CAD 引用、URDF 预览。

关键新证据：FreeCAD 原生 Assembly 有 Fixed/Revolute/Slider/Ball、RackPinion/Screw/Gears/Belt 及求解能力，官方教程直接用台虎钳。build123d 有装配树和关节接口，但其 connect_to 文档明确为一次重新定位，不自动形成持久运动绑定。因此须比较“直接驱动 FreeCAD 原生装配”与“build123d 几何 + 关系执行薄层”的总代价。

交付：成熟组件与源码依据、推荐执行路线、包含树/关系/状态/零件缓存/版本机制、紧凑 MCP 调用、GameCraft 可迁移方法、多 agent 工作协议、从真实小闭环到 JaegerBench 的 demo 和验收计划，以及后训练轨迹如何自然产生。
