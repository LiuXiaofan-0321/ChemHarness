# A1 化学 LLM 知识与推理 bench：digest

## 一句话结论
可作 ICML 头条指标、且未饱和、能自动打分的只有 ChemCoTBench(+V2)、MolLangBench（编辑+生成）、RxnOptBench、MolecularIQ、MolPuzzle 这几个 T3 集，外加 ChemReason-Bench（A）。名字 "ChemHarness" 和“SciBench-chem 上的自进化 harness”已被一篇 ICLR 2027 投稿占用，所以我们的新意只能放在三处：化学原生的记忆键、化学校验器门控、在多个任务族上做流式迁移协议。所有结果都必须带防泄漏对照。

## 关键事实
- 饱和集：ChemBench（Nature Chemistry 2025, J）上 Intern-S1 83.4、Grok-4 83.3、Gemini-2.5-Pro 82.8、o3 81.6，91% 是 MCQ。RxnBench SF-QA（P, 2025）Qwen3.5-397B 0.963。GPQA-Diamond（COLM 2024, A）SOTA 约 83%（Epoch, May 2025）。
- ChemCoTBench（NeurIPS 2025 D&B, T3）：1,495 题、22 子任务，forward top-1 0.73（Claude-3.7-thinking），mechanism 0.62，多目标优化弱。V2（P, Jun 2026）有 5,620 题，带确定性步骤校验。
- MolLangBench（ICLR 2026, T3）：GPT-5 生成 0.43、编辑 0.855、识别 0.923。识别部分可直接用 RDKit 算出。
- MolecularIQ（ICLR 2026, T3）：5,111 题，最佳开源 GPT-OSS-120B 47.5%，闭源未测，ether0 只有 6.5%。附 1.3M 分子训练池和生成器；朴素化学微调会系统性变差。
- RxnOptBench（NeurIPS 2026 E&D, T3）：4,773 题。MC_single 上 Claude-Opus-4.7 48.6%，随机 36.5%（utility 0.764 vs 0.669）；FIB strict GPT-5.5 16.1%，随机 5.9%。带有/无 precedent 的成对题，无训练集。
- MolPuzzle（NeurIPS 2024 D&B, T3）：217 题，GPT-4o exact 1.4%（2024 年数字，需重测）。
- ChemReason-Bench（ACL 2026, A）：从 500 个反应生成 7,306 个自动校验任务，附一套与测试集不相交的训练实例化。
- 难的次级集：SUPERChem（P）GPT-5-High 38.5，人类 40.3；oMeBench（P, v4 Sep 2026）S_tot 47.6；ChemArgus（P）23.2；QCBench（P）o3 49.7，未测工具设置；TSBench（P）50.4→66.8；SciPredict（ICML 2026, T3）14–26%，人类约 20%。
- ChemAgent（ICLR 2025, T3）：GPT-4 从 19.48 提到 57.16（StructChem 47.66）。每个 dev 子集仅 8–16 题；它的失败模式是检索到关键条件不同的近重复题（绝热 vs 非绝热）。
- ICLR 2027 投稿 ChemHarness（UR, 9Dl8rDNp33）：用 NL 推导与执行程序的双流一致性作无标签反馈。SciBench-chem 上 +6.4~+12.7，UGPhysics 留出折上 +4.5~+6.6，校验精度 63.0–75.4%。没有化学校验器，也没有检索。
- 检索证据两面都有：ChemToolAgent（NAACL 2025 Findings, A）显示工具不能稳定提分。SciReas/KRUX（ICML 2026, T3）显示参数知识回忆是瓶颈，外部知识有益。ChemComp（EACL 2026 Findings, A）上检索有效，但给 gold context 仍会出错。ChemRAG-Bench（COLM 2025, A）RAG 平均相对 +17.4%。
- 泄漏：2611.08522（P）在 PMO 上隐藏任务名后，AUC 从 14.44 降到 4.85；无 LLM 的检索基线达到完整 agent 的 84%。Molecular Déjà Vu（P）中，被标记的模型-数据集对从 47 增至 89/264。
- 催化：CatalystBench（ICLR 2026, T3）是唯一的顶会催化集，以抽取、分类、回归为主（如合成抽取 6,612 题、吸附 3,000 题），发布未确认。
- RSI 协议：RecurSciBench（P, Nov 2026）共 58 族 96 任务，化学只有 9 个演化族和 5 个留出任务，而且都是数据分析题，增益和退化同时出现。StudyBench（EMNLP 2026 Findings, A）发现吸收得到的增益很少能迁移，但它只做物理。

## 对 ChemHarness 的直接启示
**可当核心指标的 bench**
- 头条：
  - ChemCoTBench(+V2)：22 种化学操作，适合做技能库。
  - MolLangBench 编辑/生成：识别部分工具可直接算出，不报。
  - RxnOptBench：报相对随机的增益；需自建按期刊或月份的跨论文划分。
  - MolecularIQ：无工具诊断；有工具时只保留约束生成。
  - MolPuzzle：先用当前模型重测。
  - ChemReason-Bench：自带记忆构建池。
- 至少放一个大集，报置信区间和多种子结果。
- 流式协议报告四个数：首轮准确率、学过 k 个任务后的准确率、留出族上的迁移、逐任务的负迁移。
- 次级：oMeBench（Silver/Template 作流、Gold 作测试）、SUPERChem、ChemComp。TSBench、CatalystBench 作催化案例。

