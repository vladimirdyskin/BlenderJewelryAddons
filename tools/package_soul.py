"""Pack a portable review copy, including a self-contained extension and the sample scenes."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from hashlib import sha256

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "soul"


def build():
    addon = SOURCE / "jewelry_suite-0.8.0.zip"
    target = SOURCE / "Soul-0.8.0-test.zip"
    with ZipFile(addon) as archive:
        assert archive.testzip() is None
        for name in archive.namelist():
            assert archive.read(name) == (ROOT / "jewelry_suite" / name).read_bytes(), name
    files = [
        addon, SOURCE / "Soul.blend", SOURCE / "Review.md",
        SOURCE / "Open-Soul.command", SOURCE / "Open-Soul.cmd",
        SOURCE / "curve/report.md", SOURCE / "curve/pairs.csv",
        SOURCE / "examples/openwork.blend", SOURCE / "examples/prongs.blend",
        *sorted(SOURCE.glob("*.png"))
    ]
    with ZipFile(target, "w", compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            archive.write(path, path.relative_to(SOURCE).as_posix())
        archive.write(ROOT / "tools/jewel/review_start.py", "review_start.py")
        archive.write(ROOT / "LICENSE.md", "LICENSE.md")
        archive.write(SOURCE / "Review.md", "START-HERE.txt")
    print(target.name, target.stat().st_size, sha256(target.read_bytes()).hexdigest())


if __name__ == "__main__":
    build()
