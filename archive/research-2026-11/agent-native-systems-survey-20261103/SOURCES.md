# 来源、发表状态与查新记录

查询日期：2026-11-03。优先使用论文原文、正式会议/期刊页面、作者机构与官方工程文档。搜索中的二手索引只用于发现来源，正文结论使用对应一次资料。

## AgentCAD 判断依据

- 项目：`lizaixi01/AgentCAD`，固定 commit `0b8a5a0c50af707782cc340c2596a785bce4575f`。
- 源码与哈希沿用 `../cad-harness-audit-20261103/`，本轮重点重读 README、benchmarks、事务与验证调查。
- 已核对：当前 2D 重点、历史 3D 移除、外部 agent/runtime 分工、持久修改、独立几何验证，以及作者公开的正负实验。
- 文献搜索使用项目作者/仓库名限定，避免与 PyPI 的另一个 `agentcad` 或其他同名项目混合。
- 未找到该项目对应正式论文/接收记录；这个检索结果不等于宣称不存在未公开投稿。
- 当前作者实验中的固定任务能力矩阵、自评源码分和实际模型成功率是不同证据。正文没有采用自评总分作为研究效果。

## 已核实的正式发表来源

| 工作 | 发表状态 | 正式/一次资料 |
|---|---|---|
| Yang et al., SWE-agent | NeurIPS 2024 主会 | [proceedings](https://proceedings.neurips.cc/paper_files/paper/2024/hash/5a7c947568c1b1328ccc5230172e1e7c-Abstract-Conference.html)，[全文与 ACI 消融](https://arxiv.org/html/2405.15793v3) |
| Trivedi et al., AppWorld | ACL 2024 主会长文 | [ACL Anthology](https://aclanthology.org/2024.acl-long.850/) |
| Wang et al., OpenHands | ICLR 2025 主会 | [正式论文](https://proceedings.iclr.cc/paper_files/paper/2025/file/a4b6ad6b48850c0c331d1259fc66a69c-Paper-Conference.pdf) |
| Yang et al., AgentOccam | ICLR 2025 主会 | [正式论文](https://proceedings.iclr.cc/paper_files/paper/2025/file/f2c6e459b95694a24ac69c469a4ee746-Paper-Conference.pdf)，[全文](https://arxiv.org/html/2410.13825v2) |
| Agashe et al., Agent S | ICLR 2025 主会 | [正式论文](https://proceedings.iclr.cc/paper_files/paper/2025/file/394c7c30ea87b5c3521b4d9e9d419071-Paper-Conference.pdf) |
| Mei et al., AIOS | COLM 2025 主会 | [会议目录](https://proceedings.colm.cc/paper_files/paper/2025)，[全文](https://arxiv.org/html/2403.16971v5) |
| Lu et al., AXIS | ACL 2025 主会长文 | [ACL Anthology](https://aclanthology.org/2025.acl-long.381/) |
| Wang, Li, Chen, DMI | EuroSys 2026 主会 | [会议接收目录](https://2026.eurosys.org/papers.html)，[arXiv 与 ACM DOI](https://arxiv.org/abs/2510.04607)，[实现](https://github.com/dmi-interface/DMI) |
| Zhang et al., UFO² | TMLR 2026 | [Microsoft Research 发表页](https://www.microsoft.com/en-us/research/publication/ufo2-the-desktop-agentos-2/?lang=ja)，[实现](https://github.com/microsoft/UFO) |
| Xi et al., AgentGym-RL | ICLR 2026 主会 | [正式版 PDF](https://openreview.net/pdf/d8e15fc2cabf98ead8ffbe0d8e6ad1b2764a3d28.pdf)，[arXiv](https://arxiv.org/abs/2509.08755) |
| Pan et al., RHO | Findings of EMNLP 2026 | [ACL Anthology](https://aclanthology.org/2026.findings-emnlp.2439/)，[修订记录](https://arxiv.org/abs/2606.05922) |

OS-Copilot（Wu et al.）官方仓库明确标注 ICLR 2024 LLM Agents Workshop；未将其记为 ICLR 主会。[官方仓库](https://github.com/OS-Copilot/OS-Copilot)

DMI 的 workshop 短文标题为 Rethinking OS Interfaces for LLM Agents，其首页注明是 EuroSys 2026 长文的压缩版。正文按正式长文题名与正式会议目录记录。[workshop PDF](https://os-for-agent.github.io/papers/AgenticOS_2026_paper_9.pdf)

部分 OpenReview 网页/PDF直接打开触发浏览器校验。发表状态分别由可访问的正式 proceedings、正式版检索内容或作者机构发表页确认，未把 “under review” 旧稿当成接收证据。

## 近期预印本与延伸阅读

| 工作 | 初次公开/本轮所见修订 | 核查的机制与入口 |
|---|---|---|
| Jiang et al., Harness-1 | 2026-06-01 | [外部搜索状态与 RL](https://arxiv.org/abs/2606.02373) |
| Zhang et al., Self-Harness | 2026-06-08；2026-08-20 v3 | [失败挖掘、修改提案、回归验证](https://arxiv.org/abs/2606.09498) |
| Wu et al., HarnessDev | 2026-09-01 | [生成/演化 harness](https://arxiv.org/abs/2609.01437)，[作者页面](https://www.cs.ubc.ca/~reacher/research/papers/harnessdev/) |
| Ye et al., Harness-Zero | 2026-09-21 | [目标动作空间中的 harness 引导与蒸馏](https://arxiv.org/abs/2609.24974) |
| Wang et al., OpenClaw-RL | 2026-03-10；2026-05-11 v2 | [下一状态反馈与在线训练](https://arxiv.org/abs/2603.10165) |
| Wei et al., Self-Evolving Agent Harness | 2026-10-13 | [harness 演化形式化与研究议题](https://arxiv.org/abs/2610.18813)；本轮作为理论/综述方向延伸，不当成运行验证 |
| Zou et al., Aura / Blind Gods and Broken Screens | 2026-02-11；2026-02-13 v3 | [移动系统中的结构化 agent-native 架构与安全](https://arxiv.org/abs/2602.10915)；安全是其主问题，非本项目首批实现 |

表内预印本的公开页面未被本轮用于宣称正式会议接收。论文自报效果均属于作者结果，本轮没有复现。

科学领域扩展：ScienceBoard 官方仓库记录 ICLR 2026 接收，并说明通过应用插件暴露内部状态、定义初始化和验证接口。这可作为后续专业软件环境工程的阅读材料。[官方实现](https://github.com/OS-Copilot/ScienceBoard)

## 官方工程与生态资料

- Anthropic, [Managed Agents](https://www.anthropic.com/research/managed-agents), 2026-04-08：session/harness/sandbox 分离。
- Anthropic, [Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents), 2025-11：长任务工作流、持久进度与验证。
- Anthropic, [Code execution with MCP](https://www.anthropic.com/research/code-execution-with-mcp), 2025-11-04：按需工具与执行端数据处理。
- Cloudflare, [Code Mode](https://blog.cloudflare.com/code-mode/), 2025-09-26；[Code Mode MCP](https://blog.cloudflare.com/code-mode-mcp/), 2026-02-20。
- OpenAI, [Harness engineering](https://openai.com/index/harness-engineering/), 2026-02-11：环境可理解性与工程反馈。
- LangGraph, [Persistence](https://docs.langchain.com/oss/python/langgraph/persistence)：checkpointer/store，含内存与持久存储区别。
- Turso, [AgentFS](https://github.com/tursodatabase/agentfs)：filesystem/KV/toolcall。所读仓库明确标注 Beta。
- Agno, [AgentOS](https://docs.agno.com/agent-os/introduction)：基于 FastAPI 的 agent 服务运行层。
- Letta, [Stateful agents](https://docs.letta.com/v1-sdk/concepts/stateful-agents)，[Memory](https://docs.letta.com/configuration/memory)。
- Harbor, [官方文档](https://www.harborframework.com/docs)，[当前仓库](https://github.com/harbor-framework/harbor)。旧 laude-institute/harbor 地址已重定向。
- [MCP tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)、[ACP](https://agentclientprotocol.com/get-started/introduction)、[A2A](https://a2a-protocol.org/latest/topics/what-is-a2a/)：分别用于工具/资源、coding agent 客户端、agent 间任务边界。
- AgenticOS [ASPLOS 2026 workshop](https://os-for-agent.github.io/asplos-2026.html) 与 [SOSP 2026 workshop](https://os-for-agent.github.io/)：查证日期、主题与原语/运行契约议题。

## 查新口径与范围

主张按三组查证：agent 接口/观察/动作设计；持久状态/执行/恢复/上下文；CAD 领域工作流与训练。分别检索学术先例、正式发表状态、官方工程实现，并补查 2026 年 5–11 月的 harness 优化和蒸馏工作。

当前可用工具没有 novelty-check 技能所写的 `mcp__codex__codex`，所以没有执行它指定的 GPT-5.4 MCP 交叉核查。研究判断依赖可追溯的一次资料，不把审阅模型的意见当成检索证据。成稿可用已授权的现有模型接口做内容审阅，并单独保存实际模型与范围。

正式报告中的低/高价值判断是作者分析；论文和仓库已有机制用直接链接支撑。未生成“已证明 novelty”或未经实验的成功率。
