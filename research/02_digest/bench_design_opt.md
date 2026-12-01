# A4 设计与预算化优化 bench（bench_design_opt）digest

## 一句话结论
本赛道没有任何化学 bench 测"跨 campaign、held-out 化学家族"的学习：T3 级可用的只有 PMO（任务名泄漏 + 三种预算口径）、RxnOptBench（静态 QA）和 MADE（材料，50 查询每回合重置）；能真正跑闭环的 HTE 查表（GOLLuM / Olympus / Summit / Iron Mind）都是期刊或预印本。ChemHarness 应在这些已打包的反应/催化家族上自建 campaign-stream 协议，以 MTBO、Tripp GP BO、SciSelect-Gym 式配置检索为对手并报告成本/点；但邻近地带已被 SciSelect-Gym、M3OS、MolMem 占据，且 RxnOptBench 与 ChemBOMAS 同属上海 AI Lab（通讯作者 Yuqiang Li）。

## 关键事实
- **PMO-10k**（PMO，NeurIPS 2022，T3）：23 个 oracle、10,000 calls；记录 f-RAG 16.928（NeurIPS 2024，T3）、Genetic GFN 16.213（NeurIPS 2024，T3），满分 23。剩余空间集中在约 6 个任务：median1 0.340、median2 0.323、sitagliptin_mpo 0.601、valsartan_smarts 0.627、celecoxib 0.778；drd2 0.992、albuterol 0.977 已饱和。
- **PMO-1k**（协议由 LICO 引入，ICLR 2025，T3）：MolLIBRA 表 1（P，2026-01）中经典基线 Tripp GP BO 12.569 高于所有已发表 LLM 优化器（LICO 11.714、MolLEO 11.665、Genetic GFN 11.559）；记录 MolLIBRA-ℒ 14.208。同一"GP BO"在 Nguyen & Grover 表中为 11.27，差 1.3 分。
- **任务名泄漏**：SEISMO（P，2026）sum top-1 AUC@50 为 19.85，对比 REINVENT 7.06，去掉任务描述后降至 8.50（差 11.35）；PMO-1k 上 20.24→9.91。arXiv 2611.08522（UR，ACL ARR 2026 May）：GPT-4o-mini agent 14.44→4.85，无 LLM 的确定性检索基线 12.16，相当于完整 agent 的 84%。
- **第三种预算口径 hold-fixed**：SEISMO 只在前 50 calls、SEGO（W，ICML2026-AI4Science）只在前 1% 预算提出分子，之后冻结分数，而基线跑满 1,000 calls（SEISMO 20.24、SEGO-top1 11.86）。
- **Iron Mind**（P，2025，CMU；live 榜单 2026-11-25 读取）：10 行聚合榜、0 个人类条目。Pass@20 claude-3-7-sonnet 95.6 > atlas-ucb 87.5，但 Pass@3 BO 全面领先（atlas-ei 60.0，最强 LLM 仅 55.7）。全部为 2025 年款模型，没有跨数据集学习者。
- **GOLLuM**（J，NMI 2026，另有 ICLR 2025 World Models workshop 版，W）：19 任务 / 8 个数据目录，行数经 CSV 解析核实（BH 3,955、Suzuki 5,760、OER 2,121、C2-yield 1,180）；BH 上 50 轮迭代把高产率发现率从 24% 提到 43%；但每个 campaign 单独 LoRA 微调，任务之间不传递任何东西。
- **Olympus**（J，MLST 2021）有 43 个模块，不是 45 个，其中有 buchwald_a–e、suzuki_i–iv、4 个 oer_plate_*；**MTBO**（J，ACS Cent. Sci. 2023）是唯一成熟的跨 campaign 迁移基线，在未见过的 C–H 活化底物上优于冷启动 BO。
- **RxnOptBench**（NeurIPS 2026 E&D，T3）：4,773 题（3,911 MC + 862 FIB），来自 552 张筛选表、232 篇 2025 年论文，另附 5,451 条行级反应记录。随机下限 MC_single 36.5%；最佳 Claude-Opus-4.7 48.6%，GPT-5.5 FIB-strict 16.1%；ChemLLM 36.1%、ChemDFM 36.7% 处于随机水平。
- **MADE**（ICML 2026，T3）：50 查询，oracle 为 orb-v3 MLIP。LLM Orchestrator 的 EF 6.0 超过 Chemeleon+MLIP 的 5.3，但 AF 5.4 低于 6.4；只用 LLM 规划时 AF 仅 1.20；回合之间没有记忆。
- **MolMem**（ACL 2026，A）：500 oracle calls 下单性质成功率 90%、多性质 52%，为最佳基线的 1.5×；记忆限于同一任务族。
- **LLM 进 BO 的 T3 集群**：TagBO（NeurIPS 2026 spotlight）、LABO（ICML 2026）、LGBO（ICLR 2026，Fe–Cr 电解液湿实验中 6 轮迭代达到最优值的 90%，BO 需要 >10 轮）。
- **SciSelect-Gym**（P，2026-11）：在 >100 个分子数据集上模拟 AL/BO；把已完成的 campaign 记录作为上下文，可改进 held-out 数据集上的配置 shortlist，但 top-1 的改进不稳定。
- **成本轴空白**：本赛道没有任何化学论文报告 token 成本，只有 AgenticBBO-Bench（P，2026-10，跨领域）给出了 performance/cost Pareto。

