"""Run bounded Qwen3-VL inference and LLaMA-Factory LoRA smoke on CROHME train."""

import argparse
import io
import json
import math
import os
from copy import deepcopy
from hashlib import file_digest
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile

import torch
import yaml
from PIL import Image, ImageOps

from cogniverse.models.qwen import IMAGE_TOKEN, encode_inference, local_snapshot
from cogniverse.phase0.archive import sample_train

IGNORE_INDEX = -100


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def read_json(path: Path) -> dict | list:
    return json.loads(path.read_text(encoding="utf-8"))


def read_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def prepare(archive_path: Path, output: Path, config: dict) -> None:
    output.mkdir(parents=True, exist_ok=False)
    images_dir = output / "images"
    images_dir.mkdir()
    rows = []
    samples = []
    with archive_path.open("rb") as stream:
        archive_sha = file_digest(stream, "sha256").hexdigest()
    with ZipFile(archive_path) as archive:
        for index, (source_id, latex) in enumerate(
            sample_train(archive, count=4, seed=config["seed"])
        ):
            payload = archive.read(f"train/{source_id}.bmp")
            with Image.open(io.BytesIO(payload)) as image:
                gray = image.convert("L")
            corner_values = [
                gray.getpixel(point)
                for point in (
                    (0, 0),
                    (0, gray.height - 1),
                    (gray.width - 1, 0),
                    (gray.width - 1, gray.height - 1),
                )
            ]
            if sum(corner_values) < 4 * 128:
                gray = ImageOps.invert(gray)
            image_path = (images_dir / f"{index}.png").resolve()
            gray.convert("RGB").save(image_path)
            samples.append(
                {
                    "source_id": source_id,
                    "image": str(image_path),
                    "source_mode": image.mode,
                    "source_corner_values": corner_values,
                    "width": gray.width,
                    "height": gray.height,
                    "role": "lora_train" if index < 2 else "held_out",
                }
            )
            if index < 2:
                rows.append(
                    {
                        "conversations": [
                            {"from": "human", "value": "<image>" + config["prompt"]},
                            {"from": "gpt", "value": latex},
                        ],
                        "images": [str(image_path)],
                    }
                )
    write_json(
        output / "inputs.json",
        {
            "archive_sha256": archive_sha,
            "archive_split": "train",
            "sample_seed": config["seed"],
            "samples": samples,
        },
    )
    write_json(output / "train.json", rows)
    write_json(
        output / "dataset_info.json",
        {
            "crohme_phase0": {
                "file_name": "train.json",
                "formatting": "sharegpt",
                "columns": {"messages": "conversations", "images": "images"},
                "tags": {
                    "role_tag": "from",
                    "content_tag": "value",
                    "user_tag": "human",
                    "assistant_tag": "gpt",
                },
            }
        },
    )
    print(
        f"Prepared {len(rows)} LoRA samples and {len(samples) - len(rows)} held-out images in {output}"
    )


def check_cuda() -> None:
    if torch.cuda.device_count() != 1 or not torch.cuda.is_bf16_supported(
        including_emulation=False
    ):
        raise RuntimeError(
            "Expose exactly one GPU with native BF16 via CUDA_VISIBLE_DEVICES."
        )


