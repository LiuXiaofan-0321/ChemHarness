# D. 上海 AI Lab（浦江实验室）AI for Chemistry 技术地图：可学的思路与留下的缺口

日期：2026-11-25。读者：ChemHarness 小团队，八周内决定做什么（ICML 2027 摘要 2027-01-14，全文 2027-01-22 AoE）。
本文只综合本项目已有调研文件，没有做新检索。

**标注约定**
- 每条事实后括注"名称，venue 年份，tier"。
- tier 的含义：
  - T3 = NeurIPS / ICML / ICLR 主会，或 NeurIPS D&B（2026 年改名 E&D）；
  - A = 其他顶会（ACL、EMNLP、AAAI、KDD、COLM、CVPR / ECCV 等）；
  - J = 期刊；W = workshop；P = 预印本（含被拒稿）；UR = 在审；
  - G = 只有 GitHub / HF / 新闻、没有论文，不属于任何 tier。
- 方括号是本项目的调研文件：
  - [D1] shlab_models_agents，[D2] shlab_chem_benchmarks；
  - [A1] bench_chem_llm，[A2] bench_agentic，[A3] bench_synthesis（全文），[A4] bench_design_opt，[A5] bench_catalysis_materials，[A6] bench_spectra_lab，[A8a] new_2026_accepted，[A8b] new_frontier_preprints；
  - [B1] chem_failure_modes，[B2] chem_oracles_tools（全文）；
  - [C1] rsi_self_improving，[C2] memory_experience，[C3] harness_engineering，[C4] active_retrieval；
  - [E] chem_agents_landscape，[IB] icml_bar；
  - 03_synthesis 里的一手核查文件：[V-rxn] V_bench_rxn_conditions，[V-prec] V_bench_retrieval_precedent，[V-sci] V_bench_science_agentic，[V-qc] V_bench_quant_chem_calc，[V-qa] V_bench_chem_reasoning_qa，[V-spec] V_bench_spectra。
- 归属标记："aff~" 表示 SH 归属只凭作者重叠推断，见第 6 节。各轨道说法冲突时，采用带 checker 更正或一手核查的版本，冲突本身列入第 6 节。
- 范围：只谈化学。生物、药物、蛋白 / 配体、毒性相关条目最多点名一行。

---

## 0. 速读

1. **SH 已从"做科学大模型"转向"harness + skills + memory + verifier"。** 2026 年 SH 发了 10 份以上 agent / harness 报告，Taiyi、SciPerception、S2.1 Flash 都在 2026-11 发布 [D1]。但截至 2026-11，没有一个 SH 系统同时做到以下三点：
   - 用化学结构做记忆键；
   - 用化学规则或物理校验器决定能否写入记忆；
   - 在按化学定义的 held-out 任务族上测量迁移。

   InternAgent-1.5 的跨任务记忆用文本做键、默认关闭、写入前不做任何校验（InternAgent-1.5，arXiv 2026，P）[D1]。ChemHarness 能守住的就是上面三点的组合。
2. **最大的单点威胁是一个作者群：Jiang Wu / Yuqiang Li / Conghui He。** 他们大约两个月内连发了三项工作：
   - RxnOptBench（NeurIPS 2026 E&D，T3），arXiv v1 2026-09-29；
   - DianShi-RxnDB（arXiv 2609.06703，2026，P）；
   - Reaction precedents（arXiv 2610.40249，2026-10-29，P）[A4][B1][V-prec]。

   这组人已经量化了先例检索的 oracle 余量：在 Test-2025 上，参考模板限制比标准检索高 +37.8~46.5 pp [V-prec]。但他们还没有提出学会"检索什么"的方法。这正是我们首选的方向，所以要假设他们下一篇就做这件事（推断）。
3. **可以直接拿来用的东西：**
   - headline：RxnOptBench（T3，代码 MIT，数据为非商业 gated）[V-rxn]；
   - 逆合成先例切片：DianShi-RetroStepLM 的模板留出划分（Apache-2.0）[V-prec]；
   - 被提升的对象：SH 开源 backbone；
   - 必跑基线：InternAgent-1.5、Self-Harness、ResearchHarness、ChemClaw。
4. **不要拿来当 headline：**
   - SH 的 judge 型 bench：SFE、ResearchClawBench、Taiyi-Bench、SpectrumBench 生成类、MOOSE 系列；
   - 已饱和的 ChemBench（Intern-S1 83.4 vs Grok-4 83.3）[D1][V-qa]。
5. **动机段写法：**
   - 可以引所长周伯文 2026-09-12 keynote（新闻，G）：失败经验难以沉淀为可复用资产，反馈缺失或失真，验证滞后于假设 [D1]。
   - 不要写"化学是最难的学科"。SFE 上 o3 天文 24.24 低于化学 28.91（SFE，NeurIPS 2025 D&B，T3）[D2]。

---

## 1. 全景

