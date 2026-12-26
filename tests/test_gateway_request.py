"""Masking Messages API requests: every field has a rule, unknown ones are refused."""

import base64
import copy
import json

import pytest

import gateway_bodies
from veil import LiteralPlaceholderDetector, MemoryVault, RegexDetector, Shield
from veil.gateway import (
    DEFAULT_NOTE,
    WITHHELD_LINE,
    MemoryLedger,
    RequestMasker,
    UnsupportedRequestError,
    restore_message,
)
from veil.gateway.ledger import canonical

EMAIL = "jane.doe@example.com"
# A fictional note, base64-encoded as a file would be.
BASE64_NOTE = base64.b64encode(b"Name: Jan Nowak, jane.doe@example.com").decode()
ACCOUNT = "account.owner@example.com"
NAME = "Jan Nowak"
BILLING = "x-anthropic-billing-header: cc_version=2.1.99.146; cc_entrypoint=cli"


def make_shield():
    shield = Shield(
        detectors=[
            LiteralPlaceholderDetector({"EMAIL", "PHONE", "PERSON"}),
            RegexDetector(),
        ],
        vault=MemoryVault(),
        redact_warnings=True,
    )
    shield.add_entity(NAME, "PERSON")
    return shield


def make_masker(**kwargs):
    shield = make_shield()
    ledger = MemoryLedger()
    return RequestMasker(shield, ledger, **kwargs), shield, ledger


def tool_use_body(tool_input):
    block = {"type": "tool_use", "id": "toolu_7", "name": "Lookup", "input": tool_input}
    return {"messages": [{"role": "assistant", "content": [block]}]}


def masked_input(masker, tool_input):
    return masker.mask(tool_use_body(tool_input))["messages"][0]["content"][0]["input"]


def claude_code_body():
    """A request shaped like Claude Code's (see tests/gateway_payloads)."""
    return {
        "model": "claude-haiku-4-5-20251001",
        "max_tokens": 32000,
        "stream": True,
        "metadata": {"user_id": json.dumps({"session_id": "s-1", "device_id": "d"})},
        "thinking": {"type": "adaptive"},
        "context_management": {
            "edits": [{"type": "clear_thinking_20251015", "keep": "all"}]
        },
        "tools": [
            {
                "name": "Read",
                "description": "Reads a file, e.g. ada.q@example.com.txt",
                "input_schema": {
                    "type": "object",
                    "properties": {"file_path": {"type": "string"}},
                },
            }
        ],
        "system": [
            {"type": "text", "text": BILLING},
            {
                "type": "text",
                "text": f"You are a helpful agent. The user is {ACCOUNT}.",
                "cache_control": {"type": "ephemeral", "ttl": "1h"},
            },
        ],
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": f"<system-reminder>{ACCOUNT}</system-reminder>",
                    },
                    {"type": "text", "text": f"Email {NAME} at {EMAIL} please."},
                ],
            },
            {
                "role": "assistant",
                "content": [
                    {
                        "type": "thinking",
                        "thinking": "The user wants [EMAIL_2].",
                        "signature": "sig==",
                    },
                    {"type": "redacted_thinking", "data": "opaque"},
                    {"type": "text", "text": f"I'll read the notes for {NAME}."},
                    {
                        "type": "tool_use",
                        "id": "toolu_01",
                        "name": "Read",
                        "input": {
                            "file_path": "/work/notes.txt",
                            "note": f"for {EMAIL}",
                            "limit": 5,
                        },
                        "caller": {"type": "direct"},
                    },
                ],
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": "toolu_01",
                        "content": f"Exit code 1\nName: {NAME}\nEmail: {EMAIL}",
                        "is_error": True,
                    },
                    {
                        "type": "tool_result",
                        "tool_use_id": "toolu_02",
                        "content": [
                            {"type": "text", "text": f"Card for {NAME}"},
                            {
                                "type": "image",
                                "source": {
                                    "type": "base64",
                                    "media_type": "image/png",
                                    "data": "iVBOR",
                                },
                            },
                            {
                                "type": "document",
                                "source": {
                                    "type": "base64",
                                    "media_type": "application/pdf",
                                    "data": "JVBER",
                                },
                            },
                        ],
                    },
                ],
            },
            {"role": "system", "content": f"Reminder: {EMAIL} is the contact."},
        ],
    }


