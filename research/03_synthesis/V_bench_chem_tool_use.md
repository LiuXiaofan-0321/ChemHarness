# V_bench_chem_tool_use：化学工具调用 agent 基准家族一手核查

核查日期：2026-11-25。核查对象：ChemToolBench（CheMatAgent）、ChemCost、ChemDiffAgent 的 6 任务基准（NeurIPS 2026）、ChemToolAgent 的评测组合、ChemCrow 式任务集。
方法：逐一打开 arXiv abs 与 HTML 全文、NeurIPS 2026 virtual 页面（论文总表和 Evaluations & Datasets 列表）、OpenReview api2 的 search 接口（能拿到论文条目、评审和作者回复全文）、GitHub 仓库页面（README、文件树、LICENSE、提交历史、评测与工具源码）、Hugging Face 数据集卡、API 元数据和 dataset-viewer（size / statistics / filter / 预览行），以及 ACL Anthology 2025–2026 各会议的完整论文列表。数据只看了预览行和前几 KB，没有下载任何数据包，也没有运行任何仓库代码。OpenReview 的 `notes?id=` 和 DBLP 今天都弹出人机验证，我没有绕过。
保存的页面和脚本：`/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/bench_chem_tool_use/pages/`、`.../bench_chem_tool_use/scripts/`

说明：触发本次任务的用户原话是"不是我们的"。本报告据此把文中所有论文和基准（包括 ChemDiffAgent，以及作为对照提到的 ICLR 2027 同名"ChemHarness"投稿）都当作外部工作，不当作本项目自己的成果。

范围说明：本家族多数基准都混有生物、药物或危险品子集，各节分别列出，后续一律排除。具体是：ChemToolBench 工具池里的 ChemCrow ControlChemCheck / PatentCheck 和 CACTUS 的成药性工具；ChemDiffAgent 基准里的 HIV / BBBP / ClinTox / SIDER / druglikeness、safety_assessment 和 QED 分子优化；SMolInstruct 的 BBBP / ClinTox / HIV / SIDER；ChemCrow 的药物合成、作用机制和安全管控用例。

---

## 1. ChemToolBench（出自 CheMatAgent）

### 1.1 发表状态与版本
- arXiv 2506.07551 有两个版本：v1（2025-06-09）和 v2（2025-06-12）。当前是 v2，评论栏只写 "15 pages, 6 figures"，没有任何接收信息。https://arxiv.org/abs/2506.07551
- OpenReview 有一条 "ACL ARR 2025 May Submission"，标题是旧名 "ChemAgent: Enhancing LLMs ..."，venueid 是 `aclweb.org/ACL/ARR/2025/May/Submission`，没有接收记录。另有一条 DBLP 镜像，venue 写 "CoRR 2025"。https://openreview.net/forum?id=h3jeLdzzEf ；https://openreview.net/forum?id=ApFs3cuSfF （均通过 https://api2.openreview.net/notes/search?term=ChemToolBench 读取）
- 我在 ACL 2025（4,548 篇）、EMNLP 2025、NAACL 2025、AACL/IJCNLP 2025、EACL 2026、ACL 2026（6,421 篇）和 EMNLP 2026（7,070 篇）的完整列表里都没有找到 CheMatAgent 或 ChemToolBench。https://aclanthology.org/events/acl-2025/ ；https://aclanthology.org/events/emnlp-2025/ ；https://aclanthology.org/events/acl-2026/ ；https://aclanthology.org/events/emnlp-2026/
- 本会话其他核查已保存的 ICLR 2025/2026、ICML 2024/2025/2026、NeurIPS 2025/2026 官方 orals-posters 数据里也没有它。
- 结论：这是预印本，不是 NeurIPS / ICML / ICLR 论文。后续工作 2608.30952 称它为 "a previously published system"，但没给出 venue。https://arxiv.org/abs/2608.30952

### 1.2 数据、代码与许可
- GitHub `AI4Chem/ChemistryAgent` 公开，共 7 次提交，时间在 2025-05-07 到 2025-06-11 之间，之后没有更新。https://github.com/AI4Chem/ChemistryAgent/commits/main/
- 仓库根目录没有 LICENSE 文件，README 只有几行，没有评测说明。https://github.com/AI4Chem/ChemistryAgent ；https://raw.githubusercontent.com/AI4Chem/ChemistryAgent/main/README.md
- HF 数据集 `RadiCat/ChemToolBench` 标为 apache-2.0、不设门槛，最后修改于 2025-07-04。文件包括 Chemistry/{single,multiple}_{train,dev,test}.jsonl，以及 Materials/{single_train,single_dev,single_test,multiple_notest,multiple_test}.jsonl。https://huggingface.co/datasets/RadiCat/ChemToolBench ；https://huggingface.co/api/datasets/RadiCat/ChemToolBench
- HF dataset-viewer 生成失败，原因是 `calling_chain[].return` 字段类型不一致（ArrowInvalid），所以 `load_dataset` 不能直接加载。https://datasets-server.huggingface.co/rows?dataset=RadiCat/ChemToolBench&config=default&split=test
- 评测代码在 `agent/eval/`（singletool.py、multitool.py、response_generation.py）。它依赖仓库内 137 个工具的执行环境。https://github.com/AI4Chem/ChemistryAgent/tree/main/agent/eval
- 工具环境有两个隐患。第一，化学子集用到的 55 个工具里有 10 个在调用时访问在线服务，因此部分金标准返回值已经"过期"，后续工作在训练集 1,623 条中剔除了 57 条、开发集 200 条中剔除了 4 条。https://arxiv.org/html/2608.30952v1 （App. A、B）。第二，原文说部分工具参数涉及 api-key / password。https://arxiv.org/html/2506.07551v2 （§2.2.1）

