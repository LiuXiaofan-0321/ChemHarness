# V_bench_mechanism：反应机理推理家族一手核查

核查日期：2026-11-25。核查对象：oMeBench、FukuyamaBench（Sets A/B/C）、MechBench / MechaVLM、ReTriP。
方法：逐一打开 arXiv abs 与 HTML 全文、GitHub 仓库页面（README、文件树、LICENSE、提交历史、评测脚本源码）、Hugging Face 数据集卡与 API 元数据、ACL Anthology（ACL 2026、EMNLP 2026 全部论文列表）以及 ICML / NeurIPS / ICLR 2026 virtual 论文列表。数据文件只读取了前 2.5–3 KB 作为预览行，没有下载任何数据包，也没有运行仓库代码。OpenReview（网页和 api2）今天要求浏览器人机验证，我没有绕过，所以凡是依赖 OpenReview 的说法都标为"未能实时核实"。
保存的页面：`/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/bench_mechanism/pages/`

范围说明：本家族四项都不含生物、药物、蛋白或毒性子集。ReTriP 论文把动机写成"drug discovery"，ACL 2026 里另有一篇 ToxReason（毒性机理），两者都与本家族的有机机理任务无关。如果后续纳入，一律排除。

---

## 1. oMeBench（含 oMeS 评分）

### 1.1 发表状态与版本
- arXiv 2510.07731 共四个版本：v1（2025-10-09）、v2（2025-10-12）、v3（2026-05-01，1 KB，标注 withdrawn）、v4（2026-09-17，2,970 KB）。当前版本是 v4。https://arxiv.org/abs/2510.07731
- v3 只是撤稿占位，评论为 "We need adjust some authorship"。v1/v2/v3 作者为 5 人（Xu、Zhang、Wang、Edwards、Ji），v4 只剩 Ruiling Xu 和 Yifan Zhang 两人，评论 "We have adjusted authorship"。https://arxiv.org/abs/2510.07731v3 ；https://arxiv.org/abs/2510.07731v1 ；https://arxiv.org/abs/2510.07731
- 结论：这是预印本，没有任何已接收的会议记录。2026-11-25 检索了 ACL 2026（6,421 篇）和 EMNLP 2026（7,070 篇）的完整论文列表，均无 oMeBench 或"organic mechanism"标题。https://aclanthology.org/events/acl-2026/ ；https://aclanthology.org/events/emnlp-2026/
- 此前调研称它是"ACL ARR 2026 May 投稿（E9BhPTNIG1）"。OpenReview 今天要求人机验证，我无法核实。间接佐证：GitHub 最后一次提交在 2026-05-27，README 写着 "Citation metadata is intentionally omitted for anonymous review"，与 5 月匿名送审吻合。https://github.com/skylarkie/oMeBench/commits/main ；https://raw.githubusercontent.com/skylarkie/oMeBench/main/README.md
- 它不是 NeurIPS / ICML / ICLR 论文，ICML/NeurIPS/ICLR 2026 列表中也未出现。https://icml.cc/virtual/2026/papers.html ；https://neurips.cc/virtual/2026/papers.html ；https://iclr.cc/virtual/2026/papers.html

### 1.2 数据与代码可得性、许可
- v2 给出的仓库是 https://github.com/skylarkie/oMeBench 。v4 改成匿名链接 https://anonymous.4open.science/r/oMeBench-E28D ，今天访问返回 HTTP 410 `repository_expired`，已失效。https://arxiv.org/html/2510.07731v2 ；https://arxiv.org/html/2510.07731v4
- GitHub 仓库公开，共 5 次提交（2025-10-06 至 2026-05-27），根目录 LICENSE 为 MIT（"Copyright (c) 2025 Anonymous Authors"）。没有单独的数据许可，MIT 字面上只覆盖 "Software"。https://github.com/skylarkie/oMeBench ；https://raw.githubusercontent.com/skylarkie/oMeBench/main/LICENSE
- `data/` 下有 oMe_Gold.json（249,708 B）、oMe_Template.json（404,181 B）和 oMe_Silver.jsonl（5,252,048 B）。https://github.com/skylarkie/oMeBench/tree/main/data
- 评测代码 `scripts/run.py` 只支持本地或 HF Transformers 模型，没有任何 API 客户端。它以 temperature 0.7 采样单个输出，max_new_tokens 为 2048，所以用 API 模型必须自己写调用层。仓库里也没有 DRFP 检索 ICL 的脚本，论文中的 ICL-DRFP 结果无法直接复现。https://raw.githubusercontent.com/skylarkie/oMeBench/main/scripts/run.py
- README 和论文的 Silver 规模不一致：README 写 2,493 条反应 / 10,541 步，论文 Table 2 写 2,508 / 10,619。https://raw.githubusercontent.com/skylarkie/oMeBench/main/README.md ；https://arxiv.org/html/2510.07731v4

