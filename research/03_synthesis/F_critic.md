# F. 完整性批评者的结论（结构化输出原样落盘）

## 总评

这套调研在 venue 覆盖、ICML 2027 规则、同名与直接竞争者、泄漏与对照清单上做得很扎实，作为"不要踩哪些坑"的依据已经够用。但要直接拿去冻结方法还不够，原因有三。第一，两个候选 headline（RxnOptBench、MolecularIQ）都没有在现行协议下（v0.2.6、开启思考、闭源 2026 前沿模型）测过余量。首选杠杆"学习先例键粒度"依赖 DianShi 未发布的 2.71M 语料；换成公开 USPTO 语料后，标准检索只有 24.13，不检索是 22.85，oracle 余量是否还在，没有人测过。第二，几条"仍开放"的主张（O2 学检索什么、O5 测试期轨道一致、O9 学习升级保真度、O12 成本随记忆下降、O1 化学验证器准入）都没有对照经典 ML 和化学 ML 的先行工作：learned demonstration retrieval、test-time SMILES augmentation、multi-fidelity BO 与 cascades。其中 O12 和 O1 已被语料内部的证据削弱，分别是 REINS，以及 ZeoAgent、Triage-PiEvo。第三，B、C、E 对核心机制的排序和 M 编号互相冲突。4 份 addendum 和 4 个 V 文件没有并入 A 的排序；母项目 ECNU-MEL/catalysis-research-platform 完全没有读；团队的预算、算力和互审资格也不清楚。建议 W1 先完成余量试点、公开语料上的 oracle 余量重建，以及定向的先行工作补查，再在 W2 冻结唯一的命名机制。

## 仍缺的部分

- **[high]** headline bench 在现行协议下的余量实测：RxnOptBench v0.2.6-target-policy 开思考，用 2026 前沿闭源模型；MolecularIQ 闭源前沿模型在无工具协议下的成绩；ChemCoTBench V1 反应四类用 2026 年模型的成绩
  - 为什么重要：A/B/E 引用的 48.6/36.8/16.1 是 v0.2.4、reasoning none、2048 token 的历史快照。MolecularIQ 的 47.5 只是 38 个开源模型中的最好成绩，ChemCoTBench V1 的数字来自 2025 年模型。如果前沿模型开思考后已接近天花板，整篇的主表就失去了余量。A 自己也给出"无工具准确率低于约 70% 才升为 headline"的门槛，但还没有任何数据
  - 怎么补：W1 在 RxnOptBench（每表 1 题，约 1,100 题）、MolecularIQ（约 500 题）、ChemCoTBench V1 反应子集上，用 3 个 backbone（含 1 个开源）各跑 1 个 seed 的无记忆基线，记录准确率、token 和成本，并按 A 的 70% 规则决定 headline；结果写进 03_synthesis 新增的 pilot 文件
- **[high]** 公开语料上重建 Reaction precedents 的四个参照点（不检索 / 标准 ECFP / 参考类别限定 / 参考模板限定），并为 RxnOptBench 指定一个合法的外部检索语料、估计其覆盖率
  - 为什么重要：B 的 #1 机会（product 1500）和 D 的 G1 都建立在 DianShi 语料上的 38–47 pp oracle 余量之上，而这份语料没有发布。换成 USPTO 语料后，gemini 只有 24.13，比不检索高约 1 分；Test-2025 的 2025 年专利也不在公开 USPTO 的覆盖范围内。RxnOptBench 的孪生先例是同表的行，不是检索结果，reviewed_data 又不能当语料。所以目前没有人说明"主动检索"在主 bench 上能从哪里检索到什么
  - 怎么补：按 V_bench_retrieval_precedent 的做法：合并 USPTO-50K/MIT/Full 与 ORD，用 LocalTemplate/RDChiral 抽模板，删去 withheld 模板，按产物和专利去重，再在 DianShi 的 S42–S44 划分上测四个点。对 RxnOptBench，统计 ORD/USPTO 中与各表 primary_transformation 同类的条目覆盖率。若 oracle 余量低于约 10 pp，就降级 M2
- **[high]** "学习检索什么 / 示例选择"的通用 ML 先行工作没有调研，包括 learned demonstration retriever（如 EPR, NAACL 2022；CEIL, ICML 2023；UDR, ACL 2023）、自适应检索粒度，以及化学中的 ICL 示例选择
  - 为什么重要：O2/M2 的新意被表述为"从已验证经验中学该用哪一级键"。审稿人的第一反应会是"learned exemplar retrieval 早已存在，你只是换成了化学键"。全部文档中这类工作一次都没有出现（grep 为 0），一阶段 AC 正好可能据此判 merely applying
  - 怎么补：补查这些工作，并在 OpenReview 和 arXiv 用 'demonstration selection' 'exemplar retrieval' 'retrieval granularity' 交叉 'reaction' 'molecule' 检索；核对 HiRes（P 2026）和 ChemMAS 多通道召回的机制是否已经学习层级。把区分点写成：奖励来自化学验证器，键空间是模板层级，测试期在线学习、不训练检索器
