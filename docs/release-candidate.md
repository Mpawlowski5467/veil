# 1.0.0rc1 feature freeze and release evidence

As of 2026-11-28, **1.0.0rc1** is an unreleased candidate. No stable
release, tag, registry publication, or external beta outcome is implied.
The published release remains 0.6.0b2. Freeze new features and provider adapters;
accept only fixes, packaging, documentation, and validation until the 1.0 decision.

## Frozen scope

- Existing masking/restoration, private registration, local verification, and
  supported Claude Code/Codex gateway routes.
- Desktop/menu-bar controls, optional login startup/recovery, and optional local
  spaCy name recognition.
- Explicit PDF text import, English OCR of scanned PDFs/images, and local English
  voice file/microphone workflows with review before sharing.
- OpenAI/Anthropic provider controls and the currently documented text routes.

Limits and unsupported shapes in the feature guides remain part of the scope.
No automatic attachment redaction, ordinary browser-chat interception, new
providers, extra languages, or new capture workflows enter this candidate.

## Candidate artifacts and local checks

The [Mac app guide](macos-app.md) describes build, installation, removal, and
signing limitations. Generated artifacts and sanitized test evidence live in
`dist/macos`; wheel/source distributions live in `dist` and are not published.
The current build manifest identifies the exact Git commit, clean/dirty tree
state, and installed Veil source digest; packaging rejects a mismatched wheel.
Final publication must use an exact reviewed commit and successful CI for it.

### Current validation, 2026-11-28

The follow-up fixes multiline/escaped secret detection, active-session retention,
malformed gateway readiness proofs, and Codex argument classification. The
native desktop now has quiet macOS controls, responsive preview panes, visible
keyboard focus, automatic scrolling to focused controls, and independently
closable diagnostics. Card geometry is initialized before mapping to prevent
blank preview fields on first navigation. Native Tk tests passed **36** checks;
tray tests passed **3**, including the real macOS template image.

- Full Python 3.14.6 non-live suite: **8,130 passed, 176 skipped, 72 deselected**.
- Python 3.10.21 base/PDF suite: **8,085 passed, 221 skipped, 72 deselected**.
- Ruff lint/format, strict mypy, and pyright: passed; browser script checks:
  **18 passed**.
- Native Apple Vision OCR with the patched image/PDF libraries: **5 passed**.

Skipped optional, platform, and human checks remain gaps; the native and live
counts above are separate opt-in runs.

The dependency update removes known-vulnerable and yanked versions. All **89**
locked package/version pairs were checked against the current PyPI advisory
database with no known findings after the update. This is an advisory scan,
not an independent security or binary/license review. The fixed optional
desktop/OCR/tray/voice dependencies require Python 3.11 or newer; the
dependency-free base and PDF extra retain Python 3.10 support.

