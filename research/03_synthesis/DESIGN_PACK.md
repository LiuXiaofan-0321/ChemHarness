# ChemHarness 方案设计必读包（由综合文档机械摘录，未改写）


====================================================================================================
# 【摘录】E §0 决策摘要（威胁与门槛）
====================================================================================================

## 0. 决策摘要（先读这 8 条）

1. **名字已被占两次。** 第一处是 ICLR 2027 投稿 "ChemHarness: A Self-Evolving System for Chemical Reasoning via Asymmetric Dual-Stream Verification"（#22190，UR）【核】。第二处是 XtalPi 的 SureRoute 系统（P），它的验证引擎就叫 ChemHarness，而且被定位为"自改进环的锚点"【核】。ICLR 2027 在 **2026-12-16** 公布结果【冲突→取 12-16】。无论录用还是被拒，论文都不该以 ChemHarness 为题：录用了它就是已发表的先行工作；被拒了它很可能同名转投 ICML 2027。建议项目、平台和代码库继续叫 ChemHarness，论文另起一个以机制命名的名字（§1.4）。
2. **下列卖点已经不新：** 化学自进化记忆、验证门控写入、无标签一致性信号、自进化工具库、通用的"何时检索"、算力匹配评测（现在是入场券）。
3. **经 checker 收窄后仍然开放的有六项：**
   - 化学验证器阶梯准入，并逐级实测假准入率；
   - 从已验证的经验中学会"检索什么"，即模板或反应中心层级的键；
   - 由化学覆盖度信号驱动的"何时检索、去哪检索"；
   - 按化学定义的任务流协议；
   - 用化学不变量一致性作无标签准入；
   - 等算力下，结构化化学记忆能否胜过最小 RAG。最后这项目前没有答案，也是本项目最大的风险。
4. **按与我们的重合度排序的对手：** 同名 ICLR 投稿 > ChemAgent（ICLR 2025，T3）> SureRoute（P）> ReTRACE v2（P）> InternAgent-1.5（P）> MolMem（ACL 2026，A）> E2A（UR）……（§2）
5. **ICML 2027 的硬规则：**
   - 摘要 01-14，全文和代码 01-22 AoE，不延期。
   - 两阶段审稿：一阶段拒稿在 02-23 前通知，发生在 rebuttal 之前。
   - rebuttal 不能改 PDF，共 3 轮，每轮至多 5,000 字符。
   - Contribution Type 和 AI Disclosure 都必填。
   - 每篇投稿要指定一名合格的互审人；化学期刊论文不算资格。
   - 作者名单在 01-14 冻结。（§4）
6. **最常见的三种致命问题：** 算力不匹配；在线记忆泄漏或任务顺序没有控制；把通用方法套在化学数据上。同名投稿是在 rebuttal 阶段才被逼出 6 组对照，而 ICML 2027 的 rebuttal 无法补表，所以这些对照在投稿版里就必须齐全。（§5）
7. **头号技术风险：** 等算力下，结构化记忆不胜过最小 RAG 或无记忆。依据有三：ChemAgent 三类记忆合计只有 +2.2；同名投稿的工具库在 4 个 backbone 中的 3 个上掉分；RAG in a Trenchcoat（NeurIPS 2026，T3）中最小 RAG 与 SOTA 持平。第 2–3 周必须做出 go/no-go 判断；不行就转向 Negative Results 或分析型贡献。（§6 R6）
8. **头号外部风险：** 上海 AI Lab 的 RxnOptBench / 先例检索团队，下一篇很可能就是"学习先例选择"，或者在 RxnOptBench 上发自家 agent 的结果。（§6 R3）

---


====================================================================================================
# 【摘录】E §1.1 同名 ICLR 2027 投稿的方法、数字与弱点（用户已确认：不是本组的）
====================================================================================================

### 1.1 ICLR 2027 投稿 "ChemHarness: … Asymmetric Dual-Stream Verification"

**基本信息。** OpenReview 9Dl8rDNp33，Submission #22190，venue 字段为 "ICLR 2027 Conference Submission"，primary area 是 "applications to physical sciences"，匿名投稿（icml_bar、new_frontier_preprints、harness_engineering 三条 track）【核】。作者是谁，各 track 都刻意没有调查【未核】。

**方法**（摘要加公开的作者回复，ICLR 2027，UR）
- **双流**：同一个 LLM 对每道题给出两条解，一条是自然语言推导，一条是由解释器执行的程序。两者在 5% 以内一致就视为无标签反馈，同时作为停止信号；另有一个 judge 同时查看两条流【核】。
- **记忆**：两流一致的解写入两种记忆，procedural 跨题使用，episodic 只在题内使用。NL 流看不到这些记忆，以保持它作为验证者的独立性【核】。
- **检索**：跨题记忆按 TF-IDF 取"最相似的 3 道题"，键完全是文本【核，icml_bar checker】。
- **没有的东西**：外部检索（文献、数据库、工具查询）和化学 oracle 都没有【核】。
- **数据**：
  - SciBench-chem 229 题，在三种评分规则下重评；
  - UGPhysics 1,068 题，做 5 折；
  - QCBench 的 350 道化学题只作练习数据。
- **baseline**：ChemCrow、ChemAgent。作者在 rebuttal 期间公开了 ChemAgent 的复现代码。
- **backbone**：回复里出现了 9 个模型名，分别是 Llama-3.1-8B、Qwen2.5-7B/14B/32B、Qwen3-8B、Qwen3.5-9B、Qwen3.6-27B（作为经验写入者）、Qwen3.8-27B、DeepSeek-V4.1-Flash；但 icml_bar 目录写的是 "4-8 open backbones"【冲突，未决】。

**数字**（全部来自这篇 UR 论文的摘要和作者回复）

| 指标 | 数值 | 状态 |
|---|---|---|
| SciBench-chem，相对直接推理 | +6.4 ~ +12.7（Qwen2.5-7B/14B/32B、DeepSeek-V4.1-Flash） | 【核】 |
| UGPhysics 留出折，冻结已验证程序 | +4.5 ~ +6.6；75 个 run-fold 对全部为正 | 【核】 |
| 随机程序 / 同样经验抽象成工具 | 摘要给的合并区间 −1.2 ~ +0.6 | 【核】；回复中另有 −1.2 ~ +0.3 与 −0.9 ~ +0.6 两种写法【三处不一，取摘要】 |
| 跨题工具库对 SciBench-chem 的作用（去掉 → 保留） | Qwen2.5-7B 52.0→48.8；14B 65.3→63.3；32B 68.5→67.4；只有 DeepSeek-V4.1-Flash 78.2→80.1 | 【核】 |
| verified − unfiltered 记忆 | +3.1±2.0（Qwen2.5-7B）、+2.2±1.3（14B），写入者为 Qwen3.6-27B | 【核】 |
| 验证器精度 | 跨流一致 63.0–75.4%；单流内一致 46.2–55.7% | 【核】 |
| 每题 token | 3,842–9,491，直接推理为 438–649 | 【核】（各 track 给的倍数写法不一，这里只给原值） |
| token 匹配下相对文本 self-consistency 的增益 | Text×8 vs Dual 8+8：Llama-3.1-8B +1.7，Qwen2.5-7B 只有 +0.3。作者称"5/7 个 backbone 高 +1.1~+2.9"，icml_bar checker 没找到出处。chem_agents_landscape checker 给出的区间是 −0.4 ~ +2.9 | 【冲突→取 checker：增益很小，可能为负】 |
| writer-reader | 增益与写入者相对读者的优势相关，r = 0.89（31 对） | 【核】 |
| 他们复现的 ChemAgent | 在 Qwen2.5 上低于裸模型：7B 18.5，14B 40.1（严格评分） | 【核，chem_agents_landscape checker】 |

**审稿情况。** 审稿正文和分数拿不到，OpenReview forum 端点返回 403；以下内容只来自作者回复里的转述【未核】。
- 三位审稿人（Jeq1、E76p、9u2f）都问了同一个问题：收益来自自进化，还是来自更多的推理？
- 他们提出的其他要求：
  - 在相同 token 下与 SC 或重复 PoT 比较；
  - 证明验证有用，即 verified 对比 unfiltered；
  - 说明两流共享同一错误假设时会怎样；
  - 检验评分规则的稳健性，以及 baseline 能否复现；
  - novelty 方面，审稿人认为 "each component has precedents"。
- 9u2f 表示主要关切已解决，并上调了分数；novelty 仍是悬而未决的点（9u2f、E76p）。
- 作者在 rebuttal 中补了 7 组材料：
  - UGPhysics 上冻结经验的 5 折实验；
  - 随机程序和抽象工具两种对照；
  - 匹配 token 的对比；
  - 31 对 writer-reader 研究；
  - 1,257 个错误答案的归因；
  - 三种评分规则下的重评；
  - ChemAgent 复现代码。

**可以利用的弱点**（全部有上表数字支撑）
1. 验证器是自指的：同一模型的两条流互相验证，精度上限约 75%；两条流共享同一个错误假设时，这个设计无从察觉。
2. 记忆键是文本（TF-IDF）。它唯一的跨题记忆（工具库）在 3/4 个 backbone 上有害；验证门本身只贡献 +2~3 分。
3. 留出证据不在化学上：留出折放在物理（UGPhysics）。
4. 只有 229 道教科书计算题；没有反应、机理、谱图或催化任务；没有检索、工具或数据库。
5. 成本是直接推理的数倍到二十余倍，token 匹配后的优势接近零。
6. 只用了 Qwen2.5 系列和 DeepSeek-V4.1-Flash，没有前沿闭源模型。DFT-Agent Bench（P）显示，底座越强，harness 增益越小：deepseek-v4-pro 从 0.18 提到 0.40，claude-opus-4-8 却从 0.62 降到 0.59。

**决定时间。** ICLR 2027 的最终决定日是 **2026-12-16（周三）**，由 iclr.cc 确认（icml_bar 和 harness_engineering 的 checker 核实，后者明确把 "late January 2027" 改成了 12-16）。chem_agents_landscape 和 memory_experience 仍写"1 月下旬"，new_2026_accepted 写"未核实"，都已过时【冲突→取 12-16】。这一天落在我们第 4 周，比摘要截止早 4 周，比全文截止早 5 周。

**两种结局各意味着什么**
- **录用**：从 12-16 起就是已发表的先行工作。我们必须引用它，并在 SciBench-chem 上按同一协议正面比较；"化学自进化 harness"和"验证门控化学记忆"都不能再作为我们的贡献。
- **被拒**：很可能转投 ICML 2027（icml_bar 判断），于是 ICML 同期会出现同名或近名的投稿。按 ICML 2027 CFP，作者重叠的并发投稿互相视为先行工作（icml_bar checker）。

**关联投稿。** "Oracle-Free Autonomous Post-Training for Chemistry via Dual-Stream Data Synthesis (AutoChem)"（ICLR 2027 desk rejected，P）同样用 dual-stream 思路。new_2026_accepted 称它"疑似与同名投稿同组"【未核】。

**团队内部必须先确认一件事。** 本团队有没有成员是这篇 ICLR 投稿的作者？调研没有查作者身份。如果有，ICML 的双投规则和先行工作规则直接适用，本文的命名建议也要重新考虑【未核】。


====================================================================================================
# 【摘录】E §1.4 命名选项
====================================================================================================

### 1.4 命名选项

| 选项 | 做法 | 优点 | 缺点 |
|---|---|---|---|
| A. 论文继续叫 ChemHarness，靠内容区分 | 标题加副标题；引言和相关工作专门讲清差别 | 沿用用户已定的名字；与催化平台品牌连续 | 1）12-16 之后，双盲审稿人会看到一篇已公开、甚至已录用的同名论文，直接追问"是否同组、是否增量、是否双投"。2）SureRoute 的同名组件同样主打"自改进环"。3）ICLR 2027 已有 84 篇标题含 harness，审稿人惩罚"Meta-Harness for X"（harness_engineering）。4）一阶段 AC 用几分钟看稿，第一印象就是"又一个 ChemHarness"。 |
| **B. 论文改名（推荐）**；ChemHarness 留作项目、平台和代码库名 | 用机制命名论文，比如以"验证阶梯""不变量""先例键"为词根 | 名字本身说明贡献，帮助一阶段 AC 理解；避免两篇同名论文同期在审；不受 ICLR 结果影响 | 论文失去品牌；必须在 01-14 前定名并完成查重 |
| C. 加后缀，如 ChemHarness-2、ChemHarness++ | — | 无 | 看起来像同一作者的续作，最容易引出双投或先行工作的质疑。不推荐 |

**建议**
- 选 B，并在 12-17 前定名。ICLR 的两种结局下改名都更好，没有必要等。
- 最晚 01-14 定名：标题和摘要必须是真实内容，填占位摘要的投稿有被移除的风险（icml_bar S4）。
- 新名字要人工查重（OpenReview、arXiv、GitHub、Google Scholar）。本次调研为了不泄露项目名，刻意没有把它放进检索（chem_failure_modes），所以这一步调研没有替你做。
- 如果坚持选 A，至少做到四件事：
  1. 副标题写出对方没有的机制，例如 verifier-ladder admission 或 structure-keyed retrieval；
  2. 引言第 2 段和相关工作第 1 段直接对比两篇工作；
  3. 在 SciBench-chem 上按对方协议正面比较；
  4. 加脚注，说明本工作与 SureRoute 的同名组件无关。


====================================================================================================
# 【摘录】E §3 已经不新的主张 vs 仍然开放的主张
====================================================================================================

## 3. 已经不新的主张 vs 仍然开放的主张

### 3.1 已经不新（不能写成贡献，只能作为组件或 baseline）

| # | 主张 | 证据 |
|---|---|---|
| N1 | "首个自改进 / 自进化化学 agent" | ChemAgent（ICLR 2025，T3）；同名投稿（ICLR 2027，UR）；MolMem（ACL 2026，A）；CASCADE（P）；Magnolia（P）；终身材料记忆（P）。药物侧另有 DrugSAGE（T3），仅点名 |
| N2 | "验证门控的记忆 / 技能写入" | 通用方法：SkillOpt（NeurIPS 2026 Spotlight，T3；只在验证集提升时接受编辑，覆盖 52 个格）、ProcMEM（ICML 2026 Spotlight，T3；Skill-MDP 加 PPO 门）、VERSE 与 "The Harness Learns to Lie"（UR）、TRUST（UR；被接受的劣质更新从 45.59% 降到 2.78%）、SGM、EvoLyapunov（UR）。化学方法：同名投稿的双流门、SureRoute 的化学家确认、MolMem 的奖励阈值、RSI-Anything 的兼容性检查（P） |
| N3 | "无标签自改进信号"或"NL 与程序一致性" | 同名投稿；RHO（EMNLP 2026 Findings，A；SWE-Bench Pro 59%→78%）；TTHE；Self-Dual（ICLR 2026 撤稿，P，数学）；AutoChem（ICLR 2027 desk rejected，P） |
| N4 | "自进化工具库 / 技能库会持续增长并带来收益" | 反例：同名投稿的工具库在 3/4 backbone 上掉分；SkillLens（NeurIPS 2026，T3）发现模型自生成技能有负迁移；TroVE 在等算力复评后增益只剩约 1%（AI4Math@ICML 2025，W）。已有实现：MolClaw 的 "skill crystallization"（P），但其 Limitations 自认技能层是静态的 |
| N5 | "自适应 / 主动检索（何时检索）"本身 | Self-RAG（ICLR 2024 Oral，T3）、Eigen-Agent（ICLR 2026，T3）、AdaMEM 与 BudgetMem（ICML 2026，T3）、InfoReasoner（ICML 2026，T3）、IGPO 与 TIPS（ICLR 2026，T3）、Moskvoretskii et al.（ACL 2025，A；比较了 35 种方法，简单的不确定性估计器就够用）、QuCo-RAG（ACL 2026 Findings，A） |
| N6 | "我们做了算力匹配评测" | icml_bar checker 已把它从缺口里删掉，现在是入场门槛。已经这样做的有 SkillOpt、JitRL（ICML 2026 Spotlight，T3）、BudgetMem、ChemDiffAgent（NeurIPS 2026，T3）和同名投稿的 rebuttal |
| N7 | "用结构做键的化学检索 / 记忆"（静态语料或单一任务族） | f-RAG（NeurIPS 2024，T3）；Reaction-Thinker（ICLR 2026，T3）；RetroKNN；HiRes（P）；MolMem（ECFP4 + 官能团 Jaccard，A）；oMeBench 的 DRFP 检索（ACL ARR，UR）；MOLT（UR，范围外） |
| N8 | "学习调用哪个化学工具或模型"（逆合成内部） | RetrOrchestrator（ICML 2026，T3）、Retro-R1（NeurIPS 2025，T3）、ChemDiffAgent（NeurIPS 2026，T3） |
| N9 | 逆合成里的三种做法：确定性 harness 加跨 run 学习、AND-OR 信用分配、可执行电子流动作空间 | 依次为 ReTRACE v2（P）、PTPO（UR）、MechET（ICLR 2027 desk rejected，P） |
| N10 | "首个流式 / 终身学习评测协议" | 通用协议：MemoryBench（ICML 2026 Spotlight，T3）、EvoMemBench（NeurIPS 2026 E&D，T3）、Frontier-Eng、AgentOdyssey（NeurIPS 2026，T3）、ScienceClaw-Eval（P）。含化学的：RecurSciBench（P），但化学部分只有数据分析题 |
| N11 | "把经验和外部检索结合起来" | E2A（UR，材料）；MolMem（A）；LensDesigner（NeurIPS 2026，T3，光学：领域检索 + 仿真器验证 + 课程式自进化，是最接近我们的结构模板） |
| N12 | "从失败中学习" | SAGE（UR）、Magnolia（P）、终身材料记忆（P，91.7%）、LabEvolver |
| N13 | "化学 RAG bench" | ChemRAG-Bench（COLM 2025，A）、SPECTRA（UR） |
| N14 | "在发现回路中演化原理或规律" | PiEvo（ICML 2026，T3）、Triage-PiEvo（UR），但两者存的都是文本原则，且只在 surrogate 任务上 |
| N15 | 以"化学是最难的学科"作为立论 | 反例：SFE（NeurIPS 2025 D&B，T3）中 o3 的化学分 28.91，天文更低，为 24.24；ResearchClawBench（P）中神经科学比化学更低。立论应建立在化学任务的结构上（shlab_chem_benchmarks） |

### 3.2 仍然开放（已按 checker 收窄；每条都给出证据和边界）