- **[high]** 测试期 SMILES 增广和等变集成的先行工作没有调研，例如 Tetko et al. 2020（Nature Communications，augmented Transformer 的测试期增广加投票）、R-SMILES（Chem. Sci. 2022），以及 LLM 上的 SMILES self-consistency
  - 为什么重要：B（P1："测试期利用等价群…还没人做"）和 E（O5："测试期的 SMILES 轨道方法没人测过"）把 M5 列为开放，但 seq2seq 化学模型早就普遍做测试期增广后规范化投票。这条主张一旦被审稿人点破，会连带损害整篇的可信度
  - 怎么补：补查化学 seq2seq 的 TTA 文献和 LLM 的 representation self-consistency 文献，把 O5 收窄为"用作 API agent 记忆准入和弃答的无标签置信度，并实测一致但错误的比例"；同时在 MolecularIQ 上对比简单 TTA 投票基线
- **[high]** 多保真和成本感知决策的通用先行工作没有调研，包括 multi-fidelity BO 与主动学习（如 Kandasamy et al., NeurIPS 2016，以及材料/催化中的 MF-BO）、LLM cascades（如 FrugalGPT）、learning to defer、selective prediction / conformal abstention
  - 为什么重要：O9（"升级保真度从未作为学出来的决策"）、M1 的逐级升级、M3 的弃答和路由，在 ML 审稿人看来都是这几条成熟路线的实例。文档里只引了 AlphaEvolve cascade 和 SIFT，multi-fidelity、conformal、defer 一次都没出现
  - 怎么补：做一次定向文献补查，产出"通用方法 → 化学替代物"对照表；必要时在消融中加入 MF-BO 风格的固定升级规则和 conformal 弃答作为基线，证明化学信号（ORB-v3 置信头、RXNMapper 置信度、覆盖度）带来额外增益
- **[high]** 母项目 ECNU-MEL/catalysis-research-platform 完全没有读
  - 为什么重要：用户明确要求参考母项目的思路，但五份综合文档与 18 份 digest 中都没有出现这个仓库名。母项目可能有独有的催化数据、工具链、验证器或湿实验记录，可以作为差异化的 case study；也可能带来数据不能公开等约束
  - 怎么补：读该仓库的 README、文档和数据目录，列出可复用的资产（数据、DFT/MLIP 流程、实验记录格式）及其许可；判断能否替代或补充 OC20-Dense pool 模式，作为第二任务族
- **[high]** 团队资源与资格：API 预算、GPU 数量与型号、可用的前沿与开源 backbone；合格互审人；是否与同名 ICLR 投稿作者重叠；新论文名查重
  - 为什么重要：各文档给出的全量成本差异很大：V 协议约 $9k，B 的 RxnOptBench 单项约 $1–2 万，A 的全量约 $5.4 万、分层后约 $2.5 万。实验规模、backbone 数和 seed 数都取决于预算。互审人不合格会导致 desk reject；作者重叠会触发双投和先行工作规则（E R13、R20）。这几项都标了"未核"
  - 怎么补：W1 内部填一张资源表（预算上限、GPU、模型访问、互审人 OpenReview 档案），据此从 A 的分层子集方案中定出全量规模；新论文名人工查 OpenReview、arXiv、GitHub
- **[medium]** 4 份 addendum 和 4 个 V 文件没有并入 A 的排序：LongCoT 化学域（ICML 2026，最佳 14%）、REL-C（ICML 2026）、MolQA/Llamole（ICLR 2025，core_candidate）、RetroOOD（AAAI 2024）、VerifyBench（AAAI 2026）、SCI-VerifyBench（ICLR 2026）、MR-Ben（NeurIPS 2024）、ZeoAgent（Findings EMNLP 2026）、"In-Context Examples Suppress Scientific Knowledge Recall"（COLM 2026）；V_bench_catalysis、V_bench_chem_tool_use、V_bench_reaction_opt_campaigns、V_bench_learning_over_time_protocols
  - 为什么重要：A 写于 addenda 之前，并声称 V 文件只覆盖 9 个家族。LongCoT 和 MolQA 可能改变第二主表的选择。VerifyBench 和 SCI-VerifyBench 正好能为验证门提供金标。ZeoAgent 直接削弱 O1 的新意。V_bench_learning_over_time_protocols 的协议惯例（CL-Bench 配对增益、冻结后测试、缓存答案下限）只出现在 DESIGN_PACK 里
  - 怎么补：对 LongCoT、REL-C、MolQA 做 V 式一手核查（许可、规模、前沿余量、能否切出化学族、工具是否使题目平凡化），重排 A §3；把 ZeoAgent、ReaXplore、Triage-PiEvo 并入 E 的竞争者表
