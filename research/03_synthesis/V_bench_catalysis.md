# V_bench_catalysis：催化与表面化学基准家族一手核查

核查日期：2026-11-25。

核查对象：
- CatalystBench
- ZeoBench
- OSDA Agent 的评测
- ChemReasoner 的评测（ICML 2024）
- AA20 与 OCD-GMAE62（调研中提到）
- Open Catalyst（OC20 / OC22 / OC20-Dense 与 AdsorbML）作为 agent 任务的可行性
- MADE 中的催化部分

另外检验了调研的一个判断："不存在标准的 LLM-agent 催化基准"。

**方法**
- 逐一打开以下一手来源：
  - arXiv 的 abs 页面、HTML 全文和 export API；
  - iclr.cc、icml.cc、neurips.cc 的 virtual 页面，以及它们的 orals-posters 全量 JSON（ICLR 2024–2026、ICML 2024–2026、NeurIPS 2024–2026）；
  - proceedings.iclr.cc 的论文页和论文 PDF，PMLR v235 / v306；
  - GitHub 仓库页面、raw README、LICENSE、清单 CSV 预览；
  - Hugging Face API，fairchem 文档页，Crossref 元数据。
- 没有下载任何数据包或补充材料 zip，也没有运行仓库代码。
- OpenReview 网页和 api2 今天都返回 Cloudflare 人机验证（challenge），我没有绕过。所有只能靠 OpenReview 确认的内容（审稿分数、作者回复）都标为"未能核实"。
- GitHub 搜索页对部分关键词返回 HTTP 429。

保存的页面和脚本：
- `/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/bench_catalysis/pages/`
- `/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/bench_catalysis/scripts/`

**前提说明**：本次运行的用户原话是"不是我们的"。因此我不采用任务文本里"团队属于某个催化研究平台"的前提，也不把任何被核查的基准当作团队自有。下面的判断只依据公开的一手证据和项目协议需求（任务流、冻结 API 模型、≥3 个骨干、≥3 个 seed）。

**范围说明**：
- 本家族没有生物、药物、蛋白或毒性子集。
- 唯一需要标注的是 AA20 的第 20 例。其吸附物是 dimethylnitrosamine（N-亚硝基二甲胺，已知致癌物），见 https://raw.githubusercontent.com/AI4QC/AdsMind/main/datasets/cmu20/cmu20_manifest.csv 。若使用 AA20，应排除该例。
- ChemReasoner 的 "BioFuels" 子集是生物质衍生含氧物的加氢脱氧催化问题，属于化学而非生物，可以保留。

---

## 0. 先检验"没有标准 LLM-agent 催化基准"这一判断

**检索范围与结果**
- 我对 ICLR 2024/2025/2026、ICML 2024/2025/2026、NeurIPS 2024/2025/2026（含 D&B / E&D track）的官方 orals-posters JSON 全量做了标题正则扫描，关键词包括 catalyst/catalys/zeolite/adsorb/OSDA/electrocatal/open catalyst/slab/DFT。
  - 数据源：https://iclr.cc/static/virtual/data/iclr-2026-orals-posters.json ；https://icml.cc/static/virtual/data/icml-2026-orals-posters.json ；https://neurips.cc/static/virtual/data/neurips-2026-orals-posters.json （其余年份同一路径）
- 命中的催化或表面相关论文如下：
  - ChemReasoner 与 AdsorbDiff（ICML 2024），PhAST（ICML 2024，GNN）；
  - OSDA Agent 与 KinFormer（ICLR 2025）；
  - CatalystBench（ICLR 2026）；
  - MADE 与 CatFlow（ICML 2026）；
  - ZeoBench（NeurIPS 2026 E&D）；
  - UMA（NeurIPS 2025 spotlight）。
- 其中面向 LLM 的只有 ChemReasoner、OSDA Agent、CatalystBench 三篇：
  - CatalystBench 是静态问答与回归基准，不是 agent 环境；
  - 另外两篇是方法论文，评测集是作者自建的。
- arXiv API 检索（ti:CatalystBench、abs:"catalysis" AND "benchmark" AND "language model" 等）和网页检索也没有找到已发布的、带真值和预算的多任务 LLM-agent 催化基准。最接近的都是方法论文自带的小集合：Adsorb-Agent、AdsMind、Catalyst-Agent。
  - 来源：https://arxiv.org/abs/2603.01311 ；https://arxiv.org/abs/2606.19152

**结论**
- 调研的判断在我的检索覆盖范围内成立：NeurIPS/ICML/ICLR 上没有 LLM-agent 催化基准，唯一的 T3 LLM 催化基准 CatalystBench 是静态的。
- 限定条件：标题扫描查不到"通用化学/科学 agent 基准里的催化子集"，这一点列入"未能核实"。

---

## 1. CatalystBench（"A Comprehensive Multi-Task Benchmark for Advancing Language Models in Catalysis Science"）

### 1.1 发表状态与版本
- ICLR 2026 主会 Poster，decision 为 "Accept (Poster)"，海报位 P3-#1104，作者 Xueqing Chen 等 8 人（中科院计算机网络信息中心、自动化所等）。https://iclr.cc/static/virtual/data/iclr-2026-orals-posters.json ；https://iclr.cc/virtual/2026/poster/10007000
- 已进入 ICLR 2026 proceedings，PDF 首页标注 "Published as a conference paper at ICLR 2026"。https://proceedings.iclr.cc/paper_files/paper/2026/hash/3449f32354933cd6f063112897c406f2-Abstract-Conference.html ；https://proceedings.iclr.cc/paper_files/paper/2026/file/3449f32354933cd6f063112897c406f2-Paper-Conference.pdf
- arXiv 上没有这篇论文。export API 按 ti:CatalystBench 和 abs:CatalystBench 检索均为 0 条。http://export.arxiv.org/api/query?search_query=ti:CatalystBench

