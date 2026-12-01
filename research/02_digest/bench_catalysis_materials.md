# A5 催化 / 表面化学 / 材料 benchmark 与催化 LLM-agent 工作：digest

来源：`01_raw_nobio/bench_catalysis_materials.md`（checker 已就地修正）与 `.summary.md`。未做任何新检索。

## 一句话结论

截至 2026-11-25，还没有"多任务、有 DFT/实验真值、带 oracle 预算"的标准化 agentic 催化 benchmark。三大会主会上的 LLM 催化论文只有 ChemReasoner、OSDA Agent、CatalystBench 三篇，其中 CatalystBench 是静态 benchmark。ChemHarness 能占的位置有四块：预算化的催化原生 benchmark 套件，物理类型化的定量"定律记忆"，跨任务学习曲线，以及 DFT 核验的评测。必须正面处理两个撞车风险：MatHarness（名称和框架）与 PiEvo 系列（原理演化）。

## 关键事实

- **OC20-Dense / AdsorbML**（npj Comput. Mater. 2023，J）：约 1,000 个体系、85,658 个构型，全部有 DFT 弛豫能量。ML-only 成功率：UMA-M-1.1 72.25%，UMA-S-1.2 66.19%，EqV2 60.80%；加 DFT 单点后达 87.36%，加速约 2000x。可据此做零 DFT 成本、按 DFT 精确计分的 pool 模式预算搜索，目前没人做过。
- **UMA**（NeurIPS 2025 spotlight，T3）：UMA-S-1.2 在单张 H100 上 100 原子 53 steps/s，Nitro（fairchem changelog，Oct 2026）更快。`oc20` task 非自旋极化（spin multiplicity 0）。权重 gated，带地域和可接受使用限制。
- **OC20NEB / CatTSunami**（ACS Catal. 2025，J）：932 条 DFT NEB。MLIP 91% 落在 0.1 eV 内，加速 28x；整张网络（61 个中间体、174 个反应）用 12 GPU-days，DFT 需 52 GPU-years。目前没有 LLM agent 用过它。
- **OCx24**（arXiv 2024，P）：572 个样品、441 个 GDE、179 个实验目标；描述符覆盖 19,406 种材料 × 6 种吸附物。HER LOCO R² 0.59，CO2RR 更弱。是唯一公开的"实验 + 描述符"催化数据集。
- **MADE**（ICML 2026，T3）：预算 B=50，指标 AF/EF，oracle 为 orb-v3。GPT-5.1 ReAct orchestrator AF 5.4 / EF 6.0，AF 不及非 LLM 的 Chemeleon+MLIP ranking（6.4）。只覆盖 bulk 稳定性。
- **ChemReasoner**（ICML 2024，T3）：145 条 query，用 GemNet-dT 奖励计分，没有真值。GPT-4 Planner 得 2.36 / 4.15 / 0.01，CoT 为 0.37 / 2.08 / −0.62。在 CO2-Conversion 上，两种 backbone 都是 Expert 胜过 Planner；作者承认 DFT 与 GNN 奖励"在部分情况下显著分歧"。
- **CatalystBench**（ICLR 2026 poster，T3，评分 4/6/6/8）：8 个任务、26,911 个样本。GPT-4.1 ME 0.98（已饱和），AP R² 0.61；fine-tuned 7B 的 CatalystLLM AP R² 0.81。QA 由 GPT-4o 生成，偏 CO2RR；状态为"will release"。
- **AdsMind**（arXiv Jun 2026，P）：AA20 上 SR 100%，OCD-GMAE62 上 98.8%，每例 4.11 / 4.67 次 MLFF 弛豫。其 VASP 审计发现 Adsorb-Agent（Digital Discovery 2026，J；SR 83.7%）输出的吸附能有符号错误。以 MLIP 为参照时，单体系吸附搜索已接近饱和。
- **Catalyst-Agent**（arXiv 2026，P）：每个成功材料需 1.40–3.41 次 trial，随机筛选成功率为 13.3% / 16.7% / 0%，没有 BO 对比。**MASTER**（npj Comput. Mater. 2026，J）：4 个目标窗口，模拟次数最多减少 90%。
- **HEAgent**（AI4Mat-NeurIPS-2026，W）：等提案预算下 +21% vs BO、+62% vs random；在 10 次重复中 7 次恢复最佳 IrPdPtRhRu 组成，基线为 0 次。是唯一设了等预算 BO 基线的催化 agent，但只有一个任务族。
- **PiEvo**（ICML 2026，T3）：SQ 最高 93.15%，比 PiFlow 高 29.7–31.1%，收敛步数少 83.3%。**Triage-PiEvo**（ICLR 2027 投稿，UR）：+7.5–11.8%，用 1/3 预算达到满预算质量。**CoEvolve**（UR）：66.5% vs 57.0%。三者都只用 surrogate 非催化任务。
- **材料记忆检索线**：LLEMA（ICLR 2026，T3）；TRACE（UR）hit rate 25.96% vs 18.13%；C4（UR）448.33 vs 105.67；材料 agent 记忆预印本（P）把 GPT-5.2 成功率提高到接近两倍。全部不涉及催化。
- **MatHarness**（AI4Mat-NeurIPS-2026，W）：自称"agent harness"，有技能、持久 artifact 和演化的心智模型。只有一个 Cu–Zn 案例（50 次 DFT、171 次 MLIP、约 10³ GPU-h），没有 benchmark。
- **CataPath**（ICLR 2027 投稿，UR）：MCTS + 专家偏好奖励。匹配预算下增益 +0.03，审稿人评为"modest"；只有案例级 DFT 和一个合成的 Cu–Sn 设计。
- **AQCat25**（arXiv 2025，P）：13.5M 个自旋极化/高保真 DFT 单点，CC-BY-NC-SA 且 gated。它说明 Fe/Co/Ni 上存在 oracle 保真度缺口。

