# GPU 实验包使用说明（E5 MADE 材料发现 / E7 OC20-Dense 催化）

> 写给在自己 GPU 服务器上跑实验的同学和老师。不需要懂机器学习，照着复制命令即可。
> 日期：2026-12-01
>
> 已经在一台没有 GPU 的电脑（8 核 CPU）上实际跑通的：安装（1.3 节的 `uv sync --frozen`）、全部自检；
> MADE 用真实的 DeepSeek 和真实的 orb-v3 势跑了 2 个体系的小 episode；OC20-Dense 用真实数据的一小部分
> （3 个完整体系）跑了整理、机器学习势、特征和查找任务。
> 没有实测过的（报错请把日志发回）：任何 GPU 上的运行、2.2 节（我们没有 Materials Project 密钥）、
> 2.6 节 MADE 自带的大模型智能体、第 6 节的 OC20 官方划分和 UMA 模型、OC20 全量 LMDB（只用其中 364 个构型测过读取）。

---

## 0. 一页看懂

| | 任务一：MADE（E5） | 任务二：OC20-Dense（E7） |
| --- | --- | --- |
| 一句话 | 让大模型提议新的晶体结构，用机器学习势（相当于一个便宜的"计算实验"）检验是否稳定，比较"有账本"和"没账本"谁找到的新材料多 | 一个催化剂表面上，吸附分子可以放在很多位置；每个体系最多只能"查" k 次 DFT 能量，看谁能更快找到能量最低的位置 |
| GPU 干什么 | 每提一个结构，就用 orb-v3 势做一次结构弛豫（几十到几百步） | 对 8.6 万个"吸附构型"各做一次机器学习势弛豫，得到先验能量 |
| 预计 GPU 时间 | 约 10–50 GPU 小时（单进程累计，大头是 MADE 随机基线）；时间主要花在等大模型和 CPU 计算上，一张卡同时开 6–8 个进程约 10–20 小时跑完 | 单点能约 1–3 小时；弛豫约 40–200 GPU 小时，开 8 个进程约 15–70 小时 |
| 大模型 API 费 | DeepSeek：每个 episode 实测约 $0.009（deepseek-flash），deepseek-v4-pro 约贵 4 倍；全部约 $20–40 | 不用大模型 |
| 是否依赖账本代码 | 带账本的那一组要用 `chemharness/ledger.py`（还在完善，跑之前用 2.5 节的命令检查）；其余几组现在就能跑 | GPU 部分不依赖；最后一步（CPU，几分钟）可以拿回来在本地跑 |
| 跑完发回什么 | 见第 4 节 | 见第 4 节 |

时间估计的依据见第 5 节，**第一次运行请先做"校准"（2.3 节），用实测数字代替估计。**

---

## 1. 准备工作（两个任务共用，只做一次）

### 1.1 硬件和系统

- Linux（x86_64），NVIDIA 显卡一张或多张。A100 / H100 / L40S / RTX 4090 都可以；每个进程占显存 1–3 GB，24 GB 以上即可同时开多个进程。MADE 原论文用的是 T4。
- NVIDIA 驱动 ≥ 525（建议 ≥ 550）。环境里的 PyTorch 2.9.1 是 CUDA 12.8 版本，自带 CUDA 运行库，不需要另装 CUDA。
- CPU ≥ 16 核，内存 ≥ 32 GB（MADE 每步要在 CPU 上算相图和结构比对）。
- 硬盘：MADE 环境约 5 GB；OC20-Dense 约 15 GB（压缩包 0.7 GB + 解压后 10.5 GB + 结果）。
- 能访问外网：GitHub、PyPI、materialsproject.org、api.deepseek.com、dl.fbaipublicfiles.com。

### 1.2 设几个路径变量（之后每次开新终端都先执行一遍）

```bash
export CH=$HOME/ChemHarness          # ChemHarness 代码仓库的位置
export MADE=$HOME/MADE               # MADE 官方仓库的位置
export PY=$MADE/.venv/bin/python     # 统一用这个 Python
export OC20=$HOME/data/oc20dense     # OC20-Dense 数据放这里（需要约 15 GB）
export OMP_NUM_THREADS=4             # 同时开多个进程时，避免每个进程都抢满所有 CPU 核
```

如果 ChemHarness 仓库还不在服务器上，用你们平时的方式 `git clone` 到 `$CH`。

### 1.3 安装环境（约 10 分钟）

