# P2｜多保真化学验证阶梯：审计认证的信任前沿（v1）

设计者 2/6，2026-11-25。事实均出自 03_synthesis 下的文件；标"预测"的数字是待检验的假设，不是结果。本文没有做新检索，§12 的新颖性判断要靠后续查新确认。

## 0. 标题、一句话论点、Contribution Type

- 暂定标题：**Climb Only When It Pays: Audit-Certified Verifier Ladders for Self-Improving Chemistry Agents**。标题不含 ChemHarness 和 harness。
- 唯一的中心机制：**审计认证的信任前沿（Audit-Certified Trust Frontier，ACTF）**。对每个化学类 z 和每一级验证 r，维护一个已认证的准入阈值 λ_r(z)：风险分不超过它的候选，被更高级推翻的概率已被认证不超过 α。这张表就是信任前沿 F。认证用的标签不是真值：把通过低级的候选随机抽出，送到更高保真级复核，看它是否被推翻。F 同时决定三件事：什么可以写入记忆，失败该记到哪一步，什么时候值得为更高一级付费。
- 一句话论点：化学的验证证据异质、按保真度有序、成本已知、误差按化学类成结构，所以准入门不必像通用自改进方法那样假设一个同质验证分数；用高一级抽查低一级，就能在没有真值的任务流上给出逐级、逐化学类的 FAR 上界，并把"验证成本随经验下降"变成可测量的自改进量。
- Contribution Type：Application-driven。主结果为负时改 Negative Results（§13）。

## 1. 化学问题与证据

问题：自改进化学 agent 写进记忆的东西有多少是错的，现有的门压不低也说不清；化学本身却提供了更好的证据来源。

1. **现有的门精度低，而且是自指的。** 同名 ICLR 2027 投稿的双流一致门精度 63.0–75.4%（单流 46.2–55.7%）；verified 减 unfiltered 只有 +3.1±2.0 和 +2.2±1.3；跨题工具库在 4 个 backbone 中的 3 个上掉分；每题 3,842–9,491 token，直答 438–649（均 UR，E §1.1）。ReasoningBank 的 LLM 判定一致率 72.7%（T3）。ChemAgent 三类记忆合计 +2.2（T3）。
2. **文字批评不能代替程序化的门。** ReTRACE v2 的文本批评让 Audit@1 从 11/40 降到 8/40；后训练之后骨架编造仍是 12 对 14，作者自己呼吁加原子映射和计量守恒检查（P）。
3. **低级证据精确且几乎免费。** oMeBench v4 的错误里 35.4% 是无效或不一致的 SMILES，7.3% 是价态或电荷错误（P/UR）；QCBench 的典型错误是指数和符号（J）。这些用 RDKit 或量纲检查就能判定。
4. **中级证据有系统偏差，偏差按化学类分布。** OC20-Dense 上纯 MLIP 成功率 UMA-M-1.1 72.25%、UMA-S-1.2 66.19%，加 DFT 单点后 87.36%（J）；UMA 的 `oc20` 任务不做自旋极化，Fe/Co/Ni 上有保真度缺口（P）；NMO 审稿人指出 xTB 在高分端高估（T3）；AdsMind 对 PBE 的 MAE 为 1.55 eV（P）。
5. **不加校准地多用一级反而有害。** MADE 的 orchestrator 带 MLIP 工具时 AF 5.4 / EF 6.0，去掉后 6.6 / 6.8（T3；原因原文未核）；IRSpectra-Bench 加正向谱验证后正确数从 227 降到 204（UR）；FREA 的正向模型在不可行的替代断键上低于随机（UR）；ChemCoTBench-V2 的 RDKit 验证器与专家一致率也只有 87.4%（P）。
6. **空缺。** TRUST、SGM、EvoLyapunov 都假设同质的验证分数；AdsorbML 和 MatHarness 的阶梯是固定或手工的；"何时升级保真度"从未在 agent 回路里被学习，ORB-v3 的逐原子置信头没有 agent 用过（E §3.2 的 O1、O9）。上海 AI Lab 的系统没有一个用原子守恒或 xTB 检查门控记忆写入（D §3.2）。

## 2. 问题的形式化

- **任务流** x_1…x_T 取自化学任务族。化学类 z=φ(x) 是类树 𝒵 的叶：反应按细类→9 个粗类；催化按吸附物族 × 表面元素族；材料按化学类 × 元素区块。
- **agent**：冻结的 LLM。它输出答案和一份**类型化主张账本** C=(c_1…c_k)。每条主张有类型（Mol、Rxn、Step、Qty[unit]、Struct、Energy[struct, 级]）、取值、依赖边，以及 uses 字段（引用了哪些记忆条目）。
- **阶梯** R_0…R_K 按成本递增。R_r 对它能检验的主张返回残差 ρ_r 和判定 v_r∈{过, 不过}；成本 κ_r 事前可估。
- **可见与不可见**：agent 看到题面、检索到的记忆、各级残差；看不到条目对错 Y∈{0,1}（1 表示错）。唯一带真值的是校准集 S_cal，它与所有测试族不相交。
- **可写、可复用的状态**：记忆 M（已验证的完整解账本加证书）、审计表 A[r,z]、前沿 F（即 λ_r(z) 这张表）。
- **决策**：对每个候选条目选择拒绝、在 r 级准入，或升到 r+1 级。约束是假准入率 FAR_r(z)=P(Y=1 | 在 r 级准入, z) 不超过 α+ε_K(z)，其中 ε_K 是整条阶梯自身的残余错误率；目标是最小化累计验证成本，最大化留出化学族上的效用。
- **计分**：基准自带的结果指标，与门使用的验证器相互独立；门的 FAR、FRR、准入率；成本（token、美元、各级调用数、GPU 秒），学习期和测试期分开。

