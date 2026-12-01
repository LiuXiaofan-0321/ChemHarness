# A8a 消化：2026 年三大会已接收的 AI for Chem/Materials 与科学自改进 agent

## 一句话结论
"ChemHarness"这个名字和"经验证的程序性记忆 + SciBench 化学"已被占用：前者是 ICLR 2027 同名投稿，后者早有 ChemAgent（ICLR 2025）。2026 年已接收的 T3 论文中，还没有一个化学自改进 agent 能在多个化学任务族之间迁移、且任务本身依赖工具和检索。可行路线是：用 ChemCost / RxnOptBench / MolLangBench / AtomWorld / MADE 拼成一个任务流来证明迁移；算法切入点放在三处——按化学结构做键的记忆、由化学验证器把关的写入、可演化的化学工具层。

## 关键事实
- 同名撞车：ChemHarness: A Self-Evolving System for Chemical Reasoning via Asymmetric Dual-Stream Verification（ICLR 2027 under review，报告标 [P]）。SciBench chemistry 上 +6.4 至 +12.7 分（Qwen2.5-7B/14B/32B、DeepSeek-V4.1-Flash）；held-out UGPhysics 上 +4.5 至 +6.6；cross-verification precision 63.0–75.4%，single-stream 为 46.2–55.7%。不用工具、数据库，也不做文献检索。
- ChemAgent（ICLR 2025 Poster，T3）：自更新库，含三类记忆，在 4 个 SciBench chemistry 集上最高 +46%（GPT-4）。
- ChemCost（NeurIPS 2026 E&D Poster，T3）：1,427 个反应，2,261 种化学品，230,775 条供应商报价。clean 输入下最强 agent 只有 50.6% 落在 25% 误差内，加噪声后继续下降。失败集中在实体 grounding、检索、选包规格三个阶段。
- RxnOptBench（NeurIPS 2026 E&D Poster，T3）：4,773 题，取自 232 篇方法学论文的 552 张条件筛选表，有 precedent / no-precedent 两个版本。9 个前沿模型加 3 个化学 LLM 都离满分很远，化学专用模型反而落后于最好的通用模型。
- MolLangBench（ICLR 2026 Poster，T3）：GPT-5 在 recognition / editing / generation 上分别为 86.2% / 85.5% / 43.0%。AtomWorld（ICML 2026 Poster，T3）：rotation 成功率 <12%。MADE（ICML 2026 Poster，T3）：唯一被接收的闭环材料发现环境，带 oracle 预算。
- CatalystBench（ICLR 2026 Poster，T3）：三大会中唯一的催化 LLM bench。摘要没有给出数字，只写数据和模型"will be released"。
- MolQuest（Findings EMNLP 2026，A）：最好 51.51%（16 个 LLM、32 种配置）。ChemEval2（Findings EMNLP 2026，A）：2,410 个样本，随附一套 MCP 化学工具。
- 化学内的记忆/技能工作都只覆盖单一任务族。MolMem（ACL 2026 Main，A）在 500 次 oracle 调用内达到 90% / 52%（单 / 多性质）。S3C-LLM（Findings EMNLP 2026，A）和 MDForge（EMNLP 2026 Main，A，NMR 确认 Ka≈8×10^12 M^-1）也是如此。
- 通用自改进已经很拥挤（按标题正则统计）：约 190 篇 memory、38 篇 skills、50 篇 self-evolving、11 篇 harness。SkillOpt（NeurIPS 2026 Spotlight，T3）在全部 52 个 cell 中最好或并列最好；GEPA（ICLR 2026 Oral，T3）平均比 GRPO 高 6 pp，rollouts 少到 1/35；AutoSaddler（NeurIPS 2026，T3）在 GAIA2 / Terminal-Bench 2.0 上 +9.0 / +10.0 pp。
- 反例论文：Useful Memories Become Faulty（NeurIPS 2026，T3）中，GPT-5.4 在原本不靠记忆就能答对的 ARC-AGI 题上只剩 52.6%；Not Always Faithful Self-Evolvers（ICML 2026，T3）测了 13 个 LLM × 9 个环境，agent 常常不用浓缩后的经验；EMNLP 2026（A）显示，PMO 去掉任务名后，LLM agent 的优势跌到经典 baseline 以下。
- 检索普遍很弱：SciResearchBench 9.39%（NeurIPS 2026 E&D，T3）；SciNet <20%（ICML 2026，T3）；ProSearch nDCG@10 0.290（NeurIPS 2026 E&D，T3）。Eigen-Agent（ICLR 2026 Poster，T3）为 48.3%，token 减少 53.5%。
- harness 效果取决于具体问题：Agent4Sci（NeurIPS 2026 E&D，T3）中，Claude Opus 加插件 skills 后从 10.4% 升到 20.1%；Process-level eval（NeurIPS 2026 E&D，T3）跑了 1,728 条轨迹；Nomad（ICLR 2027 UR）发现工具调用接口比 harness 影响更大。
- 单领域自演化 harness 已有被接收的先例：REINS（NeurIPS 2026 Poster，T3），合规率 98%+，碰撞约减半。
- 催化 / 材料赛道开始变挤：CataPath（UR，无单一数字）；C4 新可行组成 448.33 vs 105.67（UR）；E2A 在 14 个任务中赢 11 个（UR）；MaterialsPilot（NeurIPS 2026，T3）把完全成功率从 22.0% 提到 66.4%。