两个任务共用同一个环境：就是 MADE 官方锁定的环境（版本全部写死，保证和论文一致）。

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source $HOME/.local/bin/env
```

```bash
git clone https://github.com/diffractivelabs/MADE.git $MADE
cd $MADE
git checkout bffda0c9a1fa1904b35c0ef67b455881c975df86
uv sync --frozen
```

检查 GPU 是否可用（最后应打印 `True`）：

```bash
$PY -c "import torch, made, orb_models, lmdb, openai; print(torch.__version__, torch.cuda.is_available())"
```

> 不要用 `pip install made` 或不带版本号的 `pip install orb-models`：新版 orb-models 改了接口，MADE 会直接报错（我们实测遇到过）。
> 如果不能用 uv，可以新建 Python 3.12 虚拟环境后 `pip install -r $CH/gpu_tasks/made/requirements.txt`，再 `pip install --no-deps -e $MADE`。

### 1.4 填写密钥

大模型的密钥放在一个文件里，代码会自动读取，不会写进日志。只有 MADE 任务会调用大模型，OC20-Dense 不需要。

**推荐用 GPT（2026-12-02 起 DeepSeek 和智谱账户都没有余额）**：

```bash
mkdir -p ~/.config/chemharness
cat > ~/.config/chemharness/secrets.env <<'EOF'
OPENAI_API_KEY=sk-在这里填（GPT 中转的 key，并发 20 的那个）
OPENAI_BASE_URL=https://ikuntoken.xyz/v1
OPENAI_EXTRA_HEADERS={"x-openai-actor-authorization": "local-image-extension"}
EOF
chmod 600 ~/.config/chemharness/secrets.env
```

然后在下面所有 `run_made.py` 命令后面加上 `--model gpt-6-luna`（默认值是 `deepseek-flash`）。

如果用 DeepSeek 或智谱，就换成 `DEEPSEEK_API_KEY=...` 或 `ZHIPU_API_KEY=...` 两行，并保持默认模型。

MADE 还需要 Materials Project 的免费密钥（只在 2.2 节用一次）：到 https://next-gen.materialsproject.org/api 注册登录后复制 API key。

```bash
export MATERIALS_PROJECT_API_KEY=在这里填
```

### 1.5 自检（约 3 分钟，不用 GPU、不花钱）

```bash
cd $CH
MADE_ROOT=$MADE $PY -m pytest -q gpu_tasks/made/tests gpu_tasks/oc20dense/tests
```

看到 `52 passed` 之类、没有 `failed` 就说明安装正确（如果账本代码暂时加载不了，会显示 1 个 `skipped`，也没关系）。

---

## 2. 任务一：MADE 材料发现（E5）

### 2.1 这个实验在做什么

MADE 是 ICML 2026 的一个"闭环找新材料"基准：给定一组元素（比如 Al、Li、V），智能体每次提出一个晶体结构，
由机器学习势 orb-v3 把结构放松并算能量；如果它离"凸包"不到 0.1 eV/原子、而且是以前没有的结构，就算发现了一个新材料。
每个体系只有 50 次计算机会。我们的做法：每一轮让大模型（DeepSeek）一次提 20 个候选并给出"稳定的概率"，
再由决策规则挑出要计算的那几个。对比的几组：

- `greedy`：不用记忆，直接挑大模型打分最高的（基线）；
- `ledger`：我们的方法（Δ-Ledger），用以前体系里"大模型打分 vs. 实际结果"的偏差来修正打分；
- `retrieval`：最简单的检索记忆（把以前相似体系的结果写进提示词）；
- `made:random_generator_baseline`：MADE 自带的随机基线，用来算论文里的 AF、EF 指标。

体系顺序：先在 20 个三元、四元金属间化合物上"积累经验"（write），然后冻结记忆，在 10 个五元金属间化合物（近迁移）和
15 个硫族化物/卤化物/氧化物（远迁移）上测试。体系清单见 `made/systems.json`（金属间化合物来自 MADE 仓库，
其余来自论文表 3，每类取第 1、3、5、7、9 个）。

### 2.2 冻结 Materials Project 数据（只做一次，约 10–20 分钟，不用 GPU）

MADE 原代码每次都在线查询 Materials Project，而这个数据库会更新。我们一次性下载 60 个体系的数据存下来，之后一直用这份：

```bash
cd $CH
$PY gpu_tasks/made/prepare_made_data.py --made-root $MADE --out $CH/data/made_frozen_mp
```

结束时会打印每个体系的条目数，并写 `data/made_frozen_mp/manifest.json`（记录数据库版本）。

### 2.3 校准：先跑一个体系，测时间（约 10 分钟）

```bash
cd $CH
$PY gpu_tasks/made/run_made.py --made-root $MADE --data-dir $CH/data/made_frozen_mp \
    --run-name calib --policies greedy --phases write --only-systems Al-Li-V --seeds 0
