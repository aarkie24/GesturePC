"""Owner-run local camera inspection without desktop automation."""

from pathlib import Path
from statistics import median
from time import monotonic, process_time

from gesturepc.camera.backends import create_pipeline


def inspect_camera(model: Path, camera_index: int) -> None:
    print("Try left, right, both, angled and crossed hands, then occlude and restore them. Ctrl+C stops.", flush=True)
    previous: str | None = None
    latency_ms: list[float] = []
    started_at, started_cpu = monotonic(), process_time()
    with create_pipeline(model, camera_index) as pipeline:
        try:
            while monotonic() - started_at < 30.0:
                preview = pipeline.next_preview(timeout=0.25)
                if preview is None:
                    continue
                if preview.captured.bgr is None:
                    label = "Camera unavailable; retrying"
                else:
                    label = ", ".join(sorted(hand.side for hand in preview.hands)) or "No hands"
                    latency_ms.append(preview.latency_ns / 1_000_000)
                if label != previous:
                    print(f"{monotonic() - started_at:.1f}s: {label}", flush=True)
                    previous = label
        except KeyboardInterrupt:
            pass
    if not latency_ms:
        raise RuntimeError("No camera frames were captured. Verify camera access and index.")
    elapsed, cpu = monotonic() - started_at, process_time() - started_cpu
    print(f"{len(latency_ms)} frames; median tracking latency {median(latency_ms):.1f} ms; CPU time {cpu:.1f}s/{elapsed:.1f}s")
