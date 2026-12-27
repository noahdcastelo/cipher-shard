#!/usr/bin/env bash
set -euo pipefail

fail() { printf 'Error: %s\n' "$*" >&2; exit 1; }
usage() {
    printf '%s\n' 'CipherShard | Ubuntu, Kali Linux, and Debian' \
        'bash installer/linux.sh --install-cli   Install or update the ciphershard command.' \
        'bash installer/linux.sh --check-cli     Check the installed command against this copy.' \
        'bash installer/linux.sh --install-only  Set up the project directory only.' \
        'bash installer/linux.sh --check         Check the project directory only.' \
        'bash installer/linux.sh [--confirm | --new-salt | --verbose | -n N | --length N]' \
        'With no options, the script sets up the environment and starts the generator. Never pass passwords as command-line arguments.'
}
extra=()
if [[ ${1:-} == -n || ${1:-} == --length ]]; then
    [[ $# == 2 && $2 =~ ^([1-9]|[1-7][0-9]|8[0-8])$ ]] || { usage; exit 2; }
    extra=("$2")
elif (( $# > 1 )); then
    usage
    exit 2
fi
mode=--run
if (( $# )); then mode=$1; fi
case "$mode" in
    --run|--install-only|--install-cli|--check-cli|--check|--confirm|--new-salt|--verbose|-v|-n|--length) ;;
    -h|--help) usage; exit 0 ;;
    *) usage; exit 2 ;;
esac

unset CDPATH
script=$(readlink -f -- "$0")
cd -P -- "$(dirname -- "$script")/.."
for name in generator.py requirements.txt installer/setup_env.py; do
    [[ -f "$name" ]] || fail "Missing $name. Check the project files."
done
[[ "$(getconf LONG_BIT)" == 64 ]] || fail 'CipherShard requires a 64-bit system.'
flags=(-I -B -X utf8 installer/setup_env.py)
try_python() {
    local candidate=$1 probe=$2
    if "$candidate" "${flags[@]}" "$probe" >/dev/null 2>&1; then
        exec "$candidate" "${flags[@]}" "$mode" "${extra[@]}"
    fi
}
if [[ "$mode" == --check-cli ]]; then
    installed="$HOME/.local/share/ciphershard/.venv/bin/python"
    [[ -f "$HOME/.local/share/ciphershard/.ciphershard-install" && -x "$installed" ]] || fail 'The ciphershard command is unavailable. Use --install-cli.'
    exec "$installed" "${flags[@]}" "$mode"
fi
for folder in .venv .venv-ciphershard; do
    if [[ ! -L "$folder" && -x "$folder/bin/python" ]]; then
        try_python "$folder/bin/python" --probe-env
    fi
done
[[ "$mode" != --check ]] || fail 'No local environment found. Use --install-only to create one or --check-cli to check the installed command.'

for candidate in python3 python3.13 python3.14 python3.12 python3.11 python3.15 python; do
    if executable=$(type -P "$candidate"); then
        try_python "$executable" --probe
    fi
done

# Prefer a runtime already managed by uv before requesting any system change.
use_managed() {
    local found
    if found=$("$1" python find --no-config --managed-python --no-python-downloads \
               --no-project '>=3.11,<3.16' 2>/dev/null); then
        try_python "$found" --probe
    fi
}
if uv_bin=$(type -P uv); then
    use_managed "$uv_bin"
fi

# Only apt runs with elevated privileges. Never install Python packages into /usr.
if [[ -x /usr/bin/apt-get ]] && { (( EUID == 0 )) || [[ -x /usr/bin/sudo ]]; }; then
    admin=()
    if (( EUID != 0 )); then admin=(/usr/bin/sudo --); fi
    echo 'Installing python3 and python3-venv from the system repositories...'
    "${admin[@]}" /usr/bin/apt-get update
    "${admin[@]}" /usr/bin/apt-get install --no-remove --no-install-recommends -y \
        python3 python3-venv ca-certificates
    try_python /usr/bin/python3 --probe
fi

# Older distributions may still offer only Python 3.10 as their default.
# Never change /usr/bin/python3. Install a separate user-local runtime.
temp_env=""
if ! uv_bin=$(type -P uv); then
    [[ -x /usr/bin/python3 && -f installer/uv-bootstrap.txt ]] || \
        fail 'Python or uv is unavailable. Check your access to APT and sudo.'
    temp_env=$(mktemp -d)
    trap 'rm -rf -- "$temp_env"' EXIT
    /usr/bin/python3 -I -m venv "$temp_env" || fail 'Install python3-venv using APT.'
    "$temp_env/bin/python" -I -m pip --isolated --disable-pip-version-check --no-input \
        --require-virtualenv install --require-hashes --only-binary=:all: \
        -r installer/uv-bootstrap.txt
    uv_bin=$temp_env/bin/uv
fi
echo 'Installing CPython 3.13 separately from the system Python...'
"$uv_bin" python install --no-config --no-bin 3.13
python_path=$("$uv_bin" python find --no-config --managed-python --no-python-downloads --no-project 3.13)
if [[ -n "${temp_env:-}" && "$uv_bin" == "$temp_env/bin/uv" ]]; then
    rm -rf -- "$temp_env"
    trap - EXIT
fi
try_python "$python_path" --probe
fail 'Could not find 64-bit CPython 3.11 or later with venv support.'