### 1.3 规模、子任务、划分、元数据
- 三个子集（v4 Table 2）。真正用来评测的只有 oMe-Gold：196 条反应、858 步、8 个 type、30 个 subtype。oMe-Template 有 167 条 / 722 步，表中注明 "Expert-curated templates abstracted from oMe-Gold"。oMe-Silver 有 2,508 / 10,619，注明 "Automatically expanded from oMe-Template"。https://arxiv.org/html/2510.07731v4
- 摘要里的 "over 10,000 annotated mechanistic steps" 主要来自 Silver（训练用），评测集只有 858 步。https://arxiv.org/abs/2510.07731
- 难度：Easy 约 20%，Medium 约 70%，Hard 约 10%（按比例推算 Hard 约 20 条）。196 条中有 189 条在 Gemini-2.5-Pro 抽取后需要人工修正。https://arxiv.org/html/2510.07731v4
- 没有官方 train/dev/test 划分，也没有时间划分或模板划分。Gold 就是测试集，Template/Silver 被作者用作训练和 ICL 池。
- 每条数据的字段（预览行）：`reaction_id`（如 NR-001）、`level`（easy/medium/hard）、`name`（命名反应名，如 "Base-catalyzed Aldol addition"）、`reactants_smiles`、`products_smiles`、`conditions`，以及逐步的 `type`、`subtype`、`intermediate_smiles`、`step_weight`。这些都可以直接用作记忆键或用来划分 held-out 家族，比如按 8 个 type 或按命名反应族划分。https://raw.githubusercontent.com/skylarkie/oMeBench/main/data/oMe_Gold.json （前 2.5 KB）
- 模板泄漏在数据层面得到直接证实。Template 中的 `reaction_id` "NR-001" 与 Gold 的 NR-001 同名、同步骤类型序列；Silver 的 ID 形如 "NR-001_1-C1CCCCC1_2-S(=O)(=O)C"，即同一模板换 R 基。也就是说，每条 Gold 都能通过 ID 前缀找到对应的模板和约 15 条 Silver 同族实例。https://raw.githubusercontent.com/skylarkie/oMeBench/main/data/oMe_Template.json ；https://raw.githubusercontent.com/skylarkie/oMeBench/main/data/oMe_Silver.jsonl （均为前 2.5 KB）
- 作者做的去污染只有两项：剔除与 Gold 精确相同的 SMILES，以及做反应级 Morgan 指纹最近邻检查（最大 Tanimoto 0.7969，同属 Horner–Wadsworth–Emmons 反应）。作者自己也承认同一机理类之间的相似是预期之中的。https://arxiv.org/html/2510.07731v4 （App. B.4）
- Gold 内部也有近重复。比如 NR-001（碱催化 aldol）和 NR-002（酸催化 aldol）的反应物与产物完全相同，只是条件和机理不同。https://raw.githubusercontent.com/skylarkie/oMeBench/main/data/oMe_Gold.json

### 1.4 评分
- oMeS 是确定性的、基于规则的评分，不用 LLM 裁判。论文明确说设计它是为了规避 "unreliable LLM-as-judge"。流程是：先用加权 Needleman–Wunsch 把预测步骤与金标准步骤对齐，再算四个指标。V 是 RDKit 可解析的比例。L 是 subtype 一致率。S_tot 要求 subtype 和中间体规范 SMILES 都完全一致，按步骤权重求和。S_part 用 Morgan 指纹 Tanimoto 乘以 subtype 一致性，并设阈值 τ。https://arxiv.org/html/2510.07731v4
- 代码实现：`TAU = 0.60`，规范 SMILES 用 RDKit `MolToSmiles(canonical=True)`。https://raw.githubusercontent.com/skylarkie/oMeBench/main/scripts/utils_eval.py
- 步骤权重由专家手工设定（type 基础权重 × subtype 修正 × 位置修正 + 结构加分，范围截断在 [0.5, 6.0] 后归一化），所以分数依赖这套手工权重。https://arxiv.org/html/2510.07731v4 （App. C）
- 提示词只给出反应物、产物和条件，不给命名反应名。https://raw.githubusercontent.com/skylarkie/oMeBench/main/prompts/default.txt
- 生成端在代码里是 temperature 0.7 采样，所以虽然评分是确定的，整体结果仍有随机性，需要多个 seed。

