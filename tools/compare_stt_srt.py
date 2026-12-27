"""Compare unmodified SRT exports, reporting SD minus reference in milliseconds."""
import argparse
import csv
from pathlib import Path
import sys
import unicodedata

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "qt_video"))
from subtitle_document import read_srt


def load(path):
    return read_srt(path.read_text(encoding="utf-8-sig"))


def clean(text):
    return unicodedata.normalize("NFC", " ".join(text.split()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("sd", type=Path)
    args = parser.parse_args()
    ref, sd = load(args.reference), load(args.sd)
    if len(ref) != len(sd):
        parser.error(f"Different segmentation ({len(ref)} vs {len(sd)}), inspect manually")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["cue", "reference", "SD Studio", "delta_start_ms", "delta_end_ms", "same_text"])
    for i, (a, b) in enumerate(zip(ref, sd), 1):
        writer.writerow([i, a.text, b.text, b.start-a.start, b.end-a.end, clean(a.text)==clean(b.text)])


if __name__ == "__main__":
    main()
