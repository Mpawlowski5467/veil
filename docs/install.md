# Install Veil

The package is named **`veil-mask`**. You still write `import veil` in Python and run
`veil` in a terminal. The name `veil` on PyPI belongs to a different project.

**Veil is not on PyPI yet.** Until a release announces it, do not run
`pip install veil` or `pip install veil-mask`. Install from one of these instead:

| Source | Command |
| --- | --- |
| Published beta, 0.6.0b2 | Follow the [five-minute guide](first-five-minutes.md#1-install-the-released-version) |
| A 1.0 wheel you were given or built | `python -m pip install './veil_mask-1.0.0rc1-py3-none-any.whl[desktop]'` |
| This checkout | `python -m pip install '.[desktop]'` |

Use a separate Python environment. Leave out `[desktop]` for the library and
terminal commands alone, which need no other packages.

## Replace a version named `veil`

Versions up to 0.6.0b2 were named `veil`, so pip treats `veil-mask` as a different
package and keeps both. **Uninstall the old one first:**

```bash
python -m pip uninstall veil
python -m pip install './veil_mask-1.0.0rc1-py3-none-any.whl[desktop]'
```

Both packages use the same `veil` folder. If you uninstall the old one afterwards,
the new one stops working. To repair it, reinstall it:

```bash
python -m pip install --force-reinstall --no-deps './veil_mask-1.0.0rc1-py3-none-any.whl'
```

Your settings and mappings are stored elsewhere and are not affected. Before you
upgrade, read [Upgrade, rollback, and recovery](upgrading.md).
