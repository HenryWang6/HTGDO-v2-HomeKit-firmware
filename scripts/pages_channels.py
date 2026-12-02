"""Assemble the Web Installer from verified GitHub Release assets."""

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.release_assets import asset_names, verify_release


def select_channels(releases):
    candidates = {False: {}, True: {}}
    for release in releases:
        tag = release["tag_name"]
        match = re.fullmatch(r"htgdo-v2-homekit-([1-9][0-9]*)", tag)
        if release["draft"] or not match:
            continue
        assets = {asset["name"] for asset in release["assets"]}
        if not set(asset_names(tag).values()) <= assets:
            continue
        candidates[release["prerelease"]][int(match[1])] = tag

    official, prerelease = candidates[False], candidates[True]
    if not official:
        raise ValueError("No official HomeKit release has all required assets")
    official_number = max(official)
    prerelease_number = max((number for number in prerelease if number > official_number), default=0)
    return official[official_number], prerelease.get(prerelease_number)


def assemble_pages(releases, docs, output, download):
    official, prerelease = select_channels(releases)
    with TemporaryDirectory() as scratch:
        downloads = Path(scratch)
        for tag in filter(None, (official, prerelease)):
            directory = downloads / tag
            directory.mkdir()
            download(tag, directory)
            verify_release(directory, tag)

        output.mkdir(parents=True, exist_ok=False)
        for name in ("index.html", "flash.html", "installer.js"):
            shutil.copy2(docs / name, output / name)
        for tag, manifest in ((official, "manifest.json"), (prerelease, "prerelease-manifest.json")):
            if tag is None:
                continue
            names = asset_names(tag)
            for key in ("factory", "ota", "md5"):
                shutil.copy2(downloads / tag / names[key], output / names[key])
            shutil.copy2(downloads / tag / names["manifest"], output / manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--output", type=Path, default=Path("pages"))
    args = parser.parse_args()

    def download(tag, directory):
        command = ["gh", "release", "download", tag, "--repo", args.repo, "--dir", str(directory)]
        for name in asset_names(tag).values():
            command.extend(("--pattern", name))
        subprocess.run(command, check=True)

    releases = [release for page in json.load(sys.stdin) for release in page]
    assemble_pages(releases, Path("docs"), args.output, download)


if __name__ == "__main__":
    main()
