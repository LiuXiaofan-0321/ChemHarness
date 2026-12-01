# C4 主动检索 / 深度研究（active_retrieval）消化稿

来源：`research/01_raw_nobio/active_retrieval.md`（已由 checker 原位修正）与 `active_retrieval.summary.md`。summary 自评置信度为 medium。结构化行见 `active_retrieval.rows.json`（62 个 bench/数据集，149 个方法）。

## 一句话结论

化学 RAG 和 agent 系统几乎都“每题必检索”，而通用的 VoI 和信息增益触发器已在 ICML/ICLR 2026 发表。ChemHarness 还能守住的新意只剩三条：用化学原生覆盖度信号驱动检索触发和多源路由；在自身经验与外部先例之间做仲裁；让检索策略本身跨任务自改进。同时必须配齐检索语料侧的泄漏控制，并报告多种子与多种任务顺序下的结果。

## 关键事实

- **检索会拉低化学考试题的分数。** ChemRAG-Bench（COLM 2025, A）共 1,932 题，RRF top-5 的平均相对增益为 17.4%（GPT-4o 41.96→50.74，o1 49.95→58.13）。但在 MMLU-Chem 上，o1 从 85.81 降到 85.48，GPT-4o 从 74.59 降到 73.92。ChemLLM 平均分从 21.90 降到 19.14，但它的 MMLU-Chem 反而从 37.62 升到 43.23（checker 更正）。R1-distill 在 ChemBench4K 上从 35.38 降到 29.13。该 bench 没有做污染分析。
- **工具是否有用取决于任务。** ChemToolAgent（NAACL 2025 Findings, A）中，工具让 GPT-4o 在 MMLU-Chem 掉 9.5 分、GPQA-Chem 掉 6.7 分，Claude 分别掉 6.7 和 6.4 分。但专业任务大幅提升：name→SMILES 从 0 到 70%，正向合成从 12% 到 78%。
- **结构相似的先例是最强的化学信号。**
  - ChemLLMBench（NeurIPS 2023 D&B, T3）：GPT-4 反应预测 Top-1 用 scaffold 相似示例为 0.230，用随机示例为 0.012；专用模型 Chemformer 为 0.938。
  - 2610.40249（P Oct 2026）：对训练中排除的转化，Top-1 从 13.0% 升到 58.0%，时间外推从 4.9% 升到 23.1%。
  - PIRAG-LM（P Aug 2026）：91.4% 对 72.1%。
  - MARASON（ICML 2025, T3）：质谱 Top-1 从 19% 升到 27%。
- **泄漏风险很大。**
  - TextReact（EMNLP 2023, A）：去掉金标准专利段落后，条件推荐 Top-1 从 88.4 跌到 47.2；时间切分下只用历史语料时，结果接近基线。
  - ChemMAS（ICLR 2026, T3）：私有的 544,591 条反应按 8:1:1 随机划分，没有声明把查询从召回库中排除，三个召回通道也没有逐一消融。指标是 Top-1 similarity（催化剂 78.1 对 GPT-5 的 62.7）。
- **RxnOptBench（NeurIPS 2026 E&D, T3）。** 共 4,773 题（3,911 MC + 862 FIB），来自 2025 年 232 篇论文中的 552 张筛选表。只有 1,160 个 MC 题有“有先例/无先例”孪生题。最佳 MC_single 为 48.6%（Claude-Opus-4.7），随机基线 36.5%。化学专用 LLM 停在随机水平。
- **其他 judge-free、对检索敏感的 bench。**
  - ChemCost（NeurIPS 2026 E&D, T3）：最佳 agent 在 25% 误差内的比例为 50.6%。
  - ProSearch（NeurIPS 2026，track 未确认，覆盖 6 个领域）：nDCG@10 为 0.290，rerank 后 0.474。
  - ChemComp（EACL 2026 Findings, A）：1,188 道多跳题，给了 gold context 仍会出错。
- **通用触发器已经很成熟。**
  - Moskvoretskii et al.（ACL 2025, A）比较了 35 种方法，简单的不确定性估计器就能匹敌复杂流水线。
  - QuCo-RAG（ACL 2026 Findings, A）用预训练语料的实体统计来触发检索，提升 5-12 EM。
  - InfoReasoner（ICML 2026, T3）、IGPO 和 TIPS（ICLR 2026, T3）已把信息增益做成奖励。
  - β-GRPO（EMNLP 2025, A）显示有 27.7% 的搜索步可以省掉。
