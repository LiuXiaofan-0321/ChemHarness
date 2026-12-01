# A6 bench_spectra_lab 摘要：谱图结构解析、多模态化学、LLM 性质预测与实验协议

来源：`01_raw_nobio/bench_spectra_lab.md`（已经 checker 校正）与 `bench_spectra_lab.summary.md`。本文未做任何新检索，核实状态均照原报告。逐条数据见同目录 `bench_spectra_lab.rows.json`（62 个 bench，85 个方法）。

## 一句话结论

谱图结构解析（spectra → structure）是本 track 最适合 ChemHarness 的化学问题：评分精确（canonical SMILES / InChIKey-14），有廉价的正向模拟器可做验证，在实验谱和文献谱上远未饱和，而且至今没有任何解析方法会跨题积累经验。但"化学 agent 自进化/记忆"这个通用叙事已被 ChemAgent（ICLR 2025）、同名的 ChemHarness（ICLR'27 投稿）和 S3C-LLM 占住。新意只能来自化学结构化的状态（谱峰↔子结构证据、按化学型区分的正向模型可信度），以及用化学验证器做无标签的记忆准入门槛。

## 关键事实

- **MolQuest**（Findings EMNLP 2026，A）已公开：github SKYEVAL-AI/MolQuest，MIT，535 例 post-2025 SI，14 个取证工具。仓库榜单最佳 agent 为 gemini-3.1-pro 54.77%，最佳 static 为 gpt-5.5-high 52.15%；后者在 agent 模式下降到 42.24%，掉了约 10 分。claude-opus-4.6 为 35.14%。论文版为 530 例，Gemini-3-flash 51.51%。
- **IRSpectra-Bench**（ICLR'27 投稿，UR）：500 道文献 IR/1H/13C 峰表题。前沿 harness top-1 45.4%（227/500），池召回 49.8%。251 题从未提出真结构；真结构入池时，自排序 91.2% 正确。加正向验证后反降到 204/500。
- **NMRGym**（P，2026-01）：269,999 条实验 1H/13C，scaffold split。最佳 17.92% 来自 NMR-Solver 仅检索并给定分子式，检索库超过 1.06 亿化合物；完整管线在 6,329 例难子集上为 22.88%。没有 LLM/agent 基线，榜单站点 404（2026-11-25）。
- **MassSpecGym**（NeurIPS 2024 D&B，T3）：de novo（给式）的最佳已接收结果是 FRIGID（ICML 2026，T3）9.05%，此前 18.29% 已自撤。审计（P，2026-06）发现 26 篇论文中至少 17 篇评测有问题，并发布修正版 v1.5。v1.5 检索审计（P，2026-11）显示，训练均值谱仍能拿到 13.75% R@1。ICLR'27 投稿声称 23–30%，设定不同且未经评审。
- **文献足迹**：100 个分析物的 MS/MS 划分上，前沿 LLM 对有文献记录者 top-1 52%，对无记录者仅 2%；接入 de novo 生成器工具后升至 38%（W，ML4Molecules 2026）。
- **NMR agentic search**（W，ICML 2026 AI4Science Spotlight）：冻结 LLM 配定制 NMR 工具。Alberts 集 71%，研究生 66.7%；van Bramer 80.9%；AstraZeneca 34 例仅 20.6%。Claude Code（opus-4.7）在 Alberts 上只有 24.4%。该方法没有跨题记忆。
- **S3C-LLM**（Findings EMNLP 2026，A）：skill 由 Claude Opus 4.6 离线演化（20 轮 × 50 样本）后冻结，再对 Qwen3-4B 做 SFT+RL。只报 Tanimoto：MSD 组合 NMR 0.50，MassSpecGym 0.18。
- **记忆类先例**：ChemAgent（ICLR 2025，T3）在 SciBench 化学上最高 +46%（GPT-4）。同名 ChemHarness（ICLR'27，UR）在 SciBench-chem 上 +6.4 至 +12.7 分；跨流一致的准入精度 63–75%，单流为 46–56%。
- **已饱和**：MolPuzzle（NeurIPS 2024 D&B，T3）上 o1+K-MSE（ACL 2025，A）达 78.7%，仅 216 题；QM9S 上 MAST（ICML 2026，T3）94.89%；MSD（NeurIPS 2024 D&B，T3）上 TAG-XMM（UR）91.19%。
- **仿真→实验断崖**：ChefNMR（NeurIPS 2025，T3）仿真上超过 65%，实验 SpecTeach 上仅 2–10%。不过实验数据训练的专家模型已经出现：NMRTrans（P，2026-02，Top-10 61.15%），MACROS（P，2026-08，1.6M 实验谱对）。
- **前端**：OCSR 仲裁研究（ICLR'27，UR）中，读者候选比纯图像高 64 分；单个 Opus 5.5 agent 比 MolParser 高 4.6 分，约 $0.03/结构；多 agent 辩论没有增益。MaCBench（W，NeurIPS 2024 AI4Mat）：立体化学 0.24，随机为 0.22；把 XRD 峰以文本代替图像给出，提升约 35%。
- **ChemDeduce**（ICLR'27，UR）：200 种化学品、4,800 回合模拟实验室，识别准确率 23.83–67.33%。
- **性质预测**：BOOM（NeurIPS 2025 D&B，T3）中最佳模型的 OOD 误差是 ID 的 3 倍，其余部分已很拥挤。
- **协议与催化**：ChemReason-Bench（ACL 2026，A）7,306 题、来自 500 个反应，schema 自动评分。ProSearch（NeurIPS 2026 E&D，T3）nDCG@10 为 0.290。XDecomposer（NeurIPS 2026，T3）、SimXRD-4M（ICLR 2025，T3）和 RamanBench（NeurIPS 2026 E&D，T3）都不是 LLM-agent 表征 bench。

