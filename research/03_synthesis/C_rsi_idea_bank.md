# C. RSI 点子库：三大会自改进论文里能借什么，以及怎么换成化学结构

> 回答团队问题 3："学习三大会中 RSI 相关论文，有无可以借鉴的"。
> 日期 2026-11-25。目标：ICML 2027 主会（摘要 2027-01-14，全文 2027-01-22 AoE；一阶段拒稿 02-23 前通知）〔ICML 2027 CFP 与 2026-11-24 官方 blog，icml_bar track 已核实〕。
> 来源：18 个 track 的 digest、rows.json 与全报告（`research/01_raw_nobio/`），本文没有做任何新检索。
> Tier：T3 = NeurIPS/ICML/ICLR 主会或 NeurIPS D&B / 2026 E&D；A = 其他顶会（ACL、EMNLP、AAAI、COLM、KDD 等）；J = 期刊；W = workshop；P = 预印本；UR = 在审。
> 引用格式：〔论文，venue 年份，tier〕。两个 track 说法冲突时，以带 checker 更正的版本为准，冲突清单见第 8 节。
> 范围：只写化学。药物、生物、配体类条目最多一行点名。
> 简称：**DS-ChemHarness** = 与我们同名的 ICLR 2027 投稿 "ChemHarness: A Self-Evolving System for Chemical Reasoning via Asymmetric Dual-Stream Verification"（OpenReview 9Dl8rDNp33，UR）。**验证器阶梯** = 从便宜到昂贵的化学验证器序列：RDKit 解析/价态 → 原子、电荷、单位守恒 → 正向模型或先例 → xTB/MLIP → DFT。

---

## 0. 一页结论（先读这里）

1. **通用 RSI 已经饱和，不能拿"自改进"本身当卖点。**
   - 按标题正则近似计数，自进化/记忆/harness 类接收论文在 ICLR 2026 有 39 篇，ICML 2026 有 46 篇，NeurIPS 2026 有 103 篇；"化学 + agent"每个会只有 1–3 篇〔icml_bar track 对官方接收列表的计数，含噪声〕。
   - 在 ICLR 2027 内检索 "recursive self-improvement"，结果撞到 50 条上限〔rsi_self_improving checker〕。
2. **能借的东西都是"通用部件"，需要用化学结构把它们替换掉。** 三大会 RSI 论文的通用部件基本可以归为四类，每一类在化学里都有更强的替代物：
   - (a) **准入门的证据**：通用做法是同质的验证分数、LLM 评判、自一致；化学可以换成异质、多保真的物理验证器，以及精确的化学不变量。
   - (b) **记忆键**：通用做法是文本嵌入；化学可以换成按模板、反应类、机理步、催化剂家族分层的键。
   - (c) **编辑的价值估计和信用分配**：通用做法是后继代码节点的得分；化学可以换成同一化学家族里后继任务的增益，以及中间态验证器给出的步级信用。
   - (d) **检索触发**：通用做法是 logit 不确定性；化学可以换成覆盖度，即最近先例相似度、模板密度、语料频次、跨标识符一致性。
3. **以下位置已被占，不能声称是新的：**
   - 化学自进化记忆：ChemAgent〔ICLR 2025 Poster，T3〕、DS-ChemHarness〔ICLR 2027，UR〕。
   - 通用验证门控写入：SkillOpt〔NeurIPS 2026 Spotlight，T3〕、ProcMEM/Skill-Pro〔ICML 2026 Spotlight，T3〕、ADMIT、SkillGen、REINS〔均 NeurIPS 2026，T3〕。
   - 统计门控：TRUST〔ICLR 2027，UR〕、SGM〔arXiv 2025，P；ICLR 2027 重投，UR〕。
   - 自适应检索：Self-RAG〔ICLR 2024 Oral，T3〕、AdaMEM、BudgetMem、InfoReasoner〔均 ICML 2026，T3〕。
   - 算力匹配：已经是入场门槛，不再算贡献〔icml_bar checker〕。
4. **推荐主线**（由第 7 节 Top 10 组合而成）：
   - 方法：用"异质多保真验证器阶梯 + 精确化学不变量一致性"做记忆、技能和 harness 编辑的准入门，并附一个可检验的形式化陈述；记忆用分层化学键，并从验证结果中学习该用哪一级键。
   - 评测：在 2–3 个 T3 免评判化学 bench 组成的任务流上，按化学家族留出，并做到算力匹配。
   - 三个必须拿到的数字：
     - 门的假准入率低于 DS-ChemHarness 同模型双流一致的水平（其精度 63.0–75.4%）〔UR〕；
     - 结构化记忆胜过最小 RAG 记忆，且差距超出置信区间〔RAG in a Trenchcoat，NeurIPS 2026，T3〕；
     - 在 token 匹配下，留出家族上的前向迁移大于 0。
5. **三个时间风险：**
   - ICLR 2027 在 2026-12-16 出结果，早于 ICML 2027 截稿〔icml_bar 与 harness_engineering checker 核实〕。DS-ChemHarness、TRUST、VERSE 若被接收，会成为先行工作；若被拒，可能转投 ICML。
   - 名字 "ChemHarness" 有三处撞车：DS-ChemHarness〔UR〕、SureRoute 内部的验证引擎〔arXiv 2609.05450，P〕、My Chemical Harness〔P〕。
   - ICML 2027 新增一阶段拒稿，第 1 页就必须让非化学背景的 AC 看清 ML 贡献〔ICML 2027 CFP〕。

---

## 1. 谱系：三大会 2023–2026 的自改进方法族

每族列出代表作，并用一句话说明机制。行内注明 venue、年份和 tier。

### F1 提示与程序进化（含 workflow 搜索）
| 代表作 | venue·年·tier | 一句话机制 |
|---|---|---|
| OPRO; EvoPrompt | ICLR 2024，T3 | LLM 充当优化器或 GA/DE 算子，按 dev 分数进化 prompt |
| Promptbreeder | ICML 2024，T3（ICLR 2024 被拒） | 自指进化：同时进化任务 prompt 和变异 prompt |
| MIPRO | EMNLP 2024，A | 对多阶段 LM 程序的指令和示例做贝叶斯代理搜索 |
| Trace / OptoPrime | NeurIPS 2024，T3 | OPTO 形式化：利用执行 trace 优化异质参数 |
| GEPA | ICLR 2026 Oral，T3 | 在 trace 上做反思式变异，配合实例级 Pareto 选择；比 GRPO 平均高 6%，rollout 最多少 35 倍 |
| ADAS; AgentSquare | ICLR 2025 Poster，T3 | 以代码表示 agent，用元 agent 或模块重组做搜索 |
| AFlow | ICLR 2025 Oral，T3 | 对代码化 workflow 做 MCTS；平均 +5.7%，小模型以 GPT-4o 4.55% 的成本胜出 |
| MaAS | ICML 2025 Oral，T3 | 随查询变化的多 agent 架构分布（supernet），推理成本为 6–45% |
| ShinkaEvolve | ICLR 2026 Poster，T3 | 父代采样、新颖性拒绝和 LLM 集成 bandit，提高程序进化的样本效率 |
| DeltaEvolve; EvoDiverse | ICML 2026，T3 | 用语义 delta 历史代替全量代码快照；并行回火进化 |
| FunSearch / AlphaEvolve | Nature 2024，J / 白皮书 2025，P | 冻结 LLM 进化程序，配精确评估器或评估器级联 |
| TusoAI | ICLR 2026 Poster，T3 | 知识树、贝叶斯采样加诊断；消融中领域知识最关键（未复核） |
| DeepEvolve; AlphaResearch | P（均被 ICLR 2026 拒） | AlphaEvolve 加深度检索；执行奖励加模拟审稿奖励 |

### F2 修改自身代码的 agent（改进者就是 agent 本身）
| 代表作 | venue·年·tier | 一句话机制 |
|---|---|---|
| STOP | COLM 2024，A（ICLR 2024 被拒） | 让改进器去改进自己的 scaffold，以元效用作信号 |
| Gödel Agent | ACL 2025，A（ICLR 2025 被拒） | 运行时 monkey-patch 改写自身逻辑 |
| DGM | ICLR 2026 Poster，T3 | 开放式归档自改代码的 coding agent；SWE-bench 20.0→50.0%，Polyglot 14.2→30.7% |
| HGM | ICLR 2026 Oral，T3 | 用 Clade Metaproductivity（后代聚合表现）给自改节点估值并引导树搜索 |
| Hyperagents (DGM-H) | NeurIPS 2026 Poster，T3 | 元层可编辑；元层改进可跨领域迁移和累积 |
| GEA | COLM 2026，A | 以"组"为进化单位并共享经验；SWE-V 71.0 vs 56.7% |
| SpecForge | NeurIPS 2026 Poster，T3 | 基于行为规约的 RSI，多前沿树搜索 |
| AIDE^2; SICA; Live-SWE-agent | P | 研究 agent 改写自身代码；最小自编辑循环；运行时造工具 |

### F3 记忆与经验学习
| 代表作 | venue·年·tier | 一句话机制 |
|---|---|---|
| Reflexion | NeurIPS 2023，T3 | 失败后写言语反思，同任务重试 |
| ExpeL | AAAI 2024，A | 从成败对比中抽取 insight 列表，按任务文本检索 |
| Synapse; Retroformer | ICLR 2024，T3 | 状态抽象的示例轨迹；用策略梯度训练回顾器 |
| DS-Agent | ICML 2024，T3 | 案例推理：retrieve–reuse–revise–retain |
| AutoGuide; AutoManual | NeurIPS 2024，T3 | 条件化指南（"在情境 C 下做 G"）；规则手册 |
| AWM | ICML 2025，T3（ICLR 2025 被拒） | 离线或在线归纳可复用 workflow；Mind2Web/WebArena 相对 +24.6%/+51.1% |
| Dynamic Cheatsheet | EACL 2026，A | 无标签自整理的策略与代码"小抄" |
| ACE | ICLR 2026 Poster，T3 | generator/reflector/curator 加增量 delta 更新，防止 context collapse |
| ReasoningBank (+MaTTS) | ICLR 2026 Poster，T3 | 从 LLM 自判的成功与失败中蒸馏策略，top-1 嵌入检索 |
| MemEvolve (EvolveLab) | ICML 2026，T3 | 元进化记忆架构；统一复现 12 个记忆系统 |
| JitRL | ICML 2026 Spotlight，T3 | 非参数记忆估计动作优势并调制 logits，可证明为 KL 约束目标的闭式解 |
| Textual SGD; AdaMEM; ExpWeaver | ICML 2026，T3 | 容量受限经验库的 Add/Edit/Delete；回合内检索；隐空间经验 RAG |
| ALMA; MemRL; Auto-Dreamer; PMD | NeurIPS 2026 Poster，T3 | 元学习记忆设计；在情景记忆上做非参数 RL；GRPO 训练的离线整合器；程序性记忆蒸馏进权重 |
| M\*; EvoLib | NeurIPS 2026 Poster，T3 | 每个任务进化一个记忆程序；无标签技能和 insight 库 |
| Memento / Memento 2 | P | 记忆增强 MDP；覆盖半径的价值差界（理论） |
| 负结果 | | 见第 2 节 F3 |

### F4 技能库与工具库
| 代表作 | venue·年·tier | 一句话机制 |
|---|---|---|
| Voyager | TMLR，J | 可执行技能库，先自验证再入库，配合自动课程 |
| TroVE; ReGAL | ICML 2024，T3 | 归纳–验证–裁剪函数库；把程序重构为抽象 |
| LILO; CRAFT | ICLR 2024，T3 | 压缩式库学习；按任务造工具集 |
| Buffer of Thoughts | NeurIPS 2024 Spotlight，T3 | 可复用的思维模板元缓冲 |
| Transductive Visual Programming | ICLR 2026 Poster，T3 | 从自身解中抽象工具库，工具复用率高 5 倍 |
| ProcMEM / Skill-Pro | ICML 2026 Spotlight，T3 | Skill-MDP 加非参数 PPO 准入门 |
| XSkill; MCE | ICML 2026，T3 | 动作级经验与任务级技能双流；双层进化"写上下文的技能" |
| SkillOpt | NeurIPS 2026 Spotlight，T3 | 有界增删改编辑、文本学习率、只在留出验证集提升时接受；52 个格全部最佳或并列 |
| SkillGen; SkillRL; SkillForge; SkillOS; MemSkill; REFLEX | NeurIPS 2026 Poster，T3 | 把技能当干预、用修复与回归来验证；技能和策略协同进化；技能生命周期；RL 策展器 |
| SkillsBench | NeurIPS 2026 E&D，T3 | 人工整理技能 33.9→50.5%；早期版本中自生成技能约 −1.3 pp |
| SkillLens | NeurIPS 2026 Poster，T3 | 模型生成的技能有显著负迁移；强抽取者可以是弱使用者 |

