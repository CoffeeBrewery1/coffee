import sys

BLUE = "\033[1;34m"
GREEN = "\033[1;32m"
BOLD = "\033[1m"
RED = "\033[1;31m"
RESET = "\033[0m"

def ohai(title: str, *details: str) -> None:
    print(f"{BLUE}==>{RESET} {BOLD}{title}{RESET}")
    for line in details:
        print(line)

def opoo(warning: str) -> None:
    print(f"{BOLD}Warning:{RESET} {warning}", file=sys.stderr)

def odie(error: str) -> None:
    print(f"{RED}Error:{RESET} {error}", file=sys.stderr)
    sys.exit(1)

def brewing(bottle_filename: str) -> None:
    print(f"☕  Brewing {bottle_filename}")

def summary(keg_path: str, file_count: int, size_str: str) -> None:
    print(f"☕  {keg_path}: {file_count} files, {size_str}")
