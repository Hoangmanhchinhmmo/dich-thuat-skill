"""Download pinned experimental Qwen 2.1 weights; curl resumes, SHA256 verifies."""
import argparse
import concurrent.futures
import hashlib
import json
from pathlib import Path
import subprocess

CHUNK_SIZE = 64 * 1024 * 1024


def download_chunk(url, path, start, end):
    size = end - start + 1
    if path.exists() and path.stat().st_size == size:
        return path
    subprocess.run(["curl.exe", "--fail", "--location", "--retry", "3",
                    "--connect-timeout", "30", "--max-time", "180",
                    "--silent", "--show-error", "--range", f"{start}-{end}",
                    "--output", str(path), url], check=True)
    if path.stat().st_size != size:
        raise ValueError(f"Range request returned wrong size: {path}")
    return path

PROFILE = Path(__file__).resolve().parents[1] / "assets/qwen-image21-rtx3060.json"


def fetch(model, root):
    target = root / Path(model["file"]).name
    partial = target.with_suffix(target.suffix + ".part")
    if not target.exists():
        url = f'https://huggingface.co/{model["repo"]}/resolve/{model["revision"]}/{model["file"]}'
        print(f'Downloading {target.name}', flush=True)
        chunks = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futures = []
            for start in range(0, model["size"], CHUNK_SIZE):
                path = root / f"{target.name}.chunk-{start // CHUNK_SIZE:04d}"
                chunks.append(path)
                futures.append(pool.submit(download_chunk, url, path, start,
                                           min(start + CHUNK_SIZE, model["size"]) - 1))
            for index, future in enumerate(concurrent.futures.as_completed(futures), 1):
                future.result()
                if index % 8 == 0 or index == len(futures):
                    print(f'{target.name}: {index}/{len(futures)} chunks', flush=True)
        with partial.open("wb") as output:
            for path in chunks:
                with path.open("rb") as stream:
                    while data := stream.read(8 * 1024 * 1024):
                        output.write(data)
        check = partial
    else:
        check = target
    if check.stat().st_size != model["size"]:
        raise ValueError(f"Size mismatch: {check}")
    with check.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != model["sha256"]:
        raise ValueError(f"SHA256 mismatch: {check}; retained for inspection")
    if check == partial:
        partial.rename(target)
        for path in chunks:
            path.unlink()
    print(f'Verified {target.name}', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve() / "models"
    root.mkdir(parents=True, exist_ok=True)
    profile = json.loads(PROFILE.read_text(encoding="utf-8"))
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(fetch, model, root) for model in profile["models"]]
        for future in futures:
            future.result()


if __name__ == "__main__":
    main()