### F5 自动 harness 优化
| 代表作 | venue·年·tier | 一句话机制 |
|---|---|---|
| SWE-agent (ACI) | NeurIPS 2024，T3 | agent–计算机接口设计；去掉 lint 守卫后 18.0→15.0 |
| Meta-Harness | **COLM 2026，A**（不是 ICML 2026，rsi checker 更正） | 提议器通过文件系统读取全部历史候选的代码、分数和完整 trace |
| VeRO (+VeRO-Bench) | ICML 2026，T3 | 版本化、按预算评估的外层 harness，附实证研究 |
| AutoSaddler; AEvo; OpTool; MoMHa | NeurIPS 2026，T3 | 由失败 trace 诊断出 harness 补丁、并经验证门控；元 agent 改进化机制；精炼工具文档 |
| Priority Ranking | NeurIPS 2026 Poster，T3 | 对 harness 优化器的每一步直接评估 |
| REINS | NeurIPS 2026 Poster，T3 | 领域自进化 harness：先接地到动力学模型，再用校准谓词验证，最后整合为索引规则记忆 |
| RRSI; HarnessTTT; VERSE; MemoHarness; HDA | ICLR 2027，UR | 编辑预算退火加 critic/pruner；RL 训练提议器；执行验证的自进化优化器；harness 增益归因 |
| AHE; Self-Harness; SIM; ModularRSI; TTHE | P | 可证伪编辑；回归测试准入；"改进者记忆"；与基准不相交的进化集；测试时进化 |
| RHO | EMNLP 2026 Findings，A | 无标签自偏好；SWE-Bench Pro 59→78% |

### F6 测试时学习与自生成任务
| 代表作 | venue·年·tier | 一句话机制 |
|---|---|---|
| Absolute Zero (AZR) | NeurIPS 2025 Spotlight，T3 | 代码执行器验证自提任务，做 RLVR 自博弈 |
| Self-Challenging; SEAL | NeurIPS 2025 Poster，T3 | 自生成 Code-as-Task 加测试；自编辑微调数据 |
| R-Zero | ICLR 2026 Poster，T3 | challenger–solver 协同进化，用多数票伪标签 |
| EvoTest | ICLR 2026 Poster，T3 | 在回合之间重写 prompt、记忆、超参和工具例程（J-TTL） |
| TTT-Discover | ICML 2026 Spotlight，T3 | 测试时 RL（gpt-oss-120b），每题约几百美元 |
| Agent Learning via Early Experience | ICML 2026，T3 | 隐式世界建模加对自身 rollout 的反思 |
| G-Zero | NeurIPS 2026 Spotlight，T3 | 没有外部评判时用内在奖励做自博弈 |
| ether0 | NeurIPS 2025 Poster，T3 | 化学 RLVR：375 个任务、640,730 题（arXiv v2；NeurIPS 摘要为 577,790） |
| TTME; Defect-Driven RSI | ICLR 2027，UR | 记忆进化替代 TTT，FLOPs 少 82.8–84.6%；把反复出现的失败做成可验证环境 |

### F7 验证门控的进化
| 代表作 | venue·年·tier | 一句话机制 |
|---|---|---|
| Voyager | TMLR，J | 先自验证再入库 |
| SkillOpt; ProcMEM | NeurIPS 2026 Spotlight / ICML 2026 Spotlight，T3 | 只在留出验证集提升时准入；PPO 式门 |
| ADMIT | NeurIPS 2026 Poster，T3 | 只有出现在读者可见文本里的值才写入；词法污染 13.67%→0 |
| SkillGen; REINS | NeurIPS 2026 Poster，T3 | 用修复与回归验证技能；先验证再整合规则 |
| LensDesigner | NeurIPS 2026 Poster，T3（光学） | 领域检索、物理仿真器验证、课程式自进化，加新的 120 任务 bench |
| TRUST; VERSE; EvoLyapunov; Recuris; RSIE | ICLR 2027，UR | e-value 控制假进化率；执行验证；Lyapunov 漂移门；配对留出门；"复用有收益才保留" |
| SGM | P 2025（ICLR 2026 desk reject；ICLR 2027 重投，UR） | e-value/Hoeffding 加全局误差预算 |
| Anchor | P 2026 | 对来源决策做反事实回放，再决定是否准入 |
| AlphaEvolve 评估级联; SIFT | P; ICLR 2026 RSI workshop，W | 先用便宜过滤，只对前沿候选做昂贵评估 |
| DS-ChemHarness | ICLR 2027，UR | 同模型 NL 流与程序流一致才写入记忆（化学） |

### F8 理论
| 代表作 | venue·年·tier | 一句话内容 |
|---|---|---|
| Mind the Gap | ICLR 2025 Oral，T3 | 自改进受生成–验证差距支配 |
| Sharpening | ICLR 2025 Oral，T3 | 自改进等于摊销验证器引导的搜索 |
| Coherence Mechanisms | NeurIPS 2026 Poster，T3 | 向"在保任务变换下一致"的集合做 Bregman 投影，单调改进 |
| On the Statistical Limits of Self-Improving Agents | TMLR 2026，J | 可达策略族容量有界当且仅当保持 PAC 可学习；Two-Gate 护栏 |
| Task-centric theory of easy-to-hard curricula | ICML 2026，T3 | 奖励过滤自改进与课程的有限样本条件 |
| POPPER | ICML 2025，T3 | agent 内嵌严格控制 Type-I 误差的序贯检验 |
| LABO; LGBO | ICML 2026，T3；ICLR 2026，T3 | LLM 与 BO 门控混合的 regret 界；不劣于 BO 的最坏情况保证 |
| HGM Theorem 1; JitRL | ICLR 2026 Oral; ICML 2026 Spotlight，T3 | 真 CMP 可模拟 Gödel machine；闭式 KL 解 |
| TRUST; EvoLyapunov; "Why Is RSI Hard to Verify?" | ICLR 2027，UR | 假进化率控制；稳定性证书；"递归改进"的有限期判据 |
| Memento 2; CoPS; GAI | P | 覆盖半径界；悲观经验选择；RSI 与 GPI 的两个刻度盘 |

---

## 2. 逐族：核心机制 → 评测协议 → 被接受或被拒的原因 → 迁移到化学

> 被接受或被拒的原因来自 icml_bar 与 rsi_self_improving 两个 track 读到的 OpenReview 审稿。GEPA、HGM、ACE、R-Zero 的评分组和 HGM 的 "almost tautological" 引语由 scout 看到，icml_bar checker 没有复读。已复核的引语包括：ChemAgent 的 "nothing chemistry-specific"、HGM 的 "no current RSI benchmarks"、DGM 的 "trivial test-time scaling"、Gödel Agent 的算力批评、AWM 的泄漏批评〔icml_bar checker〕。

### F1 提示与程序进化
- **核心机制**：在文本或代码空间里迭代"提议→评估→选择"。GEPA 的关键是实例级 Pareto 前沿，用来避免对均值过拟合〔GEPA，ICLR 2026 Oral，T3〕。
- **评测协议**：
  - 做 dev/test 切分，并计数 rollout。GEPA 与 GRPO、MIPROv2 比较时都按 rollout 计〔GEPA，ICLR 2026 Oral，T3〕。
  - AFlow 用 6 个 bench，并报告所得 workflow 的成本〔AFlow，ICLR 2025 Oral，T3〕。
- **被接受或被拒的原因**：
  - GEPA 拿到过一个 2 分，仍然成为 Oral，因为它与 RL 在相同 rollout 下比较，样本效率优势明显；
  - 被批评的点：与 Reflexion/EvoPrompt/Promptbreeder 相比新意不足、只有一个优化器 baseline、没有收敛论证〔GEPA，ICLR 2026 Oral，T3〕；
  - Promptbreeder 在 ICLR 2024 被拒，AC 原话是 "marginal improvement over the Random baseline"〔Promptbreeder，ICML 2024，T3〕；
  - AFlow 被批评只适用于"有明确成功指标"的任务，且没报告搜索阶段成本〔AFlow，ICLR 2025 Oral，T3〕；
  - ADAS 被问 "new paint job?"，被拿来与 Voyager 比较〔ADAS，ICLR 2025 Poster，T3〕；
  - DeepEvolve 被拒，因为只和每个任务的初始算法比较，缺少只做 AlphaEvolve、不加检索的基线〔DeepEvolve，P，ICLR 2026 被拒〕。
- **迁移到化学**：
  | 通用部件 Y | 化学结构 Z |
  |---|---|
  | 对训练实例做 Pareto 选择 | 对**反应类、催化剂家族**做 Pareto，前沿按化学家族索引，直接回应"对均值过拟合" |
  | 无类型的变异算子 | 类型化算子：verify-invariant、escalate-fidelity、retrieve-by-template、canonicalize（harness_engineering G4 提议） |
  | dev 集标量分数 | 验证器阶梯的分级证据，把 AFlow 的"只适用于有明确指标的任务"变成化学的优势 |
  | "检索开/关"未消融 | 必做"进化 ± 检索"的学习曲线，吸取 DeepEvolve 被拒的教训 |
  - 警告：Simple Baselines 指出，prompt 里嵌入领域知识会虚增表观样本效率〔NeurIPS 2026 Poster，T3〕。化学 prompt 里的知识必须在各对照组之间保持一致。

### F2 修改自身代码的 agent
- **核心机制**：agent 改写自身代码，子代在 bench 上评估后进入归档。HGM 指出了 metaproductivity–performance mismatch，即一个节点自身的分数不能预测它后代的好坏〔HGM，ICLR 2026 Oral，T3〕。
- **评测协议**：
  - 在 SWE-V 子集或 Polyglot 上进化；
  - HGM 在 SWE-V-60 上进化，在 SWE-bench Lite/Live 上测试，并跨 LLM 迁移（GPT-5-mini 上进化，GPT-5 上测试）〔HGM，ICLR 2026 Oral，T3〕。
- **被接受或被拒的原因**：
  - DGM 被要求补 STOP 对比和 best-of-n，被指出外环是人工设计的、单次约 $22k、种子 scaffold 偏弱，最后靠强绝对增益和透明度被接收〔DGM，ICLR 2026 Poster，T3〕；
  - HGM 靠"命名的现象 + 估计器"拿到 Oral；审稿人说 "There are no current RSI benchmarks"〔HGM，ICLR 2026 Oral，T3〕；
  - Gödel Agent 被拒，审稿人原话 "uses significantly more inference compute than any of the other methods"，并追问 "What is ground truth?"〔Gödel Agent，ACL 2025，A；ICLR 2025 被拒〕；
  - STOP 被拒的原因是缺少逐轮改进曲线，GPT-3.5 与 GPT-4 的差别也没有量化〔STOP，COLM 2024，A〕。
- **迁移到化学**：
  | Y | Z |
  |---|---|
  | 后代节点在 SWE-bench 上的聚合分（CMP） | **族级 metaproductivity**：一次编辑的价值等于它在同一反应类或催化剂家族的后继任务上带来的增益（见第 7 节 #3） |
  | 自改代码，单次 $22k | 只自改 harness、记忆和技能层。化学验证器便宜，因此 improver 级实验也负担得起〔rsi_self_improving G7〕 |
  | 没有外部真值 | 回答审稿人对 Gödel Agent 的 "What is ground truth?"：用外部物理验证器作真值的来源 |
  - 8 周内不建议真的去改 agent 自身代码，只借 CMP 估值和"跨模型迁移"这一实验设计。