class TestMasking:
    def test_every_text_the_model_reads_is_masked(self):
        masker, _, _ = make_masker(note=None)
        out = json.dumps(masker.mask(claude_code_body())["messages"])
        for value in (EMAIL, ACCOUNT, NAME):
            assert value not in out, value
        assert "[EMAIL_2]" in out
        assert "[PERSON_1]" in out

    def test_system_text_is_masked_but_the_billing_header_is_not(self):
        masker, _, _ = make_masker(note=None)
        system = masker.mask(claude_code_body(), client_version="2.1.99")["system"]
        # Kept as the client's version; its hash matches no prompt: left out.
        assert system[0] == {
            "type": "text",
            "text": "x-anthropic-billing-header: cc_version=2.1.99; cc_entrypoint=cli",
        }
        assert system[1]["text"] == "You are a helpful agent. The user is [EMAIL_1]."
        assert system[1]["cache_control"] == {"type": "ephemeral", "ttl": "1h"}

    def test_settings_tools_and_media_pass_unchanged(self):
        masker, _, _ = make_masker(note=None)
        body = claude_code_body()
        out = masker.mask(body)
        for key in (
            "model",
            "max_tokens",
            "stream",
            "metadata",
            "thinking",
            "context_management",
            "tools",
        ):
            assert out[key] == body[key]
        nested = out["messages"][2]["content"][1]["content"]
        assert nested[1] == body["messages"][2]["content"][1]["content"][1]
        assert nested[2] == body["messages"][2]["content"][1]["content"][2]

    def test_signed_thinking_is_sent_exactly_as_written(self):
        masker, _, _ = make_masker(note=None)
        body = claude_code_body()
        blocks = masker.mask(body)["messages"][1]["content"]
        assert blocks[0] == body["messages"][1]["content"][0]
        assert blocks[1] == {"type": "redacted_thinking", "data": "opaque"}

    def test_tool_inputs_and_results_are_masked(self):
        masker, _, _ = make_masker(note=None)
        messages = masker.mask(claude_code_body())["messages"]
        tool_use = messages[1]["content"][3]
        assert tool_use["input"] == {
            "file_path": "/work/notes.txt",
            "note": "for [EMAIL_2]",
            "limit": 5,
        }
        assert tool_use["caller"] == {"type": "direct"}
        result = messages[2]["content"][0]
        assert result["content"] == "Exit code 1\nName: [PERSON_1]\nEmail: [EMAIL_2]"
        assert result["is_error"] is True
        assert messages[2]["content"][1]["content"][0]["text"] == "Card for [PERSON_1]"
        assert messages[3]["content"] == "Reminder: [EMAIL_2] is the contact."

    def test_the_body_is_not_changed_in_place(self):
        masker, _, _ = make_masker()
        body = claude_code_body()
        before = copy.deepcopy(body)
        masker.mask(body)
        assert body == before

    def test_the_same_body_masks_the_same_way(self):
        masker, _, _ = make_masker()
        first = masker.mask(claude_code_body())
        assert masker.mask(claude_code_body()) == first
        # A fresh masker on the same vault gives the same result too.
        shield = masker._shield
        again = RequestMasker(shield, MemoryLedger()).mask(claude_code_body())
        assert again == first

    def test_the_note_names_no_placeholder_that_could_exist(self):
        from veil.placeholders import LOOSE_PLACEHOLDER_RE

        assert LOOSE_PLACEHOLDER_RE.search(DEFAULT_NOTE) is None

    def test_the_note_is_the_last_system_block(self):
        masker, _, _ = make_masker()
        system = masker.mask(claude_code_body())["system"]
        assert system[-1] == {"type": "text", "text": DEFAULT_NOTE}
        assert len(system) == 3
        plain = make_masker()[0].mask({"messages": [], "system": "Hi"})["system"]
        assert plain == [
            {"type": "text", "text": "Hi"},
            {"type": "text", "text": DEFAULT_NOTE},
        ]
        assert make_masker()[0].mask({"messages": []})["system"] == [
            {"type": "text", "text": DEFAULT_NOTE}
        ]

    def test_documents_with_text_are_masked(self):
        masker, _, _ = make_masker(note=None)
        block = {
            "type": "document",
            "title": f"Notes of {NAME}",
            "context": f"From {EMAIL}",
            "source": {
                "type": "text",
                "media_type": "text/plain",
                "data": f"Hi {NAME}",
            },
        }
        out = masker.mask({"messages": [{"role": "user", "content": [block]}]})
        masked = out["messages"][0]["content"][0]
        assert masked["title"] == "Notes of [PERSON_1]"
        assert masked["context"] == "From [EMAIL_1]"
        assert masked["source"]["data"] == "Hi [PERSON_1]"

    def test_stop_sequences_and_safeguards_are_masked(self):
        masker, _, _ = make_masker(note=None)
        out = masker.mask(
            {
                "messages": [],
                "stop_sequences": [f"Bye {NAME}"],
                "safeguards": [
                    {
                        "type": "dangerous_tool_use",
                        "classifier_context": {
                            "user_identity": ACCOUNT,
                            "home_dir": "/Users/example",
                            "v": 1,
                            "rules": {"allow": ["Bash(git:*)"]},
                        },
                    }
                ],
            }
        )
        assert out["stop_sequences"] == ["Bye [PERSON_1]"]
        context = out["safeguards"][0]["classifier_context"]
        assert out["safeguards"][0]["type"] == "dangerous_tool_use"
        assert context["user_identity"] == "[EMAIL_1]"
        assert context["home_dir"] == "/Users/example"
        assert context["v"] == 1
        assert context["rules"] == {"allow": ["Bash(git:*)"]}

    def test_placeholder_like_text_is_masked_as_literal(self):
        masker, shield, _ = make_masker(note=None)
        body = {
            "messages": [{"role": "user", "content": f"Template [EMAIL_1] for {EMAIL}"}]
        }
        out = masker.mask(body)["messages"][0]["content"]
        assert out == "Template [LITERAL_1] for [EMAIL_1]"
        assert shield.restore(out).text == f"Template [EMAIL_1] for {EMAIL}"

    def test_a_known_value_glued_to_text_is_masked_in_place(self):
        masker, shield, _ = make_masker(note=None)
        shield.mask("Call 555-123-4567")  # now a known value
        body = {
            "messages": [{"role": "user", "content": "Keep\nCall 555-123-4567-2\nok"}]
        }
        out = masker.mask(body)["messages"][0]["content"]
        assert out == "Keep\nCall [PHONE_1]-2\nok"

    def test_a_value_across_a_line_break_is_masked(self):
        shield = make_shield()
        address = "ul. Fikcyjna 1\n00-950 Nibylandia"
        shield.add_entity(address, "ADDRESS")
        masker = RequestMasker(
            shield, MemoryLedger(), note=None, registered={address: "ADDRESS"}
        )
        body = {
            "messages": [
                {"role": "user", "content": f"Ship to {address}\nhost=a192.0.2.1"}
            ]
        }
        out = masker.mask(body)["messages"][0]["content"]
        assert "Fikcyjna" not in out
        assert "Nibylandia" not in out

    def test_a_line_that_still_leaks_is_withheld(self, monkeypatch):
        masker, shield, _ = make_masker(note=None)
        shield.mask("Call 555-123-4567")
        # If the known-value pass ever failed, the line is withheld.
        monkeypatch.setattr(masker._known, "mask", lambda text: text)
        body = {
            "messages": [{"role": "user", "content": "Keep\nCall 555-123-4567-2\nok"}]
        }
        out = masker.mask(body)["messages"][0]["content"]
        assert out == f"Keep\n{WITHHELD_LINE}\nok"

    def test_masked_text_is_reused(self):
        masker, shield, _ = make_masker(note=None)
        calls = []
        real_mask = shield.mask
        shield.mask = lambda text: calls.append(text) or real_mask(text)
        body = {"messages": [{"role": "user", "content": f"Hi {NAME}"}]}
        first = masker.mask(body)
        second = masker.mask(body)
        assert first == second
        assert calls == [f"Hi {NAME}"]

    def test_the_memo_drops_old_entries_past_its_limit(self):
        masker, _, _ = make_masker(note=None, memo_limit=50)
        for i in range(20):
            masker.mask({"messages": [{"role": "user", "content": f"text number {i}"}]})
        assert masker._memo._size <= 50


class TestGluedValues:
    """A registered value glued to a word must never go out as it is."""

    def make(self):
        shield = make_shield()
        return RequestMasker(
            shield, MemoryLedger(), note=None, registered={NAME: "PERSON"}
        ), shield

    def test_before_it_was_ever_seen_whole(self):
        masker, _ = self.make()
        body = {"messages": [{"role": "user", "content": f"Rozmawiałem z {NAME}em."}]}
        assert (
            masker.mask(body)["messages"][0]["content"] == "Rozmawiałem z [PERSON_1]em."
        )

    def test_in_a_reply_the_ledger_doesnt_have(self):
        # A fork, a purge, or a reply cut off before it was recorded.
        masker, _ = self.make()
        body = {
            "messages": [
                {
                    "role": "assistant",
                    "content": [{"type": "text", "text": f"Das ist {NAME}s Auto."}],
                }
            ]
        }
        assert (
            masker.mask(body)["messages"][0]["content"][0]["text"]
            == "Das ist [PERSON_1]s Auto."
        )

    def test_in_a_summary_or_a_subagent_report(self):
        masker, _ = self.make()
        body = {
            "messages": [
                {"role": "user", "content": f"Summary: we spoke with {NAME}em."},
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": "t",
                            "content": f"Report: {NAME}s file",
                        }
                    ],
                },
            ]
        }
        out = json.dumps(masker.mask(body))
        assert NAME not in out
        assert "[PERSON_1]em" in out

    def test_in_replayed_text_after_it_was_registered(self):
        ledger = MemoryLedger()
        ledger.record_text("Ada Quill called", "Ada Quill called")  # before registering
        shield = make_shield()
        shield.add_entity("Ada Quill", "PERSON")
        masker = RequestMasker(
            shield, ledger, note=None, registered={"Ada Quill": "PERSON"}
        )
        body = {"messages": [{"role": "assistant", "content": "Ada Quill called"}]}
        assert masker.mask(body)["messages"][0]["content"] == "[PERSON_1] called"

    def test_thinking_that_holds_a_known_value_is_dropped(self):
        masker, _ = self.make()
        thinking = {
            "type": "thinking",
            "thinking": f"{NAME} wants this",
            "signature": "s",
        }
        clean = {
            "type": "thinking",
            "thinking": "[PERSON_1] wants this",
            "signature": "s",
        }
        text = {"type": "text", "text": "ok"}
        body = {
            "messages": [
                {"role": "assistant", "content": [thinking, text]},
                {"role": "assistant", "content": [clean, text]},
            ]
        }
        out = masker.mask(body)["messages"]
        assert out[0]["content"] == [text]
        assert out[1]["content"] == [clean, text]

    def test_short_values_are_left_inside_words(self):
        shield = make_shield()
        shield.add_entity("Al", "PERSON")
        masker = RequestMasker(
            shield, MemoryLedger(), note=None, registered={"Al": "PERSON"}
        )
        body = {"messages": [{"role": "user", "content": "Al asked about Alabama"}]}
        assert (
            masker.mask(body)["messages"][0]["content"]
            == "[PERSON_1] asked about Alabama"
        )


