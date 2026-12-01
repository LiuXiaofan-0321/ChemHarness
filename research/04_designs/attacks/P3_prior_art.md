# P3 守恒校验子门控（CSG）先行工作检索

检索日期：2026-11-25。对象：`04_designs/P3_invariance_coherence_v1.md` 的 5 条主张。

先查了本地的 DESIGN_PACK（N1–N15、O1–O14）、C §6、E §2 和 A_benchmark_catalog，下面只报本地没有、或只点过名的工作。

检索面：
- WebSearch 约 50 次；arXiv API 约 20 次（含 2026-05 至 2026-11 的日期过滤）；OpenReview search 端点约 45 次（覆盖 ICLR 2027 投稿、NeurIPS 2026 主会和 workshop、TMLR、COLM 2026）。
- 一手页面：arXiv 摘要和 HTML、neurips.cc、ACL Anthology、GitHub。

标记约定：
- 【一手】已在主页面读到摘要或正文。
- 【检索页】只在检索结果里见到官方列表或摘要片段，没有打开原文。

---

## 0. 结论先行

1. **"化学里用确定性检查做无标签验证，失败才检索，只修被标记的断言"已经有人做了。** 做的是 *Grounded verification of chemical and materials reasoning: detection is the bottleneck*（arXiv 2607.17417，2026-07），本地文件没有收录，是本轮最重要的新发现。
   - 它没有跨题记忆。
   - 它的检查几乎全是数据库查表（PubChem、Materials Project），不是守恒或闭合关系。
   - 它的命题 1 已经给出"净增益 ≈ 基线错误率 × 检出召回 × 修复率 − 误伤项"，并且实测"收益只在验证器覆盖的范围内到达最终答案"。这直接压缩了 C1 的"检索触发与定位修复"和 C5 的"剂量–响应"。
2. **"化学 agent 的表示不变性检查门"在 NeurIPS 2026 的 ML4Molecules workshop 上已经出现。** 论文是 MWIB（*Do Molecular Agents Reason, or Merely Follow Representations?*）。它用原子重编号、重新选根、同义命名和候选重排构造同构输入，再用"规范图投影 + 不变性检查门"把工作流一致率提到 96.5% 以上。C1 的 I 类"轨道证书"不能再说没人在化学 agent 上做过。
3. **"一个验证信号贯穿记忆的准入、检索、冲突消解和归档"这一生命周期设计，通用域已有。**
   - MemGuard（arXiv 2608.21867，2026-08）把验证器输出作为持久元数据，在准入、检索、冲突消解、摘要和归档各环节复用。
   - GLOVE（NeurIPS 2026）在没有标签的情况下，用记忆与新观测之间的不一致来校正记忆。
   - CSG 剩下的新意只在信号本身：精确化学律，而不是 LLM 打分或环境探测。
4. **"确定性结构检查比第二个模型视角更能压低假接受"，通用域已有直接证据。** CAVEAT（ICLR 2027 投稿）在 GUI agent 上给出了这个结论，代价是召回下降。C2 的经验主张因此只能写成"化学实例与可测条件"。
5. **用捕获–再捕获估计"未检出错误"不新，而且有一个 2026-10 的预注册负结果。**
   - 方法本身：ICDM 2004 已经用两个以上独立分类器加对数线性模型，在无标签条件下估计假阴性数；软件审查领域从 2000 年起就系统评测过。
   - 无标签估计验证器误差：Platanios（2014、2017）、Weaver（NeurIPS 2025）、FUSE（2026-04）。
   - 负结果：一个公开仓库（GitHub/Zenodo，2026-10）用 LLM judge 和 confident learning 在 MMLU-Redux 上做了两次预注册实验，结论是"校准良好，但区间太宽而无用"。
   - 所以 C3 作为方法贡献判为 anticipated。
6. **一个对 K1 不利的新证据。** CAFT（ICLR 2027 投稿）在力学题上，8B 模型的守恒违例为 0/320，32B 基座只有 0.31%；2607.17417 也报告前沿闭源模型在分子式错误上接近天花板。两者都支持一个风险：前沿底座上 II 类违例率可能低到让 CSG 没有余量。
7. **新意评分 3/5。** 组合本身（精确化学守恒和闭合残差 → 冻结 API agent 的跨题记忆准入、违例图谱和预算分配）没有找到完全相同的先行工作，但每个部件都有先例。论文必须把卖点收窄到"无需参考数据的关系型化学律，作为记忆准入信号"，并与上面几篇正面比较。

---

## 1. 逐条主张

### C1 守恒校验子门控（CSG）：一个无标签信号，即精确化学关系的类型化残差（等变轨道证书、守恒残差、跨答案闭合），同时决定记忆准入、定位修复、检索触发和退役

**最接近的工作**

