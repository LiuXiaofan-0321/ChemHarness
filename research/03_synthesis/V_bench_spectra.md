# V_bench_spectra：谱图结构解析（spectra → structure）基准家族一手核查

核查日期：2026-11-25。核查人：独立 checker（本文件只依据本次亲自打开的一手页面；此前调研 `research/01_raw_nobio/*.md` 只用作线索）。
方法：arXiv abs/HTML、NeurIPS 论文集与 virtual 页、OpenReview 公开检索 API（`api2.openreview.net/notes/search`，forum/PDF 页面返回 403，未能打开）、Crossref、GitHub 网页与 raw 文件（README、LICENSE、目录、评测脚本源码、数据文件开头若干条）、Hugging Face API/数据卡。未下载任何数据压缩包或仓库代码，未执行仓库中的任何内容。保存的页面在 `/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/bench_spectra/pages/`。

范围说明：本家族中与生物/毒性相关的子集（NMRGym 的 NMR2Tox 毒性预测与 Tox21 标签、SpectrumBench 种子数据里的 NovoBench 肽段测序数据、MassSpecGym 的代谢组学背景）只作记录，ChemHarness 全部排除。

---

## 0. 速览

| 基准 | 一手确认的状态 | 数据/代码 | 评分 | 前沿最好成绩 | 余量 | 结论 |
|---|---|---|---|---|---|---|
| MolPuzzle | NeurIPS 2024 D&B Spotlight | GitHub，MIT | 子任务 Yes/No 的 Acc/F1；最终结构 exact match 只在 notebook 里实现 | o1 0.741，加 K-MSE 后 0.787（ACL 2025，216 个分子） | 小 | sanity_only |
| SpectrumWorld / SpectrumBench（KDD 版改名为 SpectrumVQA） | KDD 2026（ACM 论文集 V.2）；ICLR 2026 被拒 | GitHub 无 LICENSE；数据放在 HF 的 *model* 仓库，没有许可 | 4 选 1 MCQ；生成类由 GPT-4o 打 0–1 分 | Gemini-2.5-Pro 总分 67.81；IP 最好 40.00（20 题） | 不可靠 | avoid |
| MolQuest | Findings of EMNLP 2026 | GitHub，MIT，535 条 | RDKit 规范化同分异构 SMILES 精确匹配，确定性 | agent 模式 gemini-3.1-pro 54.77；static 模式 gpt-5.5-high 52.15 | 大 | secondary（可当本家族事实上的主指标，但不是 NeurIPS/ICML/ICLR） |
| NMRGym | 预印本（arXiv 2601.15763；OpenReview 上只有 CoRR/Crossref 记录） | HF，卡片写 MIT，但又写"需邮件申请"；pickle 格式 | top-k 序列精确匹配 | 专用模型 17.92（NMR-Solver 仅检索模式 + 分子式）；没有 LLM 基线 | 大 | secondary |
| IRSpectra-Bench | ICLR 2027 投稿（审稿中） | 摘要说已发布，但匿名期无法验证 | InChIKey-14 机械打分 | 45.4% top-1（未披露模型） | 大 | avoid（录用并公开后再评估） |
| MassSpecGym（+v1.5） | NeurIPS 2024 D&B Spotlight | HF，MIT | top-k exact、MCES、Tanimoto | 专用模型 FRIGID 9.05%（v3） | 大，但 LLM 接近零 | case_study |
| 其他：MSD (Alberts)、ChemIQ-NMR、NMR agentic-search 三个小集、IR-Agent (NIST IR) | 见第 7 节 | | | | | avoid / sanity_only / case_study |

---

## 1. MolPuzzle

**发表状态**
- "Can LLMs Solve Molecule Puzzles? A Multimodal Benchmark for Molecular Structure Elucidation"，NeurIPS 2024 Datasets and Benchmarks Track。来源：https://papers.nips.cc/paper_files/paper/2024/hash/f2b9e8e7a36d43ddfd3d55113d56b1e0-Abstract-Datasets_and_Benchmarks_Track.html
- 形式为 Spotlight Poster。来源：https://neurips.cc/virtual/2024/poster/97472
- OpenReview 记录：venue 为 "NeurIPS 2024 Track Datasets and Benchmarks Spotlight"，决定为 "Accept (Spotlight)"。AC 意见提到 "The GitHub repository was originally not accessible"。来源：https://api2.openreview.net/notes/search?term=MolPuzzle（forum t1mAXb4Cop）
- 没有找到 arXiv 版本（arXiv API 按标题和摘要检索 "MolPuzzle" 都是 0 条）：http://export.arxiv.org/api/query?search_query=abs:MolPuzzle
- 结论：已录用（T3），status_confirmed = true。

**可得性与许可**
- GitHub 仓库 KehanGuo2/MolPuzzle 公开，MIT 许可。来源：https://raw.githubusercontent.com/KehanGuo2/MolPuzzle/main/LICENSE
- 数据在仓库的 `Data/` 下：`Stage1.json`（1.8 MB）、`Stage2.json`（6.8 MB）、`Stage3.json`（2.4 MB）、`Spectrum_images.zip`、`question_template.txt`。来源：https://github.com/KehanGuo2/MolPuzzle/tree/main/Data
- 仓库在 2026-01-02 做过重构，共 77 次提交，代码里多处注释写着 "legacy"。来源：https://github.com/KehanGuo2/MolPuzzle/commits/main
- 另有一份 216 条的副本：SpectrumWorld 组织在 HF 上的 `molpuzzle-seed-datasets`。来源：https://huggingface.co/api/datasets?author=SpectrumWorld