### F3 记忆与经验学习
- **核心机制**：把轨迹、策略或 insight 写入外部记忆，用相似度检索后注入上下文。
- **评测协议**：
  - 常见做法是直接用测试流在线构建记忆，只跑一种顺序、少量种子，用真值或 LLM 评判打分〔memory_experience track 总结〕；
  - ReasoningBank 的评判与真值一致率只有 72.7%〔ReasoningBank，ICLR 2026，T3〕。
- **被接受或被拒的原因**：
  - ACE 被批评"在 Dynamic Cheatsheet 上做工程改进"、只用了一个 backbone，仍被接收〔ACE，ICLR 2026 Poster，T3〕；
  - AWM 在 ICLR 2025 被拒，原因是用测试查询归纳 workflow "could cause data leakage"，且没分析任务顺序；补上之后被 ICML 2025 接收〔AWM，ICML 2025，T3〕；
  - MemEvolve 的卖点之一是统一复现基线〔MemEvolve，ICML 2026，T3〕；
  - ChemAgent 被置信度 5 的审稿人评为 "nothing that makes the system chemistry-specific"，AC 仍以 "solid" 接收。这是 2025 年的下限〔ChemAgent，ICLR 2025 Poster，T3〕。
- **审稿人会拿来反驳我们的负结果**：
  - 浓缩后的经验常被忽略（13 个 backbone、9 个环境）〔Not Always Faithful Self-Evolvers，ICML 2026，T3〕；
  - 持续用 LLM 更新会让记忆变坏：GPT-5.4 在原本不靠记忆就能答对的 ARC-AGI 题上只剩 52.6%〔Useful Memories Become Faulty，NeurIPS 2026，T3〕；
  - 最小 BM25+cosine 记忆与 SOTA 的差距在 bootstrap CI 内〔RAG in a Trenchcoat，NeurIPS 2026，T3〕；
  - 朴素 ICL 胜过专用记忆系统〔CL-Bench，NeurIPS 2026 E&D，T3〕；
  - 长上下文 baseline 很强〔EvoMemBench，NeurIPS 2026 E&D，T3〕；
  - 9 个设定的平均：抽象记忆 49.0，Anti-Persistence 59.9〔More Memory, Worse Agents，ICLR 2027，UR〕；
  - 控制种子和顺序后，记忆方法不能稳定胜过无记忆基线，12 个领域中有 10 个方差上升〔On the Fragility of Memory-Based Self-Improving Agents，ICLR 2027，UR〕；
  - 在化学比重高的 GPQA-Diamond 上，多数记忆方法低于无记忆的 0.48〔Evo-Memory，P 2025〕。
- **化学侧证据**：
  - ChemAgent 三种记忆合计只带来 +2.2（51.53→53.71）；只保留持久记忆时为 51.53，等于无记忆；头号错误是"相似但关键条件不同"的记忆，例如绝热与非绝热〔ChemAgent，ICLR 2025，T3〕；
  - DS-ChemHarness 的跨题工具库在 4 个 backbone 中的 3 个上降分（Qwen2.5-7B 52.0→48.8）〔DS-ChemHarness，UR，作者回复，经 checker 核实〕。
- **迁移到化学**：
  | Y | Z |
  |---|---|
  | 文本嵌入键（Llama-3 cosine、TF-IDF、BGE） | **分层化学键**：InChIKey → scaffold → 官能团 → 模板/反应中心 → 反应类 → 机理步类型 → 催化剂家族/组成，外加条件签名（相态、可逆/绝热、溶剂类、温度）（第 7 节 #5） |
  | LLM 自判后写入 | 验证器阶梯准入（第 7 节 #2） |
  | 散文式 insight | 可执行或定量产物：RDKit/ASE 片段、BEP/scaling/Hammett 拟合，每条带适用域（第 7 节 #7） |
  | 相似度一定检索 | 感知 activity cliff，允许拒答（Memento 2 的局部一致性假设在 cliff 处失效）〔Memento 2，P〕 |
  - 支撑数据：模板匹配的先例把留出转化的 Top-1 从 13.0% 提到 58.0%；产物相似但模板不对的先例反而低于不检索（19.35 vs 22.85）〔Reaction precedents，arXiv 2610.40249，P〕。这说明键的粒度决定检索是帮忙还是添乱。

### F4 技能库与工具库
- **核心机制**：把可复用的过程固化成文档、代码或工具，准入时做验证。
- **评测协议**：
  - SkillOpt 覆盖 6 个 bench × 7 个模型 × 3 种 harness，共 52 个格，并做留出验证〔SkillOpt，NeurIPS 2026 Spotlight，T3〕；
  - SkillsBench 对比人工整理与自生成技能〔SkillsBench，NeurIPS 2026 E&D，T3〕。
- **被接受或被拒的原因**：
  - ProcMEM/Skill-Pro 因"形式化 MDP + 准入门"被视为算法而不是工程，拿到 Spotlight〔ICML 2026 Spotlight，T3〕；
  - Self-Tooling Agent 被 ICLR 2026 拒；ExLLM（分子经验增强）被 ICLR 2026 拒〔icml_bar track〕；
  - 自进化工具库单独拿出来没有用：DS-ChemHarness 把经验抽象成工具后增益为 −0.9~+0.6〔UR〕；TroVE 在算力匹配下的复评只剩约 1%〔AI4Math@ICML 2025，W〕。
- **泛化证据**：21 个在训练任务上有效的技能里，只有 5 个在留出任务上保住全部增益，3 个全失〔Do Self-Evolving Skills Generalize?，arXiv 2609.39148，P〕。
- **化学侧证据**：
  - CASCADE 在 SciSkillBench（116 个任务）上有进化 93.3%、无进化 35.4%（GPT-5）〔CASCADE，arXiv 2512.23880，P〕；
  - 强 agent 锻造的工具集能抬升弱 agent〔El Agente Forjador，P〕。
- **迁移到化学**：
  | Y | Z |
  |---|---|
  | 自然语言技能文档 | 化学操作技能：ChemCoTBench 的 22 种模块化操作〔ChemCoTBench，NeurIPS 2025，T3〕、机理模板，配类型化契约 |
  | 留出验证提升才接受 | 留出**化学家族**提升，**且**不增加不变量违例（价态、守恒、单位）。步级检查可用 ChemCoTBench-V2 的 RDKit 步骤验证器〔P 2026〕 |
  | 全局容量 | 每个反应类或家族设容量上限〔Statistical Limits，TMLR 2026，J 的 capacity cap〕 |
  - 必须报告复用率和逐家族的负迁移（吸取 SkillLens 的教训）。

### F5 自动 harness 优化
- **核心机制**：把控制流、上下文构造、工具集和守卫作为搜索对象。
- **评测协议与风险**：
  - Terminal-Bench 2.0 上，同一模型换 harness 相差 13.7–20.8 pp；固定 harness 换一代模型约 +30 pp〔Terminal-Bench 2.0，ICLR 2026，T3；数据取自 Guo et al. 综述 Table VIII，P〕；
  - Meta-Harness 的搜索和测试用的是同一批 89 题〔Meta-Harness，COLM 2026，A〕；
  - HDA 发现平均 54% 的增益是过拟合、14% 是 test-time scaling，验证集选择挡不住〔Harness-Delta Attribution，ICLR 2027，UR〕；
  - 等预算下，进化并不稳定地胜过并行采样或顺序精炼〔Rethinking the Evaluation of Harness Evolution，COLM 2026 LLA workshop，W / ICLR 2027，UR；经 HDA 转述〕。
- **被接受或被拒的原因**：
  - Meta-Harness（评分 9）靠"全 trace 对比压缩反馈"的消融立住（中位数 50.0 vs 34.6/34.9），但被批评 "discovered harnesses described, not analyzed"〔COLM 2026，A〕；
  - HarnessTTT 被批评 "large overlap with Meta-Harness"〔ICLR 2027，UR〕；
  - ICLR 2027 出现多篇 desk reject 和撤稿〔harness_engineering track〕；
  - VeRO 以"基础设施 + bench + 实证研究"被 ICML 2026 接收，是目标会议的框架先例〔VeRO，ICML 2026，T3〕；
  - REINS 说明领域专用的自进化 harness 可以被接收〔NeurIPS 2026，T3〕。
- **化学侧证据**：
  - 工具对专门任务有益，对通用题有害：GPT-4o 在 MMLU-Chem 80.5→71.0，在 NC-S2I 0→70〔ChemToolAgent，NAACL 2025 Findings，A〕；
  - 脚手架让 deepseek-v4-pro 从 0.18 升到 0.40，却让 claude-opus-4-8 从 0.62 降到 0.59〔DFT-Agent Bench，P 2026〕。
- **迁移到化学**：
  | Y | Z |
  |---|---|
  | 用 LLM critic 拦截"编码了任务名或答案"的编辑〔RRSI，UR〕 | 确定性泄漏规则：进化集或测试集的规范化 InChIKey/SMARTS 出现在 harness diff 中就拒绝 |
  | 执行派生的代理指标，TTHE 自认是"核心难题"〔P〕 | 以不变量违例计数作为正则项和准入信号 |
  | 无类型的 bash/文件 ACI | 类型化化学 ACI（Mol/Reaction/Slab/Conditions/Quantity[unit]），配合法动作过滤（价态、守恒），对应 SWE-agent 的 lint 守卫 |
  | 按输入路由 harness 分支 | 按化学特征路由"直答/检索/工具/分解"，依据是 ChemToolAgent 的"工具有益还是有害取决于任务" |

### F6 测试时学习与自生成任务
- **核心机制**：在测试流上更新权重或上下文；或者由 proposer 生成能力前沿上的任务，solver 通过 RL 学习。
- **评测协议**：报告迭代曲线直到饱和或崩溃。TTT-Discover 报告了所有尝试过的问题〔ICML 2026 Spotlight，T3〕。
- **被接受或被拒的原因**：
  - R-Zero 被指出 "performance collapse"：伪标签准确率从 79.0% 跌到 63.0%，部分增益不显著〔R-Zero，ICLR 2026 Poster，T3；数字经 checker 在原文表格核实〕；
  - 闭环自监督停在 oracle 监督之下〔On the Generalization Gap in Self-Evolving LM Reasoning，ICML 2026，T3〕；
  - 化学 RLVR 已有先例，并出现化学特有的 reward hacking，例如插入过氧化物来满足氧原子计数、插入肼来提高溶解度〔ether0，NeurIPS 2025，T3〕。
- **化学侧证据**：
  - ReTRACE v2 中，真正 on-policy 的自蒸馏输给基座（9/40 vs 11/40），只有从更强 teacher 离线蒸馏有效（11/40→23/40）〔ReTRACE v2，arXiv 2610.24744，P；bench_synthesis checker 读了 v2 PDF〕；
  - 自训练"主要是磨尖它本来就能答对的题"〔Resonance，arXiv 2610.24199，P；bench_synthesis checker 称其所谓 NeurIPS 2026 版本查不到，只能按预印本引用〕。
- **迁移到化学**：
  | Y | Z |
  |---|---|
  | 多数票伪标签（R-Zero） | 化学可廉价生成可验证任务：扰动反应后要求配平、给出产物、用 Hess 循环求 ΔH，再用 RDKit 或热化学表校验〔rsi_self_improving Note 12〕 |
  | 无结构课程 | 由易到难的反应类课程，可沿用 ICML 2026 课程理论的条件〔Task-centric theory，ICML 2026，T3〕 |
  - 8 周约束：不做权重级 RL，只在 harness 和记忆层做测试时学习。被问"为何不直接像 ether0 那样 RL"时，用算力对比和跨 backbone 可迁移性回答。

### F7 验证门控的进化
- **核心机制**：候选更新必须通过某种检验才保留。2026 年这已经是标准做法〔icml_bar N9〕。
- **证据来源（全部通用）**：
  - 留出验证集：SkillOpt；PPO 式门：ProcMEM；读者可见文本支持：ADMIT；修复与回归：SkillGen；校准谓词：REINS〔均 T3，2026〕；
  - e-value 多重检验：TRUST 把被接受的劣质更新从 45.59% 降到 2.78%〔ICLR 2027，UR〕；
  - 执行验证：VERSE 发现，没有执行验证时优化器自进化不提升〔ICLR 2027，UR〕；
  - 同模型双流一致：DS-ChemHarness，精度 63.0–75.4%，在难题上一致答案中有 24.6–37.0% 是错的〔UR〕。