Current-client checks passed for Codex **0.162.0** with ChatGPT sign-in and
Claude Code **2.1.295** with Claude.ai sign-in/Haiku 4.5. The Claude smoke
covered a failed tool result and resume after gateway restart. **88** official
SDK/local chat checks and **2** installed Codex fixtures also passed. See the
[bounded results and limits](compatibility.md#unreleased-current-client-smoke-2026-11-28).
No direct API-key, extended-session, or external-user outcome is implied.

The updated CI includes native Tk checks on all three OSes and separate
Python 3.10 base/PDF installation checks. A workflow definition is not evidence
of a successful hosted run. Follow the [candidate PR checks](https://github.com/Mpawlowski5467/veil/pull/38/checks)
for the reviewed commit.

The rebuilt Mac candidate at `fb44a1640771ac2ef098295476760674775bfe19`
passed **12** relocated install/reinstall checks (including offline synthetic
speech), **6** real disposable launchd checks, and **6** read-only mounted-DMG
checks. Its temporary LaunchAgent was removed. Existing installation, routing,
startup settings, and user data were preserved. The standalone GUI opened and
rendered Overview and Masking preview; complete physical-control and assistive
technology journeys remain open. No real microphone or reboot was exercised.
The app is ad-hoc signed and Gatekeeper rejects it; there is no installed
Developer ID identity. Fresh build/install/startup reports in `dist/macos` must
identify their own source commit and artifact hashes. Earlier results below
remain historical evidence.

### Earlier local pass, 2026-10-15

The first local RC pass covered Apple Silicon macOS 26.5.1, Python 3.14.6:

- Full non-live suite: **8,006 passed, 168 skipped, 72 live tests deselected**.
  Skips include opt-in/platform-specific and human/live checks; they are not passes.
- Native Tk and menu-bar regression suite: **47 passed**, including navigation,
  quiet polling, animation cancellation, resizing, and close behavior.
- Strict mypy and pyright: passed. Ruff lint and formatting: passed.
- Clean base-wheel install, optional desktop install, setup/undo, pinned skill,
  and packaged fictional beta checks: passed outside the checkout.
- Upgrade/rollback/return from repository tags 0.4.1, 0.5.0, and 0.6.0b1:
  passed with fictional persistent mappings, including historical beta secrets.
- Relocated standalone app: **11 checks passed** for internal links/signature,
  execution without system Python or the checkout, Unicode registration and
  restoration, PDF text, native Apple Vision image/scanned-PDF OCR, disposable
  Codex setup/undo, installed skill pinning/removal, gateway restart/stop,
  offline fictional speech, and direct restoration after removing/reinstalling
  the app. See `dist/macos/clean-install-report.json`.
- Disk image: compressed image verification, read-only mounting, Applications
  link, copy to `/Applications/Veil.app`, installed signature/CLI, and ejection
  passed. See `dist/macos/installation-report.json` and `SHA256SUMS`.
- The installed app opens with its native menus and branded window. Overview
  and preview rendering/navigation were inspected; automated native tests cover
  widget behavior. Screen-reader access and complete interactive human desktop
  journeys remain open below. No microphone, live provider, or login/reboot
  outcome is inferred from these checks.

### Native automatic-startup pass

The installed app passed **six real launchd checks** on this Mac, using a
temporary user LaunchAgent, an isolated port, and disposable fictional mappings:

- Register the login service and start the bundled gateway with no shell Python.
- Recover the gateway after crashing its verified live child process.
- Recover the supervisor through launchd without creating a duplicate gateway.
- Keep an explicit Stop in effect across supervisor relaunch.
- Resume with an explicit Start.
- Disable startup, remove the registered job/receipt, stop the gateway, and
  restore existing fictional placeholders successfully.

The temporary registration was removed and the normal startup setting remains
disabled. See `dist/macos/startup-report.json`. Run the same test with:

```bash
python packaging/macos/startup_smoke.py /Applications/Veil.app \
  --report dist/macos/startup-report.json
```

The separate startup/microphone/runtime regression selection passed **35 tests**;
its microphone tests use simulated devices and do not open a real input.
**Actual logout/reboot/login remains pending**. LaunchAgent bootstrapping and
crash recovery do not establish that the app survives a new user login session.
Microphone capture was deferred at the user's request during this pass.

The packaging pass fixed omitted audio codec modules and a speech-activity model.
A repeated relocated launch under load hit the old 10-second helper startup
limit; frozen helpers now have a bounded 30-second startup allowance. Existing
unbundled timeout cleanup and the new delayed-start regression both pass
(**47 service/runtime tests**). Final relocated checks pass with this fix.
Failed attempts were corrected; they are not counted as successful checks.

## Next human desktop pass

Use fictional material in the installed candidate. Record OS/display setup,
steps, and sanitized outcomes; do not send private text or vault contents.

1. Open from Applications, navigate all three views with mouse and keyboard,
   resize the window, toggle Reduce motion, close, and reopen.
2. Use the fictional preview example, mask it, edit the source, and verify stale
   output clears. Import a selectable PDF, a scan/image, and an audio file;
   confirm review text, a responsive loader, and clear failures for invalid files.
3. Exercise microphone permission denial, explicit recording, stop/transcribe,
   discard, and closing during capture. Confirm capture ends and nothing is sent.
4. Open menu-bar controls, start/stop/restart a disposable gateway, then quit
   the menu/window. Confirm the gateway remains governed by explicit controls.
5. Complete a real login/reboot/startup journey and a separate routed client
   verification, then disable startup and test documented removal/reinstallation.

These are pending human checks, separate from the completed automated suite.

## Remaining gates before public 1.0

- Developer ID signing, notarization/stapling, downloaded-file Gatekeeper journey,
  and third-party binary/license review. No signing identity is installed here.
- Real microphone capture/permission/deny/discard journeys; native file pickers,
  accessibility/VoiceOver, scaling, and extended desktop use by a human tester.
- Real logout/reboot and startup/recovery journeys on advertised platforms.
- Direct OpenAI/Anthropic API-key account tests, broader installed-client
  journeys, long sessions, updates, and live provider failure recovery. The
  bounded authenticated client checks above cover only their listed paths.
- Independent recognition-quality measurements, private-storage/security review,
  and new-user beta journeys across macOS, Linux, and native Windows.
- Advertise only tested Mac architectures/OS versions. Validate Intel/older macOS
  separately before extending the standalone Mac download's support claim.
- Review and commit the frozen scope, run cross-platform CI on that exact commit,
  fix release blockers, and obtain maintainer sign-off on immutable artifacts.

The [full release checklist](release-checklist.md) remains authoritative for
cross-platform and human gates. This first clean-install pass does not close them.