**规模、子任务与划分**
- 论文摘要：217 个结构解析实例，超过 23,000 个 QA，分三个相互关联的阶段：分子理解、谱图解读、分子构建。来源：论文集页面（同上）
- 表格统计：Stage-1 有 5,859 个 QA，Stage-2 有 11,501 个 QA，谱图图片 868 张。来源：https://papers.nips.cc/paper_files/paper/2024/file/f2b9e8e7a36d43ddfd3d55113d56b1e0-Paper-Datasets_and_Benchmarks_Track.pdf
- 实例数在不同来源里不一致：
  - 正文写 217；
  - 附录 A.1 写 "Our final dataset comprised 200 molecules"（同一 PDF）；
  - K-MSE 写 216（https://arxiv.org/html/2506.23056）；
  - HF 种子集为 216。
- 分子来源：附录 A.1 写明分子取自教材 *Organic Structures from Spectra* 第 4 版（"available as an online PDF on ResearchGate"）。来源：论文 PDF
- 谱图来源：
  - 排除了 MS 谱在开源库中可得的分子；
  - 其余谱图取自 PubChem，缺失的用模拟补齐；
  - Stage-3 的 1H/13C NMR 是 nmrdb 生成的模拟文本峰表（附录 B.5）。来源：论文 PDF
  - Stage3.json 的开头几条确实是文本峰表，例如 "14.0 (1C, s), 22.6 (1C, s)…"。来源：https://raw.githubusercontent.com/KehanGuo2/MolPuzzle/main/Data/Stage3.json（只读了前 1.5 KB）
- Stage-3 不是自由解析：
  - 它按"片段池 + LLM 逐步拼装"算法进行（附录 C，Algorithm 1）；
  - 片段池由化学家人工校正（第 3 节："these chemists manually corrected the fragments pool for each instance"）。来源：论文 PDF
- 没有官方的 train/dev/test 划分。
- 每条数据带的结构化元数据：
  - `cls` 字段：Saturation、Aromatic Rings、Functional Group，以及 Stage-2 的 "C-NMR spectrum structure elucidation" 等；
  - 题目中出现的官能团名，如 Alcohol、Phenol、Ketone；
  - 分子式和 SMILES。来源：Stage1/2/3.json 开头若干条
  - 这些可以拿来构造按官能团分的 family。

**评分**
- 论文 Table 2：最终结构用 Exact-match Acc、Levenshtein、Validity，以及 MACCS/RDK/Morgan 的 FTS。来源：论文 PDF
- 仓库主脚本只实现了 Stage-1/2 Yes/No 题的 `accuracy_score` 和 `f1_score`：`evaluate_responses` 用 `'yes' in str(ans).lower()` 判定答案。没有最终结构的打分。来源：https://raw.githubusercontent.com/KehanGuo2/MolPuzzle/main/src/molpuzzle/spectrum_analysis.py
- 最终结构打分只出现在 `notebooks/complete_mol_elucidation.ipynb`，里面有两套 exact match：
  - `evaluate1` 用 InChI 比较；
  - `calculate_scores` 用 `exact_match = 1 if smiles1 == smiles2`，即未规范化的字符串比较。
  - 无法确定论文表格的 1.4% 是哪一套算出来的。来源：https://raw.githubusercontent.com/KehanGuo2/MolPuzzle/main/notebooks/complete_mol_elucidation.ipynb
- 打分本身是确定性的规则匹配，不用 LLM 评审。但官方实现不统一，复现时必须自己写 InChI 或 InChIKey 比较。

**已发表数字**
- 原文 Table 2（2024 年模型）：
  - GPT-4o exact 0.014±0.004；
  - Claude-3-opus 0.013；
  - Gemini-pro 0.000；
  - 人类 0.667±0.447。来源：论文 PDF
- 人类基线很弱：6 名研究生，每个阶段随机抽 6 题；Stage-3 交手绘结构，人工比对（附录 B.2）。来源：论文 PDF
- 此前调研引用的 "GPT-4o 0.524 vs 人类 0.867" 其实是 Stage-3 子任务 "H-NMR Elucidation" 的 F1（Table 1/Table 5），不是整题精确率。来源：论文 PDF
- K-MSE（ACL 2025 Long，DOI 10.18653/v1/2025.acl-long.1100，来源 https://api.crossref.org/works?query.bibliographic=Boosting+LLM%27s+Molecular+Structure+Elucidation）采用 "Addressing Entire Molecule Puzzles" 设置，输入 IR、C-NMR、H-NMR 和分子式，共 216 个分子。来源：https://arxiv.org/html/2506.23056
  - GPT-4o（2024-08-06）ACC 0.278，加 K-MSE 后 0.578；
  - o1（2024-12-17）0.741，加 K-MSE 后 0.787；
  - GPT-4o + Self-Consistency 为 0.347。
  - 同一个 GPT-4o 在 K-MSE 设置下是 0.278，在原文里是 0.014，说明协议和打分方式对数字影响极大。
- MARS（ICLR 2027 投稿 uOylNvSv5W，审稿中）摘要只说在 NPLIB1 和 MolPuzzle 上 "competitive"，没有给数字。来源：https://api2.openreview.net/notes/search?term=MolPuzzle
- 没有找到 2025 年以后的前沿模型（GPT-5.x、Gemini-3.x、Claude-4.x）在 MolPuzzle 上的公开数字（unknown）。

