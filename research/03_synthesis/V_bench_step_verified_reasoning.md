# V_bench_step_verified_reasoning：分步可验证化学推理家族一手核查

核查日期：2026-11-25。核查对象：ChemCoTBench（V1）、ChemCoTBench-V2（"From Answers to States"，Layer 1–3）。

**方法。** 我逐一打开并阅读了以下一手页面：arXiv abs 页和 HTML 全文（V1 读 v3，V2 读 v1 和 v2 并做了对比），NeurIPS 2025 poster 页和 proceedings 页，两个 GitHub 仓库的 README、文件树、LICENSE、提交历史和评测脚本源码（通过 raw.githubusercontent.com 当作文本读取，没有运行），Hugging Face 数据集卡、API 元数据和 dataset-viewer 预览行（V2 的 `/filter` 接口；另外读了 9.9 KB 的 manifest.json），项目主页/榜单页，以及引用这两个基准的论文的 arXiv HTML。

**没有做的事。** 没有下载任何数据包，也没有运行仓库代码。V1 的 HF 数据集设了门槛（需要登录并同意共享联系信息），我没有登录。OpenReview（api2）和 DBLP 今天都要求人机验证，我没有绕过。

**V2 的会议状态。** 我在 ACL Anthology 的 ACL 2026（6,421 篇）、EMNLP 2026（7,070 篇）、EACL 2026（1,455 篇）完整列表，以及 NeurIPS 2026（9,142）、ICML 2026（6,628）、ICLR 2026（5,468）的 virtual 论文列表里检索了 V2 标题，都没有找到。

**页面存放位置。** 保存的页面在 `/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/bench_step_verified_reasoning/pages/`，辅助脚本在同级的 `scripts/`。

**归属。** 两个基准都出自北大深圳研究生院、IDEA、鹏城实验室（V1 另有 Yale），不是我们自己的基准。https://arxiv.org/html/2505.21318v3 ；https://arxiv.org/html/2606.03660v2

**范围说明（必须排除的子集）。** 两者都含面向药物发现的"生物靶点活性优化"子集，以 DRD2、JNK3、GSK3β 的 TDC oracle 打分：
- V1 是 "Protein" 优化，表 5 记为 300 条。
- V2 是 BioTarget-Single 360 条加 BioTarget-Dual 150 条，共 510 条。
- 按项目范围一律排除。https://arxiv.org/html/2505.21318v3 ；https://huggingface.co/datasets/fresnellll/ChemCoTBench-V2/resolve/main/manifest.json
- QED（"drug-likeness"）类子任务属于边界情况，建议单列或排除。V2 涉及 qed、logp_qed、qed_solubility，共 220 条。
- 两者都没有毒性或危险物质子集。

---

## 1. ChemCoTBench（V1）"Beyond Chemical QA: Evaluating LLM's Chemical Reasoning with Modular Chemical Operations"

### 1.1 发表状态与版本
- **已接收：NeurIPS 2025 Datasets and Benchmarks Track。** proceedings 页写明 "Advances in Neural Information Processing Systems 38 Main Conference (NeurIPS 2025) · Datasets and Benchmarks Track"，DOI 10.52202/085713-5122。https://proceedings.neurips.cc/paper_files/paper/2025/hash/e0ed6d6c2ec6df05f929b8a67b78513a-Abstract-Datasets_and_Benchmarks_Track.html
- NeurIPS 2025 virtual 页显示为 Poster，OpenReview forum 是 mvahXacGWg。OpenReview 今天要求人机验证，审稿意见和决定文本没能读到。https://neurips.cc/virtual/2025/poster/121475
- arXiv 2505.21318 共三个版本：v1 2025-05-27、v2 2025-06-16、v3 2026-01-07（当前）。评论写 "Accepted by NeurIPS 2025 Dataset Track"。论文本身的许可是 CC BY-NC-SA 4.0。https://arxiv.org/abs/2505.21318
- ICML 已有使用它的论文：LatentChem 的 arXiv 评论写 "Accepted at ICML 2026"，摘要用的就是 ChemCoTBench。所以审稿人认得这个基准。https://arxiv.org/abs/2602.07075

### 1.2 数据与代码可得性、许可
- 代码在 https://github.com/IDEA-XL/ChemCoTBench 。根目录只有 `baseline_and_eval/`、`figures/`、`.gitignore`、`README.md`，共 63 次提交，最后一次提交在 2025-10-09。https://github.com/IDEA-XL/ChemCoTBench/commits/main
- 评测代码是 `baseline_and_eval/evaluator.py`、`eval/eval_moledit.py`、`eval_molopt.py`、`eval_molund.py`、`eval_metric.py` 和几个 demo notebook。README 提醒 JNK3 的 oracle pkl 过旧，需要旧环境才能跑。https://github.com/IDEA-XL/ChemCoTBench/tree/main/baseline_and_eval ；https://raw.githubusercontent.com/IDEA-XL/ChemCoTBench/main/README.md
- **许可前后矛盾：**
  - README 徽章写的是 "CC BY 4.0"，但仓库里没有 LICENSE 文件（raw 返回 404）。https://raw.githubusercontent.com/IDEA-XL/ChemCoTBench/main/README.md
  - HF 数据集卡标的是 `license: mit`。https://huggingface.co/api/datasets/IDEA-AI4S/ChemCoTBench
  - arXiv 论文本身是 CC BY-NC-SA 4.0。
  - 另外，反应数据部分来自 Pistachio 和 Reaxys 这类商业库（V1 附录 B.1），再分发是否合规存疑。https://arxiv.org/html/2505.21318v3
