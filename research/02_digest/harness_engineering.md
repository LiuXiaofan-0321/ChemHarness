# C3 Harness Engineering 摘要（harness_engineering）

## 一句话结论
通用 harness 优化已极度拥挤，"自进化化学记忆/技能"槽位也已被占（ICLR 2027 同名投稿 "ChemHarness"、ChemAgent）。剩下能守住的创新很窄：用非 LLM 化学 oracle（价态、守恒、单位、xTB/MLIP、逆合成求解器）作为 harness **结构**编辑的准入与正则信号，并在化学 OOD 切分上配 HDA 归因和等预算对照来证明。项目名需改名或显式区分。

## 关键事实
- Terminal-Bench 2.0（T3，ICLR 2026）：同一模型换 harness 相差 13.7–20.8 pp（Opus 4.6：Claude Code 58.0% → Meta-Harness 76.4%）；固定 harness 换一代模型约 +30 pp（Codex CLI：GPT-5 49.6% → GPT-5.5 82.2%）。数据取自 Guo et al. survey（P，2026-06）Table VIII，不是实时榜单。
- ScienceAgentBench（T3，ICLR 2025）：Claude 3.5 Sonnet 下 self-debug 32.4%，OpenHands 21.6%，单题成本 $0.057 vs $0.958；5 个 LLM 中 4 个是简单循环更好；agent 会伪造数据让代码跑通。
- ChemToolAgent（A，NAACL 2025 Findings）：工具对专门任务（SMolInstruct 型）有益，对通用化学题（MMLU-Chem 型）有害；专门任务的失败以工具调用错误为主。
- SWE-agent（T3，NeurIPS 2024）：ACI 18.0 vs shell-only 11.0（Lite，GPT-4 Turbo），去掉 lint 守卫降到 15.0（−3.0），正好对应价态/sanitisation 守卫。
- Harness-Delta Attribution（UR，ICLR 2027 投稿，P 2026-10）：21 个显著设置中平均 54% 的增益是过拟合、14% 是 test-time scaling，14/21 两者合计超 50%；验证集选择挡不住。
- "Rethinking the Evaluation of Harness Evolution"（W COLM 2026 LLA，另投 ICLR 2027）：等预算下进化并不稳定胜过并行采样或顺序精炼（经 HDA 转述）。"Automated Discovery Has No Universally Superior Harness"（W COLM 2026 LM4Sci，另投 ICLR 2027）：30 个 harness、超过 3.1M rollouts，没有固定最优。
- Meta-Harness（A，COLM 2026，评分 9）：读全 trace 的提议器中位数 50.0，只给分数 34.6、给摘要 34.9；文本分类 48.6 vs ACE 40.9，上下文 11.4k vs 50.8k tokens；数学 harness 迁移到 5 个留出模型，平均 +4.7；TB2 的搜索和测试用同一批 89 题。
- VeRO（T3，ICML 2026 main）：harness 优化基础设施 + VeRO-Bench + 实证研究就被 ICML 接收，是目标会议的框架先例（只读了摘要，没有数字）。
- GEPA（T3，ICLR 2026 Oral）比 GRPO 平均高 6%（最高 20%），rollouts 最多少 35 倍；ACE（T3，ICLR 2026）agents 任务 +10.6%；MCE（T3，ICML 2026）比 agentic CE 平均相对 +16.9%。
- 同名 "ChemHarness: …Asymmetric Dual-Stream Verification"（UR，ICLR 2027，9Dl8rDNp33，数据仅来自作者回复）：验证程序记忆在 UGPhysics 留出折上 +4.5~+6.6，抽象成工具后只有 −0.9~+0.6；SciBench +7.2 / +11.4；跨范式一致性精度 63.0–75.4%，流内一致性 46.2–55.7%；匹配 token 时 7 个主干中 5 个胜过文本 self-consistency。新颖性仍有争议。
- ChemAgent（T3，ICLR 2025）：三类自更新记忆，在 4 个 SciBench 化学子集上最多 +46%（GPT-4）。
- RRSI（P，2026-09）：agentic-workspace OOD 均值 43.6，base 39.7，无正则 40.3；AHE 与 TTHE 最终都低于 base（TTHE −1.7）；Frontier-Eng OOD 17.7 → 22.0。
- RHO（A，EMNLP 2026 Findings）无标签自偏好把 SWE-Bench Pro 从 59% 提到 78%；VERSE（UR，ICLR 2027）发现没有执行验证时优化器自进化会失败，留出 SWE-rebench 42.3 vs 39.2。"无标签"和"验证门控"本身都不新。
- "Harness Updating Is Not Harness Benefit"（A，EMNLP 2026 main）：更新质量与模型能力无关（Qwen3.5-9B ≈ Opus 4.6），收益非单调，中档模型获益最大。
- MatHarness（P，2026-11）：Cu-Zn 甲醇合成催化的单一案例，171 次 MLIP 预筛 + 50 次 DFT，约 10^3 GPU-h，不做跨任务学习。