### 1.5 已发表数值（v4 Table 3，"common one-shot prompting setup"）
- 总分 S_tot / S_part：Gemini-3.1-Pro-Preview 47.6 / 51.3（Hard 32.6）；GPT-5.5 42.6 / 48.2（Hard 25.3）；DeepSeek-V4-Pro 41.4；Gemini-2.5-Pro 34.9（Hard 16.6）；DeepSeek-V4-Flash 30.8；Claude-Opus-4.7 29.1（Hard 11.1）；Claude-Sonnet-4.6 25.4；GPT-OSS-20B 12.9；ChemDFM-8B 0.0。https://arxiv.org/html/2510.07731v4
- v4 中开源模型和领域模型各行、以及 Gemini-2.5-Pro 一行，与 v2 的数字逐位相同，可见 v4 是在旧表上追加了 2026 年的前沿模型。v2 的最高分是 Gemini-2.5-Pro 34.9，GPT-5 23.6，o3 24.0。https://arxiv.org/html/2510.07731v2
- 检索基线（这正是新方法要对比的数字）：从 Silver 按 DRFP 相似度取 3 个样例做 ICL（v4 Table 18）。Gemini-3.1-Pro 69.9（+22.3，Hard 61.9），GPT-5.5 65.0（+22.4，Hard 55.0），Claude-Opus-4.7 55.1（+26.0，Hard 50.8，+39.7），Claude-Sonnet-4.6 55.1（+29.7）。随机取样例（ICL-Random，Table 19，只测了旧模型）只带来 -0.6 到 +2.9 的变化。https://arxiv.org/html/2510.07731v4
- 微调：Qwen-3-4B 在 Silver 上 SFT 后，作者称与 Claude-Sonnet-4.6 相当（Tab. 20）。https://arxiv.org/html/2510.07731v4
- 没有人类基线，也没有找到任何 agent 或记忆系统的结果。

### 1.6 余量、饱和与污染
- 零样例（one-shot）条件下余量很大，最高 47.6，Hard 最高 32.6。但同模板检索就能把最高分推到约 70、Hard 约 62。换句话说，余量中相当大一部分是"能不能拿到同模板样例"，而不是推理能力本身。
- 污染风险高。Gold 来自教科书和命名反应资料（Grossman、Kürti–Czakó 等），大多是经典命名反应，比如 aldol 和 Nazarov，机理在网上随处可查。https://arxiv.org/html/2510.07731v4 （§3.1）

### 1.7 任务流适用性
- 可行的排序与留出方式：按命名反应族或主导步骤 type（8 类）给 196 条 Gold 分组，留出 pericyclic、rearrangement、radical 三类最难的族，记忆只来自前面出现过的族。同一命名反应族的所有 Gold 条目（如 NR-001/NR-002）必须放在同一折。
- 泄漏控制：外部记忆池或检索池中一律禁止出现与 held-out Gold 同 `reaction_id` 前缀的 Template/Silver 条目。否则审稿人会把 +22 到 +30 的提升直接归因于模板泄漏。
- 统计功效有限。196 条的单系统标准误约 3 个点（按每题得分 sd≈0.4 估算）；Hard 约 20 条，标准误约 9 个点；单个 held-out 家族往往只有 10 到 40 条。

### 1.8 单次全量成本（假设）
- 假设每题输入约 2k token，输出约 8k token（推理模型的思考加上 JSON），196 题合计约 0.4M 输入、1.6M 输出。按假设单价每百万输入 2–5 美元、输出 10–25 美元，单次调用全量约 17–42 美元。
- 带检索和反思的 harness 每题按 4 次调用、额外 6k 上下文估算，约 100–200 美元一遍。3 个骨干 × 3 个 seed × 约 6 种配置共 54 遍，约 5k–11k 美元。单价请替换为实际报价。

### 1.9 陷阱
- 预印本，没有接收记录。作者从 5 人改为 2 人，中间有一个撤稿版本，v4 指向的匿名仓库已经过期。
- 测试集与训练池共享模板，这已在数据层面证实。
- 评测集小（196 条）。
- README 与论文的 Silver 规模不一致。
- v4 正文 §5.1 说基线是 one-shot，但 Table 19 又称 "zero-shot baseline"，同一篇论文自相矛盾。Table 18 的表头写着 "Hypothetical and SOTA Frontier Models"，图注里有 "(Assumed definitions)"，看起来是生成式写作的残留。
- 官方代码不支持 API 模型，也没有发布 ICL 检索脚本。

### 1.10 结论：secondary
数据开放，许可为 MIT，评分确定性强，元数据丰富，余量也大。但它不是 NeurIPS、ICML 或 ICLR 的基准，评测集小，测试与训练模板共享，版本和作者变动不稳定，撑不起 headline。可以作为补充表，前提是固定 commit（2026-05-27），按 reaction_id 前缀和命名反应族做留出，并报告去掉同模板条目后的记忆增益。

---

## 2. FukuyamaBench（"Learning Mechanistic Reasoning for Chemical Reactions with Large Language Models"）

