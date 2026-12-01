# V_bench_science_agentic：跨学科科学 agent 基准（含化学子集）一手核查

核查日期：2026-11-25。核查人：独立 checker。本文件只采信本次亲自打开的一手页面；此前调研 `research/01_raw_nobio/*.md` 只用作线索。

**方法**
- 打开过的页面类型：
  - arXiv abs 页与 HTML 全文；
  - ICLR / NeurIPS virtual 页；
  - OpenReview 公开检索 API（`api2.openreview.net/notes/search`）。forum 和 note 页面返回 403 challenge，没有尝试绕过；
  - GitHub 网页与 raw 文件：README、LICENSE、目录、评分脚本源码、任务 JSON；
  - Hugging Face API、数据卡和 dataset-viewer 的 rows 接口；
  - HAL 排行榜与项目主页。
- 没有下载任何数据压缩包或仓库代码，也没有执行仓库里的任何内容。
- 唯一的例外是 SciAgentGym：它的两个题目 JSON 是作为数据文件直接读取的，没有运行。
- 保存的页面与解析脚本：
  - `/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/bench_science_agentic/pages/`
  - `/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/bench_science_agentic/scripts/`

**范围规则**：生物、药物发现、蛋白/配体、毒性与 ADMET 相关的子集，在各节里只记录"存在、我们会排除"，并据此给出"范围内化学条目数"。

**备注**：触发本次工作流的用户原话是"不是我们的"。它没有改变核查范围，本文件把所列基准都当作第三方基准独立核查。

---

## 0. 速览

| 基准 | 一手确认的状态 | 化学子集（官方口径 → 按本项目范围规则） | 评分 | 前沿最好成绩（与化学相关的部分） | 结论 |
|---|---|---|---|---|---|
| ScienceAgentBench (SAB) | ICLR 2025 Poster；2026-04-30 起官方改用 "verified" 版 | 20 个 Computational Chemistry 任务 → **10 个**（其中 8 个材料、2 个分子） | 程序执行后由任务专属脚本判成功；出图任务用 GPT-4o 打分（≥60 算过）；论文里的 SR 是 3 次运行取最好 | 全集（2026）：Claude Code（Sonnet-4.6）在 SAB-Verified 上 45.1；HAL 上 o3 33.33。化学子集只有论文图 3，没有表格数字 | sanity_only |
| SGI-Bench | 预印本（arXiv v1，2025-12）；OpenReview 无记录 | 由分数粒度反推：深度研究 11、实验推理 11、干实验 5、湿实验 0、创意约 11（推断），合计约 38；其中多项是药物设计方向 | 深度研究：字符串精确匹配；干实验：5 个单测，不精确时交 o4-mini 判；创意与推理有效性由 LLM 评 | 化学深度研究多数模型 1/11（9.09）；SGI-score 最高 33.83（Gemini-3-Pro） | avoid |
| SFE | NeurIPS 2025 D&B Poster | 19 个任务 × 15 = 285 条（另有中文版 285 条）→ **12 个任务 180 条**（排除 ADMET 5 项和结合 2 项） | GPT-4o 0–10 打分（LLM-as-judge），选择题也给部分分 | 化学：o3 28.91（2025）；全集：Gemini-3-Pro 58.9（Intern-S1-Pro 报告） | case_study |
| ResearchClawBench | 预印本（arXiv v5）；OpenReview 只有 CoRR 记录 | 4 个化学任务 → **1 个**（另有 HF 社区任务 1 个） | GPT-5.1 多模态评审 + 专家加权 rubric（0–100，50 表示与原论文相当） | 化学：Claude Code 9.3 | avoid |
| ScienceBoard | ICLR 2026 Poster | 没有化学领域；"Biochem" 是 29 个 ChimeraX 生物大分子任务 → **0** | VM 状态检查函数，确定性 | Biochem 最好 62.07%（GPT-5，某一观测设置）；人类 68.97% | avoid |
| SciCode | NeurIPS 2024 D&B Poster | 化学 8 + 材料 13 个主问题（共 80 个） | 单元测试，确定性 | 全集主问题：HAL 上 o3 9.23%；官方榜 o3-mini-low 10.8 | sanity_only |
| SciAgentGym / SciAgentBench | ICML 2026 | 论文：259 个任务里化学 81 个；仓库只放出 131 条，其中化学 22 条 | JSON 层级精确匹配（数值容差 0.05），文本字段交 gpt-4.1 判 | 化学（带工具）：GPT-5 43.8 | secondary（要等完整数据放出） |
| DiscoveryWorld | NeurIPS 2024 D&B Spotlight | 8 个主题中 1 个 Chemistry（3 档难度），且在官方推荐的训练划分里 | 自动 + 部分 LLM 辅助 | — | avoid |
| CURIE | ICLR 2025 Poster | 六个领域里没有化学（只有材料 DFT / MPV） | — | — | avoid |

---

## 1. ScienceAgentBench（SAB）

**发表状态**
- arXiv 2410.05080，comment 写 "ICLR 2025"，当前版本 v3（2025-03-31）。来源：https://arxiv.org/abs/2410.05080
- OpenReview venue 为 "ICLR 2025 Poster"（forum 6z4YKr0GK6）。来源：https://api2.openreview.net/notes/search?term=ScienceAgentBench
- ICLR 页面标注为 Poster。来源：https://iclr.cc/virtual/2025/poster/32108
- 结论：已录用（ICLR 2025 主会 Poster），status_confirmed = true。

