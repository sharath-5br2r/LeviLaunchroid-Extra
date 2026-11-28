#!/usr/bin/env python3
import json
import os
import re
import shutil
import subprocess
import glob
import zipfile
from datetime import datetime, timezone
from pathlib import Path


def find_aapt():
    tools = [shutil.which("aapt2"), shutil.which("aapt")]
    android_home = os.environ.get("ANDROID_HOME", "")
    if android_home:
        tools += sorted(glob.glob(f"{android_home}/build-tools/*/aapt2"), reverse=True)
        tools += sorted(glob.glob(f"{android_home}/build-tools/*/aapt"), reverse=True)
    for candidate in tools:
        if candidate and os.path.exists(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def main():
    version = os.environ["RELEASE_VERSION"]
    filename = os.environ["APK_FILE"]
    apk = Path(filename)
    tool = find_aapt()
    data = {}
    if tool:
        try:
            output = subprocess.run([tool, "dump", "badging", str(apk)], capture_output=True,
                                    text=True, check=False).stdout
            patterns = {
                "minSdk": r"(?:sdkVersion|minSdkVersion):\x27([^\x27]+)\x27",
                "versionCode": r"versionCode=\x27([^\x27]+)\x27",
                "densities": r"densities:\s*(.+)",
                "nativeLibraries": r"native-code:\s*(.+)",
            }
            for key, pattern in patterns.items():
                match = re.search(pattern, output)
                if match:
                    raw = match.group(1).strip()
                    if key in ("densities", "nativeLibraries"):
                        data[key] = [item.strip("\x27\"") for item in raw.split() if item.strip("\x27\"")]
                    else:
                        data[key] = raw
        except Exception as e:
            print(f"aapt dump execution failed: {e}")

    # Fallback to inspecting APK zip directly if aapt did not extract nativeLibraries
    if "nativeLibraries" not in data or not data["nativeLibraries"]:
        try:
            if zipfile.is_zipfile(str(apk)):
                with zipfile.ZipFile(str(apk), "r") as z:
                    libs = set()
                    for f in z.namelist():
                        if f.startswith("lib/") and "/" in f[4:]:
                            arch = f.split("/")[1]
                            if arch:
                                libs.add(arch)
                    if libs:
                        data["nativeLibraries"] = sorted(list(libs))
        except Exception as e:
            print(f"zip inspection failed: {e}")

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    file_data = {
        "name": "levilaunchroid-extra", "version": version,
        "appKey": "levilaunchroid-extra", "appName": "LeviLaunchroid Extra",
        "arch": "all", "fileType": "APK", "brandKey": None, "brandName": None,
        "variant": None, "subVariant": None, "packageName": "org.levimc.launcher",
        "patchSources": [], "changelogs": [],
        "originBuild": version, "publishedAt": now,
    }
    for key in ("minSdk", "versionCode", "densities", "nativeLibraries"):
        if key in data and data[key]:
            file_data[key] = data[key]
    file_data = {key: value for key, value in file_data.items() if value is not None and value != []}
    manifest = {"schema": 1, "kind": "build",
                "meta": {"build": version, "channel": "stable", "publishedAt": now},
                "files": {filename: file_data}}
    Path("build.json").write_text(json.dumps(manifest, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
