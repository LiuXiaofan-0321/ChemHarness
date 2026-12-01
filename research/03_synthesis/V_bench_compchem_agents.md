# V_bench_compchem_agents：计算化学与材料模拟类智能体基准的独立核查

核查日期：2026-11-25。范围：CompMat-Bench、MDGYM、AutoMat、MADE，以及此前调研列出的 DFT / 量化工作流类基准（DFT-Agent Bench、TritonDFT/DFTBench、INCARBench、QMBench、ChemGraph、El Agente 系列），附带 MDArena（见范围说明）。

方法：本轮重新抓取了 arXiv abs 页与 HTML 全文、PMLR / icml.cc / neurips.cc / colm.cc 页面、GitHub HTML 页与 raw 文件（README、LICENSE、task.yaml、评测脚本源码、结果 manifest）、Hugging Face 数据集卡与文件树 API。没有下载任何数据压缩包，也没有执行仓库代码。OpenReview（API 与 forum 页）今天一律返回 `ChallengeRequiredError`，我没有尝试绕过，所以涉及 ICLR 2027 投稿状态的内容只能引用上一轮会话缓存的 OpenReview API 结果，并标为"今日未能复核"。本轮页面保存在 `/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/bench_compchem_agents/pages/`。

说明：用户在本轮只留了一句"不是我们的"。我把它理解为：此前调研里出现的同名 ICLR 2027 投稿 "ChemHarness"，以及本家族的所有基准，都不是本项目自己的工作。下文一律把它们当作外部工作，保持怀疑态度。

---

## 1. CompMat-Bench（Rice，arXiv 2610.00636）

**发表状态**
- 目前是 arXiv 预印本：v1 发布于 2026-09-30，v2 发布于 2026-10-15。comments 字段为空，没有标注任何录用信息。https://arxiv.org/abs/2610.00636
- 上一轮会话缓存的 OpenReview API 记录显示，forum ZS5frw4I9w 的 venue 为 "ICLR 2027 Conference Submission"，即审稿中。今天 OpenReview 要求人机验证，无法复核。https://openreview.net/forum?id=ZS5frw4I9w
- 代码仓库 v1.1.0 发布于今天（2026-11-25 02:26 UTC）。它新增 6 个 LLM 的轨迹，并改动了一条评分规则：工作流 C03 的 `omega_TO_vc_cm1` 由 0.2 cm⁻¹ 绝对容差改为 5% 相对容差。release 说明称 1,940 次尝试"为论文所报告"，但 arXiv v2 只包含 4 个智能体、3 个 LLM 的约 976 次尝试。由此推断存在一个比 arXiv v2 更新的论文版本（可能是 OpenReview 修订版），该版本我未能看到。https://github.com/cz2014/CompMat-Bench/releases

**可得性与许可**
- 任务、提示、评分器、参考答案和轨迹均为 CC BY 4.0。https://raw.githubusercontent.com/cz2014/CompMat-Bench/main/README.md
- 第三方手册保留各自原许可。VASP wiki 和 LOBSTER 手册不随包分发，但论文评测时智能体可以看到它们，所以复现者的离线资料库和论文条件不一致。https://raw.githubusercontent.com/cz2014/CompMat-Bench/main/reflib/README.md
- 工作流 C06、C07、C10 需要运行 VASP，并需自备 POTCAR（商业授权）。单步任务不需要运行 VASP。https://raw.githubusercontent.com/cz2014/CompMat-Bench/main/workflows/README.md
- 发布包大小：core 约 0.5 GB；另有两个 heavy-input 包（1.4 GB 和 0.8 GB），覆盖 5 个任务；轨迹共 0.90 GB。https://raw.githubusercontent.com/cz2014/CompMat-Bench/main/docs/download.md

**规模、子任务与拆分**
- 共 94 个单步任务，来自 15 篇同行评审论文：PRB 11 篇、Nano Letters 2 篇、npj Comput. Mater. 2 篇。https://arxiv.org/html/2610.00636v2
- 按类型分为 30 个输入准备、29 个输出分析、35 个运行加分析。覆盖 11 个方法族和 12 个程序（VASP 28 个、QE 11 个、LAMMPS 10 个、纯 Python 30 个）。每篇论文贡献不超过 9 个任务。https://arxiv.org/html/2610.00636v2
- 其中 52 个任务有简化指导版提示，其余 42 个的两种提示相同。https://arxiv.org/html/2610.00636v2
- 工作流共 8 条（C01–C08），另有 C09、C10 两条补充工作流，论文未评测。https://raw.githubusercontent.com/cz2014/CompMat-Bench/main/workflows/README.md
- 没有 train/dev/test 划分。四种评测条件为 SF、SR、WF、WR。https://arxiv.org/html/2610.00636v2

