# E. 威胁与门槛：重名、直接竞争者、已占与开放的主张、ICML 2027 规则、审稿清单、风险登记

日期：2026-11-25。目标：ICML 2027 主会（摘要 2027-01-14，全文 01-22 AoE）。
输入：18 个 digest（`02_digest/*.md`）与 rows 文件；`01_raw_nobio/` 中 icml_bar、new_frontier_preprints、chem_agents_landscape、harness_engineering、chem_failure_modes、memory_experience、rsi_self_improving 的完整报告相关章节；bench_synthesis 与 chem_oracles_tools 两条没有 digest 的 track 读了 summary。本文没有用 web，所有事实都来自上述文件。
范围：只谈化学。药物、蛋白、配体相关条目最多点名一行。

**标记**
- 【核】：checker 对一手来源（OpenReview API、arXiv 页面、官方站点）做过复核。
- 【未核】：报告自己标为未核实，或只来自二手来源。
- 【冲突→取 X】：各 track 说法不一致时，取带 checker 更正的那一版。
- tier：T3 指 NeurIPS / ICML / ICLR 主会或 NeurIPS D&B / E&D；A 指其他顶会；J 期刊；W workshop；P 预印本；UR 在审；"官方"指 ICML 官方页面。

---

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

## 1. 重名与概念撞车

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

### 1.2 SureRoute 中名为 "ChemHarness" 的验证引擎

- **来源**：SureRoute: Toward a Hallucination-Free Self-Improving Platform for Retrosynthesis（arXiv 2609.05450，P，XtalPi Inc.）。arXiv 编号是 2609，v1 页面日期却是 2026-08-04，两者对不上，各报告照原样给出。
- **它是什么**：一个可执行的"化学直觉"路线验证与排序引擎。它用显式规则处理官能团竞争、机理支持和先例，做 reliability-first 重排（chem_failure_modes、memory_experience、bench_synthesis）。
- **自改进环**：§3.5 的标题是 "ChemHarness as the anchor for a self-improving loop"。化学家的否决和正向检查的分歧被记为"已确认失败"，再据此收紧或放宽规则。这个环只有描述，没有评测（chem_failure_modes 中由 checker 新增的 G13）。
- **数字**：
  - 350 个工业靶标上，recall@1 为 74.3%；
  - top-1 化学幻觉率：SureRoute 4.6%；前沿 LLM 18.9–27.4%（DeepSeek V4 27.4、GPT-5.5 27.4、Claude Opus 4.8 18.9）；7 个单步模型 14.3–19.7%。
  - 以上来自 Table 3，chem_failure_modes checker 核实；new_frontier_preprints checker 也核对了 74.3% 和 4.6%。
- **作者的警告**：自改进系统可能强化自信的错误。
- **名称的核实状态**：
  - 四处记录了这个名字：chem_failure_modes（checker 读了原文 §3.5）、memory_experience（标 ✓）、new_frontier_preprints（由 checker 撰写）、bench_synthesis（checker summary 写 "already the published name"）。
  - 两处有保留：chem_agents_landscape 标为"via C2，checker 未复核"；icml_bar digest 说它的报告正文没有给出证据。
  - 【冲突→取已核实】
- **撞车性质**：不只是名字相同。它卖的"验证器锚定的自改进环"，正是我们最可能选的机制 M1（见 §2）最近的邻居。
- **我们的区分**：
  - 它用手写规则重排，我们演化的是 API agent 的记忆和检索策略；
  - 它的环只有描述，我们的环要实测；
  - 它只做逆合成，我们覆盖多个任务族。

### 1.3 其他近名，以及"RSI-Memory"

- **My Chemical Harness: Evolutionary Molecular Design over Synthetic Pathways**（arXiv 2606.11256，P）：LLM 只负责选策略（路线长度、反应家族、探索压力），由确定性代码从可购砌块和模板构建路线，因此不会幻觉出产物。它在 sEH 代理任务上达到 SOTA，但一个强的确定性采样器仍有竞争力（harness_engineering）【核】。
- **ReTRACE: Feedback-Guided LLM Agent in a Chemistry Harness for Retrosynthesis Planning**（arXiv 2610.24744 v2，P）：标题直接用了 "chemistry harness"，详见 §2。
- **MatHarness**（arXiv 2611.28324，P；AI4Mat-NeurIPS-2026，W）：面向材料与催化的 auto-research harness，只有一个 Cu–Zn 案例。
- **其他用 harness 命名的工作**：
  - DrugHarness（ICLR 2027，UR），药物方向，仅列名；
  - FermiLink（P）；
  - 上海 AI Lab 的 Self-Harness（arXiv 2606.09498，P）和 Harness-of-Harness（P）；
  - ResearchHarness（上海 AI Lab，报告未给 venue）。