### 1.2 数据与代码可得性、许可
- 摘要和正文都写着 "We will publicly release both the CatalystBench benchmark and the CatalystLLM model"，正文中没有给出任何数据或代码链接。https://proceedings.iclr.cc/paper_files/paper/2026/file/3449f32354933cd6f063112897c406f2-Paper-Conference.pdf
- 复现声明说数据处理和评测代码在 supplementary materials 中。proceedings 上确有补充材料 zip，但只有 137,636 字节（HEAD 请求得到），我没有下载。按体积推断，它不可能装下 26,911 条样本的全集，更可能只有代码。这是推断，未核实。https://proceedings.iclr.cc/paper_files/paper/2026/file/3449f32354933cd6f063112897c406f2-Supplemental-Conference.zip
- 在 Hugging Face 上搜索 CatalystBench / CatalystLLM，数据集和模型都为空。https://huggingface.co/api/datasets?search=CatalystBench ；https://huggingface.co/api/models?search=CatalystLLM
- 限定 github.com / huggingface.co 域名的网页检索也没有找到官方仓库。GitHub 站内搜索返回 429。
- 结论：截至今天，数据未发布，许可未知。8 个上游数据源各有许可，例如 OC20-Dense 是 CC-BY-4.0，ScienceDB 和 figshare 上的两份 CO2RR 文本挖掘数据另有条款。https://facebookresearch.github.io/fairchem/oc20dense/

### 1.3 规模、子任务、划分、元数据
- 共 8 个任务、26,911 条样本（PDF Fig. 3、Table 3）：

  | 任务 | 条数 |
  |---|---:|
  | ME（材料抽取） | 2,480 |
  | SE（合成抽取） | 6,612 |
  | RMC（调控方法分类） | 2,364 |
  | RSC（调控方案理解，生成式） | 4,307 |
  | AP（吸附能预测） | 3,000 |
  | d-CP（d 带中心预测） | 3,000 |
  | FP（形成能预测） | 3,000 |
  | FEP（法拉第效率预测） | 2,148 |

  来源：https://proceedings.iclr.cc/paper_files/paper/2026/file/3449f32354933cd6f063112897c406f2-Paper-Conference.pdf
- 数据来源有 8 个：两份 CO2 电还原文本挖掘语料、Solution-based synthesis（35,675 条程序）、OC20-Dense、CMD、SACs、Catalysis-Hub、Materials Project（App. A.1）。同上 PDF。
- 内容明显偏向 CO2RR：ME/SE/RMC/FEP/RSC 都来自 ElectroCatalytic Reduction 1 & 2。
- 题面由 GPT-4o 生成的多样化模板填充。RSC 的问答对由 GPT-4o 借助 SciQAG 生成，再经专家筛选（§3.2.1、App. A.2）。同上 PDF。
- 划分：每个任务按 "catalyst material type" 取 15% 作测试集（§5.1），其余用于微调。这是按材料类型分组的划分，不是时间划分，也不是模板划分。同上 PDF。
- 元数据：每条样本属于某个任务类型（抽取、分类、回归、生成），回归题带化学式、晶面、吸附位点（AP 题例如 "Ti18Pd54 (2 1 0) … hollow"）。论文没有描述反应类别、机理之类可供记忆键使用的结构化字段，数据也没有公开，无法逐条确认。

### 1.4 评分
- 抽取和分类：Accuracy 与 balanced F1。回归：MAE 与 R²。这些是确定性的。https://proceedings.iclr.cc/paper_files/paper/2026/file/3449f32354933cd6f063112897c406f2-Paper-Conference.pdf （§5.3）
- RSC（生成式）用三种评分：
  - STS 语义相似度；
  - gpt-4o 和 deepseek-r1 两个 LLM 裁判，按 reasonableness、accuracy、usability 三项打 1–10 分；
  - 领域专家在 100 条子集上人工评分。论文报告 LLM 分与专家分的 Pearson r 为 0.89。

  也就是说，这个子任务依赖 LLM 裁判和人工评分。同上 PDF（§5.3、App. C）。

### 1.5 已发表数值（Table 1、Table 2）
- 闭源模型里最强的是 gpt-4.1：ME ACC 0.98、SE ACC 0.91、RMC ACC 0.75、FEP R² 0.56、AP R² 0.61、d-CP R² 0.59、FP R² 0.65。同上 PDF。
- 作者微调的 CatalystLLM（ChemLLM-7B 加 LoRA 和多头 MFT）：AP R² 0.81、RMC ACC 0.81、FEP R² 0.73。在 SE 上 gpt-4.1 反而更高（0.91 对 0.89）。同上 PDF。
- RSC 专家分：CatalystLLM 0.75，gpt-4.1 0.56，deepseek-v3 0.57。同上 PDF。
- 测过的模型都不是当前前沿：claude-3、Gemini-2.5（flash preview）、gpt-3.5、gpt-4o、gpt-4.1、deepseek-v3 以及若干 7B 开源模型。没有 GPT-5 系列、Claude 4 系列或推理模型。
- 没有任何 agent、检索或记忆系统的结果。

### 1.6 余量、饱和与污染
- 抽取任务已接近天花板（ME 0.98/0.99）。
- 数值回归（AP、d-CP、FP、FEP）对不带工具的 LLM 只有 R² 约 0.6。但这类题本质上是从文本猜 DFT 数值，headroom 测的是"记住数据库"而不是推理能力。
- 污染风险高。AP 来自 OC20-Dense 和 SACs，FP 来自 Materials Project，这些都是可公开检索的数据库，检索型 agent 可以直接查到答案。

### 1.7 任务流适用性
- 理论上可以按任务类型或材料类型排序，并留出某个任务族（例如 d-CP 或 FEP）。
- 泄漏风险很直接：同一数据库衍生的回归题，题面模板相同、组分相近，记忆或检索相当于在做 kNN 回归。
- 实际问题是数据未公开，目前无法构建任务流。