## 对 ChemHarness 的直接启示
**可当核心指标的 bench**
- 本 track 不提供成熟的化学 headline bench，要从 benchmark track 取。可用的有：SciBench 化学子集（ChemAgent 和同名投稿都在上面报结果，能正面对比；报告没给 venue）、ScienceAgentBench 的化学部分（T3）、QCBench（venue 未给）。
- RSIBench 的 "RSI lift"（留出终值减留出初值）可作自改进指标。Frontier-Eng 只有 3 个反应优化任务（Summit 仿真器），只够做 OOD 辅证。
- Retro*-190 / JMC2025 / FDA30 在 ReTRACE 下 Audit@1 已达 96.7–99.3%，接近饱和，不宜做核心。

**化学特有的算法切入点**
- oracle 门控：harness 编辑只有在留出化学任务上提升、且不增加不变量违例时才准入。可用的检查有 RDKit 价态/电荷、RXNMapper 原子守恒、单位量纲、GFN2-xTB/MLIP 能量、AiZynthFinder、Summit。用金标测门精度，对比 LLM 双流一致（同名投稿）、LLM 审查（DrugHarness）和通用执行门（VERSE）。
- 按化学特征学何时直答、检索、调工具或分解（证据来自 ChemToolAgent 和 ChemGraph），这里是"主动检索"最自然的位置。
- 跨任务学习保真度升级（heuristic → ML → MLIP → xTB → DFT）并早停。
- 化学 OOD 切分（scaffold、反应类、元素/组成、任务族）；泄漏检测改为确定性规则：InChIKey/SMARTS 出现在 harness diff 中即判泄漏。
- 类型化搜索空间（Mol、Reaction、Slab、Conditions、Spectrum、Quantity[unit]），配 verify-invariant、escalate-fidelity 等算子，让发现出来的 harness 可以分析。

**可借鉴的机制**
- 提议与准入：Meta-Harness 的全 trace 文件系统提议器、AHE 的"可证伪编辑"、Self-Harness（上海 AI Lab）的回归测试准入、SkillOpt 的文本学习率加严格留出提升、DarwinX 的"只扩展不回退"、RRSI 的剪枝。
- 动作约束：AutoHarness 和 My Chemical Harness 的合法动作过滤（LLM 不直接输出产物）；ReTRACE 的 Audit@k。
- 搜索控制与部署：Mixture-of-SIB 的按输入路由；"No Universally Superior Harness"里早期进度可预测终值，可用来剪枝；Harness-Zero 把 harness 蒸馏进开源权重。

**必须比较的 baseline**
- 化学侧：ChemAgent；同名双流 ChemHarness（若被接收）；ChemCrow/ChemToolAgent 式手工 agent。
- 通用 agent：ReAct、CodeAct 或 mini-SWE-agent（bash + RDKit）；Claude Code/Codex + 化学 skills（Dral et al. 提出的对照）。
- 优化器：GEPA、ACE、Meta-Harness（以及 MCE）；AFlow 或 ADAS。
- 评估配置：token 匹配的 self-consistency、best-of-N 和顺序精炼三臂；HDA 归因；pass@k；至少 2 个主干，其中含开源模型；报告 token 和美元成本。

