"""Copy only public web assets into a new, dedicated document root."""
import argparse
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = (
    "index.html", "prototype/pilot-ui.js", "catalog/devices.json",
    "catalog/plugins.json", "catalog/builds.json", "catalog/build-policy.json",
    "catalog/tyfza1-baseline-packages.json",
)

def stage(destination, source=ROOT):
    source = Path(source).resolve()
    destination = Path(destination)
    if not destination.is_absolute() or destination.exists() or destination.is_symlink():
        raise ValueError("Destination must be a fresh absolute directory")
    # Never copy from symlinks or directories. Check every path component.
    for name in PUBLIC:
        current = source
        for part in Path(name).parts:
            current = current / part
            if current.is_symlink():
                raise ValueError("Symlink in public asset path")
        if not current.is_file():
            raise ValueError("Missing public asset")
    destination.mkdir(mode=0o755)
    destination.chmod(0o755)
    for name in PUBLIC:
        target = destination / name
        target.parent.mkdir(mode=0o755, exist_ok=True)
        target.parent.chmod(0o755)
        shutil.copyfile(source / name, target)
        target.chmod(0o644)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    stage(args.destination)
