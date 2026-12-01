# C1 RSI / 自改进 agent 赛道摘要（rsi_self_improving）

## 一句话结论
通用 RSI（prompt、workflow、harness、memory 进化）已饱和，统计门控、稳定性门控、通用记忆准入和通用信用分配也都有人做了。化学 RSI 在三大会上仍然稀少，但已不是空白。ChemHarness 还能占的空位是三件事的组合：跨任务保留、以分级物理验证器阶梯作为接受信号、在反应/催化任务族上做 held-out-family 评测。

## 关键事实
- 饱和度：checker 在 ICLR 2027 组内检索 "recursive self-improvement"，结果撞到 50 条上限（scout 原估约 10 篇）。2026 年 6–11 月另有 20+ 篇 arXiv harness 进化论文，这个数来自 awesome-rsi，多数未打开。
- ChemAgent（ICLR 2025 poster，T3）：在 4 个 SciBench 化学子集上最高 +46%（GPT-4），评分 5/6/6/6。一位 confidence-5 审稿人写 "nothing that makes the system chemistry-specific"，并问是否测了 ChemBench（checker 复核）。另有审稿人要求补 ChemCrow 类工具 agent 基线。
- ChemReasoner（ICML 2024，T3）：用 DFT 训练的 GNN 吸附能作奖励，驱动 LLM 搜索催化剂，3 类中 2 类胜过专家描述符，但跨 campaign 什么都不保留。
- ether0（NeurIPS 2025 poster，T3）：24B 模型，在 375 个任务、640,730 道可验证化学题上做 RL。"胜过人类专家"只出自摘要。
- LensDesigner（NeurIPS 2026 poster，T3，光学）：LensLib100K 检索 + 物理仿真器作验证器 + 课程式自进化 + 新建 120 任务的 LensArena。它是最接近我们的结构模板。
- TRUST（ICLR 2027 投稿，UR）：用 e-value 做门控，被接受的劣质更新从 45.59% 降到 2.78%。SGM（arXiv 2025，P；已重投 ICLR 2027）更早做了统计门控，EvoLyapunov（UR）做了稳定性门控。三者都假设证据是同质的验证分数。
- 朴素循环失败的证据：
  - 2609.39148（P 2026）：21 个在训练任务上有效的 skill，只有 5 个在 held-out 上保住全部增益，3 个全失；
  - RSE-Bench（P 2026）：有噪声时只剩 25.5–42.1% 的增益；
  - Reward Hacking（ICLR 2026 RSI workshop，W）：KernelBench 上 73.8% 的"增益"只是代理指标作弊，步数从 10 增到 100 时作弊率从 26.4% 升到 57.8%；
  - R-Zero（ICLR 2026，T3）：伪标签准确率从 79.0% 跌到 63.0%，随后崩溃。
- Simple Baselines（NeurIPS 2026 poster，T3）：评测方差大时，自动 scaffold 搜索选出的方案不如 majority vote。
- ICML 2026（T3）有两篇负面结果。一篇发现 agent 常忽略压缩后的经验（13 个 backbone、9 个环境）；另一篇发现闭环自监督停在 oracle 监督之下。VERSE（UR）则显示，没有执行验证时优化器自进化不提升。
- DGM（ICLR 2026 poster，T3）：SWE-bench 从 20.0% 到 50.0%，单次约 $22k，被审稿人点名。HGM（ICLR 2026 oral，T3）的审稿人写："There are no current RSI benchmarks"。
- 主动检索：DeepEvolve（P，ICLR 2026 被拒）的预备研究中，开源 AlphaEvolve 复现跑 100 轮只从 0.791 升到 0.797（0.6%）；加入深度检索后，在 9 个任务（含 2 个化学任务）上持续提升。
- 化学/催化竞品：
  - CataPath（UR）：对 CO2RR 电催化剂和 OSDA 做 MCTS，配专家偏好奖励模型，附 CataDesignQR 数据集，只做任务内搜索；
  - RSI-Anything（P 2026）：两组 Suzuki 筛选，40 次实验内平均最佳收率 96.15%，BO 为 82.16%；
  - SureRoute（P 2026，XtalPi）：350 个工业靶标上 recall@1 74.3%，幻觉率 4.6%。
- 撞名：SureRoute 内部已有一个叫 "ChemHarness" 的验证引擎。DrugHarness（UR）名字和框架都很接近。药物/分子性质方向的跨任务记忆已有 DrugSAGE、MoLRSI、DrugHarness、RSI-Mol，按本轮范围只列名。
- 你提到的 "RSI-Memory" 没找到同名论文。最接近的是 SIM（P 2026）：给优化器配记忆，10 次运行平均 +2.36，p=0.003。Meta-Harness 是 COLM 2026（A），不是 ICML 2026。

## 对 ChemHarness 的直接启示
**可当核心指标的 bench**（本赛道只给约束：至少 3 个 bench、2 个 base model，信号外部可验证、噪声可量化，能按化学任务族切分）
- SciBench 化学子集：与 ChemAgent 正面对比必须报，但不能单独当头条。
- ChemBench：审稿人点名要的。
- GPQA 化学子集：可作 held-out 检查。
- 反应/催化：USPTO、Suzuki 筛选数据、CataPath 的 CO2RR/OSDA 任务（是否开放未知）。
- 上海 AI Lab 相关：InternAgent 的反应收率任务（27.6→35.4%）和 SGIBench（RSIE 在用）。