### 1.3 规模、子任务、划分、元数据
- Comprehensive Chemistry 有两部分。单工具 10,441 条，按 8,353/1,044/1,044 划分 train/dev/test。多工具 2,003 条，按 1,623/200/200 划分。https://arxiv.org/html/2506.07551v2 （§2.2.4）
- Materials Science 也有两部分。单工具 15,742 条，按 14,102/820/820 划分。多工具 1,623 条，按 1,187/436 划分 train/test。
- 数据生成方式：先由 LLM 为工具编造调用和用户问句，再执行工具并人工抽检。多工具链的生成分三步：LLM 选候选工具、生成调用链、生成问句。https://arxiv.org/html/2506.07551v2 （§2.2）
- 预览行字段只有 `id`、`query`、`calling_chain`（tool / params / return）。没有反应类别、官能团、元素之类的化学元数据，唯一能当键用的是工具名，形如 `chem_lib/balance_the_reaction`、`cactus/CalculateMolWt`、`chemistrytools/convert_compound_CID_to_SMILES`。https://raw.githubusercontent.com/AI4Chem/ChemistryAgent/main/dataset/Chemistry/multiple_test.jsonl （前 4 KB）
- 模板重复很严重。single_test 开头连续多条都是"计算某 SMILES 的分子量"（`cactus/CalculateMolWt`）。ChemDiffAgent 从中抽题时也是每个工具恰好 20 条。https://raw.githubusercontent.com/AI4Chem/ChemistryAgent/main/dataset/Chemistry/single_test.jsonl （前 4 KB）
- 存在应排除的子集：工具池含 ChemCrow 的 ControlChemCheck、PatentCheck（安全/管制品检查）和 CACTUS 的 druglikeness 一类工具。ChemDiffAgent 的统计里，这些工具在 ChemToolBench 派生题中各出现 20 次。https://datasets-server.huggingface.co/filter?dataset=Serendipity001/ChemDiffAgent&config=single_test&split=test

### 1.4 评分
- 过程指标是 Tool / Param / Return 的 P/R/F1，在代码里用工具名、参数逐值精确匹配，返回值保留 4 位小数后比较，属于确定性规则。https://raw.githubusercontent.com/AI4Chem/ChemistryAgent/main/agent/eval/multitool.py
- Return F1 需要真正执行工具，而在线工具会漂移（见 1.2）。
- 答案指标 Pass Rate 由 GPT-4o 判断答案是否与参考答案一致，是 LLM 裁判。https://arxiv.org/html/2506.07551v2 （§3.2）
- 代码中 `ResponseEvaluation.score` 让模型输出 Yes/No 再计数。https://raw.githubusercontent.com/AI4Chem/ChemistryAgent/main/agent/eval/response_generation.py
- 后续工作 2608.30952 改用 GPT-4o-mini、temperature 0、原作者提示词来算 Pass Rate，因此不同论文之间的 Pass Rate 不完全可比。https://arxiv.org/html/2608.30952v1 （App. D）

### 1.5 已发表数值
- 多工具 Comprehensive Chemistry 测试集（200 条，Table 2）上的 2024 年 API 模型：GPT-4o-mini 的 Tool F1 为 80.98、Pass Rate 为 58.00；Claude-3.5-Sonnet 分别为 84.50 和 57.00。https://arxiv.org/html/2506.07551v2
- 同一张表里，作者自己的 HE-MCTS 系统最好：Llama-3.1-8B-M2 的 Pass Rate 为 72.30，Llama-3.1-8B-M3 的 Tool F1 为 92.47。
- 2608.30952（预印本，2026-08-31）在同一 200 题上，用 Qwen-2.5-7B 单策略 SFT+GRPO 得到 Pass Rate 68.50；Tool F1 比 CheMatAgent 最强配置高 5.5。https://arxiv.org/abs/2608.30952
- 没有 2025–2026 年前沿模型（GPT-5.x、Claude 4.x、Gemini 3.x）的直接结果，也没有人类基线，也没有记忆或检索类 agent 的结果。

### 1.6 余量、饱和与污染
- 按 Tool F1 看，微调后的 8B 模型已经达到 92–93，工具选择指标接近饱和。Pass Rate 的余量更大（最好约 72），但这个指标靠 GPT-4o 裁判。
- 污染风险：train/dev/test 都在 GitHub 和 HF 公开，三者同模板生成，问句也由 LLM 编写。

### 1.7 任务流适用性
- 可以按工具库（chem_lib / chemistrytools / cactus / chemcrow / pymatgen）或按工具留出家族。
- 泄漏风险：同模板只是换分子，记忆几乎可以原样照抄调用模式，收益难以归因于"化学结构"。

### 1.8 单次全量成本（粗估）
- 假设：化学测试集 1,244 条（单工具 1,044 + 多工具 200），每条平均约 3 轮，每轮约 3k 输入 token（含检索到的候选工具文档），合计约 10k 输入、0.5k 输出。全量约 12M 输入、0.6M 输出 token。
- 按 $3/$15 每百万 token（Sonnet 级公开价，本次未重新核实）约 $45，按 $1.25/$10（GPT-5 级）约 $20，另加 GPT-4o 裁判几美元。

### 1.9 陷阱
- 非顶会、无 LICENSE 文件（HF 卡写 Apache-2.0）、HF viewer 无法加载、在线工具导致金标准过期、Pass Rate 依赖 LLM 裁判、合成模板题、前沿模型基线停留在 2024 年。
- ChemDiffAgent 的测试集直接复用了其中的题目（见 3.3），两套基准不能当作独立证据。

### 1.10 结论：sanity_only
可以用来检查"工具选择记忆"是否起作用，但它不是顶会基准、模板化严重、没有化学元数据，扛不起主表。

---

## 2. ChemCost（"Can Agents Price a Reaction?"）