- **[medium]** 验证门 FAR/FRR 校准用的金标集：每一级都要有带标签的"合法但错误"样本，并写明规模和许可
  - 为什么重要：O1 成立的前提是逐级报告假准入率，并且高于双流验证的 63–75%。文档只零散提到 FREA 负例（UR）、CompleteRXN、ChemCoTBench-V2 步骤标签（P，验证器与专家一致率只有 87.4%），没有一套可用的校准集，也没有测过 ether0 Bloom/SMARTS 门的 FP/FN
  - 怎么补：从 CompleteRXN（配平）、RxnOptBench 效用、OC20-Dense DFT 能量、SCI-VerifyBench/VerifyBench 化学子集各取一部分，组成分层校准集；W2 先测 RDKit/守恒/RXNMapper 置信度/ether0 门的 FAR 与 FRR
- **[medium]** 异质算力匹配的统一记账口径：LLM 输入/输出/思考 token、各级 oracle 调用（RDKit、xTB、MLIP、DFT 的 GPU 秒）与 SC/BoN 之间如何换算
  - 为什么重要：算力匹配已是入场门槛（N6），而验证器阶梯本身就要消耗算力。如果没有事先定义汇率，审稿人会说"你的门多花了算力"。C 只写了"预算同时计 token 和 oracle 调用"；推理模型的隐藏思考 token 怎么计也没有规定
  - 怎么补：预注册两种口径：美元成本，以及 token 等价成本（oracle 按实测 GPU 秒折算）。主表在两种口径下都做匹配；按 B §4 的要求，W1 实测五个关键 oracle 的单次成本
- **[medium]** 竞争者和基线的代码可得性与可复现性表
  - 为什么重要：必跑基线有十多个：同名投稿双流门、ChemAgent、InternAgent-1.5（SPM 需要单独的 agent_kb 服务，KB 数据没有打包）、Self-Harness、ReasoningBank、ACE、AWM、DC、MemEvolve/EvolveLab、RAG in a Trenchcoat、Eigen-Agent、E2A、Codex/Claude Code 加化学 skills。它们的代码、许可和工作量都没有逐一核对；同名投稿复现 ChemAgent 时得分还低于裸模型，说明复现本身有风险
  - 怎么补：W1 列表，写明每个基线的仓库、许可、依赖和预估工时，决定哪些在 EvolveLab 统一代码库中重实现、哪些只引用；8 周内不可行的基线写进 limitations
- **[medium]** RxnOptBench 等 headline 的无 LLM 下限基线数字，例如取同表最高产率的先例行、条件频次先验、kNN 趋势外推、用孪生行启动 BO
  - 为什么重要：2611.08522 显示，无 LLM 的检索下限能拿到完整 agent 的 84%。RxnOptBench 的先例就是同表的低到中产率行，简单的外推启发式可能很强，但目前没有任何数字。这是 E §5.3 第 7 条第 ⑩ 项的必备对照
  - 怎么补：W2 实现 3–4 个非 LLM 基线，在 v0.2.6 上跑；MolecularIQ 用 RDKit oracle 作上界，ChemCoTBench 用模板检索作下限
- **[medium]** headline 对 2026 前沿模型的污染探测
  - 为什么重要：RxnOptBench 的题目来自 2025 年论文，HF 卡承认也收了 2026 年的论文，题目 id 里还带 DOI；Test-2025 是 2025 年专利，可以联网查到；MolQuest 只有"超过一半"来自 2025 年之后。对 2026 年的模型来说，这些都不算截止日期之后的数据，但 E 和 C 仍把 RxnOptBench 当作截止后控制
  - 怎么补：先用 AgentOdyssey 式的无状态预测过滤；再做 DOI 和标题回忆探针（只给 DOI，看模型能否说出最优条件）；按年份和是否可回忆分层报告主结果
- **[medium]** 截稿前的动态补查：ICLR 2027 "applications to physical sciences" 分区人工翻阅；12-16 之后核对 DS-ChemHarness、TRUST、VERSE、RSIE、E2A、CataPath、Triage-PiEvo 的结果；2026 年 AI4Mat、AI4Science、Agentic Systems for Molecular Sciences 等 workshop 列表；2026 年 8–11 月的 arXiv physics.chem-ph 与 cs.LG；关键 T3 化学 bench 的审稿正文（403）
  - 为什么重要：所有 track 都没有用 WebSearch，ICLR 2027 只做了关键词抽样（E R18）。workshop 论文是 ICML 2027 投稿最可能的来源（HEAgent、RiskTriage 等）。RxnOptBench 和 MolecularIQ 的审稿意见决定审稿人会追问什么，但目前一份都没读到
  - 怎么补：12-17 和 01-05 前后各做一次人工浏览，结果写进竞争者表；用浏览器手动读 RxnOptBench、MolecularIQ、RetrOrchestrator、ChemDiffAgent 的 OpenReview 审稿