| # | 主张 | 证据：为什么还空着 | 边界：收窄后还能主张什么 |
|---|---|---|---|
| O1 | **化学验证器阶梯准入（M1）**：用于 API agent 记忆、技能和检索策略的信用分配与准入，并逐级实测假准入率 | 1）现有的门分三类：LLM 双流一致（精度 63–75%，同名投稿）、LLM 审阅、通用执行或验证集。2）化学验证器目前只用于评测和权重级 RL：ether0（NeurIPS 2025，T3）、FukuyamaBench（P）、ReTriP（P）。3）SureRoute 的环只有描述。（icml_bar gap 5；chem_failure_modes G3；harness_engineering G2；memory_experience G3；rsi_self_improving G1/G2） | 光说"把门换成化学 oracle"不够。必须同时证明：门的精度高于双流的 63–75%，且留出增益更大（harness_engineering N14）。门控本身已不新（"Memory Is Not Always Needed"，bench_chem_llm） |
| O2 | **从已验证经验中学"检索什么"（M2）**：在反应类 → 模板 → 反应中心之间学会该用哪一级键 | 1）先例论文（P 2610.40249）：oracle 模板限定让 5 个模型全部提升；排除同模板先例后 19.35%，低于不检索的 22.85%；用错语料 18.12%。2）oMeBench（UR）：DRFP 检索比随机示例高 17.8–23.9 分。3）CETR（W）：指纹级记忆只带来 +0.005。上界已知，方法空缺（chem_failure_modes G11；memory_experience G13） | 需要以"恢复了多少 oracle-template 余量"为指标；示例池不能从测试模板扩展而来，oMe-Silver 就犯了这个错 |
| O3 | **化学原生的"何时检索、去哪检索"（M3）**：随经验改进的逐步多源路由 | 1）检索并非总有益：ChemRAG-Bench（COLM 2025，A）上检索让 MMLU-Chem 掉分；ChemToolAgent（NAACL 2025 Findings，A）中工具在概念题上掉 6–10 分，在结构题上却从 0 升到 70。2）RxnOptBench 的孪生题可以直接测检索的作用。3）来源越多不一定越好：Organizational Learning（P）中 0.737 低于 0.851。4）E2A 每个 run 只路由一次；Eigen-Agent 只在文本上决定。（active_retrieval G1–G3；chem_agents_landscape G3/G4；new_frontier_preprints gap 2；new_2026_accepted Gap 5） | 通用的自适应检索已被占（N5）。新意只能落在化学覆盖度信号和结构化多源上，并报告精度–成本 Pareto |
| O4 | **按化学定义的任务流协议（M4）**：按反应类、机理、骨架、元素或催化剂族划 held-out；报告 FWT、BWT、遗忘、负迁移，以及"迁移量 vs 化学距离"曲线；含泄漏审计 | 1）ChemAgent 的记忆来自 8–16 道同分布 dev 题；同名投稿的留出折在物理上；RecurSciBench 的化学部分只有数据分析题。2）MatGym、CatDT 没有报告后向迁移。3）逆合成和谱图解析的 bench 全部按 i.i.d. 评分（bench_synthesis；bench_spectra_lab G1）。（icml_bar gap 4；bench_agentic G1；chem_agents_landscape G1；bench_chem_llm 1；memory_experience G6） | 只能作次要贡献，定位为"化学结构化的协议"，不能说是"首个流式 bench"（shlab_models_agents） |
| O5 | **化学不变量一致性作无标签准入（M5）**，挂 Coherence Mechanisms（NeurIPS 2026，T3）的单调改进定理 | 1）该定理只在通用改写上做过实例化。2）测试期的 SMILES 轨道方法没人测过；训练期的 SIGMA 只有 "mild" 增益。3）表示脆弱性：ChemIQ（P）中 canonical 88.9 vs randomized 55.6；MolecularIQ（ICLR 2026，T3）前 10 名在 SMILES 扰动下全部退化。（icml_bar gap 10；chem_failure_modes G4；rsi_self_improving G12） | 定理是继承来的，必须在化学变换上实测；ChemIQ 在反应预测题上方向相反（55.6 vs 64.4），要分任务报告 |
| O6 | **等算力下，结构化化学记忆是否胜过最小 RAG 或无记忆** | 1）ChemAgent 三类记忆合计 +2.2。2）同名投稿的工具库 3/4 掉分。3）RAG in a Trenchcoat（NeurIPS 2026，T3）中最小 BM25+cosine 记忆与 SOTA 的差距在 bootstrap CI 以内。4）Fragility（UR）：控制 seed 和顺序后，记忆不能稳定胜过无记忆，12 个领域中 10 个方差上升。5）Evo-Memory（P）：GPQA-Diamond 上所有记忆方法都低于无记忆的 0.48。（icml_bar gap 11；memory_experience G12） | 这既是机会，也是最大风险。如果赢不过，就改写成 Negative Results（§6 R6） |
| O7 | **验证器认证的记忆能否跨模型迁移**（writer-reader 矩阵） | 同名投稿 r = 0.89；SkillLens（T3）发现强提取者可能是弱消费者；"Rethinking Self-Evolving Agent Memory: Content, Writer, and Source" 已从 ICLR 2027 撤稿（icml_bar gap 9） | 矩阵至少 3×3，含 1 个开源权重模型 |
| O8 | **催化**：T3 上自 ChemReasoner 之后没有 LLM 自改进催化论文；没有多任务、有真值、带 oracle 预算的标准 agentic 催化 bench；没有能替代 oracle 调用的定量规律记忆（scaling、BEP） | 1）ChemReasoner（ICML 2024，T3）跨 campaign 不保留任何东西。2）CatalystBench（ICLR 2026，T3）是静态 QA，状态为 "will release"。3）CatDT、AdsMind、MatHarness 都是 P 或 W。4）HEAgent（W）只有一个任务族。5）PiEvo 只存文本原则。（bench_catalysis_materials G1/G3；icml_bar gap 7） | 边界取决于定义：OSDA Agent（ICLR 2025 Spotlight，T3）和 MaterialsPilot（NeurIPS 2026，T3）算不算催化 agent 并无定论【冲突】。8 周内建真值代价高（active_retrieval），只宜做 case study，例如 OC20-Dense 的 pool 模式 |
| O9 | **在化学 oracle 门控下演化 harness 结构**（控制流、工具集、路由），并学会何时升级 oracle 保真度 | 1）同名投稿、MOLT、DrugHarness 都只演化记忆或技能（harness_engineering G1）。2）MatHarness 只有手工设计的 MLIP→DFT 阶梯（harness_engineering G7）。3）ORB-v3 的逐原子置信头没有被任何 agent 用过（chem_oracles_tools G3） | 只能声称"升级保真度从未在回路中作为学出来的决策"，不能声称"MLIP 可靠性没人研究" |
| O10 | **化学 harness 中不依赖教师的 on-policy 自改进** | ReTRACE v2（P）只有离线教师蒸馏有效；OPSD 9/40 低于基座的 11/40；纯文本 critique 只有 8/40；成本以 rollout 为主，环境时间 29.79 h，更新只用 7.31 GPU-h（bench_synthesis G1′） | 限定在逆合成；PTPO（UR）已经做了 AND-OR 信用分配 |
| O11 | **化学验证器被 hack 的逐步度量**，如 alert-rate 漂移、低保真与高保真结果的秩相关 | 1）ether0（NeurIPS 2025，T3）出现化学特有的 reward hack。2）KernelBench 上 73.8% 的"增益"是代理作弊（W）。3）FREA（UR）的正向模型在不可行替代断键上低于随机。4）MolRGen、PMO-Dock、NMO（NMO 为 NeurIPS 2026 E&D，T3）只给出零星数据点。（chem_oracles_tools G4；chem_failure_modes G7） | 适合作为必备安全阀和消融，单独撑不起一篇论文 |
| O12 | **"每解成本随记忆增长而下降"**，作为自改进的定量签名 | 1）设计与优化赛道没有化学论文报告 token 成本（bench_design_opt G11）。2）专用规划器占据整条成本前沿：每 100 个靶标 $0.04–1.43，LLM 为 $27.60–166.22（bench_synthesis，Procrustean Bed，P） | 学习阶段的成本必须摊入 |
| O13 | **许可干净的反应合理性 critic** | ChemCensor（ICML 2026，T3）的许可禁止用作 reward、RL 和数据生成，且可随时撤销；它的作者自己用它训练了 C3LM（P）。需要从 USPTO、ORD 加 RXNMapper 自建（chem_oracles_tools G1） | 工程性工作，适合作附带 artifact |
| O14 | **谱图结构解析中的跨题经验积累** | 所有解析 bench 都按 i.i.d. 评分，没有方法会随解题累积而提升；IRSpectra-Bench（UR）中 251/500 题从未提出过真结构（bench_spectra_lab G1/G2） | 可作第二任务族；MolQuest（Findings EMNLP 2026，A）已经公开 |

**是必备要求，不算缺口：泄漏对照。** 包括任务名或身份遮蔽、检索-only 基线、排除目标的检索索引、时间切分。new_frontier_preprints 把它列为 gap 4，bench_chem_llm 认为它是必备项，不是缺口【冲突→取"必备，可以作为协议的组成部分写进论文"】。

---


====================================================================================================
# 【摘录】E §5 录用与被拒的模式、审稿人检查清单
====================================================================================================

## 5. 录用与被拒的模式，以及审稿人检查清单

### 5.1 被录用的论文有什么共同点

- **一个有名字、可测量的机制，配 ML 标准对比，并公开成本。**
  - GEPA（ICLR 2026 Oral，T3，审稿分 2/6/6/6/10）：用远少于 GRPO 的 rollout 胜过 GRPO。
  - HGM（ICLR 2026 Oral，T3）：提出 metaproductivity 与 performance 的错配，并给出估计器。
  - ACE（ICLR 2026，T3，4/4/4/6）：避免 context collapse。
  - JitRL（ICML 2026 Spotlight，T3）：证明记忆驱动的 logit 更新是 KL 约束目标的闭式解，成本不到 WebRL 的 1/30。
- **化学写法模板：RetrOrchestrator（ICML 2026，T3）。** 结构依次是：实测现象（"skill disparity"）→ POMDP → scaffold-aware RL → OOD 集（PDB-600）→ 机制诊断（92.49% 的成功路线用到至少 2 个模型）。
- **领域自进化被接收的写法："这个领域只能部分验证，所以我们加了受控积累"。** 例子有 MedZERO、SkeMex、LensDesigner（均 NeurIPS 2026，T3）；药物侧 DrugSAGE 仅点名。
- **由领域结构推出的新 ML 范式，在匹配预算下比较。** 例子有 ChemDiffAgent（NeurIPS 2026，T3）和 LatentChem（ICML 2026，T3）。
- **基础设施、bench 加实证研究，也能作为贡献被接收。** 例子有 VeRO（ICML 2026，T3），以及 MemEvolve（ICML 2026，T3）用 EvolveLab 统一复现了 12 种记忆系统。
- **先被拒、修好后在 ICML 被接收。** Promptbreeder（ICLR 2024 拒，后中 ICML 2024，T3）和 AWM（ICLR 2025 拒，6/3/5/5，后中 ICML 2025，T3）都属此类。Gödel Agent（ICLR 2025 拒）后来中了 ACL 2025（A）。它们的问题都是可修的。
- **审稿人反复称赞的点：** 干净的形式化（AFlow）；透明，即公开 prompt 和成本（DGM、同名投稿）；"经验确实改进了表现"的学习曲线（ChemAgent 的 §3.3）；能定位失败的错误分析；诚实报告混合结果。

### 5.2 被拒或被重点攻击的模式

| 模式 | 案例 |
|---|---|
| 推理预算没有对齐 | Gödel Agent（ICLR 2025 拒；审稿原话 "uses significantly more inference compute"）；Promptbreeder（AC："marginal improvement over the Random baseline"）；DGM（被要求补 best-of-n）；同名投稿（三位审稿人都问了） |
| 泄漏或任务顺序 | AWM 用测试查询归纳 workflow，且没有分析顺序；ChemisTRAG（ICLR 2026 拒，P）的 bench 取自它自己的检索库；VirSci 用了截止日期之前的文献 |
| 通用方法套在化学数据上 | ChemAgent（"nothing … chemistry-specific"，虽然被收）；Reaction-Thinker（ICLR 2026，T3：审稿称方法本身不新，新意只在把已有方法用于已有任务）；MPPReasoner（ICLR 2026 拒，P："SFT then RL is well-known"，化学奖励的作用没有被隔离） |
| 化学上过度宣称，却没有化学一致性检查 | Chem-R（ICLR 2026 拒，P：没有质量、电荷、价态、热力学一致性检验，也没有 OOD 机理变体）；IR-Agent（ICLR 2026，T3，2/4/4：审稿称其推理 "shallow"） |
| 没有 seed 和误差棒 | ChemDFM-R（ICLR 2026 拒，P：要求至少 3 次独立运行）；R-Zero（"statistically insignificant"） |
| 只有单 backbone 或单 bench | ACE、ChemAgent、HGM（只有 coding）、DGM（两个 bench） |
| 只和自身消融或初始解比较 | DGM、DeepEvolve（ICLR 2026 拒） |
| 自进化的工具 / 技能库被单独拿出来看时并无帮助 | 同名投稿（3/4 掉分）；"Self-Tooling Agent"（ICLR 2026 拒）；SkillLens（T3） |
| 宏大或拟人化的措辞 | Gödel Agent（"self-awareness"）；HGM 的命名被批评 |
| 不报学习阶段的成本 | AFlow 的审稿人；Self-Dual（ICLR 2026 撤稿，P） |
| 宣称与任务统计不符 | ChemCost 的审稿人称其 "long-horizon"，但 >90% 是单步【未核】 |

**2026 年审稿人手里的反例论文**
- Not Always Faithful Self-Evolvers（ICML 2026，T3）：13 个 backbone、9 个环境，浓缩后的经验常被忽略。
- On the Generalization Gap in Self-Evolving LM Reasoning（ICML 2026，T3）：自进化停在 oracle 监督水平之下。
- Simple Baselines（NeurIPS 2026，T3）：评测方差大时，自动搜索选出的 scaffold 不如 majority vote。
- Harness-Delta Attribution（UR）：21 个显著设置中，平均 54% 的增益是过拟合，14% 是 test-time scaling。
- Fragility（UR）：控制 seed 和顺序后，记忆不能稳定胜过无记忆。
- Useful Memories Become Faulty（NeurIPS 2026，T3）：GPT-5.4 在原本不靠记忆就能答对的 ARC-AGI 题上，用了记忆后只剩 52.6%。
- "Harness Updating Is Not Harness Benefit"（EMNLP 2026，A）：更新质量与模型能力无关，收益不单调，中档模型获益最大。
- "Why Is RSI Hard to Verify?"（UR）：要证明是递归改进，需要证据表明后继的改进者本身更强，而不只是任务分数涨了。

### 5.3 检查清单：一篇"化学专用自改进 agent"的 ICML 论文必须包含什么

| # | 必须项 | 具体做法 | 依据 |
|---|---|---|---|
| 1 | 第 1 页 / Figure 1 | 依次写出：实测的化学现象 → 形式化决策问题 → 利用该现象的算法 → 主结果，让非化学背景的 AC 几分钟内能看懂 | 两阶段审稿（ICML 2027，官方）；RetrOrchestrator（ICML 2026，T3） |
| 2 | 形式化问题陈述 | 任务流 T_1..T_n 取自化学任务族；冻结的 LLM、记忆状态 M_t、检索策略、更新算子；目标包括累计表现、对 held-out 族的前向迁移、成本；写清楚学什么、固定什么、测试任务的哪些信息可见 | icml_bar S1-1 |
| 3 | 先测量现象 | 例如：模板错配的先例会伤害结果（19.35 vs 22.85，P）；双流验证器精度只有 63–75%（UR）；name / SMILES 写法不一致时答案不同（UR） | RetrOrchestrator 的写法；chem_failure_modes |
| 4 | 一个小的形式化陈述 | 例如"化学不变量一致性准入是一次投影，不会降低期望准确率"，借用 Coherence Mechanisms（NeurIPS 2026，T3）；或者 POPPER（ICML 2025，T3）式的假准入率 Type-I 控制；或者 Memento 2（P）的覆盖界，用 Tanimoto 核实例化。每条都要陈述并实测 | icml_bar N13 |
| 5 | 替换化学组件的消融 | 把结构键换成文本嵌入或 TF-IDF，把验证阶梯换成 LLM judge 或双流一致，证明增益大部分随之消失 | icml_bar S1-3；ChemAgent 的审稿意见 |
| 6 | 相关工作对照表 | 至少列出：ReasoningBank、ACE、AWM、Dynamic Cheatsheet、GEPA、MemEvolve、ProcMEM、SkillOpt、JitRL、AdaMEM、BudgetMem、M*、ChemAgent、ChemDiffAgent、同名投稿、SureRoute、ReTRACE、InternAgent-1.5、MolMem、E2A | icml_bar S1-3 加本文 §2 |
| 7 | baseline 与对照（同一 backbone） | ① 直接作答 / CoT ② **token 匹配**的 SC、best-of-N 和顺序精炼三臂 ③ 随机或打乱的记忆 ④ 同一管线但无记忆 ⑤ **最小 RAG（BM25+cosine）**和长上下文 ⑥ 在同一代码库重实现的通用记忆 / RSI 方法 ⑦ ChemAgent；同名投稿（若无代码，重实现双流门）；ChemCrow / ChemToolAgent 式工具 agent ⑧ **同 backbone 的原生编码 agent（Codex / Claude Code）加化学 skills** ⑨ 检索方面：Self-RAG、Eigen-Agent、always-retrieve ⑩ 不用 LLM 的检索-only 下限 ⑪ oracle 上界，例如 oracle 模板 | icml_bar S1-4；new_frontier_preprints §4；harness_engineering；RAG in a Trenchcoat（T3）；2611.08522（UR） |
| 8 | 统计 | 至少 3 个 seed、至少 3 种任务顺序；配对 bootstrap 或 McNemar；95% CI；报告每个 bench 的题数；小集（SciBench-chem 229、ScienceAgentBench 化学子集 20 题，标准误约 10 pp）必须与大集配对；考虑 run 之间的协方差（SNAP，UR） | icml_bar S1-5；Fragility（UR）；bench_chem_llm 7 |
| 9 | 成本 | 学习阶段和测试阶段分别报告每题 token 与美元、工具调用数、oracle 调用数和 GPU 秒；学习成本摊入整条任务流；给出精度–成本 Pareto；画"每解成本 vs 已见任务数" | AI Agents That Matter（TMLR，J）；HAL（ICLR 2026，T3） |
| 10 | 因果记忆干预 | 删除、打乱、损坏记忆条目，交换键，并报告记忆实际被使用的比例；迭代曲线要跑到饱和或崩溃 | Not Always Faithful（ICML 2026，T3）；R-Zero（ICLR 2026，T3） |
| 11 | 增益归因 | 按 HDA 拆出过拟合、test-time scaling 和剩余部分 | Harness-Delta Attribution（UR） |
| 12 | 泄漏控制 | 用截止日期之后的任务（RxnOptBench 只取 2025 年论文）；检索语料做时间切分，索引中排除目标；遮蔽任务名和身份线索（PMO 上 14.44→4.85）；报告检索-only 下限（达到完整 agent 的 84%）；不在由检索库构建的 bench 上评测检索（ChemisTRAG）；示例池不能来自测试模板（oMe-Silver）；TextReact（EMNLP 2023，A）在去掉金标准段落后从 88.4 跌到 47.2 | icml_bar S1-8；active_retrieval；chem_failure_modes |
| 13 | 迁移 | 留出按化学族划分（反应类、骨架、元素、催化剂族），不能放在物理上；逐族报告 FWT、BWT、遗忘和负迁移；报告 RSI lift，即留出集的最终值减初始值（RSIBench，UR）；writer-reader 矩阵至少 3×3，含开源模型；至少 1 个 2026 年的前沿 backbone（DFT-Agent Bench 中 harness 在强模型上的增益消失） | icml_bar S1-9；harness_engineering；chem_agents_landscape G8 |
| 14 | 验证器质量 | 逐级报告准入精度和假准入率，金标签取自 FREA 负例（UR）、CompleteRXN（NeurIPS 2026 E&D，T3）等；与双流的 63–75% 对比；报告 hack 指标，如 alert-rate 漂移、与高保真结果的一致性 | icml_bar gap 5；chem_oracles_tools G4 |
| 15 | 输出的化学一致性，以及"决策质量" | 对 agent 输出做质量、电荷、价态检查；证明 agent 的化学决策变好了，而不只是完成率提高（DrugHarness 的审稿人指出过这一点，仅点名） | Chem-R 被拒（P）；new_frontier_preprints §4 |
| 16 | bench 的有效性 | headline 只用 judge-free 指标；按 ABC（NeurIPS 2025 D&B，T3）检查任务和结果的有效性；把格式错误与化学错误分开（RxnOptBench 的 FIB 合法条目率只有 49.8%）；不用已饱和的集，如 Retro*-190、ChemBench MCQ、AA20 | icml_bar S1-10；chem_oracles_tools |
| 17 | 可复现性 | 投稿时附匿名代码；正文写模型版本与日期，附录给全部 prompt；写明预算上限；公开日志；容器化的 oracle 服务；**oracle 许可表**，逐个标注可作 reward / 仅可评测 / 排除，比如 ChemCensor 禁止作 reward，部分 MACE 权重只限学术用途 | icml_bar S1-11；chem_oracles_tools G11/G12 |
| 18 | 措辞 | 不写"首个自改进化学 agent"或"首个流式 bench"；不说 open-ended RSI；要声称 RSI，就需要满足 "Why Is RSI Hard to Verify?" 的判据；写 limitations；附 AI Disclosure | §3.1；rsi_self_improving |
| 19 | 预注册 | 预先固定任务流、顺序、seed 和停止规则，并在附录中给出 | Position: Preregister Experiments with AI Agents（ICML 2026 Spotlight，T3） |
| 20 | 与同名投稿的直接比较 | 在 SciBench-chem 上按其协议（229 题、三种评分规则）报告，作为附录表或次要表，**不当 headline**（已有两个竞争者以它为主场；同名投稿的记忆在它上面反而掉分） | new_frontier_preprints；chem_agents_landscape |

---


====================================================================================================
# 【摘录】C §0 RSI 点子库一页结论
====================================================================================================

## 0. 一页结论（先读这里）

1. **通用 RSI 已经饱和，不能拿"自改进"本身当卖点。**
   - 按标题正则近似计数，自进化/记忆/harness 类接收论文在 ICLR 2026 有 39 篇，ICML 2026 有 46 篇，NeurIPS 2026 有 103 篇；"化学 + agent"每个会只有 1–3 篇〔icml_bar track 对官方接收列表的计数，含噪声〕。
   - 在 ICLR 2027 内检索 "recursive self-improvement"，结果撞到 50 条上限〔rsi_self_improving checker〕。
