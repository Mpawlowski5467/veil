"""Tell program code from a secret after a credential name.

``if not password: return None`` and ``token = result`` hold no credential. An
unquoted value counts as code only on positive evidence: masking a line of code
by mistake is harmless, showing a password is not. So quotes, digits where a
variable is expected, and prose always keep a value masked.
"""

import re

# Lines and values longer than this are not looked at: it keeps text made of
# one huge line fast, and such a line is hardly code someone reads.
_LONGEST = 300

_VARIABLE = re.compile(r"[A-Za-z_]+(?:\.[A-Za-z_]+)*")
_OWN = re.compile(r"(?:self|this|cls)(?:\.[A-Za-z_]+){1,3}")
_CONSTANTS = frozenset({"None", "null", "nil", "undefined", "True", "False"})

# Words that may stand next to a variable in an expression. Two other words
# side by side are prose: "if asked for the password: return trip mailbox".
_OPERATOR = r"(?:not|and|or|in|is|as|await|new|if|else|for)\b"
_PROSE = re.compile(
    rf"\b(?!{_OPERATOR})[A-Za-z_]\w*[ \t]+(?!{_OPERATOR})[A-Za-z_]", re.ASCII
)

# A block whose condition ends with the credential name.
_BLOCK = re.compile(
    r"[ \t]*(?:\}[ \t]*)?(?:else[ \t]+if|(?:async[ \t]+)?for|if|elif|while|except|case)"
    r"(?=[ \t(])"
)
_BARE_STATEMENT = re.compile(r"(?:pass|break|continue|return|raise|yield);?")
_EXCEPTION = re.compile(r"(?:raise|throw)[ \t]+(?:new[ \t]+)?[A-Z][\w.]*\(")
_STATEMENT = re.compile(r"(?:return|raise|yield|await|assert|throw|del)[ \t]+(?=\S)")
_REASSIGNED = re.compile(r"[A-Za-z_][\w.]*[ \t]+[-+*/|&]?=(?!=)[ \t]+(?=\S)")

_LAMBDA = re.compile(r"(?:[=(,:\[{]|\breturn)[ \t]*lambda\b[^:]*")
_SIGNATURE = re.compile(r"\b(?:function|def|fn|func|fun|constructor)\b[^()]*\([^()]*")
_TERNARY = re.compile(r"(?:[=({,]|\breturn\b)[^?]*[\w)\]][ \t]+\?[ \t]*")
_CONDITIONAL = re.compile(
    r"(?P<a>\S+)[ \t]+if[ \t]+(?P<if>.+?)[ \t]+else[ \t]+(?P<b>\S+)"
)
# A numeric default too short to be a PIN: float = 0.5.
_NUMERIC_DEFAULT = re.compile(
    r"(?:int|float|bool)(?:[ \t]*\|[ \t]*None)?[ \t]*=[ \t]*-?[0-9]{1,2}(?:\.[0-9])?"
)

# "# Second pass: collect the names", a comment about a program's passes.
_NUMBERED_PASS = re.compile(
    r"[ \t]*(?:#|//)[ \t]*(?:first|second|third|fourth|final|single|two)[ \t]+",
    re.IGNORECASE,
)
_SENTENCE = re.compile(
    r"[A-Za-z]\w*(?=[ \t]).*[ \t]"
    r"(?:the|an?|to|of|all|each|every|from|with|into)[ \t]+\w.*"
)

# Lines that only a program has. INI, .env, and notes have none, so a value
# there is never taken for a variable that another line happens to name.
_PROGRAM = re.compile(
    r"""(?mx)^[ \t]*(?:
      (?:async[ \t]+)?def[ \t]+\w+[ \t]*\( | class[ \t]+\w+[ \t]*[:({]
      | from[ \t]+[\w.]+[ \t]+import[ \t] | import[ \t]+[\w.]+[ \t]*;?[ \t]*$
      | import[ \t][^\n]*[ \t]from[ \t]+["']
      | (?:export[ \t]+)?(?:async[ \t]+)?function\b[^\n]*\(
      | (?:export[ \t]+)?(?:const|let|var)[ \t]+[\w{\[][^=\n]*=
      | (?:pub[ \t]+)?fn[ \t]+\w+ | func[ \t(][^\n]*\(
      | [A-Za-z_][\w.]*[ \t]+:?=[ \t]+(?:await[ \t]+|new[ \t]+)?[A-Za-z_][\w.]*\(
    )"""
)
_SECTION = re.compile(r"(?m)^[ \t]*\[[^\]\n]+\][ \t]*$")
# Where a program introduces or calls a variable.
_INTRODUCED = re.compile(
    r"""(?mx)^[ \t]*(?:
      (?:(?:export|async|pub|public|private|static)[ \t]+)*
        (?:def|function|func|fn|for|import|from|const|let|var|class|with|except)
        \b(?P<line>[^\n]*)
      | (?P<targets>[A-Za-z_]\w*(?:[ \t]*,[ \t]*[A-Za-z_]\w*)*)
        (?:[ \t]*:[ \t]*[\w.\[\], |]{1,80})?[ \t]{1,40}:?=(?!=)[ \t]
    )"""
)
# What such a line assigns, which says nothing about the name it assigns.
_ASSIGNED = re.compile(r"=[^,)]*")
_WORD = re.compile(r"[A-Za-z_]\w*", re.ASCII)
_STRING = re.compile(r"\"[^\"\n]*\"|'[^'\n]*'|(?:#|//)[^\n]*")