- **[low]** 形式化陈述的可行性核对
  - 为什么重要：C 提出的 P1（轨道对称化不增加凸损失）是 Jensen 不等式的标准推论，可能被评为"近乎同义反复"（HGM 的前车之鉴）。P2 的多保真 e-value 在验证器误差相关时，独立性不成立（FREA 证据）。Coherence Mechanisms 的凸性和离散输出假设是否适用于化学任务，没人核对。MemCon 也没有真正的 regret 界
  - 怎么补：W2 让理论负责人逐条写出假设，并检查在化学任务上是否成立；只保留一个能实测的陈述，例如逐级 FAR 上界加实测值，并在附录给出证明

## 方案设计最依赖、需要再核的结论

- ICML 2027：摘要 2027-01-14、全文与代码 01-22 AoE，不延期；作者名单 01-14 冻结；两阶段审稿，一阶段拒稿在 02-23 前通知；rebuttal 不能改 PDF，3 轮、每轮至多 5,000 字符；Contribution Type 与 AI Disclosure 必填；每篇须指定一名在 ML 会刊有录用论文的合格互审人
  - 来源：E §0.5 与 §4（icml_bar，称 checker 于 2026-11-25 逐页复核）
  - 为什么关键：决定 8 周倒排日程、对照实验必须一次放进投稿版、作者名单、互审人资格，以及 Contribution Type 的选择
  - 怎么核：打开 icml.cc/Conferences/2027 下的 CallForPapers、AuthorInstructions、ContributionTypes、ReciprocalReviewingAndSubmissionQuotas、UseOfGenerativeAIByAuthors，以及 2026-11-24 的官方 blog，逐条比对；确认 Contribution Type 是否在摘要阶段锁定
- ICLR 2027 在 2026-12-16 公布最终决定
  - 来源：E §1.1 与附录冲突裁决 1（icml_bar、harness_engineering checker；V_bench_quant_chem_calc 一手打开 iclr.cc）
  - 为什么关键：决定论文改名的截止（12-17）、同名投稿和 TRUST/VERSE 等是否变成已发表的先行工作，以及 W4 的计划
  - 怎么核：查 iclr.cc/Conferences/2027/Dates，或 ICLR 官方博客和邮件公告
- ICLR 2027 投稿 #22190（OpenReview 9Dl8rDNp33）"ChemHarness: …Asymmetric Dual-Stream Verification"：验证器精度 63.0–75.4%；跨题工具库在 4 个 backbone 中的 3 个上掉分；token 匹配下相对 SC 只有 +0.3（Qwen2.5-7B）/ +1.7（Llama-3.1-8B）；verified 减 unfiltered 为 +3.1±2.0；记忆用 TF-IDF top-3 检索
  - 来源：E §1.1（数字来自作者回复，审稿正文因 403 未读）；C §6
  - 为什么关键：这是对头号竞争者"可利用弱点"的全部依据，也是 M1 必须超过的门精度基线
  - 怎么核：用浏览器手动打开 OpenReview forum 9Dl8rDNp33，读摘要、作者回复和补充 zip；核对"5/7 backbone +1.1~+2.9"是否真有出处；在团队内部确认有无作者重叠
- SureRoute（arXiv 2609.05450，XtalPi）的验证引擎名为 "ChemHarness"，§3.5 标题为 "ChemHarness as the anchor for a self-improving loop"，改进环没有评测；top-1 化学幻觉率 4.6%，前沿 LLM 为 18.9–27.4%
  - 来源：E §1.2；B P8（chem_failure_modes checker 核对 Table 3）
  - 为什么关键：这是改名建议的第二个依据，也是 M1 "验证器锚定的自改进环"最近的邻居
  - 怎么核：读 arXiv 2609.05450 的 PDF §3.5 与 Table 3；核对 arXiv 编号与 v1 日期（2026-08-04）不一致的原因
- RxnOptBench（NeurIPS 2026 E&D）：4,773 题；48.6/36.8/16.1 是 v0.2.4 在 reasoning none、2048 token 下的成绩，现行 gold 为 v0.2.6-target-policy；只有 1,160 道 MC 题有先例孪生版；先例使 MC_single +13–18 pp，在 MC_all 上中性或为负；HF gated、非商用；题目 id 含 DOI；收录了部分 2026 年论文；审稿中提到合法条目率只有 49.8%
  - 来源：A §3.2 #1 与 §7.1–7.2；B P5/P12；D §4（V_bench_rxn_conditions）
  - 为什么关键：它是唯一被所有文档一致推荐的 headline，也是 M3 路由"检索何时有益"现象的主要证据
  - 怎么核：读 HF 数据卡与许可、GitHub 仓库的 CHANGELOG 和 table2_target_policy、arXiv HTML 的 Table 2 与附录 G；用浏览器读 OpenReview 审稿；提交访问申请，确认能否拿到测试集