- **数据有门槛：** `OpenMol/ChemCoTBench` 已重定向到 `IDEA-AI4S/ChemCoTBench`，`gated: auto`，页面写着 "You need to agree to share your Hugging Face information to access this dataset"。dataset-viewer 对未登录用户返回 "not accessible without authentication"。https://huggingface.co/datasets/IDEA-AI4S/ChemCoTBench ；https://datasets-server.huggingface.co/splits?dataset=IDEA-AI4S/ChemCoTBench
- 文件清单共 20 个 JSON：mol_und 5 个、mol_edit 3 个、mol_opt 6 个、reaction 5 个（fs、mechsel、nepp、rcr、retro）。https://huggingface.co/api/datasets/IDEA-AI4S/ChemCoTBench
- 训练集 ChemCoTDataset（`OpenMol/ChemCoTBench-CoT` 重定向到 `IDEA-AI4S/ChemCoTDataset`）同样是 gated auto 加 MIT。https://huggingface.co/api/datasets/IDEA-AI4S/ChemCoTDataset

### 1.3 规模、子任务、划分、元数据
- 正文称 "1,495 samples across 22 chemical tasks"，主页也写 1,495。https://arxiv.org/html/2505.21318v3 ；https://howardli1984.github.io/ChemCoTBench.github.io/
- **内部数字对不上：**
  - 附录表 5 的各子任务样本数是 FG 120 / Scaffold 100 / SMILES 100 / Add 20 / Del 20 / Sub 60 / Physico 300 / Protein 300 / Fwd 200 / Retro 100 / Cond 90 / Mech 275，加起来是 1,685，不是 1,495。
  - 附录给的比例是"分子 25%、优化 38%、反应 19%"，主页又说反应占 37%。
  - CoT 训练集规模，论文写 22,000，主页写 17K，README 写 "nearly 20K"。https://arxiv.org/html/2505.21318v3 ；https://howardli1984.github.io/ChemCoTBench.github.io/ ；https://raw.githubusercontent.com/IDEA-XL/ChemCoTBench/main/README.md
- **子任务极小：** 编辑任务 Add 只有 20 条、Delete 只有 20 条（表 5）。表 1 里 "Gemini-2.5-pro-think Add 100" 就是 20 条全对。https://arxiv.org/html/2505.21318v3
- **没有官方 dev/test 划分。** 只有 benchmark 和 CoT 训练集两份数据，论文没有说明两者是否去重。
- **结构化元数据（论文自述）：** 38 种官能团、9 种环型、57 种官能团变换、100 个反应类（来自 Pistachio）、175 种条件、123 个注释机理。编辑记录带 `added_group`/`removed_group` 字段，从评测 notebook 读取字段可以确认；可选的 20 种官能团定义在 `GROUP_SET` 里。由于数据有门槛，我没能核实反应类标签是否逐条随数据发布。https://arxiv.org/html/2505.21318v3 ；https://raw.githubusercontent.com/IDEA-XL/ChemCoTBench/main/baseline_and_eval/eval/eval_moledit.py

### 1.4 评分
- **评分是确定性的，基于 RDKit，不用 LLM 评审。**
  - 计数用 MAE。
  - Murcko 骨架用 Tanimoto。
  - 环系判断和 SMILES 等价用准确率。
  - 反应任务用 Top-1 精确匹配，外加 Morgan/MACCS/RDKit 指纹相似度（FTS）。
  - MechSel 是选择题准确率。
  - 优化用平均 Δ 和成功率（SR）。
  - 来源：https://arxiv.org/html/2505.21318v3 ；https://raw.githubusercontent.com/IDEA-XL/ChemCoTBench/main/baseline_and_eval/evaluator.py
- 论文里的"LLM 评审 + 13 位化学博士复核"只用于构建数据和审查 CoT 标注，不参与打分。数据构建时用 GPT-4o 校验 CoT 格式。https://arxiv.org/html/2505.21318v3
- **编辑任务的判分很弱。** `check_edit_add_valid`、`check_edit_del_valid`、`check_edit_sub_valid` 只检查目标官能团的 SMARTS 计数是否 +1 或 −1，不检查骨架是否保持（尽管指令写着 "keeping the molecule scaffold unchanged"）。只要在分子任意位置加或删一个该基团就算对，有 RDKit 的智能体可以轻易刷分。https://raw.githubusercontent.com/IDEA-XL/ChemCoTBench/main/baseline_and_eval/eval/eval_moledit.py
- 优化任务的 SR 是"性质提升"的比例，代码同时计算骨架一致性（hard/soft），但主表不报。https://raw.githubusercontent.com/IDEA-XL/ChemCoTBench/main/baseline_and_eval/eval/eval_molopt.py

### 1.5 已发表数值
- **原论文（2025 年模型；表 1–3）**，https://arxiv.org/html/2505.21318v3 ：
  - Fwd-major Top-1：Claude-3.7-sonnet-think 0.73，Gemini-2.5-pro-think 0.72。
  - Fwd-by-product：最高 0.25（Claude）。
  - Retro：最高 0.20（Gemini）。
  - Condition：最高 0.23（DeepSeek-R1）。
  - NEPP：最高 0.58（Gemini）。
  - MechSel：最高 0.62（Gemini）。
  - 编辑：Gemini Add / Delete / Sub 为 100 / 85 / 81.7。
  - JNK3 Δ 在 −0.10 到 0.01 之间。
