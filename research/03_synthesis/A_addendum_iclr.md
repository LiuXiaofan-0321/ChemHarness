# A_addendum_iclr：ICLR 主会 2023–2026 化学基准补漏审计

本文件补充 `A_benchmark_catalog.json`。结构化行见 `A_addendum_iclr.json`，共 26 行，字段与各 rows 文件一致，另加一个 `verified` 字段，注明每行是在哪个原始页面核实的。

**结论**：ICLR 主会上面向 LLM/agent 的化学基准，原目录基本收全了（2025–2026 年的头部候选全部在册）。漏掉的 26 项大多是经典 ML 化学/材料数据集，以及带化学子集的跨学科基准。其中真正值得补进主线的只有 MolQA（Llamole）一项；MARCEL、KinFormer、ProfBench-Chem、SCI-VerifyBench-Chem 可以作为 case study 或次级评测。

---

## (a) 覆盖的会议年份与名单获取方式

| 年份 | 官方名单来源 | 解析条目（去重后） | 其中主会 | 摘要来源 | 化学词表命中 |
|---|---|---|---|---|---|
| ICLR 2023 | `iclr.cc/static/virtual/data/iclr-2023-orals-posters.json` | 1,584 | 1,574 | JSON 自带 | 52 |
| ICLR 2024 | 同上（2024） | 2,296 | 2,260 | JSON 自带（21 篇摘要过短，均非化学） | 89 |
| ICLR 2025 | 同上（2025） | 3,830 | 3,705 | JSON 自带 | 182 |
| ICLR 2026 | 同上（2026） | 5,468 | 5,353 | 逐篇抓取 `iclr.cc/virtual/2026/poster/<id>`，5,466/5,468 成功；失败的 2 篇都与化学无关 | 260 |

“主会”是按 JSON 的 `sourceurl = openreview.net/group?id=ICLR.cc/<年>/Conference` 统计的。其余条目来自 TMLR/JMLR 的 journal-to-conference 和 BlogPosts，也一并扫描过，但不计入统计。

**交叉校验**：上一轮缓存的 `iclr.cc_virtual_{2024,2025,2026}_papers.html` 标题数为 2,296 / 3,827 / 5,468，与本次 JSON 的 poster 条目数一致。2025 年去重后为 3,830 条，多出的 3 条只以 oral 形式列出。`a8a/iclr-2026-orals-posters.json` 与新下载的 2026 年 JSON 条目数相同，都是 5,691 条。所有下载文件都只用 `python3 -I` 当数据解析。

**OpenReview**：API v2 返回 `403 ChallengeRequiredError`，要求过人机验证。这一步没有绕过，改用会议 virtual 站与 arXiv 核实。

**筛选流程**：
1. 在“标题 + 摘要”上用强化学词表做正则匹配。词表包括 chem*、molecul*、retrosynth、catalys/catalyt、spectroscop、NMR、mass spec、IR/Raman/XRD、crystal*、materials science/discovery/design、polymer、DFT/density functional、electrolyte/electrochem/battery、adsorption、zeolite、MOF、SMILES/SELFIES/InChI/IUPAC、laboratory/self-driving lab、interatomic/force field/molecular dynamics、alloy/inorganic/perovskite、conformer、ab initio、electronic structure/PES、atomistic、olympiad，以及 scientific discovery/reasoning/agent/benchmark 等。
2. 补充两轮扫描：一轮是标题含 bench/dataset/exam/olympiad/STEM/science 且摘要提到 chemistry/science/disciplines 的论文；另一轮按已知基准名（GPQA、SciBench、MMMU、SuperGPQA、HLE、OlympiadBench、SciEval、SciKnowEval、LAB-Bench 等）搜索，以防带化学子集的通用基准漏网。
3. 对全部命中逐篇读标题和摘要，再抽取 “we introduce / construct / curate … benchmark / dataset” 一类句子（共 144 句）逐条核对。
4. 与目录比对。任务列出的 18 个 key 中，`bench_synthesis` 与 `chem_oracles_tools` 没有 rows 文件，因此另外并入了 `03_synthesis/A_benchmark_catalog.json`（447 行合并结果，包含这两条线的手工行和 aliases）。比对采用宽松名称匹配，并对 02_digest 与 03_synthesis 全文 grep。
5. **召回自检**：原目录中所有标为 ICLR 2023–2026 主会的化学行，本次扫描都独立找到了（MOOSE-Chem、CURIE、ScienceAgentBench、OSDA Agent、SimXRD-4M、Retro-fallback、MolecularIQ、MolLangBench、CatalystBench、ChemEval、IR-Agent、SpectraLLM、3DCS、ChemMAS、Reaction-Thinker、LLEMA、MoSciBench、ScienceBoard、AstaBench、ExpVid、HeurekaBench、pose-bias 等）。这说明筛选的召回率可靠。