- **拥挤程度**：
  - 关键词检索拿到 1,437 篇 ICLR 2027 投稿（UR，仅关键词计数，new_frontier_preprints）：

    | 标题包含 | 篇数 |
    |---|---|
    | harness | 84 |
    | skill | 82 |
    | self-evolving / self-improving | 177 |
    | RSI | 43 |
    | 化学词 + 自进化 / harness / 经验 / skill | 8 |

  - 已录用、标题与 self-evolving / memory / skill / harness 相关的论文数（icml_bar，近似标题正则计数）：2025 年各会 12–20 篇，ICLR 2026 39 篇，ICML 2026 46 篇，NeurIPS 2026 103 篇。
- **"RSI-Memory"**：memory_experience、rsi_self_improving、harness_engineering、new_frontier_preprints 四条 track 都没有找到同名的论文或系统。最接近的有三个：
  - 通用方向：SIM（arXiv 2611.18856，P），给 harness 优化器配上记忆，coding 上 +2.36（10 个源 run，p = 0.003）；Recuris（ICLR 2027，UR），37 个 model–benchmark 对中 35 个提升。
  - 化学方向：MoLRSI（P），属药物侧，仅列名。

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

### 1.5 核实状态一览

- **已核实**
  - 同名投稿：标题、ID、编号、primary area；摘要中的全部数字；工具库表；TF-IDF top-3 检索方式；verified 与 unfiltered 的差值；r = 0.89；75 个 run-fold 对全正；token 匹配下 +0.3 与 +1.7 两个点值；ChemAgent 复现分数。
  - ICLR 2027 的决定日（12-16）。
  - SureRoute 的数字和 §3.5 标题；My Chemical Harness 的存在与内容。
- **未核实**
  - 同名投稿的审稿正文、分数和分制；"5/7 backbone"的说法；backbone 的确切个数；作者身份；是否会被录用。
  - AutoChem 与同名投稿是否同组。
  - 同名投稿在两处回复中给出的工具抽象效应区间（以摘要为准）。

---

## 2. 直接竞争者表（按与我们计划贡献的重合度排序）

下表"我们如何区分"一栏用到五个候选机制。它们是各 track 共同指向、尚未被占的方向，具体取舍由设计文档决定：
- **M1 化学验证器阶梯准入**：由便宜到昂贵依次是价态、电荷、原子守恒、单位与计量 → RDKit 与热化学 → xTB 或 MLIP。只有通过阶梯的经验才能写入，并逐级报告假准入率。
- **M2 化学结构键记忆，并学习键的粒度**：可用的键包括反应类 → 模板 → 反应中心，以及 scaffold、官能团、催化剂家族。
- **M3 化学原生的检索路由**：用覆盖度信号决定何时检索、去哪检索。信号包括最近先例的 Tanimoto 相似度、模板密度、在数据库中的出现频次、同一分子在 name / IUPAC / SMILES 三种写法下答案是否一致。可选的去处有自有记忆、先例库、文献和计算。
- **M4 按化学定义的任务流协议**：按反应类、机理、骨架、元素或催化剂族划出 held-out，报告 FWT、BWT 和负迁移，并做泄漏审计。
- **M5 化学不变量一致性作无标签信号**：利用 SMILES 枚举、计量缩放、对称等价等变换。

