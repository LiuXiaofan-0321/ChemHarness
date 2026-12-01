# E. 化学 LLM agent 与推理模型全景（2023-2026）：digest

来源：`01_raw_nobio/chem_agents_landscape.md`（已经独立 checker 原地修正）与其 `.summary.md`。checker 置信度为 medium；本轮未做 WebSearch，核实只依靠 arXiv、OpenReview search API 和 DOI。

## 一句话结论

在 T3 会议上，化学领域真正做到测试期跨任务学习的只有 ChemAgent（ICLR 2025），记忆带来的增益只有 +2.2 分。同名投稿 ChemHarness（ICLR 2027 在审）的跨题记忆反而让 4 个骨干中的 3 个掉分。机会不在于"再加一层记忆"，而在四件事：化学确定性校验准入、按化学身份做记忆键、跨任务族的任务流协议、在 2026 前沿模型上做算力对齐评测。主战场应放在 RxnOptBench、MolecularIQ、MolDesignBench 这类未饱和 bench，SciBench-chem 不宜作主指标。

## 关键事实

- **ChemAgent**（ICLR 2025 poster，T3）
  - GPT-4 上三种记忆合计只加 +2.2（51.53→53.71，按题加权）。自建执行记忆与 2 条固定人写 few-shot 分数相同（都是 53.71）。
  - 49.22→57.16 的提升主要来自 evaluate-and-refine（52.12→57.16）。宣传的 "+46%" 只是 CHEMMC 子集（28.21→74.36）。
  - 审稿分 5/6/6/6。置信度 5 的审稿人认为系统"没有化学特异性"。
- **ChemToolAgent**（NAACL 2025 Findings，A）：无记忆的 ReAct 加 29 个工具。
  - 在 SciBench-chem（GPT-4）上得 60.7，高于 ChemAgent 的 57.2。
  - 考试题上工具有害：GPT-4o 在 MMLU-Chem 从 80.5 降到 71.0，在 GPQA-Chem 从 40.5 降到 33.8。
  - 结构操作必须用工具：SMolInstruct 的 NC-S2I 0→70、FS 12→78、RS 0→42。
- **同名 ChemHarness**（ICLR 2027 投稿，UR，9Dl8rDNp33）作者回复中的数据：
  - 跨题工具库记忆让 Qwen2.5-7B/14B/32B 在 SciBench-chem 上掉分（52.0→48.8、65.3→63.3、68.5→67.4），只有 DeepSeek-V4.1-Flash 上升（78.2→80.1）。
  - 在 UGPhysics 留出折上，完整的已验证程序能迁移（+4.5~+6.6）；同样的经验抽象成工具后只有 −0.9~+0.6。
  - 每题 3.8k–9.5k token，直接作答只要 0.4–0.6k。token 对齐后相对 self-consistency 的优势只有 −0.4~+2.9。
  - 验证器 precision 为 63–75%。
- **MolecularIQ**（ICLR 2026，T3）只评测开源权重模型。GPT-OSS-120B(High) 得 47.5%，ChemDFM-R-14B 8.7%，ether0-24B 6.5%。作者报告化学微调会"系统性降低性能"。
- **RxnOptBench**（NeurIPS 2026 E&D，T3）
  - 最佳为 Claude-Opus-4.7 的 MC_single 48.6%，均匀随机下限 36.5%。
  - MC_all 36.8%（下限 17.8%）；GPT-5.5 FIB strict 16.1%（下限 5.9%）。
  - 化学专用 LLM 处于随机水平。
- **MolDesignBench**（COLM 2026，A）：GPT-5.4 不用工具 0.11/0.17，用工具 0.38/0.43 Success；Claude-Opus-4.6 为 0.20/0.41。
- **DFT-Agent Bench**（P 2026-11）：脚手架把 deepseek-v4-pro 从 0.18 提到 0.40，却让 claude-opus-4-8 从 0.62 降到 0.59。底座越强，harness 增益越小。
- **已饱和的 bench**
  - ChemBench MCQ（J 2025）：o1 约为最佳人类的 2 倍。
  - ChemO / IChO-2025（P 2025）：ChemLabs 93.6/100。
  - Retro*-190：RetrOrchestrator 94.21%（ICML 2026，T3）。
  - PaRoutes：Rachel + GPT-5.5 闭合 111/120（P 2026）。
  - SciToolEval 94%（未复核）。