- 没有人类解题基线。所谓"human experiments"指的是专家审查标注。
- 主页榜单只更新到 2025-06-09，模型停在 Gemini-2.5-pro 和 Claude-3.7 一代。https://howardli1984.github.io/ChemCoTBench.github.io/
- **更新的前沿模型数字（第三方论文，不是官方榜单）：**
  - InternAgent-1.5（arXiv 2602.08990）在 Fwd-major 上：Gemini-3-Pro-Thinking 0.81，Claude-4.5-sonnet-think 0.74，GPT-5.2 0.59，InternAgent-1.5 智能体 0.86（Fwd-by 0.62）。**但该文"explicitly revised 26 problematic entries"，也就是改过 26 条真值，数字不能和官方版直接比。**这本身也说明正向预测集有标注噪声。https://arxiv.org/html/2602.08990
  - TMCS（arXiv 2609.35336，工具 + 记忆 + 反思的多智能体，预印本）：
    - 理解与编辑：GPT-5.4 直接作答为 FG MAE 0.29、Ring 1.05、Murcko 0.42、Ring-sys 45、Eq 84、Add 80、Del 80、Sub 88.3。TMCS(GPT-5.4) 为 0.00、0.00、1.00、100、99、95、100、96.7。
    - 理化性质优化 SR：TMCS(GPT-5.4) 为 LogP 98、Solubility 99、QED 98。
    - **结论：理解、编辑和理化优化这几块，在有工具时已经饱和。** https://arxiv.org/html/2609.35336
  - ChemMAS（ICLR 2026，多智能体 + 54.5 万条私有反应库检索）只用 ChemCoTBench 的 RCR 子集（90 条）做 OOD 检验。Top-1 *相似度*（不是精确匹配）：催化剂 62.1 vs Gemini-2.5-Pro 45.6，溶剂 57.8 vs GPT-5 44.1，试剂 51.2 vs GPT-5 40.1。https://arxiv.org/html/2509.23768
  - MolAct（agentic RL，属于权重更新类）：MolEditAgent-7B 的 Add / Del / Sub 为 90 / 80 / 78.3。https://arxiv.org/html/2512.20135
  - "Memory Is Not Always Needed"（arXiv 2608.23982）在 Qwen2.5-7B 和 Qwen3-8B 上测了模型内部条件记忆，属于需要微调的路线，不是 API 智能体记忆，只能放相关工作。https://arxiv.org/html/2608.23982

### 1.6 余量、饱和与污染
- **已饱和或接近饱和：**
  - 理解任务（有工具时满分）。
  - 编辑任务（Add/Del 各 20 条，且判分可刷）。
  - 理化优化 SR（工具在环时 98–99）。
- **仍有余量：** Retro（≤0.20）、Condition（≤0.23）、Fwd-by（≤0.25，2026 年智能体 0.62）、NEPP（≤0.58）、MechSel（≤0.62）。不过这些数字都来自 2025 年模型，没有官方更新。
- **污染风险：** 数据 2025 年 5 月起公开（门槛自动通过），反应来自 USPTO、Pistachio、Reaxys 等专利文献，联网检索可能直接查到答案。

### 1.7 任务流适用性
- 反应部分约 665 条（Fwd 200 / Retro 100 / Cond 90 / Mech 275），按论文自述的 100 个反应类排序，可以留出整类。缺点有三个：每类样本很少；我无法确认逐条是否带反应类标签（数据有门槛）；子任务之间的度量不统一。
- ChemCoTDataset 可以充当"先验经验池"。但它与 benchmark 是否去重没有说明，必须先用 InChIKey 或反应 SMILES 去重。
- 编辑任务的 20 种官能团可以作为记忆键，但样本太少，判分又可刷，不宜作为留出家族。

### 1.8 单次全量成本（假设）
- 1,495 条，去掉 Protein 后约 1,195 条。假设每条输入约 0.6k token、输出约 3k token（含思考）。全量约 0.9M 输入 + 4.5M 输出。
- 按 $1.25/$10 每百万 token（GPT-5 级，2025 年标价）约 $46；按 $3/$15（Sonnet 级）约 $70。不开思考时约 $10–20。
- 这些价格是假设，没有对照 2026 年 11 月的现价核实。

### 1.9 陷阱
- 许可三处不一致；数据有门槛；部分源自商业库。
- 样本数在正文、附录和主页之间互相矛盾。
- Add/Del 各 20 条；编辑判分只看 SMARTS 计数。
- 正向预测有标注错误（InternAgent 改过 26 条）。
- JNK3 oracle 依赖旧环境。
- 榜单停在 2025 年 6 月。

### 1.10 结论：secondary
它已在 NeurIPS 2025 D&B 发表，ICML 2026 也有论文在用，评分确定，这些都是优点。但理解、编辑和理化优化在有工具时已饱和，编辑判分可刷，子集太小，数据有门槛，许可不清。建议只取反应四类子任务（Fwd-major/by、Retro、Condition、NEPP/MechSel）作为 secondary 指标，用于和既有文献横向对比；生物靶点优化排除。

---

