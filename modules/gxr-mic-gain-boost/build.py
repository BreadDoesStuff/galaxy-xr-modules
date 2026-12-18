#!/usr/bin/env python3
"""Build the mic boost daemon (src/ -> micd.dex) and package module/ into the
KernelSU module zip.

Needs a JDK 11+ (JAVA_HOME or javac on PATH) and the Android SDK
(android.jar + build-tools d8.jar). Text files get LF line endings; entry
paths use '/'. Does not touch the headset.

Usage: python3 build.py [--sdk DIR]
"""
from __future__ import annotations

import argparse
import glob
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "scripts"))

from gxrbuild import die, find_java, make_zip, newest_glob, run  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def default_sdk() -> str:
    for var in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        if os.environ.get(var):
            return os.environ[var]
    if os.name == "nt":
        return os.path.join(os.environ.get("LOCALAPPDATA", ""), "Android", "Sdk")
    home = os.path.expanduser("~")
    if sys.platform == "darwin":
        return os.path.join(home, "Library", "Android", "sdk")
    return os.path.join(home, "Android", "Sdk")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build gxr-mic-gain-boost module zip.")
    parser.add_argument("--sdk", default=default_sdk(), help="Android SDK path (default: $ANDROID_HOME or platform default)")
    args = parser.parse_args()

    sdk = args.sdk
    android_jar = newest_glob(os.path.join(sdk, "platforms", "android-*", "android.jar"),
                              "android.jar")
    d8_jar = newest_glob(os.path.join(sdk, "build-tools", "*", "lib", "d8.jar"),
                         "d8.jar")

    java_home_bin = os.path.join(os.environ["JAVA_HOME"], "bin") if os.environ.get("JAVA_HOME") else None
    javac, java = find_java(java_home_bin)

    out = os.path.join(HERE, "out")
    if os.path.exists(out):
        import shutil
        shutil.rmtree(out)
    stubs_out = os.path.join(out, "stubs")
    classes_out = os.path.join(out, "classes")
    os.makedirs(stubs_out)
    os.makedirs(classes_out)

    # Hidden framework API stubs: compile-only, never packaged (real classes
    # come from the framework).
    stubs_java = sorted(glob.glob(os.path.join(HERE, "stubs", "**", "*.java"), recursive=True))
    run([javac, "-nowarn", "-Xlint:-options", "--release", "8",
         "-cp", android_jar, "-d", stubs_out] + stubs_java)

    src_java = sorted(glob.glob(os.path.join(HERE, "src", "**", "*.java"), recursive=True))
    classpath = os.pathsep.join([stubs_out, android_jar])
    run([javac, "-nowarn", "-Xlint:-options", "--release", "8",
         "-cp", classpath, "-d", classes_out] + src_java)

    class_files = sorted(glob.glob(os.path.join(classes_out, "**", "*.class"), recursive=True))
    run([java, "-cp", d8_jar, "com.android.tools.r8.D8", "--release",
         "--min-api", "34", "--lib", android_jar, "--classpath", stubs_out,
         "--output", out] + class_files)

    module_dir = os.path.join(HERE, "module")
    zip_path = os.path.join(HERE, "gxr-mic-gain-boost.zip")
    make_zip(
        zip_path,
        text_dir=module_dir,
        text_exclude=("deploy.sh",),
        binary_files=(("micd.dex", os.path.join(out, "classes.dex")),),
    )
    print(f"built {zip_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
