# 核查报告：quant_chem_calc 家族（定量化学计算题）

核查日期：2026-11-25。核查对象：SciBench 化学子集（atkins / chemmc / quan / matter）、QCBench（JCIM 2025）、UGPhysics 中与化学相邻的部分。另外记录 ChemAgent（ICLR 2025）的分子集数字，以及 ICLR 2027 投稿 "ChemHarness: A Self-Evolving System for Chemical Reasoning via Asymmetric Dual-Stream Verification" 报告的数字。按用户说明（"不是我们的"），这篇同名投稿不是本项目团队的工作。本文把它当作第三方的同名竞争工作，新论文需要与它对比。

方法：逐项打开一手页面，包括 arXiv abs/HTML、PMLR 论文集索引、iclr.cc 虚拟页面、GitHub 仓库页、raw 源码与 LICENSE、Hugging Face 数据卡，以及 dataset-viewer 的 filter/statistics/size 接口。没有下载数据压缩包或仓库代码，也没有运行任何仓库代码。QCBench 与 SciBench 的题目重叠是用自写脚本，通过 HF dataset-viewer 的 filter 接口逐行比对题干得到的，内存中只保留计数。脚本在 `/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/bench_quant_chem_calc/scripts/overlap.py`。

访问受阻：OpenReview 的网页和 API（api2.openreview.net/notes）今天都返回 "ChallengeRequiredError / Verifying your browser" 人机验证，ACS 期刊页 pubs.acs.org 返回 Cloudflare 验证页。两者都没有尝试绕过。ICLR 2027 ChemHarness 投稿的数字因此来自本次同日早些时候那次会话缓存下来的 OpenReview API 返回文件（found_9Dl8rDNp33.json、c2chk/ch_search.json、or1/chemagent.json、dual.json，只作为数据解析）。这些数字不是今天第一手重新打开页面确认的，文中凡引用处都标注"[缓存]"。

---

## 1. SciBench 化学子集（atkins / chemmc / quan / matter）

### 1.1 发表状态
- ICML 2024 正式论文，收录于 PMLR 第 235 卷，论文页 wang24z，对应 OpenReview forum bq1JEgioLr。来源：https://proceedings.mlr.press/v235/ （索引页中的条目及其链接 https://proceedings.mlr.press/v235/wang24z.html）。
- arXiv 2307.10635 的当前版本为 v3（2024-06-28），comments 字段为 "To appear at ICML 2024"。来源：https://arxiv.org/abs/2307.10635
- status：accepted（ICML 2024），已在一手页面确认。

