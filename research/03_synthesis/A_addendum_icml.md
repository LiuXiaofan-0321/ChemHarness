# A 补遗：ICML 主会 2023–2026 化学基准漏收审计

审计日期：2026-11-25。机器可读的漏收条目见 `A_addendum_icml.json`（16 条，字段与 `02_digest/*.rows.json` 一致，另加 `verification` 字段）。

**结论先行**：已扫完 ICML 2023–2026 四年的完整录用列表，共 14,466 篇（每篇都有标题和摘要）。找到与化学相关的数据集、基准或评测环境 38 项，其中 22 项已在目录中，**16 项漏收**。漏收项多为三类：
- 含化学子集的全科学或通用推理基准，如 R-Bench、LongCoT、REL、SciVideoBench；
- 小型 ML 材料数据集；
- 方法论文附带的评测套件。

**没有一项漏收项足以替换现有的主指标候选**。最值得补进次要指标池的是 LongCoT 化学域和 REL-C。

---

## (a) 覆盖的会议年份与列表来源

| 年份 | 来源（官方） | 去重后录用数 | 摘要 | 备注 |
|---|---|---|---|---|
| ICML 2023 | `icml.cc/static/virtual/data/icml-2023-orals-posters.json`（本次下载） | 1,865 | 全部有 | Oral 与 Poster 重复条目已按 Poster 去重 |
| ICML 2024 | 同上，2024 版（本次下载） | 2,634 | 全部有 | 与缓存的 `icml.cc_virtual_2024_papers.html` 中 poster 数（2,634）一致 |
| ICML 2025 | 同上，2025 版（本次下载） | 3,339 | 全部有 | 与缓存 html 中 3,339 篇一致 |
| ICML 2026 | 缓存 `a8a/icml-2026-orals-posters.json`（本次重新下载，大小一致） | 6,628 | JSON 不含摘要，于是逐篇抓取 `icml.cc/virtual/2026/poster/<id>` 页面解析，6,628/6,628 篇都拿到了摘要 | 含 Position 论文 |

- **OpenReview API v2 未使用**：`api2.openreview.net` 对本会话返回 403 人机验证。我没有尝试绕过，录用状态改以 ICML 官方 virtual 站点为准。
- **逐条核实**：16 条漏收项都在 ICML 官方 poster 页或 miniconf 摘要上核实过。其中 13 条另外读了 arXiv 摘要或 HTML 全文，用来确认规模、得分和可用性。NanoAssemblyGym、VisionED、EduFrameTrap 只核实了 ICML poster 页。
- **筛选流程**：
  1. 用宽口径化学词表（chem/molecul/retrosynth/catal/spectr/NMR/crystal/polymer/DFT/electrolyte/battery/adsorp/zeolite/MOF/SMILES/lab/interatomic 等，加 science benchmark、olympiad、STEM 等全科学词）扫描标题、摘要和 topic 字段。
  2. 按“化学词 × 引入数据集/基准的句式”分为 A/B/C 三层。2023–2025 年共 430 篇，2026 年共 688 篇。
  3. 再对“LLM/agent 基准但摘要只提一次化学”的论文做弱信号补扫：2023–2025 年 62 篇，2026 年 127 篇。
  4. 逐篇人工阅读。
- **收录口径**：只收把数据集、基准、环境或评测协议作为贡献点的论文，包括含化学子集的全科学基准。仅在既有基准上报告结果的方法论文不计入。这类论文例如：
  - StructChem（用 SciBench）；
  - LLM-Syn-Planner（用 Retro*-190）；
  - MARASON、FRIGID（用 MassSpecGym）；
  - AdsorbDiff、CatFlow（用 OC20 / OC20-Dense）；
  - MORetro*、Retro-Expert、LatentChem、PLaID++、eSEN，以及 "The dark side of the forces"（纯分析）。
- **与目录比对**：
  - 指定的 18 个 rows 文件中，`bench_synthesis.rows.json` 和 `chem_oracles_tools.rows.json` 不存在。因此另外与 `03_synthesis/A_benchmark_catalog.json` 比对：它合并了 16 个 rows 文件，并为这两个缺失主题手工补了条目，共 447 条。
  - 匹配时忽略大小写、连字符和版本号，并检查别名。凡是只在其他行的说明文字里被提到、而不是作为 benchmark 行出现的（例如 SGA 只出现在方法表里），都按“漏收”处理。

### 已在目录中的 ICML 化学或全科学基准（22 项，不重复列出）

| 年份 | 条目 |
|---|---|
| 2023 | RetroBench (FusionRetro) |
| 2024 | SciBench、ChemReasoner |
| 2025 | EMMA、LLM-SRBench |
| 2026 | AtomWorld、MADE、CREED/ChemCensor、SciAgentGym/SciAgentBench、BSCT、STEM2Mat-Bench、LabBuilder、SafeLab、SciNet、FIRE-Bench、CauSciBench、SciReas/KRUX、XDomainBench、SciPredict、TOMATO-Star、PiEvo task suite、SimulCost |

