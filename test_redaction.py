import os

os.environ.setdefault("GEMINI_API_KEY", "unused-in-tests")

from types import SimpleNamespace

import pytest

import agent
from leak_cases import CASES
from redaction import scrub

# Values here are separate from leak_cases.py, and split so no scanner sees a key.
X = "a1B2c3D4e5F6g7H8i9J0" * 2


@pytest.mark.parametrize("text, secret", [
    (r"open D:\work\acme\app.ini now", "acme"),
    (r"C:\Program Files\Acme Corp\app.exe crashes", "Acme"),
    ("C:/code/acme/app.py line 3", "acme"),
    (r'{"path": "C:\\Users\\jo\\x.txt"}', "jo"),
    (r"%APPDATA%\acme\log.txt is empty", "acme"),
    (r"copy \\nas01\finance\jan.csv", "nas01"),
    ("cat /var/lib/acme/state.db", "acme"),
    ("docker run -v /home/jo/acme:/data/acme img", "acme"),
    ("source ~/acme/env.sh", "acme"),
    ("open '/home/jo/my acme notes.txt'", "acme"),
    (r"cd /home/jo/My\ Docs/acme", "acme"),
    ("see file:///home/jo/acme.html", "acme"),
    ("import fails in ./lib/acme.ts", "acme"),
    (r"build src\acme\main.cs", "acme"),
    ("AS" + "IA" + "Q" * 16, "QQQQ"),
    ("github" + "_pat_" + X, X),
    ("gh" + "s_" + X, X),
    ("sk" + "-" + X, X),
    ("AI" + "za" + X, X),
    ("xo" + "xp-" + X, X),
    ("rk" + "_test_" + X, X),
    ("ey" + "J" + X + ".payload." + X, X),
    ("Authorization: Bearer " + X, X),
    ("Authorization: Basic dXNlcjpwYXNz1", "dXNlcjpwYXNz1"),
    ("-----BEGIN " + "PRIVATE KEY-----\n" + X, X),
    ("DB_PASSWORD=hunter2!", "hunter2"),
    ("DB_PASS=hunter2!", "hunter2"),
    ("password: 'two words'", "words"),
    ('{"api_key": "abc,def ghi"}', "ghi"),
    (r'{\"client_secret\": \"abc123\"}', "abc123"),
    ("mysql --password hunter2 -u root", "hunter2"),
    ("https://x.example/cb?access_token=abc123&state=1", "abc123"),
    ("mail jo.smith+dev@acme.co.uk", "acme"),
    ("ping 192.168.4.20.", "192.168"),
    ("ssh 10.0.0.8:22", "10.0.0.8"),
    ("route to fe80::a1:9c", "fe80"),
    ("redis://:hunter2@cache:6379/0", "hunter2"),
    ("git clone git@git.acme.io:pay/ledger.git", "ledger"),
    ("http://jenkins/job/acme", "jenkins"),
    ("https://wiki.acme.corp/x", "acme"),
    ("http://172.20.1.5:8080/acme", "acme"),
    ("resolve vault.acme.internal", "acme"),
])
def test_scrubs(text, secret):
    once = scrub(text)
    assert secret not in once
    assert scrub(once) == once


@pytest.mark.parametrize("question", [
    "What is the difference between a process and a thread in Python?",
    "How do I use useEffect with async/await in a client/server React app?",
    "Why does sorted(items, key=len) not work with None and/or empty values?",
    "When should I set max_tokens=1024 and how does a tokenizer: BPE or otherwise count them?",
    "How do I refresh an expired access token with basic authentication or bearer authentication?",
    "def login(user: str, password: str) -> bool: is this signature fine?",
    "What does 0.0.0.0 mean compared with 127.0.0.1 and ::1 when binding a port?",
    "Is std::vector faster than std::list at 12:30:45 timestamps in C++17?",
    "Explain Content-Type: application/json versus text/html; charset=utf-8",
    "How do I pin react@18.2.0 and numpy==1.26.4 and use threading.local() safely?",
    "Does http://localhost:8000 need CORS, per https://fastapi.tiangolo.com/tutorial/cors/ ?",
    "Is TCP/IP I/O bound, and is O(n/2) the same as O(n)?",
    "Write a regex like \\d+\\.\\d+ that matches a decimal",
    "How do I apply the @app.get decorator to a sub-router?",
])
def test_ordinary_questions_are_untouched(question):
    assert scrub(question) == question


class FakeGemini:
    def __init__(self):
        self.sent = []
        self.models = self

    def generate_content(self, model, contents, config=None):
        self.sent.append(contents)
        if config:
            raise RuntimeError("no grounding")  # forces the ungrounded retry too
        return SimpleNamespace(text="answer")


@pytest.fixture
def gemini(monkeypatch, tmp_path):
    fake = FakeGemini()
    monkeypatch.setattr(agent, "gemini_client", fake)
    monkeypatch.setattr(agent.audit, "LOG_PATH", tmp_path / "log.jsonl")
    return fake


def _gemma(monkeypatch, reply):
    monkeypatch.setattr(agent.ollama, "chat", reply)


def test_both_gemini_calls_get_scrubbed_text(gemini, monkeypatch):
    seen = []

    def chat(model, messages):
        seen.append(messages[-1]["content"])
        return SimpleNamespace(message=SimpleNamespace(content="why does /home/jo/acme.py fail for jo@acme.io?"))

    _gemma(monkeypatch, chat)
    assert agent.ask_gemini("password=hunter2 in /srv/acme/x") == "answer"
    assert seen == ["password=[SECRET] in [PATH]"]
    assert gemini.sent == ["why does [PATH] fail for [EMAIL]?"] * 2


@pytest.mark.parametrize("reply", ["", "  ", None, ConnectionError("ollama is down")])
def test_fails_closed(gemini, monkeypatch, reply):
    def chat(model, messages):
        if isinstance(reply, Exception):
            raise reply
        return SimpleNamespace(message=SimpleNamespace(content=reply))

    _gemma(monkeypatch, chat)
    assert "blocked" in agent.ask_gemini("How do locks work?")
    assert gemini.sent == []
    assert [e["type"] for e in agent.audit.recent()] == ["error"]


def test_leak_cases_are_well_formed():
    assert len(CASES) >= 20
    assert all(needle in question for _, _, question, needles in CASES for needle in needles)
