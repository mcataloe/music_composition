#!/usr/bin/env python3
"""Read-only structural Doctor. No network, mutation or musical-quality claims."""
import argparse
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote

STAGES = (
    "Concept backlog", "Discovery", "Brief approved", "Lyrics / composition drafted",
    "Execution package ready", "Rendered / recorded", "Listening and revision",
    "Approved for release", "Published",
)
PIN_LINE = re.compile(r"^- \*\*Pinned commit:\*\* `([0-9a-f]{40})`$", re.M)
FRAMEWORK_LINK = re.compile(
    r"https://github\.com/mcataloe/music_composition/blob/([^/\s)]+)/([^\s)#]+)"
)
LINK = re.compile(r"(?<!!)\[[^\]\n]*\]\(([^)\n]+)\)")
MANIFEST = re.compile(r"^<!-- doctor-package: (\{.*\}) -->$", re.M)
ARCHIVE = "archive/legacy-music-song-framework-20261010.md"


def markdown(root):
    return sorted(p for p in root.rglob("*.md")
                  if ".git" not in p.relative_to(root).parts
                  and p.relative_to(root).as_posix() != ARCHIVE)


def lines_outside_fences(text):
    fence = None
    for line in text.splitlines():
        m = re.match(r"^\s{0,3}(`{3,}|~{3,})", line)
        if m:
            marker = m[1]
            if fence is None:
                fence = marker
            elif marker[0] == fence[0] and len(marker) >= len(fence):
                fence = None
            yield ""
        else:
            yield line if fence is None else ""


def sections(text):
    """Approximate common GitHub heading slugs with duplicate numbering."""
    clean = list(lines_outside_fences(text))
    raw = text.splitlines()
    hits = []
    used = set()
    for i, line in enumerate(clean):
        m = re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", line)
        if not m:
            continue
        base = re.sub(r"[^\w\- ]", "", m[2].lower()).replace(" ", "-")
        slug = base
        n = 1
        while slug in used:
            slug = f"{base}-{n}"
            n += 1
        used.add(slug)
        hits.append((i, len(m[1]), slug))
    result = {}
    for n, (i, level, slug) in enumerate(hits):
        end = next((j for j, depth, _ in hits[n+1:] if depth <= level), len(raw))
        result[slug] = "\n".join(raw[i+1:end]).strip()
    return result


def check_links(root, errors):
    count = 0
    for p in markdown(root):
        text = "\n".join(lines_outside_fences(p.read_text(encoding="utf-8")))
        for target in LINK.findall(text):
            target = target.strip().strip("<>")
            if re.match(r"^[a-zA-Z][\w+.-]*:", target):
                continue
            path, sep, anchor = target.partition("#")
            candidate = (p.parent / unquote(path)).resolve() if path else p.resolve()
            count += 1
            if not candidate.is_relative_to(root.resolve()) or not candidate.exists():
                errors.append(f"{p.relative_to(root)}: missing or out-of-repo target {target}")
            elif sep and anchor and candidate.is_file() and candidate.suffix == ".md":
                if unquote(anchor) not in sections(candidate.read_text(encoding="utf-8")):
                    errors.append(f"{p.relative_to(root)}: missing anchor {target}")
    return count


def check_public(root, errors):
    # Boundary guard, not a content/DLP or historical privacy scan.
    for name in ("docs/songs", "docs/potential-songs.md", "docs/creative-profile.md",
                 "docs/framework-dependency.md", "archive"):
        if (root / name).exists():
            errors.append(f"campaign-owned path in framework: {name}")


def read_pin(root):
    path = root / "docs/framework-dependency.md"
    matches = PIN_LINE.findall(path.read_text(encoding="utf-8"))
    if len(matches) != 1:
        raise ValueError("expected exactly one immutable 40-hex Pinned commit in dependency document")
    return matches[0]


def git_head(root):
    return subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()


def check_pin(root, framework, snapshot_commit, errors):
    try:
        pin = read_pin(root)
        head = snapshot_commit or git_head(framework)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        errors.append(f"dependency cannot be verified: {exc}")
        return
    if head != pin:
        errors.append("framework checkout/snapshot revision differs from the campaign pin")
    for p in markdown(root):
        for line in lines_outside_fences(p.read_text(encoding="utf-8")):
            for ref, path in FRAMEWORK_LINK.findall(line):
                if ref != pin:
                    # Historical links must carry an explicit same-line marker.
                    if "Historical reference:" not in line:
                        errors.append(f"{p.relative_to(root)}: stale governing framework link")
                elif not (framework / unquote(path)).is_file():
                    errors.append(f"{p.relative_to(root)}: missing pinned framework file {path}")


def field(text, name):
    values = re.findall(rf"^\*\*{re.escape(name)}:\*\* (.+?)\s*$", text, re.M)
    return values[0] if len(values) == 1 else None