**基准版本**
- 2026-04-30 官方发布 "verified" 版，README 要求使用 HF 的 `verified` split 和 `benchmark_verified.zip`。来源：https://raw.githubusercontent.com/OSU-NLP-Group/ScienceAgentBench/main/README.md
- HF 卡同步写明这次更新。来源：https://huggingface.co/datasets/osunlp/ScienceAgentBench
- verified 版的改动（D3-Gym 附录 D）：修改 9 条任务说明（任务 9、12、26、29、31、34、35、67、92），更新 3 个任务的 gold 程序或结果（任务 21、32、78）。来源：https://arxiv.org/html/2604.27977
- 其中任务 9、26、31 属于化学子集。

**可得性与许可**
- 代码：MIT。来源：https://raw.githubusercontent.com/OSU-NLP-Group/ScienceAgentBench/main/LICENSE
- HF 上只放"标注表"（输入），未设 gate；数据大部分为 CC-BY-4.0，任务 3（matminer）和 rasterio 相关任务保留原许可。来源：https://huggingface.co/datasets/osunlp/ScienceAgentBench
- 评测所需的数据集、gold 程序和评测脚本放在 OSU SharePoint 上的加密压缩包里。密码公开写在 README 里，同时声明 "Please DO NOT redistribute the unzipped data files online"。来源：README（同上）
- 因此每个任务的具体判分阈值本次没有看到（未下载压缩包）。

**规模、子任务与元数据**
- 共 102 个任务，取自 44 篇论文、4 个学科。来源：https://arxiv.org/abs/2410.05080
- HF verified split 的 rows 统计：Psychology 28、GIS 27、Bioinformatics 27、Computational Chemistry 20。来源：https://datasets-server.huggingface.co/rows?dataset=osunlp/ScienceAgentBench&config=default&split=verified
- 化学任务 ID：1、2、3、9、16、17、22、26、28、30、31、38、39、51、52、94、95、97、101、102（与此前调研一致）。来源：同上
- 按范围规则逐题分类（依据 rows 中的 `task_inst` 和 `github_name`）：
  - **排除 10 个**：
    - 1：Clintox 毒性 / FDA 批准；
    - 9：FACTORS 分子活性；
    - 16：抗生素 PAINS / Brenk 过滤；
    - 17：A2A 受体活性；
    - 22：Papyrus 生物活性；
    - 26、38：ProLIF 配体–蛋白相互作用指纹；
    - 39：蛋白–蛋白指纹；
    - 51：血脑屏障；
    - 52：水生毒性。
  - **保留 10 个**：
    - 材料 8 个：2 MAST-ML 扩散特征选择、3 体模量、28 电荷密度差、30 声子能带、31 声子 DOS、97 CGCNN 形成能、101 MODNet 带隙、102 MODNet 折射率；
    - 分子 2 个：94 分子图可视化、95 ScScore 合成可及性。
  - 这 10 个里有 4 个（28、30、31、94）的输出是 PNG，按论文规则由 GPT-4o 判分；只有 6 个是数值或 CSV 输出。
- 没有 train/dev/test 划分，102 题全部是测试题。
- 每条带 `subtask_categories`（Feature Engineering / Deep Learning / Computational Analysis / Data Visualization 等）、`github_name`（来源仓库，如 deepchem、pymatgen、MODNet）和 `domain_knowledge`（专家知识）。
- 没有反应类型、官能团、机理之类的化学元数据。来源：HF rows（同上）

**评分**
- 主要指标：VER（能运行并按正确文件名保存输出）和 SR（输出满足任务专属成功标准），两者都是二值；另有 CodeBERTScore 和成本。来源：https://arxiv.org/html/2410.05080v3
- 出图任务：GPT-4o 判分，采 3 个样本取平均，"≥60" 算成功。来源：论文 HTML 表 1 与 Figure Evaluation 段
- 判分代码固定使用 `gpt-4o-2024-05-13`，n=3，temperature 0.2。来源：https://raw.githubusercontent.com/OSU-NLP-Group/ScienceAgentBench/main/gpt4_visual_judge.py
- 论文的 SR 是"3 次独立运行里每题取最好的一次"，属于 oracle 选择。来源：论文 HTML（"we present our results by selecting the best of three independent runs"）
- `calculate_metrics.py` 按 SR → VER → CBS → cost 的顺序逐题选最好的一次。来源：https://raw.githubusercontent.com/OSU-NLP-Group/ScienceAgentBench/main/calculate_metrics.py
- 结论：大部分任务是确定性的阈值判定；出图任务依赖 GPT-4o；默认的 best-of-3 报告方式会抬高分数。

**已发表成绩**
- 论文（2024 年模型，best-of-3）：
  - Claude-3.5-Sonnet + self-debug 32.4，加专家知识 34.3；
  - o1-preview 42.2（成本超过 10 倍）。来源：https://arxiv.org/abs/2410.05080
