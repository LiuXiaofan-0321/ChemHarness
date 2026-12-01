# 核查报告：retrieval_precedent 家族（以检索为中心的化学基准）

核查日期：2026-11-25。核查人：独立核查代理。只读核查：未下载任何数据压缩包或仓库代码，未执行任何仓库代码。
核查对象：
1. arXiv 2610.40249《Reaction precedents extend retrosynthetic prediction beyond training coverage》的评测集与划分（Test-2001-2024 / Test-2025、模板留出划分 S42–S44、oracle 模板限制诊断）；
2. ChemRAG-Bench（COLM 2025）；
3. RxnBench（SF-QA）与 RxnBench-Doc（FD-QA）。

方法：
- 逐一打开以下一手页面：arXiv 摘要页与 HTML 全文、COLM 2025 录用列表、GitHub 仓库 HTML 与 raw 文件（README、LICENSE、评测脚本源码、目录树、提交记录）、Hugging Face 数据集卡、HF API 元数据、HF dataset-viewer 预览行与统计接口，以及 Crossref 的 DOI 元数据。
- 对数据文件只读取预览：DianShi 测试集首行与模板划分文件首部用 HTTP Range 取前几 KB；ChemRAG 与 RxnBench-Doc 只看 dataset-viewer 的预览行。
- OpenReview（ChemRAG 的 forum 页与 API）返回人机验证页或 403，未尝试绕过。

说明：本次运行中用户的原话是“不是我们的”。因此本报告把三项基准连同 arXiv 2610.40249 都当作第三方工作（作者分别来自上海 AI Lab 等机构、UIUC/NIH、深势科技 DP Technology），不当作本项目已有的成果。

---

## 1. Reaction-precedents 论文的基准与划分（arXiv 2610.40249；DianShi-PatentRxnStep）

### 1.1 发表状态
- 只有 arXiv 预印本，v1 提交于 2026-10-29，至今没有 v2。arXiv 页面没有 comments 和 journal-ref，分类为 cs.AI，论文许可为 CC BY 4.0。https://arxiv.org/abs/2610.40249
- 作者共 20 人：Jiaxing Sun、Xuli Shen、Jiang Wu（project lead）… Lingli Ge … Yuqiang Li、Bowen Zhou、Dahua Lin、Conghui He（通讯作者）。第一单位是上海人工智能实验室，合作单位有复旦、北大、武大、中科大、上交、医科院药物所和浙大。https://arxiv.org/abs/2610.40249 ；https://arxiv.org/html/2610.40249
- 全文采用 Nature 系期刊的版式（Extended Data、Supplementary Notes），没有任何 NeurIPS/ICML/ICLR 投稿或录用信息。结论：**未经同行评审的预印本**，也不是 ML 三大会的基准。https://arxiv.org/html/2610.40249
- 竞争关系：作者中的 Lingli Ge、Jiang Wu、Yuqiang Li、Conghui He 与 RxnOptBench 的作者重叠。这个组正同时在做反应数据平台（DianShi-RxnDB）、条件优化基准和先例检索，很可能抢先发表“学习检索”的结果。https://arxiv.org/abs/2610.40249 ；https://arxiv.org/abs/2609.06703

### 1.2 数据、代码的可得性与许可（重点：oracle 上限能否复现）
- **已发布（GitHub `DianShiGroup/DianShi-RetroStepLM`）：**
  - 仓库于 2026-10-22 创建，只有一次提交，即 2026-11-02 的 “Initial commit”；没有 release 和 tag；LICENSE 为 Apache-2.0。https://github.com/DianShiGroup/DianShi-RetroStepLM ；https://github.com/DianShiGroup/DianShi-RetroStepLM/commits/master ；https://raw.githubusercontent.com/DianShiGroup/DianShi-RetroStepLM/master/LICENSE
  - `datasets/DianShi-PatentRxnStep-Dataset/` 下有 4 个评测分区：Test-2001-2024、Val-2001-2024（各 3,798 条）和 Test-2025、Val-2025（各 1,886 条）；Test-2025.jsonl 约 2.16 MB。https://github.com/DianShiGroup/DianShi-RetroStepLM/tree/master/datasets/DianShi-PatentRxnStep-Dataset
  - `datasets/DianShi-PatentRxnStep-LocalTemplates/` 下有：Train-Full 的 31,855 个 LocalTemplate（只有模板字符串）；三个种子下限制训练集各保留 30,935 个模板；两个测试集合计 1,841 个模板，每个种子各有一份 retained/withheld 标注（每个种子留出 920 个）。https://github.com/DianShiGroup/DianShi-RetroStepLM/tree/master/datasets/DianShi-PatentRxnStep-LocalTemplates
  - `datasets/USPTO-50K/` 下有 train/val/test 三个划分。https://github.com/DianShiGroup/DianShi-RetroStepLM/tree/master/datasets/USPTO-50K
  - 单步推理与评测代码：`build_model_tests.py`、`vllm_beamsearch_infer.py`、`eval_retro_beam_topk.py`。https://github.com/DianShiGroup/DianShi-RetroStepLM/tree/master/src/dianshi_retrosteplm
- **已发布（HF）：**
  - 模型 `DianShiGroup/DianShi-RetroStepLM-Direct`，不带检索，Apache-2.0。https://huggingface.co/api/models?author=DianShiGroup
  - 数据集 `DianShiGroup/DianShi-RetroPlanSystem-Assets`，不 gated，card 上 license 标为 `other`。内容有：从 Train-Full 抽取的 412,027 个 RDChiral 模板及其计数（Apache-2.0）；eMolecules 库存（2,308 万条，适用 eMolecules 自身条款）；USPTO-190、Pistachio Hard 与 PatMol-150 的靶标。https://huggingface.co/datasets/DianShiGroup/DianShi-RetroPlanSystem-Assets ；https://huggingface.co/api/datasets/DianShiGroup/DianShi-RetroPlanSystem-Assets
