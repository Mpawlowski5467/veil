# Python guide

[Back to the README](../README.md)

Detailed examples for the Python library, including detection rules, normalization, streaming, storage, and custom detectors. Start with the [Python quickstart](../README.md#use-veil-in-python) if you are new to Veil.

The examples use the following import:

```python
from veil import Shield
```

## What gets detected

| Type | Matched | Not matched |
| --- | --- | --- |
| `EMAIL` | `jan.n@example.com`, `first.last+tag@sub.example.co.uk`, `sean.o'brien@example.com`, `łucja@example.com` | `user@localhost`, `name@example` |
| `PHONE` | `555-123-4567`, `(555) 123-4567`, `+1 555 123 4567`, `555-123-4567 ext. 89`, `+44 20 7946 0958`, `(+48) 123 456 789` | `5551234567` (no separators), `601 234 567` (no `+` country code), `2024-01-15` |
| `IPV4` | `192.168.0.1`, `10.0.0.1` in `10.0.0.1:8080` | `256.1.1.1`, `192.168.01.1`, `1.2.3.4.5` |
| `IPV6` | `2001:db8::1`, `fe80::1ff:fe23:4567:890a`, `::ffff:192.0.2.1`, `[IPv6:2001:db8::1]`, `2001:db8::1` in `2001:db8::1:54321` | `::1` (loopback), `12:30:45`, `std::vector`, `a[1::2]` |
| `CREDIT_CARD` | `4111 1111 1111 1111`, `5555-5555-5555-4444`, `378282246310005` | digit runs that fail the Luhn check, lack a card network's prefix or length, or aren't in a printed card layout |
| `IBAN` | `DE89 3704 0044 0532 0130 00`, `GB82WEST12345698765432` | text that isn't laid out like an IBAN, uses a country code that doesn't issue IBANs, or fails the mod-97 checksum |
| `SSN` | `123-45-6789`, `SSN: 123456789`, `Social Security number: 123 45 6789` | `000-12-3456`, `666-12-3456`, unlabelled `123456789` or `123 45 6789`, dates, mixed separators |

Phone numbers outside North America need a leading `+` and country code. That keeps order numbers, IDs, and amounts from being masked as phones. Numbers and addresses are also found inside Chinese, Japanese, and Korean text, where there are no spaces around them.

### US Social Security numbers

SSNs use ASCII digits in three groups of 3, 2, and 4. Hyphenated numbers are
detected without a label, using two identical ASCII hyphens, non-breaking
hyphens (U+2011), or en dashes (U+2013). Compact numbers or groups separated by
one identical space (ordinary, no-break, thin, or narrow no-break) require a
case-insensitive `SSN`, `Social Security`, or `Social Security number` label on
the same line. An optional `:`, `=`, or `#` may follow the label. Labels stay
visible; only the number becomes `[SSN_1]`.

Areas `000`, `666`, and `900`–`999`, group `00`, and serial `0000` are rejected.
This checks format and impossible ranges, not whether a number was issued.
SSN-shaped order numbers can still match. Numbers embedded in longer digit runs
or glued to ASCII letters are rejected. Dots, newlines, mixed separators, and
non-ASCII digits are unsupported. A label in another JSON field does not supply
context to a number masked as a separate text value.

Existing custom `SSN` patterns replace both built-in rules, including patterns
that intentionally mask invalid demo numbers such as `000-12-3456`. Registered
exact values can cover additional formats. SSN spellings stay separate even with
`normalize=True`; restoring preserves each spelling exactly.

## Custom patterns

```python
>>> shield = Shield(custom_patterns={"ORDER": r"#\d{5}"})
>>> shield.mask("Where is order #12345? Ask jan.n@example.com").text
'Where is order [ORDER_1]? Ask [EMAIL_1]'
```

A custom pattern with a built-in name (`"EMAIL"`, `"PHONE"`, `"IPV4"`) replaces that built-in. Type names use upper-case letters, digits, and underscores, and start with a letter.

Python's `\b` treats underscores and Chinese, Japanese, and Korean characters as word characters, so `r"\bEMP\d{6}\b"` won't match `_EMP123456_` or `ID是EMP123456`. To reject only glued ASCII letters and digits, use `r"(?<![A-Za-z0-9])EMP\d{6}(?![A-Za-z0-9])"`.

## Names and other values patterns can't find

Register the exact values you know:

```python
>>> shield = Shield()
>>> shield.add_entity("Anna Kowalska", "PERSON")
>>> shield.add_entity("Jan", "PERSON")
>>> shield.mask("Anna Kowalska and Jan meet in January.").text
'[PERSON_1] and [PERSON_2] meet in January.'
```

Registered values match exactly and case-sensitively, but never inside a longer word: `"Jan"` does not mask the start of `"January"`. In scripts written without spaces (Chinese, Japanese, Thai, ...), where word boundaries aren't visible, a registered value matches wherever it appears. When matches overlap, the longest one wins. On a tie, a registered value beats a pattern match. If the match that lost sticks out past the winner, the two are masked together as one placeholder of the winner's type, so no part of either stays visible:

```python
>>> shield = Shield(detectors=[])
>>> shield.add_entity("Anna Maria", "PERSON")
>>> shield.add_entity("Maria Kowalska", "PERSON")
>>> shield.mask("Present: Anna Maria Kowalska").text
'Present: [PERSON_1]'
```

## Multi-turn conversations

Within one `Shield`, a value keeps its placeholder across every `mask()` call. Use one `Shield` per conversation.

```python
>>> shield = Shield()
>>> shield.mask("Reach me at jan.n@example.com").text
'Reach me at [EMAIL_1]'
>>> shield.mask("Or anna.k@example.com, cc jan.n@example.com").text
'Or [EMAIL_2], cc [EMAIL_1]'
>>> shield.reset()  # new conversation: forget mappings, restart numbering
>>> shield.mask("anna.k@example.com").text
'[EMAIL_1]'
```

`reset()` keeps registered entities and custom patterns.

## Keeping mappings between runs

A `Shield` keeps its mappings in memory, so they are gone when the process exits. To keep them, and to share them between processes (a web server's workers, or one Claude Code hook call after another), give it an `SQLiteVault`:

```python
>>> from datetime import timedelta
>>> from veil import SQLiteVault
>>> shield = Shield(vault=SQLiteVault("conversations.db", session="chat-42"))
>>> shield.mask("Email jan.n@example.com about the invoice.").text
'Email [EMAIL_1] about the invoice.'
>>> later = Shield(vault=SQLiteVault("conversations.db", session="chat-42"))
>>> later.restore("I emailed [EMAIL_1].").text  # a new Shield, maybe a new process
'I emailed jan.n@example.com.'
>>> later.vault.purge(timedelta(days=30))  # delete sessions unused for 30 days
0
```

One file holds any number of sessions, each with its own placeholders; `reset()` clears only its own. Processes and threads can use the same file at once: a value always gets one placeholder, and a number is never handed out twice. The leak check keeps knowing the spellings and merged matches it has seen, across `Shield`s and processes. With `normalize=True`, two spellings of a new value masked at the same moment by two processes can still get two placeholders; each restores correctly.

The vault holds mappings, not settings: build every `Shield` with the same `custom_patterns` and `detectors`, and call `add_entity` again for the same names, or a new `Shield` won't mask them (the leak check still warns). A copy of an `SQLiteVault` (pickled, or with `copy.deepcopy`) opens the same file and session, so it shares the data.

The file holds the real values in plain text. veil creates it readable by its owner only and overwrites values when they are deleted; keep it on an encrypted disk, and `purge` old sessions. It uses SQLite's write-ahead log, which needs a local disk (not a network share).

## One placeholder however a value is written

By default, values are matched exactly, so `(555) 555-0123` and `555.555.0123` get two placeholders. Pass `normalize=True` to give every spelling of the same value one placeholder:

```python
>>> shield = Shield(normalize=True)
>>> shield.mask("Call (555) 555-0123 or 555.555.0123, or mail Jan.N@Example.com.").text
'Call [PHONE_1] or [PHONE_1], or mail [EMAIL_1].'
>>> shield.mask("New address: jan.n@example.com").text
'New address: [EMAIL_1]'
>>> shield.restore("I called [PHONE_1] and wrote to [EMAIL_1].").text
'I called (555) 555-0123 and wrote to Jan.N@Example.com.'
```

`restore()` writes each value the way it was first seen. What counts as the same value:

| Type | Shares a placeholder | Stays apart |
| --- | --- | --- |
| `EMAIL` | Different letter case | Plus tags and dots (`jan+news@`, `j.an@`), anything glued before the address (`ADMIN_EMAIL=`) |
| `PHONE` | Separators and brackets, a `+1` or `1` before a North American number, an explicit `(0)` trunk prefix (`+44 (0)20 ...`) | A different extension, a trunk `0` without brackets (`+44 020 ...`), a label captured with the number (`Tel: ...`) |
| `IPV6` | Upper or lower case, zeros written out or compressed | |
| `CREDIT_CARD` | Spaces and dashes between the groups | |
| `IBAN` | Spaces between the groups, letter case | |

Values of different types never share a placeholder, and names, IPv4 addresses, and custom types are always matched exactly. Each `MaskedEntity` still holds the text as it was written, so several entities can share a placeholder with different values.

## When the model rewrites a placeholder

Models sometimes change a placeholder's case or spacing, or use CJK or Markdown-escaped brackets. `restore()` still finds these, and lists each one in `repaired`:

```python
>>> shield = Shield()
>>> shield.add_entity("Jan Nowak", "PERSON")
>>> shield.mask("Write to Jan Nowak").text
'Write to [PERSON_1]'
>>> result = shield.restore("Dear [person 1], and 【PERSON_1】 again")
>>> result.text
'Dear Jan Nowak, and Jan Nowak again'
>>> [(r.written, r.placeholder) for r in result.repaired]
[('[person 1]', '[PERSON_1]'), ('【PERSON_1】', '[PERSON_1]')]
```

A rewritten form is only restored if it is in brackets and its normalized form (`[PERSON_1]`) is in the vault, so bracketed text like `[Figure 2]` is left alone. A rewritten form right after a word or a closing bracket, like the code subscript `scores[email1]`, is left alone too. To turn this off, use `Shield(tolerant_restore=False)`.

## Streaming replies

When a reply streams in, a placeholder can be split across chunks (`"[EMA"`, `"IL_1]"`). `restore_stream()` restores the chunks as they arrive, holding back only text that could still turn out to be a placeholder:

```python
>>> shield = Shield()
>>> shield.mask("Email jan.n@example.com").text
'Email [EMAIL_1]'
>>> chunks = ["I emailed [EMA", "IL_1] and ", "will follow up."]
>>> list(shield.restore_stream(chunks))
['I emailed ', 'jan.n@example.com and ', 'will follow up.']
```

Joined, the pieces are exactly what `restore()` gives for the whole reply, however it was split. Nothing but a possible placeholder is delayed: text from a bracket onward that could still become one, always under 76 characters. A Markdown link or an array index goes straight through. When the chunks come from callbacks rather than an iterable, use `shield.stream_restorer()`: call `feed(chunk)` for each chunk and send on what it returns, then `finish()` at the end, and `result()` for the count, warnings, and repairs.

## Wrap a model call

For a synchronous function that takes a string and returns a string:

```python
from veil import Shield

shield = Shield(redact_warnings=True)
shield.add_entity("Jan Nowak", "PERSON")


def call_model(prompt: str) -> str:
    # Replace this stand-in with your provider's SDK call.
    assert prompt == "Email [PERSON_1] at [EMAIL_1]."
    return "Hi [PERSON_1], following up on the invoice..."


safe_model = shield.wrap(call_model, strict=True)
assert safe_model("Email Jan Nowak at jan.n@example.com.") == (
    "Hi Jan Nowak, following up on the invoice..."
)
```

With `strict=True`, masking warnings raise `ShieldError` before the model is
called. Restoration warnings raise after the reply arrives. This catches
reported problems; it cannot catch sensitive information the detectors never
recognize.

`wrap()` handles only a synchronous call with one string in and one string out. For
anything else, call `mask()` before sending and `restore()` on the reply, as below.

## Async calls and streams

```python
import asyncio

from veil import Shield, ShieldError

shield = Shield(redact_warnings=True)
shield.add_entity("Jan Nowak", "PERSON")


async def call_model(prompt: str) -> str:
    # Replace this stand-in with your provider's async SDK call.
    assert prompt == "Email [PERSON_1] at [EMAIL_1]."
    return "Hi [PERSON_1], following up on the invoice..."


async def ask(prompt: str) -> str:
    masked = shield.mask(prompt)
    if masked.warnings:
        raise ShieldError("mask", masked.warnings)  # nothing has been sent
    reply = shield.restore(await call_model(masked.text))
    if reply.warnings:
        raise ShieldError("restore", reply.warnings)
    return reply.text


assert asyncio.run(ask("Email Jan Nowak at jan.n@example.com.")) == (
    "Hi Jan Nowak, following up on the invoice..."
)
```

An async stream arrives in chunks that can split a placeholder, so pass each chunk
through one `stream_restorer()`:

```python
async def stream_model(prompt: str):
    for chunk in ("Hi [PER", "SON_1], I wrote to [EMA", "IL_1]."):
        yield chunk


async def ask_streaming(prompt: str):
    masked = shield.mask(prompt)
    if masked.warnings:
        raise ShieldError("mask", masked.warnings)
    restorer = shield.stream_restorer()
    async for chunk in stream_model(masked.text):
        if text := restorer.feed(chunk):
            yield text
    if text := restorer.finish():
        yield text
    # Now restorer.result().warnings lists any unknown placeholders.


async def collect() -> str:
    return "".join([text async for text in ask_streaming("Email jan.n@example.com.")])


assert asyncio.run(collect()) == "Hi Jan Nowak, I wrote to jan.n@example.com."
```

Use a separate `Shield` for each conversation, also when several run at once. If
threads or processes share one, give it an [`SQLiteVault`](#keeping-mappings-between-runs).

## Message lists

Mask the text of **every** message you send, including the system prompt, earlier
replies, and tool results. One `Shield` gives a value the same placeholder in all of
them:

```python
messages = [
    {"role": "system", "content": "You help Jan Nowak with invoices."},
    {"role": "user", "content": "Write to anna.k@example.com."},
    {"role": "assistant", "content": "Done: I wrote to anna.k@example.com."},
    {"role": "user", "content": "Thanks! Sign it from Jan Nowak."},
]


def mask_messages(messages: list[dict[str, str]]) -> list[dict[str, str]]:
    safe = []
    for message in messages:
        masked = shield.mask(message["content"])
        if masked.warnings:
            raise ShieldError("mask", masked.warnings)
        safe.append({**message, "content": masked.text})
    return safe


assert [message["content"] for message in mask_messages(messages)] == [
    "You help [PERSON_1] with invoices.",
    "Write to [EMAIL_2].",
    "Done: I wrote to [EMAIL_2].",
    "Thanks! Sign it from [PERSON_1].",
]
```

Text can also be elsewhere in a request, such as tool definitions, tool arguments,
and lists of content parts. Nothing masks what you do not pass to `mask()`. Images
and files are not masked.

## JSON and tool arguments

Do not call `restore()` on JSON text. A restored value that contains a quote or a line
break would make the JSON invalid. Parse it first, then restore each string:

```python
import json

shield.add_entity('Ada "Q" Quill', "PERSON")
masked = shield.mask('Invite Ada "Q" Quill.').text
assert masked == "Invite [PERSON_2]."
arguments = '{"to": "[PERSON_2]", "notify": ["[EMAIL_1]"], "days": 3}'  # from the model


def restore_json(value):
    if isinstance(value, str):
        return shield.restore(value, tolerant=False).text
    if isinstance(value, list):
        return [restore_json(item) for item in value]
    if isinstance(value, dict):
        return {restore_json(key): restore_json(item) for key, item in value.items()}
    return value


assert restore_json(json.loads(arguments)) == {
    "to": 'Ada "Q" Quill',
    "notify": ["jan.n@example.com"],
    "days": 3,
}
```

`tolerant=False` restores only exact placeholders, which is safer for text a program
will act on. To mask JSON, do the same in reverse: parse it, mask each string, and
write it again. Values that are JSON numbers are not strings, so convert those that
are private to strings first.

## Warnings

veil reports problems instead of raising:

- **`mask()`** runs a leak check. If a known value (anything masked earlier or detected now) still appears in the masked text, it adds a warning. It also warns when the input already contains text that `restore()` would treat as a placeholder: an exact one such as `[PERSON_1]`, or a rewritten form such as `[Person 1]` of a type in use.
- **`restore()`** leaves unknown placeholders (well-formed, but not in the vault) unchanged and lists them.

```python
>>> shield = Shield()
>>> shield.restore("Hi [PERSON_7]").warnings
['Unknown placeholder [PERSON_7] was left unchanged.']
```

`wrap()` emits these warnings through Python's `warnings` module as `ShieldWarning`. To fail closed instead, pass `strict=True`. If masking warns, `wrap()` raises `ShieldError` and never calls the model. If restoring the reply warns, it raises instead of returning a partly restored reply:

```python
from veil import Shield, ShieldError

shield = Shield()
shield.mask("Call 555-123-4567")
safe_llm = shield.wrap(lambda prompt: "ok", strict=True)
try:
    safe_llm("Call 555-123-4567-2")  # the known number would reach the model
except ShieldError as error:
    assert error.stage == "mask"
```

By default, leak warnings quote the value that leaked. To log them safely, create the shield with `Shield(redact_warnings=True)`. Warnings then give only the type, placeholder, and length:

```python
>>> shield = Shield(redact_warnings=True)
>>> shield.mask("Call 555-123-4567").text
'Call [PHONE_1]'
>>> shield.mask("Call 555-123-4567-2").warnings
['Leak check: a known PHONE value ([PHONE_1]) still appears in the masked text.']
```

## Text that already looks like a placeholder

A document can contain placeholder-shaped text of its own, like a template with `[EMAIL_1]` in it. Left as it is, it would come back from the model as a real placeholder, and `restore()` would put a real value there. Add a `LiteralPlaceholderDetector` to mask such text too. It gets a placeholder of its own and restores to exactly what was written:

```python
>>> from veil import LiteralPlaceholderDetector, RegexDetector
>>> shield = Shield(detectors=[LiteralPlaceholderDetector({"EMAIL"}), RegexDetector()])
>>> masked = shield.mask("Template: Dear [EMAIL_1]. Sent by jan.n@example.com.").text
>>> masked
'Template: Dear [LITERAL_1]. Sent by [EMAIL_1].'
>>> shield.restore(masked).text
'Template: Dear [EMAIL_1]. Sent by jan.n@example.com.'
```

Give it the types that matter, so code like `row[COL_1]` is left alone (or `None` for every type). Keep the set the same for the whole conversation, so the same text always masks the same way.

When the restored text will be written somewhere, not just read, such as a tool call's arguments, restore only exact placeholders: `shield.restore(text, tolerant=False)`. A rewritten form like `[Email 1]` in such text is then left as it is.

## Plugging in your own parts

Detectors and vaults are protocols. Any object with `detect(text) -> list[Span]` is a detector, and anything that implements the `Vault` methods can replace `MemoryVault`.

```python
import re

from veil import RegexDetector, Shield, Span


class TicketDetector:
    def detect(self, text: str) -> list[Span]:
        return [
            Span(m.start(), m.end(), m.group(0), "TICKET", source="tickets")
            for m in re.finditer(r"\bTKT-\d+\b", text)
        ]


shield = Shield(detectors=[TicketDetector(), RegexDetector()])
assert shield.mask("TKT-42 from jan.n@example.com").text == "[TICKET_1] from [EMAIL_1]"
```

Registered entities (`add_entity`) are always detected, whichever detectors you pass.

## Limitations

- **Regex detection is not exhaustive.** Anything outside the formats above is missed. That includes national phone numbers without `+`, obfuscated addresses (`jan at example dot com`), card numbers split across lines or in unusual groupings, IPv4 addresses with a port or a zero-padded octet (`198.51.100.123.2222`, `010.000.100.123`), non-ASCII domain names (punycode `xn--` works), values split across lines, and addresses containing `?`, `*`, `` ` ``, `{`, `|`, or `}` (only the part after that character is masked). Some non-PII gets masked too: version strings like `1.2.3.4` look like IPv4 addresses, `icon@2x.png` looks like an email, and about one in ten runs of 13-19 digits with a card network's prefix passes the Luhn check (a list of four-digit IDs, a long order number). Don't make veil your only safeguard for regulated data.
- **Text glued to an email address can be masked with it.** Characters like `=`, `&`, and `/` can be part of an address (bounce addresses use `=`), so `ADMIN_EMAIL=jan@example.com` becomes a single `[EMAIL_1]`. Chinese or Japanese written right before an address (`連絡先はjan@example.com`) is masked with it too, because CJK characters can be part of an address as well. Add a space or quotes (`ADMIN_EMAIL="jan@example.com"`) to keep the text before it visible.
- **A backslash before a letter can read as an escape.** In the raw text of a JSON file, `\n`, `\r`, and `\t` are separators, so the value after them is found without that letter. An account written `CORP\nowak@example.com` in plain text looks the same: it becomes `CORP\n[EMAIL_1]`, which leaves the `n` visible and still restores exactly. Register such a name to mask it whole.
- **A decimal comma can make a card number.** `7,4111111111111111` is masked after the comma, because CSV files write a card in the next column like that. A decimal with a comma whose digits pass every card check is masked too.
- **Overlapping matches are masked as one placeholder.** With `"Anna Kowalska"` registered, `Owner: Anna Kowalska/anna.k@example.com` becomes `Owner: [EMAIL_1]`: the `/` makes `Kowalska/anna.k@example.com` an address that overlaps the name. The model sees one placeholder where there were two values, and a reply that uses it restores both. The name, seen alone later, gets a placeholder of its own.
- **Names are not detected by default.** Register them, or add a [`LocalNameDetector`](local-names.md) with a local spaCy model, which can miss or mislabel names. Only the exact strings you register are masked, so `"Jan Nowak"` does not cover `"Nowak"`, `"JAN NOWAK"`, or inflected forms like `"Janem Nowakiem"`. Register each form you expect.
- **Values are matched exactly unless you opt in.** Without `normalize=True`, `(555) 123-4567` and `555-123-4567` get different placeholders, and so do `Jan.N@Example.com` and `jan.n@example.com`. With it, `restore()` writes the first spelling seen, so a reply can come back spelled differently from the prompt. Names, IPv4 addresses, and custom types are never normalized. Upper-case letters merge with their lower-case forms by Python's `str.lower()` (`I` with `i`, `Σ` with `σ`), and so do characters that Unicode treats as the same (NFC).
- **The model must keep the brackets.** Rewritten forms like `[person 1]` are restored, but a placeholder without its brackets (`PERSON_1`, `(PERSON_1)`) is not.
- **`MemoryVault` lives in memory and isn't thread-safe.** Its mappings last as long as the `Shield`. Use `SQLiteVault` to keep them between runs, or to share them between threads and processes. `MemoryVault` and `SQLiteVault` also remember, for the leak check, the spellings merged by `normalize=True` and the matches inside a merged placeholder; with a vault of your own, each `Shield` remembers them separately.
- **Search patterns hold parts of values.** To search for many values at once, veil compiles regular expressions that contain up to 64 characters of them, and Python's `re` module may keep those in its cache after `reset()`. Call `re.purge()` if that matters.
- **A large vault adds to every call.** `mask()` takes about linear time in the length of the input, but every stored value is looked at on every call: about 10 ms per call at 100,000 values. A new `Shield(normalize=True)` on a large existing vault also works out the key of each stored value on its first lookup, about 2-3 µs per value. Text in which thousands of overlapping matches merge is checked one known value at a time, as all text was in v0.2.
- **Placeholders reveal types and counts.** The model can tell there are two people and one email address. Surrounding context may still reveal who they are.
- **International numbers can take in digits that follow them.** When it's unclear where a number ends, veil masks too much rather than too little. In `+44 20 7946 0958 24 hours`, the separate ` 24` is masked with the number. In `+48 123 456 789 2024-01-15`, the `2024` of the date is masked with it. The model doesn't see those digits, but restoring still returns the exact original text. A short group glued to a word, such as `24h` or `9am`, is recognised and left out.