| 工作 | 状态·日期·链接 | 已经做到的 | 没做到的 |
|---|---|---|---|
| Grounded verification of chemical and materials reasoning: detection is the bottleneck（Polat, Kurban 等） | arXiv 2607.17417，2026-07-19，v2 2026-08-20【一手】 https://arxiv.org/abs/2607.17417 | 分层确定性验证器：Tier 0 语法；Tier 1 PubChem 分子式与物相空间群查表；Tier 1.5 Materials Project 形成能等表值；Tier 3 DFT 兜底，留出集上没调用过。**只在检查失败时检索参考值**，每 100 格检索 17 次，盲目 RAG 是 100 次。**只修被标记的断言**，标记后修复成功率 80–97%。4 个模型（含 Claude Sonnet 5、GPT-5.5）、528 条提示，分子式错误从 22% 降到 4%。对比了 CoVe、SelfCheckGPT、语义熵、best-of-8 | 没有任何跨题记忆或经验积累；检查以数据库查表为主，没有元素、电荷、电子衡算或闭合类关系；不涉及等变证书；是自建语料，不是三大会 benchmark |
| MWIB：Do Molecular Agents Reason, or Merely Follow Representations? Evaluating Scientific Workflow Equivalence and Invariant Error Recovery（Albayrak） | ML4Molecules 2026（NeurIPS 2026 workshop），OpenReview FKEOxlpx2u，2026-08-23【一手】 https://neurips.cc/virtual/2026/177533 | 把原子重编号、重新选根、同义命名、候选重排定义为同构变换。随机化 SMILES 下工作流一致率降到 42.1%，决策翻转最高 51.7%。注入不物理的分子量、反号的 logP 来测错误恢复，默认 agent 恢复率不到 25%。提出 "Verification-First Equivariant Agent Architecture"（规范图投影 + 不变性检查门），一致率超过 96.5%，恢复率超过 95% | 单作者 workshop 论文，240 余条轨迹；没有记忆；没有守恒或闭合残差；用"投影成规范形"而不是"在难表示上出证书" |
| MemGuard: Persisting Verifier Signals for LLM-Agent Memory Governance | arXiv 2608.21867，2026-08-22【一手】 https://arxiv.org/abs/2608.21867 | 把验证器输出转成 reward、confidence、label、uncertainty 描述符，挂在每条候选记忆上，在**准入、检索、冲突消解、摘要、归档**中复用。在 Terminal-Bench 2.0、SWE-Bench Verified、WebArena、Mind2Web 上，与 4 种记忆基线和一个 verifier-only 对照在等运行预算下比较 | 验证器是多准则打分（LLM 式），不是精确律；不在化学上 |
| GLOVE: Global Verifier for LLM Memory-Environment Realignment | NeurIPS 2026 poster，OpenReview AAW7ljVgUz【一手】 | 不用任务真值，也不依赖模型自省；主动探测"取回的记忆与新观测之间的不一致"，据此校验和更新记忆，应对环境漂移 | 信号是环境观测，不是领域律；不在化学上。本地 raw 文件只点过名 |
| CAVEAT: A Deterministic Structural Veto Rather Than a Second Model View Lowers GUI-Agent Verifier False Positives, at a Recall Cost | ICLR 2027 投稿 gfgvdsOX6v，2026-09-18【一手】 | 在专家判定为假的记录上，读答案的视图报成功 67.7%，双视图规则 22.6%；结构检查贡献了 78.6% 的下降；召回付出代价（50%）；预注册的 111 条轨迹复现了结论 | GUI 域；不涉及记忆 |
| Conservation-Aware Fine-Tuning (CAFT) | ICLR 2027 投稿 mxLIkKCAGZ，2026-09-17【一手】 | 用规则验证器判断推理链是否守恒（能量、动量），据此造 DPO 偏好对。1.5B 上守恒违例率 5.62%→1.25%，准确率 +16.9 pp；8B 无可分离效应（0/320 违例）；32B 基座 0.31%，CAFT 无效（天花板） | 物理力学；要训练权重；不涉及记忆。它对本方案的意义是一个**威胁**：强模型几乎不违守恒 |
| RTRL: Round-trip Reinforcement Learning | COLM 2026，arXiv 2510.01527【一手】；同类 RetroRLFF，arXiv 2610.15141（2026-10）【一手】 | 化学中"正向∘逆向"闭合作为无标签奖励；RetroRLFF 用冻结的正向模型给逆合成打一致性奖励，round-trip top-1 从 83.1% 升到 90.1% | 训练期 RL，不是冻结 API agent 的准入。本地只点过名 |
| 同名 ChemHarness（ICLR 2027 #22190） | 本地已知 | 双流一致门、记忆、无标签 | 已在本地对比 |

