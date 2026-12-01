# A8b 新前沿预印本（ICLR 2027 在审 + arXiv 2026-06~11）摘要

## 一句话结论
"化学专用自进化智能体"已不是空白：同名的 ChemHarness 已投 ICLR 2027（UR），ChemAgent（ICLR 2025, T3）已占住 SciBench-chem。还守得住的创新只剩三处：按化学距离划分的 held-out 迁移、按化学结构索引的记忆、随经验改进的检索路由。三者都必须配泄漏对照和匹配算力。

## 关键事实
- ChemHarness: A Self-Evolving System for Chemical Reasoning via Asymmetric Dual-Stream Verification（ICLR 2027 submission #22190, UR）：在 SciBench-chem（229 题）上 +6.4~+12.7（Qwen2.5-7B/14B/32B、DeepSeek-V4.1-Flash）。held-out 放在 UGPhysics（物理），+4.5~+6.6。没有外部检索。三位审稿人都问"收益来自自进化还是更多推理"，novelty 仍未解决。
- ChemAgent（ICLR 2025, T3）：唯一经同行评审的化学推理自更新记忆系统，在 SciBench-chem 上评测。报告对它的描述是凭记忆写的，未重读原文。
- 按关键词检索到的 1,437 篇 ICLR 2027 投稿中（UR，仅关键词计数）：标题含 harness 的 84 篇、skill 82 篇、self-evolving/self-improving 177 篇、RSI 43 篇；同时含化学词和自进化/harness/经验/skill 的仅 8 篇。
- RxnOptBench（NeurIPS 2026 E&D poster, T3）：取自 2025 年论文的真实条件优化表，采用 with-precedents / no-precedents 成对设计，评测了 9 个前沿 LLM 和 3 个化学 LLM。它是本 track 唯一已录用、能直接量化文献证据价值的化学 bench。
- What Are LLM Agents Actually Learning on Low-Budget Molecular Optimization Benchmarks?（arXiv 2611.08522, P）：在 PMO 上，retrieval-only 基线拿到 agent 收益的 84%（12.16）；隐去任务名后 AUC 从 14.44 降到 4.85。
- Organizational Learning in Materials Discovery Campaigns（arXiv 2611.02571, P）：用全部 7 个数据源时 rank agreement 为 0.737，低于只用最佳 3 个源的 0.851。数据源多不等于效果好。
- CatDT（arXiv 2606.05050, P）：8 个 agent、27 个工具。memory-augmented RL 把能垒计算成功率从 41% 提到 84%（600 个表面）；在 7 个气固基准上预测值落在实验值的 0.5x~2x 内。
- ReTRACE（arXiv 2610.24744, P）：跨 run 蒸馏让 ReTRACE-27B 的 Audit@1 从 11/40 升到 23/40。GPT-6.2 Astra 在 Retro*-190 / JMC2025 / FDA30 上的 Audit@1 为 97.9% / 99.3% / 96.7%，已接近饱和。
- SureRoute（arXiv 2609.05450, P）：在 350 个工业靶标上 recall@1 74.3%，top-1 hallucination 4.6%。它的验证器也叫 "ChemHarness"。
- MOLT（ICLR 2027 submission, UR）：把可执行化学转化及其结果证据存为记忆，在 5/5 个 lead-optimization 任务上最佳。分子优化方向的"化学键控记忆"已被占。
- E2A（ICLR 2027 submission, UR）：在经验和外部检索知识之间做路由，14 个材料任务中 11 个 hit rate 提升（GPT-4o）。路由每个 run 只做一次。
- SIM（arXiv 2611.18856, P）：与"RSI-Memory"最接近，但记忆存给 harness 优化器。在 coding 上比只续跑 harness 高 +2.36（10 个源 run，p=0.003）。没有找到名为 RSI-Memory 的工作。
- Stress-testing LLM agents in a robotic chemistry laboratory（arXiv 2607.23045, P）：4,608 次试验中只有 3.3% 可执行，最佳 28.1%，没有观察到 workflow 级的反馈重规划。
- ChemDeduce（ICLR 2027 submission, UR）：有状态的模拟实验室，200 个化学品、8 个 LLM、4,800 个 episode。

