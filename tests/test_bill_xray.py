from pathlib import Path
from mcp_server.bill_xray import annotate_bill_pdf, format_rs_ascii

SAMPLE_BILL = Path("sample_data/sample_bill_bengaluru.pdf")


def test_format_rs_ascii():
    assert format_rs_ascii(35550) == "Rs. 35,550"
    assert format_rs_ascii(173140) == "Rs. 1,73,140"


def test_annotate_real_sample_bill_pdf():
    assert SAMPLE_BILL.exists(), "Expected sample_data/sample_bill_bengaluru.pdf"

    # Extract actual text line from the sample bill so this test verifies real PDF coordinate hits
    import pymupdf as fitz

    with fitz.open(str(SAMPLE_BILL)) as doc:
        full_text = "\n".join(page.get_text("text") for page in doc)

    # Pick real non-empty lines from the bill as synthetic duplicate targets
    sample_lines = [
        ln.strip()
        for ln in full_text.splitlines()
        if len(ln.strip()) >= 8 and any(ch.isalpha() for ch in ln)
    ]
    assert len(sample_lines) >= 2

    dupes = [
        {"description": sample_lines[min(5, len(sample_lines) - 1)], "amount_inr": 12500, "similarity": 96},
        {"description": sample_lines[min(8, len(sample_lines) - 1)], "amount_inr": 8400, "similarity": 92},
    ]

    result = annotate_bill_pdf(SAMPLE_BILL, dupes, total_overcharge_inr=20900, dpi=100)

    assert result["pdf_bytes"].startswith(b"%PDF")
    assert result["pages_count"] >= 1
    assert len(result["page_images_base64"]) == result["pages_count"]
    assert result["highlighted_count"] >= 1
    assert result["total_overcharge_inr"] == 20900
    assert result["latency_ms"] >= 0


def test_bill_xray_api_preview_and_download():
    from fastapi.testclient import TestClient
    import api

    client = TestClient(api.app)

    prev = client.post("/api/bill-xray/preview", json={})
    assert prev.status_code == 200
    data = prev.json()
    assert data["pages_count"] >= 1
    assert data["highlighted_count"] >= 1
    assert len(data["page_images_base64"]) == data["pages_count"]
    assert data["download_url"] == "/api/bill-xray/download"

    dl = client.get("/api/bill-xray/download")
    assert dl.status_code == 200
    assert dl.headers["content-type"] == "application/pdf"
    assert dl.content.startswith(b"%PDF")
