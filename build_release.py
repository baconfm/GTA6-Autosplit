"""Build release ZIPs from this checkout and the original Windows runtime."""

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import update

ROOT = Path(__file__).resolve().parent
BASE_SHA256 = "70a5c3de2e90ffe17fb73762785f2c3f8d3e55f7e2cb00e145a4d08c97ac6614"
PORTABLE_FILES = (
    "Start.cmd", "update.py", "update-repo.txt", "LICENSE",
    "Lucia%.lss", "Grand Theft Auto VI - Chapter I.lss",
    "Grand Theft Auto VI - Chapters (Chapter 2).lss",
)


def next_tag(tags, head_tags=()):
    versions = [update.version(t) for t in tags if re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", t)]
    versions.append(update.version((ROOT / "version.txt").read_text(encoding="utf-8")))
    major, minor, patch = max(versions)
    # GitHub Desktop may push a version tag together with the commit.
    current = f"v{major}.{minor}.{patch}"
    if current in head_tags:
        return current
    return f"v{major}.{minor}.{patch + 1}"


def build(base, output, tag):
    if hashlib.sha256(base.read_bytes()).hexdigest() != BASE_SHA256:
        raise ValueError("The launch ZIP did not match the verified Windows runtime.")
    output.mkdir(parents=True, exist_ok=True)
    patch = output / update.ASSET
    portable = output / f"GTA-VI-LiveSplit-Portable-Win64-{tag}.zip"
    with ZipFile(patch, "w", ZIP_DEFLATED) as archive:
        for name in update.FILES:
            if name == "version.txt":
                archive.writestr(name, tag[1:] + "\n")
            else:
                archive.write(ROOT / name, name)

    # Check compatibility using the same validation as an installed companion.
    data = patch.read_bytes()
    if len(data) > update.MAX_BYTES:
        raise ValueError("The patch exceeds the updater download limit.")
    files = update.read_package(data, "sha256:" + hashlib.sha256(data).hexdigest(), update.version(tag))
    with ZipFile(base) as runtime, ZipFile(portable, "w", ZIP_DEFLATED) as archive:
        for name in runtime.namelist():
            if name.startswith(("runtime/", "ocr/")) or name == "OCR upstream.txt":
                archive.writestr(name, runtime.read(name))
        for name, content in files.items():
            archive.writestr(name, content)
        for name in PORTABLE_FILES:
            archive.write(ROOT / name, name)

    with ZipFile(portable) as archive:
        for name in (*PORTABLE_FILES, "runtime/python.exe", "ocr/tesseract.exe", "ocr/tessdata/eng.traineddata"):
            archive.getinfo(name)
        if archive.testzip() or any(archive.read(k) != v for k, v in files.items()):
            raise ValueError("Portable ZIP verification failed.")


def verify_release(repo, tag):
    """Verify what a runner can actually download without authentication."""
    info = json.loads(update.download(
        f"https://api.github.com/repos/{repo}/releases/latest", "application/vnd.github+json"
    ))
    if info["tag_name"] != tag:
        raise ValueError(f"Latest release is still {info['tag_name']}, expected {tag}.")
    assets = {asset["name"]: asset for asset in info["assets"] if asset["size"] > 0}
    portable = f"GTA-VI-LiveSplit-Portable-Win64-{tag}.zip"
    if portable not in assets or update.ASSET not in assets:
        raise ValueError("Both release ZIPs must be public.")
    url = f"https://github.com/{repo}/releases/download/{tag}/{update.ASSET}"
    data = update.download(url, "application/octet-stream")
    update.read_package(data, assets[update.ASSET].get("digest"), update.version(tag))


if __name__ == "__main__":
    tags = subprocess.check_output(["git", "tag", "--list"], cwd=ROOT, text=True)
    head_tags = subprocess.check_output(["git", "tag", "--points-at", "HEAD"], cwd=ROOT, text=True)
    tag = next_tag(tags.splitlines(), head_tags.splitlines())
    build(Path(sys.argv[1]), Path(sys.argv[2]), tag)
    print(tag)