## 对 ChemHarness 的直接启示
**可当核心指标的 bench**
- T3 主指标：ChemCost、RxnOptBench、MolLangBench（generation 子集）、AtomWorld、MADE。
- MolecularIQ：既能当 bench，也能当记忆写入时的 oracle。
- CatalystBench：作为 case study，前提是数据真的发布。
- A 级副指标：MolQuest、ChemEval2。
- 避免作为 headline：SciBench chemistry、retro top-k、PMO（除非做 name-blinding 并给出 random-walk 下界）。

**化学特有的算法切入点**
- 按化学键做记忆和检索：InChIKey / scaffold、反应模板 / 机理类、官能团、催化剂家族 / 组成、谱学特征。检索用 Tanimoto 相似度、模板匹配或组成距离，不用文本 embedding。
- 写入由化学验证器把关：价态 / 原子守恒（CompleteRXN）、反应可行性（FREA、ChemCensor）、MLIP / convex hull（MADE、AutoMat）、能否买到（ChemCost、SynBench）、谱图一致性。
- 由化学不确定性触发检索，按来源类型分路：供应商目录、反应先例、AskChem claims、谱库。同时报告检索预算与准确率的关系曲线。
- 化学工具层跨任务演化：别名 / 单位 / 包装规格归一化，RDKit / xTB / MLIP 封装，组合例程。

**可借鉴的机制**
- SkillOpt 的验证门控加预算更新。
- REINS 的 ground-verify-consolidate 流程。
- ADMIT / SkillGen 的门控写入。
- MemEvolve 的 EvolveLab（12 种记忆实现）直接当 baseline 套件。
- SkillOS / SKILLFLOW 的任务流设计。
- SciConHarness 的 clean-room 检索和 AstaBench 的成本核算。
- OpTool、Transductive Visual Programming 的工具库演化。
- MaterialsPilot 的分层 schema 检索加物理反馈；ChemMAS 的多通道先例召回。
- 同时保留 episodic 原始证据。

**必须比较的 baseline**
- 化学专用：ChemAgent；尽量复现 ChemHarness 的 dual-stream。
- 通用记忆 / 提示演化：ReasoningBank 或 ACE；GEPA。
- 优化器：SkillOpt 或 MCE；AutoSaddler 或 MoMHa。
- 简单对照：episodic-only、minimal RAG（RAG in a Trenchcoat）、long-context。
- 主动检索：Eigen-Agent。
- 专用工具单独跑。
- 可选：SkillGen / ADMIT。
- 所有方法在相同 token 预算下比较，并报告每题成本。

