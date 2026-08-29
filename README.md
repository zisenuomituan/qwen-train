# Qwen2.5-Coder-7B-Instruct QLoRA 微调（代码编写 + 规划）

面向 **6G 显存**，用 QLoRA（4bit NF4 量化 + LoRA）微调 `Qwen2.5-Coder-7B-Instruct`，
使其更擅长 **代码编写** 与 **任务规划**。

本仓库包含完整的训练脚本与已生成的数据集，克隆/解压后即可跑通全流程。

## 目录结构

```
├── train_qlora.py     QLoRA 微调训练脚本（主脚本）
├── generate_data.py   基础数据集生成脚本
├── append_data.py     追加「代码类」数据脚本
├── append_more.py     追加「对话/知识/代码解释」数据脚本
├── README.md          本说明
├── data/              已生成的数据集
│   ├── all.json       完整数据集（176 条）
│   ├── train.json     训练集（150 条）
│   └── val.json       验证集（26 条）
└── qwen-train-package.tar.gz  可分发打包版（含脚本+数据+README，解压即用）
```

> 注：训练产物目录 `output-qwen-coder-7b/` 在训练后生成，不在仓库内。

## 快速开始

### 1. 安装依赖（需在有 GPU 的机器）
```bash
pip install torch>=2.1 transformers>=4.43 peft>=0.11 trl datasets accelerate bitsandbytes
```

### 2. 训练
```bash
python3 train_qlora.py
```

脚本默认加载官方 safetensors 权重 `Qwen/Qwen2.5-Coder-7B-Instruct`（开箱即用）。
国内网络可先设镜像：`export HF_ENDPOINT=https://hf-mirror.com`。
若已有本地权重，修改 `train_qlora.py` 顶部的 `MODEL_NAME` 为对应路径（脚本也会自动检测本地目录）。

### 3. 数据集（可选）
仓库已含 `data/` 下的数据集，可直接使用；如需重新生成可运行：
```bash
python3 generate_data.py       # 生成基础数据
python3 append_data.py         # 追加代码类数据
python3 append_more.py         # 追加对话/知识/解释类数据
```

## 数据格式（Alpaca）

每条样本包含三个字段：
- `instruction`：目标任务/需求
- `input`：补充提示（可为空字符串）
- `output`：期望输出（代码 / 计划 / 回复）

## ⚠️ 注意事项

1. **训练必须用 safetensors 权重，不能用 .gguf**——GGUF 是量化推理格式，不能读进 transformers 训练。
2. **必须 GPU**：6G 显存 + QLoRA 4bit（脚本默认 `LOAD_IN_4BIT=True`）。显存 ≥16G 且想更好效果，可将 `LOAD_IN_4BIT=False` 走全精度 + 更高 LoRA r。
3. 本仓库数据（176 条）用于学习/演示，真实训练建议 ≥500 条、覆盖更多场景。

## 关键参数（`train_qlora.py` 顶部）

| 参数 | 默认 | 说明 |
|------|------|------|
| MODEL_NAME | Qwen/Qwen2.5-Coder-7B-Instruct | 基座模型 |
| LOAD_IN_4BIT | True | 4bit 量化，6G 显存必需 |
| USE_GRAD_CKPT | True | 梯度检查点，省显存 |
| LORA_R / LORA_ALPHA | 16 / 32 | LoRA 秩 & 缩放 |
| EPOCHS | 3 | 训练轮数 |
| BATCH_SIZE | 1 | 批量（配合 GRAD_ACCUM=4） |
| LRS | 2e-4 | 学习率 |
| MAX_LEN | 1024 | 序列最大长度 |
| OUT_DIR | ./output-qwen-coder-7b | 训练产物目录 |

## 训练后使用

产物在 `output-qwen-coder-7b/`，可用 peft + 基座合并，或直接加载 adapter 推理：
```python
from peft import PeftModel
model = PeftModel.from_pretrained(base_model, "output-qwen-coder-7b")
```

## License

本项目采用 **Apache License 2.0** 开源协议。

Copyright © 2026 蓝鲸公益 LJGY

详见 [LICENSE](LICENSE) 文件。依据 Apache-2.0，您可自由使用、修改、分发本项目，但需保留版权与许可声明。
