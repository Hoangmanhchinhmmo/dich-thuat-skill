"""Run one isolated Qwen Image 2.1 Turbo experiment and record GPU telemetry."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import time

PROFILE = Path(__file__).resolve().parents[1] / "assets/qwen-image21-rtx3060.json"
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def gpu_sample():
    try:
        result = subprocess.run(
            ["nvidia-smi", "--id=0", "--query-gpu=memory.used,memory.free,utilization.gpu",
             "--format=csv,noheader,nounits"], capture_output=True, text=True,
            timeout=10, creationflags=HIDDEN, check=True)
        used, free, util = [int(v.strip()) for v in result.stdout.strip().split(",")]
        return {"used_mib": used, "free_mib": free, "util_percent": util}
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def main():
    profile = json.loads(PROFILE.read_text(encoding="utf-8"))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--prompt-file", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--reference", action="append", type=Path, default=[])
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--width", type=int, default=profile["width"])
    parser.add_argument("--height", type=int, default=profile["height"])
    parser.add_argument("--max-vram", type=float, default=profile["max_vram_gib"])
    parser.add_argument("--timeout", type=int, default=1800)
    args = parser.parse_args()
    if min(args.width, args.height) < 256 or args.width % 32 or args.height % 32:
        parser.error("Width and height must be >=256 and divisible by 32")
    if args.max_vram <= 0 or args.timeout <= 0:
        parser.error("VRAM budget and timeout must be positive")
    root, output = args.root.resolve(), args.output.resolve()
    executable = root / "runtime/sd-cli.exe"
    inputs = [executable, args.prompt_file, *args.reference]
    models = {}
    for model in profile["models"]:
        path = root / "models" / Path(model["file"]).name
        if model["role"] == "vision" and not args.reference:
            continue
        if not path.is_file() or path.stat().st_size != model["size"]:
            parser.error(f"Missing/incomplete model: {path}; run setup_qwen_image21.py")
        models[model["role"]] = path
    for path in inputs:
        if not path.is_file():
            parser.error(f"Missing input: {path}")
    report_path = output.with_suffix(".metrics.json")
    log_path = output.with_suffix(".log")
    if any(p.exists() for p in (output, report_path, log_path)):
        parser.error("Output or report already exists; choose a new output name")
    output.parent.mkdir(parents=True, exist_ok=True)
    command = [str(executable), "--diffusion-model", str(models["diffusion"]),
               "--llm", str(models["encoder"]), "--vae", str(models["vae"]),
               "--prompt-file", str(args.prompt_file.resolve()), "--output", str(output),
               "--width", str(args.width), "--height", str(args.height),
               "--steps", str(profile["steps"]), "--cfg-scale", str(profile["cfg_scale"]),
               "--sigmas", profile["sigmas"], "--sampling-method", "euler",
               "--seed", str(args.seed), "--offload-to-cpu", "--max-vram", str(args.max_vram),
               "--flash-attn", "on", "--vae-tiling"]
    if args.reference:
        command += ["--llm_vision", str(models["vision"])]
        for reference in args.reference:
            command += ["--ref-image", str(reference.resolve())]
    version = subprocess.run([str(executable), "--version"], capture_output=True,
                             text=True, creationflags=HIDDEN, timeout=20)
    report = {"profile": profile, "command": command,
              "runtime_version": (version.stdout + version.stderr).strip(),
              "runtime_sha256": hashlib.sha256(executable.read_bytes()).hexdigest(),
              "prompt": args.prompt_file.read_text(encoding="utf-8-sig"),
              "reference_sha256": {str(p.resolve()): hashlib.sha256(p.read_bytes()).hexdigest()
                                   for p in args.reference},
              "gpu_before": gpu_sample(), "samples": [], "timed_out": False}
    start = time.monotonic()
    with log_path.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                                   cwd=executable.parent, creationflags=HIDDEN)
        try:
            while process.poll() is None:
                sample = gpu_sample()
                if sample:
                    sample["elapsed_seconds"] = round(time.monotonic() - start, 2)
                    report["samples"].append(sample)
                if time.monotonic() - start > args.timeout:
                    report["timed_out"] = True
                    process.kill()
                    break
                time.sleep(2)
        finally:
            if process.poll() is None:
                process.kill()
            process.wait()
    report["elapsed_seconds"] = round(time.monotonic() - start, 2)
    report["exit_code"] = process.returncode
    report["gpu_peak_total_used_mib"] = max((s["used_mib"] for s in report["samples"]), default=None)
    report["gpu_memory_note"] = "Total device usage, sampled about every 2 seconds; includes other applications."
    report["output_exists"] = output.is_file() and output.stat().st_size > 0
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("elapsed_seconds", "exit_code", "gpu_peak_total_used_mib", "output_exists")}, indent=2))
    if process.returncode or not report["output_exists"] or report["timed_out"]:
        raise SystemExit(f"Generation failed; see {log_path}")


if __name__ == "__main__":
    main()
