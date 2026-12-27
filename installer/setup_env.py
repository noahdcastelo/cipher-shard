"""Shared installer. No credential input, pip installs confined to a local venv."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCK = ROOT / "requirements.txt"
APP = ROOT / "generator.py"
ENVS = (ROOT / ".venv", ROOT / ".venv-ciphershard")
EXE = Path("Scripts/python.exe" if os.name == "nt" else "bin/python")
FLAGS = ("-I", "-B", "-X", "utf8")
PIP = ("-m", "pip", "--isolated", "--disable-pip-version-check", "--no-input")
QUIET = ("--run", "--confirm", "--new-salt")
MODES = (*QUIET, "--verbose", "-v", "--install-only", "--install-cli", "--check", "--check-cli")
CLI_FILES = ("installer/setup_env.py", "requirements.txt", "generator.py")


def compatible():
    return (sys.implementation.name == "cpython" and sys.version_info.major == 3
            and sys.version_info >= (3, 11) and sys.version_info.releaselevel == "final"
            and sys.maxsize > 2**32)


def cli_root():
    if os.name == "nt":
        local = os.environ.get("LOCALAPPDATA")
        if not local or not Path(local).is_absolute():
            raise RuntimeError("A per-user installation requires an absolute path in LOCALAPPDATA.")
        return Path(local) / "Programs" / "CipherShard"
    return Path.home() / ".local" / "share" / "ciphershard"


def private_env():
    prefix = Path(sys.prefix)
    if sys.prefix == sys.base_prefix or (prefix not in ENVS and prefix != cli_root() / ".venv"):
        return False
    if prefix.is_symlink() or prefix.resolve() != prefix:
        return False
    config = (prefix / "pyvenv.cfg").read_text(encoding="utf-8", errors="replace")
    return bool(re.search(r"(?mi)^include-system-site-packages\s*=\s*false\s*$", config))


def probe(mode):
    if not compatible():
        return 1
    try:
        if mode == "--probe":
            import ensurepip
            import venv
            return 0
        if not private_env():
            return 1
        import pip
        if mode == "--probe-env":
            return 0
        from importlib.metadata import version
        from argon2.low_level import Type, hash_secret_raw
        # Project lock format: exact pins and hashes. CPython uses all current pins.
        pins = re.findall(r"(?m)^([\w.-]+)==([\w.+-]+)", LOCK.read_text("utf-8"))
        if not pins or any(version(name) != expected for name, expected in pins):
            return 1
        return 0
    except (ImportError, OSError, ValueError):
        return 1


def run(exe, *args, quiet=False):
    return subprocess.run(
        [str(exe), *FLAGS, *args], cwd=ROOT, check=False,
        stdout=subprocess.DEVNULL if quiet else None,
        stderr=subprocess.DEVNULL if quiet else None,
    ).returncode


def select_env(folders, check_only, quiet):
    for folder in folders:
        exe = folder / EXE
        if not exe.is_file() or folder.is_symlink() or folder.resolve() != folder:
            continue
        try:
            if run(exe, __file__, "--probe-env", quiet=True) == 0:
                if not quiet:
                    print(f"[1/3] Using the existing environment in {folder.name}.", flush=True)
                return exe
        except OSError:
            continue
    if check_only:
        raise RuntimeError("The environment is missing or incompatible. Run the installer again.")
    for folder in folders:
        if os.path.lexists(folder):
            if not quiet:
                print(f"Leaving the existing {folder.name} directory untouched.", flush=True)
            continue
        folder.mkdir()
        if not quiet:
            print(f"[1/3] Creating {folder.name} with Python {sys.version.split()[0]}...", flush=True)
        if run(sys.executable, "-m", "venv", str(folder)) != 0:
            raise RuntimeError("Could not create the environment. Check venv support, write permissions, and free disk space.")
        exe = folder / EXE
        if run(exe, __file__, "--probe-env", quiet=True):
            raise RuntimeError("The new Python environment is missing pip or is not isolated.")
        return exe
    raise RuntimeError("Incompatible environment. Back up the existing directory before reinstalling.")


def command_spec():
    """Return a user-local launcher path and its exact expected contents."""
    home = Path.home()
    commands = home / ".local" / "bin"
    search = [Path(p) for p in os.get_exec_path() if p and Path(p).is_absolute()]
    if os.name == "nt":
        scripts = Path(sys.base_prefix) / "Scripts"
        if (scripts.is_relative_to(home) and scripts in search
                and not (commands / "ciphershard.cmd").exists()):
            commands = scripts
        launcher = commands / "ciphershard.cmd"
        content = ('@echo off\nsetlocal DisableDelayedExpansion\n'
                   'set "CS_HOME=%LOCALAPPDATA%\\Programs\\CipherShard"\n'
                   '"%CS_HOME%\\.venv\\Scripts\\python.exe" -I -B -X utf8 "%CS_HOME%\\generator.py" %*\n'
                   'exit /b %errorlevel%\n')
    else:
        launcher = commands / "ciphershard"
        content = ('#!/bin/sh\napp="$HOME/.local/share/ciphershard"\n'
                   'exec "$app/.venv/bin/python" -I -B -X utf8 "$app/generator.py" "$@"\n')

    return launcher, content, commands in search


def check_destination(target, launcher, content, check_only):
    """Never adopt an unrelated directory or replace another command."""
    marker = target / ".ciphershard-install"
    if target.resolve() != target or marker.is_symlink() or (target.exists() and not marker.is_file()):
        raise RuntimeError(f"Refusing to overwrite the existing directory: {target}")
    if launcher.is_symlink() or (launcher.exists() and (
            not launcher.is_file() or launcher.read_text("utf-8") != content)):
        raise RuntimeError(f"Refusing to overwrite the existing command: {launcher}")
    if check_only and (not marker.is_file() or not launcher.is_file() or not os.access(launcher, os.X_OK)):
        raise RuntimeError("The launcher is missing or cannot be executed. Run the installer with --install-cli.")
    for name in CLI_FILES:
        dest = target / name
        if dest.resolve() != dest or (dest.exists() and not dest.is_file()):
            raise RuntimeError(f"Refusing to overwrite an unexpected destination: {dest}")
        if check_only and (not dest.is_file() or dest.read_bytes() != (ROOT / name).read_bytes()):
            raise RuntimeError(f"The installed copy of {name} is missing or differs from the source. Verify the source before updating.")


def manage_cli(check_only):
    target = cli_root()
    launcher, content, on_path = command_spec()
    check_destination(target, launcher, content, check_only)
    if not check_only:
        target.mkdir(parents=True, exist_ok=True)
        (target / ".ciphershard-install").touch(exist_ok=True)
        (target / "installer").mkdir(exist_ok=True)

    # The launcher always uses .venv. Never validate a fallback it will not use.
    prepare_environment((target / ".venv",), check_only, quiet=False)
    if not check_only:
        # Stage on the same filesystem and replace the generator last.
        with tempfile.TemporaryDirectory(dir=target) as stage:
            for name in CLI_FILES:
                shutil.copyfile(ROOT / name, Path(stage) / Path(name).name)
            for name in CLI_FILES:
                os.replace(Path(stage) / Path(name).name, target / name)
        launcher.parent.mkdir(parents=True, exist_ok=True)
        if not launcher.exists():
            with launcher.open("x", encoding="utf-8") as script:
                script.write(content)
        if os.name != "nt":
            launcher.chmod(0o755)
        check_destination(target, launcher, content, True)

    print(f"Application: {target}")
    print(f"Command: {launcher}")
    if not on_path:
        print(f"Add this directory to your user PATH: {launcher.parent}")
    elif (found := shutil.which("ciphershard")) and Path(found).resolve() != launcher.resolve():
        print(f"Warning: another command takes precedence in PATH: {found}", file=sys.stderr)
        return 1
    return 0


def prepare_environment(folders, check_only, quiet):
    exe = select_env(folders, check_only, quiet)
    if not quiet:
        print("[2/3] Checking package versions and dependencies...", flush=True)
    if run(exe, __file__, "--health", quiet=True):
        if check_only:
            raise RuntimeError("Dependencies are missing or incompatible. Run the installer again.")
        if run(exe, *PIP, "--require-virtualenv", "install", "--require-hashes",
               "--only-binary=:all:", "--force-reinstall", "-r", str(LOCK), quiet=quiet):
            raise RuntimeError("Installation failed. Check your network connection, certificates, and package compatibility.")
        if run(exe, __file__, "--health"):
            raise RuntimeError("Could not verify the installed packages.")
    if run(exe, *PIP, "check", quiet=quiet) or run(exe, str(APP), "--help", quiet=True):
        raise RuntimeError("The environment failed the final check.")
    if not quiet:
        print("[3/3] Environment verified.", flush=True)
    return exe


def launch(mode, length=None):
    if mode not in MODES or not compatible():
        raise RuntimeError("Invalid mode or missing 64-bit CPython 3.11 or later.")
    if not APP.is_file() or not LOCK.is_file():
        raise RuntimeError("Missing generator.py or requirements.txt. Check the project files.")
    if mode in ("--install-cli", "--check-cli"):
        return manage_cli(check_only=mode == "--check-cli")
    exe = prepare_environment(ENVS, mode == "--check", mode in QUIET)
    if mode in ("--check", "--install-only"):
        return 0
    options = [] if mode == "--run" else [mode]
    if length is not None:
        options.extend(["-n", length])
    return run(exe, str(APP), *options)


if __name__ == "__main__":
    try:
        if len(sys.argv) == 3 and sys.argv[1] in ("-n", "--length"):
            raise SystemExit(launch("--run", sys.argv[2]))
        mode = sys.argv[1] if len(sys.argv) == 2 else ""
        if mode in ("--probe", "--probe-env", "--health"):
            raise SystemExit(probe(mode))
        raise SystemExit(launch(mode))
    except KeyboardInterrupt:
        raise SystemExit(130)
    except (OSError, RuntimeError, UnicodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1)