**元数据修正**：`02_digest/new_2026_accepted.rows.json` 中的 "Retrobench" 一行 venue 和 url 都是 null。它实际是 FusionRetro 的 RetroBench（ICML 2023，https://icml.cc/virtual/2023/poster/24971；USPTO-full 路线数据，train/val/test = 46,458 / 5,803 / 5,838；FusionRetro 的 Retro* top-1 精确匹配为 37.5%）。合并后的 `A_benchmark_catalog.json` 已有正确的 venue，只需同步 digest 行。

---

## (b) 漏收条目（16 项）

| # | 名称 | 年份 | 子领域 / 形式 | 规模 | 最佳结果（原文） | 可用性 | 相关性 | 理由 |
|---|---|---|---|---|---|---|---|---|
| 1 | Bias-reduced evaluation protocol for molecular optimization（IBM Tokyo） | 2023 | design_opt / 协议 | 无新数据 | — | unknown | secondary | 用代理 oracle 报告设计任务提升时，需要按此文做偏差校正 |
| 2 | GMTNet crystal-tensor dataset | 2024 | materials / 数值 | 2/3/4 阶张量（介电、压电、弹性），条目数未给出 | GMTNet 最优（自报） | unknown（代码在 AIRS） | avoid | 纯 GNN 回归，无 LLM 接口 |
| 3 | Metallic-glass energy-barrier dataset (SymGNN) | 2024 | materials / 数值 | Cu-Zr MD 样本，逐原子 ARTn 能垒 | 推理时间由约 41 天降到 <1 秒 | unknown | avoid | 同上 |
| 4 | Nanomaterial Morphology Prediction dataset | 2024 | materials / 分类 | 215 次 CaCO3 湿实验合成 + SEM 图像 | GPT-4 few-shot 形貌准确率 0.81 | open | case_study | 湿实验合成条件 → 形貌，且有 LLM 基线 |
| 5 | LLM-surrogate BO pool suite（A Sober Look…） | 2024 | design_opt / 优化 campaign | 6 个池式 BO 任务（5 个在范围内：redox、溶剂化、激光、光伏 PCE、光开关） | LLM 只有经领域预训练或微调后才对 BO 有帮助 | open | secondary | 查表 oracle 便宜，可测跨 campaign 经验迁移 |
| 6 | SGA task suite | 2024 | design_opt / 优化 campaign | 8 个任务（4 个分子设计，Uni-Mol 打分） | SGA 全面最优（自报） | unknown | secondary | LLM + 模拟闭环，但 oracle 弱 |
| 7 | MotifHallu (HIGHT) | 2025 | chem_qa / 是非题 | 23,924 题，问官能团是否存在 | HIGHT 使幻觉下降约 40% | unknown | secondary | 不调用工具时的幻觉诊断探针，带 RDKit 即饱和 |
| 8 | PolyBench (PolyConf) | 2025 | materials / 生成 | 5 万余个聚合物 MD 构象 | PolyConf 最优（自报） | open | avoid | 3D 生成任务，非 agent 评测 |
| 9 | R-Bench（化学 / 化工学科） | 2025 | science_general / 单选 | 1,094 道文本题 + 665 道多模态题，108 / 83 个学科 | o1：69.0%（T）/ 53.2%（M） | open | secondary | 研究生级知识推理的次要指标 |
| 10 | NanoAssemblyGym | 2026 | lab_automation / 环境 | Gymnasium STM 分子操纵仿真 | 定性 | unknown | avoid | 低层 RL 控制环境 |
| 11 | VisionED electron-density corpus | 2026 | quantum_compchem / 预训练 | 200 万分子，1,200 万张电子密度图 | 下游最多 +27% | unknown | avoid | 预训练语料，不是基准 |
| 12 | REL（REL-C 化学部分） | 2026 | chem_qa / 结构关系推理 | C1 1,000 题、C2 1,016 题、C3 约 1,000 题；可生成、关系复杂度可控 | C1 65.7%、C2 38.1%、C3 26.0%（三家前沿模型平均） | unknown | secondary | 可程序化判分、难度可控，天然构成课程 |
| 13 | LongCoT（化学域） | 2026 | chem_qa / 长链多步 | 500 题（10 模板 × 50 实例，其中 2 个蛋白模板应剔除） | 化学域 Gemini 3 Pro 14.0%、GPT-5.2 10.2% | open | secondary | 余量大、模板化，适合检验技能积累 |
| 14 | SciVideoBench（化学学科） | 2026 | 实验视频 / 单选 | 1,000 题，来自 241 个实验视频 | Gemini-2.5-Pro 化学 61.82%；研究生 16.06% | unknown | avoid | 视频模态，偏离主线 |
| 15 | InteractScience（化学学科；上海 AI 实验室 / OpenCompass） | 2026 | science_general / 代码生成 | 150 题，其中化学 30 题 | 化学是得分较高的学科之一 | open | avoid | 考的是教学演示前端编码 |
| 16 | EduFrameTrap（Position 论文） | 2026 | science_general / 辅导对话 | 6 个学科，含化学 | 定性 | unknown | avoid | 测谄媚行为，非化学能力 |