## 3. 方法

### 3.1 阶梯的化学实例

| 级 | 检查内容 | 适用族 | 单次成本 | 性质 |
|---|---|---|---|---|
| R0 | RDKit 解析、价态、规范身份；量纲闭合；结构合法性（最小原子间距，吸附物未解离、未脱附） | 全部 | <1 ms | 精确，单侧：不过即错 |
| R1 | 原子、电荷、电子守恒；原子来源追踪（产物的每个重原子能映射回反应物，剩余片段须是合理的离去物）；化学计量、Hess 闭合、符号与物理取值范围 | 反应、机理、定量 | <0.1 s | 精确，单侧 |
| R2 | 净室先例支持：RXNMapper 映射置信度，加 RDChiral 模板在"排除目标"的 USPTO 索引中的支持数；材料用电荷中性和原型合法性 | 反应、材料 | 0.1–1 s | 统计性，受语料覆盖限制 |
| R3 | GFN2-xTB 的反应能和中间体能量；MLIP 弛豫能、多模型分歧、ORB-v3 置信头 | 反应、机理、催化、材料 | 1 s–5 min | 有偏，偏差随化学类变化 |
| R4 | DFT：分子用 PySCF；催化用 OC20-Dense 预计算的 DFT 能量，按查表次数计费；MADE 以官方 oracle 为顶级，DFT 只作抽检 | 催化、材料、少量反应 | 分钟到小时 | 族内最高级 |

双流一致、LLM judge、SMILES 轨道一致这类 LLM 检查不进主阶梯，只作基线门，另做一个"作为软级插入"的消融。许可表随论文给出：ChemCensor、LocalMapper、ReactBench、MACE 的 ASL 权重、ORCA 不进门控层；UMA 权重拿不到就用 ORB-v3（Apache-2.0）和 MACE-MP-0（MIT）。

### 3.2 中心机制 ACTF

- **风险分**：s_r=g_r(ρ_0…ρ_r, z)∈[0,1]。g_r 用保序回归在 S_cal 和预热段上拟合，之后冻结。输入是各级残差、映射置信度、MLIP 前两名构型的能量差、多模型分歧和置信头。
- **审计**：每个候选以概率 π_t(z) 被指定为审计样本，一路送到顶级，记录它在每一级的风险分以及是否被更高级推翻。桶 (r,z) 尚未认证时 π 取 0.5，认证后降到 π_min=0.10。只有随机指定的审计样本进入审计表 A，按价值判断而升级的候选不算，这样才不破坏随机性。
- **认证**：对每个桶 (r,z)，在 5 档阈值上从最保守的一档起做固定顺序检验。U_r(z;λ) 是"风险分不超过 λ 的候选被更高级推翻"这一比例的随时有效置信上界（betting 置信序列，δ 在各桶间分摊）。λ_r(z) 取满足 U ≤ α 的最宽一档；一档都不满足，这一级对这个类就不可信。对真值的 FAR 上界是 α+ε̄_K(z)：ε̄_K(z) 是"通过全梯仍然错"的比例上界，由 S_cal 估计；顶级本身就是基准真值时为 0（如 MADE 的 oracle）。
- **付费决策**：风险分不超过 λ_r(z) 就在 r 级准入，不再付费。否则，仅当 (1−ĥ)·ĝ(z) 大于剩余各级成本才升级，不然弃写。ĥ 是被更高级推翻的后验概率，先验沿类树做部分合并；ĝ(z) 是该类条目的复用价值，由信用统计估计。
- **harness 的改动只有一种**：修改"化学类 → 级、模型、阈值"这张表，例如"氧化物改用 oc22 任务""3d 磁性金属一律升到 DFT"。任何改动都要通过同一套审计认证才生效。
- 默认 α=0.10、δ=0.10，每个任务族 3–4 个预先声明的桶，预注册后不改。没有推翻时，认证一个桶约需 50 个审计样本。

### 3.3 支撑组件（各有一项消融）

- **S1 类型化主张账本**：让每一级知道该检查什么，并提供步级定位。
- **S2 残差定位的信用与撤销**：某级不过时，取依赖图上最早失败的主张 j*，只给 uses(j*) 记责，权重取该级已认证的可靠度；通过时给全部被引用条目记功。条目的害处率上界超过 η 就退役。阈值收紧或条目被审计推翻时撤销该条目，并级联到引用它的条目。
- **S3 类树部分合并**：只用于分配审计和给 ĥ 提供先验，不用于认证。认证只认叶桶或预先声明的合并桶自己的审计数据。
- **检索**：固定的结构键，取 top-3，条目带一行证书（到达的级、认证上界、审计数）。反应用粗类加反应物官能团多重集和 DRFP；分子用 InChIKey 和骨架；催化用吸附物族、表面元素集、晶面；材料用元素集和化学类。结构键不是本文的贡献。
- 记忆存完整的已验证解，不抽象成工具（同名投稿抽象成工具后只有 −1.2~+0.6）。

