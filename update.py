import hashlib
import io
import json
import os
import re
import socket
import tempfile
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parent
ASSET = "GTA-VI-LiveSplit-AppUpdate.zip"
MAX_BYTES = 5 * 1024 * 1024
FILES = (
    "app.js", "companion.py", "debug.js", "detectors.py", "index.html",
    "obs.js", "regions.js", "route-editor.js", "route.py", "README.md",
    "README.txt", "version.txt",
)


def version(text):
    match = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", text.strip())
    if not match:
        raise ValueError("Expected a release version like v0.1.0.")
    return tuple(map(int, match.groups()))


def download(url, accept):
    request = Request(url, headers={"Accept": accept, "User-Agent": "GTA-VI-LiveSplit"})
    with urlopen(request, timeout=5) as response:
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Update download is too large.")
    return data


def read_package(data, digest, latest):
    if "sha256:" + hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Release asset checksum did not match.")
    with ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        if len(names) != len(FILES) or set(names) != set(FILES):
            raise ValueError("Update does not contain the expected companion files.")
        if sum(item.file_size for item in archive.infolist()) > MAX_BYTES:
            raise ValueError("Unpacked update is too large.")
        files = {name: archive.read(name) for name in FILES}
    if version(files["version.txt"].decode("utf-8")) != latest:
        raise ValueError("Update version does not match the release tag.")
    return files


def install(files):
    with tempfile.TemporaryDirectory(prefix=".update-", dir=ROOT) as folder:
        staging = Path(folder)
        originals = {}
        for name, data in files.items():
            path = ROOT / name
            originals[name] = path.read_bytes() if path.exists() else None
            (staging / name).write_bytes(data)
        replaced = []
        try:
            for name in files:
                os.replace(staging / name, ROOT / name)
                replaced.append(name)
        except OSError as error:
            for name in reversed(replaced):
                path = ROOT / name
                original = originals[name]
                if original is None:
                    path.unlink()
                else:
                    (staging / name).write_bytes(original)
                    os.replace(staging / name, path)
            raise ValueError(f"Could not install the update. Previous files restored. {error}") from error


def update():
    config = ROOT / "update-repo.txt"
    if not config.is_file():
        return
    repo = config.read_text(encoding="utf-8-sig").strip()
    if not repo:
        return
    if not re.fullmatch(r"[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+", repo):
        raise ValueError("Use owner/repository in update-repo.txt.")
    with socket.socket() as guard:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            guard.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            guard.bind(("127.0.0.1", 8796))
        except OSError:
            print("Close the running companion before updating.")
            return
        update_from(repo)


def update_from(repo):
    release = json.loads(download(f"https://api.github.com/repos/{repo}/releases/latest",
                                  "application/vnd.github+json"))
    tag = release["tag_name"]
    latest = version(tag)
    current = version((ROOT / "version.txt").read_text(encoding="utf-8"))
    if latest <= current:
        return
    asset = next((item for item in release["assets"] if item["name"] == ASSET), None)
    if not asset or not asset.get("digest"):
        raise ValueError("This release has no verified app update. Use its portable ZIP.")
    url = f"https://github.com/{repo}/releases/download/{tag}/{ASSET}"
    files = read_package(download(url, "application/octet-stream"), asset["digest"], latest)
    install(files)
    print(f"Companion updated to {tag}.")


if __name__ == "__main__":
    try:
        update()
    except (URLError, TimeoutError, ValueError, KeyError, BadZipFile) as error:
        print(f"Update skipped: {error}")
