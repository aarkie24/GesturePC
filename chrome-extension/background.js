"use strict";
const hostName = "com.gesturepc.context";
let port;
let nextConnection = 0;
let reading = false;
let refreshPending = false;
function connect() {
    if (port || Date.now() < nextConnection)
        return port;
    try {
        const connection = chrome.runtime.connectNative(hostName);
        port = connection;
        connection.onDisconnect.addListener(() => {
            void chrome.runtime.lastError;
            if (port === connection)
                port = undefined;
            nextConnection = Date.now() + 3000;
        });
    }
    catch {
        nextConnection = Date.now() + 3000;
    }
    return port;
}
function hostnameFor(tab) {
    if (!tab?.url || tab.pendingUrl)
        return null;
    try {
        const url = new URL(tab.url);
        return url.protocol === "https:" || url.protocol === "http:" ? url.hostname : null;
    }
    catch {
        return null;
    }
}
async function refresh() {
    if (reading) {
        refreshPending = true;
        return;
    }
    reading = true;
    try {
        const connection = connect();
        if (!connection)
            return;
        const browserWindow = await chrome.windows.getLastFocused({ windowTypes: ["normal"] });
        if (!browserWindow.focused || browserWindow.id === undefined)
            return;
        const [tab] = await chrome.tabs.query({ active: true, windowId: browserWindow.id });
        if (!refreshPending && port === connection)
            connection.postMessage({ hostname: hostnameFor(tab) });
    }
    catch {
        // A closing window or disconnected host will be retried at the next event.
    }
    finally {
        reading = false;
        if (refreshPending) {
            refreshPending = false;
            void refresh();
        }
    }
}
chrome.windows.onFocusChanged.addListener(() => { void refresh(); });
chrome.tabs.onActivated.addListener(() => { void refresh(); });
chrome.tabs.onUpdated.addListener(() => { void refresh(); });
chrome.tabs.onRemoved.addListener(() => { void refresh(); });
setInterval(() => { void refresh(); }, 500);
void refresh();
