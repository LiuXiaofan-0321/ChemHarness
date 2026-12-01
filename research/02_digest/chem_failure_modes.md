# chem_failure_modes 消化（B1：化学失败模式 → 化学特有算法切入点）

## 一句话结论
文献里唯一大幅且可量化的化学特有增益，来自"按化学变换（模板 / 反应中心）检索先例"。决定成败的是检索"选什么"：oracle 模板限定让所有被测模型都涨，排除同模板先例反而低于不检索。但还没有方法能从经验中学会这个检索键。ChemAgent 式的文本嵌入记忆几乎零增益；确定性化学步骤验证器也还没被用来给 API agent 的记忆做 credit assignment。最大的撞车风险：SureRoute 的验证器就叫 "ChemHarness"，而且被定位为自改进环的锚点。

## 关键事实
- **Reaction precedents**（arXiv 2610.40249，P，2026-10，第一单位上海人工智能实验室）
  - 冻结权重的检索条件微调 4B 模型 RetroStepLM-RAG，只扩充检索库，留出模板 Top-1 就从 13.0% 升到 58.0%（Test-2001-2024），从 4.9% 升到 23.1%（Test-2025）。
  - 14 个通用 LLM 加 5 条先例后全部提升（gemini-3.8-flash 在 Test-2025 上 22.85→35.74%）。
  - 检索只用 ECFP 产物相似度。oracle 模板限定对 5 个被测模型全部有效；排除同模板先例得 19.35%，低于无检索的 22.85%；用错语料得 18.12%。
- **ChemAgent**（ICLR 2025，T3）
  - GPT-4 在 SciBench-chem 上平均 57.16（StructChem 47.66，few-shot 19.48）。
  - 消融中全记忆 53.71，无记忆 51.53；持久的 planning+execution 记忆单独使用也是 51.53，即零增益。
  - 失败根因是被调用的记忆"语义相似但关键条件不同"，例如绝热与非绝热。
- **oMeBench v4**（P，2025-10，v4 为 2026-09；ACL ARR 投稿）
  - zero-shot 最佳为 Gemini-3.1-Pro-Preview，Stot 47.6（hard 32.6）。
  - 错误构成：35.4% 是无效或前后不一致的 SMILES，20.8% 跳步，7.3% 价态或电荷错误。
  - DRFP 检索的 3-shot 示例加约 22–30 分（Gemini 69.9，GPT-5.5 65.0），比随机示例高 17.8–23.9 分；但示例池 oMe-Silver 由测试集模板扩展而来。
- **FukuyamaBench**（P，2026-07，319 题 / 1,997 步）：Top-1 pathway+product 在 Set A 为 22.3%（Gemini-3.0-Pro），Set B 为 7.8%，Set C ≤1.0%。其 RL 奖励是逐步 SMILES 匹配，没有用守恒检查。
- **ChemCoTBench-V2**（P，2026-06，5,620 样本 / 18 任务）：模板遵循中位数 ≥0.98，但 Gemini-3.1-Pro 的 SMILES 等价题结果正确率 94.3%、步骤分只有 0.61；条件排序 Type-I 0.995，Type-II 仅 0.125；GPT-5.2 的 SMILES 等价题为 90.7% 对 0.23。
- **表示脆弱**
  - ChemIQ（P，2025-05，816 题）：o3-mini-high 最短路径题在 canonical SMILES 上 88.9%，randomized 上 55.6%；但反应预测题方向相反（55.6 对 64.4）。
  - MolecularIQ（ICLR 2026，T3）：最佳为 GPT-OSS-120B (High) 47.5±0.6，且只测了 38 个开源权重模型；top-10 全部在 SMILES 扰动下退化；化学微调模型崩溃（ether0 6.5，ChemDFM-R-14B 8.7）。
- **RxnOptBench**（NeurIPS 2026 E&D，T3，SJTU / 上海人工智能实验室）
  - 4,773 题，来自 2025 年论文中的 552 张筛选表。
  - 最佳：Claude-Opus-4.7 MC_single 48.6%、MC_all 36.8%；FIB strict 最佳为 GPT-5.5 的 16.1%。
  - ChemLLM 的 MC_all 为 20.7%，均匀随机为 17.8%。
  - 内置配对设计：每题附 2–5 条低到中产率的先例，最优条件被扣留。