## 2. ChemCoTBench-V2（"From Answers to States: Verifiable Process-Level Evaluation of Chemical Reasoning in Large Language Models"）

### 2.1 发表状态与版本
- **预印本，未经同行评审。**
  - arXiv 2606.03660 v1 发布于 2026-06-02，v2 于 2026-06-03（当前）。v2 相比 v1 只加了 GitHub 链接，正文数字没有变化（我对两版文本做了对比）。https://arxiv.org/abs/2606.03660 ；https://arxiv.org/html/2606.03660v1 ；https://arxiv.org/html/2606.03660v2
  - 评论是 "23 pages, 6 figures, 14 tables"，没有 journal-ref。arXiv 许可是 nonexclusive-distrib。https://arxiv.org/abs/2606.03660
- 在 ACL 2026、EMNLP 2026、EACL 2026、NeurIPS 2026、ICML 2026、ICLR 2026 的完整论文列表里都没有找到它。https://aclanthology.org/events/emnlp-2026/ ；https://aclanthology.org/events/acl-2026/ ；https://neurips.cc/virtual/2026/papers.html ；https://icml.cc/virtual/2026/papers.html ；https://iclr.cc/virtual/2026/papers.html
- **很可能投了 ACL Rolling Review，但未确认。** 依据有两点：论文带 Limitations 节和 "Responsible Artifact Use" 附录（ARR 格式）；README 写着 "If starting from the ARR-style exported data directory"。https://raw.githubusercontent.com/fresnellll/ChemCoTBench-V2/main/README.md
- 作者与 V1 部分重合（Hao Li、He Cao、Li Yuan）。https://arxiv.org/html/2606.03660v2

### 2.2 数据与代码可得性、许可
- 代码在 https://github.com/fresnellll/ChemCoTBench-V2 ，只有 3 次提交（2026-06-01 到 06-03）。目录包括 `evaluation/`（Layer 1/2/3）、`formal_cot/`（提示、解析器、验证器）、`data_generation/`、`prm_generation/`、`scripts/`，以及 LICENSE（MIT，"Copyright (c) 2026 ChemCoTBench-V2 Authors"）。https://github.com/fresnellll/ChemCoTBench-V2/commits/main ；https://raw.githubusercontent.com/fresnellll/ChemCoTBench-V2/main/LICENSE
- 数据在 https://huggingface.co/datasets/fresnellll/ChemCoTBench-V2 ，**不设门槛**，卡片标 `license: mit`，只有一个 `test` split（5,620 条）。https://huggingface.co/api/datasets/fresnellll/ChemCoTBench-V2 ；https://datasets-server.huggingface.co/info?dataset=fresnellll/ChemCoTBench-V2
- 发布内容包括 raw_benchmark_data、process_evaluation_data（参考 formal_cot_trace、parsed_reference_state、verifier_checks）、formal_templates、prompt_templates 和 split 元数据。**也就是说，答案和参考推理轨迹全部公开。** https://huggingface.co/datasets/fresnellll/ChemCoTBench-V2/raw/main/README.md
- **许可附带限制：**
  - 论文 E.2 写 "intended for non-commercial research evaluation"。
  - E.1 说明上游来源各有条款，不得整库再分发：ChEMBL 为 CC BY-SA 3.0，PubChem、ZINC、USPTO/ORD、HTE 补充材料、TDC 各有其条款。
  - 因此 "MIT" 只能看作代码和派生记录的许可，用于论文评测没有问题。https://arxiv.org/html/2606.03660v2

### 2.3 规模、子任务、划分、元数据
- **规模：** 5,620 条，分 18 个报告任务、31 个细分子任务，来源 https://huggingface.co/datasets/fresnellll/ChemCoTBench-V2/resolve/main/manifest.json ：
  - MolEdit 900（Add / Delete / Substitute 各 300）。
  - MolUnd 1,500（5 项各 300）。
  - RxnPred 2,200（11 个细分任务各 200：forward、byproduct、nepp、retro、rxn_template、mech_sel、rcr_catalyst、rcr_reagent、rcr_solvent、condition_ranking、yield_pred）。
  - MolOpt 1,020（6 个单目标各 120，6 个双目标各 50）。
- 正式集从 12,600 条构建池里抽出。manifest 写明排除了 condition_temperature。https://arxiv.org/html/2606.03660v2
- **只有测试集**，没有 train/dev，也没有时间、模板或骨架划分。
- **扣除范围外子集后：** 去掉 BioTarget 510 条，化学部分剩 5,110 条；如果再去掉 QED 相关的 220 条，剩 4,890 条。
- **来源：** USPTO/ORD 反应池、Schneider 50K（编辑任务从反应物到产物的变化派生）、公开 HTE 数据（Dreher 2008、Ahneman 2018、Perera 2018，用于条件排序和产率）、PubChem/ChEMBL/ZINC、TDC oracle。https://arxiv.org/html/2606.03660v2
- **逐条结构化元数据很丰富**，适合做记忆键和家族划分。以下由 dataset-viewer 预览行确认，来源 https://datasets-server.huggingface.co/filter?dataset=fresnellll/ChemCoTBench-V2&config=default&split=test&where=%22subtask%22=%27forward%27 （其他子任务同法）：
  - 反应类任务带 `coarse_rxn_cls`（9 个粗类：C-C Coupling、Heteroatom Alkylation and Arylation、Acylation、Functional Group Interconversion、Deprotection、Reduction、Oxidation、Aromatic Heterocycle Formation、Protection），以及 NameRxn 式细类 `gt_rxn_cls`/`rxn_cls`，例如 "Iodo N-alkylation"、"Grignard + acid chloride ketone synthesis"、"1,3-Dipolar cycloaddition"。
  - mech_sel 带 `rxn_condition`。
  - fg_detect 带 `fg_name` 和 SMARTS；ring_count 带 `ring_name`。
  - 条件排序带决定因子（base、ligand、catalyst 等）。
  - 优化任务带目标和 Δ 值。
  - 编辑集按反应类的组成见论文图 6。

