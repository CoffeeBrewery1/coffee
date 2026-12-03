import argparse
import os
import shutil
import subprocess
from pathlib import Path
from .config import (
    PREFIX,
    CELLAR,
    CASKROOM,
    TAPS_DIR,
    CACHE_DIR,
    get_platform_tag,
)
from .formatter import ohai, opoo, odie, brewing, summary, BOLD, GREEN, RESET
from .formula import load_formula, load_cask
from .oci import pull_bottle
from .cellar import extract_and_link
from .builder import build_from_source, package_bottle, install_cask
from .services import manage_service
from .completions import generate_completion


def cmd_install(args) -> None:
    for pkg in args.packages:
        if args.cask:
            try:
                cask = load_cask(pkg)
                install_cask(cask)
            except Exception as e:
                odie(str(e))
            continue

        try:
            formula = load_formula(pkg)
        except Exception as e:
            odie(str(e))

        for dep in formula.depends_on:
            if not (CELLAR / dep).exists():
                ohai(f"Installing {pkg} dependency: {dep}")
                dep_args = argparse.Namespace(
                    packages=[dep],
                    build_from_source=args.build_from_source,
                    build_bottle=False,
                    cask=False,
                )
                cmd_install(dep_args)

        if args.build_from_source or args.build_bottle:
            keg = build_from_source(formula)
            file_count = sum(1 for p in keg.rglob("*") if p.is_file())
            summary(str(keg), file_count, "compiled")
        else:
            tag = get_platform_tag()
            ohai(f"Fetching {pkg}")
            try:
                bottle_tar = pull_bottle(pkg, formula.version, tag, CACHE_DIR)
                brewing(bottle_tar.name)
                keg, count = extract_and_link(bottle_tar, pkg, formula.version)
                summary(str(keg), count, "bottled")
            except Exception as e:
                opoo(f"Bottle unavailable ({e}), falling back to source build...")
                keg = build_from_source(formula)
                file_count = sum(1 for p in keg.rglob("*") if p.is_file())
                summary(str(keg), file_count, "compiled")


def cmd_uninstall(args) -> None:
    for pkg in args.packages:
        if args.cask:
            cask_dir = CASKROOM / pkg
            if not cask_dir.exists():
                odie(f"Cask '{pkg}' is not installed.")
            try:
                cask = load_cask(pkg)
                app_path = Path("/Applications") / cask.app
                if app_path.exists():
                    shutil.rmtree(app_path)
            except Exception:
                pass
            ohai(f"Uninstalling Cask {pkg}...")
            shutil.rmtree(cask_dir)
            continue

        pkg_cellar = CELLAR / pkg
        if not pkg_cellar.exists():
            odie(f"No such keg: {pkg_cellar}")

        ohai(f"Uninstalling {pkg_cellar}...")
        for subdir in ("bin", "sbin", "lib", "include", "share"):
            sub_path = PREFIX / subdir
            if sub_path.exists():
                for link in sub_path.iterdir():
                    if link.is_symlink() and str(pkg_cellar) in str(link.resolve()):
                        link.unlink()
        shutil.rmtree(pkg_cellar)


def cmd_list(_args) -> None:
    ohai("Formulae")
    if CELLAR.exists():
        for pkg in sorted(p.name for p in CELLAR.iterdir() if p.is_dir()):
            versions = [v.name for v in (CELLAR / pkg).iterdir() if v.is_dir()]
            print(f"{pkg} ({', '.join(versions)})")

    if CASKROOM.exists() and any(CASKROOM.iterdir()):
        ohai("Casks")
        for cask in sorted(p.name for p in CASKROOM.iterdir() if p.is_dir()):
            print(cask)


def cmd_info(args) -> None:
    pkg = args.package
    try:
        formula = load_formula(pkg)
        installed_dir = CELLAR / pkg
        status = f"{GREEN}Installed{RESET}" if installed_dir.exists() else "Not installed"
        print(f"{BOLD}{formula.name}{RESET}: stable {formula.version} (bottled)")
        if formula.desc:
            print(formula.desc)
        if formula.homepage:
            print(formula.homepage)
        print(f"Status: {status}")
        if formula.depends_on:
            print(f"Dependencies: {', '.join(formula.depends_on)}")
    except FileNotFoundError:
        try:
            cask = load_cask(pkg)
            print(f"{BOLD}{cask.token}{RESET}: {cask.version} (cask)")
            print(f"App: {cask.app}")
        except Exception as e:
            odie(str(e))


def cmd_search(args) -> None:
    query = args.query.lower()
    ohai("Formulae")
    core_dir = TAPS_DIR / "coffeebrewery-core" / "Formula"
    if core_dir.exists():
        for f in sorted(core_dir.glob("*.py")):
            if query in f.stem.lower():
                print(f.stem)

    ohai("Casks")
    cask_dir = TAPS_DIR / "coffeebrewery-cask" / "Casks"
    if cask_dir.exists():
        for c in sorted(cask_dir.glob("*.py")):
            if query in c.stem.lower():
                print(c.stem)


