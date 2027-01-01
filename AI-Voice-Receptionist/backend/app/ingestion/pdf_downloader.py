from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urljoin, urlparse
import hashlib
import json
import os
import re
import uuid

import requests


APPROVED_HOSTS = frozenset({
    "www.rajalakshmi.org",
    "docs.rajalakshmi.org",
})
MAX_FILE_SIZE = 50 * 1024 * 1024
CHUNK_SIZE = 64 * 1024
CONNECT_TIMEOUT = 10
READ_TIMEOUT = 30
MAX_REDIRECTS = 5

REDIRECT_CODES = {301, 302, 303, 307, 308}


class PDFDownloadError(Exception):
    """Raised when a website PDF fails validation or download."""


def validate_pdf_url(url: str) -> bool:
    """Allow only HTTPS PDF URLs from the approved REC host."""

    if not isinstance(url, str) or not url:
        return False

    try:
        parsed = urlparse(url)

        return (
            parsed.scheme.lower() == "https"
            and parsed.hostname in APPROVED_HOSTS
            and parsed.username is None
            and parsed.password is None
            and parsed.port in (None, 443)
            and Path(unquote(parsed.path)).suffix.lower() == ".pdf"
            and not parsed.fragment
        )

    except (ValueError, TypeError):
        return False


def load_document_references(
    web_data_dir: str | Path,
) -> list[dict[str, Any]]:
    """Build a deduplicated URL inventory and retain parent-page references."""

    web_data_dir = Path(web_data_dir)

    manifest_path = web_data_dir / "web_manifest.json"
    links_path = web_data_dir / "linked_documents.json"

    if not manifest_path.is_file():
        raise FileNotFoundError(manifest_path)

    if not links_path.is_file():
        raise FileNotFoundError(links_path)

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    global_urls = json.loads(links_path.read_text(encoding="utf-8"))

    if not isinstance(manifest, list):
        raise ValueError("web_manifest.json must contain a JSON list.")

    if not isinstance(global_urls, list):
        raise ValueError("linked_documents.json must contain a JSON list.")

    references: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for page in manifest:
        if not isinstance(page, dict):
            continue

        page_urls = page.get("linked_documents", [])

        if not isinstance(page_urls, list):
            continue

        for url in page_urls:
            if not isinstance(url, str) or not url:
                continue

            references[url].append({
                "parent_title": page.get("title"),
                "parent_url": page.get("url"),
                "parent_file": page.get("file"),
            })

    valid_global_urls = {
        url
        for url in global_urls
        if isinstance(url, str) and url
    }

    all_urls = valid_global_urls | set(references)

    records = []

    for url in sorted(all_urls):
        parsed = urlparse(url)
        filename = Path(unquote(parsed.path)).name
        approved = validate_pdf_url(url)

        records.append({
            "url": url,
            "filename": filename,
            "approved": approved,
            "status": "pending" if approved else "rejected_url_policy",
            "parent_pages": references.get(url, []),
            "sha256": None,
            "file_size": None,
            "local_path": None,
            "retrieved_at": None,
            "error": None,
        })

    return records


def save_download_manifest(
    records: list[dict[str, Any]],
    manifest_path: str | Path,
) -> Path:
    """Atomically save download records without leaving partial JSON files."""

    manifest_path = Path(manifest_path)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)

    temporary = manifest_path.parent / (
        f".{manifest_path.name}.{uuid.uuid4().hex}.tmp"
    )

    try:
        with temporary.open("x", encoding="utf-8") as output:
            json.dump(
                records,
                output,
                indent=2,
                ensure_ascii=False,
            )
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())

        os.replace(temporary, manifest_path)
        return manifest_path

    except Exception:
        if temporary.exists():
            temporary.unlink()
        raise


