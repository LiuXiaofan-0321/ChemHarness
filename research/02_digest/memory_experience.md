# C2 memory_experience 摘要：agent 记忆、经验学习与技能库（含所谓 "RSI-Memory"）

来源：`01_raw_nobio/memory_experience.md`（已经 checker 校正）与 `memory_experience.summary.md`。本文没有做新检索，核实状态照原报告。逐条数据见 `memory_experience.rows.json`（46 个 bench/协议，155 个方法）。

## 一句话结论

"ChemHarness" 这个名字和"自进化化学 harness"的叙事，已经被一篇 ICLR 2027 在审投稿占用。但它自己的 rebuttal 显示：在 SciBench-chem 上，4 个 backbone 中有 3 个去掉跨题记忆后分数反而更高。也就是说，化学领域至今没有"等算力下记忆带来增益"的证据。同样没人做过的，是一种由 agent 自己写入、经化学 oracle 验证、按反应类、模板、机理步或催化剂家族索引、并且能学会该用哪一级键的经验记忆。这块位置还空着。前提是改名，或者把差异写得一眼可见。

## 关键事实

- **ChemHarness 同名投稿**（ICLR 2027 submission，UR，OpenReview 9Dl8rDNp33）
  - 在 SciBench-chem 上比直接推理高 +6.4 到 +12.7。
  - 去掉 tool library（它唯一的跨题记忆）后，Qwen2.5-7B/14B/32B 为 52.0/65.3/68.5，高于带记忆的 48.8/63.3/67.4。只有 DeepSeek-V4.1-Flash 是带记忆更好（80.1 vs 78.2）。
  - 每题 3,842–9,491 tokens，直接推理只要 438–649，约为 9–15 倍。
  - 同模型验证器的 precision 为 63.0–75.4%。记忆增益只出现在物理集 UGPhysics 上（+4.5 到 +6.6）。
- **ChemAgent**（ICLR 2025，T3）：主会里唯一做跨任务化学记忆的论文。
  - GPT-4 平均 57.16，StructChem 为 47.66。
  - 只保留持久记忆时为 51.53，等于无记忆；ATKINS 从 57.94 降到 52.34。
  - 记忆库只来自每个子集 8–16 道 dev 题；四个测试子集合计约 229 题。
- **Reaction precedents**（P，2026-10，arXiv 2610.40249）
  - 模板匹配的先例把 withheld-transformation 的 Top-1 从 13.0% 提到 58.0%。
  - 产物相似但模板不对的先例，反而低于不检索：19.35 vs 22.85，8.43 vs 15.85。
- **MolMem**（ACL 2026，A）：用 ECFP4 Tanimoto 加官能团 Jaccard 做键，oracle 奖励提高才写入技能。两种记忆都去掉后，QED/DRD2 成功率从 91/96 降到 80/81（Qwen2.5-1.5B，500 次 oracle 调用）。
- **Evo-Memory**（P，2025）
  - 记忆增益与数据集内部的相似度相关，r = 0.717 / 0.563。
  - 在 GPQA-Diamond 上（Gemini 2.5 Flash），ExpRAG 0.42、History 0.43、Mem0 0.45、SelfRAG 0.46，都低于无记忆的 0.48。
- **More Memory, Worse Agents**（ICLR 2027 submission，UR）
  - 9 个设定的平均：Anti-Persistence 59.9，抽象记忆 49.0。
  - 保留抽象后，Llama-4-Scout 在 ALFWorld 上从 54.7 掉到 26.7。
- **ACE**（ICLR 2026，T3）与 **Dynamic Cheatsheet**（EACL 2026，A）：没有标签时低于基座模型。
  - FiNER 67.3 vs 70.7；DC 在 finance 上 65.4 vs 69.1。
  - DC 的上下文从 18,282 tokens 坍缩到 122 tokens，分数 57.1，低于 63.7 的无记忆基线。
- **TroVE 等算力复评**（AI4Math@ICML 2025，W）：工具库增益缩到约 1%。
- **催化与材料的记忆系统**（均为 P）
  - CatDT（2026-06）：600 个催化表面上的能垒计算成功率从 41% 升到 84%。
  - 材料终身记忆（2026-07）：MatTools 从 44.2% 升到 75.4%（GPT-5.2）。
  - 失败护栏跨晶格家族生效，后续 91.7% 的情形避免了同一错误。
  - 小模型的收益很弱，甚至为负。