class CodeReader:
    """Judges the unquoted values after credential names in one text.

    Args:
        text: The text, with escaped line breaks blanked (see `separated`), so
            that a program inside a JSON string has lines too.
    """

    def __init__(self, text: str) -> None:
        self._text = text
        self._variables: frozenset[str] | None = None
        self._settings: bool | None = None

    def is_code(self, match: re.Match[str], start: int, end: int) -> bool:
        """Whether ``text[start:end]``, assigned by ``match``, is program code.

        ``match`` has the groups ``quote``, ``name``, ``before``, and
        ``separator``.
        """
        text = self._text
        if end - start > _LONGEST or text[end : end + 1] in {'"', "'", "`"}:
            return False
        floor = max(0, match.start() - _LONGEST)
        line = text.rfind("\n", floor, match.start()) + 1
        if line == 0 and floor > 0:
            return False
        head = text[line : match.start()]
        if any(head.count(quote) % 2 for quote in "\"'`"):
            return False  # inside a string
        value = text[start:end].rstrip(" \t")
        if match["separator"] == ":":
            if _statement_after_block(head, match["name"], value):
                return True
            return not match["quote"] and self._after_colon(head, match, value, end)
        return not match["quote"] and self._after_equals(match, value, end)

    def _after_colon(
        self, head: str, match: re.Match[str], value: str, end: int
    ) -> bool:
        if _has_quote(value):
            return False
        bare = value.rstrip(";,)")
        if _ends_with(_LAMBDA, head):
            return _expression(value)
        after = value[len(bare) :] or self._text[end : end + 1]
        if _ends_with(_SIGNATURE, head):
            return after[:1] in {",", ")"} and _VARIABLE.fullmatch(bare) is not None
        if match["before"] and _ends_with(_TERNARY, head):
            return _VARIABLE.fullmatch(bare) is not None
        if match["name"].lower() == "pass" and _NUMBERED_PASS.fullmatch(head):
            return _SENTENCE.fullmatch(value) is not None
        return _NUMERIC_DEFAULT.fullmatch(bare) is not None

    def _after_equals(self, match: re.Match[str], value: str, end: int) -> bool:
        if self._settings is None:  # an INI file, whose values are no code
            self._settings = _SECTION.search(self._text) is not None
        if _has_quote(value) or self._settings:
            return False
        bare = value.rstrip(";,")
        if not match["before"] and not match["after"]:
            # NAME=value is a shell or .env line, unless it is an argument.
            after = value[len(bare) :] or self._text[end : end + 1]
            if after[:1] not in {",", ")"}:
                return False
        elif _OWN.fullmatch(bare) or (
            _OWN.fullmatch(match["name"]) and _VARIABLE.fullmatch(bare)
        ):
            return True
        elif choice := _CONDITIONAL.fullmatch(bare):
            return _expression(choice["if"]) and all(
                _VARIABLE.fullmatch(choice[side]) for side in ("a", "b")
            )
        elif chained := _REASSIGNED.match(bare):
            rest = bare[chained.end() :]
            return rest in _CONSTANTS or self._is_variable(rest)
        return self._is_variable(bare)

    def _is_variable(self, value: str) -> bool:
        """Whether the text is a program that defines ``value`` elsewhere."""
        if not re.fullmatch(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*", value, re.ASCII):
            return False
        if self._variables is None:
            self._variables = _variables(self._text)
        return value.partition(".")[0] in self._variables


def _ends_with(pattern: re.Pattern[str], head: str) -> bool:
    return any(m.end() == len(head) for m in pattern.finditer(head))


def _has_quote(value: str) -> bool:
    return any(quote in value for quote in "\"'`")


def _expression(value: str) -> bool:
    """Whether ``value`` can be one expression, without any string in it."""
    return not _has_quote(value) and _PROSE.search(value) is None


def _statement_after_block(head: str, name: str, value: str) -> bool:
    """Whether this is ``if ... name: statement``."""
    block = _BLOCK.match(head)
    if block is None or not _expression(_STRING.sub("0", head[block.end() :]) + name):
        return False
    if _BARE_STATEMENT.fullmatch(value) or _EXCEPTION.match(value):
        return True
    if statement := _STATEMENT.match(value) or _REASSIGNED.match(value):
        return _expression(value[statement.end() :])
    return False


def _variables(text: str) -> frozenset[str]:
    """The names a program defines or imports; none if this isn't a program."""
    if _PROGRAM.search(text) is None:
        return frozenset()
    names: set[str] = set()
    for match in _INTRODUCED.finditer(text):
        found = match["targets"] or _ASSIGNED.sub("", _STRING.sub("", match["line"]))
        names.update(_WORD.findall(found))
    return frozenset(names)