### 3.4 算法

```
Input: stream x_1..x_T; rungs R_0..R_K with costs kappa; class map phi; risk alpha; conf delta;
       threshold grid G (5 levels); gold calibration set S_cal (disjoint from all test families)
State: memory M; audit table A[r,z] = list of (score, overturned); frontier lambda[r,z] = -inf;
       credit Beta(a_m, b_m) for every m in M
Init : eps_K[z] <- UCB of P(wrong | passes all rungs) on S_cal; fit risk scorers g_r, then freeze

for t = 1..T:
    z <- phi(x_t);  E <- Retrieve(M, key(x_t), k=3)
    (answer, C) <- LLM(x_t, E)                 # C: typed claim ledger; each claim lists uses ⊆ E
    audit <- Bernoulli(pi_t(z))                # 0.5 while (.,z) is uncertified, else pi_min
    r <- 0;  admit <- None;  trace <- []
    while r <= K:
        rho_r <- R_r(C)
        if HardFail(rho_r):                    # violated invariant or overturned by this rung
            j* <- earliest failing claim in the dependency DAG
            Blame(uses(j*), weight = reliability(r, z));  admit <- False;  break
        s_r <- g_r(rho_0..rho_r, z);  trace.append((r, s_r))
        if admit is None and s_r <= lambda[r,z]: admit <- r          # certified at rung r
        if not audit:
            if admit is not None: break                              # stop paying
            if (1 - h(z,r,rho)) * value(z) < cost(r+1..K): admit <- False;  break   # abstain
        r <- r + 1
    if admit is None: admit <- K               # passed the whole ladder
    if audit: for (r', s) in trace: A[r',z].append((s, overturned_above(r')))
    if admit is not False: M.add(key(x_t), C, certificate(admit, trace));  Credit(uses(C))
    for r' in 0..K-1:                          # the only harness edit, itself certified
        new <- widest level in G with ConfSeqUpper(A[r',z] | s <= level, delta') <= alpha
        if new < lambda[r',z]: Revoke(entries of z admitted at r' with s > new, cascade = True)
        lambda[r',z] <- new
    Retire(m in M with UCB_harm(a_m, b_m) > eta)
```

### 3.5 学什么、从哪学、存哪里、怎么用

| 对象 | 学习信号 | 存储 | 检索 | 准入 | 更新与删除 |
|---|---|---|---|---|---|
| 前沿 F（(类, 级) → 认证阈值）和审计表 A | 高一级是否推翻低一级（不需要真值）；S_cal 只用来估 ε̄_K 和拟合风险分 | 按类树组织的表 | 按 φ(x) 查表 | 置信序列认证 | 每次审计后更新；上界回升就收紧阈值 |
| 已验证经验 M | 在已认证的级上通过，或通过全梯 | 键值库 | 结构键 top-3 | 风险分 ≤ λ_r(z) | 信用计数、退役、撤销级联 |
| Δ 校正（催化、材料）：E_高 ≈ a_z·E_低 + b_z | 审计得到的成对能量 | 每类一行 | 按 z | 残差通过审计 | 残差漂移即失效 |

### 3.6 两类任务族上的实例化

- **条目级（反应、机理、定量、分子）**：学习流上每题走一遍 §3.4。测试时冻结 M 和 F，不调用任何验证器。另报一个"测试时可用已认证的级检查并修复"的设置，对照是用同样验证器但没有记忆的管线。
- **campaign 级（MADE、OC20-Dense）**：候选是结构或构型，主张是"稳定"或"全局最低"。agent 先生成远多于预算的候选，由 R0–R3 逐级筛，前沿决定哪些候选值得花一次顶级查询（MADE 的 oracle 查询，OC20-Dense 的 DFT 查表）。每次顶级查询都给出一对"低级读数、顶级读数"，等于顺带审计了低级的准入；另留约 10% 的预算随机查询被低级拒绝的候选，用来估计假拒绝。跨 campaign 保留三样东西：前沿表、Δ 校正、经顶级确认的结构或结合模式条目。

### 3.7 每题成本

LLM 约为直答的 1.2–1.3 倍（多出账本输出），记忆上下文不超过 3k token，不需要第二条 LLM 流。R0–R2 合计不到 1 s CPU。R3 和 R4 只在未认证的桶和审计样本上运行；认证之后，付到顶级的比例从约一半降到约 10%。预算同时计 token 和各级 oracle 调用，缓存命中不算新调用。

## 4. 为什么离开化学就不成立

