# V_bench_learning_over_time_protocols：任务流 / 持续学习评测协议家族一手核查

核查日期：2026-11-25。核查对象：StreamBench、MemoryBench、EvoMemBench、Frontier-Eng、AgentOdyssey；以及此前调研中出现、定下协议惯例的 CL-Bench（Continual Learning Bench）、AgentStream、PATH-Bench、Evo-Memory、LifelongAgentBench、MemoryAgentBench、Continual-ARC、Agent Plasticity、SEAGym、EvoAgentBench、RecurSciBench、SkillsBench，外加惯例源头 GEM（Lopez-Paz & Ranzato, NIPS 2017）。

方法：逐一打开 arXiv abs 页与 HTML 全文（ar5iv 用于 2017 年的 GEM）；用官方 virtual 站的完整论文数据文件核对会议与分轨：NeurIPS 2024 / 2025 / 2026、ICML 2026、ICLR 2026（https://neurips.cc/static/virtual/data/neurips-2026-orals-posters.json ，https://icml.cc/static/virtual/data/icml-2026-orals-posters.json ，https://iclr.cc/static/virtual/data/iclr-2026-orals-posters.json ，https://neurips.cc/static/virtual/data/neurips-2024-orals-posters.json ）。分轨按每条记录的 `sourceurl` 字段判断，即 OpenReview group 是 `.../Conference` 还是 `.../Evaluations_and_Datasets_Track`。此外查看了 GitHub 仓库页面（README、文件树、LICENSE）、Hugging Face 数据集 API 元数据和项目主页。没有下载任何数据包，也没有运行仓库代码。OpenReview（网页和 api2）今天要求浏览器人机验证，我没有绕过，所以凡是只能在 OpenReview 上确认的说法（例如"ICLR 2027 投稿"）都标为未能核实。
保存的页面：`/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/bench_learning_over_time_protocols/pages/`

范围说明：本家族没有一项含化学主体内容。需要按范围规则排除的子集如下：
- StreamBench 的 DDXPlus（医学诊断）；
- CL-Bench 的疾病暴发预测和队列生存任务；
- RecurSciBench 的 Life sciences 域（含病人录音任务）；
- MedEvoEval 整体（医生智能体）。
这些在下文都只记为"存在，排除"。

价格假设（全文统一）：按 Anthropic 一方 API 价目计，Claude Opus 5.5 为 $4 / $20 每百万输入 / 输出 token，Claude Sonnet 5.5 为 $2 / $10。来源是 Claude API 参考资料中 2026-11-03 缓存的价目表，今天没有在网页上复核。其他厂商的价格我没有核实，所以不引用。

---

## 0. 一句话结论

本家族没有一个能直接当 ChemHarness 的 headline：它们都不是化学，而且多数是 2026 年的 E&D 轨或预印本。它们的价值在于给出审稿人已经接受的协议惯例：
- 顺序种子：StreamBench、AgentStream、CL-Bench；
- 有状态与无状态的配对增益：CL-Bench；
- 冻结后在留出集上测试：Continual-ARC、RecurSciBench、SEAGym、MemoryBench；
- FWT / BWT / 遗忘：GEM、PATH-Bench；
- 成本报告：CL-Bench、AgentStream、StreamBench、AgentOdyssey、Agent Plasticity。

唯一含化学条目的是 Frontier-Eng 的 3 个反应优化任务和 RecurSciBench 的 9 个化学演化族 + 5 个化学测试任务。两者都太小，只够做 case study。

---

## 1. StreamBench

### 1.1 发表状态与版本
- NeurIPS 2024 Datasets and Benchmarks Track，Poster。virtual 页面 /virtual/2024/poster/97831，`sourceurl` 为 NeurIPS.cc/2024/Datasets_and_Benchmarks_Track，并有 proceedings 页面。https://neurips.cc/virtual/2024/poster/97831 ；https://proceedings.neurips.cc/paper_files/paper/2024/hash/c189915371c4474fe9789be3728113fc-Abstract-Datasets_and_Benchmarks_Track.html
- arXiv 2406.08747，v1 发布于 2024-06-13，当前为 v2（2024-10-31），评论为 "NeurIPS 2024 Track on Datasets and Benchmarks"。https://arxiv.org/abs/2406.08747

### 1.2 数据、代码与许可
- 代码在 GitHub stream-bench/stream-bench，许可 Apache-2.0，约 86 stars。README 写了复现步骤、GroundTruthAgent 自检、OpenAI Batch API 模式，以及 `Agent` 基类的 `__call__` / `update` 接口。https://github.com/stream-bench/stream-bench ；https://raw.githubusercontent.com/stream-bench/stream-bench/main/README.md
- 数据在 HF appier-ai-research/StreamBench，未设门槛，卡片上没有许可字段。各子集许可见论文 Table 14：Spider / CoSQL / BIRD / DS-1000 / HotpotQA 为 CC BY-SA，ToolBench 为 Apache-2.0，DDXPlus 为 CC-BY。https://huggingface.co/datasets/appier-ai-research/StreamBench ；https://arxiv.org/html/2406.08747v2

### 1.3 规模、子任务、划分、元数据
- 共 7 个数据集。测试规模：Spider 2,147；CoSQL 1,007；BIRD 1,534；DS-1000 1,000；ToolBench 750；DDXPlus 1,764；HotpotQA 1,500。CoSQL 和 BIRD 用原开发集当测试集。https://arxiv.org/html/2406.08747v2
- DDXPlus 是医学诊断，按范围规则排除。
- 没有任何化学条目，也没有可用作化学记忆键的元数据。

### 1.4 评分与协议
- 每步的反馈是环境给出的二元正确性 fb_t∈{0,1}，不给标准答案。最终指标是整条序列上的累计平均（prequential / online accuracy）。各数据集的度量：Text-to-SQL 用执行准确率，DS-1000 用 pass@1，ToolBench 用 accuracy，DDXPlus 用 accuracy，HotpotQA 用 EM。评分全部确定性，不用 LLM 评审。https://arxiv.org/html/2406.08747v2
- 顺序惯例：用固定随机种子打乱一次，并发布这条序列；另外用 5 个种子打乱，报告均值和标准误。由于 5 条序列全跑成本高，作者建议默认用固定序列，但 5 条序列都已发布。https://arxiv.org/html/2406.08747v2
- 分布移位变体：BIRD 按数据库连续排列（DB1…DB11，共 10 次移位）。Self-StreamICL 在有移位和无移位时差别不大。https://arxiv.org/html/2406.08747v2
- 成本惯例：附录 E 按方法 × 数据集 × 模型给出了百万输入 / 输出 token 表。https://arxiv.org/html/2406.08747v2

