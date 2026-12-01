import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path
from .config import CELLAR, CASKROOM, get_platform_tag
from .formatter import ohai, brewing
from .formula import Formula, Cask, download_and_verify
from .cellar import link_keg

def build_from_source(formula: Formula) -> Path:
    tarball = download_and_verify(formula.url, formula.sha256, f"{formula.name}-{formula.version}.tar.gz")
    keg_dir = CELLAR / formula.name / formula.version
    if keg_dir.exists():
        shutil.rmtree(keg_dir)
    keg_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        with tarfile.open(tarball, "r:*") as tar:
            tar.extractall(path=tmp_path)
        extracted_dirs = [d for d in tmp_path.iterdir() if d.is_dir()]
        src_dir = extracted_dirs if extracted_dirs else tmp_path

        ohai(f"Building {formula.name} {formula.version} from source")
        formula.install(src_dir, keg_dir)

    link_keg(keg_dir)
    return keg_dir

def package_bottle(formula: Formula) -> Path:
    keg_dir = CELLAR / formula.name / formula.version
    if not keg_dir.exists():
        raise FileNotFoundError(f"{formula.name} {formula.version} is not installed in Cellar.")

    platform_tag = get_platform_tag()
    bottle_name = f"{formula.name}--{formula.version}.{platform_tag}.bottle.tar.gz"
    out_path = Path.cwd() / bottle_name

    ohai(f"Bottling {bottle_name}")
    with tarfile.open(out_path, "w:gz") as tar:
        tar.add(keg_dir, arcname=f"{formula.name}/{formula.version}")

    return out_path

def install_cask(cask: Cask) -> None:
    dmg_path = download_and_verify(cask.url, cask.sha256, f"{cask.token}-{cask.version}.dmg")
    ohai(f"Installing Cask {cask.token}")
    mount_point = Path(tempfile.mkdtemp(prefix="coffee_dmg_"))
    try:
        subprocess.run(
            ["hdiutil", "attach", "-nobrowse", "-quiet", "-mountpoint", str(mount_point), str(dmg_path)],
            check=True
        )
        src_app = mount_point / cask.app
        dest_app = Path("/Applications") / cask.app
        if dest_app.exists():
            shutil.rmtree(dest_app)
        shutil.copytree(src_app, dest_app, symlinks=True)

        cask_meta = CASKROOM / cask.token / cask.version
        cask_meta.mkdir(parents=True, exist_ok=True)
        brewing(f"{cask.token}-{cask.version}.dmg")
    finally:
        subprocess.run(["hdiutil", "detach", "-quiet", str(mount_point)], check=False)
        shutil.rmtree(mount_point, ignore_errors=True)
