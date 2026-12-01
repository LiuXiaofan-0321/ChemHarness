# D2 上海AI Lab（浦江实验室）化学/科学 bench 摘要

## 一句话结论
SH Lab 体系里唯一同时满足"T3 + 规则评分 + 化学原生（条件/催化）"的是 RxnOptBench（NeurIPS'26 E&D，SH Lab 关联仅凭作者重叠）；它应与 ChemCoTBench（V1 T3 / V2 P）的步骤验证器组成主表。但 SH Lab 已握有 BO 闭环、MolClaw 技能固化、ResearchHarness 等全部零件，ChemAgent（ICLR'25）也已做过化学跨任务记忆，ChemHarness 能主张的只剩"化学结构化键 + 验证器门控的记忆写入/删除 + 带迁移与成本度量的跨任务流协议"。

## 关键事实
- **RxnOptBench**（NeurIPS 2026 E&D，T3）：来自 232 篇论文的 552 张真实筛选表，共 4,773 道 MC/填空题；用确定性产率/选择性效用评分，分有/无先例两个版本。作者称"substantial headroom"，但逐模型分数未提取。数据 HF gated、非商用。一条审稿标题为 "technical problems in evaluation"。
- **ChemCoTBench-V2**（arXiv 2026，P；PKU/IDEA）：5,620 样本，带 RDKit 步骤验证器。条件排序 Type-I 有效率 99.4%，状态一致却只有 11.6%；SMILES 等价最终答案 86.9、全步骤 29.9；双目标联合成功率 9.8%/6.1%。工具增强推理被列为 future work。**V1**（NeurIPS 2025 D&B，T3）retro/condition top-1 均为 0.20（V1 未复核）。
- **RxnBench**（JCIM 2026，J；DP Technology）：SF-QA 0.9626，已饱和并冻结。FD-QA 为 540 题/108 篇 PDF，最佳 0.625（Gemini-4-Argon），结构推理 ≤0.59，Intern-S1 0.195。许可 CC-BY-NC-SA。
- **QCBench**（JCIM，J；SH Lab）：350 道数值题，o3 46.8%（arXiv v2）；分析化学 25.3、高分子 27.1 最弱；未测工具。
- **ChemBOMAS HTE**（arXiv 2025，P；ICLR'26 拒）：Suzuki/芳基化/Buchwald 四组的 best-found 为 96.15/81.26/80.00/56.81，数据集最大值为 96.15/84.65/80.91/56.81，因此只能测样本效率。Suzuki 3 轮收敛，纯 BO 需 16 轮。
- **SGI-Bench**（arXiv 2025，P）：DR exact match ≤18.48，SLA 约 50%；dry 实验代码可运行率（SER）98.85，PassAll@5 只有 36.64；wet 最佳 36.63。HF 自 2026-06-02 起 gated，目的是"预防"检索泄漏。
- **SpectrumBench**（KDD 2026，A）：逆问题 3.50%、de novo 6.41%，但两项分别只有 20 和 19 题。训练型系统 SpectraLLM（ICLR'26）和 MM-Spectrum（ICML'26）已存在。
- **化学并非最弱学科**：SFE（NeurIPS'25 D&B，T3）中 o3 化学 28.91，天文 24.24 更低；ResearchClawBench（P）中 Claude Code 化学 9.3、神经科学 5.5；SGI 实验推理把化学列为较易学科。
- **ResearchBench**（ACL 2026 Findings，A）：化学 113 篇；摘要称 LLM "excel at inspiration retrieval"，正文称检索能力约在 70B 处陷入瓶颈。
- **MolClaw**（arXiv 2026，P）：70 个专家技能，已有自动 skill index（"skill crystallization"），Limitations 却自认技能层静态；曾三轮重复一项已被否证的编辑。
- **ChemAgent**（ICLR 2025，T3）：三类自更新记忆，SciBench-chem 上 GPT-4 最高 +46%；记忆仅由每子集 8-16 道 dev 题构建。
- **ChemMAS**（ICLR 2026，T3）：机理 grounding + 多通道先例召回做条件推理，比领域基线高 20-35%。
- SH Lab 的回路工作全部只在单任务或单 campaign 内学习：MOOSE-Chem3（W，15.2 vs 28.6 trials）、LGBO（ICLR'26）、TagBO（NeurIPS'26 spotlight）、Sage-Taiyi（P，54.0 vs 47.9）。
- **饱和项**：ChemBench4K 83.4，MolLangBench（ICLR'26）识别/编辑约 86，ChemCoTBench 编辑 Add 100。
- **ChemCost**（NeurIPS 2026 E&D，T3）：判分不靠 judge，最佳 agent 为 50.6%。

