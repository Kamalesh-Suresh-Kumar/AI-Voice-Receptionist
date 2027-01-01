import pytest

from backend.app.ingestion.web_scraper import RECWebsiteScraper


@pytest.fixture
def scraper():
    instance = RECWebsiteScraper(
        base_url="https://www.rajalakshmi.org",
        enable_ocr=False,
    )
    yield instance
    instance.session.close()


@pytest.mark.parametrize(
    ("url", "allow_documents", "expected"),
    [
        ("https://www.rajalakshmi.org/about", False, True),
        ("https://docs.rajalakshmi.org/raw/calendar.pdf", True, True),
        ("https://pages.rajalakshmi.org/downloads/calendar.pdf", True, True),
        ("https://cms.rajalakshmi.org/api/media/file/report.pdf", True, True),
        ("https://www.cms.rajalakshmi.org/report.pdf", True, True),
        ("https://docs.rajalakshmi.org/about", False, False),
        ("https://evil.example/report.pdf", True, False),
        ("https://other.rajalakshmi.org/report.pdf", True, False),
        ("https://example.com/about", False, False),
        ("https://www.rajalakshmi.org/report.pdf", False, False),
        ("https://rajalakshmi.org.evil.com/report.pdf", True, False),
        ("https://user@docs.rajalakshmi.org/report.pdf", True, False),
        ("https://docs.rajalakshmi.org:8443/report.pdf", True, False),
        ("https://www.rajalakshmi.org/login", False, False),
        (
            "https://cms.rajalakshmi.org/api/media/file/report.json",
            True,
            False,
        ),
        (
            "https://cms.rajalakshmi.org/api/other/report.pdf",
            True,
            False,
        ),
    ],
)
def test_url_normalization_host_policy(
    scraper,
    url,
    allow_documents,
    expected,
):
    result = scraper._normalize_url(
        url,
        allow_documents=allow_documents,
    )
    assert (result is not None) is expected


def test_document_hosts_are_not_page_hosts(scraper):
    assert scraper._is_same_domain(
        "https://www.rajalakshmi.org/about"
    )
    assert not scraper._is_same_domain(
        "https://docs.rajalakshmi.org/about"
    )


def test_cms_pdf_exception_is_limited_to_approved_path(scraper):
    assert scraper._normalize_url(
        "https://cms.rajalakshmi.org/api/media/file/report.pdf",
        allow_documents=True,
    ) is not None

    assert scraper._normalize_url(
        "https://cms.rajalakshmi.org/api/other/report.pdf",
        allow_documents=True,
    ) is None
from types import SimpleNamespace


def test_discover_links_extracts_serialized_document_urls(scraper):
    html = r"""
    <html>
    <body>
        <a href="https://www.rajalakshmi.org/about">About</a>
        <script>
        {
          "calendar1": "https:\/\/docs.rajalakshmi.org\/raw\/Academic_Calendar.pdf",
          "calendar2": "https://pages.rajalakshmi.org/downloads/REC-Schedule.PDF",
          "report": "https://cms.rajalakshmi.org/api/media/file/report.pdf",
          "external": "https://evil.example/report.pdf",
          "unapproved": "https://other.rajalakshmi.org/report.pdf"
        }
        </script>
    </body>
    </html>
    """

    response = SimpleNamespace(
        text=html,
        raise_for_status=lambda: None,
    )
    scraper.session.get = lambda *args, **kwargs: response

    internal_links, document_links = scraper.discover_links(
        "https://www.rajalakshmi.org/academic-schedule"
    )

    expected_documents = {
        "https://docs.rajalakshmi.org/raw/Academic_Calendar.pdf",
        "https://pages.rajalakshmi.org/downloads/REC-Schedule.PDF",
        "https://cms.rajalakshmi.org/api/media/file/report.pdf",
    }

    assert expected_documents.issubset(document_links)
    assert "https://www.rajalakshmi.org/about" in internal_links
    assert not any("evil.example" in url for url in document_links)
    assert not any("other.rajalakshmi.org" in url for url in document_links)