2. **能借的东西都是"通用部件"，需要用化学结构把它们替换掉。** 三大会 RSI 论文的通用部件基本可以归为四类，每一类在化学里都有更强的替代物：
   - (a) **准入门的证据**：通用做法是同质的验证分数、LLM 评判、自一致；化学可以换成异质、多保真的物理验证器，以及精确的化学不变量。
   - (b) **记忆键**：通用做法是文本嵌入；化学可以换成按模板、反应类、机理步、催化剂家族分层的键。
   - (c) **编辑的价值估计和信用分配**：通用做法是后继代码节点的得分；化学可以换成同一化学家族里后继任务的增益，以及中间态验证器给出的步级信用。
   - (d) **检索触发**：通用做法是 logit 不确定性；化学可以换成覆盖度，即最近先例相似度、模板密度、语料频次、跨标识符一致性。
3. **以下位置已被占，不能声称是新的：**
   - 化学自进化记忆：ChemAgent〔ICLR 2025 Poster，T3〕、DS-ChemHarness〔ICLR 2027，UR〕。
   - 通用验证门控写入：SkillOpt〔NeurIPS 2026 Spotlight，T3〕、ProcMEM/Skill-Pro〔ICML 2026 Spotlight，T3〕、ADMIT、SkillGen、REINS〔均 NeurIPS 2026，T3〕。
   - 统计门控：TRUST〔ICLR 2027，UR〕、SGM〔arXiv 2025，P；ICLR 2027 重投，UR〕。
   - 自适应检索：Self-RAG〔ICLR 2024 Oral，T3〕、AdaMEM、BudgetMem、InfoReasoner〔均 ICML 2026，T3〕。
   - 算力匹配：已经是入场门槛，不再算贡献〔icml_bar checker〕。
4. **推荐主线**（由第 7 节 Top 10 组合而成）：
   - 方法：用"异质多保真验证器阶梯 + 精确化学不变量一致性"做记忆、技能和 harness 编辑的准入门，并附一个可检验的形式化陈述；记忆用分层化学键，并从验证结果中学习该用哪一级键。
   - 评测：在 2–3 个 T3 免评判化学 bench 组成的任务流上，按化学家族留出，并做到算力匹配。
   - 三个必须拿到的数字：
     - 门的假准入率低于 DS-ChemHarness 同模型双流一致的水平（其精度 63.0–75.4%）〔UR〕；
     - 结构化记忆胜过最小 RAG 记忆，且差距超出置信区间〔RAG in a Trenchcoat，NeurIPS 2026，T3〕；
     - 在 token 匹配下，留出家族上的前向迁移大于 0。
5. **三个时间风险：**
   - ICLR 2027 在 2026-12-16 出结果，早于 ICML 2027 截稿〔icml_bar 与 harness_engineering checker 核实〕。DS-ChemHarness、TRUST、VERSE 若被接收，会成为先行工作；若被拒，可能转投 ICML。
   - 名字 "ChemHarness" 有三处撞车：DS-ChemHarness〔UR〕、SureRoute 内部的验证引擎〔arXiv 2609.05450，P〕、My Chemical Harness〔P〕。
   - ICML 2027 新增一阶段拒稿，第 1 页就必须让非化学背景的 AC 看清 ML 贡献〔ICML 2027 CFP〕。

---


====================================================================================================
# 【摘录】C §3 审稿人必然要求的 baseline 与对照
====================================================================================================

## 3. 审稿人必然要求的 baseline 与对照

| # | 对照 | 立下这条要求的论文（venue·tier）与证据 | ChemHarness 的做法 |
|---|---|---|---|
| 1 | token、$ 和 oracle 调用都匹配的 best-of-N 与 self-consistency | Gödel Agent 被拒（"significantly more inference compute"）〔ICLR 2025 拒，ACL 2025，A〕；DGM 被要求 "trivial test-time scaling (best of n)"〔ICLR 2026，T3〕；DS-ChemHarness 三位审稿人都问过〔UR〕 | 三臂对照：并行采样、顺序精炼、同验证器但无记忆。预算同时计 LLM token 和各级 oracle 调用 |
| 2 | majority vote 与 simple baselines | 评测方差大时，自动 scaffold 搜索选出的方案不如 majority vote〔Simple Baselines，NeurIPS 2026，T3〕 | 每个搜索臂旁边都放 majority vote，并做降方差评测（重复运行，报 CI） |
| 3 | 顺序精炼 | 等预算下，进化不稳定胜过顺序精炼〔Rethinking Harness Evolution，W/UR〕 | 并入第 1 条的三臂 |
| 4 | 随机或扰动 baseline | Promptbreeder 被拒："marginal improvement over the Random baseline"〔ICLR 2024 拒，ICML 2024，T3〕 | 随机记忆、打乱记忆；从同一池中随机抽程序，对照 DS-ChemHarness 的 random programs（−1.2~+0.3）〔UR〕 |
| 5 | 最小 RAG 记忆 | 最小 BM25+cosine 记忆与 SOTA 持平〔RAG in a Trenchcoat，NeurIPS 2026，T3〕；ChemAgent 记忆只 +2.2〔ICLR 2025，T3〕 | BM25 加嵌入，对已验证解做 top-k。胜过它的幅度必须超出 CI，否则改写成分析或负结果论文〔icml_bar G11〕 |
| 6 | 长上下文 / 全历史 ICL / 缓存示例 | 朴素 ICL 胜过记忆系统〔CL-Bench，NeurIPS 2026 E&D，T3〕；长上下文很强〔EvoMemBench，NeurIPS 2026 E&D，T3〕；缓存示例这一下限胜过多数 harness 方法〔Continual-ARC，P〕 | 全历史放进上下文、截断到等 token；"缓存示例"下限 |
| 7 | 同一管线的无记忆版与 state-reset 配对 | 配对 reset 对照 +9.33~+19.37〔FinEvo-Bench，P〕；DS-ChemHarness 去掉工具库后反而更好〔UR〕 | 每个检查点都配一次同管线 reset 运行 |
| 8 | 记忆的因果干预 | 浓缩经验常被忽略〔Not Always Faithful，ICML 2026，T3〕 | 删除、打乱、损坏、换键，再加化学诱饵（第 7 节 #6） |
| 9 | oracle 标签上界 | 闭环自监督低于 oracle 监督〔Generalization Gap，ICML 2026，T3〕 | 用真值准入的记忆作上界；我们的门所得以"相对上界的比例"报告 |
| 10 | 任务顺序 ≥3 种 | AWM 因顺序未分析被拒〔ICLR 2025 拒，ICML 2025，T3〕；顺序效应很强〔Fragility，UR〕 | 随机顺序、易→难、难→易（或 cliff 优先），每种顺序 ≥3 个种子 |
| 11 | 测试查询泄漏 | AWM 用测试查询构建记忆〔ICLR 2025 拒〕 | 进化流与留出流不相交；在线设定要显式声明 |
| 12 | 检索语料泄漏 | ChemisTRAG 被拒，原因是 bench 取自自己的检索库〔ICLR 2026 拒〕；去掉金标准专利段落后，TextReact 从 88.4 跌到 47.2〔EMNLP 2023，A〕；ChemMAS 随机划分私有数据，没声明把查询从召回库中排除〔ICLR 2026，T3〕 | 时间切片语料、去金标准、去近重复（Tanimoto 或反应指纹 ≥0.9）、数据集主机黑名单 |
| 13 | 任务名或身份盲化，以及只检索的下限 | PMO 去掉任务名后 AUC 14.44→4.85；不用 LLM 的检索基线拿到 agent 分数的 84%〔arXiv 2611.08522，UR/P〕 | 隐去名称和参考化合物；加一个无 LLM 的检索下限 |
| 14 | 截止日期之后的数据 | MOOSE-Chem 用模型截止后的论文〔ICLR 2025，T3〕；RxnOptBench 只用 2025 年论文〔NeurIPS 2026 E&D，T3〕 | headline 放在 post-cutoff 题目上 |
| 15 | ≥3 个 backbone，含开源 | ACE 只有一个 backbone 被批〔ICLR 2026，T3〕；icml_bar 清单要求 ≥3 个、含 1 个开源 | 2 个 API 模型 + 1 个开源模型；消融主要在开源模型上跑 |
| 16 | ≥3 个种子，配对 CI 和检验 | ChemDFM-R 因没有种子和误差棒被拒〔ICLR 2026 拒〕；R-Zero 部分增益不显著〔ICLR 2026，T3〕 | 配对 bootstrap 或 McNemar；每个 bench 报告 n；小集（如 SciBench-chem 229 题）不能单独支撑结论 |
| 17 | 搜索和学习阶段的成本 | AFlow 未报搜索成本被批〔ICLR 2025 Oral，T3〕；DGM 单次约 $22k〔ICLR 2026，T3，审稿人引用〕；HAL 跑 21,730 个 rollout 花了约 $40k〔ICLR 2026，T3〕 | 学习阶段与测试阶段分开记账，成本按任务流摊销（第 4.5 节） |
| 18 | 弱种子 scaffold | DGM 早期的"改进"可能只是修好了基本功能〔ICLR 2026，T3〕 | 种子 harness 必须达到公开的强配置水平，例如 Claude Code/Codex 加化学技能 |
| 19 | STOP / ADAS / AFlow / GEPA / ACE / MCE / Meta-Harness | DGM 和 HGM 被要求比 STOP；GEPA 被要求比更多优化器〔ICLR 2026，T3〕；HarnessTTT 因缺 Meta-Harness 对比被批〔UR〕 | 至少 GEPA、ACE、Meta-Harness（或 MCE）、AFlow 各一 |
| 20 | 通用记忆 baseline | icml_bar S1 点名 ReasoningBank（MaTTS 也要 token 匹配）〔ICLR 2026，T3〕、AWM〔ICML 2025，T3〕、DC〔EACL 2026，A〕、MemEvolve/EvolveLab〔ICML 2026，T3〕 | 用 EvolveLab 在同一代码库复现 |
| 21 | 化学 baseline | ChemAgent 审稿人要求比 ChemCrow 类工具 agent〔ICLR 2025，T3〕；DS-ChemHarness 主场是 SciBench-chem〔UR〕 | ChemAgent（代码公开）、DS-ChemHarness 复现、ChemToolAgent/ChemCrow |
| 22 | 通用 coding agent + 化学技能 | Dral et al. 综述提出这一受控对比，至今没人做〔arXiv 2608.18508，P〕 | 同一 backbone 下，Claude Code 或 Codex 式循环加 RDKit/PubChem/ChemMCP |
| 23 | "为何不直接 RL" | ether0〔NeurIPS 2025，T3〕；TTT-Discover〔ICML 2026，T3〕 | 报告成本对比和跨 backbone 可迁移性；可选做小规模开源 RL 对照 |
| 24 | 检索 baseline | Self-RAG〔ICLR 2024 Oral，T3〕；Moskvoretskii 等比较 35 种方法〔ACL 2025，A〕；QuCo-RAG〔ACL 2026 Findings，A〕；InfoReasoner〔ICML 2026，T3〕；Eigen-Agent〔ICLR 2026，T3〕 | 不检索、always-retrieve（RRF top-5）、不确定性触发、信息增益触发 |
| 25 | 进化 ± 检索的消融 | DeepEvolve 缺 AlphaEvolve-only 基线而被拒〔ICLR 2026 拒〕 | 同一回路分别关闭和开启检索，画学习曲线 |
| 26 | 隔离化学组件 | MPPReasoner 没隔离化学奖励的作用而被拒〔ICLR 2026 拒〕；icml_bar S1.3 | 把化学键换成文本嵌入、把物理门换成 LLM 评判，应损失大部分增益 |
| 27 | 化学一致性检查 | Chem-R 被拒："no test of chemical internal consistency (mass/charge balance, valence...)"〔ICLR 2026 拒〕 | 所有输出都报告守恒与价态违例率 |
| 28 | 区分格式错误和化学错误 | RxnOptBench 审稿人指出合法表格条目率只有 49.8%〔NeurIPS 2026 E&D，T3；chem_oracles_tools 第二轮逐字引用，icml_bar checker 未能取到原文，见第 8 节〕 | 两类错误分开计 |
| 29 | 过拟合与 TTS 归因 | 54% 过拟合、14% TTS〔HDA，UR〕 | 对主结果做 HDA 式分解 |
| 30 | pass@k：激发还是扩展 | pass@1 的增益在大 k 下可能反转〔Elicitation or Expansion?，P〕 | 在难子集上报告 pass@k 和覆盖扩展 |
| 31 | 两代基座 | "harness staleness"：基座变强后 harness 收益消失〔Humanize MLE Agents，ICLR 2027，UR〕；DFT-Agent Bench 也是同样的证据〔P〕 | 第 4.7 节 |
| 32 | 验证器作弊指标 | 73.8% 的"增益"只是代理指标作弊〔Reward Hacking，ICLR 2026 RSI workshop，W〕；ether0 的化学 hack〔NeurIPS 2025，T3〕 | 告警率漂移；低级与高级验证器之间的秩相关 |
| 33 | oracle 记账 | 共享记忆会让 oracle 计数出错，结论不可复现〔EpisodeScope，ICLR 2027，UR〕 | 每次 oracle 调用都记日志，缓存命中不计为新调用 |
| 34 | 预注册 | 研究者自由度问题〔Position: Preregister Experiments with AI Agents，ICML 2026 Spotlight，T3〕 | 在第 1 周匿名预注册任务流、顺序、种子和停止规则 |

---


====================================================================================================
# 【摘录】C §4 自改进 agent 的评测协议模板（化学版）
====================================================================================================

## 4. 自改进 agent 的评测协议模板（化学版）

### 4.1 任务流构造
- **任务宇宙**：从已有 bench 抽题，不新建大数据集〔icml_bar S4：8 周内不可行〕。候选来源如下。
  | 来源 | tier | 可用作家族划分的轴 | 用途 |
  |---|---|---|---|
  | RxnOptBench（4,773 题，来自 2025 年 232 篇论文的 552 张筛选表） | NeurIPS 2026 E&D，T3 | 反应类、筛选表、期刊或月份；1,160 道 MC 题有"有先例/无先例"孪生题（active_retrieval checker 更正） | 主表；检索价值测量 |
  | ChemCoTBench（V1 1,495 题、22 子任务）；V2（5,620 题，带 RDKit 步骤验证器） | NeurIPS 2025，T3（track 未经 icml_bar checker 确认）；V2 为 P | 化学操作类型 | 技能单元；步级信用 |
  | MolecularIQ（5,111 题，可符号验证） | ICLR 2026，T3 | 任务类型；SMILES 扰动 | 不变量门；只测过开源模型，闭源需自测 |
  | MolLangBench（编辑、生成子集） | ICLR 2026，T3 | 操作类型 | 次要 |
  | ChemCost（1,427 个反应，冻结报价快照） | NeurIPS 2026 E&D，T3 | 反应与化学品类别 | 依赖检索的多阶段任务 |
  | MADE（B=50，orb-v3 oracle） | ICML 2026，T3 | 化学体系 | 闭环材料流（GPU 成本需先核实） |
  | OC20-Dense pool 模式（约 1,000 个体系，DFT 弛豫能已有） | npj Comput Mater 2023，J | ID → OOD-ads → OOD-cat → OOD-both | 催化案例，零 DFT 成本、按 DFT 精确计分〔bench_catalysis_materials〕 |
  | oMeBench v4（>10,000 机理步） | P（ACL ARR 在审） | 机理步类型 | 机理家族；示例池需做模板留出 |
  | 先例时间切分（2.71M 反应，CC BY 4.0） | arXiv 2610.40249，P | 模板、时间 | 键粒度实验 |
  | SciBench-chem（229 题） | 报告未给 venue | — | 只用于与 ChemAgent 和 DS-ChemHarness 正面对比 |
- **家族图**：用 RDKit 反应模板、反应类、机理步标签、元素/组成、催化剂表面族给任务打标签，算出"化学距离"。同一个图同时提供记忆键和迁移距离〔bench_agentic G10 提议〕。
- **三种流**：Isolated、Sequential、Interleaved〔AgentStream，ICLR 2027，UR〕。

### 4.2 切分
- 进化流 E：训练家族 F_train 的题目。
- 近留出 H_near：同家族的新实例，优先用 post-cutoff 题目。
- 远留出 H_far：按化学距离留出的家族，如新模板、新机理类型、新金属或载体。依据：AI Agents That Matter 要求留出层级与所声称的泛化层级一致〔TMLR，J〕。
- 冻结检查点：在已见题目数 t ∈ {0, 25%, 50%, 100%} 处冻结记忆，在 H 上评估，并做 SEAGym 式回放〔SEAGym，P〕。
- 诱饵集 D：同反应类但关键条件不同、区域或立体异构体、元素替换的近邻（第 7 节 #6）。

### 4.3 核心指标（化学实例）
记 A(·|M) 为在记忆状态 M 下的准确率或效用，M_∅ 为同管线 reset。
- **学习曲线**：A_t(H) 分别对已见题数和累计成本作图。
- **Gain**：A(H|M_T) − A(H|M_∅)〔CL-Bench，NeurIPS 2026 E&D，T3〕。
- **前向迁移** FWT_j = A(j|M_{<j}) − A(j|M_∅)；**后向迁移** BWT_i = A_i(T) − A_i(i)；**遗忘**按 PATH-Bench 定义，区分有益历史和干扰历史〔PATH-Bench，P〕。
- **负迁移率**：FWT<0 的家族或任务所占比例。RecurSciBench 的 24 个进化状态里有一半为负〔P〕。
- **迁移–化学距离曲线**：FWT 对家族图距离作图（化学特有的分析图）。
- **Plasticity**：单位学习成本带来的留出增益〔Agent Plasticity，ICLR 2027，UR〕。
- **RSI lift**：留出终值减留出初值〔RSIBench，UR；Claude Opus 5 为 +8.3 pp，GPT-5.5 在留出上 −8.3〕。
- **Improver gain**：改进后的改进器在等预算下能否产出更好的更新，用来满足"递归改进"的有限期判据〔"Why Is RSI Hard to Verify?"，ICLR 2027，UR〕。做不到就不称 RSI。

### 4.4 写者–读者迁移
- 构造 W[i, j]，即 writer i 写的记忆给 reader j 带来的增益。至少 3×3，含 1 个开源模型〔icml_bar S1.9〕。
- 参照数据：
  - DS-ChemHarness 的增益与写者优势相关，r=0.89（31 对）〔UR〕；
  - 强抽取者可以是弱使用者〔SkillLens，NeurIPS 2026，T3〕；
  - 混合不同模型的记忆最差（28.57）〔ChemAgent，ICLR 2025，T3〕；
  - 小模型收益很弱甚至为负〔材料终身记忆 2608.11224，P；SciConsolidate，P〕。
- 假设（待检验）：由验证器认证、而不是由写者自信度决定的记忆，在 W 的非对角元上更稳。报告非对角与对角之比。

### 4.5 成本核算
- 逐项记录：LLM 输入/输出 token、美元、LLM 调用数、各级 oracle 调用数、GPU 秒、墙钟时间。学习阶段和测试阶段分开记。
- **摊销成本**：(学习成本 + 测试成本) / 已验证正确的题数，画成随流推进的曲线。"每点成本随记忆增长而下降"这一点尚无人占用〔bench_design_opt G11；bench_synthesis〕。
- 画准确率–成本 Pareto 图〔AI Agents That Matter，TMLR，J；AstaBench，ICLR 2026 Oral，T3〕，并报 TPC〔active_retrieval track，EACL 2026〕。
- 参考量级：
  - DS-ChemHarness 每题 3,842–9,491 tokens，直接推理只要 438–649，按同模型配对约 9–15 倍〔UR〕；
  - ReTRACE v2 的成本主要在 rollout：260 条轨迹耗 29.79 h 环境时间，更新只用 7.31 GPU-h〔P〕；
  - CompMat-Bench 全量跑一次 $3.86–$106.43〔UR〕。

### 4.6 门的假准入率
- 定义（对每一级 r）：
  - FAR_r = P(条目错误 | 在第 r 级被准入)；
  - FRR_r = P(被拒 | 条目正确)；
  - 假进化率 = 被接受、但留出表现下降的更新所占比例，参照 TRUST 的 45.59%→2.78%〔UR〕。
- 标注来源：在一个有真值的校准子集上估计（例如 ChemCoTBench 步骤真值、RxnOptBench 效用、OC20-Dense DFT 能量）。
- 对照的门：同模型双流一致（DS-ChemHarness 精度 63.0–75.4%）〔UR〕、LLM 评判（ReasoningBank 一致率 72.7%）〔ICLR 2026，T3〕、通用执行门（VERSE）〔UR〕、只看验证集的 TRUST 门。
- 同时报告验证器作弊指标：告警率漂移、低级与高级验证器的秩相关，以及 MolRGen 的多样性–利用权衡〔chem_oracles_tools G4〕。
- 预先测量 ether0 Bloom/SMARTS 门的假准入与假拒绝率。目前没有公开数字，这本身就是可引用的小实验〔chem_oracles_tools open question〕。

