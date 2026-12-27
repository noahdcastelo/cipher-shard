"""Generate deterministic password components offline."""

import base64
import getpass
import hmac
import os
import re
import secrets
import sys
import warnings

from argon2.exceptions import HashingError
from argon2.low_level import Type, hash_secret_raw

# Public interoperability constant. Use --new-salt for a unique profile.
DEFAULT_SALT = b"CipherShard/salt"

HELP = """CipherShard - Generate password components offline

Usage
  ciphershard [-n N] [--confirm | -v]
  ciphershard --new-salt

At Salt, enter 32 hexadecimal digits or press Enter to use the default.
At >, type your input. It stays hidden. CipherShard prints one line and exits.

Options
  -n, --length N   Print the first N characters (1 to 88, default 88).
      --confirm    Ask for the same input again at >> to confirm it.
      --new-salt   Print a new salt and exit. Save it to reproduce the result.
  -v, --verbose    Show warnings and progress.
  -h, --help       Show this help and exit.

Example
  ciphershard -n 16 --confirm

Use an interactive terminal. Never pass passwords as command-line arguments."""


class InputError(ValueError):
    """Static message safe to show without disclosing the original input."""


def encode_field(value: str, *, required: bool = False) -> bytes:
    """Only an empty string omits an optional field. Preserve printable text."""
    if not isinstance(value, str):
        raise InputError("Enter text on a single line.")
    if not value and not required:
        return b""
    if not value.strip() or not value.isprintable():
        raise InputError("Enter printable text with at least one non-space character.")
    return value.encode("utf-8")


def parse_salt(text: str) -> bytes:
    """A blank field selects the public default. Never ignore malformed text."""
    if text == "":
        return DEFAULT_SALT
    if not isinstance(text, str) or re.fullmatch(r"[0-9a-fA-F]{32}", text) is None:
        raise InputError("Invalid salt. Enter 32 hexadecimal digits or leave the field blank.")
    return bytes.fromhex(text)


def derive_key(password1: str, salt: bytes, password3: str = "") -> bytes:
    """Derive one key per profile, keeping the single-input encoding intact."""
    if not isinstance(salt, bytes) or len(salt) != 16:
        raise InputError("The salt must be exactly 16 bytes long.")
    material = encode_field(password1, required=True)
    context = encode_field(password3)
    if context:
        # NUL is forbidden inside both fields, so the boundary is unambiguous.
        material += b"\x00" + context
    return hash_secret_raw(
        secret=material,
        salt=salt,
        type=Type.ID,
        version=19,
        memory_cost=2_097_152,  # KiB total
        time_cost=10,
        parallelism=4,
        hash_len=64,
    )


def full_output(key: bytes, password2: str = "") -> str:
    """Use the exact UTF-8 message. Keep the full digest and Base64url padding."""
    if not isinstance(key, bytes) or len(key) != 64:
        raise InputError("The key must be exactly 64 bytes long.")
    digest = hmac.digest(key, encode_field(password2), "sha512")
    return base64.urlsafe_b64encode(digest).decode("ascii")


def generate(password1: str, password2: str = "", password3: str = "", salt: str = "") -> str:
    """Return the full password component. A custom salt is a 32-digit hex string."""
    encode_field(password2)  # Check all inputs before allocating the Argon2 workspace.
    return full_output(derive_key(password1, parse_salt(salt), password3), password2)


def erase_prompt(columns: int) -> None:
    """Undo the newline from input/getpass, clearing only the completed field."""
    if os.name != "nt" and os.environ.get("TERM") == "dumb":
        return
    try:
        fd = sys.stderr.fileno()
        width = os.get_terminal_size(fd).columns
    except (AttributeError, OSError, ValueError):
        return
    rows = 1 + (columns - 1) // width if width else 1
    erase = "\x1b[1A\r\x1b[2K" * rows
    if os.name != "nt":
        print(erase, end="", file=sys.stderr, flush=True)
        return

    # Windows PowerShell may have virtual terminal processing disabled.
    import ctypes
    import msvcrt
    from ctypes import wintypes

    console = ctypes.windll.kernel32
    handle = wintypes.HANDLE(msvcrt.get_osfhandle(fd))
    mode = wintypes.DWORD()
    if not console.GetConsoleMode(handle, ctypes.byref(mode)):
        return
    enable_vt = 0x0004
    if not console.SetConsoleMode(handle, mode.value | enable_vt):
        return
    try:
        print(erase, end="", file=sys.stderr, flush=True)
    finally:
        console.SetConsoleMode(handle, mode.value)


