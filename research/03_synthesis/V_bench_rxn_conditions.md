# 核查报告：rxn_conditions 家族（LLM 反应条件推荐与优化）

核查日期：2026-11-25。核查人：独立核查代理（只读核查，未下载任何数据压缩包，未执行任何仓库代码）。
核查对象：RxnOptBench（NeurIPS 2026 Evaluations & Datasets）、ChemMAS 评测集（ICLR 2026）、HiRes（arXiv 2605.21420）评测。
方法：逐一打开 arXiv 摘要页与 HTML 全文、NeurIPS / ICLR 虚拟会议页、OpenReview 搜索 API（`api2.openreview.net/notes/search`，可读评审正文；`notes?forum=` 与 PDF 端点返回人机验证页，未尝试绕过）、GitHub 仓库 HTML 与 raw 文件（README、LICENSE、评测脚本源码、元数据 JSON）、Hugging Face 数据集卡与 API 元数据。HF 上 RxnOptBench 的数据文件需登录并接受协议，未登录，故未读到任何真实题目行。

---

## 1. RxnOptBench

### 1.1 发表状态
- 论文：RxnOptBench: Benchmarking LLMs for Reaction-Condition Optimization in Organic Methodology；作者 Lingli Ge … Jiang Wu, Yuqiang Li, Conghui He；arXiv v1 2026-09-29，至今只有 v1；arXiv comment 为 "Accepted to NeurIPS 2026 (Evaluations & Datasets Track)"。https://arxiv.org/abs/2610.02242
- OpenReview 记录 nRZPOomuFO 的 venue 字段为 "NeurIPS 2026 Evaluations and Datasets Track poster"，venueid 为 `NeurIPS.cc/2026/Evaluations_and_Datasets_Track`，并已有 Camera_Ready_Revision 邀请。https://api2.openreview.net/notes/search?term=RxnOptBench
- NeurIPS 2026 E&D 列表页收录该文；海报页为 Wed, Dec 9, 2026，Hall 1-4 #S1818，链接到 GitHub 仓库。https://neurips.cc/virtual/2026/events/evaluations-datasets-2026 ；https://neurips.cc/virtual/2026/poster/139063
- 结论：已接收（NeurIPS 2026 E&D poster），确认。注意：会议页上的摘要（camera-ready）与 arXiv v1 摘要不同：前者写明 "MC subsets match chemical candidate sets across precedents/no-precedents variants, with candidate-order limitations disclosed; FIB cohorts are compared descriptively"，并称 "We also release extraction/construction code"；arXiv v1 则说构建代码不公开。camera-ready PDF（openreview.net/pdf?id=nRZPOomuFO）被人机验证拦截，未能读到。https://neurips.cc/virtual/2026/poster/139063 ；https://arxiv.org/html/2610.02242v1
- 公开评审分数 4 / 5 / 5（3 份）。评审意见包括：FIB 合法条目率低（评审给出 49.8%，质疑是格式错误还是化学错误）；乘积型效用函数未必反映化学家的判断，ee 符号的处理可能有误；未做重复运行；提交版未打乱选项顺序；缺少可直接使用的代码包。https://api2.openreview.net/notes/search?term=RxnOptBench （notes zyPLBqAXj4, wY7GTG0L4p, iXG6E6gN1w）