| 组件 | 用到的化学结构 | 通用域里缺什么 | 证明化学在起作用的消融 |
|---|---|---|---|
| R0–R1 精确级 | 守恒律和价态是对所有任务都成立的必要条件（B §P2、P3） | 代码的单元测试是逐题编写的，没有跨任务通用的精确不变量 | 把 R0–R1 换成 LLM judge：预测 FAR 上升、token 成本上升 |
| 用高级审计低级 | 各级近似同一个物理量，保真度有序，所以高一级可以充当低一级的代理标签（B §P6） | 通用验证器之间没有保真度序，没有东西可以拿来审计 | 用同级的第二个 LLM judge 作审计标签：预测认证失效，实测 FAR 超过认证上界 |
| 按化学类建前沿 | 误差随元素、自旋、氧化物、反应类系统变化（B §P6、P4） | 没有已知的误差分类轴 | 打乱类标签，或用文本嵌入聚类替代类树：预测认证变慢、省下的调用变少、留出族违例变多 |
| 残差定位信用 | 中间状态可逐步检查（B §P3） | 只有终局分数 | 换成结果级信用：预测退役精度下降 |

可推广的原则只有一句：凡是存在有序保真度模拟器的领域，都可以用高保真抽查来认证低保真准入。本文只在化学上实例化和检验。

## 5. 理论或分析钩子

**命题 1（审计认证的 FAR 上界）。** 假设：(A1) 审计样本是独立随机指定的；(A2) 同一个桶 (r,z) 内的候选可交换；(A3) 在"通过全梯仍错"这一事件上，S_cal 与该桶可交换；(A4) 风险分函数在认证期间不变。记 p_r(z;λ) 为通过 r 级且风险分不超过 λ 的候选被更高级推翻的概率，ε_K(z) 为通过全梯仍错的概率。则在该准入区域内 FAR ≤ p_r + ε_K(1−p_r)；各级都是单侧（不过即错）时取等号。令 U、ε̄ 为随时有效的置信上界，阈值按固定顺序检验，δ 在各桶上取并。则以不低于 1−δ 的概率，对所有时刻、所有已认证的桶同时成立：推翻率不超过 α，对真值的 FAR 不超过 α+ε̄_K(z)。证明只用全概率分解、置信序列、固定顺序检验和 union bound。

**推论（认证样本量和改进上限）。** 没有推翻时，认证一个桶约需 n* ≈ ln(1/δ′)/α 个审计样本；推翻率接近 α 的桶认证不下来。对真值的 FAR 降不到 ε_K(z) 以下：可达的准入质量由付得起的最强一级封顶，这是 Mind the Gap（ICLR 2025，T3）的生成–验证差距在化学阶梯上的实例。可检验的预测有三条：
- 已认证的桶里，事后用真值算出的 FAR 不超过 α+ε̄_K 的比例不低于 1−δ；
- 各桶的认证时刻与 n* 成正比；
- 每条准入的验证成本从 Σκ 阶梯式降到 κ_r + π_min·Σκ。

**命题 2（剂量–反应）。** 错误条目被复现的概率等于"被检索 × 被采纳 × FAR"（More Memory, Worse Agents 的一步恒等式，UR）。预测下游准确率随注入的 FAR 近似线性下降。斜率为 0 说明门的精度对该任务族无关紧要。

在留出化学族上 (A2)(A3) 不成立，上界没有保证。"违例率随化学距离的变化"作为实测结果报告，不写成定理。与 TRUST、SGM 的差别在于：证据异质、成本已知、标签来自更高保真级。

## 6. 评测设计

**为什么不以 RxnOptBench 为 headline（本文判断）。** 它的选择题候选都取自同一张筛选表里实测过的条件，没有确定性验证器能分辨哪一行产率最高，阶梯深度是 0。ChemCost 的发布版提示不给计价规则，无标签的阶梯学不到这些约定。本方案只在阶梯有东西可查的任务族上作主张，并把 RxnOptBench 作为预先声明的零效应边界。