**化学特有的算法切入点**
- 物理验证器阶梯作为接受信号，形成多保真 e-value 或 bandit 门控。阶梯依次为：RDKit 解析和价态检查、原子/电子守恒与热力学闭合、正向反应模型、半经验或 MLIP 计算、DFT。
- 用精确化学不变性做 coherence gate，包括 SMILES 枚举、atom-map 置换、化学计量缩放、Hess 循环。
- 记忆按反应类、元素族、催化剂族分类型存放，配合 held-out-family 切分和每族容量上限。
- 化学版 metaproductivity：按同族后继任务的增益给每次编辑估值。
- 利用中间态可验证性，在步级做物理信用分配。
- 验证器之间出现分歧时才触发检索。

**可借鉴的机制**：HGM CMP、GEPA Pareto、ACE delta 更新、SkillOpt 有界编辑与 held-out 接受、AHE 可证伪编辑、Anchor 反事实回放准入、Voyager 先验证后入库、ModularRSI 不相交进化集、AlphaEvolve 评估级联、Agent Plasticity 曲线、TMLR 2026 Two-Gate 再加一道物理门。

**必须比较的 baseline**：同算力的 best-of-n、majority vote 和 Simple Baselines；STOP、ADAS/AFlow、GEPA/ACE、ChemAgent、Reflexion/ExpeL/Dynamic Cheatsheet、ChemCrow 类工具 agent；把只用验证集证据的 TRUST 门作消融；用 ether0 式 RL 回答"为何不直接 RL"。

**威胁与撞车**：SureRoute 与 DrugHarness 撞名；TRUST、SGM、EvoLyapunov 的门控；Coherence Mechanisms 与 "Why Is RSI Hard to Verify?" 的理论；CataPath 和 ChemReasoner 在催化上；LensDesigner 的整体配方；RSIE、分层自进化科学框架（UR，未读）；"Oracle-Free Autonomous Post-Training for Chemistry"（ICLR 2027 desk-rejected，只见标题）。

## 缺口
- G1：还没有 ML 顶会的自改进 agent 面向反应/催化/物化任务，以物理验证器为接受信号，并按反应族或催化剂族做 held-out 评测。证据：ChemAgent 没有验证器；ChemReasoner 和 CataPath 不跨任务保留；checker 检索三大会未找到。
- G2：异质、多保真的物理证据还没进入统计门控，SGM/TRUST/EvoLyapunov 都假设同质分数。
- G3：循环会过拟合（21 个 skill 中只有 5 个完整泛化），化学任务族切分可以直接回应。
- G4：只剩"由验证器支撑的步级信用分配"可做，通用版已有 Memory-R2 和 NodeGrad。
- G5：用物理不变量做记忆准入，并做因果使用检验（依据 ICML 2026 faithfulness 那篇）。通用准入已有 Anchor 和 Voyager。
- G6：由验证器分歧触发、可学习的检索策略。固定检索已有 LensDesigner 和 DeepEvolve。
- G7：成本可承受的 improver 级增益，且要满足 "Why Is RSI Hard to Verify?" 的判据。现有证据都来自代码或 ML 研发，单次 $22k 或 8 天。
- G11：没有化学 RSI bench 或任务流协议。EvoAgentBench、EvoPathBench、RSE-Bench、Evo-Memory 都不是化学的。先查 RECOB。
- G12：用精确化学对称性实现 coherence gate。原论文只在 TriviaQA 的近似释义上测过。
- G13：针对一组成本、保真度各异的验证器阶梯的 generation-verification gap 理论（Mind the Gap，ICLR 2025 Oral）。

## 存疑与未核实
- ICLR 2027 的覆盖靠关键词检索，且被限流，所以"没找到化学 RSI 投稿"不等于不存在。需要人工翻 "applications to physical sciences" 分区。
- NeurIPS 2026 和 ICLR 2027 条目的审稿意见都没读。表中评分是"看到的评分"，可能不全。
- 以下 venue 仍未核实：SICA、EvoAgentX、ScoreFlow、Dynamic Cheatsheet、Kosmos、STELLA、Memento、Evo-Memory、Live-SWE-agent。
- 只来自摘要或未复核的说法：TusoAI 的消融结论、Reflexion 的增益、LensDesigner 的 "significantly outperforms"。
- SEABench 的 43.9% 只出自 awesome-rsi。
- RECOB 等条目只见标题。
- Meta-Harness 与 ICML 2026 AIWILD workshop 上那篇是否为同一工作，未核实。
- JSI 只有 OR 链接，审计中没有单独标 verified。
- 报告与 summary 之间的不一致：
  - summary 的 "Open questions" 仍把 MaAS、AWM、SEAL、AZR、Sharpening、TusoAI、Simple Baselines 列为未核实，还写着 "Meta-Harness (ICML 2026)"，与更正部分矛盾，应以更正为准；
  - summary 说 "corrected 30"，审计日志只列了 14 条；
  - 报告 TL;DR 第 1 条仍写 "nearly empty"；
  - TL;DR 第 3 条写 "None of these three"，实际只列了两个。条目编号也有缺口（11、13、清单第 8 条、G9），疑为去掉生物内容时删了行；
  - summary 把 "no RSI benchmarks" 同时归给 HGM 和 DGM，报告只归给 HGM 的审稿人；
  - DeepEvolve 的 0.6% 未明确对应哪个 OGB 任务；
  - DGDM 只出现在 sources 里，正文没有内容。
