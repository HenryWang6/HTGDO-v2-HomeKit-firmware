const assert = require("node:assert/strict");
const test = require("node:test");

const installer = require("../docs/installer.js");

const tag = "htgdo-v2-homekit-1";

function manifest(version = tag) {
    return {
        name: "HTGDO-v2 HomeKit",
        version,
        builds: [
            {
                chipFamily: "ESP32",
                parts: [{ path: `${version}.factory.bin`, offset: 0 }],
            },
        ],
    };
}

function element() {
    const attributes = new Map();
    const listeners = new Map();
    return {
        attributes,
        checked: false,
        addEventListener(name, listener) { listeners.set(name, listener); },
        change() { listeners.get("change")?.(); },
        dataset: {},
        hidden: false,
        textContent: "",
        removeAttribute(name) { attributes.delete(name); },
        setAttribute(name, value) { attributes.set(name, value); },
    };
}

test("manifest validation requires one offset-zero ESP32 factory image", () => {
    assert.equal(installer.validateManifest(manifest()).version, tag);

    const wrongOffset = manifest();
    wrongOffset.builds[0].parts[0].offset = 0x1000;
    assert.throws(() => installer.validateManifest(wrongOffset));

    const oldTag = manifest();
    oldTag.version = "htgdo-v2.2-homekit-1";
    assert.throws(() => installer.validateManifest(oldTag));
});

test("only the stable HTGDO-v2 identity is treated as the same firmware", () => {
    assert.equal(
        installer.checkSameFirmware(manifest(), {
            firmware: "htgdo.homekit.v2.esp32",
        }),
        true,
    );
    assert.equal(
        installer.checkSameFirmware(manifest(), { firmware: "HomeKit-ratgdo32" }),
        false,
    );
    assert.equal(
        installer.checkSameFirmware(manifest(), { firmware: "htgdo.esphome" }),
        false,
    );
});

test("successful initialization exposes one validated installer button", async () => {
    const button = element();
    const statusElement = element();
    const versionElement = element();
    const channelOption = element();
    const channelCheckbox = element();
    const fetchImpl = async () => ({ ok: true, status: 200, json: async () => manifest() });

    await installer.initialize({ fetchImpl, button, statusElement, versionElement, channelOption, channelCheckbox });

    assert.equal(button.hidden, false);
    assert.equal(button.attributes.get("manifest"), "manifest.json");
    assert.equal(versionElement.textContent, tag);
    assert.equal(statusElement.dataset.state, "ready");
    assert.equal(
        button.overrides.checkSameFirmware(manifest(), {
            firmware: "htgdo.homekit.v2.esp32",
        }),
        true,
    );
});

test("manifest load failure keeps flashing unavailable", async () => {
    const button = element();
    const statusElement = element();
    const versionElement = element();
    const channelOption = element();
    const channelCheckbox = element();
    const fetchImpl = async () => ({ ok: false, status: 503 });

    await assert.rejects(
        installer.initialize({ fetchImpl, button, statusElement, versionElement, channelOption, channelCheckbox }),
    );
    assert.equal(button.hidden, true);
    assert.equal(button.attributes.has("manifest"), false);
    assert.equal(versionElement.textContent, "Unavailable");
    assert.equal(statusElement.dataset.state, "error");
});

function setupChannels(official, prerelease) {
    const button = element();
    const statusElement = element();
    const versionElement = element();
    const channelOption = element();
    const channelCheckbox = element();
    channelCheckbox.checked = true;
    const fetchImpl = async (path, options) => {
        assert.deepEqual(options, { cache: "no-store" });
        assert.ok(["manifest.json", "prerelease-manifest.json"].includes(path));
        const data = await (path === "manifest.json" ? official : prerelease);
        return data ? { ok: true, json: async () => data } : { ok: false, status: 404 };
    };
    const state = { fetchImpl, button, statusElement, versionElement, channelOption, channelCheckbox };
    return { ...state, ready: installer.initialize(state) };
}

test("a newer prerelease is opt-in and can be toggled back to official", async () => {
    const previewTag = "htgdo-v2-homekit-10";
    const officialTag = "htgdo-v2-homekit-9";
    const { ready, button, channelOption, channelCheckbox, versionElement, statusElement } =
        setupChannels(manifest(officialTag), manifest(previewTag));

    await ready;
    assert.equal(channelOption.hidden, false);
    assert.equal(channelCheckbox.checked, false);
    assert.equal(button.attributes.get("manifest"), "manifest.json");
    assert.equal(versionElement.textContent, officialTag);

    channelCheckbox.checked = true;
    channelCheckbox.change();
    assert.equal(button.attributes.get("manifest"), "prerelease-manifest.json");
    assert.equal(versionElement.textContent, previewTag + " (pre-release)");
    assert.match(statusElement.textContent, /Pre-release selected/);

    channelCheckbox.checked = false;
    channelCheckbox.change();
    assert.equal(button.attributes.get("manifest"), "manifest.json");
    assert.equal(versionElement.textContent, officialTag);
    assert.doesNotMatch(statusElement.textContent, /Pre-release/);
});

test("missing, older, equal and malformed prereleases leave the official installer available", async () => {
    const official = manifest("htgdo-v2-homekit-5");
    for (const prerelease of [
        null,
        manifest("htgdo-v2-homekit-4"),
        manifest(official.version),
        { ...manifest("htgdo-v2-homekit-6"), builds: [{}] },
        { ...manifest("htgdo-v2-homekit-6"), version: undefined },
        manifest("htgdo-v2-homekit-06"),
    ]) {
        const { ready, button, channelOption, versionElement } = setupChannels(official, prerelease);
        await ready;
        assert.equal(channelOption.hidden, true);
        assert.equal(button.hidden, false);
        assert.equal(button.attributes.get("manifest"), "manifest.json");
        assert.equal(versionElement.textContent, official.version);
    }
});

test("a valid prerelease cannot replace a missing official manifest", async () => {
    const { ready, button, channelOption } = setupChannels(null, manifest("htgdo-v2-homekit-6"));
    await assert.rejects(ready);
    assert.equal(button.hidden, true);
    assert.equal(channelOption.hidden, true);
});

test("the installer waits for a slow prerelease before showing the controls", async () => {
    let resolvePrerelease;
    const pendingPrerelease = new Promise((resolve) => { resolvePrerelease = resolve; });
    const official = manifest("htgdo-v2-homekit-5");
    const { ready, button, channelOption, channelCheckbox, versionElement, statusElement } =
        setupChannels(official, pendingPrerelease);

    await new Promise(setImmediate);
    assert.equal(button.hidden, true);
    assert.equal(button.attributes.has("manifest"), false);
    assert.equal(channelOption.hidden, true);
    assert.equal(versionElement.textContent, "Loading…");
    assert.equal(statusElement.dataset.state, "loading");

    resolvePrerelease(manifest("htgdo-v2-homekit-6"));
    await ready;
    assert.equal(channelOption.hidden, false);
    assert.equal(channelCheckbox.checked, false);
    assert.equal(button.hidden, false);
    assert.equal(button.attributes.get("manifest"), "manifest.json");
    assert.equal(versionElement.textContent, official.version);
    assert.equal(statusElement.dataset.state, "ready");
});