### 1.2 数据与代码的可得性、许可
- 代码：GitHub `SII-gelingli/RxnOptBench`，MIT（`LICENSE`、`CITATION.cff` 为 MIT）。仓库含独立评测脚本（`evaluation/evaluate_multiple_choice.py`、`evaluate_fill_in_blank.py`、`common_v6.py`）、6 个 prompt 模板、题目构建脚本、可用的抽取阶段与审核界面、离线校验脚本；不含任何真实题目。全部 5 次提交都在 2026-11-01；release 为 `v0.2.6-code-preview` 与 `v0.2.6-target-policy`，README 另提到早期 tag `v0.2.5-eval-only`。https://github.com/SII-gelingli/RxnOptBench ；https://github.com/SII-gelingli/RxnOptBench/releases ；https://github.com/SII-gelingli/RxnOptBench/commits/main
- 数据：HF `SII-gelingli/RxnOptBench-final`，`gated: auto`，即接受协议后自动批准；创建于 2026-11-01，共 1,348 个文件，约 199 MB，上月下载 6,448 次；匿名访问返回 401。https://huggingface.co/api/datasets/SII-gelingli/RxnOptBench-final ；https://huggingface.co/datasets/SII-gelingli/RxnOptBench-final
- 数据许可：RxnOptBench Noncommercial Research License v1.0（2026-11-01）。只许非商业科研使用，明确排除 "commercial model training or evaluation" 和付费服务；只能与同样接受协议的研究者共享；禁止发布不受限的镜像；必须标注版本与修改。https://github.com/SII-gelingli/RxnOptBench/blob/main/LICENSE-DATA.md ；https://github.com/SII-gelingli/RxnOptBench/blob/main/LICENSE_SCOPE.md
- 公开内容（HF 卡）：8 个冻结测试子集共 4,773 题（JSON / JSONL / TSV.gz）；777 份审核后的支撑记录（来自 232 个来源中的 220 个，去掉了自由文本字段）；12 个模型 × 8 个任务的存档输出；3 次 DeepSeek 完整重复运行；`metadata/`（来源、改动清单、评分重算、uniform-random 基线）；`analysis/`（包括每张表的化学分类结果 `analysis/chemical_coverage/formal_v2/outputs/final_results_human_reviewed.jsonl`）。https://huggingface.co/datasets/SII-gelingli/RxnOptBench-final ；https://huggingface.co/api/datasets/SII-gelingli/RxnOptBench-final
- 未公开：OCSR 模型及其后处理、源 PDF、SI、页面图片、自动抽取草稿与编辑历史；用 777 份记录无法精确重建 4,773 题，README 写明 "Exact construction lineage remains unresolved"。https://github.com/SII-gelingli/RxnOptBench/blob/main/docs/REPRODUCIBILITY.md

### 1.3 规模、子任务、划分与可用作 key 的化学元数据
- 共 4,773 题 = 3,911 MC + 862 FIB，来自 552 张筛选表、232 篇论文、16 种期刊。8 个子集如下：MC single_var 1,039；MC all_var 552；single_var_precs 850；all_var_precs 310；single_var_precs_paired 850；all_var_precs_paired 310；FIB all_blank 552；all_blank_precs 310。https://arxiv.org/html/2610.02242v1 （Table 1）
- 配对设计：`*_precs` 与 `*_precs_paired` 两题的选项空间、答案与评分完全相同，区别只在是否附上 2–5 条 precedent。precedent 是同一张表中低到中产率的行，最优行不给，FIB 中 precedent 组合会从合法答案中剔除。可见 precedent 是表内数据，不是从其他文献检索来的。https://arxiv.org/html/2610.02242v1 （§3.5、附录 F、G）
- 全部为测试集，没有 train / dev。Croissant RAI 字段写明 "All eight subsets are test-only … no disjoint training/validation split"。https://github.com/SII-gelingli/RxnOptBench/blob/main/metadata/croissant.json
- 题目级字段（来自 `metadata/record_schema.json`）：`id`、`parent_table_id`、`meta.doi`、`meta.source_file`、`main_product_smiles`、反应物与产物的名称加 SMILES、恒定条件、最多 26 类条件轴（catalysts、ligand、solvents、reagents、temperature、time、atmosphere、light、电化学字段等）、`legal_combinations`（每个观测行的 yield / ee / dr / rr 与相对分）。题目记录本身没有反应类别字段。https://github.com/SII-gelingli/RxnOptBench/blob/main/metadata/record_schema.json
- 表级化学标签：在受控的 analysis 文件中，每张表有 `primary_transformation`（20 个互斥类，如 CROSS_COUPLING、C_H_FUNCTIONALIZATION、CYCLOADDITION 等）、`bond_changes`、`energy_sources`（热、光、电、机械化学）、`catalyst_classes`（过渡金属、有机催化、Lewis 酸、BIOCATALYSIS 等）和 `radical_mechanism`。这些标签由两遍盲标的 Gemini-3.1-Pro-Low 加字段级裁定产生；最大的类占 16.7%（约 92 张表）。另有 341 个唯一产物、232 个 Bemis–Murcko 骨架。分类字段名取自公开脚本，文件内容因需授权未读到。https://github.com/SII-gelingli/RxnOptBench/blob/main/analysis/chemical_coverage/formal_v2/scripts/generate_appendix_coverage.py ；https://arxiv.org/html/2610.02242v1 （附录 C）
- 范围排除：taxonomy 中有 BIOCATALYSIS 催化类别（表数未知）。按本项目范围规则应剔除这类表；未见危险物质类子集。https://github.com/SII-gelingli/RxnOptBench/blob/main/analysis/chemical_coverage/formal_v2/scripts/generate_appendix_coverage.py