### 2.1 发表状态与版本
- 已接收：NeurIPS 2026 Evaluations and Datasets Track，poster。OpenReview venue 字符串为 "NeurIPS 2026 Evaluations and Datasets Track poster"，venueid 为 `NeurIPS.cc/2026/Evaluations_and_Datasets_Track`，投稿号 2983。https://openreview.net/forum?id=NWSXuQfoCL （经 https://api2.openreview.net/notes/search?term=ChemCost）
- NeurIPS virtual 页面为 poster 139478（12 月 10 日 Sydney 场），页面链接项目页 chemcost.org。该 poster 在 E&D 列表中，也在 2026 论文总表中。https://neurips.cc/virtual/2026/poster/139478 ；https://neurips.cc/virtual/2026/loc/sydney/events/evaluations-datasets-2026 ；https://neurips.cc/virtual/2026/papers.html
- arXiv 2605.07251 的 v1 是 2026-05-08，v2 是 2026-10-09，当前为 v2。v1 和 v2 的 Table 1 逐字相同。https://arxiv.org/abs/2605.07251 ；https://arxiv.org/html/2605.07251v1 ；https://arxiv.org/html/2605.07251v2
- 评审分数为 4（置信度 2）、4（置信度 4）、5（置信度 3）。https://api2.openreview.net/notes/search?term=ChemCost

### 2.2 数据、代码与许可
- GitHub `HeinzVonHank/ChemCost` 只有 3 次提交：2026-10-22 开源，2026-11-20 最近一次。https://github.com/HeinzVonHank/ChemCost/commits/main/
- 许可是双许可：代码 MIT；数据与价格库 CC BY-SA 4.0，原因是主要数据源 ORD 本身是 CC BY-SA 4.0。https://raw.githubusercontent.com/HeinzVonHank/ChemCost/main/LICENSE ；https://raw.githubusercontent.com/HeinzVonHank/ChemCost/main/README.md
- 仓库带 `scripts/verify_labels.py`，可以从冻结价格库复算全部标签。
- HF `YoungerWu/ChemCost` 不设门槛，许可 cc-by-sa-4.0，只有一个 test split（1,427 行），另附 `pricing/pricing_db.sqlite`。最后修改于 2026-11-21，revision 282ccb0。https://huggingface.co/datasets/YoungerWu/ChemCost ；https://huggingface.co/api/datasets/YoungerWu/ChemCost

### 2.3 规模、子任务、划分、元数据
- 1,427 条，其中 single_step 1,359 条、multi_step 68 条（2–6 步，均值 3.07）。多步的 68 条全部来自 PaRoutes。https://datasets-server.huggingface.co/statistics?dataset=YoungerWu/ChemCost&config=default&split=test
- 价格快照覆盖 2,261 种化学品、230,775 条报价。https://arxiv.org/html/2605.07251v2
- 没有 train/dev 划分，也没有时间划分或模板划分。https://huggingface.co/datasets/YoungerWu/ChemCost
- 结构化元数据较好，可以直接做记忆键和留出家族：
  - `reaction_name`：单步有 27 个反应类，比如 SNAr 156、Alkylation 144、Acylation 119、Amide Coupling 111、Etherification 96、Suzuki 53、Buchwald–Hartwig 41、Heck 12、Sonogashira 3；多步有 22 个路线标签。https://datasets-server.huggingface.co/statistics?dataset=YoungerWu/ChemCost&config=default&split=test
  - `source.database` 与 ORD 反应 id、`components[].role`、`equivalents`、`yield_percent`，以及可复算的逐组分采购信息。https://huggingface.co/datasets/YoungerWu/ChemCost （Record schema）
- 来源：在 HF 预览中抽看了约 220 行，单步全部是 ORD，且多为 USPTO 专利反应。论文说还用了教科书、Organic Syntheses、ChemPU 和 42 条手工校准题，这些在我抽到的行里没有出现，无法确认是否仍在发布版中。https://datasets-server.huggingface.co/rows?dataset=YoungerWu/ChemCost&config=default&split=test&offset=0&length=100 ；https://arxiv.org/html/2605.07251v2 （App. H）
- 单步占 95.2%（1,359/1,427），与评审 6hpk 的批评 "more than 90% ... single-step tasks" 一致。https://api2.openreview.net/notes/search?term=ChemCost
- 不含生物、毒性或危险品子集。

### 2.4 评分
- 主指标 CTA@k：预测成本与真值的相对误差不超过 k% 记为正确，拒答、无法解析或耗尽步数都留在分母里。论文报告 CTA@10 和 CTA@25。https://arxiv.org/html/2605.07251v2 （§3.3）
- 代码实现带浮点边界容差。https://raw.githubusercontent.com/HeinzVonHank/ChemCost/main/src/chemcost/evaluation/metrics.py
- 标签由确定性规则计算：选能覆盖所需质量的整包组合中最便宜的一种；纯度 ≥95%，KOH、NaH、mCPBA 有例外阈值；溶剂不计入；结果按产物克数归一。全程不用 LLM 裁判。https://raw.githubusercontent.com/HeinzVonHank/ChemCost/main/README.md
- 辅助指标有组分 P/R（别名匹配），代码还算 tool_efficiency 和 token_efficiency（每百万 token 的 CTA@25）。https://raw.githubusercontent.com/HeinzVonHank/ChemCost/main/src/chemcost/evaluation/metrics.py

### 2.5 已发表数值
论文 Table 1（ReAct，4 个工具，40 步上限）的 Clean CTA@25：
- Qwen3.5-Plus 50.6（最好），DeepSeek V4 Pro 49.4，GPT-5 38.3，Kimi K2.5 37.0，Claude Sonnet 4.6 34.6，Gemini 2.5 Flash 32.2，GPT-5.4 Mini 11.5。
- 化学专用模型（ChemDFM-v2.0-14B、ChemLLM-20B）为 0.0。
- 人类参考：3 名化学专业人员，CTA@25 为 66.9、CTA@10 为 57.0。
- 加入格式噪声（+Fmt）后，最强模型的 CTA@10 只有 18–22。

来源：https://arxiv.org/html/2605.07251v2 （Table 1）

