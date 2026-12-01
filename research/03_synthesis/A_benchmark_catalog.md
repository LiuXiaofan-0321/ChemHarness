# A. 化学 benchmark 目录：哪些能直接当 ChemHarness 的核心指标，缺口在哪里

写作日期 2026-11-25。目标：ICML 2027 主会（摘要 2027-01-14，全文 2027-01-22 AoE，见 [F]）。本文回答团队的第 1 个问题，只用调研文件，不做新检索。

> **2026-11-25 覆盖度审计后修订**：并入四份补遗（NeurIPS、ICML、ICLR、其他 A 类会议，见第 8 节），新增 125 个条目，目录由 447 条增至 572 条；补进的行在表中标「审计补充」。第 3 节 headline 层（第 1–4 名）和三套方案的 headline 都没变；打分表从第 5 名起有变化，插入了 LongCoT 化学域、MolQA、REL-C 三个 T3。第 4 节的 secondary 与案例臂、第 5 节缺口矩阵中有 17 格按审计结果改写，其中 3 格由 ✗ 改为 △（见各节「审计修订」标注）。

**依据与引用约定**
- 18 个 track 的 digest 与 rows 数据：A1 bench_chem_llm，A2 bench_agentic，A3 bench_synthesis，A4 bench_design_opt，A5 bench_catalysis_materials，A6 bench_spectra_lab，A8a new_2026_accepted，A8b new_frontier_preprints，B1 chem_failure_modes，B2 chem_oracles_tools，C1 rsi_self_improving，C2 memory_experience，C3 harness_engineering，C4 active_retrieval，D1 shlab_models_agents，D2 shlab_chem_benchmarks，E chem_agents_landscape，F icml_bar。A3 和 B2 没有 digest，直接读的完整报告。
- `03_synthesis/` 下另有 9 份逐个基准的一手核查（同日完成）。它们在 checker 之后又打开了论文、仓库、数据卡和评测脚本，可信度最高，下文简称 V-rxn（rxn_conditions）、V-step（step_verified_reasoning）、V-qa（chem_reasoning_qa）、V-mech（mechanism）、V-quant（quant_chem_calc）、V-comp（compchem_agents）、V-ret（retrieval_precedent）、V-sci（science_agentic）、V-spec（spectra）。track 之间冲突时，有 checker 更正的版本优先；V 文件与 track 冲突时，取 V 文件。
- 级别记号：T3 = NeurIPS / ICML / ICLR 主会或 NeurIPS D&B（2026 年改名 E&D）；A = 其他顶会；J = 期刊；W = workshop；P = 预印本；UR = 在审。每个数字后面都标出它的来源论文、会议、年份和级别。
- 成本数字都是 V 文件按其各自写明的假设单价估算的（例如 V-rxn 按 Sonnet 5.5 每百万 token $2/$10、Opus 5.5 $4/$20 估算）。它们只是量级，下单前要换成实际报价。
- 合并数据：`03_synthesis/A_benchmark_catalog.json`。每行保留原始字段，另加 `tracks`、`aliases`、`*_variants`（各 track 说法冲突时保留）、`section`、`display_zh`（本文表格用的中文单元格）和 `verification`（V 文件结论）。审计补充的行另有 `added_by_audit: true`、`audit_source`（出自哪份补遗）和 `audit_verified_on`（补遗核对过的官方页面）；被审计更正过 venue 的旧行保留 `venue_before_audit` / `tier_before_audit`。顶层 `audit_merge` 记录合并统计。
- 审计补遗：`03_synthesis/A_addendum_{neurips,icml,iclr,other_a}.md/.json`，下文简称 Au-N、Au-ICML、Au-ICLR、Au-O。它们核对的是会议官方录用列表和摘要（部分读了 arXiv 正文），深度不如 V 文件；与 V 文件冲突时仍取 V 文件。

**先说结论**
1. 同时满足"T3、免 judge、前沿模型仍有余量、可公开获取、能切出化学定义的留出族"这五条的化学 benchmark 只有两个：RxnOptBench（NeurIPS 2026 E&D，T3）和 MolecularIQ（ICLR 2026，T3）。两者都有前提。RxnOptBench 必须锁定 gold 版本，在开启思考的设置下重跑基线，并按表或 DOI 切流。MolecularIQ 只有在不给化学信息学工具的协议下才有意义，而且闭源前沿模型的分数要我们自己补测。[V-rxn][V-qa]
2. 能补到第三位的 T3 有两个方向。一是 MADE（ICML 2026，T3），属于材料闭环，原协议每个 episode 重置记忆，天然适合做跨 campaign 的迁移。二是 ChemCoTBench（NeurIPS 2025 D&B，T3）里的反应四类子任务（正向、逆合成、条件、机理选择）。URSA（NeurIPS 2026 E&D，T3）和 ChemCost（NeurIPS 2026 E&D，T3）可作次级指标。SciBench 化学子集（ICML 2024，T3）必须报告，因为它是 ChemAgent 和同名 ICLR 2027 投稿的共同主场；但它已接近饱和，不能当 headline。[V-comp][V-step][V-quant][A3][A2]
   - 审计补充：LongCoT 化学域（ICML 2026，T3）可作 MolecularIQ 的无工具补充，排第 5；MolQA（Llamole，ICLR 2025，T3）是"设计 + 逆合成"方向唯一像样的 T3，排第 7。两者都没经过 V 文件核查，不改变前四名 [Au-ICML][Au-ICLR]。
3. 最大的缺口不在数据，在协议。所有 track 都没有找到在化学任务上测量"随任务流学习"的 benchmark，不论 venue（A2 G1、A3、A6 G1、E G1、C1 G11、C2）。四份审计补遗扫完三大会和 7 个 A 类会议 2023–2026 年的全部录用列表后，结论相同 [Au-N][Au-ICML][Au-ICLR][Au-O]。机理推理、闭环条件优化和催化 agent 这三块都没有能直接给 LLM agent 当 headline 的 T3 基准。审计补到的 T3 只是数据源或方法论文自带的评测：RMechRP（NeurIPS 2023，自由基基元步，无 LLM 协议）、The Catechol Benchmark（NeurIPS 2025 D&B，单一反应体系的流动产率）、MARCEL（ICLR 2024，配体与催化剂性质回归）、MaterialsPilot 任务集（NeurIPS 2026，催化活性位结构构建）。前两个缺口可以靠在现有 T3 基准上定义任务流协议来填。第三个仍只能做成案例研究，但数据可以不再只依赖期刊集 OC20-Dense（J），而是加上 MARCEL 的查表 oracle，让案例有 T3 出身的数据。

---

## 1. 总览

### 1.1 这份目录覆盖了什么

- 输入共 1,058 行：16 个 rows 文件给出 889 行，从 A3、B2 两份完整报告的 catalog 中手工摘出 43 行，四份审计补遗给出 126 行（Au-N 39、Au-ICML 16、Au-ICLR 26、Au-O 45）。按别名规则合并后得到 **572 个条目**（审计前 447 个，审计补充 125 个；Au-O 的 OpenExp 与原有手工行重复，已并入原行），分为五类：
  - 化学条目 392 个（审计补充 89），分在下文 15 张分领域表中；
  - 含化学子集的跨学科科学 bench 100 个（审计补充 33），单列一表；
  - 通用流式、记忆、RSI 或 agent 协议 54 个，不含化学，只列名，作为协议参照；
  - 其他非化学领域（物理、地学）7 个；
  - 按范围规则排除的生物、药物、毒性、危险物质及感官类条目 19 个（审计补充 3），只列名。
- 另按 Au-O 第 (e) 节改了 6 个旧行的 venue 与级别：ZSEE、NMRGym、MatSciBench、ChemTable 由 P 改 A，SCIPRM70K 由未定改 A，LLMs as Lab Engineers 由 UR 改 A。下表已计入。
- 级别分布：

| 范围 | T3 | A | J | W | UR | P | 级别未定 | 合计 |
|---|---|---|---|---|---|---|---|---|
| 化学条目 | 130 | 69 | 41 | 20 | 25 | 76 | 31 | 392 |
| 　其中审计补充 | 60 | 29 | 0 | 0 | 0 | 0 | 0 | 89 |
| 跨学科（含化学子集） | 49 | 19 | 0 | 1 | 4 | 19 | 8 | 100 |
| 　其中审计补充 | 19 | 14 | 0 | 0 | 0 | 0 | 0 | 33 |
| 全部 572 条 | 218 | 98 | 43 | 22 | 36 | 112 | 43 | 572 |
| 　其中审计补充（含 2.19 的 3 条） | 81 | 44 | 0 | 0 | 0 | 0 | 0 | 125 |

- 化学 T3 条目按会议·年份分布（括号内为审计补充数）：

| 会议·年份 | 化学 T3 条目数 | 跨学科 T3 条目数 |
|---|---|---|
| ICLR 2026 | 24（+11） | 8（+4） |
| NeurIPS 2026 E&D | 20（+2） | 8（+2） |
| NeurIPS 2025 D&B | 15（+6） | 5（+2） |
| ICML 2026 | 10（+4） | 10（+3） |
| NeurIPS 2023 D&B | 9（+7） | 1（+1） |
| NeurIPS 2026 main | 8（+4） | 2（+1） |
| ICLR 2025 | 8（+4） | 4（+1） |
| NeurIPS 2025 main | 7（+2） | 0 |
| ICML 2024 | 7（+5） | 0 |
| NeurIPS 2024 D&B | 5（+2） | 6（+2） |
| ICLR 2024 | 5（+4） | 1（+1） |
| NeurIPS 2023 main | 3（+3） | 0 |
| NeurIPS 2024 main | 2（+2） | 1（+1） |
| ICML 2025 | 2（+2） | 3（+1） |
| ICML 2023 | 2（+1） | 0 |
| ICLR 2023 | 1（+1） | 0 |
| NeurIPS 2022 D&B | 1 | 0 |
| Retro*（2020，venue 凭记忆，未复核 [A2]） | 1 | 0 |
| 合计 | 130（+60） | 49（+19） |

- 分领域分布（化学 15 个领域 + 跨学科；最后一列为审计补充数）：

| 领域 | T3 | A | J | W | UR | P | 未定 | 合计 | 审计补充 |
|---|---|---|---|---|---|---|---|---|---|
| 化学知识与推理问答 | 6 | 2 | 3 | 1 | 2 | 6 | 3 | 23 | 2 |
| 分子理解、表示与性质 | 20 | 8 | 2 | 1 | 2 | 1 | 3 | 37 | 13 |
| 反应预测、逆合成与反应可行性 | 11 | 6 | 4 | 0 | 2 | 7 | 3 | 33 | 6 |
| 反应机理 | 2 | 0 | 2 | 2 | 2 | 3 | 0 | 11 | 1 |
| 反应条件、产率与闭环优化 | 4 | 1 | 4 | 1 | 2 | 4 | 5 | 21 | 2 |
| 分子设计与预算化优化 | 10 | 3 | 1 | 0 | 1 | 1 | 1 | 17 | 6 |
| 谱图与结构解析 | 14 | 5 | 0 | 2 | 1 | 2 | 6 | 30 | 5 |
| 文献、图表与多模态文档 | 3 | 13 | 2 | 1 | 2 | 6 | 3 | 30 | 5 |
| 化学检索、RAG 与语料 | 1 | 3 | 1 | 2 | 1 | 5 | 0 | 13 | 0 |
| 计算化学与模拟工作流 | 15 | 4 | 5 | 3 | 2 | 11 | 2 | 42 | 14 |
| 材料 | 24 | 12 | 8 | 3 | 2 | 7 | 3 | 59 | 24 |
| 催化与表面化学 | 8 | 2 | 8 | 3 | 2 | 13 | 0 | 36 | 6 |
| 实验协议与实验室自动化 | 7 | 4 | 1 | 0 | 3 | 3 | 1 | 19 | 3 |
| 化学工具使用与交互环境 | 2 | 5 | 0 | 0 | 1 | 6 | 1 | 15 | 1 |
| 化学假设生成与发现 | 3 | 1 | 0 | 1 | 0 | 1 | 0 | 6 | 1 |
| 含化学子集的跨学科科学 bench | 49 | 19 | 0 | 1 | 4 | 19 | 8 | 100 | 33 |

- 数量里最值得注意的四点：
  - 130 个化学 T3 条目中，多数不是 LLM/agent 的 headline 候选。有的是非 LLM 的表示或性质 benchmark，如 3DCS（ICLR 2026）、BOOM（NeurIPS 2025 D&B）、RamanBench（NeurIPS 2026 E&D）、ZeoBench（NeurIPS 2026 E&D）。有的是方法论文自带的评测，如 Reaction-Thinker（ICLR 2026）、ChemMAS（ICLR 2026）、IR-Agent（ICLR 2026）。有的已经饱和，如 Retro*-190、MolPuzzle（NeurIPS 2024 D&B）。也有数据未发布的，如 CatalystBench（ICLR 2026）。审计补充的 60 个化学 T3 里，41 个被补遗判为 avoid，多是给 GNN 或势函数用的数据集（QH9、QM1B、∇²DFT、PubChemQH、Graphium 等）。真正能承担 agent 论文 headline 的 T3 化学集只有第 3 节排出的 11 个左右（审计前 8 个）。
  - "反应条件、产率与闭环优化"领域有 4 个 T3：RxnOptBench；数据私有的 ChemMAS 评测集（ICLR 2026，T3；V-rxn 判为 sanity_only）；审计补充的 GAUCHE（NeurIPS 2023，是 BO 库，不是 benchmark）和 The Catechol Benchmark（NeurIPS 2025 D&B，单一反应体系的实测流动产率）。
  - "反应机理"领域有 2 个 T3：Beyond Accuracy（NeurIPS 2026 E&D），测的是合成动力学下的机理识别，不是有机电子转移机理；审计补充的 RMechRP（NeurIPS 2023 main），是自由基基元步预测，没有 LLM 协议。极性有机机理仍没有 T3。"化学检索"领域唯一的 T3 仍是语料 ChemPile（NeurIPS 2025，track 只是"可能"为 D&B，[C4]），并不是评测集。
  - "催化与表面化学"的 T3 由 4 个增至 8 个，新增的 MARCEL（ICLR 2024）、KinFormer 数据（ICLR 2025）、MaterialsPilot 任务集（NeurIPS 2026）和体相催化剂电荷密度集（NeurIPS 2023）都不是 LLM agent 基准，只能当催化案例的数据源或对照。

### 1.2 调研覆盖了什么、没覆盖什么

- **覆盖**
  - 三大会 2022–2026 的化学和材料 benchmark，以及 ICLR 2027 投稿的关键词样本：A8b 统计 1,437 篇投稿，其中同时含化学词和自进化、harness、经验或 skill 一类词的只有 8 篇。
  - ACL、EMNLP、COLM、AAAI、KDD 中被 track 引到的化学集；JCIM、Nature 系、npj 等期刊中被引到的化学集。
  - 2026-06 到 2026-11 的 arXiv 化学 agent 与 benchmark 预印本。
  - 上海 AI Lab 相关的 bench 与报告（D1、D2）。
  - 9 个基准家族的逐项一手核查（V 文件）。
  - 覆盖度审计（第 8 节）：逐篇筛查了 NeurIPS 2023–2026（主会 + D&B/E&D）、ICML 2023–2026、ICLR 2023–2026 的全部录用列表，以及 ACL、EMNLP、NAACL、AAAI、IJCAI、KDD、COLM 2024–2026 的主会列表，合计约 9.4 万个标题（23,090 + 14,466 + 13,178 + 42,817）。
- **没覆盖或覆盖薄**
  - 按范围规则排除生物、药物发现、蛋白和配体、毒性、危险物质。凡是子集里混有这类内容的（如 ChemBench 的 toxicity_and_safety、ChemCoTBench-V2 的 BioTarget、RxnOptBench 的 BIOCATALYSIS 表），下文都注明要剔除。
  - AAAI / IJCAI / KDD 2026 原先没有系统扫描 [A8a]，审计已补扫，但 IJCAI、KDD、COLM 只拿到标题，摘要只对候选抓取（见第 8 节）。Nature 系 2026 仍没有系统扫描；催化方向的期刊覆盖偏薄 [A5]。三大会与 ACL 系的 workshop 不在审计范围内。
  - 各 track 的 WebSearch 预算都已耗尽，只在 arXiv 上、没有仓库的 2026 年工作可能有遗漏 [A1][A2][D1][D2]。
  - OpenReview 的审稿意见大多返回 403 或人机验证，没有读到；ICLR 2027 只做了抽样 [A8a][C1][V 各文件]。
  - V 文件只核查了 9 个家族，没有覆盖催化、材料设计、分子设计和逆合成路线这几个家族。这几个家族的行仍以 track 的 checker 版本为准。
- **数量口径**：本节计数取决于别名合并和去生物过滤。各 track 自报的条目数与其表格行数普遍对不上（A1 称 94 行，实有 79 行；A5 称 108 行，实有 105 行），很可能是去生物过滤删掉了行。见第 7 节。

---

## 2. 分领域总表

- 排序：每张表先列 T3，然后依次是 A、J、W、UR、P，最后是级别未定的行；同一级别内按年份倒序。
- 精编行：174 行（全部 T3 与 A 行，以及决策相关的 J/P/UR 行）。这些行的单元格是按 digest、checker 和 V 文件重写的中文，并在"注意事项"末尾用〔核查结论〕标出 V 文件的判定。
- 未精编行：其余 196 行直接摘自各 track 的 rows 数据，多为英文原文，只做了截断和术语映射（任务形式、评分方式、余量、可得性译成中文）。它们都是低优先级条目，不影响第 3–6 节的判断。
- 审计补充行：122 行，名称后标「审计补充」，单元格按四份补遗的官方摘要核对结果写成中文，"注意事项"末尾用〔审计判定〕标出补遗给的相关性（core_candidate / secondary / case_study / avoid）。另有 3 条（ActiveSciBench-Chem、Olfactory Perception、FoodPuzzle）按范围规则只在 2.19 列名。审计更正过 venue 的 6 个旧行在"会议·年份·级别"一栏注明「审计更正」，并按新级别挪到表内对应位置。
- 每行出自哪些 track，见 JSON 的 `tracks` 字段。

### 2.1 化学知识与推理问答（23 行：T3 6，A 2，J 3，W 1，UR 2，P 6，未定 3；含审计补充 2）

