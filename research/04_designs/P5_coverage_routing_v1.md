# P5 · 覆盖度盈亏点路由（CovRoute）：由化学覆盖度驱动、随经验校准的主动检索

设计者 5/6，透镜"化学覆盖度驱动的主动检索"。v1，2026-11-25。本文未做任何新检索，数字全部来自 03_synthesis 下的文件；凡与 V_bench 冲突处以 V_bench 为准。

## 0. 标题、一句话论点、Contribution Type

- **标题（暂定）**：Coverage Break-Even Routing: Learning When Chemical Precedent Helps, Hurts, or Is Unnecessary。方法名 CovRoute；ChemHarness 只作项目和代码库名。
- **一句话论点**：化学里直答、回忆自身经验、检索外部先例、查库、计算各自增益的**符号**，取决于查询的变换或实体在该来源中、在变换层级的哪一层被已验证条目覆盖；这个覆盖度在作答前就能由程序零 token 算出，它到已验证增益的单调映射及其零点（盈亏点）可以从任务流在线学到，并迁移到留出的化学族；按盈亏点路由，在精度–成本前沿上支配任何固定策略和模型侧的不确定性触发。
- **唯一机制**：覆盖度盈亏点校准（coverage break-even calibration）。可测量的对象是每个（来源, 键层级, backbone）的一条单调曲线和一个盈亏点 κ*。
- **主张的贡献**：(1) 在同一模型、公开语料上实测并命名"覆盖度决定符号"；(2) 盈亏点校准这一机制及其三条可检验命题；(3) 两个 T3 基准上的精度–成本前沿，外加按化学族留出和语料手术两类证据。
- **Contribution Type**：Application-driven；主结果为负时改 Negative Results（§13）。
- **Figure 1（给一阶段 AC 看）**：左，实测的符号翻转；中，覆盖度–增益曲线与盈亏点；右，精度–成本前沿上 CovRoute 对固定策略和不确定性触发。
- **对透镜的判断**：只做"何时检索的触发器"站不住：通用触发已被占（N5），B 把路由排在第 4 并建议只当组件。本方案把中心换成盈亏点这个量，并把"用哪一层键取证"并入臂的定义，吸收了机会 #1 的一部分。透镜因此成立，但有两个条件：最硬的现象证据在预印本划分上；T3 头条上的预期增益只有 2–8 pp，卖点是前沿和避害，不是大幅涨分。

## 1. 化学问题与证据

**现象：覆盖度决定检索增益的符号。** 同一个模型、同一个检索器，增益可以从大正翻到负，翻转由"来源里有没有同层级的先例"决定。

| 证据 | 数字 | 来源 |
|---|---|---|
| 同模板先例在或不在 | Test-2025 Top-1，依次为无检索 / 标准 ECFP 检索 / 类别限定 / 模板 oracle / 排除同模板：gemini-3.8-flash 22.85 / 35.74 / 46.45 / 73.49 / 19.35；deepseek-v4.1-flash 15.85 / 30.70 / 44.80 / 77.15 / 8.43 | Reaction precedents（P）；V_bench_retrieval_precedent |
| 换语料就变号 | USPTO 语料：gemini 24.13（升），deepseek 15.32 对 15.85（降），gpt-5.6-sol 15.91 对 19.19（降）；RXNGraphormer 语料 18.12，低于无检索的 22.85 | 同上，补充表 15 |
| 条件轴 | 同表先例使前沿模型 MC_single +13–18 pp，MC_all 中性或为负 | RxnOptBench（NeurIPS 2026 E&D，T3）附录 G |
| 工具 | GPT-4o：MMLU-Chem 80.5→71.0，GPQA-Chem 40.5→33.8；name→SMILES 0→70，正向合成 12→78 | ChemToolAgent（NAACL 2025 Findings，A） |
| 按需取证 | gpt-5.5-high：static 52.15，agent 模式 42.24 | MolQuest（Findings EMNLP 2026，A） |
| 多源 | 合并 7 个库 0.737，低于最佳 3 个库的 0.851 | Organizational Learning（P） |
| 自身记忆 | ChemAgent 三类记忆合计 +2.2；同名投稿的 TF-IDF 跨题记忆在 3/4 backbone 上掉分 | ICLR 2025（T3）；ICLR 2027 投稿（UR） |
| 参数侧覆盖 | 有文献足迹的分析物 52%，没有的 2% | ML4Molecules 2026（W） |

表中数字来自不同模型、年份和协议，只说明方向一致；第 1 周要在同一模型、同一公开语料上自己重测（K1）。