- 不带工具的方法几乎为零：Sonnet 4.6 无工具最好 4.1，DeepSeek V4 Pro 的 CoT 4.1，Qwen3.5-Plus 的 FewShot 7.4。https://arxiv.org/html/2605.07251v2 （Table 4）
- 作者对 meta-review 的回复补充了第二轮盲评人类参考 61.7%（第一轮 66.9%），两轮结果一致率 90.0%。https://api2.openreview.net/notes/search?term=ChemCost （作者 "Response to the Meta-Review"）
- 论文主表的评测样本量未写明，按百分比反推很可能只有几十到一百多条，而不是 1,427 条。这一条是我的推断：
  - Table 1 中 Qwen3.5-Plus、GPT-5、DeepSeek V4 Pro、Kimi K2.5、Qwen3-14B 的全部 7 个 CTA 数值，都恰好是 k/81 四舍五入的结果；比如 50.6 = 41/81，49.4 = 40/81。
  - Gemini 2.5 Flash 和 GPT-5.4 Mini 对应 k/87。
  - Table 4 的无工具结果对应 k/121。
  - 人类参考共 6 个条件，总标注时间只有约 30 小时。
  - 结论：论文的 50.6% 很可能是在约 81 条反应上测得的。https://arxiv.org/html/2605.07251v2 （Table 1、Table 4、App. D）；反推脚本：`scripts/denom.py`
- 发布版 README 的参考结果是另一套协议：全部 1,427 条，`--agent codex`，只暴露 2 个工具，不限步数，运行于 2026-10-22。gpt-5.6-luna 的 CTA@25 为 72.7、CTA@10 为 64.2（多步 CTA@10 为 41.2）；gpt-6-luna 的 CTA@25 为 57.7。这两个模型名照 README 原文转录，我无法核实它们是什么模型。https://raw.githubusercontent.com/HeinzVonHank/ChemCost/main/README.md
- 没有找到记忆或检索类 agent 的结果。作者回复里提到一个 Plan-Execute 控制器基线，但没给数值。

### 2.6 发布版协议与论文不一致（关键）
论文版协议：
- 4 个工具：search_chemical（名称解析）、get_supplier_quotes、分子量计算、calculate。https://arxiv.org/html/2605.07251v2 （§4.1、App. G）
- 输入里给出组分角色、当量、分子量和产率。
- 提示词写明计算公式。
- 统一 40 步上限。

发布版 README 与代码：
- ReAct 只暴露 get_supplier_quotes 和 calculate，`TOOL_REGISTRY` 中只有这两项。README 原话是 "There is no name-search tool"。https://raw.githubusercontent.com/HeinzVonHank/ChemCost/main/src/chemcost/tools/agent_tools.py
- 输入不再给角色、当量、产率和分子量，只给实验室用量和产物质量；名称故意用不常见的系统名，提示词是零样本、不给公式。https://raw.githubusercontent.com/HeinzVonHank/ChemCost/main/README.md
- 默认步数按模型不同取 15、20、30 或 40。https://raw.githubusercontent.com/HeinzVonHank/ChemCost/main/src/chemcost/baselines/react_agent.py

后果：新论文无法直接引用 50.6% 来对比，必须在固定 commit 上自己重跑所有基线。项目页仍然展示论文版的"四个工具"结果。https://chemcost.org/

### 2.7 余量、饱和与污染
- 按论文版，最好成绩比人类参考低 16 个点，余量大。按发布版，README 里最强的 Codex 模型已到 72.7 CTA@25，但多步 CTA@10 只有 41.2，且格式噪声视图的余量仍然大。
- 污染：标签和价格库都在 HF 公开。README 明确提醒，凡是能上网或访问 HF 的 agent 都可能按组分名查到记录。冻结 API 模型且不联网时风险较低，但 ORD 和 USPTO 的反应文本本身在网上能查到。

### 2.8 任务流适用性
- 排序与留出的建议：
  - 按 `reaction_name` 把 27 个反应类分成若干族。比如留出过渡金属偶联族（Suzuki 53、Buchwald–Hartwig 41、Pd-Catalyzed Cross-Coupling 50、Cu-Catalyzed Coupling 60、Cross-Coupling 14、Heck 12、Sonogashira 3，合计 233 条），或留出全部 68 条多步路线。
  - 其余按 reaction_id 或随机种子排成流。
- 泄漏：
  - 组分平均 4.21 个（含溶剂），1,427 条大约有 6,000 个组分位，而价格库只有 2,261 种化学品，常见试剂（DCC、HOAt、碱、Pd 催化剂）会反复出现。
  - 记忆可以直接缓存"名称→结构→报价/选包"，这部分收益更像查表而不是化学推理。
  - 必须报告两组结果：后续题中"全部组分此前都出现过"的子集，以及"含新化学品"的子集。
  - 规则类经验（纯度阈值、整包组合、溶剂不计入）属于正当的程序性技能迁移。
- 这一点有利于本项目：失败多出在解析、单位、选包和聚合环节，正好适合用记忆和技能来积累经验；反应类别和组分角色可以作为化学结构化的检索键。

### 2.9 单次全量成本（粗估）
- 每次报价返回的条数：平均约 102 条/化学品（230,775/2,261）。示例 CHEMCOST-0001 的 4 个组分分别返回 49、50、81、81 条。每次调用约 2–3k token。https://chemcost.org/
- 每条反应的假设：约 3–4 次报价调用，约 8 轮 ReAct，累计约 60k 输入、约 4k 输出 token。全量约 86M 输入、6M 输出 token。
- 费用：按 $3/$15 约 $340/遍（用 prompt cache 可降到约 $120–150）；按 $1.25/$10 约 $165/遍。单价是假设，本次未重新核实。
- 3 个骨干 × 3 个种子 × 5 个配置共 45 遍，约 $7k–15k。建议在分层抽样的 300–400 条子集上做消融，全量只跑主配置。

### 2.10 陷阱
- 论文主表样本量未写明（推断约 81 条）。
- 发布版协议与论文不同。
- 仓库和 HF 都只有约 1 个月历史，最近几天还在更新，需要锁定 commit b1cd95d 和 HF revision 282ccb0。
- CC BY-SA 4.0 要求衍生数据同许可发布。
- 单步占 95%，"长程"的说法偏弱。
- 评审认为它更接近"购物或采购"任务，化学含量有限，评审 4p8g 原话称其 "closer to a procurement or shopping task"。https://api2.openreview.net/notes/search?term=ChemCost
- vague-quantity 噪声不一定保持化学含义。

