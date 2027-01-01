import hashlib
import json

import pytest

from backend.app.ingestion.pdf_downloader import (
    PDFDownloadError,
    PDFDownloader,
    load_document_references,
    validate_pdf_url,
)


PDF_URL = (
    "https://www.rajalakshmi.org/downloads/"
    "test/sample.pdf"
)

PDF_CONTENT = b"%PDF-1.4\nREC test document\n%%EOF"


class FakeResponse:
    def __init__(
        self,
        content=b"",
        status_code=200,
        url=PDF_URL,
        headers=None,
        location=None,
    ):
        self.content = content
        self.status_code = status_code
        self.url = url
        self.headers = headers or {
            "Content-Type": "application/pdf",
            "Content-Length": str(len(content)),
        }

        if location:
            self.headers["Location"] = location

        self.closed = False

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def iter_content(self, chunk_size):
        for index in range(0, len(self.content), chunk_size):
            yield self.content[index:index + chunk_size]

    def close(self):
        self.closed = True


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.headers = {}
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))

        if not self.responses:
            raise AssertionError("Unexpected HTTP request")

        return self.responses.pop(0)

    def close(self):
        pass


def make_record(url=PDF_URL):
    return {
        "url": url,
        "status": "pending",
        "parent_pages": [],
        "sha256": None,
        "file_size": None,
        "local_path": None,
        "retrieved_at": None,
        "error": None,
    }


def test_approved_rec_https_pdf_url():
    assert validate_pdf_url(PDF_URL)


def test_approved_docs_subdomain_https_pdf_url():
    url = (
        "https://docs.rajalakshmi.org/u/"
        "Academic_Calendar-2026-27.pdf"
    )
    assert validate_pdf_url(url)


def test_pages_subdomain_is_not_yet_approved():
    url = (
        "https://pages.rajalakshmi.org/downloads/"
        "academic-calendar.pdf"
    )
    assert not validate_pdf_url(url)



@pytest.mark.parametrize(
    "url",
    [
        "http://www.rajalakshmi.org/test.pdf",
        "https://evil.example/test.pdf",
        "https://rajalakshmi.org.evil.com/test.pdf",
        "https://www.rajalakshmi.org/login",
        "https://user@www.rajalakshmi.org/test.pdf",
        "https://www.rajalakshmi.org:8443/test.pdf",
    ],
)
def test_unapproved_pdf_urls_are_rejected(url):
    assert not validate_pdf_url(url)


def test_manifest_deduplicates_urls_and_preserves_parents(tmp_path):
    web_dir = tmp_path / "web"
    web_dir.mkdir()

    manifest = [
        {
            "title": "Regulation 2019",
            "url": "https://www.rajalakshmi.org/reg2019",
            "file": "reg2019.txt",
            "linked_documents": [PDF_URL],
        },
        {
            "title": "Older Regulations",
            "url": "https://www.rajalakshmi.org/reg2019-18-22",
            "file": "old_regulations.txt",
            "linked_documents": [PDF_URL],
        },
    ]

    (web_dir / "web_manifest.json").write_text(
        json.dumps(manifest),
        encoding="utf-8",
    )

    (web_dir / "linked_documents.json").write_text(
        json.dumps([PDF_URL]),
        encoding="utf-8",
    )

    records = load_document_references(web_dir)

    assert len(records) == 1
    assert len(records[0]["parent_pages"]) == 2


def test_successful_download_and_sha256(tmp_path):
    response = FakeResponse(content=PDF_CONTENT)
    session = FakeSession([response])

    downloader = PDFDownloader(
        output_dir=tmp_path,
        session=session,
        chunk_size=8,
    )

    record = make_record()
    result = downloader.download(record)

    saved_file = tmp_path / result["local_path"].split("\\")[-1]

    assert result["status"] == "downloaded"
    assert saved_file.is_file()
    assert saved_file.read_bytes() == PDF_CONTENT
    assert result["file_size"] == len(PDF_CONTENT)
    assert result["sha256"] == hashlib.sha256(PDF_CONTENT).hexdigest()
    assert response.closed