**威胁与撞车**
- 项目名已被 ICLR 2027 投稿占用。ICLR 决定日是 2026-12-16，若被接收，到 ICML 截稿时就是已发表的先行工作。
- 药物侧 DrugHarness、DrugSAGE、MOLT 仅列名，不展开。
- 通用的"验证门控进化"已有 VERSE 和 Co-Evolving Validation Gates；"无标签"已有 RHO、TTHE；"逐实例适配"已有 Turbo Harness、JIT-Agent。
- 审稿人惩罚 "Meta-Harness for X" 和"每个组件都有先例"。ICLR 2027 的被拒稿可能转投 ICML 2027。

## 缺口
1. 进化 harness 结构（控制流、工具集、路由），而不只是记忆或技能。证据：同名投稿、DrugHarness、DrugSAGE、MOLT 都只进化记忆或技能（G1）。
2. 用确定性化学不变量和物理 oracle 做准入与正则，并报告门精度。证据：现有的门是 LLM 双流一致（精度 63–75%）、LLM 审查或通用执行（G2）。
3. 在 scaffold、反应类、组成 OOD 上测 harness 泛化。证据：现有工作只用 target-disjoint 或 5 折切分（G3）。
4. 跨任务学习何时升级 oracle 保真度。证据：MatHarness 只有单个研究里手工设计的 MLIP→DFT 阶梯（G7）。
5. 以化学特征做路由，并用 oracle 测出的结果评判。证据：通用的逐实例适配已被声称（G5）。
6. 面向反应、机理、催化的结构索引记忆。证据：MOLT 只覆盖先导优化；同时必须回应"完整验证程序胜过抽象工具"这一结果（G6）。
7. 有学习回路和定量 bench 的催化 harness。证据：MatHarness、ChemReasoner 和 AI4Mat 的工作都是案例研究或没有记忆（G13）。
8. 化学论文还没有把这几项评估规范合在一起：HDA、等预算三臂、pass@k / RSI lift、前沿提议器到开源执行器的迁移矩阵（G8、G9、G14）。
9. 与"通用 coding agent + 化学 skills"的正面对照。证据：Dral et al. 提出过，没人做（G13）。

## 存疑与未核实
- 两篇化学/药物 ICLR 2027 投稿的审稿意见和数值都只来自作者回复；OpenReview 返回 403，checker 没有绕过。
- "Rethinking…"的结论是 HDA 的转述，正文没打开。DGM 每次约 $22k 只出自别人的作者回复。ADAS 的数字没复核。
- 只读了摘要的：VeRO、MOLT、VERSE、RSIBench、Turbo Harness、Harness-Zero、Skill-V、Life-Harness。只见到标题的：EvoRule、Harness Training、Harmony、Evo²、MILO 等。AgentXRay 未复核。
- 未核实的 venue：OpenHands SDK（MLSys 2026）、Inefficiencies of Meta Agents（ICML 2025 PRAL）。
- TB2 数字来自综述表，不是实时榜单；ForgeCode 的 81.8% 无法复现；TB2 有 28/89 题有缺陷。
- "RSI-Memory" 在 OpenReview 上没找到。2026 年中以后的工业博客覆盖不足。
- 内部不一致：
  - (a) summary 的 open questions 和报告"Could not verify"里仍写 ICLR 2027 决定在 late January / January 2027，与更正后的 2026-12-16 冲突。
  - (b) summary 说新增 33 项，audit log 说约 45 项、约 30 行。
  - (c) Meta-Harness 已更正为迁移到 5 个留出模型，但 note 1 只列了 4 个模型名。
  - (d) ResearchClawBench 写"best agent 21.5"，又写"frontier mean 26.5"，均值高于最佳，口径不明；"May 2026"与 arXiv 2606 编号也对不上。
  - (e) RRSI 目录写"+4.3 OOD"，与 43.6 − 39.7 = 3.9 不符，+4.3 实际是 Frontier-Eng 的 17.7 → 22.0。
  - (f) summary 里"约 40+ 篇 ICLR 2027 投稿"在报告中没有计数支撑。
  - (g) SciBench、QCBench、UGPhysics 的 venue 报告都没给。