### 2.4 评分（Layer 1 / 2 / 3）
- **三层的定义：**
  - **Layer 1** 是结果正确率：编辑用精确分子匹配；理解用 MAE、Tanimoto 或准确率；分类型反应任务用 Top-1；产率用 MAE；优化用单目标或双目标成功率。https://arxiv.org/html/2606.03660v2
  - **Layer 2** 是模板遵循度（State Score），检查步骤是否齐全、枚举值是否合法、字段之间是否自洽。作者明确说它不是化学正确性分数。
  - **Layer 3 Type-I** 是不依赖参考的 RDKit 内在检查（全部通过才算对）：SMILES 可解析、SMARTS 匹配、规范化、SSSR 环数、重原子算术、Murcko 包含关系、电荷与原子守恒、成键变化一致性、排序无环。
  - **Layer 3 Type-II** 是与"参考状态"逐字段一致（全部匹配才算对）。
  - **优化任务的 L3** 是 5 个 oracle 谓词的平均：骨架提取、编辑计划合法性、产物有效性、骨架保持声明、FG 变化一致性。
- **整条评分链路不用 LLM 评审，是确定性的。** 我在 `evaluation/config.py`、`core/runner.py`、`rxn_pred/layer1/2/3` 里搜索 openai、judge、gpt-，结果只用于调用被测模型。评测默认 temperature 0.1、max_tokens 32,768、seed 42。https://raw.githubusercontent.com/fresnellll/ChemCoTBench-V2/main/evaluation/config.py ；https://raw.githubusercontent.com/fresnellll/ChemCoTBench-V2/main/evaluation/rxn_pred/layer3_evaluator.py
- **注意："规则评分"不等于"步骤正确性"。** 我读源码后发现以下几点：
  - **参考轨迹由 LLM 生成。** GPT-5.4 和 Claude-Opus-4.7 在给定真值（GT 注入）的条件下生成候选参考轨迹，再用规则过滤。作者自己说 Type-II 只是 "benchmark-state agreement"，不是对所有合理推理的穷尽验证。https://arxiv.org/html/2606.03660v2
  - **反应类任务的 Type-II 就是"答案正确"加"9 个粗类标签字符串匹配"。** 源码的 Type-II schema：forward 和 nepp 比较 `step2_rxn_type` 与 `coarse_rxn_cls`（不分大小写的字符串）以及产物主片段；condition_ranking 比较粗类加完整排序列表；mech_sel 和 rxn_template 比较粗类加选项字母。所以 "L1 52.7 → Type-II 0.277" 这类落差，很大程度上来自模型给的反应类是否符合数据集的 NameRxn 粗类约定。论文图 3 就是一例：LiOH 水解乙酯，模型选 "Functional Group Interconversion"，参考是 "Deprotection (CO2H-Et deprotection)"，两种说法化学上都讲得通。https://raw.githubusercontent.com/fresnellll/ChemCoTBench-V2/main/evaluation/rxn_pred/layer3_evaluator.py ；https://arxiv.org/html/2606.03660v2
  - **产率的 Type-II 要求 |预测 − 真值| < 0.5 个百分点**（`exact_float`），所以 reagent、solvent、yield、NEPP 四列的 Type-II 对所有模型都是 0（论文 B.2 也承认），这四列是退化指标。https://raw.githubusercontent.com/fresnellll/ChemCoTBench-V2/main/evaluation/rxn_pred/layer3_evaluator.py
  - **SMILES 等价任务的 Layer 3 要求模型手写的规范 SMILES 和分子式与 RDKit 输出逐字一致**（Type-I S1–S5）。"94.3% vs 0.61" 的落差主要衡量能否手工复现 RDKit 规范化。有 RDKit 工具的智能体会直接拿满分。https://arxiv.org/html/2606.03660v2
  - **编辑任务的 Type-II 逐字段比较锚点原子序号（exact_int）、片段的 canon_smi 和重原子数**，这些都依赖参考轨迹选定的表示约定。https://raw.githubusercontent.com/fresnellll/ChemCoTBench-V2/main/evaluation/mol_edit/layer3_evaluator.py
  - **验证器与专家的一致性：** 300 条分层抽样的步骤判断中，验证器与专家裁定一致 87.4%（κ=0.74），专家之间一致 90.1%（κ=0.79）。分歧集中在分子优化、条件排序、逆合成。https://arxiv.org/html/2606.03660v2