class TestCodeValuesInKnownValues:
    """Code is never stored as a secret, and one-word secrets match whole words."""

    def masked(self, *contents, vault=None, registered=None):
        shield = Shield(vault=vault if vault is not None else MemoryVault())
        masker = RequestMasker(shield, MemoryLedger(), note=None, registered=registered)
        roles = ("user", "assistant")
        body = {
            "messages": [
                {"role": roles[index % 2], "content": content}
                for index, content in enumerate(contents)
            ]
        }
        return [m["content"] for m in masker.mask(body)["messages"]], shield

    def test_code_goes_out_as_it_is_and_is_not_stored(self):
        first = (
            "pub struct Config { pub api_key: String }\n"
            "client = Client(api_key=api_key, password=password)\n"
            "    POSTGRES_PASSWORD: postgres"
        )
        second = (
            "fn name() -> String { ToString::to_string(&x) }\n"
            "hash_password(password)\n"
            "image: postgres:16 at postgresql://db.example.com/app\n"
            "I use the postgres image"
        )
        out, shield = self.masked(first, "ok", second)
        assert out == [first, "ok", second]
        assert len(shield.vault) == 0

    def test_a_one_word_secret_is_masked_only_as_a_whole_word(self):
        out, _ = self.masked(
            'POSTGRES_PASSWORD: "postgres"\nPASSWORD=letmein',
            "ok",
            "url postgresql://db.example.com, image postgres:16, letmein_old, "
            "use letmein.",
        )
        assert out[2] == (
            "url postgresql://db.example.com, image [PASSWORD_1]:16, letmein_old, "
            "use [PASSWORD_2]."
        )

    def test_code_stored_by_an_older_version_is_left_readable(self):
        vault = MemoryVault()
        for value, kind in (
            ("String", "API_KEY"),
            ("api_key", "API_KEY"),
            ("password", "PASSWORD"),
            ("Option", "TOKEN"),
            ("fictional-orchard-42", "API_KEY"),
        ):
            vault.get_or_create(value, kind)
        text = (
            "fn a() -> String { ToString } config.api_key hash_password(password) "
            "Option<u8> key fictional-orchard-42x"
        )
        out, shield = self.masked(text, vault=vault)
        # A value that is not a single word is still masked glued to text.
        assert out == [text.replace("fictional-orchard-42", "[API_KEY_3]")]
        # The stored values still restore exactly.
        assert shield.restore("[API_KEY_1] [PASSWORD_1]").text == "String password"

    def test_a_registered_word_is_still_masked_glued_to_text(self):
        out, _ = self.masked("xQuillbrook", registered={"Quillbrook": "PASSWORD"})
        assert out == ["x[PASSWORD_1]"]

    def test_a_quoted_compound_secret_stays_masked_where_it_reappears(self):
        out, _ = self.masked('PASSWORD="Admin_Password"', "ok", "echo Admin_Password")
        assert out == ['PASSWORD="[PASSWORD_1]"', "ok", "echo [PASSWORD_1]"]


class TestKeysAndTypes:
    """Tool inputs and safeguards are JSON: keys and ``type`` values are data too."""

    def test_keys_and_type_values_in_a_tool_input_are_masked(self):
        masker, _, _ = make_masker(note=None)
        tool_input = {
            "type": EMAIL,
            "filter": {"type": f"{NAME} 555-123-4567", "limit": 5},
            "rows": [{"type": "contact", ACCOUNT: True}],
        }
        masked = masked_input(masker, tool_input)
        # Only the model's own tool call has a "type" the API reads; one
        # inside its input is the tool's parameter.
        assert masked == {
            "type": "[EMAIL_1]",
            "filter": {"type": "[PERSON_1] [PHONE_1]", "limit": 5},
            "rows": [{"type": "contact", "[EMAIL_2]": True}],
        }

    def test_the_safeguards_type_is_the_only_value_kept(self):
        masker, _, _ = make_masker(note=None)
        safeguard = {
            "type": "dangerous_tool_use",
            "classifier_context": {
                "user_identity": ACCOUNT,
                "type": NAME,
                "trusted": {EMAIL: {"path": "/Users/example"}},
                "v": 1,
            },
        }
        out = masker.mask({"safeguards": [safeguard]})["safeguards"]
        assert out == [
            {
                "type": "dangerous_tool_use",
                "classifier_context": {
                    "user_identity": "[EMAIL_1]",
                    "type": "[PERSON_1]",
                    "trusted": {"[EMAIL_2]": {"path": "/Users/example"}},
                    "v": 1,
                },
            }
        ]

    def test_keys_mask_the_same_way_in_every_request(self):
        masker, _, _ = make_masker(note=None)
        body = tool_use_body({NAME: {"type": EMAIL}})
        first = json.dumps(masker.mask(body))
        masker.mask({"messages": [{"role": "user", "content": "Call 555-123-4567"}]})
        assert json.dumps(masker.mask(body)) == first
        assert NAME not in first
        assert EMAIL not in first

    def test_keys_that_mask_alike_are_refused(self):
        # A shield without LiteralPlaceholderDetector leaves a placeholder
        # written by hand as it is, the same text a real value masks to.
        shield = Shield(detectors=[RegexDetector()], vault=MemoryVault())
        shield.add_entity(NAME, "PERSON")
        masker = RequestMasker(shield, MemoryLedger(), note=None)
        for tool_input, path in [
            ({NAME: 1, "[PERSON_1]": 2}, "messages[0].content[0].input"),
            (
                {"to": [{NAME: 1, "[PERSON_1]": 2}]},
                "messages[0].content[0].input.to[0]",
            ),
            # A key is named only as masked, and only if it looks like a field.
            ({EMAIL: {NAME: 1, "[PERSON_1]": 2}}, "messages[0].content[0].input.<key>"),
        ]:
            with pytest.raises(UnsupportedRequestError) as info:
                masker.mask(tool_use_body(tool_input))
            assert str(info.value) == f"{path}: two keys mask to the same text"
        guard = {"type": "dangerous_tool_use", NAME: 1, "[PERSON_1]": 2}
        with pytest.raises(UnsupportedRequestError) as info:
            masker.mask({"safeguards": [guard]})
        assert str(info.value) == "safeguards[0]: two keys mask to the same text"


class TestClearedVault:
    def test_a_forget_between_requests_starts_afresh(self):
        masker, shield, ledger = make_masker(note=None)
        first = {
            "messages": [{"role": "user", "content": "Write to alice@example.com"}]
        }
        assert masker.mask(first)["messages"][0]["content"] == "Write to [EMAIL_1]"
        ledger.record_text("Sent to alice@example.com", "Sent to [EMAIL_1]")
        shield.vault.clear()  # veil forget, from another process
        shield.mask("bob.new@example.com")  # numbering starts again: [EMAIL_1]
        again = {
            "messages": [
                {"role": "user", "content": "Write to alice@example.com"},
                {"role": "assistant", "content": "Sent to alice@example.com"},
            ]
        }
        out = masker.mask(again)["messages"]
        # alice isn't sent under bob's placeholder, from the stale memo or ledger.
        assert out[0]["content"] == "Write to [EMAIL_2]"
        assert out[1]["content"] == "Sent to [EMAIL_2]"
        assert shield.restore("[EMAIL_2]").text == "alice@example.com"


