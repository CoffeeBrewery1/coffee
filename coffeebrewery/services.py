import os
import platform
import subprocess
from pathlib import Path
from .config import CELLAR, PREFIX, TAPS_DIR
from .formatter import ohai, opoo, odie, BOLD, GREEN, RED, RESET
from .formula import load_formula

IS_MAC = platform.system() == "Darwin"
MAC_PLIST_DIR = Path.home() / "Library" / "LaunchAgents"
LINUX_UNIT_DIR = Path.home() / ".config" / "systemd" / "user"


def _get_service_cmd(formula_name: str) -> list[str]:
    formula = load_formula(formula_name)
    svc = getattr(formula, "service", None)
    if not svc:
        odie(f"Formula '{formula_name}' does not define a service.")
    if not (CELLAR / formula_name).exists():
        odie(f"Formula '{formula_name}' is not installed. Run `coffee install {formula_name}` first.")
    return [str(PREFIX / "bin" / svc[0])] + [str(arg) for arg in svc[1:]]


def _mac_plist_path(formula_name: str) -> tuple[str, Path]:
    label = f"org.coffeebrewery.{formula_name}"
    return label, MAC_PLIST_DIR / f"{label}.plist"


def _linux_unit_path(formula_name: str) -> tuple[str, Path]:
    unit_name = f"coffee.{formula_name}.service"
    return unit_name, LINUX_UNIT_DIR / unit_name


def _write_mac_plist(formula_name: str, cmd: list[str], run_at_load: bool) -> Path:
    MAC_PLIST_DIR.mkdir(parents=True, exist_ok=True)
    label, plist_path = _mac_plist_path(formula_name)
    log_dir = PREFIX / "var" / "log"
    log_dir.mkdir(parents=True, exist_ok=True)

    args_xml = "\n".join(f"        <string>{arg}</string>" for arg in cmd)
    run_load_tag = "<true/>" if run_at_load else "<false/>"

    plist_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://apple.com">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>{label}</string>
    <key>ProgramArguments</key>
    <array>
{args_xml}
    </array>
    <key>RunAtLoad</key>
    {run_load_tag}
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>{log_dir}/{formula_name}.log</string>
    <key>StandardErrorPath</key>
    <string>{log_dir}/{formula_name}.err.log</string>
</dict>
</plist>
"""
    plist_path.write_text(plist_content, encoding="utf-8")
    return plist_path


def _write_linux_unit(formula_name: str, cmd: list[str]) -> str:
    LINUX_UNIT_DIR.mkdir(parents=True, exist_ok=True)
    unit_name, unit_path = _linux_unit_path(formula_name)
    exec_cmd = " ".join(cmd)

    unit_content = f"""[Unit]
Description=CoffeeBrewery {formula_name} service
After=network.target

[Service]
Type=simple
ExecStart={exec_cmd}
Restart=always
RestartSec=5

[Install]
WantedBy=default.target
"""
    unit_path.write_text(unit_content, encoding="utf-8")
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
    return unit_name


def list_services() -> None:
    print(f"{BOLD}{'Name':<20} {'Status':<12} {'User':<15} {'File'}{RESET}")
    user = os.environ.get("USER", "unknown")

    if IS_MAC:
        if not MAC_PLIST_DIR.exists():
            return
        ps_out = subprocess.run(["launchctl", "list"], capture_output=True, text=True).stdout
        for plist in sorted(MAC_PLIST_DIR.glob("org.coffeebrewery.*.plist")):
            name = plist.stem.replace("org.coffeebrewery.", "")
            label = plist.stem
            is_running = any(label in line and not line.startswith("-") for line in ps_out.splitlines())
            status = f"{GREEN}started{RESET}" if is_running else f"{RED}stopped{RESET}"
            print(f"{name:<20} {status:<21} {user:<15} {plist}")
    else:
        if not LINUX_UNIT_DIR.exists():
            return
        for unit in sorted(LINUX_UNIT_DIR.glob("coffee.*.service")):
            name = unit.name.removeprefix("coffee.").removesuffix(".service")
            res = subprocess.run(
                ["systemctl", "--user", "is-active", unit.name],
                capture_output=True,
                text=True,
            )
            active = res.stdout.strip() == "active"
            status = f"{GREEN}started{RESET}" if active else f"{RED}stopped{RESET}"
            print(f"{name:<20} {status:<21} {user:<15} {unit}")


def cleanup_services() -> None:
    ohai("Cleaning up unused CoffeeBrewery service files...")
    if IS_MAC and MAC_PLIST_DIR.exists():
        for plist in MAC_PLIST_DIR.glob("org.coffeebrewery.*.plist"):
            name = plist.stem.replace("org.coffeebrewery.", "")
            if not (CELLAR / name).exists():
                subprocess.run(["launchctl", "unload", "-w", str(plist)], check=False)
                plist.unlink()
                print(f"Removed orphaned plist: {plist}")
    elif not IS_MAC and LINUX_UNIT_DIR.exists():
        for unit in LINUX_UNIT_DIR.glob("coffee.*.service"):
            name = unit.name.removeprefix("coffee.").removesuffix(".service")
            if not (CELLAR / name).exists():
                subprocess.run(["systemctl", "--user", "disable", "--now", unit.name], check=False)
                unit.unlink()
                print(f"Removed orphaned unit: {unit}")
        subprocess.run(["systemctl", "--user", "daemon-reload"], check=False)


def manage_service(action: str, formula_name: str | None = None) -> None:
    if action == "list":
        list_services()
        return

    if action == "cleanup":
        cleanup_services()
        return

    if not formula_name:
        odie(f"Formula name required for `coffee services {action}`.")

    if IS_MAC:
        label, plist_path = _mac_plist_path(formula_name)

        if action in ("start", "run", "restart"):
            cmd = _get_service_cmd(formula_name)
            if action == "restart" and plist_path.exists():
                subprocess.run(["launchctl", "unload", str(plist_path)], check=False)

            plist = _write_mac_plist(formula_name, cmd, run_at_load=(action != "run"))
            load_args = ["launchctl", "load", "-w", str(plist)] if action != "run" else ["launchctl", "load", str(plist)]
            subprocess.run(load_args, check=True)
            if action == "run":
                subprocess.run(["launchctl", "start", label], check=True)
            ohai(f"Successfully started `{formula_name}` (label: {label})")

        elif action == "stop":
            if plist_path.exists():
                subprocess.run(["launchctl", "unload", "-w", str(plist_path)], check=False)
                plist_path.unlink()
                ohai(f"Successfully stopped `{formula_name}` (label: {label})")
            else:
                opoo(f"Service `{formula_name}` is not registered.")

    else:
        unit_name, unit_path = _linux_unit_path(formula_name)

        if action in ("start", "run", "restart"):
            cmd = _get_service_cmd(formula_name)
            _write_linux_unit(formula_name, cmd)
            if action == "run":
                subprocess.run(["systemctl", "--user", "start", unit_name], check=True)
            else:
                subprocess.run(["systemctl", "--user", "enable", "--now", unit_name], check=True)
                if action == "restart":
                    subprocess.run(["systemctl", "--user", "restart", unit_name], check=True)
            ohai(f"Successfully started `{formula_name}` (unit: {unit_name})")

        elif action == "stop":
            if unit_path.exists():
                subprocess.run(["systemctl", "--user", "disable", "--now", unit_name], check=False)
                unit_path.unlink()
                subprocess.run(["systemctl", "--user", "daemon-reload"], check=False)
                ohai(f"Successfully stopped `{formula_name}` (unit: {unit_name})")
            else:
                opoo(f"Service `{formula_name}` is not registered.")
