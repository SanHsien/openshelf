"""Generate an animated README demo GIF for OpenShelf using deterministic demo data.

Captures directly from the Qt widget via `widget.grab()` (off-desktop, no real user data).
"""

from __future__ import annotations

import io
import sys
import tempfile
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from openshelf.config import Config  # noqa: E402
from openshelf.manifest import BookEntry, Manifest, now_iso  # noqa: E402
from openshelf.ui import main_window  # noqa: E402
from openshelf.ui.i18n import set_language  # noqa: E402


def _config(base_dir: Path) -> Config:
    output_dir = base_dir / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    return Config(
        base_dir=base_dir,
        output_dir=output_dir,
        profile_dir=base_dir / ".profile",
        storage_state=base_dir / "storage_state.json",
        prefer_format="epub",
        include_acsm=True,
        throttle_seconds=0,
        download_timeout=1,
        download_retries=1,
        acsm_valid_days=7,
        calibredb_path=None,
        calibre_library=None,
        ade_path=None,
    )


def _grab_pil(widget, target_width: int = 960) -> Image.Image:
    QApplication.processEvents()
    pix = widget.grab()
    buf = QBuffer()
    buf.open(QIODevice.ReadWrite)
    pix.save(buf, "PNG")
    img = Image.open(io.BytesIO(bytes(buf.data()))).convert("RGB")
    if img.width > target_width:
        h = int(img.height * (target_width / img.width))
        img = img.resize((target_width, h), Image.Resampling.LANCZOS)
    return img


def generate(output_path: Path) -> Path:
    base_dir = Path(tempfile.mkdtemp(prefix="openshelf-demo-gif-"))
    cfg = _config(base_dir)

    set_language("en")
    main_window.MainWindow.on_check_update = lambda self, manual=False: None
    main_window.MainWindow._maybe_onboard = lambda self: None

    app = QApplication.instance() or QApplication([])
    win = main_window.MainWindow(cfg)
    win.resize(1120, 740)
    win.show()
    app.processEvents()

    frames: list[Image.Image] = []
    durations: list[int] = []

    def snap(ms: int) -> None:
        frames.append(_grab_pil(win))
        durations.append(ms)

    # Step 1: Initial empty state
    win.append_log("Ready. Signed in to Google Play Books (demo session).")
    snap(2200)

    # Step 2: Library scan populated
    manifest = Manifest(cfg.output_dir / "manifest.json")
    books = [
        BookEntry("demo-pride", title="Pride and Prejudice", author="Jane Austen", publisher="Public Domain Library", category="pending"),
        BookEntry("demo-time", title="The Time Machine", author="H. G. Wells", publisher="Public Domain Library", category="pending"),
        BookEntry("demo-noexp", title="No Export Example", author="OpenShelf Demo", publisher="Demo Publisher", category="no_export", note="Google did not provide an export option."),
        BookEntry("demo-retry", title="Retry Needed Example", author="OpenShelf Demo", publisher="Demo Publisher", category="pending"),
    ]
    for b in books:
        manifest.upsert(b)
    manifest.save()
    win.reload_manifest()
    win.append_log("Scan complete: 4 books indexed into resumable manifest.json.")
    snap(2500)

    # Step 3: Downloading 1/2 (DRM-free EPUB)
    (cfg.output_dir / "pride_and_prejudice.epub").write_bytes(b"PK\x03\x04 demo epub")
    books[0].category = "drm_free"
    books[0].file_path = "pride_and_prejudice.epub"
    books[0].downloaded_at = now_iso()
    manifest.upsert(books[0])
    manifest.save()
    win.reload_manifest()
    win.append_log("[1/2] Saved DRM-free EPUB -> pride_and_prejudice.epub")
    snap(2200)

    # Step 4: Downloading 2/2 (Official .acsm + retry item)
    (cfg.output_dir / "time_machine.acsm").write_bytes(b"<fulfillmentToken/>")
    books[1].category = "acsm"
    books[1].file_path = "time_machine.acsm"
    books[1].downloaded_at = now_iso()
    books[3].category = "failed"
    books[3].note = "HTTPStatusError: 503"
    manifest.upsert(books[1])
    manifest.upsert(books[3])
    manifest.save()
    win.reload_manifest()
    win.append_log("[2/2] Saved official .acsm -> time_machine.acsm (for Adobe Digital Editions)")
    win.append_log("Done. Saved 2 files. Support: https://ko-fi.com/SanHsien")
    snap(3000)

    # Step 5: Filter/search demo
    win.search.setText("Pride")
    app.processEvents()
    snap(2400)
    win.search.setText("")
    app.processEvents()
    snap(2000)

    win.close()
    app.processEvents()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    pal_frames = [f.quantize(colors=128, method=Image.Quantize.MEDIANCUT) for f in frames]
    pal_frames[0].save(
        output_path,
        save_all=True,
        append_images=pal_frames[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )
    print(f"Wrote {output_path} ({output_path.stat().st_size // 1024} KB, {len(frames)} frames, {sum(durations)/1000:.1f}s)")
    return output_path


if __name__ == "__main__":
    generate(ROOT / "docs" / "screenshots" / "demo.gif")