### 1.8 单次全量成本（假设）
- 测试集约 0.15 × 26,911 ≈ 4,040 题（按论文比例推算）。假设每题输入 0.5k token、输出 2k token，按假设单价（每百万输入 2–5 美元、输出 10–25 美元）计，单次约 85–210 美元。RSC 的双裁判另需约 10 美元。
- 带检索和记忆的 harness（每题 4 次调用、额外 6k 上下文）约 0.5k–1.3k 美元一遍。单价请替换为实际报价。

### 1.9 陷阱
- 数据未发布，承诺发布但无链接。
- RSC 依赖 LLM 裁判。
- 题面由 GPT-4o 模板生成。
- 偏向 CO2RR。
- 测试划分规则只有一句话描述。
- 回归题可以被数据库检索直接回答。
- 基线模型陈旧。

### 1.10 结论：avoid（在发布前）
- 它是唯一的 T3 级 LLM 催化基准，但截至今天拿不到数据，所以不能放进任何指标。
- 即使将来发布，也只适合作为 sanity_only 的"催化知识探针"：静态、无工具、抽取已饱和，而且部分依赖 LLM 裁判。

---

## 2. ZeoBench（"A Benchmark for Self-Supervised Learning on 3D Zeolite Representations"）

### 2.1 发表状态与版本
- NeurIPS 2026 Evaluations & Datasets Track，decision 为 "Accept (poster)"，sourceurl 为 `NeurIPS.cc/2026/Evaluations_and_Datasets_Track`。https://neurips.cc/static/virtual/data/neurips-2026-orals-posters.json ；https://neurips.cc/virtual/2026/poster/139578
- arXiv 2611.09880 v1 提交于 2026-11-06，comment 写的是 "NeurIPS 2026 Datasets and Benchmarks Track"（官方 track 名为 E&D）。https://arxiv.org/abs/2611.09880

### 2.2 数据与代码可得性、许可
- arXiv 论文许可为 CC BY-NC-SA 4.0。https://arxiv.org/html/2611.09880v1
- 代码仓库 https://github.com/cvl-umass/ZeoBench 有 5 次提交，0 star。根目录文件列表里没有 LICENSE，About 栏也没有许可信息。https://github.com/cvl-umass/ZeoBench
- README 说数据需要按预处理指南，用 Zeo++ 从 IZA-SC 和 PCOD 结构自行生成距离网格。仓库提供 splits 和配置。https://raw.githubusercontent.com/cvl-umass/ZeoBench/main/README.md

### 2.3 规模、任务、划分
- 共 331k 个全硅沸石结构：20k 验证、10k 测试、301k 用于预训练。下游任务是 6 种长链烃（C18、C24、C30、2C17、4C17、22C16）的 Henry 常数回归，评测方式为线性探测和微调，并做多档标注量子集，外加 MOF 迁移。https://arxiv.org/html/2611.09880v1 （§3.1、App. A.1.4）
- 评分是回归误差（越低越好），确定性。C18 全量训练（70k）时 DINO 3.2、ZeoNet 3.7。同上。

### 2.4 结论：avoid
- 这是 3D 自监督表示学习基准，不涉及 LLM、agent、文本或工具调用，与本项目的冻结 API 模型协议无关。
- 没有 agent 或 LLM 结果。headroom 对本项目而言是 unknown。
- 许可是非商业的（论文 CC BY-NC-SA），仓库没有许可文件。

---

## 3. OSDA Agent 的评测（ICLR 2025）

### 3.1 发表状态
- ICLR 2025 主会，decision 为 "Accept (Spotlight)"。iclr.cc 海报页写的是 "2025 Poster"，decision 字段是 Spotlight。https://iclr.cc/static/virtual/data/iclr-2025-orals-posters.json ；https://iclr.cc/virtual/2025/poster/30683
- 已进入 proceedings，并附有 Supplemental。https://proceedings.iclr.cc/paper_files/paper/2025/hash/f38fbf326eb71f4749d04102323f7f79-Abstract-Conference.html
- arXiv 上按标题检索为 0 条。

### 3.2 数据与代码
- 论文 PDF 只链接了第三方资源：Jensen 数据集（github.com/olivettigroup/OSDA_Generator）、OSDB（zeodb.mit.edu）、SMILES-BERT、VOID。没有给出本文的代码仓库。https://proceedings.iclr.cc/paper_files/paper/2025/file/f38fbf326eb71f4749d04102323f7f79-Paper-Conference.pdf
- 网页检索和 GitHub 搜索都没有找到官方实现（GitHub 搜索 "OSDA Agent" 只命中无关仓库）。
- 评测器里的结合能神经网络是作者自己在 OSDB 上训练的，没有发布。
- 结论：评测流程不可直接复现。

### 3.3 规模与评分
- 数据：
  - OSDB 有 112,400 个 OSDA–沸石对（549 个 OSDA、209 个骨架），带结合能；
  - Jensen 数据集有 5,663 条合成路线、758 个 OSDA。
  - 来源：同上 PDF §3.1。
- 评测在两个骨架上进行：AFI 和 LTA。附录另测了 LEV、AEI、AFX、ITE、MOR。每个骨架用 OSDA Agent 和纯 GPT-4 各生成约 100 个分子，MolT5 和 BioT5 各约 500 个。同上 PDF §5.1、§5.2.3。
- 指标有 7 个：Validity（RDKit 经验规则）、BLEU、Morgan、MACCS、RDK 相似度、Energy Distance、KL。全部以文献 OSDA 分布为参照，是确定性计算，但没有"正确答案"。另有一个优化实验：10 个 OSDB 分子各重复 5 次，SCScore 从 3.45 降到 2.46，结合能平均 −6.71 kcal/mol。同上 PDF Table 1、§5.3。
- 数值（Table 1）：AFI 上 OSDA Agent 的 Validity 为 1.000，GPT-4 为 0.440；LTA 上分别为 1.000 和 0.471。Actor 用 GPT-4，Self-reflector 用 GPT-4o。同上 PDF。