- **我抽查到的评测提示泄露情况：**
  - 读了 `prompt_builder.py` 的 `_strip_gt` 逻辑，并手工推演了 forward、retro、condition_ranking、mech_sel 四个 USER_TEMPLATE。四者都不会泄露最终答案。https://raw.githubusercontent.com/fresnellll/ChemCoTBench-V2/main/evaluation/rxn_pred/prompt_builder.py
  - 但 mech_sel 的评测提示保留了 "Coarse Reaction Type: {coarse_rxn_cls}" 和 "Reaction Condition"（例如 "Azide-alkyne (CuAAC click chemistry)"）。也就是说，Type-II 要检查的那个反应类字段，答案直接写在输入里。https://raw.githubusercontent.com/fresnellll/ChemCoTBench-V2/main/formal_cot/rxn_pred/mech_sel/prompt.py
  - condition_ranking 的提示保留了细类 "Reaction class: {rxn_cls}"。https://raw.githubusercontent.com/fresnellll/ChemCoTBench-V2/main/formal_cot/rxn_pred/condition_ranking/prompt.py
  - 其余 7 个反应子任务、编辑、理解、优化的提示模板，我没有逐一推演。
- **公开参考数据里有不一致：** 我看了 viewer 中 condition_ranking 的前 3 行。打乱标签后，`final_answer` 和 `step5_ranking` 已经换成新顺序（例如 ["3","2","1"]），但参考轨迹的 PAIRWISE_PREFS（"1>2; 1>3; 2>3"）、TOP2_SUPPORT（winner "1"）以及 formal_cot 文本里的 RANKING(["1","2","3"]) 仍是打乱前的顺序，`verifier_checks.all_pass=true` 也是按打乱前算的。对应附录 A.5 所说的"构建参考时按真值顺序呈现，之后再打乱标签"。Type-II 只比较粗类和排序，所以不直接影响分数；但如果把参考轨迹用作记忆或示例，就会教错。https://datasets-server.huggingface.co/filter?dataset=fresnellll/ChemCoTBench-V2&config=default&split=test&where=%22subtask%22=%27condition_ranking%27

### 2.5 已发表数值（论文表 1–3、11–14；8 个模型，2026 年 5 月经 API 评测，单次运行，没有置信区间）
- 模型名单：Qwen3.5 Plus、DeepSeek-V4、DeepSeek-V3.2、Doubao-2Pro、GLM-5.1、GPT-5.2、Gemini-3.1-Pro、Claude-Sonnet-4.6。https://arxiv.org/html/2606.03660v2
- **理解（Gemini-3.1-Pro 最强）：**
  - Murcko 的 L1 Tanimoto 为 .961，L3 为 .887/.900。
  - Ring-sys 的 L1 为 98.0，L3 为 .920/.920。
  - SMILES 等价的 L1 为 94.3，L3 为 .613/.610。
  - GPT-5.2 的 SMILES 等价 L1 为 90.7，L3 为 .233/.230。
  - 理解类平均 Type-I/II 为 .310/.319。
- **编辑（Gemini）：**
  - L1：Add 94.0、Delete 98.7、Sub 91.7。
  - L3 I/II：.857/.810、.980/.967、.950/.837。
  - 编辑类平均：L2 .970，L3 .648/.543。
- **反应（Gemini）：**
  - Product-level：L1 52.7，L3 .475/.277。
  - Retro：L1 28.5，L3 .215/.280。
  - Template/Mechanism：L1 86.2（其中 Template 95.5、Mech 77.0）。
  - Component：L1 39.2，L3 .388/.190。
  - Condition Rank：L1 37.0，L3 .995/.125。
  - Yield：MAE 29.9 个百分点（表 11）。
  - 反应类平均 Type-I/II 为 .386/.226。
- **条件排序全体：** Type-I 平均 0.994，Type-II 平均 0.116。Type-II 最好的是 DeepSeek-V3.2，0.135。https://arxiv.org/html/2606.03660v2
- **优化：**
  - 理化单目标 SR 平均 83.5%，生物靶点单目标 45.2%。
  - 双目标联合成功率：理化 9.8%，生物靶点 6.1%。
  - 骨架保持验证的失败率为 73.0–83.2%。
  - 理化单目标最高：Gemini LogP 92.5、Sol 99.2，Claude QED 96.7。
  - 双目标里 LogP+Sol 最高只有 2.0。
- **Layer 2 State Score** 中位数在 .98–.999 之间。
- **提示消融（DeepSeek-V3.2，Direct → Template → +Anchor）：** 优化平均 SR 15.9 → 31.5 → 32.7。https://arxiv.org/html/2606.03660v2
- **其他结果：** 没有人类解题基线。我也没找到任何智能体、检索或记忆系统在 V2 上的公开结果。Semantic Scholar 列出的 4 篇引用（2610.19906、2610.12522、2609.37550、2605.02745）都没有报告 V2 分数；我读了 2610.19906，它只在相关工作里引用 V2。https://api.semanticscholar.org/graph/v1/paper/arXiv:2606.03660/citations ；https://arxiv.org/html/2610.19906

### 2.6 余量、饱和与污染
- **接近饱和（Layer 1）：** Delete（96–98.7）、rxn_template（88–95.5）、Ring-sys（Gemini 98）、SMILES 等价（86–96.7）、理化单目标 SR（85–99）。
- **余量大：** Retro（L1 ≤28.5）、Product-level（≤52.7）、Component（≤39.2）、双目标优化（D-SR ≤16）、Murcko（Gemini 之外的模型 ≤.647），以及反应类和理解类的 Type-II。
- **"余量"有一部分是假余量：**
  - 条件排序的 Top-1 平均 35.3%，随机猜测是 33.3%。Type-II 0.116 低于随机完整排序的 1/6≈0.167，因为它还要求粗类一致。所以这个子任务基本处在随机水平，并不是"过程比结果差"的证据。
  - 产率 Type-II 被 <0.5 个百分点的容差锁死在 0。
  - SMILES 等价和计数类的 L3 有工具即可满分。