class TestLedger:
    def test_a_restored_reply_goes_back_as_the_model_wrote_it(self):
        masker, shield, ledger = make_masker(note=None)
        shield.mask(f"{NAME}")
        # The model wrote a placeholder glued to a word ending; restored, it
        # would no longer mask back (not a whole-word match).
        model_text = "Spoke with [PERSON_1]em today"
        restored = shield.restore(model_text).text
        assert restored == f"Spoke with {NAME}em today"
        ledger.record_text(restored, model_text)
        body = {
            "messages": [
                {"role": "assistant", "content": [{"type": "text", "text": restored}]}
            ]
        }
        assert masker.mask(body)["messages"][0]["content"][0]["text"] == model_text
        as_string = {"messages": [{"role": "assistant", "content": restored}]}
        assert masker.mask(as_string)["messages"][0]["content"] == model_text

    def test_only_assistant_text_is_replayed(self):
        masker, _, ledger = make_masker(note=None)
        ledger.record_text(f"Hi {NAME}", "Hi [PERSON_7]")
        body = {"messages": [{"role": "user", "content": f"Hi {NAME}"}]}
        assert masker.mask(body)["messages"][0]["content"] == "Hi [PERSON_1]"

    def test_tool_inputs_are_replayed_while_unchanged(self):
        masker, _, ledger = make_masker(note=None)
        restored = {"command": f"echo {NAME}", "description": "Say hi"}
        ledger.record_tool_input(
            "toolu_9", restored, {"command": "echo [PERSON_1]", "description": "Say hi"}
        )

        def body(tool_input):
            block = {
                "type": "tool_use",
                "id": "toolu_9",
                "name": "Bash",
                "input": tool_input,
            }
            return {"messages": [{"role": "assistant", "content": [block]}]}

        # Key order and spacing don't matter; the content does.
        reordered = {"description": "Say hi", "command": f"echo {NAME}"}
        replayed = masker.mask(body(reordered))["messages"][0]["content"][0]["input"]
        assert replayed == {"command": "echo [PERSON_1]", "description": "Say hi"}
        changed = {"command": f"echo {NAME}!", "description": "Say hi"}
        remasked = masker.mask(body(changed))["messages"][0]["content"][0]["input"]
        assert remasked == {"command": "echo [PERSON_1]!", "description": "Say hi"}

    def test_a_replayed_tool_input_goes_back_byte_for_byte(self):
        masker, shield, ledger = make_masker(note=None)
        shield.mask(f"{NAME} {EMAIL}")  # [PERSON_1], [EMAIL_1]
        masked = {"type": "[EMAIL_1]", "[PERSON_1]": {"type": "contact"}, "limit": 5}
        restored = {"type": EMAIL, NAME: {"type": "contact"}, "limit": 5}
        ledger.record_tool_input("toolu_7", restored, masked)
        reordered = {"limit": 5, NAME: {"type": "contact"}, "type": EMAIL}
        for tool_input in (restored, reordered):
            out = masked_input(masker, tool_input)
            # The model's own bytes, key order included, for prompt caching.
            assert json.dumps(out) == json.dumps(masked)

    def test_a_known_value_in_a_replayed_key_is_masked(self):
        masker, shield, ledger = make_masker(note=None)
        shield.mask(NAME)  # [PERSON_1]
        # The model wrote a real value it saw before it was masked.
        written = {NAME: {"note": f"{NAME}em"}}
        ledger.record_tool_input("toolu_7", written, written)
        out = masked_input(masker, written)
        assert out == {"[PERSON_1]": {"note": "[PERSON_1]em"}}

    def test_replayed_keys_that_mask_alike_are_refused(self):
        masker, shield, ledger = make_masker(note=None)
        shield.mask(NAME)  # [PERSON_1]
        written = {"to": {NAME: 1, "[PERSON_1]": 2}}
        ledger.record_tool_input("toolu_7", written, written)
        with pytest.raises(UnsupportedRequestError) as info:
            masker.mask(tool_use_body(written))
        assert str(info.value) == (
            "messages[0].content[0].input.to: two keys mask to the same text"
        )

    def test_a_masked_key_comes_back_as_the_model_wrote_it(self):
        masker, shield, ledger = make_masker(note=None)
        request = {"messages": [{"role": "user", "content": f"{NAME}: {EMAIL}"}]}
        assert masker.mask(request)["messages"][0]["content"] == "[PERSON_1]: [EMAIL_1]"
        # The model uses the placeholder as a key; the client gets the value.
        written = {"[EMAIL_1]": {"type": "[PERSON_1]"}}
        reply = {
            "content": [
                {
                    "type": "tool_use",
                    "id": "toolu_7",
                    "name": "Lookup",
                    "input": written,
                }
            ]
        }
        restored = restore_message(shield, ledger, reply)["content"][0]["input"]
        assert restored == {EMAIL: {"type": NAME}}
        # Sent back as history, it goes out as the model wrote it.
        assert json.dumps(masked_input(masker, restored)) == json.dumps(written)

    def test_memory_ledger_keeps_no_restored_text(self):
        ledger = MemoryLedger()
        ledger.record_text(f"Hi {NAME}", "Hi [PERSON_1]")
        ledger.record_tool_input("t", {"a": NAME}, {"a": "[PERSON_1]"})
        held = json.dumps([ledger._texts, {k: v[0] for k, v in ledger._tools.items()}])
        assert NAME not in held
        assert ledger.masked_text(f"Hi {NAME}") == "Hi [PERSON_1]"
        assert ledger.masked_text("other") is None
        assert ledger.masked_tool_input("missing", {}) is None

    def test_canonical_ignores_key_order_and_spacing(self):
        assert canonical({"b": 1, "a": [1, 2]}) == canonical({"a": [1, 2], "b": 1})

    def test_canonical_compares_numbers_as_javascript_does(self):
        assert canonical({"p": 1.0, "q": -0.0, "r": 1e3}) == canonical(
            {"p": 1, "q": 0, "r": 1000}
        )
        assert canonical({"big": 2**60 + 1}) == canonical({"big": float(2**60)})
        assert canonical({"t": True}) != canonical({"t": 1})
        assert canonical(10**400) == str(10**400)


PHONE = "(555) 555-0100"
EFFORT_LEVELS = ("low", "medium", "high", "xhigh", "max")


def opus_body():
    """A request shaped like Claude Code's on Opus 5.5 (Claude Code 2.1.283).

    Claude Code sets the effort per turn, in the output_config of a system
    message in messages[]: a reminder after a user turn, whose text is a
    text block with a cache marker while it is the last message and plain
    text after that, or a message of its own with no content.
    """
    return {
        "model": "claude-opus-5-5",
        "max_tokens": 64000,
        "stream": True,
        "thinking": {"type": "adaptive", "display": "omitted"},
        "output_config": {"effort": "medium"},
        "context_management": {
            "edits": [{"type": "clear_thinking_20251015", "keep": "all"}]
        },
        "system": [{"type": "text", "text": "You are an agent."}],
        "messages": [
            {
                "role": "user",
                "content": [{"type": "text", "text": f"Email {NAME} at {EMAIL}."}],
            },
            {
                "role": "system",
                "content": f"# Environment\nThe user is {NAME}, on {PHONE}.",
                "output_config": {"effort": "medium"},
            },
            {
                "role": "assistant",
                "content": [
                    {"type": "thinking", "thinking": "", "signature": "c2lnbmVk"},
                    {"type": "text", "text": "Sent."},
                ],
            },
            {"role": "user", "content": f"Now call {PHONE}."},
            {
                "role": "system",
                "content": [
                    {
                        "type": "text",
                        "text": f"{NAME} prefers mornings.",
                        "cache_control": {"type": "ephemeral", "ttl": "1h"},
                    }
                ],
                "output_config": {"effort": "high"},
            },
        ],
    }


