# 独立核查：chem_reasoning_qa 家族（化学知识与推理问答）

核查日期：2026-11-25。核查范围：MolecularIQ、SUPERChem、ChemBench（Nature Chemistry 2025，Jablonka 组）、ChemBench4K（ChemLLM）。MolPuzzle 由其他文件负责，本文不涉及。
方法：逐项打开一手页面（arXiv abs/HTML、ICLR 虚拟页与 proceedings PDF、Nature 文章页、GitHub README / 源码原文、Hugging Face 数据集卡 / API / dataset-viewer 预览、官方与第三方排行榜）。未下载任何数据集压缩包，未执行任何仓库代码。OpenReview API 返回人机验证（ChallengeRequiredError），按要求未绕过。
本文所列成本均为估算，价格假设统一为：输入 $3 / 百万 token、输出 $15 / 百万 token（中档前沿模型的标价量级，仅作参数，换用其他模型时按比例缩放）。

---

## 1. MolecularIQ

**发表状态**
- ICLR 2026 Poster（主会）。ICLR 虚拟页显示“2026 Poster”：https://iclr.cc/virtual/2026/poster/10009463 ；proceedings PDF 页眉为“Published as a conference paper at ICLR 2026”：https://proceedings.iclr.cc/paper_files/paper/2026/file/5cf2e7b47773bcf98c9ad09cb524cf64-Paper-Conference.pdf
- arXiv 只有 v1（2026-01-21），没有 journal-ref：https://arxiv.org/abs/2601.15279
- OpenReview 论坛 RqwEzZqMFv 由 GitHub 引用条目给出：https://github.com/ml-jku/moleculariq 。OpenReview 本身因人机验证未能打开。

**数据与代码可得性、许可**
- 代码分在 5 个仓库：入口仓库 moleculariq，以及 moleculariq-core（MolecularIQD 生成器、SymbolicSolver、奖励函数）、moleculariq-benchmark（构建流程）、moleculariq-eval（lm-evaluation-harness 的 fork）。各仓库均标 MIT 许可：https://github.com/ml-jku/moleculariq ；https://github.com/ml-jku/moleculariq-core ；https://github.com/ml-jku/moleculariq-eval ；https://github.com/ml-jku/moleculariq-benchmark
- README 列出的 moleculariq-leaderboard GitHub 仓库返回 404：https://github.com/ml-jku/moleculariq-leaderboard
- 数据集公开且不需申请（gated=False），名为 ml-jku/moleculariq-v0.0，最后修改于 2026-04-15。**数据集卡没有 license 字段**，只有 YAML 元数据：https://huggingface.co/datasets/ml-jku/moleculariq-v0.0
- 训练分子池 ml-jku/moleculariq-trainPool 公开，同样没有许可字段：https://huggingface.co/datasets/ml-jku/moleculariq-trainPool
- 排行榜 Space 采用 apache-2.0。其结果库 ml-jku/molecularIQ_results 是私有的，API 返回未授权：https://huggingface.co/spaces/ml-jku/molecularIQ_leaderboard
- 论文的可复现性声明写明，公开排行榜“在一个不公开的后继版本上评测”：proceedings PDF（同上）。

**规模、子任务、划分、元数据**
- 共 5,111 题，来自 849 个分子，这些分子取自“hard test pool”，即训练集中不存在的分子簇：https://arxiv.org/html/2601.15279
- 分子池先用 MinHashLSH 按 ECFP 聚类（Tanimoto 阈值 0.7），再划分为 1.3M 训练分子、1.0M easy 测试分子和 1.0M hard 测试分子。ether0、ChemIQ、LlaSMol、ChemDFM 评测集中的分子已被剔除：同上。
- HF split 分为 single_count 900、multi_count 900、single_index 840、multi_index 900、single_constraint_generation 671、multi_constraint_generation 900，合计 5,111，与 test split 一致。另有 ring_enum 2,947 条，是 SMILES 环编号扰动变体：https://huggingface.co/datasets/ml-jku/moleculariq-v0.0
- 每条记录的字段为 uid、task_type（count/index/constraint）、features（如 single_index_murcko_scaffold、multi_count_nbr_5）、question、target（JSON）、constraints、original_smiles、complexity_bin（0-250 / 250-1000 / 1000-inf）、multi_task_load（1/2/3/5）、metadata（is_randomized、is_kekulized）。这些字段已在 dataset-viewer 预览中核对：https://datasets-server.huggingface.co/rows?dataset=ml-jku%2Fmoleculariq-v0.0&config=default&split=test&offset=0&length=8
- 特征分 6 类：graph topology、chemistry-typed topology、composition、chemical perception、functional groups、synthesis/fragmentation（BRICS、模板反应预测、Murcko 骨架）。每个特征都有 RDKit 求解器：https://arxiv.org/html/2601.15279
- 小结：结构化化学元数据非常丰富，包括特征名、特征类别、官能团、复杂度和 SMILES 形式。这些字段既可直接作为 memory 的键，也可用来构造留出族。