### 1.4 评分
- 完全基于规则、确定性，不用 LLM 评审。每个观测行的效用为 effective = yield · f_enantio · f_dr · f_rr，再按候选集最优值归一化为 r_q ∈ [0,1]。MC 报告 Acc（是否命中并列最优）与 Score（平均 r_q）。FIB 要求输出的完整条件组合与某个观测行一致才算 Hit；Strict = 命中最优行数 / 全部提交数；Score|Hit 只在 Hit 上取平均。https://arxiv.org/html/2610.02242v1 （§3.4 式 1–5）
- 评测脚本只做整数索引比对和查表，不做任何模型调用。https://github.com/SII-gelingli/RxnOptBench/blob/main/evaluation/evaluate_multiple_choice.py ；https://github.com/SII-gelingli/RxnOptBench/blob/main/evaluation/evaluate_fill_in_blank.py
- 注意 1：两个独立脚本都只在预测与数据集的 id 交集上计算，缺失的题不计入分母，因此必须自己保证 full-N。FIB 脚本输出的 `best_hit_rate_among_scored` 以 Hit 为分母，不等于论文的 Strict（论文以全部提交为分母）。https://github.com/SII-gelingli/RxnOptBench/blob/main/evaluation/evaluate_fill_in_blank.py
- 注意 2：现行的 gold 版本是 `0.2.6-target-policy`。凡没有人工核实的组分–目标映射的 dr/rr 轴，一律不计分；全部 65 个"表 × 轴"组合都被排除，effective 与 gold 也据此重算。论文 Table 2 对应的是历史快照 `submitted_v0.2.4`，新旧分数分别存于 `metadata/scoring/table2_old.tsv` 与 `table2_target_policy.tsv`（受控文件，未读到）。https://github.com/SII-gelingli/RxnOptBench/blob/main/metadata/croissant.json ；https://huggingface.co/api/datasets/SII-gelingli/RxnOptBench-final
- 论文自述一处维护性差异：ChemLLM 的 FIB Strict 印刷值为 6.6%，按保留的预测重算为 5.3%。https://arxiv.org/html/2610.02242v1 （附录 D）；https://github.com/SII-gelingli/RxnOptBench

