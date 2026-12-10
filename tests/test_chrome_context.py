from io import BytesIO
import json
import sqlite3
import struct

from gesturepc.adapters.windows.chrome_context import ChromeSiteSnapshot, STALE_NS
from gesturepc.adapters.windows.native_host import native_manifest, serve
from gesturepc.storage.integrations import IntegrationStore


def message(value):
    data = json.dumps(value).encode()
    return struct.pack("=I", len(data)) + data


def test_native_protocol_and_window_specific_expiry(tmp_path):
    now, window = 100, 12
    snapshot = ChromeSiteSnapshot(tmp_path / "active-site.json", lambda: window, lambda: now)
    payload = BytesIO(message({"hostname": "EXAMPLE.COM"}) + message({"hostname": "example.com/private"}) + message({"hostname": "example.com", "path": "/private"}))
    output = BytesIO()
    assert serve(payload, output, snapshot.publish) == 0
    assert output.getvalue().count(b'{"ok":true}') == 1
    assert output.getvalue().count(b'{"ok":false}') == 2
    assert snapshot() == "example.com"
    window = 13
    assert snapshot() is None
    window = 12
    now += STALE_NS + 1
    assert snapshot() is None
    assert serve(BytesIO(struct.pack("=I", 2**25)), BytesIO(), snapshot.publish) == 1
    assert native_manifest(tmp_path / "gesturepc.exe", "a" * 32)["allowed_origins"] == ["chrome-extension://" + "a" * 32 + "/"]


def test_site_precedence_keeps_previous_base_and_app_bindings(tmp_path):
    path = tmp_path / "legacy.sqlite"
    with sqlite3.connect(path) as db:
        db.executescript("""
          CREATE TABLE gestures (id INTEGER PRIMARY KEY, mode TEXT);
          CREATE TABLE workflows (id INTEGER PRIMARY KEY);
          INSERT INTO gestures VALUES (1, 'Left hand');
          INSERT INTO workflows VALUES (1), (2), (3), (4);
          CREATE TABLE integrations (
             id INTEGER PRIMARY KEY, gesture_a INTEGER REFERENCES gestures(id),
             gesture_b INTEGER REFERENCES gestures(id), workflow_id INTEGER REFERENCES workflows(id), app TEXT NOT NULL
          );
          CREATE UNIQUE INDEX unique_integration ON integrations (gesture_a, COALESCE(gesture_b, 0), app);
          INSERT INTO integrations VALUES (1, 1, NULL, 1, ''), (2, 1, NULL, 2, 'c:\\apps\\chrome.exe');
        """)
    store = IntegrationStore(path)
    first = store.create((1,), 3, hostname="Example.com.")
    second = store.create((1,), 4, hostname="other.example")
    assert store.resolve((1,), "C:/apps/Chrome.exe", "example.com") == first
    assert store.resolve((1,), "C:/apps/Chrome.exe", "other.example") == second
    assert store.resolve((1,), "C:/apps/Chrome.exe", "www.example.com").workflow_id == 2
    assert store.resolve((1,), "C:/apps/Chrome.exe").workflow_id == 2
    assert store.resolve((1,), "C:/apps/Other.exe", "example.com").workflow_id == 1
