from __future__ import annotations

from ai.retrieval import chunk_text, cosine_similarity, extract_text_from_file


def test_chunk_text_respects_size_and_overlap():
    text = "abcdefghijklmnopqrstuvwxyz"
    chunks = chunk_text(text, chunk_size=10, overlap=3)
    assert len(chunks) >= 2
    assert all(len(c) <= 10 for c in chunks)


def test_chunk_text_empty():
    assert chunk_text("", chunk_size=100, overlap=10) == []
    assert chunk_text("   ", chunk_size=100, overlap=10) == []


def test_cosine_similarity():
    assert cosine_similarity([1.0, 0.0], [1.0, 0.0]) == pytest.approx(1.0)
    assert cosine_similarity([1.0, 0.0], [0.0, 1.0]) == pytest.approx(0.0)
    assert cosine_similarity([], []) == 0.0


def test_extract_plain_text(tmp_path):
    p = tmp_path / "note.txt"
    p.write_text("Hello éclair", encoding="utf-8")
    assert "éclair" in extract_text_from_file(p, "text/plain", "note.txt")