### 1.5 已发表数值
- gpt-4o-2024-08-06 + Self-StreamICL：Spider 80.58、CoSQL 59.19、BIRD 42.63、DS-1000 59.40、ToolBench 76.27、DDXPlus 92.01、HotpotQA 67.00。对应的 zero-shot 为 73.54 / 53.33 / 34.42 / 54.90 / 72.40 / 70.64 / 65.53。https://arxiv.org/html/2406.08747v2
- 三个廉价模型（gpt-3.5-turbo-0125、gemini-1.0-pro-001、claude-3-haiku）轮流作答、共享记忆的 MAM-StreamICL 均值：Spider 75.69、BIRD 36.38、DDXPlus 83.50。https://arxiv.org/html/2406.08747v2
- 没有人类基线。2025–2026 年的前沿模型数值没有找到。

### 1.6 余量与污染
- 余量：unknown。只有 2024 年的模型数值。
- 污染：Spider、BIRD、HotpotQA 都是公开老数据集，进入预训练的可能性高，HotpotQA 的答案还可以网搜到。
- 评分是在线累计，没有冻结后的留出测试。这正是 AWM 在 ICLR 2025 被审稿人质疑"用测试查询构建记忆"的那类设计（见此前调研 icml_bar.md，本次未复核）。

### 1.7 对任务流协议的价值
它是"把静态 i.i.d. 数据集序列化为流"这一做法的最早 T3 先例：固定种子 + 多种子打乱 + 发布序列 + 二元反馈 + 累计指标 + token 表。ChemHarness 可以照搬这套形式，但应该再加上冻结后的留出族测试。

### 1.8 单次全量成本（假设）
- 实测依据：gpt-4o 跑 Self-StreamICL，7 个数据集合计约 31.3M 输入 token、0.28M 输出 token（Table 13）。去掉 DDXPlus 后约 23.8M 输入、0.27M 输出。https://arxiv.org/html/2406.08747v2
- 按 Opus 5.5 价格计约 $100 / 方法 / 骨干 / 序列，前提是不计思考 token。
- 若每题再加 1–3k 思考输出，8,938 题会多出 $180–540。

### 1.9 陷阱
- 数据集老，污染风险高；
- DDXPlus 属于医学，需排除；
- 指标是在线指标，无法区分"学会"与"记住"；
- 没有前沿模型的新数值。

### 1.10 结论：sanity_only
不是化学，不能当 headline。可以在 Spider 或 BIRD 上用一个骨干小规模跑一次，作为"化学结构化方法不伤害通用流"的 sanity check；更重要的是引用它的排序与成本惯例。

---

## 2. MemoryBench

### 2.1 发表状态与版本
- ICML 2026 主会，Accept (spotlight)，virtual /virtual/2026/poster/64918，`sourceurl` 为 ICML.cc/2026/Conference。https://icml.cc/virtual/2026/poster/64918 ；https://icml.cc/static/virtual/data/icml-2026-orals-posters.json
- arXiv 2510.17281 共 7 个版本，v1 为 2025-10-20，当前 v7 为 2026-06-03。https://arxiv.org/abs/2510.17281

### 2.2 数据、代码与许可
- 代码在 GitHub THUIR/MemoryBench，MIT，约 96 stars。https://github.com/THUIR/MemoryBench
- 数据在 HF THUIR/MemoryBench（MIT，1K–10K 条，未设门槛，最后修改 2026-07-07）和 THUIR/MemoryBench-Full（MIT，10K–100K 条）。28 个配置，包括 Locomo、DialSim、LexEval、JuDGE、IdeaBench、LimitGen-Syn、WritingPrompts、HelloBench、WritingBench、NFCats、JRE-L。https://huggingface.co/datasets/THUIR/MemoryBench ；https://huggingface.co/datasets/THUIR/MemoryBench-Full
- 上游各数据集自有许可，我没有逐一核对。

### 2.3 规模、划分、元数据
- 共 11 个公开数据集，覆盖 3 个领域（open-domain、legal、academic）、4 种输入输出长度格式（LiSo、SiLo、LiLo、SiSo）和 2 种语言。每个分区内各数据集等量抽样（每类至多 250 条，固定种子），按 4:1 分成训练和测试。反馈日志只在训练集上生成，"no test information is leaked"。https://arxiv.org/html/2510.17281v7
- 没有化学，没有化学元数据。IdeaBench 的学科构成我没有核查。

### 2.4 评分
- 沿用各数据集的原生指标。多指标的数据集用 LLM-as-judge 合并成 1–10 分：WritingBench 用 WritingBench-Critic-Model-Qwen-7B，其余用 DeepSeek-V3。再做 min-max 或 z-score 归一化后平均。https://arxiv.org/html/2510.17281v7
- 用户反馈由 LLM-as-user 模拟，默认 Qwen-32B，也提供 Mistral3.2-24B 版本。有 off-policy（预先生成反馈日志、分批喂入）和 on-policy 两种设置。https://arxiv.org/html/2510.17281v7
- 结论：评分不是纯规则，依赖 LLM 评审和 LLM 模拟用户。

### 2.5 已发表数值
- 骨干为 Qwen3-8B（另测了 Qwen3-32B 和 Mistral3.2-24B）。A-Mem、Mem0、MemoryOS 都不能稳定胜过 BM25 或 embedding RAG。在 SiLo 上，不带记忆的 Vanilla 胜过所有记忆系统。Mem0 在长上下文分区上无法在合理时间内跑完。https://arxiv.org/html/2510.17281v7
- 没有前沿 API 模型的数值，也没有人类基线。

