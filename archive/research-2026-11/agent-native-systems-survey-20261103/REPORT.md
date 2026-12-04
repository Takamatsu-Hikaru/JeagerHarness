# AgentCAD 的研究贡献，以及面向 AI 的 OS 与 harness

调研日期：2026-11-03。本文中的 AgentCAD 指 **lizaixi01/AgentCAD**。

**我的判断：AgentCAD 有清楚的工程系统价值，也有发展成系统研究的空间。它目前最突出的贡献是把 CAD 编辑、真实几何检查、视觉反馈和持久修改组织成供 agent 使用的工作环境。MCP、事务、检查点、工具搜索等单项机制已有成熟先例；研究贡献要从它们如何共同改变设计行为、任务能力和成本中提炼。**

你说“落地和对接好业界也是好的工作”，我同意。产品可用性、生态贡献和研究发现可以一起推进。我们可以沿用成熟软件和 agent，把机械设计这条工作链做扎实，再用实际结果选择论文主张。

## 1. 怎样评价 AgentCAD 的 novelty

### 已经成立的工程贡献

我们此前读过的固定源码显示，它提供统一的 MCP/CLI/Python/HTTP 入口，以持久实体引用定位图纸，在一次修改中处理版本前置条件、操作执行、检查、diff、检查点和 journal，并把图片交回外部 agent。下一会话可以读取此前的修改并撤销。