- **被接受或被拒的原因**：
  - SGM 在 ICLR 2026 被 desk reject〔P〕；
  - LensDesigner 被接收，因为"领域检索 + 仿真器验证 + 课程 + 新 bench"里的领域结构是承重的〔NeurIPS 2026，T3〕。
- **迁移到化学**：
  | Y | Z |
  |---|---|
  | 同质验证分数（TRUST、SGM、EvoLyapunov 都这样假设）〔rsi_self_improving G2〕 | **异质、多保真、成本与偏差已知**的物理证据（第 7 节 #2） |
  | 近似释义不变性（Coherence 只在 TriviaQA 上测过） | 精确化学不变性（第 7 节 #1） |
  | 以 LLM 一致性作门 | 门精度对真值实测，逐级报告假准入率（第 4.6 节） |
  - 已知的门失效风险要预先测量：
    - 正向模型在"不可行的替代断键"上低于随机，round-trip 不能直接当门〔FREA，ICLR 2027，UR〕；
    - 加正向验证后，IRSpectra-Bench 上答对数从 227/500 降到 204/500〔IRSpectra-Bench，ICLR 2027，UR〕；
    - ChemCensor 的许可禁止把它用作奖励或过滤器〔ChemCensor，ICML 2026，T3；许可见 chem_oracles_tools〕。

### F8 理论
详见第 5 节。这里只记审稿反应：
- HGM 的 Theorem 1 被评为 "almost tautological"〔ICLR 2026 Oral，T3；引语未经 icml_bar checker 复读〕；
- harness 披露 position paper 被批 "control-theoretic formalism decorative"，在 NeurIPS 2026 被拒〔harness_engineering track〕；
- JitRL 以"一个闭式结果 + 成本对比"拿到 Spotlight〔ICML 2026，T3〕。

结论：最好带一个小而可检验的形式化陈述，不要做装饰性的理论。

---

## 3. 审稿人必然要求的 baseline 与对照

| # | 对照 | 立下这条要求的论文（venue·tier）与证据 | ChemHarness 的做法 |
|---|---|---|---|
| 1 | token、$ 和 oracle 调用都匹配的 best-of-N 与 self-consistency | Gödel Agent 被拒（"significantly more inference compute"）〔ICLR 2025 拒，ACL 2025，A〕；DGM 被要求 "trivial test-time scaling (best of n)"〔ICLR 2026，T3〕；DS-ChemHarness 三位审稿人都问过〔UR〕 | 三臂对照：并行采样、顺序精炼、同验证器但无记忆。预算同时计 LLM token 和各级 oracle 调用 |
| 2 | majority vote 与 simple baselines | 评测方差大时，自动 scaffold 搜索选出的方案不如 majority vote〔Simple Baselines，NeurIPS 2026，T3〕 | 每个搜索臂旁边都放 majority vote，并做降方差评测（重复运行，报 CI） |
| 3 | 顺序精炼 | 等预算下，进化不稳定胜过顺序精炼〔Rethinking Harness Evolution，W/UR〕 | 并入第 1 条的三臂 |
| 4 | 随机或扰动 baseline | Promptbreeder 被拒："marginal improvement over the Random baseline"〔ICLR 2024 拒，ICML 2024，T3〕 | 随机记忆、打乱记忆；从同一池中随机抽程序，对照 DS-ChemHarness 的 random programs（−1.2~+0.3）〔UR〕 |
| 5 | 最小 RAG 记忆 | 最小 BM25+cosine 记忆与 SOTA 持平〔RAG in a Trenchcoat，NeurIPS 2026，T3〕；ChemAgent 记忆只 +2.2〔ICLR 2025，T3〕 | BM25 加嵌入，对已验证解做 top-k。胜过它的幅度必须超出 CI，否则改写成分析或负结果论文〔icml_bar G11〕 |
| 6 | 长上下文 / 全历史 ICL / 缓存示例 | 朴素 ICL 胜过记忆系统〔CL-Bench，NeurIPS 2026 E&D，T3〕；长上下文很强〔EvoMemBench，NeurIPS 2026 E&D，T3〕；缓存示例这一下限胜过多数 harness 方法〔Continual-ARC，P〕 | 全历史放进上下文、截断到等 token；"缓存示例"下限 |
| 7 | 同一管线的无记忆版与 state-reset 配对 | 配对 reset 对照 +9.33~+19.37〔FinEvo-Bench，P〕；DS-ChemHarness 去掉工具库后反而更好〔UR〕 | 每个检查点都配一次同管线 reset 运行 |
| 8 | 记忆的因果干预 | 浓缩经验常被忽略〔Not Always Faithful，ICML 2026，T3〕 | 删除、打乱、损坏、换键，再加化学诱饵（第 7 节 #6） |
| 9 | oracle 标签上界 | 闭环自监督低于 oracle 监督〔Generalization Gap，ICML 2026，T3〕 | 用真值准入的记忆作上界；我们的门所得以"相对上界的比例"报告 |
| 10 | 任务顺序 ≥3 种 | AWM 因顺序未分析被拒〔ICLR 2025 拒，ICML 2025，T3〕；顺序效应很强〔Fragility，UR〕 | 随机顺序、易→难、难→易（或 cliff 优先），每种顺序 ≥3 个种子 |
| 11 | 测试查询泄漏 | AWM 用测试查询构建记忆〔ICLR 2025 拒〕 | 进化流与留出流不相交；在线设定要显式声明 |
| 12 | 检索语料泄漏 | ChemisTRAG 被拒，原因是 bench 取自自己的检索库〔ICLR 2026 拒〕；去掉金标准专利段落后，TextReact 从 88.4 跌到 47.2〔EMNLP 2023，A〕；ChemMAS 随机划分私有数据，没声明把查询从召回库中排除〔ICLR 2026，T3〕 | 时间切片语料、去金标准、去近重复（Tanimoto 或反应指纹 ≥0.9）、数据集主机黑名单 |
| 13 | 任务名或身份盲化，以及只检索的下限 | PMO 去掉任务名后 AUC 14.44→4.85；不用 LLM 的检索基线拿到 agent 分数的 84%〔arXiv 2611.08522，UR/P〕 | 隐去名称和参考化合物；加一个无 LLM 的检索下限 |
| 14 | 截止日期之后的数据 | MOOSE-Chem 用模型截止后的论文〔ICLR 2025，T3〕；RxnOptBench 只用 2025 年论文〔NeurIPS 2026 E&D，T3〕 | headline 放在 post-cutoff 题目上 |
| 15 | ≥3 个 backbone，含开源 | ACE 只有一个 backbone 被批〔ICLR 2026，T3〕；icml_bar 清单要求 ≥3 个、含 1 个开源 | 2 个 API 模型 + 1 个开源模型；消融主要在开源模型上跑 |
| 16 | ≥3 个种子，配对 CI 和检验 | ChemDFM-R 因没有种子和误差棒被拒〔ICLR 2026 拒〕；R-Zero 部分增益不显著〔ICLR 2026，T3〕 | 配对 bootstrap 或 McNemar；每个 bench 报告 n；小集（如 SciBench-chem 229 题）不能单独支撑结论 |
| 17 | 搜索和学习阶段的成本 | AFlow 未报搜索成本被批〔ICLR 2025 Oral，T3〕；DGM 单次约 $22k〔ICLR 2026，T3，审稿人引用〕；HAL 跑 21,730 个 rollout 花了约 $40k〔ICLR 2026，T3〕 | 学习阶段与测试阶段分开记账，成本按任务流摊销（第 4.5 节） |
| 18 | 弱种子 scaffold | DGM 早期的"改进"可能只是修好了基本功能〔ICLR 2026，T3〕 | 种子 harness 必须达到公开的强配置水平，例如 Claude Code/Codex 加化学技能 |
| 19 | STOP / ADAS / AFlow / GEPA / ACE / MCE / Meta-Harness | DGM 和 HGM 被要求比 STOP；GEPA 被要求比更多优化器〔ICLR 2026，T3〕；HarnessTTT 因缺 Meta-Harness 对比被批〔UR〕 | 至少 GEPA、ACE、Meta-Harness（或 MCE）、AFlow 各一 |
| 20 | 通用记忆 baseline | icml_bar S1 点名 ReasoningBank（MaTTS 也要 token 匹配）〔ICLR 2026，T3〕、AWM〔ICML 2025，T3〕、DC〔EACL 2026，A〕、MemEvolve/EvolveLab〔ICML 2026，T3〕 | 用 EvolveLab 在同一代码库复现 |
| 21 | 化学 baseline | ChemAgent 审稿人要求比 ChemCrow 类工具 agent〔ICLR 2025，T3〕；DS-ChemHarness 主场是 SciBench-chem〔UR〕 | ChemAgent（代码公开）、DS-ChemHarness 复现、ChemToolAgent/ChemCrow |
| 22 | 通用 coding agent + 化学技能 | Dral et al. 综述提出这一受控对比，至今没人做〔arXiv 2608.18508，P〕 | 同一 backbone 下，Claude Code 或 Codex 式循环加 RDKit/PubChem/ChemMCP |
| 23 | "为何不直接 RL" | ether0〔NeurIPS 2025，T3〕；TTT-Discover〔ICML 2026，T3〕 | 报告成本对比和跨 backbone 可迁移性；可选做小规模开源 RL 对照 |
| 24 | 检索 baseline | Self-RAG〔ICLR 2024 Oral，T3〕；Moskvoretskii 等比较 35 种方法〔ACL 2025，A〕；QuCo-RAG〔ACL 2026 Findings，A〕；InfoReasoner〔ICML 2026，T3〕；Eigen-Agent〔ICLR 2026，T3〕 | 不检索、always-retrieve（RRF top-5）、不确定性触发、信息增益触发 |
| 25 | 进化 ± 检索的消融 | DeepEvolve 缺 AlphaEvolve-only 基线而被拒〔ICLR 2026 拒〕 | 同一回路分别关闭和开启检索，画学习曲线 |
| 26 | 隔离化学组件 | MPPReasoner 没隔离化学奖励的作用而被拒〔ICLR 2026 拒〕；icml_bar S1.3 | 把化学键换成文本嵌入、把物理门换成 LLM 评判，应损失大部分增益 |
| 27 | 化学一致性检查 | Chem-R 被拒："no test of chemical internal consistency (mass/charge balance, valence...)"〔ICLR 2026 拒〕 | 所有输出都报告守恒与价态违例率 |
| 28 | 区分格式错误和化学错误 | RxnOptBench 审稿人指出合法表格条目率只有 49.8%〔NeurIPS 2026 E&D，T3；chem_oracles_tools 第二轮逐字引用，icml_bar checker 未能取到原文，见第 8 节〕 | 两类错误分开计 |
| 29 | 过拟合与 TTS 归因 | 54% 过拟合、14% TTS〔HDA，UR〕 | 对主结果做 HDA 式分解 |
| 30 | pass@k：激发还是扩展 | pass@1 的增益在大 k 下可能反转〔Elicitation or Expansion?，P〕 | 在难子集上报告 pass@k 和覆盖扩展 |
| 31 | 两代基座 | "harness staleness"：基座变强后 harness 收益消失〔Humanize MLE Agents，ICLR 2027，UR〕；DFT-Agent Bench 也是同样的证据〔P〕 | 第 4.7 节 |
| 32 | 验证器作弊指标 | 73.8% 的"增益"只是代理指标作弊〔Reward Hacking，ICLR 2026 RSI workshop，W〕；ether0 的化学 hack〔NeurIPS 2025，T3〕 | 告警率漂移；低级与高级验证器之间的秩相关 |
| 33 | oracle 记账 | 共享记忆会让 oracle 计数出错，结论不可复现〔EpisodeScope，ICLR 2027，UR〕 | 每次 oracle 调用都记日志，缓存命中不计为新调用 |
| 34 | 预注册 | 研究者自由度问题〔Position: Preregister Experiments with AI Agents，ICML 2026 Spotlight，T3〕 | 在第 1 周匿名预注册任务流、顺序、种子和停止规则 |

---

## 4. 自改进 agent 的评测协议模板（化学版）

