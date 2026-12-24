"""Download a pinned Patram 1.5 build into models/."""
import argparse
from pathlib import Path

from huggingface_hub import snapshot_download

ROOT = Path(__file__).resolve().parent.parent
BUILDS = {
    # name: (repo, pinned revision or None for "latest", files to skip)
    "mlx-4bit": ("marutichintan/Patram1.5-7B-mlx-4bit", "9e18547c423aee9832f3c183c054848e1b052dc0"),
    "mlx-8bit": ("marutichintan/Patram1.5-7B-mlx-8bit", None),
    "official": ("bharatgenai/Patram1.5-7B", "02bef1fe7f87ee19288aacca852a7314567e3d96"),
}
SKIP = ["*.png", "*.mp4", "*omlx*", "*OMLX*", "upload_release.py", "examples/*", "assets/*"]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("build", choices=BUILDS)
    build = ap.parse_args().build
    repo, revision = BUILDS[build]
    path = snapshot_download(repo, revision=revision, local_dir=ROOT / "models" / build, ignore_patterns=SKIP)
    print(path)
