# A 补遗：NeurIPS（主会 + Datasets & Benchmarks / Evaluations & Datasets），2023–2026 化学 benchmark 覆盖审计

> 范围：只看化学（含带化学子集的全科学 benchmark）。生物、药物发现、蛋白/配体、毒性、危险物质类只计数，不展开。
> 机器可读版：`A_addendum_neurips.json`（39 行，字段与 `02_digest/*.rows.json` 的 benchmarks 行一致，已用 Python 解析校验）。

## (a) 覆盖的会议年份与名单来源

| 年份 | 来源 | 唯一标题数 | 其中（按 sourceurl） | 摘要 |
|---|---|---|---|---|
| 2023 | 本次下载 neurips.cc 官方 `neurips-2023-orals-posters.json` | 3,584 | 主会 3,285 条事件、D&B 332 条 | 全部自带 |
| 2024 | 本次下载 `neurips-2024-orals-posters.json`（与旧缓存 `neurips.cc_virtual_2024_papers.html` 的 4,538 个 poster 一致） | 4,538 | 主会 4,096、D&B 470 | 全部自带 |
| 2025 | 本次下载 `neurips-2025-orals-posters.json`（与旧缓存 2025 papers 页一致） | 5,858 | 主会 5,364、D&B 504、Position 43 | 全部自带（缺 1 条） |
| 2026 | 旧缓存 `a8a/neurips-2026-orals-posters.json`（无摘要）+ 本次从 neurips.cc 2026 poster 页抓取 2,610 篇候选的摘要 | 9,110 | 主会 8,009、E&D 985、Position 142 | E&D 全部 985 篇、主会按 topic/标题筛出的候选共 2,610 篇有摘要 |

合计扫描 23,090 个唯一标题。下载文件在 `scratchpad/audit_neurips/dl/`，脚本在 `scratchpad/audit_neurips/scripts/`，均以 `python3 -I` 运行，下载内容只当数据处理。

**筛选方法**：

1. 第一轮用一组化学强词做筛选（chem、molecul、retrosynth、catalys、spectroscop、NMR、crystal、materials、polymer、DFT、electrolyte、battery、adsorption、zeolite、MOF、SMILES、laboratory、interatomic、solvent、XRD、Raman、USPTO 等），作用于标题和摘要。另外两类条目也保留：一是标题带科学类词（science、olympiad、STEM、discovery、experiment、lab）且标题或摘要带 benchmark/dataset 词的；二是 D&B/E&D 中摘要出现任一化学强词的。
2. 第二轮补查全科学类条目：MMLU、multi-discipline、subjects、graduate-level 等词，再加上 D&B/E&D 摘要中出现 chemistry 的。
3. 2026 年的 E&D 标题全部人工通读；主会标题则按 Chemistry/Physics topic 或化学词人工通读。抓到摘要后再按“化学词 ≥2 且有介绍数据集/benchmark 的句式”复筛一遍。
4. 人工阅读后，只保留引入或核心使用化学相关数据集、benchmark 或评测环境的条目。
5. 与 18 个 rows 文件中 889 条 benchmark 名称做宽松匹配（忽略大小写和标点，用子串匹配），再逐条人工复核。

**核实方式**：所有缺失项都在 NeurIPS 官方虚拟站数据中核对过标题、轨道和录用结论（poster/spotlight），摘要来自同一官方数据或 2026 poster 页。2023/2024 的 URL 指向 proceedings.neurips.cc，2025/2026 的 URL 是官方列表给出的 OpenReview forum。2023–2025 的条目另外用 arXiv API 按标题核对了 arXiv 注释（例如 "Accepted by NeurIPS 2023 D&B"）。MMLU-Pro 化学题数（1,132）和 C-Eval 化学科目题数（224/172/185）取自 HuggingFace datasets-server 的统计接口。

**结果**：在化学范围内共找到 92 个 NeurIPS 2023–2026 的数据集/benchmark 条目。其中 53 个已在目录中，39 个缺失。另有 54 个范围外条目只计数：2023 年 6、2024 年 11、2025 年 13、2026 年 24，涉及生物、药物、蛋白/配体、毒性、危险物质。