### 3.4 余量、任务流、成本、陷阱
- Validity 已经饱和（1.000）。其余指标是分布距离，没有明确上限。
- 只有 2–7 个骨架，每个骨架一个开放式生成任务，凑不出几十到上百题的任务流。
- 成本很低：2 个骨架 × 100 个分子 × 约 8 次调用 × 3k token，约 5M token，按假设单价约 20–60 美元。真正的成本在于重训结合能预测器。
- 陷阱：
  - 评测器未发布；
  - 指标以文献分布为参照，新颖性与相似性互相矛盾；
  - 骨架太少；
  - 原文的 memory 只在单次运行内有效。

### 3.5 结论：case_study（低优先级）
- 只能作为"沸石模板设计"的个案演示，而且需要自行重建评测器。不能作为指标。

---

## 4. ChemReasoner 的评测（ICML 2024）

### 4.1 发表状态与版本
- ICML 2024 Poster，PMLR 235:46351–46374。https://proceedings.mlr.press/v235/sprueill24a.html ；https://icml.cc/static/virtual/data/icml-2024-orals-posters.json
- arXiv 2402.10980 共 5 个版本，v5（2024-12-09）的 comment 为 "accepted by ICML 2024, final version"，论文许可 CC BY 4.0。https://arxiv.org/abs/2402.10980 ；https://arxiv.org/html/2402.10980v5

### 4.2 数据与代码可得性、许可
- 仓库 https://github.com/pnnl/chemreasoner 公开，有 1,396 次提交，67 star。README 给出 ICML 复现脚本 `src/scripts/run_icml_queries.py` 和 `src/launch_scripts/run_icml.sh`，运行需要 Azure OpenAI 的 .env、本地 redis，以及 ext/ocp 子模块。https://raw.githubusercontent.com/pnnl/chemreasoner/master/README.md
- 许可在 COPYRIGHT.md 中，是 Battelle（PNNL）BSD 式条款，允许再分发和修改。没有单独的 LICENSE 文件（访问返回 404）。https://raw.githubusercontent.com/pnnl/chemreasoner/master/COPYRIGHT.md
- 查询集是 `data/input_data/dataset.csv`，共 146 行：

  | 类别 | 行数 |
  |---|---:|
  | OpenCatalyst | 86 |
  | BioFuels | 29 |
  | RWGS | 10 |
  | CO2ToEthanol | 10 |
  | CO2ToMethanol | 10 |
  | COToMethanol | 1 |

  论文写的是 145 条（86 / 39 / 20）。CSV 里还有明显重复的 BioFuels 提示（例如 "acetate … High Conversion" 出现两次）。https://raw.githubusercontent.com/pnnl/chemreasoner/master/data/input_data/dataset.csv

### 4.3 任务、评分与元数据
- 题面是开放式自然语言查询，例如 "Generate a list of top-5 {metallic catalysts} for the adsorption of *OH."。没有标准答案。同上 CSV。
- 奖励由 GNN 计算：
  - 吸附类查询：用 OC20 的 GemNet-dT 做 L-BFGS 结构弛豫（上限 64 步），奖励是预测吸附能。
  - CO2 转化类查询：在 2 条反应路径上取"最大能量爬升最小化"，即 r(c) = −min_p max_t (E_t − E_{t−1})，每次奖励需要 9,216 次 GNN 推理。
  - 来源：https://arxiv.org/html/2402.10980v5 （§3.3、§5.2、App. C.1、C.5）
- 给定 GNN 权重时评分是确定性的，但它由代理模型定义，不是 DFT 真值。作者自己说 DFT 奖励 "diverge in some cases significantly from GNN predictions"（§5.3，Table 3）。同上。
- 可用作记忆键的元数据有：类别（OpenCatalyst / BioFuels / CO2-Fuel）、吸附物（例如 *O、*OH、*COOH）、目标反应（RWGS、CO2→甲醇/乙醇）、催化剂类型约束（metallic / bimetallic）。

### 4.4 已发表数值
- Table 1 报告的是"最佳推荐催化剂的最终奖励"：
  - GPT-4 的 ChemReasoner-Planner：2.36 / 4.15 / 0.01（OpenCatalyst / BioFuels / CO2-Fuel）；
  - ChemReasoner-Expert：1.90 / 3.90 / 0.45；
  - Chain-of-Thought：0.37 / 2.08 / −0.62；
  - Self-Consistency：0.73 / 2.08 / −0.54。
  - 只测了 GPT-3.5 和 GPT-4，Llama2 因指令遵循差被放弃。来源：https://arxiv.org/html/2402.10980v5
- 网页检索没有找到后续工作在这套查询上报告过 agent、检索或记忆系统的结果。

### 4.5 余量、任务流、成本、陷阱
- 奖励没有上限，headroom 判为 unknown。换用更强的 oracle（例如 UMA）后数值不可与原文比较。
- 任务流方面，可以按类别和吸附物排序，例如留出 CO2-Fuel 或某类含 N 吸附物。但很多查询的"好答案"高度重叠（Pt、Ni、Cu 等），BioFuels 里还有重复提示，记忆会直接把答案带到后续题，迁移被高估。
- 成本（假设）：每条查询约 50–150 次 LLM 调用，每次约 2k 输入、0.5k 输出，145 条约 15–45M 输入、4–11M 输出，按假设单价约 70–500 美元一遍。GNN 弛豫粗估需要数十 GPU 小时（未实测）。
- 陷阱：
  - 没有真值，存在对代理 oracle 的 reward hacking；
  - 结构生成只支持预定义晶格（fcc/bcc/hcp）；
  - 代码依赖旧版 ocp 子模块和 Azure 接口；
  - 原文结果只有 2024 年的 GPT-3.5/4。

### 4.6 结论：case_study
- 它是唯一一个代码和查询都公开、发表在 T3 的 LLM 多相催化 agent 评测，适合作为"开放式催化假设搜索"的案例。做法是用 UMA 或 MLIP 当 oracle，加 DFT 抽查，在匹配预算下与原 Planner/Expert 比较。
- 由于没有真值，且查询重叠，不宜作为 headline 或主要的 secondary 指标。

---

## 5. AA20（Adsorb-Agent 的 20 个体系；"AA20" 是 AdsMind 取的名字）

