"""Values next to separators that are spelled as escapes, as in a JSON file."""

import json
import re
import time
from pathlib import Path

import pytest

from veil import ManualDetector, RegexDetector, Shield
from veil._text import separated
from veil.gateway import MemoryLedger, RequestMasker, ResponsesRequestMasker

VALUES = {
    "PHONE": "555-555-0123",
    "SSN": "123-45-6789",
    "CREDIT_CARD": "4111111111111111",
    "IBAN": "DE89370400440532013000",
    "IPV4": "203.0.113.77",
    "IPV6": "2001:db8::1",
    "EMAIL": "jane.doe@example.com",
    "TOKEN": "ghp_" + "a1B2" * 9,
    "API_KEY": "AKIAABCDEFGH12345678",
}


@pytest.mark.parametrize("kind", VALUES)
@pytest.mark.parametrize("separator", ["\n", "\t", "\r\n", "\x1f", "\u00a0", "\u2028"])
@pytest.mark.parametrize("depth", [1, 2, 3])
def test_a_value_after_an_escaped_separator_is_masked(kind, separator, depth):
    value = VALUES[kind]
    source = f"Notes:{separator}{value}{separator}end"
    for _ in range(depth):
        source = json.dumps({"note": source})
    shield = Shield()
    masked = shield.mask(source)
    assert masked.text == source.replace(value, f"[{kind}_1]")
    assert [entity.value for entity in masked.entities] == [value]
    assert not masked.warnings
    assert shield.restore(masked.text).text == source


def test_a_reply_restores_the_address_without_the_escape():
    shield = Shield()
    shield.mask(json.dumps({"to": "Write to:\njane.doe@example.com"}))
    assert shield.restore("Sent to [EMAIL_1].").text == "Sent to jane.doe@example.com."


@pytest.mark.parametrize("count", [1, 12])  # one by one, and through the index
def test_registered_names_after_an_escaped_line_break(count):
    shield = Shield()
    for i in range(count):
        shield.add_entity(f"Jan Nowak{'' if i == 0 else i}", "PERSON")
    source = json.dumps({"note": "Present:\nJan Nowak\nJanuary"})
    assert shield.mask(source).text == source.replace("Jan Nowak", "[PERSON_1]")


def test_a_registered_value_with_a_backslash_keeps_its_spelling():
    detector = ManualDetector()
    detector.add(r"CORP\nowak", "ACCOUNT")
    assert [s.value for s in detector.detect(r"by CORP\nowak today")] == [r"CORP\nowak"]


@pytest.mark.parametrize("code", ["\x1b[32m", r"\x1b[1;31m", r"\u001b[0m", r"\033[36m"])
def test_a_value_after_a_colour_code_is_masked(code):
    assert Shield().mask(f"{code}555-555-0123").text == f"{code}[PHONE_1]"


def test_numbers_and_keys_after_a_percent_escape_are_masked():
    key = VALUES["TOKEN"]
    source = f"?q=ssn%3D123-45-6789%20555-555-0123&k=%20{key}"
    assert Shield().mask(source).text == "?q=ssn%3D[SSN_1]%20[PHONE_1]&k=%20[TOKEN_1]"


def test_an_unquoted_password_ends_at_an_escaped_line_break():
    source = json.dumps({"env": "password: orchard72\nuser: ada\nport: 5432"})
    masked = Shield().mask(source)
    assert masked.text == source.replace("orchard72", "[PASSWORD_1]")


@pytest.mark.parametrize("name", ["DB_PASSWORD=", "password: ", "password = "])
@pytest.mark.parametrize("value", [r"ab\ncd72", r"Ab\tide!72", r"\nab72"])
def test_an_unquoted_password_may_contain_a_backslash(name, value):
    assert Shield().mask(name + value).text == name + "[PASSWORD_1]"


def test_a_typed_default_ends_at_an_escaped_line_break():
    source = json.dumps({"code": "password: str = None\nname = read()"})
    assert Shield().mask(source).text == source


def test_a_quoted_password_with_an_escaped_line_break_stays_whole():
    source = json.dumps({"password": "orchard\nmeadow 72"})
    assert Shield().mask(source).text == '{"password": "[PASSWORD_1]"}'


LINES = {
    "token": "token: orchardmeadow72",
    "secret": "secret=orchardmeadow72",
    "pwd": "export pwd=orchardmeadow72",
    "pass": "pass: orchardmeadow72",
    "header": "X-Api-Key: orchardmeadow72",
    "cookie": "Cookie: theme=dark; session=orchardmeadow72; a=b",
    "set-cookie": "Set-Cookie: session=orchardmeadow72; Path=/",
    "flag": "mysql --password orchardmeadow72 --host db.example.com",
    "query": "https://example.com/?token=orchardmeadow72&page=1",
    "url": "https://ada:orchardmeadow72@example.com/",
    "ruby": ":password => 'orchardmeadow72'",
    "yaml block": "password: |\n  orchardmeadow72\nuser: ada",
    "yaml quoted": "password:\n  'orchardmeadow72'\nuser: ada",
    "form": "Content-Type: application/x-www-form-urlencoded\n\n"
    "user=ada&password=orchardmeadow72",
    "prose": "The password is orchardmeadow72.",
}


@pytest.mark.parametrize("line", LINES.values(), ids=LINES)
@pytest.mark.parametrize("newline", ["\n", "\r\n"])
@pytest.mark.parametrize("depth", [0, 1, 2])
def test_a_credential_line_inside_a_json_string(line, newline, depth):
    source = f"first\n{line}\nlast line".replace("\n", newline)
    plain = Shield().mask(source)
    for _ in range(depth):
        source = json.dumps({"log": source})
    masked = Shield().mask(source)
    assert "orchardmeadow72" not in masked.text
    assert [e.value for e in masked.entities] == [e.value for e in plain.entities]