已在目录中的 53 个（便于对照）：
- 2023：ChemLLMBench、Tartarus
- 2024：Multimodal Spectroscopic Dataset、MolPuzzle、MassSpecGym、SciCode、SciInstruct、DiscoveryWorld、OlympicArena
- 2025：ChemX、MolVision、CheMixHub、MLIP Arena、FGBench、ChemCoTBench、BOOM、SciArena、SuperGPQA、KnowMol、LabUtopia、SFE、ChemPile、ether0、ChefNMR 数据、MOOSE-Chem2、ChemOrch
- 2026：RamanBench、ZeoBench、RxnOptBench、CompleteRXN、MLIP compositional generalisation、InformedXRD、OPAL-Bench、BEAKER、Beyond Accuracy（hypothesis-driven experiment planning）、TasteBench、MOOD、MaterialsSaddles、ChemCost、CME-SpectrumBench、NMO、SC³、B-XAIC、URSA、Process-Level Evaluation of LLM Discovery Agents、Agent4Sci、SciResearchBench、ProSearch、SCHEMA、Frontier-Eng、ChemDiffAgent benchmark、MechParser、MatCurvs

## (b) 缺失条目（39 个）

相关性：core_candidate / secondary / case_study / avoid。轨道：D&B = Datasets & Benchmarks，E&D = Evaluations & Datasets。