| 名称 | 时间 | 发表状态 | 一句话思路 | 关键数字 | 开源情况 |
|---|---|---|---|---|---|
| **A. 基础与化学模型** | | | | | |
| ChemLLM + ChemBench4K / ChemData700K | 2024-02 | P（期刊状态未核实）[D1] | 化学对话模型，配 4,100 题 MCQ 套件 | 在 RxnOptBench 上 ChemLLM MC_single 36.1 / MC_all 20.7，随机下限 36.5 / 17.8 [A3][V-rxn] | HF AI4Chem；ChemBench4K MIT [D2] |
| ChemVLM | 2024-08 | AAAI 2025（A）[D1] | 化学多模态（OCR、反应式、考题） | 只在自建集上评测 | HF ChemVLM-26B |
| ChemMLLM | 2025-05（v3 2026-09） | P [D1] | 化学多模态理解与生成统一模型 | 未复核 | 未查 |
| Intern-S1 / -mini | 2025-08 | P [D1] | 241B MoE，tokenizer 带 `<SMILES>` 标签，用 InternBootCamp 可验证 RL 训练 | ChemBench（Mirza 版 2,788 题）83.4 vs Grok-4 83.3；SmolInstruct 51.0；mini 的 ChemBench 76.5 [D1][V-qa] | 开放权重（internlm） |
| Intern-S1-Pro | 2026-02 发布，arXiv 2026-03 | P [D1] | 1T MoE，定位"可专精的通才" | SmolInstruct 74.8 vs Gemini-3-Pro 58.3；Mol-Instructions 48.8 vs 34.6；SciReasoner bench 55.5 vs GPT-5.2 13.6；SFE 52.7，低于 Gemini-3-Pro 58.9 | 开放权重 |
| Intern-S2 家族（Preview 35B / 397B） | HF 2026-05-15 / 07-16 / 09-13 | G（无技术报告）[D1] | 从 Qwen3.5 续训，加实值预测头 | 化学表只有图片；RxnBench-Doc 0.294（第三方 bench）[D2][V-prec] | 开放权重 |
| SciReasoner-8B / 1.7B | 2025-09 | P [D1] | 103 个科学任务，用距离、匹配、工具校验三类奖励做 RL | IUPAC→SMILES 84.4% vs 专用模型 70.1% | Apache-2.0 |
| Chem-R-8B | 2025-10 | P，ICLR 2026 拒 [D1] | 三阶段：基础 SFT → 带警示的推理协议蒸馏 → 多任务 GRPO，任务权重 (1−acc)^α | 产率二分类 0.86 vs UAGNN 0.96（[A3] 更正，不是 R²）；retro 0.39 vs Gemini-2.5-Pro 0.15 | GitHub |
| Sci-CoE | 2026-02 | P [D1] | solver 与 verifier 共进化 | GPQA-Chem 33.33→35.48（Qwen3-8B） | 代码 |
| Agents-A1 / Sage-A1.5 | 2026-06 | P [D1] | 35B-A3B agentic 模型，多教师按领域路由的 on-policy 蒸馏 | FrontierScience-Research 40.0 vs GPT-5.5 26.7（总分，非化学） | Apache-2.0 |
| Atria Dawn / Sage S2.1 | 2026-09 | P [D1] | 744B，基于 GLM-5.2，训练期"Verifiable Experience Pipeline" | 无任何化学 bench | MIT 权重 |
| Sage S2.1 Flash | 2026-11-16 | G [D1] | 新闻称已用上实验室的 RSI"前期探索" | 15 项 bench 中没有化学 | MIT |
| Sage-SciPerception（书生·元征） | 2026-11-06 | G [D1] | 科学模态 projector；所谓 RSI 是模型自己设计 projector 架构 | QM9S 三谱 Acc@1 49.75% vs S1-Omni 45.69% | HF 上有 projector，许可未声明 |
| MemSFT / Intern-MemDec-4B | 2026-07 / 08 | P [D1] | 用 router 融合的参数化记忆（非化学） | — | HF |
| RxnCaption / RxnID | 2025-11 / 2026-03 | CVPR 2026 / ECCV 2026（A，仅据 README）[D1] | 反应图解析 | RxnScribe-test Hard F1 75.5 vs Gemini-2.5-Pro 49.8 | OpenDataLab 代码 |
| **B. 科学 / 化学 agent** | | | | | |
| NovelSeek / InternAgent-1.0 | 2025-05 | P [D1] | 闭环自动科研，含 AutoRYP（Suzuki 产率回归） | AutoRYP R² 27.6→35.4（12 h） | 代码（2025-10） |
| InternAgent-1.5 | 2026-02-09 | P [D1] | Generation / Verification / Evolution 三段；三类记忆，其中 SPM 跨任务 | ChemCoTBench 主产物 Top-1 0.86 / FTS 0.94；副产物 Top-1 0.62；AutoRYP 36.6 vs 27.6；GPQA-Chem 79.57；FrontierScience-Research-Chem 22.0 | InternScience/InternAgent（2026-05-07 全量发布；许可未查） |
| CheMatAgent + ChemToolBench | 2025-06 | P（venue 未核实）[D1] | 137 个化学 / 材料工具，用分层进化 MCTS + PRM/ORM 离线学习工具规划 | 摘要称显著提升，数字未复核 | 代码 AI4Chem/ChemistryAgent；HF RadiCat/ChemToolBench（Apache-2.0）[D2] |
| Self-Harness | 2026-06（v3 08） | P [D1][C3] | 流程：weakness mining → 最小编辑 → 跑回归测试决定是否接受 | 9 个组合在 held-in / held-out 上全部提升，最高 +132%；没有化学任务 | 代码 |
| Harness-of-Harness | 2026-09 | P [D1] | 外层的 plan-code-test 循环 | 平均相对 +52.25%（coding） | 代码 |
| ResearchHarness | 2026-05/06 | P [D1] | pip 安装的 ReAct 基底，自我定位为 meta-harness 基线 | Claude-Opus-4.7 跑在其上得 20.7（ResearchClawBench） | MIT |
| Sage-Taiyi | 2026-11 | P [D1] | 元认知 harness：Target Tree、Idea Graph、Evidence State、Cognitive Repertoire | Taiyi-Bench 54.0 vs AI Scientist-v2 47.9（LLM 评审）；Co 催化羰基化 trace→84%（10 轮 35 次评估）；光催化烯丙位胺化 13→69%（5 轮 61 次）。两项产率都来自专家划定条件空间内的 BO | 无代码，只有托管服务 |
| ARCHE | 2026-09 | P（投 Nat Commun）[D1] | 通用推理模型 + 计算化学模型 + 工具注册表，做机理发现 | 只有 3 个案例，无定量 bench | 声称公开 |
| X-Master / SciMaster | 2025-07 | P（SJTU + SH）[C4] | 以代码作交互语言的 deep research | HLE 32.1% | — |
| RSIE | ICLR 2027 投稿 | UR（匿名，SH 血统为推断）[D1] | 只保留复用后能测出提升的经验，再自蒸馏；饱和任务换新 | 在 ResearchClawBench、SGI-Bench、GDPVal 上有提升，摘要无数字 | 未知 |
| RSI-Anything | 2026-10 | P（作者含 SH / CUHK 名字，未核实）[C1][C2] | JEPA 世界模型选动作，经兼容性检查后才保留更新 | 2 个 Suzuki 筛选，40 次实验内最佳产率均值 96.15% vs BO 82.16% | — |
| 书生·端砚（Intern InkStone）+ Science Harness | 2025-07 上线，2026-09-13 全栈开放 | G [D1] | 状态管理、跨轮上下文、重规划；带 7 维评审 agent | — | Web 服务，不能作论文基线 |
| 书生·能工（Fe-Cr 液流电池维 C 添加剂） | 2026-11-23 | G（新闻）[D1] | MinerU.Chem 解析 → Intern-S2 估计 → FlowBD 物理校验 | 容量 +5%、电堆能效 +3.5%、成本 −20%（自述） | 否 |
| MolClaw（药物方向，仅列名） | 2026-04 | P [D1] | 70 个三层技能；论文自认技能层是静态的 | — | MIT |
| **C. 技能、工具与数据检索平台** | | | | | |
| SCP（Science Context Protocol） | 2025-12 | P [D1] | MCP 扩展 + hub，接入 1,600+ 工具 | — | InternScience/scp |
| ChemClaw（另有 DrClaw，仅列名） | 2026-03-10 创建，03-31 后停更 | G [D1] | 26 个 MVP 技能 + 17 个 Planned；反应结果预测、条件优化仍是 Planned | — | MIT |
| SeevoMap | 2026-03 | G [D1] | 4,000+ 条执行记录，格式为 (idea, diff, result)，可注入 prompt | — | pip + HF |
| Sci-PRM / SCIPRM70K | 2026-05 | G [D1] | 感知工具调用的过程奖励模型 | 17,818 条轨迹、86,314 个标注步，含化学 | 代码 + 数据 |
| Skill-as-Pseudocode | 2026-05 | EMNLP 2026 Findings（A；SH 共同作者 Yuhang Zang）[D1] | 把技能库重构为类型化、可验证的契约 | 只在 ALFWorld 上评测 | 代码 |
| InternBootcamp | 2025-08 | P [D1] | 1,000+ 个可验证任务生成器，化学占比小 | — | 代码 |
| Reaction precedents / DianShi-RetroStepLM | 2026-10-29 | P（Nature 系版式，非 ML 会议）[B1][V-prec] | 训练覆盖与检索覆盖分开控制，只扩充检索库 | 微调的 4B RetroStepLM-RAG 在留出模板上 Top-1 13.0→58.0%（历史集）、4.9→23.1%（Test-2025）；14 个通用 LLM 加先例后全部提升；排除同模板先例反而低于无检索（19.35 vs 22.85） | 仓库 Apache-2.0；评测分区与模板划分已公开；2.71M 语料和 RAG 检查点未发布 |
| DianShi-RxnDB | 2026-09 | P [C4][V-prec] | USPTO + EPO 1976–2025，24M 实例，其中 14.8M 合格反应；提供 MCP | 抽样 1,300 条的字段准确率 92.95% | 只有 Web + MCP，非商业免费，无批量下载；论文 CC BY-NC-SA 4.0 |
| ChemRANG / ChemVD | 2026-04 / 2026-09 | G [D1][D2] | 反应角色标注 + 生成负样本；HTE 底物 OOD 划分，带泄漏审计 | 无 | MIT / CC-BY；HF AI4Chem/ChemVD-Train-Eval |
| MinerU.Chem / CrystalX / Awesome-Scientific-Skills | 2026 | G [D1] | 化学文档解析 / 单晶 XRD 结构解析（README 称已中 JACS）/ 技能清单 | — | 代码 |
| **D. 假设发现** | | | | | |
| MOOSE-Chem / TOMATO-Chem | 2024-10 | ICLR 2025（T3）[D2] | 把 P(h given b) 拆成灵感检索、组合、排序 | 51 篇论文；Hit ratio 83.7%；GPT-4o 评最高 4.02 分，但专家复评 0/51 得满分 5 | GitHub |
| MOOSE-Chem2 | 2025-05 | NeurIPS 2025（T3）[D2] | 由粗到细的层级启发式搜索 | soft / hard recall 40.35 / 23.04 vs ChemCrow 12.28 / 7.20 | GitHub |
| MOOSE-Chem3 | 2025-05 | W（NeurIPS 2025 AI4Science）；ICLR 2026 拒；2026 年三轮 ACL ARR [D2] | 用 LLM 构建的模拟器给反馈，in-context RL 排序 | 15.2 vs 28.6 trials；模拟器与 124 个真实结果 ρ 0.960 | 工具包 |
| ResearchBench | 2025-03 | ACL 2026 Findings（A）[D2] | 12 个学科的灵感检索 / 组合 / 排序 | 化学 113 篇；检索能力到 8B 增长很快，约 70B 处进入瓶颈 | GitHub |
| MOOSE-Star | 2026 | ICML 2026（T3；OpenReview 只列 Zonglin Yang、Lidong Bing）[D1] | 证明直接训练 P(h given b) 是 O(N^k)，分解 + 层级检索降到 O(log N) | 发布 TOMATO-Star，108,717 篇（38,400 GPU h） | 未查 |
| Intern-Atlas | 2026 | NeurIPS 2026（T3，aff~）[D2] | 方法演化图，以 AI 方向为主 | 1,030,314 篇论文，9,410,201 条边 | 未核实 |
| **E. 实验优化回路** | | | | | |
| ChemBOMAS | 2025-09 | P，ICLR 2026 拒 [D2][A4] | 用 1% 标注微调 LLM 回归器生成伪数据，混合 RAG 划分子空间，UCB 选子空间后跑 BO | Suzuki 3 轮到 96.15（纯 BO 16 轮到 83.16）；arylation 81.26（数据集最大 84.65）；Buchwald-sub-2 56.81，等于数据集最大值；湿实验 96% vs 化学家 15% | 仓库 ShLab-ai4chem/ChemBOMAS-CMO（未复核） |
| LGBO | 2026 | ICLR 2026（T3，aff~）[A4][D2] | LLM 偏好抬升 GP 均值，并保证最坏情况不差于 BO | Fe–Cr 电解液湿实验 6 轮达最优值的 90%，BO 需 >10 轮 | GitHub Xinzhe309/LGBO |
| TagBO | 2026 | NeurIPS 2026 spotlight（T3，aff~）[A4] | 只取 LLM 给出的序关系先验，构造任务感知图核，做混合变量 BO | 数字未提取 | 论文称公开 |
| ChemMAS（From What to Why） | 2025-09 | ICLR 2026（T3，aff~ 未核实）[V-rxn] | 机理 grounding + 多通道先例召回 + 约束辩论，做条件推理 | 私有集 catalyst Top-1 similarity 78.1 vs GPT-5 62.7；ChemCoTBench-RCR catalyst 62.1 | 代码未见公开 |
| **F. Benchmark** | | | | | |
| RxnOptBench | arXiv 2026-09-29 | NeurIPS 2026 E&D（T3）[V-rxn] | 552 张条件筛选表生成 4,773 题；按产率 / 选择性效用确定性打分；有 / 无先例孪生题 | MC_single Claude-Opus-4.7 48.6%（随机 36.5）；MC_all 36.8（随机 17.8）；FIB Strict GPT-5.5 16.1（随机 5.9）；给先例后 MC_single +13–18 pp | 代码 MIT；数据 HF gated auto，非商业研究许可 |
| QCBench | 2025-08 | JCIM 2025（J，DOI 10.1021/acs.jcim.5c02033）[V-qc] | 350 道数值计算题，7 个子领域 | o3 46.8%（350 题，Appr.）；其中 139 题取自 SciBench | HF apache-2.0；GitHub 无 LICENSE |
| SpectrumWorld / SpectrumBench（KDD 版改名 SpectrumVQA） | 2025-08 | KDD 2026（A）；ICLR 2026 拒 [D2][V-spec] | 14 个谱学任务 | 逆问题平均 3.50%（只有 20 题），最高 40.00（InternS1-think）；生成类由 GPT-4o 打分 | GitHub 无 LICENSE；数据无许可 |
| TOMG-Bench → Speak-to-Structure | 2024-12 | KDD 2026（A）；ICLR 2026 拒；PolyU 主导 [D2] | 45,000 题，用 RDKit 校验约束 | MolCustom SR ≤0.25 | HF |
| SFE | 2025-06 | NeurIPS 2025 D&B（T3）[D2][V-sci] | 830 道 VQA；化学 285 题，范围内 180 题 | o3 化学 28.91，天文 24.24 更低；GPT-4o 评分 | HF MIT |
| LabUtopia | 2025-05 | NeurIPS 2025 D&B（T3，aff 推断）[D2] | 具身实验室仿真 | L4 清洗烧杯任务 14.0 | 代码 |
| ExpVid | 2025-10 | ICLR 2026（T3，aff~ OpenGVLab）[D2] | 湿实验视频理解 | 未提取 | GitHub |
| SGI-Bench | 2025-12 | P [D2][V-sci] | 1,263 题，5 类任务，10 个学科；化学约 38 题（推断） | DR EM ≤18.48；干实验代码可运行率 98.85，PassAll@5 只有 36.64；湿实验最高 36.63 | 代码 MIT；数据自 2026-06-02 起 HF gated |
| ResearchClawBench | 2026-05 | P [D2][V-sci] | 40 个论文复现任务，GPT-5.1 按 rubric 评分 | 论文内 Claude Code 21.5，化学 9.3；榜单 InnoClaw 2.0 34.89（第 2）；化学范围内只有 1 题 | MIT |
| ATLAS | 2025-11 | P [D2] | 约 800 道开放题，化学 117；LLM 评审团打分 | GPT-5-High 42.9 | open-compass |
| Taiyi-Bench | 2026-11 | P [D1] | 265 个任务、50 篇论文、8 项 LLM 评审指标 | 见 Sage-Taiyi | 数据可得性未知 |
| SCHEMA（Tracing the Cascade） | 2026-08 | NeurIPS 2026 E&D（T3，aff~）[D2] | 在概念图上审计科学 agent 的幻觉级联 | 幻觉集中在"知识枢纽"节点 | GitHub |
| Agent Frontier Exam（AFE） | 2026-08 建库，11 月 v0.1 | G（无论文）[D2] | 未解前沿问题的 live 基准，冻结的确定性验证器 | 109 个任务、11 个领域（仅据 README） | GitHub + Docker |
| ScienceBoard | 2025-05 | ICLR 2026（T3，aff 推断）[D1][V-sci] | 科学软件 GUI agent | 没有化学领域（[V-sci] 更正） | 代码 |
| MolRecBench-Wild / SciDocBench | 2026-05 / 09 | P [D1] | OCSR（5,024 张图）/ 科学文档理解 | SciDocBench 上 Claude-Opus-5 62.6 | 代码 |
| **G. 评测工具包** | | | | | |
| SciEvalKit + OpenCompass Intern-Discovery-Eval | 2025-12 | P [D2] | 7 个能力 × 6 个学科，封装约 22 个 bench；规则 + LLM 评；代码在沙箱执行 | 没有模型在方程级操作上超过 50、在端到端可执行代码上超过 30；ChemBench（Mirza）Gemini-3-Pro 73.08 | GitHub（基于 VLMEvalKit） |

