# Install Veil

Veil is installed **from GitHub**. The package is named `veil-mask`; you still write
`import veil` in Python and run `veil` in a terminal.

**Veil is not on PyPI**, where pip looks when you give it only a name. `veil` there is a
different project, and anyone could register `veil-mask`. Never run `pip install veil` or
`pip install veil-mask`; always include one of these addresses:

| Source | Command |
| --- | --- |
| Latest code on GitHub (needs [Git](https://git-scm.com/downloads)) | `python -m pip install 'veil-mask[desktop] @ git+https://github.com/Mpawlowski5467/veil'` |
| Published beta, 0.6.0b2 | Follow the [five-minute guide](first-five-minutes.md#1-install-the-released-version) |
| A 1.0 wheel you downloaded or built | `python -m pip install './veil_mask-1.0.0rc1-py3-none-any.whl[desktop]'` |
| This checkout | `python -m pip install '.[desktop]'` |

Use a separate Python environment. Leave out `[desktop]` for the library and
terminal commands alone, which need no other packages.

The latest code can change at any time. To always get the same code, add `@` and a commit
or a [release tag](https://github.com/Mpawlowski5467/veil/releases) to the end of the
address. The name `veil-mask` works from 1.0.0rc1 on; earlier releases are named `veil`.
In your own project, put the quoted part, with a commit or tag, in `requirements.txt`.

## Choose what to add

The library and terminal commands run on **Python 3.10 or newer**. Put the extras you
want in the brackets, separated by commas, such as `[desktop,pdf]`.

| Extra | Adds | Python |
| --- | --- | --- |
| `desktop` | Codex setup, and images for the desktop window | 3.10 or newer; use 3.11 for the window |
| `tray` | Menu-bar and tray controls | 3.11 or newer |
| `pdf` | Text from PDF files | 3.10 or newer |
| `names` | Name recognition with a local spaCy model | 3.10 or newer |
| `ocr` | Text from scanned PDFs and images | 3.11 or newer |
| `voice` | Local transcription | 3.11 to 3.14 |

If pip reports **No matching distribution found** for `pillow`, `av`, or `onnxruntime`,
your Python version is outside the range above. With Python 3.14, `voice` also needs
macOS 14 or newer on an Apple Silicon Mac; on an Intel Mac, use Python 3.11 to 3.13.

## Update or add an extra

To add an extra, run the same command again with the new list, such as `[desktop,pdf]`.

**pip does not update code whose version number is unchanged**, even with `--upgrade`.
To get newer code from GitHub, make it reinstall Veil:

```bash
python -m pip install --force-reinstall --no-deps 'veil-mask @ git+https://github.com/Mpawlowski5467/veil'
```

Then run your usual install command once more, in case the new code needs other packages.

## Replace a version named `veil`

Versions up to 0.6.0b2 were named `veil`, so pip treats `veil-mask` as a different
package and keeps both. **Uninstall the old one first:**

```bash
python -m pip uninstall veil
python -m pip install 'veil-mask[desktop] @ git+https://github.com/Mpawlowski5467/veil'
```

Both packages use the same `veil` folder. If you uninstall the old one afterwards,
the new one stops working. To repair it, reinstall it:

```bash
python -m pip install --force-reinstall --no-deps 'veil-mask @ git+https://github.com/Mpawlowski5467/veil'
```

Your settings and mappings are stored elsewhere and are not affected. Before you
upgrade, read [Upgrade, rollback, and recovery](upgrading.md).