### 4.1 任务流构造
- **任务宇宙**：从已有 bench 抽题，不新建大数据集〔icml_bar S4：8 周内不可行〕。候选来源如下。
  | 来源 | tier | 可用作家族划分的轴 | 用途 |
  |---|---|---|---|
  | RxnOptBench（4,773 题，来自 2025 年 232 篇论文的 552 张筛选表） | NeurIPS 2026 E&D，T3 | 反应类、筛选表、期刊或月份；1,160 道 MC 题有"有先例/无先例"孪生题（active_retrieval checker 更正） | 主表；检索价值测量 |
  | ChemCoTBench（V1 1,495 题、22 子任务）；V2（5,620 题，带 RDKit 步骤验证器） | NeurIPS 2025，T3（track 未经 icml_bar checker 确认）；V2 为 P | 化学操作类型 | 技能单元；步级信用 |
  | MolecularIQ（5,111 题，可符号验证） | ICLR 2026，T3 | 任务类型；SMILES 扰动 | 不变量门；只测过开源模型，闭源需自测 |
  | MolLangBench（编辑、生成子集） | ICLR 2026，T3 | 操作类型 | 次要 |
  | ChemCost（1,427 个反应，冻结报价快照） | NeurIPS 2026 E&D，T3 | 反应与化学品类别 | 依赖检索的多阶段任务 |
  | MADE（B=50，orb-v3 oracle） | ICML 2026，T3 | 化学体系 | 闭环材料流（GPU 成本需先核实） |
  | OC20-Dense pool 模式（约 1,000 个体系，DFT 弛豫能已有） | npj Comput Mater 2023，J | ID → OOD-ads → OOD-cat → OOD-both | 催化案例，零 DFT 成本、按 DFT 精确计分〔bench_catalysis_materials〕 |
  | oMeBench v4（>10,000 机理步） | P（ACL ARR 在审） | 机理步类型 | 机理家族；示例池需做模板留出 |
  | 先例时间切分（2.71M 反应，CC BY 4.0） | arXiv 2610.40249，P | 模板、时间 | 键粒度实验 |
  | SciBench-chem（229 题） | 报告未给 venue | — | 只用于与 ChemAgent 和 DS-ChemHarness 正面对比 |
- **家族图**：用 RDKit 反应模板、反应类、机理步标签、元素/组成、催化剂表面族给任务打标签，算出"化学距离"。同一个图同时提供记忆键和迁移距离〔bench_agentic G10 提议〕。
- **三种流**：Isolated、Sequential、Interleaved〔AgentStream，ICLR 2027，UR〕。

### 4.2 切分
- 进化流 E：训练家族 F_train 的题目。
- 近留出 H_near：同家族的新实例，优先用 post-cutoff 题目。
- 远留出 H_far：按化学距离留出的家族，如新模板、新机理类型、新金属或载体。依据：AI Agents That Matter 要求留出层级与所声称的泛化层级一致〔TMLR，J〕。
- 冻结检查点：在已见题目数 t ∈ {0, 25%, 50%, 100%} 处冻结记忆，在 H 上评估，并做 SEAGym 式回放〔SEAGym，P〕。
- 诱饵集 D：同反应类但关键条件不同、区域或立体异构体、元素替换的近邻（第 7 节 #6）。

### 4.3 核心指标（化学实例）
记 A(·|M) 为在记忆状态 M 下的准确率或效用，M_∅ 为同管线 reset。
- **学习曲线**：A_t(H) 分别对已见题数和累计成本作图。
- **Gain**：A(H|M_T) − A(H|M_∅)〔CL-Bench，NeurIPS 2026 E&D，T3〕。
- **前向迁移** FWT_j = A(j|M_{<j}) − A(j|M_∅)；**后向迁移** BWT_i = A_i(T) − A_i(i)；**遗忘**按 PATH-Bench 定义，区分有益历史和干扰历史〔PATH-Bench，P〕。
- **负迁移率**：FWT<0 的家族或任务所占比例。RecurSciBench 的 24 个进化状态里有一半为负〔P〕。
- **迁移–化学距离曲线**：FWT 对家族图距离作图（化学特有的分析图）。
- **Plasticity**：单位学习成本带来的留出增益〔Agent Plasticity，ICLR 2027，UR〕。
- **RSI lift**：留出终值减留出初值〔RSIBench，UR；Claude Opus 5 为 +8.3 pp，GPT-5.5 在留出上 −8.3〕。
- **Improver gain**：改进后的改进器在等预算下能否产出更好的更新，用来满足"递归改进"的有限期判据〔"Why Is RSI Hard to Verify?"，ICLR 2027，UR〕。做不到就不称 RSI。

### 4.4 写者–读者迁移
- 构造 W[i, j]，即 writer i 写的记忆给 reader j 带来的增益。至少 3×3，含 1 个开源模型〔icml_bar S1.9〕。
- 参照数据：
  - DS-ChemHarness 的增益与写者优势相关，r=0.89（31 对）〔UR〕；
  - 强抽取者可以是弱使用者〔SkillLens，NeurIPS 2026，T3〕；
  - 混合不同模型的记忆最差（28.57）〔ChemAgent，ICLR 2025，T3〕；
  - 小模型收益很弱甚至为负〔材料终身记忆 2608.11224，P；SciConsolidate，P〕。
- 假设（待检验）：由验证器认证、而不是由写者自信度决定的记忆，在 W 的非对角元上更稳。报告非对角与对角之比。

### 4.5 成本核算
- 逐项记录：LLM 输入/输出 token、美元、LLM 调用数、各级 oracle 调用数、GPU 秒、墙钟时间。学习阶段和测试阶段分开记。
- **摊销成本**：(学习成本 + 测试成本) / 已验证正确的题数，画成随流推进的曲线。"每点成本随记忆增长而下降"这一点尚无人占用〔bench_design_opt G11；bench_synthesis〕。
- 画准确率–成本 Pareto 图〔AI Agents That Matter，TMLR，J；AstaBench，ICLR 2026 Oral，T3〕，并报 TPC〔active_retrieval track，EACL 2026〕。
- 参考量级：
  - DS-ChemHarness 每题 3,842–9,491 tokens，直接推理只要 438–649，按同模型配对约 9–15 倍〔UR〕；
  - ReTRACE v2 的成本主要在 rollout：260 条轨迹耗 29.79 h 环境时间，更新只用 7.31 GPU-h〔P〕；
  - CompMat-Bench 全量跑一次 $3.86–$106.43〔UR〕。

### 4.6 门的假准入率
- 定义（对每一级 r）：
  - FAR_r = P(条目错误 | 在第 r 级被准入)；
  - FRR_r = P(被拒 | 条目正确)；
  - 假进化率 = 被接受、但留出表现下降的更新所占比例，参照 TRUST 的 45.59%→2.78%〔UR〕。
- 标注来源：在一个有真值的校准子集上估计（例如 ChemCoTBench 步骤真值、RxnOptBench 效用、OC20-Dense DFT 能量）。
- 对照的门：同模型双流一致（DS-ChemHarness 精度 63.0–75.4%）〔UR〕、LLM 评判（ReasoningBank 一致率 72.7%）〔ICLR 2026，T3〕、通用执行门（VERSE）〔UR〕、只看验证集的 TRUST 门。
- 同时报告验证器作弊指标：告警率漂移、低级与高级验证器的秩相关，以及 MolRGen 的多样性–利用权衡〔chem_oracles_tools G4〕。
- 预先测量 ether0 Bloom/SMARTS 门的假准入与假拒绝率。目前没有公开数字，这本身就是可引用的小实验〔chem_oracles_tools open question〕。

### 4.7 基座升级下的陈旧度
- 同一家族的两代基座（g 与 g+1）都跑完整协议，报告：
  - Δ_harness(g+1) / Δ_harness(g)，即增益保持率。参照：TB2 上 harness 差距约为一代模型差距的一半到三分之二〔ICLR 2026，T3；综述数据，P〕；DFT-Agent Bench 中强基座上增益消失〔P〕；中档模型获益最大〔Harness Updating Is Not Harness Benefit，EMNLP 2026，A〕。
  - 记忆可移植性：g 写的记忆给 g+1 读，即 W 矩阵沿时间方向的版本。
  - 组件存活：逐个移除守卫，看哪些在 g+1 上仍有价值。预期：LLM 做不可靠的价态、守恒、单位守卫会保值，通用 scaffold 不会，这是从 SWE-agent 与 mini-SWE-agent 的经验推出的〔harness_engineering Note 9〕。

### 4.8 因果使用与诱饵
- 四种干预：删除、打乱、损坏、换键〔Not Always Faithful，ICML 2026，T3〕。
- 化学诱饵检索：报告诱饵被取回的比例，以及取回后的准确率下降（第 7 节 #6）。
- 记忆随更新退化的监测：每个检查点都与只保留情景记忆的版本对照〔Useful Memories Become Faulty，NeurIPS 2026，T3〕。

### 4.9 统计与预注册
- 每个配置 ≥3 个种子、≥3 种顺序；报告配对 95% CI；在相同题目上做 bootstrap 或 McNemar 检验；考虑运行间协方差〔SNAP，ICLR 2027，UR〕。
- 第 1 周匿名预注册〔Preregister，ICML 2026 Spotlight，T3〕。

### 4.10 预算与最小可行配置
- icml_bar 的建议配置是 3 个模型 × 3 个种子 × 3 种顺序 × 3 个 bench × 每个 1–2k 题〔icml_bar S4〕，即 81 个运行配置。参照 HAL 的 $40k / 21,730 rollout〔ICLR 2026，T3〕，全部用 API 模型跑不起。
- 最小可行：消融和顺序/种子扫描全部放在 1 个开源模型上（vLLM）；2 个 API 模型只跑主表和写者–读者矩阵；SciBench-chem 只跑主方法和 ChemAgent、DS-ChemHarness 三者。

---

## 5. 理论钩子：化学实例化可以用的形式结果