**SH 在 ML 会议上的记录**（化学相关为主）[D1][D2]
- 被接收：
  - MOOSE-Chem（ICLR 2025，T3）、MOOSE-Chem2（NeurIPS 2025，T3）；
  - SFE、LabUtopia（NeurIPS 2025 D&B，T3）；
  - ExpVid、ScienceBoard（ICLR 2026，T3）；
  - 2026 年 aff~ 的 RxnOptBench、TagBO、SCHEMA、Intern-Atlas（NeurIPS 2026，T3），以及 LGBO、ChemMAS（ICLR 2026，T3）。
- ICLR 2026 拒稿：Chem-R、ChemBOMAS、MOOSE-Chem3、SpectrumWorld、TOMG / Speak-to-Structure、InternAgent-MLE；InternAgent-DR 被 desk reject。
- 规律：
  - 被接收的要么是清晰的 bench，要么有形式化保证，例如 MOOSE-Star 的复杂度论证、LGBO 的"不差于 BO"保证。
  - 通用 agent 报告和化学 LLM 被拒。按 [IB]，ICLR 2026 审稿人指出 Chem-R 没有质量、电荷、价态一致性检验。

---

## 2. 分线拆解

### 2.1 基础与化学模型

**核心思路**
- 做"科学通才"大模型：Intern-S1（241B）→ S1-Pro（1T）→ S2（35B / 397B）→ Sage S2.1（744B）。手段是 SMILES 标签 tokenizer、InternBootCamp 可验证 RL、多教师蒸馏（Intern-S1，P 2025；Intern-S1-Pro，P 2026；Atria Dawn，P 2026）[D1]。
- 化学小模型走 RL 路线：Chem-R 做协议蒸馏 + GRPO（P 2025，ICLR 2026 拒）；SciReasoner 用工具校验奖励（P 2025）[D1]。

**实测数字**
- 在格式型 bench 上领先：
  - Intern-S1-Pro SmolInstruct 74.8 vs Gemini-3-Pro 58.3（P 2026）[D1]；
  - 自家 SciReasoner bench 55.5 vs GPT-5.2 13.6（P 2025），[D1] 判断存在格式偏置。
- 在条件和文献推理上落后：
  - RxnBench-Doc：Intern-S1 0.195、Intern-S2 0.294，最佳 Gemini-4-Argon 0.625（RxnBench，JCIM 2026，J；DP Technology 出品，非 SH）[D2][V-prec]；
  - USPTO-50K Top-1：Intern-S1 20.8 vs GPT-5.2 21.8（RetroDFM-R 报告，P 2026）[A3]；
  - SH 早期的 ChemLLM 在 RxnOptBench 上处于随机水平：MC_all 20.7 vs 随机 17.8，Score 0.545 vs 0.540（RxnOptBench，NeurIPS 2026 E&D，T3）[A3][V-rxn]。

**他们自己承认的局限**
- Intern-S1：GPQA、IFEval 仍有余量；tokenizer 只覆盖 4 种模态。
- Intern-S1-Pro：唯一的 future work 是"扩展到更多专业领域"。
- Chem-R：分子设计不是最优；TOMG 没有纳入 RL。
- Sage S2.1 Flash：新闻称 RSI 只是"前期探索"，README 不提 RSI（G 2026）。
- Intern-S2：没有技术报告，化学表只有图片 [D1]。