def cmd_update(_args) -> None:
    ohai("Updating CoffeeBrewery...")
    taps_root = PREFIX / "Library" / "Taps"
    if not taps_root.exists():
        opoo("No taps found.")
        return

    for user_dir in taps_root.iterdir():
        if not user_dir.is_dir():
            continue
        for repo_dir in user_dir.iterdir():
            if (repo_dir / ".git").exists():
                print(f"Updating {user_dir.name}/{repo_dir.name}...")
                subprocess.run(["git", "-C", str(repo_dir), "pull", "--ff-only"], check=True)


def cmd_tap(args) -> None:
    if "/" not in args.repo:
        odie("Invalid tap name. Use format: <user>/<repo>")
    user, repo = args.repo.split("/", 1)
    target = PREFIX / "Library" / "Taps" / user.lower() / repo.lower()
    if target.exists():
        opoo(f"Tap {args.repo} already tapped.")
        return
    url = args.url or f"https://github.com{user}/{repo}.git"
    ohai(f"Tapping {args.repo}...")
    target.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "clone", url, str(target)], check=True)


def cmd_untap(args) -> None:
    if "/" not in args.repo:
        odie("Invalid tap name. Use format: <user>/<repo>")
    user, repo = args.repo.split("/", 1)
    target = PREFIX / "Library" / "Taps" / user.lower() / repo.lower()
    if not target.exists():
        odie(f"Tap {args.repo} is not tapped.")
    ohai(f"Untapping {args.repo}...")
    shutil.rmtree(target)


def cmd_bottle(args) -> None:
    for pkg in args.packages:
        try:
            formula = load_formula(pkg)
            package_bottle(formula)
        except Exception as e:
            odie(str(e))


def cmd_doctor(_args) -> None:
    issues = 0
    bin_path = str(PREFIX / "bin")
    if bin_path not in os.environ.get("PATH", "").split(":"):
        opoo(f"{bin_path} is not in your PATH.")
        issues += 1
    if not (TAPS_DIR / "coffeebrewery-core").exists():
        opoo("CoffeeBrewery/coffeebrewery-core tap is missing. Run `coffee tap CoffeeBrewery1/coffeebrewery-core`.")
        issues += 1
    if issues == 0:
        print("Your system is ready to brew.")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="coffee",
        description="The Missing Package Manager for macOS (or Linux) by CoffeeBrewery",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_inst = sub.add_parser("install", help="Install a formula or cask")
    p_inst.add_argument("packages", nargs="+")
    p_inst.add_argument("--build-from-source", "-s", action="store_true")
    p_inst.add_argument("--build-bottle", action="store_true")
    p_inst.add_argument("--cask", action="store_true")
    p_inst.set_defaults(func=cmd_install)

    p_uninst = sub.add_parser("uninstall", aliases=["remove", "rm"], help="Uninstall a formula or cask")
    p_uninst.add_argument("packages", nargs="+")
    p_uninst.add_argument("--cask", action="store_true")
    p_uninst.set_defaults(func=cmd_uninstall)

    p_list = sub.add_parser("list", aliases=["ls"], help="List all installed formulae and casks")
    p_list.set_defaults(func=cmd_list)

    p_info = sub.add_parser("info", help="Display brief statistics for a formula or cask")
    p_info.add_argument("package")
    p_info.set_defaults(func=cmd_info)

    p_search = sub.add_parser("search", help="Perform a substring search of cask tokens and formula names")
    p_search.add_argument("query")
    p_search.set_defaults(func=cmd_search)

    p_upd = sub.add_parser("update", help="Fetch the newest version of CoffeeBrewery and all formulae")
    p_upd.set_defaults(func=cmd_update)

    p_tap = sub.add_parser("tap", help="Tap a formula repository")
    p_tap.add_argument("repo")
    p_tap.add_argument("url", nargs="?")
    p_tap.set_defaults(func=cmd_tap)

    p_untap = sub.add_parser("untap", help="Remove a tapped formula repository")
    p_untap.add_argument("repo")
    p_untap.set_defaults(func=cmd_untap)

    p_bot = sub.add_parser("bottle", help="Generate a bottle from a formula installed with --build-bottle")
    p_bot.add_argument("packages", nargs="+")
    p_bot.add_argument("--root-url", default="https://ghcr.io")
    p_bot.set_defaults(func=cmd_bottle)

    p_svc = sub.add_parser("services", help="Manage background services with launchctl or systemd")
    p_svc.add_argument("action", choices=["start", "stop", "restart", "run", "list", "cleanup"])
    p_svc.add_argument("formula", nargs="?")
    p_svc.set_defaults(func=lambda a: manage_service(a.action, a.formula))

    p_comp = sub.add_parser("completions", help="Generate shell completion script")
    p_comp.add_argument("shell", choices=["bash", "zsh", "fish"])
    p_comp.set_defaults(func=lambda a: print(generate_completion(a.shell)))

    p_doc = sub.add_parser("doctor", help="Check your system for potential problems")
    p_doc.set_defaults(func=cmd_doctor)
    args = parser.parse_args()
    args.func(args)