它的独立验证器重新读取文件，重测尺寸与需求，把问题指向相关实体。这样“模型说改好了”之后，还有一套可以直接执行的检查与修订路径。CAD 专业语义进入了工作环境，模型不必每次自己重新拼这些工程环节。[项目说明](https://github.com/lizaixi01/AgentCAD/blob/0b8a5a0c50af707782cc340c2596a785bce4575f/README.md)、[事务执行](https://github.com/lizaixi01/AgentCAD/blob/0b8a5a0c50af707782cc340c2596a785bce4575f/src/agentcad/service.py)、[独立验证](https://github.com/lizaixi01/AgentCAD/blob/0b8a5a0c50af707782cc340c2596a785bce4575f/src/agentcad/validate/__init__.py)

### 单项机制与系统贡献分开判断

| 候选主张 | 现有工作的覆盖 | 我对 AgentCAD 的判断 |
|---|---|---|
| 为 agent 设计软件接口 | SWE-agent、AgentOccam、AXIS、DMI 已系统研究接口/观察/动作设计 | 方向成立，CAD 中还需提炼具体接口原则和效果 |
| 持久状态、日志、恢复、版本 | 通用工作流、LangGraph、AgentFS、Managed Agents 已有实现 | 作为基础组件直接复用；领域对象与证据的版本语义值得做细 |
| 按需工具发现与减少上下文 | MCP 生态、Cloudflare Code Mode、Anthropic 已公开方案 | 很有用，单独作为核心新机制的空间较小 |
| 真实几何检查和反馈修订 | CAD 系统本身已有几何计算，其他 CAD harness 也已接测量/验证 | 价值在于检查如何进入 agent 的行动与长期修改过程 |
| 一套完整、可交付的 agent CAD 环境 | 需要把领域对象、执行和工作流一起做好 | 这是当前最有辨识度的整合贡献，可用任务与用户证据进一步支撑 |
| 为什么同一封装对不同模型/任务有相反效果 | 作者已有正负对照，但机制分析与覆盖有限 | 这是很值得继续做的实证研究问题 |

“系统由已有组件构成”不妨碍产生研究贡献。关键是抽象怎样改变原来的工作方式，以及实验是否解释了这种改变。SWE-agent、OpenHands 和后文 DMI 都是直接先例。

### 现有实验支持到哪一步

AgentCAD 作者公开的实验报告包含耗时、跨会话撤销、工程图编辑，以及历史三维对照。其 100 个 BenchCAD 任务中，Claude Code 通过封装的平均 IoU 为 0.745，原生代码为 0.682；Codex 则为 0.876 对 0.918。报告还记录封装约增加一倍输入 token，部分任务只重复 2–3 次。这些都是作者实验，本次没有复现。[原始实验报告](https://github.com/lizaixi01/AgentCAD/blob/0b8a5a0c50af707782cc340c2596a785bce4575f/docs/benchmarks.md)

这些证据使一个问题变得很具体：**harness 应接管哪些机械性工作，又应给模型保留多大的原生代码表达空间？** 不同模型对工具、代码和操作粒度的熟悉程度不同，接口也会改变迭代成本。它可以成为论文里的主要研究问题，而不必把“接了很多工具”作为主张。

截至本轮查询，我没有找到 lizaixi01/AgentCAD 对应的正式论文或会议接收记录。当前判断依据是其开源实现与作者实验。

因此，**我把它当前的新意判断为以领域系统设计为主、通用机制新意有限；值得作为系统/工具研究继续推进。** 当前最适合发展的研究假设是：由 CAD 运行时维护对象、修改和几何证据，能否在多轮、跨会话的设计中改善 agent 的修订策略与完成能力。仓库已经实现了相关环节，收益机制还需要更完整的轨迹分析与对照来建立。

## 2. “面向 AI 的 OS”覆盖了几种不同工作

| 层次 | 系统负责什么 | 代表工作 | 与我们的关系 |
|---|---|---|---|
| agent 服务与资源运行时 | 模型/工具资源、调度、会话、内存、隔离和恢复 | AIOS、Agno AgentOS、Managed Agents、AgentFS | 可复用基础设施；当前机械项目主要使用已有宿主能力 |
| 现有 OS 与应用的 agent 接口 | 结构化状态、原生 API、GUI 操作、应用间协调 | OS-Copilot、UFO²/³、AXIS、DMI、Agent S | 解释如何把成熟应用变成 agent 易用的工作环境 |
| 领域工作台与 harness | 领域对象、执行、局部观察、专业检查和修改 | SWE-agent、OpenHands、AgentCAD、CAD-Harness | 最接近我们应做的层次 |
| 评估与训练环境 | 初始化、任务执行、状态评分、轨迹、并行实验 | AppWorld、Harbor、AgentGym-RL | 接入 JaegerBench 与后训练，减少另起一套实验框架 |

AIOS 在现有系统之上提供 agent kernel 与 SDK；Agno 的 AgentOS 是基于 FastAPI 的服务运行时；UFO² 把 Windows 原生能力与应用 agent 组合起来。它们承担的职责不同，比较时应看具体接口、状态和执行机制。

## 3. 已发表工作中，最值得看的先例

| 工作与作者 | 已核实发表状态 | 核心机制 | 对当前工作的启发 |
|---|---|---|---|
| **SWE-agent — Yang et al.** | **NeurIPS 2024 主会** | 专为 agent 设计文件查看、搜索、编辑、lint 与反馈 | 软件接口本身可以成为研究对象，需要观察行为与消融。[论文](https://proceedings.neurips.cc/paper_files/paper/2024/hash/5a7c947568c1b1328ccc5230172e1e7c-Abstract-Conference.html) |
| **AppWorld — Trivedi et al.** | **ACL 2024 主会长文** | 多应用 API、交互代码执行、基于真实环境状态的测试与副作用检查 | 高质量环境与验证体系能形成资源/系统贡献。[论文](https://aclanthology.org/2024.acl-long.850/) |
| **OpenHands — Wang et al.** | **ICLR 2025 主会** | 统一 actions/observations、执行环境和可扩展软件 agent 平台 | 把底层执行与 agent 策略分开，支持不同任务与实现。[论文](https://proceedings.iclr.cc/paper_files/paper/2025/file/a4b6ad6b48850c0c331d1259fc66a69c-Paper-Conference.pdf) |
| **AgentOccam — Yang et al.** | **ICLR 2025 主会** | 对齐并简化观察/动作空间，压缩页面表示与历史 | 更合适的接口可以直接改变效果，值得比较操作粒度和观察内容。[论文](https://proceedings.iclr.cc/paper_files/paper/2025/file/f2c6e459b95694a24ac69c469a4ee746-Paper-Conference.pdf) |
| **Agent S — Agashe et al.** | **ICLR 2025 主会** | 计算机交互、经验增强规划与层次化任务执行 | 复杂操作中的检索、分解和视觉闭环。[论文](https://proceedings.iclr.cc/paper_files/paper/2025/file/394c7c30ea87b5c3521b4d9e9d419071-Paper-Conference.pdf) |
| **AIOS — Mei et al.** | **COLM 2025 主会** | 把 LLM 调度、上下文、记忆、存储与工具管理从 agent 应用中分离 | 运行时可以提供稳定服务，并用并发、效率和扩展性来验证。[论文](https://arxiv.org/html/2403.16971v5)、[正式目录](https://proceedings.colm.cc/paper_files/paper/2025) |
| **AXIS — Lu et al.** | **ACL 2025 主会长文** | API 优先的应用操作，自动探索并扩充应用能力 | 面向应用提供方改造接口，并与真实用户工作流相连。[论文](https://aclanthology.org/2025.acl-long.381/) |
| **DMI — Wang, Li, Chen** | **EuroSys 2026 主会** | access/state/observation 三类声明式原语，分开语义规划与确定性交互 | “为 LLM 用户重新设计接口”可以成为系统论文。[论文](https://arxiv.org/abs/2510.04607)、[正式接收目录](https://2026.eurosys.org/papers.html) |
| **UFO² — Zhang et al.** | **TMLR 2026** | Host/App agents、UIA/视觉感知、GUI/API 混合执行与多动作机制 | 深入 OS 和成熟应用形成完整系统；扩展到跨设备已有 UFO³。[发表信息](https://www.microsoft.com/en-us/research/publication/ufo2-the-desktop-agentos-2/?lang=ja)、[实现](https://github.com/microsoft/UFO) |
| **AgentGym-RL — Xi et al.** | **ICLR 2026 主会** | 跨环境、多轮 RL 的训练/执行框架 | 后续把机械任务作为环境接入，先复用运行与训练接口。[论文](https://arxiv.org/abs/2509.08755)、[正式版 PDF](https://openreview.net/pdf/d8e15fc2cabf98ead8ffbe0d8e6ad1b2764a3d28.pdf) |

OS-Copilot（Wu et al.）也是较早的 OS/应用通用 agent 工作，官方仓库明确记录 **ICLR 2024 LLM Agents Workshop** 接收，本文按 workshop 记录。[项目](https://github.com/OS-Copilot/OS-Copilot)

### 三篇与 AgentCAD 最贴近

**SWE-agent：把 agent 当软件用户来设计。** 它研究观察窗口、搜索、编辑与反馈如何改变 agent 的行动。我们可以相应研究：模型看到全部实体、局部部件关系，还是具体几何问题时，如何选择下一次设计与修改。[ACI 与消融](https://arxiv.org/html/2405.15793v3)

**AXIS：成熟应用的原生能力可以被重新组织。** 它优先使用 API，减少繁琐 UI 动作，并做了 Word 场景的人机任务评估。对我们，“把 FreeCAD 接给现有 agent，并真正完成工程工作流”本身就是可评估的系统路线。[AXIS](https://aclanthology.org/2025.acl-long.381/)

**DMI：声明目标，由运行时处理确定性机制。** 它面向现有 GUI 提供 access、state、observation，利用可访问性机制分离高层规划与低层操作，不要求改应用源码。机械版可以借这个原则：模型声明需要哪种运动关系、要达到怎样的状态，由现成 CAD 求解与工具回报实际状态。具体机械接口和效果仍需要我们实现、验证。[DMI 论文](https://arxiv.org/abs/2510.04607)、[开源实现](https://github.com/dmi-interface/DMI)

## 4. 系统领域也在形成正式讨论

AgenticOS 第一届 workshop 于 **2026-03-23 与 ASPLOS 2026 同期举办**，第二届于 **2026-09-29 与 SOSP 2026 同期举办**。它们明确讨论面向 agent 的 OS 原语、调度、隔离、状态、可观测性与经验报告。[第一届](https://os-for-agent.github.io/asplos-2026.html)、[第二届](https://os-for-agent.github.io/)

第二届 keynote 的主题是 “The Harness Wars: Why Agents Need a POSIX Before a Kernel”。其议题把注意力放在运行时对作用、状态、组合和意图承担什么契约。对我们很实际的对应是：一次修改究竟影响了什么、证据对应哪个版本、组件组合后哪些关系仍应成立，以及中断恢复后能否继续。这些问题能落到可执行机制与轨迹证据。

workshop 与主会分别记录。DMI 的 EuroSys 接收是独立核实的主会实例，不能从 workshop 同期关系推导其他项目的主会身份。

## 5. 业界正在把哪些环节做成熟

| 实现/工程材料 | 已有机制 | 我们怎么借 |
|---|---|---|
| **Anthropic Managed Agents，2026-04** | 分开 session log、harness 与 sandbox，恢复时从持久事件继续，按需连接执行环境 | 工程状态和事件留在机械 runtime，宿主 agent 可替换、上下文可重建。[官方说明](https://www.anthropic.com/research/managed-agents) |
| **Anthropic long-running harness，2025-11** | 初始化、功能记录、进度、版本、跨上下文继续工作与实际验证 | 把制作进度连接到可复测作品状态。[官方说明](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents) |
| **Anthropic Code execution with MCP，2025-11** | 按需获取工具定义，在执行环境处理数据，再返回少量结果 | 关系/几何查询在 CAD 端计算，模型按需取得局部结果。[官方说明](https://www.anthropic.com/research/code-execution-with-mcp) |
| **Cloudflare Code Mode，2025-09 / 2026-02** | 把工具变为可编程 API，用 search/execute 组织大量能力 | 保留原生代码表达，减少成串的小工具往返。[2025 实现](https://blog.cloudflare.com/code-mode/)、[2026 实现](https://blog.cloudflare.com/code-mode-mcp/) |
| **OpenAI Harness engineering，2026-02** | 让代码、应用状态、日志与验证可被 agent 读取，持续维护可执行反馈 | 工程投入集中在环境可理解性、验证与稳定生产流程。[官方说明](https://openai.com/index/harness-engineering/) |
| **LangGraph** | checkpoint、thread state、store 与恢复相关接口 | 需要外层自定义编排时可复用；CAD 领域对象与求解状态仍由对应 runtime 管理。[官方文档](https://docs.langchain.com/oss/python/langgraph/persistence) |
| **AgentFS / Turso（仓库标注 Beta）** | SQLite 中的 filesystem、KV 与 toolcall 记录，可查询、搬移、快照 | 借持久数据与日志组织；大几何和渲染资产可继续存文件并由索引引用。[实现](https://github.com/tursodatabase/agentfs) |
| **Agno AgentOS** | FastAPI agent 服务、会话存储、MCP、tracing、调度等能力 | 需要服务化时可选现成运行层；它的“OS”主要指 agent 服务平台。[官方文档](https://docs.agno.com/agent-os/introduction) |
| **Letta** | 跨会话状态与记忆、云端执行、上下文和计算环境的分离 | 借状态生命周期与可继续工作能力。[状态定义](https://docs.letta.com/v1-sdk/concepts/stateful-agents)、[记忆](https://docs.letta.com/configuration/memory) |
| **Harbor** | sandbox 任务、不同 agent/model、并行评估和优化 | JaegerBench 批量任务与训练集成候选，作品级执行后再对接。[官方文档](https://www.harborframework.com/docs) |

这些项目证明有明确的工程需求；具体收益要按各自任务和计量口径看。Cloudflare 的 schema token 案例、Managed Agents 的服务延迟与 AgentCAD 的 CAD 编辑耗时，不是同一项指标。

## 6. 最近半年：harness 正接到训练与自动设计

| 工作 | 截至本轮核实的状态 | 实际研究对象 | 对我们的启发 |
|---|---|---|---|
| **Harness-1，Jiang et al.，2026-06** | arXiv 预印本 | 显式外部搜索状态、证据池、验证记录与预算化上下文；在这套环境中训练搜索策略 | 领域运行时与模型训练共同设计，有很直接的先例。[论文](https://arxiv.org/abs/2606.02373) |
| **Self-Harness，Zhang et al.，2026-06，8 月修订** | arXiv 预印本 | 从轨迹挖失败，提出较小 harness 修改，回归测试后接受 | 从真实失败改工具与工作流，而不是先堆完整平台。[论文](https://arxiv.org/abs/2606.09498) |
| **RHO，Pan et al.，2026-06，8 月修订** | **Findings of EMNLP 2026** | 利用既有轨迹、重新求解和自偏好优化 harness | 可以研究低标注反馈下的改进，但需保留我们已有的实际机械检查。[正式论文](https://aclanthology.org/2026.findings-emnlp.2439/) |
| **HarnessDev，Wu et al.，2026-09** | arXiv 预印本 | 让模型创建和演化模型外部 harness | 泛化的 harness 自动设计已有研究，机械领域先从实际制作需求切入。[论文](https://arxiv.org/abs/2609.01437) |
| **Harness-Zero，Ye et al.，2026-09** | arXiv 预印本 | 用优化后的 harness 指导生成目标动作空间中的训练示例，把行为迁移进权重 | 接近我们“好环境/skill 产轨迹，再 SFT”的路线；可借训练组织。[论文](https://arxiv.org/abs/2609.24974) |
| **OpenClaw-RL，Wang et al.，2026-03，5 月修订** | arXiv 预印本 | 将用户/工具/环境的下一状态反馈接入在线训练，使用异步训练与蒸馏机制 | 运行反馈到训练的工程接口有现成研究。[论文](https://arxiv.org/abs/2603.10165) |

对我们而言，值得蒸馏的是分解、组件选择、工具使用和修订策略；几何求解、测量和渲染继续作为外部可执行能力。这个分工应进入训练环境定义。

这些工作说明方向正在发展。我们继续追问机械设计中具体该外置什么状态、该怎样观察、怎样组合，以及模型能从轨迹学会什么。

## 7. 回到我们的 mechanical harness / JaegerBench

我建议保留上轮的架构与递进作品，把研究主线表述为：

> **让通用 coding agent 在具有组件、关系、状态与真实执行反馈的机械环境中，完成可组合、可修改的动态设计。**

推进顺序是先交付可复现的机械工作链与代表作品，再在同一环境中做下面的对照。台虎钳和腕甲已给出具体实施计划，调研所得直接服务这些作品；无需另外启动通用 OS 平台工程。

先做成好用工具，同时记录三类可能形成研究贡献的问题。

### A. 机械状态怎样提供给模型

CAD 文件或全量实体 JSON 很大，单张画面又不包含全部关系。我们的环境提供部件树、跨分支关系、活动状态、实际测量及局部视图，模型选择下一步设计或修改。

待验证的机制是：局部状态保留了决定当前动作的跨组件信息，同时减少无关上下文。需要观察关系跨越范围、组件数、动作长度增加时，任务成功、回归错误和总成本怎样变化。

### B. 原生代码与领域操作怎样配合

模型擅长直接写程序，复杂建模也需要表达自由；精确测量、求解、版本和恢复则适合交给软件执行。比较原生代码、细粒度操作、少量高层操作及组合方式，能解释哪些接口在哪种任务和模型上有效。

AgentCAD 历史正负结果正好提醒我们把这个变量做成实验对象。工具数、schema 大小只是过程指标，实际结果看同预算下的作品与修改。

### C. 组件复用与局部修订怎样学进模型

台虎钳里的滑台/丝杆组件可以继续进入腕甲和胸部展开装置。组件缓存保留参数、端口、运动范围和检查；修改时沿机械关系更新受影响部分。

从这种工作流收集轨迹，再比较相同 harness 下的基座模型与 SFT/蒸馏模型，可以回答模型是否学会组合与修订。后续 RL 再接可复测的几何/功能反馈与风格偏好。这条主线同时保留从零造型、动态表达和完整作品。

### 最小的研究验证

| 对照 | 控制什么 | 主要看什么 |
|---|---|---|
| 原生 CAD 代码与画面 vs 加 GameCraft vs 完整 harness | 同模型、任务、资产和总预算 | 功能/机械有效率、视觉质量、修改保持、成本 |
| 同一反馈下比较接口与上下文 | 固定可获得的信息与检查机会 | 接口本身怎样改变定位、设计和修订行为 |
| 不同模型与任务复杂度 | 记录实际模型版本和接口配置 | 哪类模型/任务受益，哪些情况下原生代码更好 |
| 基座 vs 后训练 | 相同 harness 和测试条件 | 学到的组件组合与修订策略能否迁移 |

运行失败、检查失败和没有完成作品分别记录。只挡住了一个非法修改，还需继续看 agent 是否在预算内修好并交付；任务完成率以全部任务为分母。

## 8. 业界对接可以怎样成为扎实成果

**先对接一个真实工作链。** 我建议是“参数化设计/导入 → 装配 → 驱动 → 测量 → 修改 → 导出与复用”，使用 FreeCAD、现成 MCP 和两个宿主 agent。台虎钳、腕甲和胸部组件分别提供功能、视觉与长程组合要求。

对外交付至少应包含：可复现安装、固定后端版本、领域对象与错误 schema、可继续的工程文件、真正发送给模型的图片、组件库、示例任务和轨迹。对接效果由新建、修改、跨会话继续、进程恢复和既有工程导入任务来检验。

**协议按作用接。** MCP 承载 agent 到 CAD 工具与资源；已有 CLI/Python 接口承担脚本和实验；Harbor 等环境框架承担批量任务和训练。ACP 解决编辑器/客户端与 coding agent 的连接，A2A 解决 agent 间任务交接，在项目需要这些边界时再接。[MCP](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)、[ACP](https://agentclientprotocol.com/get-started/introduction)、[A2A](https://a2a-protocol.org/latest/topics/what-is-a2a/)

**给上游贡献一个真正有用的模块。** 可以从原生装配检查、稳定组件引用或运动区间诊断中选一个，做成小而完整的接口与示例。后续若有设计伙伴，记录其在真实工程中的返工、恢复、修改耗时和人工介入。这个过程同时产生可用软件、生态影响和研究材料。

我的倾向是继续做。AgentCAD 给了一个明确的产品形态；SWE-agent、AXIS 和 DMI 给了研究方式；Managed Agents、Code Mode、AgentFS 等给了工程组件。我们把这些接到机械制作中，再让 JaegerBench 的作品和真实任务决定下一步最值得改什么。

## 阅读与证据入口

- 本文 AgentCAD 细节沿用 [固定源码审计](../cad-harness-audit-20261103/REPORT.md)。
- 工程实现沿用 [机械 harness 路线](../mechanical-harness-plan-20261103/REPORT.md) 与 [demo 计划](../mechanical-harness-plan-20261103/DEMO_PLAN.md)。
- 本轮源目录与查新口径见 [SOURCES.md](SOURCES.md)。研究判断来自公开论文、官方文档与已有源码，本轮未部署或复现上述系统。
