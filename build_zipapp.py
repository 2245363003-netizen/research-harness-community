"""Build an offline, deterministic Python zipapp from release source files."""
import argparse
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
FILES = ("harness.py", "integrations.py", "vault.py", "dashboard.py", "LICENSE", "NOTICE.md")


def build(output):
    entries = {name: (ROOT / name).read_bytes().replace(b"\r\n", b"\n") for name in FILES}
    entries["__main__.py"] = b"from harness import main\nraise SystemExit(main())\n"
    with ZipFile(output, mode="x") as archive:
        for name, data in sorted(entries.items()):
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3  # ZIP Unix host, on all build platforms.
            info.create_version = info.extract_version = 20
            info.compress_type = ZIP_STORED
            info.external_attr = 0o100644 << 16  # Regular file, mode 0644.
            archive.writestr(info, data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    build(parser.parse_args().output)
