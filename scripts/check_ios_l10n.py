"""Every L("key") used in the iOS app must exist in both the Vietnamese and English tables.

Swift can't check dictionary keys at compile time (TypeScript does it for the web), so CI runs this.
Usage: python scripts/check_ios_l10n.py
"""
import re
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent / "ios" / "YVM"
l10n = (root / "Core" / "L10n.swift").read_text(encoding="utf-8")


def table(name: str) -> set[str]:
    body = re.search(rf"static let {name}: \[String: String\] = \[(.*?)\n    \]", l10n, re.S)
    if not body:
        sys.exit(f"table {name} not found")
    return set(re.findall(r'^\s*"([\w.]+)":', body.group(1), re.M))


vi, en = table("vi"), table("en")
used: set[str] = set()
for path in root.rglob("*.swift"):
    used |= set(re.findall(r'\bL\("([a-z]\w*\.[\w.]+)"', path.read_text(encoding="utf-8")))

problems = [f"missing in en: {k}" for k in sorted(vi - en)]
problems += [f"missing in vi: {k}" for k in sorted(en - vi)]
problems += [f"used but not defined: {k}" for k in sorted(used - vi)]
# err.<code> keys are looked up dynamically from server error codes.
unused = sorted(k for k in vi - used if not k.startswith("err."))
for line in problems:
    print(line)
if unused:
    print("note, unused keys:", ", ".join(unused))
print(f"{len(vi)} keys, {len(used)} used")
sys.exit(1 if problems else 0)