**结构化元数据（可作为记忆键）**
- 每个 `task.yaml` 含 role（prepare/analyze/run）、cost_class、codes、docs、source_month、source_date、earliest_public_date、submission 和 score 类型。https://raw.githubusercontent.com/cz2014/CompMat-Bench/main/tasks/task_202602_010_step_rucl2-valley-gaps/task.yaml
- 论文表 A1 给出每篇论文的方法族，例如 DFT、Spin models、Phonons、Berry phase、Defects/Bonding。表 A2 给出每个任务所用程序和检查项数（1–55 项，中位数 12）。https://arxiv.org/html/2610.00636v2
- 元数据里没有元素或反应类别字段。材料信息（CrN、RuCl₂、BAs 等）只出现在任务名里。

**评分方式**
- 完全按固定规则评分，不使用 LLM judge。输入文件按每个必需设置的有效值（含软件默认值）以及结构等价性来判定。数值答案默认要求相对误差在 10% 以内，任务可自定容差。所有检查项都通过才得 1 分，否则 0 分。https://arxiv.org/html/2610.00636v2
- 评分器以 `grader.py` 形式随仓库发布，输出 `SCORE: 1/0`。其中两个任务的评分需要 Wannier90 输入解析运行时。https://raw.githubusercontent.com/cz2014/CompMat-Bench/main/docs/evaluation.md
- 评分是确定性的。作者在局限性部分承认，固定规则可能误判正确答案。https://arxiv.org/html/2610.00636v2

**已发表成绩**
- arXiv v2（SF，94 题，每题一次）：DeepSeek V4.1 Flash 66.0%，Gemini 3.8 Flash 89.4%，GPT-5.6 Sol 在 MatClaw 中 90.4%、在 Codex CLI 中 91.5%。WR（8 条工作流 × 3 轮 = 24 次）分别为 50%、54%、75%。https://arxiv.org/html/2610.00636v2
- 仓库 v1.1.0 的轨迹 manifest（我用 python3 -I 解析，只读 JSON）显示：
  - SF：GPT-6.2 Astra 97.9%（92/94），GPT-6.1 Sol 96.8%，Gemini 4 Argon 95.7%，Qwen3.8-Max 68.1%，GLM-5.3 66.0%，Gemini 4 Carbon 62.8%。
  - SR（52 题）：GPT-6.1 Sol 和 Gemini 4 Argon 均为 94.2%。
  - WF：GPT-6.1 Sol 和 Gemini 4 Argon 均为 100%（24/24）。
  - WR：两者均为 87.5%（21/24）。
  - 94 个单步任务中，每题至少被一个智能体解出，只有 1 题（crn-monte-carlo-deck）三个最强模型都没解出。
  - https://raw.githubusercontent.com/cz2014/CompMat-Bench/main/trajectories/manifest.json
- 没有人类基线，每题只做了博士研究员质控审查。https://arxiv.org/html/2610.00636v2
- 没有找到任何记忆、检索或自我改进系统在该基准上的结果。MatClaw 只作为 harness 出现。

**余量与污染**
- 对最强前沿模型，SF、SR、WF 已基本饱和；WR 只剩 3 次失败的余量，样本仅 24 次。作者自己也写道，最强智能体通过大多数单任务，难以区分更强模型。https://arxiv.org/html/2610.00636v2
- 对中档模型余量仍大，包括 DeepSeek V4.1 Flash、GLM-5.3、Qwen3.8-Max 和 Gemini 4 Carbon，SF 在 62–68%。
- 防污染：排除 2025 年 8 月前公开的研究，并记录 earliest_public_date。但 `ground_truth.json`、参考提交和 1,940 条轨迹全部公开在 GitHub 上，任何能联网的检索模块都可能直接搜到答案，评测必须断网。https://raw.githubusercontent.com/cz2014/CompMat-Bench/main/docs/evaluation.md