**现有方法缺什么**
- 化学 RAG 和 agent 几乎都每题必检索；E2A 每个 run 只路由一次（active_retrieval G1–G3）。
- 通用触发器（Self-RAG、AdaMEM、BudgetMem、InfoReasoner、IGPO/TIPS）看的是模型侧信号。不确定性只说明模型需要帮助，不说明这个来源在正确层级上帮得上：留出模板的题模型正好不确定，一触发就取回错层先例，结果是 19.35 和 8.43。
- 上海 AI Lab 量化了上界，但明说 oracle 条件是 "privileged diagnostics rather than deployable retrieval settings"。可部署的选择规则空着（O3；D 的 G1）。
- 没有人在异构化学来源上报告精度–成本前沿（active_retrieval G6）。

## 2. 问题的形式化

- **任务流**：x_1…x_T 取自化学族集合 F，按族分为进化流、近留出、远留出。LLM π 冻结。
- **锚**：a(x) 是 RDKit、RXNMapper、RDChiral 确定性抽出的类型化对象。变换的层级为反应类 ≺ 模板 ≺ 反应中心环境；实体为骨架 ≺ InChIKey-14 ≺ 完整 InChIKey；吸附体系为吸附物 ≺ 元素组 ≺ 晶面位点。
- **来源与臂**：s_0 直答；s_E 自身经验库 E_t（可写）；s_P 外部先例语料（冻结、时间切片、已排除目标）；s_D 数据库；s_C 计算。臂 a=(s,ℓ) 表示"从来源 s 用第 ℓ 层键取证"，成本 c_a 计 token 与各级调用。
- **覆盖度**：κ_{s,ℓ}(x)=Σ_{d∈D_s} 1[k_ℓ(d)=k_ℓ(x)]·Tan(e(x),e(d))·w_d。k_ℓ 是第 ℓ 层键，e 是反应中心两键以内的环境指纹，w_d 是条目的验证权重。变换未知时（逆合成只给产物），k_ℓ(x) 换成 RDChiral 判定对该产物适用的键集合，取最大值。ψ(x) 是参数侧覆盖：该键在公开语料截止前切片中的对数频次。
- **agent 观测**：题面、a(x)、各臂的 (ψ,κ)，以及作答后的确定性验证信号 v_t∈[0,1]（benchmark 对自己答案的在线反馈、工具返回、守恒检查）。不观测 gold。
- **可写可复用**：E_t 的条目（各层键、所用臂、自己的答案、v、验证级别、成本）和校准表 H_t。不可写：gold、测试记录、题目 id。
- **计分**：扫 λ 得到 Σ_t(v_t−λc_t) 的整条前沿；远留出族上冻结 (E,H) 后相对同管线 reset 的配对增益；成本含学习阶段。

## 3. 方法

**核心 C0：覆盖度盈亏点校准。** 对每个臂维护 ĥ_a(ψ,κ)=P(v=1|a,ψ,κ)：3×4 分位网格，每格一个 Beta 计数，全局与化学族两层部分汇合，留出族从全局曲线起步。决策时先 Thompson 采样，再用 PAVA 投影到双单调锥。盈亏点 κ*_a(ψ)=inf{κ: ĥ_a−λc_a ≥ ĥ_0−λc_0}。整个路由器约 5 个臂 × 12 格 ×（1+族数）个计数，纯 CPU；除 C2 探针外不调用 LLM。v 连续时（如 r_q）按分数计入 Beta 计数。

**支撑部件**（各有消融）
- C1 层级键经验库：只收有确定性验证的自身结果，正负例都收；先按层级键精确匹配，再按环境核排序；过程和条件标签是硬键。
- C2 跨标识探针：只在落进盈亏带时购买。同一题用 canonical SMILES、随机化 SMILES、名称各短答一次，一致率用来修正 ψ。
- C3 保守预算保险：允许探索，但累计已验证效用的下置信界不得低于直答累计效用的 (1−α) 倍；预算吃紧时只选下置信界高于直答上置信界的臂，否则回退直答。直答的效用由配对审计估计。
- C4 退役与撤回：每条经验带"被用后是否有益"的 Beta 后验，低于盈亏点即退役；被更高保真来源反驳即撤回。

```text
state: E (hierarchy-keyed verified store), H (Beta counts per arm x family x psi-bin x kappa-bin)
for x_t in stream:
    anchor = extract(x_t)                      # RDKit / RXNMapper / RDChiral, no LLM
    psi    = parametric_coverage(anchor)       # log-frequency in pre-cutoff public slice
    for a=(s,l) in arms(x_t):  kappa[a] = coverage(anchor, s, l)
    mu, lcb = calibrate(H, family(x_t), psi, kappa)        # Thompson sample -> PAVA projection
    if min_a |(mu[a]-lam*c[a]) - (mu[0]-lam*c[0])| < band:
        psi = refine(psi, cross_identifier_probe(pi, x_t))  # C2
        mu, lcb = calibrate(H, family(x_t), psi, kappa)
    a* = argmax_a mu[a]-lam*c[a]  s.t. conservative_budget_ok(a, lcb, alpha),  else direct   # C3
    ctx = fetch(a*, anchor, k)                 # level-key match, env-kernel rank, decoy filter
    y = pi(x_t, ctx);  v = verify(x_t, y)      # deterministic, never gold
    with prob rho: v0 = verify(x_t, pi(x_t, none))          # paired audit, booked as learning cost
    H = update(H, a*, family(x_t), psi, kappa[a*], v, v0)
    if admissible(v): E.add(keys(anchor), a*, y, v, tier, cost)
    for e in ctx: e.beta.update(v); retire(e) if P(e helpful < break-even) > 1-delta   # C4
```

