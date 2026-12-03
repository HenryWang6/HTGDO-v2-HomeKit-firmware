from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ProductContractTests(unittest.TestCase):
    def test_shipping_environment_is_explicit_and_not_disco(self):
        platformio = (ROOT / "platformio.ini").read_text()
        shipping = platformio.split("[env:htgdo_v2_esp32]", 1)[1].split(
            "[env:ratgdo_esp32dev]", 1
        )[0]

        self.assertIn("extends = esp32_common", shipping)
        self.assertIn("-D HTGDO_V2", shipping)
        self.assertNotIn("RATGDO32_DISCO", shipping)
        self.assertNotIn("VL53L4CX", shipping)
        self.assertIn("55.03.38/platform-espressif32.zip", platformio)
        self.assertIn("6a1423137d798b856bda5f22dd222abfcd1131ee", platformio)
        self.assertIn("27f1c5075413f48776dffbc47cb954a9d2761ff4", platformio)

    def test_htgdo_identity_and_hap_metadata_are_single_sourced(self):
        ratgdo = (ROOT / "src/ratgdo.h").read_text()
        homekit = (ROOT / "src/homekit.cpp").read_text()
        provision = (ROOT / "src/provision.cpp").read_text()
        ratgdo_cpp = (ROOT / "src/ratgdo.cpp").read_text()
        serial_cli = (ROOT / "src/serialCLI.cpp").read_text()

        self.assertIn('FIRMWARE_IDENTITY "htgdo.homekit.v2.esp32"', ratgdo)
        self.assertIn('HARDWARE_TARGET "htgdo.v2.esp32"', ratgdo)
        self.assertIn('MANUF_NAME "HTGDO"', ratgdo)
        self.assertIn('MODEL_NAME "HTGDO-v2"', ratgdo)
        self.assertIn('HARDWARE_REVISION "2"', ratgdo)
        self.assertIn("Characteristic::Manufacturer(MANUF_NAME)", homekit)
        self.assertIn("Characteristic::Model(MODEL_NAME)", homekit)
        self.assertIn(
            "Characteristic::FirmwareRevision(HAP_FIRMWARE_VERSION)", homekit
        )
        self.assertIn("FIRMWARE_IDENTITY", provision)
        self.assertIn('"=== Starting %s version %s"', ratgdo_cpp)
        self.assertIn("FIRMWARE_IDENTITY, AUTO_VERSION", ratgdo_cpp)
        self.assertIn("Firmware identity:", serial_cli)
        self.assertIn("Hardware target:", serial_cli)

    def test_htgdo_soft_ap_and_web_branding_are_user_visible(self):
        soft_ap = (ROOT / "src/softAP.cpp").read_text()
        index = (ROOT / "src/www/index.html").read_text()
        logs = (ROOT / "src/www/logs.html").read_text()
        functions = (ROOT / "src/www/functions.js").read_text()
        manifest = (ROOT / "src/www/site.webmanifest").read_text()

        self.assertIn('SOFT_AP_SSID = "HTGDO Setup"', soft_ap)
        self.assertIn("WiFi.softAP(SOFT_AP_SSID)", soft_ap)
        self.assertIn("HTGDO rebooting.", soft_ap)

        for page in (index, logs):
            self.assertIn('content="HTGDO HomeKit"', page)
            self.assertIn("██  ██ ██████", page)
            self.assertIn("for HomeKit", page)
            self.assertIn("For HTGDO documentation and support", page)
            self.assertIn("https://github.com/ratgdo/homekit-ratgdo32", page)
            self.assertIn("homekit-ratgdo contributors", page)
            self.assertIn("HTGDO adaptations copyright (c) 2026 HTGDO", page)
            self.assertIn("GPL-3.0", page)

        self.assertIn("<title>HTGDO HomeKit</title>", index)
        self.assertIn("<title>HTGDO HomeKit Logs</title>", logs)
        self.assertIn("Reboot HTGDO", index)
        self.assertIn("HTGDO device status", logs)
        self.assertIn('"name": "HTGDO HomeKit"', manifest)
        self.assertIn('"short_name": "HTGDO"', manifest)
        self.assertIn("HenryWang6/HTGDO-v2-HomeKit-firmware", logs)

        self.assertIn("HTGDO Login Required", functions)
        self.assertIn('WiFi Network: "HTGDO Setup"', functions)
        self.assertIn("HTGDO device rebooting", functions)
        self.assertIn(
            'document.getElementById("docsLink").href = "https://github.com/" + gitUser + "/" + gitRepo',
            functions,
        )
        self.assertIn(
            'document.getElementById("contribLink").href = "https://github.com/" + gitUser + "/" + gitRepo + "/graphs/contributors"',
            functions,
        )
        self.assertNotIn("RATGDO Login Required", functions)
        self.assertNotIn("Reboot RATGDO", index)
        self.assertNotIn("RATDGO", index + logs + manifest)

    def test_ci_runs_tests_and_only_builds_shipping_target(self):
        workflow = (ROOT / ".github/workflows/ci.yml").read_text()

        self.assertIn("submodules: recursive", workflow)
        self.assertIn("name: Run tests", workflow)
        self.assertIn("pio run -e htgdo_v2_esp32", workflow)
        self.assertNotIn("pio run -e ratgdo_esp32dev", workflow)
        self.assertNotIn("upload-artifact", workflow)

    def test_release_workflow_shares_pages_across_all_operations(self):
        workflow = (ROOT / ".github/workflows/release.yml").read_text()

        self.assertIn("publish_prerelease", workflow)
        self.assertIn("Promote existing prerelease", workflow)
        self.assertIn("group: homekit-release", workflow)
        self.assertIn('BUILD_ENVIRONMENT: htgdo_v2_esp32', workflow)
        self.assertIn("submodules: recursive", workflow)
        self.assertIn("--prerelease", workflow)
        promote = workflow.split("\n  promote:\n", 1)[1].split("\n  pages:\n", 1)[0]
        self.assertIn("--prerelease=false --latest", promote)
        self.assertIn("sync_pages", workflow)
        self.assertIn("needs: [preflight, create_prerelease, promote]", workflow)
        self.assertIn("needs.create_prerelease.result == 'success'", workflow)
        self.assertIn("needs.promote.result == 'success'", workflow)
        self.assertIn("needs: pages", workflow)
        deploy = workflow.split("\n  deploy:\n", 1)[1]
        self.assertIn("!cancelled() && needs.pages.result == 'success'", deploy)
        self.assertIn("gh api --paginate --slurp", workflow)
        self.assertIn("python3 -m scripts.pages_channels", workflow)
        self.assertEqual(workflow.count("uses: actions/upload-pages-artifact@"), 1)
        self.assertNotIn("ratgdo_esp32dev", workflow)
        self.assertNotIn("htgdo-v2.2-homekit", workflow)
        self.assertNotIn("docs/manifest.json", workflow)
        self.assertNotIn("platformio_version:", workflow)

    def test_public_installer_is_htgdo_only_and_version_pinned(self):
        index = (ROOT / "docs/index.html").read_text()
        redirect = (ROOT / "docs/flash.html").read_text()
        installer = (ROOT / "docs/installer.js").read_text()

        self.assertIn("HTGDO-v2 HomeKit Installer", index)
        self.assertIn("esp-web-tools@9.4.3", index)
        self.assertIn("Security+ 2.0", index)
        self.assertIn("Security+ 1.0", index)
        self.assertNotIn("Dry Contact", index)
        self.assertNotIn("HomeKit-ratgdo32", index)
        self.assertNotIn("Download OTA", index)
        self.assertIn('slot="activate">Connect</button>', index)
        self.assertIn('slot="unsupported">Use Chrome or Edge on a desktop computer.', index)
        self.assertIn('slot="not-allowed">Open this installer over HTTPS.', index)
        self.assertIn("USB connection to the HTGDO-v2 board.", index)
        self.assertIn('<code id="firmware-version">', index)
        self.assertLess(index.index('id="firmware-version"'), index.index('id="prerelease-option"'))
        self.assertLess(index.index('id="prerelease-option"'), index.index('id="connect-button"'))
        self.assertIn("Include pre-release", index)
        self.assertEqual(index.count("<esp-web-install-button"), 1)
        self.assertIn('firmwareIdentity = "htgdo.homekit.v2.esp32"', installer)
        self.assertIn('content="0; url=./"', redirect)
        self.assertFalse((ROOT / "docs/manifest.json").exists())
        self.assertNotIn("DISCO", index)
        self.assertNotIn("ratCloud", index)

    def test_framework_patch_fails_closed(self):
        patch_script = (ROOT / "patch_files.py").read_text()

        self.assertIn("subprocess.run", patch_script)
        self.assertIn("raise RuntimeError", patch_script)
        self.assertNotIn("os.system", patch_script)

    def test_device_ota_uses_fork_release_assets_and_required_md5(self):
        web = (ROOT / "src/web.cpp").read_text()
        functions = (ROOT / "src/www/functions.js").read_text()
        release_contract = (ROOT / "src/www/release-contract.js").read_text()

        self.assertIn('JSON_ADD_STR("gitUser", gitUser)', web)
        self.assertIn("HTGDORelease.otaDownloadUrls", functions)
        self.assertIn("downloadUrls.ota", functions)
        self.assertIn("downloadUrls.md5", functions)
        self.assertIn("browser_download_url", release_contract)
        self.assertIn("github.io", release_contract)
        self.assertIn("Firmware MD5 checksum URL is missing", functions)
        self.assertNotIn("https://ratgdo.github.io/", functions)
        self.assertNotIn("serverStatus.firmwareVersion < latest.tag_name", functions)

    def test_html_is_not_long_term_cached_across_firmware_updates(self):
        web = (ROOT / "src/web.cpp").read_text()
        cache_condition = web.split("if ((CACHE_CONTROL > 0)", 1)[1].split(
            "if (server.hasHeader", 1
        )[0]

        self.assertIn("type_css", cache_condition)
        self.assertIn("type_js", cache_condition)
        self.assertIn('PSTR("image")', cache_condition)
        self.assertNotIn("type_html", cache_condition)
        self.assertIn('char cacheHdr[24] = "no-cache, no-store"', web)

    def test_esp32_web_ota_pauses_homespan_without_deleting_its_task(self):
        web = (ROOT / "src/web.cpp").read_text()

        self.assertIn("homekitUpdateLock(homeSpan.getMutex(), std::defer_lock)", web)
        self.assertIn("homekitUpdateLock.lock()", web)
        self.assertIn("homekitUpdateLock.unlock()", web)
        self.assertNotIn("vTaskDelete(homeSpan.getAutoPollTask())", web)

    def test_exact_release_version_fits_crash_diagnostics(self):
        log = (ROOT / "src/log.cpp").read_text()

        self.assertIn("char crashVersion[32]", log)
        self.assertIn('addr2line -p -f -C -e %s.elf', log)


if __name__ == "__main__":
    unittest.main()