### 2.11 结论：headline（附条件）
它是本家族唯一同时满足四个条件的：NeurIPS 2026 E&D 已接收、裁判无关的确定性评分、数据与代码公开且许可清楚、自带反应类元数据。条件是：用发布版协议自己重跑全部基线；正文明确说明与论文 50.6% 不可直接比较；控制试剂重叠带来的泄漏。

---

## 3. ChemDiffAgent 的 6 任务基准（NeurIPS 2026）

### 3.1 发表状态与版本
- 已接收：NeurIPS 2026 主会，poster。OpenReview venue 为 "NeurIPS 2026 poster"，venueid 为 `NeurIPS.cc/2026/Conference`，Decision 为 "Accept (poster)"。https://openreview.net/forum?id=6BW0xHIq1l （经 https://api2.openreview.net/notes/search?term=ChemDiffAgent）
- 评审分数为 3、3、5（置信度均为 4）。https://api2.openreview.net/notes/search?term=ChemDiffAgent
- NeurIPS virtual 页面为 poster 155362，在论文总表中，不在 E&D 列表中。https://neurips.cc/virtual/2026/poster/155362 ；https://neurips.cc/virtual/2026/papers.html ；https://neurips.cc/virtual/2026/loc/sydney/events/evaluations-datasets-2026
- arXiv 2610.13330 只有 v1（2026-10-09），评论 "Accepted at NeurIPS 2026"。https://arxiv.org/abs/2610.13330
- 这是一篇方法论文，基准只是附带构建的。论文清单在资产文档一项上答 "[N/A] The paper does not release new assets"，在开放数据代码一项上答 "[No] ... will be made publicly available upon acceptance"。https://arxiv.org/html/2610.13330v1 （NeurIPS checklist）

### 3.2 数据、代码与许可
- GitHub `bilemond/ChemDiffAgent` 为 MIT 许可，2026-10-08 到 10-12 之间有 5 次提交，只有训练和推理代码，没有答案评分或裁判脚本。https://github.com/bilemond/ChemDiffAgent ；https://github.com/bilemond/ChemDiffAgent/tree/main/inference
- HF `Serendipity001/ChemDiffAgent` 不设门槛，license 写 "other"，没有说明具体条款。最后修改于 2026-11-17。https://huggingface.co/datasets/Serendipity001/ChemDiffAgent ；https://huggingface.co/api/datasets/Serendipity001/ChemDiffAgent
- 规模：single_test 647 条，multi_test 432 条，train 7,195 条，rl_tasks 2,890 条。https://datasets-server.huggingface.co/size?dataset=Serendipity001/ChemDiffAgent
- 工具环境：RXNPredict 和 RXNRetrosynthetic 是本地 T5Chem 模型，需要另下权重；名称类工具实时调用 PubChem；另有 chemcrow 的 ControlChemCheck 和 PatentCheck。https://raw.githubusercontent.com/bilemond/ChemDiffAgent/main/inference/tool_registry.py

### 3.3 规模、子任务、划分、元数据
- 来源是已有数据的改写，不是新采集：SMolInstruct、ChemToolBench、MT-Mol、T5Chem。https://arxiv.org/html/2610.13330v1 （App. A）
- single_test 按 HF filter 统计：composition_inference 231、name_conversion 102、property_prediction 96、retrosynthesis 65、forward_synthesis 60、molecular_optimization 53，另有论文 Table 1 没列出的 safety_assessment 40。https://datasets-server.huggingface.co/filter?dataset=Serendipity001/ChemDiffAgent&config=single_test&split=test
- property_prediction 的细分是 clintox 18、hiv 20、bbbp 18、logp 20、druglikeness 20。https://datasets-server.huggingface.co/filter?dataset=Serendipity001/ChemDiffAgent&config=single_test&split=test
- multi_test 有三个来源：chem20_multiple_test 130、level2_fanout_test 158、level3_molopt_test 144。https://datasets-server.huggingface.co/statistics?dataset=Serendipity001/ChemDiffAgent&config=multi_test&split=test
- 与 ChemToolBench 重叠：chem20_multiple_test 的 130 条直接沿用 ChemToolBench 的 id 和题面，比如 `multiple_1823` 与 ChemToolBench `Chemistry/multiple_test.jsonl` 首行一致。single_test 中也有大量 ChemToolBench 的 `single_9xxx`/`single_10xxx` 题。https://datasets-server.huggingface.co/filter?dataset=Serendipity001/ChemDiffAgent&config=multi_test&split=test ；https://raw.githubusercontent.com/AI4Chem/ChemistryAgent/main/dataset/Chemistry/multiple_test.jsonl
- 应排除的子集：
  - single_test 中有 76 条生物或成药性预测（hiv、bbbp、clintox、druglikeness），以及 40 条 safety_assessment。
  - multi_test 中有 80 条带 bbbp、hiv、sider 或 safety 标签。
  - level3_molopt 的 144 条是 QED/成药性优化，并且提示词里逐步写出了该调用哪个工具（"Guidance: Step 1 -- call ..."）。
  - single_test 的 molecular_optimization 53 条，目标大多也是成药性指标，比如 balanced_druglikeness、brain_penetrant_like、lipinski_strict、maximize_qed；只有少数是纯理化目标，比如 maximize_logp、minimize_mw。
  - 粗算排除后，single_test 约剩 480 条，multi_test 约剩 210 条。https://datasets-server.huggingface.co/filter?dataset=Serendipity001/ChemDiffAgent&config=multi_test&split=test ；https://datasets-server.huggingface.co/filter?dataset=Serendipity001/ChemDiffAgent&config=single_test&split=test
- 元数据：`task`（细分任务）、`expected_tools`、`calling_chain`、`level`/`tool_rounds`。可以按任务族或工具留出，但没有反应类别。

### 3.4 评分
- 主指标是答案正确率，由 GPT-4o 判断，属于 LLM 裁判，且裁判提示词和脚本都没有发布。https://arxiv.org/html/2610.13330v1 （§5.1、App. B、App. C）
- 辅助指标是工具选择准确率，只看金标准工具名是否出现过，不检查参数、输出或调用顺序。https://arxiv.org/html/2610.13330v1 （App. B）
- 数据本身带 `calling_chain` 的返回值，可以自己写确定性复评。具体做法：SMILES 规范化、分子式元素计数、数值容差。但这就不是论文的指标了。