**评分**
- 每题由二值符号验证器判对错，基于 RDKit，结果确定。每题采样 3 次，以 avg_accuracy 为主指标（3 次的平均）。8 次采样与 3 次相比差异可忽略：https://arxiv.org/html/2601.15279
- 答案抽取较宽松：先找 JSON，再找 `<answer>` 标签，并对键做规范化。约束生成题检查生成分子是否满足约束（官能团、分子式、环数等），不要求与某个参考答案一致：同上。
- 评分环节不依赖 LLM judge。GPT-5-mini 只用于对 300 条全错轨迹做失败模式分析，不参与计分。GPT-5-mini 与 Claude 4.5 Sonnet 只用于润色题面：proceedings PDF 附录 A.3、C.2.6。

**已发表数字**
- 论文只评测了 38 个开放权重模型（27 个通用、11 个化学专用）。最好的是 GPT-OSS 120B (High)，overall 47.5±0.6（counting 46.8、indexing 42.5、generation 53.7）。其后依次为 Qwen-3 235B 39.2、DeepSeek-R1-0528 37.1、GPT-OSS 20B (High) 35.7。化学专用模型崩溃：ChemDFM-R-14B 8.7、ether0 6.5、TxGemma-27B 5.0：https://arxiv.org/html/2601.15279
- 论文称化学微调“systematically hurts”，并称化学微调模型的 type-validity 平均比基座低 18 个百分点（中位数 11）：同上。这一点修正了此前调研中“−18 未核实”的状态。
- 今日的官方排行榜仍是同样 38 个模型，第一名 0.475，没有闭源前沿模型。排行榜只接受“open weights or free API access”的提交：https://huggingface.co/spaces/ml-jku/molecularIQ_leaderboard （读取自 Gradio /config：https://ml-jku-moleculariq-leaderboard.hf.space/config ）；提交规则见 https://github.com/ml-jku/moleculariq-eval
- 难度分布：GPT-OSS 120B (High) 在 multi_task_load=5 时仅 0.212，在 Bertz 1000+ 时 0.388（排行榜子表，来源同上）。
- 人类基线：无。
- agent、检索或 memory 系统的公开结果：没有找到（网络检索也未发现闭源前沿模型的数字）。

**余量与饱和、污染迹象**
- 对开放模型余量很大。对 2026 年闭源前沿模型（GPT-5.x/6、Claude 4.x/5.x、Gemini 3.x）**没有任何公开数字**，所以前沿余量为 unknown，必须自测。
- 污染控制较强：测试分子来自留出簇；排行榜用不公开的后继版本；生成器可以随时出新题：https://arxiv.org/html/2601.15279
- 答案无法靠网络搜索得到（指 SMILES 原子索引级别的计数和索引），但 RDKit 一行代码就能算出，见下文的工具平凡化问题。

**任务流适配**
- 可行的排序方式：按特征类别、任务类型（count→index→generation）、复杂度或多任务负载排序。
- 留出族方案：(a) 整个 synthesis/fragmentation 类别或 functional groups 类别；(b) Bertz 1000+ 复杂度档；(c) 只出现在 index 题而不出现在 count 题里的特征。
- 最佳流设计：用 MolecularIQD 从 trainPool 生成“学习流”，在 v0.0 的 5,111 题上测试，使流与测试在分子层面互不相交：https://github.com/ml-jku/moleculariq-core
- 泄漏风险一：同一分子同时出了 count 和 index 两种题，count 的答案就是 index 列表的长度。流式顺序必须按 original_smiles 分组，同一分子只能放在流或测试的一侧。
- 泄漏风险二：ring_enum 是同题的 SMILES 变体，不能混入流中。