- **过程失败比知识缺失更突出**
  - 机器人化学实验压力测试（P 2026）：4,608 次试验中只有 3.3% 可执行，最佳系统 28.1%。5 轮反馈只带来局部调整，没有工作流级重规划。
  - DREAMS（P 2025）：没有守护的 agent 只完成 81% 的关键步骤；完整校验约耗 13 倍 token。
- **催化方向**
  - CatDT（P 2026-06）：记忆增强 RL 回路让能垒计算成功率从 41% 升到 84%（600 个表面）。这是唯一量化的催化学习结果。
  - T3 上的催化相关工作：ChemReasoner（ICML 2024，无跨任务记忆）、OSDA Agent（ICLR 2025 Spotlight）、MaterialsPilot（NeurIPS 2026，物理反馈把完全成功率从 22.0% 提到 66.4%）、CatalystBench（ICLR 2026）。
- **领域推理模型**
  - ether0（NeurIPS 2025，T3）在 640,730 题、375 个任务上做 RL。它不能调用工具，丧失多轮能力，并出现化学 reward hack（过氧化物、肼、硝基过多）。
  - ICLR 2026 上 ChemDFM-R 和 Chem-R 被拒，MolReasoner 和 Mol-R1 撤稿。
- **逆合成内部已有训练期路由**：RetrOrchestrator（ICML 2026，T3）用 RL 学习调用哪个单步模型；Retro-R1（NeurIPS 2025，T3）和 ChemDiffAgent（NeurIPS 2026，T3）也在训练期学习何时调用工具。
- **综述 2608.18508**（P 2026）统计了 61 个计算化学 agent：2024 年 4 个，2025 年 17 个，截至 2026-08 有 40 个。主流做法是在通用编码 agent 上挂 skills 或 MCP；目前没有与通用编码 agent 的受控对比。
- **PMO 盲化研究**（P 2026，2611.08522）：隐去任务名和参考化合物后，GPT-4o-mini agent 的 sum AUC 从 14.44 跌到 4.85；不用 LLM 的纯检索基线就能达到 12.16。

## 对 ChemHarness 的直接启示

**可当核心指标的 bench**
- 主指标
  - RxnOptBench（T3）：要相对随机下限报告。它的 precedent / no-precedent 成对设计可以直接测主动检索。
  - MolecularIQ（T3）：需要补测闭源前沿模型。
  - MolDesignBench（A）：对工具敏感，并含不可行子集。
- 第二梯队，也可作任务流成员：ChemCost 50.6%、MolQuest 约 50%、FukuyamaBench（Set A 22.3%，B/C 基本未解）、CompMat-Bench reduced guidance（50–75%）、FrontierScience-Research 化学部分（25%）、oMeBench-hard。
- 催化 case study：CatalystBench（ICLR 2026），加上自建、用 MLIP/xTB 校验的催化任务流。
- 不作主指标：SciBench-chem（两个竞争者的主场，只用于复现 baseline）、ChemBench MCQ、IChO、Retro*-190 求解率、PaRoutes 闭合率、SciToolEval、AA20、El Agente Q、MolLangBench、未盲化的 PMO。

**化学特有的算法切入点**
- 按化学身份做记忆键：InChIKey、骨架、反应模板或反应中心、过程条件。这针对 ChemAgent 的头号错误："相似但关键条件不同"的记忆，例如漏掉 reversibly、adiabatically 这类条件。
- 确定性化学校验准入
  - 校验项：RDKit 合法性、原子与电荷守恒、化学计量与单位、xTB/MLIP 能量一致性、先例是否存在。
  - 要报告准入 precision，并对照 ChemHarness 自洽验证器的 63–75%。
- 按化学问题条件化的路由：在直接作答、工具、计算、检索之间选择。依据是工具在概念题上有害、在结构题上必需。
- 在结构化来源之间做主动检索：PubChem/标识符库、反应先例、文献、自身记忆。
  - ChemBench 指出，文献 RAG 补不了数据库型事实。
  - Molecular Déjà Vu 发现，提高推理强度会让被标记的记忆化模型-数据集对从 47 增到 89（共 264）。