### 5.1 发表状态
- 来源论文 Adsorb-Agent 的 arXiv 2410.16658 有 4 个版本，v4 发布于 2025-07-08，许可 CC BY 4.0。https://arxiv.org/abs/2410.16658
- 期刊版为 Digital Discovery 5, 617–629（2026），DOI 10.1039/d5dd00298b，许可 CC BY-NC 3.0（Crossref 元数据）。RSC 页面今天返回 403。https://api.crossref.org/works/10.1039/d5dd00298b
- 不是 NeurIPS/ICML/ICLR 论文。"AA20" 这个名字出自 AdsMind（arXiv 2606.19152，v1，2026-06-17，预印本）。https://arxiv.org/abs/2606.19152

### 5.2 数据、代码、许可
- Adsorb-Agent 的实现在 https://github.com/hoon-ock/CatalystAIgent ，有 50 次提交。仓库页面没有显示许可。https://github.com/hoon-ock/CatalystAIgent
- 冻结的 AA20 输入在 AdsMind 仓库的 `datasets/cmu20/`（20 个 slab 和一个清单），代码许可是 MIT。https://github.com/AI4QC/AdsMind ；https://raw.githubusercontent.com/AI4QC/AdsMind/main/datasets/README.md
- NOTICE 说明这些输入是用 Materials Project 体相结构（CC-BY-4.0）经 fairchem/OCP demo API（AdsorbML）重新构建的。https://raw.githubusercontent.com/AI4QC/AdsMind/main/datasets/NOTICE.md
- 清单备注显示，AA20 并不是对原 Adsorb-Agent 体系的逐字复刻：
  - 第 17–19 例的吸附物是 "Best-available reconstruction from sanitized filename"；
  - 第 20 例写着 "case directory is empty and needs archival repair"。
  - 来源：https://raw.githubusercontent.com/AI4QC/AdsMind/main/datasets/cmu20/cmu20_manifest.csv
- Adsorb-Agent 原文说这些体系 "randomly selected from the Open Catalyst 2020-Dense (OC20-Dense) dataset"。https://arxiv.org/html/2410.16658v4

### 5.3 规模、元数据、评分
- 共 20 例：15 例 intermetallic、5 例 monometallic。reaction_class 分布为 ORR 6、COMPLEX 6、HER 4、NRR 4。吸附物有 H、NNH、OH、CH2CH2OH、OCHCH3、ONN(CH3)2。清单带有 surface_family、miller_index、reaction_class 字段。同上 CSV。
- Adsorb-Agent 的指标有三个：SR（与算法枚举的最低能相当）、LEDR（找到更低能量）、RSR（搜索空间缩减）。参照对象是 EquiformerV2 弛豫后的算法基线，不是 DFT。GPT-4o 的结果是 SR 84%、LEDR 35%。https://arxiv.org/abs/2410.16658 ；https://arxiv.org/html/2410.16658v4
- AdsMind 在 AA20 上的结果：
  - 成功率 100%，每例 4.11 次 MLFF 弛豫，后端为 Gemini-2.5-Pro、GPT-5.4、Claude-Sonnet-4.6、Grok-4，温度 0，力场为 MACE-MP-0 small（CPU）。https://arxiv.org/html/2606.19152v1
  - 这里的成功率指"得到有效的分子吸附构型"，发生解离或重排算失败（"Natural chemical failures … are retained in the success-rate denominator"），并不表示找到了全局最低。同上。
  - 在 0.01 eV 容差下，启发式枚举（AA20 每例中位数 56 个位点）在 20 例中的 8 例找到了比 AdsMind Full 更低的 MLFF 能量。同上（§III.1）。
  - 在 6 个 AA20 体系上用 VASP/PBE 校验：AdsMind 对 PBE 的 MAE 为 1.55 eV，Adsorb-Agent 为 1.84 eV。AdsMind 只是保住了吸附能符号。同上（Fig. 2 说明）。

### 5.4 余量、任务流、成本、陷阱
- 按 SR 口径已经饱和（100%）。按能量最优性还有余量，但参照物是 MLIP，而 MLIP 相对 DFT 的误差（MAE 约 1.5 eV）远大于目标精度 0.1 eV。
- 只有 20 题，做不了有意义的任务流或留出家族。
- 成本很低：每例约 20–25 次调用 × 6k token，20 例约 3M token，按假设单价约 10–30 美元，外加 CPU 上的 MACE 弛豫。
- 陷阱：
  - 输入是重建的；
  - 第 20 例的目录为空，且该吸附物是致癌亚硝胺，应排除；
  - 没有 DFT 真值；
  - 原 Adsorb-Agent 仓库没有许可。

### 5.5 结论：sanity_only
- 只能用作冒烟测试，即与 AdsMind 四个骨干的结果并列，证明我们的 harness 能跑通吸附构型搜索。

---

## 6. OCD-GMAE62（AdsMind 的第二个集合）

### 6.1 来源与状态
- 这是从 AdsMT 的 OCD-GMAE 数据集中选出的 62 例子集。https://arxiv.org/html/2606.19152v1 ；https://raw.githubusercontent.com/AI4QC/AdsMind/main/datasets/NOTICE.md
- OCD-GMAE 来自 AdsMT 论文 "A multi-modal transformer for predicting global minimum adsorption energy"，Nature Communications 16, 3232（2025），CC BY 4.0。https://api.crossref.org/works/10.1038/s41467-025-58499-7
- OCD-GMAE 由 OC20-Dense 清洗得到：973 个组合、967 个表面、74 种吸附物，GMAE 范围 −8.0 到 6.4 eV。代码 MIT，数据在 Zenodo / Figshare。https://raw.githubusercontent.com/schwallergroup/AdsMT/main/README.md
- AdsMind 本身是 arXiv 预印本（v1，2026-06-17），不在 T3 会议。https://arxiv.org/abs/2606.19152

