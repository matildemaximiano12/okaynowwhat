"""Retries and the web search, with a fake Gemini."""
from types import SimpleNamespace as NS

import pytest

from services import gemini_client


class Busy(Exception):
    def __init__(self, code):
        super().__init__(f"error {code}")
        self.code = code


def client(*outcomes):
    """A GeminiClient whose model gives these outcomes in order (an exception is raised, anything else returned)."""
    left, calls = list(outcomes), []

    def generate_content(**kwargs):
        calls.append(kwargs)
        out = left.pop(0)
        if isinstance(out, Exception):
            raise out
        return out

    c = gemini_client.GeminiClient.__new__(gemini_client.GeminiClient)
    c.client, c.model = NS(models=NS(generate_content=generate_content)), "m"
    return c, calls


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(gemini_client.time, "sleep", lambda seconds: None)
    gemini_client._resting.clear()


@pytest.mark.parametrize("code", [500, 503])
def test_a_temporary_error_is_tried_again(code):
    c, calls = client(Busy(code), NS(text="hello"))
    assert c.generate_content("hi") == "hello" and len(calls) == 2


def test_reading_a_file_is_retried_too():
    c, calls = client(Busy(503), NS(text="{}"))
    assert c.generate_content_multimodal("read", b"x", "image/png") == "{}" and len(calls) == 2


def test_a_model_that_does_not_answer_is_replaced_by_a_backup():
    c, calls = client(Busy(503), Busy(503), NS(text="from the backup"))
    assert c.generate_content("hi") == "from the backup" and len(calls) == 3
    assert "m" in gemini_client._resting  # and it is skipped for a while
    c, calls = client(TimeoutError(), NS(text="from the backup"))
    gemini_client._resting.clear()
    assert c.generate_content("hi") == "from the backup" and len(calls) == 2  # a slow model is not asked twice


def test_other_errors_are_not_repeated():
    c, calls = client(Busy(400), NS(text="never"))
    with pytest.raises(Busy):
        c.generate_content("hi")
    assert len(calls) == 1


def test_web_search_returns_the_answer_and_its_sources_and_is_traced(monkeypatch):
    import contextlib
    seen = []

    @contextlib.contextmanager
    def span(name, as_type="span", **kwargs):
        seen.append((name, as_type))
        yield NS(update=lambda **fields: None)

    monkeypatch.setattr(gemini_client.tracing, "span", span)
    chunk = NS(web=NS(title="Khan", uri="https://k"))
    reply = NS(text="links", candidates=[NS(grounding_metadata=NS(grounding_chunks=[chunk]))])
    c, calls = client(Busy(503), reply)
    assert c.search_web("find") == {"answer": "links", "sources": [{"title": "Khan", "url": "https://k"}]}
    assert len(calls) == 2 and calls[0]["config"].tools and seen == [("gemini_web_search", "generation")]
    c, _ = client(NS(text="no links", candidates=[]))
    assert c.search_web("find")["sources"] == []