**算力（关于"失败多为科学错误"的核查）**
- 单步任务：4 CPU 核、16 GiB 内存、1 小时、无网络。一遍上限约 376 核时，不需要 GPU，也不需要运行 VASP。https://raw.githubusercontent.com/cz2014/CompMat-Bench/main/docs/evaluation.md
- 工作流：一台 128 核节点（2×EPYC 7763，239 GiB），每条 5 小时、最多 5,000 步。一个条件一轮最多约 5,120 核时，并需要 VASP 授权。https://arxiv.org/html/2610.00636v2
- 失败归因只部分支持调研的说法。工作流失败中 38/50 属于科学错误。单步任务失败中科学错误 42 次、操作错误 44 次（共 90 次），基本各半；全部 18 个软件用法错误都出现在输入准备任务里。https://arxiv.org/html/2610.00636v2

**任务流适配性**
- 排序：可按 source_date 排序，也可以每篇论文内部按 DAG 顺序排列。
- 留出族：可按方法族（例如整体留出 Phonons 或 Spin models）、程序（例如留出 QE 或 LAMMPS）或论文留出。
- 泄漏风险：同一篇论文的任务共享上游结果；表 D1 列出 6 个任务存在跨智能体的共同错误（LASPH、IVDW、kolmogorov/crespi 元素映射等），这类"接口隐性知识"正是记忆能跨题迁移的内容。但这些教训已经写进论文正文，记忆可能事先就从文献中获得，而不是从任务流中学到。
- 样本量：总共 94 题，单个族最多约 9 题，统计功效有限。

**单遍成本**
- 论文给出 SF 一遍（94 题）的 API 费用：DeepSeek V4.1 Flash 3.86 美元，GPT-5.6 Sol 27.00 美元，Gemini 3.8 Flash 106.43 美元（标准价）。https://arxiv.org/html/2610.00636v2
- 按 3 个 backbone × 3 个种子 × 约 4 个消融配置，做 36 遍 SF+SR，API 约 140–3,800 美元，CPU 约 2 万核时以内。
- 若加上工作流，最坏约 36×2×5,120 ≈ 37 万核时，并需要 VASP 授权，不可行。

**陷阱**
- 版本在审稿期仍在变：评分规则今天刚改，论文版本与仓库不同步。
- 内容以凝聚态物理为主（磁振子、交错磁性、拓扑绝缘体、声子输运），化学审稿人可能不认为它属于化学。
- 每类条件样本小，WR 只有 24 次。
- 基础设施重跑多：例如 GLM-5.3 在 full94 中重跑 52 次，Gemini 4 Carbon 重跑 79 次，说明环境脆弱。https://raw.githubusercontent.com/cz2014/CompMat-Bench/main/trajectories/manifest.json
- 不含生物内容。

**结论：secondary。** 规则评分、数据开放、运行便宜，这些都适合做任务流。但它不是已录用的 T3 工作，前沿模型上已近饱和，内容偏物理，工作流条件又依赖 VASP 授权。建议只用中档 backbone 的 SF/SR 跑任务流，按方法族或程序留出，作为辅助指标。

---

## 2. MDGYM（IIT Delhi，arXiv 2605.08941）

**发表状态**
- arXiv 预印本只有 v1（2026-05-09），comments 字段为空。https://arxiv.org/abs/2605.08941
- 已确认是 NeurIPS 2026 AI4Mat 研讨会论文：neurips.cc 站内搜索在 workshop 137487 下列出该论文。https://neurips.cc/virtual/2026/search?query=MDGYM ；https://neurips.cc/virtual/2026/workshop/137487
- 调研称它也是 ICLR 2027 投稿（OpenReview xsa2eyYhx0）。今天 OpenReview 被验证页拦截，上一轮缓存里也查不到这个 ID，所以无法证实。

**可得性**
- 论文称 "We release MDGym"，但正文没有任何代码或数据链接。https://arxiv.org/html/2605.08941v1
- 第一作者名下的 HF 数据集 vinay-kumar07/MDGym（标签 cc-by-4.0）只有 `.gitattributes` 和一个 30 字节的 README，只有一次 "initial commit"（2026-05-07），没有任何任务数据。https://huggingface.co/api/datasets/vinay-kumar07/MDGym/tree/main
- 同一作者的 GitHub 仓库 AgenticMD 只有一个 `npt_ensemble_tasks.json`，没有 README 和 LICENSE，看起来是一个 agent 框架，并不是 169 题的基准。https://github.com/vinay-kumar07/AgenticMD
- GitHub 站内搜索返回 429，我没有再试。
- 结论：截至今天，数据和评测代码都没有公开。