### 1.5 已发表数值（no-precedents 子集，历史快照 v0.2.4）
- Uniform random：MC_single 36.5% / 0.669；MC_all 17.8% / 0.540；FIB Hit 28.1%、Strict 5.9%、Score|Hit 0.540。https://arxiv.org/html/2610.02242v1 （Table 2）
- Claude-Opus-4.7：48.6% / 0.764（MC_single）；36.8% / 0.725（MC_all）；FIB 44.4 / 14.3 / 0.683。Gemini-3.1-Pro：46.8 / 0.760；35.0 / 0.709；FIB Hit 49.6（最高）/ 15.0 / 0.675。GPT-5.5：45.4 / 0.754；32.4 / 0.674；FIB 49.1 / 16.1（Strict 最高）/ 0.699。DeepSeek-V4-Pro：44.6 / 0.745；32.4 / 0.676；FIB 47.5 / 13.6 / 0.672。化学专用 LLM：ChemLLM 36.1 / 20.7，ChemDFM 36.7 / 20.5，ChemVLM 41.4 / 23.6。https://arxiv.org/html/2610.02242v1
- Precedent 效应：附录 G 正文写明，precedent 使前沿模型的 MC_single Acc 提高 +13–18 pp，而在 MC_all 上中性或为负。逐模型 Δ 只在 Fig. 4–5 中给出。https://arxiv.org/html/2610.02242v1 （附录 G，M3）
- 运行设置：temperature 0，单次运行，没有 seed 方差。仓库文档写明正式运行的通用配置为 "reasoning mode `none`"、max output 2048；论文则称 Gemini 用的是 "thinking variant"，两处说法不一致。可以确定的是，前沿模型的分数不是在完整推理模式下取得的。https://github.com/SII-gelingli/RxnOptBench/blob/main/docs/MODELS_AND_RUNTIME.md ；https://arxiv.org/html/2610.02242v1 （§3.6）
- 人类基线：无（全文未找到）。https://arxiv.org/html/2610.02242v1
- Agent / 检索 / 记忆系统的结果：arXiv 全站检索 "RxnOptBench" 只返回原文 1 篇；OpenReview 检索除原文及其评审外没有其他记录。暂无任何 agent 或 memory 基线。https://arxiv.org/search/?query=RxnOptBench&searchtype=all ；https://api2.openreview.net/notes/search?term=RxnOptBench

### 1.6 余量、饱和与污染
- 余量大：MC_all 最好成绩比随机高 19 pp，FIB Strict 最高只有 16.1%。MC_single 的选项数很少（随机即 36.5%），Score 被压在 0.669–0.764 区间，所以应报告相对随机的增益和 Acc，不宜只报 Score。https://arxiv.org/html/2610.02242v1
- 污染：作者明确 "we do not claim a contamination-free evaluation"。HF 卡现已改口，承认来源包括 "publisher-confirmed 2026 first publications; they are not asserted to be exclusively 2025 first publications"，与论文"仅 2025"的说法冲突。https://arxiv.org/html/2610.02242v1 （附录 B.2）；https://huggingface.co/datasets/SII-gelingli/RxnOptBench-final
- 联网可得：题目 id 中直接含 DOI（例如 `10_1002_anie_202416132_si_5_table_0_q1_ref`），而答案就是原文筛选表中的最优行。只要 agent 能联网检索或看到 id，就可能直接查到答案。https://arxiv.org/html/2610.02242v1 （附录 F.1）
- 前沿模型是在 reasoning 关闭的设置下测的，开启思考的新一代模型可能明显更高，余量需要我们自己重测。https://github.com/SII-gelingli/RxnOptBench/blob/main/docs/MODELS_AND_RUNTIME.md

### 1.7 任务流（task stream）适配
- 粒度：552 张表对应 4,773 题，平均每表约 8.6 题；同一张表的 MC_single、MC_all、FIB、precs 及其 paired twin 共用观测行，有的连答案都相同。如果把前一题的 gold 或反馈写进记忆，后面同表的题就近乎泄题。流的单位必须是表或论文：每张表只放一种题型，或者同表的题放在同一个 episode 内、不回写 gold；划分要按 DOI（232 篇，约 2.4 表/篇）而不是按题。https://arxiv.org/html/2610.02242v1 （Table 1、§3.5）；https://github.com/SII-gelingli/RxnOptBench/blob/main/metadata/croissant.json （`parent_table_id`）
- 排序与留出：可以按发表时间（DOI 元数据）、期刊排序。留出族可用 `primary_transformation`（20 类）、`catalyst_classes`、`energy_sources`（例如留出光化学或电化学），也可以用产物骨架。这些标签都在受控 analysis 文件里，接受协议后即可使用。https://github.com/SII-gelingli/RxnOptBench/blob/main/analysis/chemical_coverage/formal_v2/scripts/generate_appendix_coverage.py
- 记忆的 key：反应物 / 产物 SMILES 可用来算 DRFP 或差分指纹（题中是否带原子映射未知）；此外还有条件轴的名称和取值、反应类别、催化类别。同一篇论文内的多张表通常是同一反应体系，必须整篇留出。
- 反馈：评分确定且连续，r_q 可以直接作为记忆的回报信号。但协议必须写明是"在线评测"，因为没有独立的训练集。