- **评测时代早于最新模型：** 论文只评到 GPT-5.2、Gemini-3.1-Pro、Claude-Sonnet-4.6。而 GPT-5.4 和 Claude-Opus-4.7 是参考轨迹的生成者，评测这两个模型可能偏高，因为参考轨迹带着它们自己的表述风格。
- **污染：** 答案和参考轨迹自 2026 年 6 月起在 HF 公开，不设门槛，下载量 7,664。https://huggingface.co/api/datasets/fresnellll/ChemCoTBench-V2 。反应来自公开的 USPTO 专利和 HTE 补充材料。智能体的检索语料必须屏蔽 HF、GitHub 和 USPTO 原记录，并按 InChIKey 去重。

### 2.7 任务流适用性
- **可行性好**：有 31 个细分任务，还有粗类、细类、FG、环型、编辑类型、性质目标等标签。可以这样设计：
  - (a) 在反应 11 个子任务里按 9 个粗类排流，留出 1–2 个粗类（如 Aromatic Heterocycle Formation、Oxidation）。
  - (b) 留出整个子任务，例如用 forward/byproduct 训练，在 retro/nepp 上测试。
  - (c) 编辑任务留出 Substitute。
- **样本量的问题：** 反应每个子任务 200 条，分到 9 个粗类后每类平均约 22 条，留出家族的置信区间会很宽，需要 bootstrap 区间，并考虑合并相邻子任务。
- **泄露风险：**
  - 编辑集从 Schneider 50K 的 USPTO 反应派生，可能与 forward、retro 池里的反应重合，形成跨任务答案泄露，我没能核查。
  - Delete 集里大量 Boc 之类的重复脱保护指令（论文 A.4 承认），属于近重复模板。
  - 记忆可能学到数据集的粗类标注约定，从而抬高 Type-II，而化学能力并没有提升（Goodhart）。
  - 应对办法：用 InChIKey 或反应 SMILES 做跨子任务去重；把"粗类约定"作为对照消融；主指标以 L1 和 Type-I 为准，Type-II 只作诊断。
- **验证器的用法：** V2 的确定性验证器（Type-I）适合直接用作记忆准入门槛或过程奖励。但如果门槛和评分用同一套验证器，必须另保留一个独立于门槛的主指标（L1）。

### 2.8 单次全量成本（假设）
- 化学部分 5,110 条。系统提示含形式化模板和示例输出，假设每条输入约 2.5k token、输出约 4k token（思考模型）。全量约 13M 输入 + 20M 输出。
- 按 $1.25/$10 每百万 token 约 $220；按 $3/$15 约 $340。不开思考（输出约 1k）约 $30–90。
- 带检索和记忆的智能体估计要乘 2–4 倍。
- 3 个骨干 × 3 个种子 × 约 5 个配置（主方法加消融）= 45 次全量，思考模式下约 $1–3 万。建议消融改用分层子集，runner 本身支持 `n_samples` 分层抽样。https://raw.githubusercontent.com/fresnellll/ChemCoTBench-V2/main/evaluation/config.py
- 价格是假设，没有对照现价核实。

### 2.9 陷阱
- 未经同行评审，发表仅 5 个月，GitHub 9 颗星。
- 只有测试集；答案公开；参考轨迹由 LLM 生成。
- 4 列 Type-II 恒为 0；条件排序处于随机水平；产率容差过严。
- SMILES 等价和计数类的 L3 是"模仿 RDKit"，对工具智能体没有区分度。
- mech_sel 的提示里直接给了粗类。
- 条件排序的公开参考轨迹里残留打乱前的字段。
- 验证器与专家只有 87.4% 一致。
- 论文是单次运行，没有方差。
- 许可声明"非商业研究"，与 MIT 并存。

### 2.10 结论：secondary
它的优点：开放不设门槛，评分确定且不用 LLM 评审，规模大（化学部分 5,110 条），元数据丰富，适合构造任务流。但它是未发表的预印本，不符合"NeurIPS/ICML/ICLR 既有基准"的标准；Layer 3 Type-II 有相当一部分是"标注约定一致性"，还有几列退化或处于随机水平。建议作为 secondary：报告化学子集的 L1 和 Type-I，Type-II 只作诊断分析；同时用它的验证器做记忆准入门槛或过程信号的方法组件。不要把 "Type-II 落差" 当作 headline 结论。

---

## 家族结论
- 这个家族里没有一个基准能单独撑起 headline。V1 已发表，但有工具时大半已饱和，编辑判分可刷，数据有门槛；V2 开放、规模大、评分确定，但没有经过同行评审，过程分有约定和退化问题。
- 推荐用法：
  1. 把 V1 的反应四类（Fwd-major/by、Retro、Condition、NEPP/MechSel）作为与既有文献可比的 secondary 指标。
  2. 用 V2 化学子集（去掉 BioTarget 510 条，QED 220 条单列）的 L1 做大样本任务流，按 9 个粗类和子任务留出家族，并报告 Type-I；Type-II 只作诊断。
  3. V2 的确定性验证器作为方法的一部分（记忆准入和过程信号），同时保留一个独立于门槛的结果指标。
  4. 一律区分无工具和有工具两种设置，并在检索语料中屏蔽 HF、GitHub、USPTO 的原记录。