### 3.5 已发表数值（Table 1 单轮 / Table 2 多轮 总分）
- Claude Opus 4.7 + ReAct：单轮 90.9，多轮 72.8（Hard 44.9）。
- ChemCrow（Opus 4.7）：单轮 89.6，多轮 73.5（Hard 48.6），是多轮最好成绩。
- GPT-5.5：单轮 70.6，多轮 61.1。
- 论文自己的 SDAR-8B+SFT+RL：单轮 91.8，多轮 64.6。

来源：https://arxiv.org/html/2610.13330v1

- 摘要里"约 20%"的提升，是相对同规模的自回归基线 Qwen3-8B+SFT 而言（单轮 +19.9，多轮 +18.3），不是相对前沿模型。在多轮上，它仍低于 Opus 4.7 和 ChemCrow（Opus）。https://arxiv.org/html/2610.13330v1 （§5.2）
- 表内不自洽：ChemCrow（DeepSeek-V3.2）六项分数分别为 55.0/53.2/53.0/72.6/43.1/28.3，总分却写 72.4；按各任务题数加权只应约为 53。S1-NexusAgent 的总分 76.7 也明显高于加权值（约 67）。https://arxiv.org/html/2610.13330v1 （Table 1）；题数来自 HF filter
- 没有误差棒，也没有多种子结果（清单答 "[Yes] See Section 5"，正文表格里并没有）。没有人类基线，也没有记忆或检索类 agent 的结果。

### 3.6 余量、饱和与污染
- 单轮已饱和：Opus 4.7 达到 90.9，逆合成、正向合成、分子优化三项 100。原因是题目由"锚定工具"直接给出答案，构建时也只保留老师模型用该工具能做对的题。https://arxiv.org/html/2610.13330v1 （App. A "Single-turn split"）
- 多轮还有余量（总分最高约 73，Hard 最高约 49）。
- 污染：SMolInstruct、T5Chem 和 ChemToolBench 的原始测试题全部公开。

### 3.7 任务流适用性
- 可以把多轮题按 Easy/Medium/Hard（2 / 3–5 / 6–7 轮）排序，留出整个任务族，比如 composition_inference 或 name_conversion。
- 泄漏：train.json 与测试集同源、同模板；ChemToolBench 派生题每个工具约 20 条同模板。记忆会直接复制调用模式。

### 3.8 单次全量成本（粗估）
- 假设：单轮 647 条，每条约 10k 输入；多轮 432 条，每条约 30k 输入（上限 7 轮）。合计约 20M 输入、1.5M 输出 token。
- 费用：按 $3/$15 约 $80，按 $1.25/$10 约 $40，另加 GPT-4o 裁判约 $5–10。
- 本地还需要 T5Chem 推理和 PubChem 在线查询。

### 3.9 陷阱
- LLM 裁判且裁判脚本未发布；数据许可为 "other"；与 ChemToolBench 重叠；含大量生物、成药性和安全子集。
- 单轮饱和；多轮 molopt 的提示词直接给出工具步骤；Table 1 总分不自洽。
- 它是方法论文附带的基准，审稿人未必认可其为"既定基准"。

### 3.10 结论：secondary（只用多轮、且排除上述子集）
可以作为与 NeurIPS 2026 化学工具 agent（ChemDiffAgent、ChemCrow）同场比较的附表。必须同时报告 GPT-4o 裁判分和我们自己写的确定性复评分，不能作为主表。

---

## 4. ChemToolAgent 的评测组合（"Tooling or Not Tooling?"）

### 4.1 发表状态与版本
- 已接收：Findings of NAACL 2025，第 7635–7655 页，DOI 10.18653/v1/2025.findings-naacl.424。会议版标题是旧名 "Tooling or Not Tooling?"。https://aclanthology.org/2025.findings-naacl.424/
- 此前投过 ICLR 2025，后撤稿（OpenReview Q6S9gZvY6j，"ICLR 2025 Conference Withdrawn Submission"）。https://api2.openreview.net/notes/search?term=ChemToolAgent
- arXiv 2411.07228 有 v1（2024-11-11）、v2（2025-03-03）、v3（2025-05-26）。v3 评论写明"在 camera-ready 基础上增加了更多实验"。README 说 SciBench 结果是 2025-03 加入 arXiv 版的，所以 SciBench-Chem 的数字可能不在经过评审的 Findings 版中。https://arxiv.org/abs/2411.07228 ；https://raw.githubusercontent.com/OSU-NLP-Group/ChemToolAgent/main/README.md
- 它不是 NeurIPS / ICML / ICLR 论文。

### 4.2 数据、代码与许可
- 代码仓库 `OSU-NLP-Group/ChemToolAgent` 为 MIT 许可，最后一次提交是 2025-06-06。仓库只有 agent 和工具，没有评测脚本，也没有公布 SMolInstruct "每任务随机 50 条"的样本 id。https://github.com/OSU-NLP-Group/ChemToolAgent ；https://github.com/OSU-NLP-Group/ChemToolAgent/commits/main/
- 工具后续迁到 ChemMCP（Apache-2.0）。ChemMCP 的 data 目录里只有化学武器 SMILES 名单（用作安全过滤），没有评测数据。https://github.com/OSU-NLP-Group/ChemMCP ；https://github.com/OSU-NLP-Group/ChemMCP/tree/main/data
- 底层数据：
  - SMolInstruct：cc-by-4.0。https://huggingface.co/api/datasets/osunlp/SMolInstruct
  - GPQA：HF 设为 auto 门槛，需要同意条款，cc-by-4.0。https://huggingface.co/api/datasets/Idavidrein/gpqa
  - MMLU-Pro：mit。MMLU-Redux：cc-by-4.0。
  - SciBench：HF 卡未写许可。https://huggingface.co/api/datasets/xw27/scibench