**通用先例，单列一行。**
- Platanios et al.（NeurIPS 2017，arXiv 1705.07086）【检索页】：明确写出"违反逻辑约束 ⇒ 至少一个分类器错"，并据此无标签估计准确率。
- Fluri, Paleka, Tramèr（arXiv 2306.09983）【一手】：用一致性检查在无真值条件下暴露错误。
- MetaQA（FSE 2025，arXiv 2502.15844）【一手】：用变形关系做零资源幻觉检测。
- Verify-and-Edit（ACL 2023）【检索页】：自洽度低时触发检索。
- PRIS（arXiv 2609.01209，2026-09）【一手】：agent 发现含"键价守恒、静电平衡"的晶体合理性律，无标签检出 87.9% 的人为损坏结构。这是"化学律作为无标签门"的材料侧实例，用于筛选生成的晶体，不用于 agent 记忆。
- NMRAgent（arXiv 2606.29776）【一手】：谱图解析中"峰–原子一致性检查 → 只重做错位子结构"，是化学里的定位修复。

**还剩什么是新的**
1. 用**无需参考数据的关系型精确化学律**作为**跨题记忆**的准入门。关系型律包括元素、电荷、电子衡算，量纲齐次，count=|index| 闭合，生成后自计数，Hess 与催化循环闭合，计量缩放的等变。2607.17417 是查表、无记忆；MWIB 是投影、无记忆；MemGuard 和 GLOVE 不在化学上，也不用精确律。
2. 残差带类型，同时作违例图谱的键和修复的定位依据。
3. 记忆整体相容性带来的回溯证伪。通用层面有 GLOVE、MemGuard 冲突消解、GSI-LR（ICLR 2026 workshop 的时间矛盾图）等先例，新意只在化学闭合关系这一实例。
4. 在 MolecularIQ、ChemCost 上实现 count=|index| 等闭合。已核对 MolecularIQ 原文：它比较了计数与索引的准确率，但**没有**检查"计数是否等于索引集合大小"，也没有把一致性用作置信信号。

**判定：narrowed。**

---

### C2 形式化"何时律证据胜过同模型一致"：精度恒等式及其对健全检查的单调性；轨道证书对同输入一致的"当且仅当迁移比"条件

**最接近的工作**
- **命题 1** 是贝叶斯恒等式：Prec = pρ/(pρ+(1−p)β)。"ρ=1 时加检查精度不降"是平凡推论。β 记号与"盲区"概念已被以下工作系统使用：
  - *Cheap Verifiers, Large Blind Spots*（arXiv 2609.01345，2026-09）【一手】：把 β 定义为"学生的错答中被验证器接受的比例"，并给出两群体守恒律 ε∞ ≲ q0·β0，说明环内指标会对退化失明。
  - Stroebl et al., *The Limits of Inference Scaling Through Resampling*（ICLR 2026，arXiv 2411.17501）【一手】：假阳性率给重采样设了上限。
  - SPLIT（arXiv 2610.23255，2026-10）【一手】：给出 accept/reject 和 top-score 选择下"提交正确答案概率"的**精确公式**，计入任务难度、跨模型共享盲区和重复调用的相关性，从小的有标签 pilot 拟合后规划预算。
- **命题 2** 的定性内容已有先例：
  - SAC3（EMNLP 2023 Findings，arXiv 2311.01740）【一手】：指出"题级幻觉"（同一题上一贯错）无法被自洽检出，需要等价改写题面和跨模型检查。
  - *Complementing Self-Consistency with Cross-Model Disagreement*（arXiv 2604.17112，2026-04）【一手】：在自洽崩溃的区域分析出跨模型分歧在错答上更高。
  - *Decomposing Wrong-Consensus Agreement in LLM Self-Consistency*（arXiv 2608.18795，2026-08）【一手】：定量拆解错误共识里有多少来自逐题偏好。
  - Kim et al., *Correlated Errors in LLMs*（ICML 2025）【检索页】：两模型同时出错时 60% 给出同一错答。
  - *Logical Equivariance in Diffusion Language Models*（ICLR 2027 投稿 0OwVrEh7sU）【一手】：用"精确搬运目标 + 配对评测 + 同输入解码对照"区分"依赖写法的正确"和"重复解码的方差"。这正是命题 2 的"轨道 × 重采样网格"在 Sudoku、代码、数学上的实测设计。
  - *Question Rephrasing for Quantifying Uncertainty in LLMs: Applications in Molecular Chemistry Tasks*（arXiv 2408.03732）【一手】：在化学性质和反应预测上用等价 SMILES 改写题面，把输入不确定性和输出（采样）不确定性分开度量。
  - Coherence Mechanisms（本地已知）；*Self-Improvement as Coherence Optimization*（TMLR 2026，arXiv 2601.13566）【一手】：给无监督自改进何时成功或失败一个理论解释。
  - Tetko et al.（Nat Commun 2020）【检索页】：在 SMILES 增广上，最常见输出的出现频率与反应预测正确率高度相关，可作质量度量。这是化学里"轨道一致率作置信度"的老先例，虽然是投票而非证书。