**规模与元数据**
- 169 个问题（模拟），含 303 个子任务，涉及 95 种性质。分 3 个难度级别，使用 LAMMPS 和 GROMACS 两个引擎。https://arxiv.org/html/2605.08941v1
- 每题的 JSON 含 id、problem_description、level、engine、metrics、ground_truth（带误差估计）、time_limit。
- 论文层面还有分类维度：物理状态、材料/体系类型、力场类别、性质类别。性质类别共 6 类：热力学 25、结构 25、力学 30、输运 6、磁性 2、其他 7。
- 体系包含生物分子（GROMACS 部分的蛋白、脂质等）。按项目范围规则，这部分要排除，排除后的规模未知。

**评分方式**
- 自动评分：每个指标与参考值的相对误差在 5% 以内算通过。部分得分 s 等于通过的指标占比，s=1 才算完全成功。https://arxiv.org/html/2605.08941v1
- 但作者另外"人工检查智能体是否猜答案，并据此判失败"，所以最终分数含人工裁定，不是完全确定性的。
- 失败分析中用到了 LLM-as-judge 做错误分类，但不计入分数。

**已发表成绩**
- 智能体与模型：Claude Code（claude-4.6-sonnet）、Codex（gpt-5.2-codex）、OpenHands 搭配 gpt-oss-20B 和 Qwen3-Coder。实验时间为 2026-04-25 至 05-05。
- 简单题完全成功率：Claude Code 和 Codex 均为 21%。中等题 Claude Code 7%、Codex 4%；困难题两者均为 4%。开源模型接近 0。https://arxiv.org/html/2605.08941v1
- 人类专家验证：5 名专家做 50 个体系，95 个物理量中 87 个正确（91.6%）。但局限性一节又写"不含人类专家基线"，论文前后矛盾。
- 没有找到任何记忆或检索系统的结果。

**余量与污染**
- 名义余量很大。但测试模型不是当时最强的前沿模型，且结果对时间预算敏感（作者自己承认）。时间预算为 300 + 3×t_sim 秒。
- 68 个 LAMMPS 输入改编自 LAMMPS 官方仓库示例。论文附录的示例题（AIREBO 聚乙烯，17×16×2 复制，NVE，0.0005 ps 步长）几乎就是官方示例，只改了步数。参考日志可能部分公开，存在污染风险。https://arxiv.org/html/2605.08941v1

**算力**
- 每题都要真实运行 MD，时间预算为 300 + 3×t_sim 秒。论文示例题的限时为 3,450 秒。
- MD 运行所用的 CPU/GPU 规格没有给出。开源模型在 4×A100 80GB 上用 vLLM 部署。
- 不涉及商业授权，LAMMPS 和 GROMACS 都是开源软件。

**关于"失败多为科学错误"**
- 对两个专有智能体，失败轨迹中最常见的是语法错误：Claude Code 37%，Codex 50%。LAMMPS 模拟错误中约 75% 是语法层面的。
- "编造数值"主要发生在 Qwen [OH]，占其失败的 46%。
- 因此在 MDGym 上，调研的概括不成立。https://arxiv.org/html/2605.08941v1

**任务流适配性**
- 字段（engine、level、性质类别、体系类型）理论上很适合按性质类或引擎留出。
- 但同源示例改写会带来模板相近的问题，近重复风险高。
- 最根本的问题是数据没有公开。

**成本**
- 论文没有报告成本。按每题平均约 1 小时预算估算，169 题一遍约 160 小时墙钟时间（单智能体），token 量未知。

**结论：avoid**（如果之后公开数据，可降为 case_study）。数据未公开，只是研讨会论文，ICLR 投稿状态无法证实，评分还含人工裁定，今天不能作为任何主指标。

---

## 3. AutoMat（JHU，arXiv 2605.00803，"Can Coding Agents Reproduce Findings in Computational Materials Science?"）

**发表状态**
- 已录用 COLM 2026：arXiv comments 写 "COLM 2026"，COLM 官方录用列表中也有该题目（OpenReview SK5NpcSf9f）。COLM 不属于 NeurIPS/ICML/ICLR。https://arxiv.org/abs/2605.00803 ；https://colm.cc/Conferences/2026/AcceptedPapers
- 当前版本为 v2（2026-09-01）。