## 对 ChemHarness 的直接启示
**可当核心指标的 bench**
- Iron Mind 公开榜：提交零成本，"BO 赢 Pass@3"就是跨 campaign 先验可以证伪的靶子。
- HTE 化学家族流：Olympus buchwald_a–e / suzuki_i–iv / 4 个 OER plate，Summit reizman_suzuki_case_1..4，GOLLuM BH1–5 + 4 个 additive plate；都是 J/P，协议需要自建。
- RxnOptBench（T3）：作为静态主指标；它的 5,451 条记录可作检索语料，配对 precedents 设计天然提供检索对照。
- PMO-1k：只在声明预算、声明 hold-fixed 策略、提供去描述变体并附 2611.08522 对照时使用，且只看未饱和任务。
- MADE（T3）：作为材料流，先核实 GPU 成本。

**化学特有的算法切入点**
- held-out 轴按化学家族划分（反应类、金属/载体族、骨架），不用随机数据集划分。
- 催化记忆 = 按金属族/载体索引的在线 scaling-relation / Sabatier 窗口先验（如 OER 2,121 → C2-yield 1,180，以及跨 4 个 OER plate）。
- 化学准入门：反应模板往返、片段频率、结构警示、scaling 一致性；且只有当 scorer 处于适用域内时才写入记忆（MAGI 的发现）。
- 检索作为定价、自适应的动作（决定"何时检索"）：RxnOptBench 行级记录 → Perera Suzuki / Ahneman Buchwald / Shields 芳基化网格。
- CurryBO 的"跨底物通用性"可作为化学原生的泛化轴。

**可借鉴的机制**
- TagBO 只取 LLM 的序关系先验来构核；LABO 用门控加 regret 界；LGBO 给出 no-worse-than-BO 保证。
- M3OS 的持久图状态加执行 harness；MolHop 的化学结构化动作空间；MolMem 的"静态示例 + 演化技能"双记忆。
- LLMatDesign 的 History vs Historyless 消融（如 3.3 vs 9.5 次修改）；MADE 以随机策略归一；Beyond Accuracy 的过程级评分。

**必须比较的 baseline**
MTBO；GOLLuM（逐 campaign）；Tripp GP BO；atlas-ei/ucb；MolLIBRA-ℒ；SciSelect-Gym 式配置检索；2611.08522 的无 LLM 检索基线；MolMem / M3OS；ChemBOMAS；无记忆消融。

**威胁与撞车**
- 上海 AI Lab：RxnOptBench 与 ChemBOMAS 是同一通讯作者，"检索 → 闭环"的桥接是他们自然的下一篇。
- SciSelect-Gym 占了跨 campaign 记录；M3OS 占了 harness + 持久状态；MolHop 占了"结构化化学动作空间"的表述；CataPath + CataDesignQR（ICLR 2027 投稿，UR）占了催化设计。
- 通用代理优化赛道三个月内被填满：AgenticBBO-Bench、NextEval、Agentic Optimization、BOCoDe。AgenticBBO-Bench 发现数值优化器能吸收 agent 轨迹的收益，且具体先验不可靠。
- 写门思路已被占用：UMO-Agent、MEDD（ICLR 2027 投稿，对接/配体，属范围外，仅列名）、MEMIG（生物分子，属范围外，仅列名）。