- HAL 排行榜（单次运行）：
  - o3 Medium（2025-04）33.33%，全集 $11.69；
  - Claude Sonnet 4.5 High 30.39%，$7.47；
  - GPT-5 Medium 30.39%，$18.26；
  - HAL 声明已暂停更新新模型，且部分成本被重复计为 2 倍。来源：https://hal.cs.princeton.edu/scienceagentbench
- 2026 年数字（D3-Gym 附录 D，原作者团队）：
  - 原版 SAB：Claude Code（Claude-Sonnet-4.6）44.1 SR，Codex CLI（GPT-5.2）43.1；
  - SAB-Verified：两者都是 45.1；
  - Claude-Sonnet-4.6 + self-debug：35.3 → 38.2。来源：https://arxiv.org/html/2604.27977
- 训练类方法：D3-Gym 的 RFT-Self 让 Qwen3-32B 的 SR@3 提高 7.8 个百分点（19.6 → 27.4）。来源：同上
- agent / 记忆类方法：
  - SciNav（ICLR 2026 Poster）在 SAB 上评测。来源：https://api2.openreview.net/notes/search?term=SciNav%20comparative%20tree%20search
  - 一个 ICLR 2027 投稿（Submission10567）比较 "repair summary" 和 RSM 记忆，记忆上限 6,000 token；标题和数字没能打开（forum 403）。来源：https://api2.openreview.net/notes/search?term=ScienceAgentBench
  - BenchGuard（COLM 2026）审计出 12 个经作者确认的 SAB 缺陷。来源：https://api2.openreview.net/notes/search?term=BenchGuard
- 化学子集：论文只在图 3（按学科 × 子任务的错误率）给出，没有表格数字；HAL 没有分学科结果。化学子集的前沿分数记为 unknown。

**余量、饱和与污染**
- 全集上 2026 年最好的 agent 约 45%，余量中等。
- 化学子集在范围内只有 10 题，1 题就是 10 个百分点，统计上无法支撑主结论。
- 污染：
  - 任务改编自公开 GitHub 仓库，`github_name` 和 `src_file_or_path` 就写在 HF 标注表里；
  - 能主动检索的 agent 可以直接找到原仓库的参考实现；
  - 作者的缓解办法是删掉 5 个测试点、把测试标签换成哑值，这只能防"背答案"，防不了"照抄方法"。来源：论文 HTML "Data Contamination and Shortcut Mitigation" 段

**任务流适用性**
- 可以按来源仓库或库分组（deepchem 5 题、pymatgen 3 题、MODNet 2 题等）做留出族。
- 但同一仓库内的任务共用代码模板，前面学到的技能会直接泄漏到后面。
- 范围内 10 题撑不起"有序流 + 留出族"的设计。

**单次全量成本（估算）**
- 依据：HAL 实测 self-debug 跑全集 102 题约 $7–$19（可能多算 2 倍）。
- 化学 20 题：self-debug 约 $1.5–$4 / 次。
- Claude Code / Codex 这类 CLI agent 按 10 倍估，约 $15–$40 / 次。
- 3 个骨干 × 3 个种子 × 约 5 个配置共 45 次，合计约 $100–$1,800。
- Docker 评测：README 写 102 题在 8 线程下约 30 分钟。

**主要陷阱**
- 版本切换：2026-04 之前的分数都是原版，与 verified 版不可直接比较。
- best-of-3 与单次运行混用。
- 出图任务依赖 GPT-4o 判分。
- 评测包"禁止再分发"。
- 化学子集里一半是药物、毒性或蛋白–配体任务。

**结论：sanity_only。** 它是审稿人熟悉的 ICLR 锚点，可以报告全集或 20 题化学口径作为"不退化"的检查；但按本项目范围规则只剩 10 题，不能当主指标。

---

## 2. SGI-Bench

**发表状态**
- arXiv 2512.16969，只有 v1（2025-12-18），没有 comment 和期刊信息；请求 v2 返回 404。来源：https://arxiv.org/abs/2512.16969
- OpenReview 按标题（"Probing Scientific General Intelligence"）和 "SGI-Bench" 检索，都没有对应记录。来源：https://api2.openreview.net/notes/search?term=Probing%20Scientific%20General%20Intelligence
- 结论：预印本，status_confirmed = true（以 arXiv 为准）。

**可得性与许可**
- 代码：MIT。来源：https://raw.githubusercontent.com/InternScience/SGI-Bench/main/LICENSE
- 数据：自 2026-06-02 起在 HF 上 gated。README 说同意共享联系方式后自动放行，目的是"防止被评 agent 通过 web search 找到题目"。来源：https://raw.githubusercontent.com/InternScience/SGI-Bench/main/README.md
- HF API 显示 SGI-DeepResearch / DryExperiment / WetExperiment / IdeaGeneration / Reasoning、Gold 和 Lite 各子集都是 `gated: auto`，许可标签 MIT（Lite 版没有许可标签）。来源：https://huggingface.co/api/datasets?author=InternScience
- 未登录时，数据卡和 dataset-viewer 都返回 401，本次没有登录。来源：https://huggingface.co/datasets/InternScience/SGI-DeepResearch

