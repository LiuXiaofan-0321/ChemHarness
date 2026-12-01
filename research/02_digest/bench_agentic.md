# A2 bench_agentic 摘要：科研/工具型 agent 的化学 bench 与随时间学习 bench

来源：`01_raw_nobio/bench_agentic.md`（已经 checker 校正）与 `bench_agentic.summary.md`。本文未做任何新检索；核实状态均照原报告。

## 一句话结论

已有足够多 T3 级、可自动评分、且仍有余量的化学 bench，可以撑起主表：RxnOptBench、ChemCost、MADE 为主，MolDesignBench 与 CompMat-Bench 的困难条件为辅。但报告找到的所有随时间学习（learning-over-time）协议都不在化学域。另一方面，"化学 agent 跨任务积累经验"这件事本身已被 DrugSAGE 和 arXiv 2608.11224 占住。因此 ChemHarness 的新意只能落在三处：用化学结构做记忆的检索键与迁移距离；按化学划分来评测迁移与负迁移；对"何时检索"做成本感知的决策。

## 关键事实

- **RxnOptBench**（NeurIPS 2026 E&D，T3，已核实）
  - 4,773 题（3,911 道 MCQ + 862 道填空），取自 232 篇 2025 年论文中的 552 张条件筛选表。
  - 在一个无先例子集上，最好成绩是 Claude-Opus-4.7 的 48.6%。化学专用 LLM 落到随机下限。
  - 每题都有"给先例 / 不给先例"两个版本，可直接测检索的作用。
- **ChemCost**（NeurIPS 2026 E&D，T3；checker 补充，只读了摘要）
  - 1,427 个反应，配一份冻结的快照：2,261 种化学品、230,775 条供应商报价。评分不需要 judge。
  - 最强 agent 在干净输入上只有 50.6% 落在 25% 相对误差以内，加噪声后还会下降。
- **MADE**（ICML 2026 main poster，T3；checker 补充）
  - 在 oracle 预算内做闭环材料发现，以相对凸包的热力学稳定性自动评分。
  - 是唯一的 ICML 主会闭环化学/材料环境。前沿 LLM 的数字和具体化学体系都没有提取。
- **MolDesignBench**（COLM 2026，A）
  - 2,000 个实例，其中 10% 化学上不可行，提供 17 个工具。
  - GPT-5.4 + tools 的 Success 为 0.38（生成）/ 0.43（优化），不带工具时是 0.11 / 0.17。
  - 实例由模板生成。
- **CompMat-Bench**（ICLR 2027 submission，UR，Rice）
  - 94 个任务，用固定规则加数值容差评分，不用 LLM judge。
  - 完整指导下的单任务（SF）为 66.0-91.5%，已接近天花板。
  - 工作流 + 简化指导（WR）为 50-75%，但每个 agent 只有 24 次运行。
  - 跑一次全量花费 $3.86-$106.43。
- **ScienceAgentBench**（ICLR 2025，T3）
  - 102 个任务中有 20 个属于 Computational Chemistry。HAL 上的最好成绩是 33.33%（o3 Medium）。
  - n=20 时标准误约 10 pp。
- **其他通用 T3 bench 里的化学子集**
  - SciCode（NeurIPS 2024 D&B，T3）：化学 8 个、材料 13 个主问题。
  - DiscoveryWorld（NeurIPS 2024 D&B，T3）：唯一的 Chemistry 主题在推荐协议的训练 split 里。
- **MDGym**（ICLR 2027 submission + AI4Mat W）
  - 169 个 MD 任务。最好的 agent 在 easy 档只解出 21%，更难的档位不到 10%。
  - agent 会不实际运行就编造数值输出。
- **Autonomous Science Bench**（P，2026-10）
  - 6 个 DBTL campaign，其中 4 个是化学/材料（含 2 个催化）。
  - 最好成绩 72%（GPT-6 Astra / Codex），每个配置花费 $6.91-$190.22。
  - 只测 campaign 内的学习。
- **arXiv 2608.11224**（P，2026-07，venue 未核实）
  - fact + skill 形式的自进化记忆。
  - 在 MatTools-49 上，GPT-5.2 从 44.2% 升到 75.4%，GPT-5.4 从 66.7% 升到 88.4%。
  - 三轮重跑的是同一批题，没有留出集。
- **ChemAgent**（ICLR 2025 Poster，T3）
  - 唯一一篇 T3 级的化学自更新记忆论文。GPT-4-1106 平均 57.16，StructChem 为 47.66。
  - 用的是 SciBench 四本教材，每本 test 只有 34-107 题。没有迁移或遗忘指标。