## 缺口
- **G1 跨 campaign、held-out 化学家族的学习无人测**：GOLLuM 每个 campaign 重训，Iron Mind 按数据集评，MADE 每 50 查询重置，ASB 只在 campaign 内排序；SciSelect-Gym 只迁移配置，且按数据集划分。需要同时报告前向迁移和后向迁移。
- **G4 静态 condition-QA 与闭环条件优化未连接**：RxnOptBench 没有闭环，Iron Mind / GOLLuM / Olympus 没有文献检索；ChemBOMAS 的 RAG 子空间划分是最接近的桥接。时间窗口很紧。
- **G5 没有预算化的闭环催化 bench**：CataPath、CatEdit、CataLM、CatalystBench 都不是闭环，也不测跨 plate 或跨反应的迁移；可用数据有 GOLLuM oer / c2-yield、Olympus 4 个 OER plate、BO-ICL RWGS 池、ASB 的 OER 与 CO₂→丙烯 campaign、PdO OER HTE。
- **G6 度量口径混乱**：16.213@10k vs 11.559@1k；hold-fixed 口径；GP BO 在两张表里分别是 11.27 和 12.569；Iron Mind 的 Pass@3 与 Pass@20 排名相反。应改报预算扫描（达到阈值所需的 calls）。
- **G11 没人报告成本/点**：campaign 流中成本逐步下降，是自改进尚未被占用的定量签名。
- **G8 人类基线缺失**（Iron Mind 0 条人类条目），可改用 MAGI 式盲评。
- **G9 无人评估记忆在化学分布移位下能否存活**：BOCoDe 的排名不能跨域迁移，ALD agent 的运行间方差很大。NMO 没有 agentic 条目，但本版缺少其细节。

## 存疑与未核实
- PiEvo 完全无法核实（90.81–93.15% 等数字均无来源）；"LLMAT""K-BTS"两个名字不在对应论文标题中；BORA、Minerva、EDBO+、CatDRX、CatGPT 都没有找到。
- 以下内容未核实：GOLLuM 的协议（10 个初始点、batch 1、20 seeds）及 +8% / +23% / +114%、r = 0.92；ChemBOMAS 的逐数据集数值与行语义、约 50k Pistachio、湿实验对比；BO-ICL 的 3,700 个候选与 6 轮迭代；LLEMA 的 14 个任务；Summit 年份；GuacaMol 和 LLMatDesign 的 venue；ASB 的分领域细分。
- 以下仅为 sibling-verified：MolDesignBench 的模型分数、ChemCoTBench、MaterialsPilot、AtomWorld、CatalystBench。MolMem"最佳基线约 60%"是推断值。2611.08522 只查到 ACL ARR 投稿，EMNLP 2026 的说法未证实。
- **报告与 summary 的不一致**：(a) summary 开放问题称已确认 ChemBOMAS 的 40 轮 / 1% 初始 / 每轮 0.1% 协议，报告 Could-not-verify 却列其为未核实；(b) summary 称 OpenReview 评审文本不可达，报告则称经 search endpoint 可取到标题（正文和评分未取回）；(c) summary 仍想要"完整 25 行榜单"，但 25 行本身是初稿的错误；(d) Pass@3 对比常引 claude-3-7-sonnet 54.1，实际最强 LLM 是 gpt-4o-mini 55.7（"BO 胜所有 LLM"的结论不变）；(e) 去生物化后报告缺 G6、G10 标题、note 2–6 和 9，以及更正 4、6、9，而第 150 行称"上文引用了 NMO 评审标题"，实际已不存在；(f) summary 把 CataPath 写作"ICLR 2027"，实为投稿状态（UR）；(g) Olympus 中哪些是查表、哪些是 emulator 仍未查清。