**我们能学的**
1. Chem-R 的"带警示的推理协议"本质上是离线程序性记忆。我们改为测试时从 agent 自身的成功和失败中生成；(1−acc)^α 可用作任务流的采样权重（Chem-R，P 2025）[D1]。
2. Intern-S1 的 `<SMILES>` 标签可作为结构感知记忆键的工程参照（P 2025）[D1]。
3. 在没有真值的子任务上，借用 Sci-CoE 的 solver-verifier 共进化（P 2026）[D1]。
4. 把 SH 开源 backbone 当作被提升对象，1–2 张 GPU 即可：Intern-S1-mini 8B、Intern-S2-Preview 35B、Agents-A1、SciReasoner-8B、Chem-R-8B。在它们身上证明增益与模型无关，便宜又有说服力 [D1]。

**留下的缺口**
- 模型层没有测试时记忆，也没有 agent 循环。
- 格式型 bench 上的优势没有转化为条件选择和文献推理能力（见上面的数字）。
- 没有化学参数化记忆；MemSFT 不是化学的。这只适合作次要消融 [D1]。

### 2.2 科学 / 化学 agent

**核心思路**
- InternAgent-1.5（P 2026）分 Generation / Verification / Evolution 三段，记忆分三类：
  - Strategy-Procedural Memory（SPM）：跨任务，只在 deep-research 路径上；
  - Task-Episodic Memory：任务内；
  - Semantic-Knowledge Memory，外加 Idea Graph [D1]。
- Self-Harness（P 2026）让 harness 自我修改，用回归测试决定是否接受修改 [D1][C3]。
- Sage-Taiyi（P 2026）做元认知调度 [D1]。
- CheMatAgent（P 2025）离线学习工具规划 [D1]。
- RSIE（UR，匿名）只保留"复用后能测出提升"的经验 [D1]。

**实测数字**
- InternAgent-1.5：ChemCoTBench 主产物 Top-1 0.86 / FTS 0.94（Gemini-3-Pro-Thinking 0.81 / 0.91）；副产物 Top-1 0.62，FTS 0.42。AutoRYP R² 36.6 vs 27.6（P 2026）[D1]。
- Self-Harness 最高 +132%，但只在 Terminal-Bench 2.0、SWE-bench Verified、AppWorld 上测，没有化学（P 2026）[D1]。
- Sage-Taiyi：Taiyi-Bench 54.0 vs 47.9（LLM 评审）。两项湿实验产率都来自专家划定条件空间内的 BO（P 2026）[D1]。
- RSI-Anything：96.15% vs BO 82.16%，只有 2 个 Suzuki 筛选（P 2026）[C1]。

**他们自己承认的局限**
- InternAgent-1.5：
  - 文档说记忆的价值随"同一任务"的重复使用增长；
  - SPM 默认关闭，KB 数据没有打包；
  - future work 是把计算和实验验证耦合，加快假设到验证的周期；论文没有局限节 [D1]。
- Sage-Taiyi 的 future work：用累积的研究经验精炼 Cognitive Repertoire，考察跨域复用，在预算约束下扩展多 agent 探索；论文没有局限节。但 2026-11-11 的新闻标题已经宣称"补齐经验沉淀闭环"[D1]。
- Self-Harness 只在通用领域测过 [D1]。
- RSI-Anything 自己警告：策略演化后，世界模型的预测会变得不可靠 [C2]。
- MolClaw（药物方向，只记一句）：论文自认技能层是静态的，agent 不从过往执行中学习 [D1]。

**我们能学的**
1. **Self-Harness 的回归验收**换成化学版：用化学回归套件，加上化学弱点分类（无效价态、原子不守恒、立体错误、角色错配、先例检索遗漏）驱动定向编辑（P 2026）[D1]。
2. **InternAgent-1.5 的三类记忆分工**，以及 novelty = 1 − max similarity（P 2026）[D1]。
3. **Sage-Taiyi 的 Evidence State**：每条发现都链接到来源，可直接用作记忆条目的 provenance 字段（P 2026）[D1]。
4. **RSIE 的门控规则**（复用有收益才保留）和饱和任务替换，复现为我们的消融臂（UR）[D1]。
5. **CheMatAgent 的 PRM/ORM** 作为"学习型验证器"对照臂（P 2025）[D1]。
6. **ResearchHarness** 作为公平的执行基底（MIT）[D1]。

**留下的缺口**
- 所有 SH agent 的记忆都用文本做键，InternAgent 用的是 bge-base-en-v1.5。
- 写入前不做化学校验。
- 不测跨化学任务族的迁移。
- 检索不由 agent 决定：InternAgent 每次跑全量 deep research；CheMatAgent 只选工具，不决定要不要检索。
- 失败记忆只有三档标签（相对基线的 pos / neutral / neg）[D1]。

### 2.3 技能、工具与数据检索平台

**核心思路**
- 工具供应走 MCP：SCP 接入 1,600+ 工具（P 2025）。
- 技能是人工整理的静态库：ChemClaw（G 2026）。
- 经验共享：SeevoMap（G 2026）。
- 学习型过程验证器：Sci-PRM（G 2026）[D1]。
- 2026 年秋季新增"DianShi"反应数据栈：
  - 反应库 DianShi-RxnDB（P 2026）；
  - 先例检索研究 Reaction precedents，配 DianShi-RetroStepLM（P 2026）[C4][V-prec]。

**实测数字**
- Reaction precedents（arXiv 2610.40249，P 2026）：
  - 微调的 RetroStepLM-RAG（Qwen3-4B）权重固定、只扩充检索库，留出模板 Top-1 从 13.0% 升到 58.0%（Test-2001-2024），从 4.9% 升到 23.1%（Test-2025）。
  - 14 个通用 LLM 加 5 条先例后全部提升；gemini-3.8-flash 在 Test-2025 上从 22.85% 升到 35.74%。
  - 检索只用 ECFP 产物相似度。排除同模板先例后 19.35%，低于无检索的 22.85%。
  - 参考模板限制（oracle）比标准检索高 +37.8 pp（gemini-3.8-flash）和 +46.5 pp（deepseek-v4.1-flash）[B1][V-prec]。
- DianShi-RxnDB：14.8M 合格反应，字段准确率 92.95%（P 2026）[C4]。
- ChemClaw：26 个 MVP 技能 + 17 个 Planned（G 2026）[D1]。

**他们自己承认的局限**
- precedents 论文明确说，oracle 限制属于特权诊断设置，不是可部署的检索方式 [V-prec]。
- ChemClaw 的 reaction-outcome-prediction 和 condition-optimization 仍是 Planned，仓库 2026-03-31 后没有更新 [D1]。
- 核查者的观察：
  - precedents 论文没有讨论通用 LLM 的污染。Test-2025 只是相对其微调模型的时间留出；而 DianShi-RxnDB 收录了 2025 年专利，用它的 MCP 检索可以直接查到测试答案 [V-prec]。

**我们能学的**
1. **实验设计**：训练覆盖与检索覆盖分开控制，配合模板留出和时间切分。这正是自改进 harness 应报告的协议 [B1]。
2. **指标**："恢复了多少 oracle 余量"可以直接当作学习检索键的指标 [B1][V-prec]。
3. **技能接口**：Skill-as-Pseudocode 的类型化契约（EMNLP 2026 Findings，A），换成化学类型 I/O：Mol、Reaction、Conditions、Quantity[unit] [D1][C3]。
4. **经验记录格式**：SeevoMap 的 (idea, diff, result)（G）[D1]。
5. **现成工具与静态消融**：ChemClaw 的 L1 工具（xTB 几何优化、NMR / IR / MS 模拟、OPSIN、DECIMER）直接拿来用，同时作为"静态技能"消融（G，MIT）[D1]。

**留下的缺口**
- 学会选哪类先例，这件事没有方法。上界已经知道，方法空着 [B1]。
- SeevoMap 无条件注入经验，也不校验 [D1]。
- Sci-PRM 只是学习型验证器，没有物理或规则检查 [D1]。
- 所有技能库都是静态或人工整理的 [D1]。

### 2.4 假设发现（MOOSE 系列）

**核心思路**
- 把 P(h given b) 拆成灵感检索、组合、排序（MOOSE-Chem，ICLR 2025，T3）[D2]。
- 由粗到细的层级搜索（MOOSE-Chem2，NeurIPS 2025，T3）[D2]。
- 用 LLM 模拟器给反馈（MOOSE-Chem3，W）[D2]。
- 用复杂度论证解释为何要分解：O(N^k) → O(log N)（MOOSE-Star，ICML 2026，T3）[D1]。

