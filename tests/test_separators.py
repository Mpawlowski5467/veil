"""Values next to separators that are spelled as escapes, as in a JSON file."""

import json
import time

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