- 按化学定义切分任务流：反应类别、骨架、元素集、催化剂表面族、时间切分。
- 防止 reward hack：ether0 是现成的反例。

**可借鉴的机制**
- 存完整的已验证解，而不是抽象工具（ChemHarness 作者回复）。
- ReTRACE 的两时间尺度：运行内回溯，跨运行蒸馏（27B 模型 Audit@1 11/40→23/40）。
- Forjador 的工具库：由强 agent 锻造，可迁移给弱 agent。
- Magnolia 的三层记忆晋升：会话→项目→跨项目规则。
- CatDT 的 UniMech 能量缓存图搜索。
- 物理校验：AutoMat 的 MLIP 校验加回滚重试；MaterialsPilot 的物理反馈。
- 过程闸门：DFT-Agent Bench 的溯源闸门；DREAMS 的守护机制，可延伸为学习"何时校验"。
- 先例记忆：HiRes 的 k-NN 先例记忆。
- 分层 skill：MolClaw 的 tool / workflow / discipline 三层 skill。

**必须比较的 baseline**
- 前沿推理模型单跑高 effort，加 self-consistency 或 best-of-n，并按 token 对齐；另加 Program-of-Thought。
- 同一模型配通用化学工具（ChemMCP 或 RDKit/PubChem/Python），放在 Claude Code / Codex 式编码 agent 循环里。
- 在 SciBench-chem 上跑 ChemAgent（代码公开）和同名 ChemHarness。
- 通用记忆与 RSI：ReasoningBank、Dynamic Cheatsheet/ACE、GEPA、Self-Harness，外加 minimal-RAG 和长上下文对照。
- 各任务族 SOTA
  - 反应条件：ChemMAS。
  - 逆合成：RetrOrchestrator、Retro-R1、RetroAgent、ReTRACE、Rachel。
  - 分子优化：MolMem、MT-Mol、K-BTS。
  - 材料：LLEMA、MaterialsPilot。
  - 谱图：IR-Agent。
  - 催化：AdsMind、CatDT。
- 弱参照：ether0、ChemDFM-R、Intern-S1-mini。
- 检索 agent：PaperQA2、Eigen-Agent。

**威胁与撞车**
- 同名 ChemHarness 投稿（ICLR 2027）：同样是自演化、双流验证、程序性记忆。它的结果在 2027-01 下旬公布，晚于 ICML 摘要截止，应按并发工作处理。
- 其他重名或近名：SureRoute 的验证器也叫 ChemHarness（未核实）；还有 My Chemical Harness、ReTRACE 的 "chemistry harness"、MatHarness、FermiLink、Self-Harness、ResearchHarness。是否改名需要决策。
- ICLR 2027 在审
  - "hierarchical self-evolution" 多 agent 框架（LQE4tSvts3）。
  - MatGym：含跨 campaign 记忆研究。
  - CataPath：催化方向，MCTS 加专家偏好奖励。
  - Solvent、PreWeave、RetroPlanner。
- 预印本：MoLRSI（RSI 工作流搜索加跨任务记忆，命中率 15.9% 对 8.7%）、CatDT、Magnolia、El Agente Forjador、S3C-LLM。
- A 会：MolMem（ACL 2026）、MDForge（EMNLP 2026）。
- 超出范围、仅列名的药物侧工作：DrugHarness、DrugSAGE、ChatDrug、PROBE、Agentic-Tx/TxGemma、TxAgent、Biomni、STELLA、DrugAgent、MAGI、CLADD、Robin。

## 缺口

- **G1 化学任务流协议**：目前没有包含顺序、遗忘和负迁移的协议。ChemAgent 只用 8–16 道同分布 dev 题；MolMem 和 MoLRSI 都只在单一任务族内评测；Magnolia 只做了 4 次 replay；ChemHarness 投稿、MatGym、CatDT 都没有报告后向迁移。
- **G2 准入和记忆键都没有化学化**
  - ChemAgent 用文本 embedding，导致条件错配；ChemHarness 用自洽验证；Magnolia 依赖人工审核；DrugHarness 用 LLM 审稿。
  - 族内已有化学键控的先例：HiRes、RetroAgent/ReTRACE。
  - 2610.32620 的结论是"描述靶标的精确键很少复现"（该文属超出范围的口袋研究，只引结论）。