| # | 名称 | 会议·轨道 | 子领域 | 规模（摘要所载） | 相关性 | 一句话 |
|---|---|---|---|---|---|---|
| 1 | QH9 | 2023 D&B | quantum_compchem | 130,831 个几何构型 + MD 轨迹 | avoid | 哈密顿矩阵回归，只能当代理 oracle 的数据源 |
| 2 | QM1B | 2023 D&B | quantum_compchem | 10 亿条 DFT 样本 | avoid | 预训练数据，不是评测 |
| 3 | MLFF semiconductor benchmark（SiN/HfO2） | 2023 D&B | materials | 2 个 DFT 数据集、10 个 MLFF、6 个指标 | avoid | 势函数精度评测 |
| 4 | M²Hub | 2023 D&B | materials | 9 个数据集、56 个任务 | avoid | GNN 材料工具箱 |
| 5 | Geom3D | 2023 D&B | other | 46 个数据集 | avoid | 几何表示学习对比 |
| 6 | MOLGRAPHEVAL | 2023 D&B | other | 三组 probing 任务 | avoid | 分子图嵌入探针 |
| 7 | 分子表示学习 scaling law 研究 | 2023 D&B | other | 4 个维度、7 种剪枝 | avoid | 经验研究 |
| 8 | RMechRP 自由基机理 benchmark（基于 RMechDB） | 2023 主会 | mechanism | RMechDB 自由基基元步（数据库本身发表于 JCIM） | secondary | 可精确匹配的机理箭头任务，分布在 USPTO 之外 |
| 9 | GAUCHE | 2023 主会 | reaction_conditions_yield | GP 核库 + 反应优化示例 | secondary | 反应优化臂必须跑赢的 BO 基线来源 |
| 10 | Kohn-Sham 电荷密度体相催化剂数据集 | 2023 主会 | catalysis | 二元/三元体相催化剂 | avoid | 与催化相关，但只是 DFT 加速代理 |
| 11 | C-Eval（化学科目） | 2023 D&B | science_general | 化学测试题 581 道 | avoid | 中文考试回忆题，大概率已接近天花板 |
| 12 | ∇²DFT | 2024 D&B | quantum_compchem | 分子数约为 nablaDFT 的 2 倍，构象数约 3 倍 | avoid | NNP benchmark |
| 13 | SuperCon3D | 2024 D&B | materials | 晶体结构 + 实验 Tc | avoid | 凝聚态性质数据 |
| 14 | GeSS | 2024 D&B | other | 30 种设定 | avoid | GNN 分布外泛化 |
| 15 | MMLU-Pro（化学类） | 2024 D&B Spotlight | science_general | 化学题 1,132 道（共 12,032） | secondary | 审稿人熟悉的迁移/健全性对照臂 |
| 16 | MR-Ben（含化学子集） | 2024 主会 | science_general | 5,975 题 | secondary | 找推理链中的错误，对应 critic/verifier 模块 |
| 17 | MKG 材料知识图谱 | 2024 主会 | materials | 16.3 万节点、73.2 万边 | secondary | 可直接作为主动检索的结构化底座 |
| 18 | Retrieval-Retro 按年份划分的无机逆合成 benchmark | 2024 主会 | retrosynthesis | 时间划分（规模未载） | secondary | 最接近“催化剂合成规划”的 NeurIPS 协议 |
| 19 | EDBench | 2025 D&B | quantum_compchem | 330 万分子的电子密度 | avoid | 电子结构代理数据 |
| 20 | NoBOOM | 2025 D&B | other | BASF 生产装置 + 实验室/中试装置的时序数据 | avoid | 化工过程异常检测 |
| 21 | RoFt-Mol | 2025 D&B Spotlight | other | 8 种微调方法 | avoid | GNN 微调研究 |
| 22 | The Catechol Benchmark | 2025 D&B | reaction_conditions_yield | >1,200 个连续工艺条件的瞬态流动产率数据 | secondary | 真实实验数据，可做溶剂优化 campaign 的查表 oracle |
| 23 | CSP benchmark 修正（carbon-24 去重、按多晶型划分、METRe/cRMSE） | 2025 D&B | materials | 修订后的数据集与划分 | avoid | 修正晶体生成评测 |
| 24 | BMMR（含化学学科） | 2025 D&B | science_general | 10 万题（Eval 2 万） | secondary | 上海 AI Lab / ECNU 合作的多学科数据集，带过程 verifier |
| 25 | ModuLM | 2025 D&B | other | 5 万种模型配置 | avoid | 模型拼装框架 |
| 26 | GeoMix 电解液 benchmark（CALiSol/DiffMix 增强版） | 2025 主会 | materials | 两个电解液数据集 | avoid | 混合物电导率回归 |
| 27 | MMMG（含化学学科） | 2025 D&B | science_general | 4,456 对图文 | avoid | 文生图知识图示 |
| 28 | Omni-Mol 指令数据 | 2025 主会 | general_chem_qa | 16 个任务、140 万样本 | avoid | 训练数据，不是评测 |
| 29 | ActiveSciBench-Chem（LLM-AutoSciLab） | 2026 主会 | other | 57 个酶动力学定律发现任务 | secondary | 有预算约束的主动实验闭环，有符号真值，最佳 35.1% |
| 30 | RetroTrim 目标集 + 专家评审协议 | 2026 主会 | retrosynthesis | 32 个新的类药目标 | secondary | 考虑幻觉、由化学家评审路线质量 |
| 31 | Olfactory Perception (OP) benchmark | 2026 E&D | general_chem_qa | 1,010 题，名称/SMILES 双格式 | secondary | 检验模型是否真从 SMILES 推理，最佳 64.4% |
| 32 | STEPSTEM（含化学） | 2026 主会 | science_general | 283 道研究生水平题 | secondary | 步骤级评分，最佳 38.29% |
| 33 | MaterialsPilot 任务集 | 2026 主会 | catalysis | 4 类复杂原子结构构建任务 | case_study | 语言到催化活性位结构的构建，带执行反馈；完全成功率从 22% 提到 66% |
| 34 | AET-Bench | 2026 E&D | materials | 755 个样本 | avoid | 原子电子断层重建评测 |
| 35 | BV4 Benchmark | 2026 E&D | spectra_structure_elucidation | 9 组 OES 光谱流 | avoid | 等离子/真空过程监测 |
| 36 | K12-Bench（K12-KGraph） | 2026 E&D | science_general | 23,640 题（含化学） | avoid | K-12 课程认知 |
| 37 | SLOT-IR 液相 IR 混合物解混 benchmark | 2026 主会 | spectra_structure_elucidation | MD 模拟光谱 | avoid | 专用模型的模拟数据 |
| 38 | IndustryCode（含 Chemical Mfg 行业） | 2026 E&D Spotlight | other | 579 个子问题 | avoid | 工业代码生成，化学只占小部分 |
| 39 | QT-Net 原子环境留出评测协议 | 2026 主会 | quantum_compchem | QM9 原子性质 | avoid | 原子性质的分布外评测 |

说明：
- 第 9、18、30、33、37 条对应的方法（GAUCHE 只在原始笔记中提到；Retrieval-Retro、RetroTrim、MaterialsPilot、SLOT-IR 已作为 methods 行入库）已有记录，但它们附带的数据或评测协议没有作为 benchmark 行入库，所以算缺失。
- 第 29 条只出现在旧调研的 dropped 列表里。
- TagBO（2026 主会 spotlight，上海 AI Lab）的“化学与材料配方”任务没有命名，也未作为独立 benchmark 发布，故未单列；该方法已在 methods 行中。

## (c) 哪些能当自我改进化学 agent 的主 benchmark？