| # | 名称 | 发表状态 | 机制 | bench | 数字 | 弱点 | 我们如何区分 |
|---|---|---|---|---|---|---|---|
| 1 | ChemHarness: … Asymmetric Dual-Stream Verification | ICLR 2027 #22190，UR；12-16 出结果 | NL 与程序双流一致即写入跨题 / 题内记忆；TF-IDF top-3 检索 | SciBench-chem 229；UGPhysics 5 折；QCBench 作练习 | +6.4~+12.7；物理留出 +4.5~+6.6；工具库 3/4 掉分；token 匹配下 +0.3~+1.7 | 自指验证器，精度 63–75%；文本键；化学上无留出；无检索、无工具 | M1 换掉双流，并实测门精度高于 63–75%；M2 换掉 TF-IDF；M4 把留出放在化学族上；M3 补上检索；在 SciBench-chem 上按其协议正面比较 |
| 2 | ChemAgent: Self-updating Memories in LLMs Improves Chemical Reasoning | ICLR 2025 Poster，T3；审稿分 5/6/6/6 | planning / execution / knowledge 三类自更新记忆；Llama-3 文本嵌入作键；LLM 自判对错 | SciBench-chem 四个子集（每个子集 test 34–107 题，dev 8–16 题） | GPT-4 47.66（StructChem）→57.16；三类记忆合计只 +2.2（51.53→53.71）；"+46%" 只是 CHEMMC 子集 28.21→74.36；无记忆的 ChemToolAgent 得 60.7，反而更高 | 增益主要来自 evaluate-and-refine；头号错误是"相似但关键条件不同"的记忆，比如绝热与非绝热；只测 GPT-4-1106；审稿人说 "nothing … chemistry-specific" | M2 用带条件标签的结构键，直接针对它的头号错误；M1 替代 dev 真值和 LLM 自判；改用前沿模型；在 T3 judge-free bench 上做主表 |
| 3 | SureRoute（内含名为 ChemHarness 的验证引擎） | arXiv 2609.05450，P（XtalPi） | 模型集成 + 数据资产检索 + 手写规则验证与重排；§3.5 提出由化学家否决驱动的规则改进环 | 350 个工业靶标（逆合成） | recall@1 74.3%；幻觉 4.6%，前沿 LLM 18.9–27.4% | 规则靠人维护；改进环未评测；只做逆合成；非公开工业数据 | 我们的环是自动的、经过实测；M1 由确定性检查组成并测量假准入率；多任务族；改名，避免同名 |
| 4 | ReTRACE v2: Feedback-Guided LLM Agent in a Chemistry Harness | arXiv 2610.24744 v2（2026-11-24），P；代码 MIT 开源 | 确定性化学 harness + 路线记忆 + 多准则评估器 + Audit@k；用三阶段课程把强教师轨迹蒸馏进权重 | Retro*-190、JMC2025、FDA30；40 个靶标 | ReTRACE-27B Audit@1 11/40→23/40；教师 SFT 14/40；OPSD 9/40；GPT-6.2 Astra 下 Audit@1 97.9/99.3/96.7 | 学习走权重更新且依赖强教师；on-policy 失败；原子守恒类捏造（12 vs 14）没解决；Retro*-190 已饱和 | 不更新权重、不需要教师的记忆和检索策略学习；跨任务族；M1 的原子映射与计量门正是其作者呼吁的；不拿 Retro*-190 当 headline |
| 5 | InternAgent-1.5（上海 AI Lab） | arXiv 2602.08990，P | Generation / Verification / Evolution 三段；跨任务 SPM 记忆用 bge-base-en-v1.5 文本键，默认关闭，写入前不做化学校验 | ChemCoTBench、AutoRYP、GPQA-Chem、FrontierScience-Chem | ChemCoTBench 主产物 Top-1 0.86 / FTS 0.94（Gemini-3-Pro-Thinking 为 0.81/0.91）；GPQA-Chem 79.57 | 化学部分只有两个 demo；没有局限性一节 | 审稿人很可能说"InternAgent 已有跨任务记忆"，我们的回答只能是 M1 + M2；把它开记忆和关记忆两种配置都作为 baseline |
| 6 | MolMem | ACL 2026 Main，A | 静态示例记忆（2.8M ChEMBL 分子）+ 演化的编辑技能记忆；oracle 奖励增益过阈值才写入；键为 ECFP4 Tanimoto 加官能团 Jaccard；连续 2 轮停滞时才检索；SFT+PPO 训练 | 分子性质优化，500 次 oracle 调用 | 单性质成功率约 90%（最佳 baseline 的 1.5×），多性质 52%；两种记忆都去掉后 QED 91→80、DRD2 96→81 | 单一任务族；需要训练策略；PMO 去名批评同样适用 | 说明"结构键"本身已经有人做了。我们只能主张两点：M2 学习键的粒度，M1 在 held-out 结构上检验一般规律；不训练；跨任务族；两类记忆之间做仲裁 |
| 7 | E2A: From Evidence to Action | ICLR 2027，UR | 工作流策略在内部搜索经验和外部检索知识之间路由 | 14 个 LLEMA 式材料任务（GPT-4o） | 14 个任务中 11 个提升 | 每个 run 只路由一次；只做材料；作者承认各组件都是已有的 | M3 按步、由化学不确定性触发，可选多个来源，以单位成本的信息价值评判；面向反应和催化族 |
| 8 | CASCADE | arXiv 2512.23880 v2（2026-01），P | 化学 / 材料 agent 通过持续学习和自反思积累可执行技能 | SciSkillBench 116 个任务 | GPT-5 下 93.3% vs 无演化 35.4% | 研究工作流类任务；只有有 / 无演化两种对比；无化学校验门 | M1 门控技能写入；M4 留出族；在已录用的 T3 化学 bench 上评测 |
| 9 | CatDT | arXiv 2606.05050，P | 8 个 agent、27 个工具的催化数字孪生；带记忆的强化回路 | 600 个表面；7 个气固基准 | 能垒计算成功率 41%→84%；预测值在实验值的 0.5–2× 以内 | 记忆服务于工具执行成功率，而不是化学知识；无公开 bench；没有与通用记忆对比的消融 | 催化只作 case study，配匹配预算 baseline 和学习曲线；记的是定量规律，例如 scaling 或 BEP，不是执行技巧 |
| 10 | Harnessing agent memory to build lifelong AI partners for materials scientists | arXiv 2608.11224，P | 可检查的事实 + 可执行技能，可在模型间迁移；文本检索 | MatTools 49 题 / 138 个子任务；Sol27LC | GPT-5.2 44.2%→75.4%，GPT-5.4 66.7%→88.4%（3 轮）；91.7% 的重复失败被避免 | 3 轮重跑的是同一批题，没有留出；小模型收益弱或为负；文本键 | M4 留出族；M2 结构键；报告不同强度 backbone 下的结果 |
| 11 | RSI-Anything | arXiv 2610.13912，P | 世界模型选动作和学习数据；兼容性检查决定是否保留更新后的策略 | 2 组 Suzuki 筛选；实验室规划 | 40 次实验内平均最佳收率 96.15%，BO 82.16%；规划 21.80%→46.01% | 化学评测很小；没有 ML 式消融；策略演化后世界模型预测失准 | 用 ML 级协议：多 seed、多顺序、等算力 |
| 12 | Magnolia | arXiv 2610.27230，P | 三层记忆：会话 → 项目 → 跨项目规则，跨项目规则需人工确认 | 计算化学项目，4 次 replay | 报告中没有数字 | 依赖人工；评测很小 | M1 用自动验证阶梯代替人工确认 |
| 13 | RSIE: RSI through Interaction with Expert Environments | ICLR 2027，UR（与上海 AI Lab 的渊源是推断） | 只保留复用后确实有益的经验，再用 on-policy 自蒸馏内化；替换已饱和任务 | ResearchClawBench、SGI-Bench、GDPVal | 摘要无数字 | 通用方法；文本键；化学比重小；代码未知 | 复现它的门控作消融，与 M1 对比 |
| 14 | CataPath | ICLR 2027，UR | 在化学动作空间上做 MCTS；奖励 0.4·R_prop + 0.6·R_EPRM（学习得到的专家偏好奖励）；发布 CataDesignQR | CO2RR 电催化剂、OSDA | 匹配预算下 Expert Feasibility 只比 beam search 高 +0.03，审稿人称 "modest" | 只做任务内搜索；奖励是学来的而非物理的；没有显著性检验 | 跨任务保留经验；以物理 oracle 为准入信号 |
| 15 | MatHarness | arXiv 2611.28324，P；AI4Mat-NeurIPS-2026，W | pre-flight 验证、专家技能、审计员、演化的心智模型；手工设计的 MLIP→DFT 阶梯 | Cu–Zn 甲醇合成单案例 | 171 次 MLIP 预筛 + 50 次 DFT，约 10³ GPU-h；计划修改 6 次 | 只有一个案例；无 bench；无 baseline | 提供 bench、匹配 baseline 和学习曲线；把升级保真度变成学出来的决策 |
| 16 | RetrOrchestrator | ICML 2026，T3 | 先测出单步模型之间的 "skill disparity"，再建 POMDP，用 scaffold-aware RL 学习调用哪个单步模型 | Retro*-190；OOD 集 PDB-600 | 94.21%，对比现成 LLM 9.47%、非 LLM 路由 82.63%；92.49% 的成功路线用到至少 2 个模型 | 路由只在逆合成内部，且靠训练学得；Retro*-190 接近饱和 | 它是写法模板，不是同类方法。我们在测试期学路由，跨直接作答、检索、工具三种模式，跨任务族，不做 RL |
| 17 | ChemDiffAgent（Masked Diffusion Language Agents for Tool-Integrated Chemical Reasoning） | NeurIPS 2026 Poster，T3 | 掩码扩散 LM agent + agentic SFT + 方差缩减偏好优化 | 自建 6 任务化学工具 bench | 匹配预算下比自回归 agent 高约 20% | 不自改进；在自建 bench 上评测；不验证化学中间状态 | 作为 baseline 或相关工作；我们的贡献在跨任务改进 |
| 18 | PTPO: Provenance-Trace Policy Optimization | ICLR 2027，UR | 在 AND-OR 合成结构上做局部信用分配，并沿 provenance 回传 | 逆合成 | 4B agent 在所有预算下胜过只用结果奖励的 RL | 只做逆合成；要训练 | 不主张"逆合成信用分配"；我们的信用分配来自验证器阶梯，并用于记忆准入 |
| 19 | PiEvo（Principle-Evolvable Scientific Discovery） | ICML 2026，T3【冲突：bench_design_opt 称无法核实；bench_catalysis_materials、new_2026_accepted、active_retrieval 均列为已核实，取 T3】 | 原理空间上的 BO：GP 做信息导向选择，高惊奇结果触发原理扩充 | PiFlow 的 surrogate 任务 | SQ 最高 93.15%，比 PiFlow 高 29.7–31.1%；同系 Triage-PiEvo（UR）+7.5–11.8% | 原理是文本加标量信念；只在一个 campaign 内使用；非催化任务 | 催化切片中的"定量规律记忆"：每条规律带有效域和残差，能替代 oracle 调用，被反驳即退役 |
| 20 | Reaction precedents extend retrosynthetic prediction beyond training coverage（上海 AI Lab / OpenDataLab） | arXiv 2610.40249，P | 冻结权重，只扩充检索库；按 ECFP 产物相似度检索 | Test-2001-2024、Test-2025 | 留出模板 Top-1 13.0%→58.0%；时间外推 4.9%→23.1%；oracle 模板限定让 5 个模型全部提升；排除同模板先例后 19.35%，低于不检索的 22.85% | 不是 agent，也不学检索键 | 它给出了 M2 的上界。我们报告"恢复了多少 oracle-template 余量"；这个团队也是 R3 的抢先来源 |
| 21 | My Chemical Harness | arXiv 2606.11256，P | LLM 只做策略控制，路线由确定性代码执行 | sEH 代理任务 | sEH 上 SOTA | 强确定性采样器仍有竞争力 | 只在名字上撞车，问题不同 |