### 2.1 发表状态与版本
- arXiv 2607.12771：v1 在 2026-07-14，v2 在 2026-07-16，当前为 v2。作者 Dang、Tang、Wang、Li（匹兹堡大学、佛罗里达大学）。没有期刊或会议备注。https://arxiv.org/abs/2607.12771
- 在 ICML / NeurIPS / ICLR 2026、ACL 2026、EMNLP 2026 的完整论文列表里都没有找到该标题。https://icml.cc/virtual/2026/papers.html ；https://neurips.cc/virtual/2026/papers.html ；https://iclr.cc/virtual/2026/papers.html ；https://aclanthology.org/events/acl-2026/ ；https://aclanthology.org/events/emnlp-2026/
- 结论：预印本。论文版式里有 "Supporting Information" 和 "Corresponding Author"，像是投往 ACS 类期刊。HF 卡里的复现命令引用了 `rebuttal/new_figures/...` 路径，说明它曾在某处送审。https://arxiv.org/html/2607.12771v2 ；https://huggingface.co/datasets/Haocheng1/mech-infer-train-v1

### 2.2 数据与代码可得性、许可
- 仓库 https://github.com/HaCTang/ReactionMechanismReasoning 公开，Apache-2.0，共 11 次提交。`fukuyama_bench/mechanisms/` 下有 319 个案例目录，A=78、B=131、C=110，其中含 B027_a/_b、B029_a/_b、B111_a/_b、C032_a/_b 等子题。每个目录有 mechanism.json、rxn.json、mapped_rxn.json、ckpt.txt，不含图片。https://github.com/HaCTang/ReactionMechanismReasoning/tree/main/fukuyama_bench/mechanisms ；https://raw.githubusercontent.com/HaCTang/ReactionMechanismReasoning/main/fukuyama_bench/README.md
- 论文声明 "The code and dataset is released under the Apache License 2.0"。https://arxiv.org/html/2607.12771v2 （§8）
- 许可存在疑点。题目来自 The Society of Synthetic Organic Chemistry, Japan 2005 年出版的 *Advanced Organic Reaction Mechanism* 习题书（含答案）。仓库自称 Apache-2.0，但衍生自受版权保护的书籍，再分发和引用的合规性没有说明。https://arxiv.org/html/2607.12771v2 （§3.1）
- 训练集在 HF：Haocheng1/mech-infer-train-v1，非 gated，创建于 2026-05-29。顶层卡片没有 YAML 许可字段，multistep 子目录卡片写 cc-by-4.0。https://huggingface.co/api/datasets/Haocheng1/mech-infer-train-v1 ；https://huggingface.co/datasets/Haocheng1/mech-infer-train-v1/raw/main/mech_infer_train_multistep/README.md
- 版本不稳：论文说结果对应 commit 7c1cb69，但公开历史里找不到这个提交（历史疑似被重写）。2026-11-18 到 11-23 之间连续合并了评分修复："Fix checkpoint matching to require labeled intermediates, not any subset"、"restore the pointer on a failed search" 和 "avg_best_checkpoint_accuracy"。论文数字很可能是用修复前较宽松的匹配器算出来的。https://github.com/HaCTang/ReactionMechanismReasoning/commits

### 2.3 规模、子任务、划分、元数据
- 319 道题，1,997 个基元步骤。Set A 是基础题，Set B 是研究生水平，Set C 来自真实实验室的研究问题。https://arxiv.org/html/2607.12771v2
- 三个任务：Step-wise Only（给当前中间体和条件，预测下一个中间体）、Pathway-only（给起点、终点和条件，补全中间体）、Pathway & Product（只给起点和条件，同时预测路径和产物）。https://arxiv.org/html/2607.12771v2 （§3.1）
- 构建方式：RxnIM 抽取反应，Gemini-3-Pro 辅助转写机理，专家校正，RDKit 检查每步的原子和电子守恒，RxnMapper 做原子映射。Gemini 的解析准确率为 A 63/78、B 76/131、C 34/110，其余由专家修正。https://arxiv.org/html/2607.12771v2 （App. A.1）
- 元数据：每个物种带 `label`（substrate / reagent / intermediate / product 等）、`electron_number` 和 `charge`；条件带 `role`（reagent / solvent / temperature）和 `reaction_step`；另有原子映射和检查点。https://raw.githubusercontent.com/HaCTang/ReactionMechanismReasoning/main/fukuyama_bench/mechanisms/A001/mechanism.json （前 3 KB）
- 逐步的反应类别（Proton Transfer、Addition 等）出现在论文 Table 5 和 HF 汇总 CSV 中，但在 A001 的 mechanism.json 预览里没有看到 type 字段。要按类别做 held-out，可能得自己标注或从作者流程中复现。
- 没有 train/dev/test 划分，整个集合都是测试集；唯一天然的分层是 A/B/C。