def test_external_redirect_is_rejected(tmp_path):
    redirect = FakeResponse(
        status_code=302,
        location="https://evil.example/malicious.pdf",
    )

    session = FakeSession([redirect])
    downloader = PDFDownloader(tmp_path, session=session)

    with pytest.raises(PDFDownloadError, match="Redirect"):
        downloader.download(make_record())

    assert len(session.calls) == 1
    assert redirect.closed
    assert not list(tmp_path.glob("*.pdf"))


def test_invalid_pdf_signature_is_rejected(tmp_path):
    response = FakeResponse(content=b"This is HTML, not a PDF")
    session = FakeSession([response])

    downloader = PDFDownloader(tmp_path, session=session)

    with pytest.raises(PDFDownloadError, match="signature"):
        downloader.download(make_record())

    assert response.closed
    assert not list(tmp_path.glob("*.pdf"))
    assert not list(tmp_path.glob("*.part"))


def test_unexpected_content_type_is_rejected(tmp_path):
    response = FakeResponse(
        content=PDF_CONTENT,
        headers={
            "Content-Type": "text/html",
            "Content-Length": str(len(PDF_CONTENT)),
        },
    )

    downloader = PDFDownloader(
        tmp_path,
        session=FakeSession([response]),
    )

    with pytest.raises(PDFDownloadError, match="content type"):
        downloader.download(make_record())

    assert response.closed
    assert not list(tmp_path.glob("*.pdf"))


def test_content_length_limit_is_enforced(tmp_path):
    response = FakeResponse(
        content=PDF_CONTENT,
        headers={
            "Content-Type": "application/pdf",
            "Content-Length": "1000",
        },
    )

    downloader = PDFDownloader(
        tmp_path,
        session=FakeSession([response]),
        max_file_size=100,
    )

    with pytest.raises(PDFDownloadError, match="maximum size"):
        downloader.download(make_record())

    assert response.closed
    assert not list(tmp_path.glob("*.pdf"))


def test_existing_destination_is_not_overwritten(tmp_path):
    import hashlib
    import re
    from pathlib import Path

    filename = Path(PDF_URL.split("/")[-1]).name
    url_hash = hashlib.sha256(PDF_URL.encode("utf-8")).hexdigest()[:12]
    destination = tmp_path / f"{url_hash}_{filename}"

    destination.write_bytes(b"EXISTING FILE")

    downloader = PDFDownloader(
        tmp_path,
        session=FakeSession([]),
    )

    with pytest.raises(PDFDownloadError, match="already exists"):
        downloader.download(make_record())

    assert destination.read_bytes() == b"EXISTING FILE"


def test_streaming_size_limit_is_enforced(tmp_path):
    response = FakeResponse(
        content=b"%PDF-" + b"A" * 100,
        headers={"Content-Type": "application/pdf"},
    )

    downloader = PDFDownloader(
        tmp_path,
        session=FakeSession([response]),
        max_file_size=20,
        chunk_size=8,
    )

    with pytest.raises(PDFDownloadError, match="maximum size"):
        downloader.download(make_record())

    assert response.closed
    assert not list(tmp_path.glob("*.pdf"))
    assert not list(tmp_path.glob("*.part"))


def test_redirect_limit_is_enforced(tmp_path):
    redirects = [
        FakeResponse(
            status_code=302,
            location=f"/downloads/redirect{i}.pdf",
            url=PDF_URL,
        )
        for i in range(6)
    ]

    session = FakeSession(redirects)
    downloader = PDFDownloader(tmp_path, session=session)

    with pytest.raises(PDFDownloadError, match="Maximum redirect"):
        downloader.download(make_record())

    assert len(session.calls) == 6
    assert not list(tmp_path.glob("*.pdf"))

def test_truncated_download_is_rejected(tmp_path):
    response = FakeResponse(
        content=PDF_CONTENT[:-5],
        headers={
            "Content-Type": "application/pdf",
            "Content-Length": str(len(PDF_CONTENT)),
        },
    )

    downloader = PDFDownloader(
        tmp_path,
        session=FakeSession([response]),
    )

    with pytest.raises(PDFDownloadError, match="Incomplete download"):
        downloader.download(make_record())

    assert response.closed
    assert not list(tmp_path.glob("*.pdf"))
    assert not list(tmp_path.glob("*.part"))