| 问题 | 回答 |
|---|---|
| 学什么 | 各臂的单调曲线与盈亏点；经验条目；条目有益度 |
| 信号 | 确定性验证：自己答案的 r_q、CTA 是否命中、数据库命中、守恒与计量复算、配对审计 |
| 存哪里 | H 是几百个计数的表；E 用 SQLite 加指纹索引，按 InChIKey 和各层键去重 |
| 怎么取 | 层级键精确匹配后按环境核取 top-k，做 MMR 去冗余 |
| 怎么门 | 写入看验证级别；使用看保守预算保险 |
| 更新与删除 | Beta 递增；条目退役与撤回；H 不需要遗忘，因为记忆增长只通过 κ 进入 |

| 任务 | 层级 | 可用臂 |
|---|---|---|
| RxnOptBench | 变换加条件轴 | 直答、同表行（仅孪生题）、s_E、s_P |
| ChemCost | 实体 | 回忆已核验的报价摘要、重新查询、按角色跳过、计算 |
| 先例划分 | 变换（未知，取适用模板） | 直答、s_E、s_P 的三层键 |
| OC20-Dense | 吸附体系 | 经验规律、MLIP、DFT 查询 |

补充三点：
- RxnOptBench 上 s_E 的覆盖度另要求条件轴相同，并按选项身份（InChIKey）的重合度加权，溶剂的经验不会被拿去答配体题。
- 留出族上 (E,H) 冻结，不探索、不审计、不写入。
- 路由器不看题面文本，也不让 LLM 自己决定要不要检索；LLM 只在选定的臂里作答，或在探针里给短答。

**每题成本**：特征计算 CPU 不到 50 ms；直答 1 次调用，取证臂多 0.5–2k 输入 token，探针约占 20% 的题，审计率 ρ=0.1。预期平均为直答的 1.2–1.5 倍；ChemCost 后段预期低于无记忆 ReAct 的 0.65 倍。

**从自改进文献借来的东西**：QuCo-RAG 的语料统计触发（成为 ψ）；LABO、LGBO 的"不劣于基线"保证；JitRL"一个可证的小结果加成本对比"的写法；Triage-PiEvo 的被反驳即撤回；REINS 的签名"取证调用率随记忆成熟下降"；Not Always Faithful 的因果干预；CL-Bench 的配对增益与 AgentStream 的三种流；EpisodeScope 的 oracle 记账。

## 4. 为什么离开化学就不成立

| 部件 | 用到的化学结构 | 通用领域缺什么 | 证明化学在起作用的消融 |
|---|---|---|---|
| κ 的层级键 | 变换本体分层，且各层可程序化得到（B 的 P4） | 文本没有"同一种推理步"的可计算等价类，只有嵌入相似度 | 换成文本嵌入密度；只用产物 ECFP；只留一层 |
| 符号翻转与盈亏点 | 错层先例会给出一个具体的错误断键（P5） | 无关段落通常只是稀释 | 语料手术：删去或补回同模板先例 |
| 精确身份键与探针 | 同一分子的多种写法是精确等价（P1） | 释义等价只是近似 | InChIKey 键换成字符串或 TF-IDF 键；探针换成释义一致性 |
| 计算臂的域覆盖 | oracle 误差按元素和体系类别成结构（P6） | 工具一般没有按类别成结构的失效域 | 催化案例里去掉域覆盖信号 |
| 单调先验 | 同层先例越密、环境越近，类比越可靠 | 无对应的可计算度量 | 去掉单调约束，看样本效率和留出族迁移 |

预注册判据：把 κ 换成文本密度后，CovRoute 相对最佳固定臂的增益至少损失一半；否则承认化学结构没有起作用。这也对应 Application-driven 的要求：形式化（锚与层级）、方法（κ）、评测（按化学族留出、语料手术）都由用例决定。

## 5. 理论或分析钩子

**假设**
- A1 单调：h_a(ψ,κ) 对 κ 不减。
- A2 覆盖充分：P(v|a,x,E_t) 只通过 (ψ,κ_a(x;E_t)) 依赖 E_t，所以记忆增长时问题在覆盖度空间里是平稳的。
- A3 间隔：P(|h_a−h_0−λ(c_a−c_0)|≤t)≤Ct^α。