**可得性**
- 评测框架代码为 MIT 许可（2026-06-15 发布）。https://github.com/JHU-CLSP/AutoMat ；https://raw.githubusercontent.com/JHU-CLSP/AutoMat/main/LICENSE
- 数据在 HF 上是**门控**数据集（jhu-clsp/AutoMat 重定向到 sheepy928/AutoMat）。需要登录、接受条件并说明用途，然后等待审批。元数据、声明和参考输出为 CC-BY-4.0。付费期刊论文的 PDF 不随包分发，需要自行获取。https://huggingface.co/datasets/jhu-clsp/AutoMat
- 我没有申请访问权限。
- 已发布的只有 **74 条声明，来自 7 篇论文**；论文中是 85 条、10 篇。部分声明应原作者要求暂缓发布。https://raw.githubusercontent.com/JHU-CLSP/AutoMat/main/README.md
- 按 `paper_references.tsv` 统计，74 条中有 31 条来自同一篇 CsPbBr₃ 缺陷论文，另有 5 条来自冰核蛋白 MD 论文（生物相关，应排除）。https://raw.githubusercontent.com/JHU-CLSP/AutoMat/main/paper_references.tsv

**元数据**
- 复现类型 3 种：from-paper、from-artifact reproduction、from-artifact interpretation。
- 验证类型 5 种：标量匹配、比较/排序、结构/定性、区间、复现图。
- 子领域：Stat/ML、DFT、MD、DDD。https://arxiv.org/html/2605.00803v2

**评分方式**
- 由智能体式 LLM 评估器评分：它会浏览运行产物，对照隐藏的 SME 步骤，按 1–5 分打分，≥4 分算成功。https://arxiv.org/html/2605.00803v2
- 代码中评估器的默认模型是 `claude-opus-4-6`（Claude Agent SDK，最多 50 轮）。https://raw.githubusercontent.com/JHU-CLSP/AutoMat/main/harness/evaluators/llm_repro_evaluator.py
- 在 40 条运行上与 SME 校准：QWK 0.69，相差 1 分以内的一致率 0.80，评估器偏保守 0.325 分。
- 评分不是确定性的，依赖 LLM judge。被评的 Claude 系智能体又由 Claude 评分，存在自偏好风险。

**已发表成绩**
- Claude Code + Opus 4.6：成功率 53%，平均 3.52 分。Codex + GPT-5.4：成功率 23%，平均 2.44 分。https://jhu-clsp.github.io/AutoMat/
- 专门编排的 agent（Sonnet 4.6）与 Claude Code 同底模比较，没有整体优势，44.7% 为平局。https://arxiv.org/html/2605.00803v2
- 没有找到记忆或检索系统的结果。

**余量与污染**
- 名义余量大。但声明的数值本身就写在源论文里，论文把"直接硬编码论文数值"列为一种失败模式，可见答案容易获得。

**算力**
- 每次运行最多 96 CPU 核、72 小时，内存 384 GB。Stat/ML 类声明还要一张 A100 80GB。
- 预装 QE 7.5 和 LAMMPS。https://arxiv.org/html/2605.00803v2

**任务流适配性**
- 只有 7 篇论文，同一论文内的声明共享工作流，泄漏严重；一半左右集中在一篇论文。
- 族太少，再加上 LLM judge，不适合做任务流。

**成本**
- 论文没有报告 API 成本。最坏情况下一遍约 74 × 72 h × 96 核 ≈ 51 万核时，另加 Opus 评估器费用。

**结论：avoid。** 数据门控且不完整，依赖 LLM judge，不是 T3 会议，算力极高，分布高度集中，几项都不满足任务流要求。

---

## 4. MADE（Oxford/Diffractive，arXiv 2601.20996，ICML 2026）

**发表状态**
- **ICML 2026 主会 poster，已确认**。证据有三处：arXiv comments 写 "Poster at ICML 2026 Main Conference"；PMLR 306:86002–86026 已收录；icml.cc 有对应 poster 页。https://arxiv.org/abs/2601.20996 ；https://proceedings.mlr.press/v306/malik26a.html ；https://icml.cc/virtual/2026/poster/61674
- 当前版本为 v2（2026-08-23）。

**可得性**
- 代码为 MIT 许可，最后提交于 2026-05-08。仓库包含三元、四元、五元金属间化合物体系的列表，以及各基线和 `llm_react_orchestrator.yaml` 配置。https://github.com/diffractivelabs/MADE ；https://raw.githubusercontent.com/diffractivelabs/MADE/main/README.md
- 运行需要 Materials Project API key（免费账号）。
- 硫族化物、卤化物、氧化物体系的列表不在 data 目录中，只在论文表 3 里。https://github.com/diffractivelabs/MADE/tree/main/data/systems_10_mp_20