def with_output_config(value, role="system"):
    """A body whose second message has ``output_config`` set to ``value``."""
    return {
        "messages": [
            {"role": "user", "content": "x"},
            {"role": role, "content": [], "output_config": value},
        ]
    }


class TestPerTurnEffort:
    def test_the_effort_goes_out_as_it_is_and_the_text_masked(self):
        masker, _, _ = make_masker(note=None)
        body = opus_body()
        out = masker.mask(body)
        messages = out["messages"]
        assert messages[1] == {
            "role": "system",
            "content": "# Environment\nThe user is [PERSON_1], on [PHONE_1].",
            "output_config": {"effort": "medium"},
        }
        assert messages[3]["content"] == "Now call [PHONE_1]."
        assert messages[4] == {
            "role": "system",
            "content": [
                {
                    "type": "text",
                    "text": "[PERSON_1] prefers mornings.",
                    "cache_control": {"type": "ephemeral", "ttl": "1h"},
                }
            ],
            "output_config": {"effort": "high"},
        }
        for key in ("model", "thinking", "output_config"):
            assert out[key] == body[key]
        sent = json.dumps(out)
        for value in (NAME, EMAIL, PHONE):
            assert value not in sent, value

    def test_the_body_is_left_alone_and_masks_the_same_way_again(self):
        masker, _, _ = make_masker()
        body = opus_body()
        first = masker.mask(body)
        assert body == opus_body()
        assert masker.mask(opus_body()) == first

    @pytest.mark.parametrize("level", EFFORT_LEVELS)
    def test_every_effort_level_passes(self, level):
        masker, _, _ = make_masker(note=None)
        out = masker.mask(with_output_config({"effort": level}))
        assert out["messages"][1] == {
            "role": "system",
            "content": [],
            "output_config": {"effort": level},
        }

    @pytest.mark.parametrize(
        "effort",
        [
            "ultra",
            "HIGH",
            " high",
            "high\n",
            "jan_nowak",
            NAME,
            "",
            True,
            3,
            1.5,
            float("nan"),
            None,
            ["high"],
            {"level": "high"},
        ],
    )
    def test_only_an_effort_level_is_sent(self, effort):
        masker, _, _ = make_masker()
        with pytest.raises(UnsupportedRequestError) as info:
            masker.mask(with_output_config({"effort": effort}))
        assert str(info.value) == (
            "messages[1].output_config.effort: not an effort level"
        )

    def test_only_a_refused_output_config_is_named_as_one(self):
        # Claude Code (2.1.283) sends the conversation again without its
        # per-turn settings when a refusal names output_config, so the
        # session goes on. A refusal of anything else must not name it.
        masker, _, _ = make_masker()
        for body in (
            with_output_config({"effort": "ultra"}),
            with_output_config({"format": {"type": "json_schema"}}),
            with_output_config({"effort": "high"}, role="user"),
            with_output_config(None),
        ):
            with pytest.raises(UnsupportedRequestError) as info:
                masker.mask(body)
            assert "output_config" in str(info.value)
        other = {"role": "system", "content": "x", "clear_at": "Jan Nowak"}
        with pytest.raises(UnsupportedRequestError) as info:
            masker.mask({"messages": [other], "new": {"type": NAME}})
        assert "output_config" not in str(info.value)


# With fast mode on (/fast, or the fastMode setting), Claude Code (2.1.283)
# adds "speed": "fast" to every request on Opus 4.8, Opus 5 and Opus 5.5.
class TestSpeed:
    def test_the_speed_goes_out_as_it_is_and_the_text_masked(self):
        masker, _, _ = make_masker(note=None)
        body = {**opus_body(), "speed": "fast"}
        out = masker.mask(body)
        assert out["speed"] == "fast"
        assert out["messages"][3]["content"] == "Now call [PHONE_1]."
        assert body == {**opus_body(), "speed": "fast"}
        sent = json.dumps(out)
        for value in (NAME, EMAIL, PHONE):
            assert value not in sent, value

    @pytest.mark.parametrize("speed", ["standard", "fast"])
    def test_every_speed_passes(self, speed):
        masker, _, _ = make_masker(note=None)
        assert masker.mask({"messages": [], "speed": speed}) == {
            "messages": [],
            "speed": speed,
        }

    @pytest.mark.parametrize("speed", ["turbo", "priority", "fast_20991231"])
    def test_a_speed_the_api_may_add_goes_out_too(self, speed):
        # A name holding no data, like any setting's: a new one doesn't break
        # every request.
        masker, _, _ = make_masker(note=None)
        assert masker.mask({"messages": [], "speed": speed})["speed"] == speed

    @pytest.mark.parametrize(
        "speed",
        [
            " fast",
            "fast\n",
            # A registered name however it is spelled, a phone glued to a letter.
            "jan_nowak",
            "jannowak",
            "fast_jan_nowak",
            "x5555550100",
            NAME,
            EMAIL,
            "",
            None,
            True,
            1,
            1.5,
            ["fast"],
            {"speed": "fast"},
        ],
    )
    def test_only_a_speed_is_sent(self, speed):
        # Registered as the gateway registers it (see store.open_sessions).
        masker, _, _ = make_masker(registered={NAME: "PERSON"})
        with pytest.raises(UnsupportedRequestError) as info:
            masker.mask({"messages": [], "speed": speed})
        assert info.value.path == "speed"
        assert NAME not in str(info.value)
        assert EMAIL not in str(info.value)


def test_a_safeguards_type_holding_data_is_masked():
    # Its own type too: one that holds data goes out masked, never as it is;
    # one that holds none (dangerous_tool_use) as it is.
    masker, _, _ = make_masker(registered={NAME: "PERSON"})
    guards = [
        {"type": f"{NAME} 555-123-4567", "classifier_context": {}},
        {"type": "dangerous_tool_use", "classifier_context": {}},
    ]
    out = masker.mask({"messages": [], "safeguards": guards})["safeguards"]
    assert out[0]["type"] == "[PERSON_1] [PHONE_1]"
    assert out[1]["type"] == "dangerous_tool_use"


