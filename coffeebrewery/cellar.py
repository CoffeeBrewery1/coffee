import os
import shutil
import subprocess
import tarfile
from pathlib import Path
from .config import CELLAR, PREFIX

PLACEHOLDER = "@@HOMEBREW_PREFIX@@"


def extract_and_link(bottle_tar: Path, package: str, version: str) -> tuple[Path, int]:
    keg_dir = CELLAR / package / version
    if keg_dir.exists():
        shutil.rmtree(keg_dir)

    CELLAR.mkdir(parents=True, exist_ok=True)
    with tarfile.open(bottle_tar, "r:gz") as tar:
        tar.extractall(path=CELLAR)

    file_count = 0
    for root, _, files in os.walk(keg_dir):
        for fname in files:
            fpath = Path(root) / fname
            file_count += 1
            relocate_binary(fpath)

    link_keg(keg_dir)
    return keg_dir, file_count


def relocate_binary(filepath: Path) -> None:
    if filepath.is_symlink() or not filepath.is_file():
        return
    try:
        content = filepath.read_bytes()
        if PLACEHOLDER.encode() in content:
            if content.startswith(b"\x7fELF") and shutil.which("patchelf"):
                subprocess.run(
                    ["patchelf", "--set-rpath", str(PREFIX / "lib"), str(filepath)],
                    stderr=subprocess.DEVNULL,
                )
            else:
                filepath.write_bytes(content.replace(PLACEHOLDER.encode(), str(PREFIX).encode()))
    except OSError:
        pass


def link_keg(keg_dir: Path) -> None:
    for subdir in ("bin", "sbin", "lib", "include", "share"):
        src_sub = keg_dir / subdir
        if not src_sub.exists():
            continue
        dst_sub = PREFIX / subdir
        dst_sub.mkdir(parents=True, exist_ok=True)
        for item in src_sub.iterdir():
            target = dst_sub / item.name
            if target.exists() or target.is_symlink():
                target.unlink()
            target.symlink_to(item)

