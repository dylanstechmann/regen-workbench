"""Read-only, explicitly curated progress cards; no study execution or source fetching."""
from __future__ import annotations

import argparse
from datetime import date
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]

KINDS = {
    "source_inventory": "Source-linked evidence inventory",
    "research_plan": "Research objectives and plan",
    "source_data_reanalysis": "Published data reanalysis",
    "observational_reanalysis": "Observational data reanalysis",
    "illustrative_model": "Illustrative model",
    "software_fixture": "Analysis software with synthetic examples",
    "source_audit_conditional_model": "Source audit with conditional calculations",
}
MAX_TEXT_BYTES = 1_000_000
ID = re.compile(r"[a-z0-9][a-z0-9-]{1,79}")

# A declared study file that exists and is readable but cannot be the reviewed
# version (bytes differ, are not UTF-8 text, or exceed the text limit) is a
# pin mismatch, not an unavailable artifact.
_PRESENT_BUT_WRONG_BYTES = frozenset({"pin_mismatch", "invalid_utf8", "too_large"})


def _text(value, maximum=2000):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise ValueError("Progress catalog has an invalid text field")
    return value


def load_document(repo_root, catalog_path=None):
    path = Path(catalog_path) if catalog_path is not None else Path(repo_root) / "tools/data/research-progress.json"
    if path.stat().st_size > 256_000:
        raise ValueError("Progress catalog exceeds its size limit")
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Progress catalog contains a duplicate field")
            result[key] = value
        return result
    document = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    if not isinstance(document, dict):
        raise ValueError("Unsupported progress catalog")
    rows = document.get("updates")
    if type(document.get("schema_version")) is not int or document["schema_version"] != 1 or not isinstance(rows, list) or len(rows) > 32:
        raise ValueError("Unsupported progress catalog")
    ids = set()
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not ID.fullmatch(row["id"]) or row["id"] in ids:
            raise ValueError("Progress IDs must be valid and unique")
        ids.add(row["id"])
        for key in ["title", "topic", "result", "boundary", "next_step"]:
            _text(row.get(key))
        if not isinstance(row.get("evidence_kind"), str) or row["evidence_kind"] not in KINDS:
            raise ValueError("Unknown progress evidence kind")
        stamp = row.get("updated_on", "")
        if not isinstance(stamp, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", stamp) or date.fromisoformat(stamp).isoformat() != stamp:
            raise ValueError("Invalid progress date")
        artifacts = row.get("artifacts")
        if not isinstance(artifacts, list) or not 1 <= len(artifacts) <= 4:
            raise ValueError("A progress card requires one to four declared artifacts")
        artifact_ids = set()
        for artifact in artifacts:
            if not isinstance(artifact, dict) or not isinstance(artifact.get("id"), str) or not ID.fullmatch(artifact["id"]) or artifact["id"] in artifact_ids:
                raise ValueError("Artifact IDs must be valid and unique within a card")
            artifact_ids.add(artifact["id"])
            _text(artifact.get("label"), 200)
            _text(artifact.get("path"), 500)
            if not isinstance(artifact.get("sha256_lf_text"), str) or not re.fullmatch(r"[a-f0-9]{64}", artifact["sha256_lf_text"]):
                raise ValueError("Artifact requires a canonical text hash")
            size = artifact.get("bytes_utf8_lf")
            if isinstance(size, bool) or not isinstance(size, int) or not 0 <= size <= MAX_TEXT_BYTES:
                raise ValueError("Invalid artifact text size")
    return rows


class _ArtifactCheckError(ValueError):
    def __init__(self, reason, message):
        super().__init__(message)
        self.reason = reason


def read_artifact_bytes(repo_root, artifact):
    repo_root = Path(repo_root)
    name = artifact["path"]
    relative = PurePosixPath(name)
    if ("\\" in name or ":" in name or relative.is_absolute() or ".." in relative.parts
            or not relative.parts or relative.parts[0] != "studies"
            or relative.suffix not in {".md", ".json", ".csv", ".tsv"}):
        raise _ArtifactCheckError("unsafe_path", "Artifact is outside the permitted study text files")
    current = repo_root
    for part in relative.parts:
        current = current / part
        if current.is_symlink() or getattr(current.lstat(), "st_file_attributes", 0) & 0x400:
            raise _ArtifactCheckError("unsafe_path", "Study artifacts cannot pass through symbolic links")
    path = current.resolve(strict=True)
    if not path.is_relative_to(repo_root.resolve() / "studies"):
        raise _ArtifactCheckError("unsafe_path", "Artifact is outside the permitted study text files")
    if not path.is_file():
        raise _ArtifactCheckError("unreadable", "Study artifact must be a regular text file")
    if path.stat().st_size > MAX_TEXT_BYTES:
        raise _ArtifactCheckError("too_large", "Study text file is too large")
    with path.open("rb") as stream:
        raw = stream.read(MAX_TEXT_BYTES + 1)
    if len(raw) > MAX_TEXT_BYTES:
        raise _ArtifactCheckError("too_large", "Study text file is too large")
    content = raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n").encode("utf-8")
    if len(content) != artifact["bytes_utf8_lf"] or hashlib.sha256(content).hexdigest() != artifact["sha256_lf_text"]:
        raise _ArtifactCheckError("pin_mismatch", "Study text differs from the reviewed catalog version")
    return content


def artifact_failures(repo_root, artifacts):
    failures = {}
    for artifact in artifacts:
        try:
            read_artifact_bytes(repo_root, artifact)
        except _ArtifactCheckError as error:
            failures[artifact["id"]] = error.reason
        except FileNotFoundError:
            failures[artifact["id"]] = "missing"
        except OSError:
            failures[artifact["id"]] = "unreadable"
        except UnicodeError:
            failures[artifact["id"]] = "invalid_utf8"
        except ValueError:
            failures[artifact["id"]] = "unsafe_path"
    return failures


# Backwards-compatible aliases for callers that imported private helpers.
_document = load_document
_artifact_bytes = read_artifact_bytes
_artifact_failures = artifact_failures


def catalog(repo_root, catalog_path=None):
    """Hide stale summaries and withhold downloads unless every card artifact matches."""
    repo_root = Path(repo_root)
    cards = []
    for row in load_document(repo_root, catalog_path):
        failures = artifact_failures(repo_root, row["artifacts"])
        matched = len(row["artifacts"]) - len(failures)
        declared = len(row["artifacts"])
        card = {key: row[key] for key in ["id", "title", "topic", "updated_on", "evidence_kind"]}
        card.update(evidence_label=KINDS[row["evidence_kind"]], available=not failures)
        card["artifact_integrity"] = {"matched": matched, "declared": declared}
        # Three explicit, separate states. An unavailable artifact is never byte-verified,
        # and byte verification is never scientific review.
        card["byte_verification"] = {
            "state": "bytes_verified" if not failures else "not_bytes_verified",
            "matched": matched,
            "declared": declared,
        }
        if not failures:
            availability_state = "available"
        elif all(reason in _PRESENT_BUT_WRONG_BYTES for reason in failures.values()):
            availability_state = "pin_mismatch"
        else:
            availability_state = "unavailable"
        card["availability"] = {
            "state": availability_state,
            "artifact_failures": failures,
        }
        card["scientific_review"] = "unrecorded_in_catalog"
        if failures:
            card.update(title="Progress entry needs review", unavailable_artifact_ids=list(failures),
                        message="Files changed or are unavailable. This summary is withheld until the artifact pins are reconciled. "
                                "Byte verification did not pass; scientific review remains a separate, unrecorded step.")
        else:
            card.update({key: row[key] for key in ["result", "boundary", "next_step"]})
            card["artifacts"] = [{"id": a["id"], "label": a["label"],
                "bytes_utf8_lf": a["bytes_utf8_lf"], "sha256_lf_text": a["sha256_lf_text"],
                "url": "/api/research-progress/artifact?" + urlencode({"update_id": row["id"], "artifact_id": a["id"]})}
                for a in row["artifacts"]]
        cards.append(card)
    return {"updates": cards, "count": len(cards),
            "boundary": "File matching checks integrity of the curated local version; it does not establish biological validity or human benefit. "
                        "Byte verification, artifact availability and scientific review are recorded as separate states: an unavailable artifact is "
                        "never byte-verified, and byte verification is not scientific review."}


def artifact_file(repo_root, update_id, artifact_id, catalog_path=None):
    """Recheck the full card on every download; accepts IDs only, never a submitted path."""
    if not isinstance(update_id, str) or not ID.fullmatch(update_id) or not isinstance(artifact_id, str) or not ID.fullmatch(artifact_id):
        raise ValueError("Invalid progress or artifact ID")
    repo_root = Path(repo_root)
    for row in load_document(repo_root, catalog_path):
        if row["id"] != update_id:
            continue
        contents = {a["id"]: read_artifact_bytes(repo_root, a) for a in row["artifacts"]}
        if artifact_id not in contents:
            raise ValueError("Unknown progress artifact")
        return contents[artifact_id], "text/plain; charset=utf-8"
    raise ValueError("Unknown progress card")


def main(argv=None, *, repo_root=ROOT):
    parser = argparse.ArgumentParser(description="Verify all Research Desk artifact pins offline")
    parser.parse_args(argv)
    try:
        repo_root = Path(repo_root)
        rows = load_document(repo_root)
        if not rows:
            raise ValueError("A public edition requires at least one curated entry")
    except (OSError, ValueError) as error:
        parser.error(str(error))
    failures_by_entry = {}
    pin_mismatch_entries = {}
    unavailable_entries = {}
    for row in rows:
        failures = artifact_failures(repo_root, row["artifacts"])
        if failures:
            failures_by_entry[row["id"]] = failures
            if all(reason in _PRESENT_BUT_WRONG_BYTES for reason in failures.values()):
                pin_mismatch_entries[row["id"]] = list(failures)
            else:
                unavailable_entries[row["id"]] = list(failures)
    verified_count = len(rows) - len(failures_by_entry)
    report = {
        "entry_count": len(rows),
        "available_entry_count": verified_count,
        "bytes_verified_entry_count": verified_count,
        "pin_mismatch_entry_count": len(pin_mismatch_entries),
        "pin_mismatch_entries": pin_mismatch_entries,
        "unavailable_entry_count": len(unavailable_entries),
        "unavailable_entries": unavailable_entries,
        "artifact_failures": failures_by_entry,
        "scientific_review": "not_established_by_this_tool",
        "confirmatory_claim_allowed": False,
        "boundary": "Entry counts describe local byte and pin verification and artifact availability only. "
                    "An unavailable artifact is never counted as byte-verified, and scientific review is not established by this tool.",
    }
    print(json.dumps(report, indent=2))
    return 1 if failures_by_entry else 0


if __name__ == "__main__":
    raise SystemExit(main())