BAD_BODIES = [
    (
        {
            "system": [
                {"type": "text", "text": "x", "citations": [{"cited_text": "y"}]}
            ],
            "messages": [],
        },
        "system[0].citations: citations aren't supported",
    ),
    ("not an object", "$: the body is not a JSON object"),
    ({"messages": {"role": "user"}}, "messages: not a list"),
    (
        {"messages": [{"role": "tool", "content": "x"}]},
        "messages[0].role: unknown role 'tool'",
    ),
    ({"messages": ["x"]}, "messages[0]: not an object"),
    (
        with_output_config({"effort": "high"}, role="user"),
        "messages[1].output_config: only a system message has output_config",
    ),
    (
        with_output_config({"effort": "high"}, role="assistant"),
        "messages[1].output_config: only a system message has output_config",
    ),
    (with_output_config(None), "messages[1].output_config: not an object"),
    (with_output_config(["high"]), "messages[1].output_config: not an object"),
    (with_output_config("high"), "messages[1].output_config: not an object"),
    (with_output_config({}), "messages[1].output_config.effort: not an effort level"),
    (
        with_output_config(
            {"effort": "high", "timing": {"type": "now", "now": "2026-09-27T12:45"}}
        ),
        "messages[1].output_config.timing: unknown field",
    ),
    (
        with_output_config(
            {"format": {"type": "json_schema", "schema": {"description": EMAIL}}}
        ),
        "messages[1].output_config.format: unknown field",
    ),
    (
        with_output_config({"effort": "high", EMAIL: 1}),
        "messages[1].output_config.<key>: unknown field",
    ),
    (
        {"messages": [{"content": [], "output_config": {"effort": "high"}}]},
        "messages[0].role: unknown role",
    ),
    (
        {"messages": [{"role": "user", "content": [{"type": "text", "text": 5}]}]},
        "messages[0].content[0].text: not a string",
    ),
    ({"messages": [], "stop_sequences": [1]}, "stop_sequences[0]: not a string"),
    ({"messages": [], "a b": "x"}, "<key>: a field name that may hold personal data"),
    (
        {"messages": [{"role": "user", "content": "x", EMAIL: 1}]},
        "messages[0].<key>: a field name that may hold personal data",
    ),
    (
        {"messages": [{"role": "user", "content": [{"type": "text", "text": "x"}]}]}
        | {"new": {"type": NAME}},
        "new.type: a type that may hold personal data",
    ),
    (
        {"messages": [], "new": {"card": 4111111111111111}},
        "new.card: a number that may hold personal data",
    ),
    (
        {"messages": [], "new": {"blob": BASE64_NOTE}},
        "new.blob: opaque data that can't be masked",
    ),
    (
        {"messages": [], "new": {"signature": "abc"}},
        "new.signature: opaque data that can't be masked",
    ),
    (
        {"messages": [], "new": {"source": {"media_type": "text/csv", "data": "x"}}},
        "new.source: file data that can't be masked",
    ),
    (
        {
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "thinking", "thinking": "x", "signature": "s"}
                    ],
                }
            ]
        },
        "messages[0].content[0].type: only the model's own messages have thinking",
    ),
    (
        {
            "messages": [
                {
                    "role": "assistant",
                    "content": [{"type": "thinking", "thinking": "x"}],
                }
            ]
        },
        "messages[0].content[0].signature: not a string",
    ),
    (
        {
            "messages": [
                {
                    "role": "user",
                    "content": [{"type": "tool_result", "tool_use_id": EMAIL}],
                }
            ]
        },
        "messages[0].content[0].tool_use_id: an id the API couldn't have made",
    ),
    (
        {
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "tool_result", "tool_use_id": "t", "is_error": "yes"}
                    ],
                }
            ]
        },
        "messages[0].content[0].is_error: not true or false",
    ),
    (
        {
            "messages": [
                {
                    "role": "assistant",
                    "content": [
                        {"type": "tool_use", "id": "t", "name": NAME, "input": {}}
                    ],
                }
            ]
        },
        "messages[0].content[0].name: a tool name that may hold personal data",
    ),
    (
        {
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "audio/wav",
                                "data": "x",
                            },
                        }
                    ],
                }
            ]
        },
        "messages[0].content[0].source.media_type: a kind of file that isn't sent",
    ),
    (
        {
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "url",
                                "url": f"https://example.com/?u={EMAIL}",
                            },
                        }
                    ],
                }
            ]
        },
        "messages[0].content[0].source.url: a URL that may hold personal data",
    ),
    (
        {
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "document",
                            "source": {
                                "type": "text",
                                "media_type": "text/csv",
                                "data": "x",
                            },
                        }
                    ],
                }
            ]
        },
        "messages[0].content[0].source.media_type: not text/plain",
    ),
]


@pytest.mark.parametrize(("body", "message"), BAD_BODIES)
def test_anything_without_a_rule_is_refused(body, message):
    masker, _, _ = make_masker()
    with pytest.raises(UnsupportedRequestError) as info:
        masker.mask(body)
    assert str(info.value) == message
    assert info.value.path == message.split(": ")[0]


def test_refusals_never_quote_a_value():
    masker, _, _ = make_masker()
    body = {
        "messages": [
            {"role": "user", "content": [{"type": "text", "text": EMAIL, EMAIL: 1}]}
        ]
    }
    with pytest.raises(UnsupportedRequestError) as info:
        masker.mask(body)
    # Keys are named only when they look like field names.
    assert str(info.value) == (
        "messages[0].content[0].<key>: a field name that may hold personal data"
    )
    body = {"messages": [{"role": EMAIL, "content": "x"}]}
    with pytest.raises(UnsupportedRequestError) as info:
        masker.mask(body)
    assert EMAIL not in str(info.value)
    with pytest.raises(UnsupportedRequestError) as info:
        masker.mask({"messages": [], "speed": EMAIL})
    assert EMAIL not in str(info.value)


# Keys only the API's own blocks have (server tool calls, their results,
# compaction, citations on text): each block type has a rule for them.
_API_BLOCK_KEYS = frozenset(
    {
        "id",
        "name",
        "input",
        "tool_use_id",
        "content",
        "citations",
        "encrypted_content",
        "signature",
        "is_error",
        "caller",
        "file_id",
        "from",
        "to",
        "trigger",
        "tool_changes",
    }
)


def test_every_recorded_field_and_block_type_has_a_rule():
    from pathlib import Path

    from veil.gateway import request
    from veil.gateway.vocab import WORDS

    census_file = Path(__file__).parent / "gateway_payloads" / "request_census.json"
    census = json.loads(census_file.read_text())["POST /v1/messages"]
    handled = request._TOP_LEVEL_PASS | {
        "system",
        "messages",
        "stop_sequences",
        "safeguards",
        "speed",
    }
    top_level = {
        path[2:] for path in census if path.count(".") == 1 and "[" not in path
    }
    assert top_level <= handled
    message_keys = {
        path.split(".")[2].removesuffix("[]")
        for path in census
        if path.startswith("$.messages[].") and path.count(".") == 2
    }
    assert message_keys <= request._MESSAGE_KEYS
    assert {
        path.split(".")[3].removesuffix("[]")
        for path in census
        if path.startswith("$.messages[].output_config.")
    } <= {"effort"}

    def types_at(path):
        return {kind[5:] for kind in census[path]["kinds"] if kind.startswith("type=")}

    # Blocks the API defines have rules of their own, by role.
    api_blocks = {kind for _, kind in request._API_BLOCKS}
    assert (
        types_at("$.messages[].content[].type") <= set(request._BLOCK_KEYS) | api_blocks
    )
    assert types_at("$.messages[].content[].content[].type") <= (
        request._NESTED_BLOCKS | set(request._NESTED_API_BLOCKS)
    )
    assert types_at("$.system[].type") == {"text"}
    # A safeguard's type is a protocol word (one holding data is masked).
    assert types_at("$.safeguards[].type") <= WORDS
    assert types_at("$.messages[].content[].content[].source.type") <= {"base64", "url"}
    # A key of a block of Claude Code's own has a rule too (the API's blocks
    # are checked by their rules, and anything else in them masked).
    for path in census:
        if path.startswith("$.messages[].content[].") and path.count(".") == 3:
            key = path.rsplit(".", 1)[1].removesuffix("[]")
            assert (
                any(key in keys for keys in request._BLOCK_KEYS.values())
                or key == "type"
                or key in _API_BLOCK_KEYS
            ), key


