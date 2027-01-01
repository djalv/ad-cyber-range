"""The two models a review may ask: what goes out, and which answers are no review."""

import json
from http.client import HTTPException

import pytest

from adlab.errors import ProviderError
from adlab.providers.reviewers import ClaudeReviewer, OllamaReviewer

KEY = "reviewer-Hunter2"
SCHEMA = {"type": "object"}


class FakeApi:
    """A connection to an API that gives one answer."""

    def __init__(self, answer, status=200):
        self.answer, self.status, self.error = answer, status, None

    def request(self, method, path, body, headers):
        if self.error:
            raise self.error
        self.sent = (method, path, json.loads(body), headers)

    def getresponse(self):
        return self

    def read(self, _limit):
        return self.answer if isinstance(self.answer, bytes) else json.dumps(self.answer).encode()

    def close(self):
        pass


def claude_says(**changes):
    answer = {
        "model": "claude-opus-5-6",
        "stop_reason": "end_turn",
        "content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": "{}"}],
    }
    return FakeApi(answer | changes)


def ollama_says(**changes):
    answer = {"model": "gpt-oss:20b", "done_reason": "stop", "message": {"content": "{}"}}
    return FakeApi(answer | changes)


def ask_claude(api, model="claude-opus-5-6"):
    return ClaudeReviewer(model, KEY, lambda: api).ask("the rubric", "the report", SCHEMA)


def ask_ollama(api, material="the report"):
    reviewer = OllamaReviewer("gpt-oss:20b", "http://127.0.0.1:11434", lambda: api)
    return reviewer.ask("the rubric", material, SCHEMA)


def test_claude_gets_the_report_as_a_message_and_no_tool():
    api = claude_says()

    answer = ask_claude(api)

    method, path, body, headers = api.sent
    assert (method, path) == ("POST", "/v1/messages")
    assert body["system"] == "the rubric"
    assert body["messages"] == [{"role": "user", "content": "the report"}]
    assert body["output_config"]["format"] == {"type": "json_schema", "schema": SCHEMA}
    assert "tools" not in body
    assert headers["x-api-key"] == KEY
    assert (answer.text, answer.model) == ("{}", "claude-opus-5-6")


def test_model_that_answered_is_the_one_written_down():
    assert ask_claude(claude_says(model="claude-opus-4-8")).model == "claude-opus-4-8"


@pytest.mark.parametrize(
    ("model", "has_fallback"), [("claude-opus-5-6", True), ("claude-haiku-5-5", False)]
)
def test_another_model_may_answer_where_the_api_allows_it(model, has_fallback):
    api = claude_says()

    ask_claude(api, model)

    _, _, body, headers = api.sent
    assert (body.get("fallbacks") == "default") is has_fallback
    assert ("anthropic-beta" in headers) is has_fallback


@pytest.mark.parametrize(
    "reason", ["refusal", "max_tokens", "schema_enforcement_failed", "something new"]
)
def test_answer_claude_did_not_finish_is_no_review(reason):
    with pytest.raises(ProviderError, match=reason):
        ask_claude(claude_says(stop_reason=reason))


def test_refused_request_says_why_and_not_the_key():
    error = {"type": "error", "error": {"type": "authentication_error", "message": "bad\nkey"}}

    with pytest.raises(ProviderError, match="401 authentication_error: bad key") as refused:
        ask_claude(FakeApi(error, status=401))

    assert KEY not in str(refused.value)
    assert KEY not in repr(ClaudeReviewer("claude-opus-5-6", KEY, claude_says))


@pytest.mark.parametrize("answer", [b"<html>", b"", {"content": "?"}, {}])
@pytest.mark.parametrize("ask", [ask_claude, ask_ollama])
def test_strange_answer_is_an_error(ask, answer):
    with pytest.raises(ProviderError, match="unexpected answer"):
        ask(FakeApi(answer))


@pytest.mark.parametrize("error", [OSError("no route"), HTTPException("cut"), TimeoutError()])
def test_api_nobody_reaches_is_an_error(error):
    api = claude_says()
    api.error = error

    with pytest.raises(ProviderError, match=r"cannot reach|did not answer"):
        ask_claude(api)


def test_key_of_the_reviewer_is_its_own(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)
    monkeypatch.delenv("ADLAB_REVIEWER_KEY", raising=False)

    with pytest.raises(ProviderError, match="ADLAB_REVIEWER_KEY"):
        ClaudeReviewer.from_environment("claude-opus-5-6")


def test_local_model_never_forgets_the_start_of_a_long_report():
    api = ollama_says()

    ask_ollama(api, material="x" * 90_000)

    _, path, body, _ = api.sent
    assert path == "/api/chat"
    assert body["format"] == SCHEMA
    assert (body["stream"], body["truncate"], body["shift"]) == (False, False, False)
    assert body["options"]["num_ctx"] > 90_000 / 3
    assert "tools" not in body


def test_answer_a_local_model_did_not_finish_is_no_review():
    with pytest.raises(ProviderError, match="length"):
        ask_ollama(ollama_says(done_reason="length"))


@pytest.mark.parametrize(
    ("model", "url", "recipient"),
    [
        ("gpt-oss:20b", "http://127.0.0.1:11434", ""),
        ("gpt-oss:20b", "http://localhost:11434", ""),
        ("gpt-oss:20b", "http://192.168.1.20:11434", ""),
        ("gpt-oss:20b", "https://models.example.test", "models.example.test"),
        ("gpt-oss:20b", "http://8.8.8.8:11434", "8.8.8.8"),
        ("gpt-oss:120b-cloud", "http://127.0.0.1:11434", "Ollama's cloud (ollama.com)"),
        ("glm-5:cloud", "http://127.0.0.1:11434", "Ollama's cloud (ollama.com)"),
    ],
)
def test_operator_is_told_when_the_report_leaves_the_network(model, url, recipient):
    assert OllamaReviewer(model, url).recipient == recipient


def test_claude_is_always_somebody_elses_computer():
    assert "api.anthropic.com" in ClaudeReviewer("claude-opus-5-6", KEY).recipient