- Reaction precedents（arXiv 2610.40249）：标准检索只用产物 ECFP；Test-2025 上 gemini-3.8-flash 从不检索的 22.85 到 DianShi 先例的 35.74，再到 oracle 模板限定的 73.49；排除同模板先例后为 19.35；换成 USPTO 语料为 24.13；13.0→58.0 来自微调过的 RetroStepLM-RAG；2.71M 的 Train-Full 语料未发布
  - 来源：B P4/P5 与 §3.2；A §3.2 #10；D §2.3（V_bench_retrieval_precedent）
  - 为什么关键：这是 B 的首选机会（#1）、D 的 G1 和 C 的 #5 共同的定量依据，也是 Figure 1 现象（模板错配会伤害）的候选
  - 怎么核：读 arXiv HTML 正文与补充 Table 15；核对 GitHub（Apache-2.0）和 HF 资产中实际发布了什么；在公开 USPTO 语料上自己重测四个参照点
- MolecularIQ（ICLR 2026）：最高 47.5±0.6（GPT-OSS-120B High），只测了 38 个开源权重模型；前 10 名在 SMILES 扰动下全部退化；数据卡没有写许可
  - 来源：A §3.2 #2；B P1（V_bench_chem_reasoning_qa）
  - 为什么关键：它是第二个 headline 候选，也是 M5 不变量信号的主要证据；闭源前沿模型的余量完全未知
  - 怎么核：读 ICLR 2026 论文与官方排行榜、HF 数据卡；用 3 个闭源前沿 backbone 在无工具协议下试测约 500 题
- ChemAgent（ICLR 2025）：三类记忆合计只带来 +2.2（51.53→53.71），只保留持久记忆为 0；"+46%"只是 CHEMMC 子集（28.21→74.36）；审稿人说 "nothing … chemistry-specific"；头号错误是"相似但关键条件不同"的记忆
  - 来源：E §2 #2；C §6；B §0.2
  - 为什么关键：支撑"化学里还没有等算力下记忆正增益的证据"（R6），以及 M2 用条件标签做键的动机
  - 怎么核：读 ICLR 2025 论文的消融表和错误分析节；用浏览器读 OpenReview 审稿原文
- RAG in a Trenchcoat（NeurIPS 2026）：最小的 BM25+cosine 记忆与 SOTA 的差距在 bootstrap CI 以内；Fragility（ICLR 2027 UR）：控制 seed 和顺序后，记忆不能稳定胜过无记忆；Evo-Memory（P）：GPQA-Diamond 上所有记忆方法都低于无记忆的 0.48
  - 来源：E O6 与 R6；C §2 F3；V_bench_learning_over_time_protocols §10 指出 Evo-Memory 的 GPQA 数值没有复核
  - 为什么关键：它们是头号技术风险和 W3 go/no-go 判据的依据，也决定最小 RAG 必须作为主对照
  - 怎么核：读这三篇的正文表格，确认涉及哪些领域、有没有化学或 GPQA 子集，以及最小 RAG 的实现细节，以便在我们的代码库里忠实复现
- "没有方法从已验证经验中学习检索键的层级（反应类→模板→反应中心）"
  - 来源：B §1 P4 与 §3.2；D §5 G1；E O2；C #5
  - 为什么关键：这是 B 推荐组合里排第一的新意主张
  - 怎么核：补查 learned demonstration retrieval（EPR、CEIL、UDR 等）；读 HiRes（P 2026）、ChemMAS（ICLR 2026）、Reaction-Thinker、MolMem 的检索机制；在 ICLR 2027 投稿和 arXiv 中搜 precedent selection、template-aware retrieval；监控 DianShiGroup、SII-gelingli 等仓库
- "测试期的 SMILES 表示轨道一致性没人测过 / 测试期利用等价群还没人做"
  - 来源：E O5；B P1；C #1
  - 为什么关键：决定 M5 能否写成贡献，还是只能当组件
  - 怎么核：读 Tetko et al. 2020（Nature Communications，augmented Transformer 的测试期增广）、R-SMILES（Chem. Sci. 2022）以及 LLM SMILES self-consistency 相关工作；把主张限定到 API agent 的记忆准入和弃答上
- "还没有 API agent 用化学验证器阶梯门控记忆准入并实测假准入率"（O1）
  - 来源：E §3.2 O1；D G2；C §6 横向结论
  - 为什么关键：这是所有文档共同的方法主干之一
  - 怎么核：逐篇核对以下工作的准入规则和是否报告 FAR：ZeoAgent（Findings EMNLP 2026，先例检索加字段级确定性校验）、ReaXplore（NeurIPS 2026 W，物理验证器准入）、Triage-PiEvo（ICLR 2027 UR，称假准入减少 60% 以上）、MolMem（ACL 2026，oracle 阈值）、CatDT（自称 verified self-improvement）；再在 ICLR 2027 物理科学分区里人工检索
- "升级保真度从未在 agent 回路里作为学习出的决策"（O9），以及 ORB-v3 的逐原子置信头没有 agent 用过
  - 来源：E O9；B P6；C #9（chem_oracles_tools G3）
  - 为什么关键：支撑催化切片和 M1 逐级升级的新意
  - 怎么核：补查 multi-fidelity BO 与主动学习在材料/催化中的应用、LLM cascades 和 learning-to-defer；读 MatHarness、CatDT、AdsMind、MASTER 的升级逻辑