**命题 1（阈值最优）**：在 A1 下，对覆盖度可测的策略里，最优策略是各臂曲线的上包络，由盈亏点 κ*_a(ψ) 完全刻画。

**命题 2（插入式超额损失）**：网格估计加单调投影的插入策略，以概率 1−δ 超额损失不超过 O(ε_n^{1+α}) 加分箱偏差，其中 ε_n=√(log(K/δ)/n_min)。单调投影在 L2 下非扩张，不会放大对单调真值的误差。

**命题 3（不劣于直答）**：用随时有效的置信界执行 C3，则以概率 1−δ 对所有 t 同时成立：累计效用不低于直答累计效用的 (1−α) 倍；为此多付的 regret 是 O(√(KT·log(T/δ))+K/α) 量级，证明沿用 conservative bandit 的标准论证。这是把 LABO、LGBO（T3）"不劣于 BO"的写法搬到"不劣于无记忆"，直接对应头号风险。

**可检验的推论**
1. 单调性：无约束拟合与单调拟合的差在噪声以内；在区域、立体选择性这类 cliff 密集的题上预计失效，分任务报告。
2. 平稳性：前半流与后半流拟出的曲线一致。
3. 盈亏点随 backbone 变强而升高。

与文件中钩子的关系：Memento 2 的覆盖半径界（P，无实验）在这里用化学度量落地并实测；MemCon 没有真正的 regret 界，这里给的是单调结构下的一个小结果。三条命题都是标准工具的组合，证明各不超过一页，不主张理论新意。

## 6. 评测设计

**Headline（均为 T3、规则评分）**

H1 RxnOptBench（NeurIPS 2026 E&D）
- 版本锁定 v0.2.6-target-policy。论文 Table 2 是 v0.2.4、reasoning 关闭、单次运行，只作背景；所有基线在开启思考的设置下重跑。
- 流的单位是论文（DOI）：一篇论文所有表的题在同一个 episode 内作答，中途没有反馈；episode 结束后只返回自己答案的 r_q，不回写 gold。声明为在线评测。剔除 BIOCATALYSIS 表。
- H1a 选择性使用先例：MC 孪生题 850+310 对。"同表行"是覆盖度最高的来源，由程序计算这些行对被问条件轴的覆盖，再决定给不给模型看。固定策略是总是给和从不给。FIB 的 310 道带先例题只作描述性报告。
- H1b 主动检索：MC_single 1,039、MC_all 552、FIB 552。臂为直答、s_E（类、模板）、s_P（类、模板）。s_P 用 ORD 加 USPTO 的条件记录，截至 2024 年，排除 bench 的全部 DOI。
- 泄漏控制：断网；隐藏题目 id，遮蔽 DOI；语料不含 HF 的 reviewed_data 和来源表。
- 留出族：光化学与电化学表；预注册的 4 个 primary_transformation 类；一律整篇留出。表级标签只用于切分和分析，记忆键由自建分类器计算。
- 指标：Acc、相对随机的增益、Score、FIB Strict（强制 full-N 分母）、孪生 Δ；格式错误与化学错误分开计。
- 许可：非商业、不得镜像，派生记忆不公开，只发代码和哈希；ORD 派生的索引按 CC BY-SA 发布。HF 卡已承认含 2026 年首发论文，不主张无污染，直答基线就是污染底线。

H2 ChemCost（NeurIPS 2026 E&D）
- 锁定 commit b1cd95d 与 HF revision 282ccb0，用发布版协议（两个工具、不给分子量和当量、零样本），全部基线重跑。论文的 50.6% 推断只测了约 81 条，不作对比；README 的 72.7 只作背景。断网，禁访问 HF。
- 流：1,126 条单步题按 reaction_id 排序。留出族是过渡金属偶联 233 条和多步路线 68 条，冻结状态后测试。
- 覆盖度：完整 InChIKey 命中才算覆盖；只有 InChIKey-14 相同（盐、水合物、溶液规格）算部分覆盖，走重新查询。身份由 OPSIN 与 LLM 各解析一次，一致才允许回忆。OPSIN 和 RDKit 分子量对所有带工具基线同样开放，另报只用发布版两个工具的结果。
- 反馈：自己答案的 CTA@25 是否命中，加工具核验过的事实；无标签版本作消融。
- 分开报告"组分全部见过"和"含新化学品"两个子集；另报每个正确答案的 token 数随流位置的变化。数据为 CC BY-SA 4.0，派生库同许可发布。

