"""The pass that replaces known values wherever a request still holds them."""

import json
import random
import re
import time

import pytest

from veil import MemoryVault, Shield
from veil.gateway import MemoryLedger, RequestMasker
from veil.gateway.request import _KnownValues

VALUES = ["Jan Nowak", "nowak", "ada@example.com", "ada", 'Ada "Q" Quill', "a\\b"]
VALUES += ["555-0123", "aaa", "aaaa", "x\ny", "🦊 fox", "PERSON", "_1]", "Zoë"]


def one_pattern(vault, registered, text):
    """What the pass does, written the short and slow way."""
    types = {**registered}
    for placeholder, value in vault.items():
        types.setdefault(value, placeholder[1:].rpartition("_")[0])
    spelled = {}
    for value in types:
        for ascii_only in (True, False):
            spelled[json.dumps(value, ensure_ascii=ascii_only)[1:-1]] = value
        spelled[value] = value
    longest = sorted(spelled, key=len, reverse=True)
    pattern = "|".join([r"(\[[A-Z][A-Z0-9_]*_[0-9]+\])", *map(re.escape, longest)])

    def replace(match):
        if match[1] or not match[0]:
            return match[0]
        value = spelled[match[0]]
        return vault.get_or_create(value, types[value])

    return re.sub(pattern, replace, text)


@pytest.mark.parametrize("seed", range(40))
def test_the_same_result_as_one_large_pattern(seed):
    rng = random.Random(seed)
    registered = dict.fromkeys(rng.sample(VALUES, 3), "PERSON")
    fast, slow = MemoryVault(), MemoryVault()
    known = _KnownValues(fast, registered)
    for step in range(25):
        if step == 15:
            fast.clear()
            slow.clear()
        for _ in range(rng.choice([0, 1, 8])):
            value = rng.choice([*VALUES, f"val{rng.randint(0, 40)}x"])
            for vault in (fast, slow):
                vault.get_or_create(value, "EMAIL")
        pieces = [*VALUES, " ", ".", "_", "[EMAIL_1]", json.dumps(rng.choice(VALUES))]
        pieces += [f"val{i}x" for i in range(40)]
        text = "".join(rng.choices(pieces, k=rng.randint(0, 12)))
        assert known.mask(text) == one_pattern(slow, registered, text)


def test_a_value_the_vault_forgot_is_not_masked_again():
    vault = MemoryVault()
    known = _KnownValues(vault, {})
    vault.get_or_create("ada@example.com", "EMAIL")
    assert known.mask("to ada@example.com") == "to [EMAIL_1]"
    vault.clear()
    vault.get_or_create("jan@example.com", "EMAIL")
    vault.get_or_create("eve@example.com", "EMAIL")
    assert known.mask("ada@example.com, eve@example.com") == (
        "ada@example.com, [EMAIL_2]"
    )


def test_later_turns_stay_fast_with_many_values():
    people = [f"{a}{b}ne{i}" for i, (a, b) in enumerate(_letters(3_000))]
    text = "\n".join(f"{name}@example.com" for name in people)
    filler = "def run(value): return value + 1\n" * 9_000
    messages = [{"role": "user", "content": f"{text}\n{filler}"}]
    masker = RequestMasker(Shield(), MemoryLedger())
    masker.mask({"messages": messages})
    messages.append({"role": "user", "content": "Next."})
    start = time.process_time()
    sent = masker.mask({"messages": messages})
    # 0.03 s. One pattern of every value took 2.6 s.
    assert time.process_time() - start < 1
    assert "@example.com" not in json.dumps(sent)


def _letters(count):
    alphabet = "abcdefghijklmnopqrstuvwxyz"
    return [(alphabet[i % 26], alphabet[i // 26 % 26]) for i in range(count)]