**范围外，仅点名一行：** DrugHarness（ICLR 2027，UR）、DrugSAGE（NeurIPS 2026，T3；其 17 个 held-out 任务的协议常被审稿人引用）、MOLT（ICLR 2027，UR，先导优化方向的化学键控记忆）、MoLRSI（P）。

**必须作为 baseline、但不算竞争者的通用方法**
- 记忆与技能：ReasoningBank（ICLR 2026，T3）、ACE（ICLR 2026，T3）、Dynamic Cheatsheet（EACL 2026，A）、AWM（ICML 2025，T3）、MemEvolve（ICML 2026，T3，用同一代码库复现了 12 种记忆）、M*（NeurIPS 2026，T3）、SkillOpt（NeurIPS 2026 Spotlight，T3）、ProcMEM（ICML 2026 Spotlight，T3）。
- 最小记忆对照：RAG in a Trenchcoat（NeurIPS 2026，T3）。
- 提示与 harness 优化：GEPA（ICLR 2026 Oral，T3）、Meta-Harness（COLM 2026，A）。
- 检索：Self-RAG（ICLR 2024 Oral，T3）、Eigen-Agent（ICLR 2026，T3）、AdaMEM / BudgetMem（ICML 2026，T3）。
- 在审的门控方法：VERSE（UR）、TRUST（UR）。

