import pytest
from hypothesis import given
from hypothesis import strategies as st

from navigator.domain.chunking import chunk_sections
from navigator.domain.models import Section
from navigator.domain.text import word_count

HASH = "h" * 64


def test_chunks_never_cross_heading_boundaries():
    sections = [Section(("A",), "alpha " * 50), Section(("B",), "beta " * 50)]
    chunks = chunk_sections("u", HASH, sections, max_words=300, min_words=10)
    assert [c.heading_path for c in chunks] == [("A",), ("B",)]
    assert "beta" not in chunks[0].text


def test_oversized_paragraph_is_split_at_sentence_boundaries():
    paragraph = " ".join(f"Sentence number {i} is here." for i in range(60))
    chunks = chunk_sections("u", HASH, [Section(("A",), paragraph)], max_words=100, min_words=0)
    assert len(chunks) > 1
    for chunk in chunks:
        assert word_count(chunk.text) <= 100
        assert chunk.text.endswith(".")


def test_small_trailing_pieces_merge_backwards():
    sections = [Section(("A",), "word " * 50), Section(("B",), "tiny")]
    chunks = chunk_sections("u", HASH, sections, max_words=300, min_words=10)
    assert len(chunks) == 1
    assert chunks[0].text.endswith("tiny")


def test_ids_are_stable_for_same_content():
    sections = [Section(("A",), "word " * 50)]
    content_hash = "abcdef123456" + "0" * 52
    first = chunk_sections("u", content_hash, sections)
    second = chunk_sections("u", content_hash, sections)
    assert [c.chunk_id for c in first] == [c.chunk_id for c in second] == ["abcdef123456:0000"]


def test_embedding_text_prepends_heading_path():
    section = Section(("Blaue Karte", "Gebühren"), "Die Gebühr beträgt 100 Euro. " * 5)
    chunks = chunk_sections("u", HASH, [section], min_words=0)
    assert chunks[0].embedding_text.startswith("Blaue Karte > Gebühren\n")


def test_rejects_bad_budgets():
    with pytest.raises(ValueError, match="max_words"):
        chunk_sections("u", HASH, [], max_words=0)


@given(st.lists(st.text(alphabet="abcdefghij ", min_size=1, max_size=400), min_size=1, max_size=8))
def test_every_word_survives_chunking(paragraph_texts: list[str]):
    sections = [Section(("S",), "\n".join(paragraph_texts))]
    chunks = chunk_sections("u", HASH, sections, max_words=50, min_words=0)
    assert word_count(" ".join(c.text for c in chunks)) == word_count("\n".join(paragraph_texts))