class PDFDownloader:
    """Safely download and validate approved REC PDF documents."""

    def __init__(
        self,
        output_dir: str | Path,
        session: requests.Session | None = None,
        max_file_size: int = MAX_FILE_SIZE,
        chunk_size: int = CHUNK_SIZE,
    ):
        if max_file_size <= 0 or chunk_size <= 0:
            raise ValueError("File size and chunk size must be positive.")

        self.output_dir = Path(output_dir)
        self.session = session or requests.Session()
        self.max_file_size = max_file_size
        self.chunk_size = chunk_size

        self.session.headers.update({
            "User-Agent": (
                "AI-Voice-Receptionist/1.0 "
                "(educational project)"
            )
        })

    def _open_pdf_response(self, initial_url: str):
        """Follow redirects manually and validate every destination."""

        current_url = initial_url

        for redirect_count in range(MAX_REDIRECTS + 1):
            if not validate_pdf_url(current_url):
                raise PDFDownloadError(
                    "URL or redirect destination rejected by HTTPS host policy."
                )

            response = self.session.get(
                current_url,
                stream=True,
                timeout=(CONNECT_TIMEOUT, READ_TIMEOUT),
                allow_redirects=False,
            )

            if response.status_code not in REDIRECT_CODES:
                try:
                    response.raise_for_status()

                    if not validate_pdf_url(response.url):
                        raise PDFDownloadError(
                            "Response URL violates HTTPS host policy."
                        )

                    return response

                except Exception:
                    response.close()
                    raise

            location = response.headers.get("Location")
            response.close()

            if not location:
                raise PDFDownloadError(
                    "Redirect response did not provide a Location header."
                )

            if redirect_count >= MAX_REDIRECTS:
                raise PDFDownloadError("Maximum redirect count exceeded.")

            next_url = urljoin(current_url, location)

            if not validate_pdf_url(next_url):
                raise PDFDownloadError(
                    "Redirect points to an unapproved destination."
                )

            current_url = next_url

        raise PDFDownloadError("Unable to resolve PDF download URL.")

    def download(self, record: dict[str, Any]) -> dict[str, Any]:
        """Download one PDF without overwriting existing files."""

        url = record.get("url", "")

        if not validate_pdf_url(url):
            raise PDFDownloadError("URL rejected by HTTPS host policy.")

        filename = Path(unquote(urlparse(url).path)).name
        safe_filename = re.sub(r"[^A-Za-z0-9._-]", "_", filename)

        if not safe_filename:
            raise PDFDownloadError("Invalid destination filename.")

        url_hash = hashlib.sha256(url.encode("utf-8")).hexdigest()[:12]

        destination = (
            self.output_dir / f"{url_hash}_{safe_filename}"
        )

        if destination.exists():
            raise PDFDownloadError(
                f"Destination already exists: {destination.name}"
            )

        self.output_dir.mkdir(parents=True, exist_ok=True)

        temporary = self.output_dir / (
            f".{url_hash}_{uuid.uuid4().hex}.part"
        )

        digest = hashlib.sha256()
        total_size = 0
        prefix = bytearray()
        signature_checked = False

        try:
            response = self._open_pdf_response(url)

            try:
                content_type = response.headers.get("Content-Type", "")

                if content_type and "pdf" not in content_type.lower():
                    if "octet-stream" not in content_type.lower():
                        raise PDFDownloadError(
                            f"Unexpected content type: {content_type}"
                        )

                content_length = response.headers.get("Content-Length")
                declared_size = None

                if content_length is not None:
                    try:
                        declared_size = int(content_length)
                    except (ValueError, TypeError):
                        raise PDFDownloadError(
                            "Invalid Content-Length header."
                        )

                    if declared_size < 0:
                        raise PDFDownloadError(
                            "Negative Content-Length header."
                        )

                    if declared_size > self.max_file_size:
                        raise PDFDownloadError(
                            "PDF exceeds configured maximum size."
                        )

                with temporary.open("xb") as output:
                    for chunk in response.iter_content(
                        chunk_size=self.chunk_size
                    ):
                        if not chunk:
                            continue

                        total_size += len(chunk)

                        if total_size > self.max_file_size:
                            raise PDFDownloadError(
                                "PDF exceeded maximum size while streaming."
                            )

                        if len(prefix) < 5:
                            prefix.extend(chunk[:5 - len(prefix)])

                        if not signature_checked and len(prefix) >= 5:
                            if bytes(prefix[:5]) != b"%PDF-":
                                raise PDFDownloadError(
                                    "Downloaded content has an invalid PDF signature."
                                )

                            signature_checked = True

                        digest.update(chunk)
                        output.write(chunk)

            finally:
                response.close()

            if not signature_checked:
                raise PDFDownloadError(
                    "Downloaded file is empty or has an invalid PDF signature."
                )

            if declared_size is not None and total_size != declared_size:
                raise PDFDownloadError(
                    f"Incomplete download: expected {declared_size} bytes, "
                    f"received {total_size} bytes."
                )

            # Hard-link creation is atomic and fails if the destination exists.
            # Both paths are in the same directory/filesystem.
            os.link(temporary, destination)
            temporary.unlink()

            record.update({
                "status": "downloaded",
                "sha256": digest.hexdigest(),
                "file_size": total_size,
                "local_path": str(destination),
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "error": None,
            })

            return record

        except Exception:
            if temporary.exists():
                temporary.unlink()
            raise