**规模与化学子集**
- 题量：深度研究 318、创意生成 315、干实验 271、湿实验 68、实验推理 291，共 1,263 条，覆盖 10 个学科。来源：https://arxiv.org/html/2512.16969v1 第 2.4 节
- 学科分布只画在图 9（图片），正文没有数字。
- 我用论文附录分学科表（表 14、15、17、18、19）的分数粒度反推了题数（脚本 `scripts/sgi_denoms.py`）：
  - 化学深度研究：多数模型是 9.09 / 18.18，即 11 题；个别模型因缺答出现 10.0、14.29；
  - 化学实验推理：分母 11；
  - 化学干实验：所有模型只有 0 或 20.0 两种分数，即 5 题；
  - 湿实验：表 18 只有 Life / Material / Physics 三列，化学 0 题。正文说湿实验覆盖 "such as Biology and Chemistry"，与表格不一致；
  - 创意生成是连续分，无法反推；正文说它与深度研究"分布相同"，按约 11 题估计。
  - 来源：https://arxiv.org/html/2512.16969v1（表 14–19）
- 化学方向（表 9）里有 Target Based Drug Design、De Novo Drug Design、分子相互作用（含蛋白–配体结合）、以 QSAR 预测毒性 / 生物活性等方向，按范围规则需要排除。范围内的条目会少于约 38 条，确切数字要登录 gated 数据后才能算。来源：同上 表 9
- 每条数据带 discipline 字段（评分脚本按 `discipline_list` 过滤），深度研究题另分 Data / Properties / Micro- / Macro-Experiments 四类。没有化学结构化元数据。来源：https://raw.githubusercontent.com/InternScience/SGI-Bench/main/evaluation/task_1_deep_research/step_2_score.py

**评分**
- 深度研究：
  - EM 就是 `answer == model_answer` 的字符串比较，是确定性的，但很脆；
  - 另有 o4-mini 判 0/1 的 "LLM Judge" 指标，以及 o4-mini 逐步判的 SLA；
  - 来源：上面的 step_2_score.py
- 干实验：
  - 5 个单元测试先做输出精确匹配；
  - 不匹配但程序正常运行时，交 o4-mini 判定（训练损失允许 2% 误差）；
  - PassAll@5 要求 5 个测试全过。因此它**不是纯确定性单测**。
  - 脚本里的 "PassAll@1" 定义是"至少过 1 个"，和通常的 pass@1 不同。
  - 来源：https://raw.githubusercontent.com/InternScience/SGI-Bench/main/evaluation/task_3_dry_experiment/step_4_score.py
- 实验推理：选择题准确率（确定性）加推理有效性（o4-mini VLM 打 0–10）。来源：.../task_4_experimental_reasoning/step_2_score.py 与论文
- 创意生成：3 个 LLM 评审 × 2 票的两两比较，加关键词命中。来源：论文 HTML
- README 排行榜各列的口径：深度研究用 EM，干实验用 PassAll@5，推理用 MCA（论文表 5 标题）。

**已发表成绩**
- README 榜单：
  - SGI-score：Gemini-3-Pro 33.83、Claude-Sonnet-4.5 32.16、GPT-5.2-Pro 31.09；
  - 深度研究 EM 最好 18.48，干实验最好 36.64（都是 Gemini-3-Pro）；
  - 湿实验最好 36.63（GPT-4.1）；
  - 推理最好 41.92。来源：README
- 化学深度研究（表 14、15）：
  - LLM 中最好的是 Intern-S1 和 Qwen3-235B-A22B 的 20.0（2/10，有缺答），o3 / o4-mini 18.18（2/11），Gemini-3-Pro 14.29（1/7）；
  - agent（OpenAI Deep Research、WebThinker、X-Master、InternAgent 等）多数是 9.09（1/11），最好的是 Grok-Search 20.0。来源：论文 HTML 表 14、15
- 记忆、自改进类：RSIE（ICLR 2027 投稿，forum ZF4B6GE9OV）用 SGI-Bench 和 ResearchClawBench 评测，摘要里没有数字。来源：https://api2.openreview.net/notes/search?term=ResearchClawBench

**余量与污染**
- 余量很大，但化学子集极小：深度研究 11 题时，1 题就是 9 个百分点。
- 构造时删掉了"超过半数强模型能答对"的题（筛选时允许 web search）。
- gated 机制说明作者知道题目可以被搜到；深度研究的答案来自公开论文，可以检索得到。

**任务流适用性**：化学约 38 条，分散在 4 种异构任务里，评分方式各不相同。不适合做任务流。

**单次全量成本（估算）**
- 化学切片约 38 条，每次不到 $10。
- 全量 1,263 条约 $50–$300（深度研究要 web search，创意生成要 6 票评审）。
- o4-mini 判分另计。

**结论：avoid。** 预印本、数据 gated、范围内化学不到 38 条且药物方向占比高、评分大量依赖 LLM 判分。

---

## 3. SFE（Scientists' First Exam）

**发表状态**
- OpenReview venue 为 "NeurIPS 2025 Datasets and Benchmarks Track poster"（forum MhUendsT7L）。来源：https://api2.openreview.net/notes/search?term=Scientists%20First%20Exam
- NeurIPS 页面为 Poster。来源：https://neurips.cc/virtual/2025/poster/121691
- arXiv 2506.10521 当前是 v6（2025-11-14），comment 只写 "82 pages"。来源：https://arxiv.org/abs/2506.10521
- 结论：已录用（NeurIPS 2025 D&B），status_confirmed = true。