def test_malformed_content_length_is_rejected(tmp_path):
    response = FakeResponse(
        content=PDF_CONTENT,
        headers={
            "Content-Type": "application/pdf",
            "Content-Length": "not-a-number",
        },
    )

    downloader = PDFDownloader(
        tmp_path,
        session=FakeSession([response]),
    )

    with pytest.raises(PDFDownloadError, match="Invalid Content-Length"):
        downloader.download(make_record())

    assert response.closed
    assert not list(tmp_path.glob("*.pdf"))
    assert not list(tmp_path.glob("*.part"))
import json

from backend.app.ingestion.pdf_downloader import (
    save_download_manifest,
)


def test_save_download_manifest_creates_valid_json(tmp_path):
    manifest_path = tmp_path / "nested" / "download_manifest.json"

    records = [
        {
            "url": PDF_URL,
            "status": "downloaded",
            "sha256": "abc123",
            "file_size": 100,
            "parent_pages": [
                {"parent_title": "CSE Syllabus – 2023"}
            ],
        }
    ]

    result = save_download_manifest(records, manifest_path)

    assert result == manifest_path
    assert json.loads(manifest_path.read_text(encoding="utf-8")) == records
    assert manifest_path.read_bytes().endswith(b"\n")
    assert not list(manifest_path.parent.glob("*.tmp"))
    assert not list(manifest_path.parent.glob(".*.tmp"))


def test_save_download_manifest_replaces_existing_file(tmp_path):
    manifest_path = tmp_path / "download_manifest.json"
    manifest_path.write_text('[{"status": "old"}]', encoding="utf-8")

    records = [{"status": "new", "url": PDF_URL}]

    save_download_manifest(records, manifest_path)

    saved = json.loads(manifest_path.read_text(encoding="utf-8"))

    assert saved == records


def test_save_download_manifest_cleans_temp_after_failure(
    tmp_path,
    monkeypatch,
):
    import backend.app.ingestion.pdf_downloader as downloader_module

    manifest_path = tmp_path / "download_manifest.json"
    original = '[{"status": "preserve"}]'
    manifest_path.write_text(original, encoding="utf-8")

    def fail_replace(source, destination):
        raise OSError("Simulated replacement failure")

    monkeypatch.setattr(
        downloader_module.os,
        "replace",
        fail_replace,
    )

    with pytest.raises(OSError, match="Simulated replacement failure"):
        save_download_manifest(
            [{"status": "new"}],
            manifest_path,
        )

    assert manifest_path.read_text(encoding="utf-8") == original
    assert not list(tmp_path.glob(".*.tmp"))
def test_empty_content_length_is_rejected(tmp_path):
    response = FakeResponse(
        content=PDF_CONTENT,
        headers={
            "Content-Type": "application/pdf",
            "Content-Length": "",
        },
    )

    downloader = PDFDownloader(
        tmp_path,
        session=FakeSession([response]),
    )

    with pytest.raises(PDFDownloadError, match="Invalid Content-Length"):
        downloader.download(make_record())

    assert response.closed
    assert not list(tmp_path.glob("*.pdf"))
    assert not list(tmp_path.glob("*.part"))

# Additional path-safety and batch-runner regression tests

import hashlib
import backend.app.ingestion.pdf_downloader as downloader_module


def test_safe_local_file_accepts_file_inside_output_directory(tmp_path):
    output_dir = tmp_path / "downloads"
    output_dir.mkdir()
    pdf_file = output_dir / "sample.pdf"
    pdf_file.write_bytes(PDF_CONTENT)

    assert downloader_module.is_safe_local_file(pdf_file, output_dir)


