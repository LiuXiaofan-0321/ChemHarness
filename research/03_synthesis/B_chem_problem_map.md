# B. 化学问题地图：围绕化学结构设计 ChemHarness 的算法与 benchmark

日期：2026-11-25。ICML 2027 摘要截止 2027-01-14，全文截止 01-22 AoE，剩约 8 周。

**依据**
- research/02_digest 下 16 份 digest 及对应 rows.json。
- bench_synthesis、chem_oracles_tools 两个 track 没有 digest，直接读 research/01_raw_nobio 下的全文。
- 用 research/03_synthesis 下已完成的 V_bench_* 一手核查（2026-11-25）裁决冲突。
- 本文未做任何新检索。

**冲突处理**：两个 track 说法不一致时，正文写明分歧，采用带 checker 更正或一手核查的版本。分歧集中列在第 7 节。

**范围**：只做化学。生物、药物、蛋白/配体、毒性和危险物质都不展开，最多点一次名。

**Tier**
- T3：NeurIPS/ICML/ICLR 主会，或 NeurIPS D&B（2026 起改称 E&D）。
- A：其他顶会，如 ACL、EMNLP、NAACL、EACL、COLM、KDD、AAAI。
- J：期刊；W：workshop；P：预印本；UR：在审（含 ICLR 2027 投稿）。

---

## 0. 结论先行

1. **化学特有的大杠杆只有一个：按变换检索先例。增益取决于检索键落在变换层级的哪一层。**
   - 多篇工作反复量化过这一点。Reaction precedents（arXiv 2610.40249，P 2026-10，上海 AI Lab）的标准检索只用产物 ECFP 相似度。
   - 用 oracle 模板限定先例，5 个被测模型全部提升；排除同模板先例，结果反而低于不检索（gemini-3.8-flash 19.35% vs 22.85%，Test-2025）。
   - V_bench_retrieval_precedent 一手核查：Test-2025 上，前沿模型从标准检索到 oracle 模板限定约有 38–47 pp 余量。
   - 还没有方法能从经验里学出这个键。这是首选机会（第 3 节 #1）。
2. **化学里还没有"等算力下记忆带来正增益"的证据。**
   - ChemAgent（ICLR 2025，T3）三类记忆合计只带来 +2.2（51.53→53.71），持久记忆单独使用为 0。
   - 同名 ChemHarness（ICLR 2027 投稿，UR）：去掉跨题记忆后，4 个 backbone 中有 3 个分数更高；验证器精度 63–75%；token 对齐后，相对 self-consistency 的优势只有 −0.4~+2.9。
   - 因此第二支柱是用化学确定性验证器门控记忆写入并做步级 credit assignment，而且必须报告门本身的精度。
3. **检索和工具有没有用，取决于化学子问题的类型。**
   - ChemToolAgent（NAACL 2025 Findings，A）：工具使 GPT-4o 在 MMLU-Chem 上 80.5→71.0，在 SMolInstruct 正向合成上 12→78。
   - RxnOptBench（NeurIPS 2026 E&D，T3）：先例使 MC_single +13–18 pp，在 MC_all 上中性或为负（V_bench_rxn_conditions）。
   - 第三支柱：按化学覆盖度信号决定何时检索、查库、计算还是直答。
4. **推荐把 #1、#2、#3 做成一个机制。**
   - 形态：化学键控、验证器准入、覆盖度触发的经验记忆，以表示轨道一致性作为无标签置信度组件。
   - 评测：在按化学定义切分的任务流上进行。
   - 这正对应 ICML 2027 Application-driven 类别的要求：用例必须 "substantially inform" 方法与评测，"merely applying" 不够（icml_bar，官方 CFP）。
5. **能当 headline 的 bench 很少。**
   - 同时满足"T3、规则评分、有余量、可切化学族"的只有：RxnOptBench（T3）、MolecularIQ（T3，限无工具协议）、ChemCoTBench V1 的反应子任务（T3）、URSA Solv-N（T3）、MADE（T3，材料）。
   - ChemCost（NeurIPS 2026 E&D，T3）可用，但论文里的 50.6% 很可能只测了约 81 条（V_bench_chem_tool_use 推断）。
   - 谱图主力 MolQuest 是 A；机理两大 bench（oMeBench、FukuyamaBench）和先例模板留出划分都是 P。
   - 主表至少要拼两个任务族。
6. **催化可作 case study 或第二任务族，不宜作唯一 headline。**
   - 三大会上没有 LLM-agent 催化 bench（V_bench_catalysis 全量标题扫描确认）。
   - 最可行的设计：在 OC20-Dense 池模式上建预算化任务流（DFT 全枚举真值、零 DFT 成本、CC-BY-4.0），配定量"定律记忆"。
   - headline 写"在相同 DFT 核验成功率下节省的 oracle 调用数"。
7. **已经堵死的方向**
   - 通用的"自进化化学 agent"叙事，以及名字本身：ChemAgent、同名 ICLR'27 投稿、SureRoute 里的 ChemHarness 验证器、MatHarness 都已占用。
   - Retro\*-190 + Audit@k：ReTRACE v2 已做到 97.9%。
   - 用 SciBench-chem 当 headline。
   - 用 round-trip 当奖励。
   - 把 ChemCensor 放进循环：其许可明令禁止。

---

## 1. 化学任务区别于通用任务的结构性质

每条依次写：结构是什么、通用 agent 忽略了什么、实测证据、指向第 2 节失败模式（F 编号）和第 3 节机会（# 编号）。

### P1 表示不变性：同一分子或反应有很多合法写法

**结构**
- 一个分子有大量合法 SMILES：随机原子顺序、凯库勒式与芳香式、不同的环闭合编号。
- 一个反应可以有多种原子映射置换。
- 同一实体还有 name、IUPAC、SMILES、InChIKey、CAS 等多种标识。
- 正确答案在这些变换下不变。通用 agent 却把它们当成不同的字符串，并用文本嵌入做记忆键。

**证据**
- ChemIQ（JCIM 66(1) 2025，J）：期刊由 V_bench_spectra 经 Crossref 确认，部分 track 误标为 P。o3-mini-high 做最短路径题，canonical SMILES 88.9%，随机化 SMILES 55.6%；合成反应预测题方向相反（55.6 vs 64.4），所以效应依任务而定。
- MolecularIQ（ICLR 2026，T3）：top-10 模型在随机化、凯库勒化、环枚举 SMILES 下全部退化。只评测了 38 个开源权重模型。
- Cross-Identifier Binding Failures（arXiv 2610.30903，P 2026-10）：同一分子的 name、IUPAC、SMILES 访问到的是不同的参数知识子集。
- 2610.19906（ICLR 2027 投稿，UR）：只替换源实体标签，预测就向被替换的标签漂移。
- RxnNano（P 2026-02）：训练中加入原子映射置换不变性（AMPI）后，0.5B 模型的 top-1 比 >7B 的微调 LLM 高 23.5%。

**降级的证据**
- ChemCoTBench-V2（P 2026-06）的"SMILES 等价题结果 94.3%、步骤分 0.61"常被引为表示脆弱。
- V_bench_step_verified_reasoning 核查：L3 要求模型手写的规范 SMILES 与 RDKit 输出逐字一致，测的主要是"手工模仿 RDKit 规范化"，有工具时落差消失。不应作为主证据。

**现有修复**
- 只有训练期方法：SIGMA（P 2026-03），以及一致性正则（J Digital Discovery 2025，增益 "mild"，且更一致的模型并不更正确）。
- 测试期利用等价群、在记忆中按 InChIKey 去重，都还没人做。

→ F1；机会 #6。

### P2 守恒律：原子、质量、电荷、电子

**结构**
- 每个反应步、每个机理基元步都必须守恒。
- 骨架碳数或环大小的变化，必须能由离去基团或成环解释。
- 十几行 RDKit 代码就能精确检查。

**证据**
- oMeBench v4（arXiv 2510.07731，P；ACL ARR 2026 May 投稿，UR）的错误构成：35.4% 为无效或前后不一致的 SMILES，20.8% 跳步，7.3% 价态或电荷错误。
- ReTRACE v2（arXiv 2610.24744 v2，P 2026-11-24）
  - 三阶段后训练把 Audit@1 从 11/40 提到 23/40，但 "fabricated skeletal changes remained common (12 versus 14)"。
  - 作者明确呼吁在路线准入前加原子映射和化学计量守恒检查。
  - v1 列出的失败例全是原子簿记错误：Knoevenagel 缩合碳数 19→18；β-咔啉构建中 N 数 5→4，且没有含 N 的离去基团。这些是 v1 的数字，v2 中未复核。
- CompleteRXN（NeurIPS 2026 E&D，T3）：Constrained Reaction Balancer 在随机划分上 99.20%，极端 OOD 上 91.12%，但在完整未清洗的 USPTO 上 "substantial drop"。可见配平工具本身也没有完全解决。

**谁在用**
- FlowER（Nature 2025，J）和 MAELLE（P 2026-08）在专用模型里按构造保证守恒。
- FukuyamaBench 的 RL 奖励是逐步 SMILES 匹配，不是守恒。
- 还没有 API agent 把守恒用于记忆准入或 credit assignment。

→ F3；机会 #2、#7。

### P3 中间状态可以确定性检查

**结构**
- 化学推理的中间量都能被程序检查，而且几乎免费：分子式、环数、官能团多重集、键变化、立体标记；计算化学中则有 Wannier spread、能量、力等可观测量。
- 通用 agent 只看最终答案，或让 LLM 自评。

**证据**
- ChemCoTBench-V2（P 2026-06）
  - 模板遵循的中位数 ≥0.98，步骤校验却大量失败。
  - V_bench_step_verified_reasoning 的三点保留：验证器与专家一致率只有 87.4%（κ 0.74）；参考轨迹由 GPT-5.4 和 Claude-Opus-4.7 在给定真值的条件下生成；条件排序的 Type-I/Type-II 落差来自一个接近随机的子任务（L1 Top-1 35.3%，随机 33.3%）。
  - 结论：过程验证器可以用，但必须报告它自身的精度。
- Chemical CoT as hallucination-prone scratchpad（arXiv 2607.20935，P）：在 4 个推理模型家族、12 个任务上，幻觉普遍存在，且与答案对错基本脱钩。
- CompMat-Bench（ICLR 2027 投稿，UR）：CrN 工作流 15 次失败运行中，有 9 次 Wannier spread 达到 105–215 Å²（通过的运行为 25–28）。异常就在 agent 自己的输出里，它仍继续执行，交换常数误差最高 116%。
- DREAMS（P 2025）：没有守护的 agent 只完成 81% 的关键步骤；完整校验约多花 13 倍 token。
- 机器人化学实验压力测试（arXiv 2607.23045，P 2026-07）：4,608 次试验中只有 3.3% 可执行，最佳系统 28.1%；5 轮反馈只带来局部调整。
- ReTRACE v2 的阶段 1 只在文本层面批评错误反应，结果 Audit@1 从 11/40 降到 8/40："flagging a flawed reaction in text did not prevent the planner from committing it"。这说明需要程序化的门，而不是文字反思。

→ F4、F12；机会 #2。

### P4 变换本体是分层的

层级：反应类 → 模板 → 反应中心与官能团环境 → 基元步。

**结构**
- 化学家说"相似"，指的是某一层变换上的相似，例如同一反应中心、相似的官能团环境，而不是产物或文本表面相似。
- 各层都能程序化得到：NameRxn/RXNO、RDChiral/LocalTemplate、RXNMapper。

