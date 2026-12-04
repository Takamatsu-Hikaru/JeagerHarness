# JaegerHarness refinement

2026-11-04。依据用户补充的 [架构说明](../../../docs/references/jaegerharness-architecture-20261104.md)，继续采用：现有 coding agent + 薄工作流 + 机械 MCP + 共享项目后端；JaegerBench 独立定义任务、固定提交和评测。主控设计、集成与验收，代码继续由配置好的 Claude Code / DeepSeek 执行。

## 与当前实现对齐

| 目标 | 当前实现 | 后续动作 |
|---|---|---|
| MCP / CLI 共享后端 | 两者均调用 Runtime / Store | 保持同一版本和结果语义 |
| 源码、模型、运行、证据分离 | 源码副本、模型 revision、运动轨迹与检查已保存 | 补显式 revision 参数、独立 run id 与检查条件 |
| 稳定对象、树与跨分支关系 | 定义/实例分离，ports、relations、差分和失效传播 | 后续添加端口装配检查、候选集成 |
| 紧凑工具和按需证据 | 十个领域工具、摘要与文件路径、原生图像 | 后续添加产物分段读取与 job 查询 |
| 原生机械测量 | bounds / volume / distance / interference | 首轮补实际圆柱面、孔轴特征 |
| 多 agent 协作 | Codex 管理执行，tasks 记录模块接口和基线 | 增加候选版本及 expected-head 晋级 |
| 可复用组件包 | 可查询定义、版本、参数、ports、几何 | 增加源码、依赖、动作、检查条件的导出/引用 |
| 运行任务和取消 | 当前调用同步执行，外部 agent 测试队列有预算 | 后端 job 用独立 worker 进程，保存状态/取消结果 |

当前 v1 agent 任务队列保持冻结。Refine 在独立 Git worktree 实现，原生测试显式指向该 worktree；现有 D 盘 editable 安装和 MCP 配置继续指向 v1，避免把两轮结果混在一起。

## 第一批，已拆给 DeepSeek

### R1：固定版本和运行身份

保持现有工具兼容，向 Runtime、CLI、MCP 的 context / measure / observe / motion 增加可选 revision。显式指定后，整次操作从该 snapshot 读取几何、关系、状态，结果和检查写回该 revision；省略时在操作开始只读取一次 head。`expected_revision` 的乐观锁语义保留，不能与选择历史版本混用。

每次 motion 分配独立 run_id，重复 label 不覆盖旧轨迹或检查。结果记录 revision、drivers/输入摘要、单位与实际检查覆盖。测量与观察记录所用 revision 和姿态来源。这里只记录实际执行的精度与算法，不声明未做的检查。

验收：r2 改变尺寸后，显式对 r1 测量、截图、运动仍使用 r1；head 保持 r2；同名运行两个 run_id 和轨迹均可查询；CLI/MCP 参数与返回保持一致，旧调用仍可用。

### R2：原生圆柱面与孔轴测量

从重读且已应用姿态的 STEP / OpenCascade 实体提取轴线、半径、对象身份与内外表面分类。`cylinders` 查询所有圆柱面，`holes` 查询可确认的内圆柱面。返回使用的坐标系、单位与识别条件；无法确认时保留 unknown。圆柱面识别不自动证明贯通孔、螺纹或制造可行性。

验收：四孔板的四个孔轴和半径；实心轴的外圆柱面不被计为孔；平移/旋转及关节驱动后输出世界坐标正确；通过孔与盲孔的区分未实现时明确 not_checked。几何证据必须来自实际 STEP，不能读参数或 ports 代替。

两项的代码所有权分离：R1 负责 Runtime/Store/MCP/CLI，R2 负责几何 backend 与特征测量测试。两项完成后由主控集成检查、提交；当前队列结束后再选择完整版本进入下一轮 agent 验证。

## 后续顺序

1. 构建前固定源码和依赖，再执行；候选 snapshot 与 head 分离，expected-head 原子晋级。只修改一次运行状态时不创建设计 revision。
2. 统一 artifact_read / job_get / job_cancel；重计算进入独立进程，MCP 保持可查询和可取消。复用现有队列与存储机制，保持单个任务所有者。
3. 组件包：源码、参数、端口、运动/动作接口、依赖版本、适用范围、带条件的检查与预览。构建缓存和运行/验证缓存分开。
4. 多状态动作与集成检查：固定版本上定位首次失败时刻、受影响对象、局部姿态与证据。先支持机械机构，再接分离/对接、动力学与环境。
5. Three.js / Blender 读取相同对象身份、几何 revision 和轨迹；JaegerBench 固定提交与评测规则，开发反馈保留为后训练轨迹。

工具名称按现有接口渐进扩展；默认可经 mechanical 的 upstream 桥使用 AgentCAD。是否额外挂上游直连是客户端配置选项，不增加第二份机械事实源。