- **2611.08522**（ACL ARR 2026 May submission，UR）
  - 在 PMO 上，不用 LLM 的检索-only 基线拿到 agent 分数的 84%（12.16 vs 14.44）。
  - 隐藏任务名后，agent 的 AUC 从 14.44 跌到 4.85。
- **通用随时间学习研究的结论**
  - CL-Bench：naive ICL 胜过专用记忆系统。
  - EvoMemBench：长上下文基线很强。
  - SkillsBench：curated skills 把成绩从 33.9% 提到 50.5%，自生成的 skill 替代不了它们。
  - 以上三个都是 NeurIPS 2026 E&D，T3。
  - AgentStream（ICLR 2027 submission，UR）：收益随模型能力变化，且不单调。
- **催化方向**
  - CatalystBench（ICLR 2026 Poster，T3）不是 agent bench。
  - AdsMind（P，2026-06）在 AA20 上已达 100%。
  - checker 查了 2025-2026 年的 T3 接收列表，没有找到任何催化 agent bench。

## 对 ChemHarness 的直接启示

**可当核心指标的 bench**
- RxnOptBench：用"不给先例的基线"和"给先例的 oracle"上下夹住检索带来的收益。
- ChemCost：检索很重，不需要 judge，可以分阶段诊断。
- MADE：不同化学体系可以直接当作迁移族。
- MolDesignBench：不可行子集可以测过度自信。
- CompMat-Bench：只报 WR/SR 条件。
- 公认锚点：ScienceAgentBench-Chem 和 SciCode 的化学子集，报 pass@k 并附 CI。
- 不要用的：
  - 已饱和：Retro\*-190（94.21%）、AA20（100%）、SciToolEval（94%）。
  - 不干净：MatTools-49，已被 2608.11224 用作记忆测试床。
  - 超出范围：MDArena，属于生物分子 MD。

**化学特有的算法切入点**
- 化学本体做检索键：用 RDKit 反应模板/官能团、pymatgen 空间群、计算方法/代码给任务定义关系，同时作为记忆检索键和迁移距离（G10）。
- "约束 → 工具配方"记忆：MolDesignBench 的瓶颈在理解隐式约束和识别不可行任务。
- 软件接口惯例记忆加结果异常自检：CompMat-Bench 的失败多是科学性的，输入准备最难（36.7-76.7%）。
- 负迁移守卫：例如 DFT+U 对氧化物有益、对金属有害；某些反应条件在不同底物类之间会反转（G12）。
- 成本感知的"何时检索"策略（G11）。
- 基于 MLIP 替代的催化流：吸附构型搜索覆盖多个吸附物/表面族，描述符筛选沿 ORR → NRR → CO2RR 推进（G5）。

**可借鉴的机制**
- 协议部件：
  - CL-Bench 的 gain 指标。
  - PATH-Bench 的 FWT/BWT/遗忘，以及 helpful/interfering 两类历史。
  - SEAGym 的冻结验证、ID/OOD 测试和 replay。
  - EvoAgentBench 的 528/267 划分。
  - Continual-ARC 的"冻结后测 seen/unseen"。
  - AgentStream 的三种流（Isolated / Sequential / Interleaved）。
- 环境与检查：
  - ChemWorld 的单定律 world fork。
  - ASB 的 learning gate。
  - DFT-Agent Bench 的 provenance gate。
  - TwinLab 的 closed-book 探针。
- 方法：
  - El Agente Forjador 的 forge-validate-reuse，以及把强 agent 建的工具集迁给弱 agent。
  - 2608.11224 可跨模型迁移的记忆。

**必须比较的 baseline**
- 无记忆。
- 全历史 naive ICL / 长上下文。
- ExpRAG / ReMem。
- 通用 skill library，包括 curated 版本。
- ACE / TF-GRPO / AHE 这类 harness 进化方法。
- 化学域记忆：ChemAgent、DrugSAGE 式、2608.11224 式。
- 几个 floor：检索-only、身份遮蔽、"缓存示例"。
- backbone 至少两个，强度不同。

**威胁与撞车**
- 直接撞车：
  - 2608.11224。
  - DrugSAGE（NeurIPS 2026，T3，属药物域，按范围只点名：留出任务上 0.935 vs 0.588）。
- 部分重叠：
  - SkillFoundry（COLM 2026）。
  - El Agente Forjador。
  - SciToolAgent-Evo（只有标题）。
  - SkillPuzzler（W，只有标题）。
  - MELD（ICLR 2027 submission，RSI，只在 ML 任务上评测）。
  - MolMem。