**还剩什么是新的**
- 把"同输入 k 次一致"与"1 次作答加 k−1 个轨道证书"写成似然比之比 T_真^{k−1}/⟨T_错^{k−1}⟩，并给出当且仅当条件。这个具体写法没有找到完全相同的陈述。
- 它的内容是对 SAC3、跨模型分歧和 Logical Equivariance 定性观察的形式化，数学上很浅。
- 在化学轨道（原子重编号、单位、计量缩放）上实测 T_真 与 T_错，没有人做过。

**判定：narrowed。** 不宜作为"理论贡献"单列。应改写为"可测的诊断量与检验设计"，并引用上述工作。命题 1 应称"恒等式"，不称"定理"。

---

### C3 用跨关系类的捕获–再捕获无标签估计假准入率，经金标验证；给出逐关系功效与假准入表，并与双流一致（63–75%）、LLM judge、只看执行、只看验证分的门正面比较

**最接近的工作**
- *Estimation of false negatives in classification*（ICDM 2004；OpenReview 收录 Y04b6S3WHb）【一手 摘要】：有两个以上独立分类器时，用捕获–再捕获给出假阴性数的极大似然估计；不独立时用对数线性模型；并指出依赖越弱估计越好。**这就是 C3 的机制。**
- Briand et al.（IEEE TSE 2000，*A comprehensive evaluation of capture-recapture models for estimating software defect content*）【检索页】：审查员少于 4 人时没有模型足够准确，且明显低估。这直接预示了 CSG 只有 I、II、III 三类"捕获源"时的精度问题。
- **2026-10 的预注册负结果**：*Can capture-recapture count the benchmark label errors nobody found?*（GitHub ParitKansal/label-error-capture-recapture，Zenodo 10.5281/zenodo.23205993）【一手 仓库页】。
  - 在 MMLU-Redux（专家确认 181 个错标）上，以 LLM judge 加 confident learning 为捕获源，做了两次预注册实验。
  - 实验 1 估计 181.9，几乎完全检出，所以没什么可估。
  - 实验 2 只检出 100/181；真实错误的区间是 102–797；估计量的平均误差（95）比直接计数（46）还大。
  - 作者结论："校准良好但太不精确而无用"。
- 无标签估计验证器误差的现成方法：
  - Platanios et al.（UAI 2014、NeurIPS 2017）【检索页】。
  - Weaver（NeurIPS 2025，arXiv 2506.18203）【一手】：用弱监督估计各验证器的准确率。
  - FUSE: Ensembling Verifiers with Zero Labeled Data（arXiv 2604.18547，2026-04）【一手】：零标签，控制验证器之间的条件依赖，用谱方法集成。
  - JuryProbe（TMLR 2026，arXiv 2608.20607）【一手】：无参考 judge 面板的假阴性相关（0.40、0.37），会让"一致接受"藏住共同盲区。
- 未见失败模式概率的任意时刻有效上界：*Controlling the Probability of Unknown Unknowns*（arXiv 2611.15835，2026-11）【一手】。若要给 FAR 一个可靠上界，这是比 Lincoln–Petersen 更合适的工具。

**还剩什么是新的**
- 捕获源是按化学结构定义、彼此异质的关系类（守恒、轨道、闭合），而不是多个 LLM judge。这在原理上可能更接近条件独立，但需要实测：难错误很可能同时逃过三类关系。
- 逐关系功效和 FAR 表，与双流门、LLM judge、执行门、验证分门在同一批解上正面比较。这是评测贡献，不是方法贡献。

**判定：anticipated**（作为估计方法）。建议：
- 从贡献列表中去掉，移到"门的诊断"一节。
- 同时报告 Chapman 修正、对数线性依赖模型、诱饵上界和 Good–Turing 或任意时刻上界。
- 正文引用上述负结果，并报告区间宽度和金标覆盖率。

---

### C4 只从律违例中学到的违例图谱（哪个底座在哪种化学语境下违反哪条律），驱动验证预算分配；在化学定义的留出族上、等 token、冻结记忆并关闭修复时评测

**最接近的工作**
- **预算化验证分配（通用）**：
  - BMA-GAI, *Test-Time Scaling via Budgeted Multi-Attribute Verification*（arXiv 2609.34322，2026-09）【一手】：每个候选是一只臂，每个验证属性有成本，自适应地选"查哪个候选的哪个属性"，有渐近覆盖保证和信息论下界。
  - AMV-Guard, *When Is a Memory Safe Enough to Act On?*（arXiv 2610.31446，2026-10）【一手】：对动作依赖的记忆前提，校准"它们出错"的信念，按有界信息价值（VOI）选检查。
  - HGA, *Heteroskedastic Signals in Budgeted LLM Verification*（arXiv 2606.15841）【一手】：共享不确定性信号在不同成本层之间不可比，全局在线优化收益不稳定，改用分层阈值。这是对"一个全局 Π"的直接警告。
  - LIMBO（ICTAI'26，arXiv 2609.14138）【一手】：上下文赌博机在线联合选择记忆策略和推理预算。
  - SPLIT（arXiv 2610.23255）【一手】：从小 pilot 拟合后规划采样与验证预算。