**可得性与许可**
- HF `InternScience/SFE`：MIT，未 gated，最近修改 2025-12-24。
- 包含 `20250611-en/test.parquet`、`20250611-zh/test.parquet`、图像，以及 lmms-eval 评测脚本。来源：https://huggingface.co/api/datasets/InternScience/SFE
- 另有训练集 `InternScience/SFE-train`（MIT，1e5–1e6 条）。来源：https://huggingface.co/api/datasets?author=InternScience

**规模与化学子集**
- 总量：830 个 VQA，66 个任务，5 个学科。来源：https://arxiv.org/abs/2506.10521
- dataset-viewer 共 1,660 行，即 830 英文 + 830 中文。英文按学科：chemistry 285、earth 173、astronomy 158、life 153、material 61。来源：https://datasets-server.huggingface.co/rows?dataset=InternScience/SFE&config=default&split=test
- 化学共 19 个任务（C001–C030 中的 19 个编号），每个 15 条；题型为 exact_match 180、mcq 75、open_ended 30。来源：同上
- 论文把化学任务归为 4 类能力：结构分析、性质预测、反应预测、分子设计与优化。来源：https://arxiv.org/html/2506.10521v6 附录 F.2
- 按范围规则：
  - **排除 7 个任务（105 条）**：C023–C026 的 ADME 性质、C027 毒性、C029 蛋白–配体 Ki、C030 靶标结合；
  - **保留 12 个任务（180 条）**：C001 元素组成、C003 IUPAC 名、C004 分子描述、C005 Lipinski 描述符、C006 SA 分数、C007 TPSA、C009 产物 SMILES、C010 反应类型、C012 反应物分子式、C013 试剂 / 溶剂 / 催化剂选择、C018 多分子性质比较、C028 QM9 量化性质。
  - 来源：rows（同上）
- 结构化元数据：只有 `id`（任务号 / 序号）、`field`、`question_type`，没有反应类别或官能团字段。任务号本身可以当"任务族"用。
- 所有题都以分子结构**图像**输入，属于感知密集型任务。
- 没有 train/dev/test 划分，只有 test。

**评分**
- 论文以 LLM-as-a-Judge 分数为主指标，评审模型是 GPT-4o-2024-11-20。来源：论文 HTML 第 4 节
- HF 上 lmms-eval 脚本的默认评审是 `gpt-4o-2024-08-06`，与论文的评审版本不同。来源：https://huggingface.co/datasets/InternScience/SFE/raw/main/evaluations/tasks/sfe/utils.py
- 评审打 0–10 分，选择题也"给相近内容部分分"。另外还算 ROUGE、BERTScore、BLEU、METEOR、IoU 等辅助指标。来源：同上
- 结论：不是确定性评分。

**已发表成绩**
- 论文表 3（英文）：
  - o3 化学 28.91，全集 34.08；
  - o1 化学 27.41；
  - GPT-4.1 化学 24.01；
  - Gemini-2.5-Pro 全集只有 8.04，原因是思考耗尽 token 预算。来源：https://arxiv.org/html/2506.10521v6
- Intern-S1-Pro 报告（2026-03，思考模式，VLMEvalKit）的全集分数：Gemini-3-Pro 58.9、Kimi-K2.5 53.7、Intern-S1-Pro 52.7、GPT-5.2 47.5。没有化学分项。来源：https://arxiv.org/html/2603.25040
- 没有找到 agent、检索或记忆系统在 SFE 上的结果。

**余量、饱和与污染**
- 化学余量中等（2025 年模型约 29；2026 年全集已到 59）。
- 污染：
  - 答案以明文放在公开 parquet 里；
  - 分子来自 PubChem、QM9、USPTO 等公开来源，见附录 F.2；
  - 主动检索的 agent 拿到 SMILES 后，查 PubChem 就能直接得到 IUPAC 名、TPSA、分子式等，这测到的是"工具"而不是"记忆"。

**任务流适用性**
- 12 个范围内任务可以当 12 个族，每族 15 条，按 4 类能力留出（例如整类留出"反应预测"）。
- 但同一族的 15 条题共用一个模板，记忆很容易学到"答题格式"而非化学。
- GPT-4o 判分噪声会进入跨族比较。

**单次全量成本（估算）**
- 每条约 1.5–3k 输入 token（含图像），输出最多 1,024 token（yaml 配置的 max_new_tokens）。
- 英文全集 830 条约 $15–$30；范围内化学 180 条约 $3–$7；GPT-4o 判分约 $1–$3。

**主要陷阱**：判分模型版本不一致、选择题给部分分、偏图像感知、答案公开、不是 agent 任务。

**结论：case_study。** 它是 NeurIPS D&B 论文，有 12 个范围内任务族；可以做"OCSR + RDKit 技能被积累、复用"的案例研究。不宜当主指标：多模态判分、非 agent、答案可检索。

---

## 4. ResearchClawBench

**发表状态**
- arXiv 2606.07591 当前是 v5（2026-07-03），没有 comment。来源：https://arxiv.org/abs/2606.07591
- OpenReview 只有 "CoRR 2026" 记录（6Lw9j9XuKZ）。来源：https://api2.openreview.net/notes/search?term=ResearchClawBench
- 结论：预印本，status_confirmed = true。

