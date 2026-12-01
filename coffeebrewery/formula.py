import hashlib
import importlib.util
import subprocess
import urllib.request
from pathlib import Path
from .config import TAPS_DIR, CACHE_DIR

class Formula:
    desc = ""
    homepage = ""
    url = ""
    sha256 = ""
    version = ""
    depends_on = []

    def __init__(self):
        self.name = self.__class__.__name__.lower()

    def system(self, *args, cwd=None):
        subprocess.run([str(a) for a in args], cwd=cwd, check=True)

    def install(self, build_dir: Path, prefix: Path):
        raise NotImplementedError

class Cask:
    version = ""
    sha256 = ""
    url = ""
    name = ""
    app = ""

    def __init__(self):
        self.token = self.__class__.__name__.lower()

def load_formula(name: str) -> Formula:
    path = TAPS_DIR / "coffeebrewery-core" / "Formula" / f"{name}.py"
    if not path.exists():
        raise FileNotFoundError(f"No available formula with the name '{name}'.")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for attr in dir(mod):
        obj = getattr(mod, attr)
        if isinstance(obj, type) and issubclass(obj, Formula) and obj is not Formula:
            return obj()
    raise RuntimeError(f"Invalid formula definition in {path}")

def load_cask(name: str) -> Cask:
    path = TAPS_DIR / "coffeebrewery-cask" / "Casks" / f"{name}.py"
    if not path.exists():
        raise FileNotFoundError(f"Cask '{name}' is unavailable.")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for attr in dir(mod):
        obj = getattr(mod, attr)
        if isinstance(obj, type) and issubclass(obj, Cask) and obj is not Cask:
            return obj()
    raise RuntimeError(f"Invalid cask definition in {path}")

def download_and_verify(url: str, expected_sha256: str, filename: str) -> Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    dest = CACHE_DIR / filename
    if not dest.exists():
        urllib.request.urlretrieve(url, dest)
    h = hashlib.sha256(dest.read_bytes()).hexdigest()
    if expected_sha256 and h != expected_sha256:
        dest.unlink()
        raise ValueError(f"SHA256 mismatch for {filename}: expected {expected_sha256}, got {h}")
    return dest
