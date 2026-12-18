#!/usr/bin/env python3
"""Build gxr_passthrough_anywhere KernelSU module zip.

Needs: JDK 11+ (javac/java), r8.jar (com.android.tools:r8 from Google maven).

Usage: python3 build.py [--jdk-bin DIR] [--r8 JAR]
"""
from __future__ import annotations

import argparse
import glob
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "scripts"))

from gxrbuild import find_jar, find_java, run, stage_module, zip_dir  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))

DEFAULT_JDK_BIN = os.path.join(HERE, "tools", "jdk-25.0.4.1+1", "bin")
# The bundled r8.jar lives at the repo root tools/ dir; keep the module-local
# path first to match the original script, then fall back to the repo copy.
DEFAULT_R8 = os.path.join(HERE, "tools", "r8.jar")
REPO_R8 = os.path.join(REPO, "tools", "r8.jar")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build gxr-passthrough-anywhere module zip.")
    parser.add_argument("--jdk-bin", default=DEFAULT_JDK_BIN, help="JDK bin/ directory")
    parser.add_argument("--r8", default=DEFAULT_R8, help="Path to r8.jar")
    args = parser.parse_args()

    javac, java = find_java(args.jdk_bin)
    r8 = find_jar([args.r8, REPO_R8], "r8.jar")

    out = os.path.join(HERE, "out")
    cls = os.path.join(out, "classes")
    stubs = os.path.join(out, "stubs")
    if os.path.exists(out):
        import shutil
        shutil.rmtree(out)
    os.makedirs(cls)
    os.makedirs(stubs)

    # Framework stubs (compile-only, NOT packaged; real classes come from
    # framework.jar at runtime).
    stubs_java = sorted(glob.glob(os.path.join(HERE, "stubs", "**", "*.java"), recursive=True))
    run([javac, "-nowarn", "-Xlint:-options", "--release", "8", "-d", stubs] + stubs_java)

    main_java = os.path.join(HERE, "src", "com", "gxr", "pt", "Main.java")
    run([javac, "-nowarn", "-Xlint:-options", "--release", "8",
         "-cp", stubs, "-d", cls, main_java])

    class_files = sorted(glob.glob(os.path.join(cls, "**", "*.class"), recursive=True))
    run([java, "-cp", r8, "com.android.tools.r8.D8", "--release",
         "--min-api", "30", "--classpath", stubs, "--output", out] + class_files)

    stage = stage_module(
        os.path.join(HERE, "module"),
        os.path.join(out, "module"),
        extra_files=(("ptd.dex", os.path.join(out, "classes.dex")),),
    )

    zip_path = os.path.join(HERE, "gxr-passthrough-anywhere.zip")
    zip_dir(stage, zip_path)
    print(f"built {zip_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