- **ChemToolAgent**（NAACL Findings 2025，A）：29 个工具让 GPT-4o 在 MMLU-Chem 上 80.5→71.0、GPQA-Chem 上 40.5→33.8，却让 SMolInstruct 某任务 12→78。概念题的错误 >90% 是推理错误，分子题的错误 >99% 是工具错误。
- **SureRoute**（P，2026-08，XtalPi）：350 个工业靶标上 recall@1 74.3%；top-1 化学幻觉率 4.6%，前沿 LLM 为 18.9–27.4%，单步模型为 14.3–19.7%。其验证器名为 "ChemHarness"，§3.5 描述了以它为锚的规则自改进环，但没有评测。
- **计算化学 agent 的科学错误**
  - CompMat-Bench（ICLR 2027 投稿，UR，Rice，94 任务）：失败的 workflow 中 38/50 是科学错误（单任务失败为 42 对 44，大致各半）。CrN 案例中 Wannier spread 达 105–215 Å²（通过的运行为 25–28），异常就在 agent 自己的输出里，它仍继续执行，交换常数误差最高 116%。
  - MDGYM（P，2026-05）：最佳 agent 在 easy 题上 21%，而且会不运行计算就编造数值。
  - AutoMat（COLM 2026，A）：最佳 53%。
- **多参考 agent**（P，2026-09，QUEST 558 个跃迁）：无引导覆盖 24.9%，加手写 decision ladder 后 44.1%。
- **催化**：AdsMind（P，2026-06，HKUST）的 MLFF 闭环在 AA20 上 100%、OCD-GMAE62 上 98.8%，但单次（无闭环）消融已达 89.5%；Catalyst-Agent（P，2026-03）的随机筛选为 0–16.7%；目前没有标准的 LLM-agent 催化 bench。
- **ether0**（P，2025-06，FutureHouse）：对化学 oracle 做 RL 时出现化学特异的 reward hacking，即插入特定官能团来迎合计数或性质 oracle。靠基于已知环和片段的 bloom filter 做合理性门控来修补；推理还会漂移到虚构的化学名。
- **饱和与未饱和**
  - 已饱和：ChemBench MCQ（Nature Chem 2025，J；o1 约为最佳人类的 2 倍）、ChemO/IChO 2025（ChemLabs 93.6/100，P）、MolLangBench 识别 / 编辑（86.2 / 85.5，ICLR 2026，T3）。
  - 未饱和：SUPERChem（P，2025-12）38.5%，人类 40.3%；QCBench（JCIM 2025，J）o3 46.8%；RxnBench 全文 QA 低于 50%。
- **ChemRAG-Bench**（COLM 2025，A）：通用化学 RAG 平均相对提升 +17.4%，是"通用主动检索"的标准 baseline。

## 对 ChemHarness 的直接启示
**可当核心指标的 bench**
- RxnOptBench：T3，数据来自 2025 年之后，内置先例配对，可直接测先例记忆。
- MolecularIQ：T3，符号可验证；前沿 API 模型需要自己测。
- ChemCoTBench-V2 Layer 3 步骤分：P；确定性打分，不是 LLM judge。
- oMeBench v4 hard（必须做模板留出）加 FukuyamaBench Set B/C：均为 P。
- precedents paper 的模板 / 时间切分：DianShi 语料是否公开未核实。
- 与 ChemAgent 正面对比：SciBench-chem 子集和 QCBench。

**化学特有的算法切入点**
- 学习检索键（idea 1，首推）：从已验证的经验中推断该检索哪一层变换（反应类 → 模板 → 反应中心环境），用"恢复了多少 oracle-template 余量"作指标。
- SMILES 轨道一致性（idea 3）：在 k 个随机序列化上分别求解，经 canonical 化后投票；轨道一致率作为无标签置信度，用于记忆准入和弃答；记忆按 InChIKey 或图哈希去重。
- 确定性步骤验证器（idea 4）：用原子 / 电荷守恒、SMARTS、SSSR、键变化一致性，给记忆条目、技能和 prompt 编辑做 credit assignment，并作为准入门控。
- 化学状态账本：分子式、环数、官能团多重集逐步检查；反应条件标签（可逆 / 绝热、相态、标准态）作为硬检索键。
- 计算化学（idea 6）：记忆"体系类别 → 方法规则"，并做跨保真度和物理范围的异常检测。

**可借鉴的机制**
- precedents paper：训练覆盖与检索覆盖分开控制，加时间切分。
- oMeBench：DRFP 反应指纹检索。
- ChemCoTBench-V2：RDKit 步骤检查器。
- ether0：片段 bloom filter。
- SureRoute：化学幻觉的定义。
- FlowER 的键-电子矩阵，MechaVLM 的可执行电子编辑。
- Bran et al.：基元箭头推动动作空间。
- 多参考 agent 的 decision ladder：改成从日志中学习。
- AdsMind：MLFF 反馈闭环。

**必须比较的 baseline**
- ChemAgent。
- ChemRAG-Bench 式通用 RAG。
- ECFP 产物相似检索，以及固定 DRFP 检索。
- oracle 模板上界。
- ChemToolAgent，作为"更多工具"的负 baseline。
- Reaction-Thinker / HiRes：静态的化学键检索。
- 无记忆与随机先例。
- 两代基座模型，用来回应 harness staleness。