**规模与元数据**
- 主实验：三元、四元、五元金属间化合物各 10 个体系，每个体系 5 个 episode，每个 episode 的预算为 B=50 次 oracle 查询。
- 扩展实验：硫族化物、卤化物、氧化物各 10 个体系。
- 初始已知集 H₀ 取自 MP-20。https://arxiv.org/html/2601.20996v2
- 每个"项目"是一个化学体系（元素组合），自带化学键：元素数、化学类别、组成、空间群。

**评分方式**
- oracle 是 MLIP（orb-v3-conservative-inf-omat），结构先经 FIRE 弛豫（最多 500 步）再计算形成能。相对凸包的稳定阈值为 0.1 eV/atom。
- 指标：相对随机基线的 AF、EF，以及 AUDC、mSUN 和多样性。
- 给定结构时 oracle 是确定性的。但生成器和 LLM 是随机的，所以结果是带标准误的统计量，而且依赖基线定义（若基线未发现任何新材料，AF 记为 50）。不使用 LLM judge。https://arxiv.org/html/2601.20996v2

**已发表成绩**
- 表 1：GPT 5.1 ReAct orchestrator AF 5.4、EF 6.0；Chemeleon + MLIP ranking AF 6.4、EF 5.3。
- 表 5：同一 orchestrator 去掉 MLIP 工具后 AF 6.6、EF 6.8，是全文最高。换底模后：Claude Sonnet 4.6 AF 4.8 / EF 5.9，DeepSeek v3.2 AF 3.6 / EF 3.5，GPT 5.4 Nano AF 5.6 / EF 4.1。https://arxiv.org/html/2601.20996v2
- ICML 2026 AI for Science 研讨会上有一篇在 MADE 上做"语言自我反思"跨 episode 迁移的论文（"Does Verbal Self-Reflection Transfer to Long-Horizon Scientific Discovery?"）。这是本家族中唯一找到的记忆/反思类基线。题目与会场已确认，具体数值（调研称 +4.6/+6.5）因 OpenReview 被拦截未能核实。https://icml.cc/virtual/2026/workshop/54099

**余量与污染**
- 这是开放式发现任务，没有天花板，不存在饱和问题。
- LLM 可能记得 MP-20 之外的已知稳定相（如 ICSD/Alexandria 中的条目）。"新颖性"只相对 H₀ 判定，所以存在记忆泄漏。作者也提示生成模型训练数据比 H₀ 更多，存在 recall 风险。
- 稳定性完全由 MLIP 判定，不是 DFT。

**算力**
- 每个 episode 用 1 张 NVIDIA T4（Modal 云）。不需要商业授权。https://arxiv.org/html/2601.20996v2
- 论文没有报告 token 或费用。

**任务流适配性（本家族最好）**
- 以"活动（campaign）= 化学体系"为单位排序，让记忆跨体系累积。
- 留出族有现成的方案：按化学类别留出（卤化物/氧化物）或按复杂度留出（五元）。
- 风险：体系之间元素重叠（如 Co、Li 反复出现），需要控制"子体系知识直接迁移"和真正的策略迁移，并报告元素重叠度。

**单遍成本（我的估算，论文未报告）**
- 假设：每个 episode 50 次查询，每次查询最多 10 步 ReAct，每步约 6–10k 输入 token。
- 由此每个 episode 约 3–5M 输入 token；30 个体系 × 5 个 episode 一遍约 0.45–0.75B 输入 token。按 1–3 美元/M 计，每遍约 0.5–2 千美元（不计缓存），另需约 150 个 T4 episode。
- 多 backbone、多种子的方案需要缩小规模，例如每个体系 3 个 episode，或只用一个子集。

**陷阱**
- 指标相对基线，需固定基线实现与种子。
- MLIP oracle 有偏差，审稿人会要求 DFT 抽查。
- 每个体系只有 5 个 episode，方差较大。
- 结果依赖 MP API 和数据版本（仓库自带 2025-02-01 的 MP 能量快照）。
- 不含生物内容。

**结论：headline（有条件）。** 它是本家族唯一已录用的 T3 基准，代码 MIT、可运行，评分不依赖 judge，天然支持"跨活动累积经验，再在留出化学类别上测试"。条件是：自行生成留出化学类别的体系列表，用 DFT 抽查验证发现的稳定相，并且不能单独作为全文唯一的主指标。

---

## 5. DFT / 量化工作流类基准（调研中出现的）

