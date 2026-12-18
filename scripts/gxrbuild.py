"""Shared cross-platform helpers for the GXR build scripts.

Everything in this repository builds with the Python standard library only, so
a virtualenv is optional. To set one up anyway, run:

    Linux/macOS:  scripts/venv-setup.sh
    Windows:      scripts\\venv-setup.bat
"""
from __future__ import annotations

import glob
import hashlib
import os
import shutil
import subprocess
import sys
import zipfile

IS_WINDOWS = os.name == "nt"


def die(msg: str) -> None:
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def run(argv, cwd=None):
    """Run a command, echo it, and abort on a non-zero exit code."""
    print("+", " ".join(str(a) for a in argv))
    cp = subprocess.run(argv, cwd=cwd)
    if cp.returncode != 0:
        die(f"command failed (exit {cp.returncode}): {' '.join(argv)}")
    return cp


def find_jar(candidates, description):
    """Return the first existing file from `candidates`, or abort."""
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    die(f"{description} not found. Looked in: {', '.join(candidates)}")


def find_java(hint_bin_dir=None):
    """Return ``(javac, java)`` absolute paths.

    Resolution order: `hint_bin_dir` (e.g. a bundled JDK ``bin/``), then
    ``JAVA_HOME/bin``, then ``PATH``. On Windows the ``.exe`` suffix is used.
    """
    javac_name = "javac.exe" if IS_WINDOWS else "javac"
    java_name = "java.exe" if IS_WINDOWS else "java"

    candidates = []
    if hint_bin_dir:
        candidates.append(os.path.join(hint_bin_dir, javac_name))
    java_home = os.environ.get("JAVA_HOME")
    if java_home:
        candidates.append(os.path.join(java_home, "bin", javac_name))
    on_path = shutil.which(javac_name)
    if on_path:
        candidates.append(on_path)

    for javac in candidates:
        if javac and os.path.isfile(javac):
            java = os.path.join(os.path.dirname(javac), java_name)
            if os.path.isfile(java):
                return javac, java
    die("javac/java not found. Install a JDK 11+ or set JAVA_HOME.")


def newest_glob(pattern, description):
    """Return the lexicographically-last match of `pattern` (like the PS
    ``Sort-Object FullName | Select-Object -Last 1``)."""
    matches = sorted(glob.glob(pattern))
    if not matches:
        die(f"{description} not found matching: {pattern}")
    return matches[-1]


def host_tag():
    """The NDK prebuilt host tag for the current platform."""
    import platform

    if IS_WINDOWS:
        return "windows-x86_64"
    machine = platform.machine().lower()
    if sys.platform == "darwin":
        return "darwin-arm64" if machine in ("arm64", "aarch64") else "darwin-x86_64"
    return "linux-x86_64" if machine in ("x86_64", "amd64") else f"linux-{machine}"


def find_ndk_clang(ndk_dir, api=34):
    """Locate the NDK aarch64 clang for the current host."""
    base = os.path.join(ndk_dir, "toolchains", "llvm", "prebuilt")
    if not os.path.isdir(base):
        die(f"NDK not found at {ndk_dir} (expected toolchains/llvm/prebuilt).")
    tag = host_tag()
    tag_bin = os.path.join(base, tag, "bin")
    names = (f"aarch64-linux-android{api}-clang.cmd", f"aarch64-linux-android{api}-clang")
    if os.path.isdir(tag_bin):
        for name in names:
            path = os.path.join(tag_bin, name)
            if os.path.isfile(path):
                return path
    available = sorted(
        d for d in os.listdir(base) if os.path.isdir(os.path.join(base, d))
    )
    die(
        f"NDK at {ndk_dir} has no prebuilt for host '{tag}' "
        f"(available: {', '.join(available) or 'none'}). "
        "Install the Android NDK r27+ for this platform and set "
        "NDK / ANDROID_NDK_HOME."
    )


def lf_text(data: bytes) -> bytes:
    """Re-encode text as UTF-8 (no BOM) with LF line endings."""
    text = data.decode("utf-8-sig")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text.encode("utf-8")


def normalize_lf(path: str) -> None:
    with open(path, "rb") as fh:
        data = fh.read()
    with open(path, "wb") as fh:
        fh.write(lf_text(data))


def normalize_lf_files(dir_path, names):
    """Normalize line endings of specific files (by name) under `dir_path`."""
    for name in names:
        path = os.path.join(dir_path, name)
        if os.path.isfile(path):
            normalize_lf(path)


def normalize_lf_sh(dir_path):
    """Normalize every top-level ``*.sh`` file under `dir_path` to LF."""
    for name in os.listdir(dir_path):
        if name.endswith(".sh"):
            normalize_lf(os.path.join(dir_path, name))


def iter_files(source_dir, exclude_names=()):
    """Yield ``(arcname, bytes)`` for every file under `source_dir`.

    Entry names use forward slashes, so the zip is portable across platforms.
    """
    for root, dirs, files in os.walk(source_dir):
        dirs.sort()
        for name in sorted(files):
            if name in exclude_names:
                continue
            full = os.path.join(root, name)
            rel = os.path.relpath(full, source_dir).replace(os.sep, "/")
            with open(full, "rb") as fh:
                yield rel, fh.read()


def make_zip(out_zip, text_dir=None, text_exclude=(), binary_files=()):
    """Write `out_zip`.

    ``text_dir``: all files under it are stored as LF-normalized UTF-8 text
    (relative paths, forward slashes), excluding `text_exclude` names.
    ``binary_files``: iterable of ``(arcname, path)`` stored verbatim.
    """
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        if text_dir:
            for arcname, data in iter_files(text_dir, text_exclude):
                zf.writestr(arcname, lf_text(data))
        for arcname, path in binary_files:
            zf.write(path, arcname)


def zip_dir(source_dir, out_zip):
    """Zip every file under `source_dir` (recursive) with forward-slash names."""
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for arcname, data in iter_files(source_dir):
            zf.writestr(arcname, data)


def write_sha256sums(stage_dir):
    """Write a ``SHA256SUMS`` manifest (``<hex>  <name>``, sha256sum format)
    over every file directly inside `stage_dir`, sorted by name."""
    lines = []
    for name in sorted(os.listdir(stage_dir)):
        path = os.path.join(stage_dir, name)
        if not os.path.isfile(path) or name == "SHA256SUMS":
            continue
        with open(path, "rb") as fh:
            digest = hashlib.sha256(fh.read()).hexdigest()
        lines.append(f"{digest}  {name}")
    with open(os.path.join(stage_dir, "SHA256SUMS"), "w", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")


def stage_module(module_dir, stage_dir, extra_files=(), sha256sums=False):
    """Copy `module_dir` to `stage_dir`, add `extra_files` (arcname, path),
    LF-normalize scripts/config, optionally write SHA256SUMS, and return the
    stage dir ready to be zipped."""
    if os.path.exists(stage_dir):
        shutil.rmtree(stage_dir)
    shutil.copytree(module_dir, stage_dir)

    normalize_lf_sh(stage_dir)
    normalize_lf_files(stage_dir, ("module.prop", "config.conf"))

    for arcname, path in extra_files:
        shutil.copyfile(path, os.path.join(stage_dir, arcname))

    if sha256sums:
        write_sha256sums(stage_dir)

    return stage_dir