**实测数字**
- MOOSE-Chem：Hit ratio 83.7%，但真值灵感本身就在检索库里；GPT-4o 评最高 4.02 分，专家复评 0/51 得满分。
- MOOSE-Chem2：soft recall 40.35 vs ChemCrow 12.28。
- MOOSE-Chem3：15.2 vs 28.6 trials，模拟器 ρ 0.960。
- ResearchBench：检索能力在约 70B 处进入瓶颈（ACL 2026 Findings，A）[D2]。

**他们自己承认的局限**
- MOOSE-Chem3 自述因为真实实验太贵才改用模拟 [D1]。
- MOOSE-Chem 自述用 pre-2024 截止的 LLM 控制污染，按与真值的相似度评价 [D1]。

**我们能学的**
- MOOSE-Star 说明：化学论文配"形式化 + scaling 曲线"能进 ICML 主会（ICML 2026，T3）[D1]。我们的检索触发可以照此给出可处理性论证，并画 cost / accuracy Pareto [D1]。

**留下的缺口**
- 全部是任务内学习，评估依赖 LLM judge，n=51 [D2]。
- MOOSE-Chem3 在 2026 年三轮 ACL ARR 后仍未中。[D1] 推断审稿人质疑模拟器的真实性，但评审原文没读到。
- 对我们的判断：不进入假设生成赛道（judge-based，SH 已深耕），只借它的形式化写法。

### 2.5 实验优化回路

**核心思路**
- 把 LLM 放进 BO：
  - ChemBOMAS 用伪数据 + RAG 划分子空间 + UCB（P 2025）；
  - LGBO 用偏好抬升 GP 均值（ICLR 2026，T3，aff~）；
  - TagBO 只取 LLM 的序关系先验（NeurIPS 2026，T3，aff~）[A4][D2]。
- 条件推理走先例召回 + 机理 grounding：ChemMAS（ICLR 2026，T3，aff~）[V-rxn]。
- Sage-Taiyi 在专家划定的空间里跑 BO（P 2026）[D1]。

**实测数字**
- ChemBOMAS 四组 best-found 为 96.15 / 81.26 / 80.00 / 56.81，数据集最大值为 96.15 / 84.65 / 80.91 / 56.81。所以这些查表 oracle 只能测样本效率，测不出终值余量（[D2] checker 更正）。
- LGBO：6 轮达到最优值的 90%，BO 需要 >10 轮 [A4]。
- ChemMAS：Top-1 similarity 是三种指纹的 Tanimoto 平均，很宽松；通用 LLM 只是在 ChemMAS 召回的 5,000 个候选中排序，直接用 SMILES 提示时只有约 5% [V-rxn]。

**他们自己承认的局限**：调研文件中没有找到这条线的自述局限。下面是别人发现的问题：
- ChemBOMAS 被 ICLR 2026 拒 [D2]。
- [A4] 提醒：伪数据可能把标签信息带进先验。
- ChemMAS 的 544,591 条私有数据按 8:1:1 随机划分，没有声明把查询排除出召回库，三个召回通道也没有逐一消融 [C4]。[V-rxn] 推断这批数据可能就是 USPTO-Condition 训练集。

**我们能学的**
1. TagBO 只把 LLM 当带噪声的序关系先验，这是使用不可靠 LLM 的稳健方式 [A4]。
2. LGBO 的"不差于 BO"保证，可以作为我们小形式化陈述的写法模板（ICLR 2026，T3）[A4]。
3. ChemBOMAS 的"RAG 划分搜索空间"，是"检索 → 闭环"的桥 [D2]。
4. ChemMAS 的多通道先例召回，可以作为我们的一种检索算子 [V-rxn]。

**留下的缺口**
- 所有这些回路都只在单个 campaign 内学习，不报告跨 campaign 或跨反应族的迁移 [D2][A4]。
- 静态 QA 和闭环之间没有连起来。RxnOptBench 与 ChemBOMAS 的通讯作者都是 Yuqiang Li，[A4] 直接预测"桥接"是该组下一篇。
- 指标必须改成"达到 95% 最大值所需轮数"或"小预算下的 regret"，比终值没有意义 [D2]。

### 2.6 Benchmark

**核心思路**
- 跨学科、广覆盖：SGI-Bench、SFE、ResearchClawBench、ATLAS、Taiyi-Bench。
- 少量化学原生 bench：RxnOptBench、QCBench、SpectrumBench、TOMG。
- 2026 年开始转向确定性验证器（RxnOptBench、AFE）和轨迹审计（SCHEMA）[D2]。

**实测数字**
- RxnOptBench（NeurIPS 2026 E&D，T3）：
  - MC_single 48.6 vs 随机 36.5；MC_all 36.8 vs 17.8；FIB Strict 16.1 vs 5.9。
  - 化学专用 LLM 处于随机水平。
  - 先例使前沿模型的 MC_single Acc 提高 +13–18 pp，在 MC_all 上中性或为负。
  - 前沿模型是在 reasoning 关闭的设置下测的；至今没有任何 agent 或记忆基线 [V-rxn]。
- SGI-Bench（P 2025）：干实验代码可运行率 98.85，PassAll@5 只有 36.64；DR EM ≤18.48 [D2]。
- QCBench（JCIM 2025，J）：o3 46.8%。但宽松容差下 o3 超过 80%，所谓"大余量"主要来自过严的评分器 [V-qc]。

**他们自己承认的局限**
- SGI-Bench 的 future work：元分析中的数值稳健性、可行性感知奖励、超越语法的科学代码、带分支和时间感知的协议推理、更好的检索与工具生态。数据 gated 的目的是防止 agent 通过网页检索找到题目 [D2]。
- RxnOptBench 作者不声称评测无污染；披露了 MC 子集的候选顺序局限 [V-rxn]。
- SpectrumBench 自己的 Table 6 显示，换评审模型后 IP 分数不同 [V-spec]。

**我们能学的**
1. RxnOptBench 的先例孪生设计，可以直接改造成主动检索设定 [V-rxn]。
2. SGI-Bench 的 gated 防泄漏做法 [D2]。
3. AFE 的冻结确定性验证器加受控网络 [D2]。
4. SCHEMA 的"一个错误的基础结论会沿轨迹传播"，用于记忆卫生审计 [D2]。
5. ResearchClawBench 的失败分类：protocol mismatch、evidence mismatch、missing scientific core [D1]。

**留下的缺口**
- 没有任何 SH bench 测跨任务或随时间的学习 [D1][D2]。
- 化学样本少：SGI 化学约 38 题；ResearchClawBench 范围内只有 1 题 [V-sci]。
- judge 依赖重，且已被证明可以被 hack：ICLR 2027 投稿 "When We Evaluate AI Scientists, What Are We Evaluating?"（UR）在 ResearchClawBench 上发现了伪造数字 [D1]。
- 缺"允许工具、并逐步验证中间化学状态"的评测 [D2]。

### 2.7 评测工具包

**核心思路**：SciEvalKit（P 2025）在 VLMEvalKit 上封装约 22 个 bench（含 ChemBench、ChemBench4K、LLM4Chem），配 OpenCompass 的 Intern-Discovery-Eval 榜单 [D2]。

**实测数字**：没有模型在方程级操作上超过 50、在端到端可执行代码上超过 30；ChemBench（Mirza）上 Gemini-3-Pro 73.08 [D2]。

**他们自己承认的局限**：调研文件中没有记录。另外，它的 Table 1 把 ResearchBench 误标为 "ICML 25" [D2]。

**我们能学的**：用它把我们在 SH backbone 上的次要 OOD 结果对齐到 SH 自己的口径，审稿人更容易对照 [D1]。

**留下的缺口**：只做静态 QA，没有流式或迁移评测，没有成本核算，也没有化学状态校验 [D2]。

---

## 3. 技术路线判断

### 3.1 SH 已握有的零件（按层）

| 层 | 已有零件 | 出处 |
|---|---|---|
| 反应数据 | DianShi-RxnDB 14.8M（P 2026）；precedents 语料 2.71M（未发布）；ChemBOMAS 用的公开 HTE 网格；ChemVD OOD 划分（G） | [C4][V-prec][D2] |
| 检索 | ECFP 先例检索；DianShi MCP；InternAgent deep research；MinerU.Chem 文档解析；RxnCaption / RxnID | [B1][V-prec][D1] |
| 模型 | Intern-S2、Sage S2.1 / Flash、Chem-R、SciReasoner、Agents-A1 | [D1] |
| 工具 | SCP 1,600+；ChemClaw（含 xTB、谱图模拟）；CheMatAgent 137 个工具 | [D1] |
| Harness | Self-Harness、Harness-of-Harness、ResearchHarness、端砚 Science Harness | [D1] |
| 记忆 | InternAgent SPM / Episodic / Semantic；SeevoMap；MemSFT | [D1] |
| 验证器 | Sci-PRM（学习型）；FlowBD 物理校验（只在工业 agent 中）；7 维 LLM 评审；回归测试 | [D1] |
| 闭环 | ChemBOMAS、LGBO、TagBO、Taiyi 的 BO | [D2][A4] |
| Bench | RxnOptBench、QCBench、SGI-Bench、ResearchClawBench、AFE、SCHEMA | [D2] |
| RSI 叙事 | RSI 综述 "The Last AI Built by Humans"（P 2026，作者含周伯文、Conghui He）；S2.1 Flash 的 RSI 前期探索；RSIE / RSIBench（UR，血统未核实） | [D1] |