**单遍成本（估算）**
- 假设每次调用输入约 300 token、推理模型输出平均 4K token（论文 Fig. C7 横轴为 100–10K token），单 rollout 约 1.5M 输入 + 20M 输出，约 $310。
- 按协议做 3 rollout 约 $0.9K；带 3K token 的 memory 上下文时，每个 rollout 再加约 $46。
- 3 个 backbone × 3 个 seed × 约 5 个消融，约 45 个单 rollout 遍，合计约 $16K。改用分层抽样的 1,500 题子集约 $4.7K。

**陷阱**
- **工具平凡化**：counting 和 indexing 用 RDKit 可以精确算出。如果 harness 允许 RDKit 或代码执行，审稿人会认为结果没有意义。必须声明“no cheminformatics tool”条件，或者工具条件下只报告 constrained generation。论文自己也说明只测了无工具设置：https://arxiv.org/html/2601.15279
- 数据许可未写明，只有代码是 MIT。
- 排行榜与论文用的数据版本不同。
- 题面经过 GPT-5-mini 和 Claude 4.5 Sonnet 润色，对这两个家族可能存在轻微的措辞偏向（论文附录 A.3）。
- 没有前沿闭源模型的基线，需要自己补测。

**结论：secondary（经试测后可升为本家族唯一的 headline 候选）**
- 理由：本家族中只有它同时满足以下条件：ML 顶会接收、规则评分、规模大于 5K 题、元数据丰富、自带无泄漏的生成器流。
- 不足：前沿闭源模型余量未知，且必须在无工具协议下才有意义。建议先用 3 个前沿 backbone 跑约 500 题试测；若无工具准确率不超过约 70%，可以作为 headline。

---

## 2. SUPERChem

**发表状态**
- arXiv 预印本，只有 v1（2025-12-01），没有 journal-ref：https://arxiv.org/abs/2512.01274
- 没有找到任何 ML 会议或期刊的接收记录。
- 官方评测仓库 README 多次提到“revised paper”，以及待对账的“final, versioned input-and-result manifest”，说明论文正在修订、评测协议仍在变动：https://github.com/catalystforyou/SUPERChem_eval ；https://raw.githubusercontent.com/catalystforyou/SUPERChem_eval/main/docs/release_protocol.md
- 该仓库的 About 栏写的是 arxiv.org/pdf/2512.00384，与论文实际编号 2512.01274 不一致（仓库页同上）。
- 所属单位为北京大学化学学院等（北大新闻，2025-12-12）：https://newsen.pku.edu.cn/news_events/news/focus/15348.html

**数据与代码可得性、许可**
- HF 数据集 ZehuaZhao/SUPERChem 公开，许可 MIT。文件为 SUPERChem-500.parquet（40.5 MB，含图片）和 SUPERChem-500.zip（PDF 版，密码已在数据集卡中公开）：https://huggingface.co/datasets/ZehuaZhao/SUPERChem
- HF dataset-viewer 报错“Parquet magic bytes not found in footer”，无法预览行，因此逐题字段未能核对：https://datasets-server.huggingface.co/rows?dataset=ZehuaZhao%2FSUPERChem&config=default&split=train&offset=0&length=5
- 评测代码为 MIT：https://github.com/catalystforyou/SUPERChem_eval
- 133 题的 SUPERChem-holdout **不公开**：https://arxiv.org/html/2512.01274