### 4.3 规模、子任务
- SMolInstruct 共 14 个任务，每个任务随机抽 50 条，合计 700 条。另有 MMLU-Chemistry 70 条（取 MMLU-Pro 与 MMLU-Redux 的交集）、SciBench-Chemistry 223 条、GPQA-Chemistry 93 条（Diamond 中的化学题）。总计 1,086 条。https://arxiv.org/html/2411.07228v3 （Table 1、App. C）
- 需排除的子集：SMolInstruct 的 BBBP、ClinTox、HIV、SIDER 四个任务（共 200 条）属于生物或毒性。https://arxiv.org/html/2411.07228v3 （Table C.1）
- 没有反应类别、机理之类的元数据，只有任务名。

### 4.4 评分
- SMolInstruct 沿用原指标：EM、Valid、RMSE、Acc，分子描述任务用 METEOR。其余三个集合是从 "the answer is …" 中抽取答案后算准确率，每个跑 3 次取平均。都是规则评分，不用 LLM 裁判。https://arxiv.org/html/2411.07228v3 （§3、App. C）

### 4.5 已发表数值（"加工具反而变差"的出处）
- GPT-4o 不加工具 → 加工具的 CTA：MMLU-C 80.5 → 71.0（−9.5），SciBench-C 60.7 → 60.1，GPQA-C 40.5 → 33.8（−6.7）。
- Claude-3.5-Sonnet 不加工具 → 加工具的 CTA：MMLU-C 76.7 → 70.0，SciBench-C 60.7 → 65.9（这一项是升高），GPQA-C 52.3 → 45.9。

来源：https://arxiv.org/html/2411.07228v3 （Table 3）

- SMolInstruct 上，GPT-4o 加工具后变化如下：NC-S2I 0 → 70，PP-SIDER 44 → 70，FS 12 → 78，RS 0 → 42（Table 2）。在 I2F、S2F 两项上，CTA 达到 100，与"SoTA non-LLM 模型"持平，因为这些工具本身就是那些模型。https://arxiv.org/html/2411.07228v3 （Table 2、Table C.1）
- 反例：MMLU-Chem 5-shot 时，CTA（Claude）为 82.9，高于基座。也就是说，"工具有害"这一结论依赖提示设置，给工具 agent 提供示例后结果可以翻转。https://arxiv.org/html/2411.07228v3 （Table C.3）
- 错误分析：在 SMolInstruct 上，超过 99% 的错误是工具错误；在 MMLU-Chem 上，超过 90% 是推理错误。https://arxiv.org/html/2411.07228v3 （§4）
- 所有结果都基于 2024 年的模型（gpt-4o-2024-08-06、claude-3-5-sonnet-20240620）。我没有核实到更新的前沿模型在这几个子集上的数字。

### 4.6 余量、饱和、任务流、成本
- 不确定之处：MMLU-Chem（70 条）和 GPQA-Chem（93 条）题量很小，又是广泛流传的考试题，污染和饱和的可能性都高，但我没有找到 2026 年的数字来证实。SMolInstruct 的多个子任务一旦接上对应工具就被"平凡化"了。
- 任务流：可以按 SMolInstruct 的任务族留出，但每族只有 50 条，统计功效很低。
- 单次全量约 1,086 条 × 3 次，大约 10–15M token，按 $3/$15 估约 $40–60。

### 4.7 结论：case_study
它的价值是给"何时调用工具"这类路由决策提供动机证据，而且已有数字可以直接引用。但它不是顶会论文，评测样本 id 没有发布，模型也已过时，不宜作为指标。如果要用，只用 SciBench-Chem 或 SMolInstruct 的非生物任务做小规模复现。

---

## 5. ChemCrow 式任务集

### 5.1 状态与可得性
- ChemCrow 发表于 Nature Machine Intelligence 6, 525–535（2024-05-08），开放获取，CC BY 4.0。https://www.nature.com/articles/s42256-024-00832-8
- arXiv 2304.05376 有 v1–v5，最后一版是 2023-10-02。另有 NeurIPS 2023 AI4Science workshop poster（OpenReview wdGIL6lx3l）。https://arxiv.org/abs/2304.05376 ；https://api2.openreview.net/notes/search?term=ChemCrow
- 任务集是 14 个用例，分合成、分子设计、化学逻辑三类，包括"安全管控"和"寻找作用机制相似的分子"。https://www.nature.com/articles/s42256-024-00832-8
- `chemcrow-runs/tasks` 中有 14 个 notebook，编号 01–15，缺 11。其中 safinamide、atorvastatin、similar_moa 等属于药物类用例。该仓库没有 LICENSE（直接访问 LICENSE 返回 404）。https://github.com/ur-whitelab/chemcrow-runs/tree/main/tasks
- 公开版 `chemcrow-public` 为 MIT 许可，README 明说不包含论文里的全部工具，也"不会得到与论文相同的结果"。https://raw.githubusercontent.com/ur-whitelab/chemcrow-public/main/README.md

### 5.2 评分与数值
- 评分方式：4 名专家人工打分，维度是化学正确性、推理质量和任务完成度，共 56 次评价；另用 EvaluatorGPT 打分（n=14）。
- 论文本身发现 EvaluatorGPT 偏好 GPT-4 流畅但错误的回答，并结论说 LLM 评估"cannot replace expert human assessment"。https://www.nature.com/articles/s42256-024-00832-8
- 没有确定性评分，也没有可以复现的分数。

### 5.3 结论：avoid（作为指标）
它只有 14 个用例，要靠人工评分，工具也无法复现，还含有药物和安全用例。ChemCrow 只适合作为基线 agent 的实现参照：ChemToolAgent、ChemDiffAgent，以及 ICLR 2027 同名"ChemHarness"投稿都把它当基线。

---

## 家族结论

1. 只有 ChemCost 能扛主表。它的四项条件见 2.11；风险也有三条：
   - 论文版和发布版协议不一致。
   - 论文主表很可能只测了约 81 条。
   - 常见试剂高度重叠，记忆收益可能来自查表。

   用法：
   - 锁定 GitHub commit b1cd95d 和 HF revision 282ccb0，按发布版协议自己重跑 3 个以上骨干 × 3 个种子的无记忆 ReAct 基线。
   - 留出反应类族和多步路线来测迁移。
   - 同时报告"全部组分已见过"和"含新化学品"两个子集的结果，以及 tool_efficiency 和 token_efficiency，以回应"主动检索"这一主张。
