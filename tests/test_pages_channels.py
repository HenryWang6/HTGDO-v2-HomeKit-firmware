import json
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.pages_channels import assemble_pages, select_channels
from scripts.release_assets import asset_names, prepare_release


OFFICIAL = "htgdo-v2-homekit-5"
PRERELEASE = "htgdo-v2-homekit-10"
DOCS = Path(__file__).resolve().parents[1] / "docs"


def release(tag, *, prerelease=False, draft=False, missing=None):
    assets = asset_names(tag).values() if tag.startswith("htgdo-v2-homekit-") else []
    return {
        "tag_name": tag,
        "draft": draft,
        "prerelease": prerelease,
        "assets": [{"name": name} for name in assets if name != missing],
    }


class PagesChannelsTests(unittest.TestCase):
    def test_selects_complete_releases_by_numeric_version(self):
        self.assertEqual(
            select_channels([
                release("v3.10"),
                release("htgdo-v2-homekit-11", draft=True),
                release("htgdo-v2-homekit-12", prerelease=True, missing="SHA256SUMS"),
                release("htgdo-v2-homekit-4"),
                release("htgdo-v2-homekit-9", prerelease=True),
                release(OFFICIAL),
                release(PRERELEASE, prerelease=True),
            ]),
            (OFFICIAL, PRERELEASE),
        )

    def test_without_a_newer_prerelease_only_selects_official(self):
        for extras in ([], [release("htgdo-v2-homekit-4", prerelease=True)]):
            with self.subTest(extras=extras):
                self.assertEqual(select_channels([release(OFFICIAL), *extras]), (OFFICIAL, None))

    def test_requires_a_complete_official_release(self):
        with self.assertRaisesRegex(ValueError, "No official"):
            select_channels([release(PRERELEASE, prerelease=True)])

    def test_assembly_preserves_root_urls_and_uses_verified_assets(self):
        with TemporaryDirectory() as scratch:
            root = Path(scratch)
            build = root / "build"
            build.mkdir()
            for name in ("firmware.factory.bin", "firmware.bin", "firmware.elf"):
                (build / name).write_bytes(name.encode())
            for tag in (OFFICIAL, PRERELEASE):
                prepare_release(build, root / tag, tag)

            def download(tag, directory):
                shutil.copytree(root / tag, directory, dirs_exist_ok=True)

            official_only = root / "official_only"
            assemble_pages([release(OFFICIAL)], DOCS, official_only, download)
            self.assertEqual(
                {p.name for p in official_only.iterdir()},
                {"index.html", "flash.html", "installer.js", "manifest.json",
                 f"{OFFICIAL}.factory.bin", f"{OFFICIAL}.ota.bin", f"{OFFICIAL}.ota.md5"},
            )

            both = root / "both"
            releases = [release(OFFICIAL), release(PRERELEASE, prerelease=True)]
            assemble_pages(releases, DOCS, both, download)
            for tag, manifest_name in ((OFFICIAL, "manifest.json"), (PRERELEASE, "prerelease-manifest.json")):
                manifest = json.loads((both / manifest_name).read_text())
                self.assertEqual(manifest["version"], tag)
                self.assertEqual(manifest["builds"][0]["parts"][0]["path"], f"{tag}.factory.bin")
                for suffix in ("factory.bin", "ota.bin", "ota.md5"):
                    name = f"{tag}.{suffix}"
                    self.assertEqual((both / name).read_bytes(), (root / tag / name).read_bytes())

            (root / PRERELEASE / f"{PRERELEASE}.ota.bin").write_bytes(b"corrupt")
            bad_output = root / "bad"
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                assemble_pages(releases, DOCS, bad_output, download)
            self.assertFalse(bad_output.exists())
