#!/usr/bin/env python3
"""Build xrcamd and package the KernelSU module zip.

Requires the Android NDK (r27c used). Set NDK / ANDROID_NDK_HOME, or edit
below. On Windows the bundled Windows NDK under tools/ is used by default.

Usage: python3 build.py [--ndk DIR]
"""
from __future__ import annotations

import argparse
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "scripts"))

from gxrbuild import find_ndk_clang, run, zip_dir  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def default_ndk() -> str:
    for var in ("NDK", "ANDROID_NDK_HOME", "ANDROID_NDK_ROOT"):
        if os.environ.get(var):
            return os.environ[var]
    return os.path.join(HERE, "tools", "android-ndk-r27c")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build gxr-xrcam module zip.")
    parser.add_argument("--ndk", default=default_ndk(), help="Android NDK path (default: $NDK or bundled)")
    args = parser.parse_args()

    cc = find_ndk_clang(args.ndk, api=34)
    bin_dir = os.path.join(HERE, "module", "bin")
    os.makedirs(bin_dir, exist_ok=True)

    out_bin = os.path.join(HERE, "module", "bin", "xrcamd")
    run([cc, "-O2", "-Wall", "-Wno-misleading-indentation", "-o", out_bin,
         os.path.join(HERE, "src", "xrcamd.c"),
         os.path.join(HERE, "src", "gpu.c"),
         "-ldl", "-lnativewindow", "-ljnigraphics", "-lEGL", "-lGLESv3",
         "-landroid", "-llog", "-pthread"])

    zip_path = os.path.join(HERE, "gxr-xrcam.zip")
    zip_dir(os.path.join(HERE, "module"), zip_path)
    print(f"built {zip_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