### 2.4 评分
- 确定性规则评分，不用 LLM 裁判。用 RDKit 把 SMILES 规范化成集合，逐检查点匹配。默认模式是 label-aware：一步算对，当且仅当预测集合 P 满足 R ⊆ P ⊆ G，其中 R 是该步必需的中间体或产物，G 是金标准产物全集。`--strict` 模式要求 P 与 G 完全相等。https://raw.githubusercontent.com/HaCTang/ReactionMechanismReasoning/main/eval/matching.py ；https://raw.githubusercontent.com/HaCTang/ReactionMechanismReasoning/main/README.md
- 指标是 exact pathway match 的无偏 pass@k（k=1,3,5,8），每题采样 n 条，README 示例用 `--sample_size 8`。推理脚本内置 GPT-5 和 Gemini-3.0-Pro 的 API 调用，默认 temperature 0.7。https://arxiv.org/html/2607.12771v2 （§4.2）；https://raw.githubusercontent.com/HaCTang/ReactionMechanismReasoning/main/eval/run_infer_pathway.py
- 作者承认 exact match 可能低估化学上合理的其他路径。https://arxiv.org/html/2607.12771v2 （Limitations）

### 2.5 已发表数值
- Pathway & Product Top-1 / Top-8（Table 2）。Set A：Gemini-3.0-Pro 22.3 / 39.7，GPT-5 10.0 / 19.2，Qwen3-235B-A22B 9.8 / 20.5，作者微调的 Qwen3-30B-A3B（SFT+GSPO）8.3 / 15.4，FlowER 5.1 / 6.4。Set B：Gemini 7.8 / 13.7，GPT-5 4.3 / 6.9。Set C：Gemini 1.0 / 1.8，其余模型不超过 0.9。https://arxiv.org/html/2607.12771v2
- Pathway-only Top-1（Table 3），A/B/C 依次为：Gemini-3.0-Pro 44.9 / 20.6 / 4.5，GPT-5 21.8 / 4.6 / 0.0。Step-wise Top-1（Table 4）：Gemini 49.8 / 42.9 / 32.7，GPT-5 34.5 / 24.3 / 17.7，FlowER 19.7 / 13.2 / 10.7。https://arxiv.org/html/2607.12771v2
- 论文正文说 "On Set B ... all models fall below 5% on both tasks"，与它自己的 Table 2（7.8%）和 Table 3（20.6%）矛盾。https://arxiv.org/html/2607.12771v2 （§4.2）
- 第三方结果：MechaVLM 在 FukuyamaBench 上做零样本迁移，用的是 FlowER 式 beam 指标。FlowER 训练、open-book 检索时 Step / Pathway Top-1 为 27.14 / 8.15，与上面的 pass@k 口径不能直接比较。https://arxiv.org/html/2609.33608v1 （Table 2）
- 所有前沿模型都是 2025 年的版本（GPT-5、Gemini-3.0-Pro），没有 2026 年的前沿模型，也没有人类基线、agent 或记忆系统的结果。

### 2.6 余量、饱和与污染
- 余量很大，Set A 最高 22.3%。但 Set C 约 1%，Set B 约 8%，B 和 C 接近地板，提升很难达到统计显著。
- 习题书出版于 2005 年，A/B 两套被当作化学奥赛教材，答案部分可能已进入预训练语料。论文没有做污染分析。https://arxiv.org/html/2607.12771v2 （§3.1）
- 跨基准重叠：HF 卡称有 1,103 条训练反应因 "real oMe/PMechDB↔FukuyamaBench substrate overlaps" 被剔除，说明 oMe 与 FukuyamaBench 共用部分底物。https://huggingface.co/datasets/Haocheng1/mech-infer-train-v1/raw/main/README.md
- 公开训练集里有一个 `mech_infer_train_singlestep/unlabeled_bc_similar_complete_gt_0p7` 文件，它的汇总 CSV 按 "benchmark_split"（B/C）× reaction_type 列出 n_reactions，mean_best_similarity 多为 1.0。文件名和字段都表明这是按与 Set B/C 的相似度大于 0.7 挑出来的单步反应，与卡片里"指纹只用于排除"的说法相冲突。具体含义未能完全确认，但任何把该 HF 数据集当作记忆或检索池的做法都可能直接泄漏 B/C。https://huggingface.co/datasets/Haocheng1/mech-infer-train-v1/resolve/main/mech_infer_train_singlestep/unlabeled_bc_similar_complete_gt_0p7_summary.csv （前 1.5 KB）

### 2.7 任务流适用性
- 天然的课程顺序是 A → B → C：先在 A 上积累经验，再在 B 上测迁移，C 只作压力测试。也可以在 A、B 内部按题号随机排序，留出 C。同一题的子题（_a/_b）必须放在同一位置。
- 它的来源（习题书）和格式都与 oMeBench 不同，适合作为跨来源的留出目标：记忆在 oMeBench 或其他语料上积累，在 FukuyamaBench 上测试。前提是用 InChIKey 加 Tanimoto 做跨集去污染，作者用的阈值是 0.7、至少 8 个重原子。
- 统计功效：Set A 共 78 题，在 22% 左右时单系统标准误约 4.7 个点；Set B 在 8% 左右时约 2.4 个点；Set C 基本没有信号。

