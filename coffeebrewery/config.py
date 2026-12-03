import os
import platform
from pathlib import Path

ORG_NAME = "CoffeeBrewery1"
CORE_REPO = f"https://github.com/{ORG_NAME}/coffeebrewery-core.git"
CASK_REPO = f"https://github.com/{ORG_NAME}/coffeebrewery-cask.git"
GHCR_BASE = "https://ghcr.io"

def get_prefix() -> Path:
    env_prefix = os.environ.get("COFFEE_PREFIX")
    if env_prefix:
        return Path(env_prefix)
    if platform.system() == "Darwin":
        return Path("/opt/coffeebrewery") if platform.machine() == "arm64" else Path("/usr/local/coffeebrewery")
    return Path.home() / ".coffeebrewery"

PREFIX = get_prefix()
CELLAR = PREFIX / "Cellar"
CASKROOM = PREFIX / "Caskroom"
TAPS_DIR = PREFIX / "Library" / "Taps" / "coffeebrewery"
CACHE_DIR = Path.home() / ".cache" / "CoffeeBrewery"

def get_platform_tag() -> str:
    sys_name = platform.system().lower()
    arch = platform.machine().lower()
    if sys_name == "linux":
        return f"{arch}_linux"
    if sys_name == "darwin":
        mac_ver = platform.mac_ver()[0].split(".")[0]
        codenames = {"15": "sequoia", "14": "sonoma", "13": "ventura"}
        os_tag = codenames.get(mac_ver, "macos")
        return f"arm64_{os_tag}" if arch == "arm64" else os_tag
    return f"{arch}_{sys_name}"