| 角色 | 基准 | 版本与用法（按 V_bench） | 阶梯深度 |
|---|---|---|---|
| Headline | **MADE**（ICML 2026，T3） | arXiv v2，代码 MIT；oracle 为 orb-v3-conservative-inf-omat，FIRE ≤500 步，凸包阈值 0.1 eV/atom，B=50，H₀ 取自 MP-20，用仓库自带的 2025-02-01 MP 能量快照。一个化学体系是一个 campaign。学习流用三元和四元金属间化合物；近留出用五元；远留出用硫族、卤化物、氧化物（体系列表只在论文表 3，需自行重建并公开）。报告 AF、EF、AUDC 及标准误和元素重叠度；对新稳定相做 DFT 抽查；固定随机基线的实现和种子；在我们的 backbone 上重跑原 orchestrator 带和不带 MLIP 工具两种配置（论文参照：GPT 5.1 为 5.4/6.0 和 6.6/6.8，Chemeleon+MLIP 排序为 6.4/5.3）。LLM 可能背出 MP-20 之外的已知相，需报告"发现"在 MP 全库中的命中比例。W1 必须查清工具 MLIP 是否允许与 oracle 是同一个模型；若允许，声明禁用，改用 MACE-MP-0 作 R3 | R0→R2→R3→oracle，DFT 抽检 |
| Headline（有条件） | **MolecularIQ**（ICLR 2026，T3） | v0.0 的 5,111 题，全程无化学信息学工具。学习流由 MolecularIQD 从 trainPool 生成，按 original_smiles 分组，流里不放 ring_enum；留出 synthesis/fragmentation 类和 Bertz 1000+ 档；主配置 3 个 rollout 取 avg_accuracy，消融用分层 1,500 题。验证器只在学习流上、答题之后运行。先用 3 个前沿 backbone 试测约 500 题，无工具准确率不超过约 70% 才升为 headline，否则降为 secondary。数据卡没有许可字段，只用于评测。公开数字只有开源权重模型（最高 47.5±0.6） | 只有精确级（极限情形） |
| Secondary | **ChemCoTBench V1 反应子任务**（NeurIPS 2025 D&B，T3） | 只取约 665 条反应题（Fwd 200、Retro 100、Cond 90、Mech 275）；HF gated，许可三处不一致，只评测、不再分发；用官方版，不用被 InternAgent 改过 26 条的版本；Top-1 加 FTS；无工具和有工具分开报；逐条反应类标签未证实，由我们自己标注。冻结记忆后测试。2025 年模型的参照是 Fwd-major 0.73、Retro 0.20、NEPP 0.58、MechSel 0.62，需在 2026 年的 backbone 上重跑 | R0–R3 |
| Secondary | **ChemCoTBench-V2 化学子集**（P） | arXiv v2；去掉 BioTarget 510 条，QED 单列。用 forward、byproduct、nepp、retro 共 800 条作无标签学习流，按 9 个粗类排序，留出 Aromatic Heterocycle Formation 和 Oxidation。报告 L1 和 Type-I，Type-II 只作诊断；门与 Type-I 的检查有重合，所以主指标只用 L1。跨子任务以及对 V1 用反应和产物 InChIKey 加反应指纹 Tanimoto ≥0.9 去重；屏蔽 HF、GitHub 和 USPTO 原记录；不把公开的参考轨迹当记忆。每类每子任务只有约 22 条，要合并子任务并用 bootstrap | R0–R3 |
| Secondary（催化族） | **OC20-Dense 池模式**（npj Comput. Mater. 2023，J；CC-BY-4.0） | 约 1,000 个体系、85,658 个构型。顺序 ID → OOD-ads → OOD-cat → OOD-both，后两者留出。成功指返回构型的 DFT 能量落在 DFT 最低能 0.1 eV 以内；预算按 DFT 查表次数计，MLIP 弛豫次数单列。禁止访问 targets 文件。72.25% 和 87.36% 出自原 AdsorbML 协议，与池模式不可比，全部基线在池模式下重跑。MLIP 训练集是否覆盖这些构型未核实，所以主结果用 ORB-v3 和 MACE-MP-0，UMA 单列。协议自建，不作 headline | R0→R3→R4，真值是 DFT |
| Secondary | **SciBench-chem**（ICML 2024，T3） | 固定 229 题并附 223 题版；统一用"5% 加单位中 10 的幂换算"；bootstrap 置信区间；留出一本教材；记忆只从 43 道 *_sol 题和去重后的约 187 道 QCBench 题写入（仿照同名投稿的冻结记忆协议，但先去掉它没有去掉的重叠题）；平行习题放在同一折。只用于和 ChemAgent、同名投稿正面比较门的精度与准确率 | R0–R1 |
| Sanity | **RxnOptBench**（NeurIPS 2026 E&D，T3） | v0.2.6-target-policy，开思考，自己重跑基线；按表每表一题（约 1.1k 题），隐藏题目 id 和 DOI，禁止联网，去掉 BIOCATALYSIS 表，不碰 reviewed_data，强制全量分母，报告相对随机的增益。预测我们的门在这里不写入任何东西 | 0 |

MADE 不能单独撑起主表，必须和按题评分的化学基准配对。MolecularIQ 试测不过线时，这个配对由 ChemCoTBench V1 反应子任务承担，并在正文写明 V_bench 对它的判定是 secondary：题少，有工具时多数子任务已饱和。

- **流与切分**：进化流 E、近留出 H_near、远留出 H_far；在已见 0、25%、50%、100% 处冻结检查点。两种协议：一是只写不读的离线流加冻结测试，所有门共用同一批候选，最省钱，也没有顺序效应；二是在线交错流，只跑主方法和 3 个关键基线，3 种顺序（随机、按类分块、易到难）。
- **指标**：
  - 门：FAR、FRR、准入率，认证上界对实测值，精度–准入率–成本曲线；
  - 学习：前沿深度和每条准入的验证成本随 t 的变化；改进器增益（固定 FAR 下每美元的准入数，t=0 对 t=T）；
  - 下游：配对增益 A(H|M_T)−A(H|M_∅)、FWT、BWT、逐族负迁移率、迁移对化学距离、留出集终值减初值；
  - campaign：MADE 的 AF、EF；OC20-Dense 的 success@budget 和等成功率下省下的 DFT 调用；
  - 化学一致性与防作弊：输出的守恒与价态违例率，告警率漂移，低高级秩相关。