### 3.2 行为模式（据文件观察）

1. **发布快。** 2026 年 10+ 份 agent / harness 报告，2026-11 集中发布了三项 [D1]。DianShi 这一组从 RxnOptBench v1（2026-09-29）到 precedents（2026-10-29），再到 RetroStepLM 仓库（2026-11-02），间隔约一个月 [V-rxn][V-prec]。
2. **化学方法论文更多投期刊。** precedents 用 Nature 系版式；ARCHE 投 Nat Commun；QCBench 中 JCIM。投 ML 会议的多是 bench 和带保证的 BO [D1][D2][V-prec]。所以他们在 ICML 主会上直接撞车的概率低于在 arXiv 上抢先的概率。但只要上了 arXiv，就是我们必须引用的先行工作。
3. **重广度、轻化学深度。** InternAgent-1.5 的化学只是两个 demo；S2.1 Flash 没有化学数字 [D1]。
4. **门控都是通用的或 LLM 的，不是化学的。** 回归测试、7 维评审、LLM 打分、药物规则；没有任何 SH 系统用原子守恒、价态、xTB 之类的检查来门控记忆写入 [D1]。
5. **RSI 偏训练期。** Atria Dawn 的 Verifiable Experience Pipeline 是训练数据管线；S2.1 Flash 的 RSI 来自执行轨迹的训练 [D1]。

### 3.3 下一步最可能做什么（推断，按可能性排序）

1. **在 RxnOptBench / DianShi 上学"选哪些先例"，或做一个会检索先例的 agent。**
   - 依据：同一作者群；oracle 余量已经量化；RxnOptBench 还没有 agent 基线；DianShi MCP 现成 [V-rxn][V-prec]。
   - 可能性：高。
2. **把检索接到闭环**：用 RxnOptBench 的 5,451 条行级记录启动 ChemBOMAS 网格。[A4] 明确做了这个预测。可能性：中高。
3. **自动技能发现，或从经验精炼 repertoire。** MolClaw 和 Taiyi 都把它写进了 future work [D1]。可能会出，但大概率是通用或药物方向，带化学校验门控的概率低。
4. **从执行轨迹做训练期 RSI**（S2.1 Flash、Atria）[D1]。这和我们的测试时记忆是两条路，威胁低到中。
5. **通用的 verified RSI 评测。** RSIE、RSIBench 已在 ICLR 2027 审稿中，结果 2026-12-16 公布（[C3][IB] 更正后的日期）。若被接收，到 ICML 截稿时就是已发表的先行工作。
6. **催化**：Taiyi 的 BO 案例、ARCHE 的机理案例、液流电池工业 agent 大概会继续以案例或期刊形式出现。做成 benchmark 的可能性低 [D1]。

### 3.4 对我们候选方向的抢占速度（时间均为推断）

| 我们的候选方向 | SH 已有 | SH 还缺 | 抢占可能 | 估计时间 | 我们的护城河 |
|---|---|---|---|---|---|
| ① 学"检索什么 / 何时检索"（反应先例） | oracle 诊断、DianShi 语料与 MCP、RxnOptBench 孪生题、ChemMAS 多通道召回 | 可部署的选择策略；跨任务学习 | **高** | 1–3 个月，可能早于我们截稿 | 从已验证经验在线学习键的层级（反应类 → 模板 → 反应中心）；跨任务族迁移；成本 Pareto；用公开语料 clean-room 重建 oracle 余量 |
| ② 化学验证器门控的记忆写入与删除 | ChemClaw 的 xTB / 谱图模拟工具、FlowBD、Sci-PRM、回归测试 | 规则和物理检查接入记忆写入；测量门的精度 | 中 | 3–6 个月 | 验证器阶梯，报告逐级假准入率；与 LLM 门（同名 ICLR'27 投稿精度 63–75%，UR）[A1] 以及 RSIE 式复用收益门正面比较 |
| ③ 化学结构做键的记忆 | Intern-S1 的 SMILES 标签、InternAgent SPM（文本键）、SeevoMap | 结构键；结构相似检索进入记忆 | 低到中 | 3–6 个月 | 与 bge 文本键、TF-IDF（同名投稿用的就是它）正面对照；近重复陷阱、随机化 SMILES 测试 |
| ④ 化学族任务流协议 | RxnOptBench 表级 20 类标签、QCBench 子领域、HTE 网格、AFE | 拼成流，定义化学 held-out，规定迁移指标 | 中 | 2–4 个月 | 写成协议贡献：FWT / BWT / 负迁移 / 每点成本，预注册顺序与 seed |
| ⑤ 跨 campaign 条件优化迁移 | ChemBOMAS、LGBO、TagBO、行级记录、ChemVD | 跨 campaign 记忆与评测口径 | 中高 | 2–4 个月 | 预算化、自适应的检索动作；跨反应族评测 |
| ⑥ 多相催化定量定律记忆（OC20 系） | 文件中没有任何 SH 表面催化或 MLIP 工作 | 全部 | 低 | >6 个月 | 作为次要案例，方案见 [A5] |
| ⑦ 化学技能归纳（填 ChemClaw 的 Planned 槽） | ChemClaw、Taiyi repertoire | 经验证的技能归纳与删除 | 中 | 3–6 个月 | 用确定性步骤校验做技能的验收测试 |

结论：
- ① 最有价值，也最危险，要么最先做，要么做得比他们深。我们的差异是"学习 + 跨族迁移 + 成本"，不只是"用了先例"。
- ② 和 ③ 是 SH 体系结构上的盲区，可作为方法主干。
- ④ 是证据形式。
- ⑤ 适合做催化案例。
- ⑥ 不必和 SH 赛跑。

---

## 4. 可直接利用的资产

