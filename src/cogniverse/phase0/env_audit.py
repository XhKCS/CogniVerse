"""Collect local environment facts, optionally testing small CUDA tensors."""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

CUDA_QUERY = "index,name,compute_cap,driver_version,memory.total,memory.used,memory.free,utilization.gpu"
MODEL_CACHE_ENTRY = "models--Qwen--Qwen3-VL-4B-Instruct"


def command(args: list[str]) -> dict:
    try:
        result = subprocess.run(
            args, capture_output=True, text=True, timeout=20, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"command": args, "error": str(exc)}
    return {
        "command": args,
        "exit_code": result.returncode,
        "stdout": result.stdout.strip(),
        "stderr": result.stderr.strip(),
    }


def torch_check(run_cuda: bool) -> dict:
    try:
        import torch
    except ImportError as exc:
        return {"status": "BLOCKED", "error": str(exc)}

    result = {
        "torch": torch.__version__,
        "wheel_cuda_runtime": torch.version.cuda,
        "cpu_matmul": float((torch.ones(2, 2) @ torch.ones(2, 2))[0, 0]),
        "status": "NOT_RUN",
    }
    if not run_cuda:
        return result

    result["visible_devices"] = os.getenv("CUDA_VISIBLE_DEVICES")
    if not torch.cuda.is_available():
        return {
            **result,
            "status": "BLOCKED",
            "error": "torch.cuda.is_available() is false",
        }
    if torch.cuda.device_count() != 1:
        return {
            **result,
            "status": "BLOCKED",
            "error": "Expose exactly one GPU for the CUDA probe",
        }
    result["gpu_name"] = torch.cuda.get_device_name(0)
    result["compute_capability"] = list(torch.cuda.get_device_capability(0))
    try:
        result["bf16_native_supported"] = torch.cuda.is_bf16_supported(
            including_emulation=False
        )
        for dtype in (torch.float32, torch.bfloat16):
            x = torch.ones(8, 8, dtype=dtype, device="cuda:0")
            value = float((x @ (2 * x))[0, 0])
            if value != 16:
                raise RuntimeError(f"{dtype} CUDA matmul produced {value}, expected 16")
            result[str(dtype)] = value
        torch.cuda.synchronize()
        result["status"] = "PASS"
    except RuntimeError as exc:
        result.update(status="FAIL", error=str(exc))
    return result


def local_caches() -> dict:
    hf = Path(os.getenv("HF_HOME", Path.home() / ".cache/huggingface"))
    roots = {
        "hf_hub": Path(os.getenv("HF_HUB_CACHE", hf / "hub")),
        "modelscope": Path(
            os.getenv("MODELSCOPE_CACHE", Path.home() / ".cache/modelscope")
        ),
        "shared_models": Path("/data/cxh/models/models"),
    }
    return {
        name: {
            "path": str(root),
            "exists": root.is_dir(),
            "matching_entries": sorted(
                entry.name
                for entry in root.iterdir()
                if entry.name in {MODEL_CACHE_ENTRY, "Qwen3-VL-4B-Instruct"}
            )
            if root.is_dir()
            else [],
        }
        for name, root in roots.items()
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cuda", action="store_true", help="Run FP32 and BF16 on one visible GPU."
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    toolkit = shutil.which("nvcc") or "/usr/local/cuda/bin/nvcc"
    driver_header = command(["nvidia-smi"])
    driver_cuda = re.search(
        r"CUDA Version:\s*([\d.]+)", driver_header.get("stdout", "")
    )
    gpu = command(["nvidia-smi", f"--query-gpu={CUDA_QUERY}", "--format=csv"])
    disks = {}
    for label, path in {
        "workspace": Path.cwd(),
        "tmp": Path("/tmp"),
        "home": Path.home(),
    }.items():
        usage = shutil.disk_usage(path)
        disks[label] = {"total_bytes": usage.total, "free_bytes": usage.free}
    packages = {}
    for name in ("pytorch-lightning", "transformers", "llamafactory", "fastapi"):
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            continue
    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "gpu": gpu,
        "driver_reported_cuda_max": driver_cuda.group(1) if driver_cuda else None,
        "toolkit": command([toolkit, "--version"]),
        "disk": disks,
        "python": sys.version.split()[0],
        "uv": command([os.getenv("UV_BIN", "/home/cxh/.local/bin/uv"), "--version"]),
        "conda_on_path": shutil.which("conda"),
        "node": command(["node", "--version"]),
        "npm": command(["npm", "--version"]),
        "caches": local_caches(),
        "packages": packages,
        "torch": torch_check(args.cuda),
    }
    output = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(output, encoding="utf-8")
    print(output, end="")
    if args.cuda:
        raise SystemExit(report["torch"]["status"] != "PASS")


if __name__ == "__main__":
    main()