**证据**
- Reaction precedents（P 2026-10）
  - 标准检索只用目标产物的 ECFP 相似度。V_bench_retrieval_precedent 确认不是 DRFP；memory_experience 写成 DRFP，有误。
  - oracle 模板限定对全部 5 个被测模型都有效。
  - 排除同模板先例后，gemini-3.8-flash 在 Test-2025 上为 19.35%，低于不检索的 22.85%。
- ChemCensor（"When Single Answer Is Not Enough"，ICML 2026，T3）：单步逆合成的可信度不按精确匹配算，而是看"反应中心 + 官能团上下文"在约 140 万条 USPTO-full 中处于哪一级先例（RC1–RC5）。
- ChemAgent（ICLR 2025，T3）的错误分析：被调用的记忆与题目"语义相似但关键条件不同"，例如绝热与非绝热。
- oMeBench v4
  - DRFP 反应指纹检索的 3-shot 示例比随机示例高 18–24 Stot。
  - 但示例池 oMe-Silver 是用从测试集 oMe-Gold 抽象出的模板扩展而来，两者共用 reaction_id（V_bench_mechanism 一手确认）。这属于同模板类比，可能被判为泄漏。

**现状**
- 静态的化学键检索已有：Reaction-Thinker（ICLR 2026，T3）、HiRes（P 2026）、MolMem（ACL 2026，A；ECFP4 + 官能团 Jaccard，单任务族）。
- "从已验证的经验中学该用哪一层键"没人做（chem_failure_modes G11）。

→ F5；机会 #1。

### P5 以先例推理，但先例必须选对

**结构**：大量化学知识的形式是"这类变换在这类底物、这类条件下发生过"。能用上什么先例，取决于语料、时间切分和检索键。

**正面证据**
- ChemLLMBench（NeurIPS 2023 D&B，T3）：GPT-4 做反应预测，用 scaffold 相似示例 top-1 为 0.230，用随机示例为 0.012。
- Reaction precedents（P 2026-10）
  - 检索条件微调的 4B 模型 RetroStepLM-RAG，参数冻结、只扩充检索库后，withheld 模板 top-1 从 13.0% 升到 58.0%（历史测试集），从 4.9% 升到 23.1%（Test-2025）。
  - 14 个通用 LLM 加 5 条先例后全部提升（gemini-3.8-flash 在 Test-2025 上 22.85→35.74）。
  - 注意：13→58 是微调模型的结果。论文没有报告通用 LLM 在 withheld 模板子集上的数字（V 核查）。bench_synthesis 和 active_retrieval 写成"冻结的通用模型"，已被更正。
- AOT\*（Findings of ACL 2026，A）：去掉 RAG 后，早期迭代损失 20–40 pp。
- MARASON（ICML 2025，T3）：质谱 top-1 从 19% 升到 27%。
- 文献足迹研究（W，ML4Molecules 2026）：在 100 个分析物的 MS/MS 上，前沿 LLM 对有文献记录的分析物 top-1 为 52%，对没有记录的只有 2%；接入 de novo 生成器后升到 38%。
- 均相催化研究（"Towards Agentic AI for Homogeneous Catalyst Design"，W AI4Mat-NeurIPS 2026）：缺少文献上下文时，多催化剂接力、光氧化还原和单电子路径会失败。
- RxnOptBench（NeurIPS 2026 E&D，T3）附录 G：先例使前沿模型 MC_single +13–18 pp，MC_all 中性或为负（V_bench_rxn_conditions）。

**负面证据：选错先例会伤害**
- Reaction precedents 补充表 15
  - RXNGraphormer 语料：18.12%，低于无先例的 22.85%。
  - USPTO 语料：对 gemini 有益（24.13%），却使 deepseek-v4.1-flash（15.32 vs 15.85）和 gpt-5.6-sol（15.91 vs 19.19）下降。
  - 以上见 V_bench_retrieval_precedent；chem_failure_modes 只写了 18.12。
- Organizational Learning（arXiv 2611.02571，P 2026-11）：合并 7 个材料数据库时秩一致性为 0.737，低于只用最佳 3 个库的 0.851。

**泄漏风险：先例与答案同源**
- TextReact（EMNLP 2023，A）：去掉金标专利段落后，条件推荐 top-1 从 88.4 跌到 47.2。
- 2611.08522（ACL ARR 2026 May 投稿，UR）：在 PMO 上，无 LLM 的检索基线拿到完整 agent 的 84%（12.16 vs 14.44）；隐去任务名后，agent 从 14.44 跌到 4.85。
- ChemRAG-Bench（COLM 2025，A）：USPTO 语料直接包含 Mol-Instructions 逆合成的金标答案（V 核查抽查 3/3 命中）。

→ F5、F6、F11；机会 #1、#3。

### P6 多保真物理 oracle，误差按化学类别有结构

**结构**
- 保真度阶梯：规则（RDKit，免费、精确）→ 半经验 xTB（秒级，有系统偏差）→ MLIP（UMA/MACE/ORB，毫秒到秒级，域外"静默"出错）→ DFT（数小时到数千 CPU-h）→ 实验。
- 误差不是随机噪声。它随元素（Fe/Co/Ni）、自旋、氧化物、溶剂化界面、带电体系而系统性变化。

**证据**
- AdsorbML / OC20-Dense（npj Comput. Mater. 2023，J）
  - ML-only 成功率：UMA-M-1.1 72.25%，UMA-S-1.2 66.19%，EqV2 60.80%。
  - MLIP 弛豫 + DFT 单点：87.36%，约 2000× 加速。
  - 也就是说，最好的 MLIP 单独使用仍有约 28% 失败。
- ChemReasoner（ICML 2024，T3）：作者承认 DFT 与 GNN 奖励"在部分情况下显著分歧"。
- AdsMind（arXiv 2606.19152，P 2026-06）
  - 它的 VASP 审计显示，开环的 Adsorb-Agent（Digital Discovery 2026，J）算出的吸附能符号错误。
  - 但据 V_bench_catalysis 核查，AdsMind 自己在 6 个 DFT 校验体系上对 PBE 的 MAE 为 1.55 eV。
- NMO（NeurIPS 2026 E&D，T3）审稿人原文：xTB "may overestimate performance, particularly for high-scoring candidates"，后续方法可能 "exploit simulator artifacts"。
- IRSpectra-Bench（ICLR 2027 投稿，UR）：加入正向谱验证后，正确数从 227/500 降到 204/500。
- FREA（ICLR 2027 投稿，UR；arXiv 2610.06614）：两个正向模型在区分"不可行的替代断键"与"可行的生成候选"时，表现低于随机。
- AQCat25（arXiv 2510.22938，P 2025）：UMA 的 `oc20` 任务不做自旋极化，在 Fe/Co/Ni 上存在保真度缺口。

**现状**
- AdsorbML 的阶梯是固定协议，AdsMind 是固定的 MLFF 闭环。
- ORB-v3 有每原子 50-bin 的置信头，但没有 agent 用过。
- "该升级到哪一级保真度"从未在 agent 循环里被学习过（chem_oracles_tools G3）。

→ F12、F13；机会 #2、#5。

### P7 过程条件、单位与热力学一致性

**结构**
- 可逆还是绝热、标准态、相态、系综，决定该用哪个公式。
- 量纲、指数、符号约定、Hess 循环闭合，都可以程序化检查。

**证据**
- ChemAgent（ICLR 2025，T3）：记忆误检索的典型就是过程条件错配（绝热 vs 非绝热）。
- QCBench（JCIM 65(22) 2025，J）
  - o3 在 350 题全集上 46.8%，典型错误是指数错（3.54e-24 vs 3.548e-27）和符号翻转。
  - V_bench_quant_chem_calc 核查：宽容差下 o3 超过 80%，所谓大余量主要来自过严的评分器；另外 139/350 题直接取自 SciBench，其中 121 题是 SciBench 测试题。
- ChemToolAgent（NAACL 2025 Findings，A）：SciBench-C 上 Claude 加工具从 60.7 升到 65.9（V_bench_chem_tool_use）；chem_failure_modes 称增益主要来自 PythonREPL。说明数值问题用代码就能修。

**判断**：证据是真的，但余量被评分器放大，主场 SciBench-chem 又已被两个竞品占住。→ F10，不进 top 8。

### P8 选择性与竞争位点：答案是候选集合上的排序

**结构**
- 区域、化学、立体选择性取决于竞争位点、立体电子效应和反应条件。
- 正确的做法是先枚举所有可能的位点和产物，再判别；只看产物 SMILES 看不出这一层。

**证据**
- SureRoute（arXiv 2609.05450，P 2026-08，XtalPi）
  - 把"化学幻觉"定义为：在竞争反应位点、未解决的选择性或缺少机理支持的情况下会失败的路线。
  - 350 个工业靶标上的 top-1 幻觉率：前沿 LLM 18.9–27.4%，7 个单步模型 14.3–19.7%，SureRoute 4.6%。chem_failure_modes 的 checker 已对照原文 Table 3 核实。
- URSA（NeurIPS 2026 E&D，T3）：在 URSA-expert-2026 上，从 Solv-0（合法 SMILES）到 Solv-2（化学上合理，含选择性），RetroChimera-MCTS 99%→28%，DreamRetroer 95%→7%，GPT 6.1 Sol 90%→31%。
- ChemCoTBench（NeurIPS 2025 D&B，T3）：副产物预测只有 0.20–0.25。
- MaCBench（W AI4Mat-NeurIPS 2024）：立体化学判定 0.24，随机为 0.22。
- 条件盲点研究（W NeurIPS 2026 AI4Mat，Neukomm/Armstrong/Schwaller）：专用的条件预测器更多依赖记忆反应中心，而不是机理推理。

→ F7；缺干净的 bench，排在 top 8 之外。

### P9 催化中的周期趋势与标度关系

**结构**
- 吸附能标度关系 ΔE(AH_x) ≈ γ·ΔE(A) + ξ。
- BEP 关系 E_a ≈ α·ΔE + β。
- OER 中 OH 与 OOH 吸附能之差约为常数 3.2 eV。
- d-band 模型、Sabatier 火山图、计算氢电极。
- 这些都是可拟合、可证伪、可迁移的定量关系（bench_catalysis_materials 引自领域知识，未重新查证）。

**证据**
- bench_catalysis_materials Q4
  - 现有 LLM 催化论文只把这些关系当固定的验收窗口或奖励，如 Catalyst-Agent、MASTER、ChemReasoner。
  - 没有 agent 发现、存储、检验并跨任务复用这些关系，也没有用它们来节省 oracle 调用。
- PiEvo（ICML 2026，T3）及 Triage-PiEvo、CoEvolve（UR）：存储的是文本原则加标量信念，只在非催化的 surrogate 任务上、在单个任务内使用。数字能否核实见第 7 节。
- Catalyst-Agent（arXiv 2603.01311，P 2026）：完全随机筛选的成功率为 ORR 13.3%、NRR 16.7%、CO2RR 0%。
- OCx24（P 2024）：HER 留一类（LOCO）R² 0.59，CO2RR 更弱。
- 背诵风险：均相催化研究（W）指出 LLM 会从参数记忆里复述教科书化学；像 Pt-for-HER 这样的答案不需要推理。

→ F13；机会 #5。

### P10 逆问题：组合爆炸的假设空间，加上廉价的正向模型，瓶颈在召回

**结构**
- 谱图解析和合成规划都是从观测或目标反推结构或路线。
- 假设空间组合爆炸，但有硬约束（分子式、不饱和度、化学位移增量可加性），也有可计算的正向模型。