```

看实测用时（oracle 秒数、大模型费用、总用时）：

```bash
$PY -c "import json; [print(e['episode_uid'], e['oracle'], e['llm'], e['wall_seconds']) for e in map(json.loads, open('$CH/runs/gpu/made/calib/episodes.jsonl'))]"
```

把这行输出发给我们，我们据此修正第 5 节的估计。

### 2.4 现在就能跑的部分（不依赖账本代码）

（1）MADE 自带随机基线：每个体系 5 次，算 AF/EF 必需。三个阶段分三个进程同时跑：

```bash
cd $CH
mkdir -p runs/gpu/made
for ph in write near far; do
  $PY gpu_tasks/made/run_made_baseline.py --made-root $MADE --data-dir $CH/data/made_frozen_mp \
      --agent random_generator_baseline --episodes 5 --phases $ph --run-name made_random_$ph \
      > runs/gpu/made/made_random_$ph.log 2>&1 &
done
wait
```

（2）不用记忆的基线 `greedy` 和检索记忆 `retrieval`：两个底座模型 × 3 个随机种子，共 6 个进程同时跑：

```bash
cd $CH
for m in deepseek-flash deepseek-v4-pro; do
  for s in 0 1 2; do
    $PY gpu_tasks/made/run_made.py --made-root $MADE --data-dir $CH/data/made_frozen_mp \
        --run-name e5_${m}_s$s --model $m --policies greedy retrieval --seeds $s \
        > runs/gpu/made/e5_${m}_s$s.log 2>&1 &
  done
done
wait
```

### 2.5 账本代码写好以后再跑的部分

先确认账本能加载（打印 `ledger ok` 才继续；它会经过 `gpu_tasks/common/ledger_adapter.py` 接到 `chemharness/ledger.py`）：

```bash
cd $CH && git pull && $PY -c "from gpu_tasks.common.policy_api import load_policy; load_policy('ledger'); print('ledger ok')"
```

用**同样的 run-name** 再跑一遍、只加 `ledger`。已经跑完的 episode 会自动跳过；大模型第一轮的回答和已算过的结构都有缓存，所以和 `greedy` 是严格配对的：

```bash
cd $CH
for m in deepseek-flash deepseek-v4-pro; do
  for s in 0 1 2; do
    $PY gpu_tasks/made/run_made.py --made-root $MADE --data-dir $CH/data/made_frozen_mp \
        --run-name e5_${m}_s$s --model $m --policies ledger --seeds $s \
        > runs/gpu/made/e5_${m}_s${s}_ledger.log 2>&1 &
  done
done
wait
```

**K3 关卡试点（12-22 前）**：如果时间紧，先只跑 1 个底座、6 个体系、3 个种子，看波动和费用：

```bash
cd $CH
for s in 0 1 2; do
  $PY gpu_tasks/made/run_made.py --made-root $MADE --data-dir $CH/data/made_frozen_mp \
      --run-name k3_s$s --model deepseek-flash --policies greedy ledger --phases write \
      --max-systems-per-phase 6 --seeds $s > runs/gpu/made/k3_s$s.log 2>&1 &
done
wait
```

### 2.6 （可选）MADE 自带的大模型智能体，作为参照，只跑少量体系

这个智能体还要用 Chemeleon 生成模型（第一次运行会从 Figshare 下载权重）和 MACE 势打分，比我们的方法慢很多。
它通过 litellm 调用模型；下面用 DeepSeek（**这一步我们没能在本机测试**，如报错请把日志发回）：

```bash
cd $CH
export DEEPSEEK_API_KEY=$(grep '^DEEPSEEK_API_KEY=' ~/.config/chemharness/secrets.env | cut -d= -f2-)
$PY gpu_tasks/made/run_made_baseline.py --made-root $MADE --data-dir $CH/data/made_frozen_mp \
    --agent llm_react_orchestrator --episodes 1 --max-systems-per-phase 2 \
    --agent-override "agent.llm_config.model=deepseek/deepseek-flash" --run-name made_orch \
    > runs/gpu/made/made_orch.log 2>&1