- **从失败中提炼的"负经验"记忆（通用）**：
  - EffectMem（Findings EMNLP 2026）【一手】：把可定位的失败转成 negative experience guards。
  - TellOnce（arXiv 2606.13174）【一手】：把纠正转成带可执行检查的作用域规则，冻结状态后在后续任务上评测。
  - ExpeL 等（本地 C 已列）。
- **化学的离线失败定位**：
  - MolecularIQ：按特征 × 复杂度 × 表示定位失败（本地已知）。
  - ChemCoTBench-V2（arXiv 2606.03660）：给出推理轨迹第一次违反验证器的那一步（本地已知）。
  - 两者都是评测工具，不在线、不驱动预算。

**还剩什么是新的**
- 图谱的更新信号**只来自违例**（每次违例都证明至少有一个答案错），按（关系 × 化学语境 × 底座）组织，在线驱动证书预算。上面的通用方法用的是 LLM 打分、不确定性或有标签 pilot。
- 在化学定义的留出族、冻结记忆、关闭修复的条件下测图谱本身的作用。协议部分本地已判定为次要贡献（O4）。

**判定：narrowed。** 必须与"均匀分配""按不确定性分配（HGA 式分层阈值）""BMA-GAI 式自适应属性采样"在等 token 下比较。否则审稿人会认为它是通用预算分配换了特征。

---

### C5 预注册的剂量–响应检验：增益随族级关系功效增大，并预测 RxnOptBench 条件选择上为零效应，以此证明增益来自化学结构而非额外推理

**最接近的工作**
- 2607.17417 的命题 1 给出：净错误下降 = e0·r_d·r_p − 伤害项，即增益 ∝ 基线错误 × 环内检出召回 × 修复率。实测上：
  - "收益只在验证器覆盖范围内、且存在长尾错误时到达最终答案"；
  - 只做对象级 grounding 时，端任务准确率无显著变化（83%→80%）；
  - 加上派生量这一层后升到 90%。
  - 这是同一假设在化学里的单篇实例：增益由检出功效乘以错误基数决定，功效为零处无增益。
- CAFT（ICLR 2027 投稿）：随底座变强，守恒违例触底，增益消失；作者据此给出部署规则"只有基座违例率的 CI 不含 0 才用"。这与本方案的"低功效族零效应"同构，只是变量是底座强度，不是任务族。
- Mind the Gap（ICLR 2025，本地已知）：自改进由生成–验证差距主导。*Predicting Inference-Time Scaling Gains from Labeled Validation-Set Output Statistics*（arXiv 2606.02981）【一手】：用 4 个特征预测 best-of-N 增益，Spearman 0.90。
- 预注册在 agent 记忆研究中已有先例：*Externalise the Memory: A Pre-Registered Study*（arXiv 2610.30478，NeurIPS 2026 CL4FMAgents workshop）【一手】；CAVEAT 也有预注册评测；上面捕获–再捕获的负结果同样是预注册。

**还剩什么是新的**
- 跨多个三大会化学 benchmark 族、以"族级关系功效"为自变量的剂量–响应图，以及以 RxnOptBench 为预注册阴性对照的设计。这是很好的因果论证手段，但"增益 ∝ 检出功效"本身已由 2607.17417 写出。

**判定：narrowed。** 应写成"在跨族层面检验 2607.17417 式 e0·r_d·r_p 模型"，不要声称首次提出。

---

## 2. 本地文件未收录（或只点过名）的新发现