**规模、子任务、划分、元数据**
- 原始题经过两轮过滤：被一组强模型（GPT-5、Gemini 2.5 Pro、DeepSeek-V3.1-Thinking）全部做对的题删除，被一组基线模型（GPT-4.1、DeepSeek-V3.1）全部做对的题也删除。剩下 633 题，称 SUPERChem-All。其中 500 题公开为 release 集，133 题为 holdout，另有 100 题的 SUPERChem-100 子集：https://arxiv.org/html/2512.01274
- **论文 Table 1 的数字是在 SUPERChem-All（633 题）上测的**，不是在公开的 500 题上：同上。
- 题型为选择题，每题最多 26 个选项。论文形式化定义为 a_i∈O_i（单一正确项），但评测代码对 multiple_choice 题按字母集合做严格相等比较，注释写着“There might be multiple selected answers”，另外还有 fill_blank 类型：https://raw.githubusercontent.com/catalystforyou/SUPERChem_eval/main/eval/eval.py
- 每题都有多模态版和纯文本版（图片由人工转写为文字或 SMILES），并有中英双语：https://arxiv.org/html/2512.01274
- 能力分类体系有 4 个大类：Structure & Properties、Reactions & Synthesis、Principles & Calculation、Experiment。分类标注在“推理检查点”层级，而不是题目层级。官网写有 34 个细分能力：https://arxiv.org/html/2512.01274 ；https://superchem.pku.edu.cn
- 细分能力中包括 Enzyme Catalysis（生物相关）。按范围规则，这部分题应当排除，但因无法预览数据，具体题数未知。

**评分**
- Accuracy 为严格匹配，结果确定，不需要 LLM：eval.py 抽取 `\boxed{}` 中的字母后做集合比较（链接同上）。
- RPF（Reasoning Path Fidelity）**依赖 LLM judge**。论文版用 Gemini 2.5 Pro 做 judge；新版改为 DAG 匹配，并用 ChemDraw 或 OPSIN 做分子比对。仓库说明称“frozen DeepSeek V4 Pro GT”和最终 matches 仍待对账：https://arxiv.org/html/2512.01274 ；https://raw.githubusercontent.com/catalystforyou/SUPERChem_eval/main/docs/release_protocol.md
- 若作 headline，只能使用 accuracy。

**已发表数字**
- 论文（2025-12，SUPERChem-All，pass@1，前沿模型为 8 次平均）：GPT-5 (High) 38.5、Gemini 2.5 Pro 37.9、DeepSeek-V3.1-Think 37.3、GPT-5 (Medium) 36.8、o3 (High) 27.6、GPT-4o 8.8：https://arxiv.org/html/2512.01274
- 人类基线 40.3%，由北大 174 名刚升入大二的本科生闭卷作答得到，**不是专家基线**：同上。
- 官方排行榜今日仍停留在 2025 年的模型，最高为 GPT-5 (High) 纯文本 39.6%：https://superchem.pku.edu.cn/leaderboard （在浏览器中渲染后读取）
- ByteDance Seed2.0 Model Card（2026-02），纯文本：Gemini-3-Pro High 63.2、GPT-5.2 High 58.0、Seed2.0 Pro 51.6/53.0、Claude-Opus-4.5 43.2、Claude-Sonnet-4.5 32.4、Gemini-3-Flash 54.4、GPT-5-mini 34.8：https://github.com/ByteDance-Seed/Seed2.0/blob/master/Seed2.0%20Model%20Card.pdf
- **agent 基线**：MiroThinker-1.7 & H1（arXiv 2603.15726，2026-03）是带工具的研究型 agent，评测时屏蔽了 HF，用纯文本 avg@8。结果为 MiroThinker-H1 51.3、MiroThinker-1.7 42.1、1.7-mini 36.8，都低于其表中 Gemini-3-Pro 的 63.2：https://arxiv.org/html/2603.15726
- 第三方 Mercor APEX 排行榜（2026-11 读取）：最高为 GPT-6 Astra xHigh 80.3%、Opus 5.5 Max 79.6%、GPT-6.1 Sol 77.8%、Sonnet 5.5 75.4%、GPT-5.5 xHigh 66.8%、Opus 4.7 Max 46.9%：https://www.mercor.com/apex/oss-benchmarks/oss-super-chem-leaderboard/ ；https://www.mercor.com/apex/oss-benchmarks/oss-super-chem-leaderboard/sample-task/
- Mercor 示例题的提示写的是“Answer with the single letter (A-J)”，与原版最多 26 个选项、可能多选的设置不同，模态也未说明。因此 Mercor 的数字与论文不能直接比较，但方向非常明确。