**余量、饱和与污染**
- 2024-12 的 o1 已到 74.1%，加检索和搜索后 78.7%，2026 年的前沿模型很可能更高。余量：small。
- 污染风险高：
  - 分子来自广泛流传的教材习题；
  - NMR 是 nmrdb 模拟的；
  - 网上可以搜到答案。

**任务流适配**
- 可以按分子顺序组成流，用 Stage-2 的官能团类别（Alcohol、Ketone 等）或分子式中的杂原子作为 family，留出若干 family。
- 泄漏风险：同一分子的 Stage-1/2/3 子题携带由标准答案推出的计数（碳数、芳香碳数）。必须把同一分子的全部子题限制在一个 episode 内，不能写入跨题记忆。
- 只有 216 个分子：留出 3–4 个 family 后，每个 family 只有几十题，置信区间很宽。

**单次成本（假设）**
- 假设前沿 API 每百万 token 输入 $2–5、输出 $10–25（2026 年典型价格，本次未核实）。
- 整题设置：216 题 × 每题约 3k 输入（含 2–4 张图）+ 5–15k 推理输出，约 3–4M token，每次约 $30–80。
- 全部 23k 子题 QA：约 14M token，约 $40–100（非推理模式）。

**陷阱**
- 实例数 200/216/217 不一致。
- 官方 exact-match 实现有两套，其中一套是未规范化的字符串比较。
- Stage-3 有人工校正的片段池辅助，并不是开放式解析。
- NMR 是模拟谱。
- 教材来源带来污染。
- 人类基线只有 6 题。
- 仓库在 2026-01 重构过。

**结论：sanity_only**。它是本家族唯一的 NeurIPS D&B 原生"解析拼图"基准，审稿人熟悉，可以直接与 K-MSE、MARS 对比。但规模小、接近饱和、数据是模拟加教材，不足以支撑 headline。

---

## 2. SpectrumWorld / SpectrumBench（KDD 版名为 SpectrumVQA）

**发表状态**
- arXiv 2508.01188，v4 于 2025-09-26 更新。来源：https://arxiv.org/abs/2508.01188
- ICLR 2026 被拒：venueid 为 `ICLR.cc/2026/Conference/Rejected_Submission`（forum DXZM26qdTv）。来源：https://api2.openreview.net/notes/search?term=SpectrumWorld
- KDD 2026 录用：
  - Crossref 记录为 *Proceedings of the 32nd ACM SIGKDD Conference on Knowledge Discovery and Data Mining V.2*，第 12655–12666 页，DOI 10.1145/3770855.3818936，出版日期 2026-08-08。来源：https://api.crossref.org/works/10.1145/3770855.3818936
  - OpenReview 上另有 DBLP 导入记录 "KDD (2) 2026"（hJIgfmQRKG）。来源：同上检索
- KDD 版摘要与 arXiv 版不同：
  - KDD 版写 "SpectrumVQA… 23 cutting-edge multimodal LLMs"（仓库 README 中的 BibTeX abstract），来源：https://raw.githubusercontent.com/InternScience/SpectrumLab/main/README.md
  - arXiv v4 摘要写 "SpectrumBench… 18 cutting-edge multimodal LLMs"，但 v4 正文写 "we integrated 23 leading … MLLMs"。来源：https://arxiv.org/html/2508.01188
- 结论：KDD 2026 已录用，不属于 NeurIPS/ICML/ICLR。status_confirmed = true（通过 Crossref；ACM DL 页面本身未打开）。

**可得性与许可**
- 代码仓库 InternScience/SpectrumLab 公开，最后提交 2026-08-08。
  - 没有 LICENSE 文件（raw LICENSE 返回 404）；
  - `pyproject.toml` 里也没有 license 字段。
  - 来源：https://github.com/InternScience/SpectrumLab ；https://raw.githubusercontent.com/InternScience/SpectrumLab/main/pyproject.toml
- 数据放在 HF 的 *model* 类型仓库 `SpectrumWorld/spectrumbench_v_1.0`，不是 dataset 仓库。
  - 最后修改 2025-08-01；
  - 没有许可标签，cardData 为空；
  - 共 684 个文件，其中 665 张图片，另有 14 个任务 JSON（Signal/Perception/Semantic/Generation 四级）。
  - 来源：https://huggingface.co/api/models/SpectrumWorld/spectrumbench_v_1.0
- 种子数据取自 MolPuzzle（216）、MSD（multimodal-spectroscopic，1k 和 100k）、QM9S。来源：https://huggingface.co/api/datasets?author=SpectrumWorld
  - 论文还列出 SDBS、NovoBench（肽段，排除）以及 "proprietary experimental data"。来源：arXiv HTML 附录
- 排行榜：
  - HF Space `SpectrumLeaderboard` 状态为 RUNTIME_ERROR。来源：https://huggingface.co/api/spaces/SpectrumWorld/SpectrumLeaderboard
  - 仓库里的 `leaderboard_v_1.0.json` 只有 2025-08-01 的模型（Claude-4-Opus、GPT-4.1 等）。来源：https://raw.githubusercontent.com/InternScience/SpectrumLab/main/leaderboard/leaderboard_v_1.0.json

**规模与子任务**
- Table 2：共 14 个任务、572 题，各任务题数如下。来源：https://arxiv.org/html/2508.01188

| 层级 | 任务（题数） |
|---|---|
| Signal | TC 55，QE 60，FE 51，ID 28 |
| Perception | GR 45，EP 36，PA 38，PP 34 |
| Semantic | Molecular Structure Elucidation（SE）80，FM 39，MR 37 |
| Generation | Forward Problems 30，Inverse Problems（IP）20，De Novo Generation（DnG）19 |