### 1.2 数据、代码与许可
- GitHub 仓库 mandyyyyii/scibench 包含 dataset/original/*.json（每本教材一个文件，另有 *_sol.json 带详解的题）、eval/（eval_zero.py、eval_few.py、eval_tool.py、post_process.py）和 MIT LICENSE。来源：https://github.com/mandyyyyii/scibench ，https://github.com/mandyyyyii/scibench/tree/main/eval ，https://raw.githubusercontent.com/mandyyyyii/scibench/main/LICENSE
- README 写明数据集"已做小幅更新，旧版在 old 分支"。old 分支确实存在。main 分支最后一次提交在 2024-07-08。来源：https://github.com/mandyyyyii/scibench ，https://github.com/mandyyyyii/scibench/tree/old ，https://github.com/mandyyyyii/scibench/commits/main
- Hugging Face 数据集 xw27/scibench 未设 gated，最后修改 2024-05-06，单一 train split，共 692 行（含数学与物理）。README 里的 "license: mit" 写在文件末尾而不是 YAML 头部，所以 HF API 的 tags 里没有 license 标签。来源：https://huggingface.co/api/datasets/xw27/scibench ，https://huggingface.co/datasets/xw27/scibench/raw/main/README.md
- 版权：题目来自受版权保护的教材（Atkins《Physical Chemistry》、McQuarrie《Quantum Chemistry》、Levine《Quantum Chemistry》、Atkins《Quanta, Matter, and Change》），经 Mathpix OCR 与人工整理。MIT 许可只覆盖仓库本身，不一定覆盖教材原文。来源：https://arxiv.org/html/2307.10635 （Table 2 与 Data preprocessing 段）

### 1.3 规模、子集、划分与元数据
- 论文 Table 2 的化学部分：quan 41、chemmc 47、atkins 122、matter 59（含少量带图题），带详解的比例分别为 19.5%、19.1%、13.9%、16.9%。来源：https://arxiv.org/html/2307.10635
- 测试集规模有两个版本，必须区分：
  - 论文和 ChemAgent 版本为 atkins 107、chemmc 39、quan 34、matter 49，共 229 题。由 SciBench Table 3 的最小非零百分比可以反推出这组数（例如 0.93% = 1/107），ChemAgent Table 6 也直接列出 107(16) / 39(9) / 34(8) / 49(10)。来源：https://arxiv.org/html/2307.10635 ，https://arxiv.org/html/2501.06590
  - HF 当前版本按"无 solution 字段"计数为 atkins 105、chemmc 38、quan 33、matter 47，共 223 题；按"有 solution 字段"计数为 16 / 9 / 8 / 10，共 43 题，正好等于 ChemAgent 用来建库的 dev 集。化学部分合计 266 行。来源：https://datasets-server.huggingface.co/filter?dataset=xw27/scibench （where source=… AND solution<>'' / =''）
  - ChemToolAgent（NAACL 2025 Findings）明确说它用的是 SciBench 仓库最新版（223 题）。与 ChemAgent 对比时，它改用 ChemAgent 仓库里的旧版数据和 gpt-4-1106-preview。来源：https://arxiv.org/html/2411.07228 （附录 C.3）
- 官方没有 train/dev/test 划分。唯一可以充当 dev 的是带详解的 *_sol 题（化学 43 题）。ICLR'27 ChemHarness 作者在答辩中说"SciBench 没有 dev split，所以 prompt 是在其题目上写的"[缓存]，等于承认在测试题上调过 prompt。
- 元数据只有 source（教材）、problemid（教材习题号，例如 e3.19(a)）、unit、comment，以及 answer_number / answer_latex。没有反应类型、官能团或方法标签。可以从 problemid 解析出章节，但分布极不均衡：atkins 121 题中第 1/2/3 章分别有 38/36/35 题（基本是理想气体、热力学第一定律和热化学、第二定律和熵），chemmc 47 题中第 1 章占 29 题。来源：HF filter 接口逐行读取 problemid（同上 URL）
- 近重复：atkins 105 道测试题中有 61 道与另一道题共享习题号主干（Atkins 习题的 (a)/(b) 平行题或拆分出的子问），而且大量题目共用同一段前言（"Assume all gases are perfect…"）。来源：同上 HF filter 接口

### 1.4 评分
- 官方脚本 eval_zero.py 的 equiv() 去掉逗号后，对数值做 math.isclose(rel_tol=0.05)，即 5% 相对容差。单位不参与比较。评分是确定性的、基于规则的，不用 LLM judge。来源：https://raw.githubusercontent.com/mandyyyyii/scibench/main/eval/eval_zero.py ；论文原文同样写明 5% 相对容差：https://arxiv.org/html/2307.10635
- 一个陷阱：数据把科学计数法中的 10 的幂放进 unit 字段（例如 2.2×10⁻³¹ m 存成答案 2.2、单位 "10^{-31} m"）。模型如果输出完整数值就会被判错。ICLR'27 ChemHarness 作者在答辩中报告 229 题里有 35 题属于这种情况，换算后再评分，所有方法的分数都会变化[缓存]。来源：https://arxiv.org/html/2307.10635 ；[缓存] OpenReview 9Dl8rDNp33 作者回复 "Response to Reviewer Jeq1 (3/3)"
- SciBench 论文另有一个 "closed exam" 子集，由人工按评分细则打分。化学 textbook 子集不涉及人工打分。来源：https://arxiv.org/html/2307.10635

### 1.5 已发表的数字（新论文需要对标或并列）
**SciBench 原文（Table 3，5% 容差，温度 0）**，来源：https://arxiv.org/html/2307.10635

| 设置 / 模型 | atkins | chemmc | quan | matter |
|---|---|---|---|---|
| GPT-4，few-shot + Python | 57.01 | 38.46 | 44.12 | 34.69 |
| GPT-4-Turbo，zero-shot + CoT | 60.75 | 35.90 | 29.41 | 28.57 |
| GPT-4-Turbo，zero-shot | 57.01 | 41.03 | 35.29 | 26.53 |

项目网站的排行榜只到 2024-03-15 评测的 GPT 系列，之后没有更新。来源：https://scibench-ucla.github.io

**StructChem（ICML 2024，PMLR 235 ouyang24a；GPT-4）**：CHEMMC 58.97 / MATTER 30.67 / ATKINS 59.81 / QUAN 41.18，平均 47.66。这组数取自 ChemAgent 的 Table 1。StructChem 的会议状态见 https://proceedings.mlr.press/v235/ ；数字见 https://arxiv.org/html/2501.06590

**ChemAgent（ICLR 2025 Poster）**的分子集数字。会议状态见 https://iclr.cc/virtual/2025/poster/28557 ；数字见 https://arxiv.org/html/2501.06590 （Table 1 / 4 / 5）。

| 骨干模型 | 方法 | CHEMMC | MATTER | ATKINS | QUAN | Avg（未加权） |
|---|---|---|---|---|---|---|
| gpt-4-1106-preview | Few-shot + Direct | 28.21 | 14.29 | 20.69 | 14.71 | 19.48 |
| gpt-4-1106-preview | Few-shot + Python | 38.46 | 34.69 | 57.01 | 44.12 | 43.57 |
| gpt-4-1106-preview | **ChemAgent** | **74.36** | **48.98** | **61.18** | **44.12** | **57.16** |
| gpt-4-1106-preview | w/o Eval & Refine | 61.54 | 44.89 | 57.94 | 44.12 | 52.12 |
| gpt-4-1106-preview | w/o Memory, Eval & Refine | 58.97 | 38.78 | 57.94 | 41.18 | 49.22 |
| gpt-3.5-turbo-16k | ChemAgent w/ memory | 56.41 | 18.37 | 28.97 | 23.53 | 31.82 |
| gpt-3.5-turbo-16k | StructChem | 43.59 | 24.49 | 26.17 | 32.35 | 31.65 |
| "Llama 3.1-7b"（原文如此） | Direct / ChemAgent | 28.20 / 56.41 | 10.20 / 12.24 | 22.43 / 19.63 | 8.82 / 14.71 | 17.41 / 25.75 |
| Llama 3.1-70b | Direct / ChemAgent | 33.33 / 64.10 | 30.61 / 32.65 | 30.84 / 43.93 | 23.53 / 29.41 | 29.48 / 42.52 |
| Qwen 2.5-72b | Direct / ChemAgent | 48.72 / 69.23 | 32.65 / 44.90 | 57.01 / 56.07 | 35.50 / 44.12 | 43.47 / 53.58 |

对 ChemAgent 数字的一手观察：
- 评分规则不统一。ChemAgent 正文说自己用 1% 相对容差（"relative tolerance of 0.01"）。但它的 Few-shot + Python 行与 SciBench 原文 GPT-4 few-shot + Python 的 atkins 57.01、chemmc 38.46、quan 44.12、matter 34.69 完全一致，而那组数是 SciBench 用 5% 容差、旧版 gpt-4 跑出来的。Few-shot + Direct 行注明取自 StructChem。所以同一张表里混用了不同的模型版本和评分规则。来源：https://arxiv.org/html/2501.06590 ，https://arxiv.org/html/2307.10635
- 平均方式不统一。Table 1 的 Avg 57.16 是四个子集的简单平均；按题数加权应为 58.28。Table 2 的说明则写明是按题数加权（"None" 行加权 51.53，未加权 49.22）。来源：https://arxiv.org/html/2501.06590
- ATKINS 61.18% 不是 k/107 能得到的分数（65/107 = 60.75，66/107 = 61.68），可能是多次运行的平均，但对 GPT-4 的运行次数没有说明。正文只说开源模型"至少重复 3 次"。
- 成本：每题约 0.012M token（不含 Eval & Refine），含该模块约 0.023M token；文中估算约 $0.09 / $0.17 每题（2024 年 GPT-4 价格），不含建库。
- GitHub 仓库 gersteinlab/chemagent 公开了代码、记忆库（memory/）和 GPT-4 / GPT-3.5 的输出（output/），但**没有 LICENSE 文件**（raw/main/LICENSE 返回 404）。README 的 BibTeX 把 ICLR 2025 写成了 "The Twelfth International Conference…"。arXiv 标题是 "Self-updating Library"，ICLR 页面标题是 "Self-updating Memories"。来源：https://github.com/gersteinlab/chemagent ，https://github.com/gersteinlab/chemagent/tree/main/output
- ChemToolAgent 报告用 ChemAgent 的代码库在它自己的设置下"由于代码问题无法运行"，于是改为在 ChemAgent 的设置下跑自己的 agent。来源：https://arxiv.org/html/2411.07228 （C.3.1）

**ChemToolAgent（NAACL 2025 Findings；无记忆的 ReAct 工具 agent；3 次运行平均）**，来源：https://arxiv.org/abs/2411.07228 ，https://arxiv.org/html/2411.07228 （Table C.4）

| 模型（223 题新版） | atkins | chemmc | matter | quan | Overall |
|---|---|---|---|---|---|
| GPT-4o | 62.5 | 71.1 | 51.8 | 55.6 | 60.7 |
| Claude-3.5-Sonnet | 62.5 | 77.2 | 50.4 | 50.5 | 60.7 |
| CTA (Claude-3.5-Sonnet) | 66.3 | 79.8 | 56.7 | 61.6 | **65.9** |
| ChemCrow (Claude) | 59.4 | 65.8 | 41.8 | 54.5 | 56.1 |
| *ChemAgent 版本 + gpt-4-1106*：ChemAgent（引用原文数字） | 61.2 | 74.4 | 49.0 | 44.1 | 57.2 |
| *同上*：CTA (GPT-4) | 65.1 | 70.1 | 54.4 | 45.1 | 60.7 |

**ICLR 2027 投稿 ChemHarness（OpenReview 9Dl8rDNp33，Submission 22190，"ICLR 2027 Conference Submission"，primary area 为 applications to physical sciences）[缓存]**
- 状态：审稿中。ICLR 2027 的最终决定日期为 2026-12-16（来源：https://iclr.cc/Conferences/2027/Dates ，今日已一手确认）。投稿本身今天无法打开（https://openreview.net/forum?id=9Dl8rDNp33 返回人机验证页）。缓存的 note 创建于 2026-09-15，最后修改于 2026-11-13；作者的"Summary of the discussion"发布于 2026-11-18。
- 摘要[缓存]：在 SciBench 化学子集上，相对直接推理提升 6.4 到 12.7 分（Qwen2.5-7B / 14B / 32B、DeepSeek-V4.1-Flash）；在 UGPhysics 的 held-out 折上提升 4.5 到 6.6 分；跨流一致性的精度为 63.0–75.4%，单流一致性为 46.2–55.7%。
- SciBench 229 题，"论文自己的评分器"，ChemHarness 两列为 3 次运行平均[缓存]：

| 骨干模型 | Direct | 首轮 symbolic 流 | ChemHarness 去掉 tool library | ChemHarness（Table 2） |
|---|---|---|---|---|
| Qwen2.5-7B | 36.1 | 38.8 | 52.0 | 48.8 |
| Qwen2.5-14B | 52.3 | 51.1 | 65.3 | 63.3 |
| Qwen2.5-32B | 55.8 | 55.1 | 68.5 | 67.4 |
| DeepSeek-V4.1-Flash（关闭 thinking） | 73.7 | 70.6 | 78.2 | **80.1** |

  也就是说，它唯一的跨题记忆（tool library）在 4 个骨干中有 3 个上反而降分。
- 三种评分规则下的对比（单次运行，四个子集平均）[缓存]：DeepSeek-V4.1-Flash 在论文评分器下 74.2 → 81.4，在 SciBench 原始 5% 规则下 60.5 → 66.7，在"5% 规则 + 单位中 10 的幂换算"下 72.7 → 80.9；Qwen2.5-14B 在三种规则下分别为 49.3 → 63.3、40.2 → 52.9、44.8 → 61.1。同一模型因评分规则不同，最多相差约 14 分。
- 冻结记忆实验[缓存]：由 Qwen3.6-27B 在 1,172 道 UGPhysics practice 题和 350 道 QCBench 题上无标签地写入经过验证的程序，然后冻结记忆，在 SciBench 229 题上测试：Qwen2.5-7B 从 52.4 提升到 63.8，Qwen2.5-14B 从 66.4 提升到 73.6。作者称"none comes from SciBench"。**但第 2.3 节的一手核查显示，QCBench 的 350 题里有 139 题正是 SciBench 化学题，其中 121 题落在 SciBench 测试部分。这个"跨基准迁移"结果很可能受到泄漏影响**（作者回复里没有说明是否剔除了这些题）。
- ChemAgent 复现（作者使用 ChemAgent 公开代码和 ChemAgent 自带的评分函数）[缓存]：Llama-3.1-8B 直接推理 29.7，ChemAgent 25.2 ± 1.8（ChemAgent 原文报告 17.4 / 25.8）；Qwen2.5-7B 41.9 vs 26.1 ± 4.6；Qwen2.5-14B 54.1 vs 40.5 ± 1.4。在换算后的严格 5% 规则下 ChemAgent 为 18.5（7B）和 40.1（14B）。作者说复现代码已放入补充材料。
- 成本[缓存]：在 SciBench 上 ChemHarness 每题 3,842–9,491 token，直接推理为 438–649 token。审稿人的主要质疑是没有做等算力对照，以及新颖性。答辩里 3 位审稿人（E76p、Jeq1、9u2f）的分数看不到。

### 1.6 Headroom、饱和与污染
- 不开 thinking 的 DeepSeek-V4.1-Flash 直接推理已有 73.7（换算规则下 72.7），加上 harness 为 80.1[缓存]。2024 年 GPT-4o / Claude-3.5 已达 60.7，加 Python 工具后为 65.9（https://arxiv.org/html/2411.07228 ）。我没有找到 GPT-5 系、Claude 4/5 系、Gemini 3 系在 SciBench-chem 上的一手公开数字。综合判断 headroom **小**，而且剩下的错误里有相当一部分来自评分（单位中的 10 的幂、取前缀子问等）。
- 污染风险高：题目是经典教材习题，配套解答手册广泛流传。数据自 2023-07 起就在 HF 和 GitHub 公开。SciBench 本身没有做泄漏检测。
- 统计功效：n = 229 时，p ≈ 0.6 的 95% 置信区间约为 ±6.3 分；子集只有 34–49 题，单子集结论几乎没有统计意义。

### 1.7 是否适合 task-stream
- 可以按教材 → 章节（从 problemid 解析）排序，并留出一本教材作为 held-out family（例如 quan 或 matter）。也可以用 43 道 _sol 题建初始记忆（ChemAgent 协议）。
- 风险：atkins 有 61/105 道题与其他题共享习题号主干，前言模板也大量重复，前面的题会把几乎同样的解法"泄漏"给后面的题。章节分布高度集中（atkins 九成在第 1–3 章），可用来做 held-out 的家族非常少，每个只有几十题。与 QCBench 混用时必须先去重（见 2.3）。

### 1.8 一次完整评测的粗略成本
假设：直接 CoT 约 0.5–1k token/题；带检索和记忆的 agent 约 4k–23k token/题（参照 ChemHarness 的 3.8k–9.5k 和 ChemAgent 的 12k–23k）；开 thinking 的模型再加约 10k–30k token/题；混合单价假设为 $2–15 / 1M token（以当时官方价目为准）。在这些假设下，229 题一次 agent pass 约 1–5M token，约 $2–75；3 个骨干 × 3 个 seed × 约 6 个臂（约 54 次 pass），总计约 $100–4,000。

### 1.9 陷阱汇总
229 与 223 两个版本并存；ChemAgent 用 1% 容差而 SciBench 用 5%，ChemAgent 表内混用了复制来的基线；加权与未加权平均混用；单位字段里含 10 的幂；没有 dev split（竞争者在测试题上调 prompt）；有教材版权问题；题量很小；同族模板近重复；与 QCBench 有 121 道测试题重叠；它同时是 ChemAgent 和 ICLR'27 ChemHarness 两家的"主场"。

### 1.10 结论：**secondary**
它必须作为与 ChemAgent 和 ICLR'27 ChemHarness 正面对比的表格来报告，但不能承担 headline：题量小、接近饱和、版本和评分规则不统一、近重复多、而且是竞争者的主场。建议固定在 229 题版本（与两家竞争者一致），同时报告 223 版本，统一使用"5% + 单位 10 的幂换算"规则，并给出 bootstrap 置信区间。

---

## 2. QCBench（JCIM 2025）

### 2.1 发表状态
- 期刊论文：Journal of Chemical Information and Modeling 65(22): 12268–12278，在线发表于 2025-11-03，卷期日期为 2025-11-24，DOI 10.1021/acs.jcim.5c02033，type 为 journal-article。来源：https://api.crossref.org/works/10.1021/acs.jcim.5c02033 。ACS 落地页 https://pubs.acs.org/doi/10.1021/acs.jcim.5c02033 返回 Cloudflare 验证页，未打开。
- arXiv 2508.01670 的当前版本为 v2（2025-10-04），comments 仍写 "Revision at Journal of Chemical Information and Modeling"，并列出 Related DOI 10.1021/acs.jcim.5c02033。来源：https://arxiv.org/abs/2508.01670
- status：accepted / published（JCIM 2025）。它**不是** NeurIPS / ICML / ICLR 的基准，不满足项目"顶会基准"的要求。

### 2.2 数据、代码与许可
- HF 数据集 jiaxie/QCBench 未设 gated，license 为 apache-2.0，只有一个文件 QCBench.json（350 行），最后修改 2025-08-07。来源：https://huggingface.co/api/datasets/jiaxie/QCBench
- GitHub 仓库 jiaqingxie/QCBench 包含 inference.py、eval.py、xVerify_eval.py、report.py，以及 QCBench.json、QCBenchData/（按来源拆分的 CSV，另有 SciCode.json、USACO.csv、materials_science.csv、technical_chemistry.csv 等未进入 350 题的文件）和 ChemOlympiad/（USNCO、CChO 等竞赛的原版 PDF）。仓库**没有 LICENSE 文件**（raw/main/LICENSE 返回 404），最近提交在 2025-10-05。README 列出的类别（Materials Science、Technical Chemistry）与发布的 350 题不一致。来源：https://github.com/jiaqingxie/QCBench ，https://github.com/jiaqingxie/QCBench/tree/main/QCBenchData ，https://github.com/jiaqingxie/QCBench/tree/main/ChemOlympiad ，https://github.com/jiaqingxie/QCBench/commits/main
- 许可的实际含义：HF 标注的 Apache-2.0 覆盖的是一个汇编集，其中包括 SciBench（MIT，但源自教材）、ChemBench、MMLU、OlympicArena、JEEBench 的题目以及教材改编题，各上游许可与版权并不统一。

### 2.3 规模、子集与元数据（HF statistics 接口实测）
- 共 350 题。字段为 index、question、answer、unit、reference、source、class。来源：https://datasets-server.huggingface.co/statistics?dataset=jiaxie/QCBench&config=default&split=train
- **source**：SciBench 139、自编（"QCBench"）110、ChemBench 70、OlympicArena 15、MMLU 13、JEEBench 3。论文说取自现有基准的题有 250 道，实际按 source 计数是 240。来源：同上；https://arxiv.org/html/2508.01670 （3.1 节）
- **class**：Physical 187、Inorganic 46、Quantum 39、Analytical 25、Biochemistry 24、General 16、Polymer 12、Organic 1。论文写的是 7 个子领域，其中包括 "Bio/Organic"。按 scope 规则，**Biochemistry 的 24 题应排除**。来源：同上
- **与 SciBench 的重叠（一手比对）**：source = SciBench 的 139 题全部能在 SciBench 化学题中找到对应，分布为 atkins 74、chemmc 20、quan 19、matter 26。其中 **121 题对应 SciBench 测试部分（HF 当前版 223 题中的 54%）**，18 题对应 dev（_sol）部分；129 题的数值答案完全相同。另有 2 道 "QCBench 自编" 题的题干也与 SciBench 相同。**全部 39 道 Quantum 题都来自 SciBench。** 去掉 SciBench 来源和 Biochemistry 后只剩 187 题：Physical 87、Inorganic 46、Analytical 25、General 16、Polymer 12、Organic 1。来源：HF filter 接口，脚本 overlap.py（路径见文首）
- 难度：论文先按题长给出 easy / medium / difficult 三档，再用 Qwen3-Max 重新分级。另有一个均衡子集 QCBench-84（每个子领域随机抽 12 题）。没有 train/dev/test 划分。来源：https://arxiv.org/html/2508.01670
- 数据处理：多答案题被拆成 k 道单答案题，同单位同量级的子问还额外合成一道"求和"题，因此同源同模板的题彼此相关。按题干前 150 个字符（归一化后）计，有 58 题分属 23 个相同前缀组，这是上界，其中一部分只是 Atkins 的共同前言。来源：https://arxiv.org/html/2508.01670 （Data processing）；HF filter 接口
- 污染检查只针对 SMolInstruct、SciEval、ChemCoTBench 的语料做 n-gram 和 fuzzy 匹配，在严格阈值下报告 3.71%（13 题）疑似。**没有检查与 SciBench 等来源基准的重复**，而这些题本来就是直接从这些基准里取来的。来源：https://arxiv.org/html/2508.01670 （Table 4/5）

### 2.4 评分
- 主评分器 eval.py 默认调用 is_numeric_equal_pro：先把预测值四舍五入到金标答案字符串的小数位数，再要求与金标**完全相等**；单位不参与比较。另有 basic 模式（相对容差 1e-6），以及用 xVerify-0.5B-I（一个小型 LLM 判分模型）做"严格"判定的备选。来源：https://raw.githubusercontent.com/jiaqingxie/QCBench/main/eval.py ，https://arxiv.org/html/2508.01670 （3.3 节）
- 阅读源码发现的问题（未运行）：金标如果是 "$1.31 \times 10^{-3}$" 这类量级很小的科学计数法，小数位数取到 2，预测值会被量化为 0.00，正确答案也一定判错。数据中有 11–12 题的答案写成 ×10^n，另有 16 题把 10 的幂放进了 unit 字段（与 SciBench 相同的问题）。来源：同上 eval.py；HF filter 接口（answer LIKE '%10^%'、unit LIKE '%10^%'）
- 评分对容差极其敏感：论文的容差消融显示，在宽松容差下 o3 的平均准确率超过 80%，Grok-3 从约 38% 升到约 68%。也就是说，严格模式下的大部分"难度"来自数值格式和有效数字。来源：https://arxiv.org/html/2508.01670 （6.2 节）
- 结论：主评分是确定性的规则评分，但规则过严且有缺陷；xVerify 是一个 0.5B 的 LLM 判分器。

### 2.5 已发表的数字
- QCBench-350（Table 7，Appr. / xVerify）：o3 46.8 / 45.7，Grok-4 43.3 / 46.1，QwQ-32B 41.2 / 41.8，Claude-4-Sonnet 40.5 / 40.9，Gemini-2.5-pro 40.9 / 41.8，DeepSeek-R1 38.4 / 42.7。来源：https://arxiv.org/html/2508.01670
- QCBench-350 的 micro accuracy（Table 10）：Grok-4 0.497，o3 0.489，Grok-3 0.466，Gemini-2.5-pro 0.466；DeepSeek-R1 平均每题 20,970 token。来源：同上
- QCBench-84 均衡子集（Table 6，Appr. / xVerify）：o3 48.0 / 49.7，Grok-4 45.2 / 48.3。来源：同上
- 按子领域（350 题，所有模型平均）：Analytical 25.3、Polymer 27.1、Physical 与 Quantum 约 35.0、Inorganic 51.1。来源：同上（5.2 节）
- 论文没有人类基线，也没有工具或代码执行的设置。
- Agent / 记忆系统的结果：ICLR'27 ChemHarness 用 QCBench 的 350 题作为写入经验的 practice 数据，并在答辩里给出一个"263 道 QCBench 测试题"上的结果：Qwen3.8-27B 不开 thinking 为 75.3（4,590 token），开 thinking 为 74.2（24,464 token）[缓存]。263 题是怎么选出来的、用的什么评分规则，都没有说明。除此之外没有找到其他 agent 或记忆系统的结果。

### 2.6 Headroom
在官方严格评分下 headroom 看起来是**中等**（2025 年最佳约 47–50%）。但宽松容差下 o3 已超过 80%，ICLR'27 竞争者报告 27B 开源模型达到 75%[缓存]，所以真正属于推理的 headroom 偏小，而且混杂着评分噪声。有 40% 的题（SciBench 和 MMLU 部分）早已公开。

### 2.7 是否适合 task-stream
- class（7 个子领域）和 source 可以作为家族键，例如留出 Analytical 或 Polymer 作为 held-out family。但去重并去掉 Biochemistry 后只剩 187 题，Polymer 12 题、General 16 题，家族太小，无法得出有统计意义的结论。
- 不能与 SciBench-chem 当作两个独立的基准：在一边写入的记忆会直接命中另一边的测试题。

### 2.8 成本
350 题，按 1.8 节的假设，一次 agent pass 约 1.5–8M token，约 $3–120；完整协议约 $150–6,000。如果先去重到 187 题，成本约减半。

### 2.9 陷阱
与 SciBench 有大量重叠（139/350）；Quantum 子领域全部来自 SciBench；Biochemistry 要排除；评分器过严，且对小量级科学计数法答案有缺陷；对容差极敏感；xVerify 是 LLM 判分器；GitHub 没有 LICENSE；仓库附带竞赛原版 PDF；README 与数据不一致；arXiv 版本仍写 "Revision"；不是 NeurIPS/ICML/ICLR 基准。

### 2.10 结论：**sanity_only**
只适合把去重后的约 187 题（剔除 SciBench 来源和 Biochemistry）当作"跨基准迁移"或健全性检查。同时可以用它揭示 ICLR'27 竞争者冻结记忆实验中的潜在泄漏。

---

## 3. UGPhysics（与化学相邻的部分）

### 3.1 发表状态
- ICML 2025 正式论文，PMLR 第 267 卷 xu25ai，OpenReview EmLiyZGvrR。来源：https://proceedings.mlr.press/v267/ （索引中的条目，链接 https://proceedings.mlr.press/v267/xu25ai.html）
- arXiv 2502.00334 的当前版本为 v4（2025-06-03），comments 为 "Accepted to ICML 2025"。来源：https://arxiv.org/abs/2502.00334

### 3.2 数据、代码与许可
- HF 数据集 UGPhysics/ugphysics 未设 gated，**license 为 cc-by-nc-sa-4.0**。共 13 个 config，每个 config 有 en 和 zh 两个 split。来源：https://huggingface.co/api/datasets/UGPhysics/ugphysics
- GitHub 仓库 YangLabHKUST/UGPhysics 有 codes/（eval.py、judge.py、infer_close.py、generate_open.py 等），**没有 LICENSE 文件**（404），README 写的排行榜是 "coming soon"。来源：https://github.com/YangLabHKUST/UGPhysics ，https://github.com/YangLabHKUST/UGPhysics/tree/main/codes

### 3.3 规模与元数据
- 英文版每个学科的题数：AtomicPhysics 915、ClassicalElectromagnetism 390、ClassicalMechanics 836、Electrodynamics 184、GeometricalOptics 58、QuantumMechanics 1019、Relativity 207、SemiconductorPhysics 186、Solid-StatePhysics 172、StatisticalMechanics 560、TheoreticalMechanics 319、Thermodynamics 372、WaveOptics 302，合计 5,520（中英双语共 11,040）。来源：https://datasets-server.huggingface.co/size?dataset=UGPhysics/ugphysics
- **没有化学学科。** 与化学相邻的只有物理化学性质的内容：Thermodynamics（372）、StatisticalMechanics（560）、QuantumMechanics（1019）、AtomicPhysics（915）、Solid-State / Semiconductor（172 / 186）。论文全文没有出现 "chemistry" 一词。来源：同上；https://arxiv.org/html/2502.00334
- 元数据比较丰富：domain、subject、topic（59 个）、answer_type（7 种：NV / EX / EQ / IN / TF / MC / 复合）、level（4 种推理技能，由 GPT-4o 标注）。来源：https://datasets-server.huggingface.co/rows?dataset=UGPhysics/ugphysics&config=Thermodynamics&split=en ，https://arxiv.org/html/2502.00334
- 没有 train/test 划分。ICLR'27 ChemHarness 自己切出了 1,068 道测试题（5 折）、1,172 道 practice 题和 200 道 dev 题[缓存]，这个子集的具体构成未知。

### 3.4 评分
MARJ 分两步：先用规则判定（eval.py 命令行参数 --precision 默认 1e-2），被规则判为 False 的再交给 GPT-4o 判断。论文报告在 100 个样本上与人工判断的一致率为 98%。**评分依赖 LLM judge**，不完全确定。来源：https://raw.githubusercontent.com/YangLabHKUST/UGPhysics/main/codes/eval.py ，https://arxiv.org/html/2502.00334 （3.3、5.2 节）

### 3.5 已发表的数字
- 论文中最好的是 OpenAI-o1-mini-2024-09-12，Overall 平均 49.78（EN 49.96 / ZH 49.60）；GPT-4o-2024-08-06 为 38.66；Qwen2.5-72B-Instruct 为 36.22。来源：https://arxiv.org/html/2502.00334 （Table 5）
- ICLR'27 ChemHarness 在它的 1,068 题子集上[缓存]：不使用经验时 Llama-3.1-8B 20.4、Qwen2.5-7B 27.5、Qwen2.5-14B 34.1、Qwen3-8B 40.0；加入冻结的已验证程序后分别提升 +6.6、+4.8、+4.7、+4.5；Qwen3.6-27B 在 Dual 8+8 下为 61.4，Qwen3.8-27B 不开 thinking 为 58.7。
- 泄漏检测：用 5-gram 检测，各模型的疑似污染比例为 0–0.75%。来源：https://arxiv.org/html/2502.00334 （5.4 节）

### 3.6 结论：**avoid**（最多作为 case_study）
它是物理基准，不符合"只做化学"的 scope 规则；评分依赖 GPT-4o；许可是 CC BY-NC-SA；而且它是 ICLR'27 竞争者展示"记忆可迁移"的主场。只有在审稿人明确要求复现该竞争者的协议时，才考虑在附录中使用 Thermodynamics 和 StatisticalMechanics 两个学科做迁移案例。如果按英文全集 5,520 题算，一次 pass 的成本约是 SciBench-chem 的 24 倍。

---

## 家族结论

这个家族**没有一个基准适合做 headline**。SciBench 化学子集（229 题）是 ChemAgent（ICLR 2025）和 ICLR'27 同名投稿 ChemHarness 的共同主场，必须以 **secondary** 身份报告，作为与这两家的正面对比表：固定 229 题版本，同时附 223 题版本，统一使用"5% + 单位中 10 的幂换算"的确定性规则，给出 bootstrap 置信区间，并用 43 道 _sol 题作为唯一的 dev 集。它题量小、接近饱和（DeepSeek-V4.1-Flash 直接推理已有 73.7）、近重复多，无法支撑 ICML 级别的主结论。QCBench 有 139/350 题就是 SciBench 化学题（其中 121 题在 SciBench 测试部分，Quantum 子领域全部来自 SciBench），评分器又过严且有缺陷，而且它不是顶会基准，所以只适合把去重后的约 187 题当作 **sanity_only** 的跨基准迁移检查。UGPhysics 是物理基准，**avoid**。新论文的 headline 应该放在其他家族中结构化、可规则判分、有化学元数据键的基准上。这个家族的价值在于两点：一是严格、等算力的 ChemAgent 和 ChemHarness 对照；二是指出 ICLR'27 竞争者"在 QCBench 上写入记忆、在 SciBench 上测试"实验中的潜在泄漏，这可以作为方法学论点写进论文。

## 与此前调研不符之处
1. 此前调研说 QCBench 论文"正文与表格矛盾（表中 o3 49.7，正文说 Grok-4 是第一，49.7%）"。一手核查表明这并不矛盾：o3 的 49.7 是**QCBench-84 均衡子集**上的 xVerify 分数（Table 6），Grok-4 的 49.7% 是 **350 题全集上的 micro accuracy**（Table 10）。在 350 题的 Table 7 中，o3 为 46.8（Appr.）/ 45.7（xVerify），Grok-4 为 43.3 / 46.1。此前调研把 "o3 49.7 / Grok-4 48.3 / DeepSeek-R1 45.2" 当作 QCBench 的主分数，实际上那是 84 题子集的数字。（https://arxiv.org/html/2508.01670 ）
2. 此前调研说 QCBench "JCIM，DOI 未见"。实际上 Crossref 能确认它发表于 JCIM 65(22):12268–12278，在线日期 2025-11-03，DOI 10.1021/acs.jcim.5c02033，arXiv 页面也把它列为 Related DOI。（https://api.crossref.org/works/10.1021/acs.jcim.5c02033 ）
3. 此前调研把 QCBench 和 SciBench-chem 当作两个独立的基准（例如建议"SciBench-chem / QCBench 都用来对比 ChemAgent"、用 QCBench 子领域做 stream）。一手比对表明，QCBench 有 139 题来自 SciBench，其中 121 题是 SciBench 测试题，全部 39 道 Quantum 题都来自 SciBench。（HF filter 接口）
4. 此前调研几处原样转述了 ICLR'27 ChemHarness 的"在 UGPhysics + QCBench 上写入的冻结记忆使 SciBench 提升 7.2 和 11.4 分"以及"none comes from SciBench"。由于第 3 条所述的重叠，这个跨基准迁移结论很可能受到泄漏影响，此前调研没有指出。
5. 此前调研把 "SciBench-chem 229 题"当作固定数字。实际上当前发布版是 223 道测试题（105/38/33/47），229 题（107/39/34/49）是论文和 ChemAgent 仓库的旧版本，ChemToolAgent 用的就是 223 题版本。（https://datasets-server.huggingface.co/filter?dataset=xw27/scibench ，https://arxiv.org/html/2411.07228 ）
6. 此前调研说 ChemAgent 的评分是 "approximate numeric matching"，并把它与 SciBench 的数字直接并列。一手核查：ChemAgent 写明用 1% 相对容差，但表中的 Few-shot + Python 基线与 SciBench 原文（5% 容差、旧版 gpt-4）的数字完全相同，表内混用了不同的评分规则；Table 1 的平均是未加权平均（加权应为 58.28）。（https://arxiv.org/html/2501.06590 ）
7. 此前调研说 QCBench 是 "Large headroom"（bench_chem_llm）。QCBench 自己的容差消融显示，宽松容差下 o3 超过 80%；竞争者答辩里 Qwen3.8-27B 在 263 题上达到 75.3[缓存]。所谓大 headroom 主要来自过严的评分器。
8. 此前调研说 QCBench 有 "7 subfields (PhysChem 187, Inorg 46, Quantum 39, …)"，数字本身没错，但漏掉了 Biochemistry 24 题（按 scope 应排除），也没有说明 Quantum 子领域全部来自 SciBench。
9. 此前调研把 SciBench 的许可记为 "Public"。实际是 GitHub 仓库 MIT；HF 卡里的 license 写在 README 末尾，API 没有识别；题目源自受版权保护的教材。ChemAgent、QCBench、UGPhysics 三个 GitHub 仓库都没有 LICENSE 文件。

## 未能核实
- OpenReview（9Dl8rDNp33、kuhIqeVg0e、bq1JEgioLr、EmLiyZGvrR）今天的网页和 API 都要求人机验证，未绕过。ICLR'27 ChemHarness 的所有数字都来自早先会话缓存的 API 返回，不是今天第一手确认的；审稿分数、正文 PDF 和附录（包括它在 SciBench 上的分子集数字、"论文评分器"的具体定义、263 道 QCBench 测试题和 1,068 道 UGPhysics 测试题的构成，以及是否剔除了 QCBench 中的 SciBench 题）都无法核实。
- ACS 的 JCIM 落地页有 Cloudflare 验证，发表信息改用 Crossref 确认。期刊版与 arXiv v2 的内容是否一致未能核对。
- QCBench 与 SciBench **229 题旧版**（old 分支和 ChemAgent 仓库）之间的精确重叠数未测，只测了 HF 当前版（223 题）。
- 没有找到当前前沿模型（GPT-5 系、Claude 4/5 系、Gemini 3 系、开 thinking 的推理模型）在 SciBench-chem 或 QCBench 上的一手公开数字，所以饱和程度是根据 DeepSeek-V4.1-Flash（不开 thinking）和 2025 年的数字推断的。
- QCBench eval.py 对小量级科学计数法答案判错的问题是阅读源码得出的结论，没有运行验证。
- 题目来源教材（Atkins、McQuarrie、Levine 等）以及 OlympicArena / JEEBench 派生题的再分发许可没有逐一核实。