## 对 ChemHarness 的直接启示

**可当核心指标的 bench**
- MolQuest：主榜。已公开，有前沿榜单，工具接口正好对应主动检索。约 ±4 分 CI，需要配时间序流协议。
- NMRGym 实验子集：LLM 一行为空。必须用排除目标的检索库，两种设定都要报。
- MassSpecGym v1.5 de novo（给式）：作 OOD 臂，按 FRIGID 修正协议跑。
- IRSpectra-Bench 若审后公开可升为核心；MolPuzzle 只作 sanity。

**化学特有的算法切入点**
- 主攻提案召回，而不是重排：分子式/DBE 约束的异构体枚举，加上由峰导出的子结构约束；价态保持的编辑算子（GEMS 式）与碎片拼装（NMR-CRAFT 式），由 LLM 驱动并调用生成器。
- 经验记忆按谱相似度检索，不用文本嵌入。存入已验证的"信号模式→子结构"证据，以及"分子族修正触发器"，针对过早锁定分子族的问题。
- 按化学型学习正向模拟器何时可信（IRSpectra 上加验证反而少对 23 题）。
- 无标签准入：用分子式守恒、正向谱拟合、多模态一致性和自排序置信决定哪些题写入记忆，并报告准入精度。
- 对取证做成本感知的信息价值选择（MolQuest 中 agent 模式可能掉 10 分）。

**可借鉴的机制**
- TAG-XMM 的"真结构不在池中"门控，可用来触发扩池。
- FRIGID 的正向模型引导重掩码，收益随推理算力呈对数线性增长。
- S3C-LLM 的 predict→verify→diagnose→revise 循环，搬到测试时使用。
- 前端用"专家读者 + LLM 仲裁"。
- SM-MMD（Sim→Exp-MMNMR）作为偏移容忍的谱距离。
- 用反应前体作先验（context-aware NMR，P，Top-15 最高 95.4%），可对接催化产物解析。

**必须比较的 baseline**
- MolQuest 榜单前沿模型：gemini-3.1-pro、gpt-5.5-high、claude-opus-4.6，agent 与 static 两种模式。
- NMR agentic 工具环境。
- ChemAgent 式记忆、S3C-LLM。
- K-MSE / MARS（MCTS 类）。
- FRIGID、NMR-Solver、NMRTrans：既作专家基线，也作工具。
- IRSpectra 式"生成后用正向验证重排"。

**威胁与撞车**
- 同名 ICLR'27 ChemHarness：建议改名。
- ChemAgent、MolMem（ACL 2026）已有跨题记忆，论文不能声称"首个自改进化学 agent"。
- S3C-LLM 已有自进化谱学 skill。
- SOUR（UR）已在 MS 上做测试时自适应。
- TAG-XMM、GEMS、NMR-CRAFT 已有训练式召回修复。
- MACROS 是训练式多 agent 解析系统。
- ChemDeduce 已占"主动取证"评测。
- RSI-Mol（ICLR'27，已撤稿）在性质预测上做了 LLM 提特征加 SHAP 误差反馈环。

## 缺口

