# A 补遗（其他顶会组）：ACL / EMNLP / NAACL / AAAI / IJCAI / KDD / COLM，2024–2026

审计日期：2026-11-25。范围：只看化学，以及含化学子集的全科学基准。生物、药物发现、蛋白/配体、毒性、危险物质类条目只计数，不展开。
机器可读版本：`A_addendum_other_a.json`（45 行，字段与 02_digest 的 rows 文件一致，已验证可解析）。

## 结论先行

- 全量扫描了 21 个会议-年份的主会录用列表，共 42,817 个标题。筛出与化学相关、提出或核心使用数据集/基准/评测环境的条目 83 个：38 个已在目录里，45 个缺失。另有 29 个越界条目（生物、药物、毒性等），只计数。
- 缺失的 45 个里没有一个能当 ICML 头条指标。主要是材料信息抽取、材料或科学多模态问答、含小化学子集的全科学集，以及纯 ML 的材料数据集。本组会议里真正有头条潜力的化学基准，目录已经收了，比如 ChemReason-Bench、ChemEval2、MolQuest、NMRGym、ReactBench、RxnExBench、ChemRAG-Bench、AutoMat。
- 缺失项里最值得补进设计的有六个，都是辅助用途：
  - RetroOOD：显式 OOD 切分，用来测经验迁移。
  - STEPS：化学组合泛化。
  - MolRepBench：表示路由。
  - VerifyBench（AAAI 2026）：校准化学答案判定器。
  - ZeoAgent 设置与 CITE：催化案例。
  - "In-Context Examples Suppress Scientific Knowledge Recall"（COLM 2026）：经验记忆的反例对照。
- 目录里有 11 条的 venue 已经过时（10 条 benchmarks、1 条 methods），见第 (e) 节，建议回写。

## (a) 覆盖范围与列表来源

| 会议-年份 | 主会标题数 | 来源 | 摘要 | 备注 |
|---|---|---|---|---|
| ACL 2024 | 1,999 | 缓存的 ACL Anthology 活动页 (acl_acl-2024.html) | 有（约 98%） | long 864、short 76、Findings 975、demo 38、SRW 46；各卷最大编号等于条目数，列表完整 |
| ACL 2025 | 3,345 | 缓存的 Anthology (acl_acl-2025.html) | 有 | 含 industry 109 |
| ACL 2026 | 4,807 | 缓存的 Anthology (acl_acl-2026.html) | 有 | long 2,222、Findings 2,163 |
| EMNLP 2024 | 2,444 | 缓存的 Anthology (acl_emnlp-2024.html) | 有 | main 1,268、Findings 1,003 |
| EMNLP 2025 | 3,484 | 缓存的 Anthology (acl_emnlp-2025.html) | 有 | main 1,809、Findings 1,405 |
| EMNLP 2026 | 5,534 | 上一会话缓存的 Anthology (a8a/acl/emnlp-2026.html) | 有 | main 2,704、Findings 2,478 |
| NAACL 2024 | 952 | 本轮下载 aclanthology.org/events/naacl-2024 | 有 | 原缓存没有，已补 |
| NAACL 2025 | 1,370 | 缓存的 Anthology (acl_naacl-2025.html) | 有 | |
| NAACL 2026 | — | — | — | 不存在：Anthology 的 NAACL venue 页只列到 2025，缓存的 naacl-2026 是 404 |
| AAAI 2024 / 2025 / 2026 | 2,867 / 3,485 / 4,914 | OpenAlex，source S4210191458（AAAI Proceedings），按 page 翻页 | 全部有 | ojs.aaai.org 与 DBLP 都返回 Anubis 机器人校验，没有绕过；含 IAAI、EAAI、学生摘要、demo 等全部轨道 |
| IJCAI 2024 / 2025 / 2026 | 1,048 / 1,280 / 974 | ijcai.org/proceedings/{年} | 仅标题；候选逐篇抓了详情页摘要 | 2026 年最大编号 1004，有 30 个编号空缺（可能撤稿） |
| KDD 2024 | 562 | kdd.org/kdd2024 的 research（411）与 ADS（151）论文页 | 仅标题 | |
| KDD 2025 | 771 | kdd.org/kdd2025 的 research（552，含 Feb/Aug 两期）、ADS（155）、D&B（64） | 仅标题 | |
| KDD 2026 | 1,408 | kdd2026.kdd.org/papers（页内嵌 JSON，两期合并去重） | 仅标题 | research 785、ADS 186、D&B 182、AI for Sciences 238、Blue Sky 17 |
| COLM 2024 / 2025 / 2026 | 299 / 418 / 856 | colmweb.org/2024、/2025 与 colm.cc/Conferences/2026 的 AcceptedPapers | 仅标题 | OpenReview API 与 forum 页都要浏览器校验，没有绕过 |