- "每解成本随记忆增长而下降，这一点尚无人占用"（O12）
  - 来源：E O12；C §4.5（bench_design_opt G11）
  - 为什么关键：它被设计成自改进的定量签名和潜在的 headline
  - 怎么核：读 REINS（NeurIPS 2026，C #7 自己引用了"LLM 调用率随记忆成熟下降"）、JitRL 和 AWM 的成本曲线；如已有先例，把主张收窄为"化学 oracle 调用数随定律或先例记忆下降"
- "自 ChemReasoner 之后 T3 上没有 LLM 自改进催化论文；没有标准的、带真值和 oracle 预算的 agentic 催化 bench"（O8）
  - 来源：E O8；B §5.3；A §5
  - 为什么关键：决定催化是作为 case study、第二任务族，还是作为 bench 贡献
  - 怎么核：读 OSDA Agent（ICLR 2025 Spotlight）和 MaterialsPilot（NeurIPS 2026），判断是否算催化 agent；确认 CatalystBench 是否已发布；核对 ICLR addendum 中的 MARCEL 和 KinFormer 能否获取
- OC20-Dense 可以做 pool 模式的零 DFT 成本任务流：约 1,000 个体系、85,658 个构型都有 DFT 弛豫能，CC-BY-4.0，没有 LLM agent 跑过完整集；UMA-M-1.1 ML-only 成功率 72.25%，加 DFT 单点 87.36%
  - 来源：B §5.1 与 §5.4（V_bench_catalysis）；A §4.2
  - 为什么关键：这是催化 case study 唯一可行的设计，也与母项目衔接
  - 怎么核：读 AdsorbML 论文、fairchem 文档和 OC20-Dense 数据卡；查 UMA 的训练数据说明，确认是否覆盖这些构型（泄漏风险）；确认本组能否获得 UMA 权重，备选 ORB-v3
- InternAgent-1.5 的 SPM 跨任务记忆用 bge-base-en-v1.5 文本键、默认关闭、写入前不做化学校验；它在 ChemCoTBench 上的 0.86 改过 26 条真值；RecurSciBench（2611.32508）测得包括它在内的 4 个 RSI 系统 Δ* 为 −3.34% 到 +2.62%，一半为负
  - 来源：D §2.2；E §2 #5；A §3.2 #4；V_bench_learning_over_time_protocols §6.11
  - 为什么关键：审稿人最可能拿 InternAgent 反驳"已有跨任务记忆"；它也是必跑基线
  - 怎么核：查 GitHub InternScience/InternAgent 的配置与 agent_kb 部署说明，读 arXiv 2602.08990 的记忆章节，读 RecurSciBench v1 的结果表
- ChemCost（NeurIPS 2026 E&D）的最佳 agent 为 50.6%
  - 来源：A §3.2 #6 与 §4.2 把它列为"要超过的数字"；B §0.5 与 §7.8（V_bench_chem_tool_use）认为 50.6% 很可能只测了约 81 条，发布版协议下 gpt-5.6-luna 在 1,427 条上为 72.7%
  - 为什么关键：决定 ChemCost 能否作为检索类 secondary，以及它的余量
  - 怎么核：读论文 PDF 的实验节和仓库评测脚本；核对测试集许可，以及审稿中"超过 90% 单步"的说法
- ChemToolAgent（NAACL 2025 Findings）：工具使 GPT-4o 在 MMLU-Chem 上从 80.5 降到 71.0、在 GPQA-Chem 上从 40.5 降到 33.8，而在 SMolInstruct 上让 name→SMILES 从 0 升到 70、正向合成从 12 升到 78；5-shot 时 Claude 版在 MMLU-Chem 上达到 82.9
  - 来源：B P11；C F5；A §4.1（V_bench_chem_tool_use）
  - 为什么关键：这是 M3"何时检索、何时用工具"的核心现象证据，可能进入第 1 页和 Figure 1
  - 怎么核：读 ChemToolAgent 论文的主表和 few-shot 附表，核对模型版本和评分规则
- SciBench-chem 有 229 和 223 两个版本；DeepSeek-V4.1-Flash 直接作答已有 73.7；QCBench 有 121 题落在 SciBench 测试集里，所以同名投稿"在 QCBench 写入记忆、在 SciBench 测试"可能带泄漏
  - 来源：A §3.2 #8 与 §7.9；B §3.3（V_bench_quant_chem_calc）
  - 为什么关键：决定与同名投稿、ChemAgent 正面对比时用什么协议，以及能否把泄漏写成方法学论点
  - 怎么核：下载 SciBench 与 QCBench，按题干和数值逐条比对重叠；用固定的 5% 容差加单位换算规则，自己重跑直接作答基线

## 文档之间的矛盾

