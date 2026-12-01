# icml_bar 摘要：ICML 2027 的门槛

## 一句话结论
自进化、记忆、harness 这一类论文已经饱和：按近似标题计数，NeurIPS 2026 接收约 103 篇。同名的 ICLR 2027 投稿 ChemHarness 已经占了"无标签双流验证 + 记忆"这个位置。按报告的判断，ICML 2027 只剩一条可走的路：拿出一个由化学结构推出、可以测量、带一个小形式化陈述的机制，例如化学不变量一致性准入、验证器阶梯或按化学结构做键的检索；然后在 2-3 个免评判化学 bench 组成的任务流上，做到算力匹配、至少 3 个 backbone、至少 3 个 seed、因果记忆干预，并且胜过最小 RAG 记忆。

## 关键事实
- **ICML 2027 规则**（官方 CFP 与 2026-11-24 blog，已核实）：
  - 时间：摘要 2027-01-14，全文 01-22 AoE，不延期；一阶段 AC+SAC 拒稿在 02-23 前通知；05-03 出决定。
  - 格式：正文 8 页；rebuttal 不能改 PDF，共 3 轮，每轮至多 5,000 字符。
  - 新增：Contribution Type 必选，Application-driven 要求用例"substantially inform"方法与评测，"merely applying"不够；AI Disclosure 必填；每位作者至多 20 篇；每篇须指定一名合格互审人（每人至多 6 篇，workshop 和 position 论文不计入资格）；作者名单在摘要截止时冻结。
- **同名撞车**："ChemHarness: ... Asymmetric Dual-Stream Verification"（ICLR 2027 投稿，P，12-16 出结果；rebuttal 数字经 checker 核实）：
  - SciBench-chem 229 题，提升 +6.4~+12.7；记忆按 TF-IDF 取 top-3。
  - 自进化工具库在 4 个 backbone 中的 3 个上降分（Qwen2.5-7B 52.0→48.8）。
  - verified−unfiltered 只有 +3.1±2.0；writer-reader 相关 r=0.89（31 对）。
  - token 匹配下 Qwen2.5-7B 只有 +0.3。
- **ChemAgent**（ICLR 2025 Poster，T3）：GPT-4 均分 47.66→57.16，但三种记忆合计只带来 +2.2（51.53→53.71）。置信度 5 的审稿人写道："nothing that makes the system chemistry-specific"。
- **ICLR 2026 拒稿**（P）：ChemisTRAG 的 bench 取自自己的检索库；Chem-R 没有质量、电荷、价态一致性检验；ChemDFM-R 没有 seed 和误差棒；MPPReasoner 没有隔离化学奖励的作用。
- **自改进论文的典型拒因**：
  - Gödel Agent（ICLR 2025 拒，后中 ACL 2025，A）："significantly more inference compute"。
  - Promptbreeder（ICLR 2024 拒，后中 ICML 2024，T3）：只比 Random 基线略好。
  - AWM（ICLR 2025 拒，6/3/5/5，后中 ICML 2025，T3）：测试查询泄漏，且没有分析任务顺序。
- **化学模板 RetrOrchestrator**（ICML 2026，T3）：先测出单步模型之间的"skill disparity"，再建 POMDP，用 scaffold-aware RL 求解。Retro*-190 上 94.21%，对比 LLM 9.47%、router 82.63%；92.49% 的成功路线用到至少 2 个模型；在 PDB-600 上仍然有效。
- **形式化钩子**：
  - JitRL（ICML 2026 Spotlight，T3）：记忆驱动的 logit 更新被证明是 KL 约束目标的闭式解，成本不到 WebRL 的 1/30。
  - Coherence Mechanisms（NeurIPS 2026 Poster，T3）：在任务保持变换下做投影，给出单调改进保证。
- **饱和度**（近似标题计数）：2025 年各会 12-20 篇，ICLR 2026 有 39 篇，ICML 2026 有 46 篇，NeurIPS 2026 有 103 篇；而"化学 + agent"每个会只有 1-3 篇。
- **负结果**：
  - Not Always Faithful（ICML 2026，T3）：在 13 个 backbone、9 个环境上，浓缩后的经验常被忽略。
  - RAG in a Trenchcoat（NeurIPS 2026，T3）：最小 BM25+cosine 记忆与 SOTA 的差距在 bootstrap CI 以内。
  - SkillLens（NeurIPS 2026，T3）：模型生成的技能出现负迁移。
- **ChemDiffAgent**（NeurIPS 2026 Poster，T3）：在 matched budgets 下比自回归 agent 高约 20%，并自带一个 6 任务的化学工具 bench。
- **可用 bench**：RxnOptBench（NeurIPS 2026 E&D，T3）有 4,773 题，来自 232 篇近期论文中的 552 张表，按连续效用打分，不需要评判模型；ChemCost（NeurIPS 2026 E&D，T3）有 1,427 个反应，最好的 agent 也只有 50.6%。
- **准入标准**：SkillOpt（NeurIPS 2026 Spotlight，T3）只在验证集提升时接受编辑，覆盖 52 个格；ProcMEM（ICML 2026 Spotlight，T3）用 Skill-MDP 加 PPO 式门控。
- **催化**：T3 上只有 ChemReasoner（ICML 2024 Poster）用 GNN 算出的吸附能和能垒做奖励；CatalystBench（ICLR 2026）只是 QA 加微调。
- **成本参照**：HAL（ICLR 2026，T3）跑 21,730 个 rollout 花了约 $40k。

## 对 ChemHarness 的直接启示
**可当核心指标的 bench**
- RxnOptBench：免评判，题目来自近期论文，可以按筛选表划分任务族。
- MolecularIQ 或 MolLangBench：可符号验证（本报告没有给出 MolLangBench 的 venue）。
- ChemCoTBench：由模块化化学操作组成。
- 一个催化切片：CatalystBench，或 ChemReasoner 式的物理反馈任务。
- ChemCost：本摘要的判断，报告没有把它列入候选。
- SciBench-chem 只用来和 ChemAgent、同名投稿正面对比。