| # | 工作 | 状态·日期 | 链接 | 与本方案的重合 | 本地状态 |
|---|---|---|---|---|---|
| 1 | Grounded verification of chemical and materials reasoning: detection is the bottleneck | arXiv 2607.17417，2026-07-19 / v2 08-20 | https://arxiv.org/abs/2607.17417 | C1 的检索触发和定位修复；C5 的增益 ∝ 检出召回（命题 1）；化学、确定性、无标签、冻结前沿模型 | 未收录 |
| 2 | MWIB: Do Molecular Agents Reason, or Merely Follow Representations? | ML4Molecules 2026（NeurIPS workshop），2026-08-23 | https://neurips.cc/virtual/2026/177533 ；OpenReview FKEOxlpx2u | C1 的 I 类：化学 agent 的同构变换、规范图投影、不变性检查门 | 未收录 |
| 3 | MemGuard: Persisting Verifier Signals for LLM-Agent Memory Governance | arXiv 2608.21867，2026-08-22 | https://arxiv.org/abs/2608.21867 | C1 的"一个信号贯穿准入、检索、冲突、归档"（通用） | 未收录 |
| 4 | GLOVE: Global Verifier for LLM Memory-Environment Realignment | NeurIPS 2026 poster | OpenReview AAW7ljVgUz；https://github.com/NICE-HKU/GLOVE | C1 的无标签记忆校验与更新、退役 | raw 只点名 |
| 5 | CAVEAT: Deterministic Structural Veto … Lowers GUI-Agent Verifier False Positives | ICLR 2027 投稿，2026-09-18 | OpenReview gfgvdsOX6v | C2 的经验主张（确定性检查胜过第二视角，代价是召回） | 未收录 |
| 6 | Conservation-Aware Fine-Tuning (CAFT) | ICLR 2027 投稿，2026-09-17 | OpenReview mxLIkKCAGZ | 守恒违例作程序化信号；强底座违例触底，威胁 K1 | 未收录 |
| 7 | Logical Equivariance in Diffusion Language Models | ICLR 2027 投稿 0OwVrEh7sU；ICML 2026 FoGen workshop | OpenReview 0OwVrEh7sU | C2 命题 2 的"精确搬运目标 + 同输入解码对照" | 未收录 |
| 8 | FUSE: Ensembling Verifiers with Zero Labeled Data | arXiv 2604.18547，2026-04-20 | https://arxiv.org/abs/2604.18547 | C3：零标签估计、集成验证器，控制条件依赖 | 未收录 |
| 9 | Estimation of false negatives in classification（捕获–再捕获） | ICDM 2004 | OpenReview Y04b6S3WHb | C3 的机制本身 | 未收录 |
| 10 | Can capture-recapture count the benchmark label errors nobody found?（两次预注册实验，负结果） | GitHub/Zenodo，2026-10 | https://github.com/ParitKansal/label-error-capture-recapture | C3：LLM 时代的直接检验，区间太宽 | 未收录 |
| 11 | SPLIT: Sample, Mix, or Verify? Allocating Test-Time Compute under Imperfect Verifiers | arXiv 2610.23255，2026-10-16 | https://arxiv.org/abs/2610.23255 | C2 精度公式（含共享盲区和相关调用）；C4 预算规划 | 未收录 |
| 12 | Cheap Verifiers, Large Blind Spots | arXiv 2609.01345，2026-09-01 | https://arxiv.org/abs/2609.01345 | C2 的 β 盲区；环内指标失明；自改进环自毁 | 未收录 |
| 13 | Question Rephrasing for Quantifying Uncertainty in LLMs: Molecular Chemistry Tasks | arXiv 2408.03732，2024-08 | https://arxiv.org/abs/2408.03732 | C2：化学中用等价 SMILES 分离输入与输出不确定性 | 未收录 |
| 14 | AMV-Guard: When Is a Memory Safe Enough to Act On? | arXiv 2610.31446，2026-10-22 | https://arxiv.org/abs/2610.31446 | C4：按 VOI 选检查、校准前提出错的信念 | 未收录 |
| 15 | BMA-GAI: Test-Time Scaling via Budgeted Multi-Attribute Verification | arXiv 2609.34322，2026-09 | https://arxiv.org/abs/2609.34322 | C4：预算下自适应选候选和验证属性 | 未收录 |
| 16 | Heteroskedastic Signals in Budgeted LLM Verification (HGA) | arXiv 2606.15841，2026-06 | https://arxiv.org/abs/2606.15841 | C4：全局分配失效的条件 | 未收录 |
| 17 | LIMBO | ICTAI'26，arXiv 2609.14138 | https://arxiv.org/abs/2609.14138 | C4：在线联合优化记忆策略与预算 | 未收录 |
| 18 | EffectMem | Findings EMNLP 2026 | https://aclanthology.org/2026.findings-emnlp.859/ | C4：由失败提炼负经验守卫 | 未收录 |
| 19 | TellOnce | arXiv 2606.13174 | https://arxiv.org/abs/2606.13174 | C4：可执行检查的规则记忆，冻结后评测 | 未收录 |
| 20 | SAC3 | EMNLP 2023 Findings，arXiv 2311.01740 | https://arxiv.org/abs/2311.01740 | C2：自洽对"一贯错"失效，改写题面补救 | 未收录 |
| 21 | Complementing Self-Consistency with Cross-Model Disagreement | arXiv 2604.17112 | https://arxiv.org/abs/2604.17112 | C2 | 未收录 |
| 22 | Decomposing Wrong-Consensus Agreement in LLM Self-Consistency | arXiv 2608.18795，2026-08 | https://arxiv.org/abs/2608.18795 | C2 | 未收录 |
| 23 | Correlated Errors in Large Language Models（Kim et al.） | ICML 2025【检索页】 | https://proceedings.mlr.press/v267/kim25e.html | C2：错误相关 60% | 未收录 |
| 24 | Platanios et al., Estimating Accuracy from Unlabeled Data: A Probabilistic Logic Approach | NeurIPS 2017【检索页】 | https://arxiv.org/abs/1705.07086 | C1、C3："违反约束 ⇒ 有错"，据此无标签估计准确率 | 未收录 |
| 25 | Fluri, Paleka, Tramèr, Evaluating Superhuman Models with Consistency Checks；Paleka et al., Consistency Checks for LM Forecasters（ICLR 2025）【检索页】 | 2023；2025 | https://arxiv.org/abs/2306.09983 ；https://arxiv.org/abs/2412.18544 | C1、C2：无真值的一致性检查 | 未收录（P3_review_ml 已点名） |
| 26 | Tetko et al., augmented SMILES transformer | Nat Commun 2020【检索页】 | https://pmc.ncbi.nlm.nih.gov/articles/PMC7643129 | C2：SMILES 增广下的输出频率作置信度 | 未收录（P3_review_ml 已点名） |
| 27 | RTRL / RetroRLFF | COLM 2026 / arXiv 2610.15141 | https://arxiv.org/abs/2510.01527 ；https://arxiv.org/abs/2610.15141 | C1 的 III 类：正向∘逆向闭合作无标签信号（训练期） | RTRL 只点名 |
| 28 | MetaQA（metamorphic relations） | FSE 2025 | https://arxiv.org/abs/2502.15844 | C1：变形关系、零资源 | 未收录 |
| 29 | Self-Improvement as Coherence Optimization | TMLR 2026，arXiv 2601.13566 | https://arxiv.org/abs/2601.13566 | C2：无反馈自改进何时成功的理论 | 未收录 |
| 30 | JuryProbe | TMLR 2026，arXiv 2608.20607 | https://arxiv.org/abs/2608.20607 | C3：judge 面板的相关假阴性 | 未收录 |
| 31 | PRIS: Autonomous discovery of new structure-plausibility laws | arXiv 2609.01209，2026-09 | https://arxiv.org/abs/2609.01209 | C1：化学律（键价守恒、静电平衡）作无标签门（材料生成侧） | 未收录 |
| 32 | NMRAgent | arXiv 2606.29776，2026-06 | https://arxiv.org/abs/2606.29776 | C1：谱图中峰–原子一致性检查后定位修复 | 未收录 |
| 33 | Predicting Inference-Time Scaling Gains from Labeled Validation-Set Output Statistics | arXiv 2606.02981 | https://arxiv.org/abs/2606.02981 | C5：用可测统计量预测增益 | 未收录 |
| 34 | Externalise the Memory: A Pre-Registered Study | arXiv 2610.30478 | https://arxiv.org/abs/2610.30478 | C5：agent 记忆中的预注册先例 | 未收录 |
| 35 | Controlling the Probability of Unknown Unknowns | arXiv 2611.15835，2026-11 | https://arxiv.org/abs/2611.15835 | C3：未见失败的任意时刻有效上界 | 未收录 |
| 36 | The Limits of Inference Scaling Through Resampling（Stroebl et al.） | ICLR 2026，arXiv 2411.17501 | https://arxiv.org/abs/2411.17501 | C2：假阳性上限 | 未收录 |
| 37 | VerityMath（unit consistency 自验证） | AI4Math@ICML 2024，arXiv 2311.07172 | https://arxiv.org/abs/2311.07172 | C1 的 II 类：量纲一致作验证（数学题） | 未收录 |
| 38 | GSI-LR: Governed Self-Improvement for Logical Reasoning | ICLR 2026 Workshop LLM Reasoning，OpenReview akaD2tFpHO | — | C1 的"记忆整体相容、后来者证伪旧条目"（命题逻辑，Z3） | 未收录 |