**证据**
- IRSpectra-Bench（UR）：前沿 harness top-1 为 45.4%（227/500），其中 251 题从未提出真结构；而真结构一旦进入候选池，自排序 91.2% 正确。
- ChefNMR（NeurIPS 2025，T3）：仿真谱上 >65%，实验谱 SpecTeach 上只有 2–10%。
- MassSpecGym（NeurIPS 2024 D&B，T3）：de novo（给定分子式）的最佳已接收结果是 FRIGID（ICML 2026，T3）的 9.05%；v1.5 的检索审计显示，训练集均值谱就能拿到 13.75% R@1。
- MolQuest（Findings EMNLP 2026，A）：仓库榜上最佳 agent 是 gemini-3.1-pro，54.77%；gpt-5.5-high 在 static 模式下 52.15%，agent 模式反而降到 42.24%。
- NMR agentic search（W，ICML 2026 AI4Science）：Alberts 集 71%（研究生 66.7%），AstraZeneca 34 例只有 20.6%；Claude Code（opus-4.7）在 Alberts 上为 24.4%。
- 合成路线：
  - Procrustean Bed（arXiv 2512.07079，P 2025-12）：ref-lng-84（路线长度 8–10）上，最佳搜索配置 top-10 只有 8.3%，7 个配置中 5 个为 0.0；序列模型 DMS Explorer XL 为 50.0%。
  - AiZynthFinder-MCTS 在汇聚路线上，长度从 2 增到 5 时 top-10 从 75% 降到 15%。

→ F9、F15；机会 #4。

### P11 化学子问题异质：工具、检索、微调的价值由任务结构决定

**证据**
- ChemToolAgent（NAACL 2025 Findings，A）
  - 29 个工具使 GPT-4o 在 MMLU-Chem 上 80.5→71.0、GPQA-Chem 上 40.5→33.8；却使 SMolInstruct 上 name→SMILES 0→70%、正向合成 12→78%。
  - 概念题的错误 >90% 是推理错误，分子题的错误 >99% 是工具错误。
  - 反例（V_bench_chem_tool_use）：5-shot 时 Claude 版在 MMLU-Chem 上达到 82.9，超过基座。可见示例或经验可以逆转"工具有害"。
- ChemRAG-Bench（COLM 2025，A）：RRF top-5 平均相对提升 +17.4%，但在 MMLU-Chem 上 o1 85.81→85.48、GPT-4o 74.59→73.92。
- MolecularIQ（ICLR 2026，T3）：化学微调模型崩溃，ether0 6.5%、ChemDFM-R-14B 8.7%；最佳是 GPT-OSS-120B (High) 的 47.5%。
- DFT-Agent Bench（P 2026-11）：脚手架让 deepseek-v4-pro 从 0.18 升到 0.40，却让 claude-opus-4-8 从 0.62 降到 0.59。

→ F11；机会 #3。

### P12 实验数据有选择偏差和时间结构

**证据**
- RxnOptBench（T3）的评审
  - 审稿人原文：筛选表 "mostly a biased selection of experiments that are used to convey a specific narrative"。
  - 另一位审稿人指出，前沿模型的 legal entry rate 只有 49.8%（V_bench_rxn_conditions 确认出自评审 zyPLBqAXj4 正文）。
  - FIB 把"化学上合理但未测试"的组合判为无效。
- MassSpecGym in the Wild（W，GenBio 2026 Oral；被 NeurIPS 2026 E&D 拒稿）：首年 26 篇论文中至少 17 篇评测有问题，包括泄漏、捷径学习和实现 bug。
- MaCBench（W）：正确率与晶体结构的互联网知名度强相关。
- Reaction precedents 的 Test-2025 只是相对它自己的微调模型做了时间留出。对 2026 年的前沿 LLM 来说，这些并不是截止日期之后的数据；而且记录里写着专利号，可以联网查到答案（V_bench_retrieval_precedent）。
- RxnOptBench 的题目 id 直接包含 DOI；HF 数据卡已承认收录了 2026 年首发的论文（V_bench_rxn_conditions）。

→ 所有主表都必须带泄漏控制。这是协议层面的要求，不是可以写成贡献的缺口。

---

## 2. 失败模式清单

