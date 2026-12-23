"""Check versions, changelog notes and archive contents before a release."""

import argparse
import re
import tarfile
import zipfile
from pathlib import Path, PurePosixPath

PRIVATE = {".blend", ".fbx", ".glb", ".rbxl", ".rbxlx", ".rbxm", ".rbxmx"}
SOURCES = ("studkit", "tests", "examples", "benchmarks")
DOCUMENTS = ("CHANGELOG.md", "LICENSE", "README.md", "pyproject.toml")


def table_version(text, table):
    """Read a version from one TOML table. Python 3.10 has no tomllib."""
    body = re.search(rf"^\[{re.escape(table)}\]\s*$(.*?)(?=^\[|\Z)", text, re.M | re.S)
    found = body and re.search(r'^version\s*=\s*"([^"]+)"', body[1], re.M)
    if not found:
        raise ValueError(f"No version in [{table}]")
    return found[1]


def check_tag(tag, version):
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError(f"Expected a final X.Y.Z package version, got {version}")
    if tag != "v" + version:
        raise ValueError(f"Tag {tag} does not match package version {version}")


def changelog_section(text, version):
    """Return the heading suffix and the body of one version section."""
    parts = re.split(r"^## +(.+?) *$", text, flags=re.M)
    found = [
        (heading.removeprefix(version).strip(" —–-"), body.strip())
        for heading, body in zip(parts[1::2], parts[2::2])
        if heading.split()[0] == version
    ]
    if len(found) != 1:
        raise ValueError(f"Expected one CHANGELOG section for {version}")
    if not found[0][1]:
        raise ValueError(f"CHANGELOG section {version} is empty")
    return found[0]


def release_notes(text, version, *, tagged):
    status, body = changelog_section(text, version)
    if tagged and "unreleased" in status.lower():
        raise ValueError(
            f"CHANGELOG section {version} is still marked Unreleased. "
            "Replace the marker with the release date before tagging"
        )
    return body


def source_files(root, folder):
    return {
        path.relative_to(root).as_posix()
        for path in (root / folder).rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    }


def check_names(names, required, label):
    missing = sorted(set(required) - set(names))
    if missing:
        raise ValueError(f"{label} is missing {', '.join(missing)}")
    for name in names:
        path = PurePosixPath(name.lower())
        if "private" in path.parts or path.suffix in PRIVATE:
            raise ValueError(f"{label} contains private or generated file {name}")


def check_wheel(path, root, version):
    with zipfile.ZipFile(path) as archive:
        names = {name for name in archive.namelist() if not name.endswith("/")}
    info = f"studkit-{version}.dist-info/"
    package = source_files(root, "studkit")
    metadata = ("METADATA", "entry_points.txt", "licenses/LICENSE")
    check_names(names, package | {info + name for name in metadata}, path.name)
    extra = sorted(n for n in names - package if not n.startswith(info))
    if extra:
        raise ValueError(f"{path.name} has unexpected files {', '.join(extra)}")


def check_sdist(path, root, version):
    prefix = f"studkit-{version}/"
    with tarfile.open(path) as archive:
        names = {entry.name for entry in archive if entry.isfile()}
    outside = sorted(name for name in names if not name.startswith(prefix))
    if outside:
        raise ValueError(f"{path.name} has files outside {prefix}")
    required = set(DOCUMENTS).union(*(source_files(root, name) for name in SOURCES))
    check_names({name.removeprefix(prefix) for name in names}, required, path.name)


def check_archives(folder, root, version):
    wheel = f"studkit-{version}-py3-none-any.whl"
    sdist = f"studkit-{version}.tar.gz"
    found = sorted(path.name for path in folder.iterdir())
    if found != sorted((wheel, sdist)):
        raise ValueError(f"Expected {wheel} and {sdist}, found {', '.join(found)}")
    check_wheel(folder / wheel, root, version)
    check_sdist(folder / sdist, root, version)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--tag", help="release tag, omit for a dry run")
    parser.add_argument("--notes", type=Path, help="write the changelog section here")
    parser.add_argument("--dist", type=Path, help="check the built archives here")
    a = parser.parse_args(argv)

    def read(name):
        return (a.root / name).read_text(encoding="utf-8")

    try:
        version = table_version(read("pyproject.toml"), "project")
        if a.tag:
            check_tag(a.tag, version)
        notes = release_notes(read("CHANGELOG.md"), version, tagged=bool(a.tag))
        if a.dist:
            check_archives(a.dist, a.root, version)
        worker = table_version(read("rust/Cargo.toml"), "package")
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Release check failed: {exc}") from exc
    if a.notes:
        a.notes.write_text(notes + "\n", encoding="utf-8")
    print(f"studkit {version} is consistent")
    if worker != version:
        print(f"Rust worker is {worker}. It is not part of the archives")


if __name__ == "__main__":
    main()