- 没有划分。元数据只有任务类别，没有官能团、反应类等化学键。

**评分**
- Signal、Perception、Semantic 三级是 4 选 1 MCQ，按 0/1 计分。SE（结构解析）也是 MCQ。
- Generation 级先检查格式，然后由 GPT-4o 作为 "scoring model" 给 0–1 分。来源：arXiv HTML 第 5.1 节
- 源码 `open_evaluator.py` 的评分提示语是 "score based on the similarity and correctness … \score{X}"，默认评分模型为 GPT4o。来源：https://raw.githubusercontent.com/InternScience/SpectrumLab/main/spectrumlab/evaluator/open_evaluator.py
- 论文 Table 6 自己承认换评审模型后 IP 分数不同（GPT-4o 给 0，InternVL3-78B 给 5.26）。因此生成类评分不确定，依赖 LLM 评审。

**已发表数字**（Table 3，2025 年中的模型）
- 总分最好的是 Gemini-2.5-pro 67.81；
- InternVL3.5-241B 65.50，InternS1-think 65.37；
- SE（MCQ）最高 90.00（InternS1-think）；
- IP 平均 3.50，最高 40.00（InternS1-think，即 20 题中约 8 题）；
- DnG 平均 6.41，最高 47.37（Gemini-2.5-pro）。
- 来源：arXiv HTML Table 3
- 没有人类基线，也没有 agent、检索或记忆系统的结果（unknown）。

**余量与污染**
- 题量主要在 MCQ。真正"谱到结构"的生成题只有 IP 的 20 题，统计上不可用。
- 种子来自 MolPuzzle、MSD、QM9S，与这些公开数据重叠；用到 MolPuzzle 时还继承了教材来源的污染。

**任务流适配**
- 14 个任务类别可以充当 family，但单类只有 19–80 题。
- 以 MolPuzzle 等为种子派生出来的题可能共享分子，跨题泄漏难以排查。不适合。

**单次成本**
- 论文附录 H：一次完整运行约 1,219,083 输入 token、41,522 输出 token（以 InternVL3-78B 测得）。
- 按 2025 年价格：GPT-4o $4.23，Claude-4-Opus $24.00。推理模型更高，另需 GPT-4o 评审费用。来源：arXiv HTML Table 7

**陷阱**
- 名称和版本不稳定：SpectrumBench 与 SpectrumVQA；18 与 23 个模型。
- 没有许可。
- 数据放在 model 仓库。
- 排行榜失效。
- 生成题依赖 LLM 评审，且题量极小。
- 与 MolPuzzle 数据重叠。

**结论：avoid**。可以在相关工作中引用，或用作感知层的探针，但不要报告为 headline。

---

## 3. MolQuest

**发表状态**
- Findings of the Association for Computational Linguistics: EMNLP 2026（2026 年 10 月，Budapest），第 4147–4163 页，Anthology ID 2026.findings-emnlp.196。来源：https://aclanthology.org/2026.findings-emnlp.196/
- arXiv 2603.25253 v1 提交于 2026-03-26。来源：https://arxiv.org/abs/2603.25253
- OpenReview 上有 ACL ARR 2026 May 投稿记录（7d5CYKkiBz）。来源：https://api2.openreview.net/notes/search?term=MolQuest
- 结论：已录用（A 类，但不是 NeurIPS/ICML/ICLR）。status_confirmed = true。

**可得性与许可**
- GitHub SKYEVAL-AI/MolQuest 公开，MIT 许可。来源：https://raw.githubusercontent.com/SKYEVAL-AI/MolQuest/main/LICENSE
- 数据 `data/molecules_260201.json`，约 697 KB，535 条。来源：https://raw.githubusercontent.com/SKYEVAL-AI/MolQuest/main/README.md
- 仓库含 agent 与 static 两种 runner、轨迹记录、评测脚本和 14 模型排行榜。来源：同上 README
- 提交页第一页（35 条）的日期范围是 2026-02-28 到 2026-06-10，最后一次提交为 2026-06-10。来源：https://github.com/SKYEVAL-AI/MolQuest/commits/main
- 排行榜 HTML 中的 "repository" 链接指向 `github.com/anthropics/molquest`，与 README 不一致，疑似占位链接。来源：https://raw.githubusercontent.com/SKYEVAL-AI/MolQuest/main/results/arxiv/leaderboard.html

**规模、子任务与元数据**
- 论文：530 个案例，分子量 150–500 Da，"intended solely for evaluation, with no train/val split"。来源：https://arxiv.org/html/2603.25253
- 仓库：535 条。每条记录的字段为：
  - `uuid`、`molecule_name`、`smiles`、`molecular_formula`、`molecular_weight`；
  - `inchi` 和 `inchi_key` 两个字段为空（开头 4 条均为空）；
  - `raw_data`：1H/13C/19F/31P NMR、IR、HRMS/MS、mp、TLC、旋光。
  - 来源：README；https://raw.githubusercontent.com/SKYEVAL-AI/MolQuest/main/data/molecules_260201.json（只读了前 3.5 KB）