## 对 ChemHarness 的直接启示

**可当核心指标的 bench**
- OC20-Dense pool 模式 success@budget，任务流按 ID → OOD-ads → OOD-cat → OOD-both 排列。
- MASTER 式目标窗口发现：有限候选集，E_ads 取自 OCx24 / OC20 的表值，答案按构造精确。
- OC20NEB 势垒估计。
- OCx24 LOCO 实验排序（sim-to-real）。
- 整体格式沿用 MADE：B、AF/EF、标准误。
- 只作辅助：CatalystBench（知识/检索探针）、CataTQA。不作主指标：AA20、OCD-GMAE62、Matbench Discovery（均已饱和）。

**化学特有的算法切入点**
- 定量定律记忆：scaling 关系 ΔE(AH_x)≈γΔE(A)+ξ、BEP 关系 E_a≈αΔE+β、OH/OOH 约 3.2 eV 的差值、火山图/CHE。每条带有效域和残差，可用来替代 oracle 调用，被反驳时退役。
- 跨反应迁移（HER→ORR→CO2RR）与跨表面族迁移（金属→氧化物，经 `oc22`）。
- oracle 域感知：遇到 Fe/Co/Ni、氧化物、溶剂化界面时切换到 `oc22` / `oc25` / DFT 单点；只在 MLIP 与定律预测不一致时调用 DFT。
- 用 OOD-cat、Alexandria 假想材料和 LOCO 区分"背诵"（如 Pt-for-HER）与推理。
- 成本核算同时计 GPU 秒与 LLM token。按报告估算：一次 UMA-S-1.2 弛豫 ≤6 s，一次 100 个 placement 的搜索 ≤10 GPU-min，而一次 DFT 弛豫要数百到数千 CPU-h。因此"省下的 oracle 调用数"是可信的 headline。

**可借鉴的机制**
- Catalyst-Agent 的 MCP 工具链（OPTIMADE→slab→AdsorbML-UMA）可直接当环境；near-miss 修改策略。
- AdsMind 的 schema validator 和 "Chemical Slip" 诊断。
- TRACE 的 edit→Δproperty 转移记忆。
- Triage-PiEvo 的"验证后才接纳、被反驳即撤回"门控。
- RiskTriage 的 TRUST/TEST/DROP 风险校准。
- E2A 把内部经验与外部检索结合的做法。

**必须比较的 baseline**：random、启发式枚举、AdsorbML、AdsorbDiff/AdsorbSample、BO、LLEMA 式记忆、Adsorb-Agent、AdsMind 式闭环、ChemReasoner、PiEvo/Triage-PiEvo（或忠实复现）。生成预算和评估预算都要匹配，并加入开源 backbone。

