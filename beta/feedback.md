# Veil beta feedback

**About 3 minutes · Veil 0.6.0b2 or 1.0.0rc1 · “Not tried” is a useful answer.**

Send this to the person who invited you, or copy it into the
[public feedback form](https://github.com/Mpawlowski5467/veil/issues/new?template=beta-feedback.yml).
Use fictional examples. Do not include account details, passwords, private file
paths, configurations, or full chat transcripts.

## Your setup

- Veil version (from `beta-check.json`):
- For 1.0.0rc1 only, wheel SHA-256 / source commit (from supplied manifest):
- OS and version (say native Windows or WSL where relevant):
- Python version (from `beta-check.json`):
- Client and version, or “local check only”:
- Sign-in method: ChatGPT / Claude account / API key / local only / unsure:
- Account permissions: ordinary user / administrator / unsure:

## What happened?

Mark each row **Pass**, **Fail**, or **Not tried**.

| Test | Result |
| --- | --- |
| Installed Veil and passed all five local checks | |
| Registered Mira Quill and got a `verified` client exchange | |
| Edited contact.txt correctly; name and email appeared in the reply | |
| Explained example.py with readable code references | |
| Removed the test mappings and registration | |

- Roughly how long did the local check take?
- If tried, how long until the first `verified` exchange?
- Did you need help? Which step?

## What should we fix first?

A sentence is enough. If everything worked, tell us that too.

- Guide step or task:
- What you expected:
- What actually happened (include a safe error code if useful):
- Small reproduction using invented values:

What was confusing? Was any masking limitation surprising? What would stop you
from using Veil again?

## Optional: extra tests

Leave these as **Not tried** unless you attempted them. Add the result and any
brief notes; completing the whole list is not required.

| Test | Result / notes |
| --- | --- |
| Understood the unquoted `ADMIN_PASSWORD=admin` limitation | Not tried |
| Reviewed a held request and retried it | Not tried |
| Resumed a conversation | Not tried |
| Ran two separate conversations | Not tried |
| Cancelled a turn and continued | Not tried |
| Restarted the launcher and verified again | Not tried |
| Worked through a long session or compaction | Not tried |
| Updated the AI client and verified again | Not tried |
| Upgraded Veil or tested rollback (include versions) | Not tried |
| Tested desktop routing or skill installation, then undid it | Not tried |

**Before sending:** read this feedback and optional `beta-check.json`. Send only
those files. Never send `beta-data/`, `.venv/`, configurations, transcripts, or a
ZIP of the folder after testing. A security issue belongs in the
[private security form](https://github.com/Mpawlowski5467/veil/security/advisories/new).