- 没有来源论文、年份或 DOI 字段，也没有官能团或反应类标签。family 只能从 SMILES 推导，例如 Murcko 骨架聚类、RDKit SMARTS 官能团、含 F/P 与否。
- 记录似乎按来源论文的化合物系列连续排列：开头几条依次是新戊基磺酸酯、二新戊基亚硫酸酯、2-苯基乙炔-1-磺酸甲酯、乙酯。来源：同上
- 时间范围的说法自相矛盾：
  - 引言写 "Over half of all test cases are extracted … from supporting information in chemical literature published after 2025"；
  - 第 4 节写 "530 independent molecular elucidation cases extracted from the Supporting Information of recent (post-2025) … literature"。来源：arXiv HTML
  - 所以只能确认"超过一半"来自 2025 年之后的论文。

**评分**
- `canonicalize_smiles` 调用 `Chem.MolToSmiles(mol, canonical=True, isomericSmiles=True)`，`is_exact_match` 比较两者的规范化结果。打分是确定性规则，且区分立体化学（E/Z、手性都会计入）。来源：https://raw.githubusercontent.com/SKYEVAL-AI/MolQuest/main/src/eval/metrics.py
- 辅助指标：validity、Morgan Tanimoto、置信度、RMSCE、formula conservation、轮数和工具调用数。来源：README 与排行榜 HTML
- 不依赖 LLM 评审。

**已发表数字**（仓库排行榜，535 题）
- agent 模式：
  - gemini-3.1-pro 54.77（293/535）
  - gemini-3-flash 51.03
  - gemini-3-pro 47.85
  - gpt-5.5-high 42.24
  - qwen3.7-max 38.69
  - claude-opus-4.6 35.14
  - deepseek-v4-pro 28.79
  - claude-opus-4.5 25.42
- static 模式：
  - gpt-5.5-high 52.15
  - gemini-3-pro 51.59
  - gemini-3-flash 50.65
  - gemini-3.1-pro 48.79
  - claude-opus-4.6 29.91
- 来源：https://raw.githubusercontent.com/SKYEVAL-AI/MolQuest/main/results/arxiv/leaderboard.html
- claude-opus-4.6 在 agent 模式下 RMSCE 最低（0.0753）。来源：同上
- 没有找到量化的人类基线。论文 Figure 4 是与人类化学家的定性比较。来源：arXiv HTML
- 没有找到 agent 记忆或检索系统的已发表结果（unknown）。

**余量与污染**
- 最好成绩约 55%，余量 large。
- agent 模式并不总是比 static 好（gpt-5.5-high 在 agent 模式少约 10 分），这正是主动检索策略可以发力的地方。
- 只能确认"超过一半"是 2025 年之后的数据。剩余部分以及 SI 文本本身可能已进入预训练语料，可以被检索到，必须对按名称或 InChIKey 的网络检索做隔离。

**任务流适配**
- 535 条足以组成单条流。可选的排序方式：
  - 按文件顺序（近似按来源论文或系列）；
  - 按骨架聚类做 family 留出；
  - 按"是否含 19F/31P"或官能团类别留出。
- 关键泄漏：同系物系列（甲酯与乙酯）在相邻位置出现，记忆系统几乎可以直接复制答案。必须同时报告"同系列内迁移"和"整系列/整骨架留出"两种指标，并在构造 family 时把同系列放进同一个桶。

**单次成本**（按排行榜里的平均 token 计算，价格为假设）
- agent 模式每题 20k–94k token：
  - claude-opus-4.6：输入 25.4k、输出 5.1k；
  - gemini-3-pro：输入 36.2k、输出 18.3k。
- 535 题一次 agent 运行约 11–50M token。按每百万 token 输入 $2–5、输出 $10–25 估算，每次约 $80–160。
- static 模式（Claude 每题约 2k token）每次约 $10–20。
- 3 个 backbone × 3 个 seed × 约 4 个消融，约 36 次 agent 运行，合计约 $3–6k。外挂记忆会让上下文再增加 20–50%。

**陷阱**
- 论文 530 条与仓库 535 条不一致。
- 论文里的仓库链接（SKYLENAGE-AI）错误，排行榜里的链接是占位链接。
- "post-2025" 的说法前后矛盾。
- 立体敏感的打分会把 E/Z 或手性错误计为失败，需要另报 constitution-only（InChIKey-14）指标。
- 同系物泄漏。
- 不是 NeurIPS/ICML/ICLR 基准。

**结论：secondary**。在本家族里，它是唯一同时满足"公开、MIT、确定性打分、未饱和、2026 年前沿排行榜、工具调用式主动取证接口"的基准，与 ChemHarness 的"主动检索 + 经验积累"最契合。如果项目坚持主指标必须来自 NeurIPS/ICML/ICLR，它只能做第二主指标；如果可以放宽，它是本家族最合适的 headline。

---

## 4. NMRGym

**发表状态**
- arXiv 2601.15763，2026-01-22 提交。来源：https://arxiv.org/abs/2601.15763
- OpenReview 上只有 "CoRR 2026"（a0ZKidm4n1）和 "Crossref"（YCV3bnsQ3S）两条导入记录，没有会议投稿或录用记录。来源：https://api2.openreview.net/notes/search?term=NMRGym
- 结论：预印本。status_confirmed = true（arXiv）。

**可得性与许可**
- HF `meaw0415/NMRGym`：gated=False，cardData license 为 mit，最后修改 2026-06-03。文件为 `NMRGym_{train,val,test}_balanced_dedup.pkl`。来源：https://huggingface.co/api/datasets/meaw0415/NMRGym
- 数据卡同时写着 "If you need access to the dataset, please email …"，与公开文件互相矛盾。来源：https://huggingface.co/datasets/meaw0415/NMRGym/raw/main/README.md
- 数据是 Python pickle，加载即执行代码，必须在隔离环境中处理。
- 排行榜 https://AIMS-Lab-HKUSTGZ.github.io/NMRGym/ 返回 404（本次实测）。