2. ChemDiffAgent 基准只作附表：用多轮子集，排除生物、成药性、安全和 QED 优化题，同时报告 GPT-4o 裁判分和确定性复评分，并与 ChemCrow（Opus 4.7）的 73.5 及 ChemDiffAgent 的 64.6 并列。
3. ChemToolBench 只做 sanity check。ChemToolAgent 用作"工具何时有害"的动机案例。注意它的 5-shot 结果说明示例或经验可以逆转这个结论，这恰好支持记忆路线。ChemCrow 任务集不作为指标使用。
4. 这个家族不足以单独撑起一篇 ICML 论文的主结果，需要和其他家族（反应条件、机理等）的确定性基准合成任务流。

## 与此前调研不符之处

1. ChemDiffAgent 基准的评分被记为 "Automatic (per paper)"。实际上，主指标"答案正确率"由 GPT-4o 判断，裁判脚本也没有发布。（https://arxiv.org/html/2610.13330v1 App. B）
2. ChemToolBench 的评分被记为 "Automatic"。实际上，其 Pass Rate 由 GPT-4o 判断，只有 Tool/Param/Return F1 是规则评分；而且 Return F1 会因在线工具漂移而失效。（https://arxiv.org/html/2506.07551v2 §3.2；https://arxiv.org/html/2608.30952v1 App. A）
3. 调研说 ChemCost 的评审批评 "no human baseline"（标为未核实）。实际上，论文 Table 1 有人类参考（CTA@25 66.9），作者回复里还补了第二轮 61.7%。">90% single-step" 这条批评则可以证实，评审 6hpk 原文如此，数据中单步占 95.2%。（https://arxiv.org/html/2605.07251v2 ；https://api2.openreview.net/notes/search?term=ChemCost）
4. 调研把 ChemCost 写成"1,427 条反应上最好 50.6%"。实际上，50.6% 来自论文版协议，评测样本量未写明，按数值反推约为 81 条；发布版是另一套协议，README 报告的是 gpt-5.6-luna 在全部 1,427 条上的 72.7% CTA@25。两组数字不能直接比较。（https://arxiv.org/html/2605.07251v2 ；https://raw.githubusercontent.com/HeinzVonHank/ChemCost/main/README.md）
5. 调研说 ChemCost 许可 "Not stated"。实际上，代码是 MIT，数据和价格库是 CC BY-SA 4.0。（https://raw.githubusercontent.com/HeinzVonHank/ChemCost/main/LICENSE）
6. 调研说 "RxnOptBench 和 ChemCost 只给结果分"，用来支撑缺口 G11。实际上，ChemCost 的评测器会记录完整工具轨迹，并计算 tool_efficiency 和 token_efficiency（每百万 token 的 CTA@25），已经部分覆盖了"检索对比成本"这一点。（https://raw.githubusercontent.com/HeinzVonHank/ChemCost/main/src/chemcost/evaluation/metrics.py）
7. 调研把 ChemDiffAgent 的成绩概括为"比自回归 agent 高约 20%"，容易误读为超过前沿模型。实际上，这是相对同规模的 Qwen3-8B+SFT；在多轮上，它的 64.6 低于 Claude Opus 4.7 的 72.8 和 ChemCrow（Opus 4.7）的 73.5。调研还写过"benchmark size not in abstract"，现在可以确认规模是单轮 647 条、多轮 432 条。（https://arxiv.org/html/2610.13330v1 Table 1/2；https://datasets-server.huggingface.co/size?dataset=Serendipity001/ChemDiffAgent）
8. 调研称 ChemDiffAgent 是"6 个化学任务"，把它当作独立的新基准。实际上，数据中还有第 7 类 safety_assessment（40 条）；多轮测试中有 130 条直接复用 ChemToolBench 的测试题；另有大量生物和成药性题。（https://datasets-server.huggingface.co/filter?dataset=Serendipity001/ChemDiffAgent&config=multi_test&split=test）
9. 调研把 ChemToolBench 写成"137 个化学/材料工具"。按后续工作的统计，化学子集实际只用到 55 个工具（其中 10 个调用在线服务），其余 82 个是材料子集用的 pymatgen 工具。（https://arxiv.org/html/2608.30952v1 App. B、Table 1）
10. 调研用 "tools cost GPT-4o −9.5 / −6.7" 概括"工具有害"，这些数字本身准确。但调研漏了一个反例：5-shot 时 CTA（Claude）在 MMLU-Chem 上达到 82.9，超过基座；在 SciBench-C 上，Claude 加工具也是升高（60.7 → 65.9）。（https://arxiv.org/html/2411.07228v3 Table 3、C.3）

## 未能核实

1. OpenReview 的 `notes?id=`、forum 页面和 DBLP 今天都要求人机验证。ChemCost 和 ChemDiffAgent 的 meta-review 正文我没有读到，只读到 search 接口返回的评审和作者回复。
2. ChemCost 论文主表的实际评测样本数，论文没有写明；"约 81 条"是我从百分比反推的。
3. ChemCost README 中 "gpt-5.6-luna" 和 "gpt-6-luna" 是什么模型、Codex agent 的具体设置，我无法核实。
4. ChemCost 发布版是否仍含教科书、Organic Syntheses、ChemPU 和手工校准题。我只抽查了约 220 行预览，全部来自 ORD 或 PaRoutes。
5. ChemToolBench 各测试文件的实际行数。HF viewer 无法加载，我只能依赖论文和 2608.30952 所说的"200 题"。
6. ChemDiffAgent 的 GPT-4o 裁判提示词和评分脚本没有发布，无法确认评分细节。
7. ChemCrow 补充材料（Appendix G 用例列表）的 PDF 我没有打开。
8. 2025–2026 年前沿模型在 ChemToolAgent 所用 MMLU-Chem 70 题、GPQA-Chem 93 题子集上的成绩，我没有找到。
9. 文中的 API 单价是假设值，本次没有在供应商页面上重新核实。