方法：
1. 词表初筛。化学强词（chemi、molecul、retrosynth、catalys、NMR、crystal、polymer、DFT、electrolyte、zeolite、MOF、SMILES、IUPAC、perovskite、spectroscop、reaction、material 等）命中标题，或在摘要命中两次以上，得到 1,608 个候选。
2. 补一轮全科学基准的检查：标题含 science/STEM/olympiad/discovery/lab/research 加 benchmark 类词，且摘要提到 chemistry。
3. 对 IJCAI、KDD、COLM 这类只有标题的会议，再把标题含科学或基准词的条目全部人工过目。KDD 2025/2026 的 D&B 和 AI for Sciences 轨道全表人工读了一遍。
4. 人工阅读后，用 Python 加载 02_digest 中 16 个 rows 文件的 benchmarks 数组（889 条），宽松匹配名称后比对。

另外，ACL 系活动页里的 7,336 个 workshop 标题也扫过，但不算主会。唯一值得提的化学集是 ACL 2024 Language+Molecules workshop 的 L+M-24 数据集，未列入。

## (b) 缺失条目（45 个，目录 benchmarks 中没有）

relevance：core_candidate 0、secondary 22、case_study 5、avoid 18。

| 名称 | 会议 | 子领域 | 规模 / 关键数字 | 相关度 | 一句话 |
|---|---|---|---|---|---|
| OpenExp (ReactXT) | Findings ACL 2024 | 实验流程 | 反应→分步操作；规模未给 | secondary | 程序性经验记忆的检验，缺自动评分 |
| SceMQA | ACL 2024 short | 全科学 | 最强 MLLM 50–60% | secondary | 含化学的大学入学多模态题 |
| ActionIE dataset | ACL 2024 | 实验流程 | 合成动作→Python | avoid | 偏 IE |
| PNC sample-list extraction | Findings ACL 2024 | 材料 | 全文 PNC 样本抽取 | avoid | LLM 抽不全，偏 IE |
| MPEA / silicate-diffusion IE case study | Findings ACL 2024 | 材料 | GPT-4 复现两个数据集 | avoid | 误差分析而非基准 |
| MatVQA | Findings ACL 2026 | 材料 | 1,672 题、4 类 SPP 任务、19 个 MLLM | secondary | 材料图像推理，未饱和 |
| CITE | ACL 2026 | 催化 | 438K 节点、1.2M 边 | case_study | 催化材料文献异构图，可作检索底座 |
| OMIBench | ACL 2026 | 全科学 | Gemini-3-Pro 约 50% | secondary | 奥赛多图推理，含化学 |
| SciVQR | Findings ACL 2026 | 全科学 | 54 个子领域 | secondary | 科学多模态，化学占比小 |
| PaperMind | Findings ACL 2026 | 多模态文档 | 7 个领域、4 类任务族 | secondary | 论文级 agent 推理 |
| SciCustom | ACL 2026 | 全科学 | 在化学上做了实验 | secondary | 按知识单元造防泄漏评测集的工具 |
| SciToolBench | EMNLP 2024 | 工具使用 | 5 个领域（化学来自正文） | secondary | 工具增强科学推理 |
| MatCha | Findings EMNLP 2025 | 材料 | 1,500 题、21 个任务，人机差距大 | secondary | 表征图像，提示技巧无效 |
| STEPS | Findings EMNLP 2025 | 化学问答 | 组合式问题 | secondary | 专测化学组合泛化 |
| Perovskite-KG / Chat / Reasoning | Findings EMNLP 2025 | 材料 | KG 23,789 实体；2,217 道推理题 | case_study | 能源材料 KG 加推理 |
| MatSciNERE / PolyEE | Findings EMNLP 2025 | 材料 | F1 71.53%；尚未发布 | avoid | n 元性质 IE |
| Research-idea dataset | EMNLP 2025 | 全科学 | 5 个领域，人工评价 | avoid | 无法自动评分 |
| MolRepBench | EMNLP 2026 | 化学问答 | 9 种表示 × 8 个任务 × 16 个 LLM | secondary | 支撑表示路由技能 |
| ZeoAgent setting | Findings EMNLP 2026 | 催化 | RDKit 可解析 99.7% vs 81.7%；repair pass@5 68.3→72.0 | case_study | 校验器门控加先例检索的沸石合成 |
| POLYIE | NAACL 2024 | 材料 | 146 篇全文 | avoid | 聚合物 IE |
| MatViX | NAACL 2025 | 材料 | 324 篇全文、1,688 个 JSON | avoid | 多模态材料 IE |
| Materials hypothesis dataset | Findings NAACL 2025 | 材料 | 目标与约束→假设，LLM 评判 | secondary | 与催化剂设计同构，评分弱 |
| LaChEBI-20 | Findings NAACL 2025 | 化学问答 | ChEBI-20 改写版 | avoid | 训练数据 |
| RetroOOD | AAAI 2024 | 逆合成 | 两组 OOD 基准，+4.6% | secondary | 用来测经验迁移的分布移位协议 |
| ChemRxn-V | AAAI 2026 | 反应预测 | 视觉反应识别与产物预测 | secondary | 多模态反应辅助集 |
| Simona（流程描述数据集） | AAAI 2026 | 化工流程 | 收敛率 +31.1% | case_study | 以模拟器为校验器的化工设计 |
| VerifyBench（跨域校验器） | AAAI 2026 | 全科学 | 约 4,000 题；化学校验器准确率 96.48% | secondary | 校准答案判定器 |
| MME-SCI | AAAI 2026 | 全科学 | 1,019 题；o4-mini 化学 36.57% | secondary | 难但小 |
| OPV2D | AAAI 2026 | 材料 | 2,000 个实验 D-A 对 | case_study | 有机光伏设计 |
| MicroEvoEval | AAAI 2026 | 材料 | 4 个任务、14 个模型 | avoid | 时空代理模型 |
| MDK12-Bench | AAAI 2026 | 全科学 | 141K 实例，带跨年移位 | secondary | 借鉴其年份移位设计 |
| 3D-FuM | IJCAI 2024 | 分子表示 | 18 个算法、19 个指标 | avoid | GNN 基准 |
| ChemDual 4.4M instructions | IJCAI 2025 | 逆合成 | 440 万条指令 | avoid | 训练语料 |
| ChemKGL KG + pathway dataset | IJCAI 2026 | 反应路径 | 规模未给 | secondary | 多步路径加多向检索 |
| CHILI-3K / 100K | KDD 2024 ADS | 材料 | >183M 节点 | avoid | 纳米材料图学习 |
| BatteryLife | KDD 2025 D&B | 材料/电化学 | 16 个数据集、59 种化学体系 | avoid | 电池寿命时间序列 |
| SciHorizon | KDD 2025 D&B | 全科学 | 16 个维度、50+ LLM | secondary | 含化学的大规模评估 |
| FoodPuzzle | KDD 2025 D&B | 风味化学 | 1,766 个风味分子谱 | avoid | 离主线远 |
| UniHam | KDD 2026 D&B | 量化计算 | 100k+ 个 SOC 哈密顿量 | avoid | 电子结构代理 |
| RADII | KDD 2026 AI4Sci | 材料 | 约 75k 个纳米颗粒 | avoid | 生成尺度外推 |
| SciChart | KDD 2026 AI4Sci | 谱图 | 仅核对到标题 | secondary（待定） | 若属实可补谱图多模态缺口 |
| MegaScience / TextbookReasoning | COLM 2026 | 全科学 | 650k 道教材题，7 个学科 | secondary | 训练与防泄漏资源 |
| Latent-structure tasks (ICL suppress) | COLM 2026 | 全科学 | 60 个任务，含化学反应常数 | secondary | 上下文示例会压制公式知识 |
| EXAMS-V | ACL 2024 | 全科学 | 20,932 道题（化学来自正文） | avoid | 偏易 |
| MMMU-Pro | ACL 2025 | 全科学 | MMMU 稳健版（化学来自原 MMMU） | avoid | 化学子集小 |