### 2.8 单次全量成本（假设）
- Pathway & Product 任务若 n=1：319 × (约 2k 输入 + 约 8k 输出) ≈ 0.64M 输入 + 2.6M 输出，按假设单价约 27–65 美元。若按论文用 n=8 算 pass@8，约 220–520 美元。
- Step-wise 任务共 1,997 次调用，约 3M 输入 + 8M 输出，约 86–215 美元。
- 一个骨干跑完三个任务、n=8，约 0.5k–1k 美元。整个协议应只用 Pathway & Product 加 pass@1（n 取 1–3）。

### 2.9 陷阱
- 预印本。
- 评分代码在 2026-11 刚修改过，论文引用的 commit 不在公开历史里，必须固定当前 commit，并自己重跑所有基线。
- 源书版权存疑。
- B/C 处于地板效应区。
- 公开训练集含有疑似按 B/C 相似度选出的文件。
- 正文与表格自相矛盾（"below 5%"）。
- 子题共享反应。

### 2.10 结论：secondary
数据和评分都公开，评分确定，难度高，又与 oMeBench 来源不同，很适合作为留出迁移的目标集。但它是预印本，题量小，版本刚变过，许可也有疑点，不宜单独承担 headline。建议主要用 Set A 加 Set B，固定 commit，同时报告 strict 和默认两种口径。

---

## 3. MechBench（MechaVLM 论文，"Learning Transferable Reaction Mechanisms from Visual Chemical Knowledge"）

### 3.1 发表状态与版本
- arXiv 2609.33608 v1，2026-09-27，作者 Yuan 等 7 人，abs 页没有会议备注。https://arxiv.org/abs/2609.33608
- 此前调研称它是 ICLR 2027 投稿（forum 7EkDxCbiuO）。OpenReview 今天需要人机验证，我无法实时核实。前一次会话缓存的 OpenReview 记录显示 venue 为 "ICLR 2027 Conference Submission"，venueid 为 ICLR.cc/2027/Conference/Submission，与此一致。ICLR 2027 尚未出决定，因此状态是"在审 / 预印本"。https://openreview.net/forum?id=7EkDxCbiuO （未能打开）

### 3.2 数据与代码可得性
- 未发布。论文原文："Codes and benchmarks will be released."，伦理声明里说 "any release will respect applicable copyright and licensing restrictions"。https://arxiv.org/html/2609.33608v1
- 在 HF 上搜索 "MechBench" 只找到无关的 LoYoT/mechbench-36（一个 3D 生成基准，CC-BY-4.0），存在重名问题。搜 "MechaVLM" 没有任何结果。GitHub 搜索今天返回 429（限流），没能完成检索。https://huggingface.co/api/datasets?search=MechBench ；https://huggingface.co/datasets/LoYoT/mechbench-36

### 3.3 规模、来源与元数据
- 2,184 条完整机理路径、9,146 个基元步骤，来自 417 篇 2000–2019 年的 JACS、JOC 和 Organic Letters 论文正文中的机理图。转写由 GPT-6-Astra 辅助，原子映射用 RxnMapper，三位专家对照原图核验。它只用于评测，没有划分。https://arxiv.org/html/2609.33608v1 （§4、App. A）
- 每条记录带 DOI 级来源，因此理论上可以按年份做时间划分。但 2000–2019 年的文献全部早于各前沿模型的训练截止时间。是否有反应类别标签，论文没有说明。

### 3.4 评分与数值
- 采用 FlowER 的 Top-k step accuracy 和 Top-k pathway accuracy（k=1,5），基于 beam 精确匹配，属于确定性评分。https://arxiv.org/html/2609.33608v1 （§4 Metrics）
- 已发表的最好结果来自 MechaVLM（3B VLM），FlowER 训练、open-book 检索 70,384 张文献机理图时，Step / Pathway Top-1 为 12.72 / 2.52。最强 closed-book 结果是 9.59 / 1.56。基线包括 ChemVLR-8B、TinyChemVL、ChemVLM、FlowER、DeepMech 等专用模型。https://arxiv.org/html/2609.33608v1 （Table 2）
- 没有任何通用前沿 LLM（GPT、Claude、Gemini）在 MechBench 上的数字，也没有人类基线和 agent 结果。

### 3.5 其余事项
- 任务流：数据未发布，无法实施。
- 成本：无法估算。按规模推算，一次全量约为 oMeBench 的 11 倍。
- 陷阱：未发布；ACS 图片版权可能限制发布；与 3D 基准重名；评测接口面向专用模型（beam、电子编辑），要用于 LLM 需另外设计输出格式。