---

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

## 4. ICML 2027 的硬性规则与时间线

来源：ICML 2027 CFP、AuthorInstructions、ContributionTypes、UseOfGenerativeAIByAuthors、ReciprocalReviewingAndSubmissionQuotas，以及 2026-11-24 的 blog "New Peer Review Policies for ICML 2027"（官方）。icml_bar checker 在 2026-11-25 逐页复核，未发现错误。

| 规则 | 内容（官方） | 对 8 周计划的含义 |
|---|---|---|
| 截止 | 投稿站 01-08 开放；**摘要 01-14，全文 01-22，均为 23:59 AoE，严格执行，不延期**；补充材料与代码同在 01-22 截止。比 ICML 2026 早约一周 | 有效实验时间约 7 周。实验在 01-12 前冻结，最后 10 天只写作、补图、打包代码。12-23 至 01-05 落在节假日，人手和响应会变慢（本文判断） |
| 篇幅 | 正文 8 页（camera-ready 9 页）；参考文献、影响声明、附录不限；单个 PDF 不超过 50 MB；只能用 icml2027 LaTeX 模板；超页自动拒稿 | 6 组强制对照和 writer-reader 矩阵放附录，正文只放一张汇总表 |
| 两阶段审稿（新） | AC 标出 "clearly not accepted" 的稿件，SAC 确认后在 **02-23 前**通知拒稿，附简短理由；"when in doubt, papers go to full review" | 一阶段拒稿发生在 rebuttal 之前，没有辩解机会。第 1 页和 Figure 1 必须让非化学背景的 AC 在几分钟内看到三样东西：化学现象（实测）→ 形式化 → 算法 → 证据（RetrOrchestrator 式写法） |
| Contribution Type（新，必选） | 七选一：General、Theory、Application-driven、Concept and Feasibility、Negative Results、Datasets/Evaluations/Benchmarks、Position。用于匹配审稿人，审稿表格也随类型变化。Application-driven 要求用例 "substantially inform the problem formulation, methodology, data, constraints, evaluation"，且 "merely applying an existing machine learning method to a new dataset would generally not be sufficient"；审稿人被要求不索取与类型不符的证据 | 推荐 Application-driven，同时写出一条可推广的 ML 原则，并在附录用一个非化学科学域（物理或材料）演示该原则，提前回应 ChemAgent 遭遇的"这也能用于物理"质疑（icml_bar S3）。如果 O6 失败，可以改选 Negative Results。报告没有说明类型是否在摘要阶段锁定，按摘要阶段就要定来准备 |
| AI Disclosure Statement（新，必填） | 放在页数限制之外。凡实质性使用都要披露，包括构思、写代码、数据分析、文献综述、起草。作为方法组成部分的 GenAI，必须在正文中描述到可复现的程度。未披露可能导致 desk reject；禁止对审稿人做 prompt injection，会用检测器检查 | 1）正文要写明所有模型的版本和日期、prompt、预算、judge。2）这份调研本身由 AI 生成，属于"文献综述"类使用，必须披露 |
| 互审人与配额（新） | 每位作者至多 20 篇；每篇投稿指定 1 名**合格**互审人，每人至多为 6 篇担任；有 3 篇及以上投稿的作者必须加入 PC。合格条件：01-14 前在指定会刊上至少有 1 篇已录用论文，包括 ICML、NeurIPS、ICLR、UAI、AISTATS、JMLR、TMLR、ACL、EMNLP、NAACL、COLM、CVPR、AAAI、IJCAI、KDD、TPAMI、JAIR 等。workshop、position、short paper、demo、industry 论文和 blog 都不算；资格从 OpenReview 档案读取。没有合格作者的团队至多投 1 篇；互审人失职，其指定的稿件可被 desk reject | **W1 必须核实。** 催化团队的期刊论文（如化学类期刊）不算资格。要找到一位在上述会刊有论文的作者，补全 OpenReview 档案和 DBLP 链接；这个人在 02-24 至 03-16 必须有时间审稿 |
| 作者名单 | 摘要截止（01-14）时冻结，只允许调整顺序 | 湿实验和平台方的合作者是否署名，必须在 01-14 前定 |
| 代码 | 鼓励提交，且 "taken into account in the decision-making process"。提交匿名 zip 或在截止时冻结的匿名 GitHub 分支；camera-ready 阶段没有补充材料，改用存档链接 | 01-22 前代码冻结并匿名化。oracle 服务应容器化、固定版本、带响应缓存（chem_oracles_tools G12）；附上 prompt、日志和预算上限 |
| Rebuttal | 不能提交修订版 PDF；三轮（rebuttal、审稿人追问、作者再回复），每轮至多 5,000 字符；作者–审稿人讨论在 04-07 至 04-13 | 同名投稿在 ICLR 的 rebuttal 中补了 7 组实验；ICML 2027 这样做不可行。§5 中的对照必须全部写进投稿版，附录要预先放好审稿人可能追问的表 |
| 其他时间点 | bidding 02-05 至 02-11；审稿 02-24 至 03-16；reviewer–AC 讨论 04-14 至 04-22；**05-03 出决定**；camera-ready 05-28；会议 07-31 至 08-06 在 Rio de Janeiro，可选 proceedings-only | 互审人在 02-24 至 03-16 期间承担审稿任务 |
| 审稿表格 | soundness、presentation、significance、originality 各打 1–4 分；总分 1–6；置信度 1–5；rebuttal 后要写最终理由 | — |
| 审稿人用 LLM | 统一采用 Policy B：只能用于理解论文和润色，不能用于评判 | — |
| 公开 | 录用论文的原稿、审稿、meta-review 和讨论都会公开；被拒论文可选择公开 | 弱点会被公开，limitations 要写得诚实 |
| 诚信 | 审稿期间不得宣传"这是 ICML 投稿"；**允许挂 arXiv** | 可以在 01-22 之后挂 arXiv 抢时间戳，应对 R3（上海 AI Lab 抢先） |
| 先行工作 | 作者重叠的并发 ICML 投稿互视为先行工作（CFP，icml_bar checker） | 同时适用于同名投稿如果转投，以及本团队自己的并行投稿 |
| camera-ready 附加 | lay summary；财务利益冲突段落（例如评测作者雇主的模型）；自动检查参考文献；必须有影响声明 | 如果评测某机构的模型而作者隶属该机构，要在 COI 段落中声明 |
| 往年对比 | ICML 2026 的 PAT（Google Paper Assistant Tool）投稿前反馈计划，2027 年没有宣布 | 不要指望投稿前能拿到外部反馈 |

