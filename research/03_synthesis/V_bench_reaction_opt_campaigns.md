# 核查报告：reaction_opt_campaigns 家族（基于高通量实验查找表的反应优化 campaign）

核查日期：2026-11-25。核查人：独立核查代理。全程只读：没有下载任何数据压缩包，没有执行任何仓库代码。CSV 只用 HTTP Range 读了表头和前几行预览，或只读了 `Content-Length`；唯一完整下载的是 arXiv 2509.00103v2 的论文 PDF。

**核查对象**
- ChemBOMAS、LGBO（ICLR 2026）、TagBO（NeurIPS 2026）三篇方法论文所用的 Suzuki、Buchwald–Hartwig 及相关查找表 campaign。
- 这些表的原始来源：Perera 2018、Ahneman 2018、Shields 2021。
- Olympus、EDBO / EDBO+、Summit（含 MTBO）、Iron Mind、GOLLuM 等 benchmark 平台与套件。

**核查方法**
- 论文页面：arXiv 摘要页与 HTML 全文；Iron Mind 没有 HTML 版，读的是 PDF。
- 会议与评审：ICLR / NeurIPS 虚拟会议海报页；OpenReview 搜索 API（`api2.openreview.net/notes/search`），可读 venue 字段与评审正文。
- 代码与数据：GitHub 仓库 HTML 文件树和 raw 文件（README、LICENSE、数据清单、data loader 源码、小型 JSON 配置、CSV 表头）；Hugging Face API 元数据。
- 出版信息：Crossref API；出版社页面（nature.com、iopscience）。
- 未能打开：pubs.acs.org 返回了很短的拦截页，没有尝试绕过，EDBO+ 的出版信息改用 Crossref 核实。

**说明**：本工作流转述的用户原话只有“不是我们的”。这句话含义不明，与本核查任务也不冲突，因此按计算任务执行，并在“未能核实”中记录了这一点。

---

## 0. 先回答任务里的两个前提

1. **“ChemBOMAS、LGBO、TagBO 都在 Suzuki / Buchwald 查找表上做 campaign”——不成立。**
   - 只有 ChemBOMAS 用了 Suzuki（Perera）、Arylation（Shields）和 Buchwald（Ahneman）三张表，其中 Buchwald 被拆成 sub-1 / sub-2 两个子集。https://arxiv.org/html/2509.08736v2 （§4.1、附录 C）
   - LGBO 一张反应产率表也没用。它的 dry benchmark 是 LNP3、Cross-barrel、Concrete、HPLC，附录另加 COF。https://arxiv.org/html/2605.17976v1 （§4.1、附录 C、E.1）；https://raw.githubusercontent.com/Xinzhe309/LGBO/main/docs/benchmark_data.md
   - TagBO 的 6 个任务里只有 1 个是反应：一个 384 格的固定底物 Suzuki 子集。其余是 OPV、有机激光分子、钙钛矿带隙、redoxmer、气相扩散结晶。https://arxiv.org/html/2610.14626v1 （§4.1、附录 C.1）
2. **“这些表衡量的是样本效率而不是最终产率，因为最佳发现值等于表内最大值”——基本成立。**
   - ChemBOMAS 的四个任务中：Suzuki（96.15）和 Buchwald sub-2（56.81）的最佳发现值就是表内最大值；sub-1 为 79.77 / 80.00，最大值 80.91；Arylation 为 81.26–82.23，最大值 84.65。https://arxiv.org/html/2509.08736v2 （Table 2、Table 5、§4.3 正文）
   - Iron Mind 指出：Suzuki conversion 表上随机采样的中位数约为 100%；在 20 次预算内，很多方法的中位数就等于最大值，图中用星号标出。https://arxiv.org/pdf/2509.00103v2 （Discussion、Figure 5 图注、Figure S12）
   - 因此这类表只能用早期预算指标衡量方法差异，例如 Step@95%、Pass@3/5、top-5% coverage、归一化 AUC。

---

## 1. Perera 2018 Suzuki–Miyaura HTE 表

### 1.1 发表状态与版本
- 原始论文：Perera et al., *Science* 359:429–434，2018-01-26，期刊论文。https://api.crossref.org/works/10.1126/science.aap9112
- 这张表在不同仓库中至少有 3 个版本：
  - **3,696 行**：EDBO / Olympus / Iron Mind 版。设计为 4 electrophile × 3 nucleophile × 7 base × 11 ligand × 4 solvent。https://raw.githubusercontent.com/the-matter-lab/olympus/main/src/olympus/datasets/dataset_suzuki_edbo/description.txt ；https://gomes.andrew.cmu.edu/iron-mind/datasets （Suzuki Doyle，size = 3696）
  - **5,760 行**：GOLLuM 版，单个文件 `suzuki_miyaura_data.csv`，约 4.07 MB。5,760 这个行数是此前调研解析 CSV 得到的，本次没有重新数行，只确认了文件存在和大小。https://github.com/schwallergroup/gollum/tree/main/data/suzuki-miyaura
  - **5,030 行**：ChemBOMAS 版，见其 Table 5。但同一篇论文附录 C.2 描述的设计是 4×3×11×7×4 = 3,696，两者自相矛盾，来源不明。https://arxiv.org/html/2509.08736v2