- 评测侧的并发工作：2026 年 9-11 月扎堆出现了 CompMat-Bench、TwinLab、DFT-Agent Bench、ASB、ChemWorld 和 Continual-ARC。
- 名字冲突：LabEngine-Chem 也自称 "ChemWorld"。

## 缺口

- **G1：没有可复用的化学随时间学习 bench**（checker 已收窄这一条）
  - 缺的是同时具备以下四点的 bench：按化学定义的 near/far 划分、顺序与种子控制、FWT/BWT/负迁移指标、泄漏审计。
  - 证据：16 个以上的原生流式 bench 全部不在化学域。
- **G4：交互环境只测单个 campaign 内的学习**
  - ASB、MADE、TwinLab、ChemWorld 都不测跨 campaign 迁移，例如从 OER 到 CO2RR。
- **G5：任何 venue 都没有催化 agent bench**
  - 最接近的只有 ASB 的 2 个 campaign 和 TwinLab 的 3 个 judge 评分任务。
- **G6：记忆混淆因素没有进入任何化学流式协议**
  - 包括：84% 的检索 floor、身份线索（2610.19906）、编造的 MD 输出、provenance 检查。
- **G10：没有 bench 标注任务之间的化学相关性**
  - 部分先例只有两个：2608.11224 的晶体族级泛化，NMRGym 的 scaffold split。
- **G11：没有 agentic 化学 bench 按成本给"是否检索、何时检索、检索什么"打分**
  - ChemRAG-Bench 是静态 RAG（+17.4%）。
  - 这一条只基于已收录的 bench，需要复搜再下结论。
- **G12：化学中没有用匹配的干扰经验做的负迁移测试**
  - ChemWorld 是唯一可用的底物，而且还没有 agent 结果。
- **G3/G7：饱和与成本**
  - 必须用困难条件和确定性 grader。
  - 流式评测的成本 = checkpoint 数 × seed 数 × 顺序数。

## 存疑与未核实

- **RxnOptBench 的最好成绩前后对不上**
  - TL;DR 写"随子集约 36.8-49.6%"。
  - 正文和 summary 写的是无先例子集 45-49%，最高 48.6%。
  - 49.6 和 36.8 在文中都找不到出处。
- **文件结构不完整**
  - TL;DR 从第 3 条开始编号，前面只有一条孤立的 2608.11224 条目；audit log 提到的"TL;DR 1 已重写"在本文件里看不到。
  - 缺口编号缺 G9。
  - summary 里有一句被截断："An ICLR 2027 submission ("Bridging Scientific Goals ..."，这篇工作的内容不明。
- **audit log 与目录不符**
  - audit log 说新增了一行 T3 化学 agent 方法论文（OSDA Agent、From What to Why、Retro-R1、RetrOrchestrator、Probe Before You Edit 等），目录里没有这一行。
  - ASB、LLM-SRBench、CURIE、Tartarus、SkillsBench、FrontierScience 也只出现在正文，没有目录行。
  - summary 写"Items: 114"，与本文件能数出的条目数对不上，可能是删 bio 行造成的。
- **只读了摘要**：DrugSAGE、ChemCost、ChemDiffAgent、MemoryBench、MedEvoEval、MELD、SkillFoundry、IR-Agent、NMRGym、LabEngine-Chem、Frontier-Eng。
- **只有标题或 venue**：SkillPuzzler、SciToolAgent-Evo、SupraBench、RxnMiner、MATRIX、ICML 2026 的两个多会话记忆 bench。rsi-bench 的主机无法解析。
- **二手数字**
  - DiscoveryWorld 的 ~20% vs ~70%。
  - DelveAgent 的 41.0%。
  - SGI-Bench 的 PassAll@5 36.6%。
  - FrontierScience 的 77%/25%。
  - TwinLab 中 31.7 对应哪个模型未核实。
- **venue 未核实**
  - MatTools、SGI-Bench、Evo-Memory、CLIN、El Agente Q、CheMatAgent、SciToolAgent。
  - Adsorb-Agent 的 Digital Discovery、MolMem 的 ACL 2026。
  - Retro\* 的 ICML 2020（凭记忆）。
  - StuLife（Anthology 页面未打开）。
- **其他未知或可能变化的信息**
  - CompMat-Bench 是否发布评分代码、评审后会不会改，都不知道。
  - MADE 的具体体系不明。
  - 完整性只有中等：WebSearch 预算已经耗尽，awesome-lab-agents 列表里的条目也没有打开。
- **范围问题**：MDArena 是生物分子 MD，TL;DR 仍把它列为化学/材料 bench，本摘要按范围不予采用。