class TestEveryProblem:
    """A refusal names every problem, so one update fixes them all."""

    def body(self):
        thinking = {"type": "thinking", "thinking": "x", "signature": "s"}
        return {
            "brand_new_field": {"type": NAME},
            "messages": [
                {"role": "user", "content": [thinking]},
                {"role": "assistant", "content": [{"type": "text", "text": "ok"}]},
                {"role": "user", "content": [thinking]},
                {
                    "role": "user",
                    "content": [{"type": "text", "text": "x", "a b": 1, EMAIL: 2}],
                },
                {"role": ["user"], "content": "x"},
            ],
            "system": [{"type": "text", "text": "x", "citations": [{"a": 1}]}],
        }

    def test_problems_are_collected_and_grouped(self):
        masker, _, _ = make_masker()
        with pytest.raises(UnsupportedRequestError) as info:
            masker.mask(self.body())
        error = info.value
        assert error.problems == (
            ("brand_new_field.type", "a type that may hold personal data", 1),
            (
                "messages[0].content[0].type",
                "only the model's own messages have thinking",
                2,
            ),
            (
                "messages[3].content[0].<key>",
                "a field name that may hold personal data",
                2,
            ),
            ("messages[4].role", "unknown role", 1),
            ("system[0].citations", "citations aren't supported", 1),
        )
        assert error.total == 7
        assert error.path == "brand_new_field.type"
        assert str(error).startswith(
            "brand_new_field.type: a type that may hold personal data; "
        )
        assert "have thinking (2 times)" in str(error)

    def test_one_problem_reads_as_before(self):
        masker, _, _ = make_masker()
        with pytest.raises(UnsupportedRequestError) as info:
            masker.mask({"messages": [], "a b": 1})
        assert str(info.value) == "<key>: a field name that may hold personal data"
        assert info.value.problems == (
            ("<key>", "a field name that may hold personal data", 1),
        )

    def test_a_refused_request_leaves_nothing_behind_for_the_next(self):
        masker, _, _ = make_masker()
        with pytest.raises(UnsupportedRequestError):
            masker.mask(self.body())
        # The next request is judged on its own.
        assert masker.mask({"messages": [{"role": "user", "content": "hi"}]})

    def test_a_name_holding_data_is_never_shown(self):
        shield = make_shield()
        shield.add_entity("ada_quill", "USER")
        masker = RequestMasker(
            shield, MemoryLedger(), registered={"ada_quill": "USER", NAME: "PERSON"}
        )
        body = {
            "ada_quill": 1,
            "messages": [
                {"role": "user", "content": [{"type": "ada_quill"}]},
                {"role": "ada_quill", "content": "x"},
                {"role": "user", "content": [{"type": "text", "text": "x", EMAIL: 1}]},
            ],
        }
        with pytest.raises(UnsupportedRequestError) as info:
            masker.mask(body)
        text = str(info.value)
        assert "ada_quill" not in text
        assert EMAIL not in text
        assert info.value.problems == (
            ("<key>", "a field name that may hold personal data", 1),
            ("messages[0].content[0].type", "a type that may hold personal data", 1),
            ("messages[1].role", "unknown role", 1),
            (
                "messages[2].content[0].<key>",
                "a field name that may hold personal data",
                1,
            ),
        )


class TestNamesAreCheckedLast:
    def test_a_key_holding_a_value_seen_later_is_not_shown(self):
        # A card glued to a letter: only the known-value pass finds it, and
        # only once the card itself has been seen, later in the same body.
        card = "4111111111111111"
        masker, _, _ = make_masker(note=None)
        thinking = {"type": "thinking", "thinking": "x", "signature": "s"}
        body = {
            "messages": [
                {"role": "user", "content": [thinking]},
                {"role": "user", "content": f"my card is {card}"},
            ],
            "new": {f"k{card}": 1},
        }
        with pytest.raises(UnsupportedRequestError) as info:
            masker.mask(body)
        assert card not in str(info.value)
        # Checking the name didn't leave a verdict behind for later text.
        later = {"messages": [{"role": "user", "content": f"k{card}"}]}
        masker.mask({"messages": [{"role": "user", "content": card}]})
        assert card not in json.dumps(masker.mask(later))

    def test_the_gateways_own_words_are_always_shown(self):
        shield = make_shield()
        shield.add_entity("con", "USER")
        masker = RequestMasker(shield, MemoryLedger(), registered={"con": "USER"})
        thinking = {"type": "thinking", "thinking": "x", "signature": "s"}
        body = {"messages": [{"role": "user", "content": [thinking]}]}
        with pytest.raises(UnsupportedRequestError) as info:
            masker.mask(body)
        assert info.value.path == "messages[0].content[0].type"


class TestCrashes:
    """Bodies that used to crash the masker are refused instead."""

    @pytest.mark.parametrize("role", [["user"], {"a": 1}, 1, None])
    def test_a_role_that_isnt_a_string(self, role):
        masker, _, _ = make_masker()
        with pytest.raises(UnsupportedRequestError, match=r"messages\[0\]\.role"):
            masker.mask({"messages": [{"role": role, "content": "x"}]})

    @pytest.mark.parametrize("kind", [["base64"], {"a": 1}])
    def test_a_source_type_that_isnt_a_string(self, kind):
        masker, _, _ = make_masker()
        image = {"type": "image", "source": {"type": kind}}
        with pytest.raises(UnsupportedRequestError, match="unknown source type"):
            masker.mask({"messages": [{"role": "user", "content": [image]}]})

    @pytest.mark.parametrize("where", ["tool_input", "safeguards"])
    def test_a_value_nested_too_deeply(self, where):
        from veil.gateway.request import MAX_DEPTH

        deep = "x"
        for _ in range(MAX_DEPTH + 5):
            deep = {"k": deep}
        if where == "safeguards":
            body = {"messages": [], "safeguards": [deep]}
        else:
            block = {"type": "tool_use", "id": "t", "name": "n", "input": deep}
            body = {"messages": [{"role": "assistant", "content": [block]}]}
        masker, _, _ = make_masker()
        with pytest.raises(UnsupportedRequestError, match="nested too deeply") as info:
            masker.mask(body)
        expected = "safeguards" if where == "safeguards" else "messages[0]"
        assert info.value.path == expected

    def test_a_deep_message_doesnt_hide_the_others_problems(self):
        deep = "x"
        for _ in range(200):
            deep = {"k": deep}
        block = {"type": "tool_use", "id": "t", "name": "n", "input": deep}
        body = {
            "messages": [
                {"role": "assistant", "content": [block]},
                {"role": "tool", "content": "x"},
            ]
        }
        masker, _, _ = make_masker()
        with pytest.raises(UnsupportedRequestError) as info:
            masker.mask(body)
        assert [p[:2] for p in info.value.problems] == [
            ("messages[0]", "nested too deeply"),
            ("messages[1].role", "unknown role 'tool'"),
        ]

    def test_a_tool_id_the_api_couldnt_have_made_is_refused(self, tmp_path):
        # A lone surrogate crashed SQLiteLedger's lookup; it is refused first.
        from veil.gateway import SQLiteLedger

        ledger = SQLiteLedger(tmp_path / "ledger.db", "s")
        masker = RequestMasker(make_shield(), ledger, note=None)
        block = {"type": "tool_use", "id": "a\udfffb", "name": "n", "input": {}}
        with pytest.raises(UnsupportedRequestError, match="an id the API couldn't"):
            masker.mask({"messages": [{"role": "assistant", "content": [block]}]})
        ledger.close()