- 核心机制的排序和编号互相冲突。E 的 M1 是验证器阶梯、M2 是结构键、M5 是不变量；B §3.3 的 M1 是分层键、M2 是验证阶梯、M6 是轨道一致；C 用 #1–#10，核心是 #2 多保真 e-value 门。B 把学习先例键排第一（product 1500），D 认为 ① 要么最先做、要么做得更深。E 内部也有张力：R3 为避开上海 AI Lab，建议差异化放在 M1+M4；R6 却建议以 M1 门精度和 M3 路由为主，而 R3 正说 M2/M3 会被对方直接命中
- RxnOptBench 能否作截止后的泄漏控制。E §5.3 第 12 项和 C §3 第 14 项写"RxnOptBench 只取 2025 年论文"，用作 post-cutoff 控制。A §7.2 和 D §6 写 HF 卡已改为"not exclusively 2025"、收录了 2026 年首发论文，且题目 id 含 DOI。B P12 与 A §7.17 指出，2025 年的数据对 2026 年前沿 LLM 并不在截止之后
- Reaction precedents 语料。C §4.1 把"先例时间切分（2.71M 反应，CC BY 4.0）"列为可用的任务宇宙来源；A §7.17、B §7.5 和 D §4 都写 Train-Full 没有发布，CC BY 4.0 的说法也不成立（实际为 Apache-2.0 / other）
- ChemCost 的余量与核查状态。A §3.2 #6 和 §4.2 把 50.6% 列为"要超过的数字"、前沿余量打 2 分，并称没有任何 V 文件核查；B §0.5 和 §7.8 引用 V_bench_chem_tool_use，认为 50.6% 只基于约 81 条，发布版协议下为 72.7%。A 没有并入 V_bench_catalysis、V_bench_chem_tool_use、V_bench_reaction_opt_campaigns、V_bench_learning_over_time_protocols 四个文件
- RecurSciBench 的化学内容。E O4 和 N10 写"化学部分只有数据分析题"；V_bench_learning_over_time_protocols §6.11 写它有 9 个化学演化族（含分析和建模任务）和 5 道化学建模测试题，并报告 InternAgent-1.5 等 4 个 RSI 系统有一半演化状态为负。E 没有用到这条负证据
- O12 的新意。E O12 和 C §4.5 称"每解成本随记忆增长而下降"无人占用；C 自己在 #7 引用 REINS（NeurIPS 2026，T3），说它的 LLM 调用率随记忆成熟而下降
- O1 和 O8 的开放程度说得比语料支持的更强。E 称化学验证器阶梯准入、逐级实测假准入率仍开放，但 addendum other_a 收录了 ZeoAgent（Findings EMNLP 2026：先例检索加字段级确定性校验和错误码回传），C §6 有 ReaXplore（W，物理验证器准入）和 Triage-PiEvo（UR，假准入减少 60% 以上）。E O8 称 ChemReasoner 之后 T3 无催化自改进工作，同时又承认 OSDA Agent 和 MaterialsPilot 的边界有争议
- 同名投稿的数字口径。工具抽象的效应：E 取摘要的 −1.2~+0.6，C 把工具记为 −0.9~+0.6、随机程序记为 −1.2~+0.3。token 倍数：C 写同模型配对 9–15 倍，B 写 6–24 倍，E 写"数倍到二十余倍"。发表状态：icml_bar digest 标 P，E 和 C 标 UR
- venue 与 tier 不一致。Chem-R 在 D、E 中是 ICLR 2026 被拒（P），addendum other_a 核为 KDD 2026 AI for Sciences。NMRGym 在 B 中是 P，addendum 核为 KDD 2026 D&B；Sci-PRM 在 D 中是 G，addendum 核为 KDD 2026。ChemIQ 在 B 中是 JCIM 2025（J），在 C、E 中是 P。SciBench-chem 在 C §4.1 写"报告未给 venue"，A、B 写 ICML 2024（T3）。ChemCoTBench 是 D&B 还是主会，C 与 A、B 说法不同
- CL-Bench 的同名混淆。C §2 F3、§3 第 6 项和 §4.3 引用"CL-Bench（NeurIPS 2026 E&D）"，用来支持"朴素 ICL 胜过记忆系统"和 Gain 定义；V_bench_learning_over_time_protocols §9.6 指出，EvoMemBench 内部的 CL-Bench（context learning）与 Continual Learning Bench（2606.05661）同名但不是同一个工作，调研没有区分

## 任何方案都必须满足的硬约束