### 2.6 任务流适用性
它的"在服务期从累积用户反馈中学习、只在测试集上评估"是 train-stream / test 分离的范式；按领域和格式分区，可以看成"族内泛化"。化学可以借用的只是这个分离原则。

### 2.7 成本
论文只报告每例的记忆时间和预测时间，没有 token 或美元数字。改用前沿 API 当骨干时还要同时付评审和模拟用户的费用，总额为 unknown。

### 2.8 陷阱
- LLM 评审与 LLM 用户都会带来噪声；
- 骨干是小开源模型；
- 多个上游数据集来自长对话 / 法律 / 写作，离化学很远。

### 2.9 结论：avoid（作为指标）
只引用它"反馈仅在训练分区生成"的防泄漏写法，以及"记忆系统不稳定胜过朴素 RAG"这一发现。

---

## 3. EvoMemBench

### 3.1 发表状态与版本
- NeurIPS 2026 Evaluations & Datasets Track，Poster，virtual /virtual/2026/poster/139805，`sourceurl` 为 NeurIPS.cc/2026/Evaluations_and_Datasets_Track。https://neurips.cc/virtual/2026/poster/139805
- arXiv 2605.18421 的评论只写 "Accepted by NeurIPS 2026"，没有注明分轨。当前 v3 为 2026-10-30。https://arxiv.org/abs/2605.18421

### 3.2 数据、代码与许可
- GitHub DSAIL-Memory/EvoMemBench 存在（约 20 stars），目录按 In-/Cross-Episode × Knowledge/Execution 组织。GitHub 没有识别出许可，LICENSE 文件返回 404。https://github.com/DSAIL-Memory/EvoMemBench ；https://github.com/DSAIL-Memory/EvoMemBench/blob/main/LICENSE
- README 列出了各子集的数据路径（MemoryAgentBench 来自 HF ai-hyz/MemoryAgentBench，BFCL 为改写版 JSON，xbench、WebWalkerQA 子集为 170 条，ALFWorld 需 `alfworld-download`），另有 HF 转换版 littlewyy/EvoMemBench。转换版的卡片我没有打开。https://raw.githubusercontent.com/DSAIL-Memory/EvoMemBench/main/README.md

### 3.3 规模与结构
两条轴：记忆范围（in-episode / cross-episode）和记忆内容（knowledge / execution），共 6 个数据集。https://arxiv.org/html/2605.18421v3
- InEp-Know：MemoryAgentBench 的 Accurate Retrieval 1,000 条 + Selective Forgetting 200 条，含长达 421K token 的上下文子集。
- InEp-Exec：BFCL-MultiTurn-LongContext，4×50 条。
- CrossEp-Know：取自 "CL-Bench" 的 120 个上下文、884 条，按 DeepSeek-V3.2 的分数三分位分 Easy / Medium / Hard。注意这里的 CL-Bench 是"上下文学习（context learning）"基准，与第 6 节的 Continual Learning Bench 不是同一个。
- CrossEp-Tool：BFCL-MultiTurn-Base，4×50 条。
- CrossEp-Web：xbench-DeepSearch 100 条 + WebWalkerQA 170 条。
- CrossEp-Emb：ALFWorld 6 类，共 200 条。

没有化学，没有化学元数据。

### 3.4 评分与协议
- 知识类任务报告答案准确率，执行类任务报告成功率，另报 progress score、平均步数，以及 token 用量（含记忆模块的全部 LLM 调用）。跨子集比较用平均名次。https://arxiv.org/html/2605.18421v3
- 跨回合设置下，记忆按顺序在同一上下文或环境组内累积，换组时重置。跨环境迁移的做法是：在源环境建好记忆后冻结，再在目标环境评估。https://arxiv.org/html/2605.18421v3
- 没有多种子或多顺序，也没有误差棒。NeurIPS checklist 里用"样本量大 + 平均名次"来代替统计显著性。https://arxiv.org/html/2605.18421v3

### 3.5 已发表数值
- 无记忆基线为 Gemini-3-Flash、GPT-5-mini、DeepSeek-V3.2。15 种记忆方法统一用 DeepSeek-V3.2 作骨干，包括 BM25、Qwen3-Emb-4B、GraphRAG、MemAgent、MemoBrain、Mem0、A-MEM、MemOS、MemoryOS、AWM、SkillWeaver、AgentKB、ACE、ReasoningBank、MemEvolve。https://arxiv.org/html/2605.18421v3
- CrossEp-Know Easy：无记忆 DeepSeek-V3.2 52.1，最好的记忆方法（Qwen3-Emb-4B）只有 50.0。Hard：无记忆 0.0，ACE 13.0，BM25 10.1。InEp-Know：Gemini-3-Flash 长上下文名次最好。https://arxiv.org/html/2605.18421v3

### 3.6 余量、成本与陷阱
- 余量：moderate。Hard 子集很低，但整体上长上下文基线已经很强。
- 成本：InEp-Know 含 197K–421K token 的上下文。粗略按 1,200 条 × 平均 200K 输入估算约 240M token，用 Opus 5.5 计约 $960 / 骨干。若同一上下文的多个问题可以共享缓存，费用会大幅降低。这是推算，论文没有给出总额。
- 陷阱：
  - 没有许可；
  - 没有顺序种子；
  - 与 Continual Learning Bench 同名缩写 "CL-Bench"，容易混淆；
  - 数据是改写过的 BFCL，改写借助了 GPT-5-mini，并经人工核验。

### 3.7 结论：avoid（作为指标）
引用它的二维分类法，以及"长上下文基线必须进对比表""冻结记忆做跨环境迁移"这两条惯例。

---

## 4. Frontier-Eng

### 4.1 发表状态与版本
- NeurIPS 2026 Evaluations & Datasets Track，Poster，virtual /virtual/2026/poster/139163，`sourceurl` 为 NeurIPS.cc/2026/Evaluations_and_Datasets_Track，OpenReview id hXNx575zFR。注意它不是主会。https://neurips.cc/virtual/2026/poster/139163 ；https://neurips.cc/static/virtual/data/neurips-2026-orals-posters.json
- arXiv 2604.12290 当前为 v2（2026-04-27），没有接收评论。https://arxiv.org/abs/2604.12290