**化学特有的算法切入点**
- 用化学不变量的一致性做无标签准入：SMILES 枚举、单位或计量缩放、对称等价原子、质量与电荷守恒。这样可以直接沿用 Coherence 的定理。
- 由便宜到昂贵的验证器阶梯：价态、电荷、质量平衡 → RDKit 或热化学 → MLIP 或 xTB，并逐级报告假准入率。
- 按反应类、官能团、机理步做键的检索，以及决定何时检索。
- 由易到难的反应类课程。

**可借鉴的机制**
- RetrOrchestrator 的四段式：现象 → 形式化 → 算法 → OOD 与机制诊断。
- JitRL 式的闭式结果加成本对比。
- SkillOpt、ProcMEM 的门控；POPPER 的 Type-I 误差控制。
- MemEvolve 在同一代码库里复现基线。
- Not Always Faithful 的删除、打乱、损坏、换键干预。
- 预注册任务流、顺序、seed 和停止规则。
- 按所声称的泛化层级设 holdout（AI Agents That Matter）。
- DrugSAGE 的 held-out 任务族协议（药物领域，不展开）。

**必须比较的 baseline**
- CoT；token 匹配的 self-consistency 和 best-of-N；随机记忆；无记忆的同一管线；oracle 上界。
- 最小 RAG 记忆。
- 通用记忆方法：ReasoningBank（MaTTS 也要 token 匹配）、ACE、AWM、Dynamic Cheatsheet、MemEvolve、SkillOpt、EvoLib、M*。
- 检索方法：Self-RAG、FLARE、AdaMEM、BudgetMem、Eigen-Agent。
- 化学方法：ChemAgent、ChemCrow 式 agent、同名投稿。

**威胁与撞车**
- 同名投稿如果被接收就成为先行工作，需要改名或明确区分。
- 至少 8 篇 ICLR 2027 的通用 RSI 投稿（VERSE、"The Harness Learns to Lie"、Trustworthy RSI 等）如果被拒，可能转投 ICML。
- ChemDiffAgent 和 M* 已经发表；DrugHarness 属于药物领域，一句带过。
- 已经被用掉的卖点：NL 与 program 的一致性信号、自进化工具库、单纯的自适应检索、单纯的算力匹配。
- 选 Application-driven 有被判"merely applying"的风险。

## 缺口
- 记忆键和准入缺少化学归纳偏置：ChemAgent、Chem-R、IR-Agent 的审稿人都要求过；同名投稿只用 TF-IDF。
- 还没有化学的任务流协议：通用领域已有 MemoryBench、EvoMemBench、Frontier-Eng、AgentOdyssey。
- 化学验证器阶梯准入加实测假准入率还没人做：通用门控已有 SkillOpt、ProcMEM、SkeMex、VERSE；同名投稿的一致性精度只有 63-75%，oracle gap 也一直存在。
- 按化学结构做的检索还空着：通用的 Self-RAG、AdaMEM、BudgetMem 已有；KRUX 显示检索本身就是瓶颈。
- 催化方向自 ChemReasoner 之后，T3 上没有 LLM agent 或自改进论文（依据是标题扫描）。
- writer-reader 跨模型迁移研究很少：同名投稿 r=0.89；SkillLens 发现负迁移。
- 不变量自改进有理论，但没有化学实例（Coherence 用的是通用例子）。
- 结构化记忆能不能胜过最小 RAG 还不知道：ChemAgent 只有 +2.2，Trenchcoat 显示两者持平。如果胜不过，就要改写成负结果论文。
- 算力匹配已从缺口中删除，它现在是入场门槛。

## 存疑与未核实
- 以下审稿引语未核实：ChemCost 的">90% single-step"；RxnOptBench 的"49.8% legal entry rate"和"接近随机"；GEPA、HGM、ACE、Misevolve、R-Zero 的评分组；HGM 的"almost tautological"。
- 同名投稿的审稿原文只能从作者回复里转述。"+1.1~+2.9、5/7 个 backbone"这一说法没有找到出处，而且和 Qwen2.5-7B 的 +0.3 矛盾。目录写的是"4-8 open backbones"，N2 却列了 9 个模型。
- 以下 track 未确认：ChemCoTBench、BEAKER、Agentic AI Scientists。"Why AI Evaluations Need Error Bars"已被降级为待确认，但 Sources 里仍标作 blogpost。
- SkillFoundry 和 SciMem 只看了标题。WebSearch 不可用，2026 年 8-11 月只在 arXiv 上的工作可能漏掉；ICML 2026 接收论文的审稿也没有取到。
- 报告与 summary 之间的不一致：
  - 报告的 Gaps 列表从第 2 条开始，而审计日志说 Gap 1 已收窄。Gap 1 的正文缺失，推测是被去生物过滤删掉了。
  - 审计日志修正过 Eigen-Agent 的条目，但目录里没有它这一行；DrugSAGE、MedZERO、SkeMex、LensDesigner 也只被引用，没有目录行。
  - summary 说"至少 8 篇也声称 verified self-evolution"，而报告只说至少 8 篇 RSI 标题的投稿，其中只有部分带验证门控。summary 的说法更强。
  - Gap 7 说"自 ChemReasoner 之后没有 T3 催化 agent"，但 OSDA Agent（ICLR 2025 Spotlight）就是一个 LLM 加计算化学工具的 agent。这条结论取决于边界怎么划。
  - XtalPi SureRoute 同名一事只出现在 summary 的开放问题里，报告正文没有给证据。