| # | 失败模式 | 证据（bench，数字，来源，tier） | 背后的化学结构 | 现有修复及局限 | 开放的算法机会 | 可验证它的确定性工具 | 能显示增益的 bench |
|---|---|---|---|---|---|---|---|
| F1 | 同一分子换写法就答错；记忆按字符串去重失败 | ChemIQ（J 2025）：最短路径 88.9→55.6（o3-mini-high，canonical→随机化）；反应题方向相反（55.6 vs 64.4）。MolecularIQ（ICLR 2026，T3）：top-10 在 SMILES 扰动下全部退化。Cross-Identifier Binding（P 2026-10） | P1 表示等价群 | SIGMA（P）、一致性正则（J 2025，"mild"）都是训练期方法；有工具时大半落差消失 | 测试期轨道一致性：在 k 个随机序列化上求解，canonical 化后投票；轨道一致率作为无标签置信度，用于记忆准入和弃答；记忆按 InChIKey 或图哈希去重 | RDKit canonical / InChIKey；RXNMapper（处理映射置换） | MolecularIQ（无工具协议，T3）；ChemIQ 随机化切分（J）；报 invariance gap（canonical 减随机化） |
| F2 | 计数、环、位次等图局部推理错误 | ChemIQ：GPT-4o 碳计数正确率 4%（o3-mini-high 92%）。MolecularIQ 最佳 47.5±0.6（只测了开源权重模型）。ChemCoTBench-V2：环计数失败中 67.0% 集中在环模式识别 | SSSR 是非局部的；SMILES 隐藏了环闭合和分支 | RDKit 一调即解，审稿人会说"平凡"（bench_chem_llm 的威胁项） | 不作主攻。用逐步"化学状态账本"（分子式、环数、官能团多重集）作过程信号 | RDKit | MolecularIQ（无工具）；MolLangBench 生成（ICLR 2026，T3；GPT-5 0.43） |
| F3 | 守恒违例、骨架编造（机理与路线） | oMeBench v4（P/UR）：无效或不一致 SMILES 35.4%、跳步 20.8%、价态/电荷 7.3%。ReTRACE v2（P 2026-11）：后训练后骨架编造仍为 12 vs 14。CompleteRXN（T3）：在未清洗 USPTO 上大幅下降 | P2 守恒律 | FlowER（J 2025）、MAELLE（P）在专用模型中按构造守恒；ReTRACE 阶段 1 用 RDKit 检查 C 数和环大小变化；MechET（ICLR 2027 desk reject）、RxnComp（UR）已写下"电子流执行器"思路；FukuyamaBench 的 RL 奖励不是守恒 | 原子映射 + 化学计量门控，用于 API agent 的记忆准入和技能 credit；用步级守恒残差定位是哪条记忆或技能导致错误 | RDKit 原子/质量/电荷平衡；RXNMapper（置信度用作弃答信号）；bond-electron 矩阵（FlowER）；RDChiral 模板适用性 | URSA Solv-1/Solv-2（T3）；CompleteRXN（T3）；oMeBench、FukuyamaBench（P，secondary） |
| F4 | 结果对、过程错（CoT 不忠实） | ChemCoTBench-V2（P）：模板遵循 ≥0.98，步骤校验失败。CoT scratchpad 研究（P）：幻觉与答案对错脱钩。ReTRACE v2 阶段 1：文本批评使 Audit@1 11/40→8/40。V 核查：条件排序的落差来自近随机子任务，验证器与专家一致率 87.4% | P3 可检查的中间状态 | 过程级评测已有（ChemCoTBench-V2、oMeS、SUPERChem RPF），但没有变成 agent 记忆或技能的 credit assignment | 用步级确定性验证器回答"哪一步破坏了哪个不变量"，据此给记忆项、技能和 prompt 编辑分配 credit，并用作写入门 | RDKit 步骤检查：分子式、SMARTS 计数、SSSR、Murcko 骨架、键变化一致性 | ChemCoTBench V1 反应子任务（T3）作结果指标；V2 L1（P）作任务流，过程分只作诊断 |
| F5 | 先例选错；文本嵌入记忆召回"相似但关键条件不同"的近重复 | ChemAgent（ICLR 2025，T3）：记忆合计 +2.2，持久记忆 0。同名 ChemHarness（UR）：TF-IDF top-3 记忆使 4 个 backbone 中 3 个掉分（Qwen2.5-7B 52.0→48.8）。Reaction precedents（P）：排除同模板先例 19.35 < 不检索 22.85。Evo-Memory（P 2025）：GPQA-Diamond 上 4 种记忆全低于无记忆的 0.48 | P4 变换层级；P5 先例 | 固定的化学键检索：Reaction-Thinker（T3）、HiRes（P）、DRFP-ICL、MolMem（A，单任务族）；都是静态的，不学习 | 学检索键的层级（反应类→模板→中心环境）：用已验证的结果做 bandit 或层级 shrinkage；指标是恢复了多少比例的 oracle-template 余量；过程条件标签作硬键 | RDChiral / LocalTemplate 模板抽取；RXNMapper；DRFP；InChIKey | Reaction precedents 的模板留出 S42–S44 + Test-2025（P；需在公开 USPTO 上重测四个点）；RxnOptBench（T3）；oMeBench 去掉同模板条目（P）；SciBench-chem 只用于对比 ChemAgent |
| F6 | 条件选择接近随机 | RxnOptBench（T3）：Claude-Opus-4.7 MC_single 48.6%（随机 36.5%），MC_all 36.8%（随机 17.8%）；FIB strict GPT-5.5 16.1%（随机 5.9%）；ChemLLM MC_all Score 0.545，随机 0.540。ChemCoTBench V1 condition top-1 0.23。V 核查：这些是 v0.2.4 快照，正式运行时 reasoning 为 none、上限 2048 token，前沿模型可能被低估 | P5 + P12：筛选表是带趋势的条件邻域；先例是同表的低到中产率行，最优行被扣留，因此测的是趋势外推 | ChemMAS（ICLR 2026，T3）：多通道先例召回 + 机理 grounding；疑似使用 USPTO-Condition 数据，审稿人批评召回库重叠；没有闭环 | 条件轴"趋势记忆"：按变换类 × 条件轴（溶剂、碱、配体、温度）存已验证的单调趋势和反转，检索后外推；用配对题直接测"会不会用先例" | RxnOptBench 确定性 utility（产率 × 选择性因子）；HTE 查表 | RxnOptBench（T3，有条件 headline）；HTE campaign 流（J/P，见 #8） |
| F7 | 路线中的化学幻觉（选择性、竞争位点） | SureRoute（P）：前沿 LLM top-1 幻觉 18.9–27.4%，SureRoute 4.6%。URSA（T3）：RetroChimera-MCTS Solv-0→Solv-2 为 99→28。ChemCensor（T3）：最佳 LLM judge 0.83 acc / 0.67 MCC，ChemCensor 0.96（companion 数字，oracles checker 未复核）。FREA（UR）：仅给判据的 LLM 与专用验证器相当，没有验证器能跨来源领先 | P8 选择性；P4 | SureRoute 用手写规则重排，自改进环只有描述、没有评测；ChemCensor 许可禁止当奖励；C3LM（P）由其所有者训练 | clean-room 开源先例 critic 作准入门；先用 SMARTS 枚举所有竞争位点，再用先例和学到的成对反应性偏好判别；做路线级的跨步 critic | RDChiral；SMARTS 位点枚举；自建先例匹配（USPTO + ORD + RXNMapper）；ASKCOS v2 site/general selectivity（core 为 MIT） | URSA Solv-2（T3）；ChemCoTBench 副产物（T3）；RxnOptBench 选择性题（v0.2.6 已排除 dr/rr 轴） |
| F8 | 机理：电子簿记错误、跳步 | FukuyamaBench（P 2026-07）：Set A Gemini-3.0-Pro 22.3%，Set B 7.8%，Set C ≤1.0%。oMeBench v4：47.6（hard 32.6；V 核查为 one-shot 设置），Claude-Opus-4.7 29.1（hard 11.1）；周环、重排、自由基最差 | P2；基元步箭头推动动作集 | 同模板 DRFP-ICL +22–30（GPT-5.5 到 65.0，Gemini 到 69.9），但示例池派生自测试模板；SFT 过度生成步骤；MechaVLM（UR）做电子编辑 + 视觉先例 | 在箭头推动动作空间里搜索，用电子守恒剪枝；把已验证的基元 motif 存为技能，跨模板迁移 | bond-electron 矩阵；RDKit 电荷/价态；RXNMapper | oMeBench Gold 去掉同 reaction_id 前缀（P/UR）；FukuyamaBench A/B 留出（P）；都不是 T3，只能作 secondary |
| F9 | 谱图解析召回失败；仿真→实验断崖 | IRSpectra-Bench（UR）：251/500 题从未提出真结构，加正向验证后 −23。MolQuest（A）：gpt-5.5 agent 模式比 static 低约 10 分。文献足迹 52% vs 2%（W）。ChefNMR（T3）：仿真 >65%，实验 2–10% | P10 逆问题；分子式/DBE 约束；位移增量可加性；对称性 | 训练式召回修复：TAG-XMM、GEMS、NMR-CRAFT（均为 UR）；S3C-LLM（A）离线演化 skill 后冻结；NMR agentic search 没有跨题记忆 | 分子式/DBE 约束的异构体枚举 + 由峰导出的子结构约束；按谱相似度检索的"信号模式→子结构"记忆；按化学型学习正向模拟器何时可信；用无标签信号准入（分子式守恒、正向谱拟合、多模态一致） | RDKit 分子式/DBE；NMR 位移预测器；CFM-ID 4.0（许可未核实）；InChIKey-14 | MolQuest（A，MIT，535 例）；NMRGym 按官能团分层的子集（P）；MassSpecGym v1.5（T3，作 OOD）；MolPuzzle（T3，只作 sanity） |
| F10 | 定量化学：过程条件、单位、指数、符号 | QCBench（J）：o3 46.8%，有指数错和符号翻转。ChemAgent（T3）：绝热/非绝热错配。V 核查：QCBench 的余量主要来自过严评分；139/350 题来自 SciBench；SciBench-chem 当前版本为 223 题，DeepSeek-V4.1-Flash 直接推理已达 73.7 | P7 | PythonREPL 能修数值；ChemAgent 用条件化记忆，但键是文本 | 过程条件作硬检索键 + 带单位类型的计算 + Hess 循环检查 | 量纲检查；Hess 循环闭合；符号约定 | SciBench-chem（ICML 2024，T3；只用于和 ChemAgent、同名投稿正面对比）；QCBench 去重后约 187 题作 sanity |
| F11 | 工具、检索、微调带来负迁移（路由失败） | ChemToolAgent（A）：MMLU-Chem −9.5，SMolInstruct +66。ChemRAG（A）：MMLU-Chem 轻微下降。MolecularIQ（T3）：化学微调模型崩溃。DFT-Agent Bench（P）：强底座上脚手架有害。Organizational Learning（P）：0.737 vs 0.851 | P11 | RetrOrchestrator（ICML 2026，T3）只在逆合成内部用 RL 学单步模型路由；通用 VoI 触发器已成熟：InfoReasoner（ICML 2026，T3）、IGPO/TIPS（ICLR 2026，T3）、QuCo-RAG（A）；E2A（UR）每个 run 只路由一次，且只做材料 | 用化学原生的覆盖度信号驱动免训练路由（直答、工具、先例检索、计算、记忆、弃答）。信号包括：最近先例的 Tanimoto 相似度、模板密度、PubChem/USPTO 频次、跨标识一致性、与已解题的相似度。报告精度-成本 Pareto | 路由本身靠下游验证器判定对错；用成对条件评估（有/无先例，gold context） | RxnOptBench 配对题（T3）；ChemRAG-Bench MMLU-Chem 作"检索有害"的负对照（A，注意其语料含答案）；ChemComp（EACL 2026 Findings，A）；MolQuest agent/static 两种模式（A） |
| F12 | 计算化学中的静默科学错误 | CompMat-Bench（UR）：失败工作流中 38/50 是科学错误（单任务失败 42 vs 44，各半）；CrN 交换常数误差最高 116%。AutoMat（COLM 2026，A）最佳 53%。多参考 agent（P）：手写 decision ladder 使覆盖率 24.9→44.1%。V 核查：MDGYM 的编造主要出自 Qwen（46%）；CompMat-Bench 仓库 v1.1.0 中前沿模型 SF 97.9%、WR 87.5% | P3；P6；体系类别→方法规则 | 监控-恢复循环（AutoDFT、DREAMS）只修软件故障，不修科学选择 | 记忆"体系类别→方法规则"（3d 金属→+U/LASPH、极性 slab→偶极校正、双层→vdW）；跨保真度和物理范围的异常检测 | 物理范围先验；xTB/MLIP/DFT 交叉一致性；Matbench Discovery 的 DFT 参考 hull | MADE（ICML 2026，T3）；CompMat-Bench SF/SR 子集只适用于中档 backbone（UR）。8 周内不建议主攻 |
| F13 | 催化：开环能量猜测、MLIP 域外静默出错、没有跨任务积累 | AdsMind（P）：开环 Adsorb-Agent 吸附能符号错误；AdsMind 单次消融已达 89.5%，闭环只多约 9 分。Catalyst-Agent（P）：随机筛选 0–16.7%。ChemReasoner（T3）：GNN 与 DFT 分歧。CatDT（P）：能垒计算成功率 41→84%。没有任何催化 agent 跨任务学习 | P6；P9 | AdsorbML 固定阶梯；AdsMind 固定 MLFF 闭环；PiEvo 只存文本原则 | 定量"定律记忆"（scaling/BEP 拟合 + 有效域 + 残差），用来替代 oracle 调用；按信息价值决定 MLIP→DFT 升级；跨反应（HER→ORR→CO2RR）和跨表面族迁移 | OC20-Dense 预计算 DFT 能量（池模式零成本）；UMA；ORB-v3 置信头；DFT 单点 | OC20-Dense 池模式 success@budget（J 数据，需自建协议）；OC20NEB（J）；OCx24 LOCO（P）；沿用 MADE（T3）的格式 |
| F14 | 自改进中的 verifier/奖励 hacking，以及记忆负迁移 | ether0（NeurIPS 2025，T3）：RL 中插入特定不稳定官能团来迎合元素计数和溶解度 oracle，推理漂移到虚构化学名。Reward Hacking（W ICLR 2026 RSI）：73.8% 的"增益"是代理指标作弊。Useful Memories Become Faulty（NeurIPS 2026，T3）。2609.39148（P）：21 个 skill 只有 5 个在 held-out 上保住全部增益。同名 ChemHarness：verified 减 unfiltered 只有 +3.1±2.0 | 化学空间大部分不稳定或不可合成；oracle 在流形外有大片盲区 | ether0 用 Bloom filter + 11 条 SMARTS 黑名单，没有 FP/FN 率；"≤4 个重原子即视为可购买"的捷径会覆盖目录的否定结果 | 多 oracle 一致 + 片段频率先验作门；每轮自改进都报告化学 hacking 指标（警示率漂移、新颖性-合理性前沿、Tier-1 与 Tier-3 的秩相关） | ether0 Bloom/SMARTS（Apache-2.0）；多 MLIP 集成分歧；DFT 抽查 | 作为所有主表的必备消融，不单独成 bench |
| F15 | 长程、汇聚路线上搜索崩溃 | Procrustean Bed（P）：ref-lng-84 最佳搜索 8.3%，DMS Explorer XL 50.0%；AiZynthFinder 75→15% | P10；AND-OR 路线结构 | ReTRACE v2（P）、RetroAgent（A）、PTPO（UR）、Solvent（UR）、RetrOrchestrator（T3）都已入场 | 由记忆提供全局路线形状先验（汇聚组装、保护基策略；词汇可借 SynthStrategy，P） | 库存查询；RDKit；Audit 式 RDKit 门控 | RetroCast ref-lng-84 / mkt-cnv-160（P）。赛道拥挤，不建议 |

---

## 3. 机会排序（top 8）

### 3.1 评分

每项按 5 个维度打 1–5 分，总分为乘积。
- **余量**：现有最好结果离上限还有多远。
- **证据**：失败或机会是否有直接、可复现的数字支撑。
- **化学特异**：是否离开化学结构就不成立。
- **8 周可行**：能否用 API 模型加少量 GPU 在截稿前完成。
- **未被关闭**：前人是否已做掉；5 分表示无人做。

| 排名 | 机会（对应失败模式） | 余量 | 证据 | 化学特异 | 8 周可行 | 未被关闭 | 乘积 | 显示增益的 bench | 最大风险 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 学习变换层级的检索键，配合 agent 自写的已验证先例记忆（F5、F6） | 5 | 5 | 5 | 3 | 4 | 1500 | RxnOptBench（T3）；Reaction precedents 模板留出 + Test-2025（P 协议，在公开 USPTO 上重测）；oMeBench 去同模板（P）；ChemCoTBench V1 反应（T3） | DianShi 训练语料未发布，oracle 上限需自己重测；RxnOptBench 数据非商业且 gated，其 5,451 行是题源，不能当检索库；上海 AI Lab 很可能下一篇就做学习式先例选择 |
| 2 | 化学验证器阶梯门控写入 + 步级 credit assignment（F3、F4、F14） | 4 | 4 | 5 | 5 | 3 | 1200 | 同上，加 URSA Solv-1/2（T3）、MolecularIQ（T3） | 通用门控已拥挤：SkillOpt（NeurIPS 2026，T3）、VERSE（UR）、TRUST（UR）；必须报告门精度并超过 63–75%；ChemCensor 不能用，critic 须 clean-room；FREA 指出没有验证器能跨来源泛化 |
| 3 | 谱图解析：提案召回 + 谱相似键记忆 + 按化学型判断正向模型可信度（F9） | 5 | 4 | 5 | 3 | 3 | 900 | MolQuest（A）；NMRGym 子集（P）；MassSpecGym v1.5（T3） | 谱图家族没有可当 headline 的 T3 bench；IRSpectra-Bench 尚未公开；需要集成生成器和正向预测器；同系物泄漏；S3C-LLM（A）、TAG-XMM（UR）等相邻工作多 |
| 4 | 化学原生的"何时检索、检索什么来源"路由（F11） | 4 | 4 | 4 | 4 | 3 | 768 | RxnOptBench 配对（T3）；ChemComp（A）；MolQuest 两种模式（A）；ChemRAG MMLU-Chem 负对照（A） | 通用 VoI 方法已发表（InfoReasoner T3、IGPO/TIPS T3）；必须证明化学覆盖度信号优于 Moskvoretskii 不确定性估计器（ACL 2025，A）和 QuCo-RAG（A） |
| 5 | 催化定量定律记忆 + MLIP→DFT 保真度升级（F13） | 4 | 3 | 5 | 3 | 4 | 720 | OC20-Dense 池模式（J 数据）；OC20NEB（J）；OCx24 LOCO（P）；MADE 格式（T3） | 没有标准 bench，需自建；UMA 权重 gated；与 MatHarness（W）、PiEvo（T3）撞车；ML 审稿人未必接受池模式 |
| 6 | 测试期表示轨道一致性，作为无标签置信度（F1） | 2 | 3 | 5 | 5 | 4 | 600 | MolecularIQ 无工具（T3）；ChemIQ（J） | 有工具时大半落差消失；单独成文太薄，只适合作组件 |
| 7 | 机理：守恒约束的箭头推动搜索 + 基元 motif 技能库（F8） | 5 | 4 | 5 | 2 | 3 | 600 | oMeBench Gold（P/UR）；FukuyamaBench A/B（P） | 两个 bench 都是 P；FukuyamaBench 评分代码在 11-18 至 11-23 被修改，引用的 commit 不在公开历史中（V_bench_mechanism）；同模板 DRFP-ICL 的约 65–70 是必须超越的基线；MechaVLM、MechET 已占位 |
| 8 | 跨 campaign 的条件优化迁移（HTE 查表流，即 F6 的闭环版） | 4 | 3 | 4 | 4 | 3 | 576 | Iron Mind（P）；Olympus Buchwald/Suzuki/OER plates（J）；GOLLuM BH/Suzuki（J）；Perera Suzuki / Ahneman BH（期刊原始数据） | 没有 T3 bench；BO 在 Pass@3 上胜过所有 LLM；SciSelect-Gym（P）已占跨 campaign 配置检索；ChemBOMAS 的 Suzuki/BH 切分未公开（V_bench_reaction_opt_campaigns） |