**Secondary**
- S1 先例模板留出划分（arXiv 2610.40249，P）：检索语料自建（USPTO-50K、MIT、Full 合并约 122 万条，抽 LocalTemplate 和 RDChiral 模板，按产物和专利去重），在其上重测五个参照点，原文 Table 11 只作参考；测试记录没有反应类字段，类别限定这一点用自建分类器。Val 两个分区 5,684 条作学习流，Test-2025 的 1,886 条与 Test-2001-2024 的 3,798 条作评测。S42、S43、S44 的 withheld 模板就是三个留出族划分：记忆只从 retained 条目写入，语料删去 withheld 模板。按 folder_id 分组，同一专利只放一侧；断网，遮蔽专利号，禁用 DianShi MCP；统一输出格式。指标是 Top-1 和恢复的 oracle 余量比例。Test-2025 对 2026 年的模型不算截止后数据，只主张相对效应。
- S2 ChemCoTBench V1 反应四类（NeurIPS 2025 D&B，约 665 题，gated，许可表述不一致）：校准器冻结后迁移；索引排除目标；有工具和无工具分开报；直答基线重跑。
- S3 OC20-Dense 池模式（npj Comput. Mater. 2023，J，CC-BY-4.0）：催化案例，见 §14。

**Sanity**
- SciBench-chem：229 与 223 两个版本，统一"5% 加 10 的幂换算"规则，给 CI；对手是 ChemAgent 和重实现的同名投稿双流门；指出对方在 QCBench 写入、在 SciBench 测试有 121 题重叠。
- MMLU-Chem 303 题与 GPQA-Chem 93 题：检索有害的负对照。ChemRAG-Bench 的语料含答案，只取题目，语料用自建的。
- ChemBench 范围内约 1,110 题：不退化检查。
- 不用 MolecularIQ：它只在"无化学信息学工具"协议下有意义，与本方法冲突。

**协议**
- 场景：Isolated、Sequential（按反应类分块）、Interleaved；在 0、25%、50%、100% 处冻结检查点。
- 前沿指标：等成本精度、等精度成本比、前沿下面积；路由余量恢复率 =（路由 − 最佳固定臂）/（分种子 oracle − 最佳固定臂）；有害率（由配对审计估计）。流指标：学习曲线、留出族 FWT、BWT、负迁移率。
- Backbone：Claude Sonnet 5.5、gemini-3.8-flash、开源权重 Qwen3.5-27B（vLLM，承担多数消融）；Claude Opus 5.5 只跑头条主行。DeepSeek-V4.1-Flash 只用于 SciBench 对比。
- 种子：3 个顺序种子 × 3 个采样重复，分开报告。
- 统计：按 DOI、专利或反应聚类的配对 bootstrap（1 万次），95% CI；McNemar；4 个头条对比做 Holm 校正。第 1 周预注册流、顺序、种子、留出族和停止规则。

## 7. 基线与对照

同一 backbone、同一代码库、同一批来源；每种方法都画成前沿（CovRoute 扫 λ，SC 扫 N，检索扫 k，agent 扫步数上限）。

| 组 | 基线 |
|---|---|
| 必备 | 直答（开思考）；token 匹配的 SC、best-of-N、顺序精炼；同管线 reset 的无记忆版；最小 RAG 记忆（BM25+cosine）；全历史长上下文与缓存示例下限；随机或打乱的记忆 |
| 固定策略 | 总用自身经验；总检索外部（产物 ECFP top-5、RRF top-5）；所有来源全拼接；按子集写死的规则（MC_single 检索、MC_all 不检索，相当于 E2A 式每族路由一次） |
| 通用"何时检索" | 不确定性触发（自一致分歧、口头置信度；开源模型加 token 熵，对应 Moskvoretskii）；QuCo-RAG 式语料频次触发；Self-RAG 与 Eigen-Agent 式由 LLM 决定；提示版信息增益触发（InfoReasoner、IGPO）；同名投稿的双流一致当触发信号 |
| 去化学的路由器 | 同一个 bandit 换文本嵌入密度特征；题面嵌入上的 LinUCB；保持各臂比例的随机路由 |
| agent 与记忆 | ChemToolAgent 式 ReAct 全工具；同 backbone 的原生编码 agent 加化学 skills；ChemAgent；ReasoningBank、ACE、Dynamic Cheatsheet；InternAgent-1.5 开关记忆（尽力而为）；ChemCost 上另设"ReAct 加 OPSIN" |
| 上下界 | 无 LLM 的检索下限（抄最近先例、选先例里最常见的选项）；分种子 oracle 路由；模板 oracle；同表先例 |

分种子 oracle：用种子 A 的结果为每题选臂，用种子 B 计分，避免把 best-of-K 的噪声算成路由余量。

不跑的：Self-Harness、ResearchHarness、ChemClaw 静态技能只在相关工作表里区分；D 把它们列为必跑基线，8 周内排不进，这一点在 limitations 里写明。

## 8. 消融与因果干预

**消融**
1. 特征替换：文本密度；只用产物 ECFP；单层键；去 ψ；去探针。
2. 去单调约束，改用无约束 logistic 或 GBDT。
3. 不在线更新（用试点阈值冻结）；去掉族间部分汇合。
4. 逐个去掉来源。
5. 去保守预算保险；去条目退役。