def decode(model_dir: Path, work_dir: Path, config: dict, adapter: Path | None) -> dict:
    from transformers import AutoProcessor, Qwen3VLForConditionalGeneration, __version__

    if config["dtype"] != "bfloat16":
        raise ValueError("This Phase 0 GPU profile uses BF16.")
    processor = AutoProcessor.from_pretrained(model_dir, local_files_only=True)
    torch.cuda.reset_peak_memory_stats()
    start = perf_counter()
    model = Qwen3VLForConditionalGeneration.from_pretrained(
        model_dir,
        dtype=torch.bfloat16,
        attn_implementation=config["attention"],
        local_files_only=True,
        device_map={"": 0},
    ).eval()
    if adapter:
        from peft import PeftModel

        model = PeftModel.from_pretrained(
            model, adapter.resolve(), is_trainable=False
        ).eval()
    generation = deepcopy(model.generation_config)
    generation.do_sample = False
    generation.temperature = None
    generation.top_p = None
    generation.top_k = None
    generation.max_new_tokens = config["max_new_tokens"]
    torch.cuda.synchronize()
    model_load_s = perf_counter() - start
    metadata = read_json(work_dir / "inputs.json")
    records = []
    image_token = processor.tokenizer.convert_tokens_to_ids(IMAGE_TOKEN)
    for sample in metadata["samples"]:
        if sample["role"] != "held_out":
            continue
        torch.cuda.synchronize()
        start = perf_counter()
        with Image.open(sample["image"]) as image:
            inputs = encode_inference(processor, image.convert("RGB"), config)
        grid = inputs["image_grid_thw"].tolist()[0]
        image_tokens = int((inputs["input_ids"] == image_token).sum())
        if image_tokens == 0:
            raise RuntimeError("The processor did not expand the image placeholder")
        inputs = inputs.to("cuda:0")
        with torch.inference_mode():
            outputs = model.generate(
                **inputs, generation_config=generation, use_model_defaults=False
            )
        generated = outputs[:, inputs["input_ids"].shape[1] :]
        raw = processor.batch_decode(
            generated,
            skip_special_tokens=True,
            clean_up_tokenization_spaces=False,
        )[0]
        torch.cuda.synchronize()
        records.append(
            {
                "source_id": sample["source_id"],
                "input_size": [sample["width"], sample["height"]],
                "image_grid_thw": grid,
                "image_tokens": image_tokens,
                "generated_tokens": generated.shape[1],
                "hit_token_limit": generated.shape[1] == config["max_new_tokens"],
                "raw_output": raw,
                "latency_ms": round((perf_counter() - start) * 1000, 2),
            }
        )
    return metadata | {
        "status": "PASS",
        "model_id": config["model_id"],
        "model_revision": config["model_revision"],
        "mode": "adapter_reload" if adapter else "zero_shot",
        "experiment": "phase0_non_formal",
        "transformers": __version__,
        "device": torch.cuda.get_device_name(),
        "cuda_visible_devices": os.getenv("CUDA_VISIBLE_DEVICES"),
        "dtype": config["dtype"],
        "attention": config["attention"],
        "max_new_tokens": config["max_new_tokens"],
        "do_sample": generation.do_sample,
        "generation_mode": generation.get_generation_mode().value,
        "use_model_defaults": False,
        "eos_token_ids": generation.eos_token_id,
        "prompt": config["prompt"],
        "model_load_s": round(model_load_s, 3),
        "peak_cuda_allocated_mib": round(torch.cuda.max_memory_allocated() / 2**20, 2),
        "peak_cuda_reserved_mib": round(torch.cuda.max_memory_reserved() / 2**20, 2),
        "processor_default_size": dict(processor.image_processor.size),
        "image_token_id": image_token,
        "samples": records,
    }


def inspect_supervision(
    model_dir: Path, work_dir: Path, config: dict, training: dict
) -> list[dict]:
    from llamafactory.data.processor.supervised import SupervisedDatasetProcessor
    from llamafactory.data.template import get_template_and_fix_tokenizer
    from llamafactory.hparams import DataArguments
    from transformers import AutoProcessor

    inference_processor = AutoProcessor.from_pretrained(
        model_dir, local_files_only=True
    )
    processor = AutoProcessor.from_pretrained(model_dir, local_files_only=True)
    processor.image_max_pixels = config["image_max_pixels"]
    processor.image_min_pixels = config["image_min_pixels"]
    data_args = DataArguments(
        template=training["template"],
        cutoff_len=training["cutoff_len"],
        train_on_prompt=training["train_on_prompt"],
    )
    template = get_template_and_fix_tokenizer(processor.tokenizer, data_args)
    supervised = SupervisedDatasetProcessor(
        template=template,
        tokenizer=processor.tokenizer,
        processor=processor,
        data_args=data_args,
    )
    audits = []
    for row in read_json(work_dir / "train.json"):
        user, assistant = row["conversations"]
        ids, labels = supervised._encode_data_example(
            [{"role": "user", "content": user["value"]}],
            [{"role": "assistant", "content": assistant["value"]}],
            "",
            "",
            row["images"],
            [],
            [],
        )
        with Image.open(row["images"][0]) as image:
            inferred = encode_inference(
                inference_processor, image.convert("RGB"), config
            )
        prefix = inferred["input_ids"][0].tolist()
        encoded_image = template.mm_plugin._get_mm_inputs(
            row["images"], [], [], processor
        )
        if ids[: len(prefix)] != prefix or labels[: len(prefix)] != [
            IGNORE_INDEX
        ] * len(prefix):
            raise RuntimeError(
                "Train/inference prompts differ or the training prompt is not masked"
            )
        if not torch.equal(encoded_image["pixel_values"], inferred["pixel_values"]):
            raise RuntimeError(
                "Train/inference processor produced different image tensors"
            )
        if not torch.equal(encoded_image["image_grid_thw"], inferred["image_grid_thw"]):
            raise RuntimeError("Train/inference image grids differ")
        target = [label for label in labels if label != IGNORE_INDEX]
        decoded = processor.tokenizer.decode(target, skip_special_tokens=True).strip()
        eos = processor.tokenizer.eos_token_id
        if decoded != assistant["value"] or eos not in target:
            raise RuntimeError("Assistant label was changed, truncated, or lacks EOS")
        audits.append(
            {
                "input_tokens": len(ids),
                "masked_prefix_tokens": len(prefix),
                "supervised_tokens": len(target),
                "image_tokens": prefix.count(
                    processor.tokenizer.convert_tokens_to_ids(IMAGE_TOKEN)
                ),
                "has_supervised_eos": True,
                "processor_pixels_and_grid_equal": True,
            }
        )
    return audits


