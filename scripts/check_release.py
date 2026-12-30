"""Check that a git tag, the manifest and the top changelog entry name the same version.

Usage: python3 scripts/check_release.py v3.0.0
"""

import json
import re
import sys
from pathlib import Path


def main(tag: str, root: Path) -> int:
    """Return 0 when all three agree."""
    manifest = json.loads((root / "custom_components" / "pace_rider" / "manifest.json").read_text(encoding="utf-8"))
    top = re.search(r"^## \[(.+?)\]", (root / "CHANGELOG.md").read_text(encoding="utf-8"), re.MULTILINE)
    versions = {
        "tag": tag.removeprefix("v"),
        "manifest": manifest["version"],
        "changelog": top.group(1) if top else None,
    }
    if len(set(versions.values())) == 1:
        print(f"Ready to release {versions['tag']}")
        return 0
    print(f"The versions differ: {versions}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1], Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parent.parent))