- **Backbone**：一个 2026 年前沿闭源模型；DeepSeek-V4.1-Flash（同名投稿用过，便于对比）；一个开源权重模型（Qwen3.8-27B 或 GPT-OSS-120B，自部署，承担全部消融）。版本和日期在 W1 预注册时锁定。
- **统计**：每个配置 3 个 seed；在线臂 3 种顺序；同题配对 bootstrap 和 McNemar，95% CI；MADE 按体系做分层 bootstrap；报告每个基准的 n。
- **泄漏控制**：全程断网；R2 的先例索引删去与任何流题或测试题同反应、同产物、同专利的记录；流与测试按分子或反应去重；门用的验证器不参与主评分。S_cal 的来源：反应族用与测试不相交的公开 USPTO 反应，催化族用 OC20-Dense ID 的一个固定子集（约 60 个体系，之后不再用于评测），定量题用 SciBench 的 43 道 *_sol 题；MolecularIQ 和 MADE 的顶级就是真值，不需要校准集。

## 7. 基线与对照

必备（同一 backbone、同一代码库）：
- 直答和 CoT；token 匹配的 self-consistency、best-of-N、顺序精炼；
- **同一管线、同样的验证器，但没有记忆**；随机记忆和打乱记忆；
- **最小 RAG 记忆（BM25+cosine，不过滤）**；全历史长上下文 ICL 和缓存答案下限；
- ReasoningBank、ACE、Dynamic Cheatsheet、ExpRAG；
- ChemAgent（公开代码）；同名投稿的双流门（按其描述重实现）；ChemToolAgent 式工具 agent；同 backbone 的原生编码 agent 加化学 skills；
- 不用 LLM 的检索下限；真值准入的记忆（上界）。

预算分两档对齐：低档约 1.3 倍直答，高档等于双流门的开销。

本方案特有：
- LLM judge 门；TRUST 式同质 e-value 门（以重跑一致率作验证分数）；SkillOpt 式留出验证门；
- 只用单级的门（只 R0、只顶级）；固定级联（AdsorbML 式固定 k，不学前沿）；全局不确定性阈值升级（MLIP 分歧超阈值就升，不分化学类）；
- MADE 上的语言反思记忆（ICML 2026 AI4Science workshop，数字未核实，需重实现）和原 orchestrator；
- OC20-Dense 上的 random、启发式枚举、MLIP 排序。

## 8. 消融与因果干预

- **换门**：ACTF 换成 judge、双流、TRUST 式、SkillOpt 式、无门、真值门。
- **阶梯深度**：只 R0；R0–R1；R0–R2；全梯；总是付到顶；固定级联。
- **化学类结构**：打乱类标签；文本嵌入聚类；单一全局桶。
- **审计来源**：高一级换成同级的第二个 LLM judge。
- **S1、S2**：结果级信用对残差定位；关闭撤销。信用定位的准确率在注入实验里直接测：被记责的条目中，确实是注入的错误条目的比例。
- **键与证书**：结构键换成文本嵌入或 TF-IDF；隐藏证书行。
- **因果干预**：删除、打乱、损坏、换键；受控注入 FAR 为 0、10%、25%、40% 的错误条目；化学诱饵（同反应类的区域异构产物，同吸附物换表面族）；由 uses 字段直接统计记忆被引用的比例。
- **迁移与归因**：writer–reader 3×3 矩阵；HDA 式拆出过拟合、test-time scaling 和剩余部分；难子集上的 pass@k；预算允许时，在前沿模型的上一代上重跑主表，看增益保留多少。
- **防作弊**：告警率漂移；流前后低级与高级的秩相关；MADE 新稳定相的 DFT 通过率。

## 9. 预期结果、可证伪预测与 kill criteria

以下都是预测。
- **P-a 门的精度**：准入率不低于 30% 时，全梯的 FAR 不超过 15%，比同一批候选上的双流一致门低至少 10 pp。
- **P-b 认证有效**：族内已认证的桶中，至少 90% 的实测推翻率不超过 α=0.10，对真值的 FAR 不超过 α+ε̄_K；违例率随化学距离上升。
- **P-c 成本下降**：每条准入的验证成本，流的最后四分之一比最前四分之一低至少 30%。
- **P-d 催化**：OC20-Dense 池模式下，达到固定 k=5 的成功率时 DFT 查表至少少 25%，比全局不确定性阈值至少少 10%；冻结前沿在 OOD-cat 上保住至少一半的节省。
- **P-e MADE**：留出化学类上的 EF 比无记忆的同一管线至少高 10%，且不低于语言反思基线。
- **P-f 条目级记忆**：ChemCoTBench V1 和 V2 留出类上，阶梯准入的记忆比不过滤的最小 RAG 高至少 3 pp，恢复真值门增益的至少 60%。
- **P-g 边界**：RxnOptBench 上增益为 0，没有负迁移。

论文不使用 RSI 的说法，只报告改进器增益：固定 FAR 下，流结束时每美元的准入数是否高于流开始时。