**结论：缺失项里没有能取代目录现有主候选的条目。** 目录已收录 NeurIPS 上面向 LLM/agent 的化学主 benchmark，包括 ChemCoTBench、RxnOptBench、ChemCost、BEAKER、LabUtopia、ether0、MolPuzzle、MassSpecGym、URSA、SC³ 等。漏掉的主要是三类：
1. 2023–2025 年 D&B 中面向 GNN/势函数的数据集（第 1–7、12–14、19–21、23、25 条），只能作为工具或 oracle 的数据源；
2. 带化学子集的全科学 benchmark；
3. 嵌在主会方法论文里的小型评测件。

可以补进实验设计的有以下几项，都定位为辅助臂，不当 headline：

- **ActiveSciBench-Chem（第 29 条）**：这是缺失项中与“经验积累 + 主动检索/实验”最契合的一条。理由有三：任务是有预算约束的闭环实验选择，真值是符号形式的动力学定律，可精确判分；57 个同构任务天然可以排成流，方便衡量“越做越快”（查询次数、准确率随任务序号的曲线）；当前最佳只有 35.1%，余量大。风险有三：嵌在方法论文中，数据是否公开尚未确认；酶动力学偏生物化学，需要先与团队确认是否算在本轮的化学范围内；规模小。建议作为“主动实验效率”辅助臂；若数据已公开，可作为 headline 的补充证据。
- **The Catechol Benchmark（第 22 条）**：T3 会议上少见的真实实验、连续条件产率数据，可以改造成溶剂选择优化 campaign，按查询预算比较 agent 与 GAUCHE/BO 基线。只有单一反应体系、没有 LLM 基线，因此适合作为 campaign 臂或案例，不适合做 headline。
- **Retrieval-Retro 年份划分（第 18 条）**：无机前驱体集合预测，有时间划分，已有 RECIPE（Combo@1 71.93）等强基线。它与催化剂合成规划最接近，适合检验“检索 + 经验”是否在时间外推上带来增益。不过它不是 LLM 原生任务，需要自建 agent 协议。
- **MMLU-Pro 化学 1,132 题（第 15 条）与 MR-Ben 化学子集（第 16 条）**：前者用于证明方法不损害、并能迁移到通用化学推理；后者用来单独评估 critic/verifier 模块的找错能力。
- **RMechDB 自由基机理 benchmark（第 8 条）**：可精确判分，分布在 USPTO 之外，可以作为机理推理臂，与目录中的 oMeBench、FukuyamaBench 等互补。

其余条目对 ChemHarness 只算背景或工具来源。

## (d) 未能核查的部分

1. **OpenReview 不可用**：api2.openreview.net 和 openreview.net/forum 都返回 403 / ChallengeRequiredError（人机验证），我按规则没有绕过。因此无法阅读审稿意见、全文 PDF、补充材料和许可证。表中规模、指标、最佳成绩只取官方摘要和 arXiv 摘要中写明的内容，摘要没写的填 null。
2. **2026 主会摘要不全**：8,009 篇中只抓了按 topic/标题筛出的候选摘要（与 E&D 合计 2,610 篇），其余约 6,000 篇只按标题和 topic 筛查。只在摘要里提到化学数据集的主会方法论文可能有遗漏。
3. **arXiv 按标题没找到 4 篇**：MLFF semiconductor、M²Hub、SuperCon3D、NoBOOM。这几条只依据 proceedings 或官方摘要。
4. **待核实的细节**：MMMG、BMMR、MR-Ben、STEPSTEM、IndustryCode 的化学子集占比未核实。The Catechol Benchmark 和 ActiveSciBench-Chem 是否公开、以何种许可发布也未核实。C-Eval 和 MMLU-Pro 当前前沿模型在化学部分的分数未查。
5. **NeurIPS workshop 不在本组范围内**：AI4Mat、AI4Science 等未扫描。
6. **两个 rows 文件缺失**：目录中没有 `bench_synthesis.rows.json` 和 `chem_oracles_tools.rows.json`，这两组的 benchmark 名称无法从 rows 载入。我改为在 `01_raw_nobio/` 对应的 md 中检索候选名称；其中 `bench_synthesis.md` 提到了 RMechDB（以 JCIM 数据库身份）、Retrieval-Retro 和 RetroTrim（作为方法），但没有把第 8、18、30 条的 NeurIPS 评测协议列为 benchmark 行；上表其余条目在这两份原始笔记中都没有出现。