| 名称 | 会议·年份·级别 | 机构 | 任务形式 | 规模 | 评分方式 | 当前最好成绩 | 人类或上限 | 余量 | 协议是否允许工具 | 能否组成任务流 | 可得性 | 注意事项 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ChemEval | ICLR 2026 poster · 2026 · T3 | — | 多层级化学任务（文本 + 多模态） | 4 层 62 个任务（arXiv v1 为 42 个，ICLR 版未核实） | 混合 | 通用 LLM 擅长文献类、弱于专家任务，化学 LLM 相反（无数字） | — | 中 | 未知 | 未知：4 tiers / 62 tasks, static QA | 未知 | 选择题式化学 QA 易受污染；本调研只见于来源列表 |
| LongCoT (chemistry domain) 「审计补充」 | ICML 2026 poster · 2026 · T3 | University of Oxford-led team… | 长链多步化学推理（子题按依赖图串联） | 500 题（10 模板 × 50 实例）；剔除 2 个蛋白模板后 400 题 | 规则精确匹配 | Gemini 3 Pro 14.0%、GPT-5.2 10.2% | — | 大 | 不允许 | 能：同模板 50 实例，可测模板级技能复用 | 开放 | 设计前提是不调用工具，允许 RDKit 后多数子题可程序求解，须分设置报告〔审计判定：secondary〕 |
| ChemOrch | NeurIPS 2025 main poster · 2025 · T3 | — | 合成化学指令-响应构造框架，也能生成评测任务 | 规模未述 | — | 用其数据微调可提升化学能力 | — | 未知 | 允许 | 能：工具支撑的任务生成器可喂训练流 | 未知 | 是任务生成器，不是固定测试集 |
| ether0 problem set / ether0-benchmark | NeurIPS 2025 poster · 2025 · T3 | FutureHouse | 可验证化学题（RL 训练集 + 325 题测试） | 375 类任务 / 640,730 题；325 题测试集 CC-BY-4.0 | 可执行奖励函数 | ether0 24B 自评优于前沿模型（摘要） | 摘要称胜过人类专家 | 未知 | 不允许 | 未知 | 奖励包 Apache-2.0；3 个远程 oracle 无公开服务端 | 主要是训练集；化学 reward hacking 有记录（过氧化物、肼） |
| SciBench (chemistry subsets) | ICML 2024 · 2024 · T3 | UCLA | 教材物化/量化数值计算题 | 229 题（atkins 107 / chemmc 39 / quan 34 / matter 49）；HF 现版 223 题；dev 43 | 5% 相对容差，确定性 | ChemHarness 投稿（UR）DeepSeek-V4.1-Flash 80.1（直答 73.7）；ChemToolAgent CTA (Claude-3.5) 65.9（223 版）；ChemAgent 57.16（GPT-4-1106） | — | 小 | 允许 Python（官方 eval_tool） | 不能：章节集中，61/105 道 atkins 共享习题号主干 | GitHub MIT；题目源自版权教材 | 229/223 两版；ChemAgent 用 1% 容差且混抄基线；单位字段含 10 的幂（35 题）；QCBench 有 121 题与其测试集重叠〔核查结论：secondary（必须报的正面对比表）〕 |
| ChemLLMBench | NeurIPS 2023 D&B · 2023 · T3 | Notre Dame 等 | 8 个化学任务（命名、性质、产率、反应、试剂、逆合成、文本↔分子） | 基于 MoleculeNet/USPTO/ChEBI-20 的小子集 | 混合 | GPT-4 反应预测 Top-1：骨架相似示例 0.230 vs 随机示例 0.012；Chemformer 0.938 | — | 中 | 不允许 | 部分 | 开放 | 模型陈旧；底层数据有污染与有效性问题 |
| ChemReason-Bench | ACL 2026 main · 2026 · A | — | 实验流程推理：步骤排序/验证、条件验证、schema 补全等 6 种格式 | 500 反应 → 7,306 题；附与测试不相交的训练实例化 | schema 规则自动评分 | 未提取最高分；SFT 帮小模型 | 人工验证 | 中（未核实） | — | 可能：按 500 个反应分组 | 训练划分已发布 | A 级，需与 T3 配对 |
| STEPS 「审计补充」 | Findings of EMNLP 2025 · 2025 · A | — | 化学结构与反应的组合式问题 | 题量未述 | — | SOTA 化学 LLM 在组合任务上显著下降 | — | 未知 | 不允许 | — | 开放 | 测组合泛化，可检验子结构级记忆键〔审计判定：secondary〕 |
| ChemBench (Mirza et al.) | Nature Chemistry 17 · 2025 · J | lamalab / Jablonka 组 | 化学知识与推理，91% 选择题 | 2,788 题（HF 现版 2,785）；排除毒性安全与偏好题后约 1,110 | 正则抽取，失败回退 LLM 解析 | Intern-S1 83.4、Grok-4 83.3、o3 81.6（Intern-S1 报告）；SciEvalKit 下 63.9–73.1 | ChemBench-Mini 19 位专家；o1-preview 约为最佳专家 2 倍 | 已饱和（随 harness 差约 10 分） | 可测（排行榜有 ReAct 条目） | 不能：多为教材式单点知识 | 开放，MIT | toxicity_and_safety 675 题与 chemical_preference 1,000 题须排除〔核查结论：sanity_only（不退化检查）〕 |
| QCBench | JCIM 65(22) · 2025 · J | 上海 AI Lab 相关 | 定量化学数值题，7 个子领域 | 350 题；去 SciBench 来源与 Biochemistry 后 187 题 | 四舍五入后完全相等（过严）；备选 xVerify-0.5B judge | o3 46.8（Appr.）/ 45.7（xVerify）（350 题） | 无 | 名义中等；宽松容差下 o3 >80% | 未测 | 不能：去重后家族太小 | HF Apache-2.0；GitHub 无 LICENSE | 139 题来自 SciBench（121 题在其测试集）；评分器对小量级科学计数法判错〔核查结论：sanity_only〕 |
| USNCO multimodal olympiad | Communications Chemistry · J | — | 选择题 | 20+ 年 US National Chemistry Olympiad 题，评测 40 个 MLLM（含 GPT-5… | 规则精确匹配 | not extracted | — | 中 | 未知 | 不能 | 未知 | 旧考题有污染风险；图像依赖 |
| CHEMSETS | NeurIPS 2025 workshops (AI4Science, AI4Mat, F… · 2025 · W | — | 其他 | lm-evaluation-harness 套件：已有任务 + 新的可符号验证任务 | 混合 | 开源通用推理模型胜过化学专用 LLM | — | 未知 | 未知 | 未知 | 开放 | 仅 workshop；指出化学 LLM 评测不一致（标签、提示依赖） |
| ChemArena | ICLR 2027 Conference Submission (under review) · 2027 · UR | — | — | 1,033 instances; 5 task families; 16 MLLMs evaluated | — | 16 MLLMs; similar accuracy hides different reasoning behaviour | — | 未知 | 未知 | 可能：5 task families | 未知 | Under review; requirement-aware scoring (evidence use, constraints, c… |
| Identity-blinded reasoning diagnostic | ICLR 2027 submission (under review); arXiv 26… · 2027 · UR | — | 其他 | 6 tasks (odor, property, retrosynthesis, yield) | — | models rely on source-target property consistency | — | 未知 | 不允许 | 未知 | 未知 | Target defined by a source molecule plus an edit, so identity cues ar… |
| ChemArgus | arXiv preprint 2610.20012 (Oct 2026) · 2026 · P | — | 开放问答 | 竞赛/教材/论文的竞赛级题；子问题部分分；图像与文本描述成对；诊断归因（整合/传播/局部推理） | — | GPT-5.6-Sol 23.2% on unassisted whole-problem solving | — | 大 | 未知 | 不能 | 未知 | Competition chemistry; step-level partial credit; paired image vs tex… |
| ChemInsight | arXiv preprint 2611.11794 (Nov 2026) · 2026 · P | — | 开放问答 | 203 Qs in 50 bundles; scope × depth 二维评分 | — | 10 LLMs: scope <30%, depth <11% | — | 大 | 未知 | 不能 | 未知 | 新集，评分可能需要 judge |
| ChemO (IChO 2025) | preprint (ChemLabs paper) · 2025 · P | — | 开放问答 | — | — | ChemLabs + Gemini-2.5-Pro + Structured Visual Enhancement 93.6/100 (checker-ver… | Estimated gold threshold (bel… | 已饱和 | 未知 | 不能 | 开放 | Gold threshold estimated from a 2021 baseline; authors decline direct… |
| SUPERChem | arXiv 2512.01274 · 2025 · P | 北京大学化学学院等 | 多模态竞赛级化学选择题 | 公开 500 题（论文表在 633 题 All 集上测；133 题 holdout 不公开） | accuracy 确定；RPF 依赖 judge | 论文 GPT-5(High) 38.5；第三方 Mercor APEX：GPT-6 Astra xHigh 80.3、Opus 5.5 Max 79.6（设置不同） | 40.3%（174 名北大大二本科生） | 中，快速收窄 | 有 agent 对照：MiroThinker-H1 51.3 | 不能：500 题，能力标签在检查点层级 | HF MIT | 协议与 GT 仍在修订；对抗过滤压低了 2025 三款模型分数〔核查结论：secondary〕 |
| ChemBench4K (ChemLLM) | arXiv 2402.06852 · 2024 · P | 上海 AI Lab（ChemLLM） | 9 任务 4 选 1 | 4,009 测试 + 45 dev | 首个大写字母，确定性但脆弱 | ChemRAG-Bench 800 题子集：GPT-4o 59.5→67.25（RAG） | — | 有余量但缺乏效度 | — | 不能：干扰项来自其他题答案，跨题泄漏 | HF MIT | 与 Jablonka ChemBench 同名常被混淆；检索可直接查到答案〔核查结论：avoid〕 |
| ChemData (ChemLLM instruction set) | arXiv 2402.06852 · 2024 · P | Shanghai AI Lab (AI4Chem) | 其他 | — | — | — | — | 未知 | 不允许 | 未知 | 未知 | Instruction-tuning data, not an evaluation set |
| Chemical equation balancing (Dynamic Cheatsheet task) | — · 级别未定 | — | — | — | — | Dynamic Cheatsheet: equation balancing improved (number not given) | — | 未知 | 未知 | 未知 | 未知 | Source venue unverified; no numbers in report |
| ChemPro | — · 级别未定 | — | — | — | — | — | — | 未知 | 未知 | 未知 | 未知 | 仅出现在来源列表，报告无描述 |
| LLM4Chem (SciEvalKit component) | — · 级别未定 | — | — | — | — | — | — | 未知 | 未知 | 未知 | 未知 | 仅列名 |

### 2.2 分子理解、表示与性质（37 行：T3 20，A 8，J 2，W 1，UR 2，P 1，未定 3；含审计补充 13）

| 名称 | 会议·年份·级别 | 机构 | 任务形式 | 规模 | 评分方式 | 当前最好成绩 | 人类或上限 | 余量 | 协议是否允许工具 | 能否组成任务流 | 可得性 | 注意事项 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3DCS | ICLR 2026 Poster · 2026 · T3 | — | 分子表示的构象敏感性 | >1M 分子 / ~10M 构象 | — | 表示对几何敏感，但手性与能量对齐差 | — | 未知 | 不允许 | 不能 | 未知 | 表示学习 bench，非 LLM/agent |
| B-XAIC | NeurIPS 2026 E&D track Poster · 2026 · T3 | — | 分子 GNN 可解释性评测 | 未述 | — | — | — | 未知 | 不允许 | 不能 | 未知 | 非 agent；与本项目无重叠 |
| MolecularIQ | ICLR 2026 poster · 2026 · T3 | JKU Linz（ml-jku，按仓库推断） | 分子图符号推理：计数、索引、约束生成 | 5,111 题 / 849 个留出簇分子；1.3M 训练池 + MolecularIQD 生成器 | RDKit 符号验证器，3 次采样均值 | GPT-OSS-120B(High) 47.5±0.6（仅 38 个开源权重模型） | 无 | 开源模型大；闭源前沿未测 | 原协议无工具；计数/索引用 RDKit 可平凡求解 | 能：生成器从 trainPool 出流，按分子分组，留出特征类别或 Bertz 1000+ | 开放；代码 MIT，数据卡无 license 字段 | 工具平凡化：有工具时只报约束生成；排行榜用不公开后继版本，只收开源/免费 API；先跑约 500 题试测〔核查结论：secondary→可升 headline（试测 <70% 时）〕 |
| MolLangBench | ICLR 2026 poster · 2026 · T3 | Clemson | 分子语言↔结构：识别、编辑、生成（SMILES/图像/图） | 识别 18×200；编辑 200+200；生成 200+200 | 规则匹配 | GPT-5 识别 86.2%（目录另记 0.923）/ 编辑 85.5% / 生成 43.0%（2025 模型） | — | 识别/编辑接近饱和；生成仍大 | 不允许；识别可被 RDKit 算出 | 可能：按结构类切分，未核实 | 开放；许可未核实 | 只宜报编辑+生成；识别分 86.2 与 0.923 口径冲突 |
| SC^3 (multi-solvent solubility) | NeurIPS 2026 E&D track Poster · 2026 · T3 | — | 多溶剂溶解度预测 | BigSolDB v2.1，206 种溶剂 | — | 31 个模型中最佳仍约为偶然噪声下限的 5 倍 | — | 大 | 不允许 | 不能 | 未知 | 性质预测，非 agent |
| REL (REL-C chemistry) 「审计补充」 | ICML 2026 poster · 2026 · T3 | Harvard University; Broad Ins… | 结构关系推理：异构体集合判定、MCS、缺失异构体补全 | C1 1,000 / C2 1,016 / C3 约 1,000 题；可生成，关系复杂度可控 | 规则精确匹配 | 三家前沿模型平均 C1 65.7%、C2 38.1%、C3 26.0% | — | 大 | 不允许 | 能：复杂度可控、可无限采样，天然课程 | 未知 | 发布情况未说明；C1 / C2 可被 RDKit 求解，须分纯推理与工具两种设置〔审计判定：secondary〕 |
| BOOM | NeurIPS 2025 Datasets & Benchmarks (poster) · 2025 · T3 | — | 分子性质 OOD 预测 | 150+ 模型-任务组合 | 数值容差 | 最佳模型 OOD 误差约为 ID 的 3 倍；化学基础模型不外推 | — | 大 | 不允许 | 未知 | 开放 | T3 上性质预测只剩 OOD 与 activity cliff 两块空间 |
| CheMixHub | NeurIPS 2025 Datasets & Benchmarks (poster) · 2025 · T3 | — | 混合物性质预测 | 11 任务 / 约 50 万数据点 | — | GNN 基线 | — | 未知 | 不允许 | 未知 | 开放 | 无 LLM 结果 |
| FGBench | NeurIPS 2025 D&B · 2025 · T3 | — | 官能团层面的性质推理 | 625,936 QA 池；7,146 题测试 | ACC（布尔题随机 0.5） | o3-mini 0.687 / 0.693 / 0.703 | — | 中 | 不允许 | 可能：官能团族 | 开放 | MoleculeNet 来源，有数值泄漏风险 |
| KnowMol-100K | NeurIPS 2025 · 2025 · T3 | — | 多层级分子注释（理解/生成） | 100K 注释 | 混合 | KnowMol 自家模型最优 | — | 未知 | 未知 | 能：有划分 | 开放 | 微调资源 |
| MolVision | NeurIPS 2025 Datasets & Benchmarks (poster) · 2025 · T3 | — | VLM 从图像 + 文本做性质预测 | 9 个数据集 | 混合 | LoRA 微调 VLM；仅图像不足 | — | 未知 | 不允许 | 未知 | 开放 | 拥挤，非推理中心 |
| RoFt-Mol 「审计补充」 | NeurIPS 2025 D&B Spotlight · 2025 · T3 | Georgia Tech; CUHK; SES AI | 分子图基础模型的稳健微调 | 8 种微调方法 | 混合 | — | — | 未知 | 不允许 | 不能 | 未知 | GNN 微调研究〔审计判定：avoid〕 |
| ModuLM 「审计补充」 | NeurIPS 2025 D&B poster · 2025 · T3 | USTC; Monash University; Huna… | LLM 分子关系学习框架 | 5 万种模型配置 | 混合 | — | — | 未知 | 不允许 | 不能 | 未知 | 模型拼装框架〔审计判定：avoid〕 |
| Omni-Mol instruction data 「审计补充」 | NeurIPS 2025 main poster · 2025 · T3 | National University of Singap… | 小分子指令数据 | 16 个任务、140 万样本 | 混合 | — | — | 未知 | 不允许 | 不能 | 未知 | 训练数据，不是评测〔审计判定：avoid〕 |
| MotifHallu (HIGHT) 「审计补充」 | ICML 2025 poster · 2025 · T3 | CUHK; Tencent AI Lab; Tsinghu… | 官能团存在性是非题 | 23,924 题（ChEBI-20 分子） | 规则精确匹配 | HIGHT 幻觉降约 40%（宏 F1） | — | 未知 | 不允许 | 不能 | 未知 | 带 RDKit 即饱和；只作无工具时的幻觉探针〔审计判定：secondary〕 |
| Graphium ToyMix / LargeMix / UltraLarge 「审计补充」 | ICLR 2024 poster · 2024 · T3 | Valence Labs; Mila; McGill; G… | 大规模分子多任务数据 | 约 1 亿分子、3,000+ 任务、130 亿+ 标签 | 混合 | 仅 baseline | — | 未知 | 不允许 | 不能 | 开放 | 预训练 / 多任务数据〔审计判定：avoid〕 |
| 3D-MoIT (3D-MoLM) 「审计补充」 | ICLR 2024 poster · 2024 · T3 | NUS; USTC; Huawei | 3D 分子指令数据 | 规模未述 | 混合 | 3D-MoLM 超过基线 | — | 未知 | 不允许 | 不能 | 开放 | 训练数据〔审计判定：avoid〕 |
| Geom3D 「审计补充」 | NeurIPS 2023 D&B poster · 2023 · T3 | UC Berkeley & Caltech; USTC; … | 几何表示学习对比 | 46 个数据集 | 数值容差 | — | — | 未知 | 不允许 | 不能 | 开放 | 非 LLM 表示学习基准〔审计判定：avoid〕 |
| MOLGRAPHEVAL 「审计补充」 | NeurIPS 2023 D&B poster · 2023 · T3 | Stanford/Genentech; UCL; Mila… | 分子图自监督嵌入探针 | 三组 probing 任务 | 规则精确匹配 | — | — | 未知 | 不允许 | 不能 | 未知 | 非 LLM〔审计判定：avoid〕 |
| Neural scaling laws in molecular representation learning 「审计补充」 | NeurIPS 2023 D&B poster · 2023 · T3 | CAS Institute of Automation; … | 数据剪枝 scaling 研究 | 4 个维度、7 种剪枝方法 | — | — | — | 未知 | 不允许 | 不能 | 未知 | 经验研究，不是任务集〔审计判定：avoid〕 |
| MolRepBench 「审计补充」 | EMNLP 2026 · 2026 · A | — | 9 种分子表示 × 8 个任务 | 评 16 个 LLM | 混合 | CML 整体最好；IUPAC 在语义任务最好 | — | 未知 | 不允许 | — | 未知 | 部分生成任务用 LLM judge；支撑表示路由技能的消融〔审计判定：secondary〕 |
| MolErr2Fix | EMNLP 2025 · 2025 · A | — | 分子描述错误的检测/定位/解释/修订 | 1,193 条标注错误 | 混合 | 各模型差距明显（无单一数字） | — | 中 | 未知 | 不能 | 未知 | — |
| LaChEBI-20 「审计补充」 | Findings of NAACL 2025 · 2025 · A | — | ChEBI-20 改写版 | — | 混合 | — | — | 未知 | 未知 | 不能 | 未知 | 训练数据〔审计判定：avoid〕 |
| AMORE (Lost in Translation) | Findings of EMNLP 2024; J. Cheminform. 2025 · 2024 · A | — | 化学语言模型对 SMILES 增广的鲁棒性 | 未述 | — | 模型对增广 SMILES 不鲁棒 | — | 未知 | 不允许 | 不能：robustness probe, not a task suite | 未知 | 鲁棒性探针，非任务集 |
| MoleculeQA | EMNLP 2024 Findings · 2024 · A | — | 分子事实 4 选 1 | 62K QA / 23K 分子 | 规则精确匹配 | EDT-Former SOTA | — | 已饱和 | 不允许 | 能：有划分 | 开放 | 25% 随机；PubChem 泄漏；已饱和 |
| SMolInstruct | COLM 2024 (LlaSMol paper, verified) · 2024 · A | — | 分子中心指令任务（命名转换、正向合成、逆合成等） | 3M+ 指令；ChemToolAgent 每任务取 50 条 | 规则精确匹配 | ChemToolAgent (GPT-4o) NC-S2I 0→70、FS 12→78、RS 0→42；Intern-S1-Pro 74.8（D1 转述） | — | 中 | 不允许 | 未知：several molecule-centric task fam… | 开放 | 工具类任务；>99% agent 错误是工具调用错误 |
| 3D-FuM 「审计补充」 | IJCAI 2024 · 2024 · A | — | 3D 分子表示基准 | 18 个算法、19 个指标 | 混合 | — | — | 未知 | 不允许 | 不能 | 未知 | GNN 基准〔审计判定：avoid〕 |
| ChEBI-20 | EMNLP 2022 · 2022 · A | — | 分子↔文本翻译 | ChEBI/PubChem 分子-文本对 | 混合 | MolReGPT 与微调模型相当 | — | 小 | 不允许 | 能：train/val/test | 开放 | 老基准，余量小 |
| ChemIQ | JCIM 66(1) · 2025 · J | Oxford (oxpig) | SMILES 推理与 NMR 结构题 | 816 题 | 精确匹配 | o3-mini-high 最短路径：canonical 88.9 vs randomized 55.6；2D NMR Gemini 2.5 Pro 10/50 | — | 中 | — | 不能 | BSD-3 | 表示脆弱性的直接证据 |
| MoleculeNet | Chem. Sci. 2018 (from memory, not re-checked) · 2018 · J | — | 数值题 | 8 datasets | — | Few-shot GPT-4o and others with InChI/IUPAC input 'rival or surpass many' conve… | — | 未知 | 不允许 | 未知 | 开放 | Venue unverified; used by the string-representation study, LLM4SD and… |
| L+M-24 | ACL 2024 Language+Molecules workshop · 2024 · W | — | 结构/文本生成 | 分子↔语言共享任务（功能导向） | 混合 | — | — | 未知 | 未知 | 能：有划分 | 开放 | — |
| MolStruct | ICLR 2027 submission (under review; OpenRevie… · 2027 · UR | — | — | 多尺度分子结构理解/推理/预测 benchmark（摘要未读） | — | — | — | 未知 | 未知 | 未知 | 未知 | 仅标题与状态 |
| MolP2SBench | ICLR 2027 submission · 2026 · UR | — | 其他 | 性质→结构选择，含打乱与反事实性质；PGR 指标 | 规则精确匹配 | 6 LLMs; responsiveness is not accuracy | — | 中 | 不允许 | 不能 | 未知 | Property -> masked-scaffold structure choice with counterfactual prop… |
| ChemQA (multimodal) | arXiv preprint (hackathon dataset, 2411.15221) · 2024 · P | — | 选择题 | 85.1K rows (train 66.2K / valid 9.49K / test 9.48K)：计数、MW、S… | 规则精确匹配 | — | — | 未知 | 未知 | 能：有 train/valid/test | 开放 | 多个子集工具平凡化 |
| Mol-Instructions | — · 级别未定 | — | 开放问答 | 600 open-ended items in ChemRAG-Bench | — | Intern-S1-Pro 48.8 vs 34.6 (comparator as given in report, Feb-Mar 2026); Inter… | — | 大 | 不允许 | 未知 | 未知 | Dominated by Intern-S1-Pro among models |
| MoleculeSTM editing tasks | — · 级别未定 | — | 结构/文本生成 | 14 tasks | — | SkillMol 92.5% loose / 80.0% strict single-property | — | 小 | 允许 | 未知 | 未知 | referenced via SkillMol |
| OGB molecular property prediction (DeepEvolve task) | — · 级别未定 | — | — | — | — | DeepEvolve (arXiv Oct 2025, rejected ICLR 2026): sustained gains (number not gi… | — | 未知 | 未知 | 未知 | 未知 | The report does not state explicitly that the 0.791 -> 0.797 study is… |

### 2.3 反应预测、逆合成与反应可行性（33 行：T3 11，A 6，J 4，UR 2，P 7，未定 3；含审计补充 6）

| 名称 | 会议·年份·级别 | 机构 | 任务形式 | 规模 | 评分方式 | 当前最好成绩 | 人类或上限 | 余量 | 协议是否允许工具 | 能否组成任务流 | 可得性 | 注意事项 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| CompleteRXN | NeurIPS 2026 E&D poster · 2026 · T3 | — | 反应补全（副产物、共反应物、化学计量） | USPTO 对齐机理反应，含极端 OOD 划分 | 等价准确率 | CRB 99.20%（随机）/ 91.12%（极端 OOD） | — | 小（但未整理 USPTO 上显著下降） | 不允许 | 不能 | 已发布 | 说明原子配平 oracle 并未真正解决 |
| CREED + ChemCensor metric | ICML 2026 regular · 2026 · T3 | Insilico | 单步逆合成按先例合理性评分 | CREED 22,712,526 反应；评测集 URSA-expert / USPTO-50K-test | ChemCensor 0–5，确定性 | Av. PT-Top-10 CC：Grok-4.1 0.49（URSA-expert）；C3LM 0.43 / 0.68 | — | 大 | 不允许（15 个模板各 1 次） | 不能 | 引擎可下载，许可禁止作 reward / RL / 数据生成 / 复现相似方法 | 只能作评测指标；我们的先例 critic 必须 clean-room 自建 |
| Leak-CURBER | NeurIPS 2026 E&D · 2026 · T3 | — | 相似度受控的防泄漏划分（反应任务，领域未述） | — | — | SOTA 模型在防泄漏划分下降向随机 | — | — | — | — | — | 报告中只有一句描述，无数字；说明'防泄漏划分'不能作为本项目贡献 |
| Reaction-Thinker reaction-prediction evaluation | ICLR 2026 Poster · 2026 · T3 | — | 检索相似反应的反应预测（方法论文自带评测） | 未述 | 混合 | 消融：RAG +7.5%，GRPO +13.9% | — | 未知 | 不允许 | 未知 | 未知 | 审稿人：比 Chemformer 贵而增益有限 |
| URSA | NeurIPS 2026 E&D poster · 2026 · T3 | — | 逆合成效用评估：Solv-0/1/2 分层 + 新靶标 | URSA-expert-2026 新靶标 + 1,000 条专家合理性标注（500/500） | RDKit / 模板 / ChemCensor 分层，确定性 | 合理性：ChemCensor 0.96 vs Gemini 3.1 Pro 0.83 acc / 0.67 MCC；RetroChimera-MCTS Solv-0 99% → Solv-2 28% | 专家标注 | 大 | 需要（规划器） | 未知 | benchmark 已发布；ChemCensor 引擎仅限评测 | 成本 Pareto 前沿全是专用规划器（$0.04–1.43 / 100 靶标 vs LLM $27.60–166.22） |
| RetroTrim targets + expert-review protocol 「审计补充」 | NeurIPS 2026 main poster · 2026 · T3 | Molecule.one; TU Berlin | 逆合成路线质量，化学家评审 | 32 个新类药靶标 + 中间体幻觉标注集 | 人工 | — | — | 未知 | 允许 | 不能 | 开放 | 专家评审昂贵；靶标为类药分子；考虑幻觉的路线评价〔审计判定：secondary〕 |
| ChemCoTBench | NeurIPS 2025 D&B poster · 2025 · T3 | PKU-SZ / IDEA / 鹏城 / Yale | 模块化化学操作：分子理解、编辑、优化、反应 | 正文 1,495 题 / 22 子任务（附录合计 1,685）；反应约 665 题 | RDKit 确定性：MAE、Top-1、指纹相似度 | Fwd-major 0.73（Claude-3.7-think）；Retro 0.20；Condition 0.23（DeepSeek-R1）；MechSel 0.62（2025 模型） | 无 | 反应四类大；理解/编辑/理化优化有工具时饱和 | 原协议不允许 | 部分：反应部分按 100 个反应类留出，但每类样本很少 | HF gated 自动批准；许可三处矛盾（MIT / CC BY / CC BY-NC-SA） | 编辑判分只看 SMARTS 计数 ±1 可刷；InternAgent-1.5 的 0.86 改过 26 条真值；榜单停在 2025-06〔核查结论：secondary（只取反应四类）〕 |
| Retro-fallback (SSP metric) | ICLR 2024 · 2024 · T3 | — | 不确定性下的多步规划指标 SSP | 指标 | 可执行/oracle 校验 | SSP 优于 MCTS 与 Retro* | — | 未知 | 允许 | 不能 | 开放 | 最诚实的多步指标之一，几乎无人采用 |
| Retrieval-Retro year-split inorganic retrosynthesis 「审计补充」 | NeurIPS 2024 main poster · 2024 · T3 | KAIST; Korea Research Institu… | 无机前驱体集合预测（检索增强） | 年份划分（规模未述） | 规则精确匹配 | RECIPE（NeurIPS 2026）Combo@1 71.93、Combo@20 93.50 | — | 中 | 不允许 | 部分：有时间划分 | 开放 | 方法已作 methods 行入库，年份协议此前未入；非 LLM 原生，需自建 agent 协议；最接近催化剂合成规划〔审计判定：secondary〕 |
| RetroBench (FusionRetro) | ICML 2023 (FusionRetro, PMLR) · 2023 · T3 | — | 多步逆合成起始原料集精确匹配 | 46,458 / 5,803 / 5,838 靶标，深度 2–13 | 规则精确匹配 | ReTriP（P）Top-1 45.5（16× TTA）；通用 LLM 单次 ≤1.9 | — | 大 | 不允许 | 不能 | 开放 | 起始原料定义特殊，冻结 API 模型在地板区 |
| Retro*-190 (USPTO-190) | Retro*（2020，venue 凭记忆）· 2020 · T3 | — | 多步逆合成规划 | 190 个难靶标 | solve / STR / Audit@k / route match，协议混乱 | ReTRACE v2 + GPT-6.2 Astra Audit@1 97.9；RetrOrchestrator 94.21%（ICML 2026） | — | 已饱和 | 需要 | 不能 | 开放 | 同一 190 靶标在 6 种协议下报 10.0–94.21〔核查结论：avoid〕 |
| ChEMBL-1000 (RetroAgent OOD set) | COLM 2026 (RetroAgent) · 2026 · A | — | 多步逆合成 OOD 靶标 | 1,000 个靶标 | 可执行/oracle 校验 | RetroAgent（Qwen3-4B）73.82 pass@1；PDVN 60.00 | — | 中 | 允许 | 不能 | 开放 | 记忆仅限单次运行内 |
| Pistachio Hard (AOT*) | Findings of ACL 2026 (AOT*) · 2026 · A | — | 多步逆合成难靶标 | 100 个靶标 | 可执行/oracle 校验 | AOT*(DeepSeek-V3) 86/89/93 @N=100/300/500 | — | 小 | 允许 | 不能 | 未发布 | Pistachio 闭源，不可复现 |
| ChemRxn-V 「审计补充」 | AAAI 2026 · 2026 · A | — | 视觉反应识别与产物预测 | — | — | — | — | 未知 | 不允许 | — | 未知 | 多模态反应辅助集〔审计判定：secondary〕 |
| ChemKGL KG + pathway dataset 「审计补充」 | IJCAI 2026 · 2026 · A | — | 多步反应路径 + 多向检索 | 规模未述 | — | — | — | 未知 | 允许 | — | 未知 | IJCAI 页已核，arXiv 版只核到标题〔审计判定：secondary〕 |
| ChemDual instruction dataset 「审计补充」 | IJCAI 2025 · 2025 · A | — | 逆合成 / 反应指令数据 | 440 万条 | 规则精确匹配 | — | — | 未知 | 不允许 | 不能 | 未知 | 训练语料〔审计判定：avoid〕 |
| RetroOOD 「审计补充」 | AAAI 2024 · 2024 · A | — | 单步逆合成的分布移位 | 两类移位下的两组数据集 | 规则精确匹配 | 两种模型无关技巧平均 +4.6% | — | 未知 | 不允许 | 能：ID → OOD 切分 | 未知 | 面向单步模型，无 LLM 基线；USPTO 衍生偏差〔审计判定：secondary〕 |
| Syntheseus | Faraday Discuss. 256 (2025) · 2025 · J | — | 其他 | 评测库（单步+多步） | 可执行/oracle 校验 | 受控评测下排名改变 | — | 未知 | 允许 | 不能 | 开放 | 基础设施，不是余量来源；MIT |
| PaRoutes | Digital Discovery 2022 · 2022 · J | — | 多步工作流 | 120 targets (as used by Rachel) | 可执行/oracle 校验 | Rachel + GPT-5.5 strict closure 111/120; fixed policies 6-15/120 | — | 已饱和 | 允许 | 不能 | 开放 | Closure is not feasibility |
| USPTO-50K | J (Schneider/Coley lineage), standard · J | — | 结构/文本生成 | 50k rxns, 5,007 test | 规则精确匹配 | gemini-3.8-flash with 5 precedents 70.80% Top-1 vs 42.94% without (reaction pre… | — | 中 | 不允许 | 可能：report proposes reaction-class /… | 开放 | USPTO artefacts ('Rethinking NLP for Chemistry', EMNLP 2025 Findings)… |
| USPTO-MIT | J, verified by use · J | — | 结构/文本生成 | ~480k (USPTO-480K / MIT) | 规则精确匹配 | ChemCoTBench fwd-major Claude3.7-think 0.73；by-product 0.20–0.25 | — | 中 | 不允许 | 不能 | 开放 | USPTO artefacts |
| ChemDialog: Reaction Understanding through Dialogue | ICLR 2027 submission (under review) · 2027 · UR | — | 其他 | — | — | — | — | 未知 | 未知 | 未知 | 未知 | Multi-turn dialogue benchmark; details not extracted. |
| FREA | ICLR 2027 submission · 2026 · UR | OSU / MIT | 反应可行性验证器的 benchmark | 751 条专家标注（4 个候选来源）+ >14M 反应与负例 | 分来源 AUROC | 无验证器在所有来源上领先；前向模型区分不可行替代断键时低于随机 | 专家标注 | 大 | — | 不能 | 已发布 | 否定 round-trip 作奖励与朴素负例收割 |
| ChemCoTBench-V2 | arXiv 2606.03660 · 2026 · P（疑投 ARR） | PKU-SZ / IDEA | 过程级可验证：结果 L1、模板 L2、步骤验证器 L3 | 5,620 题 / 31 细分任务；去 BioTarget 后化学 5,110 | 确定性 RDKit 验证器，无 judge；参考轨迹由 LLM 生成 | Gemini-3.1-Pro：Product L1 52.7，Retro 28.5，Component 39.2 | 无；验证器与专家一致 87.4% | Retro/Product/双目标优化大；条件排序接近随机 | 不允许（工具列为 future work） | 能：9 个反应粗类 × 11 子任务；每类约 22 题，CI 宽 | HF 不设门槛，MIT；论文称非商业研究 | 4 列 Type-II 恒为 0；mech_sel 提示里直接给粗类；Type-II 多为标注约定一致；答案与轨迹公开〔核查结论：secondary（报 L1 + Type-I）〕 |
| Reaction-precedent splits (arXiv 2610.40249, DianShi) | arXiv 2610.40249 · 2026 · P | 上海 AI Lab / OpenDataLab 等 | 单步逆合成 + 先例检索；模板留出与时间划分 | Test-2001-2024 3,798 + Test-2025 1,886（同规模 Val）；S42–S44 各留出 920 个模板 | Top-k 前体集精确匹配，确定性 | gemini-3.8-flash Test-2025：无先例 22.85 → DianShi 先例 35.74 → oracle 模板限定 73.49；USPTO 语料 24.13 | 无 | 大：标准检索到 oracle 差 +37.8~+46.5 pp | — | 能：Val 作学习流，按 withheld 模板留出，按专利分组 | 测试/验证集与模板划分公开；2.71M 检索语料与 RAG 模型未发布 | 13.0→58.0 是检索条件微调模型的数，不是冻结 API 模型；2025 专利对前沿 LLM 不算截止后数据；专利号可联网查答案〔核查结论：secondary（检索键学习主实验）〕 |
| SureRoute industrial targets | arXiv 2609.05450 (page dated 4 Aug 2026) · 2026 · P | XtalPi Inc. | 多步工作流 | 350 industrial targets | 可执行/oracle 校验 | SureRoute recall@1 74.3%, top-1 chemical hallucination 4.6%; frontier LLMs 18.9… | — | 中 | 允许 | 不能 | 未发布 | Industrial targets from a competitor; release not stated |
| JMC2025 / FDA30 (ReTRACE audit sets) | arXiv 2610.24744 v2 · 2025 · P | — | 多步工作流 | JMC2025 141 targets；FDA30 30 targets | 混合 | ReTRACE + GPT-6.2 Astra Audit@1 99.3 / 96.7，Audit@10 100 / 100 | — | 已饱和 | 允许 | 不能 | 开放 | Audit@k has an LLM-judge component; v2 numbers differ from v1 |
| LARC constrained-retro tasks | arXiv 2508.11860 · 2025 · P | — | 多步工作流 | 48 tasks, 3 constraint types | LLM judge | LARC 72.9% success, 'approaching human expert' | Experts (compared) | 中 | 允许 | 不能 | 未知 | Agent-as-a-Judge；规模小 |
| RetroCast / SynthArena (Procrustean Bed) sets | arXiv 2512.07079 · 2025 · P | — | 工具/交互环境 | mkt-lin-500, mkt-cnv-160, ref-lin-600, ref-cnv-400, ref-lng… | 可执行/oracle 校验 | ref-lng-84：DMS Explorer XL 50.0 top-10，最佳搜索 Retro* 8.3，7 个中 5 个为 0.0；mkt-cnv-16… | — | 大 | 允许 | 不能 | 开放 | 多真值 top-k + bootstrap CI；长/汇聚路线是前沿 |
| CHORISO (holistic reaction evaluation) | arXiv preprint · 2023 · P | — | 结构/文本生成 | — | — | — | — | 未知 | 不允许 | 未知 | 未知 | Stereo and regio numbers not extracted by the report |
| PDB-600 | in RetrOrchestrator, ICML 2026 · 2026 · 级别未定 | — | 多步工作流 | not stated; described as a larger OOD set (600 implied by t… | 可执行/oracle 校验 | RetrOrchestrator gains persist (ICML 2026); no number given | — | 未知 | 允许 | 未知 | 未知 | Only described as RetrOrchestrator's OOD set |
| RF25 | — · 级别未定 | — | 多步工作流 | 25 targets (post-cutoff) | — | Rachel + GPT-5.5 24/25 | — | 已饱和 | 允许 | 未知 | 未知 | Small; closure is not feasibility |
| USPTO (forward / retro, generic) | — · 级别未定 | — | 结构/文本生成 | — | — | RetroAgent (COLM 2026): ID + OOD benchmarks; numbers not given in report | — | 未知 | 未知 | 未知：reaction classes could define fam… | 未知 | EMNLP'25 Findings 有批评论文 Rethinking NLP for Chemistry: A Critical Look… |

### 2.4 反应机理（11 行：T3 2，J 2，W 2，UR 2，P 3；含审计补充 1）

| 名称 | 会议·年份·级别 | 机构 | 任务形式 | 规模 | 评分方式 | 当前最好成绩 | 人类或上限 | 余量 | 协议是否允许工具 | 能否组成任务流 | 可得性 | 注意事项 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Beyond Accuracy (experiment planning diagnostic) | NeurIPS 2026 E&D track Poster · 2026 · T3 | — | 封闭世界动力学机理识别，自适应实验设计 | 10 个 agent 被评测 | 混合 | 更强 LLM agent 胜过 BO 与拉丁超立方基线 | — | 中 | 未知 | 未知 | 开放 | 合成动力学；过程级诊断，审稿人认可的评分风格 |
| RMechRP radical-mechanism benchmark (on RMechDB) 「审计补充」 | NeurIPS 2023 main poster · 2023 · T3 | UC Irvine; Caltech | 自由基基元步预测（反应位点 + 产物） | 基于 RMechDB 自由基基元步（>5,300 步，JCIM 2023）；NeurIPS 摘要未给规模 | 规则精确匹配 | — | — | 未知 | 不允许 | 未知：可按反应类型分组 | 开放 | 与本表 PMechDB / RMechDB（JCIM）同源，此行是 NeurIPS 2023 的评测协议；自由基 / 大气化学，分布在 USPTO 之外；无 LLM 基线〔审计判定：secondary〕 |
| mech-USPTO-31K | Angew. Chem. Int. Ed. 2024 · 2024 · J | — | 结构/文本生成 | ~31k arrow-pushing mechanisms | 规则精确匹配 | 未核实（search snippet） | — | 未知 | 不允许 | 不能 | 开放 | 只有反应物与箭头，无稳定中间体 |
| PMechDB / RMechDB | JCIM 64 (2024) / JCIM 63 (2023) · 2024 · J | — | 结构/文本生成 | >12,000 polar + >90,000 combinatorial steps；>5,300 radical… | 规则精确匹配 | 无标准划分与基线 | — | 未知 | 不允许 | 能 | 开放 | 原子映射基元步骤 = 精确 oracle；可低成本定义新 benchmark |
| KGRxn-Bench | BioNLP 2026 Workshop (verified) · 2026 · W | — | — | 1,200 Qs | — | KGRxn-LLM beats fine-tuned models on KG-covered splits | — | 未知 | 允许 | 未知 | 未知 | Workshop tier |
| ReaXplore 30-reaction MLIP benchmark | NeurIPS 2026 AI4Science workshop · 2026 · W | — | 多步工作流 | 30 reactions | 可执行/oracle 校验 | ReaXplore: 28/30 admitted; record-grounded QA 68% -> 97% | — | 未知 | 允许 | 部分：cross-run recipe transfer reporte… | 未知 | Molecular, not surface |
| OrganicBench | ICLR 2027 Conference Submission (under review) · 2027 · UR | — | — | >1,200 multimodal problems from published literature (produ… | — | frontier models not competitive | — | 大 | 未知 | 能：product / intermediate / mechanis… | 未知 | Under review; multimodal. |
| MechBench (in MechaVLM) | ICLR 2027 submission · 2026 · UR | — | 文献机理图的步/路径预测 | 2,184 路径 / 9,146 步 | FlowER 式 beam 精确匹配 | MechaVLM open-book Step/Pathway Top-1 12.72 / 2.52 | — | 大 | — | — | 未发布 | 数据未发布，8 周内不可用〔核查结论：avoid〕 |
| FukuyamaBench | arXiv 2607.12771 v2 · 2026 · P | 匹兹堡大学 / 佛罗里达大学 | 机理：单步、路径补全、路径+产物 | 319 题 / 1,997 步（A 78 / B 131 / C 110） | RDKit 集合匹配，pass@k | Pathway & Product Top-1：Set A Gemini-3.0-Pro 22.3；Set B 7.8；Set C ≤1.0 | — | 大（B/C 近地板） | — | 能：A→B→C 课程或跨来源留出 | GitHub Apache-2.0 | 8.3% 只是作者微调模型；评分代码 2026-11 刚改；源书版权存疑；HF 训练集含按 B/C 相似度挑选的文件〔核查结论：secondary〕 |
| TSBench | arXiv preprint 2609.08503 (Sep 2026) · 2026 · P | — | 多步工作流 | 78 elementary reactions；agent 构造 3D 过渡态猜测，由自动量子化学流程验证（7 个 L… | 可执行/oracle 校验 | 7 frontier LLMs: 50.4% → 66.8% with diagnosis-driven revision; ~90% on simplest… | — | 大 | 允许 | 不能：无训练集，需自建跨反应学习协议 | 未知 | Not re-checked by the checker. |
| oMeBench | arXiv 2510.07731 v4 · 2026 · P（ARR 投稿未证实） | — | 有机机理逐步预测 | 评测仅 oMe-Gold 196 条 / 858 步；Silver 2,508 条为训练池 | oMeS（对齐 + subtype + 中间体 SMILES），确定性 | Gemini-3.1-Pro 47.6（Hard 32.6）；同模板 DRFP 3-shot 69.9 | 无 | 大，但大部分可由同模板样例补上 | — | 部分：按 8 个 type 或命名反应族留出，单族 10–40 条 | GitHub MIT | Template 由 Gold 抽象而来，ID 前缀共享，模板泄漏已证实；作者 5→2 人〔核查结论：secondary〕 |

### 2.5 反应条件、产率与闭环优化（21 行：T3 4，A 1，J 4，W 1，UR 2，P 4，未定 5；含审计补充 2）

| 名称 | 会议·年份·级别 | 机构 | 任务形式 | 规模 | 评分方式 | 当前最好成绩 | 人类或上限 | 余量 | 协议是否允许工具 | 能否组成任务流 | 可得性 | 注意事项 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ChemMAS reaction-condition reasoning evaluation | ICLR 2026 Poster · 2026 · T3 | — | 条件推荐（催化剂/溶剂/试剂槽） | 私有 544,591 条（疑为 USPTO-Condition 训练集）；公开仅 ChemCoTBench-RCR 90 题 | — | ChemMAS catalyst Top-1 similarity 78.1 vs GPT-5 62.7 | — | 未知 | 允许 | 未知 | 主集未发布 | 私有数据、指标宽松；LLM 只在 ChemMAS 候选池里排序〔核查结论：sanity_only〕 |
| RxnOptBench | NeurIPS 2026 E&D poster · 2026 · T3 | SJTU / SII / 上海 AI Lab（作者重叠） | 条件筛选表上的 MC 与填空，含有/无先例孪生题 | 4,773 题（3,911 MC + 862 FIB），552 张表 / 232 篇论文；仅部分子集配对 | 确定性效用（产率 × 选择性归一化），无 judge | Claude-Opus-4.7 MC_single 48.6% / MC_all 36.8%；GPT-5.5 FIB Strict 16.1%（v0.2.4 快照，reasoning none） | 无；随机 36.5% / 17.8% / 5.9% | 大（须开思考重测） | 原协议不允许（先例在上下文内） | 能：以表/DOI 为单位，按 20 类 primary_transformation 或能量来源留出 | HF gated 自动批准；数据非商业许可；评测代码 MIT | 现行 gold v0.2.6-target-policy；题 id 含 DOI 可联网泄题；reviewed_data 即测试来源，不能当检索语料；剔除 BIOCATALYSIS 表〔核查结论：headline（有条件）〕 |
| The Catechol Benchmark 「审计补充」 | NeurIPS 2025 D&B poster · 2025 · T3 | Imperial College London; SOLV… | 连续工艺条件下的瞬态流动产率（溶剂选择） | >1,200 个连续工艺条件的实测数据 | 数值容差 | —（基线为回归、迁移、主动学习，无 LLM） | — | 未知 | 不允许 | 部分：实测条件可做序贯主动学习回放 | 未知 | 单一反应体系；发布条款未核；可改造成溶剂优化 campaign 的查表 oracle〔审计判定：secondary〕 |
| GAUCHE 「审计补充」 | NeurIPS 2023 main poster · 2023 · T3 | Cambridge; Oxford; Stanford; … | GP / BO 库，含反应优化示例 | 图、字符串、指纹核；任务列表摘要未列 | 数值容差 | — | — | 未知 | 不允许 | 未知 | 开放 | 是库不是 benchmark；反应优化臂必须跑赢的 BO 基线来源〔审计判定：secondary〕 |
| TRACE (condition prediction) | AAAI 2026 · 2026 · A | — | 反应条件预测（非 LLM） | 未读 | 规则精确匹配 | — | — | 未知 | 不允许 | 不能 | 未知 | 审稿人可能点名的非 LLM SOTA |
| GOLLuM HTE lookup suite | Nat. Mach. Intell. 2026（另有 ICLR 2025 WM workshop 版）· 2026 · J | — | HTE 查表闭环优化 | 19 任务 / 8 目录（BH 3,955、Suzuki 5,760、OER 2,121、C2-yield 1,180） | 查表产率 / 发现率 | BH 50 轮高产率发现率 24%→43% | — | 中（测样本效率） | oracle 调用 | 能：反应/催化家族可排成 campaign 流 | 开放 | 每个 campaign 单独 LoRA 微调，任务间不传递 |
| Open Reaction Database (ORD) / ORDerly | JCIM 64 (2024) (ORDerly) · 2024 · J | — | 其他 | ORD + USPTO；首个条件预测 benchmark | 规则精确匹配 | 省略清洗步骤会悄悄抬高指标 | — | 未知 | 不允许 | 不能 | 开放 | Not re-verified, so no sizes given |
| Olympus | MLST 2021 · 2021 · J | — | 实验优化 emulator / 查表 | 43 个模块（buchwald_a–e、suzuki_i–iv、4 个 oer_plate） | emulator / 查表 | — | — | 中 | oracle 调用 | 能：同类反应多 plate | 开放 | 哪些是查表、哪些是 emulator 未查清；不是 45 个模块 |
| Summit | Chemistry-Methods 2021 (year unverified) · 2021 · J | — | 预算化优化 | mechanistic SnAr + data-driven emulators; reizman_suzuki_ca… | 可执行/oracle 校验 | — | — | 未知 | 未知 | 能：reizman_suzuki_case_1..4 + 2 Baum… | 开放 | Emulator error unquantified in downstream papers; year unverified |
| LLM condition blind spots (Neukomm/Armstrong/Schwaller) | NeurIPS 2026 AI4Mat workshop · 2026 · W | — | 选择题 | 对抗性官能团不相容陷阱 + 4 种条件下 round-trip | 可执行/oracle 校验 | 前沿 LLM 胜过 QUARC | — | 中 | 不允许 | 不能 | 未知 | workshop |
| AutoChem reaction-optimisation questions (+ reaction KG) | ICLR 2027 Conference Submission (under review) · 2027 · UR | — | — | 344 condition/substrate optimisation questions; KG with 11,… | — | extraction 79.56% micro-F1 (+32.26 over direct extraction, GPT-5-mini) | — | 未知 | 未知 | 未知 | 未知 | under review |
| RECOB | ICLR 2027 submission (under review); arXiv 26… · 2027 · UR | — | 预算化优化 | 19 single-objective + 3 multi-objective tasks built only fr… | — | HEBO best single-objective; qNEHVI multi-objective | — | 未知 | 未知 | 能：22 tasks in several families coul… | 未知 | learned oracles + measured-table replay; under review |
| AutoRYP (Suzuki-Miyaura yield regression) | Task introduced in NovelSeek / InternAgent-1.… · 2025 · P | Shanghai AI Lab (InternScienc… | 多步工作流 | 5,760 reactions | 可执行/oracle 校验 | InternAgent-1.5 R^2 36.6 (Feb 2026) vs 27.6 LoRA-LLaMA3 baseline; InternAgent-1… | — | 未知 | 允许 | 能：Suzuki / Buchwald-Hartwig yield n… | 开放 | Auto-research task (agent improves a yield model), not a T3 benchmark… |
| ChemBOMAS HTE lookup oracles | arXiv 2509.08736（ICLR 2026 rejected, OpenRevi… · 2025 · P | SH Lab | 预算化优化 | Suzuki 5,030（Perera 2018）；C-H arylation 3,678（Shields 2021）… | 规则精确匹配 | ChemBOMAS best-found 96.15 / 81.26 / 80.00 / 56.81（40 轮，5 seeds）；Suzuki 3 轮收敛 v… | — | 已饱和 | 未知 | 能：按偶联类型/底物 OOD 拆分做跨 campaign warm s… | 开放 | 数据集最大值 96.15 / 84.65 / 80.91 / 56.81，Suzuki 与 Buchwald-sub-2 已达上限，只有芳… |
| Iron Mind / LLM-GO | arXiv 2025（live 榜单）· 2025 · P | CMU | LLM 与 BO 的反应优化公开榜 | 10 行聚合榜，0 个人类条目 | Pass@k | Pass@20 claude-3-7-sonnet 95.6 > atlas-ucb 87.5；Pass@3 BO 全面领先（atlas-ei 60.0 vs 最强 LLM gpt-4o-mini 55.7） | 无 | 中 | oracle 调用 | 部分：按数据集评，无跨数据集学习者 | 开放（提交零成本） | 全为 2025 款模型 |
| Reaction yield prediction (InternAgent / NovelSeek task) | arXiv May 2025 · 2025 · P | Shanghai AI Lab | 数值题 | — | — | InternAgent: 27.6 -> 35.4% in 12 h (metric not named in report) | — | 未知 | 允许 | 未知 | 未知 | Metric unnamed; single task inside a 12-task suite |
| ChemRANG / ChemVD (Suzuki-RANG, Buchwald, HTE-OOD) | GitHub + HF AI4Chem/ChemVD-Train-Eval（无论文） · 2026 · 级别未定 | SH Lab orgs (InternScience /… | 其他 | 反应角色标注 + 生成负样本；HTE OOD 拆分带泄漏审计（规模未述） | 规则精确匹配 | — | — | 未知 | 未知 | 未知：有底物 OOD 拆分，可能支持跨 campaign 协议（报告列为… | 开放 | 无论文；用途据文件名和 README 推断 |
| Buchwald-Hartwig yield | — · 级别未定 | — | 数值题 | — | — | — | — | 未知 | 未知 | 能：named with Suzuki yield as stream… | 未知 | Only named in the report; no source, size or numbers given |
| Direct Arylation yield optimisation (in Reasoning BO's 10 tasks) | — · 级别未定 | — | 预算化优化 | — | — | Reasoning BO 60.7% vs 25.2% plain BO (P May 2025) | — | 未知 | 允许 | 未知 | 未知 | — |
| Suzuki-Miyaura condition screens (Shields et al. 2021) | — · 级别未定 | — | 预算化优化 | 2 screens; compared at a 40-experiment budget | — | RSI-Anything (arXiv Oct 2026): 96.15% mean best observed yield vs 82.16% for BO… | — | 未知 | 未知 | 未知 | 未知 | Only 2 screens; the report calls the RSI-Anything chemistry evaluatio… |
| USPTO-Condition | Parrot (venue not confirmed) · 级别未定 | — | 结构/文本生成 | 680,741 rxns (544,591 / 68,075 / 68,075) | 规则精确匹配 | HiRes Acc@1 catalyst 0.929, solvent 0.534, reagent 0.530 (P May 2026) | — | 中 | 不允许 | 不能 | 开放 | Catalyst top-1 already high; solvent/reagent remain open |

### 2.6 分子设计与预算化优化（17 行：T3 10，A 3，J 1，UR 1，P 1，未定 1；含审计补充 6）

| 名称 | 会议·年份·级别 | 机构 | 任务形式 | 规模 | 评分方式 | 当前最好成绩 | 人类或上限 | 余量 | 协议是否允许工具 | 能否组成任务流 | 可得性 | 注意事项 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NMO | NeurIPS 2026 E&D · 2026 · T3 | — | xTB 物理 oracle 下的分子优化（纳米器件） | 3 个任务（声子输运、热电、光机械） | xTB oracle，固定预算 | 高级优化器不如简单方法；PMO/GuacaMol 饱和的方法在 NMO 上分化 | — | 大 | oracle 调用 | 未知 | HF + 代码 | 审稿人：xTB 高分端高估、可被利用；领域窄 |
| MolEdit-Instruct 「审计补充」 | ICLR 2026 poster · 2026 · T3 | HKUST (Guangzhou); Nanjing Un… | 结构保持的分子编辑 | 300 万条，10 种属性 | 可执行/oracle 校验 | MolEditRL 编辑成功率 +74% | — | 未知 | 不允许 | 部分：按属性组合切流 | 未知 | 与 TOMG-Bench MolEdit 同类；属性多为可计算描述符〔审计判定：secondary〕 |
| PMO-1k / low-budget protocols | LICO（ICLR 2025）引入 · 2025 · T3 协议 | — | PMO 1k / 50 调用低预算口径 | 同 PMO | AUC | MolLIBRA-ℒ 14.208（P）；经典 Tripp GP BO 12.569 高于所有已发表 LLM 优化器 | — | 中 | oracle 调用 | 不能 | 开放 | 同一 GP BO 在两张表里为 11.27 与 12.569；SEISMO/SEGO 'hold-fixed' 口径不可比〔核查结论：avoid（未盲化时）〕 |
| MolQA (Llamole) 「审计补充」 | ICLR 2025 poster · 2025 · T3 | MIT CSAIL; MIT-IBM Watson AI … | 多约束分子设计 + 可执行逆合成规划 | 测试 9,986 道聚合物设计题（另 750 道药物设计题按范围剔除） | 混合 | Llamole 逆合成成功率 5.5% → 35%；对比 14 个 ICL / SFT LLM | — | 大 | 允许 | 能：可按性质约束或骨架族排流（需自建） | 开放 | 性质 oracle 是否为学习模型未核；基线多为 7B–70B 开源模型；采用面窄〔审计判定：core_candidate（主指标候选）〕 |
| LLM-surrogate BO pool suite (A Sober Look at LLMs for Material Discovery) 「审计补充」 | ICML 2024 poster · 2024 · T3 | University of Toronto; Vector… | 池式 BO（查表 oracle） | 5 个范围内池任务：redox、溶剂化、激光、光伏 PCE、光开关（对接任务剔除） | 可执行/oracle 校验 | LLM 只有经领域预训练或微调后才对 BO 有用（自报） | — | 未知 | 不允许 | 能：5 个同构池任务，可测跨 campaign 迁移 | 开放 | 规模小、BO 强基线多；对接任务按范围剔除〔审计判定：secondary〕 |
| SGA task suite 「审计补充」 | ICML 2024 poster · 2024 · T3 | MIT CSAIL; Carnegie Mellon Un… | LLM + 模拟的双层优化（本构律 + 分子设计） | 8 个任务（4 个分子设计，Uni-Mol 打分） | 可执行/oracle 校验 | SGA 全面最优（自报） | — | 未知 | 允许 | 部分：4 个分子设计任务同构 | 未知 | 分子 oracle 为 Uni-Mol 代理，过弱〔审计判定：secondary〕 |
| Tartarus | NeurIPS 2023 D&B (OpenReview hjFQoqPIgL) · 2023 · T3 | — | 真实逆分子设计（xTB 等 oracle） | 规模未述 | 可执行/oracle 校验 | — | — | 未知 | 允许 | 未知 | 开放 | 报告只列来源，无细节 |
| Bias-reduced evaluation protocol for molecular optimization 「审计补充」 | ICML 2023 poster · 2023 · T3 | IBM Research - Tokyo | 评测方法论（偏差校正） | 无新数据 | — | — | — | 未知 | 未知 | — | 未知 | 用代理 oracle 报告设计提升时须按此校正，否则提升可能来自 oracle 过拟合〔审计判定：secondary〕 |
| #Circles 「审计补充」 | ICLR 2023 poster · 2023 · T3 | University of Michigan | 化学空间覆盖度度量 | 3 条公理 + 相关性分析 | 可执行/oracle 校验 | — | — | 未知 | 不允许 | 不能：度量而非任务集 | 未知 | 可作探索多样性的辅助指标〔审计判定：avoid〕 |
| PMO | NeurIPS 2022 D&B · 2022 · T3 | — | 23 个 oracle 的分子优化，10K 调用预算 | 23 oracles | top-k AUC（满分 23） | f-RAG 16.928（NeurIPS 2024）；Genetic GFN 16.213 | — | 仅约 6 个任务有余量 | oracle 调用 | 不能：23 个独立 oracle，无化学族 | 开放 | 任务名泄漏：隐藏任务名后 GPT-4o-mini agent 14.44→4.85，无 LLM 检索基线 12.16（=84%）；多个 oracle 为药物活性，按范围仅作边界项〔核查结论：avoid（未盲化时）〕 |
| MolDesignBench | COLM 2026 · 2026 · A | Korea University / LG AI Research | 多条件分子生成与优化，17 个化学工具，≤20 轮 | 2,000 例（含 10% 化学不可行） | 可执行检查 | GPT-5.4 + 工具 0.38（生成）/ 0.43（优化）；无工具 0.11 / 0.17；Claude-Opus-4.6 0.20 / 0.41 | — | 大 | 需要 | 能：留出场景类型 | 开放 | 模板生成，记忆可能过拟合模板；每例约 16 次工具调用 |
| MolMem lead-optimisation suite (ZINC leads) | ACL 2026 long · 2026 · A | — | 500 次 oracle 内的先导优化 | 5 单性质 + 5 多性质任务，200 个 ZINC 先导 | 可执行/oracle 校验 | MolMem 单性质约 90%、多性质约 52% | — | 中 | 允许 | 部分：multiple property tasks, no cross… | 未知 | 含 DRD2 等活性 oracle，属范围边界；记忆限于同一任务族 |
| S²-Bench (TOMG-Bench) | KDD 2026（先被 ICLR 2026 拒，OpenReview qTTmUJFG38） · 2026 · A | PolyU lead; SH Lab co-author… | 开放域文本→分子生成（编辑/优化/定制） | MolEdit / MolOpt / MolCustom + OpenMolIns | 可执行/oracle 校验 | Avg WSR Claude-3.5 35.92；MolCustom 最佳 SR ≤0.25 | — | 大 | 不允许 | 能：OpenMolIns + 三类任务族 | 开放 | 多个合法答案；静态 |
| GuacaMol | JCIM 2019 (venue unverified) · 2019 · J | — | 预算化优化 | 20 goal-directed + distribution-learning oracles; unbounded… | 可执行/oracle 校验 | many tasks approx. 1.0 (saturated) | — | 已饱和 | 允许 | 不能 | 开放 | Saturated; penalised-logP-style objectives; available as MolScore pre… |
| SupraBench | ICLR 2027 Conference Submission (under review) · 2026 · UR | — | — | 4 tasks + SupraPMC 16M-token corpus | — | headroom on every task (no number) | — | 未知 | 未知 | 未知 | 未知 | Title and venue only (OpenReview search) |
| SciSelect-Gym | arXiv 2611.15154 (Nov 2026) · 2026 · P | — | 预算化优化 | simulated AL/BO data-selection campaigns across >100 molecu… | 混合 | completed campaign records as context improve LLM recommendation shortlists on… | — | 未知 | 未知 | 能：held-out dataset splits already b… | 未知 | Code only as supplementary material; transfers surrogate/acquisition… |
| MolExp | — · 级别未定 | — | — | — | — | — | — | 未知 | 未知 | 未知 | 未知 | Exact scaling claim unverified; no other details in report |

### 2.7 谱图与结构解析（30 行：T3 14，A 5，W 2，UR 1，P 2，未定 6；含审计补充 5）

| 名称 | 会议·年份·级别 | 机构 | 任务形式 | 规模 | 评分方式 | 当前最好成绩 | 人类或上限 | 余量 | 协议是否允许工具 | 能否组成任务流 | 可得性 | 注意事项 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| CME-SpectrumBench | NeurIPS 2026 Evaluations & Datasets (poster) · 2026 · T3 | — | 凝聚态 2D 谱阵列分析，可用 Python 工具 | 190 道专家题 | 数值容差 | 直接问答弱；用 Python 工具约与手写代码持平 | — | 中 | 允许 | 不能：190 items | 开放 | 不是分子结构解析；规模小 |
| InformedXRD | NeurIPS 2026 Evaluations & Datasets · 2026 · T3 | — | 实验矿物 XRD 识别 | RRUFF-473 / RRUFF-325 | 规则精确匹配 | 未提取 | — | 中 | 不允许 | 未知 | 开放 | 可作催化附录的表征任务 |
| IR-Agent experimental IR evaluation | ICLR 2026 Poster (verified); added by checker · 2026 · T3 | — | IR 谱 → 结构（方法论文自带评测） | 9,052 条 NIST 实验谱，80/10/10 随机划分 | 规则精确匹配 | o3-mini 多 agent top-1 0.103 | — | 大 | 允许 | 能：Adaptable per the combined IR-Age… | 开放 | 只给 NIST ID 与下载脚本；方法论文，不是基准〔核查结论：avoid（作基准）〕 |
| RamanBench | NeurIPS 2026 Evaluations & Datasets (poster) · 2026 · T3 | — | Raman 分类/回归 | 77 个数据集 / 325,862 条谱 | 混合 | 表格基础模型最佳，无方法通吃 | — | 未知 | 不允许 | 不能 | 开放 | 非 LLM-agent 任务 |
| SpectraLLM | ICLR 2026 Poster · 2026 · T3 | — | 多谱图结构解析模型 | — | 混合 | 未提取 | — | 未知 | 未知 | 未知 | 未知 | 模型论文，不是基准 |
| BV4 Benchmark 「审计补充」 | NeurIPS 2026 E&D poster · 2026 · T3 | Universite Clermont Auvergne … | OES 光谱流异常检测 | 9 组 OES 光谱流 | 混合 | — | — | 未知 | 不允许 | 不能 | 未知 | 等离子体 / 真空过程监测〔审计判定：avoid〕 |
| SLOT-IR liquid-phase IR unmixing 「审计补充」 | NeurIPS 2026 main poster · 2026 · T3 | UCLA | 液相 IR 混合物解混 | MD 模拟光谱 | 规则精确匹配 | — | — | 未知 | 不允许 | 不能 | 未知 | 专用模型的模拟数据〔审计判定：avoid〕 |
| ChiDeK (ECD / OR) 「审计补充」 | ICLR 2026 poster · 2026 · T3 | Shanghai Jiao Tong University | 手性：R/S、对映体排序、ECD 谱、旋光 | 4 个任务 | 混合 | 轴手性任务高出 7% 以上 | — | 未知 | 不允许 | 不能 | 未知 | 非 LLM〔审计判定：avoid〕 |
| SmellNet 「审计补充」 | ICLR 2026 poster · 2026 · T3 | MIT | 气体传感器时序 → 物质识别 | 82.8 万个时序点，50 种物质 + 43 种混合物 | 规则精确匹配 | — | — | 未知 | 不允许 | 不能 | 未知 | 传感器数据，非谱图；离主线远〔审计判定：avoid〕 |
| ChefNMR simulated NMR sets | NeurIPS 2025 main (Poster), 'Atomic Diffusion… · 2025 · T3 | — | 模拟 1D NMR + 分子式 → 天然产物结构 | 111k 天然产物 | 规则精确匹配 | ChefNMR >65% top-1；实验 SpecTeach 上仅 2–10% | — | 小 | 不允许 | 不能：simulated | 开放 | 模拟谱；78% 是 ICLR'27 变体的数 |
| SimXRD-4M | ICLR 2025 · 2025 · T3 | — | PXRD → 晶体对称性 | 4.07M 图谱 / 119,569 结构 | 规则精确匹配 | 21 个序列模型被比较 | — | 中 | 不允许 | 未知 | 开放 | 模拟数据 |
| MassSpecGym (+v1.5) | NeurIPS 2024 D&B Spotlight · 2024 · T3 | pluskal-lab | MS/MS 检索、de novo、模拟 | v1.5 测试 17,556 谱（未核实）；1M/4M/118M 候选池 | top-k exact、MCES、Tanimoto | de novo（给分子式）FRIGID 9.05%（ICML 2026，T3） | — | 大，但 LLM 近零 | 不允许 | 未知：有 MCES 划分与 ClassyFire 类别 | HF MIT | 一年内 26 篇中 ≥17 篇评测有误（审计为 GenBio 2026 W）；样本来自生物/环境基质，接近范围边界〔核查结论：case_study〕 |
| MolPuzzle | NeurIPS 2024 D&B Spotlight · 2024 · T3 | — | IR/MS/NMR → 结构，三阶段子任务 | 约 216 分子（附录称 200，另有 217） | 子任务 Acc/F1；最终结构 exact 只在 notebook | o1 + K-MSE 0.787（ACL 2025，A）；原文 GPT-4o 整题 1.4% | 整题 0.667±0.447（仅 6 题） | 小 | 不允许 | 不能 | GitHub MIT | 教材分子、模拟峰表；两套 exact-match 实现〔核查结论：sanity_only〕 |
| MSD (Alberts multimodal spectroscopic dataset) | NeurIPS 2024 Datasets & Benchmarks (Poster) · 2024 · T3 | rxn4chemistry (GitHub) | 多模态模拟谱 → 结构 | 790k 专利分子，模拟 1H/13C/HSQC/IR/MS | 规则精确匹配 | TAG-XMM（UR）91.19% Exact@1 | — | 小 | 不允许 | 不能：simulated and near-saturated | 开放 | 模拟谱，已接近饱和〔核查结论：avoid〕 |
| CheMM-Bench (SpectraQA) | Findings of ACL 2026 · 2026 · A | — | 图像结构识别 + 谱图问答 | 48,500 推理步 / 4 任务 | 规则精确匹配 | CheMM-R1 胜过 o3 与 Gemini-2.5-Pro（无数字） | — | 未知 | 不允许 | 未知 | 开放 | — |
| MolQuest | Findings of EMNLP 2026 · 2026 · A | SKYEVAL-AI | 多轮实验证据取用 + 结构解析（14 个取证工具） | 535 例（论文 530） | RDKit 规范化同分异构 SMILES 精确匹配，区分立体 | agent：gemini-3.1-pro 54.77；static：gpt-5.5-high 52.15（agent 模式降到 42.24） | 无量化基线 | 大 | 允许（工具即取证动作） | 能，但相邻同系物需放同一 family 桶 | GitHub MIT | 只有'超过一半'来自 2025 后论文；inchi 字段为空；需另报 InChIKey-14〔核查结论：secondary（谱图家族事实主指标）〕 |
| SpectrumWorld / SpectrumBench | KDD 2026 · 2026 · A（ICLR 2026 被拒） | 上海 AI Lab 相关 | 谱图 4 选 1 + 生成类 | IP 20 题、DnG 19 题等 | MCQ；生成类 GPT-4o 打分 | Gemini-2.5-Pro 总分 67.81；IP 最好 40.00 | — | 不可靠 | — | 不能 | GitHub 无 LICENSE；数据在 HF model 仓库 | 种子数据含 MolPuzzle 与 MSD〔核查结论：avoid〕 |
| NMRGym | KDD 2026 D&B · 2026 · A（审计更正，原记 arXiv / P） | HKUST-GZ | 实验 1H/13C 位移 → 结构 | 269,999（train 215,861 / val 27,084 / test 27,054），骨架划分 | top-k 序列精确匹配 | NMR-Solver 17.92%（仅检索 + 分子式，库 >1.06 亿化合物） | — | 大 | — | 能：骨架划分 + 22 维官能团标签 | HF 卡写 MIT 又要求邮件申请；pickle 格式 | 没有 LLM 基线；输入缺 J 与多重峰；含毒性子任务须排除；榜单 404〔核查结论：secondary〕 |
| SciChart 「审计补充」 | KDD 2026 AI for Sciences · 2026 · A | Peking University 等 | 科学谱图 VQA | 仅核到标题 | — | — | — | 未知 | 未知 | — | 未知 | 待定：若属实可补谱图多模态缺口〔审计判定：secondary〕 |
| NMR agentic-search sets (Alberts / van Bramer / AZ) | ICML 2026 AI4Science workshop Spotlight; arXi… · 2026 · W | — | 工具/交互环境 | ChemEd 247 (236 run) / Alberts 15 / AstraZeneca 34 drug-lik… | 规则精确匹配 | kimi-k2.6 agent 80.9 / 71.1 / 20.6; gpt-5.4 80.4 / 66.7 / 7.8; Codex gpt-5.5 62… | Graduate students 66.7% on th… | 中 | 允许 | 不能：sets are tiny (15 to 247) | 未知 | Headroom low on ChemEd, high on AZ; AZ top-1 reported three ways (20%… |
| Sim->Exp-MMNMR | AI4Mat workshop, NeurIPS 2025 (OpenReview q6K… · 2025 · W | — | 其他 | 1,849 molecules | 混合 | — | — | 未知 | 不允许 | 不能 | 未知 | Simulated vs experimental 1H/13C matching and ranking; SM-MMD and ran… |
| IRSpectra-Bench | ICLR 2027 submission · 2026 · UR | — | 分子式 + 文献 IR/1H/13C 峰表 → 结构 | 500 题 | InChIKey-14 机械打分 | 45.4% top-1（模型未披露）；召回 49.8%；加正向验证降到 204/500 | — | 大 | — | — | 匿名期无法确认 | 召回是瓶颈的诊断可引用〔核查结论：avoid（录用并公开后再评估）〕 |
| NMRSpec (literature-mined experimental NMR corpus) | arXiv 2602.10158 (Feb 2026), with NMRTrans · 2026 · P | — | 结构/文本生成 | n/r in abstract | 规则精确匹配 | NMRTrans top-10 61.15% vs 43.33% for strongest baseline on experimental benchma… | — | 大 | 不允许 | 未知 | 未知 | Preprint; size not reported |
| OpIRSpec-7K / OpIRBench | arXiv 2602.18551 (Feb 2026) · 2026 · P | — | 其他 | 7,118 samples, 10 battery systems | 数值容差 | ABCC (physics-aware flow) | — | 未知 | 不允许 | 未知 | 未知 | Forecasts operando IR for battery SEI from one static spectrum; adjac… |
| 2DNMRGym | LoG 2025 poster (Learning on Graphs Conferenc… · 2025 · 级别未定 | — | 其他 | >22,000 experimental HSQC spectra, atom-level annotation | 规则精确匹配 | GNN baselines | — | 未知 | 不允许 | 未知 | 未知 | Venue outside the tier scheme |
| Alberts (NMR elucidation set) | — · 级别未定 | — | — | — | — | NMR Elucidation as an Agentic Search Problem (ICML 2026 AI4Science workshop spo… | graduate students 66% top-1 | 中 | 允许(frozen LLM plus to… | 未知 | 未知 | Venue and size not stated. |
| NMR-Challenge | — · 级别未定 | — | — | — | — | — | — | 未知 | 未知 | 未知 | 未知 | Only named as a measurement target |
| NPLIB1 (CANOPUS) | — · 级别未定 | — | 结构/文本生成 | — | 规则精确匹配 | FRIGID 14.16% top-1 (revised from 25.03%); GEMS Hit@1 29.64% with PubChem initi… | — | 大 | 未知 | 未知 | 开放 | Benchmark venue not checked; used by DiffMS, FRIGID, MARS |
| QM9S spectra-to-structure | — · 级别未定 | — | 结构/文本生成 | QM9 scale | 规则精确匹配 | MAST 94.89% (ICML 2026); MOSAIC 88.8% graph recovery (NeurIPS 2026); DiffSpectr… | — | 已饱和 | 不允许 | 不能：simulated, saturated | 开放 | Dataset venue and original publication not checked |
| SpecTeach (experimental NMR) | — · 级别未定 | — | 结构/文本生成 | — | 规则精确匹配 | ChefNMR-type models 2-10%; CaNMR 2.38 -> 10.16% (W AI4Mat 2026) | — | 大 | 不允许 | 未知 | 未知 | Venue, size and access not stated in the report |

### 2.8 文献、图表与多模态文档（30 行：T3 3，A 13，J 2，W 1，UR 2，P 6，未定 3；含审计补充 5）

| 名称 | 会议·年份·级别 | 机构 | 任务形式 | 规模 | 评分方式 | 当前最好成绩 | 人类或上限 | 余量 | 协议是否允许工具 | 能否组成任务流 | 可得性 | 注意事项 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| MatCurvs | NeurIPS 2026 main poster · 2026 · T3 | — | 文献图表的数值读取与推理（XRD/Raman/XPS/EIS/CV 等） | 14,740 题 | 数值容差 | MatDeplot 抽取器 45.8% vs 最佳 VLM ≤1.2% | — | 大 | — | — | — | 前端抽取能力，催化表征相关 |
| MechParser dataset | NeurIPS 2026 main (Spotlight) · 2026 · T3 | — | 机理箭头图 → SM-SMARTS 解析 | 300K 课程样本 | 规则精确匹配 | MechParser-VL 零样本胜过闭源 VLM | — | 未知 | 不允许 | 未知 | 未知 | 模型+数据论文；前端工具 |
| ChemX | NeurIPS 2025 D&B poster · 2025 · T3 | — | 化学信息抽取（小分子、纳米材料） | 10 个专家验证数据集 | 字段级 | 表格与反应式仍难（无数字） | — | 中–大 | — | — | 开放 | 抽取任务，非推理 |
| CheST | Findings of ACL 2026 · 2026 · A | — | 专利中 Markush 结构-文本共指 | 未述 | 规则精确匹配 | RULER 比 Gemini-2.5-Pro 高 40% | — | 未知 | 不允许 | 未知 | 未知 | 外围 |
| OCRD-Bench (ChemVA) | Findings of EMNLP 2026 (2026.findings-emnlp.1… · 2026 · A | — | 化学图识别 + 推理 | 未述 | 规则精确匹配 | ChemVA 结构识别 92.0%；9 个 LLM 平均约 +20 | — | 中 | 不允许 | 未知 | 未知 | 前端 |
| ReactBench (reaction-diagram topology) | EMNLP 2026 main (2026.emnlp-main.597) · 2026 · A | — | 反应图拓扑推理（分支、循环） | 1,618 道专家 QA，4 个层级维度 | 规则精确匹配 | 锚点类与整体结构类任务之间差距 >30 分 | — | 大 | 不允许 | 未知 | 未知 | 以感知为主；与 Adv. Sci. 的 ReactBench（MLIP TS 搜索）同名 |
| ScannedRxn | ECCV 2026 (RxnID; per README, not proceedings) · 2026 · A | Shanghai AI Lab (OpenDataLab) | 扫描反应图解析 | 未述 | — | RxnID H/S 56.3 / 76.2 | — | 未知 | 不允许 | 未知 | 未知 | venue 只见 README |
| U-RxnDiagram-15k | CVPR 2026 (per README, not proceedings) · 2026 · A | Shanghai AI Lab (OpenDataLab) | 反应图数据集 | 15k 张反应图 | — | — | — | 未知 | 不允许 | 未知 | 开放 | venue 只见 README |
| ChemTable | KDD 2026 AI for Sciences · 2026 · A（审计更正，原记 arXiv / P） | USTC (not SH Lab) | 开放问答 | 1,382 tables; >9,000 QA | 规则精确匹配 | TEDS-Struct Gemini-2.5-Flash 95.91; molecule recognition Gemini-Pro 69.31; sum… | 100 on sum calculation | 中 | 不允许 | 未知：报告未述 | 开放 | Reasoning scored by GPT-4.1-nano judge; DECIMER beats VLMs on molecul… |
| ChemVLM benchmarks | AAAI 2025 (verified via DBLP record); arXiv 2… · 2025 · A | Shanghai AI Lab (AI4Chem) | 化学 OCR、多模态推理、分子理解 | 规模未提取 | 规则精确匹配 | ChemVLM 在 RxnOptBench MC_single 41.4%（随机 36.5%） | — | 未知 | 不允许 | 未知：报告未述 | 开放 | 自建集，非 agent |
| SciAssess | NAACL 2025 Findings · 2025 · A | — | 文献分析 L1–L3（含化学，多模态） | 未述 | 规则精确匹配 | — | — | 未知 | 未知 | 未知 | 未知 | — |
| MatSciNERE / PolyEE 「审计补充」 | Findings of EMNLP 2025 · 2025 · A | — | n 元性质信息抽取 | — | 规则精确匹配 | F1 71.53% | — | 未知 | 未知 | 不能 | 未发布 | 信息抽取〔审计判定：avoid〕 |
| MatViX 「审计补充」 | NAACL 2025 · 2025 · A | — | 多模态材料信息抽取 | 324 篇全文、1,688 个 JSON | other | — | — | 大 | 不允许 | 不能 | 未知 | 信息抽取〔审计判定：avoid〕 |
| PNC sample-list extraction 「审计补充」 | Findings of ACL 2024 · 2024 · A | — | 全文聚合物纳米复合材料样本抽取 | — | other | LLM 抽不全 | — | 未知 | 未知 | 不能 | 未知 | 偏信息抽取〔审计判定：avoid〕 |
| MPEA / silicate-diffusion IE case study 「审计补充」 | Findings of ACL 2024 · 2024 · A | — | 材料信息抽取误差分析 | GPT-4 复现两个数据集 | 人工 | — | — | 未知 | 未知 | 不能 | 未知 | 误差分析，不是基准〔审计判定：avoid〕 |
| POLYIE 「审计补充」 | NAACL 2024 · 2024 · A | — | 聚合物信息抽取 | 146 篇全文 | 规则精确匹配 | — | — | 未知 | 未知 | 不能 | 开放 | 信息抽取〔审计判定：avoid〕 |
| RxnBench-Doc (FD-QA) | JCIM 66(10) · 2026 · J | 深势科技 DP Technology | 整篇 PDF 阅读的不定项选择 | 540 题 / 108 篇论文 | 集合精确匹配；抽取失败回退 LLM，失败默认记 E | Gemini-4-Argon 0.6250；GPT-6-Astra 0.6157 | — | 大 | — | 部分：按论文/期刊；同篇 5 题须同 episode | HF CC BY-NC-SA；PDF 需自备 | reasoning 字段是金标准推理，不能进输入或记忆；含生物催化论文须剔除〔核查结论：case_study〕 |
| RxnBench (SF-QA) | JCIM 66(10) · 2026 · J | 深势科技 DP Technology | 反应图 4 选 1 | 1,525 题 / 305 张反应图 | 精确匹配（非字母时 GPT-4o 映射） | Qwen3.5-397B-A17B 0.9626 | 随机 0.25 | 已饱和（维护方冻结） | — | 不能 | HF CC BY-NC-SA | Qwen3.5 泄漏警告〔核查结论：avoid〕 |
| MaCBench | AI4Mat NeurIPS 2024 workshop Spotlight (verif… · 2024 · W | — | 其他 | 1,153 Q (779 MCQ, 374 numeric), 11 topics：表格、图、晶体、AFM、谱图、实验室 | 规则精确匹配 | Stereochemistry assignment 0.24 (random 0.22); isomer relationship naming 0.24;… | — | 大 | 不允许 | 不能 | 开放 | No catalog row in this filtered report; audit log also lists 0.46 / 0… |
| ChemRxn-Bench (RxnMiner) | ICLR 2027 submission (under review); arXiv 26… · 2027 · UR | — | 结构/文本生成 | 603 figures, 8,547 records | 规则精确匹配 | RxnMiner agent 70.8 stereo-aware macro-F1 (Qwen3.8-Flash-Next; vanilla 20.8); b… | — | 中 | 未知 | 未知 | 未知 | Reaction-record extraction from figures; numbers not extracted. |
| StructVista | ICLR 2027 submission · 2027 · UR | — | 结构/文本生成 | 419 figures, 3,412 pairs | 规则精确匹配 | GPT-6 Sol 26.5% exact figure recovery direct, 74.9% inside Codex; tools +4.8 F1 | — | 中 | 允许 | 未知 | 未知 | Unreviewed; Markush-like figure -> identifier/structure assembly |
| ChemExplain | arXiv preprint 2610.17183 (Oct 2026) · 2026 · P | — | 选择题 | 1,180 MCQ from 383 papers：图像 + 观测效应 + 4 个解释 | 规则精确匹配 | not extracted | — | 未知 | 未知 | 不能 | 未知 | 图像依赖 |
| MolRecBench-Wild | arXiv 2605.05832 (May 2026) · 2026 · P | Shanghai AI Lab (OpenDataLab) | 结构/文本生成 | OCSR, 5,024 figures | 规则精确匹配 | — | — | 未知 | 不允许 | 未知 | 开放 | Tier letter not given in the report |
| R-GroundBench | arXiv preprint 2610.00700 (Sep 2026) · 2026 · P | — | 其他 | 真实专利 Markush R 基团定位：VQA 轨 + 生成轨 | 规则精确匹配 | >90% on Easy VQA; 56–66% on Hard VQA; generation exact match <20% for most mode… | — | 大 | 未知 | 不能 | 未知 | — |
| RxnExBench | Preprint Oct 2026 (2610.32221) · 2026 · P | — | 其他 | 3,565 reactions, 2,361 structures, 26 fields | 规则精确匹配 | 9 VLMs degrade with schema complexity; recognition alone insufficient | — | 中 | 不允许 | 不能 | 未发布 | Oracle-MolRec protocol separates recognition from reasoning |
| SciDocBench | arXiv 2609.05141 (Sep 2026) · 2026 · P | Shanghai AI Lab (InternLM, D.… | — | — | — | Claude-Opus-5 62.6 | — | 未知 | 未知 | 未知 | 开放 | Domains not named in abstract (chemistry share unknown) |
| ChemVTS-Bench | arXiv preprint 2511.17909 (Nov 2025, incomple… · 2025 · P | — | 其他 | visual-only / hybrid / SMILES 三种输入模式 | 规则精确匹配 | — | — | 未知 | 未知 | 未知 | 未知 | 作者自称未完成 |
| Molecular image-to-SMILES translation (DeepEvolve task) | — · 级别未定 | — | 结构/文本生成 | — | — | DeepEvolve: listed among its 2 chemistry tasks with sustained gains (number not… | — | 未知 | 未知 | 未知 | 未知 | Metric not tied to this task in the report |
| RxnScribe-test | — · 级别未定 | — | 结构/文本生成 | — | — | RxnCaption Hard/Soft F1 75.5/88.2 (Gemini-2.5-Pro 49.8/76.1) | — | 未知 | 不允许 | 未知 | 未知 | — |
| WildMol-10K / ACS / CLEF-2012 OCSR sets (as used by the ICLR'27 OCSR arbitration study) | — · 级别未定 | — | 结构/文本生成 | 3 real-document sets | 规则精确匹配 | Opus 5.5 single agent + reader candidates beats MolParser-Mobile-V2 by +4.6 poi… | — | 小 | 允许 | 未知 | 未知 | Headroom given as low-moderate; venues of the sets not stated |

### 2.9 化学检索、RAG 与语料（13 行：T3 1，A 3，J 1，W 2，UR 1，P 5）

| 名称 | 会议·年份·级别 | 机构 | 任务形式 | 规模 | 评分方式 | 当前最好成绩 | 人类或上限 | 余量 | 协议是否允许工具 | 能否组成任务流 | 可得性 | 注意事项 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ChemPile | NeurIPS 2025 (D&B track likely) · 2025 · T3 | — | 化学语料（非评测集） | >75B tokens / 250 GB | — | — | — | 未知 | 不允许 | 不能：语料，不是评测集 | 开放 | track 只是'可能'为 D&B |
| ChemCLIR-Bench | EMNLP 2026 Industry Track · 2026 · A | — | 化学专利跨语言检索 | 5 种语言；8 个嵌入模型 | 规则精确匹配 | 最佳 Recall@10：单语 0.72 → 跨语 0.53 | — | 中 | 不允许 | 未知 | 未知 | 也被记为 EMNLP 2026 Industry Track |
| ChemComp | Findings of EACL 2026 · 2026 · A | — | 化学多跳问答，可给 gold context 分离检索与推理 | 1,188 题 | — | 给 gold context 仍会出错 | — | — | 检索 | — | — | 检索有效 |
| ChemRAG-Bench | COLM 2025 · 2025 · A | UIUC / NIH | 化学 RAG：MMLU/SciBench/ChemBench4K/Mol-Instructions 改编题 | 1,932 题 | 精确匹配 / 5% 容差 / 指纹相似度 | o1 49.95→58.13（RRF top-5）；平均相对 +17.4% | — | 中 | always-retrieve | 不能：无化学元数据 | 语料 HF MIT；代码无 LICENSE；PubMed 索引未上传 | 自带 USPTO 语料直接包含 Mol-Instructions 逆合成答案（抽查 3/3）；MMLU-Chem 上 RAG 反降〔核查结论：sanity_only〕 |
| ScholarChemQA | Communications Chemistry 2025 · 2025 · J | — | 选择题 | 基于化学论文的 QA；类别不平衡，含大量无标注数据 | 规则精确匹配 | — | — | 未知 | 未知 | 未知：有大规模无标注池 | 未知 | 期刊标题为 Unveiling the power of language models in chemical research que… |
| ChemLit-QA | AI4Mat NeurIPS 2024 Workshop (Spotlight) (ver… · 2024 · W | — | 开放问答 | >1,000 expert-validated question-answer-context triplets (G… | — | — | — | 未知 | 不允许 | 未知 | 未知 | Workshop tier; no archival venue found; LLM-generated questions |
| ChemTEB (incl. ChemNQ / ChemHotpotQA retrieval) | NeurIPS 2024 ENLSP Workshop (PMLR) (verified) · 2024 · W | — | 其他 | — | — | — | — | 未知 | 不允许 | 未知 | 未知 | Embedding benchmark, workshop tier |
| SPECTRA (chemistry RAG) | ICLR 2027 Conference Submission (under review) · 2027 · UR | — | 开放问答 | 2,007 questions x 6 scenarios x 3 modification types, 8 dom… | — | aggregate accuracy hides trade-offs | — | 未知 | 允许(retrieval-augmente… | possibly; scenario x domain grid gives… | 未知 | Under review. Shows a chemistry RAG benchmark already exists, so that… |
| AskChem-Bench (AskChem claim corpus) | Preprint Jul 2026 · 2026 · P | — | — | 2.4M claims from 147K chemistry papers, each with DOI + quo… | — | GPT-5.5 with AskChem 100% resolvable DOIs vs 88.3% without retrieval | — | 未知 | 允许 | 未知 | 未知 | Preprint |
| ChemisTRAG in-house chemistry QA (built from the retrieval KB) | Rejected ICLR 2026 · 2026 · P | — | 开放问答 | — | — | — | — | 未知 | 不允许 | 不能 | 未发布 | Dataset built from the same KB the system retrieves from ('retrieval… |
| DianShi-RxnDB | Preprint Sep 2026 · 2026 · P | — | 其他 | USPTO + EPO 1976-2025, 24M instances (14.8M qualified) with… | — | 92.95% field accuracy on 1,300 sampled; compared favourably to Pistachio | — | 未知 | 允许 | 能：dated records allow time slicing | 未知 | Open question whether licence allows benchmarking and whether it can… |
| Lit2Vec | Preprint Apr 2026 · 2026 · P | — | 其他 | 582,683 S2ORC chemistry full texts with e5 embeddings | — | — | — | 未知 | 不允许 | 未知 | 未发布 | Internal study corpus; only workflow, schema, metadata and reconstruc… |
| ChemQuests ('Chunk Twice, Embed Once') | Preprint Jun 2025 · 2025 · P | — | 开放问答 | 952 QA over 151 ChemRxiv papers; 41 embedding models | — | Embedding choice dominates; E5/BGE/Nomic strongest | — | 未知 | 不允许 | 未知 | 未知 | Preprint |

### 2.10 计算化学与模拟工作流（42 行：T3 15，A 4，J 5，W 3，UR 2，P 11，未定 2；含审计补充 14）

| 名称 | 会议·年份·级别 | 机构 | 任务形式 | 规模 | 评分方式 | 当前最好成绩 | 人类或上限 | 余量 | 协议是否允许工具 | 能否组成任务流 | 可得性 | 注意事项 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BSCT (PES smoothness metric) | ICML 2026 Poster (regular) · 2026 · T3 | — | 势能面平滑度指标（MLIP 架构） | — | — | — | — | 未知 | 不允许 | 不能 | 未知 | 无 LLM/agent 用途 |
| MLIP compositional generalisation benchmark | NeurIPS 2026 E&D track Poster · 2026 · T3 | — | MLIP 组成泛化 | 4 个组成任务 | — | 基础 MLIP 的 OOD 误差也约为 ID 的 10 倍 | — | 大 | 不允许 | 不能 | 未知 | 对用 MLIP 作验证器的提醒 |
| QM9 / QMugs / OMol25 (pose-bias analysis) | analysed in 'Take Note', ICLR 2026 Poster · 2026 · T3 | — | 数据集取向偏置分析 | — | — | 数据有取向偏置且模型会利用 | — | 未知 | 不允许 | 不能 | 未知 | 评测卫生提醒 |
| QT-Net atomic-environment held-out protocol 「审计补充」 | NeurIPS 2026 main poster · 2026 · T3 | Chalmers University of Techno… | 原子性质的 SOAP 聚类 OOD 评测 | QM9 原子性质 | 数值容差 | — | — | 未知 | 不允许 | 不能 | 开放 | 非 LLM〔审计判定：avoid〕 |
| VisionED electron-density corpus 「审计补充」 | ICML 2026 poster · 2026 · T3 | Hunan University; USTC | 电子密度图预训练语料 | 200 万分子、1,200 万张图 | 数值容差 | 下游最多 +27% | — | 未知 | 不允许 | 不能 | 未知 | 预训练语料；无 arXiv 版〔审计判定：avoid〕 |
| ECHO-Chem (ECHO-Charge / ECHO-Energy) 「审计补充」 | ICLR 2026 poster · 2026 · T3 | University of Pisa | 部分电荷与总能量回归（DFT） | B3LYP/def2-TZVP 标签 | 数值容差 | GNN 长程差距明显 | — | 未知 | 不允许 | 不能 | 未知 | 电子结构代理〔审计判定：avoid〕 |
| OMol_CSH_58k (HELM) 「审计补充」 | ICLR 2026 poster · 2026 · T3 | Meta FAIR; ETH Zurich; MIT | 哈密顿量回归 | 58 种元素、≤150 原子 | 数值容差 | — | — | 未知 | 不允许 | 不能 | 开放 | 电子结构代理〔审计判定：avoid〕 |
| TG80 (ATOM) 「审计补充」 | ICLR 2026 poster · 2026 · T3 | University of Sydney; CSIRO | MD 轨迹 | 80 种化合物、2.5M+ fs | 数值容差 | — | — | 未知 | 不允许 | 不能 | 未知 | 非 agent〔审计判定：avoid〕 |
| OrbEvo RT-TDDFT datasets 「审计补充」 | ICLR 2026 poster · 2026 · T3 | Texas A&M University | 实时 TDDFT 演化 | 5,000 个 QM9 分子 + 1,500 个丙二醛构型 | 数值容差 | — | — | 未知 | 不允许 | 不能 | 开放 | 非 agent〔审计判定：avoid〕 |
| SCFbench 「审计补充」 | ICLR 2026 poster · 2026 · T3 | ByteDance; AMSS CAS; AIR Tsin… | DFT 初猜 | 训练 ≤20 原子，外推到 900 原子 | 数值容差 | SCF 迭代减少 33.3% | — | 未知 | 不允许 | 不能 | 开放 | 加速工具的评测〔审计判定：avoid〕 |
| EDBench 「审计补充」 | NeurIPS 2025 D&B poster · 2025 · T3 | Hunan University; East China … | 电子密度预测 | 330 万分子 | 数值容差 | — | — | 未知 | 不允许 | 不能 | 开放 | 电子结构代理数据〔审计判定：avoid〕 |
| PubChemQH 「审计补充」 | ICLR 2025 Spotlight · 2025 · T3 | Microsoft Research AI for Sci… | 大分子 KS 哈密顿量 | — | 数值容差 | 总能量误差降低 1347 倍 | — | 未知 | 不允许 | 不能 | 未知 | 电子结构代理〔审计判定：avoid〕 |
| ∇²DFT 「审计补充」 | NeurIPS 2024 D&B poster · 2024 · T3 | AIRI (Moscow); Moscow State U… | 量化数据集 + NNP 基准 | 分子数约为 nablaDFT 的 2 倍、构象约 3 倍 | 数值容差 | — | — | 未知 | 不允许 | 不能 | 开放 | NNP 基准；只作 oracle 数据源〔审计判定：avoid〕 |
| QH9 「审计补充」 | NeurIPS 2023 D&B poster · 2023 · T3 | Texas A&M University (DIVE la… | 哈密顿矩阵回归（ML 代理） | 130,831 个几何构型 + MD 轨迹 | 数值容差 | — | — | 未知 | 不允许 | 不能 | 开放 | 无 LLM/agent 协议；至多作廉价 DFT 代理 oracle 的数据源〔审计判定：avoid〕 |
| QM1B 「审计补充」 | NeurIPS 2023 D&B poster · 2023 · T3 | Graphcore; Aarhus University;… | DFT 预训练数据 | 约 10 亿条 DFT 样本 | 数值容差 | — | — | 未知 | 不允许 | 不能 | 开放 | 预训练数据，不是评测集〔审计判定：avoid〕 |
| AutoMat | COLM 2026 · 2026 · A | JHU | 编码 agent 复现计算材料论文结论 | 已发布 74 条声明 / 7 篇论文 | LLM judge | 最佳 53% | — | 大 | 允许 | 不能 | HF gated 且不完整 | 最坏一遍约 51 万核时；5 条涉及蛋白须排除〔核查结论：avoid〕 |
| VASPBench | KDD 2027 (AutoDFT, per arXiv comments) · 2026 · A | — | DFT agent 任务 | 34 个任务 | — | AutoDFT 94.1%（GPT-5.2，未核实） | — | 小 | 允许 | 未知 | 未知 | 随 AutoDFT 方法发布 |
| Simona process-description dataset 「审计补充」 | AAAI 2026 · 2026 · A | — | 文本 → 化工流程模拟 | — | 可执行/oracle 校验 | 收敛率 +31.1% | — | 未知 | 允许 | — | 未知 | 以模拟器为校验器的化工设计案例〔审计判定：case_study〕 |
| UniHam 「审计补充」 | KDD 2026 D&B · 2026 · A | Sun Yat-sen University | SOC 哈密顿量 | 100k+ | 数值容差 | — | — | 未知 | 不允许 | 不能 | 未知 | 电子结构代理〔审计判定：avoid〕 |
| ChemGraph evaluation suite | Communications Chemistry (verified via OpenRe… · 2025 · J | — | 多步工作流 | 13 computational chemistry workflow tasks (ASE, MLIPs, xTB,… | 可执行/oracle 校验 | Small LLMs fine on simple tasks; GPT-4o tested only on the 2 hardest tasks (cos… | — | 小 | 允许 | 不能：13 tasks (Limited) | 开放 | Small suite; GPT-4o tested only on the hardest tasks |
| El Agente Q exercises | Matter 2025 (El Agente Q paper) · 2025 · J | — | 多步工作流 | 6 university-level quantum chemistry exercises + 2 case stu… | — | El Agente Q >87% average task success | — | 小 | 允许 | 不能：too few tasks | 未知 | Rubric-scored; listed under saturation |
| ReactBench-TS (MLIP transition-state search) | Adv. Sci. 12 (2025) · 2025 · J | — | 工具/交互环境 | GSM→TS→IRC workflow on Transition1x | 可执行/oracle 校验 | 未核实 | — | 未知 | 允许 | 不能 | 开放 | CC BY-NC-SA（非商业）；注意与 EMNLP 2026 同名反应图 bench 不同 |
| RGD1 | Sci. Data 10 (2023) · 2023 · J | — | 其他 | ~176k elementary reactions with DFT TSs | 数值容差 | — | — | 未知 | 不允许 | 不能 | 开放 | 物理 oracle，无 agent 接入 |
| Transition1x | Sci. Data 9 (2022) · 2022 · J | — | 其他 | 9.6M DFT points from NEB on 10k reactions | 数值容差 | — | — | 未知 | 不允许 | 不能 | 开放 | 物理 oracle，无 agent 接入 |
| DFT-Agent Bench | NeurIPS 2026 AI4Mat workshop · 2026 · W | — | QE 流程：弛豫、能带、EOS、弹性 | 245 个任务 ID；只公开 100 题诊断切片 | 分级数值规则 + 4 项执行溯源审计 | scaffold：deepseek-v4-pro 0.18→0.40；claude-opus-4-8 0.62→0.59 | — | 部分饱和 | 允许 | 不能 | 仅 100 题切片 | 单次标准差 0.15 大于 agent 间差距〔核查结论：sanity_only（借溯源门控设计）〕 |
| MDGym | NeurIPS 2026 AI4Mat workshop · 2026 · W | IIT Delhi | 分子动力学 agent 任务 | 169 题 | 含人工裁定 | easy 21%，更难 <10% | — | 大 | 允许 | — | 数据未公开（HF 为空占位） | ICLR 2027 投稿状态无法证实〔核查结论：avoid〕 |
| MDCrow task suite | ICLR 2025 AgenticAI workshop (verified, OpenR… · 2025 · W | — | 多步工作流 | 25 MD tasks, 40 tools | 人工 | GPT-4o best, Llama3-405b close (2025) | — | 小 | 允许 | 不能：25 tasks (Limited) | 开放 | Rubric / manual scoring |
| DFTBench (TritonDFT) | P Mar 2026; now ICLR 2027 Conference Submissi… · 2027 · UR | — | 多步工作流 | Quantum ESPRESSO DFT tasks: science expertise, accuracy-cos… | 混合 | n/a in abstract | — | 未知 | 允许 | 不能：expensive QE reruns (Limited) | 开放 | Appears only in the source list; not analysed in the report |
| CompMat-Bench | ICLR 2027 submission · 2026 · UR | Rice | 计算材料科学单步任务 + 工作流 | 94 单步任务（15 篇论文，11 方法族，12 个程序）+ 8 条工作流 | 固定规则 + 数值容差，无 judge | v1.1.0：GPT-6.2 Astra SF 97.9%；WF 100%；中档 DeepSeek V4.1 Flash SF 66.0% | 无 | 前沿饱和；中档模型大 | 允许 | 能：按方法族或程序留出，单族 ≤9 题 | CC BY 4.0；工作流需 VASP 授权 | 参考答案与轨迹全在 GitHub，评测须断网；评分规则审稿期仍在改；偏凝聚态物理〔核查结论：secondary（中档 backbone 的 SF/SR）〕 |
| RTD-Eval / LongChemBench | ICLR 2027 Conference Withdrawn Submission · 2027 · P | — | 多步工作流 | 50 long-horizon computational-chemistry tasks | 混合 | most models inconsistent between trace and report | — | 未知 | 允许 | 未知 | 未知 | withdrawn; backbone 'Qwen3.8-Max' in abstract not verified |
| El Agente Forjador tasks | arXiv preprint · 2026 · P | — | 多步工作流 | 24 tasks: 13 quantum chemistry + 11 quantum dynamics; 5 cod… | 混合 | Forjador beats a direct coding-agent baseline; a stronger agent's forged toolse… | — | 中 | 允许 | 部分：closest chemistry skill-library r… | 未知 | Automated checks + Claude-based judge (0-10 per stage); no negative-t… |
| El Agente Gráfico / Sólido tasks | P Feb 2026 · 2026 · P | — | 工具/交互环境 | Gráfico: 6 quantum chemistry exercises, spectroscopy, MOF d… | — | Gráfico: better than prior multi-agent at about 80% lower cost, more than 4x fa… | — | 未知 | 允许 | 不能：Limited) | 未知 | Task rubrics; Sólido URL https://arxiv.org/abs/2602.17886 |
| ElectrolyteMD-Bench | arXiv 2609.31743 · 2026 · P | — | 多步工作流 | — | — | — | — | 未知 | 允许 | 未知 | 未知 | Not re-checked by the checker. |
| FermiLink figure-reproduction tasks | arXiv preprint · 2026 · P | — | 多步工作流 | 132 figure-reproduction tasks over 44 simulation packages | — | 74 (56.1%) reproduced, 30 (22.7%) high-fidelity (OpenAI Codex provider) | — | 中 | 允许 | 未知 | 未知 | Simulation-package reproduction; chemistry share and scoring method n… |
| INCARBench | P Jun 2026 · 2026 · P | — | 结构/文本生成 | VASP INCAR generation + repair (count n/r) | — | 19 configs; task-critical correctness 'substantially lower' than semantic corre… | — | 中 | 未知 | 能：Adaptable) | 开放 | Failures concentrate on DFT+U, magnetism and correlated materials; sc… |
| Sol27LC | Used in arXiv 2608.11224 (P Jul 2026; venue u… · 2026 · P | — | 多步工作流 | 27 equation-of-state calculations | — | Correct/Partial/Error 22/1/4 -> 25/2/0 with memory; 91.7% of repeated wavefunct… | — | 小 | 允许 | 部分：failure lessons generalize at cry… | 未知 | Rerun protocol mixes memorization and transfer |
| Aitomia benchmark | — · 2025 · P | — | 多步工作流 | — | — | 99.6% on low-autonomy tasks; 70.9% / 45.6% as autonomy rises (via survey 2608.1… | — | 未知 | 未知 | 未知 | 未知 | Authors' own system; numbers via survey |
| AutoMD (MD17) | Task in NovelSeek / InternAgent-1.0, arXiv 25… · 2025 · P | Shanghai AI Lab (InternScienc… | 多步工作流 | — | 可执行/oracle 校验 | InternAgent-1.5 energy MAE 0.114 vs 0.158 (Feb 2026); NovelSeek force-MAE 0.148… | — | 未知 | 允许 | 未知 | 开放 | Report gives the same 0.158 VisNet baseline once as force-MAE and onc… |
| OMol25 | arXiv May 2025 · 2025 · P | — | 其他 | 100M+ wB97M-V/def2-TZVPD calcs, ~83M unique molecular syste… | — | UMA-M best on OMol evals | — | 未知 | 不允许 | 不能：training data | 开放 | — |
| QMBench | P Dec 2025 · 2025 · P | — | 开放问答 | Quantum materials research problems (DFT, symmetry, electro… | LLM judge | — | — | 未知 | 不允许 | 能：Adaptable) | 开放 | LLM-graded free text (per CompMat-Bench) |
| QUEST (558 transitions, multireference agent evaluation) | — · 级别未定 | — | 数值题 | 558 transitions | 数值容差 | Multireference agent: unguided coverage 24.9% (MAE 0.373 eV); decision ladder 4… | — | 大 | 允许 | 未知 | 未知 | Agent results from a preprint (arXiv 2609.13357) |
| SAMPL host-guest sets | — · 级别未定 | — | 多步工作流 | 3 benchmarks | — | MDForge competitive with human experts; novel CB[7] binder Ka ~8e12 M^-1 (NMR) | human experts (competitive) | 未知 | 允许 | 未知 | 未知 | — |

### 2.11 材料（59 行：T3 24，A 12，J 8，W 3，UR 2，P 7，未定 3；含审计补充 24）

| 名称 | 会议·年份·级别 | 机构 | 任务形式 | 规模 | 评分方式 | 当前最好成绩 | 人类或上限 | 余量 | 协议是否允许工具 | 能否组成任务流 | 可得性 | 注意事项 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AtomWorld | ICML 2026 poster · 2026 · T3 | — | CIF 级晶体结构操作 | 10 种动作 × 4 个建模类别 | 可执行检查 | 旋转操作成功率 <12%（最佳模型说法不一：Gemini 2.5 Pro / Claude Opus 4.6） | — | 大 | 不一致（报告互相矛盾） | 可能：留出动作族 | 开放 | 能力探针，不是 campaign |
| LLEMA task suite | ICLR 2026 poster · 2026 · T3 | — | 多目标材料发现（surrogate oracle） | 14 个任务 | surrogate 预测器 | TRACE（UR）hit rate 25.96% vs LLEMA 18.13%；C4（UR）448.33 vs 105.67；E2A（UR）14 中 11 | — | 中 | 允许 | 可能：14 个任务 | — | 已被两篇 ICLR 2027 投稿使用；非 DFT/MLIP |
| MADE | ICML 2026 main poster（PMLR 306）· 2026 · T3 | Oxford / Diffractive | 预算化闭环材料发现（凸包稳定性） | 三/四/五元金属间化合物各 10 体系 × 5 episode，B=50；硫族/卤/氧化物扩展 | MLIP oracle（orb-v3）+ 凸包 0.1 eV/atom；AF/EF 相对随机 | 去 MLIP 的 GPT-5.1 orchestrator AF 6.6 / EF 6.8（最高）；带 MLIP AF 5.4 / EF 6.0；Chemeleon+MLIP AF 6.4 | — | 开放式，无天花板 | 允许 | 能：以化学体系为 campaign，按化学类别或元素数留出 | 代码 MIT；需 MP API key；每 episode 1 张 T4 | MLIP 非 DFT，需抽查；LLM 可能记得 MP-20 外的已知相；episode 之间原协议无记忆〔核查结论：headline（有条件）〕 |
| MOOD | NeurIPS 2026 E&D track Poster · 2026 · T3 | — | GNN 的 OOD 检测（MatBench 上） | 15 检测器 × 4 GNN × 15 种偏移 | — | 所有检测器 AUROC 约 0.5 | — | 大 | 不允许 | 不能 | 未知 | 非 agent |
| OPAL-Bench (Quantitative Assessment of Crystal Structure Prediction) | NeurIPS 2026 E&D track Poster · 2026 · T3 | — | 晶体结构预测评估 | — | — | — | — | 未知 | 不允许 | 不能 | 未知 | 无 agent 用途 |
| STEM2Mat-Bench (from AutoMat) | ICML 2026 Poster (regular) · 2026 · T3 | — | STEM 图像 → 晶体结构 → 性质 | 450+ 样本 | — | AutoMat 胜过 SOTA 模型、工具与闭源 MLLM | — | 未知 | 允许 | 未知 | 未知 | 验证驱动的 agent 测试床 |
| ZeoBench | NeurIPS 2026 Evaluations & Datasets track · 2026 · T3 | — | 全硅沸石的吸附性质表示学习 | 6 个吸附任务 | 数值容差 | 3D 自监督表示最佳 | — | 未知 | 不允许 | 不能：static representation benchmark | 未知 | 非 LLM/agent |
| AET-Bench 「审计补充」 | NeurIPS 2026 E&D poster · 2026 · T3 | Beihang University; Tianjin U… | 原子电子断层重建评测 | 755 个样本 | 混合 | — | — | 未知 | 不允许 | 不能 | 未知 | 成像重建，偏离主线〔审计判定：avoid〕 |
| CH-BatteryGen (Battery Fault) 「审计补充」 | ICLR 2026 poster · 2026 · T3 | China Automotive Engineering … | 电池故障分类与分级 | 1,000 辆 EV（NCM / LFP），4 类故障 × 3 级 | 规则精确匹配 | F1 0.928 / 0.881 | — | 小 | 不允许 | 不能 | 开放 | 非化学推理〔审计判定：avoid〕 |
| Materials-HAM-SOC (NextHAM) 「审计补充」 | ICLR 2026 poster · 2026 · T3 | USTC; Institute of AI, Hefei … | 含 SOC 的材料哈密顿量 | 17,000 个结构、60+ 元素 | 数值容差 | 亚 μeV 级 | — | 未知 | 不允许 | 不能 | 未知 | 电子结构代理〔审计判定：avoid〕 |
| ExpertLongBench T3 MaterialSEG 「审计补充」 | ICLR 2026 poster · 2026 · T3 | University of Michigan; CMU; … | 无机合成配方解释生成 | 50 例 | LLM judge | 全基准最佳 Gemini-2.5-Pro CLEAR F1 33.4 | — | 大 | 不允许 | 不能：仅 50 例 | 未知 | 规模很小，LLM judge；可作催化剂制备知识的辅助检查〔审计判定：secondary〕 |
| MLIP Arena | NeurIPS 2025 D&B spotlight (also AI4Mat-ICLR-… · 2025 · T3 | — | MLIP 物理一致性测试平台 | — | 可执行/oracle 校验 | — | — | 未知 | 不允许 | 不能：MLIP physical-behaviour benchmark | 开放 | 用于论证 MLIP 选择 |
| CSP benchmark fixes (carbon-24 dedup, polymorph splits, METRe / cRMSE) 「审计补充」 | NeurIPS 2025 D&B poster · 2025 · T3 | NYU; University of Minnesota;… | 晶体结构生成评测修正 | 修订后的数据集与划分 | 混合 | — | — | 未知 | 不允许 | 不能 | 开放 | 修正 CSP 评测，非 agent〔审计判定：avoid〕 |
| GeoMix electrolyte benchmarks (CALiSol / DiffMix) 「审计补充」 | NeurIPS 2025 main poster · 2025 · T3 | Renmin University of China; T… | 电解液混合物电导率回归 | 两个增强的电解液数据集 | 数值容差 | — | — | 未知 | 不允许 | 不能 | 未知 | 非 LLM〔审计判定：avoid〕 |
| PolyBench (PolyConf) 「审计补充」 | ICML 2025 poster · 2025 · T3 | Westlake University; DP Techn… | 聚合物 3D 构象生成 | 5 万余个 MD 构象 | — | PolyConf 最优（自报） | — | 未知 | 不允许 | 不能 | 开放 | 生成任务，非 agent〔审计判定：avoid〕 |
| ECD (charge density) 「审计补充」 | ICLR 2025 Oral · 2025 · T3 | Sun Yat-sen University; North… | 晶体电荷密度 | 140,646 个 PBE + 7,147 个 HSE 晶体 | 数值容差 | — | — | 未知 | 不允许 | 不能 | 开放 | 电子结构代理〔审计判定：avoid〕 |
| SuperCon3D 「审计补充」 | NeurIPS 2024 D&B poster · 2024 · T3 | Sun Yat-sen University; Tsing… | 超导体结构 → 实验 Tc | 晶体结构 + 实验 Tc | 数值容差 | — | — | 未知 | 不允许 | 不能 | 未知 | 凝聚态性质；arXiv 未找到〔审计判定：avoid〕 |
| MKG (Materials Knowledge Graph) 「审计补充」 | NeurIPS 2024 main poster · 2024 · T3 | UNSW Sydney; City University … | 材料文献知识图谱 + 链接预测 | 162,605 节点、731,772 边 | 混合 | — | — | 未知 | 不允许 | 不能 | 未知 | 资源而非 QA；可作主动检索的结构化底座〔审计判定：secondary〕 |
| GMTNet crystal-tensor dataset 「审计补充」 | ICML 2024 poster · 2024 · T3 | Texas A&M University | 晶体张量（介电 / 压电 / 弹性）回归 | 2/3/4 阶张量，条目数未述 | — | GMTNet 最优（自报） | — | 未知 | 不允许 | 不能 | 未知 | 纯 GNN 回归〔审计判定：avoid〕 |
| Metallic-glass energy-barrier dataset (SymGNN) 「审计补充」 | ICML 2024 poster · 2024 · T3 | UCLA | 逐原子能垒回归 | Cu-Zr MD 样本 + ARTn 能垒 | — | 推理时间约 41 天 → <1 秒 | — | 未知 | 不允许 | 不能 | 未知 | 纯 GNN〔审计判定：avoid〕 |
| Nanomaterial Morphology Prediction dataset 「审计补充」 | ICML 2024 poster · 2024 · T3 | ITMO University; D ONE AG | 湿实验合成条件 → 形貌 / 尺寸 | 215 次 CaCO3 合成 + SEM 图像 | 规则精确匹配 | GPT-4 few-shot 形貌 0.81；经典 ML 形貌 0.80 | — | 中 | 不允许 | 不能：215 条、单一体系 | 开放 | 审计补充中唯一来自真实湿实验合成且有 LLM 基线的条目；样本小，只作案例〔审计判定：case_study〕 |
| BatteryML 「审计补充」 | ICLR 2024 Spotlight · 2024 · T3 | Microsoft Research; Tsinghua;… | 电池退化统一平台 | — | 数值容差 | — | — | 未知 | 不允许 | 不能 | 开放 | 时序回归，非化学推理〔审计判定：avoid〕 |
| MLFF semiconductor benchmark (SiN / HfO2) 「审计补充」 | NeurIPS 2023 D&B poster · 2023 · T3 | Samsung Advanced Institute of… | MLFF 精度评测 | 2 个 DFT 数据集、10 个 MLFF、6 个指标 | 数值容差 | — | — | 未知 | 不允许 | 不能 | 未知 | 势函数精度评测，无 LLM 协议；arXiv 未找到〔审计判定：avoid〕 |
| M²Hub 「审计补充」 | NeurIPS 2023 D&B poster · 2023 · T3 | Cornell; Harvard; UC Berkeley… | 材料 GNN 工具箱与基准 | 9 个数据集、56 个任务 | 数值容差 | — | — | 未知 | 不允许 | 不能 | 未知 | GNN 工具箱；arXiv 未找到〔审计判定：avoid〕 |
| MatSciBench | KDD 2026 AI for Sciences · 2026 · A（审计更正，原记 arXiv / P） | — | — | — | — | — | — | 未知 | 不允许 | 不能：static QA | 未知 | Desk-rejected at ICLR 2026 |
| MatVQA 「审计补充」 | Findings of ACL 2026 · 2026 · A | — | 材料图像推理（4 类 SPP 任务） | 1,672 题、19 个 MLLM | — | 未饱和 | — | 大 | 不允许 | 不能 | 开放 | 多模态材料表征〔审计判定：secondary〕 |
| OPV2D 「审计补充」 | AAAI 2026 · 2026 · A | — | 有机光伏供体–受体设计 | 2,000 个实验 D-A 对 | 数值容差 | — | — | 未知 | 不允许 | — | 未知 | 案例〔审计判定：case_study〕 |
| MicroEvoEval 「审计补充」 | AAAI 2026 · 2026 · A | — | 微结构演化时空代理 | 4 个任务、14 个模型 | 数值容差 | — | — | 未知 | 不允许 | 不能 | 未知 | 非 LLM〔审计判定：avoid〕 |
| RADII 「审计补充」 | KDD 2026 AI for Sciences · 2026 · A | Texas A&M University 等 | 纳米颗粒生成的尺度外推 | 约 75k 个纳米颗粒 | 数值容差 | — | — | 未知 | 不允许 | 不能 | 未知 | 非 LLM〔审计判定：avoid〕 |
| Matter-of-Fact | EMNLP 2025 (verified) · 2025 · A | — | 材料文献论断验证（时间回测） | 8.4k 条论断 | 规则精确匹配 | RAG + 代码 ≤72%（随机 50%） | — | 大 | 允许 | 能：temporal backtesting orders claim… | 未知 | 时间过滤设计可借鉴 |
| MatCha 「审计补充」 | Findings of EMNLP 2025 · 2025 · A | — | 材料表征图像理解 | 1,500 题、21 个任务 | — | 人机差距大，提示技巧无效 | 有专家对照（数值未在摘要） | 大 | 不允许 | 不能 | 开放 | 多模态〔审计判定：secondary〕 |
| Perovskite-KG / Chat / Reasoning 「审计补充」 | Findings of EMNLP 2025 · 2025 · A | — | 能源材料 KG + 推理题 | KG 23,789 个实体；2,217 道推理题 | — | — | — | 未知 | 不允许 | — | 未知 | 案例〔审计判定：case_study〕 |
| BatteryLife 「审计补充」 | KDD 2025 D&B · 2025 · A | HKUST (Guangzhou) 等 | 电池寿命时序预测 | 16 个数据集、59 种化学体系 | 数值容差 | — | — | 未知 | 不允许 | 不能 | 开放 | 时序〔审计判定：avoid〕 |
| MatSciKB (HoneyComb) | EMNLP 2024 Findings (HoneyComb) · 2024 · A | — | 材料知识库 + ToolHub | — | — | — | — | 未知 | 允许 | 未知 | 未知 | 来源选择设计 |
| ZSEE | Findings of NAACL 2024 · 2024 · A（审计更正，原记 ARR 投稿 / P） | — | 其他 | — | 规则精确匹配 | — | — | 未知 | 不允许 | 不能：static extraction | 未知 | 原记 ARR 投稿；审计核对为 Findings of NAACL 2024（2024.findings-naacl.116） |
| CHILI-3K / CHILI-100K 「审计补充」 | KDD 2024 ADS · 2024 · A | University of Copenhagen 等 | 纳米材料图学习 | >1.83 亿节点 | 混合 | — | — | 未知 | 不允许 | 不能 | 开放 | 非 LLM〔审计判定：avoid〕 |
| ODAC25 | Nature Chem. Eng. 2026 · 2026 · J | fairchem (dataset card) | 数值题 | ~70M DFT calcs, ~15k MOFs, CO2/H2O/N2/O2; PBE+D3 | 数值容差 | UMA best on ODAC OOD (UMA paper) | — | 未知 | 不允许 | 不能：static MOF adsorption data | 开放 | — |
| LLM4Mat-Bench | AI4Mat@NeurIPS 2024 W; Mach. Learn.: Sci. Tec… · 2025 · J | — | 数值题 | — | 混合 | — | — | 未知 | 不允许 | 不能：static | 开放 | — |
| Matbench Discovery | Nat. Mach. Intell. 7, 836-847 (2025) · 2025 · J | — | 数值题 | WBM: 257,487 structures (256,963 after cleaning; 215,488 in… | 数值容差 | F1 ~0.93 (UMA-M-1.1 0.929; eSEN 0.925) | — | 已饱和 | 不允许 | 不能：static leaderboard | 开放 | hull 由 DFT 参考能构建（非自指 oracle 范例） |
| JARVIS-Leaderboard | npj Comput. Mater. 10, 93 (2024) · 2024 · J | NIST | 其他 | many | 混合 | — | — | 未知 | 不允许 | 不能：static | 未知 | Venue resolved by checker; access listed only as 'NIST' |
| MaScQA | Digital Discovery 3, 313-327 (2024) · 2024 · J | — | — | 650 questions | — | — | — | 未知 | 不允许 | 不能：static QA | 未知 | Venue/size resolved by checker |
| ODAC23 | ACS Cent. Sci. 10, 923-941 (2024) · 2024 · J | — | 数值题 | — | 数值容差 | UMA best on ODAC OOD (UMA paper; stated jointly for ODAC23/25) | — | 未知 | 不允许 | 不能：static MOF adsorption data | 开放 | Venue resolved by checker |
| MatBench | npj Comput. Mater. 6, 138 (2020) · 2020 · J | — | 数值题 | 13 property tasks, 312-132k samples | 混合 | Intern-S1 75.0; Intern-S1-Pro 72.8; Intern-S1-mini 61.55 (README) | — | 未知 | 不允许 | 不能：static | 开放 | Intern-S1 paper text vs table inconsistency (75.0 vs 61.6) resolved b… |
| LAMBench | npj Comput. Mater. · J | — | 其他 | — | 混合 | — | — | 未知 | 不允许 | 不能：static | 开放 | Venue verified via OpenReview mirror only |
| MATRIX | AI4Mat-ICLR-2026 · 2026 · W | — | — | — | — | — | — | 未知 | 未知 | 未知 | 未知 | Title and venue only (OpenReview search) |
| MOF-VERIFY (diagnostic benchmark) | NeurIPS 2026 XAI4Science + AI4Mat workshops;… · 2026 · W | — | — | — | — | — | — | 未知 | 允许(closed-book, retri… | 未知 | 未知 | Workshop. |
| MatText | AI4Mat Vienna 2024 oral; ICLR 2025 submission… · 2024 · W | — | 其他 | — | — | — | — | 未知 | 不允许 | 不能：static | 开放 | arXiv 2406.17295 later retitled (corrected by checker) |
| MatGym | ICLR 2027 submission · 2026 · UR | — | 材料发现与可复现合成环境 | — | — | 含跨 campaign 记忆研究 | — | — | 允许 | 能 | — | 在审 |
| MatMicroBench: Realistic Agentic Materials Microstructure Characterization | ICLR 2027 submission (under review) · 2027 · UR | — | 多步工作流 | 64 instances (SEM/EBSD long-horizon analysis) | — | — | — | 未知 | 允许 | 未知 | 未知 | — |
| MatScope / MatEvoBench-20 | arXiv 2611.12014 · 2026 · P | — | — | 200 + 20 tasks; 11 model deployments | — | — | — | 未知 | 未知 | 能：forecasts are revised as observat… | 未知 | Alloys; preprint. |
| MatToolBench | P Sep 2026 · 2026 · P | — | 工具/交互环境 | 204 tasks, 10 tools (OriginPro, Materials Project, Jade, ..… | 混合 | Best 25% GUI, 45% code (2026) | — | 大 | 允许 | 部分：Limited-adaptable; VM) | 开放 | Automatic sub-criteria (GUI F1 0.98) + multimodal judge for figures |
| Simulated ALD process-optimisation environment | arXiv 2601.09980 (Jan 2026) · 2026 · P | Yanguas-Gil | 预算化优化 | simulated ALD tool; agent must find optimal dose times with… | 可执行/oracle 校验 | o3 and GPT-5 agents consistently succeed, with significant run-to-run variabili… | — | 未知 | 未知 | 未知 | 未知 | Single-campaign simulation |
| Structured Synthesis KB (PIRAG-LM) | Preprint Aug 2026 (2608.25392) · 2026 · P | — | 其他 | Route-level records for 13,820 synthesized inorganic crysta… | — | Synthesis-method accuracy 91.4% with retrieval vs 72.1% LLM alone | — | 未知 | 不允许 | 未知 | 未知 | Preprint |
| LeMat-Synth | Preprint Oct 2025 · 2025 · P | — | 其他 | 58K synthesis procedures from 81K open-access papers | — | — | — | 未知 | 不允许 | 未知 | 未知 | — |
| MatTools | P May 2025 (venue unverified; not in ICLR/ICM… · 2025 · P | — | 工具/交互环境 | 69,225 pymatgen QA + 49 real-world tool-use code tasks (138… | 混合 | Real-world subset: GPT-5.2 44.2% bare -> 75.4% after three memory rounds; GPT-5… | — | 中 | 允许 | 能：49 tasks, Adaptable) but already… | 开放 | Headroom shrinking fast once memory is added; rerun gains mix memoriz… |
| OMat24 | arXiv Oct 2024 · 2024 · P | — | 其他 | Over 110 million DFT calculations; PBE/PBE+U | — | eSEN/UMA trained on it | — | 未知 | 不允许 | 不能：training data | 开放 | Size corrected by checker (earlier 1.07M + 1.02M was a card sub-listi… |
| Materials Project / OPTIMADE | — · 级别未定 | — | 其他 | — | — | — | — | 未知 | 允许 | 未知 | 未知 | — |
| Open Materials Guide | — · 级别未定 | — | 结构/文本生成 | — | — | — | — | 未知 | 未知 | 未知 | 未知 | Synthesis-planning set used by SciMem; venue not stated. |
| Polymer property prediction (DeepEvolve task) | — · 级别未定 | — | — | — | — | DeepEvolve: listed among its 9 science tasks (number not given) | — | 未知 | 未知 | 未知 | 未知 | Few details in the report |

### 2.12 催化与表面化学（36 行：T3 8，A 2，J 8，W 3，UR 2，P 13；含审计补充 6）

| 名称 | 会议·年份·级别 | 机构 | 任务形式 | 规模 | 评分方式 | 当前最好成绩 | 人类或上限 | 余量 | 协议是否允许工具 | 能否组成任务流 | 可得性 | 注意事项 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| CatalystBench | ICLR 2026 poster · 2026 · T3 | — | 催化：抽取、分类、性质回归、QA | 8 任务 / 26,911 样本（如合成抽取 6,612、吸附预测 3,000） | 混合（ACC、R²；QA 由 GPT-4o 生成） | GPT-4.1 ME 0.98（饱和）、AP R² 0.61；微调 CatalystLLM AP R² 0.81 | — | 抽取已饱和；回归中等 | 不允许 | 部分：子任务可切，但多为抽取/回归 | 摘要称 will release，发布未确认 | 偏 CO2RR；审稿 4/6/6/8；规模字段报告内部有矛盾 |
| MaterialsSaddles | NeurIPS 2026 E&D track Poster · 2026 · T3 | — | 过渡态数据（含催化表面） | 32M 个 MLFF 计算的过渡态 | — | — | — | 未知 | 不允许 | 不能 | 未知 | MLFF 计算而非 DFT；可作催化案例的数据源 |
| MaterialsPilot task set 「审计补充」 | NeurIPS 2026 main poster · 2026 · T3 | Hong Kong PolyU; MBZUAI; Univ… | 语言 → 复杂原子结构构建（活性位、异质界面），带执行反馈 | 4 类任务、7 个 backbone | 可执行/oracle 校验 | 完全成功率 22.0% → 66.4%（MaterialsPilot） | — | 中 | 允许 | 不能 | 开放 | 方法论文自带、未命名的任务集；可作催化案例的结构构建环节〔审计判定：case_study〕 |
| OSDA Agent evaluation data (zeolite OSDA database + Jensen dataset) | ICLR 2025 Spotlight · 2025 · T3 | — | 沸石 OSDA 设计（LLM + 计算化学工具） | 未述 | — | validity 1.000 vs 0.440 / 0.471（checker 未复核） | — | 未知 | 允许 | 未知 | 未知 | 审稿人质疑数据多样性 |
| KinFormer kinetic-equation data 「审计补充」 | ICLR 2025 poster · 2025 · T3 | Shanghai Jiao Tong University | 动力学符号回归（浓度 → 速率方程） | 20 类催化有机反应（规模未述） | 混合 | KinFormer 优于经典 DSR，含域外评测 | — | 未知 | 不允许 | 部分：按反应类别做速率律迁移流 | 未知 | 数据是否公开未核；可作速率律 / 机理记忆的定律发现案例〔审计判定：case_study〕 |
| ChemReasoner catalyst-discovery setting | ICML 2024 · 2024 · T3 | PNNL | LLM 规划 + GNN 奖励的催化剂假设搜索 | 145 条 query（OpenCatalyst 86 / BioFuels 39 / CO2→甲醇乙醇 20） | GNN 吸附能与能垒奖励（无真值） | GPT-4 Planner 奖励 2.36 / 4.15 / 0.01；CO2 转化上 Expert 胜 Planner | 专家描述符筛选作对照 | 无真值，无法定义 | 允许 | 部分：3 个 query 族可留出 | 开放 | 作者承认 DFT 与 GNN 奖励有时显著分歧；无预算核算 |
| MARCEL (Drugs-75K / Kraken / EE / BDE) 「审计补充」 | ICLR 2024 poster · 2024 · T3 | UCLA; MIT; CMU; Cornell | 构象系综性质回归（含配体与催化剂级目标） | Kraken 1,552 个膦配体；EE 872 对 Rh 催化剂–底物；BDE 5,915 个 ML1L2 催化剂；另有 Drugs-75K | 数值容差 | 构象系综普遍提升（MAE，未逐项核数） | — | 未知 | 不允许 | 部分：4 个数据集 × 9 个目标，可按催化体系分组 | 开放 | GNN 基准，非 agent 协议；EE 由 Q2MM 力场算出、BDE 构象由 Open Babel 生成；可作 pool 模式催化剂选择的查表 oracle〔审计判定：case_study〕 |
| Bulk-catalyst Kohn-Sham charge-density dataset 「审计补充」 | NeurIPS 2023 main poster · 2023 · T3 | University of Maryland, Colle… | 体相催化剂电荷密度预测（组合泛化） | 二元 / 三元体相催化剂 | 数值容差 | — | — | 未知 | 不允许 | 不能 | 未知 | DFT 加速代理，非 agent 评测〔审计判定：avoid〕 |
| CITE 「审计补充」 | ACL 2026 · 2026 · A | — | 催化文献异构图：节点分类与链接预测 | 438K 节点、1.2M 边 | 规则精确匹配 | — | — | 未知 | 不允许 | — | 开放 | 图学习基准，不考化学求解；可作催化检索 / 引用图记忆底座〔审计判定：case_study〕 |
| ZeoAgent setting 「审计补充」 | Findings of EMNLP 2026 · 2026 · A | — | 沸石合成配方（OSDA、凝胶组成、晶化条件）生成 + 校验修复 | 规模未述 | 可执行/oracle 校验 | RDKit 可解析 99.7%（Qwen3-8B 81.7%）；repair pass@5 68.3% → 72.0% | — | 未知 | 允许 | 能：逐配方迭代、先例检索、错误码回传 | 未知 | 方法论文的评测设置；有效性 ≠ 实验成功；数据与脚本是否开放未说明〔审计判定：case_study〕 |
| MASTER target-window task | npj Comput. Mater. 12, 309 (2026) · 2026 · J | LANL | 预算化优化 | CO on Cu(100) with TM adatoms and on M-N-C; 4 target E_ads… | 可执行/oracle 校验 | MASTER: up to 90% fewer simulations than heuristic/random | — | 未知 | 允许 | 能：windows of controlled difficulty… | 未知 | Uses real DFT (VASP), expensive; needs re-instantiation on tabulated… |
| CatBench | Cell Rep. Phys. Sci. 6, 102968 (Dec 2025) · 2025 · J | — | 数值题 | Catalysis-Hub-derived DFT references: adsorption, surface,… | 数值容差 | leaderboard at catbench.org not readable (dynamic page) | — | 小 | 不允许 | 不能：static MLIP benchmark | 开放 | Leaderboard values unread; report groups it with near-saturated MLIP… |
| OC20NEB (CatTSunami) | ACS Catal. · 2025 · J | Meta FAIR 相关 | 表面反应能垒（NEB） | 932 条 DFT NEB | DFT 能垒误差 | MLIP 91% 落在 0.1 eV 内，加速 28× | — | 中 | 允许 | 可能 | 开放 | 尚无 LLM agent 使用 |
| OC20-Dense / AdsorbML | npj Comput. Mater. 9 · 2023 · J | Meta FAIR / CMU | 吸附构型全局最小搜索（可做 pool 模式预算搜索） | 约 1,000 体系 / 85,658 构型（DFT 弛豫能） | DFT 精确计分（pool 模式零 DFT 成本） | ML-only：UMA-M-1.1 72.25%、UMA-S-1.2 66.19%；+DFT 单点 87.36%（约 2000× 加速） | — | 中（agent 版无人做） | 允许 | 能：ID → OOD-ads → OOD-cat → OOD-both | 开放（fairchem） | UMA 权重 gated；oc20 任务非自旋极化，Fe/Co/Ni 有保真度缺口（AQCat25） |
| OC22 | ACS Catal. 13, 3066-3084 (2023) · 2023 · J | fairchem (dataset card) | 数值题 | 62,331 DFT relaxations (~9.85M single points) on oxide surf… | 数值容差 | not stated (UMA-1.2 oc22 task listed) | — | 未知 | 不允许 | 部分：usable as an oxide OOD family thr… | 开放 | Different level of theory (PBE+U) from OC20 (RPBE); size corrected by… |
| OC20 | ACS Catal. 11, 6059-6072 (2021) · 2021 · J | fairchem (dataset card) | 数值题 | 1,281,040 DFT relaxations (~264.9M single points); 55 eleme… | 数值容差 | UMA total-energy models: ~80% lower adsorption-energy error than prior SOTA on… | — | 小 | 不允许 | 部分：ID/OOD-ads/OOD-cat/OOD-both split… | 开放 | Scout's 133M/460K figures were task-split sizes (corrected by checker… |
| Catalysis-Hub | Sci. Data 6, 75 (2019) · 2019 · J | SUNCAT-Center (per GitHub URL) | 其他 | Published surface reaction energies and barriers from many… | — | — | — | 未知 | 不允许 | 未知：database lookup, not a task set | 开放 | Mixed functionals; CatHub API answers only requests carrying an API k… |
| CatScore | Digital Discovery · J | — | — | — | — | — | — | 未知 | 未知 | 未知 | 未知 | Verified via mirror only; no details in report |
| CatAgent bimetallic alloy screening | AI4Mat@ICLR 2026 · 2026 · W | — | 预算化优化 | — | 可执行/oracle 校验 | up to 9.65x discovery rate vs adsorbate-specific random (13 LLMs) | — | 未知 | 允许 | 未知 | 未知 | Details beyond abstract not accessible |
| HEAgent HEA-ORR space | AI4Mat-NeurIPS-2026 · 2026 · W | — | 预算化优化 | quinary space over 15 elements; restricted IrPdPtRhRu space… | 可执行/oracle 校验 | HEAgent mean best Pt(111)-normalised activity 4.64; +21% vs BO, +62% vs random;… | — | 未知 | 允许 | 不能：single task family | 未知 | Activity model details not in abstract |
| Homogeneous catalyst design study (6 catalytic systems) | AI4Mat-NeurIPS 2026 workshop · 2026 · W | — | 预算化优化 | 6 catalytic systems; closed loops (generative + LLM, LLM-on… | — | Qualitative: LLMs fail on multi-catalyst relays, dual photoredox and single-ele… | — | 未知 | 允许 | 未知 | 未知 | Workshop paper; no quantitative score in report |
| CataDesignQR (CataPath) | ICLR 2027 submission · 2026 · UR | — | CO2RR 电催化剂与 OSDA 设计 | — | 专家偏好奖励模型 | 匹配预算增益 +0.03（审稿人评 modest） | — | — | 允许 | — | 是否开放未知 | 只属一篇在审论文 |
| Discovery Certification Protocol: virtual catalyst audit | ICLR 2027 submission (verified OR) · 2027 · UR | — | 其他 | — | — | — | — | 未知 | 未知 | 未知 | 未知 | Audit protocol rather than a task benchmark; details not in report |
| AA20 (adsorption) | Adsorb-Agent / AdsMind 自建集 · 2026 · P | — | 吸附构型搜索 | 20 个吸附体系 | MLIP 弛豫能 | AdsMind 100%（每例 4.11 次 MLFF 弛豫）；Adsorb-Agent 83.7% | — | 已饱和 | 允许 | 不能 | — | AdsMind 的 VASP 审计发现 Adsorb-Agent 吸附能符号错误〔核查结论：avoid〕 |
| Autonomous Science Bench (ASB) | arXiv 2026-10 · 2026 · P | — | DBTL 闭环 campaign | 6 个 campaign，其中 4 个化学/材料（2 个催化） | — | 最佳 72%（GPT-6 Astra / Codex），每配置 $6.91–190.22 | — | 中 | 允许 | 只测 campaign 内学习 | — | 不测跨 campaign 迁移 |
| Catalyst-Agent campaigns (ORR / NRR / CO2RR) | arXiv Mar 2026 (v3 Jul 2026) · 2026 · P | CMU | 预算化优化 | 3 reaction campaigns | 可执行/oracle 校验 | 1.40-3.41 trials per successful material (GPT-5.2 in Codex CLI); random 13.3% /… | — | 未知 | 允许 | 部分：three reactions, but success is t… | 未知 | No ground-truth benchmark; no BO/GFlowNet comparison |
| CataTQA | ICLR 2026 desk-rejected submission · 2026 · P | — | 工具/交互环境 | automated dataset + 4 tools over heterogeneous-catalysis ta… | — | — | — | 未知 | 允许 | 不能：static | 开放 | Desk-rejected; GitHub per abstract |
| CatDT evaluations | arXiv 2606.05050 · 2026 · P | — | 多步工作流 | 600 catalytic surfaces; 7 gas-solid benchmarks | 可执行/oracle 校验 | Predictions within 0.5-2x of experiment; barrier-calculation success 41% -> 84%… | — | 未知 | 允许 | 未知：600 surfaces processed by a learn… | 未知 | No public benchmark/ablation protocol; details not read |
| MatHarness Cu-Zn segregation case study (methanol-synthesis catalysis) | arXiv preprint · 2026 · P | — | 多步工作流 | 1 open-ended case study; 171 MLIP prescreens + 50 DFT relax… | — | Plan revised 6 times; auditor overturned 1 claim (qualitative) | — | 未知 | 允许 | 不能：single case study, no cross-task… | 未知 | No quantitative benchmark; expensive compute |
| MXene catalysis benchmark | CoRR 2026 · 2026 · P | — | 数值题 | Ti2CTy MXenes: 50k train + 10k test DFT + 1k larger OOD sys… | 数值容差 | ~10 meV/A forces, ~1 meV/atom (EqV2, MACE, MatRIS, UPET) | — | 小 | 不允许 | 不能：static MLIP benchmark | 开放 | Numbers not re-checked by the checker |
| OCD-GMAE62 (adsorption) | AdsMind 集 · 2026 · P | — | 吸附构型搜索 | 62 例 | MLIP 弛豫能 | AdsMind 98.8%（单次无闭环 89.5%） | — | 已饱和 | 允许 | 不能 | — | 只适合案例〔核查结论：avoid〕 |
| PdO acidic-OER HTE data | arXiv 2609.30133 (Sep 2026) · 2026 · P | Jenewein et al. | 其他 | — | — | — | — | 未知 | 未知 | 未知 | 未知 | Real HTE campaign data from a paper, not a packaged benchmark |
| AQCat25 | arXiv 2510.22938 (Oct 2025) · 2025 · P | SandboxAQ | 其他 | 13.5M spin-polarised and/or higher-fidelity DFT single poin… | 数值容差 | joint training avoids catastrophic forgetting of OC20 | — | 未知 | 不允许 | 不能：MLIP training data | 需申请 | CC-BY-NC-SA-4.0 (non-commercial), gated on HF |
| OC20-mAds | introduced in the UMA paper (2025) · 2025 · P | fairchem (dataset card) | 其他 | 21.8M structures, up to 5 adsorbates (multi-adsorbate, cove… | — | — | — | 未知 | 不允许 | 不能：training data only | 开放 | Tier written as 'P / T3-paper (verified via docs)' in the report |
| OC25 | arXiv 2509.17862 v1 (Sep 2025) · 2025 · P | fairchem (dataset card) | 数值题 | 7,801,261 DFT calcs, 1,511,270 explicit-solvent environment… | 数值容差 | not stated (UMA-1.2 oc25 task) | — | 未知 | 不允许 | 部分：solid-liquid interface family; la… | 开放 | v2 (Jun 2026) retitled to CO dimerization at electrified Cu interface… |
| OCx24 | arXiv 2024 · 2024 · P | — | 实验 + 描述符的催化活性排序 | 572 样品 / 179 个实验目标；描述符 19,406 材料 × 6 吸附物 | 排序 / R² | HER LOCO R² 0.59，CO2RR 更弱 | — | 大 | — | 能：LOCO 划分 | 开放 | 唯一公开的实验 + 描述符催化数据集；无 LLM agent |

### 2.13 实验协议与实验室自动化（19 行：T3 7，A 4，J 1，UR 3，P 3，未定 1；含审计补充 3）

| 名称 | 会议·年份·级别 | 机构 | 任务形式 | 规模 | 评分方式 | 当前最好成绩 | 人类或上限 | 余量 | 协议是否允许工具 | 能否组成任务流 | 可得性 | 注意事项 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BEAKER | NeurIPS 2026 E&D spotlight · 2026 · T3 | — | 自驱动化学实验室的图像/视频 QA | 1,000 题 / 11 种类型 | 规则匹配 | 28 个模型（分数未给） | — | 大 | 不允许 | 不能 | — | 多模态具身，不在推理主线 |
| ExpVid | ICLR 2026 poster (OpenReview bj0ahFM4P0) · 2026 · T3 | OpenGVLab (Y. Qiao, L. Wang,… | 湿实验视频理解（感知/流程/推理） | 同行评审视频出版物 | — | 19 个 MLLM 被评测（数字未提取） | — | 未知 | 不允许 | 未知：报告未述 | 开放 | 视频模态 |
| ProSearch | NeurIPS 2026（track 未确认）· 2026 · T3 | — | 多约束实验协议检索 | 1,515 条查询 / 6 个实验科学领域 | nDCG@10 | 最佳检索器 0.290，rerank 后 0.474 | — | 大 | 检索 | 可能：按领域 | — | 不只化学；联合约束绑定是主要失败 |
| Thoth / SciRecipe | ICLR 2026 (OpenReview 5BRMteyNOp) · 2026 · T3 | SH Lab co-authors (aff ~) | 实验协议生成 | — | — | — | — | 未知 | 未知 | 未知 | 未知 | 只见于来源列表，挨着生物协议条目，范围待核 |
| NanoAssemblyGym 「审计补充」 | ICML 2026 poster · 2026 · T3 | Technische Universität Graz; … | STM 分子操纵仿真（Gymnasium） | — | 可执行/oracle 校验 | 定性 | — | 未知 | 允许 | 不能 | 未知 | 低层 RL 控制环境；无 arXiv 版〔审计判定：avoid〕 |
| LabUtopia | NeurIPS 2025 Datasets & Benchmarks (OpenRevie… · 2025 · T3 | SH likely from author list (n… | Isaac Sim 实验室仿真（具身） | 30 个任务 / 5 级 | 可执行/oracle 校验 | L1 ACT/DP 最高 96.7/100；L4 清洗烧杯 ACT 14.0 | — | 大 | 允许 | 能：Adaptable) | 开放 | 具身机器人，偏离推理主线 |
| NoBOOM 「审计补充」 | NeurIPS 2025 D&B poster · 2025 · T3 | RPTU Kaiserslautern; BASF; TU… | 化工过程异常检测（时序） | BASF 生产装置 + 实验室 / 中试装置数据 | 混合 | — | — | 未知 | 不允许 | 不能 | 未知 | 化工过程监测，非化学推理；arXiv 未找到〔审计判定：avoid〕 |
| LLMs as Lab Engineers (troubleshooting 'ChemBench') | Findings of ACL 2026 · 2026 · A（审计更正，原记 ARR 投稿 / UR） | — | 其他 | — | LLM judge | — | — | 未知 | 未知 | 未知 | 未知 | Abstract only: LC-MS troubleshooting with a six-dimension judge-style… |
| ChemActor (R2D / D2A) | ACL 2025 main (2025.acl-long.1183) · 2025 · A | — | 流程文本 ↔ 动作序列 | — | LLM judge | 比基线约 +10% | — | 未知 | 不允许 | 未知 | 开放 | 部分依赖 LLM 'circle review' |
| OpenExp | Findings of ACL 2024 · 2024 · A | — | 反应 → 逐步实验流程 | 274,439 对 | 混合 | ChemActor 约 +10% | — | 大 | 不允许 | 不能 | 开放 | 文本生成指标 |
| ActionIE dataset 「审计补充」 | ACL 2024 · 2024 · A | — | 合成动作抽取 → Python | — | other | — | — | 未知 | 不允许 | 不能 | 未知 | 偏信息抽取〔审计判定：avoid〕 |
| Paragraph2Actions | Nat. Commun. 2020 (from memory; no DBLP recor… · 2020 · J | — | 结构/文本生成 | human-annotated procedures | 规则精确匹配 | transformer encoder-decoder | — | 未知 | 不允许 | 不能 | 开放 | Venue unverified |
| LabCompiler recovery benchmark | ICLR 2027 submission · 2027 · UR | — | 其他 | 4 perturbation types + iGEM errors | 规则精确匹配 | LabCompiler beats frontier LLMs | — | 未知 | 未知 | 未知 | 未知 | Unreviewed; includes iGEM (bio-adjacent) errors |
| ProtoWorld | ICLR 2027 submission · 2027 · UR | — | 开放问答 | 100 Q (40 hard) | 规则精确匹配 | Best 64.7% full, 30.0% hard | — | 大 | 不允许 | 不能：100 items | 未知 | Unreviewed; container volume/content state tracking |
| LabEngine-Chem 'ChemWorld' | ICLR 2027 submission (under review) · 2026 · UR | — | 工具/交互环境 | — | — | — | — | 未知 | 允许 | 未知 | 未知 | Name overlaps with 'ChemWorld: Programmable Chemical Worlds' (arXiv 2… |
| SynBench (inorganic synthesis executability) | ICLR 2027 Conference Withdrawn Submission · 2027 · P | — | 结构/文本生成 | 185 targets | 可执行/oracle 校验 | executable share drops 37-66% from 1st to 10th candidate (16 LLM configs) | — | 未知 | 允许 | 未知 | 未知 | withdrawn |
| BenchBench-Protocol | arXiv 2608.23898 (URL in Sources only) · 2026 · P | — | — | — | — | — | — | 未知 | 未知 | 未知 | 未知 | Listed only in Sources next to bio-protocol items; domain not stated |
| Robotic chemistry-lab stress test | arXiv 2607.23045 · 2026 · P | — | 多步工作流 | 45 workstations exposed as skills; 4,608 trials | 可执行/oracle 校验 | 3.3% of workflows executable overall; best system 28.1% | — | 大 | 允许 | possibly; workflows could be ordered, a… | 未知 | Five rounds of feedback gave local adjustments but no workflow-level… |
| LabBuilder | ICML 2026 (virtual-site URL in Sources) · 2026 · 级别未定 | — | — | — | — | — | — | 未知 | 未知 | 未知 | 未知 | Named only as needing simulators or robot policies; not catalogued |

### 2.14 化学工具使用与交互环境（15 行：T3 2，A 5，UR 1，P 6，未定 1；含审计补充 1）

| 名称 | 会议·年份·级别 | 机构 | 任务形式 | 规模 | 评分方式 | 当前最好成绩 | 人类或上限 | 余量 | 协议是否允许工具 | 能否组成任务流 | 可得性 | 注意事项 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ChemCost | NeurIPS 2026 E&D poster · 2026 · T3 | CMU / Notre Dame / UNC | 给反应定价：实体 grounding、检索、选包规格 | 1,427 反应；冻结快照 2,261 种化学品 / 230,775 条报价 | 25% 相对误差内比例，无 judge | 最强 agent 50.6%（干净输入），加噪声后下降 | 无 | 大 | 需要 | 部分：别名/单位/包装规则可迁移，族结构未述 | 报告标开放；测试集许可未核实 | 审稿人（未核实）称 >90% 任务为单步；可能被读成采购而非化学推理 |
| ChemDiffAgent tool-use benchmark | NeurIPS 2026 poster · 2026 · T3 | ICT-CAS | 化学工具使用，单轮与多轮 | 6 个任务（规模未述） | 混合 | ChemDiffAgent 在等预算下比自回归 agent 高约 20% | — | 未知 | 需要 | 未知 | 开放 | 竞争方自建 bench |
| ChemAmp (formerly ChemHAS) tool-composition tasks | ACL 2026 Findings (verified, arXiv comment) · 2026 · A | — | 化学工具组合 | 未述 | — | — | — | 未知 | 允许 | 能：Adaptable) | 开放 | 方法论文自带评测 |
| ChemEval2 | Findings of EMNLP 2026 (2026.findings-emnlp.1… · 2026 · A | — | 多模态化学任务 + MCP 化学工具 | 2,410 个样本 | 混合 | 过程与结果不一致：工具调用有用但最终合成失败 | — | 中 | 允许 | 可能：principles / spectroscopy / react… | 开放 | 过程 + 结果双评分 |
| SCIPRM70K | KDD 2026 AI for Sciences（Sci-PRM）· 2026 · A（审计更正，原记仅 GitHub / 未定） | Shanghai AI Lab (InternScienc… | 其他 | 17,818 tool-integrated trajectories, 86,314 annotated steps… | — | — | — | 未知 | 允许 | 未知 | 开放 | PRM training data; paper id not found |
| ChemToolAgent evaluation suite ('Tooling or Not Tooling?') | NAACL 2025 Findings (verified, OpenReview) · 2025 · A | — | 化学工具 agent 评测套件 | 约 1,086 题（SMolInstruct 700、MMLU-Chem 70、SciBench 223、GPQA-Chem 93） | 规则精确匹配 | 工具帮专门任务、伤通用题：GPT-4o MMLU-Chem 80.5→71.0 | — | 小 | 允许 | 能：about 1,086 automatically scored… | 开放 | GPT-4o 时代；工具链延续为 ChemMCP |
| SciToolBench 「审计补充」 | EMNLP 2024 · 2024 · A | — | 工具增强科学推理 | 5 个领域（化学来自正文） | 规则精确匹配 | SciAgent-Mistral-7B 高于同尺寸模型 13 点以上 | — | 未知 | 允许 | — | 未知 | 化学占比未复核；2024 年模型〔审计判定：secondary〕 |
| ChemDeduce | ICLR 2027 submission · 2026 · UR | — | 模拟实验室中通过实验识别未知化学品 | 200 种化学品 / 4,800 回合 | 识别准确率 | 23.83–67.33%（8 个 LLM） | — | 大 | 允许 | 能：有状态环境 | — | 已占'主动取证'评测位置 |
| Chem World (property-prediction benchmark) | arXiv 2608.10792 · 2026 · P | — | 可编程隐藏定律的化学世界，可 fork | 52 个生成组合 | — | 尚无 agent 结果 | — | — | 允许 | 能：单定律 world fork 可做负迁移测试 | — | 与 LabEngine-Chem 的 ChemWorld 重名 |
| ChemWorld (programmable chemical worlds) | arXiv 2608.10792 · 2026 · P | — | 可编程隐藏定律的化学世界，可 fork | 52 个生成组合 | — | 尚无 agent 结果 | — | — | 允许 | 能：单定律 world fork 可做负迁移测试 | — | 与 LabEngine-Chem 的 ChemWorld 重名 |
| OpenSciToolBench | arXiv preprint (under review) · 2026 · P | — | 工具/交互环境 | 900 tasks | — | SciToolAgent-Evo claims SOTA (numbers not extracted) | — | 未知 | 允许 | 未知 | 未知 | Introduced by the method's own authors; chemistry share not stated |
| SciSkillBench (CASCADE) | arXiv 2512.23880 v2 · 2026 · P | — | 多步工作流 | 116 materials/chemistry research tasks | 混合 | CASCADE (GPT-5) 93.3% vs 无进化 35.4% | — | 小 | 允许 | 未知 | 未知 | 化学技能 RSI 的最强已发表证据，但不是路线任务 |
| ChemToolBench (CheMatAgent) | Released with CheMatAgent, arXiv 2506.07551 (… · 2025 · P | Shanghai AI Lab (Yuqiang Li,… | 工具/交互环境 | Tool selection and parameter filling over 137 chemistry and… | 规则精确匹配 | One Policy Is Enough (arXiv, Aug 2026): Tool F1 +5.5%, Return F1 +9.6% on Qwen2… | — | 未知 | 允许 | 未知：有 train/dev/test 划分，任务族未述 | 开放 | Venue unverified; scoring described only as automatic |
| SciToolEval | From SciToolAgent (arXiv 2507.20280; venue no… · 2025 · P | — | 工具/交互环境 | — | — | 94% (not in the abstract; not re-checked) | — | 已饱和 | 允许 | 未知 | 未知 | Saturated per its own authors |
| ChemDIRT | — · 级别未定 | — | — | — | — | — | — | 未知 | 未知 | 未知 | 未知 | Listed only in the report's Sources section; content not described in… |

### 2.15 化学假设生成与发现（6 行：T3 3，A 1，W 1，P 1；含审计补充 1）

| 名称 | 会议·年份·级别 | 机构 | 任务形式 | 规模 | 评分方式 | 当前最好成绩 | 人类或上限 | 余量 | 协议是否允许工具 | 能否组成任务流 | 可得性 | 注意事项 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| TOMATO-Star (MOOSE-Star) | ICML 2026 · 2026 · T3 | — | 分解后论文的假设检索 | 108,717 篇分解论文 | — | 复杂度 O(N^k)→O(log N) | — | — | 检索 | — | 开放 | OpenReview 记录未列 SH 机构 |
| MOOSE-Chem / TOMATO-Chem | ICLR 2025 · 2025 · T3 | 上海 AI Lab 等 | 从 2024 年后论文重新发现化学假设（灵感检索） | 51 篇论文（检索库至多 3,000 篇） | LLM / 专家评审 | — | — | — | 检索 | 不能：51 篇 | 开放 | judge 评分，不宜作 headline |
| MOOSE-Chem2 fine-grained hypothesis benchmark | NeurIPS 2025 (verified) · 2025 · T3 | Shanghai AI Lab (MOOSE lineag… | 细粒度化学假设生成 | 51 篇论文的专家细粒度假设 | LLM judge | HHS-3 soft 40.35 / hard 23.04；ChemCrow 12.28 / 7.20 | — | 大 | 未知 | 不能：n=51 | 开放 | LLM judge 作奖励 |
| Materials hypothesis-generation dataset 「审计补充」 | Findings of NAACL 2025 · 2025 · A | — | 目标与约束 → 材料假设 | — | LLM judge | — | — | 未知 | 未知 | — | 未知 | 与催化剂设计同构；LLM 评判，评分弱〔审计判定：secondary〕 |
| MOOSE-Chem3 simulated-feedback environment | NeurIPS 2025 AI4Science workshop poster (Open… · 2025 · W | Shanghai AI Lab (MOOSE lineag… | 预算化优化 | Simulator validated on 124 hypotheses with reported outcomes | 规则精确匹配 | CSX-Rank 15.2 trials vs pre-experiment 28.6 vs uninformed 32.5；模拟器 Spearman ρ 0… | — | 中 | 未知 | 未知：single-campaign learning | 开放 | 模拟器由 LLM 构建；仅 workshop；已改名 'Feedback-Guided In-Context Adaptation for… |
| TOMATO-Chem + HN-NS (MAIL) | arXiv 2608.28315 · 2026 · P | — | 结构/文本生成 | — | 混合 | MAIL best MIOS/MPOS and expert scores (P Aug 2026) | — | 未知 | 未知 | 未知 | 未知 | Only named as an evaluation set of MAIL; contents not described |

### 2.16 含化学子集的跨学科科学 bench（100 行：T3 49，A 19，W 1，UR 4，P 19，未定 8；含审计补充 33）

| 名称 | 会议·年份·级别 | 机构 | 任务形式 | 规模 | 评分方式 | 当前最好成绩 | 人类或上限 | 余量 | 协议是否允许工具 | 能否组成任务流 | 可得性 | 注意事项 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Agent4Sci (Can Frontier Agents Climb Scientific Hills in the Wild?) | NeurIPS 2026 E&D track Poster · 2026 · T3 | — | 20 个科学 ML 任务上的爬坡 | 20 个 bench | — | Claude Opus 平均相对提升 10.4%→20.1%（加插件 skills） | — | 未知 | 允许 | 未知 | 未知 | 增益多为工程技巧 |
| AgentHop | NeurIPS 2026 E&D (verified, E&D page) · 2026 · T3 | — | 引用图上的预算化检索 | 1,011 题，7 工具沙盒 | — | DeepSeek/Kimi 过度检索；Opus 检索多、Sonnet 综合好 | — | 未知 | 允许 | 未知 | 未知 | 非化学专用 |
| AstaBench | ICLR 2026 Oral (verified, arXiv comment + ICL… · 2026 · T3 | allenai | 科研 agent 套件（文献、代码、数据、端到端） | 2,400+ 题，主要是 CS | 混合 | — | — | 大 | 允许 | 能：Adaptable) | 开放 | 化学子集未述 |
| CauSciBench | ICML 2026 Poster (regular) · 2026 · T3 | — | 因果推断 | 300+ 查询 | — | 方法选择是瓶颈 | — | 未知 | 未知 | 未知 | 未知 | 未述化学 |
| ClawBenchPro | NeurIPS 2026 E&D track Poster · 2026 · T3 | — | harness 基准 | 43 领域 / 4 harness / 14 LLM | — | 得分 58–74%；约 1/3 任务全通过 | — | 未知 | 允许 | 未知 | 未知 | 非化学 |
| Frontier-Eng | NeurIPS 2026 poster (title in NeurIPS 2026 li… · 2026 · T3 | — | 工程生成式优化（工业仿真器 + 验证器） | 47 个任务，化学仅 3 个（Summit 仿真） | 数值容差 | RRSI：OOD 17.7→22.0（全集，非化学子集） | — | 大 | 允许 | 能：built for self-evolving agents an… | 未知 | 化学子集只够作 OOD 辅证 |
| MoSciBench | ICLR 2026 Poster · 2026 · T3 | — | 跨模态假设验证 | 88 个任务 / 6 领域 | — | 多模态远难于单模态 | — | 未知 | 未知 | 未知 | 未知 | 化学子集未述 |
| NewtonBench | ICLR 2026 Poster (verified, ICLR 2026 list) · 2026 · T3 | — | 可泛化科学定律发现（交互探查） | — | — | — | — | 未知 | 未知 | 能：Adaptable) | 未知 | 未述化学 |
| PiEvo task suite (NHO, MBO, SPO from PiFlow; TMC) | ICML 2026 (PiEvo) · 2026 · T3 | Westlake | 原理演化的 surrogate 任务 | — | 可执行/oracle 校验 | PiEvo SQ 最高 93.15% | — | 未知 | 未知 | 未知 | 开放 | 非催化 surrogate；PiEvo 数字在 A4 中无法核实 |
| Process-Level Evaluation of LLM Discovery Agents | NeurIPS 2026 E&D track Poster · 2026 · T3 | — | 发现 agent 的过程级评测 | 24 任务 × 4 级 harness × 6 LLM（1,728 条轨迹） | — | harness 效果高度依赖问题 | — | 未知 | 未知 | 未知 | 未知 | harness 消融协议可借鉴 |
| SCHEMA ('Tracing the Cascade') | NeurIPS 2026 Evaluations & Datasets Track (po… · 2026 · T3 | SH Lab-associated (Jing Shao,… | 科学 agent 轨迹的错误传播审计 | — | — | — | — | 未知 | 未知 | 未知：是轨迹审计框架 | 开放 | 可用于记忆卫生评估 |
| SciAgentGym / SciAgentBench | ICML 2026 regular · 2026 · T3 | Fudan | 工具型科学 agent（1,780 工具） | 论文 259 题，化学 81；仓库只放出 131 条，化学 22 | JSON 层级精确匹配 + gpt-4.1 核文本字段 | 化学（带工具）GPT-5 43.8 | — | 大 | 允许 | 部分：按 topic 留出 | 仓库 Apache-2.0，数据未全放 | 题源来自 GPQA、SFE 等公开 QA，污染风险〔核查结论：secondary（待完整数据）〕 |
| ScienceBoard | ICLR 2026 poster · 2026 · T3 | 上海 AI Lab 相关 | 科学软件 GUI agent | 化学 0（Biochem 为 ChimeraX 生物大分子） | VM 状态检查 | Biochem 62.07% | 68.97% | — | 允许 | 不能 | 开放 | 无化学子集〔核查结论：avoid〕 |
| SciNet | ICML 2026 Poster (regular) · 2026 · T3 | — | 2.69 亿论文元数据库上的科研任务 | 8,940 个任务 | — | 关系感知准确率常 <20% | — | 大 | 允许 | 未知 | 未知 | 纯内容检索失败 |
| SciPredict | ICML 2026 · 2026 · T3 | — | 实验结果预测 | 405 题 | — | 模型 14–26% | 人类专家约 20% | 大 | — | 不能 | — | 人类专家约 20%；化学占比未述 |
| SciReas / KRUX | ICML 2026 · 2026 · T3 | — | 科学推理套件 + 知识/推理探针 | 已有 bench 组合 + Pro 子集 | 混合 | 参数知识回忆是瓶颈；上下文外部知识有益 | — | — | 不允许 | 未知 | — | 只部分是化学；支持'检索有用'的论点 |
| SciResearchBench | NeurIPS 2026 E&D (verified, E&D page) · 2026 · T3 | — | 深度/广度科研检索 | — | 规则精确匹配 | 最佳 9.39%（deep）/ 9.31% IoU（wide） | — | 大 | 允许 | 未知 | 未知 | 非化学专用 |
| XDomainBench | ICML 2026 · 2026 · T3 | — | 跨域组合交互任务 | 8,598 会话 / 20 领域 | — | 组合阶数升高出现推理崩溃 | — | 大 | 未知 | 未知 | 未知 | 是否含化学未核实 |
| STEPSTEM (chemistry subset) 「审计补充」 | NeurIPS 2026 main poster · 2026 · T3 | Peking University; Tsinghua U… | 步骤级多模态 STEM 推理 | 283 道研究生水平题 | 混合 | Gemini 3.1 Pro / Claude Opus 4.6 38.29% | — | 大 | 不允许 | 不能 | 未知 | 化学占比未述；规模小〔审计判定：secondary〕 |
| K12-Bench (K12-KGraph) 「审计补充」 | NeurIPS 2026 E&D poster · 2026 · T3 | HUST; CAS Institute of Automa… | K-12 课程认知 | 23,640 题（含化学） | 规则精确匹配 | — | — | 未知 | 不允许 | 不能 | 未知 | 偏易〔审计判定：avoid〕 |
| IndustryCode (Chemical Mfg sector) 「审计补充」 | NeurIPS 2026 E&D Spotlight · 2026 · T3 | Fudan; SJTU; Tsinghua; Nankai… | 工业代码生成 | 579 个子问题 | 可执行/oracle 校验 | — | — | 中 | 不允许 | 不能 | 开放 | 化学只占小部分〔审计判定：avoid〕 |
| SciVideoBench (chemistry) 「审计补充」 | ICML 2026 poster · 2026 · T3 | University of Central Florida… | 实验视频单选 | 1,000 题 / 241 个实验视频 | 规则精确匹配 | Gemini-2.5-Pro 化学 61.82% | 研究生 16.06% | 中 | 不允许 | 不能 | 未知 | 视频模态，偏离主线〔审计判定：avoid〕 |
| InteractScience (chemistry) 「审计补充」 | ICML 2026 poster · 2026 · T3 | Shanghai AI Laboratory; Fudan… | 交互式科学演示代码生成 | 150 题（化学 30 题） | 混合 | 化学属得分较高学科（定性） | — | 未知 | 不允许 | 不能 | 开放 | 测前端编码，非化学能力〔审计判定：avoid〕 |
| EduFrameTrap 「审计补充」 | ICML 2026 Position poster · 2026 · T3 | Technical University of Munich | 辅导对话中的谄媚 | 6 个学科，含化学 | — | 定性 | — | 未知 | 不允许 | 不能 | 未知 | Position 论文；非化学能力〔审计判定：avoid〕 |
| ProfBench (Chemistry PhD subset) 「审计补充」 | ICLR 2026 poster · 2026 · T3 | NVIDIA; University of Washing… | 专业报告 + 专家 rubric | 化学约 20 个任务（全集 80 个任务、7,347 个 rubric 对） | LLM judge | GPT-5 (high) 化学 70.6%（总分 65.9%） | rubric 由化学 PhD 编写 | 中 | 未知 | 不能 | 开放 | LLM judge；可作主动检索报告质量附表〔审计判定：secondary〕 |
| SCI-VerifyBench (chemistry split) 「审计补充」 | ICLR 2026 poster · 2026 · T3 | Shanghai AI Laboratory; Fudan… | 答案等价判定（评 verifier） | 化学 500 例（全集 2,500） | 规则精确匹配 | — | — | 未知 | 不允许 | 不能 | 未知 | 评的是 verifier 而非解题者；可校准记忆准入门〔审计判定：secondary〕 |
| MRMR (chemistry domain) 「审计补充」 | ICLR 2026 poster · 2026 · T3 | Nanyang Technological Univers… | 多模态检索 | 1,435 / 1,502 条查询、23 个领域 | 规则精确匹配 | Qwen3-Embedding + 图像描述最好 | — | 未知 | 不允许 | 不能 | 未知 | 化学只是一个领域〔审计判定：avoid〕 |
| Kaleidoscope (chemistry) 「审计补充」 | ICLR 2026 poster · 2026 · T3 | Cohere For AI community et al. | 多语言选择题 | 20,911 题、18 种语言、14 个科目 | 规则精确匹配 | — | — | 未知 | 不允许 | 不能 | 未知 | 化学子集小〔审计判定：avoid〕 |
| CURIE | ICLR 2025 poster · 2025 · T3 | Google | 科学长文理解 | 6 个领域，无化学 | — | — | — | — | — | — | 开放 | 无化学子集〔核查结论：avoid〕 |
| EMMA (chemistry split) | ICML 2025 · 2025 · T3 | — | 多模态推理（化学切片） | 化学 1,176 题（含 456 道 RDKit 派生计数题） | 规则精确匹配 | MLLM 远低于人类（化学数字未提取） | — | 大 | 未知 | 不能 | 开放 | RDKit 派生部分工具平凡化 |
| LLM-SRBench | ICML 2025 Oral · 2025 · T3 | — | 科学方程发现（含化学） | 化学 36 题（化学 + 材料共 61） | 混合 | 最佳系统符号准确率 31.5% | — | 大 | 允许 | 能：listed as a candidate stream sour… | 开放 | 化学子集小 |
| MLE-bench | ICLR 2025 Oral (verified) · 2025 · T3 | OpenAI (github openai/mle-ben… | Kaggle 竞赛式 ML 工程 | 75 场竞赛，3 场化学/材料 | 可执行/oracle 校验 | AREX-2 81.8（Lite，P） | — | 小 | 允许 | 不能：GPU, 24 h per competition (Limite… | 开放 | 每场 GPU 24 h |
| SciArena / SciArena-Eval | NeurIPS 2025 D&B (verified) · 2025 · T3 | — | 文献问答人类偏好评测 | 47 个模型 / 20k 票 | 人工 | — | — | 未知 | 不允许 | 未知 | 未知 | LLM judge 弱 |
| ScienceAgentBench | ICLR 2025 poster · 2025 · T3 | OSU NLP | 数据驱动科学发现编程任务 | 102 题；Computational Chemistry 20 题，按范围规则仅 10 题（8 材料 + 2 分子） | 任务脚本判成功；出图任务 GPT-4o 打分 | 全集 SAB-Verified：Claude Code (Sonnet-4.6) 45.1；HAL o3 33.33 | — | 大 | 允许 | 不能：化学仅 10 题 | 开放（加密包，禁止再分发） | 论文 SR 为 best-of-3；化学子集只有图 3，无表格数字〔核查结论：sanity_only（审稿人熟悉的锚点）〕 |
| SFE (Scientists' First Exam) | NeurIPS 2025 D&B poster · 2025 · T3 | 上海 AI Lab 相关 | 科学多模态考试 | 化学 285 条 → 范围内 12 任务 180 条 | GPT-4o 0–10 judge | 化学 o3 28.91（2025） | — | 大 | 不允许 | 不能 | 开放 | LLM judge；不是 agent 基准〔核查结论：case_study〕 |
| SuperGPQA (chemistry disciplines) | NeurIPS 2025 D&B · 2025 · T3 | — | 研究生学科选择题（含化学） | 285 个学科 | 规则精确匹配 | DeepSeek-R1 全集 61.82%（化学切片未提取） | — | 中 | 未知 | 不能 | 开放 | 知识型 MCQ |
| BMMR (chemistry subjects) 「审计补充」 | NeurIPS 2025 D&B poster · 2025 · T3 | Fudan University; Shanghai AI… | 双语多模态多学科推理 | 10 万题（Eval 2 万 / Train 8 万）+ BMMR-Verifier | 混合 | o3、Gemini-2.5-Pro 仍有明显余量（定性） | — | 大 | 不允许 | 不能 | 未知 | 上海 AI Lab / ECNU 合作；化学占比未述；带过程 verifier〔审计判定：secondary〕 |
| MMMG (chemistry discipline) 「审计补充」 | NeurIPS 2025 D&B poster · 2025 · T3 | Peking University; Canva; ANU… | 知识图示的文生图 | 4,456 对图文 | 混合 | — | — | 大 | 不允许 | 不能 | 开放 | 生成图像，偏离主线〔审计判定：avoid〕 |
| R-Bench (chemistry / chemical engineering) 「审计补充」 | ICML 2025 poster · 2025 · T3 | Tsinghua-led multi-institutio… | 单选（文本 + 多模态） | R-Bench-T 1,094 题 / R-Bench-M 665 题，108 / 83 个学科 | 规则精确匹配 | o1：T 69.0%、M 53.2%（化学未单列） | — | 中 | 不允许 | 不能 | 开放 | 化学题量小，需自行切子集〔审计判定：secondary〕 |
| SOO-Bench 「审计补充」 | ICLR 2025 poster · 2025 · T3 | East China Normal University;… | 离线优化稳定性 | 多领域任务（含材料） | 数值容差 | — | — | 未知 | 不允许 | 不能 | 开放 | 非化学专门〔审计判定：avoid〕 |
| DiscoveryWorld (Chemistry theme) | NeurIPS 2024 D&B Spotlight · 2024 · T3 | AI2 | 虚拟世界科学发现 | 8 主题中 1 个 Chemistry（3 档难度） | 自动 + 部分 LLM | — | — | — | 允许 | 不能：化学主题在官方训练划分里 | 开放 | 全 120 任务约 $3k–10k〔核查结论：avoid〕 |
| OlympicArena (chemistry) | NeurIPS 2024 D&B · 2024 · T3 | — | 奥赛题（含化学） | 11,163 题 / 62 场奥赛 / 7 领域 | 混合 | 化学部分未提取（2024 模型） | — | 未知 | 未知 | 不能 | 开放 | 做过泄漏检查 |
| SciCode | NeurIPS 2024 D&B poster · 2024 · T3 | — | 科研代码生成，单元测试 | 80 主问题 / 338 子问题；化学 8 + 材料 13 | 单元测试，确定性 | 全集主问题 HAL o3 9.23%；官方榜 o3-mini-low 10.8 | — | 大 | 允许 | 不能：21 个主问题 | Apache-2.0 | SciCode-Verified（ICLR 2027 投稿）称原版低估模型〔核查结论：sanity_only〕 |
| SciInstruct | NeurIPS 2024 D&B · 2024 · T3 | — | 自反思科学指令数据 | — | — | — | — | 未知 | 未知 | 不能：训练资源 | 开放 | 训练资源，不是 bench |
| GeSS 「审计补充」 | NeurIPS 2024 D&B poster · 2024 · T3 | Georgia Tech; UC Santa Barbara | 科学几何深度学习的分布外泛化 | 30 种设定 | 混合 | — | — | 未知 | 不允许 | 不能 | 开放 | GNN OOD 基准，化学只占部分〔审计判定：avoid〕 |
| MMLU-Pro (chemistry category) 「审计补充」 | NeurIPS 2024 D&B Spotlight · 2024 · T3 | University of Waterloo (TIGER… | 10 选 1 选择题 | 化学 1,132 题（全集 12,032） | 规则精确匹配 | —（前沿化学分数未查） | — | 未知 | 不允许 | 不能 | 开放 | 审稿人熟悉的迁移 / 不退化对照臂，不作 headline〔审计判定：secondary〕 |
| MR-Ben (chemistry subset) 「审计补充」 | NeurIPS 2024 main poster · 2024 · T3 | CUHK; Cambridge; Edinburgh; S… | 定位并分析推理链中的首个错误 | 5,975 题（化学占比未述） | 混合 | o1 系列领先，其余差距大（定性） | — | 未知 | 不允许 | 不能 | 未知 | 对应 critic / verifier 模块的单独评测〔审计判定：secondary〕 |
| STEM (VL STEM skills) 「审计补充」 | ICLR 2024 poster · 2024 · T3 | Peking University; Washington… | K-12 视觉语言技能题 | 448 个技能、107 万题 | 规则精确匹配 | 模型平均 54.7%，低于小学生 | 小学生平均成绩（高于模型） | 未知 | 不允许 | 不能 | 未知 | 偏易，化学只是一部分〔审计判定：avoid〕 |
| C-Eval (chemistry subjects) 「审计补充」 | NeurIPS 2023 D&B poster · 2023 · T3 | Shanghai Jiao Tong University… | 选择题 | 化学科目 581 题（224 / 172 / 185） | 规则精确匹配 | — | — | 未知（大概率接近饱和） | 不允许 | 不能 | 开放 | 中文考试回忆题；前沿化学分数未查〔审计判定：avoid〕 |
| ResearchBench | ACL 2026 Findings (aclanthology 2026.findings… · 2026 · A | Shanghai AI Lab (MOOSE lineag… | 灵感检索、假设组合与排序（12 学科含化学） | 化学 113 篇论文 | 混合 | 化学 top-4% hit 48.40（Claude-3.5-Haiku） | — | 中 | 未知 | 能：renewable with new papers; chemis… | 开放 | 正文称检索能力约在 70B 陷入瓶颈 |
| ScienceArena | EMNLP 2026 Main · 2026 · A | — | 近期竞赛（含 IChO 2025–2026、USNCO 2025） | 13 场竞赛 | LLM judge | 顶级模型多场达奖牌等效；化学仍是瓶颈 | — | 中 | 未知 | 不能 | 未知 | 赛后考题抗污染 |
| OMIBench 「审计补充」 | ACL 2026 · 2026 · A | — | 奥赛多图推理 | — | 混合 | Gemini-3-Pro 约 50% | — | 大 | 不允许 | 不能 | 未知 | 化学占比未述〔审计判定：secondary〕 |
| SciVQR 「审计补充」 | Findings of ACL 2026 · 2026 · A | — | 科学多模态推理 | 54 个子领域 | 混合 | — | — | 未知 | 不允许 | 不能 | 开放 | 化学占比小〔审计判定：secondary〕 |
| PaperMind 「审计补充」 | Findings of ACL 2026 · 2026 · A | — | 论文级 agent 推理 | 7 个领域、4 类任务族 | — | — | — | 未知 | 未知 | 不能 | 未知 | 非化学专门〔审计判定：secondary〕 |
| SciCustom 「审计补充」 | ACL 2026 · 2026 · A | — | 按知识单元构造防泄漏评测集 | 在化学上做了实验 | — | — | — | 未知 | 不允许 | — | 未知 | 工具而非固定测试集，可借来构造防泄漏切分〔审计判定：secondary〕 |
| VerifyBench (AAAI 2026) 「审计补充」 | AAAI 2026 · 2026 · A | — | 跨领域推理校验器评测 | 约 4,000 题（数 / 理 / 化 / 生） | 规则精确匹配 | 专用校验器化学准确率 96.48%，召回不足 | — | 未知 | 不允许 | 不能 | 未知 | 与另一同名 VerifyBench 撞名，引用写全标题〔审计判定：secondary〕 |
| MME-SCI 「审计补充」 | AAAI 2026 · 2026 · A | — | 多模态科学题 | 1,019 题 | 规则精确匹配 | o4-mini 化学 36.57% | — | 大 | 不允许 | 不能 | 未知 | 难但小〔审计判定：secondary〕 |
| MDK12-Bench 「审计补充」 | AAAI 2026 · 2026 · A | — | K-12 多学科多模态题 | 141K 实例，带跨年移位 | 规则精确匹配 | — | — | 未知 | 不允许 | 部分：按年份移位 | 未知 | 化学偏易；其年份移位设计可借鉴〔审计判定：secondary〕 |
| MegaScience / TextbookReasoning 「审计补充」 | COLM 2026 · 2026 · A | — | 教材题训练数据 | 65 万题、7 个学科 | 规则精确匹配 | — | — | 未知 | 不允许 | 不能 | 开放 | 训练与防泄漏资源〔审计判定：secondary〕 |
| Latent-structure tasks (In-Context Examples Suppress Scientific Knowledge Recall) 「审计补充」 | COLM 2026 · 2026 · A | — | 潜结构恢复（含化学反应常数） | 60 个任务 | 数值容差 | 上下文示例会压制公式知识 | — | 未知 | 不允许 | — | 未知 | 经验记忆的负对照〔审计判定：secondary〕 |
| Future-research-idea generation dataset 「审计补充」 | EMNLP 2025 · 2025 · A | — | 研究想法生成 | 5 个领域 | 人工 | — | — | 未知 | 未知 | 不能 | 开放 | 人工评价，无法自动评分〔审计判定：avoid〕 |
| SciHorizon 「审计补充」 | KDD 2025 D&B · 2025 · A | — | 科学 LLM 多维评估 | 16 个维度、50+ LLM | 混合 | — | — | 未知 | 不允许 | 不能 | 开放 | 含化学〔审计判定：secondary〕 |
| MMMU-Pro 「审计补充」 | ACL 2025 · 2025 · A | — | MMMU 稳健版 | — | 规则精确匹配 | — | — | 未知 | 不允许 | 不能 | 未知 | 化学子集小（来自原 MMMU）〔审计判定：avoid〕 |
| GPQA (chemistry subset) | COLM 2024 · 2024 · A | NYU 等 | 研究生级选择题（化学子集） | GPQA-Chem 93 题（ChemToolAgent 口径） | 选择题精确匹配 | GPQA-Diamond 全集 SOTA 约 83%（Epoch，2025-05）；InternAgent-1.5 GPQA-Chem 79.57 | 专家基线（原论文） | 小 | 工具反而有害：GPT-4o 40.5→33.8（ChemToolAgent） | 不能 | 开放 | Evo-Memory 中所有记忆方法低于无记忆（0.42–0.46 vs 0.48）；只作负对照〔核查结论：sanity_only（检索/记忆负对照）〕 |
| SciEval | AAAI 2024 · 2024 · A | — | 多学科科学评测（Bloom 层级，含动态子集） | — | 规则精确匹配 | — | — | 小 | 未知 | 未知 | 开放 | — |
| SceMQA 「审计补充」 | ACL 2024 short · 2024 · A | — | 大学入学多模态科学题 | — | 混合 | 最强 MLLM 50–60% | — | 中 | 不允许 | 不能 | 未知 | 化学为四科之一〔审计判定：secondary〕 |
| EXAMS-V 「审计补充」 | ACL 2024 · 2024 · A | — | 多语言考试多模态题 | 20,932 题（化学来自正文） | 规则精确匹配 | — | — | 未知 | 不允许 | 不能 | 未知 | 偏易〔审计判定：avoid〕 |
| ScienceWorld | ScienceWorld EMNLP 2022 (verified); CLIN P Oc… · 2022 · A | — | 小学科学文本环境（含化学混合） | 30 类任务 | — | CLIN 比 Reflexion +23 | — | 中 | 允许 | 能：adaptation + generalization proto… | 开放 | 记忆方法的常用环境；化学浅 |
| BoxingGym | SEA @ NeurIPS 2025 workshop poster (verified,… · 2025 · W | — | 工具/交互环境 | Simulated experimental-design and model-discovery environme… | — | — | — | 中 | 未知 | 能：Adaptable) | 开放 | Scores expected information gain, predictive error, explanation-to-no… |
| SciEngram benchmark | ICLR 2027 submission (under review) · 2027 · UR | — | 开放问答 | 401 questions | — | SciEngram Core 8.87/10 vs BM25 8.65 | — | 未知 | 未知 | 未知 | 未知 | Literature QA; chemistry share not stated. |
| SciXbench | ICLR 2027 submission (withdrawn) · 2027 · UR | — | — | 长程科学问题求解（标题级） | — | — | — | 未知 | 未知 | 未知 | 未知 | 已撤稿 |
| SciCode-Verified | ICLR 2027 Conference Submission · 2026 · UR | — | 结构/文本生成 | — | 可执行/oracle 校验 | — | — | 未知 | 不允许 | 未知 | 未知 | Argues SciCode defects underestimated model ability |
| SciValidityBench (A³-Bench) | ICLR 2027 submission (OR verified); arXiv 261… · 2026 · UR | — | 其他 | 记忆驱动科学推理 2,198 题 / 记忆证据使用有效性 64 TaskSpecs | — | Compiled state (SciStateForge) +9.2 to +18.8 pp over generic event graph; retri… | — | 未知 | 未知 | 未知 | 未知 | Under review; whether chemistry is one of the 6 domains is not stated |
| ASI-Bench | P Aug 2026 · 2026 · P | — | 多步工作流 | 60 project-level tasks, 11 domains incl. chemistry and mate… | — | Avg 50.91 (full guidance) to 26.62 (method self-chosen), 18 configs | — | 大 | 允许 | 不能：expensive (Limited) | 未知 | Validated scorers (type n/r) |
| EurekaBench | P Sep 2026 · 2026 · P | — | 多步工作流 | 26 long-horizon tasks incl. chemistry; 306 insights | 混合 | Agents over-optimize predictive accuracy and fall short on insights | — | 大 | 允许 | 不能：expensive (Limited) | 未知 | Scores constraint following, predictive accuracy, insight yield |
| FrontierScience (chemistry) | arXiv 2601.21165 + OpenAI blog (venue not sta… · 2026 · P | OpenAI | 开放问答 | Gold: 100 Olympiad + 60 Research（其中 20 个化学研究子任务）；HF 预览约 40/… | LLM judge | InternAgent-1.5 (Feb 2026): Research-Chem 22.0, Olympiad chemistry 85.5; Agents… | — | 大 | 未知 | 不能：20 items | 开放 | 大部分题目不公开；GPT-5 judge + rubric≥7/10；“化学是最强学科”在目录标 unverified 而 Note 9… |
| NatureBench | P Jun 2026 · 2026 · P | FrontisAI (GitHub) | 多步工作流 | 90 tasks from Nature-family papers (incl. Nature Materials,… | — | Strongest model beats SOTA on 17.8% of tasks (web search disabled) | — | 大 | 允许 | 不能：expensive (Limited) | 开放 | Beat-SOTA criterion g>0.1; containerized (NatureGym) |
| PhySciBench | P Jun 2026 · 2026 · P | — | 开放问答 | 200 questions: 100 chemistry, 100 physics; 6 workflow categ… | 混合 | Gemini Deep Research 33.5%; DelveAgent reported 41.0% (secondary snippet; abstr… | — | 大 | 允许 | 能：100 chemistry questions, Adaptabl… | 开放 | DelveAgent number from a secondary snippet |
| RecurSciBench | arXiv preprint 2611.32508 (Nov 2026) · 2026 · P | — | 多步工作流 | 58 auto-generated task families (physics, chemistry, earth/… | 可执行/oracle 校验 | 4 RSI systems: Delta* from -3.34% to +2.62%; half of 24 evolved states negative | — | 大 | 允许 | 能：built for RSI with within-type /… | 未知 | Very recent; tasks auto-generated by RecurSciPipe; no scaffold / reac… |
| ResearchClawBench | arXiv 2606.07591 · 2026 · P | 上海 AI Lab | 端到端科研复现 | 40 任务，化学 4 → 范围内 1 | GPT-5.1 多模态评审 + rubric | 化学 Claude Code 9.3；榜单 InnoClaw 2.0 + GPT-5.5 34.89（第 2） | 50 = 与原论文相当 | 大 | 允许 | 不能 | 开放 | rubric judge 已被证明可被 hack〔核查结论：avoid〕 |
| ScienceClaw-Eval | arXiv 2610.08691 (Oct 2026) · 2026 · P | — | 其他 | Sequential streams across 23 disciplines | — | — | — | 未知 | 未知 | 能：measures stream gain, retention,… | 未知 | No chemistry structure in splits |
| Taiyi-Bench | arXiv 2611.12762 (Sage-Taiyi, 9-13 Nov 2026) · 2026 · P | SH Lab (W. Wang … S. Zhang) | 结构/文本生成 | 265 tasks, 50 papers (>= 1 Mar 2026), 10 disciplines, K = 1… | LLM judge | Sage-Taiyi Overall 54.0 (README 53.95) vs AI Scientist-v2 47.9; Novelty 70.5 vs… | — | 中 | 未知 | 不能：static (gap 3) | 未知 | 8 LLM-judged metrics; ideation only; no code in README |
| Terminal-Bench-Science 0.1 | Blog Aug 2026 (no arXiv as of Nov 2026) · 2026 · P | — | 工具/交互环境 | 70 tasks across life, physical, Earth, math and engineering… | 可执行/oracle 校验 | Claude Opus 5 + Claude Code 30.0%; GPT-5.6 Sol + Codex 22.4% | — | 大 | 允许 | 能：Adaptable, Harbor format) | 开放 | Blog release only; chemistry task count unknown |
| TruthInsightBench | P Sep 2026 · 2026 · P | — | 其他 | 40 blind tasks, 10 domains | LLM judge | 4 coding agents plateau at 58.4-60.3/100 | — | 中 | 允许 | 不能：Limited) | 未知 | Fixed LLM judge with 29 artifact-grounded items; chemistry share not… |
| TwinLab-Bench | P Nov 2026 · 2026 · P | — | 多步工作流 | 52 tasks from real lab records: 20 physical sciences (10 ph… | LLM judge | Claude Fable 5.2 45.0; Opus 5.5 40.2; other 15 actor configurations 5.4-31.7 (1… | Expert route replayed in the… | 大 | 允许 | 不能：LLM-judged, 52 tasks (Limited) | 开放 | Only 7 chemistry tasks (3 catalysis-related: micelle catalysis, OER e… |
| ATLAS | arXiv 2511.14366 · 2025 · P | SH Lab ('ATLAS Teams', open-c… | 开放问答 | 798 道开放题，7 个领域；化学 117 | LLM judge | GPT-5-High 42.9（val）；Gemini-2.5-Pro 35.3；o3-High 33.8 | — | 大 | 未知 | 不能：judge 评分、化学 117 题 | 开放 | LLM judge 面板（o4-mini, GPT-OSS-120B）；化学分项准确率只在图中；错误中数值偏差 27.0%、数学错误 16… |
| DeepScholar-Bench | Preprint Aug 2025 · 2025 · P | — | 结构/文本生成 | Related-work generation over live arXiv | — | — | — | 未知 | 允许 | 能：live/rolling | 未知 | — |
| InternBootcamp | arXiv 2508.08636 · 2025 · P | Shanghai AI Lab | 其他 | 1,000+ verifiable tasks incl. 'chemistry formulas' | 可执行/oracle 校验 | — | — | 未知 | 未知 | 未知 | 开放 | Chemistry share small |
| SciEvalKit | arXiv 2512.22334 (Dec 2025-Jan 2026) · 2025 · P | Shanghai AI Lab (OpenCompass… | 其他 | 7 能力 × 6 学科；约 22 个 bench（含 ChemBench (Mirza)、ChemBench4K、LL… | 混合 | No model above 50 on symbolic or above 30 on executable code tasks; Gemini 3 Pr… | — | 中 | 不允许 | 不能：static QA | 开放 | 基于 VLMEvalKit；README 称无模型在方程级操作超 50、端到端可执行代码超 30 |
| SciReasoner benchmark | arXiv 2509.21320 (tech report, v3 Dec 2025) · 2025 · P | Shanghai AI Lab (InternScienc… | 其他 | 103 tasks (SMILES-IUPAC, captioning, ESOL/LIPO, chemical re… | — | Intern-S1-Pro 55.5 (2026) vs GPT-5.2 13.6, Gemini-3-Pro 14.7 | — | 中 | 未知 | 未知 | 开放 | Large in-house gap vs frontier APIs suggests format bias; report says… |
| SGI-Bench | arXiv 2025 · 2025 · P | 上海 AI Lab | 科研全流程（深度研究、干/湿实验、创意） | 化学约 38 题（按分数粒度反推） | 字符串匹配 + o4-mini / LLM 判 | 化学深度研究多数模型 1/11；SGI-score 最高 33.83 | — | 大 | 允许 | 不能 | HF gated（2026-06 起） | 多项为药物设计方向〔核查结论：avoid〕 |
| ScholarQABench (OpenScholar) | Preprint Nov 2024 (venue unverified; CoRR onl… · 2024 · P | — | 开放问答 | — | — | OpenScholar-8B +5% vs GPT-4o, +7% vs PaperQA2 | — | 未知 | 允许 | 未知 | 未知 | Venue unverified |
| Agent Frontier Exam (AFE) + Science Innovation Exam framework | 无论文；GitHub PrismaX-Team（v0.1 站点 Nov 2026） · 2026 · 级别未定 | PrismaX-Team (SFE team; site… | 工具/交互环境 | 109 个任务，11 个领域（据 README）；Harbor 任务格式 | 可执行/oracle 校验 | — | — | 未知 | 允许 | 未知：化学任务数未知 | 开放 | 冻结的确定性验证器离线打分，受控网络/资源；无论文；任务数仅据 README |
| CORE-Bench | — · 级别未定 | — | — | — | — | — | — | 已饱和 | 未知 | 未知 | 未知 | An 'after saturation' case study is under review at ICLR 2027 |
| DiscoveryBench | — · 级别未定 | — | — | — | — | — | — | 未知 | 未知 | 未知 | 未知 | Listed only in the report's Sources section; content not described in… |
| HeurekaBench | — · 级别未定 | — | — | — | — | — | — | 未知 | 未知 | 未知 | 未知 | Listed only in the report's Sources section; content not described in… |
| HLE (chemistry subset) | Journal version unverified · 级别未定 | — | — | 化学约占 7%（仅二手来源） | — | X-Master 32.1% on HLE (vs OpenAI DR 26.6%, Google DR 26.9%); Eigen-Agent called… | — | 大 | 未知 | 不能 | 未知 | Label conflicts 29 +/- 3.7% (FutureHouse audit); ~3% search-time cont… |
| MMLU-Chem | MMLU 化学子集 · 出处未在本调研核实 | — | 选择题 | 303 题（ChemRAG 口径） | 精确匹配 | o1 85.81；RAG 后 85.48 | — | 已饱和 | 工具有害：GPT-4o 80.5→71.0（ChemToolAgent） | 不能 | 开放 | 只作'检索/工具有害'的负对照〔核查结论：sanity_only〕 |
| SciAgentArena | — · 级别未定 | — | — | — | — | — | — | 未知 | 未知 | 未知 | 未知 | Listed only in the report's Sources section; content not described in… |
| SciKnowEval | — · 级别未定 | — | — | — | — | Procedural Memory Distillation +3.8-5.5% over SDPO (NeurIPS 2026) | — | 未知 | 未知 | 未知 | 未知 | Report only notes it includes chemistry; details not given |

### 2.17 通用流式 / 记忆 / RSI / agent 协议（非化学，仅作协议参照）（54 行，仅列名）

AgentOdyssey (test-time continual learning)（NeurIPS 2026，T3）；AMA-Bench（ICML 2026 (title verified in accepted l…，T3）；Benchmarking Agent Memory in Interdependent Multi-Session Agentic Tasks（ICML 2026 (title verified in accepted l…，T3）；CL-Bench (Continual Learning Bench)（NeurIPS 2026 E&D poster (verified, Open…，T3）；DeepResearch Bench（ICLR 2026 (verified)，T3）；EvoMemBench（NeurIPS 2026 Evaluations & Datasets Tra…，T3）；EXP-Bench（ICLR 2026 Poster (verified)，T3）；FIRE-Bench（ICML 2026 (verified, arXiv comment)，T3）；HAL (Holistic Agent Leaderboard)（ICLR 2026 Poster (verified, OpenReview…，T3）；Harness the Memory (memory substrate evaluation)（NeurIPS 2026 E&D track Poster，T3）；InnovatorBench（ICLR 2026 Poster (verified, OpenReview…，T3）；J-TTL (from EvoTest)（ICLR 2026 Poster，T3）；MEMAUDIT（NeurIPS 2026 E&D track Poster，T3）；MemoryAgentBench（ICLR 2026 Poster (verified, OpenReview)，T3）；MemoryArena（ICML 2026 (OR verified)，T3）；MemoryBench（ICML 2026 spotlight (verified, OpenRevi…，T3）；SciConBench (with SciConHarness)（NeurIPS 2026 E&D track Poster，T3）；SeekBench（ICLR 2026 (verified)，T3）；Skill-Inject（NeurIPS 2026 E&D track Poster，T3）；SkillsBench（NeurIPS 2026 E&D (OR verified)，T3）；VeRO-Bench（ICML 2026，T3）；LongMemEval（ICLR 2025 (OR verified)，T3）；MLR-Bench（NeurIPS 2025 D&B (verified, arXiv comme…，T3）；PaperBench（ICML 2025 poster (verified)，T3）；ResearchCodeBench（NeurIPS 2025 D&B Spotlight (verified)，T3）；MLAgentBench（ICML 2024 Poster (verified, OpenReview…，T3）；StreamBench（NeurIPS 2024 D&B (OR verified)，T3）；BrowseComp-Plus（ACL 2026 main (verified; 2026.acl-long.…，A）；StudyBench（EMNLP 2026 Findings，A）；StuLife（EMNLP 2026 Findings (ACL Anthology URL…，A）；MLGym（COLM 2025 (verified, OpenReview)，A）；SciReplicate-Bench（COLM 2025 (verified)，A）；LitSearch（EMNLP 2024 (verified)，A）；LoCoMo（ACL 2024 long (Anthology 2024.acl-long.…，A）；EvoTrap-Bench (The Harness Learns to Lie While Evolving)（ICLR 2027 submission (under review)，UR）；Agent Plasticity（ICLR 2027 submission (under review); ar…，UR）；AgentStream（P Jul 2026; ICLR 2027 Conference Submis…，UR）；RSIBench（ICLR 2027 submission (anonymous)，UR）；SEAGym（P Jun 2026; ACL ARR 2026 May submission…，UR）；SkillFlow（ACL ARR May 2026 submission per OR; arX…，UR）；AgenticBBO-Bench（arXiv 2610.12183 (Oct 2026)，P）；BOCoDe（arXiv 2608.15073 (Aug 2026)，P）；Continual Learning Exam (CLE)（arXiv 2610.33956，P）；Continual-ARC（P Nov 2026，P）；EvoAgentBench（P Jul 2026 (OpenReview: CoRR only)，P）；FinEvo-Bench（arXiv，P）；NextEval（arXiv 2610.36553 (Oct 2026)，P）；PAST-Bench（P Aug 2026，P）；PATH-Bench（P Aug 2026，P）；RSI-PDEbench（arXiv 2611.14949，P）；SEABench（arXiv 2609.35596，P）；Evo-Memory（P Nov 2025 (OpenReview: CoRR only; not…，P）；LifelongAgentBench（P May 2025 (OpenReview 'Submitted to IC…，P）；RSI-bench (rsi-bench.duckdns.org)（Unverified (search snippet only; host d…，未定）。

### 2.18 其他非化学领域（物理、地学等）（7 行，仅列名）

CMPhysBench（ICLR 2026 poster (OpenReview 3d0FRYx0D0)，T3）；SimulCost（ICML 2026 (verified, arXiv comment)，T3）；PhysGym（NeurIPS 2025 poster (verified, NeurIPS…，T3）；UGPhysics（ICML 2025（PMLR 267）· 2025 · T3（物理，不含化学））；MSEarth（ACL 2026 main，A）；TPBench（Machine Learning: Science & Technology…，J）；FrontierPhysics（P Nov 2026，P）。

### 2.19 范围外（生物、药物、蛋白/配体、毒性、危险物质）（19 行，仅列名；含审计补充 3）

AptaBench（NeurIPS 2026 E&D track Poster，T3）；ColdDDI（NeurIPS 2026 E&D track Poster，T3）；FragBench (Drugging the Undruggable)（ICLR 2026 Poster，T3）；MedEvoEval（NeurIPS 2026 E&D (abstract only); added…，T3）；SafeLab（ICML 2026 (poster 61584)，T3）；TasteBench（NeurIPS 2026 E&D track Spotlight，T3）；Vina-based lead-optimisation benchmark (EMNLP 2026 PMO study)（EMNLP 2026 Main，A）；MoleculeACE（J. Chem. Inf. Model. 2022 (prior knowle…，J）；MDArena（P Jul 2026; ML4Molecules 2026 workshop…，W）；MOLRGEN（ICLR 2027 Conference Submission (under…，UR）；MolBench (MolClaw)（arXiv 2604.21937 (MolClaw)，P）；SMDD-Bench（preprint (alphaxiv 2605.21740), venue u…，P）；LitQA2 (PaperQA2)（Preprint Sep 2024，P）；DOCKSTRING（—，未定）；PMO-Dock（—，未定）；sEH proxy task (with SA and AiZynth success)（—，未定）；ActiveSciBench-Chem（NeurIPS 2026 main poster，T3；酶动力学定律发现，属生化边界，按范围规则只列名）「审计补充」；Olfactory Perception (OP) benchmark（NeurIPS 2026 E&D poster，T3；感官（嗅觉）预测，与 TasteBench 同类，只列名）「审计补充」；FoodPuzzle（KDD 2025 D&B，A；风味分子（感官），只列名）「审计补充」。

---

## 3. 可直接作为核心指标的候选排序

### 3.1 打分表

- 每一维 0–2 分，满分 18。
- "泄漏风险"一维，分越高表示风险越低。
- "评测成本"一维，2 分表示一次全量 harness pass 低于约 $100，1 分表示约 $100–600，0 分表示更贵或需要 GPU 集群。
- 最终排名不是简单求和：T3 出身和"能否切出化学定义的留出族"两维权重最高，因为 headline 要过 ICML 审稿 [F]，而 ChemHarness 的核心主张是"随任务流学习"。
- 「审计修订」覆盖度审计后插入 3 个 T3 候选：LongCoT 化学域（第 5）、MolQA（第 7）、REL-C（第 10）。**第 1–4 名不变**，原第 5–12 名依次顺延（URSA 5→6、ChemCost 6→8、MolLangBench 7→9、SciBench 8→11、ChemCoTBench-V2 9→12、DianShi 10→13、MolQuest 11→14、MolDesignBench 12→15）。三个新候选只经补遗按官方摘要和 arXiv 正文核对，没有 V 文件；它们的"公开可得"和"前沿余量"两维照补遗原文打分，入稿前要复核。

| 排名 | 候选 | T3 出身 | 免 judge | 前沿余量 | 公开可得 | 任务流 + 留出族 | 化学特异 | 评测成本 | 泄漏风险 | 已有 agent/记忆基线 | 合计 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | RxnOptBench（NeurIPS 2026 E&D，T3） | 2 | 2 | 2 | 1 | 2 | 2 | 1 | 1 | 0 | 13 |
| 2 | MolecularIQ（ICLR 2026，T3） | 2 | 2 | 1 | 2 | 2 | 2 | 1 | 2 | 0 | 14 |
| 3 | MADE（ICML 2026，T3） | 2 | 2 | 2 | 2 | 2 | 1 | 0 | 1 | 1 | 13 |
| 4 | ChemCoTBench V1 反应四类（NeurIPS 2025 D&B，T3） | 2 | 2 | 1 | 1 | 1 | 2 | 2 | 1 | 1 | 13 |
| 5 | LongCoT 化学域（ICML 2026，T3）「审计补充」 | 2 | 2 | 2 | 2 | 1 | 1 | 1 | 2 | 0 | 13 |
| 6 | URSA（NeurIPS 2026 E&D，T3） | 2 | 2 | 1 | 1 | 0 | 2 | 1 | 2 | 1 | 12 |
| 7 | MolQA 聚合物设计部分（Llamole，ICLR 2025，T3）「审计补充」 | 2 | 1 | 1 | 2 | 1 | 2 | 1 | 2 | 0 | 12 |
| 8 | ChemCost（NeurIPS 2026 E&D，T3） | 2 | 2 | 2 | 1 | 1 | 1 | 1 | 1 | 0 | 11 |
| 9 | MolLangBench 编辑 + 生成（ICLR 2026，T3） | 2 | 2 | 1 | 1 | 1 | 2 | 1 | 1 | 0 | 11 |
| 10 | REL-C（ICML 2026，T3）「审计补充」 | 2 | 2 | 2 | 0 | 2 | 2 | 1 | 2 | 0 | 13 |
| 11 | SciBench 化学子集（ICML 2024，T3） | 2 | 2 | 0 | 2 | 0 | 2 | 2 | 0 | 2 | 12 |
| 12 | ChemCoTBench-V2 化学子集（arXiv 2026，P） | 0 | 2 | 2 | 2 | 2 | 2 | 1 | 1 | 0 | 12 |
| 13 | 反应先例划分 DianShi（arXiv 2610.40249，P） | 0 | 2 | 2 | 1 | 2 | 2 | 1 | 1 | 1 | 12 |
| 14 | MolQuest（Findings of EMNLP 2026，A） | 0 | 2 | 2 | 2 | 1 | 2 | 1 | 1 | 1 | 12 |
| 15 | MolDesignBench（COLM 2026，A） | 0 | 2 | 2 | 2 | 2 | 2 | 1 | 1 | 1 | 13 |

### 3.2 逐个理由

**1. RxnOptBench（NeurIPS 2026 E&D poster，T3）**
- 构成：4,773 道题（3,911 MC + 862 FIB），来自 232 篇方法学论文中的 552 张条件筛选表；评分是产率乘选择性的确定性效用，不用 judge [V-rxn]。
- 现有成绩（历史快照 v0.2.4，reasoning `none`，max 2048 tokens）：
  - Claude-Opus-4.7 MC_single 48.6%，MC_all 36.8%；GPT-5.5 FIB Strict 16.1%；
  - 均匀随机分别为 36.5%、17.8%、5.9%；
  - 化学专用 LLM（ChemLLM 36.1%、ChemDFM 36.7%）处在随机水平 [V-rxn]。
- 它的价值有三点：
  - 化学原生的族标签都在表级：20 类 `primary_transformation`、`catalyst_classes`、`energy_sources`，接受协议后即可使用；
  - 有/无先例孪生题直接给出"证据有没有用"的标签，precedent 让前沿模型的 MC_single Acc 提高 13–18 pp，在 MC_all 上中性或为负 [V-rxn]；
  - 题目来自近期湿实验数据。
- 扣分的地方：
  - 数据 HF gated（自动批准），只许非商业使用，由测试记录派生的记忆库不能随论文公开；
  - 题 id 含 DOI，答案就是原文表中的最优行，联网即可泄题；
  - HF 上的 reviewed_data 就是测试来源表，不能当检索语料。A4 提议把"5,451 条行级记录"当检索语料，等于直接泄题 [V-rxn]；
  - 至今没有任何 agent 或记忆系统在上面报过结果。这既是机会（没人占），也是风险：作者组同时有 ChemBOMAS 等条件优化 agent，可能抢先 [A4][V-rxn]。
- 用法：
  - 锁定 v0.2.6-target-policy，开思考重跑无记忆基线；
  - 以表或 DOI 为流的单位，同一张表的题不跨 episode 回写 gold；
  - 按 primary_transformation 或能量来源（如整体留出光化学或电化学）设留出族；
  - 屏蔽 DOI 与联网检索原文；剔除 BIOCATALYSIS 表；
  - 报告 Acc、相对随机的增益、FIB Strict（full-N）和孪生 Δ。

**2. MolecularIQ（ICLR 2026 poster，T3）**
- 构成：5,111 道符号可验证题，覆盖计数、索引和约束生成，分子取自训练集中不存在的 849 个簇；配 1.3M 分子训练池和 MolecularIQD 生成器 [V-qa]。
- 现有成绩：最好的是 GPT-OSS-120B(High) 47.5±0.6，但论文只测了 38 个开源权重模型；官方排行榜只收开源或免费 API 提交，闭源前沿上限未知；化学微调模型崩溃（ether0 6.5、ChemDFM-R-14B 8.7）[V-qa]。
- 这是唯一一个能"无限生成、与测试分子不相交"的学习流来源，天然支持任务流协议。
- 致命约束是工具平凡化：计数和索引题用 RDKit 一行就能算出，审稿人会认为结果没有意义。所以它只能在"不给化学信息学工具"的协议下测记忆或技能的作用。工具条件下只报约束生成题，而且这部分也可能因为生成-验证循环而变得容易。
- 先用 3 个前沿 backbone 试测约 500 题；无工具准确率在约 70% 以下才升为 headline [V-qa]。
- 原始总分最高（14），但排第二：它和"主动检索 + 工具"的 harness 叙事不完全对齐，前沿余量也还没测。

**3. MADE（ICML 2026 main poster，T3）**
- 构成：预算 B=50 的闭环材料发现；oracle 是 orb-v3 MLIP 加凸包判据，不用 judge；代码 MIT，每个 episode 用 1 张 T4 [V-comp]。
- 现有成绩（论文表 5）：
  - 去掉 MLIP 工具的 GPT-5.1 orchestrator 最高，AF 6.6 / EF 6.8；
  - 带 MLIP 时为 AF 5.4 / EF 6.0；非 LLM 的 Chemeleon+MLIP 为 AF 6.4 [V-comp]。A2、A5 称"前沿数字未提取"，已过时。
- 原协议每 50 次查询重置一次、episode 之间没有记忆 [A4]。所以"以化学体系为 campaign 累积经验、在留出化学类别（卤化物、氧化物）上测试"本身就是一个干净的协议扩展。唯一找到的反思类基线是一篇 ICML 2026 AI4Science workshop 论文（W），具体数字未核实 [V-comp]。
- 扣分：
  - 化学特异性只算一半：内容是体相稳定性，不涉及催化或反应；
  - 成本最高：每遍估算 $0.5–2k，外加约 150 个 T4 episode [V-comp]；
  - LLM 可能记得 MP-20 之外的已知稳定相；审稿人会要求对新发现的稳定相做 DFT 抽查。

**4. ChemCoTBench V1 反应四类（NeurIPS 2025 D&B poster，T3）**
- 构成：正文 1,495 道题，22 个子任务；反应部分约 665 道题，覆盖 100 个反应类；评分是确定性的 RDKit 规则 [V-step]。
- 现有成绩（2025 年模型）：正向主产物 0.73（Claude-3.7-think）、逆合成 ≤0.20、条件 ≤0.23（DeepSeek-R1）、MechSel ≤0.62。较新的数字来自 InternAgent-1.5（arXiv 2602.08990，P）：正向 0.86、副产物 0.62，但它改过 26 条真值，不能与官方集直接比 [V-step][D1]。
- 优点：审稿人认得这个基准，ICML 2026 的 LatentChem 用过它 [V-step]；成本只有约 $46–70 一遍 [V-step]。
- 缺点：
  - 数据 gated；许可在 MIT、CC BY 和 CC BY-NC-SA 之间三处矛盾；
  - 理解、编辑和理化优化子任务在有工具时已饱和：TMCS（arXiv 2609.35336，P）以 GPT-5.4 加工具与记忆在这些子任务上接近满分；
  - 编辑判分只看 SMARTS 计数，可以被刷；
  - 每个反应类的样本很少，逐条是否带反应类标签也没能核实 [V-step]。
- 定位：可比的 secondary 指标，不单独承担 headline。

**5. LongCoT 化学域（ICML 2026 poster，T3）「审计补充」**
- 构成：LongCoT 共 2,500 题、5 个领域；化学域 500 题，是 10 个模板 × 50 个实例，子题（基于 SMILES 的性质、反应预测、拓扑、子结构）按依赖图串成长链。2 个模板是蛋白类，按范围规则剔除，剩 400 题。评分是规则精确匹配 [Au-ICML]。
- 现有成绩：化学域 Gemini 3 Pro 14.0%、GPT-5.2 10.2%；LongCoT-mini 的化学域 Gemini 3 Pro 48.0% [Au-ICML]。
- 价值：每个模板有 50 个同构实例，正好可以测"前几个实例沉淀的技能能否复用到后面"，是 RSI 式经验积累最直接的证据形式；余量极大；2026 年新题，泄漏风险低。
- 扣分：
  - 与 MolecularIQ 有同一个致命问题：设计前提是不调用工具，允许 RDKit 后多数子题能程序求解，审稿人会说提升来自工具；
  - 它是通用长链推理基准的一个领域切片，化学特异性只算一半；留出族只能按 8 个模板切，是题型而不是化学类别；
  - 400 题、长链输出，单题 token 开销大；数据许可、发布形式只按补遗所述"open"计，未开仓库核对。
- 用法：作为 MolecularIQ 的无工具补充，同时报"纯推理"和"工具"两种设置；以模板为流单位，报实例序号上的学习曲线和留出模板的迁移。先用 1 个前沿 backbone 试跑 50 题确认评分脚本可用，再决定是否进主表。

**6. URSA（NeurIPS 2026 E&D poster，T3）**
- 构成：逆合成效用评估，含 URSA-expert-2026 新靶标和 1,000 条专家合理性标注。它用 Solv-0/1/2 分层评分：Solv-0 是 RDKit 合法性，Solv-1 是模板可用性，Solv-2 用 ChemCensor 判先例合理性；新靶标从设计上防泄漏 [A3]。
- 现有成绩：
  - 合理性判断：ChemCensor 0.96 acc，最佳 LLM judge（Gemini 3.1 Pro）0.83 acc / 0.67 MCC；
  - 新靶标上的分层塌缩：RetroChimera-MCTS 从 Solv-0 99% 降到 Solv-2 28%，DreamRetroer 从 95% 降到 7% [A3]。
- 难点：
  - ChemCensor 引擎可下载，但许可禁止作 reward、RL、数据生成和"相似方法复现"，只能作评测指标，而且许可可撤销 [B2]；
  - 成本 Pareto 前沿全是专用规划器：$0.04–1.43 / 100 靶标，LLM 为 $27.60–166.22 [A3]；
  - 靶标按 i.i.d. 计分，没有族结构，也没有学习曲线。
- 适合做逆合成方向的 secondary；没有任务流结构，排不进前四。

**7. MolQA 聚合物设计部分（Llamole，ICLR 2025 poster，T3）「审计补充」**
- 构成：测试集 9,986 道聚合物（材料）设计题，每题给出多条性质约束，要求生成分子并给出可执行的逆合成路线；路线用 USPTO 反应和 Enamine 约 130 万可购砌块经 DFS 构建。另有 750 道药物设计题，按范围规则不用 [Au-ICLR]。
- 现有成绩：Llamole 在 12 项指标上比 14 个 ICL / SFT LLM 最多高 80.9%，逆合成规划成功率从 5.5% 提到 35% [Au-ICLR]。2026 年前沿闭源模型的成绩未见。
- 价值：ICLR 主会上少有的"多约束设计 + 可执行逆合成"LLM 基准；路线、砌块和反应先例天然可以积累成路线记忆或反应先例记忆，与 ChemHarness 的化学结构化记忆最契合；按性质约束组合或骨架族可以排流。
- 扣分：
  - 性质由 oracle 打分，是否为学习模型未核实；按 Bias-reduced evaluation protocol（ICML 2023，T3，审计补充）的结论，代理 oracle 上的提升需要做偏差校正，否则可能是对 oracle 的过拟合；
  - 允许调用外部规划器时，逆合成成功率会变成规划器的成绩，需固定工具集；
  - 基线主要是 7B–70B 开源模型，采用面窄；没有 agent 或记忆基线。
- 用法：只在想加"设计 + 合成"线时作 secondary，抽 1,000–2,000 题分层子集，同时报 oracle 敏感性；不单独撑主表 [Au-ICLR]。

**8. ChemCost（NeurIPS 2026 E&D poster，T3）**
- 构成：1,427 个反应，配冻结的报价快照（2,261 种化学品、230,775 条报价）；按 25% 相对误差内的比例计分，不用 judge [A2][A8a]。
- 现有成绩：最强 agent 在干净输入上为 50.6%，加噪声后下降。
- 优点：检索很重，失败集中在实体 grounding、检索和选包规格三个阶段，可以分阶段诊断。
- 扣分：
  - 审稿人（未核实）称超过 90% 的任务是单步 [F]；
  - 它容易被读成采购问题而不是化学推理；
  - 测试集许可未核实；
  - 没有找到任何 V 文件核查。
- 只作 secondary，适合演示"检索何时值得做"。

**9. MolLangBench 编辑 + 生成（ICLR 2026 poster，T3）**
- 现有成绩：GPT-5 识别 86.2%、编辑 85.5%、生成 43.0%（2025 年模型）[A8a]。A1 目录另记识别为 0.923，并称 86.2 是定位均值，两者口径冲突。
- 识别题可以被 RDKit 算出；编辑接近饱和；余量主要在生成。任务流结构和许可都未核实。
- 定位：可作"分子语言生成"的补充，不足以作主指标。

**10. REL-C（ICML 2026 poster，T3）「审计补充」**
- 构成：REL 是可生成、关系复杂度（RC）可控的结构关系推理框架。化学部分 C1 构造异构体集合判定 1,000 题，C2 最大公共子结构 1,016 题（分子取自 ChEMBL），C3 缺失异构体补全约 1,000 题；规范化 SMILES 精确匹配判分 [Au-ICML]。
- 现有成绩：三家前沿模型（Claude Opus 4.5、Gemini 3 Pro、GPT-5.2）平均完成率 C1 65.7%、C2 38.1%、C3 26.0% [Au-ICML]。
- 价值：难度可连续调、题目可无限采样，是做"难度课程 × 经验库"受控消融的理想底座，例如低 RC 题上积累的经验能否迁移到高 RC 题；化学特异，判分确定。
- 扣分：数据与代码是否发布，ICML 页面没写，"公开可得"记 0；C1、C2 可被 RDKit 直接求解，只有 C3 真正需要组合推理；没有任何 agent 基线。
- 用法：确认发布后作受控消融，不进主表；与 LongCoT、MolecularIQ 一样必须分纯推理和工具两种设置。

**11. SciBench 化学子集（ICML 2024，T3）**
- 必须报，但只作正面对比表。它是 ChemAgent（ICLR 2025，T3）和同名投稿 ChemHarness（ICLR 2027，UR）的共同主场 [V-quant]。
- 已接近饱和：
  - DeepSeek-V4.1-Flash 不开思考直接作答就有 73.7，加同名 harness 后为 80.1（来自作者回复的缓存）；
  - ChemToolAgent（NAACL 2025 Findings，A）的 CTA（Claude-3.5）为 65.9（223 题版）[V-quant]。
- 版本与评分口径混乱：
  - 题量有 229 和 223 两个版本；
  - ChemAgent 写的是 1% 容差，表里却混抄了 SciBench 原文 5% 容差的基线；
  - 单位字段含 10 的幂，影响 35 题；
  - 同一模型因评分规则不同，最多相差约 14 分 [V-quant]。
- 统计功效差：229 题在 p≈0.6 时的 95% CI 约 ±6.3 分 [V-quant]。
- 泄漏：atkins 部分 61/105 题共享习题号主干；QCBench（JCIM 2025，J）有 121 题落在它的测试集里。这一点让同名投稿"在 QCBench 写入记忆、在 SciBench 测试"的迁移实验很可能带泄漏，可以写进论文作为方法学论点 [V-quant]。
- 用法：固定 229 题版本，同时附 223 题版本；统一使用"5% + 单位 10 的幂换算"规则；给出 bootstrap CI。

**12. ChemCoTBench-V2 化学子集（arXiv 2606.03660，P）**
- 优点：
  - 数据开放、不设门槛，化学部分 5,110 题，去掉 BioTarget 510 题后剩下的都在范围内；
  - 评分确定，不用 LLM judge；
  - 有 9 个反应粗类 × 11 个反应子任务，能直接排出任务流 [V-step]。
- 余量：Product L1 52.7、Retro 28.5、Component 39.2（Gemini-3.1-Pro）[V-step]。
- 问题：
  - 它是预印本；参考轨迹由 GPT-5.4 和 Claude-Opus-4.7 在给定真值的条件下生成；
  - 反应类任务的 Type-II 实际上是"答案正确且 9 个粗类标签一致"；
  - 4 列 Type-II 恒为 0；条件排序处在随机水平（Top-1 35.3% vs 随机 33.3%）[V-step]。
- 用法：只报 L1 与 Type-I；它的验证器可以作为记忆准入门的方法组件。

**13. 反应先例划分 DianShi（arXiv 2610.40249，P，上海 AI Lab 等）**
- 这是唯一在条目级同时带模板标签和预设模板留出族（S42–S44）的基准 [V-ret]。
- 余量正好落在"学会检索什么"上：Test-2025 上 gemini-3.8-flash 从无先例 22.85，到 DianShi 标准先例 35.74，再到 oracle 模板限定 73.49 [V-ret]。
- 不能原样复现：2.71M 条检索语料和 RAG 模型都没有发布，oracle 实现只有规则描述。必须在自建的 USPTO 语料上重测四个点（无检索 / 标准 ECFP 检索 / 参考类别限定 / 参考模板限定）；在 USPTO 语料上，gemini-3.8-flash 只有 24.13 [V-ret]。
- "13.0→58.0"出自检索条件微调模型（RetroStepLM-RAG，Qwen3-4B 全参数 SFT），不是冻结的 API 模型。A3 和 C4 写的"参数冻结、只扩展语料"需要加这个限定 [V-ret]。
- 定位：检索键学习的主实验，指标用"恢复了多少比例的 oracle 余量"。

**14. MolQuest（Findings of EMNLP 2026，A）**
- 优点：535 例，MIT 许可；评分是确定性的 RDKit 精确匹配；工具调用式的取证接口与"主动检索"正好对应 [V-spec]。
- 现有成绩：agent 模式 gemini-3.1-pro 54.77；static 模式 gpt-5.5-high 52.15，而它在 agent 模式下只有 42.24，说明取证策略本身有优化空间 [V-spec]。
- 风险：
  - 相邻的同系物会让记忆收益虚高，构造 family 时必须把同系列放进同一个桶；
  - 只有"超过一半"的题来自 2025 年之后的论文；
  - 级别是 A。
- 定位：谱图家族事实上的主指标，在本项目里只能当第二主指标。

**15. MolDesignBench（COLM 2026，A）**
- 构成：2,000 例，其中 10% 化学上不可行；配 17 个工具 [A2][E]。
- 现有成绩：GPT-5.4 带工具 0.38 / 0.43，不带工具 0.11 / 0.17；Claude-Opus-4.6 带工具 0.20 / 0.41 [A2][E]。
- 优点：不可行子集可以测过度自信；可以按场景类型留出。
- 风险：实例由模板生成，记忆可能过拟合模板；级别是 A。

**落选但必须提到的**
- oMeBench（arXiv 2510.07731 v4，P）：同模板 DRFP-ICL 已达 69.9，Template 由 Gold 抽象而来，模板泄漏在数据层面已证实 [V-mech]。
- FukuyamaBench（arXiv 2607.12771，P）：Set A 最好 22.3%，但评分代码 2026-11 刚改过 [V-mech]。两者都只适合作机理方向的 secondary 或跨来源迁移目标。
- CatalystBench（ICLR 2026，T3）：唯一的顶会催化集，但数据"will release"，发布未确认，抽取任务已饱和（ME 0.98）[A5]。只能作案例。
- ScienceAgentBench（ICLR 2025，T3）：按范围规则化学只剩 10 题，出图类任务用 GPT-4o 判分 [V-sci]。只作审稿人熟悉的跨学科锚点。
- 「审计补充」落选但有用的 T3：
  - RMechRP（NeurIPS 2023 main，T3）：自由基基元步，精确匹配判分，数据开放，分布在 USPTO 之外；但没有 LLM 协议和基线，规模在 NeurIPS 摘要里没写。可作机理方向的 secondary，与 oMeBench、FukuyamaBench 互补 [Au-N]。
  - The Catechol Benchmark（NeurIPS 2025 D&B，T3）：真实的连续条件流动产率数据，可改造成溶剂优化 campaign；只有单一反应体系，没有 LLM 基线，发布条款未核。配 GAUCHE（NeurIPS 2023，T3）的 GP/BO 作必须跑赢的基线 [Au-N]。
  - Sober-Look 池式 BO 套件（ICML 2024，T3）：5 个范围内的同构池任务，查表 oracle 零成本，可直接测"campaign k 积累的经验能否让 campaign k+1 少用评估"；规模小，BO 强基线多 [Au-ICML]。
  - MARCEL（ICLR 2024，T3）与 MaterialsPilot 任务集（NeurIPS 2026，T3）：前者给出膦配体位阻、Rh 不对称氢化 EE、有机金属结合能三类催化剂级数值目标（EE 由 Q2MM 力场算出，不是实验值），可做 pool 模式的催化剂选择；后者是方法论文自带的活性位结构构建任务。两者都只能进催化案例 [Au-ICLR][Au-N]。
  - Retrieval-Retro 年份划分（NeurIPS 2024，T3）：有时间划分的无机前驱体预测，RECIPE（NeurIPS 2026）Combo@1 71.93；最接近催化剂合成规划，但不是 LLM 原生任务 [Au-N]。
  - MR-Ben 化学子集（NeurIPS 2024）、SCI-VerifyBench 化学 500 例（ICLR 2026）：评的是找错器和答案判定器，不评解题者；用来校准记忆准入门（见第 5 节"步级验证"）[Au-N][Au-ICLR]。
  - MMLU-Pro 化学 1,132 题（NeurIPS 2024 D&B，T3）：审稿人熟悉，可作不退化检查；前沿化学分数未查 [Au-N]。

---

## 4. 推荐的 bench 组合

三套方案的共同要求：
- 至少 3 个 backbone（含开源模型）、3 个 seed、等 token 对照，每个 headline 都报 CI [F]；
- 必须同时比较以下基线 [A2][F][C2]：
  - 无记忆的同一管线；
  - 化学域的 ChemAgent；
  - 通用记忆方法（ReasoningBank / ACE / Dynamic Cheatsheet）；
  - 最小 RAG 记忆（RAG in a Trenchcoat，NeurIPS 2026，T3）；
  - 无 LLM 的检索 floor（arXiv 2611.08522 显示它可达 agent 收益的 84%，ACL ARR 投稿，UR）。

### 4.1 方案 A（推荐）：反应化学主线

- **Headline**
  - RxnOptBench：按表或 DOI 切流，按 primary_transformation 和能量来源留出族；
  - MolecularIQ：无工具协议；学习流用 MolecularIQD 生成，测试用 v0.0，流与测试按分子不相交；留出 synthesis/fragmentation 特征类和 Bertz 1000+ 档。
- **Secondary**
  - ChemCoTBench V1 反应四类，用于与文献横向比较；
  - ChemCoTBench-V2 化学子集，报 L1 + Type-I，作为大样本流，按 9 个粗类留出；
  - 反应先例划分，报 oracle 余量恢复比例；
  - 「审计补充」LongCoT 化学域（ICML 2026，T3）400 题：与 MolecularIQ 同属无工具协议，以模板为流单位，报同模板实例序号上的学习曲线；同时报工具设置 [Au-ICML]。
- **门控校准**（不进主表，只报准入门本身的精度）：「审计补充」SCI-VerifyBench 化学 500 例（ICLR 2026，T3）和 VerifyBench（AAAI 2026，A）校准答案等价判定器，MR-Ben 化学子集（NeurIPS 2024，T3）校准步级找错器 [Au-ICLR][Au-O][Au-N]。
- **Sanity**
  - SciBench 化学 229 题：与 ChemAgent 和同名投稿正面对比；
  - ChemBench 范围内约 1,110 题：不退化检查；
  - 「审计补充」MMLU-Pro 化学 1,132 题（NeurIPS 2024 D&B，T3）：可选的不退化检查，审稿人熟悉 [Au-N]；
  - GPQA-Chem / MMLU-Chem：检索或工具有害的负对照。ChemToolAgent（NAACL 2025 Findings，A）中，工具让 GPT-4o 在 MMLU-Chem 上从 80.5 降到 71.0、在 GPQA-Chem 上从 40.5 降到 33.8 [E]。
- **要超过的数字**

| 基准 | 现有最好或参照 | 来源 |
|---|---|---|
| RxnOptBench | MC_single 48.6 / MC_all 36.8（Claude-Opus-4.7）；FIB Strict 16.1（GPT-5.5）；随机 36.5 / 17.8 / 5.9；需在 v0.2.6 上开思考重跑 | RxnOptBench（NeurIPS 2026 E&D，T3）[V-rxn] |
| MolecularIQ | 47.5±0.6（GPT-OSS-120B High，开源最好）；闭源需自测 | MolecularIQ（ICLR 2026，T3）[V-qa] |
| ChemCoTBench V1 | 正向 0.73、逆合成 0.20、条件 0.23、MechSel 0.62（2025 年模型） | ChemCoTBench（NeurIPS 2025 D&B，T3）[V-step] |
| ChemCoTBench-V2 | Product L1 52.7、Retro 28.5（Gemini-3.1-Pro） | ChemCoTBench-V2（arXiv 2026，P）[V-step] |
| 先例划分 Test-2025 | 无先例 22.85 → DianShi 先例 35.74 → oracle 73.49（gemini-3.8-flash）；USPTO 语料 24.13 | arXiv 2610.40249（P）[V-ret] |
| SciBench 化学 | ChemAgent 57.16（GPT-4-1106）；CTA 65.9（Claude-3.5，223 版）；同名投稿 80.1（DeepSeek-V4.1-Flash，直答 73.7） | ChemAgent（ICLR 2025，T3）、ChemToolAgent（NAACL 2025 Findings，A）、ChemHarness 投稿（ICLR 2027，UR）[V-quant] |
| LongCoT 化学域「审计补充」 | Gemini 3 Pro 14.0、GPT-5.2 10.2（含蛋白模板的 500 题口径，需在 400 题上重算） | LongCoT（ICML 2026，T3）[Au-ICML] |

- **成本**：以下为一个 backbone、一个配置、Sonnet 级 harness 跑一遍全量的估算。
  - RxnOptBench 约 $260（Opus 约 $500）[V-rxn]；
  - MolecularIQ 单 rollout 约 $310，协议要求 3 个 rollout，约 $0.9k [V-qa]；
  - ChemCoTBench V1 约 $70 [V-step]；V2 化学子集开思考约 $340 [V-step]；
  - 先例划分 Test-2025 约 $130 [V-ret]；
  - SciBench 至多约 $75 [V-quant]；ChemBench 约 $26 [V-qa]。
  - 「审计补充」LongCoT 化学域 400 题：补遗没有成本数，按 V-rxn 同一单价粗估，长链输出每题约 3 万 token 时约 $120–250。
  - 合计每遍约 $1.2k（MolecularIQ 按 1 个 rollout）。完整协议 3 backbone × 3 seed × 5 配置 = 45 遍，全量约 $5.4 万。改用分层子集（RxnOptBench 每表一题约 1,100 题、MolecularIQ 1,500 题、V2 分层约 1,500 题）后约 $2.5 万。
- **主要风险**：两个 headline 都没有 agent 基线，需要我们自己建基线；RxnOptBench 作者组可能先发 agent 结果。

### 4.2 方案 B：反应 + 材料/催化闭环

- **Headline**
  - RxnOptBench，用法同方案 A；
  - MADE：跨 campaign 累积经验，从金属间化合物迁移到留出的硫族化物、卤化物、氧化物；单独报告元素重叠度；对新发现的稳定相做 DFT 抽查 [V-comp]。
- **Secondary**
  - ChemCost：检索重的 agent 任务；
  - CompMat-Bench：只用中档 backbone 跑 SF/SR，按方法族留出，评测必须断网 [V-comp]；
  - 催化案例：在 OC20-Dense / AdsorbML（npj Comput. Mater. 2023，J）上做 pool 模式的 success@budget，任务流按 ID → OOD-ads → OOD-cat 排列；再加 OC20NEB 能垒（ACS Catal. 2025，J）[A5]。
    - 「审计补充」加一条 T3 出身的均相催化 pool：MARCEL（ICLR 2024，T3）的 Kraken（1,552 个膦配体）、EE（872 对 Rh 催化剂–底物）、BDE（5,915 个 ML1L2 催化剂）当查表 oracle，做"预算内选出最优配体或催化剂"的 campaign 流，按金属或配体骨架留出。EE 是 Q2MM 力场算出的，论文里要写明不是实验值 [Au-ICLR]。
    - 「审计补充」结构构建环节可对照 MaterialsPilot 任务集（NeurIPS 2026，T3，完全成功率 22.0% → 66.4%）；ZeoAgent 设置（Findings of EMNLP 2026，A）可作"先例检索 + 校验器门控"的沸石合成对照 [Au-N][Au-O]。
  - 「审计补充」条件闭环臂：The Catechol Benchmark（NeurIPS 2025 D&B，T3）改造成溶剂选择 campaign，以 GAUCHE（NeurIPS 2023，T3）的 GP/BO 为必须跑赢的基线；Sober-Look 池式 BO 套件（ICML 2024，T3）的 5 个同构池任务测跨 campaign 迁移。两者都小，只作 secondary [Au-N][Au-ICML]。
- **Sanity**：ScienceAgentBench（化学 10 题或全集）、SciCode 化学 + 材料 21 个主问题 [V-sci]、SciBench 化学。
- **要超过的数字**
  - MADE：去 MLIP orchestrator AF 6.6 / EF 6.8；带 MLIP AF 5.4 / EF 6.0；Chemeleon+MLIP AF 6.4 [V-comp]；
  - ChemCost：50.6% [A2]；
  - CompMat-Bench：中档 SF 66.0%（DeepSeek V4.1 Flash）、68.1%（Qwen3.8-Max），前沿 97.9% [V-comp]；
  - OC20-Dense：ML-only 成功率 UMA-M-1.1 72.25%，加 DFT 单点 87.36% [A5]；
  - ScienceAgentBench 全集：SAB-Verified 45.1 [V-sci]；
  - 「审计补充」Catechol、Sober-Look、MARCEL 都没有 LLM 或 agent 基线，要超过的是 GAUCHE 类 GP/BO 和随机采样在同一预算下的成绩，需我们自己跑。
- **成本**：每遍约 $1–2.5k，主要花在 MADE（约 $0.5–2k，另需约 150 个 T4 episode）[V-comp]；CompMat SF 每遍 $3.86–106.43（论文自报）[V-comp]；ChemCost 没有成本估算。完整协议需要把 MADE 缩到每体系 3 个 episode 或只跑子集。
- **主要风险**：
  - MADE 讲的是材料稳定性，审稿人可能不认为它是化学推理；
  - OC20-Dense 协议是我们自建的，没有 T3 出身，只能作案例；加上 MARCEL 后数据有了 T3 出身，但协议仍是自建的；
  - CompMat-Bench 在审，评分规则仍在改 [V-comp]。

### 4.3 方案 C：反应 + 谱图结构解析（新意高，T3 出身弱）

- **Headline**：RxnOptBench + MolecularIQ（两个 T3）；MolQuest 作第二主指标（A），同时报 agent 与 static 两种模式，以及精确匹配、InChIKey-14 和 RMSCE [V-spec]。
- **Secondary**：
  - NMRGym（KDD 2026 D&B，A；审计更正，原记 P）：按官能团分层抽 1,000 题，做骨架留出，并报告检索库含与不含目标两种设置；
  - MassSpecGym v1.5（NeurIPS 2024 D&B，T3）：de novo 抽 500 条，作为调用生成器工具后的 OOD 分支 [V-spec]。
- **Sanity**：MolPuzzle（NeurIPS 2024 D&B，T3），对齐 K-MSE 协议；SciBench 化学。
- **要超过的数字**
  - MolQuest：agent 54.77（gemini-3.1-pro），static 52.15（gpt-5.5-high）；
  - NMRGym：NMR-Solver 17.92（仅检索 + 分子式）；
  - MassSpecGym：FRIGID 9.05（ICML 2026，T3）；
  - MolPuzzle：o1 + K-MSE 0.787（ACL 2025，A）[V-spec]。
- **成本**：MolQuest agent 每遍 $80–160；NMRGym 1,000 题子集 $50–200；MassSpecGym 500 条子集 $30–100 [V-spec]；加上 RxnOptBench 和 MolecularIQ，每遍约 $0.75–1.1k。
- **主要风险**：谱图家族里没有能承担 headline 的 T3；审计补充的 4 个谱图类 T3（ChiDeK、BV4、SLOT-IR、SmellNet）都是非 LLM 数据，不改变这一点；IRSpectra-Bench（ICLR 2027，UR）数据未必能在截稿前公开 [V-spec][Au-N][Au-ICLR]。

**选择建议**
- 默认走方案 A。
- 如果大项目要求催化叙事，用方案 B，但催化只作案例章节，headline 仍放在 RxnOptBench 和 MADE 上（A5 的结论也是"头条必须放在公认 bench 上"）。
- 只有当团队决定把"谱图↔子结构证据记忆"作为核心算法时才选方案 C。
- 「审计修订」审计没有改变三套方案的 headline。只是方案 A 多了 LongCoT 化学域和门控校准两项，方案 B 多了 Catechol / Sober-Look 条件闭环臂和 MARCEL 催化 pool。若团队想加一条"设计 + 合成"线，可在任一方案里把 MolQA 聚合物设计子集（ICLR 2025，T3）作 secondary，不作 headline。

---

## 5. 缺口矩阵

记号：✓ 表示有 T3 基准；△ 表示 T3 只部分覆盖，或只在方法论文的自带评测里；✗ 表示没有 T3，括号里给出较低级别的最近替代。「审计修订」带〔审〕的内容是覆盖度审计补进的，共改写 17 格，其中 3 格由 ✗ 改为 △（化学 QA 的步级验证、条件闭环的长程工作流、材料的检索）。"任务流学习"一列仍全为 ✗。

| 子领域 | 静态知识 | 多步推理 | 工具使用 | 检索 | 长程工作流 | 任务流学习 | 步级验证 |
|---|---|---|---|---|---|---|---|
| 化学 QA | ✓ SciBench（ICML 2024）、ChemEval（ICLR 2026） | ✓ SciBench；〔审〕LongCoT 化学域（ICML 2026） | △ SciBench 允许 Python；化学工具套件只有 A 级（ChemToolAgent，NAACL 2025 Findings） | ✗（ChemRAG-Bench，COLM 2025，A，且语料含答案） | ✗ | ✗ | 〔审〕△ MR-Ben 化学子集（NeurIPS 2024，找推理链首错）、SCI-VerifyBench 化学 500 例（ICLR 2026，答案等价判定）、STEPSTEM（NeurIPS 2026，步级评分，化学占比未知）；评的是 verifier 或跨学科步级得分，没有化学专门集（ChemCoTBench-V2，P） |
| 分子理解 | ✓ MolLangBench、FGBench | ✓ MolecularIQ；〔审〕REL-C（ICML 2026，发布未确认） | ✗（工具使题目平凡；MolDesignBench，A，带工具） | ✗ | ✗ | ✗（MolecularIQD 生成器可直接支撑协议；〔审〕REL-C 的复杂度可控生成器同理） | ✗ |
| 反应预测 / 逆合成 | ✓ ChemCoTBench | ✓ Retro*-190（已饱和）、RetroBench、URSA | ✓ Retro*-190、URSA（规划器工具） | △ 只有方法内评测（Reaction-Thinker，ICLR 2026）；先例划分为 P | △ URSA 的多步路线；长路线 ref-lng-84 为 P | ✗（〔审〕RetroOOD，AAAI 2024，A，ID→OOD 切分可借） | △ URSA 的 Solv 分层、CompleteRXN（NeurIPS 2026 E&D）配平；路线级可行性 critic ✗（FREA，UR） |
| 机理 | △ ChemCoTBench MechSel（选择题）；〔审〕RMechRP 自由基基元步（NeurIPS 2023，无 LLM 协议） | ✗（oMeBench、FukuyamaBench，P） | ✗ | ✗ | ✗ | ✗ | ✗（oMeS 为 P；MechBench 未发布；〔审〕RMechRP 的基元步精确匹配可借作步级 oracle） |
| 条件 / 产率 / 闭环 | ✓ RxnOptBench | ✓ RxnOptBench（all_var / FIB） | ✗ | △ RxnOptBench 孪生题（先例在上下文内，不是检索） | 〔审〕△ The Catechol Benchmark（NeurIPS 2025 D&B，单一反应体系实测产率，需自建 campaign 协议）；其余闭环 HTE 只有 J/P：GOLLuM、Olympus、Iron Mind | ✗ | ✗ |
| 分子设计 | ✓ PMO（药物向 oracle，任务名泄漏） | ✓ NMO、Tartarus；〔审〕MolQA（ICLR 2025，设计 + 逆合成） | ✓ oracle 调用 | ✗ | ✓ PMO 预算化 | ✗（〔审〕Sober-Look 池式 BO 套件，ICML 2024，5 个同构任务可做跨 campaign 协议） | ✗ |
| 谱图解析 | ✓ MolPuzzle（饱和）、MassSpecGym | ✓ MolPuzzle 三阶段 | ✗（取证型 MolQuest，A） | △ MassSpecGym 的谱库检索（不是文献检索） | ✗ | ✗ | △ MolPuzzle 分阶段子任务 |
| 文献 / 文档 | ✓ ChemX、MatCurvs | ✗ | ✗ | △ ProSearch（协议检索，6 个领域） | ✗ | ✗ | ✗ |
| 计算化学 | △ 只在跨学科集中（SciCode 化学 + 材料 21 题） | △ SciCode | △ ScienceAgentBench 化学 10 题 | ✗ | ✗（CompMat-Bench UR、MDGym W、DFT-Agent Bench W；〔审〕Simona 化工流程模拟，AAAI 2026，A） | ✗ | ✗（DFT-Agent Bench 溯源门控，W） |
| 材料 | ✓ MLIP Arena 等（非 LLM） | ✓ AtomWorld | ✓ MADE、AtomWorld | 〔审〕△ Retrieval-Retro 年份划分（NeurIPS 2024，检索增强的无机前驱体预测，非 LLM 原生）；MKG（NeurIPS 2024）可作检索底座 | ✓ MADE（B=50 预算闭环） | ✗（MADE 每 episode 重置，可做协议扩展） | ✗ |
| 催化 | ✓ CatalystBench（抽取 / 回归，未发布）；〔审〕MARCEL（ICLR 2024，配体与催化剂性质回归，开放，非 LLM） | ✗（〔审〕KinFormer 速率律发现，ICLR 2025，数据未确认公开） | △ ChemReasoner（GNN 奖励搜索，无真值）；〔审〕MaterialsPilot 任务集（NeurIPS 2026，活性位结构构建 + 执行反馈，方法论文自带） | ✗（〔审〕CITE，ACL 2026，A，催化文献图谱，可作检索底座） | ✗（审计后仍没有任何 venue 有带预算、有真值的催化 agent bench [A2][A5][Au-*]；〔审〕MARCEL 可作 pool 模式查表 oracle） | ✗ | ✗ |
| 实验协议 | ✓ BEAKER、ExpVid | ✗（ChemReason-Bench，A） | △ LabUtopia（具身） | △ ProSearch | ✗（机器人实验室压力测试，P） | ✗ | ✗ |
| 工具 / agent | — | ✓ ChemCost | ✓ ChemCost、ChemDiffAgent | ✓ ChemCost | △ ChemCost（多阶段；"超过 90% 单步"未核实） | ✗ | ✗ |

**哪些缺口靠协议或扩展就能填（不需要新数据集）**

1. **任务流学习（整列为 ✗，是最大的缺口）**
   - 在已有 T3 集上定义协议：
     - RxnOptBench：以表或 DOI 为单位，按 20 类转化或能量来源留出；
     - MolecularIQ：用生成器出流，按特征类别留出；
     - MADE：跨 campaign，按化学类别留出。
   - P 级集作补充：ChemCoTBench-V2 按 9 个粗类、先例划分按 S42–S44 留出模板。
   - 协议部件可以从通用 bench 借：
     - CL-Bench（NeurIPS 2026 E&D，T3）的 gain；
     - PATH-Bench（P）的 FWT / BWT 和 helpful / interfering 两类历史；
     - SEAGym（UR）的冻结验证与 replay；
     - RecurSciBench（P）的 evolve-then-transfer；
     - RSIBench（UR）的 held-out lift [A2][A8b][D1]。
   - 化学部分要补上：按化学距离划分 near/far、负迁移测试、泄漏审计（检索 floor、身份遮蔽、同系物分桶）。
   - 「审计修订」四份补遗扫完三大会 2023–2026 和 7 个 A 类会议 2024–2026 的录用列表后，仍没有找到化学任务流基准，这个缺口可以在论文里写成"经系统检索确认"。审计补到的可借部件：LongCoT 的同模板 50 实例（实例级技能复用）、REL-C 的关系复杂度课程、Retrieval-Retro 的年份划分、RetroOOD 的 ID→OOD 切分、MDK12-Bench 的跨年移位标注；"In-Context Examples Suppress Scientific Knowledge Recall"（COLM 2026，A）可作经验记忆的负对照，提醒把 exemplar 记忆与规则 / 技能记忆分开评 [Au-ICML][Au-N][Au-O]。
2. **检索**
   - 把 RxnOptBench 的孪生题改成主动检索设置：检索语料必须剔除来源表和 DOI，报告"检索效用 / 上下文先例 oracle"的比值。
   - 在先例划分上报告恢复了多少比例的 oracle 余量。
   - 在 MolQuest 上报告取证成本与准确率的 Pareto。
3. **步级验证**：这项属于给现有集加评测指标，不需要新数据。
   - 把 ChemCoTBench-V2 的 Type-I 验证器、CompleteRXN 的配平器和 oMeS 用作记忆准入门槛，作用在 ChemCoTBench V1 反应四类和 RxnOptBench 上；
   - 报告门的精度，与金标对照；
   - 门槛用的验证器不能同时充当主评分 [V-step]；
   - 「审计修订」准入门本身的精度可以在现成的 T3 集上测：SCI-VerifyBench 化学 500 例（ICLR 2026）测答案等价判定，MR-Ben 化学子集（NeurIPS 2024）测找错；VerifyBench（AAAI 2026，A）显示专用校验器化学准确率 96.48% 但召回不足，正好对应"宁可漏写、不可错写"的门槛设定 [Au-ICLR][Au-N][Au-O]。
4. **条件闭环**：把 RxnOptBench 的静态条件题接到 HTE 查表 campaign 上（GOLLuM，J；Olympus，J；Summit，J），报告跨 campaign 的前向和后向迁移，以及每个数据点的成本 [A4 G1、G4、G11]。这些数据是 J 级。「审计修订」审计补到两个 T3 出身的查表源：The Catechol Benchmark（NeurIPS 2025 D&B，实测流动产率）和 Sober-Look 池式 BO 套件（ICML 2024，5 个同构任务）；基线用 GAUCHE（NeurIPS 2023）。它们都是单体系或小规模，仍只能当 secondary [Au-N][Au-ICML]。
5. **催化长程**：用 OC20-Dense 的 pool 模式做 success@budget，再加 OC20NEB 能垒，格式沿用 MADE（预算 B、AF/EF、标准误）[A5]。数据现成（J），但缺 T3 出身，只能作案例。「审计修订」MARCEL（ICLR 2024，T3）的 Kraken / EE / BDE 可补一条均相催化的 pool campaign，使案例数据有 T3 出身；MaterialsPilot 任务集（NeurIPS 2026，T3）可作结构构建环节的对照。协议仍是自建的，定位不变 [Au-ICLR][Au-N]。
6. **分子设计**：PMO 加名称盲化和无 LLM 检索 floor [A4][E]。这只能堵漏洞；PMO 的 oracle 偏药物，按范围规则不作主线。
7. **需要新数据才能填的**：T3 级的极性有机机理基准（审计补到的 RMechRP 只覆盖自由基基元步，且没有 LLM 协议）、带真值的预算化催化 agent 基准、路线级可行性 critic（A3 G9′）、化学 T3 级的 LitQA2 对应物（C4 G5）。8 周内不建议把这些作为主贡献，至多做附录。

---

## 6. 已饱和或应避开的 bench

| 名称 | 级别 | 理由 | 若要用，能扮演的角色 |
|---|---|---|---|
| ChemBench（Nature Chem. 2025） | J | 选择题已饱和：Intern-S1 83.4、Grok-4 83.3、o3 81.6；在 Mini 上 o1-preview 约为最佳专家的 2 倍；分数随 harness 相差约 10 分；1,675 题按范围规则须排除 [V-qa][D1] | 不退化检查 |
| ChemBench4K（arXiv 2024） | P | 干扰项取自其他题的答案，存在跨题泄漏；检索 USPTO / PubChem 原记录即可大幅提分；25% 随机 [V-qa] | 不用 |
| RxnBench SF-QA（JCIM 2026） | J | 0.9626 已饱和，维护方已冻结，有泄漏警告 [V-ret] | 不用 |
| GPQA-Diamond 化学 / MMLU-Chem | A / 未定 | GPQA-Diamond 全集 SOTA 约 83%（Epoch，2025-05）；o1 在 MMLU-Chem 上 85.81；检索、工具和记忆在这两个集上都可能降分 [A1][C4][C2] | 负对照 |
| MolPuzzle（NeurIPS 2024 D&B） | T3 | o1 + K-MSE 0.787（ACL 2025，A）；约 216 题；教材分子、模拟峰表 [V-spec] | sanity |
| MolLangBench 识别 / 编辑 | T3 | 约 86%，识别可被 RDKit 算出 [A8a][A1] | 只报生成 |
| ChemCoTBench V1 理解 / 编辑 / 理化优化 | T3 | 有工具时饱和；Add、Del 各只有 20 题；判分可刷 [V-step] | 只用反应四类 |
| Retro*-190 / USPTO-190 | T3（venue 凭记忆） | ReTRACE v2 Audit@1 97.9（P）；RetrOrchestrator 94.21%（ICML 2026）；同一集合在 6 种协议下报 10.0–94.21 [A3] | 不作 headline |
| JMC2025 / FDA30 | P | Audit@1 99.3 / 96.7 [A3] | 不用 |
| PaRoutes（Digital Discovery 2022） | J | STR 已饱和；路线复现率只有 35–50% [A3] | 不用 |
| USPTO-50K top-k | J | 三组独立工作判定单一真值 top-k 失效；前沿模型训练截止前已公开 [A3] | 至多作次要表 |
| AA20 / OCD-GMAE62 | P | AdsMind 100% / 98.8%（P）[A5] | 案例 |
| Matbench Discovery（Nat. Mach. Intell. 2025） | J | A5 判为饱和；它是 MLIP 排行榜，不是 agent bench | 作 oracle 选择依据 |
| SciToolEval | P | 94%（未复核）[A2][E] | 不用 |
| ChemO / IChO 2025 | P | ChemLabs 93.6/100 [E] | 不用 |
| QM9S 谱→结构 | 未定 | MAST（ICML 2026，T3）94.89% [A6] | 不用 |
| MSD（Alberts，NeurIPS 2024 D&B） | T3 | 模拟谱；TAG-XMM（UR）91.19% [A6][V-spec] | 作工具训练源 |
| CompMat-Bench（前沿 backbone） | UR | GPT-6.2 Astra SF 97.9%，WF 100% [V-comp] | 只用中档 backbone |
| MatTools-49 | P | 已被 arXiv 2608.11224 用作记忆测试床，三轮重跑的是同一批题 [A2] | 不用 |
| PMO（未盲化） | T3 | 隐藏任务名后 GPT-4o-mini agent 从 14.44 跌到 4.85，无 LLM 检索 floor 12.16，相当于 agent 收益的 84%；有余量的只有约 6 个任务；oracle 偏药物，属范围边界 [A4][E] | 不作主线 |
| SciBench 化学（作 headline 时） | T3 | 直接作答已有 73.7；是竞争者的主场；版本与评分口径混乱 [V-quant] | 正面对比表 |
| QCBench（JCIM 2025） | J | 139/350 题来自 SciBench；评分器过严且有缺陷 [V-quant] | sanity（去重后约 187 题） |
| UGPhysics（ICML 2025） | T3（物理） | 不含化学；用 LLM judge；是竞争者展示迁移的主场 [V-quant] | 不用 |
| ChemRAG-Bench（作 headline 时） | A | 自带 USPTO 语料直接含答案（抽查 3/3 命中）；没有化学元数据 [V-ret] | always-retrieve 对照 |
| SpectrumWorld / SpectrumBench（KDD 2026） | A | 无许可证；生成类由 GPT-4o 打分；逆问题只有 20 题 [V-spec] | 不用 |
| SFE、ResearchClawBench、SGI-Bench | T3 / P / P | LLM judge；化学子集很小（SFE 范围内 180 条，RCB 1 题，SGI 约 38 题）[V-sci] | 至多作案例 |
| ScienceBoard、CURIE | T3 | 化学子集为 0 [V-sci] | 不用 |
| DiscoveryWorld | T3 | 唯一的化学主题在官方训练划分里 [V-sci] | 不用 |
| ChemMAS 评测集（ICLR 2026） | T3 | 主集私有；指标宽松；LLM 只在 ChemMAS 的候选池里排序 [V-rxn] | 只用其中的 90 题 RCR 做冒烟测试 |
| USPTO-Condition / HiRes | 未定 / P | 2016 年前的专利，污染重；催化剂槽被 None 主导；没有 LLM 结果 [V-rxn] | 作非 LLM kNN 基线参考 |
| MechBench、IRSpectra-Bench、MDGym | UR / UR / W | 数据未发布或无法确认能否公开 [V-mech][V-spec][V-comp] | 截稿前不可用 |
| AutoMat（COLM 2026） | A | 数据 gated 且不完整；LLM judge；最坏一遍约 51 万核时 [V-comp] | 不用 |
| SUPERChem（作 headline 时） | P | 第三方榜单上前沿已达约 75–80%（设置不同）；只有 500 题；版本不稳 [V-qa] | secondary |
| CatalystBench 抽取任务 | T3 | ME 0.98 已饱和；数据未发布 [A5] | 等发布后作案例 |
| MotifHallu（ICML 2025）「审计补充」 | T3 | 官能团存在性是非题，带 RDKit 子结构匹配即饱和 [Au-ICML] | 只作无工具幻觉探针 |
| C-Eval 化学科目（NeurIPS 2023 D&B）「审计补充」 | T3 | 中文考试回忆题，大概率接近天花板；前沿分数未查 [Au-N] | 不用 |
| K-12 / 考试类：STEM（ICLR 2024）、K12-Bench（NeurIPS 2026 E&D）、MDK12-Bench（AAAI 2026）、EXAMS-V（ACL 2024）「审计补充」 | T3 / T3 / A / A | 化学题偏易，化学只占一部分 [Au-ICLR][Au-N][Au-O] | 不用；MDK12 的跨年移位设计可借 |
| GNN / 势函数 / 电子结构数据集（QH9、QM1B、∇²DFT、EDBench、PubChemQH、Graphium、ECHO-Chem、OMol_CSH_58k、SCFbench 等）「审计补充」 | T3 | 审计补充的化学 T3 中 41 个被判 avoid，绝大多数属此类：没有 LLM 或 agent 协议 [Au-N][Au-ICML][Au-ICLR] | 至多作工具或 oracle 的数据源 |

---

## 7. 不一致与待核实

以下每条先说冲突，再说本文采用哪一版。

1. **RxnOptBench 的分数**
   - B2 checker 称 48.6 / 36.8 / 36.5 / 17.8"不在摘要里、未核实"；A3 checker 称"全部数字已复核"。
   - V-rxn 在 arXiv HTML 的 Table 2 中找到了这些数，但它们是历史快照 v0.2.4。现行 gold 是 v0.2.6-target-policy：dr / rr 轴不计分，65 个"表 × 轴"组合被排除。正式运行的设置是 reasoning `none`、max 2048 tokens。
   - **采用**：数字存在，但不是现行成绩，必须自己重跑。
   - A2 TL;DR 里的"36.8–49.6%"也就此解释清楚：36.8 是 MC_all，49.6 是 Gemini-3.1-Pro 的 FIB Hit。
2. **RxnOptBench 的可得性与先例性质**
   - A2 / A4 称测试集公开；A1 称许可未定。V-rxn 核实：HF gated（自动批准），自 2026-11-01 起为非商业许可，评测代码 MIT。
   - "先例"是同一张表里低到中产率的行，不是从文献检索来的，而且只有部分子集配对（V-rxn 推翻了 A2 的说法）。
   - "仅 2025 年论文"的说法已被 HF 卡改为"not exclusively 2025"。
3. **ChemCensor 引擎**：A3 称"engine closed"；B2 checker 更正为"可下载，但许可禁止 reward / RL / 复现"。**采用 B2。**
4. **URSA 级别**：部分行标 P；A3 checker 更正为 NeurIPS 2026 E&D poster（T3）。**采用 T3。**
5. **ChemCoTBench V1**
   - 正文写 1,495 题，附录表 5 合计 1,685；CoT 数据集有 22,000 / 17K / 约 20K 三种说法。
   - 数据被写成"open"，实际是 gated；许可三处矛盾。
   - InternAgent-1.5 的 0.86 改过 26 条真值。
   - 条件子任务最高是 0.23（DeepSeek-R1），不是 D2 写的 0.20。[V-step]
6. **ChemCoTBench-V2 的"过程落差"证据**
   - D2 / B1 把"条件排序 Type-I 99.4 vs Type-II 11.6"当作核心证据。V-step 指出条件排序 L1 为 35.3%，随机为 33.3%，Type-II 0.116 低于随机排序的 0.167。这只是一个接近随机的子任务，不能证明过程比结果差。
   - "SMILES 等价 94.3 vs 0.61"衡量的是能否手写出与 RDKit 逐字一致的规范化 SMILES，有工具时这个落差会消失。
   - **这两个数都不能写进论文的动机段。**
7. **MolLangBench 识别分**：A1 目录记 0.923，并注明 86.2 是定位均值；summary 和 A8a 记 86.2。未解决，引用时写明口径。
8. **MolecularIQ**
   - 许可：代码 MIT，数据卡没有 license 字段。早先几个 track 写的"未核实"应改成"数据许可未写明"。
   - 排行榜用不公开的后继版本。
   - "化学微调使 type-validity 降约 18 点"已由 V-qa 核实。
9. **SciBench 化学**
   - 有 229 和 223 两个版本；ChemAgent 用 1% 容差但混抄了 5% 容差的基线；Table 1 的 57.16 是未加权平均，加权应为 58.28。
   - QCBench 与 SciBench 的重叠（121 题）意味着同名投稿的跨基准迁移实验可能带泄漏。
   - 同名投稿的数字来自作者回复的缓存，今天无法打开原页 [V-quant]。
10. **QCBench 的"o3 49.7 vs Grok-4 49.7 矛盾"**（A1）：V-quant 已解决。前者是 84 题均衡子集上的 xVerify 分，后者是 350 题全集的 micro accuracy。350 题主表是 o3 46.8，Grok-4 43.3。
11. **ChemBench 与 ChemBench4K 混淆**：D2 把 Intern-S1 的 83.4 记成 ChemBench4K 的分数，实际是 Mirza 等的 ChemBench（2,788 题）[V-qa]。
12. **SUPERChem**
    - 论文 38.5 是在 633 题 All 集上测的，不是公开的 500 题；
    - "人类基线"是北大大二本科生，不是专家；
    - 余量应从"Very large"改为"moderate 且在快速收窄"。
    - [V-qa]
13. **MolQuest**：论文 530 例，仓库 535 例；"post-2025"只能确认"超过一半"；inchi 字段为空，无法按时间切分 [V-spec]。
14. **MolPuzzle**：所谓"GPT-4o 0.52 vs 人类 0.87"是 Stage-3 H-NMR 子任务的 F1。整题精确率是 0.014 vs 0.667，而且人类只做了 6 题。分子数有 200 / 216 / 217 三种说法 [V-spec]。
15. **FukuyamaBench**：A3 和 B2 把 8.3% 当作天花板，其实那是作者微调的模型；Set A 最高是 Gemini-3.0-Pro 的 22.3%。论文正文说 Set B "所有模型低于 5%"，与它自己的 Table 2（7.8%）矛盾 [V-mech]。
16. **oMeBench**
    - 47.6 的设置在 v4 里同时被称为 one-shot 和 zero-shot；
    - A1 把 o3 24.0、GPT-5 23.6 列为 v4 成绩，实际是 v1/v2 的数；
    - 评测集只有 196 条，">10k 步"来自训练用的 Silver；
    - ARR 投稿身份未能实时核实。
    - [V-mech]
17. **反应先例论文**
    - 检索用的是 ECFP 产物相似度，不是 DRFP（C2 写错了）；
    - Train-Full 语料没有发布，A3 写的"2.71M、CC BY 4.0"容易让人误以为语料已公开；
    - 2025 年专利对前沿 LLM 不算训练截止后的数据；
    - B1 写的"外部语料有害（18.12 vs 22.85）"只对 RXNGraphormer 语料成立；USPTO 语料是 24.13，高于无先例。
    - [V-ret]
18. **ChemRAG-Bench**：B1 / A1 称"1,932 题专家整理"，实际是从四个旧基准改编的；C4 称它是"primary headline"。V-ret 证实其 USPTO 语料直接含答案，**只能作 sanity**。
19. **RxnBench**：A1 / B1 记为 P（2025-12），实为 JCIM 66(10)（2026），D2 的写法是对的 [V-ret]。
20. **CompMat-Bench**
    - track 引用的最佳成绩（SF 90.4–91.5%、WR 75%）已过时，v1.1.0 显示 SF 97.9%、WF 100%；
    - "失败多为科学错误"只在工作流上成立（38/50），单步任务里科学错误与操作错误基本各半（42 对 44）；
    - 来源期刊不含 ACS Nano。
    - [V-comp]
21. **MADE**：A2 / A5 称"前沿数字未提取"，其实论文表 5 有 4 个底模的结果 [V-comp]。
22. **MDGym**：被写成"Public per paper"，实际数据未公开；ICLR 2027 投稿状态无法证实；典型失败是语法错误，不是编造数值（编造主要出现在 Qwen）[V-comp]。
23. **ScienceAgentBench**：化学 20 题按范围规则只剩 10 题；出图任务由 GPT-4o 判分；论文 SR 是 best-of-3；遗漏了 2026 年的 SAB-Verified（45.1）[V-sci]。
24. **SciAgentGym**：论文 259 题、化学 81 题，仓库只放出 131 条（化学 22 条）[V-sci]。
25. **SFE**：A2 写"Automatic"，实为 GPT-4o 0–10 judge [V-sci]。
26. **CatalystBench**：发布状态与规模没有核实；A1 note 13 仍写"规模与指标无法核实"，与目录行按 camera-ready 填的规模矛盾 [A1][A5]。**待核。**
27. **ChemCost**：测试集许可与"超过 90% 单步"的审稿意见都未核实；也没有 V 文件覆盖 [A2][F]。**待核，入表前须读 PDF。**
28. **"MassSpecGym in the Wild"**：被写成"under review"，实际被 NeurIPS 2026 E&D 拒稿，只是 GenBio 2026 workshop oral [B2]。
29. **ChemAgent 的增益口径**：+46%（只是 CHEMMC 子集）、19.48→57.16（few-shot direct 对比全系统）、记忆合计只有 +2.2（51.53→53.71）三种说法并存。**引用时写明口径** [E][F][V-quant]。
30. **同名投稿 ChemHarness 的数字**
    - F 列出的"+1.1~+2.9、5/7 个 backbone"找不到出处，与 Qwen2.5-7B 在 token 匹配下只有 +0.3 矛盾；
    - "抽象成工具"的效应有三种数字：−1.2~+0.6、−1.2~+0.3、−0.9~+0.6 [A8b][C2][F]。
31. **ICLR 2027 决定日期**：C2 和 E 写"1 月底"；C3 checker 与 V-quant（一手打开 iclr.cc）都是 2026-12-16。**采用 2026-12-16。** 这意味着在 ICML 摘要截止前就能知道同名投稿是否被接收。
32. **PMO 盲化论文 arXiv 2611.08522 的 venue**：E 的 Note 10 写 EMNLP 2026；checker 更正为 ACL ARR 投稿（UR）。**采用 UR。**
33. **GPQA-Diamond 超过 90%**：只是厂商声明，未核实 [A1]。**不引用。**
34. **Leak-CURBER（NeurIPS 2026 E&D，T3）**：只有一句描述，领域未述、无数字。引用时只说"已有相似度受控的防泄漏划分工作"。
35. **Retro*（ICML 2020）的 venue** 凭记忆写成，未复核 [A2]；**MMLU** 的原始 venue 本调研也未核实，表中列为"级别未定"。
36. **各 track 的计数**与表格行数对不上（A1、A5、A6、A8a、A8b、D2 均有），推测是去生物过滤删行造成的。本目录以实际 rows 合并为准。
37. **「审计」venue 更正**：Au-O 第 (e) 节指出 11 条 venue 过时（10 条 benchmarks，1 条 methods）。本目录改了其中 6 条的级别：ZSEE（ARR 投稿 → Findings of NAACL 2024）、NMRGym（arXiv → KDD 2026 D&B）、MatSciBench 与 ChemTable（arXiv → KDD 2026 AI for Sciences）、SCIPRM70K（仅 GitHub → KDD 2026 AI for Sciences）、LLMs as Lab Engineers（ARR 投稿 → Findings of ACL 2026）。MolQuest、MoleculeQA、SpectrumBench 原本已是 A，不动。AskChem 系统随 EMNLP 2026 System Demos 发表，但 bench 语料仍按预印本计。Chem-R 是 methods 行，不在本目录。**采用 Au-O**，但它只核对到会议列表页和标题，没有二次核实。JSON 里原值保留在 `*_before_audit`。
38. **「审计」重复与同源**：Au-O 把 OpenExp（Findings of ACL 2024）列为缺失，实际目录已有（来自 A3 的手工行）；Au-O 只比对了 16 个 rows 文件，没有比对这类手工行。已并入原行，不新增。RMechRP（NeurIPS 2023）与已有的 PMechDB / RMechDB（JCIM）同源，但它是另一篇论文提出的评测协议，作为新行保留，两行互相注明。
39. **「审计」各补遗的"已在目录"口径不同**：Au-N 与 Au-O 只比对 16 个 rows 文件的 889 个名称；Au-ICML 与 Au-ICLR 另外比对了合并后的 447 条目录。所以 Au-O 报的缺失数偏多 1 条（OpenExp）。Au-ICML 指出 digest 里 "Retrobench" 一行 venue 为空，合并目录已是正确的 FusionRetro RetroBench（ICML 2023），只需回写 digest。
40. **「审计」范围边界**：ActiveSciBench-Chem（NeurIPS 2026）是酶动力学定律发现，Olfactory Perception（NeurIPS 2026 E&D）与 FoodPuzzle（KDD 2025）是感官化学，按范围规则与 TasteBench 一并放在 2.19，只列名。

**入稿前必须读 PDF 或页面核实的数字**
- ChemCost 的许可与任务构成；
- RxnOptBench 在 v0.2.6 上的新分（`table2_target_policy.tsv` 受控，未读到）；
- MolecularIQ 闭源前沿的分数（需自测）；
- CatalystBench 是否已发布；
- PDB-600 是否公开；
- MADE 上反思类基线的具体数值；
- IRSpectra-Bench 的数据地址；
- 「审计补充」LongCoT 化学域在剔除蛋白模板后的 400 题口径分数与数据许可；
- 「审计补充」REL-C 是否发布；
- 「审计补充」MolQA 的性质 oracle 是否为学习模型；
- 「审计补充」The Catechol Benchmark 与 KinFormer 数据的发布条款；
- 「审计补充」MR-Ben、SCI-VerifyBench、STEPSTEM、BMMR 的化学题数（补遗都写"未述"）。

---

## 8. 覆盖度审计结论

四份补遗都在（`A_addendum_neurips`、`A_addendum_icml`、`A_addendum_iclr`、`A_addendum_other_a`，各有 .md 与 .json），没有审计失败的会议组。四组都是拉会议官方的完整录用列表，先用化学词表筛标题和摘要，再人工逐篇读，最后与目录比对。

### 8.1 各会议组的扫描与结果

| 会议组 | 扫描了什么 | 唯一标题数 | 找到的化学条目 | 已在目录 | 缺失（已并入本目录） | 范围外只计数 |
|---|---|---|---|---|---|---|
| NeurIPS（Au-N） | 2023–2026 主会 + D&B / E&D（含 Position），neurips.cc 官方 orals-posters JSON；2023–2025 摘要齐全，2026 年 E&D 全部 985 篇和主会 2,610 篇候选有摘要 | 23,090（3,584 / 4,538 / 5,858 / 9,110） | 92 | 53 | 39（37 行进表，2 行进 2.19） | 54 |
| ICML（Au-ICML） | 2023–2026 主会（含 Position），icml.cc 官方 JSON；2026 年逐篇抓 poster 页，6,628 篇全部有摘要 | 14,466（1,865 / 2,634 / 3,339 / 6,628） | 38 | 22 | 16（全部进表） | 18 |
| ICLR（Au-ICLR） | 2023–2026，iclr.cc 官方 JSON（主会 12,892 篇，TMLR/JMLR 转会论文也扫了但不计）；2026 年逐篇抓摘要，5,466 / 5,468 成功；按已知基准名补扫一轮；原目录里的 ICLR 化学行全部被独立找回，召回自检通过 | 13,178（1,584 / 2,296 / 3,830 / 5,468） | 51 | 25 | 26（全部进表） | 约 31 |
| 其他 A 类（Au-O） | ACL、EMNLP 2024–2026，NAACL 2024–2025（NAACL 2026 不存在），AAAI 2024–2026（经 OpenAlex），IJCAI、KDD、COLM 2024–2026，共 20 个会议·年份的主会列表；ACL 系与 AAAI 有摘要，IJCAI、KDD、COLM 只有标题，候选另抓摘要；ACL 系 7,336 个 workshop 标题扫过但不计 | 42,817 | 83 | 39（Au-O 报 38，漏算已有的 OpenExp） | 44（43 行进表，1 行进 2.19；OpenExp 并入原行） | 29 |
| **合计** | 三大会 2023–2026 + 7 个 A 类会议 2024–2026 | **93,551** | **264** | **139** | **125** | **约 132** |

- 原调研在这些会议上的化学条目召回率约 53%（139 / 264）：NeurIPS 58%，ICML 58%，ICLR 49%，其他 A 类 47%。
- 漏掉的主要是两类，对 headline 的影响很小：
  - 一类是给 GNN、势函数或电子结构模型用的数据集。审计补充的 125 条里 71 条被补遗判为 avoid，大多属于这类；
  - 另一类是带小化学子集的全科学基准，占 33 条。
- 补遗给的相关性分布：core_candidate 1 条（MolQA），secondary 44 条，case_study 9 条，avoid 71 条。四份补遗的 (c) 节都认为，缺失项中没有能替换现有主指标候选的条目。

### 8.2 对第 3–5 节的影响

- **第 3 节排序**：前 4 名（RxnOptBench、MolecularIQ、MADE、ChemCoTBench V1 反应四类）**不变**。打分表第 5 名起**有变化**：插入 LongCoT 化学域（第 5）、MolQA 聚合物设计部分（第 7）、REL-C（第 10），原第 5–12 名依次顺延。
- **第 4 节方案**：三套方案的 headline 不变，只补了 secondary 和案例臂。
  - 方案 A 加 LongCoT 化学域，并加一项门控校准（SCI-VerifyBench 化学、VerifyBench、MR-Ben 化学）；
  - 方案 B 加 Catechol / Sober-Look 条件闭环臂和 MARCEL 均相催化 pool；
  - 方案 C 只把 NMRGym 的级别改成 A。
- **第 5 节缺口矩阵**：改写 17 格。其中 3 格由 ✗ 改为 △：化学 QA 的步级验证、条件闭环的长程工作流、材料的检索。"任务流学习"一列仍全为 ✗。四组审计都没找到化学任务流基准，这一点现在可以写成"经系统检索确认"。
- 另外改了 6 个旧行的 venue 与级别（见第 7 节第 37 条）。

### 8.3 未能核查的部分

- **四组共同的限制**
  - OpenReview 的 API 与论坛页都返回 403 或人机验证，按规则没有绕过。所以审稿意见、camera-ready 细节、补充材料和多数许可证都没读到。录用状态以会议官方 virtual 站为准。
  - 规模、成绩和可得性大多取自官方摘要与 arXiv 摘要或正文，没有逐个打开仓库确认数据确实可下载。
  - 各会议的 workshop（AI4Mat、AI4Science 等）不在审计范围内。
  - `bench_synthesis` 与 `chem_oracles_tools` 两个 rows 文件不存在，Au-N 与 Au-O 比对时没有覆盖这两条线的手工行。合并时又按全目录查了一遍，只发现 OpenExp 一条重复。
- **NeurIPS**
  - 2026 年主会约 6,000 篇只按标题和 topic 筛过，只在摘要里提到化学数据集的方法论文可能漏检。
  - MLFF semiconductor、M²Hub、SuperCon3D、NoBOOM 四篇在 arXiv 上找不到。
  - MMMG、BMMR、MR-Ben、STEPSTEM、IndustryCode 的化学占比未核实。
  - The Catechol Benchmark 的发布条款未核实。
  - C-Eval、MMLU-Pro 化学部分的前沿分数未查。
- **ICML**
  - 大多数条目只读了摘要和 arXiv 正文中写数据集的段落。
  - NanoAssemblyGym、VisionED 没有 arXiv 版；EduFrameTrap 只读了 poster 页。
  - 只在正文里有化学子集、标题和摘要都没提化学的通用基准可能漏检。已知的边缘项有 WISE、OpenGPT-4o-Image、GooseReason、Adapting While Learning，均未收录。
- **ICLR**
  - ICLR 2027 投稿还在审，没有扫描，目录里的 UR 行仍来自原调研的抽样。
  - arXiv API 中途限流，ChiDeK、MolEditRL、NextHAM、OrbEvo、ATOM、SmellNet、Battery Fault、KinFormer、SOO-Bench、ECD、BatteryML 只依据 ICLR 官方摘要。
  - ScholScan、LiveXiv、ScImage 是否含化学未能确认。
  - KinFormer、SCI-VerifyBench、MRMR、ChiDeK、MolEdit-Instruct 等 9 项的可得性未核实。
- **其他 A 类**
  - ojs.aaai.org 与 DBLP 有机器人校验，改用 OpenAlex；KDD 的 ACM DL 没有尝试访问；Semantic Scholar 与 OpenAlex 的检索接口被限流。
  - IJCAI、KDD、COLM 只有标题：标题里既无科学词也无化学词的全科学基准可能漏检；IJCAI 2026 有 30 个编号空缺。
  - SciChart 与 ChemKGL 的 arXiv 版只核对到标题。OmniScience、"Don't Just Encode But See"、"From Outcomes to Mechanisms"、CrystalSTAR、AutoSchema 因找不到摘要没有收录。
  - SciToolBench、MDK12-Bench、EXAMS-V、MMMU-Pro、MegaScience 的化学子集来自论文正文，没有复核。
- **本轮仍未覆盖**：Nature 系与 JCIM、Digital Discovery 等期刊 2026 年的系统扫描；只发在 arXiv 上、原 track 没有引到的 2026 年预印本；三大会 workshop。
- **范围规则**：生物、药物、蛋白 / 配体、毒性、危险物质类条目四组共约 132 条，只计数，没有核对细节。ActiveSciBench-Chem（酶动力学）、Olfactory Perception、FoodPuzzle（感官化学）进了 2.19，只列名。