## (c) 能否作自改进化学 agent 的头条基准

标准：化学原生、可自动打分、实例数够排成流、未饱和、有清晰的 ID/OOD 或时间顺序。按这个标准，缺失项里没有合格的头条，但下面几项值得在设计里用上：

1. RetroOOD（AAAI 2024）：最接近“经验迁移协议”。它有显式的两类分布移位和 rule-exact 评分，可以先在 ID 上积累经验或技能，再在 OOD 上测净收益，正好回应“记忆只是近邻检索”的质疑。弱点：面向单步模型，没有 LLM agent 基线；USPTO 衍生数据有已知偏差（EMNLP 2025 Findings 有专文批评）。建议当副协议，不当头条。
2. STEPS（Findings EMNLP 2025）与 MolRepBench（EMNLP 2026）：两者都是化学原生、可自动评分的诊断集。STEPS 测组合泛化，可以检验“子结构级记忆键”是否带来组合迁移；MolRepBench 显示没有一种表示通吃所有任务，“按任务路由表示”可以做成一个可学习、可积累的技能，适合作消融。
3. VerifyBench（AAAI 2026）：自改进 harness 的经验写入要靠判定器，这个集可以先量出化学判定器的精确率与召回率，避免把错误经验写进记忆。专用校验器在化学上准确率 96.48%，但召回偏低。
4. ZeoAgent 设置（Findings EMNLP 2026）与 CITE（ACL 2026）：都和催化直接对口。ZeoAgent 的“先例检索 + 字段级确定性校验 + 类型化错误码回传”就是一个小型的化学校验器门控闭环，可作催化案例章节的对照或复现对象；但数据与评分脚本是否开放未确认，指标是有效性而不是实验成功率。CITE 可当催化文献检索与引用图记忆的底座。
5. "In-Context Examples Suppress Scientific Knowledge Recall"（COLM 2026）：是经验记忆的反面证据。它显示把示例放进上下文会让模型少用预训练的化学公式知识。我们的检索式记忆必须拿它做负对照，例如 exemplar 记忆和 skill/规则记忆分开评。
6. MDK12-Bench（AAAI 2026）：化学题偏易，不能当指标，但它的“按年份标注加跨年移位”设计可借鉴到我们自建的流式切分。