范围外，只作机制旁证一行：BioDimBench（ICML 2026 AI4Math workshop，生物医学量纲校验）；MetaMorphQ（arXiv 2606.28742，物理不变量作为 VQE 的无 oracle 测试）。

---

## 3. 如何重新定位，必须引用和对比什么

**1. 改写一句话论点。** 从"化学律作无标签证据"收窄为：

> 无需参考数据、只依赖关系结构的精确化学律（守恒、闭合、计量等变）能否作为冻结 API agent **跨题记忆**的准入与退役信号，并且在等 token 下胜过 (a) 同模型一致、(b) 数据库 grounding、(c) LLM 打分的生命周期治理。

要明确写出与 2607.17417 的分工：它做的是"对象断言查表、无记忆"，本文做的是"关系型律、有记忆"。

**2. 必须新增的对照臂**（rebuttal 不能补，必须写进投稿版）：
- **2607.17417 式对象级 grounding 门**：只在 benchmark 协议允许查表的子集上，例如 ChemCost 的离线快照、SciBench 常数表。若协议禁用工具（MolecularIQ），正文写明为何不适用。
- **MemGuard 式生命周期，但信号换成 LLM 多准则打分**：生命周期固定、只换信号。这是"化学在起作用"最干净的消融，比 §4 的"领域无关关系"总消融更有说服力。
- **MWIB 式"规范图投影 + 不变性门"**：方案里已有"只做规范化、不做门"一臂，要明确引用 MWIB。
- **SAC3 式"改写题面 + 自洽"**：在化学里就是 SMILES 改写加采样，参照 2408.03732 的做法，作为 I 类证书的直接对手。
- **C4 的预算分配**：至少与均匀分配、按不确定性分配（HGA 分层阈值）、BMA-GAI 式自适应属性采样比较。