### 1.2 可得性与许可
- EDBO 仓库提供带 SMILES 的 `experiment_index.csv`（约 583 KB）以及 DFT、Mordred、one-hot 描述符文件；仓库许可为 MIT。https://github.com/b-shields/edbo/tree/master/experiments/data ；https://raw.githubusercontent.com/b-shields/edbo/master/experiments/data_loader.py
- Olympus 的 `dataset_suzuki_edbo` 为 MIT。https://github.com/the-matter-lab/olympus
- GOLLuM 版附带完整反应 SMILES 和 procedure 文本，许可为 Apache-2.0：LICENSE 文件是 Apache 2.0，但 GitHub 识别结果显示为 “Other”。https://raw.githubusercontent.com/schwallergroup/gollum/main/LICENSE
- 原始 Science SI 中数据本身的许可没有打开核实。需要注意，上述 MIT / Apache 许可是二次分发仓库的代码许可，不一定覆盖原始数据。

### 1.3 规模、划分与化学元数据
- 3,696 版：每个 electrophile × nucleophile 底物对是一个 308 格的 campaign（7×11×4），共 12 个底物对。https://raw.githubusercontent.com/the-matter-lab/olympus/main/src/olympus/datasets/dataset_suzuki_edbo/description.txt
- 每行的结构化字段有：electrophile、nucleophile、ligand、base、solvent 的 SMILES，以及 yield。https://raw.githubusercontent.com/b-shields/edbo/master/experiments/data/suzuki/experiment_index.csv （Range 预览）
- 适合作为记忆 key 的字段：反应类别（全部为 Suzuki）、离去基或卤素、亲核试剂类型（硼酸、硼酸酯等）、膦配体类别、碱、溶剂。
- 没有官方 train/test 划分，也没有官方 campaign 划分。
- 单位不统一：GOLLuM 版 Suzuki 的 `objective` 是 0–1 的分数（预览行 0.0476），其他版本用百分数。https://raw.githubusercontent.com/schwallergroup/gollum/main/data/suzuki-miyaura/suzuki_miyaura_data.csv （Range 预览）

### 1.4 评分与已发表数值
- 评分是查表，确定性，不涉及 LLM 评审或人工打分。
- ChemBOMAS 的结果（40 次迭代，每轮采样 0.1%，5 个种子）：最佳发现值 96.15，等于表内最大值，第 3 次迭代即达到；不加树的 BO 最佳为 83.16，到达自身 95% 最大值用了 16 次迭代，最佳值出现在第 38 次迭代。https://arxiv.org/html/2509.08736v2 （Table 2）
- Iron Mind 的 Suzuki_Doyle 是 6 个数据集之一；分数据集的结果在 Figure 5 和 S1–S2 中，以图为主，本次没有逐项抄录。https://arxiv.org/pdf/2509.00103v2
- 这张表没有人类基线。

### 1.5 余量、污染与 stream 适用性
- 最终产率已经饱和；早期预算指标还有余量。
- 污染风险高：数据 2018 年起公开，并被 EDBO、Olympus、GOLLuM、Iron Mind 等多个仓库转载。
- 适合拆成多个底物对 campaign，并按 electrophile 留出整个家族。
- 同一个 electrophile 的不同底物对之间，最优条件往往高度相关，会构成近重复泄漏；因此留出单位应是 electrophile，不应是底物对。

### 1.6 判定
**secondary**。可以作为 stream 中的一个反应家族，但它不是 T3 benchmark，也没有官方划分。

---

## 2. Ahneman 2018 Buchwald–Hartwig HTE 表

### 2.1 发表状态与版本
- 原始论文：Ahneman et al., *Science* 360:186–190，2018-04-13，期刊论文。https://api.crossref.org/works/10.1126/science.aar5169
- 各仓库的版本行数不一致：
  - Olympus 有 `buchwald_a–e` 五个文件，每个 792 行，设计为 3 aryl_halide × 22 additive × 3 base × 4 ligand。https://raw.githubusercontent.com/the-matter-lab/olympus/main/src/olympus/datasets/dataset_buchwald_a/description.txt
  - Iron Mind 页面写的是 size = 4600。https://gomes.andrew.cmu.edu/iron-mind/datasets
  - GOLLuM 有 `bh_reaction_1..5.csv` 五个文件。此前调研给出的 3,955 行本次没有重新数。https://github.com/schwallergroup/gollum/tree/main/data/buchwald-hartwig
  - ChemBOMAS 把数据按产物切成 5 份，从中选了两份，分别为 629 行和 765 行。都小于 792，原因论文没有说明。https://arxiv.org/html/2509.08736v2 （附录 C.3）

### 2.2 可得性与许可
- doylelab/rxnpredict（MIT）中有 `data_table.csv`。https://github.com/doylelab/rxnpredict
- EDBO 的 `aryl_amination/` 目录（MIT）含 SMILES 和 DFT / Mordred / one-hot 描述符。https://github.com/b-shields/edbo/tree/master/experiments/data
- Olympus（MIT）和 GOLLuM（Apache-2.0）也有转载。

### 2.3 规模、划分与化学元数据
- 这是本家族中结构最好的表。15 个 aryl halide = 5 个芳烃 × 3 个卤素（Cl / Br / I）。5 个芳烃分别是 4-CF₃-苯、4-OMe-苯、4-Et-苯、2-吡啶、3-吡啶；EDBO 的 `data_loader.py` 就按这 5 个芳烃定义 subset 1–5。https://raw.githubusercontent.com/b-shields/edbo/master/experiments/data_loader.py
- 每个 aryl halide 是一个 264 格的 campaign（22×3×4），共 15 个；按芳烃合并则是每个 792 格，共 5 个。
- 每行都带 aryl halide、additive（异噁唑类）、base、ligand 的 SMILES。可以构造的家族维度有：杂芳基与芳基、卤素、添加剂抑制效应。
- 文档质量问题：Olympus 的 `buchwald_e` 描述写成了 case "a"，属于复制粘贴错误。https://raw.githubusercontent.com/the-matter-lab/olympus/main/src/olympus/datasets/dataset_buchwald_e/description.txt

