"""The release identifier, its snapshots, and rollback (final project, Part 3 task 4; owner: claudea, C4).

    current(root) -> str          "rel-<12 hex>": a hash over every release-affecting file's path and content
    manifest(root) -> dict        {path: sha256} of those files
    register(root) -> str         record the current release (and keep a copy of each file) if it is new
    previous(release_id) -> str   the release first seen before this one
    uncommitted(release_id) -> list | None   the files whose content differs from the release's recorded commit
    rollback(root, to=None, who)  write the previous (or named) release's files back to disk; restart after it

What the identifier hashes: every file a release can change. That is all of the running code (agent/, policy/,
sandbox/, app/ with its templates, harness/, channel/, mcp_server/, observability/, run.py), so the prompts and
tool definitions, which live as text in agent/ modules, are inside it; the policy file policy/autonomy.yaml;
and the configuration read at start-up: switches.yaml, settings.yaml, pricing.yaml, requirements.txt and requirements.lock. It is
computed from the files on disk, not from git, so an edit that was never committed is a new release.
Left out: what a release cannot change for a running system (tests/, tasks/, checks/, eval/, scripts/) and
everything make check counts as non-code (results/, traces/, docs/, ops/, ...).

Rollback restores whole releases: because the prompts and tool definitions live inside Python modules, two
of our releases never differ "only in prompts", so the handout's rule sends every session to the previous
release, not a share of them. The files are written back from the copies register() kept under
state/releases/, then the operator restarts (`make serve`), since switches and settings are read at start-up.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from harness import ROOT
from observability import store

DIRS = ("agent", "policy", "sandbox", "app", "harness", "channel", "mcp_server", "observability")
FILES = ("run.py", "switches.yaml", "settings.yaml", "pricing.yaml", "requirements.txt", "requirements.lock")
SUFFIXES = {".py", ".yaml", ".yml", ".html", ".json", ".txt", ".md", ".j2", ".css", ".js"}
_cache: dict = {}


def files(root: Path = ROOT) -> list[str]:
    """Every release-affecting file, as a path relative to root, sorted."""
    root = Path(root)
    found = [name for name in FILES if (root / name).is_file()]
    for folder in DIRS:
        base = root / folder
        if not base.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = sorted(d for d in dirnames if d != "__pycache__" and not d.startswith("."))
            for name in filenames:
                if Path(name).suffix in SUFFIXES:
                    found.append((Path(dirpath) / name).relative_to(root).as_posix())
    return sorted(found)


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest(root: Path = ROOT) -> dict:
    """{relative path: sha256 of its bytes}; re-reads only files whose size or mtime changed."""
    root = Path(root)
    out = {}
    for rel in files(root):
        p = root / rel
        st = p.stat()
        stamp = (str(p), st.st_mtime_ns, st.st_size)
        digest = _cache.get(stamp)
        if digest is None:
            digest = _digest(p)
            _cache[stamp] = digest
        out[rel] = digest
    return out


def identify(entries: dict) -> str:
    canonical = "\n".join(f"{path}\0{sha}" for path, sha in sorted(entries.items()))
    return "rel-" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:12]


def current(root: Path = ROOT) -> str:
    return identify(manifest(root))


def _blob_dir() -> Path:
    from harness.paths import state_dir
    return state_dir() / "releases" / "blobs"


def _commit(root: Path) -> str | None:
    try:
        from harness.records import source
        return source(root).get("commit")
    except Exception:
        return None


def register(root: Path = ROOT, keep_files: bool = True) -> str:
    """Record the release on disk now, and (keep_files) a copy of each file so a later rollback can restore it.

    The app keeps copies at start-up and of every later release it sees; the very first release a fresh state
    folder sees from a span flush (as in each test) is recorded without copies, which costs nothing."""
    root = Path(root)
    entries = manifest(root)
    release_id = identify(entries)
    with store.connect() as conn:
        row = conn.execute("SELECT kept_files FROM releases WHERE id = ?", (release_id,)).fetchone()
    if row and (row["kept_files"] or not keep_files):
        return release_id
    blobs = _blob_dir()
    if keep_files:
        blobs.mkdir(parents=True, exist_ok=True)
    for rel, sha in (entries.items() if keep_files else ()):
        target = blobs / sha
        if not target.exists():
            data = (root / rel).read_bytes()
            if hashlib.sha256(data).hexdigest() == sha:      # a file that changed mid-read waits for the next turn
                target.write_bytes(data)
    with store.connect() as conn:
        conn.execute("INSERT OR IGNORE INTO releases (id, first_seen, commit_sha, files, manifest_json, kept_files) "
                     "VALUES (?, ?, ?, ?, ?, 0)",
                     (release_id, store.now(), _commit(root), len(entries), json.dumps(entries, sort_keys=True)))
        if keep_files:
            conn.execute("UPDATE releases SET kept_files = 1 WHERE id = ?", (release_id,))
    return release_id


def history() -> list[dict]:
    """Every release seen, oldest first, each with `uncommitted`: the files that differ from its commit."""
    with store.connect() as conn:
        rows = [dict(r) for r in conn.execute("SELECT id, first_seen, commit_sha, files FROM releases "
                                             "ORDER BY first_seen, rowid")]
    for r in rows:
        r["uncommitted"] = uncommitted(r["id"])
    return rows


_uncommitted_cache: dict[str, list[str] | None] = {}


def uncommitted(release_id: str, root: Path = ROOT) -> list[str] | None:
    """The files of a recorded release whose content is not the content at its recorded commit: [] when the
    release is exactly its commit, None when that can't be told (no commit recorded, or git not available).

    Game day round 2 (2026-12-10) served a one-line prompt edit nobody committed: it got its own release, but on
    the same commit as the release before, and no alert said so. A file counts as committed when its recorded
    sha256 is the blob's, or the blob's with CRLF line endings (a Windows checkout writes those)."""
    if release_id in _uncommitted_cache:
        return _uncommitted_cache[release_id]
    with store.connect() as conn:
        row = conn.execute("SELECT commit_sha, manifest_json FROM releases WHERE id = ?", (release_id,)).fetchone()
    if not row or not row["commit_sha"]:
        return None
    entries = json.loads(row["manifest_json"])
    paths = sorted(entries)
    import subprocess
    try:
        out = subprocess.run(["git", "-C", str(root), "cat-file", "--batch"], capture_output=True, timeout=30,
                             input="".join(f"{row['commit_sha']}:{p}\n" for p in paths).encode()).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    changed, at = [], 0
    for p in paths:
        end = out.index(b"\n", at)
        header = out[at:end].split()
        at = end + 1
        if len(header) < 3 or header[1] != b"blob":      # "<name> missing": not in that commit
            changed.append(p)
            continue
        size = int(header[2])
        blob = out[at:at + size]
        at += size + 1
        lf = blob.replace(b"\r\n", b"\n")
        if entries[p] not in {hashlib.sha256(blob).hexdigest(), hashlib.sha256(lf).hexdigest(),
                              hashlib.sha256(lf.replace(b"\n", b"\r\n")).hexdigest()}:
            changed.append(p)
    _uncommitted_cache[release_id] = changed
    return changed


def events() -> list[dict]:
    with store.connect() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM release_events ORDER BY id")]


def get_manifest(release_id: str) -> dict | None:
    with store.connect() as conn:
        row = conn.execute("SELECT manifest_json FROM releases WHERE id = ?", (release_id,)).fetchone()
    return json.loads(row["manifest_json"]) if row else None


def previous(release_id: str) -> str | None:
    """The release first seen before this one (a release rolled back to is not 'before' anything new)."""
    ids = [r["id"] for r in history()]
    if release_id not in ids:
        return ids[-1] if ids else None
    at = ids.index(release_id)
    return ids[at - 1] if at > 0 else None


def diff(a: str, b: str) -> list[str]:
    """The files that differ between two recorded releases."""
    ma, mb = get_manifest(a) or {}, get_manifest(b) or {}
    return sorted(p for p in set(ma) | set(mb) if ma.get(p) != mb.get(p))


def rollback(root: Path = ROOT, to: str | None = None, who: str = "operator") -> dict:
    """Write the target release's files back to disk (default: the previous release) and record it.

    Files the target release did not have are removed; files outside the release set are never touched.
    Returns {"from", "to", "changed": [paths]}. Restart the app afterwards (`make serve`)."""
    root = Path(root)
    now_id = register(root)
    target = to or previous(now_id)
    if not target:
        raise ValueError("no earlier release is recorded to roll back to")
    wanted = get_manifest(target)
    if wanted is None:
        raise ValueError(f"release {target} is not recorded")
    blobs = _blob_dir()
    missing = [rel for rel, sha in wanted.items() if not (blobs / sha).exists()]
    if missing:
        raise ValueError(f"release {target} cannot be restored: {len(missing)} file copies are missing "
                         f"(first: {missing[0]})")
    have = manifest(root)
    changed = []
    for rel, sha in wanted.items():
        if have.get(rel) != sha:
            dest = root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes((blobs / sha).read_bytes())
            changed.append(rel)
    for rel in have:
        if rel not in wanted:
            (root / rel).unlink()
            changed.append(rel)
    _cache.clear()
    after = current(root)
    with store.connect() as conn:
        conn.execute("INSERT INTO release_events (kind, from_release, to_release, who, at, detail) "
                     "VALUES ('rollback', ?, ?, ?, ?, ?)",
                     (now_id, after, who, store.now(), json.dumps({"changed": sorted(changed)})))
    return {"from": now_id, "to": after, "target": target, "changed": sorted(changed)}
