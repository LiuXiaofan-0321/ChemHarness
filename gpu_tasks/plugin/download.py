"""Download the two models into ./models (about 16 GB each). Llama is gated: accept the licence on
https://huggingface.co/meta-llama/Llama-3.1-8B-Instruct first, then `export HF_TOKEN=...` before running this."""
import os
from huggingface_hub import snapshot_download

for repo, d in (("Qwen/Qwen3-8B", "models/Qwen3-8B"), ("meta-llama/Llama-3.1-8B-Instruct", "models/Llama-3.1-8B-Instruct")):
    path = snapshot_download(repo, local_dir=d, token=os.environ.get("HF_TOKEN"),
                             allow_patterns=["*.json", "*.safetensors", "*.txt", "*.model", "tokenizer*"])
    print("ok", repo, "->", path)