- **未发布：**
  - **Train-Full 的 2,712,259 条反应**。它既是训练集，也是论文中“DianShi corpus”这个完整检索语料。三个 TemplateRestricted 子集和 Pre2017 子集也都没有发布。论文的 Data availability 一节只列出 4 个评测分区、PatMol-150、Train-Full 模板库和模板划分方案，并没有承诺发布 Train-Full。https://arxiv.org/html/2610.40249 （§5 Data availability）；https://github.com/DianShiGroup/DianShi-RetroStepLM/tree/master/datasets
  - 先例检索实现（ECFP 二值 flat index → Hamming top-200 → Tanimoto 重排）及其索引。
  - **RetroStepLM-RAG** 检查点。HF 上只有 Direct；README 说明随仓库发布的配置“use the model without retrieval”。https://github.com/DianShiGroup/DianShi-RetroStepLM ；https://huggingface.co/api/models?author=DianShiGroup
  - 14 个通用 LLM 的 API 调用与 prompt 拼装代码；论文只在 Supplementary Note 3 中给出 prompt 文本。https://arxiv.org/html/2610.40249 （§9.3）
  - 模板划分的生成代码。文件夹 README 只描述为“seed-specific SHA-256 ranking”。https://github.com/DianShiGroup/DianShi-RetroStepLM/tree/master/datasets/DianShi-PatentRxnStep-LocalTemplates
  - 参考反应类别标签：论文的“reference-class restriction”用到了它，但测试集行里没有这个字段（见 1.3），论文也没说类别体系从何而来。https://arxiv.org/html/2610.40249 （§4.5、§9.5）
- **上游库 DianShi-RxnDB 没有批量下载。** 只提供 Web 工作台与 MCP 服务，非商业使用免费，商业使用需另行授权；论文许可为 CC BY-NC-SA 4.0。https://arxiv.org/abs/2609.06703 ；https://arxiv.org/html/2609.06703 （§6.3）。该库覆盖 1976–2025 年，包含 Test-2025 所在的 2025 年专利，因此用 DianShi MCP 做检索可以直接查到测试答案（见陷阱）。
- **许可不一致：** 论文称数据为 CC BY 4.0（https://arxiv.org/html/2610.40249 §5），而实际发布的文件中，GitHub 仓库整体为 Apache-2.0，HF 资产卡标为 `other`（模板与 PatMol-150 为 Apache-2.0）。https://huggingface.co/datasets/DianShiGroup/DianShi-RetroPlanSystem-Assets
- **结论（任务关注点）：**
  - **划分可以复现**：测试/验证集都已公开，每条都带 LocalTemplate，三个种子的 retained/withheld 模板表也已公开。
  - **语料不能复现**：Train-Full 没有发布。
  - **oracle 设定只有规则描述**：Supplementary Table 10，没有代码，而且要求检索语料中存在带相同模板的先例反应。
  - 因此论文 Table 11 的 oracle 上限只能引用，不能原样复现。要复现，必须自建一个公开的替代语料（例如 USPTO-50K/MIT/Full 合并后约 122 万条，再用 LocalRetro 的方法抽取 LocalTemplate），并在这个替代语料上重新测出“标准检索”和“参考模板限制”两个数。论文本身已表明 USPTO 语料明显弱于 DianShi 语料：gemini-3.8-flash 在 Test-2025 上为 24.13% 对 35.74%。https://arxiv.org/html/2610.40249 （Supplementary Table 15）

### 1.3 规模、子任务、划分与化学元数据
- 规模：
  - Train-Full 有 2,712,259 条反应（1976–2024，未发布）。
  - Val/Test-2001-2024 各 3,798 条，Val/Test-2025 各 1,886 条。
  - 五个分区按标准化产物互不相交；训练候选另外排除了 USPTO-50K/Full/MIT 验证/测试集中的产物，评测候选另外排除了上述 USPTO 训练集和 RXNGraphormer 预训练语料中的产物。
  - 模板过滤：频次低于 6 的 LocalTemplate 在划分前已删除。

  https://arxiv.org/html/2610.40249 （§4.1、Supplementary Table 1、3）
- 时间划分：
  - Val/Test-2001-2024 从 2001–2024 年的记录中抽样，按年份和模板频次分层。
  - Val/Test-2025 来自 2025 年的专利，按专利类型和模板频次分层。
  - 年份取自来源专利，即公开年份。https://arxiv.org/html/2610.40249 （§4.1）
  - 预览行显示 `meta_info.year = '2025'`，但 `meta_info.date = '20211117'`，`folder_id = 'US20250154154A1-20250515'`。可见“2025”是公开年份，化学工作本身可能早得多（推断：同一专利族更早的 WO/EP 公开件中的类似物可能进入了 Train-Full）。https://raw.githubusercontent.com/DianShiGroup/DianShi-RetroStepLM/master/datasets/DianShi-PatentRxnStep-Dataset/DianShi-PatentRxnStep-Test-2025.jsonl （首行预览）
- 模板划分：
  - 种子 S42/S43/S44 各把两个测试集中约一半的不同 LocalTemplate（1,841 个中的 920 个）标为 withheld。
  - Test-2001-2024 的 retained/withheld 条数：S42 为 1,977/1,821，S43 为 1,842/1,956，S44 为 1,797/2,001。Test-2025：970/916、937/949、878/1,008。
  - 每个子集含 671/671（2001–2024）或 426/427（2025）个模板。
  - 两个种子之间有 884–918 个模板改变状态，三个种子下都被保留的只有 246 个。
  - 限制后的训练集分别保留 1,804,926、1,673,416、1,564,454 条反应。

  https://github.com/DianShiGroup/DianShi-RetroStepLM/tree/master/datasets/DianShi-PatentRxnStep-LocalTemplates ；https://arxiv.org/html/2610.40249 （Supplementary Tables 5–6）
- 每条测试记录的字段（首行预览）：`hash_id`、原子映射后的反应 `rxn_smiles_modified`、`reactants`、`products`、`localtemp_res.rxn_temp`（LocalTemplate）、`rdchiral_res.rxn_temp`（RDChiral 模板）、`synthons_smiles`、`leaving_groups`、`meta_info.{year,date,patent_type,folder_id}`。**没有反应类别字段。** https://raw.githubusercontent.com/DianShiGroup/DianShi-RetroStepLM/master/datasets/DianShi-PatentRxnStep-Dataset/DianShi-PatentRxnStep-Test-2025.jsonl （首行预览）
- 可用作记忆 key 或留出族的化学元数据：
  - 两级模板：LocalTemplate 用于定义覆盖度，RDChiral 模板更细；
  - 反应中心（可从原子映射得到）；
  - 合成子与离去基团；
  - 模板在 Train-Full 中的频次分层（论文用 1–100、101–1,000、1,001–10,000、≥10,001 四档，但每条记录的频次需要用 HF 上的 RDChiral 计数表或自行统计才能得到）；
  - 年份与专利号。

  这是本次核查的所有基准中，**唯一在条目级别同时带有可用作记忆 key 的模板标签和预设模板留出族的基准**。https://arxiv.org/html/2610.40249 （§4.2）；https://huggingface.co/datasets/DianShiGroup/DianShi-RetroPlanSystem-Assets