### 2.4 评分与已发表数值
- 评分是查表，确定性。
- ChemBOMAS：sub-1 最佳 79.77–80.00，表内最大值 80.91；sub-2 最佳 56.81，等于表内最大值，1–2 次迭代即达到。https://arxiv.org/html/2509.08736v2 （Table 2、Table 5）
- GOLLuM：从 10 个低于中位数的初始点出发，T5 编码器的高产率条件发现率从 24% 升到 43%，优于专家量子化学描述符和当时最好的 LLM（24–25%）；20 个种子，5 个 BH 反应全部参与。https://www.nature.com/articles/s42256-026-01283-z
- Iron Mind 论文称：在 BH 和 Reductive Amination 上，Anthropic 与 OpenAI 模型显著优于 BO（p < 0.001，Cliff's δ > 0.5）。https://arxiv.org/pdf/2509.00103v2 （Discussion）

### 2.5 余量、污染与 stream 适用性
- 早期指标有余量：top-5% coverage 最好只有 43%。
- 污染风险高，同 Perera 表。
- 最适合构造按留出芳烃或留出卤素的迁移。注意 3 个卤素共用同一组 264 种条件，它们的产率高度相关；以卤素为留出单位时，会和训练集形成近重复泄漏。建议以芳烃为留出单位。

### 2.6 判定
**secondary**。这是本家族中最适合 task stream 的表。

---

## 3. Shields 2021 直接 C–H 芳基化表，以及 EDBO / EDBO+

### 3.1 发表状态
- EDBO：Shields et al., *Nature* 590:89–96，2021-02-03。https://api.crossref.org/works/10.1038/s41586-021-03213-y
- EDBO+：Garrido Torres et al., *JACS* 144:19999–20007，2022-10-19。https://api.crossref.org/works/10.1021/jacs.2c08592

### 3.2 可得性与许可
- b-shields/edbo（MIT）的 `experiments/data/` 中有 `direct_arylation/` 和 `direct_arylation_extended/`（扩展配体集，entry 从 1728 开始编号），以及 `aryl_amination/`、`suzuki/`、`ligand_selection/`。https://github.com/b-shields/edbo/tree/master/experiments/data ；https://raw.githubusercontent.com/b-shields/edbo/master/experiments/data/direct_arylation_extended/experiment_index.csv （Range 预览）
- 人类玩家数据在 b-shields/EvML（MIT），对应 Nature 论文中“化学家 vs BO”的在线游戏：每个“工作日”跑 5 个实验，实验结果是真实数据。https://github.com/b-shields/EvML ；https://www.nature.com/articles/s41586-021-03213-y （Data availability）
- doyle-lab-ucla/edboplus（MIT）的 `examples/publication/` 下有 BMS_yield_cost、Crosscoupling、Suzuki、Virtual-experimentation 四组示例。https://github.com/doyle-lab-ucla/edboplus

### 3.3 规模与元数据
- 主表 1,728 格 = 12 ligand × 4 base × 4 solvent × 3 浓度 × 3 温度；每行有 base、ligand、solvent 的 SMILES，以及浓度、温度和 yield。https://raw.githubusercontent.com/b-shields/edbo/master/experiments/data/direct_arylation/experiment_index.csv （Range 预览）
- ChemBOMAS 仓库公开的唯一 dry 任务也是这张表：`options.json` 给出 12×4×4×3×3 的设计，带 Yield 和 Cost 两个目标。https://raw.githubusercontent.com/ShLab-ai4chem/ChemBOMAS-CMO/main/data/dry/00-basic/EDBO/options.json
- 但 ChemBOMAS 论文 Table 5 写的是 Arylation N = 3,678，与其自述的设计（附录 C.2）和公开的网格都对不上。https://arxiv.org/html/2509.08736v2

### 3.4 评分与已发表数值
- 评分是查表，确定性。
- **有人类基线**：Nature 论文结论为 BO 在平均优化效率（实验次数）和一致性两方面都优于人类决策。https://www.nature.com/articles/s41586-021-03213-y
- ChemBOMAS Arylation：最佳 81.26（正文）或 82.23（Table 2 中的 k-d 变体），表内最大值 84.65，是四个任务中唯一离天花板较远的。https://arxiv.org/html/2509.08736v2

### 3.5 stream 适用性与判定
- 只有一个底物、一个 campaign，不能构成家族。可以作为“人类 vs 智能体”的案例，或作为留出的单一反应类。
- **判定：case_study。**

---

## 4. ChemBOMAS 的评测协议

### 4.1 发表状态
- 论文：arXiv 2509.08736，v1 2025-09-10，v2 2025-11-10。作者共 19 人，第一作者 Dong Han、Zhehong Ai，末位作者包括 Yuqiang Li、Shufei Zhang。https://arxiv.org/abs/2509.08736
- **ICLR 2026 拒稿**：OpenReview XEkQu1ZWGN 的 venueid 为 `ICLR.cc/2026/Conference/Rejected_Submission`。DBLP 另有 CoRR 2025 记录 jMVUAg8dyg。https://api2.openreview.net/notes/search?term=ChemBOMAS ；https://openreview.net/forum?id=XEkQu1ZWGN
- 一份评审给出 rating 2、soundness 2、presentation 1，问题包括：指标定义不清；数据增强导致与基线的比较不公平；Table 4 没有方差；5 个种子不可靠。同上。
- 作者在 rebuttal 封面信中改称 “10 independent seeds”，而 arXiv v2 正文写的是 5 个种子。同上；https://arxiv.org/html/2509.08736v2 （§4.2）