### 1.8 一次完整评测的成本（粗估）
- 假设：prompt 约 0.6–1.2k 输入 tokens（附录 F 的样例约 500–900 tokens），直接作答时含思考约 1.5k 输出 tokens；harness 模式（检索 + 记忆上下文 + 1–2 轮工具调用）每题约 12k 输入、3k 输出。价格按 Claude Opus 5.5 $4/$20、Sonnet 5.5 $2/$10、Haiku 5.5 $0.10/$0.50（每百万 tokens）计；GPT / Gemini 价格未核实。
- 全量 4,773 题：直接作答，Opus 约 $160、Sonnet 约 $80；harness 模式，Opus 约 $500、Sonnet 约 $260、Haiku 约 $13。
- 3 个 backbone × 3 个 seed × 约 5 个配置（全系统 + 4 个消融）约 45 次全量 pass，量级 $1–2 万。改用"每表一题"的流（MC_all + FIB 约 1,100 题）可降到约 1/4。

### 1.9 陷阱
1. 版本不稳：v0.2.6-target-policy 改了 gold，论文 Table 2 是旧快照。必须写明版本，并在同一版本上重跑所有基线。
2. 存档预测中的 FIB 响应文本是经"候选索引还原"派生的文件；HF 卡明确说，它无法证明模型当时实际看到的是哪种顺序。旧数值的可比性有疑问，基线应当自己重跑。https://huggingface.co/datasets/SII-gelingli/RxnOptBench-final
3. 只能看到筛选表中公开的行：论文给出 5,451 行，现发布版的并集只有 4,768 个观测行，254 张表的行不全。"最优"只是在已公开行中最优。https://github.com/SII-gelingli/RxnOptBench/blob/main/metadata/croissant.json
4. 许可：非商业，不得镜像。由测试记录派生的记忆库或技能库不能随论文公开，只能发给已接受协议的人，或者只公开代码。若团队属商业机构，需另行确认 "commercial model training or evaluation" 条款是否适用。
5. 竞争：作者团队（上海 AI Lab / SII）同时有 ChemBOMAS 等条件优化 agent，很可能抢先发布 agent 结果。
6. 联网泄题：要么禁用开放网页检索，要么屏蔽来源 DOI，并对 agent 隐藏题目 id。
7. 评测脚本对缺失预测的处理与 FIB Strict 的分母（见 §1.4）。
8. 单次运行、temperature 0：我们自己必须报告多 seed 与置信区间。

### 1.10 结论：headline（有条件）
理由：这是本家族唯一一个同时满足 T3 已接收、数据和评测代码已发布（受控但自动批准）、评分确定、余量大、带表级化学族标签的基准。前提条件：(i) 固定使用 v0.2.6-target-policy，自行重跑无记忆基线（开启思考）；(ii) 以表 / DOI 为单位构建流，并按反应类或能量来源留出；(iii) 禁止联网检索原文，隐藏 id；(iv) 记忆语料不得包含 HF 上的 reviewed_data，那就是测试题的来源表；(v) 同时报告 Acc、相对随机的增益和 full-N。

---

## 2. ChemMAS 评测集（ICLR 2026）

### 2.1 发表状态
- From What to Why: A Multi-Agent System for Evidence-based Chemical Reaction Condition Reasoning；arXiv v1 2025-09-28，v2 2026-03-26；comment 为 "Accepted by ICLR 2026"。https://arxiv.org/abs/2509.23768
- OpenReview Rh72R0VXPS 的 venue 为 "ICLR 2026 Poster"；ICLR 海报页标题一致。公开评审分数 4 / 8 / 8。https://api2.openreview.net/notes/search?term=ChemMAS%20reaction%20condition ；https://iclr.cc/virtual/2026/poster/10009469