**余量与饱和、污染迹象**
- 2026 年底的前沿模型已达约 75–80%，是 40.3% 本科生基线的 2 倍左右。剩余余量约 20 个百分点，其中还包含题目错误的天花板（数据集卡自称“errors and typos may inevitably exist”）。余量定为 moderate，并且快速收窄。
- 污染方面：题目与答案自 2025-11 起在 HF 上公开，压缩包密码也公开。论文中有 canary GUID（superchem:39585467-…，https://arxiv.org/html/2512.01274 ），但数据集卡未提及。
- 对抗过滤只针对 2025 年的三款模型，因此论文中这三款模型的数字被压低，存在选择偏差。

**任务流适配**
- 500 题太少。按 4 个大类留出时，每类只有几十到两百多题，统计功效不足。
- 能力标签在检查点层级，按题划分留出族需要自己做映射。
- 同一题的多模态版、纯文本版和中英版不能同时出现在流与测试中。
- 竞赛来源的题可能共享题型，存在模板泄漏风险。

**单遍成本（估算）**
- 500 题，纯文本输入约 1K token、输出约 8K token，单遍约 0.5M 输入 + 4M 输出，约 $62。
- 按 avg@8 约 $500。45 个单遍合计约 $2.8K。多模态版另加图片 token。

**陷阱**
- 仍是预印本，论文和评测协议都在修订，GT 也在换版本。
- 公开 500 题与论文所用 633 题不一致。
- 人类基线为低年级本科生。
- RPF 依赖 judge。
- dataset-viewer 无法解析，逐题元数据未能核对。
- 第三方分数显示快速饱和。

**结论：secondary**
- 理由：它是本家族“前沿模型尚未满分”中最难的规则评分 QA，而且已有带工具 agent 的对照数字（MiroThinker），适合作为补充表格。
- 不适合作 headline：非 NeurIPS/ICML/ICLR 来源，只有 500 题，2026 年底前沿已到约 80%，版本也不稳定。

---

## 3. ChemBench（Mirza et al., Nature Chemistry 2025；lamalab / Jablonka 组）

**发表状态**
- Nature Chemistry 17, 1027–1034（2025），2024-04-01 收稿，2025-03-26 接收，2025-05-20 在线发表。文章以 CC BY 4.0 开放获取：https://www.nature.com/articles/s41557-025-01815-x
- arXiv v2（2024-11-01）未补 journal-ref：https://arxiv.org/abs/2404.01475
- 属于期刊论文，不是 ML 会议论文。

**数据与代码可得性、许可**
- GitHub 仓库 lamalab-org/chembench 为 MIT 许可，默认分支 dev，1,129 次提交，持续维护，可 pip install chembench：https://github.com/lamalab-org/chembench
- HF 数据集 jablonkagroup/ChemBench 为 MIT 许可，不需申请，最后修改于 2026-04-22：https://huggingface.co/datasets/jablonkagroup/ChemBench
- Zenodo 有冻结版 v0.2.0（论文的数据与代码可得性声明）：https://zenodo.org/records/14010212 。Zenodo 页面本身未单独打开核对。

**规模、子任务、划分、元数据**
- 论文版共 2,788 题，其中 1,039 题人工编写、1,749 题半自动生成，2,544 题选择题、244 题开放题。另有 236 题的 ChemBench-Mini，附 19 位专家的人类基线：https://www.nature.com/articles/s41557-025-01815-x
- HF 当前版本共 2,785 题，与论文差 3 题，说明版本有漂移。按主题分 9 个 config：analytical 152、chemical_preference 1,000、general 149、inorganic 92、materials_science 83、organic 429、physical 165、technical 40、toxicity_and_safety 675：https://huggingface.co/api/datasets/jablonkagroup/ChemBench
- **范围排除**：toxicity_and_safety（675 题）属于有害物质与安全类；chemical_preference（1,000 题）改编自药物化学家偏好数据，论文明确把它与药物发现联系在一起。两者都应排除，排除后约剩 1,110 题：https://www.nature.com/articles/s41557-025-01815-x
- 每题的元数据包括 subfield、keywords（如 requires-reasoning、requires-calculation、difficulty-basic 和具体主题词）、metrics（multiple_choice_grade 等）、in_humansubset_w/wo_tool 和 canary。已通过 dataset-viewer 预览核对：https://datasets-server.huggingface.co/rows?dataset=jablonkagroup%2FChemBench&config=physical_chemistry&split=train&offset=0&length=4
- 没有 train/dev 划分。