URL 和更细的字段（scoring、headroom、stream_ready、caveats、verification）见 JSON。

---

## (c) 能否作为自我改进化学 agent 的主指标

**总体判断**：16 项里没有一项能单独作为 ICML 投稿的主指标（headline）。原因有三：
- 化学专门、可执行、带闭环的 ICML 基准（MADE、AtomWorld、CREED、SciAgentGym、PiEvo 套件、ChemReasoner 等）都已在目录中；
- 漏收的化学专门项多为不能接 LLM 的 ML 数据集（#2、#3、#8、#11）；
- 漏收的全科学项中化学只占小部分，且多为静态题（#9、#14、#15、#16）。

值得补进次要指标池的，按优先级排列如下：

1. **LongCoT 化学域（#13）**：最接近可用的主指标备选。
   - 优点：
     - 答案可程序化验证；
     - 余量极大，最强模型也只有 14%；
     - 每个模板有 50 个同构实例，天然适合检验“前几个实例沉淀的技能 / 程序能否复用到后续实例”，这正是 RSI 式经验积累要证明的。
   - 风险：LongCoT 的设计前提是不调用工具。一旦允许 RDKit，多数子题会变成程序调用，审稿人会说提升来自工具而不是自我改进。
   - 建议：同时报告“纯推理”和“工具”两种设置，并剔除 2 个蛋白模板。
2. **REL-C（#12）**：适合做受控实验，而非主指标。
   - 关系复杂度可连续调节，题目可无限采样，用规范化 SMILES 精确匹配判分。
   - 可以做“难度课程 × 经验库”的消融，例如：在低关系复杂度题上积累的经验能否迁移到高关系复杂度题。
   - 弱点与 LongCoT 相同：C1、C2 可被 RDKit 直接求解，C3（缺失异构体补全）才需要真正的组合推理。
3. **Sober-Look 分子 BO 池套件（#5）**：适合测跨 campaign 迁移。
   - 5 个在范围内的池式任务共用同一协议，oracle 是查表，成本为零。
   - 可以直接测“在 campaign k 上积累的经验 / 记忆能否让 campaign k+1 用更少评估达到同一目标”。
   - 与催化平台的闭环实验叙事一致，但规模小、BO 强基线多，只能作次要证据。
4. **Nanomaterial Morphology 数据集（#4）**：适合作案例研究。
   - 它是本轮唯一来自真实湿实验合成的条目（215 次合成条件 → 形貌，且有 GPT-4 few-shot 基线），与大项目的湿实验链路同构。
   - 可用来说明 ChemHarness 能检索文献先例来改进合成条件到产物的预测；但样本太小，不能当主指标。
5. **协议提醒（#1）**：凡是用代理 oracle 报告设计提升（如 #5、#6、PMO 类任务），都应引用此文的偏差校正。否则提升可能只是对 oracle 的过拟合，这一点容易被审稿人追问。

**对现有主指标选择的影响**：本次补遗不改变目录里已有的主指标排序。ICML 2023–2026 年间带“随时间学习”或任务流协议的化学专门 agent 基准仍然缺失，这个缺口与目录此前的判断一致。

---

## (d) 未能检查或存在的局限

- **OpenReview 未访问**：OpenReview API 返回 403 人机验证，没有读任何 OpenReview 论坛页（评审意见、补充材料）。录用状态全部以 ICML 官方 virtual 站点为准。
- **全文读得不全**：大多数条目只读了摘要和 arXiv HTML 中与数据集有关的段落。各条的 size、best_reported 以原文自报为准；可用性只依据原文声明，没有逐一打开仓库确认是否真的有数据。
- **NanoAssemblyGym、VisionED 没找到 arXiv 版本**，EduFrameTrap 只读了 ICML 页摘要，三者的规模和可用性字段多为 null。
- **全文才提化学的基准可能漏检**：如果通用推理或多模态基准只在正文里有化学子集、标题和摘要都没提，本次方法可能漏掉。已发现但没有收录的边缘项：
  - WISE（T2I，摘要只写 natural science）；
  - OpenGPT-4o-Image（化学插图属于训练数据）；
  - GooseReason / Golden Goose（科学教材 RLVR 训练数据）；
  - Adapting While Learning：摘要列出的自建数据集领域不含化学，全文未核实。
- **TutorEval 已核实不含化学**：其评测集覆盖数学、物理、计算机、环境科学、生命科学，化学只出现在训练用的 TutorChat 中，因此不收录。
- **范围外内容**：
  - ICML workshop（如 AI4Science）不在本组范围内；
  - 物理类基准不属于化学，未收录：WF-Bench（凝聚态波函数）、QEM-Bench、Gravity-Bench、UGPhysics、HiPhO 等；
  - 按本轮规则排除的生物、药物、蛋白、毒性及危险物相关条目共 18 项，只计数，不描述。