### 3.6 结论：avoid（作为基准）
距离截稿只剩 8 周，数据尚未发布，因此不能作为评测集使用。MechaVLM 本身是"检索先例 + 守恒解码"路线上需要在相关工作中区分的竞争方法。如果 2026-12 内发布，可以重新评估作为 case_study。

---

## 4. ReTriP（"Reinforced Reasoning for End-to-End Retrosynthetic Planning"）

### 4.1 事实
- arXiv 2603.29723 v1，2026-03-31，作者 Zuo、Fan、Luo、Nie，没有会议备注。在 ICML / NeurIPS / ICLR 2026、ACL 2026、EMNLP 2026 列表中均未找到。https://arxiv.org/abs/2603.29723 ；https://icml.cc/virtual/2026/papers.html ；https://neurips.cc/virtual/2026/papers.html ；https://aclanthology.org/events/emnlp-2026/
- 它不是反应机理基准，而是一个多步逆合成规划方法：基于 BioMedGPT-Mol（Qwen3-8B），先做 CoT 蒸馏，再用 GRPO/DAPO 做 RLVR。评测在 RetroBench 上进行。https://arxiv.org/html/2603.29723v1
- 论文没有代码或模型发布声明，全文检索不到任何 GitHub 链接。https://arxiv.org/html/2603.29723v1
- RetroBench 出自 FusionRetro（Liu et al., ICML 2023，PMLR 第 22028–22041 页），源于 USPTO-full，规模为 46,458 / 5,803 / 5,838 个训练 / 验证 / 测试目标分子，路线深度 2–13，约 75% 的测试样本深度不超过 3。评分是集合级精确匹配：预测的起始原料集合必须与参考集合完全一致，且深度不超过参考深度。属于确定性评分。https://arxiv.org/html/2603.29723v1 ；https://github.com/SongtaoLiu0823/FusionRetro （数据 JSON 在仓库根目录，根目录未见 LICENSE）
- 数值：ReTriP Top-1 45.5（16 次 TTA，单次 39.7），上一代最好的 RetroInText + Retro*-0 为 42.1。通用 LLM 在单次设置下几乎都失败：DeepSeek-V3.2 1.9，GLM-5 1.8，Qwen3.5-397B 1.6，Kimi-K2.5 1.0。原因之一是对 RetroBench 的起始原料定义不熟悉。https://arxiv.org/html/2603.29723v1 （Table 1、Table 3）
- 成本：5,838 × (约 2k 输入 + 约 6k 输出) ≈ 12M 输入 + 35M 输出，按假设单价约 400–940 美元一遍。

### 4.2 结论：avoid（本家族）
ReTriP 被错误地归进了机理家族。它是一个方法，没有发布代码，也不是基准。真正的基准 RetroBench 属于逆合成家族。对冻结 API 模型而言，RetroBench 处于地板区（不到 2%），而且成绩依赖特定的库存定义，应留给合成家族的核查去判断。

---

## 5. 附：本次发现、此前调研未列入的同族工作（只作相关工作，不是 LLM 基准）
- MechParser：NeurIPS 2026 主会论文，把机理图解析成 SM-SMARTS，代码、权重和数据在 https://github.com/CYF2000127/MechParser 。缓存的 OpenReview 记录标注为 spotlight。https://neurips.cc/virtual/2026/poster/151799
- Electron Bookkeeping Transformer（Bookkeeper）：NeurIPS 2026 主会论文，电子级轨迹生成，守恒由构造保证。https://neurips.cc/virtual/2026/poster/151985
- 两者都是专用模型或解析工具，不是供 API LLM 做推理评测的基准。但它们说明"守恒约束下的机理生成"已经有 NeurIPS 级别的先例，需要在 related work 中加以区分。

---

## 家族结论

本家族没有任何一个基准能承担 ICML 论文的 headline 数字。oMeBench 和 FukuyamaBench 都是预印本，不属于 NeurIPS、ICML 或 ICLR；MechBench 数据未发布；ReTriP 是逆合成方法而不是机理基准。

机理推理可以作为可过程验证的辅助家族，放在 secondary 位置：
- 用 oMeBench Gold（固定 2026-05-27 的 commit）做流内评测，按命名反应族或步骤 type 做留出。所有记忆池和检索池都必须剔除与留出 Gold 同 `reaction_id` 前缀的 Template/Silver 条目，并把"同模板 DRFP-ICL"（v4 中约 65–70）列为必须超越的强基线，同时报告去掉同模板条目后的增益。
- 用 FukuyamaBench 的 Set A 和 Set B 做跨来源迁移的留出目标（固定当前 commit，报告 strict 与默认两种口径，所有基线自己重跑，并对 oMe 来源的记忆做 InChIKey 加 Tanimoto 去污染）。Set C 只作压力测试。
- headline 指标应来自其他家族中已在 NeurIPS、ICML 或 ICLR 发表的基准。