**计数**：
- ICLR 2023–2026 主会提出、且与化学相关的数据集/基准/评测协议共 **51** 项。
  - 已在目录：**25** 项。即 ICLR 2024 的 Mol-Instructions、Retro-fallback (SSP)；ICLR 2025 的 MOOSE-Chem、SimXRD-4M、OSDA Agent 数据、CURIE、ScienceAgentBench、DiscoveryBench、PMO-1k（LICO 协议）；ICLR 2026 的 MolecularIQ、MolLangBench、CatalystBench、ChemEval、SpectraLLM、IR-Agent、ChemMAS、Reaction-Thinker、3DCS、HeurekaBench、ExpVid、ScienceBoard、AstaBench、MoSciBench、LLEMA、pose-bias（Take Note）。
  - 缺失：**26** 项，见 (b)。
- 超出本轮范围（生物、药物、蛋白、毒性、危险物质）而只计数不展开的：约 **31** 项。按年份为 2023 年 1 项、2024 年 4 项、2025 年 7 项、2026 年 19 项。

---

## (b) 原目录缺失的条目

relevance 取值：core_candidate（主指标候选）、secondary（次级评测）、case_study（案例研究）、avoid（不建议用作评测）。

| # | Name | Venue | Subfield | 规模 | 评分 | 已报告最好结果 | relevance |
|---|---|---|---|---|---|---|---|
| 1 | #Circles (chemical-space coverage measure) | ICLR 2023 Poster | molecule_design_optimization | 公理化 + 相关性评测框架 | executable_check | — | avoid |
| 2 | MARCEL (Drugs-75K / Kraken / EE / BDE) | ICLR 2024 Poster | catalysis | 75,099 分子；1,552 膦配体；872 Rh 催化剂–底物对（EE）；5,915 ML1L2 催化剂（BDE） | MAE | 构象系综学习普遍提升（未逐项核数字） | case_study |
| 3 | Graphium ToyMix / LargeMix / UltraLarge | ICLR 2024 Poster | quantum_compchem | 约 1 亿分子，3,000+ 任务，130 亿+ 标签 | mixed | 仅 baseline | avoid |
| 4 | 3D-MoIT (3D-MoLM) | ICLR 2024 Poster | general_chem_qa | 3D 分子指令集（规模未给） | mixed | 3D-MoLM 超过基线 | avoid |
| 5 | BatteryML | ICLR 2024 Spotlight | materials | 电池退化统一平台 | 数值误差 | — | avoid |
| 6 | STEM (VL STEM Skills) | ICLR 2024 Poster | science_general | 448 技能，107 万题（K-12，Science 含化学技能） | 精确匹配 | 模型平均 54.7%，低于小学生 | avoid |
| 7 | **MolQA (Llamole)** | ICLR 2025 Poster | molecule_design_optimization + retrosynthesis | 测试集 9,986 道材料（聚合物）设计 + 750 道药物设计 QA | 性质 oracle + 逆合成成功率 | 逆合成成功率 5.5% → 35%（Llamole） | **core_candidate** |
| 8 | PubChemQH | ICLR 2025 Spotlight | quantum_compchem | 大分子 KS 哈密顿量数据 | 数值误差 | 总能量误差降低 1347 倍 | avoid |
| 9 | ECD (charge density) | ICLR 2025 Oral | materials | 140,646 个 PBE 晶体 + 7,147 个 HSE | 数值误差 | — | avoid |
| 10 | KinFormer kinetic-equation data | ICLR 2025 Poster | catalysis（动力学） | 20 类催化有机反应 | 符号/数值 | KinFormer 领先，含域外评测 | case_study |
| 11 | SOO-Bench | ICLR 2025 Poster | science_general（含材料） | 多领域离线优化任务 | 数值 + 稳定性指标 | — | avoid |
| 12 | ECHO-Chem (ECHO-Charge / ECHO-Energy) | ICLR 2026 Poster | quantum_compchem | DFT（B3LYP/def2-TZVP）部分电荷与总能量 | 数值误差 | GNN 长程差距明显 | avoid |
| 13 | CH-BatteryGen (Battery Fault) | ICLR 2026 Poster | materials | 1,000 辆 EV，NCM/LFP，4 类故障 × 3 级 | F1 | 分类 F1 0.928 / 分级 F1 0.881 | avoid |
| 14 | OMol_CSH_58k (HELM) | ICLR 2026 Poster | quantum_compchem | 58 元素，最多 150 原子，def2-TZVPD 哈密顿量 | 数值误差 | — | avoid |
| 15 | Materials-HAM-SOC (NextHAM) | ICLR 2026 Poster | materials | 17,000 结构，60+ 元素，含 SOC | 数值误差 | 亚 μeV 级 | avoid |
| 16 | TG80 (ATOM) | ICLR 2026 Poster | quantum_compchem | 80 种化合物，2.5M+ fs MD 轨迹 | 数值误差 | — | avoid |
| 17 | OrbEvo RT-TDDFT datasets | ICLR 2026 Poster | quantum_compchem | 5,000 个 QM9 分子 + 1,500 个丙二醛构型 | 数值误差 | — | avoid |
| 18 | SCFbench | ICLR 2026 Poster | quantum_compchem | DFT 初猜，训练 ≤20 原子，外推到 900 原子 | SCF 迭代数 | 迭代减少 33.3% | avoid |
| 19 | ChiDeK chirality benchmark (ECD / OR) | ICLR 2026 Poster | spectra | R/S、对映体排序、ECD 谱、旋光，共 4 任务 | mixed | 轴手性任务高出 7% 以上 | avoid |
| 20 | MolEdit-Instruct | ICLR 2026 Poster | molecule_design_optimization | 300 万编辑样本，10 种属性 | 可执行校验 | MolEditRL 编辑成功率 +74% | secondary |
| 21 | SmellNet | ICLR 2026 Poster | other（机器嗅觉） | 82.8 万时序点，50 种物质 + 43 种混合物 | 精确匹配 | — | avoid |
| 22 | ProfBench (Chemistry PhD subset) | ICLR 2026 Poster | science_general | 7,347 个 rubric 对，80 任务，化学约 20 任务 | LLM judge | GPT-5-high 总分 65.9%，化学 70.6% | secondary |
| 23 | SCI-VerifyBench (chemistry split) | ICLR 2026 Poster | science_general（verifier） | 2,500 例，化学 500 例 | 与人工标签精确比对 | — | secondary |
| 24 | MRMR (Chemistry domain) | ICLR 2026 Poster | multimodal 检索 | 1,435/1,502 条查询，23 领域 | 检索指标 | Qwen3-Embedding + 图像描述 | avoid |
| 25 | Kaleidoscope (Chemistry subject) | ICLR 2026 Poster | science_general | 20,911 道选择题，18 语言，14 科目 | 精确匹配 | — | avoid |
| 26 | ExpertLongBench T3 MaterialSEG | ICLR 2026 Poster | materials（合成） | 50 例无机合成配方解释 | LLM judge（CLEAR F1） | 全基准最佳 Gemini-2.5-Pro F1 33.4 | secondary |

