#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#### QLoRA 微调 Qwen2.5-Coder-7B-Instruct（代码编写 + 规划）
#### 面向 6G 显存：4bit NF4 量化 + LoRA + gradient checkpointing

# 安装依赖（先手动执行，或取消注释自动装）：
# pip install torch>=2.1 transformers>=4.43 peft>=0.11 trl datasets accelerate bitsandbytes

import os
import sys
import torch
import json
from datasets import load_dataset
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    BitsAndBytesConfig,
    TrainingArguments,
    set_seed,
)
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from trl import SFTTrainer

# ============ 配置区 ============
# 训练必须用 safetensors 权重（.gguf 是推理格式，不能用于训练）
# 官方模型名：Qwen/Qwen2.5-Coder-7B-Instruct
# 若已有本地权重，可改成本地路径，如 "./Qwen2.5-Coder-7B-Instruct"
MODEL_NAME = "Qwen/Qwen2.5-Coder-7B-Instruct"

# 自动检测本地权重：若本目录或 data 下存在模型文件夹，则优先使用本地
_LOCAL_MODEL_DIRS = [
    "./Qwen2.5-Coder-7B-Instruct",
    "./Qwen2.5-Coder-7B",
    "./qwen2.5-coder-7b",
]
import os as _os
for _d in _LOCAL_MODEL_DIRS:
    if _os.path.isdir(_d) and any(f.endswith(".safetensors") for f in _os.listdir(_d)):
        MODEL_NAME = _d
        print(f"[提示] 检测到本地模型权重，使用: {_d}")
        break
LOAD_IN_4BIT = True       # 6G 显存必须 True（QLoRA）
USE_GRAD_CKPT = True      # 梯度检查点，省显存
MAX_LEN = 1024            # 序列长度
LORA_R = 16
LORA_ALPHA = 32
LORA_DROPOUT = 0.05
LORA_TARGET = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]
EPOCHS = 3
BATCH_SIZE = 1            # 加大需对应减小 gradient_accumulation
GRAD_ACCUM = 4
LRS = 2e-4
OUT_DIR = "./output-qwen-coder-7b"

# ============ 训练数据 ============
DATASET = "./data/train.json"
VAL_DATASET = "./data/val.json"

def format_chat(sample: dict) -> str:
    """把 Alpaca(instruction/input/output) 转成 chat 模板。"""
    instruction = sample.get("instruction", "")
    inp = sample.get("input", "")
    out = sample.get("output", "")
    parts = [f"<|im_start|>system\n你是一个擅长代码编写与任务规划的助手。<|im_end|>\n"]
    # 构造用户 prompt
    if inp and inp != "":
        user = f"{instruction}\n\n{inp}"
    else:
        user = instruction
    parts.append(f"<|im_start|>user\n{user}<|im_end|>\n")
    parts.append(f"<|im_start|>assistant\n{out}<|im_end|>")
    return "".join(parts)

def preprocess(examples):
    texts = [format_chat(s) for s in examples]
    return {"text": texts}

def load_local_dataset():
    data = []
    for path in (DATASET, VAL_DATASET):
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                data.extend(json.load(f))
    # 实际分发: 单文件 all.json; 这里简化为把 train.json 当训练集
    ds = load_dataset("json", data_files={"train": DATASET, "test": VAL_DATASET})
    # 用 map 转为 text 列
    ds = ds.map(lambda x: {"text": [format_chat(s) for s in x["instruction"]]}, remove_columns=ds["train"].column_names)
    return ds

def main():
    set_seed(42)

    # ---- 量化配置（QLoRA，6G显存关键）----
    bnb_config = None
    if LOAD_IN_4BIT:
        bnb_config = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=torch.bfloat16,
        )

    print(f"加载模型: {MODEL_NAME}")
    try:
        model = AutoModelForCausalLM.from_pretrained(
            MODEL_NAME,
            quantization_config=bnb_config,
            device_map="auto",
            trust_remote_code=True,
            torch_dtype=torch.bfloat16 if not LOAD_IN_4BIT else None,
        )
        tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME, trust_remote_code=True)
    except Exception as e:
        print(f"[错误] 加载模型失败: {e}")
        print("提示: 训练需 safetensors 格式权重，非 .gguf。请用官方模型名 Qwen/Qwen2.5-Coder-7B-Instruct")
        sys.exit(1)

    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    # ---- 准备模型做 kbit 训练 ----
    if LOAD_IN_4BIT:
        model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=USE_GRAD_CKPT)

    # ---- LoRA 配置 ----
    lora_config = LoraConfig(
        r=LORA_R,
        lora_alpha=LORA_ALPHA,
        lora_dropout=LORA_DROPOUT,
        target_modules=LORA_TARGET,
        bias="none",
        task_type="CAUSAL_LM",
    )
    model = get_peft_model(model, lora_config)
    model.print_trainable_parameters()

    # ---- 加载数据 ----
    try:
        dataset = load_local_dataset()
    except Exception as e:
        print(f"[错误] 数据加载失败: {e}")
        sys.exit(1)

    # ---- 训练参数 ----
    training_args = TrainingArguments(
        output_dir=OUT_DIR,
        num_train_epochs=EPOCHS,
        per_device_train_batch_size=BATCH_SIZE,
        gradient_accumulation_steps=GRAD_ACCUM,
        learning_rate=LRS,
        lr_scheduler_type="cosine",
        warmup_ratio=0.05,
        logging_steps=1,
        save_steps=50,
        save_total_limit=2,
        evaluation_strategy="epoch" if VAL_DATASET else "no",
        fp16=True if not LOAD_IN_4BIT else False,
        bf16=False,
        gradient_checkpointing=USE_GRAD_CKPT,
        report_to="none",
        remove_unused_columns=False,
    )

    # ---- Trainer ----
    trainer = SFTTrainer(
        model=model,
        args=training_args,
        train_dataset=dataset["train"],
        eval_dataset=dataset.get("test") if VAL_DATASET else None,
        tokenizer=tokenizer,
        max_seq_length=MAX_LEN,
        data_collator=lambda samples: tokenizer(
            [s["text"] for s in samples], truncation=True, max_length=MAX_LEN, padding=True,
            return_tensors="pt"
        ),
    )

    print("开始训练...")
    trainer.train()

    # ---- 保存 ----
    trainer.save_model(OUT_DIR)
    tokenizer.save_pretrained(OUT_DIR)
    print(f"训练完成，模型已保存到 {OUT_DIR}")

    # ---- 测试推理 ----
    print("\n=== 测试模型 ===")
    model.eval()
    prompt = "<|im_start|>user\n写一个 Python 函数判断回文<|im_end|>\n<|im_start|>assistant\n"
    inputs = tokenizer(prompt, return_tensors="pt").to(model.device)
    with torch.no_grad():
        out = model.generate(**inputs, max_new_tokens=120, do_sample=False)
    print(tokenizer.decode(out[0], skip_special_tokens=True))

if __name__ == "__main__":
    main()