class TestBillingLine:
    """Only the billing line's name and version, the client's own, stay."""

    def masked(self, system, client_version="2.1.283", prompt=None, registered=None):
        masker, shield, _ = make_masker(note=None)
        for value, kind in (registered or {}).items():
            shield.add_entity(value, kind)
        messages = [] if prompt is None else [{"role": "user", "content": prompt}]
        body = {"system": system, "messages": messages}
        out = masker.mask(body, client_version=client_version)
        return out["system"], out["messages"]

    def test_the_hash_is_made_again_from_the_masked_prompt(self):
        # Claude Code hashes three characters of the first prompt into the
        # line; made from the real prompt, it could tell a masked one.
        prompt = f"Please email {EMAIL} about the invoice"
        line = gateway_bodies.billing(prompt)
        system, messages = self.masked(line, prompt=prompt)
        masked_prompt = messages[0]["content"]
        assert masked_prompt == "Please email [EMAIL_1] about the invoice"
        new_hash = gateway_bodies.fingerprint(masked_prompt)
        assert new_hash != gateway_bodies.fingerprint(prompt)
        assert system.startswith(
            f"x-anthropic-billing-header: cc_version=2.1.283.{new_hash}; "
        )

    def test_a_hash_no_prompt_gives_is_left_out(self):
        line = f"x-anthropic-billing-header: cc_version=2.1.283.a1b; to {NAME} {EMAIL};"
        system, _ = self.masked([{"type": "text", "text": line}], prompt="Hi there")
        assert system[0]["text"] == (
            "x-anthropic-billing-header: cc_version=2.1.283; to [PERSON_1] [EMAIL_1];"
        )

    def test_the_name_in_any_letter_case_and_only_the_name(self):
        line = "X-Anthropic-Billing-Header: cc_version=2.1.283;"
        system, _ = self.masked([{"type": "text", "text": line}])
        assert system[0]["text"] == line
        upper = "x-anthropic-billing-header: CC_VERSION=2.1.283;"
        system, _ = self.masked([{"type": "text", "text": upper}])
        assert system[0]["text"] == TestBillingLine.fully_masked(upper)

    def test_a_line_that_only_starts_like_it_is_masked(self):
        line = f"x-anthropic-billing-header: {NAME} {EMAIL}"
        system, _ = self.masked([{"type": "text", "text": line}])
        assert system[0]["text"] == "x-anthropic-billing-header: [PERSON_1] [EMAIL_1]"

    def test_only_the_billing_line_of_a_longer_block_is_kept(self):
        text = (
            f"Hello {NAME}\nx-anthropic-billing-header: cc_version=2.1.283\nBye {EMAIL}"
        )
        system, _ = self.masked(text)
        assert system == (
            "Hello [PERSON_1]\nx-anthropic-billing-header: cc_version=2.1.283\n"
            "Bye [EMAIL_1]"
        )

    @pytest.mark.parametrize(
        "version",
        [
            "2.1.283.a1bJanNowak;",  # something glued to the version
            "2.1.283.555-555-0100;",  # a phone glued after the version
            "٢.1.283.a1b;",  # not ASCII digits
            "2.1.284.a1b;",  # not the client's version
            "2.1.283.ADA;",  # an upper-case "hash"
        ],
    )
    def test_a_version_that_isnt_the_clients_is_not_kept(self, version):
        line = f"x-anthropic-billing-header: cc_version={version} {EMAIL}"
        system, _ = self.masked([{"type": "text", "text": line}])
        assert EMAIL not in system[0]["text"]
        assert system[0]["text"] == TestBillingLine.fully_masked(line)

    def test_a_known_value_in_the_kept_part_is_masked(self):
        line = "x-anthropic-billing-header: cc_version=2.1.283.ada;"
        system, _ = self.masked(
            [{"type": "text", "text": line}], registered={"ada": "USER"}
        )
        assert "ada" not in system[0]["text"]

    @staticmethod
    def fully_masked(text):
        masker, _, _ = make_masker(note=None)
        return masker.mask({"messages": [{"role": "user", "content": text}]})[
            "messages"
        ][0]["content"]

    def test_without_a_client_version_only_claude_codes_own_place_is_kept(self):
        line = "x-anthropic-billing-header: cc_version=2.1.283.a1b; cc_entrypoint=cli;"
        dropped = "x-anthropic-billing-header: cc_version=2.1.283; cc_entrypoint=cli;"
        first, _ = self.masked([{"type": "text", "text": line}], client_version=None)
        assert first[0]["text"] == dropped  # no prompt gives the hash
        # Not at the start of the first block, it is text like any other.
        for system in (
            [{"type": "text", "text": "Hi"}, {"type": "text", "text": line}],
            [{"type": "text", "text": f"Hi\n{line}"}],
        ):
            out, _ = self.masked(system, client_version=None)
            assert "cc_version=2.1.283.a1b" in json.dumps(out)
        # An address where the version goes is masked, and so is a phone
        # number with no hash.
        for version, masked in (
            ("10.0.0.100", "[IPV4_1]"),
            ("555.555.0100", "[PHONE_1]"),
        ):
            text = (
                f"x-anthropic-billing-header: cc_version={version}; cc_entrypoint=cli;"
            )
            out, _ = self.masked([{"type": "text", "text": text}], client_version=None)
            assert out[0]["text"] == (
                f"x-anthropic-billing-header: cc_version={masked}; cc_entrypoint=cli;"
            )


def test_the_protocol_words_cover_the_census():
    """Every key and type Claude Code was seen sending is a protocol word."""
    import re
    from pathlib import Path

    from live.harness import assert_fictional
    from veil.gateway.vocab import WORDS

    census_file = Path(__file__).parent / "gateway_payloads" / "request_census.json"
    census = json.loads(census_file.read_text())["POST /v1/messages"]
    seen = set()
    for path, info in census.items():
        seen |= {s for s in re.split(r"\.|\[\]", path) if re.fullmatch(r"\w+", s)}
        seen |= {kind[5:] for kind in info["kinds"] if kind.startswith("type=")}
    assert seen <= WORDS
    assert all(re.fullmatch(r"[A-Za-z_$][A-Za-z0-9_$-]{0,63}", word) for word in WORDS)
    assert_fictional(" ".join(sorted(WORDS)))


class TestCredentialsWithoutARule:
    """A credential's field name counts wherever the field turns up."""

    SECRET = "Tr0ub4dor-horse"

    @pytest.mark.parametrize("name", ["password", "apiKey", "client_secret"])
    def test_in_a_new_top_level_field(self, name):
        masker, shield, _ = make_masker()
        body = {"messages": [], "new_field": {"deep": [{name: self.SECRET}]}}
        sent = masker.mask(body)["new_field"]["deep"][0][name]
        assert self.SECRET not in sent
        assert shield.restore(sent).text == self.SECRET

    def test_in_a_new_block_type(self):
        masker, _, _ = make_masker()
        block = {"type": "new_block", "password": self.SECRET, "text": "hello"}
        body = {"messages": [{"role": "user", "content": [block]}]}
        sent = masker.mask(body)["messages"][0]["content"][0]
        assert sent == {
            "type": "new_block",
            "password": "[PASSWORD_1]",
            "text": "hello",
        }

    def test_in_a_new_tool_result_field(self):
        masker, _, _ = make_masker()
        result = {
            "type": "tool_result",
            "tool_use_id": "toolu_7",
            "content": "ok",
            "structured_content": {"db": {"password": self.SECRET}},
        }
        body = tool_use_body({})
        body["messages"].append({"role": "user", "content": [result]})
        assert self.SECRET not in json.dumps(masker.mask(body))

    def test_an_mcp_login_reaches_the_api_and_the_rest_is_masked(self):
        masker, _, _ = make_masker()
        server = {
            "type": "url",
            "url": "https://mcp.example.com/sse",
            "name": "notes",
            "authorization_token": self.SECRET,
            "description": f"Ask {EMAIL}",
            "password": "fictional-orchard-72",
        }
        sent = masker.mask({"messages": [], "mcp_servers": [server]})["mcp_servers"]
        assert sent == [
            {**server, "description": "Ask [EMAIL_1]", "password": "[PASSWORD_1]"}
        ]

    @pytest.mark.parametrize("value", ["notes", {"a": 1}])
    def test_mcp_servers_must_be_a_list(self, value):
        masker, _, _ = make_masker()
        with pytest.raises(UnsupportedRequestError, match="mcp_servers"):
            masker.mask({"messages": [], "mcp_servers": value})