**倒排日程**（W1 从 11-25 周三开始）

| 周 | 日期 | 硬节点 | 必须完成 |
|---|---|---|---|
| W1 | 11-25 至 12-01 | — | 冻结问题形式化和唯一的化学机制；确定 2–3 个 judge-free 主 bench 并申请数据访问（RxnOptBench 需在 HF 签协议，§6 R9）；核实互审人资格；预注册任务流、顺序、seed 和停止规则 |
| W2 | 12-02 至 12-08 | — | 1 个开源权重模型加 2 个 API 模型跑通；在同一代码库中复现 3–4 个 baseline |
| W3 | 12-09 至 12-15 | — | **go/no-go 试点**：结构化记忆 vs 最小 RAG vs 无记忆，等 token、3 个 seed（O6） |
| W4 | 12-16 至 12-22 | **12-16 ICLR 2027 出结果** | 按 ICLR 结果更新相关工作和 baseline；12-17 前定论文名 |
| W5–W6 | 12-23 至 01-05 | 节假日 | 全量运行：3 seed × 3 顺序；消融；因果记忆干预；成本核算；writer-reader 矩阵 |
| W7 | 01-06 至 01-12 | 01-08 投稿站开放 | 实验冻结；作图；相关工作对照表 |
| W8 | 01-13 至 01-19 | **01-14 摘要与作者名单冻结** | 写作；内部模拟一阶段 AC 阅读 |
| W9 | 01-20 至 01-22 | **01-22 全文与代码** | 匿名代码包；AI Disclosure；Contribution Type |

icml_bar 明确列出 8 周内不可行的事：新建大 bench 同时做方法、大规模 RL 微调、湿实验或重 DFT 回路、声称开放式 RSI。

---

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

## 6. 风险登记表