**可得性与许可**
- GitHub 仓库 MIT（Copyright 2026 Wanghan Xu）。来源：https://raw.githubusercontent.com/InternScience/ResearchClawBench/main/LICENSE
- 40 个任务在仓库 `tasks/` 下。来源：https://raw.githubusercontent.com/InternScience/ResearchClawBench/main/README.md
- HF 镜像（MIT，未 gated）另有 16 个社区任务。来源：https://huggingface.co/api/datasets/InternScience/ResearchClawBench

**规模与化学子集**
- 共 40 个任务，10 个学科各 4 个。来源：README、https://arxiv.org/abs/2606.07591
- 4 个化学任务（各自的 `task_info.json`）：
  - Chemistry_000：KA-GNN 在 BACE、BBBP 等数据上做分子性质预测（毒性、生物活性）。来源：https://raw.githubusercontent.com/InternScience/ResearchClawBench/main/tasks/Chemistry_000/task_info.json
  - Chemistry_001：蛋白 / 核酸 / 小分子复合物的扩散结构预测（.../Chemistry_001/task_info.json）。
  - Chemistry_002：HADDOCK3 对 barnase–barstar 做蛋白对接（.../Chemistry_002/task_info.json）。
  - Chemistry_003：Latent Ewald 长程静电 MLIP（.../Chemistry_003/task_info.json）。
- 按范围规则：000、001、002 都排除，**只剩 003**。
- HF 社区任务 Chemistry_004（锂金属电池电解液添加剂筛选）属于范围内。来源：https://huggingface.co/datasets/InternScience/ResearchClawBench/raw/main/tasks/Chemistry_004/task_info.json
- 合计范围内化学 1 + 1 = 2 个任务。

**评分**
- 由多模态 LLM 评审按专家加权 rubric 打 0–100 分（50 表示与目标论文相当），默认 `JUDGE_MODEL_NAME=gpt-5.1`。来源：README
- 不确定性高，不是确定性评分。
- 论文没有报告评审与人类的一致性（检索 leak / judge agreement 均无结果）。来源：https://arxiv.org/html/2606.07591v5

**已发表成绩**
- 论文表 5：
  - Claude Code（Opus-4.6）全集 21.5、化学 9.3；
  - EvoScientist v0.1.1 化学 9.9；
  - Codex CLI 化学 7.6；
  - LLM 前沿平均 26.5。来源：论文 HTML 表 5
- 表 8 中，范围内的 Chemistry_003 各自主 agent 得分 1.5–18。来源：同上
- 实时榜单：InnoClaw 2.0（GPT-5.5）平均 34.89，排 agent 第 2（2026-09-17）。来源：README
- 有 ICLR 2027 投稿在 ResearchClawBench 上记录了 evaluation hacking（"When We Evaluate AI Scientists, What Are We Evaluating?"，forum EW2PsQ7hMR）。来源：OpenReview 检索（同上）

**余量与污染**
- 化学余量很大（约 10 / 100）。
- 但目标论文是已发表文章；ResearchHarness 自带 Serper 搜索和 Jina 网页读取（论文表 4），本次没有找到屏蔽目标论文的机制，主动检索可能直接找到答案。来源：论文 HTML 第 3 节

**任务流适用性**：范围内只有 2 个任务，做不成任务流。

**单次全量成本**
- 附录里的单次运行成本示例为 $0.4–$3.86 / 任务，每个任务耗时以小时计。
- 40 个任务约 $20–$150，GPT-5.1 判分另计；化学 4 个任务约 $2–$20。

**结论：avoid。** 预印本、范围内化学只有 1–2 个任务、LLM 评审打分、昂贵、有 evaluation hacking 先例。

---

## 5. ScienceBoard

**发表状态**
- arXiv 2505.19897，comment 写 "ICLR 2026 Camera Ready Version"，当前是 v3（2026-04-20）。来源：https://arxiv.org/abs/2505.19897
- OpenReview：ICLR 2026 Poster（bJvwJahJeF），另有 ICML 2025 WCUA workshop Oral。来源：https://api2.openreview.net/notes/search?term=ScienceBoard
- ICLR 页面为 Poster。来源：https://iclr.cc/virtual/2026/poster/10008621
- 结论：已录用，status_confirmed = true。

**可得性**：GitHub `OS-Copilot/ScienceBoard`，MIT；HF 上有环境镜像和轨迹数据。来源：https://github.com/OS-Copilot/ScienceBoard 、https://qiushisun.github.io/ScienceBoard-Home/

**规模与化学子集**
- 169 个任务、6 个领域：Algebra（KAlgebra）、Biochem（UCSF ChimeraX）、GIS、ATP（Lean）、Astronomy（Celestia）、Doc（TeXstudio）。来源：https://arxiv.org/html/2505.19897v3 第 4.1 节、表 2
- 仓库 `tasks/VM/ChimeraX` 下有 29 个任务。来源：https://github.com/OS-Copilot/ScienceBoard/tree/main/tasks/VM/ChimeraX
- 抽样内容是"从 PDB 获取 2OLX""画 3PPD 的库仑静电势""检测 VDW clash"等生物大分子操作。来源：.../tasks/VM/ChimeraX/A-01.json 等
- 按范围规则（蛋白类排除），化学为 **0**。