| # | 结果 | 来源 | 形式内容（转述） | 化学实例化 | 风险 |
|---|---|---|---|---|---|
| 1 | 不变性投影 | Coherence Mechanisms〔NeurIPS 2026 Poster，T3〕 | 自改进 = 向"在保任务变换下一致"的模型集合做 Bregman 投影；单调改进、maximin 最优、刚性结果 | 精确变换群：SMILES 随机化或原子重编号、原子映射置换、化学计量和单位缩放、对称等价构型、Hess 循环、名称/IUPAC/SMILES 互换〔rsi G12；icml_bar G10〕 | 原文只在 TriviaQA 近似释义上实验；离散输出和凸性假设要逐条核对 |
| 2 | 生成–验证差距 | Mind the Gap〔ICLR 2025 Oral，T3〕 | 自改进受生成–验证差距支配，其一个变体随预训练 FLOPs 单调增长 | 阶梯每一级是一个差距与成本可测的验证器；预测"改进以可负担的最强一级为界"〔rsi G13〕 | 需要逐级实测差距 |
| 3 | Sharpening | Sharpening〔ICLR 2025 Oral，T3〕 | 自改进 = 摊销验证器引导的搜索 | 外部化学验证器让"磨尖"的目标从"似然高"变成"已验证" | 与 ReTRACE "只磨尖本来会的"现象需要对齐〔P〕 |
| 4 | Two-Gate PAC | Statistical Limits〔TMLR 2026，J〕 | 可达族容量有界当且仅当保持 PAC 可学习；"验证提升 + 容量上限"给出 VC 率 | 加第三道物理门；容量按化学家族分配 | 是 J 不是 T3；物理门的作用要靠实验证明 |
| 5 | e-value 序贯准入 | TRUST〔UR〕；SGM〔P/UR〕；POPPER〔ICML 2025，T3〕 | 在线多重检验控制假进化率并给出终值增益下界；全局误差预算；Type-I 控制 | **多保真 e-value**：每一级给出偏差已知的 e-value，逐级升级；由 Ville 不等式控制假准入率（本文提议，见下） | TRUST 可能 12-16 被接收；验证器之间相关时，独立性假设会失效（FREA 证据〔UR〕） |
| 6 | 覆盖半径界 | Memento 2〔P〕 | sup-norm 价值差 ≤ 2R_max/(1−γ)²·[ε_LLM(r_M)+δ_M]，r_M 是在状态度量下的覆盖半径 | 把度量换成 Tanimoto、反应指纹或机理距离；activity cliff 处 ε_LLM 不趋于 0，由此推出拒答；Tanimoto Random Features 让核方法可扩展〔NeurIPS 2023，T3〕 | Memento 2 是 P，且没有实验 |
| 7 | 悲观经验选择 | CoPS〔P；ICLR 2025 未接收〕 | 用悲观规则选跨任务经验，界依赖 LLM 质量与分布匹配 | 在化学分布移位下做悲观选择 | 来源 tier 低 |
| 8 | 闭式记忆更新 | JitRL〔ICML 2026 Spotlight，T3〕 | 记忆驱动的 logit 调制是 KL 约束目标的闭式解；比 WebRL 便宜 30 倍以上 | 只能用在开源模型上；可作为"一个闭式结果 + 成本"的写作模板 | API 模型拿不到 logits |
| 9 | 课程理论 | Task-centric theory of easy-to-hard curricula〔ICML 2026，T3〕 | 奖励过滤自改进与课程有效的有限样本条件 | 反应类难度阶梯，用 (1−acc)^α 课程〔shlab Chem-R 思路〕 | 条件能否被化学流满足需要检验 |
| 10 | 不劣于 BO | LABO〔ICML 2026，T3，regret 界〕；LGBO〔ICLR 2026，T3，最坏情况保证〕 | LLM 先验与实验门控混合，保证不劣于 BO | 跨 campaign 的记忆先验（如 Suzuki→Buchwald），保证不劣于冷启动 BO | 只适用于 HTE 查表流 |
| 11 | 族级 CMP | HGM Theorem 1〔ICLR 2026 Oral，T3〕 | 用真 CMP 可在假设下模拟 Gödel machine | 族级 metaproductivity | 原定理被批"近乎同义反复"，不要只靠它 |
| 12 | 递归改进判据 | "Why Is RSI Hard to Verify?"〔UR〕 | 有限期充分判据：目标增益、所装更新的因果收益、继任者更胜任 | 设计 improver-gain 实验 | 在审，内容只读到摘要 |
| 13 | 稳定性证书 | EvoLyapunov〔UR〕 | Lyapunov 漂移条件加放大界 | 把"风险"定义为不变量违例率 | 在审 |
| 14 | 误差复现概率 | More Memory, Worse Agents〔UR〕 | Pr(错误被复现) = qαη，是一步概率恒等式 | 实测 q、α、η，证明验证器压低准入因子 η（memory G7c 提议） | checker 指出这不是学习论结果 |
| 15 | 记忆控制器的空缺 | MemCon〔UR〕 | 只有理想化平稳 UCB1 参考界，作者自己声明不构成保证 | 化学版的非平稳 regret 界是一个开口 | 证明难度高，8 周内风险大 |
| 16 | 发现认证 | Discovery Certification Protocol〔UR〕 | 改进门加"匹配 agent 复现"门，有限样本复现界；含一个虚拟催化剂审计 | 催化案例的认证协议 | 在审 |
| 17 | OPTO | Trace〔NeurIPS 2024，T3〕 | 以 trace oracle 为对象的优化 | trace = 类型化化学工具调用图 | 只是表述框架 |

**本组可写的形式化陈述候选**（以下是提议，不是文献事实，都需要证明或实验）：
- **P1 轨道一致性准入**：G 是作用在输入上、对输出作用已知的有限化学变换群。若数据分布在 G 下不变且损失是凸的，那么把预测对 G 轨道做平均（对称化）不会增加期望损失。这是 Jensen 不等式的标准推论，Coherence Mechanisms 的 Bregman 投影是它的一般化。准入规则"只写入轨道一致的答案"由此得到单调性的依据。实验上要测"轨道一致但错误"的比例。
- **P2 多保真序贯准入**：每一级 r 给出 e-value E_r（偏差由校准集估计），按成本递增逐级检验。由 Ville 不等式，全流程假准入率 ≤ α。最优升级是一个带成本的停时问题。与 TRUST/SGM 的差别在于证据异质、成本已知、并且相关。
- **P3 化学度量覆盖界**：把 Memento 2 的界实例化到 Tanimoto 或反应核上，界随局部 cliff 密度变差，从而导出拒答阈值。

---

## 6. 化学领域已有自改进或记忆工作逐一对比

药物、生物方向的 DrugSAGE〔NeurIPS 2026，T3〕、DrugHarness〔ICLR 2027，UR〕、MoLRSI〔P〕、MOLT〔UR〕、RSI-Mol〔ICLR 2027 撤稿〕已占"分子性质/药物跨任务记忆"，按本轮范围只列名。

| 系统（venue·tier） | 机制 | 记忆键 | 准入门 | benchmarks | headline 数字 | 弱点 |
|---|---|---|---|---|---|---|
| **ChemAgent**〔ICLR 2025 Poster，T3〕 | 分解子任务；planning/execution/knowledge 三种记忆；evaluate-and-refine | Llama-3 嵌入对子任务文本做 cosine，带阈值 | 每子集 8–16 道 dev 题的真值；运行时自判 | SciBench-chem 4 个子集（测试约 39/49/107/34 题） | GPT-4 57.16 vs StructChem 47.66；记忆合计 +2.2（51.53→53.71）；"+46%" 只是 CHEMMC（28.21→74.36）；混合模型记忆 28.57 | 文本键；相似但条件不同的误导记忆；ATKINS 57.94→52.34；只测了 GPT-4-1106 |
| **DS-ChemHarness**〔ICLR 2027，UR〕 | 同一 LLM 的 NL 流与程序流交叉验证；程序性记忆加情景记忆 | TF-IDF 取 top-3 相似题 | 两流在 5% 内一致；精度 63.0–75.4%（单流 46.2–55.7%） | SciBench-chem 229 题；UGPhysics 5 折；QCBench | SciBench 整体 +6.4~+12.7；工具库在 4 个 backbone 中 3 个降分；UGPhysics 冻结已验证程序 +4.5~+6.6（75/75 个 run-fold 对为正）；token 匹配下 Qwen2.5-7B 仅 +0.3 | 同模型验证器；无检索、无工具；只有教科书题；每题 token 约 9–15 倍；verified 减 unfiltered 只有 +3.1±2.0 |
| **ChemReasoner**〔ICML 2024，T3〕 | LLM 启发式搜索催化剂假设 | 无（不跨 campaign 保留） | GemNet-dT 吸附能和能垒作奖励 | 145 条 query | GPT-4 Planner 2.36/4.15/0.01 vs CoT 0.37/2.08/−0.62；CO2-Conversion 上专家胜出 | GNN 与 DFT 在部分情况下显著分歧；单保真 |
| **ether0**〔NeurIPS 2025 Poster，T3〕 | 权重级 RLVR | 不适用 | Bloom 过滤器合理性门加 11 条 SMARTS 黑名单 | 375 个任务 | "胜过人类专家"只出自摘要 | 化学 reward hack（过氧化物、肼）；≤4 个重原子的可购买性判断会覆盖目录的否定结果；不能用工具；oracle 服务未公开〔chem_oracles_tools〕 |
| **RetrOrchestrator**〔ICML 2026，T3〕 | POMDP：学习每一步调用哪个单步逆合成模型，scaffold-aware RL | 不是记忆，是训练期学到的路由 | 不适用 | Retro\*-190；PDB-600 OOD | 94.21% vs LLM 9.47% vs 路由器 82.63%；92.49% 的成功路线用到 ≥2 个模型 | 只做逆合成；训练期路由；Retro\*-190 已饱和 |
| **InternAgent-1.5 SPM**〔arXiv 2602.08990，P〕 | 生成–验证–进化，三种记忆 | bge-base-en-v1.5 文本键（默认关闭） | 写入前不做化学校验 | ChemCoTBench、AutoRYP、GPQA-Chem | major-product Top-1 0.86 / FTS 0.94；AutoRYP R² 36.6 vs 27.6 | 文本键；化学只有两个演示 |
| **ReTRACE v2**〔arXiv 2610.24744，P〕 | 确定性化学 harness 中的 LLM 协调器；运行内回溯，跨运行蒸馏 | 路线记忆 | Audit@k（程序化结构检查加对抗式 LLM 审查） | Retro\*-190、JMC2025、FDA30、40 个审计靶标 | 27B 模型 11/40→23/40；OPSD 9/40；GPT-6.2 Astra Audit@1 97.9/99.3/96.7 | 只有从强 teacher 离线蒸馏有效；原子守恒类捏造未修复（12 vs 14）；基准已饱和 |
| **SureRoute**〔arXiv 2609.05450，P〕 | 单步模型集成、检索，加名为 "ChemHarness" 的验证引擎 | 带例外的规则 | 化学家确认失败案例 | 350 个工业靶标 | recall@1 74.3%；top-1 化学幻觉 4.6%（前沿 LLM 为 18.9–27.4%） | 自改进环（§3.5）只有描述、没有评测；撞名 |
| **RetroAgent**〔COLM 2026，A〕 | 带结构化搜索状态的 RL | AND-OR 图（回合内） | 结果奖励 | USPTO-190；ChEMBL-1000 OOD | 53.26 pass@1；OOD 73.82 | 只有回合内记忆 |
| **CatDT**〔arXiv 2606.05050，P〕 | 8 个 agent、27 个工具；UniMech 能量缓存图搜索；记忆增强 RL 回路 | 报告未给 | 自称 "verified self-improvement" | 600 个表面；7 个气固基准 | 能垒计算成功率 41%→84%；预测落在实验值 0.5–2 倍内 | 记忆针对工作流执行，不是化学知识；没有与通用记忆的 ML 消融 |
| **MatHarness**〔AI4Mat-NeurIPS 2026，W〕 | 预飞检查、技能、审计员、持久产物、演化的心智模型 | 无显式键 | 预飞检查加审计 | 1 个 Cu–Zn 甲醇合成案例 | 171 次 MLIP + 50 次 DFT，约 10³ GPU-h；计划修订 6 次 | 无 bench、无跨任务学习、无匹配基线；撞名 |
| **材料终身记忆**〔arXiv 2608.11224，P〕 | 事实加可执行技能，跨模型迁移 | 文本检索，无结构键 | 每条带"验证检查" | MatTools-49 | GPT-5.2 44.2→75.4%（3 轮同一批题、无留出）；失败护栏跨晶格家族生效，后续 91.7% 的情形避免同一错误 | 无留出；小模型收益弱或为负 |
| **CASCADE**〔arXiv 2512.23880，P〕 | 持续学习加自反思，积累可执行技能 | 报告未给 | 报告未给 | SciSkillBench 116 个任务 | GPT-5 93.3% vs 无进化 35.4% | 研究工作流任务，不是路线或机理 |
| **El Agente Forjador**〔P〕 | 锻造–验证–复用工具；课程式工具集 | 无 | LLM 验证 | 24 个任务 × 5 种 coding agent 设置 | 强 agent 的工具集能抬升弱 agent 并降成本 | 任务少；没有化学专用准入 |
| **Magnolia**〔arXiv 2610.27230，P〕 | 三层记忆：会话→项目→跨项目规则 | 未说明 | 人工审核 | 4 次回放 | — | 依赖人工 |
| **RSI-Anything**〔arXiv 2610.13912，P〕 | JEPA 世界模型选动作；兼容性检查门控保留 | 不适用 | component 与 compatibility 检查 | 2 组 Suzuki 筛选（40 次实验） | 平均最佳收率 96.15% vs BO 82.16% | 世界模型随策略演化变得不可靠。另：96.15 正是 Suzuki HTE 数据集的最大值〔ChemBOMAS，shlab_chem_benchmarks〕，所以终值已封顶，只能比样本效率（本文推断） |
| **LLEMA**〔ICLR 2026 Poster，T3〕 | LLM 进化材料搜索，带成功/失败记忆 | campaign 内 | 代理 oracle | 材料搜索 | 命中率和 Pareto 质量更好 | 只在 campaign 内 |
| **PiEvo**〔ICML 2026，T3；bench_design_opt 称无法核实，见第 8 节〕 | 在演化的文本原则空间上做 GP 信息导向选择；异常触发原则增长 | 文本原则加标量信念 | 无 | NHO/MBO/SPO/TMC（代理任务） | SQ 最高 93.15%；比 PiFlow 高 29.7–31.1% | 非催化代理任务；campaign 内 |
| **Triage-PiEvo**〔ICLR 2027，UR〕 | 只有独立验证过的异常才能改写原则，被反驳即撤回 | 文本原则 | 证据准入门 | 4 个任务 × 3 个 backbone | +7.5~+11.8%；1/3 预算达满预算质量；在 3 个外部 harness 中假准入少 60% 以上 | 代理任务 |
| **TRACE**〔ICLR 2027，UR〕 | 父–编辑–子转移，带性质 Δ | 编辑 | 代理模型 | LLEMA 任务 | 命中率 25.96% vs 18.13% | 代理模型；不是催化 |
| **E2A**〔ICLR 2027，UR〕 | 在内部搜索经验与外部检索知识之间路由 | 任务条件 | 无 | 14 个材料任务 | 11/14 命中率提升（GPT-4o） | 每个 run 只路由一次 |
| **ReaXplore**〔NeurIPS 2026 AI4Science，W〕 | 反应网络探索；MLIP TS + IRC 物理验证；网络本身作持久记忆 | 反应网络 | 物理验证器 | 30 个反应的 MLIP 基准 | 30 个中 28 个被准入；基于记录的 QA 68→97% | 分子体系，不是表面；只有一次配方迁移 |
| **CataPath**〔ICLR 2027，UR〕 | 化学动作空间上的 MCTS，加专家偏好奖励模型 | 无 | 性质预测器 | CO2RR、OSDA | 匹配预算下 +0.03（审稿人评 "modest"） | 无跨任务保留 |
| **MDForge**〔EMNLP 2026 Main，A〕 | 由物理专家辩论给言语奖励，驱动上下文内更新规则 | 无 | 多 agent 辩论 | 3 个 SAMPL 主客体基准 | CB[7] 结合物 Ka≈8×10¹² M⁻¹，经 NMR 确认 | 单一任务族 |
| **S3C-LLM**〔EMNLP 2026 Findings，A〕 | Opus 4.6 离线进化谱学技能（20 轮 × 50）后冻结，再对 Qwen3-4B 做 SFT+RL | 无 | 无 | MSD、MassSpecGym | Tanimoto 0.50 / 0.18 | 冻结，不是测试时学习 |
| **MolMem**〔ACL 2026，A；分子优化，只写机制〕 | 静态示例记忆加演化技能记忆 | ECFP4 Tanimoto 加官能团 Jaccard | oracle 奖励提升才写入 | 500 次 oracle 调用 | 去掉两种记忆后成功率 91/96→80/81 | 单一任务族；任务名泄漏批评同样适用 |
| **RSIE**〔ICLR 2027，UR〕 | 复用有收益才保留；在线自蒸馏 | 文本 | 复用收益 | ResearchClawBench、SGI-Bench | 摘要中无数字 | 通用；化学比例小 |
| **ScienceClaw**〔arXiv 2610.08691，P〕 | 回放门控的技能和算子更新 | 无化学结构 | 回放 | ScienceClaw-Eval（23 个学科，流式） | 指标为 gain/retention/transfer | 切分不考虑化学结构 |
| **LensDesigner**（光学模板）〔NeurIPS 2026 Poster，T3〕 | 领域检索（LensLib100K）、仿真器验证、课程式自进化 | 领域库 | 物理仿真器 | LensArena 120 个任务 | "significantly outperforms"（只出自摘要） | 不是化学；是最接近我们的整体配方 |