## 对 ChemHarness 的直接启示
**可当核心指标的 bench**
- 主表 1：RxnOptBench。T3、规则评分；用有/无先例两版对比，量化主动检索的收益；可按反应类别或论文切成任务流。
- 主表 2：ChemCoTBench V1（T3）作正式主表，V2（P）作扩展，同时报告 closed-book 和 tool-allowed 两种协议。
- 次要：MolecularIQ（ICLR'26，符号验证）；QCBench 按子领域切流，先跑工具基线看是否饱和；RxnBench-Doc 测文内检索。
- 案例：HTE oracle 加 ChemVD 做跨 campaign 迁移，指标用达到 95% 最大值所需轮数，或小预算下的 regret。
- 不用作 headline：ChemBench4K、RxnBench SF-QA 已饱和；SFE、ATLAS、ResearchClawBench 靠 judge 评分，化学样本也少。

**化学特有的算法切入点**
- 记忆以反应类别、机理和催化剂家族为键，只接受通过验证器的结果写入（对应 G3）。
- RDKit 步骤状态检查与单位、量纲、化学计量、热力学一致性检查，同时作为技能写入和删除的验收测试（对应 G2/G6）。
- 以化学实体为键的主动检索（反应 SMILES、条件、筛选表），从已验证的失败中学习何时检索（对应 G5）。
- 跨 campaign warm start：用 Suzuki 的经验启动 Buchwald，或在底物 OOD 拆分间迁移（对应 G11）。
- 把"候选结构搜索 + 谱图/规则检查"做成技能（对应 G4），但必须与训练型系统对比，不能只比 prompting 基线。

**可借鉴的机制**
- RxnOptBench 的先例对照设计。
- MOOSE-Chem3：用 LLM 模拟器（ρ 0.960）配合反馈排序。
- ChemBOMAS：用 RAG 划分搜索空间，再以 UCB 选子空间。
- MolClaw：L1/L2/L3 三层技能加置信门控。
- SCHEMA（NeurIPS'26）：错误沿轨迹传播的审计，可用于记忆卫生。
- SGI 的 TTRL：用检索新颖度作奖励，49.36→62.06。

**必须比较的 baseline**
- ChemAgent（必须）、MolClaw/ChemClaw、ChemMAS、ResearchHarness。
- ChemBOMAS/LGBO/TagBO、ChemDiffAgent，以及通用记忆方法 ReasoningBank/ACE。
- DrugSAGE 只作相关工作（药物方向，本轮不展开）。

**威胁与撞车**
- SH Lab 已握有 RxnOptBench、BO 回路、技能固化、ResearchHarness（"harness"这一框架已被占用）和 AFE，可能先在 RxnOptBench 上发布自家 agent 结果。
- MolClaw 已有技能固化，所以不能主张"技能会增长"；ChemAgent 已是 T3，所以不能自称"首个自改进化学 agent"。
- Selm（ICLR 2027 在审）是通用的自演化技能库。
- 主动检索必须加时间截断、域名黑名单和泄漏审计。