### 4.2 可得性与许可
- 代码：ShLab-ai4chem/ChemBOMAS-CMO，MIT，只有 1 次提交。https://github.com/ShLab-ai4chem/ChemBOMAS-CMO
- 数据清单说明：dry 部分只有 `data/dry/**/EDBO`，即直接芳基化表；“unpublished task variants … are intentionally excluded”。所以 **Suzuki 和 Buchwald sub-1 / sub-2 的切分没有公开**，无法精确复现。https://raw.githubusercontent.com/ShLab-ai4chem/ChemBOMAS-CMO/main/docs/data-manifest.md ；https://github.com/ShLab-ai4chem/ChemBOMAS-CMO/tree/main/data/dry
- 预训练的 8B 模型在 HF `AI4Chem/ChemBOMAS-basemodel`，公开、不设门槛，2026-09-24 创建，未标许可。https://huggingface.co/api/models/AI4Chem/ChemBOMAS-basemodel
- 预训练语料是 Pistachio 的约 5 万条反应。Pistachio 是商业数据库，第三方无法复现这一步。https://arxiv.org/html/2509.08736v2 （§4.1、附录 C.1）

### 4.3 协议与数值
- 协议：40 次迭代；用 1% 的数据做先验和 LLM 微调；每轮采样 0.1%。https://arxiv.org/html/2509.08736v2 （§4.2）
- 指标：Best Found、Initial、95% Max Iter、Best Iter（Table 2）。
- 前沿模型做零样本产率回归，R² 全为负：GPT-5 在 Suzuki / Arylation / Buchwald 上分别为 −0.55 / −1.04 / −1.04；GPT-4o 为 −1.80 / −2.63 / −1.03（Table 1）。这说明前沿模型没有记住逐行产率，但不能据此排除它们记住了“哪种配体最好”这类结论。https://arxiv.org/html/2509.08736v2

### 4.4 陷阱
- 拒稿论文；切分未公开；数据集行数与论文自述的设计互相矛盾。
- 用 1% 真实标签微调回归器来生成伪数据，等于把部分标签信息带进了“先验”。

### 4.5 判定
**avoid** 作为 benchmark 协议；只适合作为需要引用和对比的基线方法。

---

## 5. LGBO 的评测协议

### 5.1 发表状态
- **ICLR 2026 poster**：OpenReview LktUOZayG9 的 venue 为 “ICLR 2026 Poster”，ICLR 海报页为 10010010。https://api2.openreview.net/notes/search?term=Preference-Guided%20Framework%20for%20Scientific%20Discovery ；https://iclr.cc/virtual/2026/poster/10010010
- arXiv 2605.17976 只有 v1（2026-05-18），journal-ref 为 ICLR 2026。作者含 Yuqiang Li 和 Qinying Gu。https://arxiv.org/abs/2605.17976

### 5.2 可得性与许可
- 代码：Xinzhe309/LGBO，MIT，5 次提交。https://github.com/Xinzhe309/LGBO
- 仓库不存数据，提供下载脚本，从 Olympus 的固定 commit 或 UCI 拉取。Concrete 数据为 CC BY 4.0。README 承认 dry-run 命令行目前只能选玩具函数。https://raw.githubusercontent.com/Xinzhe309/LGBO/main/docs/benchmark_data.md

### 5.3 内容与数值
- 任务：LNP3（768 行）、Cross-barrel（600）、Concrete（1,030，处理后 968）、HPLC（1,386），附录另有 COF（608）。
- HPLC 和 Concrete 用 kNN+IDW 插值成连续 oracle，所以并不是纯查表。
- LLM 主模型为 Intern-S1-241B；消融中换用 Intern-S1-mini-7B 和 Qwen3-235B-Instruct / Thinking。
- 5 个种子；结果只以图给出，没有表格数值。
- 来源：https://arxiv.org/html/2605.17976v1 （§4.1、§4.3、附录 C）

### 5.4 范围排除
LNP3 是大麻二酚（CBD）递送脂质纳米颗粒，属于药物递送，按项目范围排除。

### 5.5 判定
**avoid**（就本家族而言）。它没有任何反应产率 campaign，只适合作为 LLM-in-BO 的基线方法。

---

## 6. TagBO 的评测协议

### 6.1 发表状态
- **NeurIPS 2026 spotlight**：OpenReview vzC2M3GkhW 的 venue 为 “NeurIPS 2026 spotlight”；海报页为 148670。https://api2.openreview.net/notes/search?term=TagBO ；https://neurips.cc/virtual/2026/poster/148670
- arXiv 2610.14626 只有 v1（2026-10-10）。作者 9 人，含 Qinying Gu，**不含 Yuqiang Li**。https://arxiv.org/abs/2610.14626

### 6.2 可得性
- 代码只在 OpenReview 的 supplementary zip 里（本次按规则没有下载）。
- NeurIPS 海报页没有代码链接；Checklist 写的是 “We provide code in supplemental materials”。
- 来源：https://api2.openreview.net/notes/search?term=TagBO ；https://arxiv.org/html/2610.14626v1