| 资产 | 内容 | 许可 / 门槛 | 怎么用 | 注意 |
|---|---|---|---|---|
| RxnOptBench（NeurIPS 2026 E&D，T3） | 4,773 题，8 个子集；有 / 无先例孪生题；表级标签：20 类 `primary_transformation`、`catalyst_classes`、`energy_sources`；12 个模型的存档预测 | 代码 MIT；数据 HF gated auto，RxnOptBench Noncommercial Research License v1.0，禁止镜像 [V-rxn] | headline。以表或 DOI 为单位构造任务流；按反应类或能量来源留出；孪生题量化主动检索的收益 | gold 已改为 v0.2.6-target-policy，论文 Table 2 是旧快照；没有 train / dev；题目 id 里带 DOI，能联网的 agent 可以直接查到答案；由测试记录派生的记忆库不能公开；必须开 reasoning 重跑基线 [V-rxn] |
| DianShi-RetroStepLM（arXiv 2610.40249，P） | Test-2001-2024 / Val（各 3,798 条），Test-2025 / Val（各 1,886 条）；3 个种子的模板 retained / withheld 表（每个种子留出 920 个模板）；USPTO-50K 划分；RetroStepLM-Direct 模型 | 仓库 Apache-2.0；HF 资产卡标 `other`（模板 Apache-2.0，eMolecules 库存按其自身条款）[V-prec] | 逆合成先例切片：3 个种子正好对应 3 个留出族划分；指标用"恢复 oracle 余量的比例" | 2.71M 检索语料、RAG 检查点、检索索引都没有发布，oracle 上限只能引用、不能复现；需用 USPTO 自建替代语料（USPTO 语料更弱：24.13 vs 35.74）；同一专利的条目必须分在流的同一侧 [V-prec] |
| DianShi-RxnDB（P） | 14.8M 条反应，提供 MCP 检索 | 非商业免费，无批量下载，论文 CC BY-NC-SA 4.0 [V-prec] | 可作检索源之一，用于检索路由的消融 | 收录 2025 年专利，会泄露 Test-2025 答案；评测时要么禁用，要么按时间截断 [V-prec] |
| ChemBOMAS 用的 HTE 网格 | Suzuki 5,030（Perera）、C–H arylation 3,678（Shields）、Buchwald 629 / 765 | 公开数据集；ChemBOMAS 仓库未复核 [D2][A4] | 跨 campaign warm start 案例，例如 Suzuki → Buchwald | 查表 best-found 已到数据集最大值，只能比样本效率 [D2] |
| ChemVD / ChemRANG（G） | HTE 底物 OOD 划分（带泄漏审计）；反应角色标注 + 负样本 | HF AI4Chem/ChemVD-Train-Eval；MIT / CC-BY [D1][D2] | 可行性负例来源；OOD 划分参照 | 没有论文，用途是从文件名推断的 |
| QCBench（JCIM 2025，J） | 350 道数值题 | HF apache-2.0；GitHub 没有 LICENSE [V-qc] | 只作与 ChemAgent 的次要对比 | 139 题来自 SciBench，其中 121 题是 SciBench 测试题；Biochemistry 24 题要排除；余量多来自过严的评分器 [V-qc] |
| SFE（NeurIPS 2025 D&B，T3） | 化学 285 题，范围内 180 题 | HF MIT，不 gated [V-sci] | 最多作案例 | GPT-4o 评分 |
| SGI-Bench（P） | 化学约 38 题（推断） | 代码 MIT；数据 HF gated auto（MIT）[V-sci] | 最多作 OOD | 干实验不精确时由 o4-mini 判，不是完全确定性的 [V-sci] |
| ResearchClawBench + ResearchHarness（P） | 40 个任务，化学范围内 1 个，另有 1 个 HF 社区任务（锂金属电池电解液添加剂筛选） | MIT [V-sci] | ResearchHarness 作 ReAct 基底和基线 | 不用作化学指标 |
| ChemToolBench（P） | 137 个工具的选择与参数填写 | HF RadiCat/ChemToolBench，Apache-2.0 [D2] | 工具使用切片；与 CheMatAgent 对比 | 测的是工具调用准确率，不是科研能力 |
| ChemClaw（G） | 26 个技能：xTB 几何优化、NMR / IR / Raman / MS / XRD 模拟、OPSIN、DECIMER、Uni-pKa 等 | MIT [D1] | L1 工具；"静态技能"消融 | 仓库已停更 |
| SCP（P） | MCP 工具 hub | 代码 InternScience/scp [D1] | 工具供应 | 部分工具属药物方向，排除 |
| InternAgent-1.5（P） | 三类记忆、deep research | 代码公开，许可未查 [D1] | 必跑基线，记忆开 / 关两版 | SPM 需要单独部署 `agent_kb` 服务，KB 数据没有打包 |
| Self-Harness / Harness-of-Harness（P） | 自改 harness | arXiv comment 里有代码链接 [D1] | 改造到化学任务流上作通用 RSI 基线 | 原本只在 coding 上测 |
| SH 开源 backbone | Intern-S1-mini 8B、Intern-S2-Preview 35B、Agents-A1（Apache-2.0）、SciReasoner-8B（Apache-2.0）、Chem-R-8B、Sage S2.1 Flash（MIT）、Intern-MemDec-4B | 开放权重 [D1] | 证明增益与模型无关；参数化记忆消融 | Intern-S2 没有技术报告 |
| MOOSE-Chem / MOOSE-Chem3 工具包 | 51 篇论文；模拟器 | GitHub [D2] | 不用作 headline | judge 评分 |
| SciEvalKit（P） | 统一评测封装 | GitHub [D2] | 与 SH 模型分数对齐 | 静态 QA |
| 不可用 | Sage-Taiyi（无代码）、RSIE（匿名）、Taiyi-Bench（可得性未知）、SpectrumBench（无许可）、端砚平台（只有服务） | — | 只引用 | — |

---

## 5. 缺口清单（按对 ChemHarness 的价值排序）

**G1. 先例检索"检索什么、何时检索"没有方法，而余量已被量化。**
- 证据：
  - oracle 模板限制比标准检索高 +37.8~46.5 pp；排除同模板先例反而低于无检索（Reaction precedents，P 2026）[B1][V-prec]。
  - RxnOptBench 上先例使 MC_single +13–18 pp，MC_all 中性或为负，而且没有任何 agent 或记忆基线（NeurIPS 2026 E&D，T3）[V-rxn]。
  - InternAgent 每次全量检索；CheMatAgent 只选工具 [D1]。
- ChemHarness 的做法：
  - 用一个 bandit 或策略，根据验证结果在"反应类 → 模板 → 反应中心环境"之间学习该用哪一级键；
  - 由不确定性触发检索，信号包括反应中心置信度低、未见过的骨架、校验失败、与最近先例的 Tanimoto 相似度低；
  - 报告恢复的 oracle 余量比例和成本 Pareto；
  - 在 RxnOptBench 和 DianShi 模板留出划分两处同时报告。
- 时间风险：最高，见 3.4 ①。

**G2. 没有用化学规则或物理校验器门控记忆写入与删除，也没人测门的精度。**
- 证据：
  - SH 的门是回归测试、7 维 LLM 评审、LLM 打分，或药物规则 [D1]；
  - keynote 承认验证是瓶颈 [D1]；
  - 化学领域唯一的门是同名 ICLR'27 投稿的 NL 与程序一致性，精度 63–75%（UR）[A1][E]。
- ChemHarness 的做法：
  - 验证器阶梯：RDKit 合法性与价态 → 原子 / 电荷守恒与 atom mapping → 立体一致性 → 先例存在性 → xTB / MLIP；
  - 逐级报告假准入率，并与 LLM 门、RSIE 式复用收益门对照；
  - 被反驳的条目要删除。

**G3. 跨任务记忆用文本做键，没有化学结构键。**
- 证据：
  - InternAgent SPM 用 bge 文本键，默认关闭 [D1]；
  - ChemAgent 用文本键，其失败根因正是"语义相似但关键条件不同"（ICLR 2025，T3）[B1]。
- ChemHarness 的做法：
  - 键用 InChIKey / 骨架、反应模板 / 反应中心、机理类、催化剂家族，再加条件标签；
  - 做近重复陷阱和随机化 SMILES 的鲁棒性测试。

**G4. 没有按化学定义的跨任务族流式协议。**
- 证据：
  - SH 所有回路都只在单任务或单 campaign 内学习 [D2]；
  - ScienceClaw-Eval（P 2026，非 SH）跨 23 个学科，但切分不考虑化学结构 [D1]；
  - RSIBench（UR）是通用的 [D1]。
- ChemHarness 的做法：
  - 用 RxnOptBench 的 `primary_transformation` 类别和 DianShi 的 withheld 模板定义 held-out 族；
  - 报告首轮准确率、学过 k 个任务后的准确率、留出族迁移、负迁移、每点成本；
  - 定位为协议贡献，不要称"首个流式 bench"[D1]。

**G5. 条件优化没有跨 campaign 迁移，静态 QA 与闭环也没连接。**
- 证据：ChemBOMAS、LGBO、TagBO、Taiyi 都在单个 campaign 内学习；SH 同一作者握有桥的两端 [A4][D2]。
- ChemHarness 的做法：
  - 把检索当作有价格的动作，用 RxnOptBench 行级记录 warm start HTE 网格；
  - 指标用达到 95% 最大值所需轮数和小预算 regret；
  - 作为催化案例，不作 headline。

**G6. 失败记忆太粗，只有结果标签，没有化学失败类型。**
- 证据：
  - InternAgent 只把结果标成三档 [D1]；
  - ChemRANG 的负样本只用于离线 [D1]。
- ChemHarness 的做法：建立类型化的化学失败分类（无效结构、区域 / 立体错误、角色错配、条件不合理、检索遗漏），用它驱动 Self-Harness 式的定向编辑。

**G7. 化学技能库都是静态的。**
- 证据：ChemClaw 的反应结果预测与条件优化槽位仍是 Planned [D1]。
- ChemHarness 的做法：用确定性步骤校验做验收，从 agent 自身轨迹归纳反应类技能，并与 ChemClaw 静态库对照。

**G8. SH 的评测依赖 judge，化学样本少。**
- 证据：SFE、ResearchClawBench、Taiyi-Bench、SpectrumBench 生成类、MOOSE 都靠 LLM 评审；ResearchClawBench 已被证明可以被 hack（UR）[D1][D2]。
- ChemHarness 的做法：headline 全部用规则打分的指标，judge 类只放附录。

**G9. 催化和机理只有案例，没有基准化切片。**
- 证据：Taiyi 的 BO、ARCHE 的 3 个案例、液流电池新闻 [D1]；文件中 SH 没有表面催化工作。
- ChemHarness 的做法：作为次要切片，可选 HTE 网格或 [A5] 的 OC20 系 pool 模式，指标用 success@budget。

**G10. 缺"允许工具、并逐步验证中间化学状态"的评测。**
- 证据：SH 的 bench 都不覆盖。ChemCoTBench-V2（P 2026，PKU / IDEA，非 SH）把工具增强推理列为 future work [D2]。
- ChemHarness 的做法：把步骤校验器同时用作记忆写入门和评测信号。

**G11（次要）. 没有化学参数化记忆的对照。** MemSFT 不是化学的 [D1]。用来回答审稿人"为什么不直接微调"。

