"""Train Alex's habits into Gemma 4 E2B with DPO and a small LoRA, ReadyArt scotoma-2's recipe at E2B size.

Runs where there is a free GPU (a Kaggle notebook: Settings -> Accelerator -> GPU T4 x1). It does not
need a paid service. tools/alex_training/kaggle_train_alex.ipynb runs this file. Output: a LoRA adapter
(a few dozen MB) in --out, plus a merged copy when --merge is given (for converting to one GGUF file).

What is verified and what is not (2026-12-02): the whole script ran end to end on CPU in the sandbox with
a tiny test model (--smoke). It has NOT run on Gemma 4 E2B itself: the sandbox has no GPU and 7 GB of RAM.
Loading Gemma 4 E2B as a text-only model is the least certain step, so the loader tries the text class,
then the multimodal class, and says which one it used.

Usage (Kaggle): python tools/alex_training/train_dpo.py --model google/gemma-4-E2B-it --out /kaggle/working/alex-lora
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
LORA_TARGETS = r".*(?:language_model|model\.layers).*\.(?:q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj)$"


def load_rows(data: Path, limit: int = 0, seed: int = 20261202):
    template = (data / "system_template.txt").read_text(encoding="utf-8")
    rows = []
    with (data / "pairs.jsonl").open(encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            system = template.replace("{PEQ}", r["peq"])
            prompt = [{"role": "system", "content": system}, *r["history"], {"role": "user", "content": r["user"]}]
            rows.append({"prompt": prompt, "chosen": [{"role": "assistant", "content": r["chosen"]}],
                         "rejected": [{"role": "assistant", "content": r["rejected"]}], "family": r["family"]})
    random.Random(seed).shuffle(rows)
    return rows[:limit] if limit else rows


def load_model(name: str, dtype, quantize: bool):
    import transformers
    kwargs = {"dtype": dtype}
    if quantize:
        kwargs["quantization_config"] = transformers.BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=dtype, bnb_4bit_use_double_quant=True)
        kwargs["device_map"] = {"": 0}
    errors = []
    for cls_name in ("AutoModelForCausalLM", "AutoModelForImageTextToText", "AutoModelForMultimodalLM"):
        cls = getattr(transformers, cls_name, None)
        if cls is None:
            continue
        try:
            model = cls.from_pretrained(name, **kwargs)
            print(f"loaded {name} with {cls_name}")
            return model
        except Exception as exc:  # the next class may fit this architecture
            errors.append(f"{cls_name}: {type(exc).__name__}: {str(exc)[:200]}")
    raise RuntimeError("could not load the model:\n" + "\n".join(errors))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="google/gemma-4-E2B-it")
    ap.add_argument("--data", type=Path, default=HERE / "data")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--epochs", type=float, default=1.0)
    ap.add_argument("--beta", type=float, default=0.1)
    ap.add_argument("--lr", type=float, default=5e-5)   # LoRA, not full weights
    ap.add_argument("--rank", type=int, default=16)
    ap.add_argument("--max-length", type=int, default=2048)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--merge", action="store_true", help="also save base+LoRA merged (for one GGUF file)")
    ap.add_argument("--smoke", action="store_true", help="CPU check with a tiny model; trains a few steps only")
    args = ap.parse_args()

    import torch
    from peft import LoraConfig
    from transformers import AutoTokenizer
    from datasets import Dataset
    from trl import DPOConfig, DPOTrainer

    gpu = torch.cuda.is_available()
    dtype = torch.float16 if gpu else torch.float32       # T4 has no fast bf16
    rows = load_rows(args.data, limit=8 if args.smoke else args.limit)
    print({"pairs": len(rows), "families": {f: sum(r["family"] == f for r in rows) for f in sorted({r["family"] for r in rows})}})
    tokenizer = AutoTokenizer.from_pretrained(args.model)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = load_model(args.model, dtype, quantize=gpu and not args.smoke)
    if gpu and not args.smoke:
        from peft import prepare_model_for_kbit_training
        model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
    peft_config = LoraConfig(r=args.rank, lora_alpha=2 * args.rank, lora_dropout=0.05, bias="none",
                             task_type="CAUSAL_LM", target_modules=LORA_TARGETS)
    config = DPOConfig(
        output_dir=str(args.out / "checkpoints"), beta=args.beta, learning_rate=args.lr,
        num_train_epochs=args.epochs if not args.smoke else 1, max_steps=2 if args.smoke else -1,
        per_device_train_batch_size=1, gradient_accumulation_steps=1 if args.smoke else 8,
        max_length=args.max_length, logging_steps=1 if args.smoke else 10, save_steps=200,
        save_total_limit=2, report_to=[], gradient_checkpointing=gpu and not args.smoke,
        fp16=gpu and not args.smoke, bf16=False, lr_scheduler_type="cosine", warmup_steps=0 if args.smoke else 20,
        remove_unused_columns=False,
    )
    dataset = Dataset.from_list([{k: r[k] for k in ("prompt", "chosen", "rejected")} for r in rows])
    trainer = DPOTrainer(model=model, args=config, train_dataset=dataset, processing_class=tokenizer, peft_config=peft_config)
    trainer.train()
    args.out.mkdir(parents=True, exist_ok=True)
    trainer.model.save_pretrained(str(args.out / "lora"))
    tokenizer.save_pretrained(str(args.out / "lora"))
    history = [h for h in trainer.state.log_history if "loss" in h or "rewards/accuracies" in h]
    (args.out / "training_log.json").write_text(json.dumps(history, indent=1), encoding="utf-8")
    if args.merge:
        merged = trainer.model.merge_and_unload()
        merged.save_pretrained(str(args.out / "merged"), safe_serialization=True)
        tokenizer.save_pretrained(str(args.out / "merged"))
    print("saved", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