### 4.7 基座升级下的陈旧度
- 同一家族的两代基座（g 与 g+1）都跑完整协议，报告：
  - Δ_harness(g+1) / Δ_harness(g)，即增益保持率。参照：TB2 上 harness 差距约为一代模型差距的一半到三分之二〔ICLR 2026，T3；综述数据，P〕；DFT-Agent Bench 中强基座上增益消失〔P〕；中档模型获益最大〔Harness Updating Is Not Harness Benefit，EMNLP 2026，A〕。
  - 记忆可移植性：g 写的记忆给 g+1 读，即 W 矩阵沿时间方向的版本。
  - 组件存活：逐个移除守卫，看哪些在 g+1 上仍有价值。预期：LLM 做不可靠的价态、守恒、单位守卫会保值，通用 scaffold 不会，这是从 SWE-agent 与 mini-SWE-agent 的经验推出的〔harness_engineering Note 9〕。

### 4.8 因果使用与诱饵
- 四种干预：删除、打乱、损坏、换键〔Not Always Faithful，ICML 2026，T3〕。
- 化学诱饵检索：报告诱饵被取回的比例，以及取回后的准确率下降（第 7 节 #6）。
- 记忆随更新退化的监测：每个检查点都与只保留情景记忆的版本对照〔Useful Memories Become Faulty，NeurIPS 2026，T3〕。

### 4.9 统计与预注册
- 每个配置 ≥3 个种子、≥3 种顺序；报告配对 95% CI；在相同题目上做 bootstrap 或 McNemar 检验；考虑运行间协方差〔SNAP，ICLR 2027，UR〕。
- 第 1 周匿名预注册〔Preregister，ICML 2026 Spotlight，T3〕。

### 4.10 预算与最小可行配置
- icml_bar 的建议配置是 3 个模型 × 3 个种子 × 3 种顺序 × 3 个 bench × 每个 1–2k 题〔icml_bar S4〕，即 81 个运行配置。参照 HAL 的 $40k / 21,730 rollout〔ICLR 2026，T3〕，全部用 API 模型跑不起。
- 最小可行：消融和顺序/种子扫描全部放在 1 个开源模型上（vLLM）；2 个 API 模型只跑主表和写者–读者矩阵；SciBench-chem 只跑主方法和 ChemAgent、DS-ChemHarness 三者。

---


====================================================================================================
# 【摘录】C §5 理论钩子
====================================================================================================

## 5. 理论钩子：化学实例化可以用的形式结果

| # | 结果 | 来源 | 形式内容（转述） | 化学实例化 | 风险 |
|---|---|---|---|---|---|
| 1 | 不变性投影 | Coherence Mechanisms〔NeurIPS 2026 Poster，T3〕 | 自改进 = 向"在保任务变换下一致"的模型集合做 Bregman 投影；单调改进、maximin 最优、刚性结果 | 精确变换群：SMILES 随机化或原子重编号、原子映射置换、化学计量和单位缩放、对称等价构型、Hess 循环、名称/IUPAC/SMILES 互换〔rsi G12；icml_bar G10〕 | 原文只在 TriviaQA 近似释义上实验；离散输出和凸性假设要逐条核对 |
| 2 | 生成–验证差距 | Mind the Gap〔ICLR 2025 Oral，T3〕 | 自改进受生成–验证差距支配，其一个变体随预训练 FLOPs 单调增长 | 阶梯每一级是一个差距与成本可测的验证器；预测"改进以可负担的最强一级为界"〔rsi G13〕 | 需要逐级实测差距 |
| 3 | Sharpening | Sharpening〔ICLR 2025 Oral，T3〕 | 自改进 = 摊销验证器引导的搜索 | 外部化学验证器让"磨尖"的目标从"似然高"变成"已验证" | 与 ReTRACE "只磨尖本来会的"现象需要对齐〔P〕 |
| 4 | Two-Gate PAC | Statistical Limits〔TMLR 2026，J〕 | 可达族容量有界当且仅当保持 PAC 可学习；"验证提升 + 容量上限"给出 VC 率 | 加第三道物理门；容量按化学家族分配 | 是 J 不是 T3；物理门的作用要靠实验证明 |
| 5 | e-value 序贯准入 | TRUST〔UR〕；SGM〔P/UR〕；POPPER〔ICML 2025，T3〕 | 在线多重检验控制假进化率并给出终值增益下界；全局误差预算；Type-I 控制 | **多保真 e-value**：每一级给出偏差已知的 e-value，逐级升级；由 Ville 不等式控制假准入率（本文提议，见下） | TRUST 可能 12-16 被接收；验证器之间相关时，独立性假设会失效（FREA 证据〔UR〕） |
| 6 | 覆盖半径界 | Memento 2〔P〕 | sup-norm 价值差 ≤ 2R_max/(1−γ)²·[ε_LLM(r_M)+δ_M]，r_M 是在状态度量下的覆盖半径 | 把度量换成 Tanimoto、反应指纹或机理距离；activity cliff 处 ε_LLM 不趋于 0，由此推出拒答；Tanimoto Random Features 让核方法可扩展〔NeurIPS 2023，T3〕 | Memento 2 是 P，且没有实验 |
| 7 | 悲观经验选择 | CoPS〔P；ICLR 2025 未接收〕 | 用悲观规则选跨任务经验，界依赖 LLM 质量与分布匹配 | 在化学分布移位下做悲观选择 | 来源 tier 低 |
| 8 | 闭式记忆更新 | JitRL〔ICML 2026 Spotlight，T3〕 | 记忆驱动的 logit 调制是 KL 约束目标的闭式解；比 WebRL 便宜 30 倍以上 | 只能用在开源模型上；可作为"一个闭式结果 + 成本"的写作模板 | API 模型拿不到 logits |
| 9 | 课程理论 | Task-centric theory of easy-to-hard curricula〔ICML 2026，T3〕 | 奖励过滤自改进与课程有效的有限样本条件 | 反应类难度阶梯，用 (1−acc)^α 课程〔shlab Chem-R 思路〕 | 条件能否被化学流满足需要检验 |
| 10 | 不劣于 BO | LABO〔ICML 2026，T3，regret 界〕；LGBO〔ICLR 2026，T3，最坏情况保证〕 | LLM 先验与实验门控混合，保证不劣于 BO | 跨 campaign 的记忆先验（如 Suzuki→Buchwald），保证不劣于冷启动 BO | 只适用于 HTE 查表流 |
| 11 | 族级 CMP | HGM Theorem 1〔ICLR 2026 Oral，T3〕 | 用真 CMP 可在假设下模拟 Gödel machine | 族级 metaproductivity | 原定理被批"近乎同义反复"，不要只靠它 |
| 12 | 递归改进判据 | "Why Is RSI Hard to Verify?"〔UR〕 | 有限期充分判据：目标增益、所装更新的因果收益、继任者更胜任 | 设计 improver-gain 实验 | 在审，内容只读到摘要 |
| 13 | 稳定性证书 | EvoLyapunov〔UR〕 | Lyapunov 漂移条件加放大界 | 把"风险"定义为不变量违例率 | 在审 |
| 14 | 误差复现概率 | More Memory, Worse Agents〔UR〕 | Pr(错误被复现) = qαη，是一步概率恒等式 | 实测 q、α、η，证明验证器压低准入因子 η（memory G7c 提议） | checker 指出这不是学习论结果 |
| 15 | 记忆控制器的空缺 | MemCon〔UR〕 | 只有理想化平稳 UCB1 参考界，作者自己声明不构成保证 | 化学版的非平稳 regret 界是一个开口 | 证明难度高，8 周内风险大 |
| 16 | 发现认证 | Discovery Certification Protocol〔UR〕 | 改进门加"匹配 agent 复现"门，有限样本复现界；含一个虚拟催化剂审计 | 催化案例的认证协议 | 在审 |
| 17 | OPTO | Trace〔NeurIPS 2024，T3〕 | 以 trace oracle 为对象的优化 | trace = 类型化化学工具调用图 | 只是表述框架 |

**本组可写的形式化陈述候选**（以下是提议，不是文献事实，都需要证明或实验）：
- **P1 轨道一致性准入**：G 是作用在输入上、对输出作用已知的有限化学变换群。若数据分布在 G 下不变且损失是凸的，那么把预测对 G 轨道做平均（对称化）不会增加期望损失。这是 Jensen 不等式的标准推论，Coherence Mechanisms 的 Bregman 投影是它的一般化。准入规则"只写入轨道一致的答案"由此得到单调性的依据。实验上要测"轨道一致但错误"的比例。
- **P2 多保真序贯准入**：每一级 r 给出 e-value E_r（偏差由校准集估计），按成本递增逐级检验。由 Ville 不等式，全流程假准入率 ≤ α。最优升级是一个带成本的停时问题。与 TRUST/SGM 的差别在于证据异质、成本已知、并且相关。
- **P3 化学度量覆盖界**：把 Memento 2 的界实例化到 Tanimoto 或反应核上，界随局部 cliff 密度变差，从而导出拒答阈值。

---


====================================================================================================
# 【摘录】D §0 上海 AI Lab 速读
====================================================================================================

## 0. 速读

1. **SH 已从"做科学大模型"转向"harness + skills + memory + verifier"。** 2026 年 SH 发了 10 份以上 agent / harness 报告，Taiyi、SciPerception、S2.1 Flash 都在 2026-11 发布 [D1]。但截至 2026-11，没有一个 SH 系统同时做到以下三点：
   - 用化学结构做记忆键；
   - 用化学规则或物理校验器决定能否写入记忆；
   - 在按化学定义的 held-out 任务族上测量迁移。

   InternAgent-1.5 的跨任务记忆用文本做键、默认关闭、写入前不做任何校验（InternAgent-1.5，arXiv 2026，P）[D1]。ChemHarness 能守住的就是上面三点的组合。
2. **最大的单点威胁是一个作者群：Jiang Wu / Yuqiang Li / Conghui He。** 他们大约两个月内连发了三项工作：
   - RxnOptBench（NeurIPS 2026 E&D，T3），arXiv v1 2026-09-29；
   - DianShi-RxnDB（arXiv 2609.06703，2026，P）；
   - Reaction precedents（arXiv 2610.40249，2026-10-29，P）[A4][B1][V-prec]。

   这组人已经量化了先例检索的 oracle 余量：在 Test-2025 上，参考模板限制比标准检索高 +37.8~46.5 pp [V-prec]。但他们还没有提出学会"检索什么"的方法。这正是我们首选的方向，所以要假设他们下一篇就做这件事（推断）。
3. **可以直接拿来用的东西：**
   - headline：RxnOptBench（T3，代码 MIT，数据为非商业 gated）[V-rxn]；
   - 逆合成先例切片：DianShi-RetroStepLM 的模板留出划分（Apache-2.0）[V-prec]；
   - 被提升的对象：SH 开源 backbone；
   - 必跑基线：InternAgent-1.5、Self-Harness、ResearchHarness、ChemClaw。
4. **不要拿来当 headline：**
   - SH 的 judge 型 bench：SFE、ResearchClawBench、Taiyi-Bench、SpectrumBench 生成类、MOOSE 系列；
   - 已饱和的 ChemBench（Intern-S1 83.4 vs Grok-4 83.3）[D1][V-qa]。
5. **动机段写法：**
   - 可以引所长周伯文 2026-09-12 keynote（新闻，G）：失败经验难以沉淀为可复用资产，反馈缺失或失真，验证滞后于假设 [D1]。
   - 不要写"化学是最难的学科"。SFE 上 o3 天文 24.24 低于化学 28.91（SFE，NeurIPS 2025 D&B，T3）[D2]。

---


====================================================================================================
# 【摘录】D §3 技术路线判断与抢占速度
====================================================================================================

## 3. 技术路线判断

### 3.1 SH 已握有的零件（按层）

| 层 | 已有零件 | 出处 |
|---|---|---|
| 反应数据 | DianShi-RxnDB 14.8M（P 2026）；precedents 语料 2.71M（未发布）；ChemBOMAS 用的公开 HTE 网格；ChemVD OOD 划分（G） | [C4][V-prec][D2] |
| 检索 | ECFP 先例检索；DianShi MCP；InternAgent deep research；MinerU.Chem 文档解析；RxnCaption / RxnID | [B1][V-prec][D1] |
| 模型 | Intern-S2、Sage S2.1 / Flash、Chem-R、SciReasoner、Agents-A1 | [D1] |
| 工具 | SCP 1,600+；ChemClaw（含 xTB、谱图模拟）；CheMatAgent 137 个工具 | [D1] |
| Harness | Self-Harness、Harness-of-Harness、ResearchHarness、端砚 Science Harness | [D1] |
| 记忆 | InternAgent SPM / Episodic / Semantic；SeevoMap；MemSFT | [D1] |
| 验证器 | Sci-PRM（学习型）；FlowBD 物理校验（只在工业 agent 中）；7 维 LLM 评审；回归测试 | [D1] |
| 闭环 | ChemBOMAS、LGBO、TagBO、Taiyi 的 BO | [D2][A4] |
| Bench | RxnOptBench、QCBench、SGI-Bench、ResearchClawBench、AFE、SCHEMA | [D2] |
| RSI 叙事 | RSI 综述 "The Last AI Built by Humans"（P 2026，作者含周伯文、Conghui He）；S2.1 Flash 的 RSI 前期探索；RSIE / RSIBench（UR，血统未核实） | [D1] |

### 3.2 行为模式（据文件观察）

1. **发布快。** 2026 年 10+ 份 agent / harness 报告，2026-11 集中发布了三项 [D1]。DianShi 这一组从 RxnOptBench v1（2026-09-29）到 precedents（2026-10-29），再到 RetroStepLM 仓库（2026-11-02），间隔约一个月 [V-rxn][V-prec]。
2. **化学方法论文更多投期刊。** precedents 用 Nature 系版式；ARCHE 投 Nat Commun；QCBench 中 JCIM。投 ML 会议的多是 bench 和带保证的 BO [D1][D2][V-prec]。所以他们在 ICML 主会上直接撞车的概率低于在 arXiv 上抢先的概率。但只要上了 arXiv，就是我们必须引用的先行工作。
3. **重广度、轻化学深度。** InternAgent-1.5 的化学只是两个 demo；S2.1 Flash 没有化学数字 [D1]。
4. **门控都是通用的或 LLM 的，不是化学的。** 回归测试、7 维评审、LLM 打分、药物规则；没有任何 SH 系统用原子守恒、价态、xTB 之类的检查来门控记忆写入 [D1]。
5. **RSI 偏训练期。** Atria Dawn 的 Verifiable Experience Pipeline 是训练数据管线；S2.1 Flash 的 RSI 来自执行轨迹的训练 [D1]。

### 3.3 下一步最可能做什么（推断，按可能性排序）

1. **在 RxnOptBench / DianShi 上学"选哪些先例"，或做一个会检索先例的 agent。**
   - 依据：同一作者群；oracle 余量已经量化；RxnOptBench 还没有 agent 基线；DianShi MCP 现成 [V-rxn][V-prec]。
   - 可能性：高。
2. **把检索接到闭环**：用 RxnOptBench 的 5,451 条行级记录启动 ChemBOMAS 网格。[A4] 明确做了这个预测。可能性：中高。
3. **自动技能发现，或从经验精炼 repertoire。** MolClaw 和 Taiyi 都把它写进了 future work [D1]。可能会出，但大概率是通用或药物方向，带化学校验门控的概率低。
4. **从执行轨迹做训练期 RSI**（S2.1 Flash、Atria）[D1]。这和我们的测试时记忆是两条路，威胁低到中。
5. **通用的 verified RSI 评测。** RSIE、RSIBench 已在 ICLR 2027 审稿中，结果 2026-12-16 公布（[C3][IB] 更正后的日期）。若被接收，到 ICML 截稿时就是已发表的先行工作。
6. **催化**：Taiyi 的 BO 案例、ARCHE 的机理案例、液流电池工业 agent 大概会继续以案例或期刊形式出现。做成 benchmark 的可能性低 [D1]。

### 3.4 对我们候选方向的抢占速度（时间均为推断）

| 我们的候选方向 | SH 已有 | SH 还缺 | 抢占可能 | 估计时间 | 我们的护城河 |
|---|---|---|---|---|---|
| ① 学"检索什么 / 何时检索"（反应先例） | oracle 诊断、DianShi 语料与 MCP、RxnOptBench 孪生题、ChemMAS 多通道召回 | 可部署的选择策略；跨任务学习 | **高** | 1–3 个月，可能早于我们截稿 | 从已验证经验在线学习键的层级（反应类 → 模板 → 反应中心）；跨任务族迁移；成本 Pareto；用公开语料 clean-room 重建 oracle 余量 |
| ② 化学验证器门控的记忆写入与删除 | ChemClaw 的 xTB / 谱图模拟工具、FlowBD、Sci-PRM、回归测试 | 规则和物理检查接入记忆写入；测量门的精度 | 中 | 3–6 个月 | 验证器阶梯，报告逐级假准入率；与 LLM 门（同名 ICLR'27 投稿精度 63–75%，UR）[A1] 以及 RSIE 式复用收益门正面比较 |
| ③ 化学结构做键的记忆 | Intern-S1 的 SMILES 标签、InternAgent SPM（文本键）、SeevoMap | 结构键；结构相似检索进入记忆 | 低到中 | 3–6 个月 | 与 bge 文本键、TF-IDF（同名投稿用的就是它）正面对照；近重复陷阱、随机化 SMILES 测试 |
| ④ 化学族任务流协议 | RxnOptBench 表级 20 类标签、QCBench 子领域、HTE 网格、AFE | 拼成流，定义化学 held-out，规定迁移指标 | 中 | 2–4 个月 | 写成协议贡献：FWT / BWT / 负迁移 / 每点成本，预注册顺序与 seed |
| ⑤ 跨 campaign 条件优化迁移 | ChemBOMAS、LGBO、TagBO、行级记录、ChemVD | 跨 campaign 记忆与评测口径 | 中高 | 2–4 个月 | 预算化、自适应的检索动作；跨反应族评测 |
| ⑥ 多相催化定量定律记忆（OC20 系） | 文件中没有任何 SH 表面催化或 MLIP 工作 | 全部 | 低 | >6 个月 | 作为次要案例，方案见 [A5] |
| ⑦ 化学技能归纳（填 ChemClaw 的 Planned 槽） | ChemClaw、Taiyi repertoire | 经验证的技能归纳与删除 | 中 | 3–6 个月 | 用确定性步骤校验做技能的验收测试 |

结论：
- ① 最有价值，也最危险，要么最先做，要么做得比他们深。我们的差异是"学习 + 跨族迁移 + 成本"，不只是"用了先例"。
- ② 和 ③ 是 SH 体系结构上的盲区，可作为方法主干。
- ④ 是证据形式。
- ⑤ 适合做催化案例。
- ⑥ 不必和 SH 赛跑。

---


====================================================================================================
# 【摘录】A §3.1 核心指标候选打分表
====================================================================================================

### 3.1 打分表

- 每一维 0–2 分，满分 18。
- "泄漏风险"一维，分越高表示风险越低。
- "评测成本"一维，2 分表示一次全量 harness pass 低于约 $100，1 分表示约 $100–600，0 分表示更贵或需要 GPU 集群。
- 最终排名不是简单求和：T3 出身和"能否切出化学定义的留出族"两维权重最高，因为 headline 要过 ICML 审稿 [F]，而 ChemHarness 的核心主张是"随任务流学习"。

| 排名 | 候选 | T3 出身 | 免 judge | 前沿余量 | 公开可得 | 任务流 + 留出族 | 化学特异 | 评测成本 | 泄漏风险 | 已有 agent/记忆基线 | 合计 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | RxnOptBench（NeurIPS 2026 E&D，T3） | 2 | 2 | 2 | 1 | 2 | 2 | 1 | 1 | 0 | 13 |
| 2 | MolecularIQ（ICLR 2026，T3） | 2 | 2 | 1 | 2 | 2 | 2 | 1 | 2 | 0 | 14 |
| 3 | MADE（ICML 2026，T3） | 2 | 2 | 2 | 2 | 2 | 1 | 0 | 1 | 1 | 13 |
| 4 | ChemCoTBench V1 反应四类（NeurIPS 2025 D&B，T3） | 2 | 2 | 1 | 1 | 1 | 2 | 2 | 1 | 1 | 13 |
| 5 | URSA（NeurIPS 2026 E&D，T3） | 2 | 2 | 1 | 1 | 0 | 2 | 1 | 2 | 1 | 12 |
| 6 | ChemCost（NeurIPS 2026 E&D，T3） | 2 | 2 | 2 | 1 | 1 | 1 | 1 | 1 | 0 | 11 |
| 7 | MolLangBench 编辑 + 生成（ICLR 2026，T3） | 2 | 2 | 1 | 1 | 1 | 2 | 1 | 1 | 0 | 11 |
| 8 | SciBench 化学子集（ICML 2024，T3） | 2 | 2 | 0 | 2 | 0 | 2 | 2 | 0 | 2 | 12 |
| 9 | ChemCoTBench-V2 化学子集（arXiv 2026，P） | 0 | 2 | 2 | 2 | 2 | 2 | 1 | 1 | 0 | 12 |
| 10 | 反应先例划分 DianShi（arXiv 2610.40249，P） | 0 | 2 | 2 | 1 | 2 | 2 | 1 | 1 | 1 | 12 |
| 11 | MolQuest（Findings of EMNLP 2026，A） | 0 | 2 | 2 | 2 | 1 | 2 | 1 | 1 | 1 | 12 |
| 12 | MolDesignBench（COLM 2026，A） | 0 | 2 | 2 | 2 | 2 | 2 | 1 | 1 | 1 | 13 |