Kill criteria：
- **K1（12-08 前；约 3 天，不到 $300 加约 40 GPU-h）**：用一个中档 backbone 在 400 道 V2 反应题、229 道 SciBench-chem、80 个 OC20-Dense ID 体系上逐级测 FAR 和准入率，并在同一批候选上测重实现的双流门和 judge。如果满足 P-a 的族不到 2 个，或者推翻率在化学类之间没有显著异质性，机制的前提就不成立，转 §13 的退路 A。
- **K2（12-15 前）**：在 V2→V1 冻结协议和 MolecularIQ 子集上做剂量–反应实验。如果真值门记忆对最小 RAG 的增益不到 2 pp，且对注入 FAR 的斜率与 0 无法区分，就放弃"条目级记忆增益"的主张，论文以 P-a 到 P-e 为主。
- **K3（12-15 前）**：OC20-Dense 的 ID→OOD-cat 试点。如果相对固定 k 的节省不到 15%，或打乱化学类标签后没有损失，就不再主张"按化学类的前沿"。
- K2 和 K3 同时失败，改走 Negative Results。

## 10. 成本与算力

价格假设沿用 V_bench：Opus 5.5 为 $4/$20、Sonnet 5.5 为 $2/$10 每百万 token，未对现价复核。

| 项目 | API（美元） | GPU-h | CPU 核时 |
|---|---|---|---|
| K1–K3 试点 | 约 1.5k | 约 100 | 约 200 |
| 反应族：V2 流，V1 和 V2 冻结测试；12 个臂 × 3 seed × 3 backbone，前沿模型只跑 6 个主臂 | 约 6k | 约 60 | 约 300（xTB） |
| MADE：每 seed 约 200 个 episode，每个约 2M token；前沿和中档各 3 seed，开源模型减半 | 约 5k | 约 700 | — |
| OC20-Dense：一次性预计算 500 个体系 × 2 个 MLIP 的弛豫，之后全是查表 | 约 1.5k | 约 400 | — |
| MolecularIQ：前沿模型用 1,500 题子集 | 约 2k | 约 40 | — |
| SciBench-chem 正面对比、通用记忆基线、RxnOptBench 边界 | 约 3k | 约 40 | — |
| DFT 抽检：MADE 约 30 个相的静态计算；分子 PySCF 约 200 个反应 | — | 约 50 | 约 1.5k |
| 合计（API 上限 2.5 万美元） | 约 1.9 万 | 约 1,400 | 约 2,000 |

token 量级：MADE 每个 episode 约 2M（V_bench 的估计是 3–5M，靠压缩状态和缓存降下来，W2 实测）；其余每题 2k–15k。

## 11. 八周计划

| 周 | 日期 | 任务 |
|---|---|---|
| W1 | 11-25 至 12-01 | 冻结形式化和账本 schema；实现 R0–R2；申请 ChemCoTBench V1，下载 OC20-Dense 和 MADE，申请 MP key；出 oracle 许可表；实测各级 oracle 的单次成本；查清 MADE 的工具规则；核实互审人资格；预注册任务流、顺序、seed、α、δ 和停止规则；开始 MLIP 预计算 |
| W2 | 12-02 至 12-08 | 接通 3 个 backbone；重实现双流门、judge、最小 RAG；**K1**；MADE 冒烟测试（2 个体系），实测 token 和方差 |
| W3 | 12-09 至 12-15 | **K2、K3**；MADE 试点（6 个体系 × 2 个 episode）；MolecularIQ 500 题试测；12-15 定 go/no-go 和 headline 组合 |
| W4 | 12-16 至 12-22 | **12-16 ICLR 2027 出结果**：更新相关工作和基线（同名投稿、TRUST、VERSE、RSIE、Triage-PiEvo）；12-17 前定名；启动反应族和 OC20-Dense 全量；接入 ChemAgent、ReasoningBank、ACE、DC |
| W5–W6 | 12-23 至 01-05 | 节假日，以无人值守的排队作业为主：MADE 流和留出、在线臂 3 种顺序、消融（开源模型）、因果干预、writer–reader、SciBench 对比、DFT 抽检、RxnOptBench 边界 |
| W7 | 01-06 至 01-12 | 01-12 冻结实验；作图、成本核算、归因、相关工作对照表 |
| W8 | 01-13 至 01-19 | **01-14 摘要和作者名单**；写作；内部模拟一阶段 AC 阅读 |
| W9 | 01-20 至 01-22 | 匿名代码包、带缓存的容器化验证器服务、AI Disclosure；**01-22 提交** |

人手不够时按这个顺序砍：RxnOptBench 边界 → MolecularIQ → MADE 的第三个 backbone。

## 12. 与最接近工作的区分