本组会议的头条候选仍以目录已有项为准：ChemReason-Bench（ACL 2026）、ChemEval2（Findings EMNLP 2026）、MolQuest（Findings EMNLP 2026）、NMRGym（KDD 2026 D&B）、ReactBench（EMNLP 2026）、ChemRAG-Bench（COLM 2025）、AutoMat（COLM 2026）。这些该由主目录的 V_ 系列文件评估，这里不重复。

## (d) 未能核查的部分

- 访问受限，均未绕过：
  - OpenReview 的 API 与 forum 页（COLM）、ojs.aaai.org 和 DBLP（Anubis 校验）都要浏览器或机器人校验。
  - ACM DL（KDD）没有尝试访问。
  - AAAI 改用 OpenAlex（无 key、按 page 翻页）；KDD 与 COLM 的摘要改用 arXiv API 核对，所以这些行的 url 指向 DOI 或 OpenReview，但内容依据 arXiv 摘要。
  - Semantic Scholar 与 OpenAlex 的检索接口在本轮被限流。
- 找不到摘要、只核对到标题的条目：
  - 已列入表中但待定：SciChart（KDD 2026），以及 ChemKGL 的 arXiv 版（IJCAI 页面已核对）。
  - 未列入：OmniScience（KDD 2026 D&B）；"Don't Just Encode But See"（KDD 2026，可能含视觉分子数据集）；"From Outcomes to Mechanisms"（KDD 2026 D&B）；CrystalSTAR（COLM 2026）；AutoSchema（KDD 2026）。