def test_discover_links_deduplicates_document_urls(scraper):
    html = r"""
    <html>
    <body>
        <a href="https://pages.rajalakshmi.org/downloads/REC-Schedule.PDF">
            Schedule
        </a>
        <script>
        {
          "schedule": "https://pages.rajalakshmi.org/downloads/REC-Schedule.PDF"
        }
        </script>
    </body>
    </html>
    """

    response = SimpleNamespace(
        text=html,
        raise_for_status=lambda: None,
    )
    scraper.session.get = lambda *args, **kwargs: response

    _, document_links = scraper.discover_links(
        "https://www.rajalakshmi.org/academic-schedule"
    )

    target = "https://pages.rajalakshmi.org/downloads/REC-Schedule.PDF"

    assert list(document_links).count(target) == 1
def test_is_same_domain_hostname_policy(scraper):
    assert scraper._is_same_domain(
        "https://www.rajalakshmi.org/about"
    )

    assert scraper._is_same_domain(
        "https://www.rajalakshmi.org:443/about"
    )

    assert not scraper._is_same_domain(
        "https://docs.rajalakshmi.org/about"
    )

    assert not scraper._is_same_domain(
        "https://evil.example/about"
    )

    assert not scraper._is_same_domain(
        "https://rajalakshmi.org.evil.com/about"
    )


def test_decode_json_string_preserves_escaped_content(scraper):
    value = r'Dr. A \"Professor\" \nResearch – REC'

    decoded = scraper._decode_json_string(value)

    assert '\"Professor\"' in decoded
    assert "\n" in decoded
    assert "Research – REC" in decoded


def test_extract_nextjs_faculty_preserves_names_and_designations(scraper):
    html = (
        r'\"faculty\":{\"text\":\"Dr. Manoranjini J, Professor & HOD\"}'
        r',\"tableData\"'
    )

    faculty = scraper._extract_nextjs_faculty(html)

    assert "Dr. Manoranjini J, Professor & HOD" in faculty


def test_extract_nextjs_institutional_content_preserves_history(scraper):
    html = (
        r'\"text\":\"Research Centre\" '
        r'\"text\":\"Faculty received NPTEL certification in 2018-19.\" '
        r'\"text\":\"center\"'
    )

    content = scraper._extract_nextjs_institutional_content(html)

    assert "Research Centre" in content
    assert "Faculty received NPTEL certification in 2018-19." in content
    assert "center" not in content


from types import SimpleNamespace


def test_fetch_removes_repeated_sentences_but_preserves_unique_content(
    scraper,
    monkeypatch,
):
    repeated = "Faculty received NPTEL certification in 2018-19."
    unique = "The department established an advanced research laboratory."

    html = f"""
    <html>
      <head><title>REC CSE Department</title></head>
      <body>
        <main>
          <h1>Department of Computer Science and Engineering</h1>
          <p>{repeated}</p>
        </main>
        <script>
          {{"text":"{repeated} {unique}"}}
        </script>
      </body>
    </html>
    """

    response = SimpleNamespace(
        headers={"Content-Type": "text/html; charset=utf-8"},
        text=html,
        raise_for_status=lambda: None,
    )

    monkeypatch.setattr(
        scraper.session,
        "get",
        lambda *args, **kwargs: response,
    )

    document = scraper.fetch(
        "https://www.rajalakshmi.org/departments/cse"
    )

    assert document is not None
    assert document.title == "REC CSE Department"
    assert document.text.count(repeated) == 1
    assert unique in document.text


def test_fetch_preserves_academic_abbreviations_and_unique_history(
    scraper,
    monkeypatch,
):
    faculty = "Dr. Manoranjini J is Professor and Head of the CSE department."
    history = "The department received recognition during 2018-19."

    html = f"""
    <html>
      <head><title>REC CSE</title></head>
      <body>
        <main>
          <h1>Computer Science and Engineering</h1>
          <p>{faculty}</p>
        </main>
        <script>
          {{"text":"{faculty} {history}"}}
        </script>
      </body>
    </html>
    """

    response = SimpleNamespace(
        headers={"Content-Type": "text/html"},
        text=html,
        raise_for_status=lambda: None,
    )

    monkeypatch.setattr(
        scraper.session,
        "get",
        lambda *args, **kwargs: response,
    )

    document = scraper.fetch(
        "https://www.rajalakshmi.org/departments/cse"
    )

    assert document is not None
    assert document.text.count(faculty) == 1
    assert history in document.text