- **同名 ICLR 2027 投稿**：它的门是同一模型的两条流互相验证，精度 63.0–75.4%，开销约为直答的 9–15 倍，留出折在物理上。我们的门是外部的、确定性的、多保真的，FAR 经过认证，不需要第二条 LLM 流，留出放在化学族上。在 SciBench-chem 229 题上按它的协议正面比较，它的门既当基线，也当可插入的软级。无论它 12-16 的结果如何，我们都不主张"验证门控的化学记忆"，只主张 ACTF；它若被录用，按已发表工作引用。
- **ChemAgent**：文本键，LLM 自判加 dev 真值，记忆合计 +2.2。我们测量并认证门的 FAR。
- **上海 AI Lab 的下一步**：最可能是学习先例选择，或在 RxnOptBench 上发 agent。本方案不依赖 RxnOptBench，也不主张检索键。"化学验证器门控写入"被抢占的可能性为中，估计 3–6 个月（D §3.4）；它们现有的门是回归测试、7 维评审和 Sci-PRM，ChemClaw 的 xTB 没有接到记忆写入上。
- **通用门控记忆**：SkillOpt（留出验证提升）、ProcMEM（PPO 门）、TRUST 和 SGM（同质分数上的 e-value 与误差预算）、VERSE（执行验证）、Triage-PiEvo（验证后准入、被反驳撤回）、REINS（校准谓词）。差别有四点：证据异质且成本已知；标签来自更高保真级，不来自验证集；认证按化学类进行；信用按步级残差分配。TRUST 式的门是我们的基线。
- **自适应检索**（Self-RAG、AdaMEM、BudgetMem、InfoReasoner）：我们不主张"何时检索"，学的是"何时为更高验证级付费"。
- **固定或手工的阶梯**：AdsorbML、MatHarness、AlphaEvolve 的评估级联。计算化学里"MLIP 不确定就算 DFT"的主动学习是已有做法，本文不主张它；主张的是把它变成带认证的、跨任务族的 agent 准入机制。这一条最需要查新：风险控制级联、prediction-powered inference 一类的统计文献不在本次调研范围内。
- **SureRoute**：规则靠人维护，改进环没有评测。

## 13. 风险与退路

| 风险 | 应对 |
|---|---|
| K1 失败：阶梯的 FAR 不比双流低 | 退路 A：改写成测量论文"化学 agent 各类准入门的假准入率"，类型选 Negative Results 或 Datasets/Evaluations，逐级 FAR 数据照用 |
| 条目级记忆不胜过最小 RAG（E §3.2 的 O6） | 主张退到门的精度和成本，以及预算化 campaign 的结果；剂量–反应曲线写成"门的精度何时重要"的分析 |
| 化学类结构不起作用（K3） | 机制退化成通用级联，录用概率明显下降；改以协议和测量为主 |
| MADE 太贵、方差太大，或工具规则让阶梯变得平凡 | 降为 2 个 backbone，或把 MADE 降为 secondary。这时 headline 只剩 MolecularIQ，物理阶梯的证据全靠 OC20-Dense，论文明显变弱 |
| MolecularIQ 上"精确级等于真值"被批为有监督 | 明确写成极限情形；主要读数是剂量–反应和不同门之间的比较 |
| 留出族上认证被违反 | 如实报告"族内有保证、跨族靠实测"；在新族内继续审计 |
| TRUST 在 12-16 被录用 | 作为已发表基线引用，差异落在异质证据和高保真审计 |
| 增益在前沿 backbone 上消失（DFT-Agent Bench 中 Opus-4-8 从 0.62 降到 0.59，P） | 报告"增益对底座强度"的曲线；预算化 campaign 上省下的顶级调用不依赖底座答题能力；用 writer–reader 矩阵看强写弱读 |
| 工具平凡化 | 条目级基准的主结果在测试时不用任何工具，验证器只在学习流上运行 |
| 许可 | UMA 拿不到就用 ORB-v3 和 MACE-MP-0；ChemCoTBench V1 只评测不分发；不从 RxnOptBench 写任何记忆 |
| 工作量：6 个环境加 20 多个基线 | 所有门共用离线候选；消融只在开源模型上跑；按 §11 的顺序砍 |

**对 lens 的判断。** lens 成立，但有两处收窄。第一，能承担 headline 的 T3 条目级基准没有一个带多级可用阶梯（A §5 的"步级验证"一列全是 ✗ 或 △），所以物理阶梯的重心落在 MADE 和催化族，条目级反应题只是 secondary。第二，"有界"只在族内成立，而且是相对顶级验证器加校准残差而言。

## 14. 与催化母项目的衔接

- 催化作为**第二任务族**进入。OC20-Dense 池模式是 secondary 基准，也是机制剖析的主场：真值就是 DFT，FAR 可以精确计算。它不作 headline，因为协议自建、没有 T3 出身。
- 可直接交付母项目的东西：一张"吸附物族 × 表面族 → MLIP 可信到哪一级"的信任前沿表和 Δ 校正表；池环境的代码，母项目自己的 slab 和吸附物 DFT 数据可以原样接入。
- 湿实验是天然的第 K+1 级。论文不做；期刊后续可以把"实验是否推翻 DFT 结论"接进同一套审计。
- 定量规律记忆（scaling、BEP）在 OC20-Dense 上做不了：它的清洗版 OCD-GMAE 里 973 个组合对应 967 个表面，同一表面几乎不重复。母项目的数据里同一表面会配多种吸附物，届时规律可以作为 R2 和 R3 之间新增的一级，同样由审计认证。

## 15. 论文命名建议

1. **Climb Only When It Pays: Audit-Certified Verifier Ladders for Self-Improving Chemistry Agents**
2. **Trust Frontiers: Certifying What a Chemistry Agent May Remember with Multi-Fidelity Verifiers**
3. **From Valence Checks to DFT: Risk-Controlled Multi-Fidelity Admission for Agent Memory in Chemistry**

三个名字都要在 12-17 前人工查重。