- 范围：任务是单步逆合成（有机反应化学），没有生物学或毒性子任务。但来源是 USPTO/EPO 专利，大量靶标是药物样分子（例如首行是带吡咯并嘧啶胺骨架的碘代反应）。这本身不是药物发现任务，但需要在论文中写明，并且不要宣称结果与药物研发有关。

### 1.4 评分
- 评分是 Top-k 完整前体集的精确匹配：用 RDKit 规范化（`isomericSmiles=True`，即区分立体），组分排序后逐字比较；缺失、非法 SMILES 或只命中部分前体都算错。通用 LLM 只评 Top-1，一个目标只给一个答案。https://arxiv.org/html/2610.40249 （§4.7、§9.6 Supplementary Table 13）
- 评测脚本是完全确定的规则匹配，不用 LLM 评审：先取最后一个非空的 `<answer>` 标签；取不到时依次尝试 markdown 代码块、加粗文本、行内代码和全文，从末尾往前找第一个能解析的 SMILES。这种宽松抽取对没有打标签的输出也会给分，因此必须统一 prompt 的输出格式。https://raw.githubusercontent.com/DianShiGroup/DianShi-RetroStepLM/master/src/dianshi_retrosteplm/evaluation/eval_retro_beam_topk.py
- 局限：只与专利记录中的那一组前体比较，化学上合理的其他断键方式都算错。这是该类基准的固有偏差，不会造成评分噪声。

### 1.5 已发表数值（这些数是新论文必须超过或并列报告的）
- **微调模型 RetroStepLM-RAG（Qwen3-4B 全参数 SFT），参数固定，只把检索语料从受限语料扩展到全量：**
  - 在 withheld 模板子集上，Top-1 均值在 Test-2001-2024 从 13.0% 升到 58.0%，在 Test-2025 从 4.9% 升到 23.1%；
  - 在 retained 模板子集上略有下降（69.9→68.5、38.2→34.6）；
  - Pre2017 训练的检查点在扩展检索后，在 Test-2001-2024 上达到 70.7%（高于全量训练 Direct 的 62.0%），在 Test-2025 上达到 36.5%（全量 Direct 为 36.4%），但仍低于全量训练的 RAG 模型（72.4%、39.4%）。
  - **注意：这组数只针对微调模型，论文没有报告通用 LLM 在 withheld 模板子集上的结果。** https://arxiv.org/html/2610.40249 （§2.2、Supplementary Tables 7、9）
- **14 个通用模型（不微调，提供 5 条先例）在 Test-2025 上的 Top-1：**
  - gemini-3.8-flash：无先例 22.85，RXNGraphormer 语料 18.12，USPTO 语料 24.13，DianShi 语料 35.74；
  - deepseek-v4.1-flash：15.85 → DianShi 30.70；
  - gpt-5.6-sol：19.19 → 30.12；
  - kimi-k3：15.48 → 27.09；
  - glm-5.2：8.17 → 21.84；
  - Qwen3.5-27B：0.27 → 13.52。
  - 在 Test-2001-2024 上，gemini-3.8-flash 从 27.49 升到 69.33；在 USPTO-50K 上从 42.94 升到 70.80。
  - API 设置：temperature 0，max output 65,535，思考设置为各厂商默认。https://arxiv.org/html/2610.40249 （Supplementary Tables 12–15）
- **oracle 诊断（Supplementary Table 11，Test-2025 Top-1；数值依次为无先例 / 标准 ECFP 检索 / 参考反应类别限制 / 参考模板限制即 oracle / 匹配模板排除）：**
  - gemini-3.8-flash：22.85 / 35.74 / 46.45 / **73.49** / 19.35
  - deepseek-v4.1-flash：15.85 / 30.70 / 44.80 / **77.15** / 8.43
  - Qwen3-32B：0.00 / 11.56 / 20.62 / 34.52 / 1.27
  - Qwen3.5-27B：0.27 / 13.52 / 25.50 / 44.33 / 1.64
  - RetroStepLM-RAG：— / 39.40 / 43.11 / 50.11 / 30.01
  - Test-2001-2024 上 gemini-3.8-flash 的同一组数：27.49 / 69.33 / 73.35 / 88.34 / 37.15。
  - 作者明确说明，这些条件“privileged diagnostics rather than deployable retrieval settings”。https://arxiv.org/html/2610.40249 （§4.5、§9.5）
- 专用模型（LocalRetro、Graph2Edits、R-SMILES、EditRetro、NAG2G、ReactSeq、RXNGraphormer、RSGPT）在三个测试集上的 Top-1 都低于 gemini-3.8-flash 加 DianShi 先例。https://arxiv.org/html/2610.40249 （§2.3、§9.6）
- 人类基线：无。Agent、记忆或学习检索的结果：论文 4 周前才发布，arXiv 元数据检索只返回原文，未发现第三方结果。http://export.arxiv.org/api/query?search_query=all:%22reaction%20precedents%22

### 1.6 余量、饱和与污染
- **余量很大，而且正好落在“学会检索什么”上。** 在 Test-2025 上，前沿通用模型从标准检索到 oracle 模板限制的差距为 +37.8 pp（gemini-3.8-flash）和 +46.5 pp（deepseek-v4.1-flash）；只用参考反应类别限制也有 +10–14 pp。“恢复 oracle 余量的比例”可以直接作为指标。https://arxiv.org/html/2610.40249 （Supplementary Table 11）
- **污染：** Test-2025 只是相对 DianShi 微调模型“时间上留出”。对 2026 年的前沿 LLM（训练截止多在 2025 年之后），2025 年公开的专利不算训练截止之后的数据，论文也没有讨论通用 LLM 的污染问题。https://arxiv.org/html/2610.40249 （全文检索 contamination/cutoff 无相关讨论）
- 测试记录带有专利号（`folder_id`），能联网的 agent 可以从 Google Patents 等处查到原文，进而查到答案；DianShi-RxnDB 的 MCP 也收录了 2025 年的专利。https://arxiv.org/html/2609.06703 （§6.3）