### 6.2 数据与元数据
- 清单 `datasets/ocd62/ocd62_manifest.csv` 有 62 行，字段包括 surface_family、adsorbate SMILES、reaction_class、surface_elements、bare_slab_atoms、y_relaxed（每例的 DFT 全局最低吸附能，例如 Hf16Zn48 + C(=O)C 为 −6.112799 eV）和 site_indices。https://raw.githubusercontent.com/AI4QC/AdsMind/main/datasets/ocd62/ocd62_manifest.csv
- 分布：intermetallic 48、compound 13、monometallic 1。reaction_class 为 GENERALIZATION 56、ORR 3、HER 3。吸附物最多的是 [NH2]（6 例），其次是 [CH]=O（5 例）。同上。

### 6.3 评分与数值
- AdsMind 的 Tier 1 是 62 例 × 5 个变体 × 4 个后端，共 1,240 次运行。Full 成功率 98.8%（245/248），1-Shot 为 89.5%（222/248），每例 4.67 次弛豫。1-Shot 相对 Full 的平均 ΔE 为 +0.329 eV。Tier 2 是 12 例 × 3 次重复的稳定性审计。https://arxiv.org/html/2606.19152v1 （§II.5、§III.3、Table 1）
- 评分和 AA20 一样：成功率加 MLFF 能量的相对差。正文没有用清单里的 DFT 标签 y_relaxed 打分。同上。

### 6.4 余量、任务流、成本、陷阱
- 成功率接近饱和。相对 DFT 标签的成功率（例如 0.1 eV 内）没有人报告过，headroom 为 unknown。
- 任务流方面，可以按 surface_family 留出（13 个 compound 是天然的 OOD 家族），也可以按吸附物元素（含 N 或含 O）留出。同一吸附物会重复出现 3–6 次，记忆可以迁移"结合模式"，但不会泄漏数值答案，前提是对 agent 隐藏 y_relaxed 和 site_indices 两列。
- 成本：每例约 25 次调用 × 6k token，62 例约 9M 输入、1.5M 输出，按假设单价约 35–90 美元一遍，力场跑在 CPU 上。
- 陷阱：
  - 清单本身就含答案列，必须隐藏；
  - OC20 的 RPBE 参考态与 MACE-MP-0（PBE）的总能定义不同，换 oracle 后要重新对齐能量参考；
  - 只有 62 例；
  - 唯一的外部结果来自预印本。

### 6.5 结论：case_study
- 它比 AA20 好：有 DFT 标签，有 compound 这个 OOD 家族，也有四个前沿骨干的可比结果。适合作催化案例或外部对照。
- 但规模和发表层级都撑不起 headline。

---

## 7. Open Catalyst（OC20 / OC22 / OC20-Dense 与 AdsorbML）作为 agent 任务

### 7.1 发表状态与许可
- OC20：ACS Catalysis 2021。fairchem 文档给出 133M+ 次 DFT 计算、约 460K 条弛豫、82 种吸附物、55 种元素，任务为 S2EF / IS2RE / IS2RS，许可 CC-BY-4.0。https://facebookresearch.github.io/fairchem/oc20-1/
- OC22：ACS Catalysis 2023，约 62K 个氧化物体系，任务为 S2EF-Total、IS2RE-Total、IS2RS，许可 CC-BY-4.0。https://facebookresearch.github.io/fairchem/oc22/
- OC20-Dense / AdsorbML：npj Computational Materials 9, 172（2023），arXiv 2211.16486 v3（2023-09-15）。https://arxiv.org/abs/2211.16486
  - 规模为 85,658 个构型、约 1,000 个吸附物+表面体系，用于全局最低吸附能评测，许可 CC-BY-4.0。https://facebookresearch.github.io/fairchem/oc20dense/
  - 数据包是 LMDB（压缩后 654 MB）和 ASE 轨迹（29 GB），另附 oc20dense_targets.pkl 与 mapping。同上。
- fairchem 代码许可为 MIT。https://raw.githubusercontent.com/facebookresearch/fairchem/main/LICENSE.md
- 这些都是期刊论文，不是 NeurIPS/ICML/ICLR 基准，但被 T3 论文当作标准评测使用：UMA（NeurIPS 2025 spotlight）在 Table 4 报告了 AdsorbML success rate，AdsorbDiff（ICML 2024）和 CatFlow（ICML 2026）也都基于 OC20。https://neurips.cc/static/virtual/data/neurips-2025-orals-posters.json ；https://arxiv.org/html/2506.23971 ；https://icml.cc/static/virtual/data/icml-2026-orals-posters.json
- 官方排行榜（Hugging Face 上的 fairchem_leaderboard）只收 OC20 的 S2EF / IS2RE 等 MLIP 预测，没有 LLM 或 agent 赛道。https://facebookresearch.github.io/fairchem/leaderboard/

### 7.2 划分与元数据（适合做留出家族）
- OC20-Dense 从 OC20 的 val/test 中，在 ID、OOD-Adsorbate、OOD-Catalyst、OOD-Both 四个子划分各取约 250 个组合，并说明 "No data from OC20-Dense is used for training"。https://arxiv.org/html/2211.16486v3
- 每个系统都有 system_id，以及吸附物、体相、晶面等元数据（mapping 文件），每个枚举构型都有 DFT 能量。https://facebookresearch.github.io/fairchem/oc20dense/

### 7.3 评分与已发表数值
- Success rate 定义为：预测的最低能量落在 DFT 最低能量 0.1 eV 以内或更低。这是确定性的。AdsorbML 混合方案（MLIP 弛豫加 DFT 单点）在约 2000 倍加速下达到 87.36%。https://arxiv.org/abs/2211.16486
- 纯 ML 方案的结果（UMA 论文 Table 4）：UMA-M-1.1 72.25%，UMA-S-1.1 66.80%，UMA-S-1.2 66.19%。https://arxiv.org/html/2506.23971
- LLM-agent 方面，在完整的 OC20-Dense（约 1,000 个系统）上没有任何已发表结果。只有 Adsorb-Agent 的 20 个体系（以 EquiformerV2 为参照）和 AdsMind 的 62 例子集（以 MLFF 为参照，见第 5、6 节），以及 Catalyst-Agent（用 UMA + AdsorbML 跑 ORR/NRR/CO2RR 筛选，平均 1.40–3.41 次尝试找到一个成功材料，arXiv v3 2026-07-13，预印本）。https://arxiv.org/abs/2603.01311
- OC22 没有"全局最低"类的密集真值，作为 agent 任务只能当 oracle（UMA 的 oc22 任务）来用，没有现成的 agent 评测。

