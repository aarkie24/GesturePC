const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

test("the extension publishes only the hostname and clears unavailable tab context", async () => {
    const published = [];
    const events = [];
    let focused = true;
    let tab = { url: "https://EXAMPLE.com/private?credential=hidden#fragment" };
    const event = { addListener: callback => events.push(callback) };
    const chrome = {
        runtime: { connectNative: name => {
            assert.equal(name, "com.gesturepc.context");
            return { postMessage: message => published.push(JSON.parse(JSON.stringify(message))), onDisconnect: event };
        } },
        windows: { getLastFocused: async () => ({ id: 1, focused }), onFocusChanged: event },
        tabs: { query: async () => [tab], onActivated: event, onUpdated: event, onRemoved: event },
    };
    const script = fs.readFileSync(path.join(__dirname, "background.js"), "utf8");
    vm.runInNewContext(script, { chrome, URL, setInterval() {} });
    const settle = () => new Promise(resolve => setImmediate(resolve));
    await settle();
    assert.deepEqual(published, [{ hostname: "example.com" }]);
    const [onFocus] = events;

    tab = { url: "https://example.com/first", pendingUrl: "https://other.example/next" };
    onFocus();
    await settle();
    assert.deepEqual(published.at(-1), { hostname: null });

    tab = { url: "chrome://settings/" };
    onFocus();
    await settle();
    assert.deepEqual(published.at(-1), { hostname: null });

    focused = false;
    tab = { url: "https://other.example/next" };
    onFocus();
    await settle();
    assert.equal(published.length, 3);
});