- **数据源越多不一定越好。** Organizational Learning（P Nov 2026）中，合并 7 个材料库的秩一致性为 0.737，低于最好 3 个库的 0.851。MolE-RAG（P Jun 2026）最高提升 28 个 ROC-AUC 点，但最有用的来源随模型和任务变化。
- **记忆基线很脆弱。**
  - ChemAgent（ICLR 2025, T3）：GPT-4 得 57.16，StructChem 为 47.66；但无记忆 51.53，全记忆也只有 53.71；混合不同模型的记忆最差，为 28.57。
  - Fragility 论文（ICLR 2027 submission, UR）：控制种子和任务顺序后，基于记忆的自改进不能稳定胜过无记忆基线，12 个领域中有 10 个方差上升。
- **化学里已有“记忆 + 外部检索”的半成品。**
  - MolMem（ACL 2026, A）：单性质任务成功率 90%。
  - ReTRACE（P Oct 2026）：Audit@1 从 27.5% 升到 57.5%。
  - MoLRSI（P Oct 2026）：湿实验命中率 15.9% 对 8.7%。
- **催化与开放语料。**
  - CatDT（P Jun 2026）：能垒计算成功率从 41% 升到 84%。
  - CatalystBench（ICLR 2026, T3）是闭卷评测。
  - DianShi-RxnDB（P Sep 2026）：14.8M 条合格反应，字段准确率 92.95%，提供 MCP 接口。
  - 2609.01621（P Sep 2026）：文献数值存在 100 倍的跨库误差。

## 对 ChemHarness 的直接启示

**可当核心指标的 bench**
- RxnOptBench：孪生题直接给出“检索是否有用”的标签。
- ChemRAG-Bench：其中 MMLU-Chem 可作为“检索有害”的负对照。
- ChemComp（用 gold context 把检索和推理分开）和 ChemCost。
- 按时间切分或排除转化的 USPTO 先例任务（仿 2610.40249）。它天然可以排成带留出反应类的任务流。

**化学特有的算法切入点**
- 作为 VoI 输入的覆盖度估计：
  - 与最近先例的 Tanimoto 相似度；
  - 模板或反应中心的密度；
  - PubChem、USPTO、DianShi 中的出现频次；
  - name、IUPAC、SMILES 三种写法下答案是否一致（Cross-Identifier Binding）；
  - 与已解决任务的相似度（ChemAgent 中 p=0.003）。
- 类型化的检索算子：SMARTS 或 InChIKey 精确查找（DCI 和 Argus 都提示嵌入检索对精确字符串有盲区）、反应中心 kNN、机理类检索（MechParser 让这成为可能）。
- 按成本分级的数据源：数据库查找 < 先例检索 < MLIP/DFT < 全文阅读，并报告 Pareto 前沿。

**可借鉴的机制**
- 检索决策：SR-RAG 把模型自身当作一个源；KbPO 的四象限；IGPO/TIPS 的回合级奖励。
- 评测协议：KDD 2026 工作坊论文的预算前沿；TPC；BrowseComp-Plus 的固定语料。
- 检索内容与记忆：FlowSearcher 的工作流记忆；PatternBloom 检索推理模式；GAMIC 的 MMR 多样性；MARASON 的原子级对齐。
- 出处与数值：AskChem 以 claim 为检索单元；Guidance 用已验证的数值替换生成的数值。

**必须比较的 baseline**
- 检索开关：不检索、always-retrieve（RRF top-5）、Moskvoretskii 的不确定性估计器、QuCo-RAG、SR-RAG、InfoReasoner/IGPO。
- 记忆与 agent：ChemAgent、MolMem、ChemToolAgent、Eigen-Agent（报告称它是化学 HLE 上最强的 T3 基线）、ChemMAS，以及一个强的无记忆基线。