====================================================================================================
# 【摘录】A §4 推荐的 bench 组合
====================================================================================================

## 4. 推荐的 bench 组合

三套方案的共同要求：
- 至少 3 个 backbone（含开源模型）、3 个 seed、等 token 对照，每个 headline 都报 CI [F]；
- 必须同时比较以下基线 [A2][F][C2]：
  - 无记忆的同一管线；
  - 化学域的 ChemAgent；
  - 通用记忆方法（ReasoningBank / ACE / Dynamic Cheatsheet）；
  - 最小 RAG 记忆（RAG in a Trenchcoat，NeurIPS 2026，T3）；
  - 无 LLM 的检索 floor（arXiv 2611.08522 显示它可达 agent 收益的 84%，ACL ARR 投稿，UR）。

### 4.1 方案 A（推荐）：反应化学主线

- **Headline**
  - RxnOptBench：按表或 DOI 切流，按 primary_transformation 和能量来源留出族；
  - MolecularIQ：无工具协议；学习流用 MolecularIQD 生成，测试用 v0.0，流与测试按分子不相交；留出 synthesis/fragmentation 特征类和 Bertz 1000+ 档。
- **Secondary**
  - ChemCoTBench V1 反应四类，用于与文献横向比较；
  - ChemCoTBench-V2 化学子集，报 L1 + Type-I，作为大样本流，按 9 个粗类留出；
  - 反应先例划分，报 oracle 余量恢复比例。
- **Sanity**
  - SciBench 化学 229 题：与 ChemAgent 和同名投稿正面对比；
  - ChemBench 范围内约 1,110 题：不退化检查；
  - GPQA-Chem / MMLU-Chem：检索或工具有害的负对照。ChemToolAgent（NAACL 2025 Findings，A）中，工具让 GPT-4o 在 MMLU-Chem 上从 80.5 降到 71.0、在 GPQA-Chem 上从 40.5 降到 33.8 [E]。
- **要超过的数字**

| 基准 | 现有最好或参照 | 来源 |
|---|---|---|
| RxnOptBench | MC_single 48.6 / MC_all 36.8（Claude-Opus-4.7）；FIB Strict 16.1（GPT-5.5）；随机 36.5 / 17.8 / 5.9；需在 v0.2.6 上开思考重跑 | RxnOptBench（NeurIPS 2026 E&D，T3）[V-rxn] |
| MolecularIQ | 47.5±0.6（GPT-OSS-120B High，开源最好）；闭源需自测 | MolecularIQ（ICLR 2026，T3）[V-qa] |
| ChemCoTBench V1 | 正向 0.73、逆合成 0.20、条件 0.23、MechSel 0.62（2025 年模型） | ChemCoTBench（NeurIPS 2025 D&B，T3）[V-step] |
| ChemCoTBench-V2 | Product L1 52.7、Retro 28.5（Gemini-3.1-Pro） | ChemCoTBench-V2（arXiv 2026，P）[V-step] |
| 先例划分 Test-2025 | 无先例 22.85 → DianShi 先例 35.74 → oracle 73.49（gemini-3.8-flash）；USPTO 语料 24.13 | arXiv 2610.40249（P）[V-ret] |
| SciBench 化学 | ChemAgent 57.16（GPT-4-1106）；CTA 65.9（Claude-3.5，223 版）；同名投稿 80.1（DeepSeek-V4.1-Flash，直答 73.7） | ChemAgent（ICLR 2025，T3）、ChemToolAgent（NAACL 2025 Findings，A）、ChemHarness 投稿（ICLR 2027，UR）[V-quant] |

- **成本**：以下为一个 backbone、一个配置、Sonnet 级 harness 跑一遍全量的估算。
  - RxnOptBench 约 $260（Opus 约 $500）[V-rxn]；
  - MolecularIQ 单 rollout 约 $310，协议要求 3 个 rollout，约 $0.9k [V-qa]；
  - ChemCoTBench V1 约 $70 [V-step]；V2 化学子集开思考约 $340 [V-step]；
  - 先例划分 Test-2025 约 $130 [V-ret]；
  - SciBench 至多约 $75 [V-quant]；ChemBench 约 $26 [V-qa]。
  - 合计每遍约 $1.2k（MolecularIQ 按 1 个 rollout）。完整协议 3 backbone × 3 seed × 5 配置 = 45 遍，全量约 $5.4 万。改用分层子集（RxnOptBench 每表一题约 1,100 题、MolecularIQ 1,500 题、V2 分层约 1,500 题）后约 $2.5 万。
- **主要风险**：两个 headline 都没有 agent 基线，需要我们自己建基线；RxnOptBench 作者组可能先发 agent 结果。

### 4.2 方案 B：反应 + 材料/催化闭环

- **Headline**
  - RxnOptBench，用法同方案 A；
  - MADE：跨 campaign 累积经验，从金属间化合物迁移到留出的硫族化物、卤化物、氧化物；单独报告元素重叠度；对新发现的稳定相做 DFT 抽查 [V-comp]。
- **Secondary**
  - ChemCost：检索重的 agent 任务；
  - CompMat-Bench：只用中档 backbone 跑 SF/SR，按方法族留出，评测必须断网 [V-comp]；
  - 催化案例：在 OC20-Dense / AdsorbML（npj Comput. Mater. 2023，J）上做 pool 模式的 success@budget，任务流按 ID → OOD-ads → OOD-cat 排列；再加 OC20NEB 能垒（ACS Catal. 2025，J）[A5]。
- **Sanity**：ScienceAgentBench（化学 10 题或全集）、SciCode 化学 + 材料 21 个主问题 [V-sci]、SciBench 化学。
- **要超过的数字**
  - MADE：去 MLIP orchestrator AF 6.6 / EF 6.8；带 MLIP AF 5.4 / EF 6.0；Chemeleon+MLIP AF 6.4 [V-comp]；
  - ChemCost：50.6% [A2]；
  - CompMat-Bench：中档 SF 66.0%（DeepSeek V4.1 Flash）、68.1%（Qwen3.8-Max），前沿 97.9% [V-comp]；
  - OC20-Dense：ML-only 成功率 UMA-M-1.1 72.25%，加 DFT 单点 87.36% [A5]；
  - ScienceAgentBench 全集：SAB-Verified 45.1 [V-sci]。
- **成本**：每遍约 $1–2.5k，主要花在 MADE（约 $0.5–2k，另需约 150 个 T4 episode）[V-comp]；CompMat SF 每遍 $3.86–106.43（论文自报）[V-comp]；ChemCost 没有成本估算。完整协议需要把 MADE 缩到每体系 3 个 episode 或只跑子集。
- **主要风险**：
  - MADE 讲的是材料稳定性，审稿人可能不认为它是化学推理；
  - OC20-Dense 协议是我们自建的，没有 T3 出身，只能作案例；
  - CompMat-Bench 在审，评分规则仍在改 [V-comp]。

### 4.3 方案 C：反应 + 谱图结构解析（新意高，T3 出身弱）

- **Headline**：RxnOptBench + MolecularIQ（两个 T3）；MolQuest 作第二主指标（A），同时报 agent 与 static 两种模式，以及精确匹配、InChIKey-14 和 RMSCE [V-spec]。
- **Secondary**：
  - NMRGym（P）：按官能团分层抽 1,000 题，做骨架留出，并报告检索库含与不含目标两种设置；
  - MassSpecGym v1.5（NeurIPS 2024 D&B，T3）：de novo 抽 500 条，作为调用生成器工具后的 OOD 分支 [V-spec]。
- **Sanity**：MolPuzzle（NeurIPS 2024 D&B，T3），对齐 K-MSE 协议；SciBench 化学。
- **要超过的数字**
  - MolQuest：agent 54.77（gemini-3.1-pro），static 52.15（gpt-5.5-high）；
  - NMRGym：NMR-Solver 17.92（仅检索 + 分子式）；
  - MassSpecGym：FRIGID 9.05（ICML 2026，T3）；
  - MolPuzzle：o1 + K-MSE 0.787（ACL 2025，A）[V-spec]。
- **成本**：MolQuest agent 每遍 $80–160；NMRGym 1,000 题子集 $50–200；MassSpecGym 500 条子集 $30–100 [V-spec]；加上 RxnOptBench 和 MolecularIQ，每遍约 $0.75–1.1k。
- **主要风险**：谱图家族里没有能承担 headline 的 T3；IRSpectra-Bench（ICLR 2027，UR）数据未必能在截稿前公开 [V-spec]。

**选择建议**
- 默认走方案 A。
- 如果大项目要求催化叙事，用方案 B，但催化只作案例章节，headline 仍放在 RxnOptBench 和 MADE 上（A5 的结论也是"头条必须放在公认 bench 上"）。
- 只有当团队决定把"谱图↔子结构证据记忆"作为核心算法时才选方案 C。

---


====================================================================================================
# 【摘录】A §5 缺口矩阵
====================================================================================================

## 5. 缺口矩阵

记号：✓ 表示有 T3 基准；△ 表示 T3 只部分覆盖，或只在方法论文的自带评测里；✗ 表示没有 T3，括号里给出较低级别的最近替代。

| 子领域 | 静态知识 | 多步推理 | 工具使用 | 检索 | 长程工作流 | 任务流学习 | 步级验证 |
|---|---|---|---|---|---|---|---|
| 化学 QA | ✓ SciBench（ICML 2024）、ChemEval（ICLR 2026） | ✓ SciBench | △ SciBench 允许 Python；化学工具套件只有 A 级（ChemToolAgent，NAACL 2025 Findings） | ✗（ChemRAG-Bench，COLM 2025，A，且语料含答案） | ✗ | ✗ | ✗（ChemCoTBench-V2，P） |
| 分子理解 | ✓ MolLangBench、FGBench | ✓ MolecularIQ | ✗（工具使题目平凡；MolDesignBench，A，带工具） | ✗ | ✗ | ✗（MolecularIQD 生成器可直接支撑协议） | ✗ |
| 反应预测 / 逆合成 | ✓ ChemCoTBench | ✓ Retro*-190（已饱和）、RetroBench、URSA | ✓ Retro*-190、URSA（规划器工具） | △ 只有方法内评测（Reaction-Thinker，ICLR 2026）；先例划分为 P | △ URSA 的多步路线；长路线 ref-lng-84 为 P | ✗ | △ URSA 的 Solv 分层、CompleteRXN（NeurIPS 2026 E&D）配平；路线级可行性 critic ✗（FREA，UR） |
| 机理 | △ ChemCoTBench MechSel（选择题） | ✗（oMeBench、FukuyamaBench，P） | ✗ | ✗ | ✗ | ✗ | ✗（oMeS 为 P；MechBench 未发布） |
| 条件 / 产率 / 闭环 | ✓ RxnOptBench | ✓ RxnOptBench（all_var / FIB） | ✗ | △ RxnOptBench 孪生题（先例在上下文内，不是检索） | ✗（闭环 HTE 只有 J/P：GOLLuM、Olympus、Iron Mind） | ✗ | ✗ |
| 分子设计 | ✓ PMO（药物向 oracle，任务名泄漏） | ✓ NMO、Tartarus | ✓ oracle 调用 | ✗ | ✓ PMO 预算化 | ✗ | ✗ |
| 谱图解析 | ✓ MolPuzzle（饱和）、MassSpecGym | ✓ MolPuzzle 三阶段 | ✗（取证型 MolQuest，A） | △ MassSpecGym 的谱库检索（不是文献检索） | ✗ | ✗ | △ MolPuzzle 分阶段子任务 |
| 文献 / 文档 | ✓ ChemX、MatCurvs | ✗ | ✗ | △ ProSearch（协议检索，6 个领域） | ✗ | ✗ | ✗ |
| 计算化学 | △ 只在跨学科集中（SciCode 化学 + 材料 21 题） | △ SciCode | △ ScienceAgentBench 化学 10 题 | ✗ | ✗（CompMat-Bench UR、MDGym W、DFT-Agent Bench W） | ✗ | ✗（DFT-Agent Bench 溯源门控，W） |
| 材料 | ✓ MLIP Arena 等（非 LLM） | ✓ AtomWorld | ✓ MADE、AtomWorld | ✗ | ✓ MADE（B=50 预算闭环） | ✗（MADE 每 episode 重置，可做协议扩展） | ✗ |
| 催化 | ✓ CatalystBench（抽取 / 回归，未发布） | ✗ | △ ChemReasoner（GNN 奖励搜索，无真值） | ✗ | ✗（任何 venue 都没有带预算、有真值的催化 agent bench [A2][A5]） | ✗ | ✗ |
| 实验协议 | ✓ BEAKER、ExpVid | ✗（ChemReason-Bench，A） | △ LabUtopia（具身） | △ ProSearch | ✗（机器人实验室压力测试，P） | ✗ | ✗ |
| 工具 / agent | — | ✓ ChemCost | ✓ ChemCost、ChemDiffAgent | ✓ ChemCost | △ ChemCost（多阶段；"超过 90% 单步"未核实） | ✗ | ✗ |

**哪些缺口靠协议或扩展就能填（不需要新数据集）**

1. **任务流学习（整列为 ✗，是最大的缺口）**
   - 在已有 T3 集上定义协议：
     - RxnOptBench：以表或 DOI 为单位，按 20 类转化或能量来源留出；
     - MolecularIQ：用生成器出流，按特征类别留出；
     - MADE：跨 campaign，按化学类别留出。
   - P 级集作补充：ChemCoTBench-V2 按 9 个粗类、先例划分按 S42–S44 留出模板。
   - 协议部件可以从通用 bench 借：
     - CL-Bench（NeurIPS 2026 E&D，T3）的 gain；
     - PATH-Bench（P）的 FWT / BWT 和 helpful / interfering 两类历史；
     - SEAGym（UR）的冻结验证与 replay；
     - RecurSciBench（P）的 evolve-then-transfer；
     - RSIBench（UR）的 held-out lift [A2][A8b][D1]。
   - 化学部分要补上：按化学距离划分 near/far、负迁移测试、泄漏审计（检索 floor、身份遮蔽、同系物分桶）。
2. **检索**
   - 把 RxnOptBench 的孪生题改成主动检索设置：检索语料必须剔除来源表和 DOI，报告"检索效用 / 上下文先例 oracle"的比值。
   - 在先例划分上报告恢复了多少比例的 oracle 余量。
   - 在 MolQuest 上报告取证成本与准确率的 Pareto。
3. **步级验证**：这项属于给现有集加评测指标，不需要新数据。
   - 把 ChemCoTBench-V2 的 Type-I 验证器、CompleteRXN 的配平器和 oMeS 用作记忆准入门槛，作用在 ChemCoTBench V1 反应四类和 RxnOptBench 上；
   - 报告门的精度，与金标对照；
   - 门槛用的验证器不能同时充当主评分 [V-step]。
4. **条件闭环**：把 RxnOptBench 的静态条件题接到 HTE 查表 campaign 上（GOLLuM，J；Olympus，J；Summit，J），报告跨 campaign 的前向和后向迁移，以及每个数据点的成本 [A4 G1、G4、G11]。数据是 J 级，只能当 secondary。
5. **催化长程**：用 OC20-Dense 的 pool 模式做 success@budget，再加 OC20NEB 能垒，格式沿用 MADE（预算 B、AF/EF、标准误）[A5]。数据现成（J），但缺 T3 出身，只能作案例。
6. **分子设计**：PMO 加名称盲化和无 LLM 检索 floor [A4][E]。这只能堵漏洞；PMO 的 oracle 偏药物，按范围规则不作主线。
7. **需要新数据才能填的**：T3 级的有机机理基准、带真值的预算化催化 agent 基准、路线级可行性 critic（A3 G9′）、化学 T3 级的 LitQA2 对应物（C4 G5）。8 周内不建议把这些作为主贡献，至多做附录。

---


====================================================================================================
# 【摘录】V 候选 bench 一手核验结论（headline 与 secondary 给出全部细节）
====================================================================================================

以下是 13 个 bench 家族的一手核验结论（独立核验员从原始页面确认；完整报告见 03_synthesis/V_bench_<id>.md）。


## 家族 rxn_conditions

**家族结论：** 本家族只有 RxnOptBench 能当 headline：NeurIPS 2026 E&D 已接收，测试集在 HF 上需接受非商业协议但自动批准，评测代码为 MIT，评分确定、不依赖 LLM 评审，余量大，并带有表级反应类、催化类、能量来源标签，可用来构造留出族。使用前提：锁定 v0.2.6-target-policy，在开启思考的设置下自行重跑基线；以表或 DOI 为单位排任务流，同一张表的不同题型不跨 episode 回写 gold；禁止联网检索原文并隐藏含 DOI 的题目 id；记忆语料不得包含 HF 上的 reviewed_data；剔除 BIOCATALYSIS 表。ChemMAS 的私有集拿不到，只有 ChemCoTBench-RCR 的 90 题可做 sanity check；HiRes 是只用 USPTO-Condition 的预印本，不宜使用。家族内只有一个可用基准，headline 还需配合其他家族的基准。