每行的 OpenReview 链接、机构、可用性、caveats 和 why 都在 JSON 中。凡原始页面没有给出的数字一律填 null，没有臆测。

---

## (c) 哪些可以做自我提升化学 agent 的主指标

**总体判断**：主指标应继续使用已在目录里的 ICLR 头部基准，即 MolecularIQ、MolLangBench、CatalystBench、ChemEval、MOOSE-Chem，以及 ScienceAgentBench 的计算化学子集。本次补漏只增加了 1 个主指标候选和若干次级评测或 case study，原有排序不会被改写。

1. **MolQA（Llamole，ICLR 2025）是唯一像样的主指标候选。**
   - 理由一：它是 ICLR 主会上少有的“多约束分子设计 + 可执行逆合成规划”LLM 基准。测试集约 1 万道材料设计题，另有 750 道药物设计题，本轮只用材料部分。
   - 理由二：目前最好的逆合成成功率仅 35%，提升空间大。
   - 理由三：路线、可购砌块（Enamine）和 USPTO 反应先例天然可以积累为“路线记忆 / 反应先例记忆”。这正是 ChemHarness 想证明的那种由化学结构驱动的经验复用，可以按骨架族或性质约束排成任务流，测随时间的提升。
   - 风险：性质由 oracle 打分，需要核实这些 oracle 是否为学习模型；该基准采用面窄；基线主要是 7B–70B 开源模型。
   - 建议：只作为“设计 + 合成”这条主线的第二基准，不单独撑起主表；同时报告 oracle 敏感性。