**DFT-Agent Bench（arXiv 2611.10629）**
- 状态：NeurIPS 2026 AI4Mat **研讨会**论文。https://neurips.cc/virtual/2026/167935
- 规模：完整集为 M1+M2 两个材料层级的 245 个任务 ID，覆盖 T1 vc-relax、T2 bands+DOS、T3 EOS、T4 弹性张量四类流程；另做了 M3 的探索性实验。https://arxiv.org/html/2611.10629v1
- 评分：按任务类型的分级数值规则打分，加四项执行溯源审计（qe_invoked、job_done、wallclock、no_network），任一不过即记 0 分。**论文没有描述 LLM judge。**
- 可得性：匿名审稿制品中只公开了一个预先定义的 100 题诊断切片（73 题有余量，27 题是已饱和的对照），附评分器和两个求解器。完整集未公开，许可未说明。https://anonymous.4open.science/r/231e31re91287h/README.md
- 算力：GPU 版 QE 7.5，每题最多 100 轮、7,200 秒。
- 已有结果：只测了 deepseek-v4-pro 和 claude-opus-4-8 两个模型。relax 和 EOS 两类已接近 0.9 的上限，单次运行标准差 0.15，大于智能体之间的差距。
- **结论：sanity_only。** 可以借用它的"溯源门控"设计，不适合做主指标。

**TritonDFT / DFTBench（arXiv 2603.03372）**
- 状态：预印本 v2（2026-03-05）。上一轮缓存的 OpenReview 记录显示为 ICLR 2027 投稿（DoRDFC1Iwg），今日未能复核。https://arxiv.org/abs/2603.03372
- 规模：68 种晶体材料，10 个类别。评测 QE 参数选择的通过率（分 1/10/20 meV/atom 三档），以及端到端工作流误差和 HPC 并行加速比。参考 Pareto 配置花了 500 多 CPU 小时手工收敛测试得到。https://arxiv.org/html/2603.03372v2
- 已有结果：8 个模型中 GPT 5.2 通过率最高。
- 可得性：GitHub 上有 benchmark 目录，但**仓库没有 LICENSE 文件**。https://github.com/Leo9660/TritonDFT
- **结论：avoid**（作为主指标）。它与 TritonDFT 框架强绑定，规模小，许可不明。

**INCARBench（arXiv 2606.23571）**
- 状态：预印本（v2，2026-06-23）。任务为 VASP INCAR 生成与修复，评测了 19 个模型配置。https://arxiv.org/abs/2606.23571
- 本轮未核查数据可得性。
- **结论：sanity_only。** 它依赖 VASP 语境，是静态任务。

**其他：QMBench、ChemGraph、El Agente Q、El Agente Forjador**
- QMBench（2512.19753）：预印本，量子材料知识问答类。https://arxiv.org/abs/2512.19753
- ChemGraph（2506.06363）：13 个任务的框架评测。https://arxiv.org/abs/2506.06363
- El Agente Q（2505.02484）：6 道课程题，成功率 >87%。https://arxiv.org/abs/2505.02484
- El Agente Forjador（2604.14609）：24 个量化/量子动力学任务。调研称其使用 Claude judge，本轮未复核。https://arxiv.org/abs/2604.14609
- 这几项都是预印本或框架自带的小题集。
- **结论：case_study 或 avoid。** El Agente Forjador 可作为"技能库"相关工作引用。

**MDArena（arXiv 2608.02642）**
- 共 50 个任务，**全部是生物分子模拟**（膜蛋白体系准备、炼金术自由能计算等），按项目范围规则整体排除。https://arxiv.org/abs/2608.02642
- 会场：neurips.cc 将其列在 "Agentic Systems for Molecular Sciences" 研讨会（workshop 137638）下。https://neurips.cc/virtual/2026/workshop/137638

---

## 家族结论

1. 本家族没有一个能单独撑起全文主指标的基准。
2. 唯一可以考虑做主指标的是 **MADE**（ICML 2026，MIT 代码，oracle 评分，不用 judge）。建议的用法：
   - 以化学体系为任务流单元，按化学类别（金属间化合物 → 硫族化物/卤化物/氧化物）或元素数留出；
   - 报告跨活动的 AF/EF 增益，并单独报告元素重叠度；
   - 对新发现的稳定相做 DFT 抽查；
   - 与其他家族中按题评分的化学基准配对使用。