### 1.7 任务流适配
- 建议的排序和划分：
  - 方案 A：用 Val-2001-2024 和 Val-2025（共 5,684 条，与测试集按产物不相交）作为“学习流”，允许写入记忆；用 Test 作评测。
  - 方案 B：把 Test 按 `meta_info.date` 或年份排成单一流，先 2001–2024，再 2025。
- 留出族：直接使用 S42/S43/S44 的 withheld 模板。记忆只能从 retained 模板的条目中写入；检索语料中删去所有带 withheld 模板的反应（与论文的 TemplateRestricted 设定对应，但需要在自建语料上用相同的 LocalTemplate 字符串过滤）；然后在 withheld 子集上评测。这样，三个种子正好对应“三个留出族划分”，可以与 3 个 seed 的要求对齐。https://github.com/DianShiGroup/DianShi-RetroStepLM/tree/master/datasets/DianShi-PatentRxnStep-LocalTemplates
- 泄漏风险：
  - 分区只按产物不相交，不按专利不相交。Val 与 Test 之间、Test-2001-2024 与检索语料之间，都可能有同一专利中的类似物反应。论文只在 RAG 微调时排除“同一专利可能泄露答案的记录”，推理阶段没有说明这一点。
  - 同一模板在流中反复出现是本设计有意为之（这正是要学的东西），但同专利的类似物会把收益变成近似重复的复制。
  - 因此必须按 `folder_id` 或专利族分组：同一专利的条目只能整体放在流的一侧。每个专利有多少条目我们没有统计（未下载全量文件）。https://arxiv.org/html/2610.40249 （§4.3）

### 1.8 一次完整评测的成本（粗估）
- 价格假设（每百万 tokens 的输入/输出）：Claude Opus 5.5 为 $4/$20，Sonnet 5.5 为 $2/$10，Haiku 5.5 为 $0.10/$0.50（Anthropic 价格表缓存于 2026-11-03）；Batch API 可打五折。GPT 和 Gemini 的价格未核实。
- 直接作答（5 条先例，约 1.5k 输入 + 约 3k 输出，含思考）：
  - Test-2025（1,886 条）：Opus 约 $125，Sonnet 约 $63，Haiku 约 $3；
  - 两个测试集合计 5,684 条：约为上面的 3 倍。
- harness 模式（检索工具调用 + 记忆上下文，约 10k 输入、5k 输出）：Test-2025 上 Opus 约 $265、Sonnet 约 $130、Haiku 约 $7。
- 3 个 backbone × 3 个种子划分 × 约 5 个配置约为 45 次 pass。只用 Test-2025 时约 $3–6k（Sonnet 级），全用 Opus 时约 $1.2 万。
- 检索端：对 122 万条 USPTO 反应建 ECFP 索引是 CPU 级的开销，可以忽略。

### 1.9 陷阱
1. **完整语料与 RAG 模型都没有发布**，论文的 DianShi 标准检索数和 oracle 数都无法原样复现，自建语料上的绝对数会明显更低（见 USPTO 语料的数）。
2. 预印本只有 v1，仓库只有一次提交，版本可能变化。
3. 通用 LLM 用的是厂商默认思考设置，多数模型只跑了一次，没有方差。
4. 13.0→58.0 这组数来自微调模型加语料扩展，不能拿来与冻结 API 模型的结果直接比较。
5. 联网会泄题：专利号和 DianShi MCP 都可能暴露答案。
6. 专利族中的类似物会造成近似重复。
7. 许可表述不一致：论文写 CC BY 4.0，仓库为 Apache-2.0，HF 标为 other；另外 eMolecules 库存有第三方条款。
8. 竞争：作者组可能已在做“学习检索 key”的后续工作。

### 1.10 结论：secondary（与本项目核心思路最契合，但不能单独承担 headline）
- 优势：评分确定，模板留出族和每条记录的模板标签都已公开，oracle 余量很大，正好用来量化“学习检索什么”。
- 不足：它是没有经过评审的预印本，不是 NeurIPS/ICML/ICLR 的基准；检索语料和 oracle 实现都未公开，上限需要在自建语料上重新测量。
- 用法：作为“检索 key 学习”一节的主实验，报告在自建公开语料上恢复了多少比例的 oracle 余量；论文 Table 11 只作参考上限引用。

---

## 2. ChemRAG-Bench（Benchmarking Retrieval-Augmented Generation for Chemistry）

### 2.1 发表状态
- arXiv 2505.07671：v1 为 2025-05-12，v2 为 2026-02-16；comments 为 “Accepted to COLM 2025”；作者为 Zhong, Jin, Ouyang, Shen, Jin, Fang, Lu, Han（UIUC、NIH）。https://arxiv.org/abs/2505.07671
- 该文在 COLM 2025 的录用论文列表中。https://colmweb.org/2025/AcceptedPapers.html
- OpenReview forum（qG4dL0bart）返回人机验证页，评审未能读到。结论：**COLM 2025 已录用，已确认**；COLM 不属于 NeurIPS/ICML/ICLR。

### 2.2 数据、代码的可得性与许可
- 题目与答案放在 GitHub `xianruizhong/ChemRAG` 的 `data/` 下，按子任务分为 ChemBench4K、mmlu_chem、mol-instruct 和 scibench 的 jsonl 文件。`retrieval_cache/` 中有预先算好的检索结果，`exp_scripts/` 下只有 openai.sh 和 opensource.sh 两个脚本。提交记录只有两次：2025-06-03 的 Initial commit 和 2025-07-18 的 “initial public release”。**仓库根目录没有 LICENSE 文件**（raw/LICENSE 返回 404），代码在法律上默认保留所有权利。README 的 Todo 仍列着“Upload pubmed index”和“Upload detailed experiment scripts”。https://github.com/xianruizhong/ChemRAG ；https://github.com/xianruizhong/ChemRAG/commits/main
- 语料与索引在 HF `ChemRAG/*`，都不 gated。ChemRAG-Corpus 为 MIT，约 114 GB；pubchem 为 MIT，约 139 GB；uspto 为 MIT，约 1.4 GB，143,535 行；semantic-scholar 约 167 GB，没有许可标注；pubchem-index 约 136 GB；wikipedia-index 约 185 GB；**pubmed-index 只有 `.gitattributes`，实际没有上传。** https://huggingface.co/api/datasets?author=ChemRAG ；https://huggingface.co/api/datasets/ChemRAG/pubmed-index/tree/main
- 题目本身改编自 MMLU、SciBench、ChemBench4K 和 Mol-Instructions，各自受原始许可约束；ChemRAG 没有为题目另行声明许可。