- headline 指标应从其他家族里挑已在 NeurIPS/ICML/ICLR 发表、有余量、规则评分的基准。

## 与此前调研不符之处
1. 此前调研称 V1 数据 "Public"/"Open"（bench_agentic、bench_synthesis）。实际上 HF 数据集是 gated（自动批准），需要登录并同意共享信息，viewer 对未登录用户不可用。https://huggingface.co/datasets/IDEA-AI4S/ChemCoTBench
2. 此前调研称 V2 "MIT licence"。代码和 HF 卡片确实是 MIT，但论文 E.2 写明 "non-commercial research evaluation"，上游来源（ChEMBL CC BY-SA 3.0 等）条款仍然有效。V1 的许可则在 MIT（HF）、CC BY 4.0（README 徽章，且无 LICENSE 文件）、CC BY-NC-SA 4.0（arXiv 论文）之间互相矛盾。https://arxiv.org/html/2606.03660v2 ；https://raw.githubusercontent.com/IDEA-XL/ChemCoTBench/main/README.md
3. 此前调研把"条件排序 Type-I 99.4% vs Type-II 11.6%"当作结果与过程落差的核心证据。按一手数据，条件排序 L1 Top-1 平均 35.3%，随机是 33.3%；Type-II 是"粗类一致且完整排序正确"，0.116 低于随机排序的 0.167。这是一个接近随机的子任务，不是过程落差。https://arxiv.org/html/2606.03660v2 ；https://raw.githubusercontent.com/fresnellll/ChemCoTBench-V2/main/evaluation/rxn_pred/layer1_evaluator.py
4. 此前调研称 V2 是"确定性步骤验证、评审无法以 LLM-judge 为由否定"的 headline 指标，但漏掉了三点：参考轨迹由 GPT-5.4 和 Claude-Opus-4.7 在给定真值的条件下生成；反应类 Type-II 等于"答案正确且 9 个粗类标签一致"；reagent、solvent、yield、NEPP 四列 Type-II 对所有模型为 0（产率要求误差 <0.5 个百分点）。验证器与专家一致仅 87.4%（κ 0.74）。https://arxiv.org/html/2606.03660v2 ；https://raw.githubusercontent.com/fresnellll/ChemCoTBench-V2/main/evaluation/rxn_pred/layer3_evaluator.py
5. 此前调研称 SMILES 等价 "94.3% vs 0.61" 体现 representation brittleness。实际上 L3 要求模型手写的规范 SMILES 和分子式与 RDKit 输出逐字一致，衡量的主要是"手工模仿 RDKit 规范化"，有工具时这个落差会消失。https://arxiv.org/html/2606.03660v2
6. 此前调研称 V1 有 "1,495 items"、CoT 数据集 "~22K"，没有提到内部矛盾。V1 附录表 5 的子任务样本数合计 1,685；CoT 数据集在论文、主页、README 里分别写作 22,000、17K、约 20K。https://arxiv.org/html/2505.21318v3 ；https://howardli1984.github.io/ChemCoTBench.github.io/
7. 此前调研把 V1 "editing Add 100" 作为饱和证据。这个数字只基于 20 条样本，而且编辑判分只检查官能团 SMARTS 计数 ±1，不检查骨架。https://raw.githubusercontent.com/IDEA-XL/ChemCoTBench/main/baseline_and_eval/eval/eval_moledit.py
8. 此前调研引用 "InternAgent-1.5 ChemCoTBench forward Top-1 0.86 (verified)"，没有注明该文改过 26 条真值，数字不能与官方集直接比较。https://arxiv.org/html/2602.08990
9. 此前调研写 "V1 retrosynthesis and condition top-1 are both 0.20"。Condition 的最高值是 0.23（DeepSeek-R1）；0.20 是 Gemini 的值。https://arxiv.org/html/2505.21318v3
10. 此前调研（bench_chem_llm）写 V2 "Not stated / arXiv" 的划分和数据位置。实际上 V2 数据已在 HF 公开、不设门槛，且只有 test split，没有训练或开发划分。https://datasets-server.huggingface.co/splits?dataset=fresnellll/ChemCoTBench-V2

## 未能核实
- OpenReview：V1 的 forum mvahXacGWg（审稿意见和决定文本），以及 V2 是否有 OpenReview 或 ARR 投稿记录。api2 要求人机验证，我没有绕过。
- DBLP 记录：同样有人机验证。
- V2 的最终投稿去向：只从 README 的 "ARR-style" 措辞推断为 ARR，未确认。
- V1 HF 数据的逐条字段（是否带反应类标签）和真实样本总数：数据有门槛，我没有登录。
- V2 编辑集（源自 Schneider 50K）与 forward、retro 池之间的反应重合度；V1 ChemCoTDataset 与 benchmark 的重合度。
- V2 其余 7 个反应子任务以及编辑、理解、优化的评测提示是否泄露 Type-II 字段：只推演了 4 个模板。
- 最新前沿模型（GPT-5.5、Claude-Opus-4.7、Gemini-3.x 最新版）在 V1 官方集或 V2 上的分数：没有找到公开结果。
- 成本估算里的 2026 年 11 月 API 现价：使用的是假设价格。