**因果干预**
1. 语料手术：对随机一半测试题删去同模板先例，再补回，校准器不重学。预测路由随之切换，准确率沿 ĥ 的预测移动。
2. 打乱 κ：把覆盖度在题目间置换，增益应消失。
3. 化学诱饵：同类不同模板；盐、水合物、溶液规格的近重复；同反应不同条件轴。比较文本键与层级键的诱饵取回率和掉分。
4. 记忆删除、损坏、换键，并报告记忆实际改变答案的比例（Not Always Faithful）。
5. writer–reader 3×3：backbone i 学到的校准器给 j 用。预测曲线形状可迁移，盈亏点随模型强度平移；已验证的事实条目在非对角上基本不掉。
6. 陈旧度：Sonnet 4.6 与 Sonnet 5.5 上的增益保持率。
7. HDA 式归因：过拟合、test-time scaling、剩余部分。
8. 改进者增益：t=50% 的路由器与 t=0 的路由器在留出族上等预算比较；不成立就不提 RSI。

## 9. 预期结果、可证伪预测与 kill criteria

**预期（均待试点确认）**
- S1（公开语料，Test-2025）：总是检索相对直答在 −3 到 +1 pp；CovRoute 比两者中较好的高 3–6 pp，恢复 20–35% 的 oracle 余量。
- H1a：比"总是给"和"从不给"中较好的高 2–4 pp。H1b：在不超过直答 1.4 倍成本下高 1.5–3 pp。
- H2：等成本下 CTA@25 高 4–8 pp，或等精度下 token 少 35–50%。

**可证伪预测**
1. 增益对 κ 十分位单调（Spearman ≥0.8）；最低三分位的增益为负，至少在 2/3 的 backbone 上 CI 不含 0。
2. 盈亏点随 backbone 变强而升高。
3. 语料手术后，受影响题的准确率回到直答的 CI 内，而不是像总是检索那样跌到直答以下。
4. ChemCost 上每个正确答案的 token 数从首个五分位到末个五分位下降至少 35%；"含新化学品"子集的下降不到 10%。
5. MMLU-Chem 与 GPQA-Chem 上至少 90% 的题走直答，准确率与直答相差不超过 1 pp。
6. SciBench-chem 上不低于同管线无记忆版（CI 内）。

**Kill criteria**
- K1（12-01，花费不到 150 美元）：S1 分层抽 600 题，2 个便宜 backbone × 2 个种子 × 3 个臂（直答、产物 ECFP 检索、模板层检索）。可部署覆盖度预测"检索增益符号"的 AUROC 在两个 backbone 上都低于 0.60，或最低三分位没有负增益：现象不成立，停。
- K2（12-08）：分种子 oracle 路由减最佳固定臂，在 S1 上不到 4 pp 且在 H1 试点（60 篇论文）上不到 3 pp：路由余量不够，停。
- K3（12-15，go/no-go）：试点规模为 S1 的 1,000 题、H1 的 60 篇论文、H2 的 300 条。要求同时满足：(i) 至少一个 T3 头条上比最佳固定臂高 2 pp 且配对 CI 不含 0，或两个头条上等精度成本低 25%；(ii) 同成本下比不确定性触发高 1.5 pp；(iii) 文本密度替换损失至少一半增益。不满足就走 §13 的退路。

## 10. 成本与算力

单价取 V 文件：Sonnet 5.5 为 $2/$10，Opus 5.5 为 $4/$20（每百万 token）；Gemini 价格未核实，按 Sonnet 的五分之一估。测试期状态冻结后所有臂都是无状态的，结果按（题, 臂, 采样重复）缓存，各种路由策略和触发基线离线回放，不重复付费。

| 项 | 规模 | 估算（美元） |
|---|---|---|
| H1 RxnOptBench | 直答全量 4,773 题约 $80/遍（Sonnet）；CovRoute 每遍 3,613 次调用；7 个全量配置 × 3 backbone × 3 种子；Opus 3 个配置；agent 基线只跑 600 题子集 | 4,000 |
| H2 ChemCost | 每条约 60k 输入加 4k 输出，全量约 $230/遍（开缓存约 $90）；4 个全流配置 × 3 种子；消融在 350 条分层子集上 | 3,000 |
| S1 先例划分 | Test-2025 约 $63/遍；五个参照点；5 个臂 × 3 个模板种子；Val 学习流；Test-2001-2024 只用便宜模型 | 3,000 |
| S2、S3 | ChemCoTBench V1 约 $70/遍 × 12；OC20-Dense 240 个体系 | 1,800 |
| Sanity | SciBench 每遍不超过 $75，ChemBench 约 $26 | 1,000 |
| 试点、K1–K3、返工 | — | 2,500 |
| **合计** | 上限 20,000 | **约 15,300** |