### 2.3 规模、子任务、划分与元数据
- 共 1,932 题：
  - MMLU-Chem 303 题（多选）；
  - SciBench-Chem 229 题（计算）；
  - ChemBench4K 800 题（8 个子任务各 100 题：Caption2Mol、Mol2Caption、Name Conversion、Product、Retrosynthesis、Solvent、Temperature、Yield；全部多选）；
  - Mol-Instructions 600 题（6 个子任务各 100 题：分子设计、正向反应、分子描述、性质、试剂、逆合成；开放式）。
- 只有测试集，没有 train/dev。https://arxiv.org/html/2505.07671v2 （Table 1）
- 元数据：条目只有 `id`、`question`、`choices`、`golden_answers`；MMLU 条目多一个 `metadata.subject`（如 college_chemistry）。**没有反应类别、模板、官能团等化学元数据。** https://raw.githubusercontent.com/xianruizhong/ChemRAG/main/data/mmlu_chem/test.jsonl （预览）；https://raw.githubusercontent.com/xianruizhong/ChemRAG/main/data/mol-instruct/retrosynthesis.jsonl （预览）
- 范围：PubMed 语料属于生物医学（index 也没有上传）；Mol-Instructions 的分子描述、性质子任务以及 ChemBench4K 的 Mol2Caption/Caption2Mol 带有生物学描述成分，按范围规则应注明并考虑排除。

### 2.4 评分
- 多选题用精确匹配计准确率；SciBench 和 Mol-Instructions 的性质预测允许 5% 相对误差；Mol-Instructions 的分子生成任务用 EM、validity、MACCS/RDK/Morgan 指纹相似度、BLEU 和 Levenshtein；分子描述任务用 BLEU 和 ROUGE。https://arxiv.org/html/2505.07671v2 （§3.2 Metric、Appendix A）
- 代码（FlashRAG 管线）中的 `get_metrics` 按数据集选指标，不调用 LLM 评审，结果是确定的。但 Table 3 中“Mol-Instructions”那一列的单一数字如何由多个异质指标合成，论文没有写清楚。https://raw.githubusercontent.com/xianruizhong/ChemRAG/main/run_experiment.py
- 运行设置：非推理模型 temperature 0，单次运行；o1 与 DeepSeek-R1-Llama 跑 3 次取均值；非推理模型的 max tokens 为 512。https://arxiv.org/html/2505.07671v2 （Appendix B）