**评分**
- 以正则抽取为主：先找 `[ANSWER]` 环境，再抽取选项字母或数字，对科学计数法和英文数字都有处理。**正则失败时回退到 LLM（如 Claude-3.5 Sonnet）解析**，所以评分大体确定，但并非完全不依赖 LLM。选择题需全对才得分：https://www.nature.com/articles/s41557-025-01815-x
- 通过 API 调用的模型会拒答部分安全类题，论文承认这会低估分数：同上。

**已发表数字**
- 论文：在 ChemBench-Mini 上，o1-preview 比研究中最好的人类专家高出“almost a factor of two”：https://www.nature.com/articles/s41557-025-01815-x
- 官方排行榜 JSON（全语料 overall，含偏好题和毒性题）：Claude-3.7-Sonnet 0.658、o1-preview 0.64、claude3.5 0.63；agent 类有 claude3.5-react 0.62、paper-qa（PaperQA2）0.57、gpt-4o-react 0.51。最新模型停在 2025 年初，排行榜已陈旧：https://chembench.lamalab.org/static/data/chembench_leaderboard.json
- Intern-S1 技术报告 Table 3：Intern-S1 83.4、Grok-4 83.3、Gemini-2.5 Pro 82.8、o3 81.6。报告正文明确该 ChemBench 指 Mirza et al. 2025 的 2,788 题版本：https://arxiv.org/html/2508.15763
- SciEvalKit（2025-12）用自己的 harness：Gemini-3-Pro 73.08、GPT-5 70.42、o3 69.81、Claude 4.5 Sonnet 69.20、GPT-5.1 63.90：https://arxiv.org/html/2512.22334
- 同一时期的模型在不同 harness 下相差约 10 个百分点，因此分数高度依赖协议。
- 论文认为文献 RAG（PaperQA2）补不上知识缺口，因为所需知识在 PubChem/GESTIS 这类数据库中：https://www.nature.com/articles/s41557-025-01815-x

**余量与饱和、污染迹象**
- 选择题部分已接近饱和（报告值 81–83%，Mini 上超过最好人类约 2 倍）。剩余弱项为 NMR 信号数、同分异构体数等结构推理题，以及知识检索类题。
- 大量题目来自公开考试和教材，存在网络可检索与预训练污染的风险。论文使用 BigBench canary。

**任务流适配**
- 可以按 subfield/keywords 排序，并留出某一主题（如 analytical chemistry）。
- 排除后只剩约 1,110 题，而且多为教材式单点知识，“经验积累”可提升的空间小，难以说明 memory 的价值。

**单遍成本（估算）**
- 范围内约 1,110 题，输入约 300 token、输出约 1.5K token，约 $26/遍；全量约 $65/遍。

**陷阱**
- 已饱和。
- 数据版本有漂移（2,788 对 2,785）。
- 解析有 LLM 回退。
- 安全题会触发拒答。
- 1,675 题按范围规则需排除。
- 不同 harness 之间分数相差约 10 分。

**结论：sanity_only**
- 理由：可作为“不退化”检查（例如证明加了 memory 之后通用化学问答不掉分），也可用来回应“为何没测 ChemBench”这类审稿意见（ChemAgent 的审稿人确实问过）。不宜用来展示提升。

---

## 4. ChemBench4K（ChemLLM 的 ChemBench，与 Jablonka 的 ChemBench 同名、但不是同一个基准）

**发表状态**
- arXiv 预印本 v1（2024-02-10）、v2（2024-04-25），无 journal-ref：https://arxiv.org/abs/2402.06852
- 检索未找到会议或期刊接收记录。第三方索引标为 “No Venue 2024”：https://awesome-llm-papers.github.io/publications/zhang2024chemllm （二手来源）

**数据与代码可得性、许可**
- HF 数据集 AI4Chem/ChemBench4K 为 MIT 许可，不需申请，最后修改于 2024-06-12（之后未更新）：https://huggingface.co/datasets/AI4Chem/ChemBench4K
- 已集成进 OpenCompass，数据集卡给出了 OpenCompass 配置路径：同上。