def is_safe_local_file(
    local_path: str | Path,
    output_dir: str | Path,
) -> bool:
    """Allow checksum verification only inside the download directory."""

    try:
        root = Path(output_dir).resolve()
        candidate = Path(local_path).resolve(strict=True)

        candidate.relative_to(root)

        return candidate.is_file() and candidate != root

    except (OSError, ValueError, RuntimeError):
        return False


def run_download_batch(
    records: list[dict[str, Any]],
    output_dir: str | Path,
    manifest_path: str | Path,
    *,
    start_index: int = 0,
    limit: int = 10,
    download_enabled: bool = False,
) -> dict[str, int]:
    """Run a controlled batch; inventory mode performs no network requests."""

    if start_index < 0:
        raise ValueError("start_index cannot be negative.")

    if limit <= 0:
        raise ValueError("limit must be positive.")

    end_index = min(start_index + limit, len(records))
    batch = records[start_index:end_index]

    summary = {
        "total_selected": len(batch),
        "downloaded": 0,
        "skipped": 0,
        "failed": 0,
        "pending": 0,
    }

    if not download_enabled:
        summary["pending"] = sum(
            1 for record in batch
            if record.get("approved") and record.get("status") == "pending"
        )
        return summary

    downloader = PDFDownloader(output_dir)

    try:
        for record in batch:
            if not record.get("approved"):
                summary["skipped"] += 1
                continue

            if record.get("status") == "downloaded":
                local_path = record.get("local_path")
                expected_hash = record.get("sha256")

                if local_path and expected_hash:

                    if is_safe_local_file(local_path, output_dir):
                        existing_file = Path(local_path).resolve()
                        digest = hashlib.sha256()

                        with existing_file.open("rb") as file:
                            for chunk in iter(
                                lambda: file.read(CHUNK_SIZE),
                                b"",
                            ):
                                digest.update(chunk)

                        if digest.hexdigest() == expected_hash:
                            summary["skipped"] += 1
                            continue

                record["status"] = "pending"
                record["error"] = (
                    "Previous downloaded file missing or checksum mismatch."
                )

            try:
                downloader.download(record)
                summary["downloaded"] += 1

            except Exception as exc:
                record.update({
                    "status": "failed",
                    "error": f"{type(exc).__name__}: {exc}",
                })
                summary["failed"] += 1

            finally:
                save_download_manifest(records, manifest_path)

    finally:
        downloader.session.close()

    return summary


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(
        description="Controlled REC website PDF downloader."
    )

    parser.add_argument(
        "--inventory-only",
        action="store_true",
        help="Display inventory without downloading files.",
    )

    parser.add_argument(
        "--download",
        action="store_true",
        help="Explicitly enable network downloads.",
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=10,
        help="Maximum number of records in this batch.",
    )

    parser.add_argument(
        "--start-index",
        type=int,
        default=0,
        help="Zero-based inventory starting position.",
    )

    args = parser.parse_args()

    if args.inventory_only and args.download:
        parser.error("Choose inventory-only or download mode, not both.")

    if args.limit <= 0 or args.start_index < 0:
        parser.error("Limit must be positive and start-index non-negative.")

    project_root = Path(__file__).resolve().parents[3]
    web_data_dir = project_root / "data" / "raw" / "web"

    output_dir = (
        project_root / "data" / "raw" / "web_documents" / "files"
    )

    manifest_path = (
        project_root
        / "data"
        / "raw"
        / "web_documents"
        / "download_manifest.json"
    )

    if manifest_path.is_file():
        records = json.loads(
            manifest_path.read_text(encoding="utf-8")
        )

        if not isinstance(records, list):
            raise ValueError("Download manifest must contain a JSON list.")

        if not all(
            isinstance(record, dict) and isinstance(record.get("url"), str)
            for record in records
        ):
            raise ValueError("Download manifest contains invalid records.")

    else:
        records = load_document_references(web_data_dir)

    if args.download:
        summary = run_download_batch(
            records,
            output_dir,
            manifest_path,
            start_index=args.start_index,
            limit=args.limit,
            download_enabled=True,
        )

    else:
        end_index = min(
            args.start_index + args.limit,
            len(records),
        )

        selected = records[args.start_index:end_index]

        summary = {
            "total_documents": len(records),
            "selected_documents": len(selected),
            "approved": sum(
                1 for record in selected if record.get("approved")
            ),
            "rejected": sum(
                1 for record in selected if not record.get("approved")
            ),
            "download_enabled": False,
        }

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()