- **RecurSciBench**（P，2026-11）：58 个任务族，含化学。Δ* 在 −3.34% 到 +2.62% 之间，24 个进化状态里有一半为负。
- **SciValidityBench**（ICLR 2027 submission，UR）：compiled state 带来 +9.2 到 +18.8 pp。
- **理论钩子**
  - MemCon（ICLR 2027 submission，UR）：没有真正的 regret 界，作者自己声明附录里的平稳 UCB1 界不构成保证。
  - Memento 2（P，2025）：给出覆盖半径界 2R_max/(1−γ)²·[ε_LLM(r_M)+δ_M]。
- **SkillsBench**（NeurIPS 2026 E&D，T3）：87 个任务，人工整理的技能把成绩从 33.9% 提到 50.5%。
- **"RSI-Memory"**：查不到同名的论文或系统。化学里最接近的是 MoLRSI（P，2026-10），通用方向最接近的是 Recuris（ICLR 2027 submission，UR，37 个 model–benchmark 对里 35 个提升）。

## 对 ChemHarness 的直接启示

**可当核心指标的 bench**
- 本 track 没有 T3 级的化学流式 bench。SciBench-chem 只用来和 ChemAgent、同名投稿正面比较，不能当主证据。
- 候选：
  - 先例研究的 held-out-transformation 与 2025 time-split 逆合成协议；
  - oMeBench（>10,000 个机理步，带反应类型标签，可直接切出任务流）；
  - ChemReasoner 的催化 bench（ICML 2024，用 GNN 能量做 oracle）；
  - GPQA-Diamond 化学切片，作为已知记忆为负的对照。
- 结构更丰富的主表由 C1 track 定。

**化学特有的算法切入点**
- 层级化学键：分子 / scaffold / 官能团 / 模板 / 反应类 / 机理步 / 催化剂家族，用 bandit 根据验证结果学习该用哪一级。
- 多保真 oracle 的序贯准入：RDKit 价态与配平 → xTB/MLIP → DFT。一条一般规律先在适用域内的 held-out 结构上通过检验，才写入记忆。
- 每条经验带条件标签（相态、可逆性、溶剂类、温度、反应类），使用前先核对条件。
- 感知 activity cliff 的检索，并允许拒答：存 matched-pair/Δ 记录，在 Tanimoto 核下推导覆盖界。
- 存可执行或定量的产物（RDKit/ASE 片段、Hammett/BEP/scaling 拟合），不存散文。

**可借鉴的机制**
- 准入与门控：Recuris 的组件定位补丁加配对 held-out 门控；TRUST 的 false-evolution 率控制；Skill-Pro 的 PPO Gate。
- 适用域与检索：AutoGuide 的条件化指南；GraphSkillAA 的 exclusion conditions；SureRoute 的规则例外；MolMem 在优化停滞时才触发检索；RSCB-MC 把拒答当作动作。
- 理论工具：CoPS 的悲观选择、Tanimoto Random Features（NeurIPS 2023）。

**必须比较的 baseline**
- 化学记忆：ChemAgent；同名投稿（没有公开代码）。
- 通用记忆：ReasoningBank、ACE/DC、AWM、Evo-Memory 的 ExpRAG/ReMem、MemEvolve/EvolveLab，以及长上下文 baseline。
- 对照组：等 token、等 oracle 调用下的 self-consistency、best-of-N 和重复 PoT；用同一验证器但不带记忆的流水线；state-reset 对照。

**威胁与撞车**
- 撞名：同名投稿、SureRoute 里叫 ChemHarness 的组件、自称 "chemistry harness" 的 ReTRACE、MatHarness。ICLR 的决定约在 1 月底，晚于 ICML 摘要截止。
- 化学 RSI 集群：MoLRSI、RSI-Anything、CatDT、材料记忆、CatMaster，均为 P，都没有 ML 式消融。
- 结构键检索已有先例：f-RAG（NeurIPS 2024）、Reaction-Thinker（ICLR 2026）、RetroKNN、MolMem。
- 通用的记忆、技能、harness RSI 已经饱和，只能当 baseline 或组件。

