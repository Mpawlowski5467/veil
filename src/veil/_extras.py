"""One wording for features whose optional dependencies are missing."""

INSTALL_GUIDE = "https://github.com/Mpawlowski5467/veil/blob/main/docs/install.md"


def extra_hint(extra: str) -> str:
    """Name the missing extra and link the guide; its name alone is not installable."""
    return f"the optional 'veil-mask[{extra}]' extra. To add it, see {INSTALL_GUIDE}"
