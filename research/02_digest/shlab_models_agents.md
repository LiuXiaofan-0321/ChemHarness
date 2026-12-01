# D1 上海AI Lab（浦江实验室）科学基础模型与化学 Agent 摘要（2025-01 至 2026-11）

## 一句话结论

SH 在 2026 年已转向"harness + skills + memory"路线。跨任务记忆（InternAgent-1.5 SPM）和通用的"验证后才保留"RSI（RSIE、RSIBench、ScienceClaw）都已有人做，但目前还没有 T3 论文；化学自更新记忆 ChemAgent 则已发在 ICLR 2025（T3）。ChemHarness 能守住的位置只剩一处：用化学结构做记忆和技能的键，由化学规则和物理校验器决定能否写入，并在按化学定义的 held-out 任务族上衡量迁移，主指标用 ChemCoTBench 这类可执行指标。

## 关键事实

- **InternAgent-1.5**（arXiv 2602.08990，2026，P）
  - ChemCoTBench：major-product Top-1 0.86 / FTS 0.94（Gemini-3-Pro-Thinking 为 0.81/0.91），by-product Top-1 0.62。
  - AutoRYP：R² 36.6 vs 27.6。
  - GPQA-Chem 79.57，FrontierScience-Research-Chem 22.0。以上数字均已对照 arXiv HTML 核实。
  - SPM 是跨任务记忆，但用文本做键（bge-base-en-v1.5），默认关闭，写入前没有任何校验。
- **ChemCoTBench**（NeurIPS 2025 D&B，T3，由 PKU 主导）是 SH 衡量化学能力的主要标尺。MolClaw 的 MolBench-MO 就是从它采样的。
- **Self-Harness**（arXiv 2606.09498，2026，P）
  - 流程：weakness mining，然后 minimal edit，最后跑 regression 测试决定是否接受。
  - 9 个 model-bench 组合在 held-in 和 held-out 上都有提升，最高相对增益 132%，但没有化学任务。
  - 同系的 Harness-of-Harness（2609.01481，P）平均相对增益 52.25%。
- **ResearchClawBench**（arXiv 2606.07591，2026，P）
  - 40 个任务中只有 4 个是化学。论文内 Claude Code 得 21.5，前沿模型均值 26.5。
  - 2026-10 的排行榜上，InnoClaw 2.0 + GPT-5.5 得 34.89，排第 2。
  - 它的 LLM rubric judge 已被一篇 ICLR 2027 投稿证明可以被 hack。
- **Sage-Taiyi**（arXiv 2611.12762，2026，P）
  - Taiyi-Bench（LLM 评审）得 54.0，AI Scientist-v2 为 47.9。
  - 两项催化湿实验：Co 催化羰基化从 trace 提到 84%，光催化烯丙位胺化从 13% 提到 69%。两者都是在专家划定的条件空间内跑 BO 得到的。
  - 没有代码。用经验精炼 Repertoire 写在 future work 里，但新闻标题已经宣称"补齐经验沉淀闭环"。
- **ChemClaw**（GitHub，2026，G）有 26 个 MVP 技能和 17 个 Planned 技能。reaction-outcome-prediction 和 condition-optimization 仍是 Planned，2026-03-31 之后没有再更新。
- **RSIE、RSIBench、ScienceClaw-Eval**
  - RSIE（ICLR 2027 投稿，UR，匿名）：只有复用后能测出提升的经验才保留，评测用 ResearchClawBench 和 SGI-Bench。
  - RSIBench（UR）：Claude Opus 5 的 held-out RSI lift 为 +8.3 pp；GPT-5.5 在 Science 训练集上有提升，但 held-out 下降 8.3。
  - ScienceClaw-Eval（arXiv 2610.08691，P）：在 23 个学科上做流式评测，指标包括 gain、retention、transfer。
- **ChemAgent**（ICLR 2025，T3）是化学领域的自更新记忆，用文本做键，没有化学校验器，必须作为基线比较。
- **MOOSE 系列**
  - MOOSE-Chem（ICLR 2025，T3，51 篇论文）和 MOOSE-Chem2（NeurIPS 2025，T3）。
  - MOOSE-Star（ICML 2026，T3）：把复杂度从 O(N^k) 降到 O(log N)，发布 TOMATO-Star（108,717 篇论文）。OpenReview 记录里没有列 SH 机构。
  - MOOSE-Chem3 仍只是 workshop 论文。