### 4.2 数据、代码与许可
- GitHub Einsia/Frontier-Engineering 存在，约 120 stars，含 benchmarks/、frontier_eval/、leaderboard/ 等目录。仓库没有 LICENSE 文件（LICENSE、LICENSE.md、LICENSE.txt 均为 404），GitHub 也没有识别出许可。在没有明确许可的情况下，严格说不能再分发。https://github.com/Einsia/Frontier-Engineering ；https://raw.githubusercontent.com/Einsia/Frontier-Engineering/main/LICENSE
- 项目页 lab.einsia.ai/frontier-eng 有排行榜和新闻。v1 于 2026-04-15 发布；2026-06-30 新增 Medal Score 和 v1-lite（10 题）；2026-09-16 根据社区反馈"加强候选与评估器隔离、修正验证问题"，之前有无效解或被操纵的分数拿到过分数，已经重算。https://lab.einsia.ai/frontier-eng

### 4.3 规模、子任务、化学内容
- 47 个任务，分 5 大类。化学相关有两组：
  - 3 个 ReactionOpt 任务：snar_multiobjective（SnAr 产率与环境因子的 Pareto 优化，3 个种子，每种子 24 次实验，2D hypervolume）、mit_case1_mixed（MIT 动力学，混合连续与类别变量，最大化产率）、reizman_suzuki_pareto（Suzuki 偶联产率与 TON 的 Pareto 优化）。目标值来自 Summit 仿真器，打分脚本只读。https://arxiv.org/html/2604.12290v2
  - 电化学 / 电池任务：BatteryFastChargingProfile、BatteryFastChargingSPMe（SPMe 电化学-热模型）。https://arxiv.org/html/2604.12290v2
- 可用作记忆键的化学元数据只有任务级的反应类别（SnAr / Suzuki）和变量类型，没有条目级元数据。

### 4.4 评分
- 每个任务在固定预算内取最优可行分数，由冻结的领域验证器打分（物理、FEM 仿真器、Summit 等），"no judge model in the scoring loop"，不用 LLM 评审。跨任务比较用平均名次、performance profile、相对基线的胜率；排行榜另用 Medal Score（以 v1 快照中每题前三名为金 / 银 / 铜阈值，分别计 1.00 / 0.67 / 0.33）。https://arxiv.org/html/2604.12290v2 ；https://lab.einsia.ai/frontier-eng
- 评分是确定性的，但部分任务的评估器本身包含随机种子或多场景平均。

### 4.5 已发表数值
- 论文 v2 Table 2（openevolve，100 次迭代）的平均名次：gpt-5.4 为 3.54（重测后），claude-opus-4.6 为 3.63，glm-5 为 4.34，deepseek-v3.2 为 4.76。https://arxiv.org/html/2604.12290v2
- 排行榜（v1 于 2026-09-15 更新后，Medal Score）：Claude Opus 4.6 为 0.533，GPT-5.4 为 0.454，GLM-5 为 0.347，Gemini 3.1 Pro Preview 为 0.284。v1-lite 上 Claude Opus 4.6 为 0.501。https://lab.einsia.ai/frontier-eng
- 可见"谁最好"取决于指标和版本。论文还报告了改进频率 ∼1/t、改进幅度 ∼1/k 的双幂律，以及固定预算下"深度胜于宽度"。

### 4.6 任务流适用性
"self-evolving"在这里指单任务内部的迭代优化（propose–execute–evaluate），不是跨任务的流。3 个反应任务可以排成一个很小的跨任务序列（例如先 SnAr 再 Suzuki），但样本太少，无法统计。

### 4.7 成本（假设）
论文没有给 token 成本。假设每次迭代 20k 输入 + 4k 输出 token，47 题 × 100 迭代用 Opus 5.5 约 $750 / 模型 / 框架，还要加上仿真器计算；只跑 3 个反应任务约 $50。

### 4.8 陷阱
- 没有许可；
- 2026-09 修正过评估器隔离漏洞，旧分数不可比；
- 化学部分只有 3 题，且是仿真器而非实验；
- 属于 E&D 轨而非主会。

### 4.9 结论：case_study
3 个 Summit 反应优化任务可以作为"化学结构化经验在单任务迭代优化中是否有用"的小案例，不能当 headline。

---

## 5. AgentOdyssey

### 5.1 发表状态与版本
- NeurIPS 2026 主会（`sourceurl` 为 NeurIPS.cc/2026/Conference），Poster，virtual /virtual/2026/poster/148896，OpenReview id uNezciDNHb。https://neurips.cc/virtual/2026/poster/148896
- arXiv 2606.24893 的评论为 "Accepted to NeurIPS 2026"，当前 v3 为 2026-11-23。https://arxiv.org/abs/2606.24893

### 5.2 数据、代码与许可
GitHub agentodyssey/agentodyssey，Apache-2.0，约 58 stars，含 games/、agents/、eval.py、challenge_eval.py。https://github.com/agentodyssey/agentodyssey ；https://agentodyssey.github.io/

### 5.3 规模与结构
- 引擎由 LLM 程序合成，生成开放式长时程文字游戏（基于 Aider），带本体约束，可以无限生成。论文评测了 6 个生成的游戏，例如 Remnant 有 18 个区域、83 类物体、13 类 NPC、24 个主线阶段。https://arxiv.org/html/2606.24893v3
- 没有化学，没有化学元数据。

### 5.4 评分
- 主指标是游戏进度：主线奖励为主，支线、探索、合成、击败奖励合并为补充项，按局内最大值归一化。https://arxiv.org/html/2606.24893v3
- 诊断项：World Knowledge QA 和 Episodic Memory QA（模板生成的多选题；LLM 只用于世界动力学题和干扰项；人工抽查 30 题全部正确）、物体与动作探索比例、动作多样性熵，以及模型成本（总 token）。https://arxiv.org/html/2606.24893v3
- 新颖性和污染控制：游戏开始前先让预训练 LLM 做 World Knowledge QA，准确率超过阈值的游戏会被剔除。https://arxiv.org/html/2606.24893v3