## 缺口
- **G1**：还没有工作在规则验证的反应、条件或催化任务流上同时报告前向/后向迁移、记忆污染对照和单位增益成本。证据：ChemAgent 记忆只来自 8-16 题；MolClaw 自认技能层静态；SH Lab 的回路只在单任务内学习。
- **G2**：没有"允许工具且逐步验证中间化学状态"的评测。V2 把工具列为 future work；ChemCost、ChemToolBench 和 ChemDiffAgent 测工具使用，但不验证状态。
- **G3**：条件选择仍弱（V2 状态一致 11.6%）。benchmark 侧已有 RxnOptBench 和 ChemMAS，开放的是方法侧。
- **G4**：结构解析只对 prompting 的 LLM 接近地板（SpectrumBench 逆问题 3.50%，TOMG MolCustom ≤0.25）。训练型的 SpectraLLM、MM-Spectrum 和符号验证的 MolecularIQ 已经存在。
- **G5**：规模解决不了检索（约 70B 瓶颈；SGI EM 18.48）。RxnOptBench 的先例变体可以测量这一点，但必须控制泄漏。
- **G6**：代码能跑而答案错（SER 98.85 vs PassAll@5 36.64）；QCBench 没有工具基线；化学验证器尚未被测试。
- **G7**：文本合成协议推理没有自动评测的 bench（SGI wet 只有 68 项）。
- **G9**：SFE、ATLAS、ResearchClawBench 和 MOOSE-Chem 都依赖 LLM judge，化学样本也少，headline 必须建立在规则评分上。
- **G11**：HTE oracle 衡量的是样本效率，不是终值。
- **G12**：立论应落在化学任务的结构上，不能说"化学最难"。
- **本摘要补充**：T3 且规则评分的化学 bench 很少。推荐主表中只有 RxnOptBench 是 T3，V2 是 P，RxnBench-Doc 和 QCBench 是 J。

## 存疑与未核实
- RxnOptBench、LGBO、TagBO、ChemMAS、Intern-Atlas、SCHEMA、MOOSE-Star 与 SH Lab 的关联仅凭作者重叠；RxnOptBench 的分数和评测质量都待核实。
- SGI 的 SLA "约 65"未证实（正文为约 50%），化学题数未知。oMeBench 的 37.9 来自二手站点。ChemCoTBench V1 子任务数未复核。
- **QCBench**：o3 46.8%（v2）与其他 track 引用的 49.7% 不一致。目录写"随难度下降"，但 o3 easy 58.6、medium 43.2、difficult 48.7 并不单调。JCIM 收录未见 DOI。
- **SpectrumBench**：目录和审计已改为"572 次模型调用"，注释 10 仍写"572 questions"。KDD 收录只依据 DBLP 导入的记录。
- **SGI wet**：TL;DR 写最佳 36.63（GPT-4.1），注释写序列相似度约 35.5、参数准确率约 40.6，口径不一。
- **ChemAgent**：摘要的"+46%"与其他 track 引用的 19.48→57.16 口径不同。
- **目录与审计日志不符**：审计日志称已新增 RxnOptBench 独立行和 MOOSE-Star（ICML'26）行，并重写了 ChemCost/BEAKER/DrugSAGE/SafeLab 行，但本版目录（39 行）中都没有；SFE、MolClaw 也无独立行。summary 称"Items: 45"。
- 置信度两处说法不同：summary 写 medium，审计末尾写 medium-high。
- Agents-A1 的 MolBench-bind 在审计中写作"56.8 / 62.2"，未说明含义。LabUtopia 任务数有 30 与 over 50 两种说法。SciEvalKit 把 ResearchBench 标成 ICML 25。
- ChemVD 无论文；AFE 的数字只来自 README；MolecularIQ 的机构是推断的；CatalystBench、URSA、IR-Agent、RetrOrchestrator 只有标题。
- PRING（生物方向）不在本轮范围内，已略去。