2. **次级评测**：
   - SCI-VerifyBench 化学 500 例：用来校验 harness 的答案等价 verifier（保证记忆卫生，避免错误经验被写入）。
   - ProfBench 化学约 20 题：衡量主动检索后写出的研究报告质量。
   - MolEdit-Instruct：可执行校验的编辑任务。
   - ExpertLongBench T3：合成配方解释。
   - 这四项都太小，或依赖 LLM judge，不宜做主表。

3. **催化 case study**：
   - MARCEL 提供了 Kraken 膦配体位阻描述符、Rh 不对称氢化 EE、有机金属结合能（BDE）这几类催化剂级可执行数值任务，可以设计成“agent 自建或调用代理模型、积累配体–性质经验”的任务流。
   - KinFormer 的 20 类催化有机反应动力学数据适合做“速率律 / 机理记忆”的定律发现案例，可与 LLM-SRBench 并列。但它的数据是否公开尚未核实。

4. **只能当工具或 oracle 背景、不能当评测的**：PubChemQH、OMol_CSH_58k、Materials-HAM-SOC、SCFbench、OrbEvo、TG80、ECHO-Chem、ECD。另外，ICLR 2026 BlogPosts（非主会）中的 *Evaluating MLIPs for a Practical Simulation Workflow* 指出，MLIP 在 CO2 吸附模拟中并非即插即用，物理一致性不足。这可以作为 harness 需要“工具可靠性检查”的论据。

5. **缺口**：ICLR 主会至今没有化学领域的“任务流 / 经验积累”评测协议，催化方向也只有 CatalystBench 这一个 QA 式基准。把 CatalystBench（知识）、MARCEL（催化剂性质）、KinFormer（动力学）组合成一个带时间序或依赖关系的催化任务流，本身就是可以论证的新颖点。但要注意，这会把论文的贡献重心推向“基准”，需要权衡。

---

## (d) 未能核实或未覆盖的部分

- **OpenReview**：API v2 与论坛页都被人机验证拦截，因此没有核对评审意见或 camera-ready 细节。录用状态以 iclr.cc virtual 站的 decision 字段为准。
- **ICLR 2027 投稿**：仍在评审中，不属于“已录用名单”，本次未扫描。原目录中 tier = UR 的行属于这一类。
- **arXiv API**：中途触发 429 限流。ChiDeK、MolEditRL、NextHAM、OrbEvo、ATOM、SmellNet、Battery Fault、KinFormer、SOO-Bench、ECD、BatteryML 只以 ICLR 官方摘要为准。摘要没有的规模或最好结果均填 null。
- **化学子集未能确认的**：ScholScan（*Not Search, But Scan*，13 个自然科学领域）、LiveXiv、ScImage。已确认不含化学的：SciTS（12 个领域里没有化学）、Zebra-CoT，在 InnoGym 全文中也未找到化学。
- **可用性未核实的**：KinFormer 数据、SCI-VerifyBench（arXiv 注明项目仍在进行）、MRMR、ChiDeK、MolEdit-Instruct、TG80、ECHO-Chem、Materials-HAM-SOC、Kaleidoscope。
- **明确排除的非化学科学基准**：InverseBench、Open-CK（火灾 CFD）、PhysPDE、HSG-12M（非厄米物理）、CMT-Benchmark、LRIM、NewtonBench、CMPhysBench；后两项已在目录中。
- **只被使用、不是 ICLR 提出的经典数据集**：QM9、MD17/rMD17、MD22、OC20、MP-20、GEOM、USPTO-50k、PCQM4Mv2、Molecule3D、∇²DFT 等，没有逐个列出。其中 MD22、Molecule3D、∇²DFT 不在目录中，但都不是 ICLR 首发。
- **超出范围的约 31 项**（生物、药物、蛋白、毒性、危险物质）只计数，没有核对细节。