### 6.3 内容与数值
- 6 个任务，其中只有 Suzuki 是反应：384 格 = 12 ligand × 8 base × 4 solvent，底物和催化剂固定。https://arxiv.org/html/2610.14626v1 （附录 C.1）
- 论文把这张表标注为来自 Reizman 2016，但 Reizman 2016（React. Chem. Eng. 1:658–666）的设计是“配体 + 停留时间、温度、催化剂载量三个连续变量”，Olympus `suzuki_i..iv` 中保存的 Reizman 数据也是这种结构，只有 88–89 行，没有碱或溶剂。384 格的结构反而与 Perera 表中单个底物对的网格一致。**这张表的出处标注可疑（推断）。** https://api.crossref.org/works/10.1039/c6re00153j ；https://raw.githubusercontent.com/the-matter-lab/olympus/main/src/olympus/datasets/dataset_suzuki_i/description.txt
- 指标：最佳发现值除以 oracle 最优，以及 Step@95%。结果只有图，没有表格数值。
- 每个任务从 10 个初始点开始；主 LLM 为 Intern-S1-241B Thinking；另比较了 Qwen3、Llama 等不同骨干。https://arxiv.org/html/2610.14626v1 （§4）
- TagBO 文中描述的基线 “LGBO” 带有 gating 机制，这其实是 LABO 的设计，不是 LGBO 的 region-lift 机制，基线身份存疑。https://arxiv.org/html/2610.14626v1 （§4.1）

### 6.4 陷阱
meta-review 把“评测有效性与潜在数据泄漏”列为主要问题，作者靠补充一个未发表的湿实验才说服审稿人。https://api2.openreview.net/notes/search?term=TagBO （meta-review RawDfUz7qL、review lgGMI8m1Ym）

### 6.5 判定
**sanity_only**。只有一个 384 格的反应任务，代码未公开；方法本身可以作为基线。

---

## 7. Olympus

### 7.1 发表状态
- *Machine Learning: Science and Technology* 2(3):035021，2021-07-12，文章为 CC BY 4.0。https://api.crossref.org/works/10.1088/2632-2153/abedc8 ；https://iopscience.iop.org/article/10.1088/2632-2153/abedc8
- 2023 年另有 ChemRxiv 版本 “Olympus, enhanced”。https://github.com/the-matter-lab/olympus （README）

### 7.2 可得性与许可
- 仓库 aspuru-guzik-group/olympus 现在重定向到 the-matter-lab/olympus，MIT，164 次提交。https://github.com/aspuru-guzik-group/olympus
- PyPI 上的 `olymp` 停在 0.0.1b0（2020-10-14），已经过时。https://pypi.org/pypi/olymp/json
- Iron Mind 使用自己的 fork（gomesgroup/olympus），里面另加了 Buchwald_Hartwig、Suzuki_Doyle、Suzuki_Cernak、Chan_Lam_*、amide_coupling(_hte)、Reductive_Amination、Alkylation_Deprotection、ATRP_PMMA 等目录。https://github.com/gomesgroup/olympus/tree/main/src/olympus/datasets

### 7.3 内容
- 共 43 个 `dataset_*` 目录；README 自称有 “33 experimentally-derived benchmarks”。https://github.com/the-matter-lab/olympus/tree/main/src/olympus/datasets
- 反应相关的目录：buchwald_a–e、suzuki_edbo、suzuki_i–iv（Reizman 数据，每个约 88–89 行）、snar（67 行，e-factor）、benzylation、alkox、suzuki。https://raw.githubusercontent.com/the-matter-lab/olympus/main/src/olympus/datasets/dataset_snar/description.txt
- **其中 suzuki、benzylation、alkox 三个目录的描述文件只是占位文字**（“HPLC N9 dataset. Blablabla”）。https://raw.githubusercontent.com/the-matter-lab/olympus/main/src/olympus/datasets/dataset_suzuki/description.txt
- 小样本的连续变量数据集需要 emulator（代理模型），不是真实实验值。

### 7.4 范围排除
`dataset_lnp3` 属于药物递送，按范围排除。

### 7.5 判定
**secondary**。可以作为基础设施和数据源，但不宜直接作为 headline。

---

## 8. Summit 与 MTBO

### 8.1 发表状态
- Summit：Felton, Rittig, Lapkin, *Chemistry–Methods* 1:116–122，2021-02，CC BY 4.0。https://api.crossref.org/works/10.1002/cmtd.202000051
- MTBO 论文：“Accelerated Chemical Reaction Optimization Using Multi-Task Learning”，*ACS Cent. Sci.* 9:957–968，2023-04-13，CC BY 4.0。https://api.crossref.org/works/10.1021/acscentsci.3c00050

### 8.2 可得性与许可
- sustainable-processes/summit，MIT；PyPI 最新版本 0.8.9（2023-02-14）。https://github.com/sustainable-processes/summit ；https://pypi.org/pypi/summit/json
- `summit/strategies/multitask.py` 中实现了 `class MTBO`。https://raw.githubusercontent.com/sustainable-processes/summit/main/summit/strategies/multitask.py

### 8.3 内容
- 有 4 个 `ReizmanSuzukiEmulator` case：底物不同，催化剂候选集相同，天然适合跨 campaign 迁移。另有 `BaumgartnerCrossCouplingEmulator` 和机理型的 `SnarBenchmark`。https://raw.githubusercontent.com/sustainable-processes/summit/main/summit/benchmarks/experimental_emulator.py
- emulator 是神经网络代理模型，打分虽然确定，但不是真实实验值。

### 8.4 判定
**secondary**。它的价值不在于做 headline，而在于 **MTBO 是任何“跨 campaign 记忆”主张必须比较的迁移基线**。

---

## 9. Iron Mind / LLM-GO

### 9.1 发表状态
- arXiv 2509.00103，v1 2025-08-27，v2 2025-10-27；没有 journal-ref，属于**预印本**。作者 MacKnight, Regio, Ethier, Baldwin, Gomes。https://arxiv.org/abs/2509.00103