## 对 ChemHarness 的直接启示
### 可当核心指标的 bench
- SciBench-chem（229 题）：和 ChemAgent、ChemHarness 投稿正面比较，必须做。缺点是题少，而且结果对评分规则敏感（对方 rebuttal 用三种规则重评过）。
- RxnOptBench（T3）：把 in-context precedents 改成主动检索设定，直接衡量检索策略的价值。
- ChemDeduce（UR）、ChemWorld（P，可 fork 的隐藏规律世界）、MatGym（UR）：能排成任务流并留出 held-out 家族，适合评跨 episode 学习。三者都未经评审，只能作辅助。
- 对照集：identity-blinded diagnostic（UR, 2610.19906）配合 retrieval-only 基线。FREA（751 个反应，含零产率负例）可作验证器的标签来源。
- 不宜作 headline：Retro*-190 / JMC2025 / FDA30（前沿模型已近饱和）。AA20 / OCD-GMAE62 已被 AdsMind 做到 100% / 98.8%，只适合当催化案例。
### 化学特有的算法切入点
- 按反应类别、机理、骨架或元素切分经验流，报告"迁移量 vs 化学距离"曲线。
- 检索路由：学会在文献、自有记忆和计算工具之间决定何时查、查什么，用单位成本的信息价值来评判。依据有三条：RxnOptBench；均相催化研究（缺少文献上下文时，多催化剂和单电子路径会失败）；0.737 vs 0.851。
- 结构规范化的记忆键：用反应类、机理、官能团、元素做 key，与 embedding 检索对比。cross-identifier binding（UR）表明同一分子的名称、IUPAC 名和 SMILES 暴露的知识不同，纯文本 key 不可靠。ChemHarness 投稿里，把经验抽象成工具也没有效果。
- 用化学验证器做记忆准入门：FREA 负例、RetroTrim 的打分器集成（T3）、ReaXplore 的物理验证（W）、AdsMind 的 MLFF 弛豫。
### 可借鉴的机制
- SIM 的编辑记忆按反复出现的问题分组，并记录预测与观测结果。我们可改为按化学失败类型索引。
- RRSI 的编辑预算退火 + critic + pruner；Reglos 的防刷榜 critic；Memento 3 把规则编译成代码并用 replay 验证；Recuris 的 validation-gated 更新。
- 评测协议：RecurSciBench（within-type / cross-type / cross-domain）、Agent Plasticity 指标、SEAGym 的 replay + held-out、EvoTrap-Bench 的假成功率。
- SciMem 带机理边的 Graph of Experience（W）、LabBook 用记忆索引原始实验日志（UR）、E2A 的 component-attribution 表、ReTRACE 的 Audit@k。
### 必须比较的 baseline
- ChemAgent（T3）、ChemHarness 投稿（UR）、ChemCrow；ReasoningBank（ICLR 2026, T3）、MemEvolve（ICML 2026, T3）、Dynamic Cheatsheet（EACL 2026, A）、ACE、GEPA、ReEvo。
- 必备对照：同 backbone 的原生 coding agent（Codex / Claude Code）、匹配 token 的 self-consistency 和混合投票、random / shuffled memory、frozen-memory held-out folds、retrieval-only 基线、重复 run 方差。
### 威胁与撞车
- 名称三重撞车：ChemHarness 投稿（UR）、SureRoute 的验证器、My Chemical Harness（P）。报告建议改名。ICLR 2027 出结果晚于 ICML 截稿：对方若被录用即成先行工作；若是本组自己的投稿，则受双投规则约束。
- 已被占、不能再声称的点：化学自进化记忆、验证门控记忆、从失败中学习、分子领域跨任务迁移（DrugSAGE、DrugHarness 属药物方向，本轮仅列名）、化学 RAG bench（SPECTRA）。
- 直接竞争者：MOLT、E2A、CatDT（催化）、ReTRACE 和 SureRoute（逆合成）、MoLRSI、Magnolia、lifelong materials memory（2608.11224）。