## 缺口

- **等算力下的化学记忆增益**：没有化学论文在相同 token 和 oracle 调用下胜过 SC/BoN。同名投稿的记忆在 4 个 backbone 中 3 个为负（G12）。
- **键粒度学习**：模板错配的先例会低于不检索。CETR（W）的指纹级记忆只带来 +0.005 macro-r。还没有方法根据验证结果去学该用哪一级键（G13）。
- **agent 自写、经验证、带显式化学键的记忆**：现有的结构键只用在静态或生成式语料上（f-RAG、RetroKNN、Reaction-Thinker），以及 MolMem 的分子记忆。材料护栏的跨家族迁移只是文本记忆里自然冒出来的效果（G2）。
- **一般规律的 oracle 准入**：化学里现有的检查都是逐实例的，例如 ChemAgent 的 dev 真值、MolMem 的单步奖励、同名投稿 <76% 的自一致、SureRoute 的人工确认。RSI-Anything 和 CatDT 有门控，但不在 held-out 结构上检验一般规律（G3）。
- **activity cliff、拒答与理论**：MemCon 没有真正的保证，Memento 2 依赖局部一致性假设，化学度量下还没有任何界（G4、G7）。
- **化学结构化的任务流 bench**：RecurSciBench 和 SciValidityBench 都不按 scaffold、反应类或催化剂家族切分，也不用化学 oracle（G6）。
- **统一控制器**：在自有记忆、数据库或文献、计算、拒答之间做选择，带来源记录和冲突消解（G10），对应项目"主动检索"的要求。
- **催化记忆缺少 ML 级消融**：CatDT、MatHarness、CatMaster 都只有个案，其记忆针对的是工作流执行，不是化学知识（G9）。
- **化学定义的 shift 下的负迁移**：还缺化学诱饵检索测试，以及反事实记忆替换的忠实性测试（G5）。

## 存疑与未核实

- 同名投稿只读到摘要和作者回复，评审原文与分数没读到，附带的 zip 没下载。
- 报告内部不一致：工具抽象的效应，TL;DR 写 −0.9 到 +0.6，catalog 与设计要点写 −1.2 到 +0.6。
- MoLRSI 在报告正文里没有 catalog 行。summary 中"湿实验 hit rate 15.9% vs 8.7%"不见于正文；"110 skills / MCTS"出自兄弟报告，没有复核。
- "Memory Is Not Always Needed" 在正文只出现在来源和勘误里（parametric-memory regressions），没有数字。summary 说它显示化学推理上有回退，强度无从判断。
- summary 说 ChemAgent 是"唯一主会跨任务化学记忆论文"。但 PMD（NeurIPS 2026）在含化学的 SciKnowEval 上报告了增益，f-RAG 和 LLM-SR 也有自扩展记忆或经验缓冲。这句话是否成立，取决于"agent 跨任务记忆"怎么定义。
- 版本不一：SkillsBench 的 −1.3 pp 出自早期版本，任务数有 84/86/87 三种；Not Always Faithful 的 backbone 数有 10 和 13 两种说法。
- 只来自兄弟报告、没有复核：Reaction-Thinker 的 +7.5%/+13.9%、RetroKNN 的会议与 +7.1%、先例研究的上海 AI Lab 归属、SEABench 的 43.9%。RSI-Anything 作者中有上海 AI Lab/CUHK 的名字，但归属没核。
- 只核了题目或会议：SkillRL、SkillForge、EvoMM、ParamMem、TokMem、SE-GA、H-EPM。EvolveR 的 ICML 2026 只有 arXiv 注释为据。
- 会议未核实：CLADD、MemoryOS、Chemist-X、oMeBench、Adsorb-Agent。SIM 的 Google 归属未核。SureRoute 的 arXiv 编号是 9 月，但页面日期是 8 月 4 日。
- CatDT 的记忆细节没读。整体完整性为中等：没有做 web search，可能漏掉做机理步记忆或条件优化记忆的 agent。NeurIPS 2026 "Agentic Systems for Molecular Sciences" workshop 的论文列表没能枚举。
- 超出范围，只列名：CLADD、SBDD 经验复用、Biomni Know-How。