**横向结论**：
1. 没有一个化学系统同时具备以下四点：(i) agent 自写的跨任务记忆；(ii) 显式化学键；(iii) 非 LLM 的物理准入门，并实测门精度；(iv) 按化学家族留出的、算力匹配的 ML 级评测。
2. 最接近的几家各缺一块：
   - ChemAgent 缺 (ii)(iii)(iv)；
   - DS-ChemHarness 缺 (ii)(iii)，并且没有化学上的记忆增益证据；
   - ReTRACE 只做逆合成，学习依赖强 teacher；
   - CatDT 和 MatHarness 都是案例研究，缺 (iv)；
   - Triage-PiEvo 有门，但用的是代理任务和文本原则。

---

## 7. 可借鉴清单 Top 10

格式：**从论文 P 中取机制 X，把它的通用部分 Y 换成化学结构 Z**。每条附预期收益、风险、8 周成本和必须测的数字。

**#1 不变量一致性准入门**
- 取：Coherence Mechanisms 的"向保任务变换一致集投影"及其单调改进保证〔NeurIPS 2026 Poster，T3〕。
- 换掉：原文用 LLM 生成的近似释义变换（只在 TriviaQA 上测过）。
- 换成：精确化学群作用，包括随机 SMILES/原子重编号、反应原子映射置换、化学计量与单位缩放、Hess 循环闭合、名称/IUPAC/SMILES 互换。
- 用法：轨道一致率作为无标签置信度，同时用于记忆准入和拒答；测试时做"规范化后投票"。
- 依据：MolecularIQ 前 10 名模型在 SMILES 扰动下全部退化〔ICLR 2026，T3〕；o3-mini-high 最短路径题在 canonical SMILES 上 88.9%、randomized 上 55.6%〔ChemIQ，P〕；同一分子的名称、IUPAC 名和 SMILES 访问到的知识不同〔Cross-Identifier Binding，P/UR〕。
- 收益：直接继承一个形式化钩子（第 5 节 P1）；成本只有 RDKit；正面对比 DS-ChemHarness 63–75% 的门精度。
- 风险：
  - 一致但错误：系统性错误在轨道上也一致；
  - ChemIQ 上反应预测题方向相反（canonical 55.6 vs randomized 64.4），轨道投票可能伤害部分任务；
  - 如果工具已经做了规范化，这个信号会消失，所以要作用在推理输出上，不能作用在工具输出上。
- 8 周成本：低。
- 必测：按任务类型分开的 FAR；"一致但错"比例。

**#2 多保真 e-value 准入**
- 取：TRUST 的 e-value 在线多重检验〔ICLR 2027，UR〕、SGM 的全局误差预算〔P/UR〕、AlphaEvolve 的评估级联〔P〕、POPPER 的 Type-I 控制〔ICML 2025，T3〕。
- 换掉：同质的验证集分数。
- 换成化学验证器阶梯：
  - L0 RDKit 解析与价态（<1 ms，估计）；
  - L1 原子、电荷守恒，单位，Hess 闭合（精确）；
  - L2 正向模型不确定性（Molecular Transformer 的不确定性分数判断对错的准确率为 89%）〔ACS Cent Sci 2019，J〕，或用 USPTO/ORD 净室重建的先例评分器（ChemCensor 许可禁止当奖励）〔chem_oracles_tools G1〕；
  - L3 xTB（0.1–10 s，估计）或 UMA/ORB MLIP〔UMA，NeurIPS 2025 Spotlight，T3〕；
  - L4 DFT（很少用；催化部分改用 OC20-Dense 已有的 DFT 能量）。
- 收益：
  - 回应三个被反复提到的问题：代理指标作弊（73.8%）〔Reward Hacking，W〕、TTHE 所说的"代理可靠性"〔P〕、ACE 和 DC 无标签时掉到基座以下〔ICLR 2026，T3 / EACL 2026，A〕；
  - 带一个形式化陈述（P2）。
- 风险：
  - TRUST 若在 12-16 被接收，我们会被看作"TRUST 的多保真扩展"，所以差异点必须落在异质与相关的证据上；
  - 验证器误差相关会破坏独立性：FREA 中正向模型在不可行替代断键上低于随机〔UR〕；
  - 校准需要标签子集。
- 8 周成本：中。
- 必测：每一级的 FAR 与 FRR；与只看验证集的 TRUST 门、DS-ChemHarness 门的对比。

**#3 族级 metaproductivity**
- 取：HGM 的 Clade Metaproductivity〔ICLR 2026 Oral，T3〕。
- 换掉：代码编辑树里后代在 SWE-bench 上的分数。
- 换成：一次记忆、技能或 harness 编辑在**同反应类或催化剂家族的后继任务**上实际带来的增益，邻近家族按化学距离加权；用于保留、裁剪和每族容量上限〔Statistical Limits，TMLR 2026，J〕。
- 收益：
  - 直接回应"技能过拟合"：21 个技能中只有 5 个完整泛化〔arXiv 2609.39148，P〕；
  - 可以命名一个化学现象，"相似度–效用失配"：文本或产物相似度不等于下游效用，模板错配的先例会添乱（19.35 vs 22.85）〔Reaction precedents，P〕。这是仿照 HGM 写法的"命名现象"。
- 风险：每族需要足够多的后继任务；估计噪声大；HGM 定理被批，不要在理论上过度声称。
- 8 周成本：中。
- 必测：族级 CMP 与留出增益的相关；与按自身分数保留相比的 HDA 过拟合份额。

**#4 SkillOpt 门 + Two-Gate + 物理门**
- 取：SkillOpt 的有界编辑、严格留出提升才接受、拒绝缓冲区〔NeurIPS 2026 Spotlight，T3〕，以及 Two-Gate 护栏〔Statistical Limits，TMLR 2026，J〕。
- 换掉：留出集是同 bench 的随机切分，容量是全局的。
- 换成：留出集是**化学家族**（新模板、机理类型、金属/载体）；第三道门要求不变量违例计数不增加；容量按家族分配。
- 收益：落在 2026 年审稿标准之内〔icml_bar N9〕，同时多出化学特有的那道门。
- 风险：通用门控已有人做，新意只剩物理门和家族切分，必须用消融证明物理门在验证门之上还有增量。
- 8 周成本：低。
- 必测：去掉物理门之后的留出增益和违例率。

**#5 学习检索键的化学粒度**
- 取：先例研究的"键粒度决定帮忙还是添乱"（oracle 模板限定对所有被测模型都有效；排除同模板先例低于不检索）〔arXiv 2610.40249，P，上海 AI Lab〕；Memento 2 覆盖界〔P〕；MemCon 式 bandit 控制器〔UR〕。
- 换掉：固定的文本嵌入键（ChemAgent 用 Llama-3 cosine，DS-ChemHarness 用 TF-IDF）。
- 换成：分层化学键（InChIKey → scaffold → 官能团 → 模板/反应中心 → 反应类 → 机理步类型 → 催化剂家族）加条件签名；用 bandit 选层级，奖励来自验证器结果。
- 指标：恢复了多少"oracle 模板余量"，参照上界 13.0→58.0%。
- 收益：这是化学里量化得最清楚的杠杆；同时修复 ChemAgent 的头号错误（相似但条件不同）〔ICLR 2025，T3〕。
- 风险：
  - 先例研究团队与 RxnOptBench 至少共享一位作者，下一步很可能就是学习先例选择〔chem_failure_modes〕；
  - RXNMapper 在不配平的反应上会失败〔Sci Adv 2021，J〕；
  - 指纹级记忆只带来 +0.005〔CETR，NeurIPS 2026 workshop，W〕。
- 8 周成本：中（先例语料和模板抽取）。
- 必测：各层级的选择分布；余量恢复率；与文本键的对比。

**#6 化学诱饵与因果干预**
- 取：Not Always Faithful 的删除、打乱、损坏、换键干预〔ICML 2026，T3〕，以及 Useful Memories Become Faulty 的退化监测〔NeurIPS 2026，T3〕。
- 换掉：通用的随机损坏。
- 换成化学诱饵：
  - 同反应类但关键条件不同（可逆/绝热，对应 ChemAgent 的错误类）；
  - 区域或立体异构体、元素替换；
  - activity cliff 匹配对；
  - DFT+U 对氧化物有益、对金属有害这类条件反转对〔bench_agentic G12〕。
- 收益：预先化解 ICML 2026 那篇负结果；同时可以当 Figure 1 的动机图（文本相似 ≠ 化学相关）〔memory_experience G5〕。
- 风险：可能发现我们自己的系统也忽略记忆。那就把论文重心转到"键与门"的分析上。
- 8 周成本：低到中。
- 必测：诱饵取回率；被取回后的准确率下降；干预后的 Δ。