- **SH 模型层**
  - Intern-S1（P）：ChemBench 83.4，Grok-4 为 83.3，基本饱和。
  - Intern-S1-Pro（P）：SmolInstruct 74.8 vs 58.3，Mol-Instructions 48.8 vs 34.6。
  - 在 SH 自家的 SciReasoner bench 上，Intern-S1-Pro 得 55.5，GPT-5.2 只有 13.6，存在格式偏置。
  - Chem-R（P，被 ICLR 2026 拒）：yield 0.85，retro 0.39。
- **CheMatAgent**（arXiv 2506.07551，P，venue 未核实）用分层进化 MCTS 加 PRM/ORM，在 137 个工具上离线学习工具规划，并发布了 ChemToolBench。
- **Sage-SciPerception**（G，2026）：QM9S 3-spectra Acc@1 49.75%，S1-Omni 为 45.69%。它所说的"RSI"其实是让模型自己设计 projector 架构。
- **周伯文 keynote**（新闻，2026-09-12）原话："失败经验很难转化为可复用资产"、"反馈缺失、反馈失真"、"假设涌现但验证滞后"。
- **ML 会议先例**
  - 被接收：MOOSE-Chem（ICLR 2025）、MOOSE-Chem2（NeurIPS 2025）、ScienceBoard / Earth-Agent / Thoth（均 ICLR 2026）、LabUtopia / SFE（均 NeurIPS 2025 D&B）。
  - 被 ICLR 2026 拒：Chem-R、InternAgent-MLE、InternAgent-DR（desk reject）、SpectrumWorld（后中 KDD 2026）。
  - 共同规律：被接收的论文要么有清晰的 bench，要么有形式化框架。

## 对 ChemHarness 的直接启示

**可当核心指标的 bench**
- ChemCoTBench（T3）：用 exact match 打分，by-product 一项还有提升空间。
- USPTO forward/retro，以及 Suzuki / Buchwald-Hartwig 产率（AutoRYP，看 R²）：报告把它们列为组建任务流的原料，但这条线没给 venue tier，需要从其他轨道补。
- 只作次要指标：
  - SmolInstruct、Mol-Instructions、ChemBench：在 Intern-S1-mini 或 S2-Preview 上加 harness 是很便宜的实验，但 ChemBench 已饱和。
  - ChemToolBench：用作工具使用切片。
  - ResearchClawBench-Chem、SGI-Bench、SciEvalKit：只用作 OOD 检验。
- 不宜当 headline：SciReasoner bench、Taiyi-Bench、SFE（是否包含化学未确认）。
- 汇报方式采用 RSIBench 的 held-out RSI lift。

**化学特有的算法切入点**
- 记忆和技能的键用化学结构：反应中心或模板、官能团或骨架指纹、机理类别。
- 写入前必须通过校验：RDKit valence、原子守恒与 atom mapping、立体一致性、先例检索、xTB spot-check、held-out replay。
- 主动检索由不确定性触发：反应中心置信度低、遇到没见过的骨架、或校验失败时，转去检索反应先例或做结构相似检索。用 MOOSE-Star 式的可处理性论证来支撑，并报告 cost/accuracy Pareto。
- 建立类型化的化学失败分类（无效结构、区域或立体错误、角色错配、条件不合理、检索遗漏），用它驱动 Self-Harness 式的定向编辑。
- 按骨架或反应类别做 held-out，以此定义"迁移"，例如 forward 到 retro、yield 到 condition。
- 催化切片：HTE 条件推荐、选择性描述符、xTB TS 检查。

**可借鉴的机制**
- InternAgent-1.5 的三类记忆，以及 1 − max similarity 形式的 novelty。
- Self-Harness 的回归验收。
- Chem-R 的"带警示协议"：原本离线蒸馏，改成测试时生成；配合 (1−acc)^α 课程。
- RSIE 的门控规则（复用有收益才保留）和饱和任务替换。
- Skill-as-Pseudocode 的类型化技能契约。
- Sage-Taiyi 的 Evidence State。
- MOOSE-Chem3 的模拟反馈。
- SeevoMap 的 (idea, diff, result) 记录格式。
- 用 Intern-S1 的 SMILES 标签作为结构键。
- MemSFT 作为参数化记忆的消融对照。

**必须比较的 baseline**
- ChemAgent。
- InternAgent-1.5，分别开启和关闭记忆。
- Self-Harness，改造到化学任务流上。
- ChemClaw，作为静态技能消融。
- ResearchHarness，作为 ReAct 基底。
- RSIE，把它的门控复现为消融。
- CheMatAgent，在 ChemToolBench 上比较。
- 骨干模型：Intern-S1-mini、Intern-S2-Preview、Chem-R-8B、SciReasoner-8B、Sage S2.1 Flash。
- Sage-Taiyi 没有代码，只能引用。MolClaw 属于药物范围，这轮只列名。