**威胁与撞车**
- MatHarness：名称与 harness 理念都重合。
- PiEvo 系列：在"定律记忆"上最接近。
- CataPath 已在 ICLR 2027 评审中。
- HEAgent、RiskTriage 等 AI4Mat workshop 论文可能扩展后投 ICML 2027。
- MatGym（含 memory study）与 ReaXplore（持久反应网络记忆）。
- 2026 年催化 agent 预印本几乎每月一篇，时间窗口很短。

## 缺口

1. **缺标准化的多任务、有真值、带预算的催化 agent benchmark**：每篇论文自建 3–145 个任务；HEAgent 只覆盖一个任务族。
2. **催化任务流上的学习曲线从未测过**：MatHarness 只是单次 campaign，ReaXplore 做的是分子体系，且只报告了一次 recipe 迁移。
3. **缺定量、可替代 oracle、能跨任务迁移的定律记忆**：PiEvo 系列存的是文本原则 + 标量信念，只在任务内使用，且都在 surrogate 任务上。
4. **OCx24 上没有 LLM agent**：只有非 agent 的 RiskTriage 与 Sim2Real。
5. **表面势垒/反应网络没有 agent 碰过**：OC20NEB 没有 LLM 用户。
6. **很少报告 DFT 核验的成功率**：AdsMind 的审计、ChemReasoner 的 GNN/DFT 分歧都是证据；UMA-M 在 ML-only 设置下仍有 28% 失败。
7. **oracle 保真度问题未处理**：AQCat25 显示 `oc20` 不覆盖自旋极化。
8. **没有研究把 benchmark 分数与实验结果对齐**：AI4Mat position paper 考察了 14 个 benchmark/campaign，没有找到这种配对；OCx24 可以做回溯检验。
9. **命名与框架撞车**：MatHarness 已占用"harness"叙事。论文必须以对方缺少的东西开篇：benchmark、匹配预算的基线、跨任务学习曲线、定量定律记忆。
10. **待决的设计问题**（summary 的 open questions）：
    - 是否以 UMA 为主 oracle（受许可证限制），还是改用 Orb-v3、MACE 或 SevenNet；
    - 只用 pool 模式能否说服 ML 审稿人，是否还需加自由放置 + DFT 单点子集；
    - 任务族怎样从 ID 到 OOD 排序。

## 存疑与未核实

- CRESt（据信为 2025 Nature）、DigCat、Masgent 都未核实或未找到；2026 年 OpenReview 之外的期刊覆盖偏薄。
- 以下只核实了标题：CatMaster、Q-CatNet、AutoDFT、AdsGT、AdsorbRL、TM-complex barriers；KinFormer 与 ChemAgent 也只是 "verified title"。
- 以下数字 checker 未复核：OSDA Agent 的 validity（1.000 vs 0.440/0.471）、MXene benchmark；ORB/MatterSim 的许可证凭记忆。BO-ICL 的期刊 venue 未核实。
- 每次调用成本（≤6 s/次弛豫、≤10 GPU-min/100 个 placement、NEB 数分钟）是估算值；scaling/BEP/d-band 等经典文献引自领域知识，未重新查证。
- 以下结果为自报或缺数字：Catalyst-Agent、VASPilot、HEA-RAG 为自报；LABO 摘要无数字；HEAgent 的活性模型细节不在摘要中；AdsorbSample 写的是"claimed"。
- ZeoSyn 和 SAC 合成协议的 Nat. Commun. 论文未核实；CatalystBench 的 CO2RR FE 来源只确认了引用链接。
- **报告与 summary 的不一致**：
  - (a) summary 置信度为 "medium"，报告审计结论为 "medium-high"。
  - (b) 报告称 catalog 从 82 行增至 108 行，但 nobio 版表格实际只有 105 行。PiEvo、Principia 计入了 26 项新增，却没有表格行，只出现在 Note 16。差额也可能来自去 bio 过滤，这一点是推测。
  - (c) summary 的 open questions 仍列着 OC25 ID 与 CatTSunami venue，但 checker 已解决这两项。
  - (d) Adsorb-Agent SR 在 catalog 中为 83.7%，audit log 中为 84%（摘要取整）。
  - (e) summary 称"T3 LLM-agent catalysis papers 只有三篇"，其中 CatalystBench 是静态 benchmark，并非 agent。
  - (f) TL;DR 编号跳过了第 8 条。