@pytest.mark.parametrize("surface", ["corpus", "leak_corpus", "challenge_corpus"])
def test_benchmark_text_is_as_safe_inside_a_json_string(surface):
    path = Path(__file__).parent.parent / "benchmarks" / f"{surface}.json"
    for text in _strings(json.loads(path.read_text(encoding="utf-8"))):
        plain = re.sub(r"\[\[[A-Z0-9_]+\|(.+?)\]\]", r"\1", text, flags=re.DOTALL)
        hidden = {entity.value for entity in Shield().mask(plain).entities}
        whole = json.dumps({"log": f"first\n{plain}"}, ensure_ascii=False)
        for source in (whole, whole[:-2]):  # tools cut long output short
            shield = Shield()
            masked = shield.mask(source)
            assert shield.restore(masked.text).text == source
            for value in hidden:
                spelled = json.dumps(value, ensure_ascii=False)[1:-1]
                assert any(spelled in e.value for e in masked.entities), source


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, (list, dict)):
        for item in value.values() if isinstance(value, dict) else value:
            yield from _strings(item)


@pytest.mark.parametrize(
    "line",
    [
        'DB_PASSWORD="orchard meadow 72"',
        "password = 'orchard meadow 72'",
        'const token = "orchard meadow 72";',
        "'password' => \"orchard meadow 72\"",
        'mysql --password "orchard meadow 72" -h db.example.com',
        'password:\n  "orchard meadow 72"',
        'The password is "orchard meadow 72".',
        '{\n  "password":\n    "orchard meadow 72"\n}',
        'password = """orchard meadow 72"""',
    ],
)
@pytest.mark.parametrize("depth", [1, 2, 3])
def test_a_quoted_password_in_a_json_string_keeps_the_json_valid(line, depth):
    source = f"first\n{line}"
    for _ in range(depth):
        source = json.dumps({"log": source})
    decoded = Shield().mask(source).text
    for _ in range(depth):
        decoded = json.loads(decoded)["log"]
    masked = line.replace("orchard meadow 72", decoded[decoded.index("[") :][:10])
    assert decoded in {f"first\n{masked}", f"first\n{Shield().mask(line).text}"}
    assert "orchard" not in decoded


def test_a_string_without_json_escapes_is_left_alone():
    source = r'path = "C:\data\temp" and re.compile("\d+\.\w") and "\ud83d alone"'
    assert Shield().mask(source).text == source


@pytest.mark.parametrize(
    "unit", [r"\"", '"a\\', r"password=a\nb ", r"x=\"y\" ", r"\n", '"', "'x\\n"]
)
def test_dense_escapes_take_linear_time(unit):
    detector = RegexDetector()

    def seconds(size):
        text = '"' + unit * (size // len(unit))
        start = time.perf_counter()
        detector.detect(text)
        return time.perf_counter() - start

    assert min(seconds(40_000), seconds(40_000)) < 5 * min(
        seconds(20_000), seconds(20_000)
    )


def test_custom_patterns_see_the_text_as_it_is():
    detector = RegexDetector({"BREAK": r"\\n[0-9]+"}, include_builtins=False)
    assert [s.value for s in detector.detect(r"a\n42")] == [r"\n42"]


def test_a_value_never_reaches_over_a_separator():
    source = json.dumps({"rows": "555\n555-0123 and 123\n45-6789"})
    assert Shield().mask(source).text == source


def test_an_account_name_like_an_escape_keeps_its_first_letter_visible():
    # Ambiguous without a parser: CORP\nowak@... reads as a line break. The
    # text still restores exactly.
    shield = Shield()
    source = r"CORP\nowak@example.com"
    masked = shield.mask(source).text
    assert masked == r"CORP\n[EMAIL_1]"
    assert shield.restore(masked).text == source


def test_separated_keeps_every_offset():
    text = 'a\\n1 \\\\t2 \\u00a03 \x1b[0m4 %205 \\"6 \\d7 \\u01428'
    view = separated(text, percent=True)
    assert len(view) == len(text)
    assert [view.index(d) for d in "12345678"] == [text.index(d) for d in "12345678"]
    assert '\\"6 \\d7 \\u01428' in view  # not separators
    assert separated("plain text") == "plain text"


def test_long_runs_of_backslashes_stay_fast():
    start = time.perf_counter()
    separated("\\" * 200_000)
    separated("\\e" * 100_000)
    assert time.perf_counter() - start < 1


def test_gateways_mask_a_json_file_read_by_a_tool():
    text = json.dumps({"log": "".join(f"{v}\n" for v in VALUES.values())})
    body = {
        "model": "claude-haiku-4-5",
        "max_tokens": 10,
        "messages": [
            {
                "role": "assistant",
                "content": [
                    {"type": "tool_use", "id": "toolu_1", "name": "Read", "input": {}}
                ],
            },
            {
                "role": "user",
                "content": [
                    {"type": "tool_result", "tool_use_id": "toolu_1", "content": text}
                ],
            },
        ],
    }
    sent = json.dumps(RequestMasker(Shield(), MemoryLedger()).mask(body))
    assert not [value for value in VALUES.values() if value in sent]

    output = {"type": "function_call_output", "call_id": "call_1", "output": text}
    codex = {"model": "gpt-5", "input": [output], "store": False}
    sent = json.dumps(ResponsesRequestMasker(Shield(), MemoryLedger()).mask(codex))
    assert not [value for value in VALUES.values() if value in sent]