### 2.5 已发表数值
- Table 3（top-5 RRF 检索，基线 → RAG，按 MMLU / SciBench / ChemBench4K / Mol-Inst. / 平均）：
  - o1：85.81/40.82/41.63/31.55/49.95 → 85.48/43.61/58.38/45.04/**58.13**
  - GPT-4o：74.59/4.97/59.5/28.79/41.96 → 73.92/8.59/67.25/53.18/50.74
  - GPT-3.5：29.58 → 37.99
  - Llama-3.1-70B：30.24 → 37.65
  - ChemLLM：21.90 → 19.14
  - 平均相对提升 17.4%。

  https://arxiv.org/html/2505.07671v2 ；https://chemrag.github.io
- 最强模型是 o1（2024 年的模型）。没有 2026 年前沿模型的成绩，也没有人类基线。arXiv 元数据检索中，除原文外没有其他题名含 “ChemRAG” 的论文；第三方 agent 或记忆结果未找到。http://export.arxiv.org/api/query?search_query=all:%22ChemRAG%22

### 2.6 余量、饱和与污染（关键发现：检索语料直接含答案）
- **答案泄漏已抽查确认。** Mol-Instructions 逆合成的前 3 题，在 ChemRAG 自带的 USPTO 语料中都能找到以 “Reaction information for <产物 SMILES>” 开头的片段，其 `reactant` 字段与 gold 答案完全一致：COc1c(N)ccc2c1CCCC(N1CCOCC1)C2 → 硝基前体；CCCCCNC(=O)c1cnc2cccc(C)n2c1=O → 戊胺加羧酸；第三题为酚加氯乙基哌啶。3 题全部命中。这说明 RAG 在 Mol-Instructions 反应类任务上的“提升”有很大一部分是查表，与 Table 4 中 USPTO 加 BM25 让 Mol-Instructions 从 29.00 升到 56.17 相吻合。https://datasets-server.huggingface.co/search?dataset=ChemRAG/uspto&config=default&split=train （按产物 SMILES 检索）；https://raw.githubusercontent.com/xianruizhong/ChemRAG/main/data/mol-instruct/retrosynthesis.jsonl ；https://arxiv.org/html/2505.07671v2 （Table 4）
- 饱和：o1 在 MMLU-Chem 上已达 85.81，加 RAG 后不升反降。四个来源都是 2023–2024 年就公开的基准，题目大概率已进入前沿模型的训练数据。GPT-4o 在 SciBench 上只有 4.97，而 o1 是 40.82，这种反常提示答案解析可能有问题（论文也提到 R1-Llama 不遵循格式）。https://arxiv.org/html/2505.07671v2 （§5.1）
- 子任务都很小（每个 100 题），一次运行的标准误约 ±5 pp。

### 2.7 任务流适配
- 只能按子任务排序或留出（例如留出 Retrosynthesis 或 Yield 子任务）。条目没有化学结构化 key，也没有时间或模板划分。
- Mol-Instructions 与 ChemBench4K 的反应题都来自 USPTO，流中的记忆与 USPTO 语料都可能直接存下答案。如果要用，必须先把 ChemRAG-USPTO 语料中与题目产物相同的记录去掉。

### 2.8 成本
- 1,932 题，约 2k 输入 + 1.5k 输出：Opus 约 $73，Sonnet 约 $37，Haiku 约 $2。
- 若做“主动检索”，即让 agent 自己发起查询而不用预存的 retrieval_cache，需要自建检索服务，语料加索引约 750 GB，基础设施成本远高于 token 成本。

### 2.9 陷阱
1. USPTO 语料泄露答案（已确认）。
2. 代码没有许可证。
3. PubMed 索引缺失，无法完整复现“ChemRAG Corpus”。
4. 题目都改编自老基准，污染严重；子任务小。
5. Mol-Instructions 合成分数的定义不清。
6. 基线模型过时，必须全部重跑。

### 2.10 结论：sanity_only
- 可以作为“通用 always-retrieve 文本 RAG”基线的对照，用来回应审稿人“为什么不用 ChemRAG 式 RAG”的问题，并展示主动检索的触发策略能否在检索开销更低的情况下不掉分。
- 不宜作为 headline：没有化学元数据，题目是老基准，检索语料与题目有直接泄漏，评审也不是 ML 三大会。

---

## 3. RxnBench（SF-QA）与 RxnBench-Doc（FD-QA）

### 3.1 发表状态
- arXiv 2512.23565 共有 v1–v5，v5 发布于 2026-01-28；作者 Hanzheng Li … Linfeng Zhang、Guolin Ke（深势科技 DP Technology 等）；论文许可为 CC BY-NC-SA 4.0。https://arxiv.org/abs/2512.23565
- **已在期刊发表：** Journal of Chemical Information and Modeling 66(10):5747–5756，2026-05-14，DOI 10.1021/acs.jcim.6c00286（Crossref 记录，题名为 “...from the Scientific Literature”）。https://api.crossref.org/works/10.1021/acs.jcim.6c00286 。HF 卡同样写明 accepted by JCIM。https://huggingface.co/datasets/UniParser/RxnBench
- 结论：JCIM 期刊论文，不是 NeurIPS/ICML/ICLR 的基准。

### 3.2 数据、代码与许可
- SF-QA：HF `UniParser/RxnBench`，不 gated，CC BY-NC-SA 4.0，en/zh 各 1,525 条 parquet（含图片）。卡上的维护声明说 SF-QA “approaching saturation and will no longer be updated”。https://huggingface.co/datasets/UniParser/RxnBench ；https://huggingface.co/api/datasets/UniParser/RxnBench
- FD-QA：HF `UniParser/RxnBench-Doc`，不 gated，CC BY-NC-SA 4.0，包含 `rxnbench_doc.{en,zh}.jsonl` 和题目图片 `images.zip`，最后更新于 2026-11-12。https://huggingface.co/api/datasets/UniParser/RxnBench-Doc
- **PDF 全文不随数据集提供。** 仓库 README 写明 “Due to legal considerations, the actual PDF files … are not provided … must be collected and prepared by the user”，需要按 `pdf_doi` 自行下载。https://github.com/uni-parser/RxnBench
- 代码：GitHub `uni-parser/RxnBench`，LICENSE 同样是 CC BY-NC-SA 4.0（代码用 CC 许可，属非常规做法），包含 `rxnbench_eval/` 与 `rxnbench_doc_eval/` 的推理和评测脚本。https://github.com/uni-parser/RxnBench ；https://raw.githubusercontent.com/uni-parser/RxnBench/main/LICENSE

### 3.3 规模、子任务与元数据
- SF-QA：305 张反应图、1,525 道四选一单选题，en 和 zh 两版。题型 Type0–5 依次为：事实抽取、试剂角色、机理与过程、比较推理、多步合成、结构识别。字段有 `image`、`question`、`choices`、`answer`、`meta_info.{title,journal,doi,url}`、`question_type`。https://huggingface.co/datasets/UniParser/RxnBench
- FD-QA：108 篇开放获取论文，每篇 5 题，共 540 道不定项选择（A–E，E 表示“以上都不是”）。题型只有两类：Structure Reasoning 408 题、Context Reasoning 132 题。字段有 `pdf_title`、`pdf_doi`、`pdf_link`、`question`、`images`（每题 0–16 张，均值 1.59）、`gt`、`reasoning`（金标准推理过程，均长约 2,000 字符）、`question_type`。gt 分布：AB 123、A 120、E 60、ABC 49……https://datasets-server.huggingface.co/rows?dataset=UniParser/RxnBench-Doc&config=default&split=en ；https://datasets-server.huggingface.co/statistics?dataset=UniParser/RxnBench-Doc&config=default&split=en
- 来源：论文来自近五年 8 种期刊（Nat. Chem.、Nat. Commun.、JACS Au、Nat. Synth.、JACS、Angew.、ACS Catal.、Org. Lett.）的开放获取论文，主题是有机方法学与全合成。https://arxiv.org/html/2512.23565v5
- 化学元数据：只有题型和论文 DOI/标题，**没有反应类别、机理类型等字段。**
- 范围：FD-QA 的第一篇论文就是醇脱氢酶催化的去对称化（生物催化），说明存在酶催化或生物相关的子集，按范围规则应识别并排除；没有危险物质子集。https://datasets-server.huggingface.co/rows?dataset=UniParser/RxnBench-Doc&config=default&split=en

### 3.4 评分
- SF-QA：要求只输出一个字母；如果输出不是 A–D，用 GPT-4o 按选项内容把它映射到 A–D，再算准确率。https://huggingface.co/datasets/UniParser/RxnBench
- FD-QA：把 PDF 按 144 dpi 渲染为逐页图片作为输入，答案与 gt 做精确集合匹配，多选或漏选都算错。https://arxiv.org/html/2512.23565v5 ；https://huggingface.co/datasets/UniParser/RxnBench-Doc
- 代码实现（`rxnbench_doc_eval/evaluate.py`）：先用启发式只解析输出的第一行，失败时调用 LLM 抽取答案。抽取所用的模型是环境变量 `MODEL_NAME`，也就是被测模型本身，除非另行设置；文档里说的是 GPT-4o。**LLM 抽取失败时默认返回 “E”**，而 E 是 60 道题（11%）的正确答案，抽取失败因此可能被误记为答对。答案抽取依赖 LLM，并不完全确定。https://raw.githubusercontent.com/uni-parser/RxnBench/main/rxnbench_doc_eval/evaluate.py

### 3.5 已发表数值
- SF-QA（HF 排行榜，en/zh 均值）：
  - Qwen3.5-397B-A17B 0.9626
  - Gemini-3-Flash-preview 0.9623
  - Gemini-3.1-Pro-preview 0.9607
  - GPT-5.2(high) 0.9446
  - Gemini-3-Pro-preview 0.9361
  - GPT-4o 0.7449
  - 随机 0.25，“选最长选项”0.4394
  - 卡上警告 Qwen3.5 系列“cannot rule out the possibility of potential data leakage”。
  - 分题型看，Type5 结构识别最难，最高 0.9030（Gemini-3-Flash）。

  https://huggingface.co/datasets/UniParser/RxnBench
- FD-QA（HF 排行榜，Overall 为 en/zh 均值）：
  - Gemini-4-Argon(medium，API 20261026) **0.6250**（Context 0.6970 / Structure 0.5882）
  - GPT-6-Astra(medium，20260903) 0.6157（Structure 最高，0.5907）
  - Gemini-3.8-Flash 0.5139
  - Gemini-3.1-Pro-preview 0.5074
  - GPT-5.5(high) 0.4722
  - DeepSeek-V4.1-Flash 0.4583
  - Intern-S2 0.2935
  - GPT-4o 0.1407

  https://huggingface.co/datasets/UniParser/RxnBench-Doc
- 论文 v5 的表述：Gemini 系列约 46%，“none achieve 50%”，非推理模型低于 15%；Gemini-2.5-Pro 的 Structure/Context 为 36.52%/56.82%。https://arxiv.org/html/2512.23565v5
- 人类基线：无。Agent 或记忆系统：排行榜上只有单模型，未见检索 agent 或记忆系统的结果（arXiv 元数据检索只返回原文）。http://export.arxiv.org/api/query?search_query=all:%22RxnBench%22

### 3.6 余量、饱和与污染
- SF-QA **已饱和**（约 0.96），维护方已冻结，并有泄漏警告。
- FD-QA 仍有较大余量：最好 0.625，Structure Reasoning 不到 0.59。https://huggingface.co/datasets/UniParser/RxnBench-Doc
- 污染：两部分都基于已公开的开放获取论文，`pdf_doi`/`pdf_link` 直接写在题目记录里；联网 agent 可以读原文和 SI，但答案本来就要从原文推出，所以联网本身不构成泄题。不过 `reasoning` 字段是金标准推理过程，绝不能进入 agent 的输入或记忆。

### 3.7 任务流适配
- FD-QA 可以按论文（DOI）、期刊或发表年份排序，留出族只能用期刊或题型（Structure/Context）来划分。没有反应类别标签；如果需要按反应类型留出，只能自己给 108 篇论文打标签。
- 每篇论文 5 题，同一篇论文的题必须放在同一个 episode 内，不能跨 episode 回写 gold，否则后面的题会受益于前面题目的答案。跨论文能迁移的主要是“如何读 Markush 结构、如何核对立体化学、去哪一页找表格”之类的技能，而不是化学先例。
- SF-QA 已饱和，不适合构造任务流。

### 3.8 成本
- FD-QA：假设每篇约 15 页，每页约 1.6k 图像 tokens，加上题图，每题约 27k 输入、约 4k 输出。540 题为 1,460 万输入、220 万输出：Opus 约 $100/语言，Sonnet 约 $50，Haiku 约 $3。同一论文的 5 题可以共享 prompt cache，Opus 可降到约 $60。实际页数未统计，属于假设。另需自行获取 108 篇 PDF。
- SF-QA：1,525 题，每题约 2k 输入、2k 输出，Opus 约 $73。

### 3.9 陷阱
1. 非商业 ShareAlike 许可，同时适用于代码和数据。
2. PDF 不提供，各组获取的版本（是否含 SI、版式）可能不同，影响可比性。
3. LLM 答案抽取失败时默认记为 E。
4. 只有 2 个题型，元数据稀少。
5. 依赖多模态长上下文，backbone 必须是视觉模型，而且 harness 的收益会与 OCR、OCSR 工具混在一起，难以归因到检索或记忆。
6. Qwen3.5 的泄漏警告。
7. 含生物催化论文，需要按范围规则剔除。
8. 本身不是“先例检索”基准，考的是文档内的检索与阅读。

### 3.10 结论
- RxnBench SF-QA：**avoid**。已饱和，维护方已冻结，有泄漏警告，也不考检索。
- RxnBench-Doc FD-QA：**case_study**。余量大、结果较新，可以用来展示 harness 在单篇论文内主动定位信息（页、图、表）的能力。但它是 JCIM 期刊的基准，许可为非商业，PDF 需要自备，元数据稀少，答案抽取依赖 LLM，跨条目可迁移的化学结构有限，撑不起 headline。

---

## 家族结论

本家族没有一个基准能单独承担 ICML headline 数字。
- 与项目“在变换层面学会检索什么、并以 oracle 模板上限为参照”最契合的是 arXiv 2610.40249 的 DianShi 测试集与模板留出划分：每条记录有 LocalTemplate 和 RDChiral 模板，三个种子的 withheld 模板族已公开，评分是确定的精确匹配，在 Test-2025 上前沿模型从标准检索到 oracle 模板限制有约 38–47 pp 的余量。
- 但它只是 4 周前的预印本，而且完整检索语料（Train-Full，271 万条）、RAG 模型、检索代码和 oracle 实现都没有发布，论文的上限只能引用，无法原样复现。

建议把它用作 secondary 主实验：
1. 在公开语料（USPTO-50K/MIT/Full 合并，按 LocalTemplate 删去 withheld 模板，并按产物和专利去重）上，自己重新测出“无检索 / 标准 ECFP 检索 / 参考类别限制 / 参考模板限制”四个点；
2. 在 S42/S43/S44 的 withheld 子集上，报告 ChemHarness 恢复了多少比例的 oracle 余量；
3. 以 Val 集作为学习流，以 Test-2025 作为评测，按专利号分组，禁止联网检索专利原文和 DianShi MCP。

ChemRAG-Bench 只作通用文本 RAG 的 sanity 对照：我们确认其 USPTO 语料直接包含 Mol-Instructions 的答案。RxnBench-Doc 只作案例研究，SF-QA 不用。headline 需要从其他家族中选择经三大会接收的基准。

## 与此前调研不符之处

1. memory_experience.md 称 2610.40249 的先例检索是 “DRFP per sibling report”。原文写明，标准检索只用目标产物的 ECFP：二值 flat index 按 Hamming 距离取 top-200，再按 Tanimoto 重排，取前 5 条，不用反应指纹。https://arxiv.org/html/2610.40249 （§4.3、§9.3）
2. bench_synthesis.md / .summary 写 “2.71M reactions, CC BY 4.0”，容易被理解为语料以 CC BY 发布。实际上 Train-Full 的 271 万条反应**没有发布**，公开的只有测试/验证集、模板列表和模板划分；已发布文件的许可是 Apache-2.0（GitHub），HF 卡标为 `other`，与论文所写的 CC BY 4.0 不一致。chem_failure_modes.md 说“DianShi corpus release is unverified”，现在可以确定：没有发布，也没有发布承诺。https://github.com/DianShiGroup/DianShi-RetroStepLM/tree/master/datasets ；https://huggingface.co/datasets/DianShiGroup/DianShi-RetroPlanSystem-Assets
3. bench_synthesis.md §6 和 active_retrieval.md 把 13.0→58.0% 和 4.9→23.1% 写成“参数冻结、仅扩展检索语料”。参数确实没有再更新，但模型是做过检索条件微调的 RetroStepLM-RAG（Qwen3-4B 全参数 SFT）；论文**没有报告通用 LLM 在 withheld 模板子集上的结果**。chem_failure_modes.md 已部分更正这一点。“Pre2017 模型加检索追平 Pre2025 模型”中，被追平的是全量训练的 Direct（不带检索）；它仍低于全量训练的 RAG 模型（70.7 对 72.4，36.5 对 39.4）。https://arxiv.org/html/2610.40249 （§2.2）
4. bench_synthesis.summary.md 把 2610.40249 的时间划分列为“leakage-controlled”。Test-2025 只相对 DianShi 微调模型是时间上留出的；对 2026 年的前沿 LLM，2025 年的专利不算训练截止之后的数据。而且年份按专利公开年计，预览行的 `date` 是 2021 年；专利号写在记录里，可以联网查到答案。https://raw.githubusercontent.com/DianShiGroup/DianShi-RetroStepLM/master/datasets/DianShi-PatentRxnStep-Dataset/DianShi-PatentRxnStep-Test-2025.jsonl （首行）
5. chem_failure_modes.md 写 “Precedents from external corpora (USPTO, RXNGraphormer) could hurt (18.12% vs 22.85%)”。18.12 只是 RXNGraphormer 语料的结果；同一模型用 USPTO 语料为 24.13%，高于无先例。USPTO 语料确实拉低了 deepseek-v4.1-flash（15.32 对 15.85）和 gpt-5.6-sol（15.91 对 19.19）。https://arxiv.org/html/2610.40249 （Supplementary Table 15）
6. bench_chem_llm.md 称 ChemRAG-Bench 为 “1,932 expert-curated QA”。实际上题目是从 MMLU、SciBench、ChemBench4K、Mol-Instructions 四个已有公开基准中抽取改编的（ChemBench4K 和 Mol-Instructions 每个子任务 100 题），不是新的专家标注。https://arxiv.org/html/2505.07671v2 （§3.2、Table 1）
7. active_retrieval.md 把 ChemRAG-Bench 定位为“primary text-RAG headline benchmark”，bench_agentic.md 写 “ChemRAG-Toolkit public”。其 USPTO 语料直接包含 Mol-Instructions 逆合成的 gold 答案（抽查 3/3 命中）；GitHub 仓库没有 LICENSE；PubMed 索引没有上传。https://datasets-server.huggingface.co/search?dataset=ChemRAG/uspto&config=default&split=train ；https://github.com/xianruizhong/ChemRAG ；https://huggingface.co/api/datasets/ChemRAG/pubmed-index/tree/main
8. bench_chem_llm.md 和 chem_failure_modes.md 把 RxnBench 记作 “P (Dec 2025)”。它已发表在 JCIM 66(10):5747–5756（2026-05-14，DOI 10.1021/acs.jcim.6c00286）；shlab_chem_benchmarks.md 的写法是对的。https://api.crossref.org/works/10.1021/acs.jcim.6c00286
9. bench_synthesis.md 把 RxnBench SF 榜单中 “Gemini-3-Pro-preview ≈0.936” 标为未核实。HF 卡上为 0.9361（en 0.9318 / zh 0.9403），已核实；但它在榜单上排第 12，不是最高分。https://huggingface.co/datasets/UniParser/RxnBench
10. shlab_chem_benchmarks.md 写 RxnBench-Doc “GPT-4o maps free text to options”。代码实际是先用首行启发式解析，失败时才用 `MODEL_NAME`（默认即被测模型）抽取，抽取失败则默认记为 “E”；此外数据集带有金标准 `reasoning` 字段，PDF 不随数据集提供，这几点调研都没有提到。https://raw.githubusercontent.com/uni-parser/RxnBench/main/rxnbench_doc_eval/evaluate.py ；https://github.com/uni-parser/RxnBench

## 未能核实

1. ChemRAG-Bench 的 OpenReview 记录与评审（forum qG4dL0bart 和 API 均返回人机验证或 403）；录用状态改由 COLM 2025 录用列表与 arXiv comment 确认。
2. JCIM 出版社页面（pubs.acs.org）未打开，期刊信息只来自 Crossref 元数据；JCIM 版本与 arXiv v5 的数值是否一致未知。
3. DianShi 测试/验证集的全量统计没有做（未下载全量文件），包括：每个专利的条目数、Val 与 Test 之间的同专利重叠、模板频次分布、所有行是否都带 `localtemp_res`。
4. 2610.40249 中“参考反应类别”的来源体系（NameRxn、RXNO 还是自建分类），以及这些标签是否会发布。
5. DianShi-RxnDB 的 Web/MCP 使用条款原文（只读了论文 §6.3），以及能否按年份或专利过滤，从而避免检索到 Test-2025 的答案。
6. RxnBench-Doc 108 篇 PDF 的页数与是否包含 SI（成本估算是按每篇 15 页的假设算的），以及其中生物催化论文的数量。
7. ChemRAG 的 USPTO 语料对 Mol-Instructions 与 ChemBench4K 全部反应题的泄漏比例（只抽查了 3 题）。
8. GPT 与 Gemini 系列的现行 API 价格（成本只按 Claude 价格估算）。
9. 是否已有 NeurIPS 2026 或 ICLR 2027 投稿在这些基准上报告了 agent、检索或记忆结果（arXiv 元数据检索未发现，但无法做全文引用检索）。