### 2.2 评测集与可得性
- 主评测集是私有数据：544,591 条反应，"Sourced from the internal database of an anonymous chemical research institution"，按 8:1:1 随机划分；输出槽为 catalyst1 / solvent1 / solvent2 / reagent1 / reagent2。未发布。https://arxiv.org/html/2509.23768v2 （§4.2、附录 F）
- 公开评测集是 ChemCoTBench 的 RCR 子集，共 90 题（10 种反应类型 × 9 题，催化剂、试剂、溶剂各 3 题），作为 OOD 检验。https://arxiv.org/html/2509.23768v2 （附录 F）。该子集在 HF `IDEA-AI4S/ChemCoTBench` 中对应 `chemcotbench/reaction/rcr.json`，MIT，gated auto。https://huggingface.co/api/datasets/IDEA-AI4S/ChemCoTBench
- 代码：论文 HTML 中没有仓库链接，GitHub 仓库搜索 "ChemMAS" 也未找到对应仓库。代码未发现公开。https://arxiv.org/html/2509.23768v2 ；https://github.com/search?q=ChemMAS&type=repositories
- 核查者的观察（推断，未确认）：544,591 恰好等于 USPTO-Condition 训练集的规模（HiRes 与 Parrot 给出的划分为 544,591 / 68,075 / 68,075），五个输出槽也与 USPTO-Condition 的 schema 相同。所谓"私有数据"可能就是 USPTO-Condition 训练集或其派生集；如果是，它实际是公开的专利数据，且污染严重。https://arxiv.org/html/2605.21420v1 （§4）；https://arxiv.org/html/2509.23768v2

### 2.3 评分
- Top-k Similarity：预测 SMILES 与真值在 Path、MACCS、Morgan 三种指纹上的 Tanimoto 平均值，取 top-k 中的最大值；无效 SMILES 记 0；不计立体信息（isomericSmiles=False）。该指标确定、基于规则，但很宽松，不是精确匹配。arXiv 摘要写的是 "Top-1 accuracy"，正文写的是 "Top-1 similarity"，前后不一。https://arxiv.org/html/2509.23768v2 （§4.1、附录 E）；https://arxiv.org/abs/2509.23768
- 解释性评估（Fig. 4）用了 LLM-Score 与人类标注对照，属于 LLM 评审，不是主指标。https://arxiv.org/html/2509.23768v2

### 2.4 已发表数值
- 私有集 Top-1 similarity：ChemMAS 在 catalyst 上 78.1，GPT-5 62.7，Gemini-2.5-Pro 63.4；ChemMAS 在 solvent1 上 85.4，reagent1 上 88.3。https://arxiv.org/html/2509.23768v2 （Table 2）
- ChemCoTBench-RCR 的 Top-1：ChemMAS catalyst 62.1、solvent 57.8、reagent 51.2；Gemini-2.5-Pro catalyst 45.6；GPT-5 solvent 44.1、reagent 40.1。https://arxiv.org/html/2509.23768v2 （Table 1）
- 关键限定：通用 LLM 不是直接作答，而是在 ChemMAS 自己多通道召回出的 5,000 个候选中排序。直接用 SMILES 提示时 Top-1 similarity 只有约 5%。https://arxiv.org/html/2509.23768v2 （附录，LLM 评测协议）
- ChemMAS 的各个 agent 由 Qwen3-8B-Instruct 经 SFT + GRPO 训练而来，不是冻结的 API 模型，与本项目"冻结 backbone"的协议不同。https://arxiv.org/html/2509.23768v2 （§3、§4）
- 评审指出：私有数据导致无法复现，召回库与测试集的重叠未说明，推理成本高。https://api2.openreview.net/notes/search?term=ChemMAS%20reaction%20condition

### 2.5 任务流适配、成本与陷阱
- 私有集无法获取，不能用于任务流。公开的 90 题太小（每类 9 题），只能做冒烟测试；运行成本可以忽略（不到 $5）。
- 陷阱：数据不可得；指标宽松，相似度高不代表条件正确；LLM 基线受 ChemMAS 候选池约束；随机划分、召回库可能含近重复；无公开代码，无法复现 ChemMAS 作为对比方法。