可能性与影响的高、中、低是本文的判断；依据列在缓解措施一栏或括号里。

| # | 风险 | 可能性 | 影响 | 缓解措施 |
|---|---|---|---|---|
| R1 | 同名 ICLR 投稿在 12-16 被录用，成为已发表的先行工作，名字与贡献同时撞车 | 中（9u2f 上调了分数，但 novelty 仍有争议；分数看不到） | 高 | 1）在 12-17 前改论文名（§1.4）。2）从第一天起就把它的 6 组对照写进实验。3）在 SciBench-chem 上按同协议比较。4）只主张 M1–M5 中它没有的部分 |
| R2 | ICLR 2027 的被拒稿转投 ICML 2027，包括同名投稿、VERSE、TRUST、RRSI、"The Harness Learns to Lie"、CataPath、E2A 等；审稿人也熟悉这些工作 | 高（rsi_self_improving：ICLR 2027 的 RSI 投稿检索结果撞到 50 条上限） | 中 | 作为并发工作引用；机制必须是化学独有的；12-16 后更新相关工作表 |
| R3 | 上海 AI Lab 抢先：先例论文团队与 RxnOptBench 至少共享一位作者（Lingli Ge）；RxnOptBench 与 ChemBOMAS 是同一通讯作者（Yuqiang Li）。他们的下一步很可能是"学习先例选择"或在 RxnOptBench 上发 agent | 中 | 高（直接命中 M2 和 M3） | 1）不把全部赌注押在 RxnOptBench 上，至少再用 MolecularIQ（ICLR 2026，T3）或 ChemCoTBench（NeurIPS 2025 D&B，T3）作第二主表。2）差异化放在 M1 + M4。3）01-22 后挂 arXiv 抢时间戳（ICML 允许） |
| R4 | 一阶段拒稿：非化学背景的 AC 把论文看成"化学应用"或"通用记忆的变体"，而一阶段没有 rebuttal | 中 | 高 | 按 §5.3 第 1–3 项写第 1 页；选 Application-driven 并写出可推广的原则；在 W8 做一次内部模拟 AC 阅读 |
| R5 | 被判"merely applying"或"nothing chemistry-specific" | 中 | 高 | 做替换化学组件的消融（§5.3 第 5 项）；在附录用一个非化学域演示原则，证明原则是通用的、实例是化学的 |
| R6 | **等算力下，结构化记忆不胜过最小 RAG 或无记忆**（依据：ChemAgent +2.2；同名投稿 3/4 掉分；RAG in a Trenchcoat 持平；Fragility；Evo-Memory 在 GPQA 上全为负） | 中到高 | 高 | 1）W3 做 go/no-go 试点。2）主战场放在检索杠杆大的任务上：先例模板任务 13.0%→58.0%（P），RxnOptBench 孪生题。3）主张以 M1 的门精度和 M3 的路由为主，不押在"记忆越多越好"上。4）如果仍然赢不过，改选 Negative Results 类型，写成分析论文：化学记忆何时有用、何时有害 |
| R7 | 增益在 token 匹配后消失（同名投稿只剩 +0.3） | 中 | 高 | 配齐 SC、BoN、顺序精炼三臂；做 HDA 归因；报告摊销后的成本；必要时把主张换成"同精度下成本更低" |
| R8 | 泄漏或污染：记忆看到了测试题，或检索语料里包含答案 | 中 | 高（AWM、ChemisTRAG 都因此被拒） | 落实 §5.3 第 12 项：时间切分、排除目标的索引、身份遮蔽、检索-only 下限、3 种顺序；在附录做泄漏审计 |
| R9 | bench 或 oracle 拿不到、或许可不允许 | 中 | 中到高 | 1）RxnOptBench 在 HF 上 gated，非商用，测试集需签研究协议，最终许可到 camera-ready 才定；只有 1,160 道 MC 题有孪生版本；评审还指出评测存在技术问题（bench_chem_llm、shlab_chem_benchmarks、active_retrieval、chem_oracles_tools）。2）CatalystBench 仍写 "will release"，未核实是否已发布。3）ChemCensor 禁止作 reward。4）UMA 权重是 gated 的；部分 MACE 权重只限学术用途。应对：W1 提交访问申请；备选 MolecularIQ、ChemCoTBench、ChemCost（NeurIPS 2026 E&D，T3）；critic 自建；附 oracle 许可表 |
| R10 | harness 增益在前沿 backbone 上消失（DFT-Agent Bench 中 Opus-4-8 从 0.62 降到 0.59；"Harness Updating Is Not Harness Benefit"）；或者在小模型上为负（终身材料记忆，P） | 中 | 中 | 至少用 1 个前沿 API 模型；画"增益 vs 底座强度"曲线；用 writer-reader 矩阵，让强模型写、弱模型读 |
| R11 | 验证器被 hack，或假准入率高：ether0（T3）有 reward hack；FREA（UR）的正向模型在不可行断键上低于随机；KernelBench 上 73.8% 是代理作弊（W） | 中 | 中到高 | 逐级测量假准入率；高保真抽检；用片段 bloom filter 和结构警示作为合理性门；把 alert-rate 列入主表 |
| R12 | 预算超支：HAL（ICLR 2026，T3）跑 21,730 个 rollout 约花 $40k；CompMat-Bench（UR）一次全量 $3.86–$106.43；按 3 模型 × 3 seed × 3 顺序 × 3 bench 计算 | 中 | 中 | 大部分消融用开源模型；设定 API 预算上限并缓存；W2 先试点，估出方差和成本再定全量规模 |
| R13 | 互审人不合格（化学期刊论文不算），或 OpenReview 档案不全，导致 desk reject；作者名单冻结后无法补人 | 低到中（取决于团队，未知） | 高 | W1 完成核查；必要时邀请一位在 ML 会刊有论文的合作者入署名，并在 01-14 前定好名单 |
| R14 | AI 披露不全，导致 desk reject | 低 | 高 | 正文写全 LLM 方法细节；声明中披露 AI 辅助文献综述（包括本调研）、代码和写作 |
| R15 | 小集噪声：SciBench-chem 229 题、MolPuzzle 217 题、ScienceAgentBench 化学子集 20 题，3–5 分的差异落在噪声内 | 高（如果用小集当主表） | 中 | 主表必须含大集（RxnOptBench 4,773 题、MolecularIQ 5,111 题）；用配对检验 |
| R16 | 用了已饱和的 headline：Retro*-190 在 ReTRACE v2 下 Audit@1 已达 97.9；ChemBench MCQ 上 o1 约为最佳人类的 2 倍；AA20 已到 100% | 低（只要提前规避） | 中 | 这些只作 sanity check，不进主表 |
| R17 | 催化切片在 8 周内做不完：没有标准 bench，建真值代价高 | 高（如果想做成主表） | 中 | 降级为 case study，放附录：用 OC20-Dense 的 pool 模式（DFT 能量已预先算好，额外 DFT 成本为零），或 CatalystBench（若已发布）。不做重 DFT 回路 |
| R18 | 调研覆盖有漏洞：WebSearch 不可用；2026 年 8–11 月只发在 arXiv 的工作可能漏掉；OpenReview 审稿返回 403；ICLR 2027 "applications to physical sciences" 分区没有人工翻阅 | 中 | 中 | 12-16 后人工翻一遍该分区，并重查 arXiv 化学、cs.LG 两个月的新稿；投稿前再查一次重名 |
| R19 | SureRoute 的概念撞车：它的"验证器锚定的自改进环"与 M1 最近 | 中 | 中 | 改名；按"自动、已评测、多任务族"三点写清区分（§1.2）；引用它对幻觉的定义 |
| R20 | 团队成员与同名 ICLR 投稿的作者有重叠（调研未查） | 未知 | 高（涉及双投和先行工作规则） | W1 内部确认；如有重叠，重新评估命名和贡献切分 |