### 7.4 作为任务流的设计可行性
- 池模式：agent 在每个系统的枚举构型（平均约 86 个）里挑 k 个"付费查询"，查询结果直接读 DFT 能量，不产生 DFT 成本，结果确定，可与 heuristic、random 枚举以及 UMA 排序在匹配预算下比较。
- 四个 OOD 子划分天然构成留出家族。吸附物、元素、晶面可以作为记忆键。
- 泄漏风险：同一体相或晶面会在多个系统中重复，同一吸附物的最佳位点类型也会重复。按 OOD-Catalyst 或 OOD-Both 留出可以测真实迁移，但必须禁止 agent 访问 OC20-Dense 的 targets 文件，并排除可检索到 OC20 能量的网页和工具。
- 成本（假设）：
  - 池模式下，1,000 个系统 × 约 8 次调用 × 8k token，约 64M 输入、8M 输出，按假设单价约 200–500 美元一遍；只用一个 OOD 子划分（约 250 个系统）时约为四分之一。
  - MLIP 弛豫模式下，每个系统约 10 次弛豫 × ≤300 步。按调研给出的 UMA-S 每秒约 53 步（100 原子，H100）估算，约 15–20 GPU 小时。这个速度我今天没有核实。

### 7.5 陷阱
- 现在没有任何"官方 agent 协议"，评审可能质疑"自建协议"。
- 池模式限定在枚举构型里，比真实的自由放置要简单。
- OC20 是非自旋极化的 RPBE，对 Fe/Co/Ni 等磁性金属的保真度有限。这是调研的结论，我今天没有复核。
- UMA 等 MLIP 的训练集是否覆盖 OC20-Dense 的构型需要确认，见"未能核实"。

### 7.6 结论：secondary
- 在这个家族里，它是唯一同时满足 DFT 真值、开放许可、规模约 1,000、天然 OOD 划分、确定性评分的候选，最适合构建催化任务流。
- 但它是"现成数据加我们自建的 agent 协议"，不是现成的 LLM 基准，所以定为 secondary，或者作为催化主案例。

---

## 8. MADE 中的催化部分（ICML 2026）

### 8.1 发表状态与可得性
- ICML 2026 主会，decision 为 "Accept (regular)"，PMLR 306:86002–86026。https://icml.cc/static/virtual/data/icml-2026-orals-posters.json ；https://proceedings.mlr.press/v306/malik26a.html
- arXiv 2601.20996 当前是 v2（2026-08-23），comment 为 "Poster at ICML 2026 Main Conference"。https://arxiv.org/abs/2601.20996
- 代码 https://github.com/diffractivelabs/MADE ，许可 MIT（Copyright 2025 Diffractive Labs）。运行需要 Materials Project API key，可选 Modal 和 W&B。https://raw.githubusercontent.com/diffractivelabs/MADE/main/LICENSE ；https://raw.githubusercontent.com/diffractivelabs/MADE/main/README.md

### 8.2 有没有催化部分
- 没有。全文只有参考文献标题里出现过一次 "catalysts"。环境是"相对给定凸包寻找热力学稳定化合物"：主结果覆盖三元、四元、五元金属间化合物各 10 个体系，附录另有硫族、卤化物、氧化物。没有吸附、表面或反应任务。https://arxiv.org/html/2601.20996v2 （§4.1、App. C.6）

### 8.3 评分与数值（供协议参考）
- 每个体系跑 5 个 episode，oracle 预算 50 次，oracle 是 orb-v3-conservative-inf-omat（MLIP）。指标为 AF、EF、AUDC、mSUN，给定 oracle 时是确定性的。同上。
- Table 1 的结果：
  - Chemeleon + MLIP 排序：AF 6.4、EF 5.3；
  - LLM Orchestrator（默认 GPT 5.1）：AF 5.4、EF 6.0。
  - 来源：同上。
- 换骨干的结果：Claude Sonnet 4.6 为 AF 4.8 / EF 5.9，DeepSeek v3.2 为 3.6 / 3.5，GPT 5.4 Nano 为 5.6 / 4.1。同上（App. C）。
- 每个 episode 用一块 T4 GPU，LLM 调用基于 DSPy。同上。
- 成本（假设）：30 个体系 × 5 个 episode × 约 100 次调用 × 7k token，约 100M 输入、10M 输出，按假设单价约 300–800 美元一遍，另需 GPU。

### 8.4 结论（就本家族而言）：secondary（不是催化）
- MADE 不能为催化提供任何题目。
- 它的价值在于提供 T3 级的"预算化闭环加 AF/EF"协议模板，并且有现成的 GPT 5.1 和 Claude Sonnet 4.6 对照数字。可以放进材料家族作为 secondary，或者把它的协议移植到第 7 节的 OC20-Dense 池模式。

---

## 家族结论

1. 本家族没有任何一项可以作为 headline：
   - 唯一的 T3 LLM 催化基准 CatalystBench 数据未发布，而且是静态问答，部分依赖 LLM 裁判；
   - ZeoBench 不是 LLM 基准；
   - OSDA Agent 和 ChemReasoner 是方法论文的自建评测，前者评测器未发布，后者没有真值；
   - AA20 和 OCD-GMAE62 规模小（20 / 62），出自预印本，以 MLIP 为参照，且 AA20 的 SR 已饱和；
   - MADE 不含催化任务。