### 2.6 结论：sanity_only
主评测集不可得（对 headline 而言应当 avoid）。只有 ChemCoTBench-RCR 的 90 题可以作为 sanity check，或作为"条件推荐"格式的补充演示。ChemMAS 只能在相关工作中引用，不能作为可复现的基线。

---

## 3. HiRes（arXiv 2605.21420）评测

### 3.1 发表状态
- HiRes: Inspectable Precedent Memory for Reaction Condition Recommendation；arXiv v1 2026-05-20，只有一个版本，没有 venue comment 或 journal-ref。OpenReview 检索无记录。结论：预印本。https://arxiv.org/abs/2605.21420 ；https://api2.openreview.net/notes/search?term=Inspectable%20Precedent%20Memory%20Reaction%20Condition

### 3.2 评测集与可得性
- 使用 USPTO-Condition（Parrot）：680,741 条反应，划分 544,591 / 68,075 / 68,075；主槽词表为 53 个 catalyst、84 个 solvent、222 个 reagent 类，评测时另加 absent 类；训练集内有 19,748 组重复反应 SMILES。https://arxiv.org/html/2605.21420v1 （§4、附录）
- 数据：Parrot 仓库提供 USPTO_condition_final（Google Drive 链接）；代码为 MIT，README 未写数据许可。https://github.com/wangxr0526/Parrot
- HiRes 代码：论文中没有链接，GitHub 仓库搜索未找到。https://arxiv.org/html/2605.21420v1 ；https://github.com/search?q=HiRes+reaction+condition&type=repositories

### 3.3 评分与数值
- Top-k accuracy 精确匹配类标签，确定性；用配对 bootstrap 给出置信区间。HiRes-Top 的 Cat@1 / Sol@1 / Rea@1 = 0.929 / 0.534 / 0.530；REACON 为 0.924 / 0.504 / 0.500，RCR 为 0.929 / 0.502 / 0.497。https://arxiv.org/html/2605.21420v1 （Table 2）
- 87.0% 的测试 catalyst 为 None：恒预测 None 的先验即可得到 Cat@1 0.870，HiRes 只计有催化剂行时的 Cat@1 为 0.604。hybrid 检索比纯参数头在 solvent 上 +1.1、reagent 上 +1.0 Acc@1（95% CI 不含 0）。https://arxiv.org/html/2605.21420v1 （Table 3、§5.2）
- 没有任何 LLM 或 agent 结果，这是一篇 GNN + kNN 的模型论文，不是 LLM 基准。https://arxiv.org/html/2605.21420v1

### 3.4 适配、成本与陷阱
- 对 LLM agent 不合适：数据来自早于 2016 年的专利，所有前沿模型都可能见过；测试集有 68k 条，按 harness 模式全量跑一次约 $5k 以上（Opus 5.5 价格），必须抽样；需要把类别词表放进 prompt；catalyst 指标被 None 主导；作者自己承认没有做专利族级去重。
- 可用的元素：标签与 SMILES 可以算反应指纹，用来构造 kNN 先例记忆的非 LLM 基线；但 USPTO-Condition 没有自带反应类别。

### 3.5 结论：avoid
它是预印本，评测对象是 USPTO-Condition 分类任务，污染重，且没有 LLM 结果。最多引用其 kNN 先例记忆思路，作为 related work 或非 LLM 基线的参考。

---

## 家族结论

- 只有 RxnOptBench 能作为 headline：NeurIPS 2026 E&D 已接收，数据（HF，自动批准，非商业）与 MIT 评测代码已发布，评分确定，余量大，并有表级的反应类、催化类、能量来源标签，可以用来构造留出族。
- 用法：
  1. 锁定 v0.2.6-target-policy，在开启思考的设置下自行重跑无记忆基线；
  2. 以表 / DOI 为单位排成任务流，按 primary_transformation 或能量来源留出族，同一表的不同题型不跨 episode 回写 gold；
  3. 禁止联网检索原文，屏蔽 DOI，隐藏 id，记忆语料中排除 HF reviewed_data；
  4. 剔除 BIOCATALYSIS 表；
  5. 报告 Acc、相对随机的增益、Score、FIB Strict（full-N）以及 precedent 配对 Δ。