**威胁与撞车**
- 名称与框架：MoLRSI 已占用 RSI；My Chemical Harness、ReTRACE、MatHarness、MolCrew 和 AutoSaddler（NeurIPS 2026）已占用 harness。
- 机制：MolMem（外部 + 自身记忆）、MolE-RAG（类型化多源检索）、ChemMAS（多通道召回）、Organizational Learning（部分抢先了“源价值”这一说法）、MAIL。
- 只做了标题扫描，没有发现名为 ChemHarness 的工作。

## 缺口

- **G1 没有化学原生的“何时检索”。** ChemRAG、MolRAG、MolE-RAG、TextReact、HiRes、ChemMAS、Reaction-Thinker、MolMem 都是每题检索；ChemCrow 和 ChemToolAgent 则把决定交给未经校准的 agent。证据是检索在 MMLU-Chem 上掉分，在反应任务上大涨。
- **G2 有类型化检索的零件，但没有路由。** MolE-RAG、ChemMAS、DianShi MCP、ChemisTRAG 都只是把多个源拼在一起。没有人按机理类建键，没有跨任务族共享的检索算子，也没有人比较精确结构检索与嵌入检索。
- **G3 自身经验与外部先例之间没有仲裁。** ChemAgent 的记忆用文本嵌入做键，相似但错误的记忆会误导它；MolMem 的两类记忆之间也不做仲裁。
- **G4 检索语料侧缺一套组合式的泄漏控制协议。** 时间切分、孪生题和相似度控制的划分（Leak-CURBER）都已有人做过，只能当作提升严谨性的组件。
- **G5 化学文献 QA 没有 T3 级的 LitQA2 对应物。** ChemLit-QA 是工作坊论文，ChemComp 是 A 类，AskChem-Bench 还是预印本。
- **G6 没有人报告异构化学源上的“精度-成本”Pareto 曲线。** ChemAmp 和 Organizational Learning 只部分涉及。
- **G7 检索策略本身在化学中没有被递归改进过。** 通用领域已有 Search Self-Play 和 KG-path（NeurIPS 2026）。
- **G8 数值级出处在 T3 上还没人测量。** 证据是引用幻觉率 78-90%（OpenScholar）以及 100 倍的跨库误差。
- **还没有考察检索决策的催化 bench。** 但要在 8 周内建出真值，代价很高。

## 存疑与未核实

**报告自己标注的弱项**
- DCI 的数字未复核。
- ProSearch 和 CompleteRXN 的 track 未确认；ChemPile 只是“D&B likely”。
- OpenScholar 和 LAB-Bench 只在 CoRR 上；HLE 期刊版、ChemBench（Nature Chemistry）、Chemist-X、Adapt-LLM、BO-ICL 的正式 venue 都未核实。
- ORD 没有给出规模。
- MARASON 的 19% 和 lifelong materials memory 的结果都来自被截断的摘要。
- RxnOptBench 各模型的先例增益只出现在图中。
- Rowen 和 RetroAgent 的 venue 只经 arXiv comment 确认。
- 无法读取 OpenReview 评审。
- 未复核的逐行数字置信度为 medium。

**报告与 summary 之间的不一致**
1. summary 的 Open questions 仍说 Search-R1 和 BrowseComp-Plus 的 venue、以及 ChemLit-QA 是否存在“未确认”，但同一份文件的 corrections 已经解决了这些问题。
2. summary 说 ChemHarness 是否重名“未检查”，报告则说按标题扫描没有发现。
3. summary 第（6）条称 Magnolia 和 DrugSAGE“部分结合”了记忆与外部检索，报告 G3 却说二者只保留自身经验。
4. 审计称已把 Leak-CURBER 新增为目录行，但目录表里没有这一行，也没有任何数字。
5. 审计称目录有 166 行，本版表格实际只有 151 行（去掉了生物类条目），TL;DR 的编号也缺 5 和 9。
6. Eigen-Agent 的 48.3%、+13.4、−53.5% tokens 只出现在复核清单里，没有注明对应哪个 bench。
7. ProSearch 在 TL;DR 中被列为“可作核心指标”，在 G5 中却被说成“相邻、非化学专用”。
8. Sources 里有 SEDRAS、MINT、KnowMol、Intern-Atlas 等海报页，但正文没有它们的内容，所以没有收入 rows。