- **RxnOptBench** ｜ 判定 headline ｜ Accepted as a NeurIPS 2026 Evaluations & Datasets Track poster (Wed Dec 9, 2026, #S1818). Confirmed on the arXiv comment, the OpenReview venue string (forum nRZPOomuFO) and the NeurIPS E&D listing. Cu ｜ 可得性 gated ｜ 余量 large
  - 规模与切分：4,773 questions, all test-only, from 552 screening tables in 232 papers across 16 journals. MC single_var 1,039; MC all_var 552; single_var_precs 850 with paired twin 850; all_var_precs 310 with paired twin 310; FIB all_blank 552; FIB all_blank_precs 310. There is no train or dev split. The release unions to 4,768 observed rows, while the paper states 5,451. 777 field-restricted reviewed support records are also released.
  - 评分：Deterministic and rule-based; no LLM judge. Utility = yield * f_ee * f_dr * f_rr, normalised to the best option. MC reports Acc (tied-best hit) and mean relative Score. FIB reports Hit (the full tuple matches an observed row), Strict (best row over all submissions) and Score|Hit. The active v0.2.6 gold excludes all unverified dr/rr axes (65 table-axis pairs), so it differs from the paper's v0.2.4 Table 2. The standalone scripts score only the intersection of prediction and dataset ids, and the FIB script's best-hit rate is conditional on Hit, so full-N must be enforced.
  - 已发表最好成绩：No-precedents subsets, historical v0.2.4, temperature 0, single run (repo docs say reasoning mode none, max 2048 output tokens). Claude-Opus-4.7: MC_single 48.6% (0.764), MC_all 36.8% (0.725). Gemini-3.1-Pro: 46.8 / 35.0, FIB Hit 49.6%. GPT-5.5: 45.4 / 32.4, FIB Strict 16.1%. DeepSeek-V4-Pro: 44.6 / 32.4. Random: 36.5% / 17.8% / FIB Strict 5.9%. Chemistry LLMs sit near random (ChemLLM 36.1 / 20.7). Precedents add +13 to 18 pp on MC_single for frontier models and are neutral or negative on MC_all (paper Appendix G). No human baseline.
  - 已有 agent/记忆基线：none found (arXiv search returns only the paper; OpenReview search finds only the paper and its 3 reviews)
  - 可用化学元数据：Per item: doi, parent_table_id, reactant/product names and SMILES, main_product_smiles, up to 26 condition axes (catalyst, ligand, solvent, reagent, T, t, atmosphere, light, electrochemical fields), and legal_combinations with yield/ee/dr/rr. Per table, in a gated analysis file: primary_transformation (20 classes; largest is 16.7% of tables), bond_changes, energy_sources (thermal/photo/electro/mechano), catalyst_classes (including BIOCATALYSIS, to exclude), radical_mechanism, and Bemis-Murcko scaffolds (232).
  - 任务流构造：Stream at table or DOI granularity, not question granularity. About 8.6 questions per table share rows and answers, and the paired twins share answer keys. Either put one task type per table, or keep a table's questions inside one episode without writing gold back. Order by publication date or journal. Hold out primary_transformation classes, energy source (for example photochemical or electrochemical) or catalyst class, and whole papers. Use the relative score r_q as the memory reward. Declare the evaluation online, because there is no train split. Exclude BIOCATALYSIS tables. Never use the HF reviewed_data or source tables as a retrieval corpus.
  - 单遍成本：Assumes about 0.6-1.2k input tokens per prompt. Direct answering with thinking (about 1.5k output tokens): about $160 with Opus 5.5 ($4/$20 per MTok) or about $80 with Sonnet 5.5 for all 4,773 items. Harness mode (about 12k input, 3k output per item): about $500 Opus 5.5, $260 Sonnet 5.5, $13 Haiku 5.5. A 3-backbone x 3-seed x 5-configuration protocol over the full set is roughly $10-20k; a one-item-per-table stream (about 1.1k items) costs about a quarter of that. GPT and Gemini prices were not checked.
  - 坑：(1) Unstable versions: v0.2.6 gold differs from the printed Table 2, and the archived FIB outputs are index-restored derived artefacts. (2) The published frontier numbers were run with reasoning off and once, so baselines must be re-run. (3) Web leakage: question ids embed the source DOI and the answer is the paper's best row, so block web search and DOIs and hide ids. (4) The HF card now admits 2026 first publications despite the paper's 2025-only claim; the authors do not claim freedom from contamination. (5) The noncommercial, no-mirror licence means memory built from test records cannot be published openly. (6) MC_single has low arity, so the Score range is compressed; report gain over random. (7) Precedents are same-table rows, not literature retrieval. (8) The evaluator drops missing predictions from the denominator. (9) The same lab (Shanghai AI Lab / SII) may publish agent results first. (10) Reviewer criticisms: utility definition and ee sign, format versus content errors, no repeat runs.
  - 判定理由：It is the only benchmark in this family with a confirmed T3 acceptance, released data (gated but auto-approved) and evaluation code, deterministic scoring, large headroom and table-level chemistry family labels for held-out splits. This holds only if we pin v0.2.6, re-run baselines ourselves, build the stream at table or DOI level, and block web and id leakage.
- ChemMAS evaluation sets ｜ 判定 sanity_only ｜ Only the 90-item public ChemCoTBench-RCR subset is usable, and only as a sanity check. The headline-scale private set is unavailable (avoid for headline), and ChemMAS can
- HiRes (arXiv 2605.21420) evaluation ｜ 判定 avoid ｜ The 'evaluation' is just USPTO-Condition classification from a code-less preprint, with no LLM baselines, heavy contamination and a None-dominated catalyst metric. Cite i

## 家族 step_verified_reasoning

**家族结论：** 本家族没有一个基准适合单独作为 headline：V1（NeurIPS 2025 D&B，已发表）在有工具时大部分子任务已饱和，编辑判分只看官能团 SMARTS 计数，数据还有门槛；V2 开放、评分确定、规模大，但只是未经评审的预印本，其 Layer 3 Type-II 很大程度上是 9 个粗类标签的约定一致，另有退化列和接近随机的条件排序。建议把 V1 的反应四类子任务作为与既有文献可比的 secondary 指标，同时用 V2 化学子集（去掉 BioTarget 510 条，QED 单列）的 L1 加 Type-I，按粗类和子任务留出家族，构造大样本任务流。V2 的确定性验证器可以当作方法组件（记忆准入门槛或过程信号），但必须另留一个不受门槛影响的结果指标，并且始终区分有工具和无工具设置、在检索中屏蔽公开答案源。headline 应从其他家族中挑选已在 NeurIPS/ICML/ICLR 发表、余量大、规则评分的基准。

- **ChemCoTBench (V1)** ｜ 判定 secondary ｜ NeurIPS 2025 Datasets and Benchmarks Track, accepted (Poster). The proceedings page shows 'Advances in Neural Informatio ｜ 可得性 gated ｜ 余量 moderate
  - 已发表最好成绩：Original paper (2025 models): Fwd-major Top-1 0.73 (Claude-3.7-sonnet-think) and 0.72 (Gemini-2.5-pro-think); Fwd-by 0.25 (Claude); Retro 0.20 (Gemini); Condition 0.23 (DeepSeek-R1); NEPP 0.58 and MechSel 0.62 (Gemini); edit Add/Del/Sub 100/85/81.7 (Gemini, wi
  - 可用化学元数据：Paper-level: 38 functional groups, 9 ring types, 57 FG transformations, 100 Pistachio reaction classes, 175 conditions, 123 annotated mechanisms. Edit items carry added_group/removed_group from a 20-FG GROUP_SET (seen in
  - 任务流构造：Use only the roughly 665 reaction items (Fwd, Retro, Cond, Mech). Order them by reaction class and hold out whole classes, if per-item class labels turn out to be present. ChemCoTDataset could serve as a warm-up experience pool once deduplicated by InChIKey. Editing (20 FGs, tiny and gameable) and understanding (tool-t
  - 判定理由：It is peer-reviewed (NeurIPS 2025 D&B), recognised at ICML 2026 and deterministically scored. However, most subtasks are saturated once tools are available, the edit scorer is gameable, some subsets are tiny, and the data is gated with an unclear licence. Only the reaction subtasks are worth reporting, as a secondary metric that is comparable with prior work.
- **ChemCoTBench-V2 (From Answers to States; Layer 1-3)** ｜ 判定 secondary ｜ Preprint, not peer reviewed. arXiv 2606.03660 v1 (2026-06-02) and v2 (2026-06-03), which differ only by an added GitHub  ｜ 可得性 open ｜ 余量 large
  - 已发表最好成绩：8 models, API-evaluated in May 2026, single run. Gemini-3.1-Pro is best on most tasks: Murcko L1 .961; SMILES equivalence L1 94.3 vs L3 .613/.610; Add/Del/Sub L1 94.0/98.7/91.7; Product-level L1 52.7 vs Type-II .277; Retro L1 28.5; Template/Mech L1 86.2; Compo
  - 可用化学元数据：Confirmed from viewer rows. Reaction items carry coarse_rxn_cls (9 classes) plus NameRxn-style fine classes (gt_rxn_cls or rxn_cls, e.g. 'Iodo N-alkylation'). mech_sel has rxn_condition. fg_detect has fg_name and SMARTS.
  - 任务流构造：Use the chemistry-only 5,110 items. Within the 11 reaction subtasks, order by the 9 coarse classes and hold out 1-2 classes (e.g. Aromatic Heterocycle Formation, Oxidation). Also hold out whole subtasks (train on forward/byproduct, test on retro/nepp) and the Substitute edit type. Expect about 22 items per class per su
  - 判定理由：It is open, deterministic, large and metadata-rich, which suits stream construction and supplies verifiers for gating memory. But it is an unreviewed preprint, not an established NeurIPS/ICML/ICLR benchmark, and much of its headline outcome-vs-step gap is coarse-class label agreement, degenerate columns, chance-level condition ranking, or RDKit emulation. Report chemistry-subset L1 and Type-I as a

## 家族 mechanism

**家族结论：** 本家族没有可以承担 headline 的基准。oMeBench 与 FukuyamaBench 都是未被接收的预印本，不属于 NeurIPS、ICML 或 ICLR；MechBench 数据尚未发布；ReTriP 是逆合成方法而不是机理基准。建议把机理推理作为可过程验证的 secondary 家族：用 oMeBench Gold（固定 2026-05-27 的 commit）做流内评测，按命名反应族或步骤 type 留出，所有记忆池剔除与留出项同 reaction_id 前缀的 Template/Silver，并把同模板 DRFP-ICL（约 65–70）列为必须超越的基线。再用 FukuyamaBench 的 Set A 和 Set B（固定 commit，报告 strict 与默认两种口径，基线自己重跑，并做 InChIKey 加 Tanimoto 去污染）作为跨来源迁移的留出目标。headline 数字应来自其他家族中已在顶会发表的基准。

- **oMeBench (oMe-Gold + oMeS)** ｜ 判定 secondary ｜ Preprint. arXiv 2510.07731: v1 2025-10-09, v2 2025-10-12, v3 2026-05-01 (a withdrawal stub for an authorship change), v4 ｜ 可得性 open ｜ 余量 large
  - 已发表最好成绩：v4 Table 3, one-shot prompting (the text says one-shot; Table 19 calls it zero-shot). S_tot / S_part: Gemini-3.1-Pro-Preview 47.6 / 51.3 (hard 32.6), GPT-5.5 42.6 / 48.2 (hard 25.3), DeepSeek-V4-Pro 41.4, Gemini-2.5-Pro 34.9 (hard 16.6), Claude-Opus-4.7 29.1 (
  - 可用化学元数据：Each item has reaction_id (NR-xxx, shared by Gold, Template and Silver), level (easy/medium/hard), the named-reaction name, reactant and product SMILES, conditions, and per-step type, subtype, intermediate SMILES and exp
  - 任务流构造：Group the 196 Gold items by named-reaction family or dominant step type. Order families and hold out pericyclic, rearrangement and radical. Keep all Gold items of one named reaction (e.g. NR-001 and NR-002, which share reactants and products) in one fold. Remove from every memory or retrieval pool all Template and Silv
  - 判定理由：Open, MIT, deterministic scoring, rich metadata, large zero-shot headroom on hard. But it is an unaccepted preprint, not from NeurIPS/ICML/ICLR, the test set is small, the test templates are built into its own training pool, and versions are unstable. Use as a supporting table with reaction_id- and family-held-out memory and a same-template DRFP-ICL baseline.
- **FukuyamaBench (Sets A/B/C; 'Learning Mechanistic Reasoning for Chemical Reactions with LLMs')** ｜ 判定 secondary ｜ Preprint. arXiv 2607.12771 v1 2026-07-14, v2 2026-07-16 (current). Not found in the ICML, NeurIPS or ICLR 2026 lists, no ｜ 可得性 open ｜ 余量 large
  - 已发表最好成绩：Pathway and product Top-1 / Top-8: Set A Gemini-3.0-Pro 22.3 / 39.7, GPT-5 10.0 / 19.2, Qwen3-235B 9.8 / 20.5, authors' SFT+GSPO Qwen3-30B-A3B 8.3 / 15.4, FlowER 5.1 / 6.4. Set B Gemini 7.8 / 13.7. Set C Gemini 1.0 / 1.8. Pathway-only Top-1 (A/B/C) Gemini 44.9
  - 可用化学元数据：Per species: label (substrate/reagent/intermediate/product...), electron_number and charge. Conditions carry roles and step indices. Atom-mapped steps and coarse checkpoints are included. Per-step reaction classes (Proto
  - 任务流构造：Curriculum A to B to C: accumulate on A, test transfer on B, use C only as a stress test. Alternatively use it as a cross-source held-out target for memory built on oMeBench or other corpora. Keep sub-cases (_a/_b) together. Decontaminate any oMe-derived memory against FukuyamaBench molecules with InChIKey and Morgan T
  - 判定理由：Public, deterministic, very hard, and from a different source than oMeBench, which makes it the better held-out transfer target in this family. But it is a preprint outside the target venues, small (78/131/110), its scoring changed recently, and its licence is unclear. Use Sets A and B with a pinned commit, reporting both strict and default modes, as a supporting result.
- MechBench (from MechaVLM, 'Learning Transferable Reaction Mechanisms from Visual Chemical Knowledge') ｜ 判定 avoid ｜ There is no data to evaluate on. Treat MechaVLM as related work to distinguish from, and re-check in December 2026 in case the release lands (it could then become at most
- ReTriP (on RetroBench) ｜ 判定 avoid ｜ Not a mechanism benchmark and not a benchmark at all. RetroBench should be judged in the synthesis family, where its floor-level LLM scores and stock-dependence make it a

## 家族 chem_reasoning_qa

**家族结论：** 本家族不足以单独承担论文的 headline：严格规则评分、出自 ML 顶会、规模大且带元数据和生成器的只有 MolecularIQ（ICLR 2026）。但它没有任何闭源前沿模型的公开数字，计数和索引题对 RDKit 又是平凡的，所以只能在声明“无化学信息学工具”的协议下使用。具体做法：学习流由 MolecularIQD 从 trainPool 生成，在 v0.0 的 5,111 题上测试，流与测试按分子分组、互不相交，留出 synthesis/fragmentation 类别和 Bertz 1000+ 档；先用 3 个前沿 backbone 试测约 500 题，准确率在约 70% 以下才升为 headline。SUPERChem 只报告 accuracy、作为 secondary，并附 MiroThinker 的 agent 对照；它是预印本，只有 500 题，第三方榜单显示 2026 年底的前沿模型已达约 80%。ChemBench（Nature Chem）排除毒性与偏好两部分后只作不退化检查，ChemBench4K 不使用。

- **MolecularIQ** ｜ 判定 secondary ｜ ICLR 2026 Poster (main track), accepted; arXiv 2601.15279 v1 (2026-01-21) is the only version. Confirmed on iclr.cc/virt ｜ 可得性 open ｜ 余量 unknown
  - 已发表最好成绩：Open-weight only: GPT-OSS 120B (High) 47.5 ± 0.6 overall (counting 46.8, indexing 42.5, generation 53.7); Qwen-3 235B 39.2; DeepSeek-R1-0528 37.1. Chemistry-tuned models collapse: ChemDFM-R-14B 8.7, ether0 6.5, TxGemma-27B 5.0. 38 models in total (arXiv HTML T
  - 可用化学元数据：Per item: task_type (count/index/constraint); features (feature names, e.g. murcko_scaffold, rotatable_bond_count, functional groups, oxidation states, BRICS, template reaction); 6 feature categories (graph topology, che
  - 任务流构造：Generate a learning stream with MolecularIQD from the 1.3M trainPool and test on the v0.0 5,111 items, so stream and test are molecule-disjoint by construction. Order by feature category or task type (count → index → generation). Hold out the whole synthesis/fragmentation category (or functional groups) and the Bertz 1
  - 判定理由：It is the only benchmark in this family that is accepted at an ML venue, fully rule-scored and large (>5K items), with rich chemistry keys and a generator for a leakage-free stream. However, frontier closed-model headroom is unmeasured, and the tasks are tool-trivial. Promote it to headline only if a ~500-item pilot on 3 frontier backbones without tools stays below about 70%.
- **SUPERChem** ｜ 判定 secondary ｜ arXiv preprint 2512.01274 v1 (2025-12-01), no journal-ref and no venue found. The eval repo refers to a pending 'revised ｜ 可得性 partly_released ｜ 余量 moderate
  - 已发表最好成绩：Paper (Dec 2025, SUPERChem-All, pass@1, mean of 8): GPT-5 (High) 38.5, Gemini 2.5 Pro 37.9, DeepSeek-V3.1-Think 37.3. Human baseline 40.3, from 174 second-year PKU undergraduates. Seed2.0 Model Card (Feb 2026, text-only): Gemini-3-Pro 63.2, GPT-5.2 High 58.0, 
  - 可用化学元数据：Ability taxonomy at the reasoning-checkpoint level: 4 main categories (Structure & Properties, Reactions & Synthesis, Principles & Calculation, Experiment), with 34 sub-abilities per the website, e.g. Reaction Mechanism 
  - 任务流构造：Hard to do well. Possible: order by main ability category and hold out one category (e.g. Experiment or Calculation), keeping all modality and language twins together. Per-family counts would be tens to ~250 items, so statistical power is weak; k-fold over categories with bootstrap CIs would be needed.
  - 判定理由：It is the hardest rule-scored chemistry QA set with frontier numbers and an existing tool-agent baseline (MiroThinker), so it is useful as a supporting table. It cannot carry the headline: it is not from NeurIPS/ICML/ICLR, it is a small, unstable preprint, and late-2026 frontier models reach ~80% (third-party), about 2× the undergraduate baseline.
- ChemBench (Mirza et al., Nature Chemistry 2025) ｜ 判定 sanity_only ｜ It is saturated, journal-published rather than from an ML venue, and harness-sensitive. It is still useful to show that the harness does not degrade general chemistry QA,
- ChemBench4K (ChemLLM's ChemBench) ｜ 判定 avoid ｜ A preprint MCQ set built from public databases, with retrieval-reachable answers, cross-item distractor leakage, 25% chance level, no chemistry metadata and no maintenanc

## 家族 quant_chem_calc

**家族结论：** 这个家族没有一个基准适合作为 headline。SciBench 化学子集应以 secondary 身份报告，作为与 ChemAgent（ICLR 2025）和 ICLR'27 同名第三方投稿 ChemHarness 正面对比的必备表格：固定 229 题版本并附 223 题版本，统一用"5% + 单位中 10 的幂换算"的确定性规则，给出置信区间。QCBench 有 139/350 题就是 SciBench 化学题（其中 121 题在 SciBench 测试部分，Quantum 子领域全部来自 SciBench），评分器又过严且有缺陷，而且它是 JCIM 而非顶会基准，所以只把去重后的约 187 题作为 sanity_only 的跨基准迁移检查。UGPhysics 是物理基准，按 scope 规则 avoid。这个家族的真正用处是做严格、等算力的基线对照，以及指出竞争者"在 QCBench 上写入记忆、在 SciBench 上测试"实验中的潜在泄漏；headline 应放在其他有结构化化学元数据、可规则判分的家族上。

- **SciBench chemistry subsets (atkins / chemmc / quan / matter)** ｜ 判定 secondary ｜ ICML 2024, accepted (PMLR vol. 235, wang24z; OpenReview bq1JEgioLr). arXiv 2307.10635 v3 (2024-06-28), comment 'To appea ｜ 可得性 open ｜ 余量 small
  - 已发表最好成绩：ICLR'27 ChemHarness submission [cached OpenReview data, not re-opened today]: DeepSeek-V4.1-Flash (thinking off) 73.7 direct and 80.1 with the harness on 229 items under the paper's own scorer; 72.7 to 80.9 under the 5% rule with power-of-ten conversion. ChemT
  - 可用化学元数据：Only source (textbook), problemid (exercise number, so the chapter can be parsed), unit and comment. There are no reaction, method or topic labels. Chapters are very skewed: 109 of 121 atkins items fall in chapters 1-3 (
  - 任务流构造：Order by textbook, then chapter (parsed from problemid). Hold out one textbook (quan or matter) or one Atkins chapter, and seed memory from the 43 *_sol dev problems. Leakage is severe: sibling exercise variants, a shared preamble, and 121 test items duplicated in QCBench. Held-out families are only 33-49 items each. T
  - 判定理由：It is mandatory for the head-to-head against ChemAgent and the ICLR'27 ChemHarness submission (a third-party paper, not ours). It cannot carry headline numbers: it has 223-229 items, is near-saturated (73.7 direct with a non-thinking 2026 model), has version and scorer inconsistencies, has many near-duplicates, and is the competitors' home benchmark.
- QCBench ｜ 判定 sanity_only ｜ After deduplication against SciBench and removing Biochemistry, only about 187 items remain. Its strict scorer mostly measures numeric formatting, and it does not meet th
- UGPhysics (chemistry-adjacent parts) ｜ 判定 avoid ｜ There is no chemistry subject, so the scope rule excludes it. Consider it only as an appendix case study if reviewers ask to replicate the ICLR'27 competitor's held-out p

## 家族 bench_spectra

**家族结论：** 在 NeurIPS/ICML/ICLR 来源的谱图基准中，没有一个能单独承担 headline：MolPuzzle（NeurIPS'24 D&B）规模小、接近饱和（o1 已达 74–79%），且是教材分子加模拟 NMR；MassSpecGym 对冻结 LLM 接近零分，且偏代谢组学；MSD 是模拟谱，已被专用模型饱和。本家族最适合作谱图赛道主指标的是 MolQuest（Findings EMNLP 2026）：公开、MIT 许可、RDKit 规范化 SMILES 精确匹配、2026 年前沿最好成绩约 55%、自带按需调用实验工具的接口，但它不属于 NeurIPS/ICML/ICLR。建议采用三件套：MolQuest（agent 与 static 两种模式，同系物和同骨架放进同一个 family 桶）作为主报告；NMRGym 按官能团分层抽样，做骨架留出迁移与检索泄漏对照；MolPuzzle 整题设置（对齐 K-MSE 协议、用 InChI 比较）作为审稿人熟悉的 sanity 对照。如果项目坚持 headline 必须出自 NeurIPS/ICML/ICLR，谱图家族只能提供 secondary 证据，headline 需要从其他家族获得。

- MolPuzzle ｜ 判定 sanity_only ｜ Reviewers know this NeurIPS D&B benchmark and it allows direct comparison with K-MSE and MARS. But it is small, near-saturated for reasoning models (o1 74-79%), built on 
- SpectrumWorld / SpectrumBench (renamed SpectrumVQA in KDD version) ｜ 判定 avoid ｜ Mostly MCQ. The structure-generation items are tiny and judged by an LLM, there is no licence, and the venue is KDD. It is fine to cite but cannot provide verifier-gated 
- **MolQuest** ｜ 判定 secondary ｜ Findings of EMNLP 2026 (ACL Anthology 2026.findings-emnlp.196, pp. 4147-4163) accepted; arXiv 2603.25253 v1 (2026-03-26) ｜ 可得性 open ｜ 余量 large
  - 已发表最好成绩：Repo leaderboard on 535 items. Agent mode: gemini-3.1-pro 54.77, gemini-3-flash 51.03, gemini-3-pro 47.85, gpt-5.5-high 42.24, claude-opus-4.6 35.14. Static mode: gpt-5.5-high 52.15, gemini-3-pro 51.59. Paper (530 items): Gemini-3-flash 51.51 agent. No quantit
  - 可用化学元数据：None given directly. Scaffold, functional groups and heteroatoms (F/P) can be derived from the ground-truth SMILES; there is no source-paper, year or DOI field.
  - 任务流构造：Single stream of 535 items in file order (roughly by source series) or shuffled. Families come from Murcko scaffold clusters, functional groups or 19F/31P presence. Homologous series (e.g. methyl vs ethyl 2-phenylethyne-1-sulfonate, which sit next to each other) must go into the same family bucket. Report within-series
  - 判定理由：It is the only spectra benchmark that is public, MIT-licensed, deterministically scored, unsaturated, has a 2026 frontier leaderboard, and offers a tool-call interface matching active retrieval. It would be the natural headline for this family, but it is EMNLP Findings, not NeurIPS/ICML/ICLR.
- **NMRGym** ｜ 判定 secondary ｜ Preprint, arXiv 2601.15763 (2026-01-22). OpenReview has only CoRR and Crossref import records (a0ZKidm4n1, YCV3bnsQ3S) a ｜ 可得性 open ｜ 余量 large
  - 已发表最好成绩：Specialists only: NMR-Solver search-only + formula 17.92% top-1 (retrieves from a 106M-compound library); NMRMind + formula 15.49%; ChefNMR-L fine-tuned 1.93%. No LLM or agent baseline.
  - 可用化学元数据：22-dim functional-group one-hot (alcohol ... phosphoric acid), Morgan fingerprint, scaffold; also 7 toxicity labels, which must be excluded
  - 任务流构造：Draw 500-1,000 test molecules stratified by functional group and hold out FG families. Train-split molecules can serve as a legitimate retrieval memory because scaffolds are disjoint. Report retrieval with vs without the target in the library.
  - 判定理由：A large experimental-spectra benchmark with a ready scaffold split and functional-group keys, which makes it a good held-out-family transfer arm. But it is a preprint with no LLM baseline, shift-only input and retrieval-leakage risks.
- IRSpectra-Bench ｜ 判定 avoid ｜ Not yet accepted and its data cannot be verified as public before the 2027-01-22 deadline. Cite its recall-bottleneck diagnosis instead, and revisit if it is accepted and
- MassSpecGym (v1.5) ｜ 判定 case_study ｜ Rigorous and public, but frozen LLM agents score near the floor and the domain leans toward metabolomics. Use it at most as an OOD arm with generator tools.
- MSD (Alberts multimodal spectroscopic dataset) ｜ 判定 avoid ｜ Simulated and saturated by trained models. Useful only as training data for tools.
- ChemIQ (NMR elucidation subset) ｜ 判定 sanity_only ｜ Cheap, exact sanity check on simulated NMR. Too small and simulated to carry a headline.
- NMR agentic-search sets (van Bramer / Alberts / AstraZeneca) ｜ 判定 case_study ｜ Useful agent baseline and failure analysis. The sets are too small and their access is unclear.
- IR-Agent (NIST IR elucidation setting) ｜ 判定 avoid ｜ Not a released benchmark (data cannot be redistributed). Cite it as a baseline method only.

## 家族 compchem_agents

**家族结论：** 这个家族里没有哪个基准能单独撑起全文的主指标。唯一可以考虑做主指标的是 MADE（ICML 2026 主会，MIT 代码，用 MLIP oracle 加凸包判定评分，不依赖 judge）：以化学体系为单位组成任务流，在硫族化物、卤化物、氧化物等留出化学类别上测跨活动的 AF/EF 迁移收益，同时报告元素重叠度，并用 DFT 抽查新发现的稳定相；它还必须和其他家族中按题评分的化学基准配合使用。CompMat-Bench 只适合做辅助指标：规则评分、CC BY 4.0、单遍便宜，但前沿模型在 SF/SR/WF 上已达 94–100%，只能在中档 backbone 上用 SF/SR、按方法族或程序留出来展示记忆收益，评测时必须断网，工作流条件也应放弃。MDGYM（数据未公开）、AutoMat（数据门控、依赖 LLM judge、算力极高）以及各类 DFT 研讨会或预印本基准，今天都不适合做主指标。

- **CompMat-Bench** ｜ 判定 secondary ｜ arXiv preprint (v1 2026-09-30, v2 2026-10-15; comments empty). ICLR 2027 Conference Submission (under review) per the ea ｜ 可得性 open ｜ 余量 small
  - 已发表最好成绩：arXiv v2: GPT-5.6 Sol SF 90.4% (MatClaw) and 91.5% (Codex CLI); WR 75%. Repo v1.1.0 manifest: GPT-6.2 Astra SF 97.9%; GPT-6.1 Sol SF 96.8%, SR 94.2%, WF 100%, WR 87.5%; Gemini 4 Argon SF 95.7%, SR 94.2%, WF 100%, WR 87.5%. Mid-tier models: DeepSeek V4.1 Flash 
  - 可用化学元数据：task.yaml: role, cost_class, codes, docs, source_month/date, earliest_public_date. Study ID and method family (DFT, spin models, phonons, Berry phase, defects/bonding, ...) from Table A1. Check count per task. No element
  - 任务流构造：Order by source_date or by DAG order within each study. Hold out by method family (e.g. Phonons, spin models), by code (QE, LAMMPS) or by study. Use only SF/SR with mid-tier backbones. Drop workflows. Block web access. Within-study DAG dependencies are a leakage path.
  - 判定理由：Open, deterministic and cheap, but not an accepted T3 paper, already saturated for frontier models, physics-heavy, and its workflow condition needs a VASP licence. Useful as a secondary stream on mid-tier backbones.
- MDGYM ｜ 判定 avoid ｜ No public data or code, workshop-level status only, and partly manual scoring. Revisit as a case study if it is released.
- AutoMat ｜ 判定 avoid ｜ Gated, judge-scored, too expensive to repeat, non-T3 venue, and too few independent families for a held-out stream.
- **MADE** ｜ 判定 headline ｜ ICML 2026 main track poster, accepted (PMLR 306:86002-86026; arXiv comment 'Poster at ICML 2026 Main Conference'; icml.cc poster 61674). arXiv v2 2026-08-23. ｜ 可得性 open ｜ 余量 moderate
  - 规模与切分：30 intermetallic systems (10 each ternary, quaternary, quinary) x 5 episodes, budget 50 oracle queries per episode. Extra 10 systems each of chalcogenides, halides and oxides. H0 from MP-20. No train/test split.
  - 评分：MLIP oracle (orb-v3-conservative-inf-omat, FIRE relaxation) and a convex-hull stability check at 0.1 eV/atom. Metrics: AF, EF (relative to a random baseline), AUDC, mSUN, diversity. Oracle deterministic given a structure, but policies are stochastic, so results are reported as means with standard errors. No LLM judge.
  - 已发表最好成绩：GPT 5.1 ReAct orchestrator AF 5.4 / EF 6.0; without the MLIP tool AF 6.6 / EF 6.8 (best). Chemeleon+MLIP ranking AF 6.4 / EF 5.3. Claude Sonnet 4.6 AF 4.8 / EF 5.9; DeepSeek v3.2 AF 3.6 / EF 3.5; GPT 5.4 Nano AF 5.6 / EF 4.1.
  - 已有 agent/记忆基线：'Does Verbal Self-Reflection Transfer to Long-Horizon Scientific Discovery?' (ICML 2026 AI for Science workshop, confirmed on icml.cc) studies episodic reflection on MADE. Its numbers (+4.6/+6.5 per the survey) could not be verified.
  - 可用化学元数据：Chemical system (element set), number of elements (3-5), chemistry class (intermetallic / chalcogenide / halide / oxide), compositions, space groups, stability threshold, oracle (orb-v3, MACE, analytic).
  - 任务流构造：Treat each chemical-system campaign as a stream item. Order intermetallic campaigns, then test on held-out chemistry classes (halides, oxides) or on quinary systems. Report cross-campaign AF/EF gains with element-overlap controls and DFT spot checks.
  - 单遍成本：Not reported. My assumption: 50 queries x up to 10 ReAct steps x 6-10k input tokens per step ≈ 3-5M input tokens per episode; 150 episodes ≈ 0.45-0.75B tokens ≈ $0.5k-2k per full pass at $1-3/M before caching, plus 150 T4-GPU episodes. Subsampling (e.g. 3 episodes per system) needed for multi-backbone x seed x ablation runs.
  - 坑：Metrics depend on the baseline. Stability is judged by an MLIP, not DFT (reviewers will want DFT spot checks). LLMs may recall known stable phases beyond MP-20, while novelty is only judged against H0. Only 5 episodes per system, so variance is high. Element overlap between systems. Extra-family system lists are not in the repo. Needs an MP API key. Not a per-item benchmark.
  - 判定理由：The only accepted T3 benchmark in this family. Open MIT code, judge-free oracle scoring and natural chemistry-class families for cross-campaign transfer. Conditional on generating held-out-class systems, DFT spot checks and pairing with item-level chemistry benchmarks from other families.
- DFT-Agent Bench ｜ 判定 sanity_only ｜ Worth borrowing its provenance-gate design, but workshop-level, partly released and partly saturated
- TritonDFT / DFTBench ｜ 判定 avoid ｜ Framework-bound, small and unlicensed; not suitable as a headline
- MDArena ｜ 判定 avoid ｜ All 50 tasks are biomolecular simulation (membrane proteins, alchemical free energy), so the whole benchmark falls outside the chemistry-only scope rule
- INCARBench / QMBench / ChemGraph eval / El Agente Q / El Agente Forjador ｜ 判定 case_study ｜ Small, framework-bound preprint task sets; cite El Agente Forjador as related skill-library work, not as a headline metric

## 家族 bench_chem_tool_use

**家族结论：** 这个家族里只有 ChemCost 有资格做主表指标。它是 NeurIPS 2026 E&D 已接收的基准，评分确定、不用裁判，数据和代码公开（代码 MIT，数据 CC BY-SA 4.0），每条还带 reaction_name（27 个单步反应类加 68 条多步路线），可以直接用来留出家族。但它的发布版协议与论文不同（只有 2 个工具，不给分子量和当量），论文主表的 50.6% 很可能只在约 81 条上测得，所以必须锁定 commit b1cd95d 和 HF revision 282ccb0，自己重跑所有无记忆基线。还要分开报告"组分全部已见过"和"含新化学品"两个子集，排除常见试剂缓存带来的虚假增益。ChemDiffAgent 基准可以作附表，只用多轮子集并排除生物、成药性和安全题，同时报告 GPT-4o 裁判分和确定性复评分。ChemToolBench 只做 sanity check，ChemToolAgent 只作为"工具何时有害"的动机案例，ChemCrow 任务集不作为指标；这个家族需要和其他家族的确定性基准一起组成任务流。

- ChemToolBench (CheMatAgent) ｜ 判定 sanity_only ｜ Preprint, heavily templated, judge-dependent answer metric, stale tool returns and no chemistry metadata. It is only useful as a quick check that tool-selection memory wo
- **ChemCost (Can Agents Price a Reaction?)** ｜ 判定 headline ｜ NeurIPS 2026 Evaluations and Datasets Track, poster, accepted. OpenReview venueid NeurIPS.cc/2026/Evaluations_and_Datasets_Track, submission 2983; NeurIPS virtual poster 139478. Reviewer ratings 4/4/5 ｜ 可得性 open ｜ 余量 moderate
  - 规模与切分：1,427 reactions in a single test split: 1,359 single-step and 68 multi-step routes (2-6 steps, all from PaRoutes). Frozen snapshot of 2,261 chemicals and 230,775 quotes. There is no train/dev split. Single-step items are 95.2% of the set. Besides the clean view there are 5 noise views (+Name, +Qty, +Miss, +Fmt, All).
  - 评分：Deterministic and judge-free. CTA@k counts a prediction as correct if its relative error is at most k% (k = 10 and 25); abstentions and unparsable answers count as failures. Labels are recomputable from the frozen DB with scripts/verify_labels.py. Diagnostics include component P/R plus tool_efficiency and token_efficiency in metrics.py.
  - 已发表最好成绩：Paper protocol (ReAct, 4 tools, 40 steps), clean CTA@25: Qwen3.5-Plus 50.6, DeepSeek V4 Pro 49.4, GPT-5 38.3, Kimi K2.5 37.0, Claude Sonnet 4.6 34.6, Gemini 2.5 Flash 32.2. Human reference is 66.9 (61.7 in a second blinded round per the author response). The evaluation sample size is not stated; the percentages imply about 81 reactions (my inference). The released harness uses a different protocol (2 tools, no MW/equivalents/yields given, zero-shot prompt). Its README reports, on all 1,427 items with a Codex-CLI agent run on 2026-10-22, gpt-5.6-luna at CTA@25 72.7 / CTA@10 64.2 (multi-step CTA@10 41.2) and gpt-6-luna at CTA@25 57.7. I could not verify these model names.
  - 已有 agent/记忆基线：ReAct agents. Tool-free ZeroShot/FewShot/CoT scores are at most 7.4 CTA@25. A Plan-Execute controller is mentioned in the author response without numbers. No memory or retrieval-experience systems found.
  - 可用化学元数据：reaction_name gives 27 single-step reaction classes (SNAr 156, Alkylation 144, Acylation 119, Amide Coupling 111, Etherification 96, Suzuki 53, Buchwald-Hartwig 41, Pd cross-coupling 50, Cu coupling 60, Heck 12, Sonogashira 3, and others) and 22 multi-step route labels. Each record also carries type (single/multi), source database with ORD reaction id, component roles, equivalents, yield, and per-component procurement records.
  - 任务流构造：Group the 27 reaction classes into families and hold out whole families, for example transition-metal couplings (233 items) or all 68 multi-step routes. Order the remaining items by reaction_id or by seed. Reagents are heavily shared (about 6,000 component slots over 2,261 chemicals), so memory can cache name-to-structure-to-quote lookups. Results should be reported separately for later items whose components were all seen before and for items with new chemicals. Rule-level experience (purity thresholds, whole-pack combinations, excluding solvents) is legitimate procedural transfer.
  - 单遍成本：Each supplier-quote call returns about 100 quotes per chemical (about 2-3k tokens). Assuming about 3-4 quote calls and about 8 ReAct turns per reaction, that is about 60k input and 4k output tokens per reaction, or about 86M input and 6M output tokens per full pass. That is about $340 per pass at an assumed $3/$15 per million tokens (about $120-150 with prompt caching), or about $165 at $1.25/$10. 45 passes (3 backbones x 3 seeds x 5 configurations) would cost about $7k-15k, so ablations should run on a stratified 300-400-item subset.
  - 坑：The released protocol differs from the paper's, so the paper's 50.6% cannot be cited as a baseline and all baselines must be re-run. The paper's main-table sample size is undisclosed (inferred at about 81). The repo and HF dataset are about one month old and were changed as recently as Nov 20-21, so pin commit b1cd95d and HF revision 282ccb0. Single-step items dominate (the reviewer's '>90% single-step' complaint is correct). A reviewer called it closer to a procurement or shopping task. The vague-quantity noise is not always chemistry-preserving. Labels are public, so agents must not have web or HF access. CC BY-SA applies. No bio or hazard subset.
  - 判定理由：The only benchmark in this family that is accepted at a NeurIPS/ICML/ICLR venue, judge-free and deterministic, openly licensed, and carries reaction-class metadata for held-out families. It is headline-capable only if all baselines are re-run on the pinned released protocol and leakage from reagent overlap is controlled.
- **ChemDiffAgent 6-task chemistry tool-use benchmark (Masked Diffusion Language Agents for Tool-Integrated Chemical Reasoning)** ｜ 判定 secondary ｜ NeurIPS 2026 main track, poster, accepted. OpenReview 6BW0xHIq1l with Decision 'Accept (poster)'; reviewer ratings 3/3/5 ｜ 可得性 partly_released ｜ 余量 moderate
  - 已发表最好成绩：Single-turn / multi-turn totals: Claude Opus 4.7 + ReAct 90.9 / 72.8 (Hard 44.9); ChemCrow (Opus 4.7) 89.6 / 73.5 (Hard 48.6); GPT-5.5 70.6 / 61.1; ChemDiffAgent SDAR-8B+SFT+RL 91.8 / 64.6. The '+20%' claim is relative to Qwen3-8B+SFT (+19.9 single-turn, +18.3
  - 可用化学元数据：Each item has task (fine-grained, e.g. name_conversion-s2f, composition_inference-balance_reaction), expected_tools, calling_chain with returns, and level/tool_rounds. There is no reaction class.
  - 任务流构造：Use the multi-turn split only, ordered by difficulty, with whole task families held out (e.g. composition_inference or name_conversion). The train data and test data share sources and templates, and the ChemToolBench-derived items come in blocks of about 20 per tool, so memory leakage via copied call patterns is high.
  - 判定理由：An accepted NeurIPS 2026 competitor whose multi-turn split still has headroom, but it relies on a GPT-4o judge, has an unclear licence, is derivative of ChemToolBench and SMolInstruct, and contains large bio/hazard subsets. Use it as an appendix comparison, reporting both the judge score and a deterministic re-score.
- ChemToolAgent evaluation suite (Tooling or Not Tooling?) ｜ 判定 case_study ｜ Good motivating evidence for task-dependent tool routing, with citable numbers, but it is a non-ICML-family venue, the evaluation subsets are not reproducible, the models
- ChemCrow-style task set (ChemCrow 14 use cases) ｜ 判定 avoid ｜ Not a metric: 14 human-graded, non-reproducible use cases. Use ChemCrow only as a baseline agent architecture.

## 家族 bench_science_agentic

**家族结论：** 我核查的这一家族里，没有一个基准能当 ChemHarness 的主指标。按我们的范围规则，各自的化学子集都太小、或依赖 LLM 判分、或不是 agent 任务：SAB 剩 10 题，SGI-Bench 约 38 题，ResearchClawBench 1–2 题，ScienceBoard 0 题，SciCode 21 个主问题，SFE 180 条但用 GPT-4o 判分，SciAgentGym 只放出 22 条化学题。建议把 ScienceAgentBench（ICLR 2025，用 2026-04 的 verified split）当作审稿人熟悉的跨学科锚点，报告全集或 20 题化学口径的不退化结果，再用 SciCode 的化学和材料主问题做确定性的 sanity check。SciAgentGym 等完整的 81 个化学任务放出后可以升为 secondary；SFE 只适合做技能积累的案例研究。SGI-Bench、ResearchClawBench、ScienceBoard、DiscoveryWorld 和 CURIE 不建议使用，主指标应从纯化学、确定性评分、题量上千的基准中选。

- ScienceAgentBench (SAB; verified split since 2026-04-30) ｜ 判定 sanity_only ｜ The ICLR anchor reviewers expect, with deterministic scoring for most tasks. But only 10 in-scope chemistry tasks remain (8 of them materials), so it can serve only as a 
- SGI-Bench (Probing Scientific General Intelligence) ｜ 判定 avoid ｜ Preprint, gated, fewer than 38 chemistry items (fewer in scope), and mostly LLM-judged.
- SFE (Scientists' First Exam) ｜ 判定 case_study ｜ A T3 paper with 12 in-scope chemistry task families, suitable for a skill-accumulation case study (OCSR + RDKit tools). Multimodal, GPT-4o-judged, non-agentic and answer-
- ResearchClawBench (with ResearchHarness) ｜ 判定 avoid ｜ Preprint, 1-2 in-scope chemistry tasks, judge-scored, costly.
- ScienceBoard ｜ 判定 avoid ｜ No chemistry subset; its only molecular domain is protein structure work, which our scope excludes.
- SciCode ｜ 判定 sanity_only ｜ A deterministic T3 benchmark, but only 8 chemistry (21 with materials) main problems.
- **SciAgentGym / SciAgentBench** ｜ 判定 secondary ｜ ICML 2026 (OpenReview venue 'ICML 2026 regular', forum 0Moj0YgFEF). arXiv 2602.12984 v2 (2026-05-30). ｜ 可得性 partly_released ｜ 余量 moderate
  - 已发表最好成绩：With tools: chemistry GPT-5 43.8, Claude-Sonnet-4 39.5, Grok-4-1 38.2; overall GPT-5 41.3.
  - 可用化学元数据：subject, topic (e.g. Physical Chemistry, Computational Chemistry), tool_expected, solution_steps, original_question_id; 1,780 typed tools
  - 任务流构造：Families could be keyed on topic or on tool_expected, with whole topics held out; but only 22 chemistry items are public now.
  - 判定理由：T3 (ICML 2026), tool-based, with a sizeable chemistry share and mostly automatic scoring. Usable as secondary only once the full 81 chemistry tasks are released; until then case-study only.
- DiscoveryWorld ｜ 判定 avoid ｜ One toy chemistry theme, in the training split, and expensive.
- CURIE ｜ 判定 avoid ｜ No chemistry subset.

## 家族 catalysis

**家族结论：** 本家族没有任何一项能作为 headline。唯一的 T3 LLM 催化基准 CatalystBench 是静态问答，数据至今未发布，且部分依赖 LLM 裁判。ZeoBench 不是 LLM 基准。OSDA Agent 和 ChemReasoner 是方法论文的自建评测：前者评测器未发布，后者没有真值。AA20 和 OCD-GMAE62 规模很小，以 MLIP 为参照，AA20 的 SR 已饱和。建议把催化做成 secondary 或主案例：用 OC20-Dense/AdsorbML 构建池模式预算化任务流（DFT 全枚举真值，CC-BY-4.0，以 ID/OOD-ads/OOD-cat/OOD-both 四个子划分为留出家族，在匹配预算下比较 0.1 eV success rate），再以 OCD-GMAE62（隐藏 y_relaxed 和 site_indices）作外部对照、ChemReasoner 查询集作开放式案例，并借用 MADE（ICML 2026）的 AF/EF 预算协议。headline 应取自其他家族中已在 NeurIPS、ICML 或 ICLR 发表、数据公开、评分确定的基准。

- CatalystBench ｜ 判定 avoid ｜ It is the only T3 LLM catalysis benchmark, but it is static (not agentic), unreleased as of 2026-11-25, and partly LLM-judged. Even if released it would only serve as a s
- ZeoBench ｜ 判定 avoid ｜ It is not an LLM or agent benchmark and has no bearing on a frozen-API-model task-stream protocol
- OSDA Agent evaluation ｜ 判定 case_study ｜ Only usable as an illustrative zeolite-template design case after re-implementing the evaluator; it cannot provide a metric
- ChemReasoner evaluation (ICML 2024) ｜ 判定 case_study ｜ The only T3 LLM heterogeneous-catalysis agent evaluation with open code and queries, but it has no ground truth and heavily overlapping answers; good as an open-ended cat
- AA20 (Adsorb-Agent 20 systems, named by AdsMind) ｜ 判定 sanity_only ｜ Twenty MLIP-referenced cases whose reliability metric is already saturated; useful only to show that the harness runs adsorption search alongside AdsMind's numbers
- OCD-GMAE62 ｜ 判定 case_study ｜ Better than AA20 (DFT labels, an OOD compound family, frontier-backbone results), but too small and too low-venue for a headline; good as an external catalysis comparison
- **Open Catalyst as agent tasks (OC20-Dense / AdsorbML; OC20; OC22)** ｜ 判定 secondary ｜ Journal datasets, not T3 benchmarks: OC20 ACS Catal. 2021, OC22 ACS Catal. 2023 (fairchem docs), AdsorbML / OC20-Dense n ｜ 可得性 open ｜ 余量 moderate
  - 已发表最好成绩：Hybrid AdsorbML (MLIP + DFT single points) 87.36% at about 2000x; ML-only UMA-M-1.1 72.25%, UMA-S-1.1 66.80%, UMA-S-1.2 66.19% (UMA Table 4)
  - 可用化学元数据：system_id, adsorbate, bulk, Miller index, element set, OOD split; a per-configuration DFT energy (oc20dense_targets.pkl, mapping.pkl)
  - 任务流构造：Order ID, then OOD-ads, OOD-cat, OOD-both; hold out OOD-cat and OOD-both as families. Memory keyed on adsorbate, element and facet; report matched-budget success vs random, heuristic and UMA ranking
  - 判定理由：The only candidate in the family with DFT ground truth, an open licence, about 1,000 systems, natural OOD splits and deterministic scoring, but it requires our own agent protocol, so it fits a secondary metric or the main catalysis case rather than a headline
- **MADE (catalysis parts)** ｜ 判定 secondary ｜ ICML 2026 main track, 'Accept (regular)' poster, PMLR 306:86002-86026; arXiv 2601.20996 v2 (2026-08-23) ｜ 可得性 open ｜ 余量 moderate
  - 已发表最好成绩：Chemeleon + MLIP ranking AF 6.4 / EF 5.3; LLM orchestrator GPT 5.1 AF 5.4 / EF 6.0; Claude Sonnet 4.6 AF 4.8 / EF 5.9; DeepSeek v3.2 3.6 / 3.5; GPT 5.4 Nano 5.6 / 4.1
  - 可用化学元数据：Chemical system (element set), system size (ternary to quinary), chemical family; no adsorption or reaction keys
  - 任务流构造：Order ternary, quaternary, quinary; hold out quinary or the oxide/halide families. Its budgeted AF/EF protocol can be ported to an OC20-Dense pool environment
  - 判定理由：It contributes no catalysis items, but it is a T3 budgeted closed-loop environment with frontier-LLM numbers, so it fits the materials family as secondary and gives the protocol template for a catalysis stream

## 家族 retrieval_precedent

**家族结论：** 本家族没有一个基准能单独承担 ICML headline 数字。与"在变换层面学会检索什么、并以 oracle 模板上限为参照"最契合的是 arXiv 2610.40249 的 DianShi Test-2025/Test-2001-2024 与 S42–S44 模板留出划分：每条记录都有 LocalTemplate，评分是确定的精确匹配，在 Test-2025 上前沿模型从标准检索到 oracle 模板限制有约 38–47 pp 的余量。但它只是预印本，271 万条检索语料、RAG 模型和 oracle 代码都没有发布，上限必须在自建的公开 USPTO 语料上重新测量，因此只宜作为 secondary 主实验，报告"恢复了多少比例的 oracle 余量"。做法是：以 Val 集作为学习流，以 Test 作为评测；按专利号分组；禁止联网检索专利原文和 DianShi MCP。ChemRAG-Bench 只作通用文本 RAG 的 sanity 对照（我们确认其 USPTO 语料直接包含 Mol-Instructions 的答案）。RxnBench-Doc 只作文档内检索的案例研究；SF-QA 已饱和，不用。headline 需要从其他家族中选择经 NeurIPS/ICML/ICLR 接收的基准。

- **Reaction-precedents benchmark and splits (arXiv 2610.40249; DianShi-PatentRxnStep Test-2001-2024 / Test-2025, template partitions S42-S44, oracle reference-template restriction)** ｜ 判定 secondary ｜ arXiv preprint only. Only version is v1 (2026-10-29), cs.AI, paper licence CC BY 4.0. No venue, comments or journal-ref; ｜ 可得性 partly_released ｜ 余量 large
  - 已发表最好成绩：Test-2025 Top-1, in the order none / standard ECFP retrieval / reference-class restriction / reference-template oracle / matching-template exclusion: gemini-3.8-flash 22.85 / 35.74 / 46.45 / 73.49 / 19.35; deepseek-v4.1-flash 15.85 / 30.70 / 44.80 / 77.15 / 8.
  - 可用化学元数据：Each item has: atom-mapped reaction SMILES, a LocalTemplate, an RDChiral template, synthons, leaving groups, year, priority date, patent type and patent id. Template frequency in Train-Full can be derived from the RDChir
  - 任务流构造：Use Val-2001-2024 and Val-2025 (5,684 items) as the learning stream that writes memory, and Test-2025 / Test-2001-2024 as evaluation. Alternatively order Test by date. Held-out families are the withheld LocalTemplates of S42, S43 and S44: write memory only from retained-template items, remove withheld-template reaction
  - 判定理由：This is the best fit for the core idea of learning what to retrieve at the transformation level: scoring is deterministic, every item carries template labels, held-out template families are predefined, and the gap from standard retrieval to oracle is about 38-47 pp. But it is an unreviewed preprint, not a NeurIPS/ICML/ICLR benchmark, and its retrieval corpus, RAG model and oracle code are unreleas
- ChemRAG-Bench (Benchmarking Retrieval-Augmented Generation for Chemistry) ｜ 判定 sanity_only ｜ Use it only as the generic always-retrieve text-RAG baseline that reviewers will expect. It has no chemistry metadata, its items are recycled from old public benchmarks, 
- RxnBench SF-QA (single-figure QA) ｜ 判定 avoid ｜ It is saturated (about 0.96), frozen by its maintainers, carries a leakage warning, and is not retrieval-centred.
- RxnBench-Doc (FD-QA, full-document QA) ｜ 判定 case_study ｜ It is unsaturated and recent, so it is good for showing in-document active retrieval. But it is a JCIM journal benchmark under a non-commercial licence, PDFs are user-sup

## 家族 reaction_opt_campaigns

**家族结论：** 该家族没有一项可作 headline 指标：数据来自 Science/Nature/JACS 而非 NeurIPS/ICML/ICLR 基准；ChemBOMAS 被 ICLR 2026 拒稿且 Suzuki/Buchwald 切分未公开；LGBO 根本不用反应表；TagBO 只用一个 384 格 Suzuki 子集且代码未公开；最终产率已饱和，同一张表还有 3–4 个行数不同的版本。建议把 Ahneman Buchwald–Hartwig（按 5 个芳烃分家族）和 Perera Suzuki（按 electrophile 分家族）组合成 secondary 的“跨 campaign 记忆”闭环轨道，用 GOLLuM 或 EDBO 版数据，再加入 Iron Mind 较新的 Chan-Lam / Amide 表作低污染测试集，Shields 芳基化作人类对比案例。打分用查表得到的 Step@95%、top-5% coverage 和归一化 AUC，必须与 GP-BO、MTBO（Summit）、Iron Mind LLM-GO、GOLLuM 以及 Hickman 2023 的 semantic memory 对比。论文的 headline 数字应来自其他家族中已在 T3 会议发表的基准。

- **Perera 2018 Suzuki–Miyaura HTE lookup table (EDBO / Olympus suzuki_edbo / Iron Mind Suzuki_Doyle / GOLLuM copies)** ｜ 判定 secondary ｜ Journal paper: Science 359:429-434 (2018-01-26). Not a NeurIPS/ICML/ICLR benchmark. At least three circulating versions: ｜ 可得性 open ｜ 余量 small
  - 已发表最好成绩：ChemBOMAS (40 iterations, 5 seeds) finds 96.15, the table maximum, by iteration 3; plain BO finds 83.16 (95%-of-own-max at iteration 16, best at iteration 38). Iron Mind evaluates 2025 frontier models (claude-opus-4.1, gpt-5, o3, gemini-2.5-pro) on Suzuki_Doyl
  - 可用化学元数据：Every row has SMILES for electrophile (halide or leaving group), nucleophile (boron species), ligand, base and solvent, plus yield. EDBO adds DFT and Mordred descriptors. Reaction class is Suzuki throughout. GOLLuM adds 
  - 任务流构造：Treat each substrate pair as a campaign and hold out whole electrophiles. Pairs that share an electrophile have correlated optima, which would leak if held out pair by pair.
  - 判定理由：Clean deterministic substrate for a closed-loop transfer stream, but it is a journal dataset with no official split, saturated final yield and high contamination risk.
- **Ahneman 2018 Buchwald–Hartwig HTE lookup table (Olympus buchwald_a–e / EDBO aryl_amination / GOLLuM bh_reaction_1..5 / Iron Mind)** ｜ 判定 secondary ｜ Journal paper: Science 360:186-190 (2018-04-13). Versions: Olympus 5 x 792, Iron Mind page 4,600, GOLLuM 5 files (3,955  ｜ 可得性 open ｜ 余量 moderate
  - 已发表最好成绩：GOLLuM (Nature Machine Intelligence 2026, 20 seeds, 10 below-median starting points): top-5% discovery 43% vs 24-25% for expert descriptors and prior LLM methods. ChemBOMAS: sub-1 79.77-80.00 (max 80.91); sub-2 56.81, which equals the table maximum. Iron Mind 
  - 可用化学元数据：SMILES for aryl halide, isoxazole additive, base and ligand; DFT and Mordred descriptors in EDBO. Usable family axes: heteroaryl vs aryl, halide identity, additive inhibition.
  - 任务流构造：Best-structured table in the family. Use 15 aryl-halide campaigns, or 5 arene campaigns, and hold out whole arenes, e.g. the two pyridyl halides. Do not hold out by halide alone: halides of the same arene share all conditions and their yields are highly correlated.
  - 判定理由：Most stream-friendly table, with natural arene and halide families, but it is not a T3 benchmark and final yield is near saturation.
- Shields 2021 direct C–H arylation table + EDBO / EDBO+ (incl. human-vs-BO game) ｜ 判定 case_study ｜ Unique human baseline, but only one campaign, so it cannot support held-out families.
- ChemBOMAS evaluation protocol (Suzuki / Arylation / Buchwald sub-1, sub-2) ｜ 判定 avoid ｜ Rejected at ICLR 2026, splits not public, internal size contradictions. Cite it as a baseline method only.
- LGBO evaluation protocol (ICLR 2026) ｜ 判定 avoid ｜ Uses no reaction-optimisation table. Cite it only as an LLM-in-BO baseline.
- TagBO evaluation protocol (NeurIPS 2026 spotlight) ｜ 判定 sanity_only ｜ T3 venue, but only a single 384-cell reaction task and no public code.
- **Olympus (benchmark framework and datasets)** ｜ 判定 secondary ｜ Journal: Mach. Learn.: Sci. Technol. 2(3):035021 (2021-07-12), CC BY 4.0 article; 'Olympus, enhanced' ChemRxiv 2023. ｜ 可得性 open ｜ 余量 unknown
  - 已发表最好成绩：Classical planners only; no frontier-LLM numbers in the framework paper.
  - 可用化学元数据：Varies by dataset; categorical reagents for the BH and Suzuki tables; continuous process variables for the Reizman and SnAr sets.
  - 任务流构造：Good source of campaign families: BH a-e as 5 arene families, Reizman i-iv as 4 cases. Combine with other tables.
  - 判定理由：Useful infrastructure and data source with an MIT licence, but uneven documentation and no official stream or leaderboard.
- **Summit + MTBO (Reizman Suzuki emulators, multi-task BO baseline)** ｜ 判定 secondary ｜ Summit: Chemistry–Methods 1:116-122 (2021), CC BY 4.0. MTBO: ACS Cent. Sci. 9:957-968 (2023), CC BY 4.0. ｜ 可得性 open ｜ 余量 unknown
  - 已发表最好成绩：MTBO beats cold-start BO on unseen reactions (ACS Cent. Sci. 2023); no LLM numbers.
  - 可用化学元数据：Catalyst or ligand (categorical) plus temperature, residence time and loading; substrate case as the family label.
  - 任务流构造：The 4 Reizman cases form a natural leave-one-case-out transfer task. Use it as the comparison baseline for any cross-campaign memory claim.
  - 判定理由：Not a headline metric, but MTBO is the transfer baseline a memory paper must beat.
- **Iron Mind / LLM-GO (CMU Gomes group)** ｜ 判定 secondary ｜ arXiv 2509.00103 v2 (2025-10-27), preprint with no journal reference; live web platform. ｜ 可得性 open ｜ 余量 moderate
  - 已发表最好成绩：Leaderboard (read 2026-11-25): Pass@20 claude-3-7-sonnet 95.6%, BO atlas-ucb 87.5%, gemini-2.5-pro 85.9%; Pass@3 BO atlas-ei 60.0% vs claude-3-7-sonnet 54.1%. The paper also evaluates claude-opus-4.1, gpt-5, o3 and o4-mini. The page shows the top 10 of 25 resu
  - 可用化学元数据：Categorical reagent names and SMILES mappings; computed descriptors in the repository; reaction class is fixed per dataset.
  - 任务流构造：Chan-Lam and Amide coupling are newer tables and can serve as low-contamination held-out test families. Exclude Reductive Amination (staurosporine) and probably Alkylation-Deprotection (medicinal-chemistry library).
  - 判定理由：Closest LLM-agent leaderboard on these tables and gives real cost figures, but it is a preprint, evaluates per dataset and partly saturates.
- **GOLLuM benchmark suite (19 tasks, 8 data folders)** ｜ 判定 secondary ｜ Nature Machine Intelligence 8:1466-1477 (2026-08-28), CC BY 4.0 article; earlier ICLR 2025 World Models workshop version ｜ 可得性 open ｜ 余量 moderate
  - 已发表最好成绩：BH top-5% discovery 43% vs 24-25% for expert descriptors and prior LLM methods; matches BO with over 40% fewer experiments.
  - 可用化学元数据：Component SMILES, full reaction SMILES and procedure text per row.
  - 任务流构造：Adopt its data files and its top-5% coverage metric for the BH and Suzuki stream.
  - 判定理由：Best-documented data and protocol, peer-reviewed in NMI, but not a T3 benchmark and has no transfer protocol.

## 家族 learning_over_time_protocols

**家族结论：** 本家族没有任何一项适合做 ChemHarness 的 headline 指标：所有通用流基准都不含化学，含化学的只有 Frontier-Eng 的 3 个 Summit 反应任务（无许可、E&D 轨）和 RecurSciBench 的 5 道化学测试题（预印本，数据是否公开不明）。headline 应当放在其他家族里已接收、可确定性评分的化学基准上，本家族只提供协议惯例。主指标建议采用 CL-Bench 式配对增益（同骨干、同条目的有状态减无状态，按余量归一化），同时报告 GEM 形式的 FWT（留出化学族，b̄ 取无状态得分）和 PATH-Bench 式探针 BWT/遗忘。流设计照搬 AgentStream 的 Isolated/Sequential/Interleaved 三场景，按反应类别等化学族分块；3 个骨干 × 至少 3 个只打乱顺序的种子，给出 95% CI；训练流结束后冻结记忆再测留出族。基线必须包括全历史长上下文 ICL 和"缓存答案"下限；成本按学习阶段和测试阶段分别报告 token 与美元，并画 Pareto。

- StreamBench ｜ 判定 sanity_only ｜ Not chemistry; cite its ordering/seed/token-table conventions and optionally run a small Spider/BIRD sanity check
- MemoryBench ｜ 判定 avoid ｜ Non-chemistry and judge-dependent; cite only its 'feedback only on train partition' leakage rule
- EvoMemBench ｜ 判定 avoid ｜ Non-chemistry; cite taxonomy, the strong long-context baseline and the frozen-memory transfer convention
- Frontier-Eng ｜ 判定 case_study ｜ Only deterministic chemistry-relevant items in the family, but 3 tasks, unlicensed and within-task only
- AgentOdyssey ｜ 判定 avoid ｜ Text games; borrow only its pre-gameplay novelty filter and per-step token-cost reporting
- CL-Bench (Continual Learning Bench) ｜ 判定 avoid ｜ Non-chemistry; its gain metric and order-seeded rollouts should be ChemHarness's primary metric form
- AgentStream ｜ 判定 avoid ｜ Protocol source (three stream scenarios, order seeds), not a chemistry metric
- PATH-Bench ｜ 判定 avoid ｜ Protocol source for probe-based BWT/forgetting, non-chemistry
- Evo-Memory ｜ 判定 avoid ｜ Use ExpRAG as a required baseline; not usable as a metric
- RecurSciBench ｜ 判定 case_study ｜ Only cross-task transfer protocol with chemistry, but too small; cite as concurrent work
- Continual-ARC ｜ 判定 avoid ｜ Protocol source (freeze-then-test, cache floor), non-chemistry
- MemoryAgentBench ｜ 判定 avoid ｜ Not a task stream and not chemistry
- LifelongAgentBench ｜ 判定 avoid ｜ Non-chemistry preprint; relevant only because PATH-Bench shows path dependence on it
- Agent Plasticity ｜ 判定 avoid ｜ Adopt its gain-per-learning-cost normalisation only
- SEAGym ｜ 判定 avoid ｜ Adopt snapshot + frozen-validation update acceptance only
- EvoAgentBench ｜ 判定 avoid ｜ Non-chemistry; idea of test items backed by train-side transferable ability maps to shared mechanism without shared template
- SkillsBench ｜ 判定 avoid ｜ Use its paired design and curated-skill upper bound as control conditions