**规模、子任务、划分、元数据**
- 共 4,054 条：test 4,009、validation（dev）45（每个任务 5 条，作 few-shot 用）：https://datasets-server.huggingface.co/size?dataset=AI4Chem%2FChemBench4K
- 9 个任务各一个文件：Caption2mol、Mol2caption、Name_Conversion、Product_Prediction、Property_Prediction、Retrosynthesis、Solvent_Prediction、Temperature_Prediction、Yield_Prediction（数据集卡与文件列表，链接同上）。
- 题型为 4 选 1 单选，随机猜中率 25%。
- 原始数据来自 PubChem、ChEBI-20、MoleculeNet、USPTO。错误选项的来源有三种：同任务其他题的正确答案、GPT-4 生成的内容、数值题在真值附近随机采样：https://arxiv.org/pdf/2402.06852v2 （附录 B）
- 除任务名外**没有其他结构化元数据**，例如反应类别、难度等。
- 题面包含天然产物来源、药物描述（如激酶抑制剂）、“Toxic by inhalation”等毒性描述（已用 dataset-viewer 搜索核对：https://datasets-server.huggingface.co/search?dataset=AI4Chem%2FChemBench4K&config=default&split=test&query=toxic&offset=0&length=2 ）。Property_Prediction 来自 MoleculeNet，可能含生物或毒性标签。按范围规则这些都应排除。

**评分**
- OpenCompass 协议为 5-shot，取回复中的第一个大写字母作为答案，结果确定、不需要 LLM，但抽取方式较脆弱：https://huggingface.co/datasets/AI4Chem/ChemBench4K

**已发表数字**
- ChemLLM 论文的结果只以图片形式给出，正文只说“与 GPT-4 相当”：https://arxiv.org/pdf/2402.06852v2
- ChemRAG-Bench（COLM 2025）用其中 800 题，并报告了**检索基线**：GPT-4o 59.5，加 RAG 后 67.25；o1 41.63，加 RAG 后 58.38；GPT-3.5 30.5，加 RAG 后 44.5；DeepSeek-R1-distill-8B 35.38，加 RAG 后反降到 29.13。USPTO 语料对 ChemBench4K 帮助最大：https://arxiv.org/html/2505.07671
- 没有找到 2026 年前沿模型的数字。

**余量与饱和、污染迹象**
- 没有饱和，但余量缺乏效度：o1 低于 GPT-4o，检索 USPTO/PubChem 原记录就能大幅提分，说明它测的主要是数据库记忆或查找，而不是推理。
- 原始数据全部公开，污染风险高。

**任务流适配**
- 可以按 9 个任务排序或留出某个任务。
- **跨题泄漏严重**：错误选项取自同任务其他题的正确答案，记住先前题的（题，答）对，就能在后续题中排除干扰项，memory 的增益会被这种伪信号放大。

**单遍成本（估算）**
- 4,009 题，5-shot 输入约 1.5K token、输出约 1K token，约 6M 输入 + 4M 输出，约 $78/遍。

**陷阱**
- 与 Jablonka 的 ChemBench 同名，文献中常被混淆。
- 25% 猜中率。
- 干扰项来自其他题的答案，存在跨题泄漏。
- 检索可直接取得答案。
- 自 2024-06 起未维护。
- 题面含生物与毒性内容，需要排除。

**结论：avoid**
- 理由：不宜作为任何主表指标。至多可作为“检索是否在查表”的反面示例。

---

## 家族结论

1. 本家族中，严格规则评分、规模足够、出自 ML 顶会、并带有可构造无泄漏流的元数据和生成器的，只有 **MolecularIQ**（ICLR 2026）。
2. 但 MolecularIQ 没有任何闭源前沿模型的公开数字，而且计数和索引题对 RDKit 是平凡的。因此它只能在“无化学信息学工具”的协议下当主指标：
   - 学习流用 MolecularIQD 从 trainPool 生成，测试用 v0.0 的 5,111 题，流与测试按分子分组、互不相交；
   - 留出族选 synthesis/fragmentation 类别和 Bertz 1000+ 档；
   - 先用 3 个前沿 backbone 跑约 500 题试测，若准确率在约 70% 以下，再确定是否升为 headline。
3. **SUPERChem** 作 secondary：只报告 accuracy（不报告 RPF），附上 MiroThinker 的 agent 对照。它是预印本，只有 500 题，第三方分数显示 2026 年底的前沿模型已达约 80%，因此不能作 headline。
4. **ChemBench**（Nature Chem）只作 sanity 或不退化检查，需排除 toxicity_and_safety 与 chemical_preference 两部分。
5. **ChemBench4K** 不用。
6. 本家族不足以单独承担论文的 headline，应与其他家族中有程序化验证器的大规模任务组合使用。