**化学特有的算法切入点**
- 跨任务族记忆键：InChIKey、scaffold 或反应中心，加上状态变量签名（T、P、相、绝热/等温、溶剂、催化剂类）。增益要在三类数据上专门展示：随机化 SMILES、扰动结构变体、ChemAgent 式的近重复陷阱。
- 记忆只在通过化学校验器后才写入：RDKit、oracle、oMeS、量化、utility 表、schema、V2 步骤检查。要报告校验器自身的精度，并证明它优于 NL vs 程序一致性。
- 技能单元取化学操作和机理模板。除最终答案外，还要测过程忠实度（V2 步骤分、SUPERChem RPF）。

**可借鉴的机制**
- RecurSciBench 的 evolve-then-transfer，正负迁移分开报。
- StudyBench 的 guidance-gap 上界：把同样的材料直接放进上下文。
- 双流精度的报告方式。
- TSBench 的诊断驱动修订。
- RxnOptBench 与 ChemComp 的成对证据条件。

**必须比较的 baseline**
- ICLR'27 ChemHarness 投稿、ChemAgent、StructChem。
- 无 LLM 的检索-only 基线和身份遮蔽条件，有工具/无工具两种设置。
- ChemDiffAgent、ChemToolAgent，以及前沿推理模型直接作答。

**威胁与撞车**
- 名称已被占用，另有一篇 My Chemical Harness。
- 单族记忆已有人做：RetroAgent、ReTRACE、MolMem、S3C-LLM；持久记忆有 MoLRSI、Magnolia。
- 通用 RSI 方向 6–11 月已超过 100 篇。
- 单纯做门控已不新（"Memory Is Not Always Needed"）。
- FREA 显示前向模型校验器在部分来源上可能低于随机。
- 工具平凡化批评：计数、识别类题装上 RDKit 就会被说成平凡。
- soft-prompt 质疑：2610.34173 用一个固定前缀就复现了 LatentChem 的增益。
- RSI 文献对不忠实的自进化和奖励黑客都有警告。

## 缺口
1. 在公认的化学推理/生成 bench 上，还没有流式+迁移协议，即按 scaffold、反应类或时间做留出。证据：ChemAgent 没有留出族；ICLR'27 投稿的留出折只在 UGPhysics 上；RecurSciBench 的化学部分只是数据分析；StudyBench 只做物理。
2. 跨任务族、含物理状态变量的记忆键。现有结构或路线键记忆只在单一任务族内（RetroAgent 等）。表示脆弱性的证据有 2607.01800、2610.19906，以及 MolecularIQ 的随机化 SMILES。
3. 用化学原生校验器门控写入，并量化校验器精度。ICLR'27 投稿只用通用的 NL vs 程序一致性，ChemAgent 用 LLM 自评。
4. 按子问题决定走推理、查表、RAG、计算还是记忆，并在成对证据条件下评估（RxnOptBench、ChemComp）。ChemDiffAgent 只部分覆盖。
5. 多相催化推理（吸附、标度/火山关系、表面机理）还没有顶会 bench。CatalystBench 是抽取和回归；CatDT、AdsMind、Catalyst-Agent 是系统而非 bench。可用 MLIP 或 xTB 校验做一个小型催化切分作次要贡献，但头条仍须放在公认 bench 上。
6. 现有 bench 缺前沿模型分数。ChemCoTBench、MolLangBench 生成、SUPERChem、MolPuzzle 多是 2025 年模型的结果，MolecularIQ 未测闭源，需要重测基线。
7. 防泄漏对照属于必备要求，不算缺口。小集（SUPERChem 500、MolPuzzle 217、TSBench 78、oMe-Gold 196、SciBench-chem 229）上 3–5 分的提升在噪声范围内，必须与大集配对。

## 存疑与未核实
- ICLR'27 投稿只读了摘要，评审未读。
- CatalystBench 的发布与许可未确认。Note 13 仍写“规模与指标无法核实”，与目录行已按 camera-ready 填好的规模矛盾。
- QCBench 正文称 Grok-4 以 49.7 居首，而表格是 o3 49.7、Grok-4 48.3。
- MolLangBench：summary 与审计日志写“识别 86.2%”，目录写 0.923，并注明 86.2 是定位均值。
- FrontierScience 的“化学是最强学科”在目录标为 unverified，Note 9 却当事实写。SUPERChem 的机构与采用情况未核实。
- 置信度：summary 写 medium，审计日志写 medium-high。
- 行数：summary 称 94 行，本 nobio 版目录表只有 79 行（含 26 个 checker 新增）。SciPredict、CURIE、Leak-CURBER、2611.08522 记为新增，但不在表内；ChemBench、RxnOptBench 也没有目录行。
- 推断而非实测的内容：SciBench-chem 已饱和、ChemReason-Bench 余量。ChemArgus 是否自动评分、ChemEval 的 62 任务数、多数 bench 的许可，均未核实。
- RxnOptBench 的测试集要签研究使用协议，许可到 camera-ready 才定，作者也未声称无污染；能否按时拿到尚不确定。
- GPQA-Diamond 超过 90% 只是厂商声明，未核实。ChemCoTBench-V2、MolQuest、ChemExplain 的新模型分数均未提取。
- WebSearch 不可用，2026 年 1–5 月只在 arXiv 上的工作可能有遗漏。
- 范围外，仅列名不展开：DrugSAGE、SMDD-Bench、MolDeTox、TxGemma、SoSBench。MolTextQA 未找到。