### 5.5 已发表数值
- Remnant 上人类的主线 Q = 9。最好的 Long Context + GPT-5 为 Q = 3（24 个阶段），World Knowledge QA 从 0.365 升到 0.713。RAG 类（Reflection、Summarization、STM、Raptor、Mem0、Voyager）的 Q 为 0–2。https://arxiv.org/html/2606.24893v3
- 附录 Figure A1 显示最好的 LLM 是 Claude-Opus-4.6，仍低于人类（具体数值未摘录）。
- 同一游戏重复跑 3 次（Table A5），GPT-5 RAG 基线每次都完成 1 个主线阶段。https://arxiv.org/html/2606.24893v3

### 5.6 成本
- Long Context + GPT-5 平均每步约 51,857 token，500 步约 26M token，按 Opus 5.5 输入价约 $104 / 局。RAG 基线每步约 2,051 token，每局约 1M token，约 $4。https://arxiv.org/html/2606.24893v3
- 论文强调长上下文代理的成本随步数二次增长，固定预算下有效时程会变短，这是"按预算报告"的一个依据。

### 5.7 结论：avoid（作为指标）
文字游戏与化学无关。值得借用两点：开局前用预训练模型测试新颖性并剔除已知内容；按步报告 token，并讨论二次增长。

---

## 6. 其余协议论文（简要核查）

### 6.1 CL-Bench（Continual Learning Bench，arXiv 2606.05661）
- 状态：NeurIPS 2026 E&D 轨，Poster（virtual 139270，`sourceurl` 为 E&D Track）。arXiv 只有 v1（2026-06-04）。https://neurips.cc/virtual/2026/poster/139270 ；https://arxiv.org/abs/2606.05661
- 内容：6 个专家验证的领域（SWE、信号处理、疾病暴发预测、数据库查询、策略博弈、需求预测），每个任务是一条由几十个实例组成的序列，实例之间共享可学习的潜结构。设计准则明确排除"把现有基准实例串起来"的做法。疾病暴发 / 队列生存任务属生物医学，按范围排除。https://arxiv.org/html/2606.05661v1
- 关键惯例：
  - gain：g_t = r_t^sf − r_t^sl，即同一系统在同一实例上有状态与无状态的差。归一化增益 ĝ = (r̄^sf − r̄^sl)/(r_max − r̄^sl)，分母是系统自身的学习余量。https://arxiv.org/html/2606.05661v1
  - 每个系统每个任务跑 5 次 rollout，"in potentially different instance orders"，并给出 95% CI。https://arxiv.org/html/2606.05661v1
  - 报告每次 rollout 的美元成本和 Pareto 图；以变体边界把增益分解为 stability 与 plasticity。https://arxiv.org/html/2606.05661v1
- 数值：ICL + Claude Sonnet 4.6 的归一化 reward 为 22.3±4.1%，gain 为 25.4±3.6%，$30.4 / rollout；ICL + GPT-5.4 为 20.1±9.1%，$18.4；ICL + Gemini Flash 的 gain 为 16.4%，$7.6。朴素 ICL 胜过专门的记忆系统。https://arxiv.org/html/2606.05661v1
- 代码与数据：正文提到公开排行榜，但我没有找到仓库链接，代码与数据许可未能核实。
- 结论：avoid（非化学），但它的 gain 定义应当成为 ChemHarness 的主指标形式。

### 6.2 AgentStream（arXiv 2608.00155）
- 状态：预印本，v2 为 2026-09-27。此前调研称其为 ICLR 2027 投稿（OpenReview GGUmZybpbd），因人机验证未能核实。代码在 GitHub Jasper-Yan/AgentStream，Apache-2.0。https://arxiv.org/abs/2608.00155 ；https://github.com/Jasper-Yan/AgentStream
- 惯例：
  - 三种流场景。Isolated：每个基准各自独立的演化状态。Sequential：按固定顺序 AppWorld→BFCL→BrowseComp+→HLE→SWE→Tau2，状态跨基准保留。Interleaved：所有基准的任务混合打乱。https://arxiv.org/html/2608.00155v2
  - 3 个随机种子只打乱任务顺序，任务集合固定，基准内部的暴露顺序保持不变；每个基准抽 50 题；评审和用户模拟统一用 GPT-5.4。https://arxiv.org/html/2608.00155v2
  - 按 LiteLLM 价目报告每题成本和相对开销，例如 A-Mem 是基线成本的 577%。https://arxiv.org/html/2608.00155v2
- 数值：骨干为 GPT-5.4、Gemini 3.1 Pro、Claude Opus 4.7。GPT-5.4 上只有 A-Mem 为正（+3.2%）；Gemini 3.1 Pro 上 ACE 和 AutoSkill 超过 +3%。没有方法在所有模型上占优。https://arxiv.org/html/2608.00155v2
- 化学只通过 HLE 间接涉及。
- 结论：avoid（作为指标）；它的三场景设计应当照搬。

### 6.3 PATH-Bench（arXiv 2608.01149）
- 状态：预印本，v2 为 2026-11-21。代码与数据在 GitHub Xidong-Yang/Pathbench，Apache-2.0。https://arxiv.org/abs/2608.01149 ；https://github.com/Xidong-Yang/Pathbench
- 惯例：
  - 预研究发现，在 LifelongAgentBench 上，同一任务集换一条路径就能改变智能体的 AP / FWT / BWT / FGT 排名。这是"顺序必须当作随机因素"的直接证据。https://arxiv.org/html/2608.01149v2
  - 用多模型一次 ICL 增益矩阵估计任务间的有向关系（每个元素取 5 个种子的均值），并构造有益历史与干扰历史。https://arxiv.org/html/2608.01149v2
  - 指标由反复出现的探针算出。FWT = 均值(p_i − p_cold)；BWT = 均值 max(0, p_i − p_warm)；FGT = 均值 max(0, p_warm − p_i)。探针本身不更新学习状态。https://arxiv.org/html/2608.01149v2
- 注意：这里的 BWT / FGT 定义和 GEM 不同（见 6.13）。论文中必须写明采用哪一种。
- 结论：avoid（作为指标）；探针式测量 BWT / 遗忘的做法可以照搬。