def train(
    model_dir: Path, work_dir: Path, output: Path, config: dict, training: dict
) -> dict:
    from llamafactory.train.tuner import run_exp
    from transformers import TrainerCallback

    class TrainingProbe(TrainerCallback):
        def __init__(self) -> None:
            self.losses = []
            self.parameters = {}
            self.steps = 0

        def on_train_begin(self, args, state, control, model=None, **kwargs):
            self.parameters = {
                name: tensor.numel()
                for name, tensor in model.named_parameters()
                if tensor.requires_grad
            }
            if not self.parameters or any(
                ".language_model." not in name or ".lora_" not in name
                for name in self.parameters
            ):
                raise RuntimeError(
                    "Expected trainable LoRA weights only in the language model"
                )

        def on_log(self, args, state, control, logs=None, **kwargs):
            if logs and "loss" in logs:
                loss = float(logs["loss"])
                if not math.isfinite(loss) or loss <= 0:
                    raise RuntimeError(f"Invalid training loss: {loss}")
                self.losses.append({"step": state.global_step, "loss": loss})

        def on_train_end(self, args, state, control, **kwargs):
            self.steps = state.global_step

    if output.exists():
        raise FileExistsError(output)
    if (
        training["model_revision"] != config["model_revision"]
        or not 1 <= training["max_steps"] <= 10
    ):
        raise ValueError("Use the inference revision and a Phase 0 cap of 1–10 steps")
    supervision = inspect_supervision(model_dir, work_dir, config, training)
    probe = TrainingProbe()
    args = training | {
        "model_name_or_path": str(model_dir),
        "dataset_dir": str(work_dir.resolve()),
        "dataset": "crohme_phase0",
        "output_dir": str(output.resolve()),
        "image_max_pixels": config["image_max_pixels"],
        "image_min_pixels": config["image_min_pixels"],
    }
    torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats()
    start = perf_counter()
    run_exp(args, callbacks=[probe])
    torch.cuda.synchronize()
    from safetensors.torch import load_file

    adapter = load_file(output / "adapter_model.safetensors")
    changed = sum(
        bool(torch.count_nonzero(value))
        for name, value in adapter.items()
        if ".lora_B." in name
    )
    if (
        probe.steps != training["max_steps"]
        or len(probe.losses) != probe.steps
        or not changed
    ):
        raise RuntimeError(
            "LoRA smoke missed optimizer steps, losses, or updated adapter weights"
        )
    metadata = read_json(work_dir / "inputs.json")
    return {
        "status": "PASS",
        "experiment": "phase0_non_formal",
        "model_id": config["model_id"],
        "model_revision": config["model_revision"],
        "archive_sha256": metadata["archive_sha256"],
        "archive_split": "train",
        "train_source_ids": [
            row["source_id"]
            for row in metadata["samples"]
            if row["role"] == "lora_train"
        ],
        "seed": training["seed"],
        "device": torch.cuda.get_device_name(),
        "cuda_visible_devices": os.getenv("CUDA_VISIBLE_DEVICES"),
        "training_dtype": "bfloat16" if training["bf16"] else "float32",
        "steps": probe.steps,
        "losses": probe.losses,
        "supervision": supervision,
        "trainable_parameters": sum(probe.parameters.values()),
        "trainable_tensor_count": len(probe.parameters),
        "trainable_name_examples": list(probe.parameters)[:4],
        "updated_lora_b_tensors": changed,
        "frozen_vision_tower_verified": True,
        "frozen_mm_projector_verified": True,
        "elapsed_s": round(perf_counter() - start, 3),
        "peak_cuda_allocated_mib": round(torch.cuda.max_memory_allocated() / 2**20, 2),
        "peak_cuda_reserved_mib": round(torch.cuda.max_memory_reserved() / 2**20, 2),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "zero", "lora", "adapter"))
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument(
        "--archive", type=Path, default=Path("third_party/BTTR/data.zip")
    )
    parser.add_argument(
        "--zero-config", type=Path, default=Path("configs/vlm_zero.yaml")
    )
    parser.add_argument(
        "--lora-config", type=Path, default=Path("configs/vlm_lora.yaml")
    )
    parser.add_argument("--model-dir", type=Path)
    parser.add_argument("--adapter-dir", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    config = read_yaml(args.zero_config)
    torch.set_num_threads(2)
    if args.action == "prepare":
        prepare(args.archive, args.work_dir, config)
        return
    if (
        not args.model_dir
        or not args.report
        or (args.action in {"lora", "adapter"} and not args.adapter_dir)
    ):
        parser.error(
            "Specify --model-dir and --report, plus --adapter-dir for lora and adapter."
        )
    check_cuda()
    model_dir = local_snapshot(args.model_dir, config["model_revision"])
    if args.action == "lora":
        report = train(
            model_dir,
            args.work_dir,
            args.adapter_dir,
            config,
            read_yaml(args.lora_config),
        )
    else:
        report = decode(
            model_dir,
            args.work_dir,
            config,
            args.adapter_dir if args.action == "adapter" else None,
        )
    write_json(args.report, report)
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