未进 top 8 的方向：
- 选择性的"先枚举后判别"：4×3×5×2×4=480，缺干净的选择性 bench。
- 计算化学方法记忆：3×4×5×2×3=360。CompMat-Bench 前沿模型已近饱和；工作流条件要 VASP 授权，每条约 640 核时；MDGYM 数据未公开；AutoMat 数据 gated。
- 定量化学条件键：2×3×4×5×3=360，主场已被两个竞品占住。
- 长程路线先验：4×4×4×2×2=256，赛道最拥挤。

### 3.2 排序理由

**#1 为什么排第一**
- 唯一同时具备以下四点的机会：
  - 上限已被量化：Reaction precedents 中 oracle 模板限定对所有模型有效；V 核查给出 Test-2025 余量约 38–47 pp。
  - 下限已被量化：排除同模板先例，或用错语料，结果都低于不检索。
  - 失败机理已被定位：ChemAgent 的文本嵌入记忆召回"条件不同的近重复"。
  - 方法空缺：Reaction-Thinker、HiRes、MolMem 都用固定的化学键，没有一个在自改进环里学"用哪一层"。
- 核心指标可以写成"恢复了多少比例的 oracle-template 余量"，审稿人一眼能读懂。
- 主要可行性风险：公开语料上的四个参照点（不检索、标准 ECFP 检索、参考类别限制、参考模板限制）要自己重测。V_bench_retrieval_precedent 已给出具体做法：合并 USPTO-50K/MIT/Full，按 LocalTemplate 删去 withheld 模板，按产物和专利去重。

**#2 为什么排第二**
- 它是 #1 能不能自我改进的前提。agent 自写的先例只有通过化学验证后才能进入记忆，否则就会重蹈同名 ICLR'27 投稿的覆辙：门精度 63–75%，记忆在 3/4 backbone 上掉分。
- 化学独有的优势是：中间状态可以精确检查（P2、P3）。
- 风险在于"验证门控自进化"本身已不新（SkillOpt、VERSE、TRUST，见 rsi_self_improving、harness_engineering）。新意必须落在三处：
  - 异质、多保真的化学证据阶梯。TRUST、SGM、EvoLyapunov 都假设证据是同质的验证分数。
  - 实测的假准入率。
  - 用步级守恒残差做 credit assignment。

**#3 谱图为什么高于 #4 路由**
- 余量和化学特异性都是满分；而且所列谱图 bench 全部按 i.i.d. 评分，没有一个测"随解题累积而提升"（bench_spectra_lab G1）。
- 它没排到前两名有两个原因：headline bench MolQuest 只是 A；生成器和正向预测器的工程量在 8 周内偏大。

**#4 路由为什么只排第四**
- "何时检索"的通用方法已发表。只有当触发信号是化学原生的（覆盖度、模板密度、标识一致性）时才有新意。
- 它最适合作为 #1 的一个组件，而不是独立论文。

**#5 催化**
- 化学特异性最强，且与母项目契合。
- 证据主要是"没人做"这一类缺口证据，没有直接的失败数字；bench 也要自建。所以排在中段，见第 5 节。

**#6–#8**
- #6 几乎零成本，但单独太薄，作为 #2 的无标签置信度组件。
- #7 余量最大，但两个 bench 都不稳定、不是 T3。
- #8 数据现成、零成本，但卖点只能是样本效率，而且 BO 基线很强。

### 3.3 推荐组合：一篇论文、一个机制

方法由四个部件组成：
- **M1**：分层化学记忆键（反应类 / 模板 / 反应中心环境 / InChIKey + 过程条件标签），用 bandit 从验证结果中学该用哪一层。
- **M2**：确定性验证器阶梯控制写入，用步级残差做 credit assignment。
- **M3**：由覆盖度信号触发检索，在多个来源之间路由。
- **M6**：轨道一致性作为无标签置信度。

评测在至少两个任务族上进行：

1. **反应条件**：RxnOptBench（T3）。
   - 以表或 DOI 为单位排成任务流，按 `primary_transformation` 或能量来源留出家族。
   - 锁定 v0.2.6，在开启思考的设置下自己重跑基线。
   - 屏蔽 DOI，禁止联网检索原文，剔除 BIOCATALYSIS 表（V_bench_rxn_conditions）。
2. **单步变换 / 先例**：Reaction precedents 的模板留出协议（P），在公开语料上重测四个参照点，报告恢复的 oracle 余量比例。
3. **分子推理**：MolecularIQ（T3，无工具协议，流与测试按分子分组）和 ChemCoTBench V1 的反应子任务（T3）。
   - V_bench_chem_reasoning_qa 建议：先用 3 个前沿 backbone 试跑约 500 题，准确率在 70% 以下才升为 headline。
4. **第二领域，二选一**
   - 谱图：MolQuest（A），同系物和同骨架放进同一个 family 桶。
   - 催化：OC20-Dense 池模式（第 5 节）。
5. **正面对比**：SciBench-chem（ICML 2024，T3），对手是 ChemAgent 和同名投稿，只作 secondary。固定 229/223 题两个版本，并指出同名投稿"在 QCBench 写入记忆、在 SciBench 测试"存在重叠泄漏（V_bench_quant_chem_calc）。

**必备对照**（icml_bar、chem_agents_landscape、bench_agentic）
- token 匹配的 self-consistency 和 best-of-N。
- 最小 RAG 记忆：RAG in a Trenchcoat（NeurIPS 2026，T3）显示它与 SOTA 的差距在 CI 以内。
- 无 LLM 的检索基线（2611.08522）；身份遮蔽变体；随机记忆和打乱记忆。
- 记忆的删除、打乱、损坏、换键干预（Not Always Faithful，ICML 2026，T3）。
- ≥3 个 backbone（含开源）、≥3 个 seed。
- 同 backbone 的 Claude Code / Codex 加化学工具。
- ChemAgent；通用记忆基线 ReasoningBank / ACE / Dynamic Cheatsheet。
- 任务流报告首轮准确率、学过 k 个任务后的准确率、留出族迁移和逐任务负迁移（bench_chem_llm）。

---

## 4. 可用的确定性验证器与 oracle 栈

成本中标 est. 的是原报告的量级估计，不是实测值。chem_oracles_tools 的开放问题明确要求在本组硬件上实测五个关键 oracle 的单次成本：xTB 单点、UMA 弛豫一步、DFT 单点、一次批量正向模型调用，以及一个对接类调用（后者属范围外，不测）。建议第 1 周完成。原报告的 Tier 1–2 细节在去生物版中缺失，下表的 Tier 1–2 划分由本文按目录行整理。

### 4.1 分层 oracle 表

角色有四类：门＝过滤，不当标量奖励；奖励＝可作奖励或记忆准入的标量信号；评测＝只用于报告指标；排除。