- 时间。摘要和作者名单 2027-01-14 冻结，全文和匿名代码 01-22 AoE 截止；实验约在 01-12 冻结，有效实验时间约 7 周，其中 12-23 至 01-05 是节假日。W3（12-15 前）必须完成等 token、3 seed 的"结构化记忆 vs 最小 RAG vs 无记忆"go/no-go；W4 在 12-16 ICLR 出结果后更新相关工作，并在 12-17 前定下论文名
- 不做：权重级 RL 或大规模后训练、新建大 bench 同时做方法、重 DFT 回路或湿实验、宣称开放式 RSI。方法只在 harness、记忆、检索、技能层做测试期学习，基座是冻结的 LLM
- 不能写成贡献的主张：首个自改进或自进化化学 agent；验证门控写入本身；无标签一致性或 NL-程序一致性；自进化工具库；通用的何时检索；算力匹配；静态的化学结构键检索；首个流式 bench；逆合成内部的模型路由；"化学最难"。要用 RSI 一词，必须给出改进者本身更强的证据。论文标题不用 ChemHarness，项目和代码库名可以保留
- 机制必须由实测的化学现象推出，只提一个有名字的机制，配一个能实测的小形式化陈述。必须有替换化学组件的消融：结构键换成文本嵌入或 TF-IDF，验证阶梯换成 LLM judge 或双流一致，增益应大部分消失。第 1 页按"现象 → 形式化 → 算法 → 证据"写，让非化学背景的 AC 在一阶段就能看懂
- headline 只用 T3、免 judge、有余量的化学 bench。RxnOptBench 要锁定 v0.2.6，开思考重跑，按表或 DOI 切流，按 primary_transformation 或能量来源留出，屏蔽 DOI、禁止联网检索原文，剔除 BIOCATALYSIS 表；另配 MolecularIQ（无工具协议）或 ChemCoTBench V1 反应子集作第二主表，且须先通过余量试点。SciBench-chem 只作次要表，按同名投稿的协议正面比较。Retro*-190、ChemBench MCQ、AA20、未盲化的 PMO、ChemRAG-Bench、judge 型科学 bench、前沿 backbone 上的 CompMat 都不进主表；小集必须和大集配对
- 必跑基线，全部用同一 backbone：直答或 CoT；token 匹配的 SC、BoN、顺序精炼三臂；随机和打乱的记忆；同管线无记忆，并与有状态版本配对；最小 RAG（BM25+cosine）；全历史长上下文 ICL 和缓存答案下限；无 LLM 的检索下限；oracle 上界（oracle 模板，或真值准入的记忆）；ReasoningBank、ACE、AWM、DC、MemEvolve，以及 SkillOpt、GEPA、Meta-Harness；Self-RAG、Eigen-Agent、always-retrieve、不确定性触发检索；ChemAgent、同名投稿的双流门（可重实现）、ChemToolAgent 或 ChemCrow；InternAgent-1.5 记忆开和关两版；Codex 或 Claude Code 加化学 skills
- 统计与对照：至少 3 个 backbone，含至少 1 个开源模型和至少 1 个 2026 年前沿模型；至少 3 个 seed 乘至少 3 种顺序；配对 bootstrap 或 McNemar，报 95% CI 和每个 bench 的 n；因果记忆干预（删除、打乱、损坏、换键，加化学诱饵）；HDA 增益归因；writer-reader 矩阵至少 3×3；增益随底座强度变化的曲线；第 1 周预注册任务流、顺序、seed 和停止规则
- 泄漏控制：时间切分，索引排除目标；遮蔽身份和 DOI；同系物、同专利、同表放在流的同一侧；记忆写入只用训练流的反馈，测试流只读；示例池不能来自测试模板（oMe-Silver 的教训）；RxnOptBench 的 reviewed_data 不能当检索语料；DianShi-RxnDB 要么禁用，要么按时间截断；对前沿模型做污染探测并分层报告
- 迁移协议：留出按化学族划分（反应类、模板、骨架、元素、催化剂或表面族），不能放在物理上；逐族报告 FWT、BWT、遗忘、负迁移率，画迁移量随化学距离的曲线；训练流结束后冻结记忆，分别测同族新题和远留出族；主指标用同条目的有状态减无状态配对增益
- 验证器：逐级报告 FAR 和 FRR，用带金标的校准集估计，门精度必须高于双流的 63–75%；报告 hack 指标（警示率漂移、低保真与高保真结果的秩相关）。列出 oracle 许可表：ChemCensor 不进回路；LocalMapper、ReactBench、MACE 的 ASL 权重、ORCA 不能作发布的奖励；UMA 是 gated 权重，备选 ORB-v3；round-trip 正向模型和 LLM judge 不能当标量奖励
- 成本：学习阶段和测试阶段分开记录 token（含思考 token）、美元、工具和各级 oracle 调用数、GPU 秒；学习成本摊入整条任务流；画准确率–成本 Pareto；预先定义 LLM token 与 oracle 算力的统一换算口径，让验证阶梯本身也计入算力匹配。消融和顺序、seed 扫描主要用开源模型，API 模型设预算上限并缓存响应
- 范围与降级路线：催化只作 case study 或第二任务族，用 OC20-Dense pool 模式，零 DFT 成本，按 success@budget 报告，不当唯一 headline；谱图（MolQuest）只能作第二主指标。如果 W3 时结构化记忆在等算力下没有超出 CI 胜过最小 RAG 或无记忆，就改选 Negative Results 或分析型贡献。行政事项：确认合格互审人；AI Disclosure 要披露本调研为 AI 辅助；正文写明模型版本和日期，附录给出全部 prompt