### 6.4 Evo-Memory（arXiv 2511.20857）
- 状态：预印本，v2 为 2026-05-18，不在 ICLR 2026、ICML 2026、NeurIPS 2026 的接收列表中。https://arxiv.org/abs/2511.20857
- 代码：正文说 "will be released ... upon acceptance"，arXiv 上没有代码链接。代码目前没有公开。https://arxiv.org/html/2511.20857v2
- 惯例：
  - 每个数据集内部用统一的单一顺序，另做 Easy→Hard 和 Hard→Easy 两种顺序对比。
  - 指标为准确率、成功率、步数效率、"sequence robustness"。
  - 各方法用固定 API 预算；总 API 花费在数万美元量级。
  - 检索器为 BGE-base，top-k=4。https://arxiv.org/html/2511.20857v2
- 化学只通过 GPQA-Diamond 涉及。此前调研引用的 GPQA 数值本次没有复核。
- 结论：avoid；ExpRAG 可以作为必须对比的检索经验基线。

### 6.5 LifelongAgentBench（arXiv 2505.11942）
- 状态：预印本，v3 为 2025-05-30。不在 NeurIPS 2025、ICLR 2026、ICML 2026、NeurIPS 2026 的接收列表中。此前调研称其为"Submitted to ICLR 2026"，未能核实。项目页可以打开。https://arxiv.org/abs/2505.11942 ；https://caixd-220529.github.io/LifelongAgentBench/
- 内容：Database、OS、KG 三个环境，任务相互依赖，标签自动验证。结论是经验回放受上下文长度限制，group self-consistency 有帮助。https://arxiv.org/abs/2505.11942
- 结论：avoid。

### 6.6 MemoryAgentBench（arXiv 2507.05257）
- 状态：ICLR 2026 Poster（virtual 10010781）。arXiv 当前 v4 为 2026-06-28。数据在 HF ai-hyz/MemoryAgentBench，MIT。https://iclr.cc/virtual/2026/poster/10010781 ；https://arxiv.org/abs/2507.05257 ；https://huggingface.co/datasets/ai-hyz/MemoryAgentBench
- 它测的是单会话内增量信息的记忆（准确检索、测试时学习、长程理解、选择性遗忘），不是跨任务流。
- 结论：avoid。

### 6.7 Continual-ARC（arXiv 2611.14505）
- 状态：预印本，v3 为 2026-11-15。代码和运行记录在 GitHub unifyai/continual-arc，Apache-2.0。https://arxiv.org/abs/2611.14505 ；https://github.com/unifyai/continual-arc
- 惯例：
  - 任务在休眠间隔后以新实例重新出现；按所耗反馈预算的份额计分。
  - 流结束后冻结学习者，分别测"见过任务的新实例"（记忆）和"未见任务"（泛化），每项 100 个实例。
  - 设有提示下限（prompting floor）和"缓存示例"下限（demo-cache floor）；多数基于 harness 的方法学得比"只缓存示例"的下限还少。https://arxiv.org/html/2611.14505v3
- 结论：avoid（ARC 非化学），但 freeze-then-test 加缓存下限这两条应当照搬。

### 6.8 Agent Plasticity（arXiv 2610.08902）
- 状态：预印本，v1 为 2026-10-06。https://arxiv.org/abs/2610.08902
- 惯例：在每个检查点同时测训练交互、留出 ID 和留出 OOD 的表现，并累计学习成本。plasticity 定义为"到饱和点为止的留出 ID 增益 / 单位学习成本"。环境是国际象棋、围棋、Hex。https://arxiv.org/html/2610.08902v1
- 结论：avoid；"增益 / 学习成本"值得作为成本归一化指标。

### 6.9 SEAGym（arXiv 2606.17546）
- 状态：预印本，v1 为 2026-06-16。此前调研称其为 ACL ARR 投稿，未能核实。https://arxiv.org/abs/2606.17546
- 惯例：训练批、冻结的更新验证集、留出 ID / OOD 迁移视图、replay 诊断，并保存快照与指标记录。在 Terminal-Bench 2.0 和 HLE 上比较 ACE、TF-GRPO、AHE。频繁更新不一定提升留出表现，中间快照可能在后期崩坏。https://arxiv.org/html/2606.17546v1
- 结论：avoid；保存快照、在冻结验证集上判定是否接受更新，这两条可以照搬。

### 6.10 EvoAgentBench（arXiv 2607.05202）
- 状态：预印本，v1 为 2026-07-06。HF EverMind-AI/EvoAgentBench，Apache-2.0，少于 1K 条。https://arxiv.org/abs/2607.05202 ；https://huggingface.co/datasets/EverMind-AI/EvoAgentBench
- 惯例：528 / 267 的训练 / 测试划分，每道测试题都有经过验证的训练侧 "Ability" 支撑（Ability Graph）。https://arxiv.org/abs/2607.05202
- 结论：avoid；"每道测试题都能追溯到训练侧的可迁移能力"可以对应到化学里的"测试族与训练族共享反应机理但不共享模板"。

### 6.11 RecurSciBench（arXiv 2611.32508）
- 状态：预印本，v1 为 2026-11-24（发布仅一天）。https://arxiv.org/abs/2611.32508
- 内容：RecurSciPipe 用 GLM-5.3 从原始数据自动构建 58 个任务族，每族含分析任务 A 和建模任务 F，覆盖 Physics、Chemistry、Earth/space、Life sciences。G-evolve 有 38 族，其中化学 9 族；G-test 有 20 个建模任务，其中化学 5 个。Life sciences 按范围排除。https://arxiv.org/html/2611.32508v1
- 惯例：
  - 演化好的状态 A* 只用演化任务的信息选出，然后冻结；在测试任务上分别评估 A0 和 A* 的独立副本，不跨测试题携带经验。
  - 迁移分三类：同类型、跨类型、跨领域。
  - 每题最多 3 次有效运行；Δ* 为任务级百分比变化的均值；报告每道测试题的 token。https://arxiv.org/html/2611.32508v1