---

## 附：本文采用的冲突裁决

1. ICLR 2027 的决定日：取 2026-12-16（icml_bar 与 harness_engineering 的 checker 依据 iclr.cc 核实），不取"1 月下旬"（chem_agents_landscape、memory_experience）。
2. 同名投稿 token 匹配后的增益：取 checker 给出的 +0.3 ~ +1.7（icml_bar）和 −0.4 ~ +2.9（chem_agents_landscape），不取作者的"5/7 backbone +1.1~+2.9"（harness_engineering 照录了作者说法）。
3. 同名投稿工具抽象的效应：取摘要的 −1.2 ~ +0.6；回复中的另外两种区间不采用。
4. SureRoute 验证器的名字：取已核实（chem_failure_modes checker G13、memory_experience、new_frontier_preprints、bench_synthesis），不取 chem_agents_landscape 的"未复核"。
5. RxnOptBench 的 48.6 / 36.8 / 36.5 / 17.8：取已核实，bench_synthesis 与 chem_agents_landscape 的 checker 都读了全文。chem_oracles_tools 标为未核实，是因为这些数字不在摘要里。49.8% 的合法条目率取 chem_oracles_tools checker 的逐字核实，icml_bar digest 标为未核实。
6. PiEvo 的 venue：取 ICML 2026（T3，bench_catalysis_materials、new_2026_accepted、active_retrieval），不取 bench_design_opt 的"无法核实"。
7. MolMem 的 venue：取 ACL 2026（A，memory_experience 与 chem_agents_landscape 核实），不取 bench_chem_llm 的"P"。
8. ether0 的 venue：取 NeurIPS 2025 poster（T3，chem_agents_landscape 与 chem_oracles_tools 的 checker 更正），不取 P。
9. ReTRACE：取 v2 的数字（bench_synthesis checker 直接读了 v2 PDF）；v1 的"自改进失败"已被推翻。
10. 2611.08522（PMO 去名研究）：取 ACL ARR 在审（UR），不取 "EMNLP 2026"。
11. Meta-Harness 的 venue：取 COLM 2026（A），不取 ICML 2026。