- Token 总量约 50 亿，以输入为主，ChemCost 占一半以上。
- GPU 约 260 小时：开源模型 vLLM 服务约 200；RXNMapper 映射约 122 万条反应 10–30；MLIP 弛豫 35–40。
- CPU 约 600 核时：模板抽取、适用性匹配（先用子结构指纹预筛）、指纹索引。
- 学习阶段成本（探索、审计、探针）单独记账并摊入整条流；缓存命中不计为新调用。

## 11. 八周计划

| 周 | 日期 | 交付 |
|---|---|---|
| W1 | 11-25 至 12-01 | 签 RxnOptBench 与 ChemCoTBench 的数据协议；核实互审人资格，确认团队与同名投稿无作者重叠；建公开语料与覆盖度索引（RXNMapper、RDChiral、LocalTemplate、按专利去重）；harness 骨架与 token 记账；预注册；**K1** |
| W2 | 12-02 至 12-08 | 3 个 backbone 跑通全部无状态臂并缓存；S1 五个参照点；H1 在 v0.2.6 上开思考重跑直答和孪生题；H2 发布版协议基线（350 条）；**K2** |
| W3 | 12-09 至 12-15 | 校准器、Thompson、保守预算保险；试点流；不确定性触发、QuCo 式、文本密度路由三个关键基线；OC20-Dense 环境冒烟；**12-15 K3** |
| W4 | 12-16 至 12-22 | **12-16 ICLR 结果**：更新相关工作表，同名投稿若录用则把 SciBench 对比提前；12-17 前定名并人工查重；冻结方法；实现记忆类基线和 ChemAgent；便宜 backbone 全量开跑 |
| W5–W6 | 12-23 至 01-05 | 节假日，任务队列自动跑，一人值守：3 种子 × 3 顺序全量；消融；语料手术与诱饵；writer–reader；Opus 主行；催化案例；成本表 |
| W7 | 01-06 至 01-12 | 01-12 实验冻结；统计与作图；相关工作对照表；泄漏审计与许可表附录 |
| W8 | 01-13 至 01-19 | **01-14 交摘要，作者名单冻结**；写全文；内部模拟一阶段 AC 阅读 |
| W9 | 01-20 至 01-22 | 匿名代码包、AI Disclosure、Contribution Type；**01-22 投稿**，随后挂 arXiv |

人力按 3 个全职加催化方向 0.5 人计。优先级：S1 与 H1 > H2 > 催化案例 > S2。人手不够时先砍 S2，催化案例缩到 120 个体系放附录。

## 12. 与最接近工作的区分

| 工作 | 它做了什么 | 我们的区别 |
|---|---|---|
| 同名 ICLR 2027 投稿（UR，12-16 出结果） | 同模型双流一致做门，TF-IDF top-3 跨题记忆；没有外部检索、工具和化学 oracle；跨题记忆 3/4 掉分；token 匹配后只剩 +0.3~+1.7 | 我们决定的是用不用、用哪个来源；信号是来源侧覆盖度；保险保证不劣于无记忆；留出放在化学族上。SciBench-chem 按其协议比较，并把它的双流一致做成触发基线 |
| ChemAgent（ICLR 2025，T3） | 文本嵌入加相似度阈值的三类记忆，合计 +2.2；头号错误是"相似但关键条件不同" | 层级键和硬条件标签针对这个错误；阈值是从验证结果校准出来的盈亏点，不是手设的余弦阈值 |
| 上海 AI Lab 下一步（推断）：学习先例选择，或在 RxnOptBench 上发 agent | 握有语料、MCP、oracle 诊断 | 我们回答何时不检索、自身经验与外部如何仲裁、成本前沿、校准器跨族迁移，且用公开语料 clean-room 复现。对方发布更强的检索器时，把它接成一个臂，盈亏点框架不变 |
| Self-RAG、Eigen-Agent、AdaMEM、BudgetMem、InfoReasoner、IGPO/TIPS | 模型侧信号，或训练出来的检索策略 | 不训练、零 token、来源侧、能预测"有害"；全部作基线 |
| QuCo-RAG（A） | 用预训练语料的实体频次触发 | 它相当于我们的 ψ 一项；我们加上检索来源侧的层级覆盖和符号 |
| SkillOpt、ProcMEM、TRUST 等门控记忆 | 决定写什么 | 我们决定用什么；写入只用确定性验证，不把门控当贡献 |
| E2A（UR）、MolMem（A）、RetrOrchestrator（T3） | 每个 run 路由一次；停滞才检索；训练期学单步模型路由 | 逐题、测试期、横跨直答、记忆、检索、查库、计算 |
| ChemCensor（T3） | 用先例级别评价输出的可信度，许可禁止进循环 | 我们用覆盖度在作答前做决策，clean-room 自建，不读其仓库 |
| Memento 2、MemCon | 覆盖半径界没有实验；bandit 控制器没有真界 | 化学度量下可检验的小结果 |

