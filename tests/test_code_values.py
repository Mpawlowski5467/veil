"""Program code after a credential name stays; anything that may be a secret goes."""

import json
import time

import pytest

from veil import RegexDetector, Shield
from veil.gateway import MemoryLedger, RequestMasker

CODE = [
    # A statement after a block that ends with the name.
    "if not password: return None",
    "if password: pass",
    "    if not self.password: return",
    "elif token: continue",
    "while token: token = next_token(stream)",
    'if key == "password": return value',
    'if not password: raise ValueError("A password is required.")',
    "for token in self.tokens: yield token",
    "case token: return left == right",
    # Expressions and signatures.
    "key = lambda token: token.strip",
    "function login(name: Name, password: Phrase): void {",
    "const shown = visible ? password : masked;",
    "pass: float = 0.5",
    "password: bool = True",
    "# Second pass: collect the names of all files",
    # Values that are attributes, choices, or names the program defines.
    "self.password = password_input",
    "this.token = value;",
    "token = self.current",
    "token = left if ahead else right",
    "result = read(stream)\ntoken = result",
    "def login(name, phrase):\n    return connect(name, password=phrase)",
    "import settings\nfirst_pass = settings.initial",
    "const reply = await fetch(url)\nconst token = reply",
    "first_pass = False",
]

# (text, the part that must be masked)
SECRETS = [
    ("PASSWORD=letmein", "letmein"),
    ("DB_PASSWORD=letmein\nREDIS_PASSWORD=letmein\n", "letmein"),
    ("spring.datasource.password=letmein", "letmein"),
    ("password = letmein\n[db]\nname = app", "letmein"),
    ("let password = letmein", "letmein"),
    ("password: str = hunter2", "hunter2"),
    ("password: int = 482913", "482913"),
    ("self.password = 482913", "482913"),
    ("self.password = orchard72", "orchard72"),
    # Another line that happens to hold the same word.
    ("DB_PASSWORD=admin\nURL=https://admin.example.com", "admin"),
    ("password = redis\nhost = redis.example.com", "redis"),
    ("password = hunter\nhunter = 5", "hunter"),
    ("[db]\npostgres = host=db.example.com\n[auth]\npassword = postgres", "postgres"),
    ("import os\ntext = '''\nDB_PASSWORD=os\n'''", "os"),
    ('import admin\nurl = f("user=ada password=admin")', "admin"),
    # A string always counts.
    ('password = x if dev else "hunter2"', "hunter2"),
    ('self.password = b"hunter2"', "hunter2"),
    ("self.password = f'hunter2'", "hunter2"),
    ('if not password: return "hunter2"', "hunter2"),
    ('if not password: password = "hunter2"', "hunter2"),
    ("if not password: password = hunter2", "hunter2"),
    ("token = a = 'hunter2'", "hunter2"),
    # Prose and passphrases.
    ("if asked for a password: orchard72", "orchard72"),
    ("if asked for the password: return trip mailbox", "return trip mailbox"),
    ("if you need the password: pass orchard meadow", "pass orchard meadow"),
    ("with password: pass it on", "pass it on"),
    ("case password: orchardmeadow", "orchardmeadow"),
    ("aws lambda password: orchardmeadow", "orchardmeadow"),
    ("Is this the wifi ? password : orchardmeadow", "orchardmeadow"),
    ("def notes(password: orchardmeadow", "orchardmeadow"),
    ("password: one if by land else two", "one if by land"),
    ("password = orchard if you must else meadow lantern", "orchard"),
    ("First pass: correct horse battery staple", "correct horse battery staple"),
    ("# second pass: orchard meadow lantern", "orchard meadow lantern"),
    ("My second pass: the orchard in the meadow", "the orchard in the meadow"),
    ("password: self.made.man", "self.made.man"),
    ("password = this.isMyP@ss!", "isMyP@ss"),
    ("password: return2sender", "return2sender"),
    ("password: break glass now", "break glass"),
]


@pytest.mark.parametrize("source", CODE)
@pytest.mark.parametrize("in_json", [False, True])
def test_code_stays_as_it_is(source, in_json):
    if in_json:  # a program that a tool returns inside a JSON string
        source = json.dumps({"n": 1, "code": f"\n{source}\n"})
    assert Shield().mask(source).text == source


@pytest.mark.parametrize(("source", "secret"), SECRETS)
def test_a_possible_secret_is_masked(source, secret):
    shield = Shield()
    masked = shield.mask(source)
    assert any(secret in entity.value for entity in masked.entities), masked.text
    assert shield.restore(masked.text).text == source


def test_code_words_do_not_spread_through_a_conversation():
    code = "def read(stream):\n    result = stream.read()\n    token = result\n"
    prompt = "The result is wrong. Why?"
    body = {"messages": [{"role": "user", "content": code + prompt}]}
    sent = RequestMasker(Shield(), MemoryLedger()).mask(body)
    assert sent["messages"] == body["messages"]


@pytest.mark.parametrize(
    "text",
    [
        "token = value\n" * 20_000,
        "import a\n" + "x, " * 100_000 + "\ntoken = value",
        "x:" + " " * 200_000 + "\ntoken = value",
        "import" + " " * 200_000 + "\ntoken = value",
        "if " * 50_000 + "password: return x " * 5_000,
        "(" * 100_000 + "token = value ? " * 5_000,
    ],
    ids=["many", "targets", "annotation", "import", "one line", "brackets"],
)
def test_large_text_is_read_promptly(text):
    start = time.perf_counter()
    RegexDetector().detect(text)
    assert time.perf_counter() - start < 10
