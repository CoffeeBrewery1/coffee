#!/usr/bin/env python3
import re
import sys
from pathlib import Path

TEMPLATE = '''from coffeebrewery.formula import Formula

class {class_name}(Formula):
    desc = {desc!r}
    homepage = {homepage!r}
    url = {url!r}
    sha256 = {sha256!r}
    version = {version!r}
    depends_on = {depends_on!r}

    def install(self, build_dir, prefix):
{install_body}
'''

def parse_rb_formula(rb_path: Path) -> str:
    text = rb_path.read_text(encoding="utf-8")

    class_match = re.search(r"class\s+(\w+)\s+<\s+Formula", text)
    class_name = class_match.group(1) if class_match else rb_path.stem.capitalize()

    def extract_str(key: str) -> str:
        m = re.search(rf'^\s*{key}\s+"([^"]+)"', text, re.MULTILINE)
        return m.group(1) if m else ""

    desc = extract_str("desc")
    homepage = extract_str("homepage")
    url = extract_str("url")
    sha256 = extract_str("sha256")
    version = extract_str("version")

    if not version and url:
        ver_match = re.search(r"[-_v](\d+\.\d+(?:\.\d+)*)\.(?:tar|zip|tgz)", url)
        version = ver_match.group(1) if ver_match else "1.0.0"

    deps = re.findall(r'^\s*depends_on\s+"([^"]+)"', text, re.MULTILINE)

    # Convert common Ruby system calls inside def install
    install_lines = []
    in_install = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped == "def install":
            in_install = True
            continue
        if in_install:
            if stripped == "end":
                break
            if stripped.startswith("system "):
                args = stripped[len("system "):].replace("#{prefix}", "{prefix}")
                args = re.sub(r'"([^"]*\{prefix\}[^"]*)"', r'f"\1"', args)
                install_lines.append(f"        self.system({args}, cwd=build_dir)")
            elif stripped.startswith("#"):
                install_lines.append(f"        {stripped}")

    if not install_lines:
        install_lines = [
            '        self.system("./configure", f"--prefix={prefix}", cwd=build_dir)',
            '        self.system("make", "install", cwd=build_dir)',
        ]

    return TEMPLATE.format(
        class_name=class_name,
        desc=desc,
        homepage=homepage,
        url=url,
        sha256=sha256,
        version=version,
        depends_on=deps,
        install_body="\n".join(install_lines),
    )

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: rb2coffee.py <path/to/formula.rb> <output/Formula/dir>")
        sys.exit(1)
    src = Path(sys.argv[1])
    out_dir = Path(sys.argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"{src.stem}.py"
    out_file.write_text(parse_rb_formula(src), encoding="utf-8")
    print(f"Converted {src.name} -> {out_file}")