## 13. 风险与退路

| 风险 | 应对 |
|---|---|
| 被看成"带化学特征的 contextual bandit" | 第 1 页先放实测的符号翻转；文本密度替换和语料手术进正文；给出命题 1–3 |
| RxnOptBench 上外部覆盖很薄（题源是新方法学论文），H1b 增益接近 0 | H1a 不依赖外部语料；H1b 的主张改为"同精度下成本更低、不被总是检索伤害"；ChemCost 承担成本叙事 |
| 开思考重跑后 RxnOptBench 余量变小 | 第 2 周即知。MC_single 选项少、Score 被压缩，按 V 的建议报相对随机的增益；余量不足时以 MC_all 和 FIB Strict 为主指标 |
| 结构化经验不胜过最小 RAG | 把最小 RAG 记忆也接成一个臂；论点是"覆盖度告诉你任何记忆何时有用" |
| 可部署覆盖度预测不了符号（K1） | 第 1 周就暴露，损失不到 150 美元 |
| ChemCost 被认为是采购任务，或发布版协议下已饱和（前沿 CTA@25 超过 85%） | 降为 secondary，把 ChemCoTBench V1 反应四类升上来 |
| 上海 AI Lab 抢先 | 每两周查其 GitHub 组织与 arXiv；把对方方法接成臂；01-22 后挂 arXiv |
| 在线反馈被质疑为泄漏 | 远留出族上冻结状态、无反馈；同论文的题不跨 episode；附泄漏审计 |
| 强 backbone 上增益消失 | 预测 2 本来就说盈亏点会升高；报告增益对模型强度的曲线 |
| UMA 权重受限 | 用 ORB-v3（Apache-2.0）或 MACE-MP 的 MIT 版 |

**主结果为负时论文变成什么**：Contribution Type 改为 Negative Results，题目类似 "When Does Retrieval Help Chemistry LLMs? A Coverage-Resolved Study"。内容是：在公开语料上复现并延伸符号翻转；给出 4 个任务族 × 4 个 backbone 的覆盖度–增益图；量出分种子 oracle 的路由余量，以及现有触发器各恢复多少；发布 clean-room 覆盖度索引和臂结果缓存。K1 通过而 K3 不通过时，这篇仍然能写。K1 都不通过，就把覆盖度索引交给验证阶梯或学习检索键的方案当组件。

## 14. 与催化母项目的衔接

催化以 **case study** 进入：正文半页，细节在附录；第 3 周末环境没跑通就只留附录。

- **任务**：OC20-Dense 池模式。每个体系是（吸附物, 体相, 晶面）及约 86 个带 DFT 能量的枚举构型，agent 用预算 B∈{1,2,4,8} 次"付费 DFT 查询"找全局最低；成功定义沿用 AdsorbML 的 0.1 eV。禁止访问 targets 文件。
- **同一个机制，换一套层级**：臂为 s_E（在已验证体系上拟合的位点偏好与标度关系，带适用域和残差）、s_C1（MLIP 弛豫，ORB-v3）、s_C2（DFT 查询）。覆盖度是已验证体系在吸附物 ≺ 元素组 ≺ 晶面位点上的核密度，再加 MLIP 的域覆盖（Fe/Co/Ni 与氧化物标为域外）。
- **流与留出**：ID → OOD-ads → OOD-cat → OOD-both，后两者冻结后测试；取 240 个体系，每个划分 60 个。
- **指标与基线**：success@B；等成功率下省掉的 DFT 查询数；对比 random、启发式枚举、MLIP 排序加 top-k DFT、固定阶梯。参照值是 ML-only 的 UMA-M-1.1 72.25% 和混合方案 87.36%。
- **局限**：协议是自建的，不是 T3；池模式比自由放置简单；OC20 是非自旋极化 RPBE；MLIP 训练集是否覆盖这些构型需先核实。
- **对母项目的用处**：平台每天都在做同一个决策：信文献先例、查自己的计算与实验记录、跑 MLIP、上 DFT，还是做实验。校准器可以直接在平台已验证的记录上训练，输出"这一类表面和吸附物上，哪个来源过了盈亏点"。论文不依赖湿实验。

## 15. 论文命名建议

1. **Coverage Break-Even Routing: Learning When Chemical Precedent Helps, Hurts, or Is Unnecessary**（首选）
2. Know Before You Retrieve: Transformation-Level Coverage Predicts the Sign of Retrieval Gain in Chemistry Agents
3. The Precedent Break-Even: Experience-Calibrated Source Routing for Frozen-LLM Chemistry Agents

三个名字都不含 harness 和 self-evolving。定名前须人工查重（OpenReview、arXiv、GitHub、Google Scholar），本文没有替团队做这一步。