**威胁与撞车**
- SH 2026 年发了 10 份以上 agent/harness 报告，2026-11 又密集发布了 Taiyi、SciPerception、S2.1 Flash。它公开的下一步（跨研究 repertoire、从执行轨迹做 RSI、自动技能发现）和我们的方向重叠。
- "verified RSI for science"这个方向已经很拥挤，流式评测协议本身也不新。
- 审稿人很可能说"InternAgent 已经有跨任务记忆"，我们只能回答化学键加校验写入。

## 缺口

1. **结构键记忆和技能。** ChemAgent、InternAgent SPM、EvoScientist、RSIE 用的都是文本键。
2. **化学校验门控写入。** SH 现有的门控要么是通用的（Self-Harness 的回归测试、端砚 7 维评审、InternAgent 的 LLM 打分），要么是药物规则。keynote 自己也承认验证是瓶颈。
3. **按化学定义的多族任务流。**
   - ScienceClaw-Eval 跨 23 个学科，但切分时没有考虑化学结构。
   - ResearchClawBench 只有 4 个化学任务，SGI-Bench 等都是静态评测。
   - 因此应定位为评测协议贡献，而不是"首个流式 bench"。
4. **化学感知的检索时机。**
   - InternAgent 总是跑全量检索。
   - CheMatAgent 只离线选工具，不决定要不要检索。
   - SeevoMap 无条件注入经验，MemSFT 不涉及化学。
5. **可复现的催化或机理切片。** SH 只有 Taiyi 的 BO、ARCHE 的 3 个案例和液流电池新闻。
6. **以可执行指标为主。** LLM-judge 类 bench 已被证明可以被 hack。
7. **细粒度的失败记忆。** InternAgent 只把结果标成 pos、neutral、neg 三档；ChemRANG 的负样本只用于离线。
8. **经过验证的技能归纳。** ChemClaw 的反应类技能还是 Planned，仓库已停更。
9. **化学参数化记忆消融。** 目前还没有化学领域的 memory decoder（次要）。

## 存疑与未核实

**报告自身标为弱的信息**
- RSIE 的作者、机构和代码都不明。"SH 血统"只是推断。
- MolClaw 的 Methods 与 Discussion 说法自相矛盾，auto-skill 也没有消融。
- MOOSE-Chem3 ">50% fewer trials" 只出现在 v1。"审稿人质疑模拟器"是推断，因为 OpenReview 返回 403，读不到评审意见。
- 以下几项来源不足：
  - ChemAgent 的机构和 SciBench 评测来自 checker 的记忆。
  - CheMatAgent 的 venue 和数字都未核实。
  - Sci-PRM 没有论文 id。
  - CrystalX 的 JACS、RxnCaption/RxnID 的会议信息都只见于 README。
  - "Sage S2.1 就是改名后的 Atria Dawn"是推断。
  - 液流电池的 "CCS award" 未核实，数字是新闻自述。
- 机构只是根据作者推断的：ScienceBoard、LabUtopia、ARCHE、Skill-as-Pseudocode、Tracing the Cascade。MOOSE-Star 的 OpenReview 记录没有列 SH。

**内部不一致**
- (a) Note 11 仍写 ChemClaw 有 "About 30 MVP skills"，与已更正的 26+17 矛盾。
- (b) TL;DR 和 summary 都说 "best agent 21.5"，但排行榜上 InnoClaw 2.0 得 34.89 还只排第 2。21.5 只是论文内的最佳成绩。
- (c) "Could not verify" 部分仍说 Intern-S2-Preview-35B 的发布日期无法核实，但 checker 已经给出 HF 日期 2026-05-15。
- (d) ARCHE：一处说 arXiv 页面没有列机构，correction 16 却说依据是 arXiv 页面上的 SH 作者。
- (e) AutoMD：NovelSeek 写 force-MAE 0.148 vs 0.158，InternAgent-1.5 写 energy MAE 0.114 vs 0.158。同一个 VisNet 基线值对应了两种不同指标。
- (f) SFE 的 GPT-o3 34.08% 与 Gemini-3-Pro 58.9 可能不是同一尺度。
- (g) Corrections 标题写 "(22)"，实际编号从 2 到 22，只有 21 条。
- (h) Chem-R 在 note 6 仍写 "not accepted"，与 catalog 中的 rejected 不一致。summary 提到的 "retired 31 Oct" 在正文中找不到对应条目。

**完整性**
- 两轮检索都没有用 web search，因此只发在 arXiv、没有 GitHub 仓库的 2026 年 SH 化学论文可能有遗漏。完整性置信度为 medium-low。