def test_safe_local_file_rejects_file_outside_output_directory(tmp_path):
    output_dir = tmp_path / "downloads"
    output_dir.mkdir()
    external_file = tmp_path / "external.pdf"
    external_file.write_bytes(PDF_CONTENT)

    assert not downloader_module.is_safe_local_file(
        external_file,
        output_dir,
    )


def test_safe_local_file_rejects_missing_file(tmp_path):
    output_dir = tmp_path / "downloads"
    output_dir.mkdir()

    assert not downloader_module.is_safe_local_file(
        output_dir / "missing.pdf",
        output_dir,
    )


def test_inventory_mode_never_constructs_downloader(
    tmp_path,
    monkeypatch,
):
    def unexpected_downloader(*args, **kwargs):
        raise AssertionError("Downloader must not be constructed.")

    monkeypatch.setattr(
        downloader_module,
        "PDFDownloader",
        unexpected_downloader,
    )

    records = [
        {"url": PDF_URL, "approved": True, "status": "pending"},
        {"url": "https://evil.example/file.pdf", "approved": False, "status": "rejected"},
    ]

    result = downloader_module.run_download_batch(
        records,
        tmp_path / "files",
        tmp_path / "manifest.json",
        limit=10,
        download_enabled=False,
    )

    assert result == {
        "total_selected": 2,
        "downloaded": 0,
        "skipped": 0,
        "failed": 0,
        "pending": 1,
    }
    assert not (tmp_path / "manifest.json").exists()


def test_batch_runner_continues_after_download_failure(
    tmp_path,
    monkeypatch,
):
    class FakeDownloader:
        def __init__(self, output_dir):
            self.session = FakeSession([])

        def download(self, record):
            if record["url"].endswith("first.pdf"):
                raise PDFDownloadError("Simulated failure")

            record["status"] = "downloaded"
            record["local_path"] = str(tmp_path / "second.pdf")
            record["sha256"] = "test-hash"

    saved_manifests = []

    def fake_save(records, manifest_path):
        saved_manifests.append([dict(item) for item in records])
        return manifest_path

    monkeypatch.setattr(
        downloader_module,
        "PDFDownloader",
        FakeDownloader,
    )
    monkeypatch.setattr(
        downloader_module,
        "save_download_manifest",
        fake_save,
    )

    records = [
        {
            "url": "https://www.rajalakshmi.org/first.pdf",
            "approved": True,
            "status": "pending",
        },
        {
            "url": "https://www.rajalakshmi.org/second.pdf",
            "approved": True,
            "status": "pending",
        },
    ]

    result = downloader_module.run_download_batch(
        records,
        tmp_path / "files",
        tmp_path / "manifest.json",
        limit=2,
        download_enabled=True,
    )

    assert result == {
        "total_selected": 2,
        "downloaded": 1,
        "skipped": 0,
        "failed": 1,
        "pending": 0,
    }
    assert records[0]["status"] == "failed"
    assert records[1]["status"] == "downloaded"
    assert len(saved_manifests) == 2


def test_batch_runner_skips_existing_file_with_matching_hash(
    tmp_path,
    monkeypatch,
):
    output_dir = tmp_path / "files"
    output_dir.mkdir()

    existing_file = output_dir / "existing.pdf"
    existing_file.write_bytes(PDF_CONTENT)
    expected_hash = hashlib.sha256(PDF_CONTENT).hexdigest()

    class FakeDownloader:
        def __init__(self, output_dir):
            self.session = FakeSession([])

        def download(self, record):
            raise AssertionError("Matching file should be skipped.")

    monkeypatch.setattr(
        downloader_module,
        "PDFDownloader",
        FakeDownloader,
    )
    monkeypatch.setattr(
        downloader_module,
        "save_download_manifest",
        lambda records, path: path,
    )

    records = [
        {
            "url": PDF_URL,
            "approved": True,
            "status": "downloaded",
            "local_path": str(existing_file),
            "sha256": expected_hash,
        }
    ]

    result = downloader_module.run_download_batch(
        records,
        output_dir,
        tmp_path / "manifest.json",
        download_enabled=True,
    )

    assert result["skipped"] == 1
    assert result["downloaded"] == 0
    assert result["failed"] == 0