```

### 2.7 出表（CPU，几秒钟）

```bash
cd $CH
$PY gpu_tasks/made/analyze_made.py runs/gpu/made/e5_* runs/gpu/made/made_random_* \
    --reference greedy --out runs/gpu/made/analysis
```

输出 `runs/gpu/made/analysis/`：`episodes_table.csv`（每个 episode 一行）、`summary.json`（各方法各阶段的 AF、EF、AUDC、mSUN，
以及"账本减基线"的配对差和置信区间）、`discovery_curves.png`（发现曲线）。

### 2.8 每个 run 目录里的文件

| 文件 | 内容 |
| --- | --- |
| `episodes.jsonl` | 每个 episode 一行：发现曲线、mSUN、AUDC、大模型 token 与费用、oracle 用时与步数 |
| `records.jsonl` | 每次 oracle 计算一行：候选的化学特征、先验打分、是否稳定且新、能量、离凸包距离 |
| `candidates.jsonl` | 每轮大模型提出的全部候选（选中的和没选中的都在） |
| `rounds.jsonl` | 每次大模型调用的记录（token、费用、解析失败数、被过滤原因） |
| `selected_structures.jsonl` | 送去计算的结构（pymatgen 格式），以后做 DFT 抽查用 |
| `memory/*.json` | 学习阶段结束时记忆的大小和账本状态 |
| `run_config.json` | 命令行参数、软件版本、GPU 型号、代码版本 |

上一级目录 `runs/gpu/made/` 里还有两个缓存：`oracle_cache.sqlite`（算过的结构）和 `llm_cache.sqlite`（大模型的回答）。**中途断了，用同样的命令重跑即可自动续跑。**

---

## 3. 任务二：OC20-Dense 催化（E7）

### 3.1 这个实验在做什么

OC20-Dense（Meta 发布，CC-BY-4.0）有 973 个"吸附分子 + 催化剂表面"体系，每个体系把分子摆在几十到几百个不同位置（共 85,658 个构型），
其中 65,073 个有 DFT 算好的吸附能。任务：每个体系最多查 k 个构型的 DFT 能量（k = 1、3、5、10），
如果查到的最低能量和真正最低值相差不超过 0.1 eV，就算成功。对比：随机挑、按化学经验挑（优先对称位点、配位多的位点）、
按机器学习势能量排序挑、机器学习势 + 账本修正。账本在"分布内"体系上学习机器学习势的系统偏差，然后冻结，
在三种"分布外"体系上测试（新吸附分子、新催化剂、两者都新）。

**GPU 只用于第 3.3 步**（给每个构型算机器学习势能量）。其余步骤都是 CPU。

### 3.2 下载并整理数据（约 30–60 分钟，下载 0.7 GB，解压后 10.5 GB）

```bash
cd $CH
$PY gpu_tasks/oc20dense/prepare_oc20dense.py --out $OC20
```

结束时打印体系数、构型数和划分统计，并写出 `$OC20/index.csv`、`$OC20/systems.csv`、`$OC20/structures/`。

说明：公开数据里**没有**官方的 ID / OOD 子划分标签（我们查过映射文件的所有字段）。默认用我们自己的划分（`split_proxy`）：
按吸附分子和催化剂元素组合各随机分一半，得到 ID / OOD-ads / OOD-cat / OOD-both 四组，各约 25%，保证测试组的分子或催化剂在学习组里从未出现。
官方标签可以从 OC20 的验证集文件恢复（需另下 8.6 GB + 0.2 GB），命令见第 6 节"官方划分"。

### 3.3 机器学习势计算（GPU）

先做单点能（快，约 1–3 小时），马上就能得到一套可用的先验。下面开 4 个进程：

```bash
cd $CH
for i in 0 1 2 3; do
  $PY gpu_tasks/oc20dense/mlip_singlepoints.py --data $OC20 --mode sp --shard $i --num-shards 4 \
      > $OC20/sp_$i.log 2>&1 &
done
wait
```

再做结构弛豫（正式结果用这个，时间长）。开 8 个进程；有多张卡时用 `CUDA_VISIBLE_DEVICES` 分到不同的卡上：

```bash
cd $CH
for i in 0 1 2 3 4 5 6 7; do
  CUDA_VISIBLE_DEVICES=$((i % 1)) $PY gpu_tasks/oc20dense/mlip_singlepoints.py --data $OC20 --mode relax \
      --shard $i --num-shards 8 > $OC20/relax_$i.log 2>&1 &
done
wait
```

（只有 1 张卡时保持 `i % 1`；有 2 张卡改成 `i % 2`，依此类推。）日志里每处理完一个体系打印一行，含"每个构型几秒"。
中途断了，同样命令重跑会跳过已算完的构型。默认模型是 `orb-v3-conservative-inf-omat`（Apache-2.0，和 MADE 用的是同一个）；
想更快可以加 `--model orb-v3-direct-20-omat`。UMA 模型的权重需要在 Hugging Face 申请，见第 6 节。

### 3.4 位点特征（CPU，约 10–30 分钟）

```bash
cd $CH
$PY gpu_tasks/oc20dense/site_features.py --data $OC20 --mlip-tag orb-v3-conservative-inf-omat_relax
```

### 3.5 跑预算查找任务（CPU，几分钟）

`ledger` 是我们的方法；`toy_ledger` 只是测试用的简化替身（不能写进论文），留着做对照。如果 `ledger` 加载失败，先去掉它，只跑其余几组：

```bash
cd $CH
$PY gpu_tasks/oc20dense/run_pool_stream.py --data $OC20 --mlip-tag orb-v3-conservative-inf-omat_relax \
    --policies random heuristic mlip ledger toy_ledger --ks 1 3 5 10 --seeds 0 1 2 --run-name e7_relax
```

用单点能的先验也跑一遍（把 `relax` 换成 `sp`）：

```bash
cd $CH
$PY gpu_tasks/oc20dense/run_pool_stream.py --data $OC20 --mlip-tag orb-v3-conservative-inf-omat_sp \
    --policies random heuristic mlip ledger toy_ledger --ks 1 3 5 10 --seeds 0 1 2 --run-name e7_sp
```

屏幕上会打印每种方法在每个 k、每个划分上的成功率（带 95% 置信区间），以及和"按势能排序"相比的配对差（McNemar 检验）。
输出在 `runs/gpu/oc20dense/<run-name>/`：`results.csv`（每个体系一行）、`summary.json`、`decisions.jsonl`（每次查询一行）。

---

## 4. 跑完把什么发回来

用下面的命令打成两个压缩包，通过网盘或 scp 发给我们（不要直接提交到 git，文件可能有几百 MB）。
我们收到后解压到仓库根目录，文件会落在 `runs/gpu/made/`、`runs/gpu/oc20dense/` 和 `data/made_frozen_mp/` 下。

MADE（E5）：

```bash
cd $CH
tar czf made_results.tar.gz runs/gpu/made data/made_frozen_mp
```

OC20-Dense（E7）：原始数据和结构文件很大不用发，只发索引、机器学习势结果、特征、日志和任务结果。
先把它们复制到仓库的 `runs/gpu/oc20dense/data/`，再打包：

```bash
mkdir -p $CH/runs/gpu/oc20dense/data
rsync -a --exclude raw --exclude structures --exclude relaxed $OC20/ $CH/runs/gpu/oc20dense/data/
cd $CH
tar czf oc20dense_results.tar.gz runs/gpu/oc20dense
```

有了这些文件，我们在本地（不用 GPU）就能用正式的账本重跑 3.5 步。
如果网盘空间够，再额外打包 `mlip/*/relaxed/`（弛豫后的结构，约几百 MB），以后可以改特征而不必重算。

---

## 5. 时间和费用是怎么估出来的

在本机 CPU 上的实测（2026-12-01）：

- 一个完整的 MADE episode（Al-Li-V，50 次计算，deepseek-flash + orb-v3，CPU）：总用时 142 秒，其中势函数 93 秒
  （35 次新弛豫，共 832 步，中位数 21 步、最多 53 步，每步约 0.11 秒；另有 15 次命中缓存），大模型 10 轮、
  共 2.9 万输入 token + 0.8 万输出 token、$0.009。注意：这次用的是本机拼出来的简化"已知相"数据（没有 MP 密钥），
  真实数据里已知相更多，CPU 上的结构比对会更慢。
- orb-v3 放松 MADE 随机基线用的随机结构（8–16 原子）：170–250 步，最多 500 步。
- 一个 OC20-Dense 构型（49 原子）：单点能 CPU 0.5 秒；弛豫到 0.05 eV/Å 用了 37 步、每步 0.36 秒。
- DeepSeek（deepseek-flash）每轮提 20 个候选：约 2,000–5,000 个输入 token、800–1,600 个输出 token，约 $0.001，用时 4–10 秒。

换算到 GPU 的假设：小结构（≤20 原子）每步 15–30 毫秒，100 原子左右的表面每步 30–60 毫秒（主要卡在启动开销，GPU 远没有吃满，所以同时开多个进程很划算）。

| 部分 | 数量 | 每个 | 合计（单进程 GPU 小时） |
| --- | --- | --- | --- |
| E5 我们的 episode（3 组方法 × 2 底座 × 3 种子 × 45 体系） | 810 个 | GPU 约 0.2–1 分钟（约 800–2000 步）；墙钟 2–6 分钟 | 3–15 |
| E5 每个体系第一次的已知相重算（之后走缓存） | 45 个 | 0.5–3 分钟 | 0.5–2 |
| E5 MADE 随机基线（45 体系 × 5 次） | 225 个 | 2–12 分钟 | 8–45 |
| E5 MADE 自带大模型智能体（可选，少量） | 约 6 个 | 不确定 | 约 5 |
| E7 单点能 | 85,658 构型 | 0.05–0.1 秒 | 1–3 |
| E7 弛豫（≤300 步，0.05 eV/Å） | 85,658 构型 | 1.5–9 秒 | 40–200 |

E5 的墙钟时间主要花在等大模型回答和 CPU 上的相图与结构比对，而不是 GPU；6–8 个进程同时跑，一张卡约 10–20 小时能跑完。
这比原计划（100–300 GPU 小时）低很多，原因是我们的候选来自对称原型，弛豫只要几十步。五元体系的已知相多、CPU 开销大，
**请以 2.3 节的实测为准**。

---

## 6. 常见问题

- **`ModuleNotFoundError: orb_models.forcefield.calculator`**：装了新版 orb-models。回到 1.3 节，在 MADE 目录里执行 `uv sync --frozen`。
- **`torch.cuda.is_available()` 是 False**：驱动太旧（需要 ≥ 525）或者没装驱动；用 `nvidia-smi` 查看。
- **`cannot load policy 'ledger'`**：账本代码还没合入或接口改了，先 `git pull`；还不行就把报错发回。在那之前只跑 2.4 节的内容。
- **`MATERIALS_PROJECT_API_KEY` 相关报错**：只有 2.2 节需要；确认 `export` 过，且密钥是新版网站上的。
- **`missing frozen data for ...`**：2.2 节没有跑完，重跑 2.2（已下载的体系会跳过）。
- **DeepSeek 报 401 / 402**：密钥错或余额不足；报超时会自动重试。
- **程序中途停了**：用完全相同的命令重跑，会从断点继续（已完成的 episode / 构型会跳过）。
- **显存不够（CUDA out of memory）**：减少同时运行的进程数。
- **GPU 利用率很低**：正常，结构很小。可以多开进程（MADE 每个种子一个进程；OC20 增加 `--num-shards`）。
- **看到 `weights_only` 或 `cuequivariance` 的警告**：可以忽略。
- **OC20 官方划分（可选）**：下载 OC20 的 IS2RE 验证集文件（8.6 GB）和映射文件后，给 `prepare_oc20dense.py` 加两个参数，划分标签会写进 `systems.csv` 的 `split_official` 列，跑任务时加 `--split-col split_official`。这一步我们没有实际测试过。

```bash
cd $OC20/raw
curl -LO https://dl.fbaipublicfiles.com/opencatalystproject/data/is2res_train_val_test_lmdbs.tar.gz
curl -LO https://dl.fbaipublicfiles.com/opencatalystproject/data/oc20_data_mapping.pkl
tar xzf is2res_train_val_test_lmdbs.tar.gz
cd $CH
$PY gpu_tasks/oc20dense/prepare_oc20dense.py --out $OC20 \
    --oc20-val-lmdb-dir $OC20/raw/is2res_train_val_test_lmdbs/data/is2re/all \
    --oc20-mapping $OC20/raw/oc20_data_mapping.pkl
```

（解压后的目录名以实际为准：里面应有 `val_id`、`val_ood_ads`、`val_ood_cat`、`val_ood_both` 四个子目录，各含 `data.lmdb`。）

- **UMA 模型（可选）**：权重需要先在 https://huggingface.co/facebook/UMA 同意许可，再 `huggingface-cli login`；
  并且要单独建一个环境 `pip install fairchem-core ase lmdb numpy`，然后 `mlip_singlepoints.py --model uma-s-1p1`。

有任何报错，把对应的 `.log` 文件和命令发给我们即可。