### 9.2 可得性与许可
- 平台：https://gomes.andrew.cmu.edu/iron-mind 。7 个数据集各自链接到原始文献的 DOI。https://gomes.andrew.cmu.edu/iron-mind
- 运行轨迹：HF `gomesgroup/iron-mind-data`，CC-BY-SA-4.0，不设门槛，viewer 关闭，内容是 runs.zip，约 1 GB。https://huggingface.co/api/datasets/gomesgroup/iron-mind-data
- 代码：gomesgroup/iron-mind-public，MIT，只用于复现论文图表和计算描述符。https://github.com/gomesgroup/iron-mind-public

### 9.3 规模与评测设置
- 论文用了 6 个全枚举的类别型数据集，规模 768–5,684。https://arxiv.org/pdf/2509.00103v2
  - BH：4,600
  - Suzuki_Doyle：3,696
  - Suzuki_Cernak：960（页面描述却写着 1,440）
  - Reductive Amination：768
  - Chan-Lam：5,684 次测量，对应 1,920 个唯一条件，多目标且有重复测量
  - 数据集与平台页另列 Amide coupling 648、Alkylation–Deprotection 96
  - 来源：https://gomes.andrew.cmu.edu/iron-mind/datasets
- 评测设置：预算 20、batch 1、每种配置 20 个独立 campaign；温度 0.7（Anthropic 模型按比例缩放为 0.35）；最大输出 8,192 tokens。https://arxiv.org/pdf/2509.00103v2 （Methods、附录 J）
- 被评测的前沿模型包括 claude-opus-4 / 4.1、claude-sonnet-4、gpt-5、gpt-5-mini、o3、o4-mini、gemini-2.5-pro / flash 等。https://arxiv.org/pdf/2509.00103v2 （Table S1）

### 9.4 已发表数值
- 排行榜（2026-11-25 读取）横幅仍写着 “Historical benchmarks are temporarily unavailable”。
- 默认视图标注为 “View All Methods (Aggregate)”，表格写明 “Currently showing top 10 of 25 results”。
- Pass@3：BO atlas-ei 60.0%、atlas-pi 59.9%、atlas-ucb 57.6%；claude-3-5-haiku 57.4%、claude-3-7-sonnet 54.1%。
- Pass@20：claude-3-7-sonnet 95.6%、claude-3-7-sonnet-thinking 95.5%、atlas-ucb 87.5%、gemini-2.5-flash 86.3%、gemini-2.5-pro 85.9%、gpt-4o 71.8%、gpt-4o-mini 65.8%。
- 页面上没有给出 Pass@k 的定义。
- 来源：https://gomes.andrew.cmu.edu/iron-mind/leaderboard

### 9.5 成本
每个 campaign（预算 20、batch 1）的成本：o3 约 $0.16，claude-4-opus 约 $2.14，gemini-2.5-pro 约 $0.20，BO 约 $0。https://arxiv.org/pdf/2509.00103v2 （Table S2）

### 9.6 污染
- 作者以 Amide coupling 数据集较新、不太可能进入训练语料为由，论证 LLM 的表现来自泛化的化学知识而不是记忆；这只是作者的论证，不是严格检验。https://arxiv.org/pdf/2509.00103v2 （Discussion）
- 他们没有做任何跨数据集学习。

### 9.7 范围排除
- Reductive Amination 是 staurosporine（天然产物激酶抑制剂）的衍生化，按“药物发现”排除。
- Alkylation–Deprotection 和 Suzuki_Cernak 来自药物化学建库的背景，建议一并排除或单独标注。HF 标签也含 “drug-discovery”。https://gomes.andrew.cmu.edu/iron-mind/datasets ；https://huggingface.co/api/datasets/gomesgroup/iron-mind-data

### 9.8 判定
**secondary**。这是与 ChemHarness 最接近的 LLM 智能体排行榜，但它是预印本，且只按数据集逐个评测。

---

## 10. GOLLuM 基准套件

### 10.1 发表状态
- 期刊版标题为 “Large language models as uncertainty-calibrated optimizers for experimental discovery”，*Nature Machine Intelligence* 8:1466–1477，2026-08-28，CC BY 4.0。https://api.crossref.org/works/10.1038/s42256-026-01283-z ；https://www.nature.com/articles/s42256-026-01283-z
- GOLLuM 这个名字来自 ICLR 2025 World Models workshop 版本。https://github.com/schwallergroup/gollum （README）

### 10.2 可得性
- 数据和代码都在 GitHub，另有 Zenodo 存档 10.5281/zenodo.20625386。https://www.nature.com/articles/s42256-026-01283-z （Data / Code availability）
- `data/` 下有 8 个子目录：additives、buchwald-hartwig、c2-yield、hplc、molecules、oer、suzuki-miyaura、vapdiff。https://github.com/schwallergroup/gollum/tree/main/data

### 10.3 协议
- 20 个种子；从 10 个初始点开始，取自中位数以下的随机点；在枚举空间上最大化采集函数；指标为 top-5% coverage 与 regret。https://www.nature.com/articles/s42256-026-01283-z
- 数据行带反应 SMILES 和 procedure 文本，适合直接放进 LLM 提示。https://raw.githubusercontent.com/schwallergroup/gollum/main/data/buchwald-hartwig/bh_reaction_1.csv （Range 预览）

### 10.4 判定
**secondary**。它的协议和数据最规范，可以直接借用；但它每个 campaign 都重新微调，不做跨 campaign 迁移。

---

## 11. 相邻工作（需要引用，但不属于本家族核查对象）