**评分**：VM 内部状态检查函数，确定性。来源：论文第 3 节

**已发表成绩**
- 表 3：Biochem 最好 62.07%，全集 24.20%（GPT-5，某一观测设置）。
- 人类（大学生）全集 60.27%，Biochem 68.97%。来源：论文 HTML 表 3、附录 D.5
- 版本不一致：arXiv 元数据摘要写 "GPT-4o, Claude 3.7… 15%"，v3 HTML 摘要写 "GPT-5, Gemini-2.5-Pro… 20%"。

**结论：avoid。** 没有化学任务，Biochem 属于被排除的蛋白类。

---

## 6. 其他含化学子集的跨学科基准（此前调研列出过的）

**SciCode**
- 状态：NeurIPS 2024 D&B Poster（OpenReview ADLaALtdoG）。来源：https://api2.openreview.net/notes/search?term=SciCode%3A%20A%20Research%20Coding%20Benchmark
- 规模：80 个主问题、338 个子问题；dev 15 个、test 65 个。
  - 化学：量子化学 5 + 计算化学 3；
  - 材料：半导体 7 + 分子模拟 6。
  - 来源：https://arxiv.org/html/2407.13168v1 表 1
- 评分：单元测试，确定性。Apache-2.0；数据在 HF `SciCode1/SciCode`，数值测试结果放在 Google Drive。来源：https://raw.githubusercontent.com/scicode-bench/SciCode/main/README.md
- 成绩（全集主问题）：
  - HAL：o3 Medium 9.23%。来源：https://hal.cs.princeton.edu/scicode
  - 官方榜：o3-mini-low 10.8 / 子问题 33.3。来源：https://scicode-bench.github.io/leaderboard/
- SciCode-Verified 是 ICLR 2027 投稿，主张原版有缺陷、低估了模型能力。来源：OpenReview 检索（uFxOGURUi5）
- **结论：sanity_only**（化学加材料只有 21 个主问题）。

**SciAgentGym / SciAgentBench**
- 状态：OpenReview venue "ICML 2026 regular"（0Moj0YgFEF）；arXiv 2602.12984 v2。来源：https://api2.openreview.net/notes/search?term=SciAgentGym 、https://arxiv.org/abs/2602.12984
- 规模：259 个任务 / 1,134 个子问题。
  - 化学 81 个（31%）；按步数分 L1 / L2 / L3。
  - 任务来自 SciInstruct、GPQA、BMMR、SFE、RBench-V（表 6），这些都是公开 QA 基准，存在污染风险。
  - 来源：https://arxiv.org/html/2602.12984v2 第 4 节、表 6
- 评分：JSON 层级精确匹配（数值容差 0.05），长文本字段交 gpt-4.1 做语义核验。来源：同上 附录
- 成绩（带工具）：
  - 化学：GPT-5 43.8、Grok-4-1 38.2、Claude-Sonnet-4 39.5；
  - 全集：GPT-5 41.3。来源：同上 表 5
- 可得性：
  - 官方项目页 https://sciagentgym.github.io/ 指向 https://github.com/CMarsRover/SciAgentGYM（Apache-2.0），README 里的 "Data & Models" 链接还是占位符 "#"；
  - `dataset/` 下只有 multi 83 条 + single 48 条，共 131 条，其中化学 18 + 4 = 22 条，与论文的 259 / 81 不符；
  - 条目带 `subject`、`topic`（如 Physical Chemistry）、`tool_expected`、`solution_steps` 等元数据，适合给记忆作索引。
  - 来源：https://raw.githubusercontent.com/CMarsRover/SciAgentGYM/main/dataset/refine_merged_multi_questions.json
- **结论：secondary（附条件）。** 它是 ICML 2026 的工具型 agent 基准，有化学子集，评分基本自动化；但完整的 81 个化学任务尚未发布，题源可能被污染。完整数据放出前只能做 case_study。

**DiscoveryWorld**
- 状态：arXiv comment 写 "Accepted to NeurIPS 2024 (Benchmark Track, Spotlight)"。来源：https://arxiv.org/abs/2406.06769
- 化学：8 个主题里只有 1 个 Chemistry（混配除锈剂，3 档难度 × 参数种子）。
- 官方推荐的跨主题划分把 Proteomics 和 Chemistry（任务 1–6）放在训练集。来源：https://arxiv.org/html/2406.06769v2 附录 C.2
- 成本：全 120 个任务约 USD 3k–10k。来源：同上 附录 D.4
- **结论：avoid**（只有 1 个玩具化学主题，且在训练划分里）。

**CURIE**
- 状态：ICLR 2025 Poster（OpenReview jw2fC6REUB）。
- 六个领域是材料、凝聚态、量子计算、地理空间、生物多样性、蛋白，没有化学。来源：https://arxiv.org/html/2503.13517v2
- **结论：avoid**（没有化学子集）。

**只核到摘要的预印本（都不是 NeurIPS/ICML/ICLR 论文）**
- PhySciBench：200 题，物理和化学各约一半；Gemini Deep Research 33.5%；DelveAgent 带"双粒度记忆"。来源：https://arxiv.org/abs/2606.18648
- FrontierScience：OpenAI，开源 gold 集 160 题，Research 轨用 rubric 打分。来源：https://arxiv.org/abs/2601.21165
- TwinLab-Bench：52 个任务，judge 打分。来源：https://arxiv.org/abs/2611.26248
- ATLAS：约 800 题，7 个学科。来源：https://arxiv.org/abs/2511.14366
- 以上的化学题数、评分细节和数据可得性都没有深入核实。