- 数值：4 个 RSI 系统（EvoScientist、SIA-H、InternAgent-1.5、HyperAgents，骨干 GLM-5.3-Flash）共 24 个演化状态，Δ* 介于 −3.34% 与 +2.62% 之间，一半为负；每个演化状态至少在 8 / 20 道测试题上退步。https://arxiv.org/html/2611.32508v1
- 数据：正文说"在 scihorizon.cn 平台发布"，但该页面由 JS 渲染，我无法确认完整数据可以下载。https://www.scihorizon.cn/SelfEvolution
- 结论：case_study / 并行工作。它是本家族中唯一含化学的跨任务迁移协议，但化学测试题只有 5 道，且数据是否公开不明；必须在相关工作中引用并说明差异。

### 6.12 SkillsBench（arXiv 2602.12670）
- 状态：NeurIPS 2026 E&D 轨，Poster（virtual 139353）。GitHub benchflow-ai/skillsbench，Apache-2.0。https://neurips.cc/virtual/2026/poster/139353 ；https://github.com/benchflow-ai/skillsbench
- 惯例：87 个任务配确定性验证器。在 18 种模型-harness 配置下，比较"无 Skills"和"策展 Skills"的配对评测：平均通过率从 33.9% 升到 50.5%。它不是流式评测。https://arxiv.org/abs/2602.12670
- 结论：avoid；"配对评测"和"人工策展技能作为上界"可以作为对照条件。

### 6.13 GEM（Lopez-Paz & Ranzato, "Gradient Episodic Memory for Continual Learning"，arXiv 1706.08840）
- 状态：NIPS 2017。https://arxiv.org/abs/1706.08840
- 惯例源头：R_{i,j} 是学完任务 i 后在任务 j 上的测试准确率，b̄ 是随机初始化时的准确率。https://ar5iv.labs.arxiv.org/html/1706.08840
  - ACC = (1/T)Σ_i R_{T,i}
  - BWT = (1/(T−1))Σ_{i<T}(R_{T,i} − R_{i,i})
  - FWT = (1/(T−1))Σ_{i≥2}(R_{i−1,i} − b̄_i)
- 迁到冻结 LLM 的场景时，b̄ 自然对应"同一骨干无状态"的得分，与 CL-Bench 的 stateless 基线一致。

### 6.14 仅确认状态的相关条目
- EvoTest（J-TTL）：ICLR 2026 Poster。https://iclr.cc/virtual/2026/poster/10010217
- Position: Preregister Experiments with AI Agents：ICML 2026 Position 轨，Spotlight。https://icml.cc/virtual/2026/poster/67108
- Towards Direct Evaluation of Harness Optimizers via Priority Ranking：NeurIPS 2026 主会 Poster。https://neurips.cc/virtual/2026/poster/151969
- MedEvoEval：NeurIPS 2026 E&D 轨，医学，范围外。https://neurips.cc/virtual/2026/poster/139548

这四项的正文都没有复核。

---

## 7. 协议惯例汇总（谁定的，ChemHarness 怎么用）

| 惯例 | 出处（已核实） | 化学任务流中的落地 |
|---|---|---|
| 把 i.i.d. 数据集序列化：固定种子打乱 + 发布序列 + 多种子稳健性 | StreamBench（5 个种子，均值 ± 标准误） | 发布每个顺序种子对应的条目 id 序列 |
| 只打乱任务顺序、任务集合固定的顺序种子 | AgentStream（3 个种子）；CL-Bench（5 次 rollout，95% CI） | 顺序种子 ≥3，并与采样种子分开报告 |
| 路径（顺序）会改变方法排名 | PATH-Bench（LifelongAgentBench 预研究） | 把顺序当作随机效应，报告跨顺序的名次稳定性 |
| Isolated / Sequential / Interleaved 三场景 | AgentStream | Isolated = 单个化学族内；Sequential = 按反应类别或方法分块排列；Interleaved = 全部混合打乱 |
| 课程方向（易→难 / 难→易）、按来源分块制造分布移位 | Evo-Memory；StreamBench（BIRD 按数据库分块） | 按反应类别或元素分块的移位流 |
| 有状态减无状态的配对增益，并按余量归一化 | CL-Bench | 主指标：同一骨干、同一条目，stateful − stateless。无状态结果与顺序无关，各顺序可以共用，能省成本 |
| ACC / BWT / FWT 矩阵定义 | GEM（NIPS 2017） | 以族为"任务"；b̄ 取无状态得分 |
| 探针式 FWT / BWT / FGT，有益与干扰历史 | PATH-Bench | 在后续族学完后重新探测早期族；构造"错误经验"干扰历史 |
| 冻结后测试：见过任务的新实例对比未见任务 | Continual-ARC；RecurSciBench；SEAGym；EvoMemBench（冻结记忆跨环境） | 训练流结束后冻结记忆，分别测同族新题和留出族 |
| 反馈只在训练分区生成 | MemoryBench | 记忆写入只用训练流的验证器反馈；测试流只读 |
| 下限基线：无状态、全历史长上下文 ICL、BM25 / embedding RAG、缓存示例 | CL-Bench；EvoMemBench；AgentOdyssey；MemoryBench；Continual-ARC | 对比表至少含：无记忆、全历史 ICL、轨迹 RAG（ExpRAG / Self-StreamICL）、"缓存答案"下限、ACE / ReasoningBank 等通用记忆 |
| 成本：每方法 × 数据集的 token 表、每 rollout 美元、相对开销、Pareto、增益 / 学习成本 | StreamBench；CL-Bench；AgentStream；Agent Plasticity；EvoMemBench；AgentOdyssey | 学习阶段与测试阶段分别报告 token 和美元，并画 accuracy-cost Pareto |
| 新颖性 / 污染过滤 | AgentOdyssey（开局前用预训练模型测 QA，超阈值则剔除） | 先用无状态骨干跑一遍；对"无状态已几乎全对"的条目做剔除或分层，并检查答案能否网搜到 |
| 预注册 | ICML 2026 Position（Spotlight） | 匿名预注册任务流、顺序、种子和停止规则 |

---

## 8. 家族结论