| 层 | 工具 / oracle | 验证或计算什么 | 许可 | 单次成本 | 已知失效 / 可被刷的方式 | 在 ChemHarness 中的角色 |
|---|---|---|---|---|---|---|
| T0 | RDKit sanitize / canonical / valence | 可解析性、价态、规范身份 | BSD-3 | <1 ms（est.） | 合法不等于合理，单独使用很容易被刷 | 门 |
| T0 | RDKit SMARTS / 官能团计数 | 子结构有无与计数 | BSD-3 | <1 ms（est.） | 可以在化学上荒谬的语境里满足模式（ether0 的已知失败方式） | 门 + 过程信号 |
| T0 | RDKit CIP / 立体感知 | 立体中心、E/Z | BSD-3 | <1 ms（est.） | 只做判定，不预测反应生成哪个立体异构体 | 过程信号 |
| T0 | 原子 / 质量 / 电荷平衡（自写，约 10 行 RDKit） | 反应前后守恒，骨架 C 数与环大小变化 | 无 | <1 ms（est.） | 需正确处理隐式 H、离子、溶剂和试剂角色；很难刷；尚未被用作步奖励 | 奖励 + 门（首选） |
| T0 | Bond-electron 矩阵（FlowER，Nature 2025，J） | 机理步的质量与电子簿记 | 开源 | 毫秒级（est.） | 只管簿记，不管动力学 | 机理任务的步奖励 |
| T0 | RDChiral / rdchiral_cpp | 模板适用性，立体正确地应用模板 | MIT | 毫秒级；cpp 版约快 10× | 覆盖受模板库限制；对基于模板的引擎有循环论证 | 门（必要条件） |
| T0 | RXNMapper（Science Advances 2021，J） | 原子映射 + 置信度 | 开源（pip） | 批量 GPU 10–100 rxn/s（est.） | 对不配平反应会失败；置信度有信息量但未校准 | 置信度作弃答信号 |
| T0 | LocalMapper（Nat. Commun. 2024，J） | 更精确的原子映射 | CC BY-NC-SA 4.0，非商用 | 毫秒级（est.） | 许可传染到派生数据 | 只取它与 RXNMapper 的分歧作不确定性信号 |
| T0 | ether0 reward 包 + `rings.bloom` / `fingerprints.bloom`（NeurIPS 2025，T3） | 375 类任务的奖励；"是否见过该环系或指纹位" | Apache-2.0 | µs–ms | 三个远程 oracle（溶解度、可购买性、正向反应）没有公开服务器，需自托管；黑名单只有 11 条 SMARTS，没有 FP/FN 率；≤4 个重原子即视为可购买，会覆盖目录的否定结果；参考分子中已有的环和位豁免 | 门；测出它的 FP/FN 率本身就是可引用的小实验 |
| T1 | Molecular Transformer（ACS Cent. Sci. 2019，J） | 正向产物预测（round-trip） | 开源 | 批量 GPU 10–100 rxn/s（est.） | 偏向受约束的生成器（LocalRetro round-trip top-1 89.5，高于 RetroDFM-R）；FREA 显示它在替代断键上低于随机 | 只作门，使用其自带的不确定性分数（判断自身对错的准确率 89%）；不作标量奖励 |
| T1 | 引擎集成分歧（Chemformer、R-SMILES、ReactionT5 等） | 跨引擎一致性 | 开源 | 同上（est.） | — | 奖励候选：ReTRACE v2 显示 10 个引擎的 top-10 并集覆盖 98.6% 的参考前体，≥2 个引擎支持的步骤审计通过率 >98% |
| T1 | 自建 clean-room 先例 critic（USPTO Lowe + ORD + RXNMapper） | 该变换在相似官能团环境中是否出现过 | USPTO 开放；ORD 为 CC-BY-SA-4.0（share-alike 会传染派生数据） | 毫秒到秒级（est.） | 受语料覆盖限制；URSA 发现扩大先例库会提高绝对分但不改排名，所以开源版读数偏悲观 | 记忆准入的主信号；可作为附带贡献发布 |
| T1 | ChemCensor 引擎 + 先例库（论文为 ICML 2026，T3） | 0–5 级先例可信度 | Insilico 定制许可，仅限评测；禁止用于奖励、排序、过滤、RL、数据生成，以及开发 "substantially similar method"；可撤销 | 作者称 "fast, local" | 所有者已用它训练 C3LM（P） | 排除出循环；最多作外部评测指标。自建 critic 时不得阅读其仓库 |
| T1 | ASKCOS v2 core | retro、forward、context_recommender、fast_filter、site/general selectivity、scscore、tree_search | core 为 MIT；部署仓库仅限会员；各模块许可未核实 | 秒级（est.） | fast_filter 很粗 | 门 + 选择性候选枚举 |
| T1 | AiZynthFinder | 多步路线搜索到可购库存 | 开源 | 每靶标秒到分钟（est.）；URSA 中 $0.04/100 靶标 | 汇聚路线上有复杂度悬崖 | 基线 + 廉价 oracle |
| T1 | syntheseus（Faraday Discuss. 2025，J） | 单步与多步统一评测 | MIT | — | — | 用作评测外壳，避免"基线没调好"的质疑 |
| T1 | Retro-fallback SSP（ICLR 2024，T3） | 至少一条路线可行的概率 | 开源 | 比 MCTS 慢 | 几乎没人采用 | 风险感知的路线目标（可选） |
| T1 | SAscore / SCScore / RAscore | 合成可及性启发式 | 开源 | <10 ms（est.） | 与路线是否存在弱相关，历史上最常被刷 | 只作软先验 |
| T1 | Chemprop v2（JCIM 2025，J） | 性质预测 | MIT | 批量每分子毫秒级（est.） | 外推失败；经典的 reward hacking 目标 | 慎用 |
| T1 | NMR 位移预测器；CFM-ID 4.0（Anal. Chem. 2021，J） | 正向谱预测，用于谱图 round-trip | NMR 预测器各异；CFM-ID 代码位置和许可未核实 | 每分子毫秒到秒（est.） | IRSpectra-Bench 中正向验证有伤害（−23/500）；峰归属没有 oracle | 谱图任务的门，可信度按化学型学习 |
| T1 | 数据库与文献检索：PubChem、OpenAlex、Crossref | 标识解析、先例、出处 | OpenAlex 免 key 10 req/s，免费 key 30 req/s，每日免费额度 $1，cursor 翻页需 key；PubChem 限速未核实 | 每次 0.1–1 s | 跨库数值误差可达 100 倍（2609.01621，P） | 检索来源（按成本计价） |
| T2 | GFN2-xTB / tblite | 半经验能量、几何、Hessian、IR | LGPL-3.0 | 20–60 原子、1 核约 0.1–10 s（est.） | 过渡金属、色散主导、带电体系会失败；偏差是系统性的（NMO 审稿人：高分候选会被高估） | 阶梯中段；可学习偏差校正和升级规则 |
| T2 | CREST | 构象、互变异构体、质子化态 | LGPL-3.0 | 每分子分钟级（est.） | 构象敏感性是能量 oracle 最大的隐藏方差来源 | 构象采样（审稿人会问） |
| T2 | UMA / fairchem（NeurIPS 2025，T3） | 通用 MLIP（`oc20`、`oc22`、`oc25`、`omat`、`omol`） | 代码 MIT；权重 gated，带地域和可接受使用限制 | Nitro 模式：H200 上 1,000 原子约 14 ms/步，150 原子约 2.6 ms/步；UMA-S-1.2 在 H100 上 100 原子约 53 步/s，一次 ≤300 步的吸附弛豫 ≤6 s，100 个放置点的搜索 ≤10 GPU-min（est.） | 域外静默出错；`oc20` 非自旋极化；MP 与 OMat24 的参考能量不可互换 | 催化主 oracle（需先确认许可） |
| T2 | ORB-v3 / OrbMol-v2 | MLIP + 每原子 50-bin 力误差置信头 | Apache-2.0 | 毫秒级 | README 警告：力 MAE 最优的 checkpoint 不一定适合 MD | 置信头直接用于升级决策（没人用过） |
| T2 | MACE 系列 | MLIP | MACE-MP-0a/0b3/MPA-0 为 MIT；OMAT/OFF23/MATPES/OMOL/MH 为 ASL（学术、非商用） | 每步 1–100 ms（est.） | 许可分裂 | 集成成员 |
| T2 | MatterSim / SevenNet / AIMNet2 | MLIP；AIMNet2 显式输入电荷与自旋多重度 | MIT | 毫秒级 | — | 集成分歧，用作不确定性 |
| T2 | AdsorbML 协议 | MLIP 弛豫后取最优构型做 DFT 单点 | fairchem，MIT | 每表面数小时（est.） | 阶梯是固定的 | 基线阶梯；把它变成可学习的是我们的切入点 |
| T2 | CatTSunami MLIP-NEB（ACS Catal. 2025，J） | 表面反应能垒 | 开源 | 每次 NEB 分钟级；91% 在 DFT 的 0.1 eV 以内，28× 加速 | — | 能垒 oracle |
| T2 | ReactBench（Adv. Sci. 2025，J） | GSM→TS→IRC 过渡态搜索 | CC BY-NC-SA 4.0 | 每反应集数小时（est.） | 非商用 | 能垒级参考；在意许可就自己重写驱动 |
| T2 | autodE（Angew. 2021，J） | 反应能量剖面、过渡态 | MIT | 每条剖面数小时（est.） | 初猜不好时过渡态搜索会静默失败 | 机理步的能量筛查 |
| T2 | RMG-Py + Arkane；CatMAP | 热力学一致性、群加和；微观动力学与火山图 | RMG 开源；CatMAP 为 GPLv3 | 秒到小时（est.） | 群加和在新基序上有系统误差 | 热力学闭合检查（从未被当作奖励） |
| T3 | PySCF / GPU4PySCF | DFT | Apache-2.0 | 1 张 GPU 上 30–60 原子约数分钟（est.）；GPU4PySCF 比 32 核节点快 30× | — | 升级的终点；不需谈许可就能用 Python 驱动 |
| T3 | Psi4 / ORCA | 分子 DFT 与波函数方法 | Psi4 为 LGPL-3.0；ORCA 仅限学术，商用需经 FACCTs | 分钟到小时（est.） | ORCA 只有二进制，不利于沙箱 | 备选 |
| T3 | CP2K / Quantum ESPRESSO / VASP | 周期性 DFT | CP2K、QE 为 GPL-2.0；VASP 需付费授权 | 每次弛豫数小时（est.）；一次 DFT 弛豫数百到数千 CPU-h（AdsMind 引述）；整张反应网络：ML 12 GPU-days vs DFT 52 GPU-years（CatTSunami） | — | 终端核验，每篇几十次 |
| T4 | 文献先例 grounding、专家或多评审、从未参与自改进的 held-out oracle；Matbench Discovery（Nat. Mach. Intell. 2025，J；hull 由 DFT 参考能量构建）；MLIP Arena（NeurIPS 2025 D&B，T3） | 最终核验；防止自我参照 | 开源 | — | — | 报告"自改进前后代理 oracle 与 T3 层的一致性" |

### 4.2 bench 与数据许可（决定能否当记忆语料或随论文发布）

- **RxnOptBench**：代码 MIT。数据采用 Noncommercial Research License v1.0，HF gated（自动批准），不得镜像。由测试记录派生的记忆库不能随论文公开（V_bench_rxn_conditions）。
- **ChemCost**：代码 MIT；数据与价格库 CC BY-SA 4.0（V_bench_chem_tool_use）。
- **ChemCoTBench**
  - V1：HF gated；许可在 MIT、CC BY 4.0、CC BY-NC-SA 4.0 之间互相矛盾。
  - V2：代码和 HF 卡为 MIT，但论文写明 "non-commercial research evaluation"（V_bench_step_verified_reasoning）。
- **MolQuest**：MIT。
- **MassSpecGym**：MIT（HF 卡）。
- **NMRGym**：卡上写 MIT，但要求邮件申请；含 Tox21 毒性标签，按范围排除该部分。
- **MolecularIQ**：代码 MIT，数据卡没写许可。
- **Reaction precedents**：只发布了测试集、验证集和模板划分（GitHub Apache-2.0，HF 卡标为 other）；271 万条的 Train-Full 没有发布。
- **OC20-Dense**：CC-BY-4.0。OCD-GMAE（AdsMT，Nat. Commun. 2025）：MIT。AQCat25：CC-BY-NC-SA，gated。
- **OMol25**：两个 track 说法不一（bench_catalysis_materials 写 CC-BY-4.0，chem_oracles_tools 写摘要页未写明）。使用前需核实。
- **USPTO**：开放。Pistachio、Reaxys：闭源，AOT\* 的 Pistachio 切分和 URSA-major 配置因此不可复现。
- **CompMat-Bench**：CC BY 4.0。MADE：代码 MIT。

### 4.3 成本锚点（用于"每个已验证点的成本"和"成本随记忆增长下降"的叙事）

- URSA（T3），每 100 个靶标：
  - AZF-MCTS：$0.04，Solv-2 51%。
  - RetroChimera-MCTS：$1.31，54%。
  - GPT 6 Astra：$166.22，46%。
  - GPT 6.1 Sol：$27.60，31%。
  - 成本相差约 4,000×，专用规划器占据整个 Pareto 前沿（bench_synthesis G8）。
- ReTRACE v2：收集 260 条轨迹的环境交互用了 29.79 h，三阶段梯度更新只用 7.31 GPU-h（LoRA，4×A800），约 1 h/靶标。瓶颈是 rollout，不是训练。
- 同名 ChemHarness：每题 3.8k–9.5k token，直接作答只要 0.4–0.6k，约 6–24 倍。chem_agents_landscape 指出其 checker summary 写的"6–15 倍"与原始数字不符；memory_experience 写约 9–15 倍。
- CompMat-Bench 全量一次 $3.86–$106.43；Autonomous Science Bench 每配置 $6.91–$190.22；HAL（ICLR 2026，T3）21,730 个 rollout 约 $40k。
- RxnOptBench 全量（V 粗估）：harness 模式下 Opus 约 $500、Sonnet 约 $260、Haiku 约 $13；3 backbone × 3 seed × 5 配置约 $1–2 万；改成每表一题的流，约降到 1/4。

### 4.4 设计建议

- **阶梯**：按 chem_oracles_tools 的规模估计，约 10⁵ 次检查。
  - T0：全部候选都跑，总共只需几分钟 CPU。
  - T1、T2：逐级筛选。
  - T3：只给前约 1%（10²–10³ 次）。
  - T4：最后几十个。
- **两个必报量**
  - 每个已验证点的成本：对标 AiZynthFinder 的 $0.04/100 靶标和前沿 LLM 的 $166/100 靶标。
  - 自改进前后代理 oracle 与 T3 层的一致性：直接回答"你是不是刷了自己的奖励"。
- **在 harness 里强制执行奖励资格表**：每个 oracle 标为可作奖励、仅评测或排除（chem_oracles_tools G11）。ChemCensor、LocalMapper、ReactBench、MACE 的 ASL checkpoint、ORCA 不能进入发布的奖励层。
- **独立小贡献**：把 ether0 缺失的三个远程 oracle 做成容器化、带版本哈希和响应缓存的服务（chem_oracles_tools G12）。

---

## 5. 催化方向