**威胁与撞车**
- 改名，或至少明确区分 ICLR 2027 的 ChemHarness 投稿。
- 定位上直接对标 ChemAgent。
- DrugHarness / DrugSAGE 属于药物域，只需引用。
- Oracle-Free（desk rejected，疑似与 ChemHarness 投稿同组）。
- CataPath 占了催化；E2A / C4 / MatGym 占了材料经验。
- VERSE / MemoHarness 是正在审的通用 harness 优化器。
- Nomad 的反证：工具接口比 harness 更关键。

## 缺口
- Gap 2（最强）：没有按化学结构做键的记忆或检索。ChemAgent、ChemHarness、DrugHarness、DrugSAGE、MolMem 的摘要里都没有提到。佐证有三：cross-identifier 绑定失败（UR）；Argus Eyes（ICML 2026）指出 dense 检索有实体盲区；MolLingo 只把 BRICS 用作输入，没有用作记忆键。
- Gap 3（已收窄）：通用的门控写入已有 ADMIT、SkillGen、REINS、SkillOpt、UMO-Agent、ChemHarness。还空着的是由化学验证器把关的写入。
- Gap 1（已收窄）：跨化学任务族、且依赖工具和检索的迁移。ChemAgent 和 ChemHarness 只做计算题；MolMem、S3C-LLM、MDForge 都只做一个任务族。
- Gap 4：化学领域没有任务流（lifelong）评测协议。SkillOS、SKILLFLOW、EvoMemBench 都是通用的；MatGym 有跨 campaign 记忆研究，但仍在审。还要吸取 EpisodeScope 的教训：共享记忆会让 oracle 计数出错。
- Gap 5：没有由不确定性触发的检索。证据是 SciResearchBench 9.39%、ProSearch 0.290，以及 ChemToolAgent 发现工具会损害通用 QA。E2A 每次运行只选一次路径，不是逐步决策。
- Gap 11：化学工具层没有被跨任务演化过。ChemAmp 是按单个任务组合工具；OpTool 是通用方法；Coupled Harness–Model 只做方程发现。
- Gap 6 / 8：已接收的 T3 论文里没有催化 agent（但 CataPath 在审）；name-blinding、clean-room、oracle 计数已经成了审稿标准。
- 未扫描的来源：AAAI / IJCAI / KDD 2026、Nature 系列 2026；ICLR 2027 只做了抽样。

## 存疑与未核实
- CatalystBench 的发布状态、规模和 baseline 都未核实。ChemDiffAgent 的 bench 规模和分数不在摘要里。DGM / HGM、MemSkill、LensDesigner 的数字被截断。
- 所有 OpenReview 审稿意见都没取到（403）。ICLR 2027 的决定日期未核实。ICML 2026 的获奖状态没有复核。rows 227–233 只核实到标题层面。LongChemBench 摘要里的 "Qwen3.8-Max" 未核实。约 190 篇等计数是标题正则结果，含噪声。
- 报告与 checker summary 之间的不一致：
  - summary 说核对过 "DrugSAGE 0.935 vs 0.588"，但本版正文和审计清单里都没有这个数字（大概率被 nobio 过滤掉了）。
  - summary 说核对了 15 个数字，审计清单只列出 14 项，外加 "also checked"。
  - TL;DR 写"反应 / 催化 / 材料没有可比系统"，但 checker 后来补充了 E2A、C4、CataPath、MatGym（UR），而且 LLEMA（T3）本身就有 campaign 内记忆。
  - Gap 1 引用了 row 238，Gap 2 引用了 row 242（MolLingo），TL;DR 提到 MORetro*（row 58）。这些行和 O6 在本版都缺失：可见 226 行，总计 265 行。另外 Gap 10 只剩证据行，没有标题。
  - summary 把 CataPath、E2A、Oracle-Free 列为 direct competitor，catalog 的 Overlap 一栏却写的是 partial。我在 JSON 里按 summary 标为 direct。
  - Note 1 称 DrugSAGE 是"closest accepted competitor"，TL;DR 却说最近的竞品都在 ACL / EMNLP。
  - ICML 2026 main 的论文数：6,358 vs ≈6,341。
  - 报告把 ICLR 2027 投稿统一标为 [P]。JSON 中正在审的标为 UR，撤稿和 desk rejected 的标为 P。
