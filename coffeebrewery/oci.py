import json
import urllib.request
from pathlib import Path
from .config import GHCR_BASE

def get_ghcr_token(package: str) -> str:
    scope = f"repository:coffeebrewery1/core/{package}:pull"
    url = f"https://ghcr.io{scope}"
    req = urllib.request.Request(url)
    with urllib.request.urlopen(req) as resp:
        data = json.loads(resp.read().decode())
        return data["token"]

def pull_bottle(package: str, version: str, platform_tag: str, dest_dir: Path) -> Path:
    dest_dir.mkdir(parents=True, exist_ok=True)
    token = get_ghcr_token(package)
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.oci.image.index.v1+json, application/vnd.oci.image.manifest.v1+json"
    }

    manifest_url = f"{GHCR_BASE}/{package}/manifests/{version}"
    req = urllib.request.Request(manifest_url, headers=headers)
    with urllib.request.urlopen(req) as resp:
        manifest = json.loads(resp.read().decode())

    # Resolve platform-specific manifest if OCI Image Index is returned
    if "manifests" in manifest:
        target_digest = None
        for m in manifest["manifests"]:
            annotations = m.get("annotations", {})
            if annotations.get("org.opencontainers.image.ref.name", "").endswith(platform_tag):
                target_digest = m["digest"]
                break
        if not target_digest:
            raise RuntimeError(f"No bottle found for platform {platform_tag}")

        sub_req = urllib.request.Request(f"{GHCR_BASE}/{package}/manifests/{target_digest}", headers=headers)
        with urllib.request.urlopen(sub_req) as resp:
            manifest = json.loads(resp.read().decode())

    layer = manifest["layers"][0]
    digest = layer["digest"]
    filename = layer.get("annotations", {}).get(
        "org.opencontainers.image.title",
        f"{package}--{version}.{platform_tag}.bottle.tar.gz"
    )

    out_path = dest_dir / filename
    blob_req = urllib.request.Request(f"{GHCR_BASE}/{package}/blobs/{digest}", headers=headers)
    with urllib.request.urlopen(blob_req) as resp, open(out_path, "wb") as f:
        f.write(resp.read())

    return out_path
