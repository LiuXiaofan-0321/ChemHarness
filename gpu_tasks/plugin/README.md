# 插件实验 GPU 运行说明（A100，一台即可）

这一步只让两个开源模型对已准备好的题目逐题打分：每道题做一次前向计算，读出每个选项字母的概率，不生成长文本。插件和门控的训练都在 CPU 上完成，不在这里。

| 模型 | 显存（bf16） | 预计耗时（A100，11,766 个提示） |
|---|---|---|
| Qwen3-8B（关闭思考模式） | 约 17 GB | 约 30–60 分钟 |
| Llama-3.1-8B-Instruct | 约 17 GB | 约 30–60 分钟 |

40 GB 或 80 GB 的 A100 都可以。

## 0. 拿到输入文件（不能经过 GitHub）

输入文件是 `plugin_inputs.tar.gz`，在开发机的 `runs/plugin/plugin_inputs.tar.gz`。它含有 RxnOptBench 题目原文；该数据集的许可是非商业用途，所以只能私下拷贝（scp 或 U 盘），不要上传到公开仓库或网盘。

```bash
cd ChemHarness/gpu_tasks/plugin
tar xzf /path/to/plugin_inputs.tar.gz      # 解压后得到 plugin_inputs/prompts.jsonl
sha256sum plugin_inputs/prompts.jsonl      # 应为 8a9c9ec875b69994ced00a7ec9d3a864a22d62a36be1a349b81cd3b292c60c75
```

## 1. 环境

服务器上需要已装好带 CUDA 的 torch（任意 2.x 版本，与驱动匹配即可），然后安装其余依赖：

```bash
pip install -r requirements.txt            # transformers>=4.51（Qwen3 需要）、huggingface_hub、safetensors
python -c "import torch;print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0))"
```

## 2. 下载模型（每个约 16 GB）

Llama 是受限模型，需要两步准备：

1. 用你的 Hugging Face 账号打开 https://huggingface.co/meta-llama/Llama-3.1-8B-Instruct ，同意许可，等待批准。
2. `export HF_TOKEN=你的token`

然后下载：

```bash
python download.py                         # 下载到 ./models/Qwen3-8B 和 ./models/Llama-3.1-8B-Instruct
```

如果模型已经下在别处，跳过这一步，运行时指定路径：`export QWEN=/路径/Qwen3-8B LLAMA=/路径/Llama-3.1-8B-Instruct`。

## 3. 自检（每个模型约 2 分钟）

```bash
bash selftest.sh
```

每个模型的最后一行应该是 `PASS`。自检检查三件事：
- 选项字母都是单个 token；
- 字母上的概率总和大于 0.5，说明模型确实在回答字母；
- 批量计算和逐条计算的结果一致（bf16 的正常误差约在 0.01–0.1 之间）。

如果出现 `CHECK`，把屏幕输出整段发给我，先不要正式跑。

## 4. 正式运行

```bash
nohup bash run.sh plugin_inputs/prompts.jsonl > run.log 2>&1 &
tail -f run.log                            # 每 500 个提示打印一次进度和剩余时间
```

- 中途断了可以直接重跑同一条命令，已完成的提示会自动跳过。
- 显存不够时程序会自动把批次减半。也可以手动调小批次：编辑 `run.sh`，在 `python score_options.py` 那一行加上 `--max-batch-tokens 16384`。

## 5. 把结果发回

运行结束后会生成 `plugin_gpu_out.tar.gz`（约几十 MB）。它含有题目编号，同样只能私下传回。传回后放到开发机的 `runs/plugin/gpu_out/` 下并解压，分析由我这边运行：

```bash
.venv/bin/python -I scripts/plugin/analyze.py --gpu-dir runs/plugin/gpu_out/out
```

## 常见问题

- **`letter 'X' is not a single token`**：模型或分词器版本不对。确认用的是上面两个官方模型。
- **`unsupported model_type`**：只支持 Qwen3 和 Llama 两个系列。
- **下载 Llama 时报 401 或 403**：许可还没批准，或者没有设置 `HF_TOKEN`。