def read_field(prompt: str, *, hidden: bool = True) -> str:
    if hidden:
        value = getpass.getpass(prompt)
        erase_prompt(len(prompt))
    else:
        print(prompt, end="", flush=True, file=sys.stderr)
        value = input()
        # Count only visible, valid salt characters when accounting for wrapping.
        visible = len(value) if re.fullmatch(r"[0-9a-fA-F]{1,32}", value) else 0
        erase_prompt(len(prompt) + visible)
    return value


def read_hidden(*, confirm: bool) -> str:
    """Read confidential text without silently falling back to visible input."""
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        value = read_field("> ")
        encoded = encode_field(value, required=True)
        if confirm:
            check = read_field(">> ")
            if not hmac.compare_digest(encoded, encode_field(check)):
                raise InputError("The inputs do not match. Operation canceled.")
    return value


def run_once(*, confirm: bool, verbose: bool, length: int | None = None) -> None:
    """Validate the salt before collecting any secrets, then print one result."""
    salt = parse_salt(read_field("Salt: ", hidden=False))
    if verbose and salt == DEFAULT_SALT:
        print("Using the public default salt.", file=sys.stderr)
    password = read_hidden(confirm=confirm)
    if verbose and len(password) < 20:
        print("Short input. Consider using a long, random passphrase.", file=sys.stderr)
    if verbose:
        print("Deriving the key with Argon2id (2 GiB)...", file=sys.stderr)
    result = full_output(derive_key(password, salt))
    print(result[:length], flush=True)


def parse_options(options: list[str]) -> tuple[str, int | None]:
    """Parse only known switches. Never include supplied values in diagnostics."""
    if options in (["--help"], ["-h"]):
        return "--help", None
    if options == ["--new-salt"]:
        return "--new-salt", None

    mode = ""
    length = None
    args = iter(options)
    for option in args:
        if not mode and option in ("--confirm", "--verbose", "-v"):
            mode = option
            continue
        if length is None and option in ("-n", "--length"):
            value = next(args, "")
        elif length is None and option.startswith("--length="):
            value = option.partition("=")[2]
        else:
            raise InputError("Invalid option. Run ciphershard --help for usage.")
        if not re.fullmatch(r"[1-9][0-9]?", value) or int(value) > 88:
            raise InputError("Use -n with an integer from 1 to 88.")
        length = int(value)
    return mode, length


def main() -> int:
    try:
        mode, length = parse_options(sys.argv[1:])
    except InputError as error:
        print(error, file=sys.stderr)
        return 2
    if mode == "--help":
        print(HELP)
        return 0
    if not all(stream and stream.isatty() for stream in (sys.stdin, sys.stdout, sys.stderr)):
        print("Run CipherShard in an interactive terminal without redirection.", file=sys.stderr)
        return 2
    try:
        if mode == "--new-salt":
            print(secrets.token_hex(16), flush=True)
        else:
            run_once(confirm=mode == "--confirm", verbose=mode in ("-v", "--verbose"), length=length)
        return 0
    except (KeyboardInterrupt, EOFError):
        print(file=sys.stderr)
        return 130
    except getpass.GetPassWarning:
        print("Hidden input is unavailable. Operation canceled.", file=sys.stderr)
    except (MemoryError, HashingError, OverflowError):
        print("Key derivation failed. Make sure at least 2 GiB of memory is available.", file=sys.stderr)
    except (OSError, UnicodeError):
        print("Terminal or encoding error. Use a UTF-8 terminal.", file=sys.stderr)
    except InputError as error:
        print(error, file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