2. 推荐用法是把催化当作 secondary 或主案例，不作为 headline：
   - 以 OC20-Dense / AdsorbML 构建池模式预算化任务流。DFT 全枚举真值，零 DFT 成本，CC-BY-4.0。用 ID → OOD-ads → OOD-cat → OOD-both 排序，把后两者作为留出家族。指标用 AdsorbML success rate（0.1 eV），在匹配预算下与 random、heuristic 枚举和 UMA 排序比较，协议形式借用 MADE 的 AF/EF。
   - 用 OCD-GMAE62 作外部对照，隐藏 y_relaxed 和 site_indices。它有 DFT 标签，也有 AdsMind 四个前沿骨干的结果。
   - 用 ChemReasoner 的查询集作开放式案例，oracle 用 UMA，加 DFT 抽查。
   - AA20 只作冒烟测试，并排除第 20 例。
3. headline 应来自其他家族中已在 NeurIPS、ICML 或 ICLR 发表、数据公开、评分确定的基准。

## 与此前调研不符之处

1. 调研称 AdsMind "saturates AA20"（bench_agentic.md 把 AA20 标为 "Saturated"，chem_agents_landscape 也建议因此回避）。
   - AdsMind 的 SR 只统计"得到有效分子吸附构型"，解离算失败，并不代表找到了全局最低。
   - 在 0.01 eV 容差下，启发式枚举在 20 例中的 8 例找到了比 AdsMind 更低的 MLFF 能量。
   - DFT 校验的 6 个体系上，AdsMind 对 PBE 的 MAE 为 1.55 eV。
   - 所以"饱和"只适用于可靠性口径，不适用于能量最优性。https://arxiv.org/html/2606.19152v1
2. 调研把 OCD-GMAE62 当作 AdsMind 自建、仅以 MLIP 为参照的小集合。实际上它是 AdsMT 的 OCD-GMAE（973 个组合，源自 OC20-Dense，Nature Communications 16, 3232, 2025，MIT 许可）的 62 例子集，清单里带有每例的 DFT 全局最低吸附能 y_relaxed 和 site_indices（也就是答案列），只是 AdsMind 没有用它打分。https://raw.githubusercontent.com/AI4QC/AdsMind/main/datasets/ocd62/ocd62_manifest.csv ；https://raw.githubusercontent.com/schwallergroup/AdsMT/main/README.md
3. 调研默认 AA20 就是 Adsorb-Agent 的 20 个 OC20-Dense 体系。AdsMind 仓库里的 AA20 实际上是用 Materials Project 体相加 OCP demo API 重建的，第 17–19 例的吸附物是从文件名"best-available reconstruction"得来，第 20 例的目录为空。https://raw.githubusercontent.com/AI4QC/AdsMind/main/datasets/cmu20/cmu20_manifest.csv ；https://raw.githubusercontent.com/AI4QC/AdsMind/main/datasets/NOTICE.md
4. 调研写 ChemReasoner 有 "145 queries"（86 / 39 / 20），这是论文的说法。公开的 dataset.csv 有 146 行（多一条 COToMethanol），BioFuels 里还有重复提示。用作任务流前需要去重。https://raw.githubusercontent.com/pnnl/chemreasoner/master/data/input_data/dataset.csv
5. 调研把 ZeoBench 的许可写成 "–"。实际上论文许可是 CC BY-NC-SA 4.0（非商业），GitHub 仓库没有 LICENSE 文件，数据需要用 Zeo++ 自行生成。https://arxiv.org/html/2611.09880v1 ；https://github.com/cvl-umass/ZeoBench
6. bench_agentic.md 说 Adsorb-Agent 的期刊状态"unverified (RSC 403)"。Crossref 确认它是 Digital Discovery 5, 617–629（2026），许可 CC BY-NC 3.0，与 bench_catalysis_materials.md 的说法一致。https://api.crossref.org/works/10.1039/d5dd00298b
7. 调研把 "catalysis parts of MADE" 列为待查对象，暗示 MADE 含催化内容。MADE 全文没有任何催化、吸附或表面任务，只在一条参考文献标题里出现 "catalysts"。https://arxiv.org/html/2601.20996v2
8. 调研对 OSDA Agent 的定位只有"T3 先例"，没有指出两点：它没有公开代码，评测器里的结合能神经网络也未发布，所以 Table 1 的数字（Validity 1.000 对 0.440/0.471，本次已在 proceedings PDF 中核对）无法用原评测器复现。https://proceedings.iclr.cc/paper_files/paper/2025/file/f38fbf326eb71f4749d04102323f7f79-Paper-Conference.pdf

## 未能核实

1. CatalystBench、OSDA Agent、ZeoBench 在 OpenReview 上的审稿分数和作者回复，包括调研所说的 CatalystBench 4/6/6/8 和 OSDA Agent 8/8/6。原因是 OpenReview 网页和 api2 都要求人机验证，没有绕过。
2. CatalystBench 与 OSDA Agent 补充材料 zip 的具体内容。按规则没有下载，只确认了 CatalystBench 的 zip 为 137,636 字节。
3. CatalystBench、CatalystLLM 或 OSDA Agent 是否有以其他名字发布的仓库。GitHub 站内搜索返回 429，只做了 HF API 和网页检索。
4. Adsorb-Agent 在 RSC 上的文章页（返回 403），改用 Crossref 元数据确认。
5. AdsMind Supporting Information 中 Energy Accuracy、Backend Robustness 等指标的定义，以及 Tier 2 的 12 例子集，没有读到。
6. UMA 等 MLIP 的训练数据是否包含 OC20-Dense 的构型或其 OC20 val/test 来源，这关系到池模式和弛豫模式的污染。
7. UMA 权重的门控和使用条款，以及 UMA-S 每秒约 53 步的速度数字。这两项都是调研给的，今天没有复核。
8. ChemReasoner 的 GemNet-dT 权重和 ext/ocp 子模块在当前环境能否复现原文数字，以及每条查询的实际 LLM 调用次数和 GPU 时长。本文的成本数字都是假设估算。
9. 通用化学或科学 agent 基准（例如 ChemBench、ScienceAgentBench）里是否藏有催化子集。标题扫描查不到这类子集。