- **Hickman et al. 2023**，“Equipping data-driven experiment planning for Self-driving Laboratories with semantic memory: case studies of transfer learning in chemical reaction optimization”，*React. Chem. Eng.*（10.1039/d3re00008g）。这是在本家族上做“记忆 + 迁移”的直接先例；Olympus README 把它列为使用 Olympus 的项目。https://api.crossref.org/works?query.bibliographic=Equipping+data-driven+experiment+planning+Self-driving+Laboratories+semantic+memory （第一条结果）；https://github.com/the-matter-lab/olympus （README “Use cases”）
- **Agentic-MatriBO**（arXiv 2610.17832，预印本）：在 BH 和 Suzuki 的有限候选池上用 research memory，5 个种子，但记忆只在单个 campaign 内部。https://arxiv.org/abs/2610.17832
- **CurryBO**（arXiv 2502.18966 v2，2026-06-25）：在 4 个实验反应 benchmark 上优化“跨底物的通用条件”。https://arxiv.org/abs/2502.18966
- **2504.08874**（Sanofi）：把 LLM 先验迁移到 BO，在 6 个数据集中的 4 个上有改善。https://arxiv.org/abs/2504.08874
- **SciSelect-Gym**（arXiv 2611.15154，在投期刊）：用已完成的 campaign 记录作为上下文，改进留出数据集上的配置推荐；数据是分子数据集，不是反应表。https://arxiv.org/abs/2611.15154
- **Autonomous Science Bench**（arXiv 2610.18449 v2）：6 个预算受限的 DBTL campaign，最佳配置成功率 72%。https://arxiv.org/abs/2610.18449
- **GAUCHE**（NeurIPS 2023 poster）：在 T3 会议上使用 BH / Suzuki 表的先例。https://arxiv.org/abs/2212.04450 ；https://proceedings.neurips.cc/paper_files/paper/2023/hash/f2b1b2e974fa5ea622dd87f22815f423-Abstract-Conference.html

---

## 12. 如何为跨 campaign 迁移打分（建议方案）

### 12.1 Campaign 单元
以下数字按设计推算，未逐行计数：
- **BH**：15 个 aryl halide，每个 264 格；或 5 个芳烃，每个 792 格。
- **Perera Suzuki**（3,696 版）：12 个底物对，每个 308 格。
- **Shields 芳基化**：1 个 campaign，1,728 格。
- **Reizman**（Summit emulator）：4 个 case。
- **Iron Mind 较新的表**：Chan-Lam、Amide coupling 两张。污染较轻，适合留作测试。

合计约 30–35 个 campaign。

### 12.2 留出家族
- 按芳烃留出：例如留出 2- / 3-吡啶这两个杂芳基卤代物。
- 按反应类留出：在 Suzuki 上积累经验，在 BH 上测试，或反过来。
- 按时间留出：用 2023 年以后的表做测试，以降低预训练污染。
- **不要按卤素留出**：同一芳烃的 Cl / Br / I 共用全部条件，产率高度相关，属于近重复。

### 12.3 指标
全部基于查表，确定性计算：
- Step@95%：best-so-far 首次达到表内最大值 95% 时的迭代次数，在预算 B 处截尾。TagBO 和 ChemBOMAS 用过这个指标。
- top-5% coverage@B（GOLLuM 的指标）。
- 归一化 AUC：best-so-far 除以表内最大值，在 1..B 上求面积。
- Pass@k（Iron Mind 的指标）。

迁移收益 = 有记忆的 stream − 同一智能体的冷启动，在留出家族上计算；同时与以下基线对比：
- GP-BO（one-hot 编码 / 描述符）
- MTBO（Summit，以前序 campaign 作为辅助任务）
- Iron Mind 式的 LLM-GO（无记忆）
- GOLLuM
- Hickman 2023 的 semantic memory

### 12.4 泄漏控制
- 每个 (底物, 条件) 格只能出现在一个 campaign 里。
- 做“试剂名称掩码”或“SMILES 打乱”消融，区分“化学知识迁移”和“对公开表的记忆”。
- 对 campaign 的顺序做多次随机置换。

### 12.5 种子数
种子数应向 Iron Mind 和 GOLLuM 的 20 次看齐。ChemBOMAS 的审稿人已明确批评 5 个种子不可靠，3 个种子更难站住。

---

## 13. 一次完整 pass 的成本估算

以下均为假设。
- **实测参考**（Iron Mind Table S2，2025 年价格）：每个 20 次迭代的 campaign，o3 约 $0.16，gemini-2.5-pro 约 $0.20，claude-4-opus 约 $2.14。https://arxiv.org/pdf/2509.00103v2
- **ChemHarness 的估计**：
  - 假设每次迭代输入 4–8k tokens（参数空间 + 历史 + 检索到的记忆），输出 1.5–5k tokens。则每个 campaign 约 100–160k 输入、30–100k 输出。
  - 以单价 $3 / M 输入、$15 / M 输出为假设，每个 campaign 约 $0.8–2.0。
  - 35 个 campaign 跑一遍约 $30–70。
  - 3 个骨干 × 3 个种子 × 4 个条件（含记忆、冷启动、两项消融）= 36 遍，约 $1–2.5k。
  - 如果把种子数提高到 10–20，费用相应乘以 3–7。
- 查表本身和 BO 基线的成本可以忽略。

---

## 家族结论

1. **没有一项能作为 headline。**
   - 数据本身来自 Science / Nature / JACS，不是 NeurIPS / ICML / ICLR 发表的 benchmark。
   - 在 T3 会议上用过这些表的先例只有 TagBO 的一张 384 格 Suzuki 表（出处标注存疑）和 GAUCHE。
   - ChemBOMAS 被 ICLR 2026 拒稿，而且其切分未公开。
   - LGBO 根本没有使用反应表。
   - 最终产率已经饱和，没有官方划分，也没有统一的排行榜；同一张表在不同仓库中还有 3–4 个行数不同的版本。
