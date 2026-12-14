"""Unit tests for the R1 corpus feasibility probe.

Tests use httpx MockTransport so no live network traffic is generated.
This keeps the test suite offline-safe and deterministic.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import httpx
import pytest

from shiremoot_regulatory.corpora.feasibility import (
    ProbeResult,
    ProbeTarget,
    probe_one,
    write_manifest,
    write_report,
)


def _mock_client_ok(body: bytes, content_type: str) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code=200,
            content=body,
            headers={"content-type": content_type},
        )

    return httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)


def _mock_client_404() -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code=404, content=b"not found")

    return httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)


def _mock_client_timeout() -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.TimeoutException("simulated timeout")

    return httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)


class TestProbeTarget:
    def test_valid_source(self) -> None:
        target = ProbeTarget(source="pra", slug="x", url="https://example.com", expected_type="pdf")
        assert target.source == "pra"

    def test_invalid_source(self) -> None:
        with pytest.raises(ValueError, match="unknown source"):
            ProbeTarget(source="xx", slug="x", url="https://example.com", expected_type="pdf")

    def test_invalid_expected_type(self) -> None:
        with pytest.raises(ValueError, match="unknown expected_type"):
            ProbeTarget(source="pra", slug="x", url="https://example.com", expected_type="docx")


class TestProbeOne:
    def test_ok_pdf(self, tmp_path: Path) -> None:
        body = b"%PDF-1.4 fake"
        client = _mock_client_ok(body, "application/pdf")
        target = ProbeTarget(
            source="pra", slug="ss1-23", url="https://example.com/x.pdf", expected_type="pdf"
        )
        result = probe_one(target, tmp_path, client=client)
        assert result.success
        assert result.status_code == 200
        assert result.content_type == "application/pdf"
        assert result.content_length == len(body)
        assert result.sha256 == hashlib.sha256(body).hexdigest()
        assert result.saved_to is not None
        saved_path = Path(result.saved_to)
        assert saved_path.exists()
        assert saved_path.read_bytes() == body
        assert saved_path.name == "ss1-23.pdf"

    def test_ok_html(self, tmp_path: Path) -> None:
        body = b"<html><head><title>test</title></head><body>hello</body></html>"
        client = _mock_client_ok(body, "text/html; charset=utf-8")
        target = ProbeTarget(
            source="fca", slug="handbook", url="https://example.com/", expected_type="html"
        )
        result = probe_one(target, tmp_path, client=client)
        assert result.success
        assert result.content_type == "text/html; charset=utf-8"
        assert Path(result.saved_to).suffix == ".html"

    def test_404_recorded_as_failure(self, tmp_path: Path) -> None:
        client = _mock_client_404()
        target = ProbeTarget(
            source="eba", slug="rts", url="https://example.com/missing", expected_type="pdf"
        )
        result = probe_one(target, tmp_path, client=client)
        assert not result.success
        assert result.status_code == 404
        assert result.error == "HTTP 404"

    def test_timeout_recorded_as_failure(self, tmp_path: Path) -> None:
        client = _mock_client_timeout()
        target = ProbeTarget(
            source="boe", slug="fsr", url="https://example.com/slow", expected_type="html"
        )
        result = probe_one(target, tmp_path, client=client)
        assert not result.success
        assert result.error is not None
        assert "TimeoutException" in result.error


class TestManifest:
    def test_manifest_written(self, tmp_path: Path) -> None:
        target_ok = ProbeTarget(
            source="pra", slug="ss1-23", url="https://example.com/ss1-23.pdf", expected_type="pdf"
        )
        target_fail = ProbeTarget(
            source="fca", slug="missing", url="https://example.com/x", expected_type="html"
        )
        results = [
            ProbeResult(
                target=target_ok,
                success=True,
                status_code=200,
                content_type="application/pdf",
                content_length=100,
                sha256="abc123",
                saved_to=str(tmp_path / "pra" / "ss1-23.pdf"),
                elapsed_seconds=0.5,
            ),
            ProbeResult(
                target=target_fail,
                success=False,
                status_code=404,
                error="HTTP 404",
                elapsed_seconds=0.2,
            ),
        ]
        manifest_path = tmp_path / "manifest.json"
        write_manifest(results, manifest_path)
        assert manifest_path.exists()
        manifest = json.loads(manifest_path.read_text())
        assert manifest["n_targets"] == 2
        assert manifest["n_success"] == 1
        assert manifest["n_failure"] == 1
        assert len(manifest["results"]) == 2
        assert manifest["results"][0]["source"] == "pra"
        assert manifest["results"][0]["sha256"] == "abc123"
        assert manifest["results"][1]["error"] == "HTTP 404"


class TestReport:
    def test_report_written(self, tmp_path: Path) -> None:
        target_ok = ProbeTarget(
            source="pra", slug="ss1-23", url="https://example.com/ss1-23.pdf", expected_type="pdf"
        )
        results = [
            ProbeResult(
                target=target_ok,
                success=True,
                status_code=200,
                content_type="application/pdf",
                content_length=123456,
                sha256="deadbeef",
                saved_to=str(tmp_path / "pra" / "ss1-23.pdf"),
                elapsed_seconds=0.75,
            ),
        ]
        report_path = tmp_path / "report.md"
        write_report(results, report_path)
        assert report_path.exists()
        content = report_path.read_text()
        assert "R1 Corpus Feasibility Probe" in content
        assert "ss1-23" in content
        assert "deadbeef" in content
        assert "123,456 bytes" in content


class TestTargetsImport:
    def test_r1_targets_all_valid(self) -> None:
        from shiremoot_regulatory.corpora.r1_targets import TARGETS

        assert len(TARGETS) == 12
        sources = {t.source for t in TARGETS}
        assert sources == {"pra", "fca", "eba", "boe"}
        for source in sources:
            source_targets = [t for t in TARGETS if t.source == source]
            assert len(source_targets) == 3, f"{source} has {len(source_targets)} targets, want 3"