**3. 理论节降级。**
- 命题 1 写成恒等式，β 记号引用 *Cheap Verifiers* 和 SPLIT。
- 命题 2 写成"可测的迁移比诊断"，引用 SAC3、Kim et al. 2025、2604.17112、2608.18795、Logical Equivariance、2408.03732 和 Tetko 2020。
- 命题 4 已注明是 Coherence Mechanisms 的实例，保持即可。
- 不要在摘要里把"当且仅当条件"当作主要贡献，否则 AC 会判为浅显。

**4. C3 移出贡献列表。**
- 正文引用 ICDM 2004、Briand 2000、Platanios、Weaver、FUSE、JuryProbe，以及 2026-10 的捕获–再捕获负结果。
- 报告 Chapman 修正、对数线性依赖模型、诱饵上界和 Good–Turing 或任意时刻上界。
- 与金标对比时报告覆盖率和区间宽度。
- 若区间同样很宽，就照实写成"无标签 FAR 估计在 3 类关系下不可用"，作为一条诚实的负结论。

**5. C5 写成对已有模型的跨族检验。**
- 以 2607.17417 的 e0·r_d·r_p 为零假设模型，预注册"族级功效 × 基线错误"对增益的预测。
- RxnOptBench 作阴性对照保留。
- 同时加一条"底座强度"轴（CAFT 显示强底座违例触底），否则审稿人会问"前沿底座上剂量是不是为零"。

**6. 把 W1 的 K0/K1 检查前移。**
- CAFT 的结果（8B 0/320、32B 0.31%）和 2607.17417 的结果（前沿闭源模型分子式错误近天花板）都说明，前沿底座上 II 类首过违例率可能低于 3%。
- W1 先在 Claude Sonnet 5.5 和 Gemini-3.1-Pro 上，对 MolecularIQ、ChemCost 各测 200 题的 II 类、III 类违例率；若低于 3%，立即把 headline 底座换成中档或开源底座，并采用"便宜底座加律门逼近贵底座"的叙事。

**7. 标题。** 未检到 "Conservation Syndromes"、"Certify, Don't Vote" 或 "What Chemistry Forbids" 的同名论文（仅 Web 检索，非穷尽）。建议副标题避免 "label-free verification" 这类已被占的词，突出 "relational chemical laws" 和 "memory admission"。

**8. 相关工作第 1 段必须同时出现：**
- 同名 ChemHarness（双流）；
- 2607.17417（化学 grounding 验证）；
- MWIB（化学不变性门）；
- MemGuard 和 GLOVE（验证信号贯穿记忆生命周期）；
- CAVEAT（确定性否决胜过第二视角）；
- Platanios 和 Fluri（违约即错）。

---

## 4. 未能检索或未能完成的部分

- **OpenReview 的 notes 和 forum 端点需要人机验证（403 ChallengeRequired），按规定没有绕过。** 因此只读到 ICLR 2027 投稿（CAVEAT、CAFT、Logical Equivariance、同名 ChemHarness 等）通过 search 端点返回的摘要，没读到全文 PDF、审稿意见或评分。
- **OpenReview search 端点和 Semantic Scholar API 多次返回 429。** Semantic Scholar 的 3 次查询全部失败，没有用 Semantic Scholar 补检。
- **Google Scholar 没有直接访问**，只通过 WebSearch 间接覆盖。
- **arXiv API 只检索元数据**（标题和摘要），复杂短语查询结果不稳定，可能漏掉只在正文里提到守恒或等变检查的论文。
- **NeurIPS 2026 各 workshop 的录用列表没有逐篇枚举**（ML4Molecules、AI4Mat、AI4Science、Verify-Agents），只经 OpenReview 关键词命中。可能还有化学律门控的 workshop 论文未被发现。
- **期刊全文未读**：JCIM、Digital Discovery、Nat Commun。Tetko 2020、Platanios 2014/2017、Briand 2000、Kim et al. 2025、Paleka et al. 2025、Verify-and-Edit 只在检索页确认了题目、出处和要点。
- **2607.17417 的 HTML 只读了前 10 万字符**，约占 90%；附录中是否有记忆或跨题实验，没有全部核实。
- **ACL ARR 2026 October 的在审稿件、GitHub 代码搜索、中文期刊和会议都没有覆盖。**
