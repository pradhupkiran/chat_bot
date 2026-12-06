from app.rag.chunk import chunk_text
from app.agent.language import detect_language, has_malayalam


def test_chunk_empty():
    assert chunk_text("") == []


def test_chunk_splits_long_text():
    text = "\n".join(f"Line number {i} with some words." for i in range(200))
    chunks = chunk_text(text, target_chars=300, overlap=50)
    assert len(chunks) > 1
    assert all(len(c) <= 400 for c in chunks)  # target + a little overlap slack


def test_chunk_keeps_short_text_whole():
    assert chunk_text("Just a short price: 4999 INR.") == ["Just a short price: 4999 INR."]


def test_language_detection():
    assert detect_language("How much is the price?") == "en"
    assert detect_language("വില എത്രയാണ്?") == "ml"
    assert has_malayalam("demo venam") is False  # manglish uses latin letters