- 本家族没有可以当 headline 的条目。所有通用流基准都不含化学；含化学的只有 Frontier-Eng 的 3 个 Summit 反应任务（无许可、E&D 轨）和 RecurSciBench 的 5 道化学测试题（预印本，数据是否公开不明）。
- 正确用法：headline 仍然放在其他家族中已接收的、可确定性评分的化学基准上，本家族只提供协议。具体建议如下。
  1. 主指标采用 CL-Bench 式配对增益（同骨干、同条目的有状态 − 无状态，按余量归一化）。
  2. 同时报告 GEM 形式的 FWT（留出族，b̄ = 无状态得分）和 PATH-Bench 式探针 BWT / 遗忘。
  3. 流设计照搬 AgentStream 的三场景，其中 Sequential 按化学族分块。
  4. 3 个骨干 × ≥3 个顺序种子，种子只打乱顺序（StreamBench / AgentStream / CL-Bench 的惯例），并给出 95% CI。
  5. 训练流结束后冻结记忆，再测留出化学族（Continual-ARC / RecurSciBench / SEAGym）。
  6. 下限基线必须包括全历史长上下文 ICL 和"缓存答案"下限（EvoMemBench、CL-Bench、Continual-ARC 都显示它们很强）。
  7. 成本按学习阶段和测试阶段分别给出 token 与美元，并画 Pareto。
- 成本示意（假设）：2,000 条化学题 × 3 个骨干 × 3 个顺序 × 约 6 种方法，有状态共约 108k 次条目运行；无状态结果与顺序无关，只需 3 × 2,000 次。若每题约 10k 输入 + 2k 输出 token、按 Opus 5.5 计约 $0.08，总计约 $9k；改用 Sonnet 5.5 级价格约减半。
- 可选：在 StreamBench 的 Spider 或 BIRD 上用一个骨干做小规模 sanity run，证明化学结构化方法不会损害通用流表现。Frontier-Eng 的 3 个反应任务可以作为单任务迭代优化的 case study。

---

## 9. 与此前调研不符之处

1. Frontier-Eng 的分轨和 OpenReview id 记错了。bench_agentic.md 写作"NeurIPS 2026 poster, T3"并给出 openreview id 8rftBulCsh；icml_bar.md 也把它与主会论文并列为"NeurIPS 2026"。官方 virtual 数据显示它属于 NeurIPS 2026 Evaluations & Datasets Track，id 为 hXNx575zFR（new_2026_accepted.md 是对的）。harness_engineering.md 仍把它记为"P, Apr 2026"预印本，已经过时。https://neurips.cc/virtual/2026/poster/139163
2. memory_experience.md 把 MemoryBench 记为"P Oct 2025"。实际是 ICML 2026 主会 Spotlight。https://icml.cc/virtual/2026/poster/64918
3. bench_agentic.md 把 Evo-Memory 的 Access 记为"Public"，并称"Code public"类可得。论文 v2 写明代码"will be released ... upon acceptance"，arXiv 上没有代码链接。https://arxiv.org/html/2511.20857v2
4. bench_agentic.md 把 StreamBench 的成本记为"Cheap"。若用当前带思考的前沿模型，单方法、单骨干、单顺序约 $100–650，乘上方法、骨干、种子之后并不便宜；而且它的 DDXPlus 子集是医学，需排除，调研没有指出这一点。https://arxiv.org/html/2406.08747v2
5. 关于 Frontier-Eng "GPT-5.4 最稳健"的说法：这只是论文 v2 平均名次的结论。2026-09-15 更新后的官方排行榜（Medal Score）是 Claude Opus 4.6（0.533）领先 GPT-5.4（0.454），而且此前存在评估器隔离漏洞并已重算。调研没有提到版本与指标的依赖。https://lab.einsia.ai/frontier-eng
6. 调研把"CL-Bench"与 EvoMemBench 并列为协议来源，但 EvoMemBench 内部使用的"CL-Bench"是上下文学习（context learning）基准，与 Continual Learning Bench（2606.05661）同名不同物，调研没有区分。https://arxiv.org/html/2605.18421v3
7. bench_agentic.md 给 EvoMemBench 的成本标的是"Moderate"。其 InEp-Know 子集含 197K–421K token 的上下文，用前沿 API 跑一遍可能接近千美元 / 骨干。另外仓库没有许可，调研未提。https://github.com/DSAIL-Memory/EvoMemBench
8. 调研说 CL-Bench 的"Access: Per paper"、"Cost Moderate-high"。论文实际给出了每 rollout $7.6–$30.4 的成本，以及 5 次不同顺序的 rollout 惯例；调研没有记录这条最直接可用的"顺序种子 + 成本"惯例。https://arxiv.org/html/2606.05661v1

---

## 10. 未能核实

1. OpenReview 上的投稿状态（人机验证，未绕过）：AgentStream 的"ICLR 2027 投稿 GGUmZybpbd"、LifelongAgentBench 的"Submitted to ICLR 2026"、SEAGym 的"ACL ARR 投稿"、Frontier-Eng 的旧 id 8rftBulCsh 指向什么。
2. RecurSciBench 的数据是否可以完整下载：scihorizon.cn 平台由 JS 渲染，无法读取。
3. CL-Bench（Continual Learning Bench）的代码与数据仓库及许可：正文提到公开排行榜，但我没有找到链接。
4. EvoMemBench 的 HF 转换版 littlewyy/EvoMemBench 的卡片与许可（未打开）；StreamBench HF 数据卡上没有许可字段，只能依赖论文 Table 14。
5. Frontier-Eng 的 token 成本（论文中没有找到）、AgentStream 每题成本表（Tables 7–8）的具体数值、AgentOdyssey Figure A1 中 Claude-Opus-4.6 的具体分数。
6. MemoryBench 中 IdeaBench 等上游数据集的学科构成与许可。
7. Evo-Memory 的 GPQA 数值（调研引用的 0.42 / 0.48 等）没有复核；其 Easy→Hard 表的具体数值只看了正文摘要。
8. Agent Plasticity、SEAGym 的代码是否公开（未检索）。
9. EvoTest / J-TTL、MedEvoEval、Priority Ranking、Preregister 四项只确认了接收状态，没有读正文。
10. 文中 Claude 价格来自 2026-11-03 缓存的 Anthropic 价目表，今天没有在官网复核；其他厂商的价格未核实。