- ChemMAS 的公开部分（ChemCoTBench-RCR，90 题）只作 sanity check；HiRes 不用。
- 本家族只有一个可用基准，headline 不能只靠它，需要与其他家族的基准组合。

## 与此前调研不符之处

1. bench_design_opt / bench_agentic 写 RxnOptBench 是 "public test set + eval code"、"Test set and eval code released"。实际情况：测试集在 HF 上 gated，需接受非商业协议（自动批准），不是公开数据；只有代码是 MIT。shlab_chem_benchmarks 的描述是对的。
2. bench_chem_llm 写 "license 未定、research-use agreement"。该说法已过时：2026-11-01 起许可已定为 RxnOptBench Noncommercial Research License v1.0。
3. 多处写"仅用 2025 年首发论文"。HF 卡现已改为包含经出版社确认的 2026 年首发论文，"not exclusively 2025"。
4. bench_design_opt 提议把 RxnOptBench 的 "5,451 row-level records" 当作现成的检索语料。这些行正是测试题的来源表，用作检索语料就是直接泄题；而且现发布版的并集只有 4,768 行，777 份支撑记录也只是部分字段的导出。
5. bench_agentic 写 "pairs each question with and without literature precedents"。实际只有部分子集配对，而且 precedent 是同表的低到中产率行，不是检索来的文献先例。
6. 多处写"逐模型 precedent Δ 只在图中"。附录 G 正文给出了汇总：MC_single 上 +13–18 pp，MC_all 上中性或为负。
7. 调研把 Table 2 的数字当作现行成绩。它们是历史快照 v0.2.4，现行 gold 为 v0.2.6-target-policy（dr/rr 轴被排除）；而且正式运行的设置是 reasoning `none`、max 2048 tokens，前沿模型的分数可能被低估。
8. icml_bar 把 "49.8% legal entry rate" 标为未核实。该数字确实出现在评审 zyPLBqAXj4 的正文中；该评审打 4 分，另两位各打 5 分。
9. icml_bar 写 ChemMAS "rating 8 visible"。实际可见分数为 4 / 8 / 8，打 4 分的评审批评了私有数据与召回库重叠的问题。
10. 调研称 ChemMAS 的私有集为 544,591 条且"不可得"。另外发现：这个数字恰好等于 USPTO-Condition 的训练集规模，schema 也相同，可能并非真正的私有数据（推断，未确认）。此外，ChemMAS 的 LLM 对照是在 ChemMAS 自己的 5k 候选池中排序，ChemMAS 本身是经 SFT + RL 微调的 Qwen3-8B。

## 未能核实

1. RxnOptBench 的 camera-ready PDF（openreview.net/pdf?id=nRZPOomuFO）被人机验证拦截；camera-ready 中的数值与 arXiv v1 是否一致未知。
2. HF 受控文件内容未读到，包括真实题目、`table2_target_policy.tsv` 的新分数、表级分类文件中 BIOCATALYSIS 表的数量、每个反应类的表数。
3. 题目中反应 SMILES 是否带原子映射。
4. GPT-5.5 与 Gemini-3.1-Pro 的 API 价格（成本只按 Claude 价格估算）。
5. Gemini 运行时究竟是 thinking variant 还是 reasoning none（论文与仓库文档矛盾）。
6. ChemMAS 是否有未公开索引的代码或数据发布（GitHub 与 HF 搜索均未找到）。
7. ChemMAS 私有集是否即 USPTO-Condition（只是基于规模与 schema 的推断）。
8. USPTO-Condition 数据本身的许可（Parrot README 未写）。
9. 是否有 NeurIPS 2026 / ICLR 2027 投稿在 RxnOptBench 上报告 agent 或记忆结果（arXiv 与 OpenReview 检索未发现，但检索方式有限）。