## 缺口
1. 按化学划分的 held-out 迁移：没有人按反应类、机理、骨架或元素切分训练和测试经验流。ChemHarness 投稿的 held-out 在物理上。
2. 检索与自改进的耦合：ChemHarness、DrugHarness、MOLT 都没有文献检索。E2A 只做材料，且每个 run 只路由一次。需求证据是 RxnOptBench、均相催化研究和 0.737 vs 0.851。
3. 推理、合成、催化方向的结构键控记忆：MOLT 只覆盖分子优化，SciMem（W）只在材料上。没有人比较过"结构规范化 key vs embedding"。
4. 泄漏对照：retrieval-only 基线可达 84%，identity-blinded 诊断也已存在，但没有一个自改进化学 agent 报告这类对照。
5. 催化领域没有经同行评审、被多篇论文共用的 agent bench：CatDT、MatHarness、AdsMind、Autocata 都是 P，各用各的评测；CataDesignQR 只属于一篇 UR。
6. 自进化过程中的退化、遗忘和假成功：通用方向有 EvoTrap-Bench、RRSI、SEAGym。化学方向只有 ChemHarness 投稿声称"读者自身经验不会降低准确率"；机器人实验室压力测试显示 agent 不会重规划。
7. 交互式化学环境还没被用作改进课程：ChemDeduce、ChemWorld、MatGym 都有，只有 MatGym 做过一个小型记忆研究。

## 存疑与未核实
- ICLR 2027 官方审稿和分数没有取到（403），分制也未核实；审稿立场只来自公开跟帖。
- ChemAgent 的描述凭记忆写成。MOLT、OS-DEV、SAGE、CataPath、Struct-R1、LQE4tSvts3 只读了摘要。ChemDiffAgent 的数字和 CompleteRXN 的论坛页都没打开。RECOB 的 arXiv 号只看到标题。TSBench、URSA、ElectrolyteMD-Bench、MDArena 未复查。Solvent 的"2.1×"原文被截断。SwarmRSI 的 SOTA 是作者自称。
- 编号与日期对不上：SureRoute 的 arXiv 号是 2609，v1 日期却是 2026-08-04。MolCrew（2611.03676 标为 Oct）和 AutoMem（2608.14621 标为 Jul）也有同样问题。
- 报告内部、以及报告与 checker summary 之间的不一致：
  - ChemHarness 投稿"经验抽象为工具 / 随机程序"对照的数字三处不同：§1 为 −1.2~+0.6，§3.1 为 −1.2~+0.3（random programs），§5 为 −0.9~+0.6。
  - 报告称 §3 有 125 行，summary 称 125 items，但本 nobio 文件的 §3 实际只有 110 行。§1 的"closest 10"表只剩 6 行（编号 1/2/5/7/8/9），§0 的编号跳过了 3。推测是去生物过滤造成的。
  - 置信度：summary 写 medium，报告结尾写 medium-high。
  - summary 把 E2A、SAGE 列为直接竞争者，报告目录却标为 partial。Magnolia、MoLRSI 在 summary 中也是直接竞争者，但正文目录没有对应行；MoLRSI 只在 §2 和审计日志中出现（15.9% vs 8.7%），没有说明是哪个 bench。
  - "8 个化学自进化 UR 系统"中的 hierarchical self-evolving multi-agent system 从未具名。BEAKER（NeurIPS 2026 E&D spotlight）、LabEvolver、MEMIG、Auto Research for Materials 只被提到，没有内容。
  - "ChemWorld" 重名：LabEngine-Chem（UR）引入的 ChemWorld 和 arXiv 2608.10792 是两条不同记录；另外 2607.28079 与 2611.13945 两个 "Chem World" 是否为同一工作，也未核实。
- 覆盖面：WebSearch 预算已用完，期刊、只收录在 ACL Anthology 的论文，以及所扫六个类别之外的 arXiv，都可能有遗漏。