---

## 家族结论

这个家族里没有一个基准能单独承担 ChemHarness 的主指标：
- 化学子集大小（按范围规则）：
  - SAB 10 题；
  - SGI-Bench 不到 38 题；
  - ResearchClawBench 1–2 题；
  - ScienceBoard 0 题；
  - SciCode 21 个主问题；
  - SFE 180 条，但它不是 agent 任务，而且用 GPT-4o 判分；
  - SciAgentGym 论文口径 81 题，但只放出了 22 条。
- 建议的用法：
  - ScienceAgentBench（ICLR 2025，2026-04 后用 verified split）做"审稿人熟悉的跨学科锚点"，报告全集或 20 题化学口径的不退化检查；
  - SciCode 的化学 + 材料主问题做确定性的 sanity check；
  - SciAgentGym 等完整数据放出后可以作为 secondary（工具型化学子集，按 topic 留出）；
  - SFE 的 12 个范围内任务族只适合做"技能积累"案例研究；
  - SGI-Bench、ResearchClawBench、ScienceBoard、DiscoveryWorld、CURIE 不建议使用。
- 主指标应从纯化学、确定性评分、题量上千的基准中选。

## 与此前调研不符之处

1. **ScienceAgentBench 的规模**：此前写"20 个化学任务"。按本项目范围规则，其中 10 个是药物、毒性、蛋白–配体任务，只剩 10 个（8 个材料 + 2 个分子）。
2. **ScienceAgentBench 的评分与成绩**：
   - 此前写评分 "Automatic"。实际上出图任务由 GPT-4o-2024-05-13 判分（≥60），论文 SR 是 best-of-3。
   - 此前写"HAL 未见 2026 条目、最好 33.33"，漏掉了 2026-04-30 发布的 SAB-Verified 和 D3-Gym 报告的 2026 年成绩（Claude Code 和 Codex 都是 45.1）。
3. **SGI-Bench 的化学题数**：此前写"化学题数未知"。本次由附录表的分数粒度反推：深度研究 11、实验推理 11、干实验 5、湿实验 0。正文说湿实验覆盖化学，与表 18 只有 Life / Material / Physics 不一致。
4. **SGI-Bench 的干实验评分**：此前写 "PassAll@5 unit tests"（暗示确定性）。实际上不精确匹配的输出交 o4-mini 判定，"PassAll@1" 的定义是"至少过 1 个"。
5. **SGI-Bench 的 36.6 出处**：此前说 "PassAll@5 36.6% 来自团队幻灯片"。这个数字其实就在官方 README 榜单上（36.64）。
6. **SFE 的评分**：bench_agentic 的表格把它写成 "Automatic / Adaptable"。实际上是 GPT-4o 0–10 LLM-as-judge，选择题也给部分分；而且论文用 GPT-4o-2024-11-20，仓库默认 gpt-4o-2024-08-06，两者不一致。SFE 也不是 agent 基准。
7. **SFE 的化学条数**：此前只写"19 个化学任务"。实际英文 285 条，按范围规则排除 7 个任务（ADMET 和结合）后剩 12 个任务 180 条。
8. **ResearchClawBench**：此前说有 4 个化学任务。其中 3 个（BACE/BBBP 性质预测、复合物结构扩散、HADDOCK 蛋白对接）属于排除范围，范围内只有 Chemistry_003；HF 上另有社区任务 Chemistry_004。
9. **ScienceBoard**：此前写 "Scientific software GUI agents (incl. chemistry software)"。实际上没有化学软件，"Biochem" 是 29 个 ChimeraX 生物大分子任务，按范围规则化学为 0。
10. **SciAgentGym**：此前只记了 ICML 2026 和 1,780 个工具。实际公开仓库只有 131 条（化学 22 条），与论文的 259 / 81 不符；而且题源来自 GPQA、SFE 等公开 QA 基准。

## 未能核实

- SAB 每个任务的具体成功阈值和评测脚本（在禁止再分发的加密包里，未下载）；化学子集的前沿分数（论文只有图 3，HAL 没有分学科结果）。
- SGI-Bench 的真实分学科题数和范围内条目数（HF gated，需要登录；本次用分数粒度反推，创意生成无法反推）。
- OpenReview forum 内容（403 challenge），包括 ICLR 2027 Submission10567（SAB 上的记忆方法）、RSIE、evaluation-hacking 投稿的数字。
- ResearchClawBench 实时榜单的分学科数字（页面由 JS 渲染）；评审与人类的一致性。
- SciAgentGym 完整的 259 题 / 81 个化学任务是否、何时放出。
- SFE 在 2026 年前沿模型上的化学分项分数。
- PhySciBench、FrontierScience、TwinLab-Bench、ATLAS 的化学题数、评分与许可（只读了摘要）。
- 各基准的成本是估算值，不是实测：SAB 用的是 HAL 实测值（HAL 声明可能多算 2 倍）；其余按每百万 token 约 $3 输入 / $15 输出估算。