**规模、划分与元数据**
- 规模：train 215,861、val 27,084、test 27,054，合计 269,999。来源：HF 数据卡
- 划分：Bemis–Murcko 骨架划分，test 的骨架不出现在 train 中。来源：HF 数据卡；arXiv HTML 第 3.2 节
- 记录内容：
  - `h_shift` 和 `c_shift`：只有化学位移数值，没有 J 耦合和多重峰；1H 积分用"重复写同一个位移"来表示；
  - 2048 位 Morgan 指纹；
  - 22 维官能团 one-hot（醇、羧酸、酯 …… 磷酸）；
  - 7 维毒性标签（排除）。
  - 来源：HF 数据卡；arXiv HTML 第 3.2 节（"we excluded this attribute [J-coupling]"）
- 22 维官能团可以直接作为记忆键和 family 划分依据。
- 原始来源中 NP-MRD 占 489,569/708,031 条记录。来源：HF 数据卡
- 论文称全部为 "experimental"，数据卡字段说明写 "Experimental or curated"。来源：同上
- 下游任务：NMR2SMILES、NMR2Func、NMR2Tox（排除）、Mol2NMR。来源：arXiv HTML

**评分**
- top-k 序列精确匹配、token 级准确率、指纹相似度，都是确定性规则。来源：arXiv HTML 第 4 节

**已发表数字**（全部为专用模型）
- NMR-Solver 仅检索模式 + 分子式 17.92%，依赖超过 1.06 亿化合物的库检索（"leveraging a massive database of over 106 million compounds"）；
- NMRMind + 分子式 15.49%；
- ChefNMR-L 微调后 1.93%。
- 来源：arXiv HTML 第 4.1 节
- NMR-Solver 完整优化流程每个样本约 8 分钟，只在一个子集上跑过（附录 E.2；子集结果为 22.88%，此数来自此前调研，本次只确认了"只在子集上评测"这一点）。
- 没有 LLM 或 agent 基线。

**余量与污染**
- 余量 large。
- 最强基线是库检索，测试分子很可能就在库里，属于检索泄漏。
- 输入缺少多重峰和 J，对 LLM 的推理方式不友好，绝对分数会偏低。

**任务流适配**
- 很好：骨架划分和官能团标签都是现成的。可以从 test 中按官能团分层抽 500–1,000 题组成流，并留出若干官能团 family。
- train 可以作为允许检索的"经验库"，这是合法的，因为骨架不交叠。

**单次成本**
- 全量 test（27k）跑 agent 要几亿 token，不可行。抽 1,000 题、每题约 15–20k token，约 15–20M token，每次约 $50–200。

**陷阱**
- 预印本。
- 访问说明自相矛盾。
- pickle 格式。
- 排行榜 404。
- 检索泄漏。
- 输入缺 J 和多重峰。
- 含毒性子任务（排除）。

**结论：secondary**。作为"大规模、骨架留出"的实验谱分支，用来报告 held-out family 迁移和检索泄漏对照（库中含与不含目标分子）。

---

## 5. IRSpectra-Bench（"Molecular Structure Elucidation with Frontier Models…"）

**发表状态**
- ICLR 2027 Conference Submission（k3ANnHd50t），审稿中。来源：https://api2.openreview.net/notes/search?term=IRSpectra-Bench
- forum 和 PDF 页面返回 403，未能打开。
- 结论：审稿中。status_confirmed = true（只确认了投稿状态）。

**可得性与许可**
- 摘要称 "We release IRSpectra-Bench as a frozen roster of 500 problems, an RDKit InChIKey-14 contract, and the prediction deposits"。但匿名期无法确认公开地址和许可（unknown）。来源：同上

**规模与评分**
- 500 题，输入为分子式加文献印刷的 IR、1H、13C 峰表。
- 用 InChIKey-14 比对，只看 constitution，是确定性的机械打分。来源：同上

**已发表数字**（摘要原数，模型未披露）
- top-1 45.4%（227/500），召回 49.8%（249/500），自排序 91.2%（227/249）；
- 结果分解为 227 / 22 / 251（答对 / 候选池中有但未排第一 / 从未提出）；
- 加正向验证后降到 204/500；
- 按语料分布重新加权后 26.5%；
- NMRTrans 79/500；
- 60 个化合物的子组中，准确率与来源论文年份无关。
- 来源：同上

**结论：avoid**（录用并公开后再评估）。它对"召回是瓶颈"的诊断值得引用；但在 2027-01-22 截稿前，数据未必公开，审稿结果也未知。

---

## 6. MassSpecGym（含 v1.5 与审计）

**发表状态**
- NeurIPS 2024 Track Datasets and Benchmarks Spotlight（AAo8zAShX3）。来源：https://api2.openreview.net/notes/search?term=MassSpecGym
- arXiv 2410.23326 v3（2025-02-14）。来源：https://arxiv.org/abs/2410.23326

**可得性与许可**
- HF `roman-bushuiev/MassSpecGym`：MIT，最后修改 2026-10-26。来源：https://huggingface.co/api/datasets/roman-bushuiev/MassSpecGym
- 文件包括：
  - `MassSpecGym1.5.tsv`；
  - `MassSpecGym_classyfire_all.tsv`（ClassyFire 化学类别，可作 family 键）；
  - 1M/4M/118M 候选池；
  - MCES 不交叠的预训练分子集。
  - 来源：同上
