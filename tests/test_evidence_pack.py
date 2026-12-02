from fastapi.testclient import TestClient
import pymupdf as fitz
import api


def test_evidence_pack_pdf_download_contains_dossier_and_exhibit_a():
    client = TestClient(api.app)
    resp = client.post("/api/evidence-pack/download", json={"case_id": "CB-204"})
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert "ClaimBack_Evidence_Pack_CB-204.pdf" in resp.headers.get("content-disposition", "")
    assert len(resp.headers.get("x-claimback-bill-sha256", "")) == 64
    assert resp.content.startswith(b"%PDF")

    with fitz.open(stream=resp.content, filetype="pdf") as doc:
        # Page 1+ is dossier, followed by Exhibit A (Red-Pen X-Ray hospital bill pages)
        assert len(doc) >= 2
        p1_text = doc[0].get_text("text")
        assert "BIMA BHAROSA" in p1_text
        assert "SHA-256" in p1_text