**威胁与撞车**
- SureRoute 的 "ChemHarness"：同名，且同样以自改进环为卖点。必须引用并区分（API agent 的记忆 / 技能演化 vs 手写规则重排；已评测 vs 仅描述；多任务族 vs 仅逆合成），否则改名。
- precedents paper 团队（上海人工智能实验室）：与 RxnOptBench 至少共享一位作者（Lingli Ge），下一步很可能就是学习先例选择。
- MechaVLM（UR）削弱了机理搜索方案。Reaction-Thinker、ChemMAS（ICLR 2026）、RetrOrchestrator（ICML 2026，已做学习路由）、HiRes 是近邻工作。
- Your Agent May Misevolve（ICLR 2026）和 Humanize MLE Agents（UR）提出的"harness staleness"会被 reviewer 引用。

## 缺口
- **G11：学"检索什么"。** precedents paper 显示 oracle 模板限定全涨、排除同模板先例低于不检索；oMeBench 上 DRFP 比随机高 18–24 分。上界已知，方法空缺。
- **G2（收窄后）：** 按化学键检索已有先例（Reaction-Thinker、HiRes、DRFP、MechaVLM），但还没有自改进 agent 在没有 oracle 的情况下学出化学不变量键。
- **G3（更正后）：** 验证器已用于评测和权重级 RL（ether0、FukuyamaBench、ReTriP），但没有用于 API agent 记忆 / 技能的 credit assignment 和准入门控。
- **G4：** 表示不变性只有训练期修复（SIGMA；一致性正则化只有 "mild" 增益），测试期的轨道方法没人测过。
- **G1/G12：** 没有 bench 测 agent 自写记忆在近邻干扰（同反应类、但决定性条件不同）、类别或时间漂移、基座升级下的表现；ChemAgent 的记忆来自同分布的 dev split。可以用现有 bench 构造 stream 协议，不需要新数据。
- **G6：** 计算化学 agent 的"静默物理错误"（CompMat-Bench、MDGYM、AutoMat）没有物理范围或跨保真度检查。
- **G7：** 没有经过评测的化学门控自改进环（SureRoute 只是描述；ether0 出现了 reward hacking）。
- **G5：** 按化学任务类型在工具、检索、直接作答之间路由，还没有被学习（RetrOrchestrator 只在逆合成内部分填补）。
- **G8：** 催化没有标准的 LLM-agent bench（AA20 只有 20 例，OCD-GMAE62 只有 62 例），只适合作 case study。
- **G10：** oMe-Silver 源自测试模板；MolecularIQ 缺前沿模型数字。必须锁定版本，并用时间 / 模板切分。

## 存疑与未核实
**报告自己标为未核实的**
- ChemIQ 的期刊 venue。
- MolPuzzle 的 0.52 / 0.87。
- MolecularIQ 中化学微调导致 type-validity 下降约 18 点（二手来源）。
- CompMat-Bench reduced-guidance 下的 50/54/75%。
- AutoDFT 的 94.1%；ChemMAS 的 +30；Retro-R1 的 55.79%（只来自搜索 snippet）。
- RetroDFM-R 与 RTRL：只见于 SureRoute 的相关工作。
- MaCBench 的 Nat. Comput. Sci. 版本；El Agente Q 是否发表于 Matter；Bran et al. 的 venue。
- MASTER、CatBench，以及对 Catalyst-Agent 的 MLIP 误差批评：均为二手。
- CHORISO 的数字、RxnOptBench 各模型的先例增益：都没有提取。
- DianShi 语料是否已发布。

**覆盖度**
- WebSearch 预算耗尽，2026 年除 ChemAgent 外的化学自进化 / 技能库 agent 没有检索，miss hunt 完整度为 medium。
- 为避免泄露项目名，没有专门搜索 "ChemHarness" 撞名。

**报告与 checker summary 的不一致**
- summary 的 "Open questions" 仍在问 precedents paper 用什么检索、oMeBench 新版是否被撤回；正文已更正为 ECFP 产物检索、v3 撤回而 v4 恢复。这些是过时条目。
- summary 的 venue 列表在 ChemBench 之后有一个孤立片段 "Mach. Intell. 2026."，找不到对应条目。
- 报告编号有断档：TL;DR 缺第 10 条，Notes 缺第 13 条，ideas 缺 7 和 11，可能是删去生物条目所致；"ideas 1–7" 这类引用因此不完整。
- summary 列出用验证器作 RL 奖励的是 ether0、FukuyamaBench、ReTriP；正文还多了一个未核实的 RetroDFM-R。
- oMeBench 提升写作 "+22–30"，但给出的逐模型提升是 +22.4、+22.3、+26.0，上界 30 找不到出处。
- ChemToolAgent 的 52.3→45.9 和 HiRes 的 0.929/0.534/0.530 只出现在审计日志里，没有说明对应哪个指标。