- 审计论文 arXiv 2606.19624 v2（2026-10-29）：前一年 26 篇论文中至少 17 篇存在评测问题（泄漏、捷径学习、实现 bug），并发布了 v1.5。来源：https://arxiv.org/abs/2606.19624

**评分**
- top-k exact、MCES、Tanimoto，都是确定性规则。
- 官方 `de_novo_bonus.csv`（给定分子式）最新的一条止于 OMG（2025-09），其中 DiffMS 0.0230 为最好；FRIGID 未列入。来源：https://raw.githubusercontent.com/pluskal-lab/MassSpecGym/main/results/de_novo_bonus.csv

**已发表数字**
- FRIGID v3：MassSpecGym top-1 9.05%，NPLIB1 14.16%。来源：https://arxiv.org/html/2604.16648v3
- 但其 arXiv 摘要字段仍写 "surpassing 18% Top-1"。来源：https://arxiv.org/abs/2604.16648
- LLM 数字（52% vs 2% vs 38%）本次未核实。

**适配性**
- 有 MCES 划分和 ClassyFire 类别，结构化元数据丰富。
- 但样本来自生物和环境基质（摘要原文 "biological and environmental samples"），接近生物范围。LLM 不借助生成器时接近 0 分。

**成本**
- 测试集上万条，必须抽样。抽 500 条约 $30–100。

**结论：case_study**。可以作为"调用生成器工具后的 OOD 分支"。不宜做 headline，因为 LLM 的绝对数字太低，且审稿人熟悉审计结论。

---

## 7. 其他列出的谱图基准（简要）

**MSD (Alberts)，"Unraveling Molecular Structure: A Multimodal Spectroscopic Dataset for Chemistry"**
- NeurIPS 2024 D&B Poster（xjxqWYyTfR）。来源：https://api2.openreview.net/notes/search?term=Multimodal%20Spectroscopic%20Dataset
- Zenodo 11611178，许可 CDLA-Sharing-1.0，单个 zip 约 10.4 GB。来源：https://zenodo.org/api/records/11611178
- 全部是模拟谱。此前调研称专用模型已到约 90%（本次未核实）。
- 结论：avoid（只作为工具或生成器的训练来源）。

**ChemIQ（NMR 子集）**
- *Journal of Chemical Information and Modeling* 66(1):216–227，DOI 10.1021/acs.jcim.5c02145，出版日期 2025-12-18。来源：https://api.crossref.org/works?query.bibliographic=ChemIQ+Assessing+the+Chemical+Intelligence+of+Large+Language+Models
- GitHub oxpig/ChemIQ，BSD-3 许可。来源：https://raw.githubusercontent.com/oxpig/ChemIQ/main/LICENCE
- NMR 题规模：
  - 小分子 1D NMR 来自 Huang et al.，取了两组各 23 个分子；
  - ZINC 2D NMR 50 题，谱图由 nmrium 模拟。来源：https://arxiv.org/html/2505.07735 附录 B.9
- 成绩：
  - 推理模型在 1D 题上 73–94%；
  - Gemini 2.5 Pro 在 2D 题上解出 10/50。来源：同上
- 打分为精确匹配（`verification_method`）。来源：https://raw.githubusercontent.com/oxpig/ChemIQ/main/README.md
- 结论：sanity_only（规模小、模拟谱、非 NeurIPS/ICML/ICLR）。

**NMR agentic-search 三个小集（van Bramer / Alberts / AstraZeneca）**
- ICML 2026 AI4Science workshop Spotlight（hsfHzHRKyl）。来源：https://api2.openreview.net/notes/search?term=NMR%20Elucidation%20as%20an%20Agentic%20Search
- arXiv 2607.19406 摘要：Alberts 集 71%（研究生 66%），van Bramer 80%，AstraZeneca 20%。来源：https://arxiv.org/abs/2607.19406
- 集合很小，AZ 数据的可得性未核实。
- 结论：case_study。

**IR-Agent（NIST IR）**
- ICLR 2026 Poster（6bthH14pD8）。来源：OpenReview 检索
- 它是方法论文，不是基准：
  - 9,052 条 NIST 实验 IR 谱，按 80/10/10 随机划分；
  - 用 InChI 比较 top-k；
  - o3-mini 多 agent 版 top-1 为 0.103。来源：https://arxiv.org/html/2508.16112v2
- README 说明 "Due to file size and copyright restrictions" 只提供 NIST ID 和下载脚本。来源：https://raw.githubusercontent.com/HeewoongNoh/IR-Agent/main/README.md
- 结论：avoid（作为基准）；在相关工作中作为基线引用。

**SpectraLLM**
- ICLR 2026 Poster（J5XUzUW8o3），是训练出来的模型，不是基准。来源：OpenReview 检索
- 结论：只作为对比文献。

---

## 家族结论

在 NeurIPS/ICML/ICLR 来源的谱图基准中，没有一个能单独承担 ChemHarness 的 headline：
- MolPuzzle（NeurIPS'24 D&B）规模小（约 216）、接近饱和（o1 已 74–79%），且是教材加模拟谱，只适合做 sanity；
- MassSpecGym（NeurIPS'24 D&B）对 LLM 接近零分，且偏代谢组学；
- MSD（NeurIPS'24 D&B）是模拟谱，并已被专用模型饱和。

本家族最有价值的是 MolQuest（Findings EMNLP 2026）。理由：
- 公开，MIT 许可；
- RDKit 规范化精确匹配，确定性打分；
- 2026 年前沿最好成绩约 55%，余量大；
- 自带"按需调用实验工具"的接口，与"主动检索 + 经验记忆"天然对应。