def check_package(text, path, stage, errors, notes):
    matches = MANIFEST.findall(text)
    if len(matches) != 1:
        errors.append(f"{path}: expected one doctor-package record")
        return
    try:
        record = json.loads(matches[0])
        if not isinstance(record, dict):
            raise ValueError("manifest must be an object")
    except ValueError as exc:
        errors.append(f"{path}: invalid package manifest ({exc})")
        return
    state = record.get("state")
    if state in ("pending", "historical", "not-applicable"):
        if not isinstance(record.get("reason"), str) or not record["reason"].strip():
            errors.append(f"{path}: {state} package record needs a reason")
        if state == "pending" and stage in ("Execution package ready", "Approved for release", "Published"):
            errors.append(f"{path}: pending package conflicts with {stage}")
        if state == "historical" and stage != "Published":
            errors.append(f"{path}: historical package exception is only for published work; use pending for active work")
        notes.append(f"{path}: package {state} (see record; not certified by Doctor)")
        return
    if state != "recorded":
        errors.append(f"{path}: unknown package state")
        return
    required = {"lyrics"}
    tool = record.get("tool")
    if not isinstance(tool, str) or not tool.strip():
        errors.append(f"{path}: recorded package needs a tool or manual")
        return
    if tool != "manual":
        required.add("configuration")
    if tool == "suno":
        required.update(("style", "caption"))
    if record.get("caption_required") is True:
        required.add("caption")
    available = sections(text)
    for key in required | (set(record) & {"lyrics", "style", "configuration", "caption"}):
        refs = record.get(key)
        if isinstance(refs, str):
            refs = [refs]
        if not isinstance(refs, list) or not refs or any(
            not isinstance(ref, str) or not ref.startswith("#") or not available.get(ref[1:])
            for ref in refs
        ):
            errors.append(f"{path}: package {key} missing or does not reference a nonempty section")


def check_catalog(root, relpath, errors, notes):
    catalog = root / relpath
    header = None
    seen = {}
    rows = 0
    for line in lines_outside_fences(catalog.read_text(encoding="utf-8")):
        if not line.startswith("|"):
            if header is not None:
                break
            continue
        cells = [x.strip() for x in line.strip("|").split("|")]
        if header is None:
            if {"Status", "Current stage", "Dossier"}.issubset(cells):
                header = cells
            continue
        if len(cells) != len(header):
            errors.append(f"{relpath}: malformed catalog row after row {rows}")
            continue
        if all(re.fullmatch(r"[:\-]+", c) for c in cells):
            continue
        row = dict(zip(header, cells))
        rows += 1
        status, stage, link = row["Status"], row["Current stage"], row["Dossier"]
        if stage not in STAGES:
            errors.append(f"{relpath}: invalid stage in row {rows}")
        if status not in {"Backlog", "In development", "Completed"}:
            errors.append(f"{relpath}: invalid status in row {rows}")
        if (status == "Backlog") != (stage == "Concept backlog") or (status == "Completed") != (stage == "Published"):
            errors.append(f"{relpath}: status/stage mismatch in row {rows}")
        if status == "Backlog":
            if link != "—":
                errors.append(f"{relpath}: backlog row {rows} should have no active dossier")
            continue
        m = LINK.fullmatch(link)
        if not m:
            errors.append(f"{relpath}: active/completed row {rows} needs a dossier link")
            continue
        p = (catalog.parent / m[1]).resolve()
        if not p.is_relative_to((root / "docs/songs").resolve()) or not p.is_file():
            errors.append(f"{relpath}: row {rows} has invalid dossier link")
            continue
        if p in seen:
            errors.append(f"{relpath}: duplicate dossier link in row {rows}")
        seen[p] = stage
    if header is None or rows == 0:
        errors.append(f"{relpath}: no structured catalog rows")
    dossiers = sorted((root / "docs/songs").glob("*.md"))
    for p in dossiers:
        text = p.read_text(encoding="utf-8")
        membership = field(text, "Catalog membership")
        stage = field(text, "Lifecycle stage")
        rel = p.relative_to(root)
        if membership not in {"Catalog", "Out-of-catalog", "Supplemental"}:
            errors.append(f"{rel}: missing/invalid catalog membership")
            continue
        if (membership == "Catalog") != (p.resolve() in seen):
            errors.append(f"{rel}: dossier/catalog membership mismatch")
        if membership == "Supplemental":
            continue
        if stage not in STAGES or stage == "Concept backlog":
            errors.append(f"{rel}: missing/invalid lifecycle stage")
        if membership == "Catalog" and seen.get(p.resolve()) != stage:
            errors.append(f"{rel}: catalog/dossier lifecycle stage mismatch")
        check_package(text, rel, stage, errors, notes)
    return rows, len(dossiers)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("framework", "campaign", "pin"))
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--framework-root", type=Path)
    parser.add_argument("--snapshot-commit", help="Verified exported snapshot commit (not used in CI)")
    parser.add_argument("--catalog", help="Optional structured campaign catalog path relative to root")
    args = parser.parse_args()
    root = args.root.resolve()
    if args.mode == "pin":
        try:
            print(read_pin(root))
            return 0
        except (OSError, ValueError) as exc:
            print(f"FAIL: {exc}")
            return 1
    errors, notes = [], []
    count = check_links(root, errors)
    if args.mode == "framework":
        check_public(root, errors)
    else:
        if not args.framework_root:
            parser.error("campaign mode requires --framework-root")
        check_pin(root, args.framework_root.resolve(), args.snapshot_commit, errors)
        if args.catalog:
            rows, dossiers = check_catalog(root, args.catalog, errors, notes)
            print(f"Catalog: {rows} rows, {dossiers} dossier files")
    print(f"Checked {count} local Markdown links/anchors.")
    for item in notes:
        print("NOTE:", item)
    for item in errors:
        print("FAIL:", item)
    print(f"{'FAIL' if errors else 'PASS'}: structural Doctor ({len(errors)} errors; {len(notes)} package notes)")
    return bool(errors)


if __name__ == "__main__":
    raise SystemExit(main())