- **G1**：没有任何解析/谱学 bench 测"随解题累积而提升"，所列 bench 全部按 i.i.d. 评分，checker 在 OpenReview 上也没找到反例。可以做时间序流（post-2025 SI，或 NMRGym 按 scaffold 簇排序），报告准确率随已见题数的曲线、对未见化学型的迁移，以及 NMR→MS/MS 的跨模态迁移。
- **G2**：LLM-agent 的瓶颈在召回（IRSpectra 251/500 未提出；MS/MS 从 2% 到 38%）。训练式修复已经存在，但"能调用生成器、并从经验中学习的 LLM-agent 提案机制"仍是空白。
- **G3**：正向验证会伤害 LLM 候选池（−23/500）；按化学型、带不确定性的验证可信度还没人解决。
- **G4**（已收窄）：仅指 LLM agent 和只用仿真数据训练的模型在实验谱上崩溃；实验训练的专家模型应当作工具调用。
- **G7**：MolQuest、ChemDeduce、ChemEval2 测量了取证代价，但没人去优化它。
- **G13**：检索增强的解析缺少泄漏与先验对照，应报告检索库含/不含目标、谱打乱、文献足迹三种划分。证据：训练均值谱 13.75% R@1。
- **G14**：无标签准入信号已可测量（自排序 91.2%，MolQuest 有校准指标），但还没用于门控经验。
- **G8**：立体化学基本不计分（InChIKey-14；MolQuest 未说明），构型与立体结果应分开报告。
- **G12**：没有 LLM-agent 的催化剂表征 bench（XRD/XPS/原位 IR）。8 周内新建风险大，至多做附录案例。G9：性质预测在 T3 上只剩 OOD 与 activity cliff 两块空间。

## 存疑与未核实

- **未评审或不可查的数字**：IRSpectra-Bench、ChemDeduce、TAG-XMM、GEMS、Mass-ASM、Anchora、NMR-CRAFT、SOUR、MARS 等 ICLR'27 投稿数字均未经评审。IRSpectra 用的模型未具名，数据是否公开也不明。NMR-CRAFT 没有给绝对值。IR-Agent、SpectraLLM（ICLR 2026）的定量结果取不到。
- **未核实的场地与规模**：MaCBench 只核实了 workshop 版，Nat. Comput. Sci. 2025 未核实；审计日志列出的 0.46/0.77 没有说明含义。MolLangBench、MolecularIQ、SFE 和 ChemIQ 2D-NMR 的数字来自兄弟报告，未复核。MassSpecGym 规模（约 231k/29k）、MACROS 的机构与 bench 数字、Paragraph2Actions/MoleculeNet 的发表场地、MolParser 是否为 ICCV 均未核实。2DNMRGym 发在 LoG，不属 A 档。AZ/Alberts 两个 NMR 集能否获取不明。
- **MolQuest 论文与仓库不一致**：530 例 vs 535 例，模型数 12/13/14；同一模型分数也不同，如 Gemini-3-flash 51.51 vs 51.03、Claude-opus-4.5 25.66 vs 25.42。
- **NMR agentic 论文自相矛盾**：AZ 结果有 20%/19%/20.6% 三个值。G4 写"训练模型 ≤14.7%"，但目录给的是 MMST 12.0（在测试集上训练为 31.0），14.7 找不到出处。
- **FRIGID**：arXiv 摘要仍写 >18%，v3 正文为 9.05%。
- **"ChefNMR 类达 78%"**（TL;DR 与 G4）：实为 ICLR'27 投稿的逐原子交叉注意力变体（78.29%），ChefNMR 本身是 >65%。
- **S3C-LLM 数字对不上**：SpectraLLM 行写 S3C-LLM "MSD MS/MS Tanimoto 0.64 vs 0.18"，与 note 8 的 0.50 vs 0.42、MassSpecGym 0.18 不一致，比较对象不清。
- **NMRGym 检索库**："检索库含测试分子"只是报告的推测（presumably）。
- **污染证据方向相反**：IRSpectra 60 题臂显示准确率随论文年份持平，与 52%/2% 的文献足迹证据矛盾，污染强度尚无定论。
- **checker 摘要与报告对不上**：摘要称共 97 条目，本去生物版目录只有 74 行。NMRGym、MaCBench 和 LLM-OOD-MS/MS 在正文中被反复引用，却没有目录行。审计编号缺 5、6，note 13 与 G10 也缺失，推测是被过滤掉了。摘要里残留"Mach. Intell."碎句，标题仍含"chemical safety"。
- **范围外仅点名**：TxGemma/Tx-LLM、DrugSAGE、UniTox、ToxReason、SafeLab、AutoBio、BioProBench、PepSpecBench，均未展开。
