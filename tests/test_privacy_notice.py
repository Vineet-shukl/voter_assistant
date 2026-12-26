"""Ensure the truthful privacy notice remains discoverable before input."""

from html.parser import HTMLParser
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "static"


class Document(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def test_chat_warns_before_input_and_links_to_public_notice():
    main = Document()
    text = (STATIC / "index.html").read_text()
    main.feed(text)
    warning_index = next(i for i, (_, a) in enumerate(main.tags) if a.get("id") == "chat-privacy")
    form_index = next(i for i, (_, a) in enumerate(main.tags) if a.get("id") == "chat-form")
    assert warning_index < form_index
    input_attrs = next(a for _, a in main.tags if a.get("id") == "user-input")
    assert input_attrs["aria-describedby"] == "chat-privacy"
    assert any(a.get("href") == "/privacy.html" for _, a in main.tags)
    assert "Questions may be sent to Firebase/AI and logged." in text
    assert "निजी जानकारी न दें" in text


def test_privacy_disclosure_is_static_bilingual_and_truthful():
    text = (STATIC / "privacy.html").read_text()
    doc = Document()
    doc.feed(text)
    assert not any(tag in {"script", "iframe", "form"} for tag, _ in doc.tags)
    assert any(a.get("lang") == "hi" and a.get("id") == "hindi" for _, a in doc.tags)
    assert "question text" in text
    assert "Firebase" in text and "Firestore" in text and "Google Gemini" in text
    assert "24-hour reuse window" in text and "not a promise of automatic deletion" in text
    assert "political preferences" in text and "Aadhaar" in text
    assert "https://eci.gov.in/" in text
    assert (STATIC / "privacy.css").is_file()