## 与此前调研不符之处

1. "oMeBench 有 Sep 2026 的 v4，较新的版本被撤回"：准确说法是 v3（2026-05-01）是撤稿占位（"We need adjust some authorship"），v4 是当前完整版本，且作者从 5 人变为 2 人。原调研的检查员已部分更正。https://arxiv.org/abs/2510.07731v3
2. 调研多处把 oMeBench v4 的 47.6 称为 "zero-shot"。v4 §5.1 写的是 "common one-shot prompting setup"，只有 Table 19 自称 zero-shot，论文内部就不一致。https://arxiv.org/html/2510.07731v4
3. bench_chem_llm.md 把 "o3 24.0、GPT-5 23.6" 列为 v4 榜单成员。这两个数字是 v1/v2 主表的数字，v4 主表（Table 3）里已经没有 GPT-5 和 o3，它们只出现在 v4 附录的 Table 8 和 Table 19。https://arxiv.org/html/2510.07731v2 ；https://arxiv.org/html/2510.07731v4
4. 多处把 oMeBench 的规模写成 ">10k steps"，暗示这是评测规模。实际评测集 oMe-Gold 只有 196 条反应、858 步，10k 步来自训练用的 Silver。https://arxiv.org/html/2510.07731v4 （Table 2）
5. "Silver 由测试集模板派生"在数据层面得到证实，且比调研所说更直接：Template 被明确写成 "abstracted from oMe-Gold"，三个文件共用 `reaction_id`（NR-001 → NR-001_…）。Gold 内部也有反应物和产物完全相同的近重复（NR-001/NR-002）。https://raw.githubusercontent.com/skylarkie/oMeBench/main/data/oMe_Template.json
6. bench_synthesis.md 和 chem_oracles_tools.md 把 "FukuyamaBench 8.3% exact pathway" 当作该基准的天花板或"最佳模型"。8.3% 只是作者微调的 Qwen3-30B-A3B 的成绩，同一张表里 Gemini-3.0-Pro 在 Set A 上是 22.3%。https://arxiv.org/html/2607.12771v2 （Table 2）
7. "FukuyamaBench B/C 所有模型都低于 5%"的源头是论文正文本身，但它与论文自己的 Table 2（B 7.8%）和 Table 3（B 20.6%）矛盾。调研后来的更正方向正确。https://arxiv.org/html/2607.12771v2
8. 任务把 ReTriP 列为机理基准，这是错的。ReTriP 是逆合成规划方法（RLVR），评测在 RetroBench（FusionRetro，ICML 2023）上，也没有发布代码。https://arxiv.org/html/2603.29723v1
9. 调研把 MechBench 当作"第二个可用的机理基准"，但论文明确写着 "Codes and benchmarks will be released"，目前没有发布。https://arxiv.org/html/2609.33608v1
10. 调研没有提到两件影响复现的事：FukuyamaBench 的评分代码在 2026-11-18 到 11-23 被修改，论文引用的 commit 7c1cb69 不在公开历史里；公开的 HF 训练集含有按 Set B/C 相似度挑出的单步文件。https://github.com/HaCTang/ReactionMechanismReasoning/commits ；https://huggingface.co/datasets/Haocheng1/mech-infer-train-v1

## 未能核实

1. oMeBench 的 ACL ARR 2026 May 投稿记录（OpenReview E9BhPTNIG1）：OpenReview 网页和 api2 都要求人机验证，没有绕过。
2. MechaVLM 的 ICLR 2027 投稿状态，以及是否已有审稿意见或已撤稿（forum 7EkDxCbiuO）：原因同上，只看到前一会话缓存的记录。
3. MechaVLM / MechBench 是否已有 GitHub 仓库：GitHub 搜索返回 429。
4. FukuyamaBench `unlabeled_bc_similar_complete_gt_0p7` 文件的确切构造方式，以及它是否用于论文报告的模型：只读了汇总 CSV 的前 1.5 KB。
5. FukuyamaBench 论文数字在修复后的匹配器（2026-11）下是否会变化：没有运行代码。
6. oMeBench Gold 中 easy/medium/hard 的确切条数，以及各 type 的分布：只读了预览行，没有下载全文件。
7. 两个基准源材料（教科书、Fukuyama 习题书）的版权和再分发许可。
8. 2026 年的前沿模型（如 GPT-5.5、Gemini-3.1-Pro、Claude-Opus-4.7）在 FukuyamaBench 上的成绩：论文只测了 GPT-5 和 Gemini-3.0-Pro。
9. FusionRetro / RetroBench 仓库的许可：根目录未见 LICENSE。