**#7 存可执行、定量、带适用域的化学律**
- 取：
  - DS-ChemHarness 的发现：完整的已验证程序能迁移，同样的经验抽象成工具就不行（−0.9~+0.6）〔UR〕；
  - ACE 的 delta 更新〔ICLR 2026，T3〕；
  - Triage-PiEvo 的"验证后才准入、被反驳就撤回"〔UR〕；
  - REINS 的"先验证再整合为索引规则记忆，LLM 调用率随记忆成熟下降"〔NeurIPS 2026，T3〕。
- 换掉：散文 bullet，或带标量信念的文本原则（PiEvo）。
- 换成：定量化学律，例如 BEP 关系 E_a≈αΔE+β、scaling 关系 ΔE(AH_x)≈γΔE(A)+ξ、Hammett 关系、火山图/CHE；每条带适用域和残差，在适用域内代替 oracle 调用，被更高一级验证器反驳就退役〔bench_catalysis_materials〕。另外存 RDKit/ASE 可执行片段。
- 收益：通用记忆很难模仿；可以用"省下的 oracle 调用数"作 headline（REINS 式）；与催化大项目衔接。
- 风险：
  - 需要有真值的催化任务流：OC20-Dense pool 模式〔J〕，或 MADE〔ICML 2026，T3〕；
  - 审稿人可能说这些律是教科书知识；
  - UMA 的 `oc20` 任务不做自旋极化〔bench_catalysis_materials〕；
  - 抽象可能复现错误：DC 的上下文从 18,282 tokens 坍缩到 122 tokens〔ACE 论文报告，ICLR 2026，T3〕。
- 8 周成本：中到高。只有第 3 周前把 OC20-Dense 环境搭好才做。
- 必测：适用域内外的残差；省下的 oracle 调用数；退役次数。

**#8 化学原生的 VoI 检索触发，且触发器本身跨任务改进**
- 取：QuCo-RAG 的语料统计触发〔ACL 2026 Findings，A〕、InfoReasoner 的信息增益〔ICML 2026，T3〕、Self-RAG〔ICLR 2024 Oral，T3〕，以及 DeepEvolve 的"检索打破平台期"（不加检索 100 轮只从 0.791 到 0.797）〔P，ICLR 2026 被拒〕。
- 换掉：logit 不确定性或通用信息增益。
- 换成：
  - 覆盖度信号：最近先例 Tanimoto 相似度、模板或反应中心密度、PubChem/USPTO 频次、跨标识符一致性、与已解任务的相似度；
  - 类型化、按成本分级的源：数据库查找 < 先例 < MLIP/DFT < 全文；
  - 触发器参数（每个源的效用估计、覆盖阈值）在任务流上自改进〔active_retrieval G7〕。
- 评测：RxnOptBench 的 1,160 道 MC 孪生题；ChemRAG-Bench 里的 MMLU-Chem 作为"检索有害"负对照（o1 85.81→85.48）〔COLM 2025，A〕。
- 收益：满足项目"主动检索"的要求；证据两面都有：检索在考试题上掉分，在反应任务上大涨（0.012→0.230）〔ChemLLMBench，NeurIPS 2023 D&B，T3〕。
- 风险：VoI 框架本身不新；泄漏（TextReact 88.4→47.2）〔EMNLP 2023，A〕；RxnOptBench 需要签协议、非商用。
- 8 周成本：中。
- 必测：检索率–准确率前沿；孪生题上的检索价值；触发器在流上的改进曲线。

**#9 学习何时升级验证保真度**
- 取：AlphaEvolve 评估级联〔P〕、SIFT"只对前沿候选做昂贵评估"〔ICLR 2026 RSI workshop，W〕，以及 MatHarness 手工设计的 MLIP→DFT 阶梯〔W〕。
- 换掉：固定级联，或用 LLM 评判当代理。
- 换成跨任务学到的升级策略，输入信号为：
  - ORB-v3 的 50 档逐原子置信头（目前没有 agent 用过）〔P〕；
  - MLIP 集成之间的分歧；
  - RXNMapper 置信度〔J〕；
  - Molecular Transformer 的不确定性〔J〕。
- 收益：成本叙事有据，AdsorbML 用 MLIP 弛豫加 DFT 单点达到 87.36%、约 2000 倍加速〔npj Comput Mater 2023，J〕；"在回路中学习升级"还没人做〔chem_oracles_tools G3〕。
- 风险：评估需要高保真标签，用 OC20-Dense 已有的 DFT 能量规避；Fe/Co/Ni 存在保真度缺口〔AQCat25，P〕。
- 8 周成本：中。
- 必测：每单位成本的成功率；升级决策的事后正确率。

**#10 类型化化学 ACI 与确定性泄漏规则**
- 取：SWE-agent 的 lint 守卫（去掉后 −3.0）〔NeurIPS 2024，T3〕、AutoHarness 的合法动作合成〔ICLR 2026 RSI workshop，W〕、RRSI 的反泄漏 critic〔UR〕、Meta-Harness 的全 trace 提议器〔COLM 2026，A〕。
- 换掉：通用 lint，以及用 LLM 判断泄漏。
- 换成：
  - 类型化对象：Mol、Reaction、Slab、Conditions、Quantity[unit]；
  - 合法动作过滤：价态、守恒、单位，作为可学习或可合成的 harness 守卫；
  - 泄漏规则：规范化 InChIKey/SMARTS 出现在 diff 中就拒绝；
  - 提议器读取的 trace 带化学状态账本：分子式、环数、官能团多重集〔chem_failure_modes〕。
- 收益：这类守卫预计在基座升级后仍保值（第 4.7 节）；成本低；化学模型可执行的步骤不该交给 LLM 自由输出〔My Chemical Harness，P〕。
- 风险：
  - "工具平凡化"批评：计数、识别类题装上 RDKit 就会被说成平凡〔bench_chem_llm〕；
  - 如果 harness 搜索本身是通用的，会被批成 "Meta-Harness for X"〔ICLR 2027 审稿，UR〕。
- 8 周成本：低。
- 必测：守卫在 g 与 g+1 两代基座上的保值率；泄漏规则拦截的编辑数。

**次选**（可作组件或附录）：
- SIM 的"改进者记忆"，改为按化学失败类型索引〔arXiv 2611.18856，P〕；
- Anchor 的反事实回放准入，用便宜的验证器来实现〔P〕；
- GEPA 的 Pareto 前沿，按反应类建〔ICLR 2026 Oral，T3〕；
- LensDesigner 的整体配方〔NeurIPS 2026，T3〕；
- 论文结构仿 RetrOrchestrator 的四段式：现象 → 形式化 → 算法 → OOD 与机制诊断〔ICML 2026，T3〕；
- EpisodeScope 的 oracle 记账〔UR〕。

**8 周组合建议（供团队拍板）**：
- **核心方法** = #2（以 #1 作为 L1 的无标签一级）+ #5（化学键）+ #4（家族门），配第 4 节协议。主表放 RxnOptBench、ChemCoTBench 或 MolecularIQ；SciBench-chem 只用于正面对比。
- **必做的支撑实验** = #6（诱饵与因果）、#10（守卫与泄漏）、#8（检索触发，作为主动检索的消融）。
- **催化案例**：#7 与 #9 只在第 3 周前把 OC20-Dense pool 环境跑通时才做，否则放进附录或 future work。
- Contribution Type 建议选 Application-driven，并在附录用一个非化学科学域展示原则可推广，以防"同样适用于物理"的批评〔icml_bar S3〕。

---

## 8. 本文依赖的冲突与未核实项（按"以 checker 更正为准"处理）

1. **Meta-Harness 的 venue**：是 COLM 2026（A），不是 ICML 2026；ICML 2026 那条是 AIWILD workshop 条目〔rsi_self_improving checker 更正〕。部分 summary 仍写 ICML 2026，以更正为准。
2. **ICLR 2027 决定日**：2026-12-16〔icml_bar、harness_engineering checker 在 iclr.cc 核实〕。memory_experience 与 chem_agents_landscape 的 digest 写的是 1 月下旬，以 12-16 为准。
3. **DS-ChemHarness 的 token 匹配增益**：作者称"5/7 个 backbone 上 +1.1~+2.9"。icml_bar checker 无法确认该汇总，并查到 Qwen2.5-7B 只有 +0.3、Llama-3.1-8B 为 +1.7；chem_agents_landscape 写 −0.4~+2.9。本文按 checker 的说法：增益比宣称的弱。
4. **DS-ChemHarness 的抽象与随机对照范围**：三处分别写作 −1.2~+0.6、−1.2~+0.3（random programs）、−0.9~+0.6（tools）。本文把工具抽象记为 −0.9~+0.6，随机程序记为 −1.2~+0.3〔icml_bar N2〕。
5. **DS-ChemHarness 的 token 倍数**：按同模型配对约 9–15 倍（3,842 vs 438；9,491 vs 649）〔memory_experience〕。chem_agents_landscape 的 6–24 倍是跨模型交叉配对的结果。
6. **ChemAgent 的"+46%"**：只是 CHEMMC 子集（28.21→74.36）；记忆组件合计只有 +2.2〔chem_agents_landscape 与 icml_bar checker 核实〕。
7. **审稿评分与引语**：GEPA、HGM、ACE、R-Zero 的评分组和 HGM 的 "almost tautological" 由 scout 读到，icml_bar checker 没有复读。DGM 的约 $22k 出现在一份审稿中〔rsi audit〕，harness track 称只见于他人的作者回复，本文按 rsi checker 处理。
8. **RxnOptBench 的数字**：chem_oracles_tools checker 称 48.6/36.8/36.5/17.8 不在摘要中，标为未核实；bench_synthesis checker 称已对照论文复核。本文采用后者，但投稿前必须对 PDF 再核一遍。孪生题只覆盖 1,160 道 MC〔active_retrieval checker〕，不是 bench_agentic digest 说的"每题都有"。
9. **PiEvo**：new_2026_accepted 与 bench_catalysis_materials 列为 ICML 2026（T3，有 OpenReview id）；bench_design_opt 称"完全无法核实"。本文暂按 ICML 2026 引用，并在第 6 节注明。
10. **"ChemReasoner 之后 T3 上没有催化 agent"**：OSDA Agent 是 ICLR 2025 Spotlight（T3，icml_bar checker 更正），这一说法取决于边界怎么划。
11. **"ChemAgent 是唯一的 T3 跨任务化学记忆"**：PMD 在含化学的 SciKnowEval 上报告了增益〔NeurIPS 2026，T3〕，f-RAG 与 LLM-SR 也有自扩展记忆。这句话取决于"agent 跨任务记忆"的定义。
12. **SureRoute 内的 "ChemHarness"**：rsi checker 核实了 §3.5 的标题；icml_bar 报告正文没有给证据。本文按已核实处理。
13. **MemCon**：没有真正的 regret 界〔memory_experience checker〕，不能当作已有保证引用。
14. **SkillsBench 自生成技能的 −1.3 pp**：出自早期版本；当前摘要只报告人工整理技能的结果。
15. **ReTRACE**：以 v2（2026-11-24，PDF 已读）为准，即 11/40→23/40、OPSD 9/40〔bench_synthesis checker〕。v1 中"自改进失败"的说法已过时。
16. **RSI-Anything 的 96.15%**：它与 ChemBOMAS HTE Suzuki 数据集的最大值相同，是本文把两个 track 的数字对照后得出的推断，没有原文核对。
17. **ChemCoTBench 的 track**（D&B 还是主会）未经 icml_bar checker 确认；CatalystBench 的数据是否发布未确认；MolecularIQ 只测了开源模型。
18. **RxnOptBench 审稿中的 "49.8% legal entry rate"**：chem_oracles_tools 第二轮 checker 逐字引用了这句；icml_bar checker 通过搜索 API 没取到原文。本文按前者引用，投稿前需复核。
19. **Resonance**：chem_agents_landscape 按 arXiv 2610.24199（P）收录；bench_synthesis checker 查不到所谓的 NeurIPS 2026 版本，并标为"不要引用"。本文只把它当预印本、作为次要证据。
20. **覆盖度**：所有 track 都没有用 WebSearch，ICLR 2027 的覆盖靠关键词检索并受限流影响。"没找到化学 RSI 投稿"不等于不存在，建议人工翻一遍 ICLR 2027 "applications to physical sciences" 分区〔rsi_self_improving Could not verify〕。