## 与此前调研不符之处

1. shlab_chem_benchmarks.md 把“Intern-S1 83.4、Grok-4 83.3、Gemini-2.5-Pro 82.8、o3 81.6”记为 ChemBench4K 的成绩。Intern-S1 报告明确指的是 Mirza 等人的 ChemBench（2,788 题，Nature Chem），并非 ChemBench4K：https://arxiv.org/html/2508.15763
2. 调研称 SUPERChem 余量“Very large”。实际上 Seed2.0 Model Card（2026-02）已有 Gemini-3-Pro 63.2、GPT-5.2 58.0；Mercor APEX（2026-11）显示前沿模型达 75–80%，余量只能算 moderate 且在快速收窄。
3. 调研写的是“SUPERChem 500 题，GPT-5 (High) 38.5%”，但论文 Table 1 是在 SUPERChem-All（633 题，含 133 题不公开的 holdout）上测的，不是公开的 500 题。
4. 调研称 SUPERChem 的人类基线为“expert”。实际是 174 名北大大二本科生闭卷作答，题目虽由竞赛奖牌得主编写，但基线不是专家。
5. 调研称 SUPERChem 是“multi-option, multi-answer MCQ”。论文形式化定义为单一正确项、最多 26 个选项，代码支持多字母集合匹配，实际以单字母为主。调研说法不准确。
6. 调研把 SUPERChem 被 Seed-2.0 和 MiroThinker-1.7 采用标为“未核实”。现已在 Seed2.0 Model Card 和 MiroThinker 论文 Table 2 中核实，后者还给出了 agent 基线。
7. 调研未提及 SUPERChem 用 GPT-5、Gemini 2.5 Pro、DeepSeek-V3.1 做了对抗过滤，这使论文中这些模型的数字被压低。
8. 调研称 ChemBench4K“Likely saturated”。没有任何前沿模型数据支持这一点；已有数字（GPT-4o 59.5、o1 41.6，800 题）显示的是效度问题和检索泄漏，不是饱和。
9. 调研在多处列 MolecularIQ 的许可为“未核实”。实际上代码仓库都是 MIT，但 HF 数据集卡没有许可字段，所以“数据许可未写明”才是准确表述。另外，调研未提到排行榜用不公开的后继版本、只接受开放权重或免费 API 的提交，因此闭源前沿模型不会出现在官方榜上。
10. 调研把 ChemBench 写成“Saturated: top models 81.6–83.4”且不加限定。SciEvalKit 测得同期前沿模型为 63.9–73.1，分数随 harness 相差约 10 分；官方排行榜停在 Claude-3.7-Sonnet 0.658（全语料）。说它饱和要以具体协议为前提。

## 未能核实

1. OpenReview 上 MolecularIQ（RqwEzZqMFv）的论坛、审稿意见与 venueid：API 要求人机验证，未绕过。接收状态改由 ICLR 虚拟页和 proceedings PDF 确认。
2. SUPERChem 每题的字段：HF dataset-viewer 无法解析 parquet，未下载文件。因此是否有题目级的能力类别标签、Enzyme Catalysis 等生物相关题的数量、多选题的比例，都未能核实。
3. Mercor APEX 上 SUPERChem 的评测设置（纯文本还是多模态、选项是否被重排为 A–J、是否只看最终答案）：页面未说明。
4. MolecularIQ 在任何闭源前沿模型（GPT-5.x/6、Claude 4.x/5.x、Gemini 3.x）上的成绩：未找到公开数字。
5. MolecularIQ 前沿推理模型的平均输出 token 数：论文只给出对数轴图，成本估算采用 4K token 的假设。
6. ChemLLM 论文中 ChemBench4K 的各模型数值：只以图片给出，未能逐项抽取。
7. ChemBench 的 Zenodo v0.2.0 冻结版内容，以及它与 HF 版 2,785 题之间的差异：未打开 Zenodo 核对。
8. SUPERChem 修订版论文的投稿去向与最终版本号：仓库只说待对账，没有公开信息。
