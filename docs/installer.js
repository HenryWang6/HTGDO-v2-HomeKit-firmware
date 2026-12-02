(function (root, factory) {
    const installer = factory();
    if (typeof module === "object" && module.exports) {
        module.exports = installer;
    }
    root.HTGDOInstaller = installer;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
    "use strict";

    const manifestName = "HTGDO-v2 HomeKit";
    const firmwareIdentity = "htgdo.homekit.v2.esp32";
    const releasePattern = /^htgdo-v2-homekit-([1-9][0-9]*)$/;

    function releaseNumber(version) {
        const match = typeof version === "string" && releasePattern.exec(version);
        return match && match[0] === version ? BigInt(match[1]) : null;
    }

    function validateManifest(manifest) {
        if (!manifest || manifest.name !== manifestName) {
            throw new Error("Unexpected firmware name");
        }
        if (releaseNumber(manifest.version) === null) {
            throw new Error("Invalid release version");
        }
        if (!Array.isArray(manifest.builds) || manifest.builds.length !== 1) {
            throw new Error("Expected one ESP32 build");
        }
        const build = manifest.builds[0];
        const expectedPath = `${manifest.version}.factory.bin`;
        if (build?.chipFamily !== "ESP32"
            || !Array.isArray(build.parts)
            || build.parts.length !== 1
            || build.parts[0]?.offset !== 0
            || build.parts[0].path !== expectedPath) {
            throw new Error("Invalid ESP32 factory image mapping");
        }
        return manifest;
    }

    function checkSameFirmware(manifest, improvInfo) {
        return manifest?.name === manifestName
            && improvInfo?.firmware === firmwareIdentity;
    }

    const officialPath = "manifest.json";
    const prereleasePath = "prerelease-manifest.json";

    async function fetchManifest(fetchImpl, path) {
        const response = await fetchImpl(path, { cache: "no-store" });
        if (!response.ok) {
            throw new Error(`Manifest returned HTTP ${response.status}`);
        }
        return validateManifest(await response.json());
    }

    async function initialize({
        fetchImpl, button, statusElement, versionElement, channelOption, channelCheckbox,
    }) {
        button.hidden = true;
        button.removeAttribute("manifest");
        channelOption.hidden = true;
        channelCheckbox.checked = false;
        statusElement.dataset.state = "loading";
        statusElement.textContent = "Loading release information…";
        versionElement.textContent = "Loading…";

        const officialRequest = fetchManifest(fetchImpl, officialPath);
        const prereleaseRequest = fetchManifest(fetchImpl, prereleasePath).catch(() => null);
        try {
            const [official, prerelease] = await Promise.all([officialRequest, prereleaseRequest]);
            const render = (manifest, isPrerelease) => {
                button.setAttribute("manifest", isPrerelease ? prereleasePath : officialPath);
                versionElement.textContent = isPrerelease
                    ? `${manifest.version} (pre-release)`
                    : manifest.version;
                statusElement.textContent = isPrerelease
                    ? "Pre-release selected. Connect the board by USB to install or update."
                    : "Connect the board by USB to install or update.";
            };

            if (prerelease && releaseNumber(prerelease.version) > releaseNumber(official.version)) {
                channelCheckbox.addEventListener("change", () => {
                    const isPrerelease = channelCheckbox.checked;
                    render(isPrerelease ? prerelease : official, isPrerelease);
                });
                channelOption.hidden = false;
            }
            button.overrides = { checkSameFirmware };
            render(official, false);
            button.hidden = false;
            statusElement.dataset.state = "ready";
            return official;
        } catch (error) {
            button.hidden = true;
            button.removeAttribute("manifest");
            channelOption.hidden = true;
            versionElement.textContent = "Unavailable";
            statusElement.dataset.state = "error";
            statusElement.textContent = "Installer is unavailable. Please try again later.";
            throw error;
        }
    }

    return {
        checkSameFirmware,
        firmwareIdentity,
        initialize,
        manifestName,
        releasePattern,
        validateManifest,
    };
});