- **G3 检索来源是固定的**：Chemist-X、ChemMAS、HiRes 都用固定 RAG。Eigen-Agent 只在文本上决定"何时检索"，还没有工作在结构化化学来源之间学习选择。
- **G4 跨族路由未被学习**：路由只在逆合成内部、并且通过训练学到；还没有针对 API 前沿模型、跨任务族、免训练的路由器。
- **G6/G7 保留与催化**：AutoMat 和 MaterialsPilot 已做运行内物理校验，但没有跨任务保留已验证流程和"失败→修复"规则。催化方向在 T3 上有 agent，但没有跨任务或跨 campaign 学习的论文。
- **G8 前沿模型未测**：ChemAgent 只测了 GPT-4-1106，ChemHarness 投稿只测了 Qwen2.5 和 DeepSeek-V4.1-Flash。DFT-Agent Bench 显示脚手架增益在 claude-opus-4-8 上消失。
- **G12 经验形态没有比较**：完整解、工具、规则、先例四种形态尚无同等上下文长度下的对比，而已有证据表明抽象会扼杀迁移。
- **G13 算力核算已成审稿硬要求**：需要报告 token Pareto 曲线和记忆的摊销成本。
- **G5 baseline 规范**：领域内缺少与编码 agent 的受控对比；用 PMO 时必须做名称盲化。

## 存疑与未核实

- **T3 跨任务学习者的计数**：checker 摘要写的是"两个：ChemAgent 和 DrugSAGE"，但 DrugSAGE 属药物侧。只算化学，T3 上只有 ChemAgent 一个。
- **ReTRACE v2 数字（Audit@1 97.9，GPT-6.2 Astra）**：审计日志把它列为"已对照一手来源确认"（仅摘要），"Could not verify" 却要求读完 v2 全文前视为未确认。v1 约为 70（Claude Opus 4.8，转引自 A3）。两处自相矛盾。
- **Note 10 漏改**：Note 10 仍写 "PMO blinding critique (EMNLP 2026)"，但 checker 已把它更正为预印本 2611.08522，属于 ARR 在审。
- **token 倍数对不上**：摘要写 "6 to 15 times"，原文是 3.8k–9.5k 对 0.4–0.6k，实际比值约 6–24 倍。
- **ChemHarness 投稿数据来源混杂**："Could not verify" 写的是"仅摘要、无评审"，但 checker 又通过 search API 读到了作者回复（审稿分不可见）。另外，摘要中 SciBench-chem +6.4~+12.7 的结论与"记忆掉分"并不矛盾：前者是整体系统，后者是记忆组件。两者必须分开引用。
- **K-BTS 的归类不一致**：摘要把 K-BTS 列为运行内记忆的 T3 工作，原文 TL;DR 只把它放在 baseline 里。checker 新增的 T3 条目（OSDA Agent、Retro-R1、Retro-Expert、IR-Agent、AutoMat、K-BTS 等）没有写进 catalog 行，只有会议信息和一句话描述。
- **综述与原文的口径冲突**：综述 2608.18508 称只有 CatDT 是 self-evolving，但更早的 Forjador（2026-04）已经有工具库学习。这是口径冲突。
- **数字版本不一**
  - ether0 的数据量：arXiv v2 为 640,730，NeurIPS 摘要为 577,790。
  - MT-Mol PMO-1K：17/23 与 15/23 两个版本。
  - ChemAgent 的增益在原文中有 46%、37%、36% 三种说法。
- **未核实条目**
  - SureRoute 的 "ChemHarness" 命名、FukuyamaBench B/C 的 "<5%"、Intern-S1 的 ChemBench 83.4 / SmolInstruct 51.0、SciToolEval 94%、Aitomia 99.6/70.9/45.6。
  - Adsorb-Agent 发表于 "Digital Discovery"、CLADD 发表于 AAAI 2026。
  - El Agente Estructural、Potente 和 TSAgent 没有来源 ID；Quntur 的标题对不上。
  - CompMat-Bench 和 CME-SpectrumBench 的数字只来自兄弟报告。
- **评测范围的限制**
  - MolecularIQ 的 47.5% 只是开源权重模型中的最好成绩，闭源模型的上限未知。
  - ChemCost、MolQuest、FukuyamaBench、FrontierScience-Research、MDArena 在报告中都没有注明 venue。