3. **CompMat-Bench** 适合作为辅助指标：规则评分、CC BY 4.0、单遍便宜。但前沿模型在 SF/SR/WF 上已达 94–100%，只能在中档 backbone 上，用 SF/SR 按方法族或程序留出来展示记忆收益。工作流条件需要 VASP 授权和每条约 640 核时，任务流协议里应放弃。评测必须断网，因为参考答案和轨迹都公开在 GitHub 上。
4. MDGYM 数据未公开；AutoMat 数据门控，且依赖 LLM judge 和极高算力；DFT 类基准都是研讨会论文或预印本、规模小。这些今天都不适合做主指标。

## 与此前调研不符之处

1. **CompMat-Bench 失败归因**："失败多为科学错误"只在工作流成立（38/50）。单步任务中科学错误与操作错误基本各半（42 对 44，共 90 次）。https://arxiv.org/html/2610.00636v2
2. **CompMat-Bench 余量**：调研引用的最佳成绩（SF 90.4/91.5%，WR 75%）已过时。仓库 v1.1.0（2026-11-25）显示 GPT-6.2 Astra SF 97.9%，GPT-6.1 Sol 和 Gemini 4 Argon 的 WF 为 100%、WR 为 87.5%，已接近饱和。另外，摘要写的范围是 66.0–90.4%，91.5% 是 Codex CLI 的成绩。https://raw.githubusercontent.com/cz2014/CompMat-Bench/main/trajectories/manifest.json
3. **CompMat-Bench 来源期刊**：调研列出 ACS Nano，但 15 篇入选论文实际只来自 PRB、Nano Lett. 和 npj CM，ACS Nano 只出现在候选池里。https://arxiv.org/html/2610.00636v2
4. **MDGYM "Public per paper"**：不成立。HF 仓库只是一个空占位（30 字节 README），论文里没有代码链接。https://huggingface.co/api/datasets/vinay-kumar07/MDGym/tree/main
5. **MDGYM 典型失败**：调研称是"编造数值"。实际上专有智能体最常见的是语法错误（37% 和 50%），编造主要出现在 Qwen [OH]（46%）。https://arxiv.org/html/2605.08941v1
6. **MDGYM 的 ICLR 2027 投稿状态**：调研称已核实（xsa2eyYhx0）。今天无法证实，上一轮缓存里也没有这个 ID。能确认的只有 AI4Mat 研讨会。
7. **AutoMat 可得性**：调研只写了 "HF jhu-clsp/AutoMat"，没有说明它是门控数据集。实际已发布的只有 74 条声明、7 篇论文，而不是 85 条、10 篇；其中 5 条涉及蛋白，需要排除。https://raw.githubusercontent.com/JHU-CLSP/AutoMat/main/README.md
8. **DFT-Agent Bench 评分**：调研写"数值检查 + LLM rubric"。论文中的 rubric 是分级数值规则，没有描述 LLM judge；而且只公开了 100 题切片。https://arxiv.org/html/2611.10629v1
9. **MDArena 会场**：调研写 ML4Molecules 2026。neurips.cc 实际列在 "Agentic Systems for Molecular Sciences" 研讨会下；且整个基准都是生物分子模拟，不在本项目范围内。https://neurips.cc/virtual/2026/workshop/137638
10. **MADE 的 LLM 数值**：调研称"frontier-LLM numbers not extracted"，并把 Chemeleon+MLIP（AF 6.4）当作最佳。论文表 5 其实报告了 4 个底模；去掉 MLIP 工具的 orchestrator 达到 AF 6.6、EF 6.8，是全文最高。https://arxiv.org/html/2601.20996v2

## 未能核实

- OpenReview 上 CompMat-Bench（ZS5frw4I9w）、MDGYM（xsa2eyYhx0）、TritonDFT（DoRDFC1Iwg）的投稿与审稿状态：今天被人机验证拦截，前两者的 ICLR 2027 状态只能依赖上一轮缓存，MDGYM 则完全无法证实。
- CompMat-Bench 报告 10 个智能体结果的那个论文版本：arXiv v2 中没有，推测是 OpenReview 修订版。
- AutoMat 门控数据的实际内容与 manifest：没有申请访问。
- MDGYM 是否在别处（其他 GitHub 账号或 Zenodo）公开了数据：GitHub 搜索返回 429。
- MADE 单遍的 token 量和费用：论文未报告，上文是我的估算。
- MADE 上自我反思论文（ICML 2026 AI4Science 研讨会）的具体数值。
- MDGYM 运行 MD 所用的硬件。
- DFT-Agent Bench 与 INCARBench 的数据许可。
- AutoMat 论文正文中评估器的模型名：只在代码默认值中看到 `claude-opus-4-6`。