### 5.1 现有 bench 与数据

| 名称 | 来源，tier | 内容 | 关键数字 | 能否当 agent bench |
|---|---|---|---|---|
| OC20-Dense / AdsorbML | npj Comput. Mater. 2023，J | 全局最低吸附能；约 1,000 个体系，85,658 个构型，全部有 DFT 弛豫能；分 ID、OOD-ads、OOD-cat、OOD-both 四个子划分，各约 250 个组合 | ML-only：UMA-M-1.1 72.25%；加 DFT 单点 87.36%，约 2000×；成功率按"落在 DFT 最低能 0.1 eV 以内"确定性判定 | 能。池模式零 DFT 成本、按 DFT 精确计分，没有 LLM agent 跑过完整集（V_bench_catalysis）。须禁止 agent 访问 targets 文件；UMA 训练集是否覆盖这些构型未核实 |
| OCD-GMAE | AdsMT，Nat. Commun. 2025，J | 由 OC20-Dense 清洗得到，973 个组合，带 DFT 全局最低能和位点 | AdsMind 用了其中 62 例，但没有拿 DFT 标签打分 | 能，作外部对照（隐藏答案列） |
| AA20 | 随 Adsorb-Agent 发布，P | 20 个体系 | AdsMind SR 100%。但 SR 只统计"得到有效吸附构型"；在 0.01 eV 容差下，启发式枚举在 8/20 例上找到了更低的 MLFF 能量；第 20 例目录为空（V_bench_catalysis） | 只作冒烟测试；"已饱和"只适用于可靠性口径 |
| OC20NEB / CatTSunami | ACS Catal. 2025，J | 932 条 DFT NEB | EqV2：91% 在 0.1 eV 以内，28×；整张网络 12 GPU-days vs 52 GPU-years | 能，但没有 LLM 用过 |
| OCx24 | P 2024 | 572 个样品、441 个 GDE、179 个实验目标；描述符覆盖 19,406 种材料 × 6 种吸附物 | HER LOCO R² 0.59，CO2RR 更弱 | 唯一公开的"实验 + 描述符"数据，可做 sim-to-real 排序 |
| CatalystBench | ICLR 2026 poster，T3（评分 4/6/6/8） | 8 个任务、26,911 个样本；静态 QA 与回归 | GPT-4.1 ME 0.98（已饱和），AP R² 0.61；微调 7B 的 CatalystLLM 0.81 | 不能。数据未发布；部分依赖 LLM 裁判；QA 由 GPT-4o 生成；AP 取自可检索的公开库，污染高（V_bench_catalysis） |
| ChemReasoner 查询集 | ICML 2024，T3 | 145 条查询（公开 csv 有 146 行，含重复），GemNet-dT 奖励 | GPT-4 Planner 2.36 / 4.15 / 0.01，CoT 0.37 / 2.08 / −0.62 | 没有真值，只作开放式案例 |
| MADE | ICML 2026，T3 | 预算 B=50 的闭环材料发现，oracle 为 orb-v3 | 两种读数：digest 称 GPT-5.1 orchestrator AF 5.4 低于 Chemeleon+MLIP 的 6.4；V_bench_compchem_agents 核查称去掉 MLIP 工具的 orchestrator AF 6.6 / EF 6.8，为全文最高 | 不含任何催化任务（V_bench_catalysis）；只借它的预算化 AF/EF 协议格式 |
| TSBench | P 2026-09 | 78 个基元反应，由 agent 构建 3D 过渡态猜测，经量化流程验证 | 7 个前沿 LLM 首次 50.4%，诊断驱动修订后 66.8% | 小而贵；可作"从失败中学习"的案例 |
| HEAgent | W，AI4Mat-NeurIPS 2026 | 五元 HEA-ORR，设了等预算 BO 基线 | 比 BO +21%，比 random +62%；10 次中 7 次找回最佳 IrPdPtRhRu | 只有一个任务族，但它的协议值得借鉴 |
| MASTER | npj Comput. Mater. 2026，J | 4 个目标吸附能窗口 | 模拟次数最多减少 90% | 有限候选集的目标窗口发现，真值按构造得到 |
| AQCat25 | P 2025 | 1,350 万个自旋极化或更高保真的单点 | — | 用于 Fe/Co/Ni 的保真度校正；CC-BY-NC-SA，gated |

### 5.2 现有 agent 工作

- **T3**
  - ChemReasoner（ICML 2024）：GNN 奖励驱动的 LLM 搜索，不跨 campaign 保留任何东西。
  - OSDA Agent（ICLR 2025）：评测器和结合能网络都未发布，结果不可复现（V_bench_catalysis）。
  - MaterialsPilot（NeurIPS 2026）：物理反馈把完全成功率从 22.0% 提到 66.4%，属材料方向。
  - PiEvo（ICML 2026）：原理演化，在 surrogate 任务上。
- **P / W / UR**
  - AdsMind（P）、Adsorb-Agent（Digital Discovery 2026，J）、Catalyst-Agent（P）。
  - CatDT（P）：记忆增强 RL 环，600 个表面上能垒计算成功率 41%→84%。这是唯一量化过的催化学习结果，但只是个案级评测。
  - MatHarness（W）：单个 Cu–Zn 案例，50 次 DFT + 171 次 MLIP，约 10³ GPU-h，没有 bench。
  - CataPath（UR）：匹配预算下增益 +0.03，审稿人评为 "modest"。
  - HEAgent（W）、RiskTriage（W）：在 OCx24 上做 TRUST/TEST/DROP 决策，HER 候选中只把 8.4% 送去物理测试。
  - Kelmanson & Schwaller（W）：审计一个已完成的 143 催化剂 BO campaign。
  - 均相催化研究（W）。
  - Sage-Taiyi（P，上海 AI Lab）：两个湿实验分别从 trace 提到 84%、从 13% 提到 69%，但 BO 在专家划定的条件空间内完成，且没有代码。

### 5.3 缺什么

1. 没有标准化、多任务、有真值、带 oracle 预算的催化 agent bench。每篇论文都自建 3–145 个任务（bench_catalysis_materials G1；V_bench_catalysis 确认）。
2. 从未有人在催化任务流上测过学习曲线（G3）。
3. 没有定量、能替代 oracle 调用、可跨任务迁移的"定律记忆"（G4）。PiEvo 系列只存文本原则，且只用于任务内的 surrogate 任务。
4. 很少报告 DFT 核验的成功率（G2）：UMA-M 在 ML-only 下仍有 28% 失败；AdsMind 对 PBE 的 MAE 为 1.55 eV。
5. 没有 agent 能意识到 oracle 超出适用域（G11）：遇到 Fe/Co/Ni、氧化物、溶剂化界面时，应切换到 `oc22`/`oc25` 或 DFT 单点。
6. 表面能垒和反应网络没有 agent 碰过（G6）。
7. 没有工作检验 benchmark 分数能否预测实验结果（G12）。AI4Mat position paper（W）考察了 14 个 benchmark 和 campaign，没有找到这类配对。

### 5.4 怎么用：case study 还是主任务

**方案 A（推荐）：作为第二任务族或 case study，挂在反应 headline 上**
- 任务流：OC20-Dense 池模式，按 ID → OOD-ads → OOD-cat → OOD-both 排序，后两者作留出家族。
- 指标：AdsorbML success rate（0.1 eV）@ 预算；每个体系的弛豫次数随任务序号的变化；在相同 DFT 核验成功率下节省的 oracle 调用数。
- 外部对照：OCD-GMAE62（隐藏答案列）。
- 算法：与反应任务族共享 M2 和 M3，加一个催化专用的记忆形态（"定律记忆"，见下）。
- 理由：
  - 数据现成，DFT 精确，零 DFT 成本。
  - 化学特异性最强，契合母项目。
  - 不需要审稿人先接受一个新 bench。

**方案 B（高收益、高风险）：把催化做成主任务，同时贡献一个 bench**
- 套件由 bench_catalysis_materials G1 的 (a)–(e) 组成：
  - (a) OC20-Dense 池模式全局最低搜索。
  - (b) MASTER 式目标窗口发现，候选集有限，E_ads 取自 OCx24 / OC20 表值。
  - (c) OC20NEB 能垒估计。
  - (d) OCx24 LOCO 实验排序。
  - (e) 稳定性 → 描述符 → 精修的多步 campaign，成本按 GPU-秒和 LLM token 核算。
- 格式沿用 MADE：给定预算 B，报告 AF/EF 及多 episode 标准误。
- 加一个 OCx24 回溯"发现对齐"检验：在计算 bench 上给 agent 排名，看这个排名能否预测实验命中率。
- 8 周内要同时完成方法和 bench，时间很紧。
- 建议的 go/no-go（本文提出的决策规则，不是文献事实）：第 3 周末在 OC20-Dense ID→OOD-cat 上，如果定律记忆在等成功率下没有明显降低弛豫次数，就退回方案 A。

**定律记忆的具体形态**（依据 bench_catalysis_materials G4）
- 记忆条目：
  - 关系类型：scaling、BEP、OH/OOH 差值、火山或 CHE 描述符。
  - 拟合参数。
  - 有效域：金属族、晶面、吸附物类别。
  - 残差分布和出处。
- 使用方式：
  1. 先用定律预测未测能量。
  2. 预测区间跨过决策窗口时，才调用 MLIP。
  3. MLIP 与定律不一致，或体系超出适用域时（Fe/Co/Ni → AQCat 类模型；氧化物 → `oc22`），才调用 DFT 单点。
  4. 被反驳的定律退役，门控方式可借鉴 Triage-PiEvo 的"验证后才接纳、被反驳即撤回"。
- 迁移测试：HER→ORR→CO2RR 跨反应，金属→氧化物跨表面族。

**必须匹配预算比较的基线**：random、启发式枚举、AdsorbML、AdsorbDiff/AdsorbSample、BO、LLEMA 式记忆、Adsorb-Agent、AdsMind 式闭环、ChemReasoner、PiEvo/Triage-PiEvo（或忠实复现），并加入开源 backbone。

**风险**
- UMA 权重的地域和使用限制需要本组确认，备选 Orb-v3（Apache-2.0）或 MACE-MP 的 MIT 版本。
- 名称和框架与 MatHarness 撞车：论文必须以 MatHarness 缺少的东西开篇，即 bench、匹配预算的基线、跨任务学习曲线和定量定律记忆。
- 2026 年催化 agent 预印本几乎每月一篇，AI4Mat workshop 上的 HEAgent、RiskTriage 等可能扩展后投 ICML 2027。
- MLIP 误差约 50–100 meV，与 0.2–0.3 eV 的目标窗口相当（Catalyst-Agent 的二手批评）。

---

## 6. 被堵死或不建议的方向