2. **建议把它作为 secondary 的“闭环迁移”轨道**：
   - 用 GOLLuM 或 EDBO 版的 BH（按 5 个芳烃分家族）和 Perera Suzuki（按 electrophile 分家族）构建 task stream；
   - 再加上 Shields 芳基化作为单例案例，Reizman（Summit）作为连续变量案例，Iron Mind 的 Chan-Lam / Amide 表作为污染较轻的测试集；
   - 按第 12 节的方案计算 Step@95%、top-5% coverage 和 AUC；
   - 必须与 MTBO 和 Hickman 2023 比较，并引用 Iron Mind、GOLLuM、ChemBOMAS、TagBO、LGBO。
3. **这条轨道的卖点是“跨 campaign 记忆带来的样本效率提升”，不是“找到更高的产率”。**
4. 要在主文中写 headline 数字，应使用其他家族中已在 T3 会议发表的 benchmark。

---

## 与此前调研不符之处

1. 任务前提说“ChemBOMAS、LGBO、TagBO 都使用 Suzuki / Buchwald 查找表”。实际上 LGBO 没有使用任何反应表（LNP3 / Cross-barrel / Concrete / HPLC / COF）；TagBO 只用了一张 384 格的 Suzuki 子集，并标注为来自 Reizman 2016。https://arxiv.org/html/2605.17976v1 ；https://arxiv.org/html/2610.14626v1
2. 此前调研称 Iron Mind 排行榜“10 aggregate rows, not 25”。页面原文是 “Currently showing top 10 of 25 results”：共有 25 条结果，默认只显示前 10 条。https://gomes.andrew.cmu.edu/iron-mind/leaderboard
3. 此前调研认为 ChemBOMAS 的数据是“Public HTE data”，仓库“not re-verified”。实际仓库只公开了直接芳基化（EDBO）这一个 dry 任务和湿实验任务；Suzuki 与 Buchwald sub-1 / sub-2 的切分属于 “intentionally excluded” 的 “unpublished task variants”。https://raw.githubusercontent.com/ShLab-ai4chem/ChemBOMAS-CMO/main/docs/data-manifest.md
4. 此前调研把 ChemBOMAS 的数据规模（Suzuki 5,030、C–H 芳基化 3,678）当作事实引用。这两个数字与该论文自述的全因子设计（3,696 和 1,728）以及公开的 `options.json`（12×4×4×3×3）相矛盾。https://arxiv.org/html/2509.08736v2 ；https://raw.githubusercontent.com/ShLab-ai4chem/ChemBOMAS-CMO/main/data/dry/00-basic/EDBO/options.json
5. 此前调研称 “Plain BO reaches 83.16 on Suzuki in 16 iterations”。Table 2 中 BO w/o tree 的 95% Max Iter 为 16，但 Best Iter 为 38，即 83.16 是在第 38 次迭代才得到的。https://arxiv.org/html/2509.08736v2
6. 此前调研称 LGBO 和 TagBO 的作者都是 “Qinying Gu / Yuqiang Li”。TagBO 的作者中没有 Yuqiang Li（LGBO 有）。https://arxiv.org/abs/2610.14626 ；https://arxiv.org/abs/2605.17976
7. 此前调研标记 Summit 的年份为“unverified”。现已核实：*Chemistry–Methods* 1:116–122，2021。https://api.crossref.org/works/10.1002/cmtd.202000051
8. 此前调研称 TagBO 的数据和代码“public per paper”。实际上没有公开仓库，代码只在 OpenReview 的 supplementary zip 中，NeurIPS 海报页也没有代码链接。https://neurips.cc/virtual/2026/poster/148670 ；https://api2.openreview.net/notes/search?term=TagBO
9. 此前调研给出的 Olympus 仓库地址已重定向到 the-matter-lab/olympus。README 自称有 33 个实验来源的 benchmark（目录数为 43），其中 3 个描述文件只是占位文字。https://github.com/the-matter-lab/olympus
10. 此前调研写 ChemBOMAS 用了 “5 seeds”，与 arXiv v2 一致；但 ICLR rebuttal 封面信改称 10 个种子，版本之间不一致。https://api2.openreview.net/notes/search?term=ChemBOMAS

---

## 未能核实

- 用户转述的请求只有“不是我们的”，含义不明。本报告按计算任务执行，没有据此改变范围。
- Perera 2018 和 Ahneman 2018 的 Science 补充材料中，原始数据本身的许可（没有打开 science.org 的页面）。
- GOLLuM 版 BH 3,955 行、Suzuki 5,760 行，以及 Olympus / EDBO 各 CSV 的精确行数（遵守“不下载数据”的规则，没有逐行计数）。
- ChemBOMAS 的 5,030 / 3,678 行和 Buchwald 629 / 765 行子集是怎么得到的。
- TagBO 与 LGBO 的具体数值：两篇论文的结果都只有图；TagBO 的代码在 supplementary zip 里，没有下载。
- Iron Mind 排行榜上 Pass@k 的定义、未显示的 15 条结果、是否存在人类条目，以及默认表格究竟是跨数据集汇总还是只针对 BH。
- EDBO+ 的 ACS 出版社页面（被拦截，改用 Crossref 核实）。
- LGBO 的 OpenReview 评审正文（没有检索）。
- Hickman 2023 的正文与数值：只通过 Crossref 确认了标题、期刊和年份。
