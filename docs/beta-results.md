# External beta results

Candidate: **1.0.0rc1**. Updated 2026-11-28. **No external participants have
reported a journey yet.** The self-serve pack is ready; recruitment and human
validation remain open. Automated checks belong in the
[compatibility matrix](compatibility.md), not in these counts.

| Platform | External reports | Complete install → verify → work → recovery → remove | Status |
| --- | ---: | ---: | --- |
| macOS | 0 | 0 | Awaiting volunteers |
| Linux | 0 | 0 | Awaiting volunteers |
| Native Windows, ordinary user account | 0 | 0 | Awaiting volunteers |

Use the matching candidate wheel and self-serve ZIP built with
`python benchmarks/beta_pack.py`, following the [source instructions](../beta/README.md).
Keep the wheel checksum and full source commit with each report. Until the candidate
is public, the guide installs the older
[published beta](https://github.com/Mpawlowski5467/veil/releases/tag/v0.6.0b2). Count
its reports separately: they are not evidence for the candidate. Submit feedback manually using
the [beta form](https://github.com/Mpawlowski5467/veil/issues/new?template=beta-feedback.yml).
Both Claude Code and Codex need representation. WSL does not replace native
Windows evidence. API-key and ChatGPT-sign-in results are separate routes.

## Recording a result

Record an anonymous report identifier or a public issue link, Veil/client/OS
versions, authentication route, completed exercises, time to first verification,
maintainer assistance, and blockers. Mark untried steps explicitly. Obtain the
participant's permission before quoting them; do not copy personal logs or data.

Group findings by install, routing/verification, detection, review burden,
editing/resume/concurrency, recovery/compaction, upgrades, and removal. Preserve
failed journeys in totals. A successful automated local check and an echoed
email alone are not verified client journeys.

## Current validation gaps

- External new-user journeys on all three platforms.
- Live OpenAI API-key testing (no key was available for the October 3 run).
- Manual Codex desktop UI journeys, including long sessions and client updates.
- Natural long-running sessions beyond scripted recovery tests and selected
  live CLI/app-server checks.

See the [release checklist](release-checklist.md) for the complete 1.0 gates.

## Internal preparation, 2026-12-26

The guide leads with the published 0.6.0b2 again, because testers cannot download
the candidate, and keeps 1.0.0rc1 as an option for people who were sent its files.
Its local check passed on macOS with the published 0.6.0b2 wheel.

## Internal preparation, 2026-11-28

The candidate guide now installs the supplied local 1.0.0rc1 wheel, requires
Python 3.11 or newer for its desktop extra, and includes matching desktop and
upgrade guides in the allowlisted ZIP. The feedback sheet asks for the wheel
checksum/source commit so separately rebuilt candidates are distinguishable.
The local helper tests passed as part of the dependency follow-up; an extracted
ZIP and installed-wheel check must still be tied to the final build manifest.
No invitations or feedback were sent automatically. This preparation adds no
external participants, completed journeys, or independent review results.