| 方向 | 原因 | 证据（来源，tier） |
|---|---|---|
| 以"首个自进化 / 自改进化学 agent"或"化学 harness"立论 | 已被占用：ChemAgent（ICLR 2025，T3）三类自更新记忆；同名 ChemHarness（ICLR 2027 投稿，UR，9Dl8rDNp33）；SureRoute（P 2026-08）的验证引擎就叫 "ChemHarness"，其 §3.5 以它为自改进环的锚点；另有 My Chemical Harness（P）、ReTRACE 的 "chemistry harness"、MatHarness（W） | chem_failure_modes、bench_synthesis（SureRoute 命名经 checker 对照原文核实）、harness_engineering。ICLR 2027 决定日是 2026-12-16（harness_engineering 的更正），早于 ICML 摘要截止；同名投稿一旦被接收，就是已发表的先行工作。项目名已定，只能显式区分：化学键控记忆、化学验证器准入、化学切分的任务流，三者对方都没有 |
| SciBench-chem 当 headline | 题少（229 / 223 题两个版本），直接推理已到 73.7，近重复多；是两个竞品的主场；QCBench 有 139 题与它重叠 | V_bench_quant_chem_calc；chem_agents_landscape |
| Retro\*-190 / USPTO-190 + Audit@k；单步 top-k 精确匹配；PaRoutes 的 STR | Audit@k 已饱和：ReTRACE v2 + GPT-6.2 Astra 在 Retro\*-190 / JMC2025 / FDA30 上 Audit@1 为 97.9 / 99.3 / 96.7。同一 190 个靶标在六种协议下报出 10.0%–97.9%。top-k 精确匹配已被三组独立宣布失效 | bench_synthesis（ReTRACE v2，P；Procrustean Bed，P；ChemCensor，T3） |
| 做"agentic 逆合成 + harness 后训练" | 每个层面都有 2026 年的占位者：ReTRACE v2（P；代码 MIT，后训练已奏效，11/40→23/40）、PTPO（UR，AND-OR 溯源 credit）、Solvent（UR）、RetroAgent（COLM 2026，A）、RetrOrchestrator（ICML 2026，T3）、Retro-R1（NeurIPS 2025，T3）、AOT\*（A）。剩下的 G1′（不依赖教师的 on-policy 改进）在 8 周内做不完 | bench_synthesis |
| 用 round-trip 正向预测当奖励 | 偏向受约束的生成器；FREA（UR）显示正向模型在替代断键上低于随机；结果还依赖输入的反应条件 | bench_synthesis G14；chem_oracles_tools |
| 用 LLM-as-judge 判反应可信度当奖励 | ChemCensor 0.96 vs 最佳 LLM 0.83，LLM 对不合理反应的召回只有 0.50–0.73（companion 数字，未复核）。FREA 的结论是"依提示和来源而定"，不是"一律不可用"，但都不够当奖励 | bench_synthesis |
| 把 agent 被拒的分支直接当负例 | FREA：加入生成的负例能提高平均 AUROC，但"do not extend to retrosynthesis proposals" | bench_synthesis G9′ |
| 把 ChemCensor 放进循环 | 许可禁止奖励、排序、过滤、RL、数据生成和相似方法开发，且可撤销 | chem_oracles_tools G1 |
| 以化学指令微调的专用 LLM 为基座，或主打"微调专用模型" | MolecularIQ（T3）：ether0 6.5%、ChemDFM-R-14B 8.7%；RxnOptBench：ChemLLM 处于随机水平；ether0 失去多轮能力。注意反例 Chem-R-8B（P）二值产率准确率 0.86，因此论点应写成"通用化学指令微调买不到决策质量"，不能写成"微调无效" | chem_agents_landscape；bench_synthesis G4 |
| 已饱和或判分不稳的考试型 bench：ChemBench MCQ、IChO 2025、MolLangBench 识别/编辑、ChemCoTBench 编辑、CatalystBench 抽取、SUPERChem | ChemBench 是否饱和取决于协议（SciEvalKit 测得 63.9–73.1）；SUPERChem 第三方测得前沿模型已达 75–80%，人类基线是本科生；CatalystBench ME 0.98 | V_bench_chem_reasoning_qa；bench_chem_llm |
| 未盲化的 PMO | 任务名泄漏：agent 14.44→4.85，无 LLM 检索基线达到 84%；SEISMO 去掉任务描述后下降 11.35 分 | bench_design_opt；2611.08522（UR） |
| AA20 / OCD-GMAE62 当主指标；Matbench Discovery | 规模小、以 MLIP 为参照；AA20 在可靠性口径上已饱和；Matbench Discovery F1 约 0.93 | V_bench_catalysis；bench_catalysis_materials |
| CompMat-Bench 工作流条件、MDGYM、AutoMat 当主指标 | 前沿模型已近饱和（SF 97.9%，WR 87.5%）；工作流要 VASP 授权，每条约 640 核时；MDGYM 数据未公开；AutoMat 数据 gated 且依赖 LLM judge | V_bench_compchem_agents |
| ChemRAG-Bench 当 headline | 语料直接含答案，题目改编自现有公开 bench；仓库没有 LICENSE | V_bench_retrieval_precedent |
| 以"电子流执行器为逆合成提供稠密奖励"为核心卖点 | MechET（ICLR 2027 desk reject）已写下这个思路，RxnComp（UR）做了守恒补全；FukuyamaBench 的评分代码近期有改动 | bench_synthesis G5；V_bench_mechanism |
| 只做通用 VoI / 不确定性检索触发 | InfoReasoner（ICML 2026，T3）、IGPO/TIPS（ICLR 2026，T3）、QuCo-RAG（A）已发表；Moskvoretskii（A）比较了 35 种方法，发现简单估计器就够 | active_retrieval |
| 把经验抽象成工具或技能 | 同名投稿：完整的已验证程序能迁移（+4.5~+6.6），抽象成工具后只有 −0.9~+0.6；SkillLens（NeurIPS 2026，T3）发现自生成技能有负迁移。应存完整的已验证解和定量关系 | chem_agents_landscape；icml_bar |
| 权重级 RL 或大规模后训练 | 8 周不够：ReTRACE 的瓶颈是 rollout（29.79 h 对 7.31 GPU-h）；ether0 已占化学 RLVR | bench_synthesis；chem_oracles_tools |
| 依赖 LLM judge 的科学 agent bench：SFE、ResearchClawBench、Taiyi-Bench、SGI-Bench | judge 可被 hack；范围内的化学题极少（ResearchClawBench 1–2 题，ScienceBoard 0 题） | V_bench_science_agentic；shlab_models_agents |
| 8 周内新建催化表征（XRD/XPS/原位 IR）LLM bench | 没有现成真值，风险大，最多做附录案例 | bench_spectra_lab G12 |
| 以"化学是最难的学科"立论 | SFE（NeurIPS 2025 D&B，T3）中化学 28.91，天文 24.24 更低；立论应落在化学任务的结构上 | shlab_chem_benchmarks G12 |
| 选择性 bench 与计算化学方法记忆作主线 | 前者缺干净的 LLM 选择性 bench；后者见 CompMat-Bench 一行 | 第 3 节 |
| 生物、药物、蛋白/配体、毒性方向 | 不在本轮范围。DrugSAGE、DrugHarness、MOLT 等只点名 | — |

---

## 7. 跨 track 冲突，以及开工前必须读一手的数字

1. **FukuyamaBench 的"最佳 8.3%"**
   - bench_synthesis 和 chem_oracles_tools 把它写成天花板。实际上 8.3% 只是作者微调的 Qwen3-30B-A3B 的成绩；同表 Gemini-3.0-Pro 在 Set A 上是 22.3%，Set B 最佳 7.8%，Set C ≤1.0%（chem_failure_modes checker 与 V_bench_mechanism 都确认）。本文采用 22.3 / 7.8 / ≤1.0。
   - V 核查还发现：论文正文"B/C 均低于 5%"与它自己的 Table 3（B 20.6%，设置不同）互相矛盾。
2. **oMeBench 的版本与设置**：chem_oracles_tools 的 34.9 是旧版本，v4 为 47.6（hard 32.6）。V_bench_mechanism 指出 v4 §5.1 写的是 one-shot，只有 Table 19 自称 zero-shot。
3. **ether0 的 tier**：chem_failure_modes 标为 P，chem_oracles_tools 的 checker 更正为 NeurIPS 2025 poster（T3）。本文采用 T3。
4. **RxnOptBench 的数字**
   - chem_oracles_tools 称 48.6/36.8/36.5/17.8 不在摘要里、未核实；bench_synthesis 的 checker 已对照 arXiv HTML 正文核实。不矛盾：前者只读了摘要。
   - 但 V_bench_rxn_conditions 指出：这些是 v0.2.4 快照，现行 gold 为 v0.2.6-target-policy（排除了 dr/rr 轴）；正式运行时 reasoning 为 none、上限 2048 token。必须自己重跑。
   - "测试集公开"（bench_design_opt、bench_agentic）错误：测试集是 gated、非商业。
   - "每题都有先例配对"错误：只有部分子集配对（active_retrieval 写 1,160 道 MC 题）。
   - "5,451 行可作检索语料"错误：那些行正是题源。
5. **Reaction precedents 的 13→58**：bench_synthesis 和 active_retrieval 写成"参数冻结的通用模型"，实际是检索条件微调过的 RetroStepLM-RAG；语料"CC BY 4.0"的说法也不成立，Train-Full 没有发布（chem_failure_modes checker 与 V_bench_retrieval_precedent）。
6. **MADE 的最佳结果**：digest 写 Chemeleon+MLIP 的 AF 6.4 最高；V_bench_compchem_agents 称去掉 MLIP 工具的 orchestrator AF 6.6 / EF 6.8 最高。MADE 不含催化任务。
7. **ChemCoTBench-V2 作为"过程落差"证据**：条件排序的落差来自近随机子任务，SMILES 等价的落差来自"手写 RDKit 规范化"（V_bench_step_verified_reasoning）。chem_failure_modes 和 shlab_chem_benchmarks 都把它当核心证据，应降级。
8. **ChemCost 的 50.6%**：很可能只在约 81 条上测得。发布版协议下，gpt-5.6-luna 在全部 1,427 条上的 CTA@25 为 72.7%，两组数不可比（V_bench_chem_tool_use）。
9. **CompMat-Bench 的余量**：digest 引用的 SF 90.4/91.5%、WR 50–75% 已过时，仓库 v1.1.0 显示接近饱和。MDGYM 的"编造数值"主要出自 Qwen，专有 agent 主要是语法错误（V_bench_compchem_agents）。
10. **QCBench 的分数**：o3 46.8% 是 350 题全集的分数，49.7 是 84 题均衡子集的分数，两者不矛盾（V_bench_quant_chem_calc）。
11. **ICLR 2027 决定日**：memory_experience 和 chem_agents_landscape 写"1 月底、晚于 ICML 摘要截止"；harness_engineering 的 checker 更正为 2026-12-16，icml_bar 也写 12-16。本文采用 2026-12-16。
12. **PiEvo 的数字**：bench_catalysis_materials 由 checker 补入 PiEvo（ICML 2026，T3；SQ 最高 93.15%）；bench_design_opt 称其 90.81–93.15% 等数字"完全无法核实"。引用前读原文。
13. **MolPuzzle 的人类对比**：常被引的"GPT-4o 0.52 vs 人类 0.87"只是子任务 F1；整题精确率是 0.014 vs 0.667，而人类只做了 6 题（V_bench_spectra）。
14. **ChemAgent 的"+46%"**：只在 CHEMMC 子集上（28.21→74.36）。整体增益主要来自 evaluate-and-refine，记忆合计只贡献 +2.2（chem_agents_landscape）。
15. **同名 ChemHarness 在 token 对齐下的优势**：三个 track 说法不一。
    - chem_agents_landscape：相对 self-consistency 为 −0.4~+2.9。
    - harness_engineering：7 个主干中 5 个胜过文本 self-consistency。
    - icml_bar：Qwen2.5-7B 只有 +0.3，并指出"+1.1~+2.9、5/7"找不到出处。
    - 三者都只来自作者回复，正面对比时须自己重测。
16. **仍需读一手的承重数字**
    - ChemCensor 0.96 vs 0.83 / 0.67 MCC：chem_oracles_tools 标为继承自 companion survey、未复核。
    - SureRoute 4.6% vs 18.9–27.4%：已由 checker 对照 Table 3 核实，但基准未公开。
    - IRSpectra-Bench 的全部数字：UR，模型未具名。
    - OMol25 的许可。
    - UMA 权重对本组是否可用。