建议用法：
- **谱图赛道主指标**：MolQuest 的 agent 与 static 两种模式，报告精确匹配、InChIKey-14 和 RMSCE；
- **大规模骨架留出分支**：从 NMRGym 中按官能团分层抽 500–1,000 题，作为 held-out family 迁移和检索泄漏对照；
- **审稿人熟悉的对照**：MolPuzzle 整题设置（对齐 K-MSE 协议，用 InChI 比较）。

任务流协议必须把同系物系列和同骨架放进同一个 family 桶，否则 MolQuest 的相邻同系物会让记忆的收益虚高。

如果项目坚持主指标必须出自 NeurIPS/ICML/ICLR，谱图家族只能提供 secondary 证据，headline 需要从其他家族获得。

---

## 与此前调研不符之处

1. **MolQuest 的时间范围被说过头了。** 调研写的是 "real cases from the SI of post-2025 papers"。论文引言只说 "Over half … published after 2025"，与第 4 节的 "post-2025" 自相矛盾（https://arxiv.org/html/2603.25253）。此外，释出数据的 `inchi` 和 `inchi_key` 字段为空，也没有来源年份字段，无法按年份做时间切分。
2. **MolPuzzle 的人类对比被误读。** 调研里的 "GPT-4o ≈0.52 vs 人类 0.87" 是 Stage-3 子任务 H-NMR Elucidation 的 F1。整题精确率是 GPT-4o 0.014 对人类 0.667±0.447，而且人类只做了 6 题（https://papers.nips.cc/paper_files/paper/2024/file/f2b9e8e7a36d43ddfd3d55113d56b1e0-Paper-Datasets_and_Benchmarks_Track.pdf）。
3. **MolPuzzle 的谱图形式不全是图像。** 调研写 "spectra shown as images" 且打分是 "Exact / 自动"。实际上 Stage-3 的 NMR 是 nmrdb 模拟的文本峰表；Stage-3 依赖人工校正的片段池；分子取自教材；官方仓库主脚本没有最终结构打分，notebook 里有两套 exact-match，其中一套是未规范化的字符串比较。
4. **MolPuzzle 实例数还有第三个数字。** 调研写 "217（后续用 216）"，但论文附录 A.1 自己写 "final dataset comprised 200 molecules"。
5. **SpectrumWorld 的模型数和许可。** 调研写 "18 cutting-edge multimodal LLMs"、"Access: GitHub"。实际情况是：
   - KDD 正式版改名为 SpectrumVQA，评测了 23 个模型；arXiv v4 摘要写 18，正文写 23；
   - GitHub 没有 LICENSE；
   - 数据放在 HF 的 model 仓库，没有许可；
   - 种子数据包含 MolPuzzle 和 MSD，存在重叠。
6. **SpectrumBench 的 IP 不是全面接近零。** 调研强调 "inverse 3.50%"，但这是 23 个模型的平均。IP 最高 40.00（InternS1-think，20 题），DnG 最高 47.37（Gemini-2.5-pro），而且由 GPT-4o 评分。
7. **ChemIQ 的期刊已确认。** bench_spectra_lab.md 写 "no journal or DBLP record found (venue unverified)"。Crossref 显示为 JCIM 66(1):216–227（2025-12-18）。bench_chem_llm.md 中的 JCIM 说法是对的。
8. **NMRGym 的访问方式与输入格式。** 调研写 "HF (MIT)"、"experimental"。数据卡在写 MIT 的同时又要求邮件申请；数据是 pickle；输入只有位移，没有 J 和多重峰；还含有 Tox21 毒性标签。这些都没有被提及。
9. **MolQuest 的仓库链接不止两个。** 调研只指出论文链接（SKYLENAGE-AI）与实际仓库（SKYEVAL-AI）不同；排行榜 HTML 里还有第三个链接 `github.com/anthropics/molquest`。另外，GitHub 提交页第一页（35 条）里最早的提交日期是 2026-02-28，早于调研写的 "created 2026-06-09"（后者可能是仓库公开日期）。

---

## 未能核实

1. IRSpectra-Bench 的数据公开地址、许可、评审意见和所用模型：OpenReview forum/PDF 返回 403，只有检索 API 的摘要可读。
2. ACM DL 上 KDD 2026 的 SpectrumWorld 页面本身未打开，录用依据是 Crossref 记录和仓库 BibTeX。
3. NMRGym 中来自 NP-MRD 的记录是否全部为实验谱（而非预测谱）；NMR-Solver 完整流程在子集上的 22.88% 未逐字核对。
4. MolPuzzle 论文 Table 2 的 1.4% 是用哪一套 exact-match 实现算出的；2025 年以后的前沿模型在 MolPuzzle 上的成绩（未找到公开数字）。
5. MolQuest 全部 535 条中同系物和同骨架的实际聚集程度：遵守"不下载数据集"的约束，只读了文件开头 4 条。
6. MassSpecGym 上的 LLM 数字（52%/2%/38%，workshop 论文）以及 v1.5 测试集规模（17,556）。
7. NMR agentic-search 论文中 AstraZeneca 数据集能否获取。
8. 2026 年各前沿 API 的实际单价：成本估算均基于明示的假设价格。
9. 用户本轮只留言"不是我们的"。如果指的是同名的 ICLR 2027 投稿 "ChemHarness"（OpenReview 9Dl8rDNp33），应把它当作第三方先行工作，并考虑改名；本文件未对该投稿做核查。
