"""Compare local modules in a trusted SD Studio PyInstaller build to their current source."""
import marshal
from pathlib import Path
import sys

from PyInstaller.archive.readers import CArchiveReader


def verify(exe):
    root = Path(__file__).resolve().parents[1]
    bundle = CArchiveReader(str(exe))
    embedded = bundle.open_embedded_archive("PYZ.pyz")
    checked = set()
    mismatches = []
    for folder in ("editor", "qt_video"):
        for path in sorted((root / folder).glob("*.py")):
            name = path.stem
            if name.startswith("test"):
                continue
            if name == "desktop_main":
                compiled = marshal.loads(bundle.extract(name))
            elif name in embedded.toc:
                compiled = embedded.extract(name)
            else:
                # Workers run from their own Python environments.
                continue
            expected = compile(path.read_bytes(), compiled.co_filename, "exec", dont_inherit=True)
            if expected != compiled:
                mismatches.append(str(path.relative_to(root)))
            checked.add(name)
    required = {"desktop_main", "fast_edit", "studio_editor", "timeline_render",
                "edit_exchange", "edit_import", "model_store", "studio_transport",
                "mcp_gateway", "system_limits", "video_worker", "video_sources"}
    mismatches.extend(sorted(required - checked))
    if mismatches:
        raise SystemExit("Missing or stale Qt modules: " + ", ".join(mismatches))
    print(f"Verified {len(checked)} local Qt modules in {exe}")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