**八周内针对 SH 的具体动作**
1. **主表。** RxnOptBench 跑 v0.2.6，开 reasoning 重跑无记忆基线，以表为单位构造流，禁止联网检索、隐藏题目 id。逆合成先例切片用 DianShi 的 3 个模板留出种子。
2. **SH 基线。**
   - InternAgent-1.5，记忆开 / 关两版；
   - Self-Harness，改造到化学流上；
   - ResearchHarness 基底；
   - ChemClaw 静态技能；
   - RSIE 门作消融；
   - backbone 至少包含 Intern-S2-Preview 35B 或 Intern-S1-mini。
3. **引用与区分。** 在 related work 中逐条区分 precedents 论文、RxnOptBench、ChemBOMAS / LGBO / TagBO、InternAgent SPM、Self-Harness、RSIE。差异点统一写成"化学键 + 校验门控 + 跨族迁移 + 成本"。
4. **防先发。** 每两周查一次 SH 的 GitHub 组织（InternScience、InternLM、Alpha-Innovator、OpenDataLab、AI4Chem、DianShiGroup、SII-gelingli）和 arXiv。如果 ① 方向被抢先，把主张收缩到 ②+③+④，把对方的方法当作基线。

---

## 6. 存疑

**SH 归属只凭作者重叠或推断**
- **RxnOptBench 的归属各轨道说法不一。**
  - [A4] 标为双重核实（✔✔）：SH + SJTU + 上海创智学院（SII），通讯作者 Jiang Wu / Yuqiang Li / Conghui He；
  - [B1] 写作 SJTU / 上海 AI Lab；
  - [D2] 说只凭作者重叠，没有打开逐作者的机构信息；
  - [V-rxn] 写作"上海 AI Lab / SII"。
  - 本文采用 [A4] 的核实版本，但仓库挂在 SII 账号下，"SH 论文"还是"SII 论文"在 related work 中应写为"SH / SII 关联"。
- **只凭作者重叠的条目：**
  - LGBO、TagBO（Qinying Gu、Yuqiang Li）；
  - ChemMAS（J. Lu、H. Wan，未核实）；
  - Intern-Atlas（Conghui He、Cheng Tan）；
  - SCHEMA（Jing Shao、Lijun Li）；
  - ExpVid（OpenGVLab）；
  - ScienceBoard、LabUtopia、CMPhysBench；
  - CheMatAgent（D. Zhou、Y. Li）；
  - AFE（站点页脚链接到 SH）[D1][D2]。
- **MOOSE-Star**：OpenReview 只列 Zonglin Yang、Lidong Bing，没有 SH [D1]。
- **ARCHE**：SH 作者见于 arXiv 页面，清华部分未核实；而 [D1] 内部一处写"arXiv 页面没有列机构"，另一处又写"依据 arXiv 页面上的 SH 作者"，前后矛盾 [D1]。
- **RSIE、RSIBench**：匿名投稿。所谓 SH 血统只是因为它们用 SH 的 bench，并用 Qwen3.x-35B 级模型 [D1]。
- **RSI-Anything**：作者含 SH / CUHK 名字，机构未核实 [C2]。
- **X-Master**：SJTU + SH，只有 CoRR 记录 [C4]。
- **Skill-as-Pseudocode**：只核实了 Yuhang Zang 一位 SH 作者 [D1]。
- **DianShi-RxnDB**：[V-prec] 认为与 precedents 出自同一组（引 arXiv 2609.06703），[C4] 没有给机构。

**数字与说法的冲突（已按带更正的版本处理）**
- **RxnOptBench 逐模型分数。**
  - [B2] 说 48.6 / 36.8 / 36.5 / 17.8 不在摘要里，标为未核实；[D2] 说分数没有提取；
  - [A3] 和 [V-rxn] 已对照 arXiv HTML Table 2 一手核实，本文采用后者。
  - [A2] 的"36.8–49.6%"可以这样解释：36.8 是 MC_all，49.6 是 Gemini-3.1-Pro 的 FIB Hit。
  - 这些数字对应历史快照 v0.2.4，现行 gold 已改 [V-rxn]。
  - 另有两条评审意见：合法条目率只有 49.8%；筛选表是有偏选择 [B2]。
  - HF 卡承认来源包含 2026 年首发的论文，与论文"仅 2025"的说法冲突 [V-rxn]。
- **Intern-S1 的 ChemBench 83.4。** [D2] 记为 ChemBench4K；[V-qa] 一手核实为 Mirza 等人的 ChemBench（2,788 题），本文采用 [V-qa]。
- **QCBench。**
  - [A1] 写 o3 49.7，[D2] 写 46.8。[V-qc] 澄清：49.7 是 QCBench-84 子集上的 xVerify 分数，46.8 是 350 题全集。
  - JCIM 的 DOI 已由 [V-qc] 找到。
  - [D2] 说"o3 随难度下降"，但其给出的 easy 58.6、medium 43.2、difficult 48.7 并不单调。
- **SFE 与 ScienceBoard 是否含化学。**
  - [D1] 说 SFE 是否含化学未确认；[D2] 和 [V-sci] 确认化学 285 题。
  - [D1] 说 ScienceBoard 含化学软件；[V-sci] 一手核查发现没有化学领域。
- **Reaction precedents。**
  - 检索方式：[C2] 转述为 DRFP，[B1] 和 [V-prec] 核实为 ECFP 产物相似度，采用后者。
  - 13→58% 来自微调的 RetroStepLM-RAG，不是冻结的通用 LLM（[B1] 更正）。[A3] 写"无需微调就提升所有 14 个通用模型"，指的是另一组结果。
  - 许可：论文写 CC BY 4.0，实际发布文件是 Apache-2.0 / `other`，训练语料未发布（[A3] 与 [V-prec] 不一致，采用 [V-prec]）。
- **ResearchClawBench 的 "best agent 21.5"。** 这是论文内的最佳成绩；榜单上 InnoClaw 2.0 以 34.89 才排第 2；frontier 均值 26.5 高于"最佳"，口径不明 [D1][C3]。
- **SGI-Bench。**
  - step-level accuracy 应为约 50%，不是 65 [D2]。
  - 化学题数是 [V-sci] 根据分数粒度反推的（约 38），不是官方数字。
  - 湿实验的最佳值有两种口径：36.63，以及序列相似度约 35.5 / 参数准确率约 40.6 [D2]。
- **SpectrumBench。**
  - "572 题"其实是每次运行约 572 次模型调用 [D2]。
  - 逆问题"平均 3.50%"是 23 个模型的平均，最高 40.00 [V-spec]。
  - 模型数有 18 和 23 两种说法 [V-spec]。
- **ICLR 2027 出结果的日期。** [A8b][E][C2] 写 2027-01 下旬；[C3] 更正为 2026-12-16，[IB] 同样写 12-16，本文采用 12-16。
- **AutoMD。** 同一个 VisNet 基线值 0.158，在 NovelSeek 处是 force-MAE，在 InternAgent-1.5 处是 energy MAE [D1]。
- **ChemClaw 的技能数。** [D1] note 11 仍写"约 30 个"，已更正为 26 + 17。

**本文自己的推断（未经任何来源确认）**
- RSI-Anything 的 Suzuki 96.15% 恰好等于 ChemBOMAS 报告的 Perera Suzuki 查表数据集最大值 96.15 [C1][D2]。如果两者用的是同一张表，它的结果其实已到 oracle 天花板，说服力有限。
- LGBO 的 Fe–Cr 电解液湿实验与 2026-11-23 的 SH Fe–Cr 液流电池新闻可能属于同一条工作线 [A4][D1]。
- 3.3 和 3.4 中所有"可能性"和"时间"都是根据发布节奏做的推断。

**未核实的事项**
- Sage S2.1 就是改名后的 Atria Dawn：推断 [D1]。
- Sage-SciPerception 的 QM9S 49.75 只出自新闻和 README，许可未声明 [D1]。
- MOOSE-Chem3 的 ">50% fewer trials" 只出现在 v1 [D1]。
- CrystalX 中 JACS、RxnCaption 中 CVPR、RxnID 中 ECCV，都只依据 README [D1]。
- 液流电池的数字是新闻自述，"CCS award" 未核实 [D1]。
- Intern-S2 的化学数字只有图片 [D1]。
- 以下项目在调研文件中都没有数字：ChemBOMAS 仓库内容、TagBO、CheMatAgent、ChemToolBench、Intern-Atlas [D1][D2][A4]。
- ChemMAS 的私有数据可能就是 USPTO-Condition 训练集，这是 [V-rxn] 的推断。
- 所有 OpenReview 评审原文都没有读到（403），只读到 RxnOptBench、ChemMAS 的评分和评审标题 [D2][V-rxn]。

**完整性**
- 调研时没有网页搜索。2026 年只发在 arXiv、没有 GitHub 仓库的 SH 化学论文可能遗漏，完整性置信度为中低 [D1][D2]。
- SH、上海创智学院（SII）、上海科学智能研究院（SAIS）是三家不同机构，容易混淆。ChemHAS 属于复旦 / SAIS，不是 SH [D1]。