- 化学子集来自论文正文、本轮没有复核的条目：SciToolBench、MDK12-Bench、EXAMS-V、MMMU-Pro、MegaScience。这些行的 caveats 已注明。
- 主页面未写明含化学、因而没有列入的全科学基准：InfiniteScienceGym、MAC、SciTaRC、SimulRAG（COLM）；SciExplore、MMSciCode（ACL 2026）；D3-Gym、AnaBench、SciFactCheck（EMNLP 2026）；Deep Research Arena（AAAI 2026）；JMMMU（NAACL 2025）；ProBench、Uni-MMMU；SOP-Bench、ScIRGen（地学）、Table Extraction（KDD）。
- 召回盲区：
  - IJCAI、KDD、COLM 只有标题。如果某个全科学基准的标题里既没有科学词也没有化学词，可能漏掉。
  - IJCAI 2026 列表有 30 个编号空缺。
- 目录比对不完整：任务列出的 bench_synthesis 与 chem_oracles_tools 两个 rows 文件在 02_digest 中不存在，比对时没有覆盖。表中个别条目可能已在这两个尚未生成的文件里。
- 只计数、未展开的越界条目共 29 个：MuMOInstruct、C-MuMOInstruct、ToxReason、MolSafeEval、CheST、TIGER、MetaBench、韩语化学毒性 agent、MMAI Gym、Vina 先导优化集、UniD3、Breaking Bad Molecules、CA-DEL、SAASBench、MicrobeQuest、生物知识发现动态基准、BioFlowBench、SciHorizon-Gene、生物数据库策展 agent 基准、蛋白建模基准、scTranslation、TACK、MHC-II 表位、OPBench、ComputAgeBench、TruthHypo、PharmaQA、COLM 2024 生物医学假设评估、SeedBench。

## (e) 目录已有条目的 venue 更正（建议回写 02_digest）

| 目录名称 | 目录现记 venue | 实际（本轮核对） |
|---|---|---|
| ZSEE | ACL ARR 2026 January submission | Findings of NAACL 2024（2024.findings-naacl.116） |
| NMRGym | CoRR 2026 (P) | KDD 2026 Datasets and Benchmarks |
| MatSciBench | arXiv；ICLR 2026 desk-rejected | KDD 2026 AI for Sciences |
| ChemTable | arXiv；ICLR 2026 rejected | KDD 2026 AI for Sciences |
| SCIPRM70K / Sci-PRM | 仅 GitHub | KDD 2026 AI for Sciences（arXiv 2606.04579） |
| SpectrumBench (SpectrumWorld) | None | KDD 2026 AI for Sciences |
| Chem-R（methods） | ICLR 2026 rejected，venue 未核 | KDD 2026 AI for Sciences |
| 'LLMs as Lab Engineers'（ChemBench 分析化学） | ACL ARR Oct 2025 submission | Findings of ACL 2026（2026.findings-acl.2015） |
| MolQuest | None | Findings of EMNLP 2026（2026.findings-emnlp.196） |
| MoleculeQA | None | Findings of EMNLP 2024（2024.findings-emnlp.216） |
| AskChem-Bench | Preprint Jul 2026 | 系统随 EMNLP 2026 System Demos 发表（2026.emnlp-demos.69） |
| SciEval / ResearchBench / ScienceArena / StudyBench / GPQA 等 | 已正确 | 无需改 |
