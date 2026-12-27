# Changelog

## Unreleased

### Leaks, false masks, and long sessions

- **Security:** mask values that follow an escaped line break or tab in the raw
  text of a JSON file, at any depth of nesting. Phone numbers, SSNs, cards,
  IBANs, and keys there were sent unmasked, and so were passwords in fields,
  headers, cookies, command options, and escaped quotes on later lines of a
  string. An email address there was stored with a stray `n` and restored wrong,
  and `Shield.mask` missed registered names without a warning.
- **Security:** mask values after terminal color codes and percent escapes such
  as `%20`, and card numbers after a numeric CSV column (`7,4111…`).
- **Security:** apply credential field names in request fields and block types
  the Claude gateway has no rule for. The `authorization_token` of an entry in
  `mcp_servers` still reaches the API, which signs in with it.
- Leave program code after a credential name alone, such as
  `if not password: return None` and `token = result`. Its words were stored as
  secrets and replaced through the whole conversation. Uncertain values stay
  masked. See [coding secrets](docs/coding-secrets.md#unreleased-program-code).
- Keep long conversations fast: with 2,000 known values, checking the history
  takes about 0.07 s a turn instead of 2.2 s.
- OpenAI gateway: pass on the reason when a reply fails or reaches a limit after
  output has started, accept `null` settings, and say how to recover when a
  field is refused.
- Match a registered name of one or two letters only as a whole word when
  checking tool calls, so `Li` no longer blocks a search for "Library".

### Review fixes and native desktop refinement

- Mask multiline JSON secrets and indented quoted YAML secrets, including
  escaped keys and values, before requests reach a provider.
- Refresh active gateway sessions once per request so retention cleanup keeps
  restoration mappings and replay history that are still in use.
- Reject malformed or oversized gateway readiness proofs without crashing
  diagnostics, and distinguish Codex subcommands from prompt/file arguments.
- Refine the desktop with native macOS controls, a compact sidebar, quieter
  colors, simpler status and settings summaries, and responsive preview panes.
- Keep masked output and diagnostics reachable by keyboard, reveal focused
  Settings controls, and close diagnostics independently of the main window.
- Initialize card geometry before first mapping to prevent blank preview fields
  when opening the page after startup.
- Update vulnerable PDF/image/audio/runtime dependencies. Tray, OCR, and
  voice extras now require Python 3.11; the base, Codex setup, and PDF retain
  Python 3.10.
- Record exact source provenance and consistent candidate/build versions in
  Mac artifacts; reject mismatched installed wheels before packaging.

### Desktop app fixes

- Fix page shortcuts on macOS and clicks with NumLock on, trackpad and wheel
  scrolling, Select All, Return in the private-value field, and a button and
  footer line that were cut off.
- Cancel an import, transcription, model download, or diagnostics run. Gateway
  and login-startup controls now work while one runs, and closing the window
  ends it. Workers no longer keep running after an interruption.
- Show why the gateway stopped or login startup is unknown, name a settings file
  that cannot be read, and say when a restart is needed to apply saved settings.
- Repair a damaged or incomplete voice model from Settings or `veil voice setup`,
  only when its folder holds nothing else. Show download progress, let slow
  connections finish, and point to the microphone when a recording is silent.
- Read PDFs with small errors and say that text may be missing, and accept images
  whose photo metadata is unreadable. Bad characters in imported text no longer
  stop the window from responding.
- Say when a label such as `[FIG_2]` is what stops `veil mask` or a preview.
- Ask before an example, import, or recording replaces typed text, and keep a
  private value in its field until it is saved.
- Keep a menu-bar error visible until an action succeeds or the gateway changes,
  bring the open controls window forward instead of opening another, and update
  the macOS icon on the main thread.

### 1.0.0rc1 — feature freeze and local macOS candidate

- Freeze the existing desktop, startup, name recognition, PDF, OCR, local voice,
  and OpenAI/Anthropic scope. Only fixes, packaging, documentation, and release
  validation are accepted until the 1.0 decision.
- Add an Apple Silicon standalone app build carrying Python, Tk, optional
  processing libraries, licenses, and a dependency/build manifest. Fixed helper
  entry points keep background and document workers independent of a system
  Python or checkout. Models remain explicit downloads/selections.
- Add relocated-app checks with fictional data, clean installation and
  reinstall evidence, and a drag-to-Applications disk-image recipe. The local
  candidate is ad-hoc signed; public signing/notarization and human release
  gates remain open. See [candidate evidence](docs/release-candidate.md).

### Packaging

- **The package is now named `veil-mask`**, because `veil` on PyPI belongs to another
  project. `import veil` and the `veil` command are unchanged. Uninstall an older
  `veil` before installing it in the same environment; see the
  [install guide](docs/install.md#replace-a-version-named-veil).
- Source archives hold only the package and its documents. Building in a working
  folder used to pack untracked private files too. CI now compares both archives
  with the files in Git.
- Install the `desktop` extra on Python 3.10 again, so `veil setup codex` works there.
  The install guide lists the Python versions each extra supports.
- Install smaller icons, which cuts the wheel from 1.5 MB to 0.5 MB.
- Make the README's links and images work on a package index, and link to the source,
  documentation, changelog, and issues.
- Add tested Python examples for async calls, streams, message lists, and JSON, and
  declare the types of `ShieldError.stage` and `ShieldError.warnings`.
- Build release files from a version tag and attach them to a draft release.
- Install from GitHub: Veil is not on PyPI. The install guide gives the commands,
  including how to update, and messages about a missing extra link to it.
- Start the menu-bar icon in the Mac app's build test, and sign the app with the
  microphone entitlement that a Developer ID build needs.
- Point beta testers to the published 0.6.0b2, since the candidate is not public.

### Desktop presentation and stability

- Simplify the desktop layout with rounded cards, quieter navigation, a shared
  import menu, separate input/result panels, native menus, and fixed message
  space. Add brief page transitions, smoother logo progress, and a Reduce motion
  option for the current window. Preserve each page's scroll position.
- Keep routine status reads from disabling controls or discarding clicks, skip
  unchanged redraws, and prevent stale reads from resetting active actions or
  recording indicators. Update scroll limits after nested layouts settle and
  cancel motion/layout callbacks on close. Editing preview source clears stale
  masked output. Native macOS regression checks cover these behaviors.

### OpenAI and Anthropic provider controls — 1.0 scope

- Desktop Settings adds explicit OpenAI API-key, Codex ChatGPT sign-in, and
  Anthropic provider modes with Apply & restart and a local client URL. It uses
  existing lifecycle controls, preserves client configuration, and requires login
  startup to be disabled before changing modes. Saved Anthropic mode survives
  restart even when Codex setup exists.
- OpenAI API-key mode adds text-only `/v1/chat/completions`, with JSON/SSE
  restoration, masked history replay, refusal text, local secret review and
  verification, private-header filtering, bounded reply parsing, and forced
  storage off. Unsupported tools/media/structured output/unknown fields are
  refused. Existing Responses and Anthropic Messages adapters remain available.
  Official SDK contract checks use fictional loopback providers; live API-key
  validation remains pending. See [provider setup](docs/providers.md).

### Local voice input — 1.0 scope

- Optional `[voice]` adds **Import audio…**, **Record voice…**, **Stop & transcribe**,
  and **Discard** to the desktop preview, plus CLI `mask --audio FILE` and
  `mask --record SECONDS`. One-time Settings or `veil voice setup` downloads a
  pinned, hash-checked English tiny.en model. Transcription then runs offline
  in a disposable CPU worker. Audio files remain unchanged; microphone capture
  stays in memory and stops on discard, window closure, or the five-minute cap.
  File/duration/text/time limits and interrupted capture refuse partial results.
  Editable review and reminders address recognition errors; existing masking
  and saved-session reply restoration apply to the transcript. This does not
  redact audio or intercept live voice chats. Real microphone journeys and
  independent quality evaluation remain release work.

### Local scanned PDF and image OCR — 1.0 scope

- Optional `[ocr]` adds **Scan PDF / image…** in the desktop preview and
  `veil mask --session LABEL --ocr FILE`. English OCR runs locally through Apple
  Vision on macOS or an installed Tesseract engine on Linux/Windows. Every PDF
  page is rendered; PNG, JPEG, TIFF, WebP, and BMP images are supported, including
  orientation metadata and multipage TIFFs. Disposable workers enforce file,
  page, pixel, text, and time limits. Review reminders and unread-page counts
  remain visible. Sources are unchanged; output is masked plain text with the
  existing saved-session restoration workflow. No visual redaction or automatic
  gateway attachment processing is added. Native macOS engine checks pass;
  Windows OCR and independent quality evaluation remain open.

### Local PDF text import — 1.0 scope

- Optional `[pdf]` adds local selectable-text extraction through **Import PDF…**
  in the desktop preview and `veil mask --session LABEL --pdf FILE`. CLI output
  uses the existing configured rules and persistent mappings for reply restoration.
  Extraction runs in a disposable process with a timeout and input/page/text
  limits. Encrypted, malformed, and textless files are refused; pages without text
  are reported. Sources are unchanged. Output is plain text, with no OCR or PDF
  redaction; direct gateway attachments do not invoke the importer.

### Desktop controls, startup, and local names — 1.0 scope

- `veil desktop` opens a native control window for gateway start/stop/restart,
  diagnostics, opt-in login startup, private registration, local model selection,
  and an in-memory masking preview. The optional `[tray]` extra adds `veil tray`
  for menu-bar/system-tray controls. Neither opening nor closing controls changes
  client routing. Native macOS preview was exercised with fictional text;
  accessibility, distribution, and other native desktop journeys remain open.
- Desktop controls now use the project logo, an animated logo loader during
  actions, a light layout with teal accents, and separate Overview, Preview, and
  Settings views. Smaller windows wrap and scroll; a fictional preview example,
  state-aware buttons, inline errors, and keyboard focus indicators aid testing.
  Transparent logo artwork, a native text wordmark, and a separate high-resolution
  rounded Dock icon replace the clipped logo and small opaque icon crop.
  The menu-bar icon now shares the ribbon artwork and adapts to macOS appearance
  while preserving its high-resolution backing; other system trays use the teal icon.
- `veil startup enable/disable/status` manages receipt-checked user launchd or
  systemd services. A supervisor recovers crashed gateways, backs off after
  failures, and honors explicit stops across supervisor restarts and logins.
  Temporary native launchd startup/stop/unload and real worker crash recovery
  passed locally. Native Linux manager and actual login/reboot checks remain open;
  Windows background/startup management is still unsupported.
- Optional `[names]` and `veil names enable --model PATH` load a trusted local
  spaCy NER pipeline for person, organization, and location recognition. Model
  loading is shared across conversations, inference is serialized, exact Unicode
  spans restore, and configured failures refuse processing. Base installs do not
  import spaCy. No model is bundled or downloaded automatically; independent
  language/quality/performance measurements remain required before broad claims.

### Beta guide

- The tester pack now separates a short first test from optional review/recovery exercises, includes complete Windows commands, and provides a shorter feedback worksheet and invitation. Local checks print readable results and stop guidance after failure. Sharing instructions exclude the used workspace and private data. The revised guide still installs the published 0.6.0b2 wheel; published release assets are unchanged.

### Trailer

- The README opens with a 54-second trailer (looping GIF, plus a 1080p MP4) covering the round trip, coding secrets, client workflows, verification, the 1.0.0rc1 features, test evidence, and limits. `docs/demo/trailer.py` renders it from code, with fictional data, masking produced by Veil at render time, and simulated model replies.

### Fixed

- The gateway and review page no longer look up a host name for 127.0.0.1 when they start. With Homebrew Python on macOS, that lookup could wait about 35 seconds for mDNS, longer than background startup allows, so `veil start` timed out.
- Credential fields in explicitly framed form-urlencoded HTTP text stop at the next parameter, preserving neighboring fields and exact restoration. Explicit base64 credential payload fields and namespaced auth/session cookies gain bounded detection rules; arbitrary encodings, cookie names, and code-looking defaults remain outside those rules. The unchanged challenge set now masks 21/36 private occurrences automatically, with no inexact mask spans or harmless characters masked.
- Explicitly labelled pieces of a split credential now trigger local review. In a simple first `curl` command, a fully masked quoted `-H`/`--header` value no longer triggers a redundant review of the public URL after it; partial values and ambiguous shell syntax retain conservative review. On the unchanged challenge set, review exposures fall from 12 to 10 (10 to 8 with explicit registrations), while six holds and two harmless holds remain.
- `veil status` and `veil doctor` no longer infer an API-key mode or probe a stale gateway table when the saved Codex configuration does not select Veil. They report the routing problem directly; local doctor checks still run.
- Model request targets cannot carry uninspected fragments or absolute URLs upstream. Anthropic model routes accept only an empty query or the client's exact `beta=true` query; other queries receive a fixed, final refusal before the body is read or forwarded.

### Validation

- Opt-in live continuity checks exercise six Codex turns across client compaction and a gateway restart, plus five Claude launches of one conversation with four resumes and contact replacement. Codex passed; Claude/Haiku results remain mixed because some first replies refuse to echo the fictional contact placeholders despite correct outbound masking. The tests retain their privacy/restoration assertions and document the failures. These scripted checks do not replace desktop UI, natural long-session, or external-user evidence.
- A bounded eight-request Haiku comparison with the default note on/off restored all contacts but did not reproduce or resolve the earlier refusal. All four JSON-record replies used unwanted Markdown fences. A separate four-request file-write/edit scenario passed across a resumed conversation and fresh gateway, with tool access restricted to one temporary file. The production system note is unchanged.
- Native Windows CI now includes an installed-wheel exercise under two newly created ordinary local accounts, checking non-administrative tokens, setup/undo, beta-pack checks, session isolation, and cross-account denial for private files and live SQLite sidecars. Its scope is scripted local CLI/storage behavior; installed-client and human beta journeys remain separate gates.
- Private GitHub vulnerability reporting is enabled. An independent-review handoff now pins the published baseline, maps sensitive boundaries to implementation and tests, and defines finding/retest requirements. Independent human review remains pending.

## 0.6.0b2 — Beta

### Added

- A versioned self-serve beta pack with fictional files, a local installed-package check, and a manual feedback form. The check uses disposable storage and writes only allowlisted versions and outcome codes; it sends no report and does not claim a verified client journey. Native wheel CI runs the packaged check, and release ZIPs contain only a fixed file allowlist.
- A separate 44-case fictional detection challenge covering additional credential formats, contextual personal details, code, and harmless prose. Its labels and measurements remain separate from the original 52-case corpus; it is regression evidence, not external beta testing or an independent security audit.

### Security

- `veil review` and `veil preview` now open their page with a one-time link. The page exchanges it for a private session when it starts, so the link no longer grants access once the page is open; opening the page again needs a new command. On Linux, these pages also accept only connections from the OS account that started them. Previously, on a Linux computer shared with other accounts, another local account could gain access to an open review or preview page, including pending review values and review choices. Windows and default macOS setups were not affected. Update if you use `veil review` on a shared Linux machine.

### Fixed

- Credentials in supported unprefixed triple-quoted values are masked through their matching delimiter, preserving exact restoration. Quoted concatenations starting with an empty string or reference still mask their later literal fragments. Local review recognizes numeric street addresses labelled customer, patient, employee, billing, or shipping that previously went unflagged. Python prefixed/interpolated strings remain outside this multiline rule; see the coding-secret limits.
- A Codex request to the unsupported remote compaction endpoint now stops with a clear, nonretryable error explaining how to continue in a new chat with Veil selected. The refusal does not forward the old transcript or delete its mappings. Installed Codex's local-summary path is tested separately through supported Responses requests.
- `veil claude` and `veil codex` (including `--forget-after-run`) no longer crash on native Windows right after starting the client. The launcher passed on SIGHUP, which Windows doesn't have; the client was left running against a stopped gateway. Signals are now handled per platform: Ctrl-C and Ctrl-Break reach the client directly, SIGTERM (and SIGHUP on macOS/Linux) is passed on, and the client is stopped whenever the launcher exits early.
- A client ended by a signal now gives the launcher the shell's usual exit code (128 + the signal number, e.g. 143 for SIGTERM) instead of a wrapped value such as 241.
- `veil review`, `veil verify`, `veil status --activity`, and `veil report` now find gateways started by `veil claude` and `veil codex`, including `--forget-after-run`, from your own terminal. Previously a request held for secret review under a launcher could not be approved. While it runs, each launch keeps an owner-only record of its local address and secret in the data folder's `launches` folder, and removes it on exit. Records of stopped launches are ignored and cleaned up. With several gateways running, the command lists their addresses instead of guessing.
- The review refusal names the exact command to run, for example `veil review --gateway-url http://127.0.0.1:PORT`. With a non-default data folder it includes `--data-dir` and that folder's path.
- An `ANTHROPIC_BASE_URL` exported in your shell no longer overrides saved Codex settings for `veil verify`, `veil status --activity`, `veil review`, and `veil report` unless it comes with the gateway's secret header.
- Typed declarations and Go `:=` no longer send the real credential. Previously `apiKey := "…"` masked the `=`; `API_KEY: Final = "…"`, Kotlin `val apiKey: String = "…"`, Rust `let api_key: &str = "…"` and Pascal `Password : String := '…'` masked the type name; and Python `DB_PASSWORD: str = "…"`, `Optional[str]` annotations and TypeScript `const password: string = "…"` masked nothing. The value now becomes the placeholder and the type stays readable. Go `apiKey string = "…"` is also covered. Declarations without a value, such as `password: str`, and parameter lists such as `def f(token: str, retries: int = 3)` stay unchanged.
- An unquoted multiword value after `:` or a spaced `=`, such as `Password: fictional orchard 72`, is now masked through the end of its clause instead of only its first word. A label that opens a quoted string, as in `curl -H "X-Api-Key: …" https://…`, ends at that string's closing quote, so the rest of the command stays readable. Compact `NAME=value` still reads one shell word, so quote multiword `.env` values. Local review no longer asks about typed declarations that are already masked.
- Local review no longer slows down sharply on long lines with many credential labels or chained `password=…=password=…` text.
- A credential label at the end of a quoted prompt, such as `input("Password: ")`, `getpass('Database password: ')` or `read -p "Password: " pw`, no longer hides the rest of the text behind a placeholder. Its closing quote was read as the start of an unterminated value; the prompt now stays readable.
- Credentials inside stringified JSON are masked: a key and string value written with escaped quotes, as in an API Gateway/Lambda event `body`, a HAR `postData.text`, or a logged `json.dumps` payload (`{\"password\": \"…\"}`), including double- and triple-escaped JSON. The escaped source spelling is restored exactly and the outer JSON stays valid. In 0.6.0b1, "escaped JSON fields" covered only Unicode escapes inside a field name.
- PHP, Ruby and Perl `=>` assignments with a quoted value are masked: `'password' => '…'`, `:api_key => "…"`, `(password => '…')`, `-password => '…'`. An unfinished quoted value is masked through the end of the input. Variables, calls and constants after `=>` stay readable, and so do JavaScript arrow functions such as `token => token.trim()`.
- Run-together credential names are recognized: names ending in `password` or `passphrase` (`PGPASSWORD`, `dbpassword`), `apikey`, `secretkey` or `privatekey`, and qualified tokens such as `APITOKEN`, `GITHUBTOKEN` and `authtoken`. Endings that also finish ordinary words still need a separator, so `bypass`, `OLDPWD`, `htpasswd`, `monkey` and `ERRORTOKEN` are not treated as credentials.
- Code after a credential name is no longer stored as a secret. An unquoted value is now read as code when it is a type (`String`, `Option<String>`, `&str`, `SecretStr`), repeats the field name or one of its words (`api_key=api_key`, `password=password`, `POSTGRES_PASSWORD: postgres`), or is an identifier of several parts that ends in a credential name (`password=db_password`, `api_key=args.api_key`, `token: AuthToken`). Previously the gateway stored these words as secrets and replaced them for the rest of the conversation, even inside other words: `ToString` became `To[API_KEY_1]` and `postgresql://` became `[PASSWORD_1]ql://`. A detected secret that is a single word of letters, such as a quoted weak password, is now replaced elsewhere only as a whole word. In conversations started with 0.6.0b1, stored types and credential words such as `String` and `password` stop being masked without a reset, other stored single words are masked only as whole words, and every placeholder still restores. A real password written one of these ways, such as `ADMIN_PASSWORD=admin`, `POSTGRES_PASSWORD=postgres` or `PASSWORD=SuperPassword`, is now sent as it is: quote it or register it. Other weak bare passwords such as `PASSWORD=letmein`, and credential words that don't repeat the field name or one of its words, such as `PASSWORD=secret`, stay masked. The Python library's leak check still reports a stored single word found inside a longer word in the result's `warnings`, and `wrap(strict=True)` raises for it. On the unchanged 52-document corpus, extra/inexact masks fall from seven to one and harmless characters masked from 48 to zero. Review on holds 11 requests instead of 12 (three harmless), with zero annotated exposures in ready requests. Automatic coverage stays 41/52 and every request restores exactly.
- `veil mask --clipboard` and `veil restore --clipboard` on Windows now allow 30 seconds instead of 10 for each clipboard read and write. The first Windows PowerShell start can be slow: on hosted CI runners it took 2 to 11 seconds, almost all of it PowerShell starting up, and a start over 10 seconds failed with `could not read clipboard text` or `could not write clipboard text`. macOS and Linux keep the 10-second limit.

### Tests

- Selected live checks on macOS passed with Codex CLI/app-server 0.160.0 (ChatGPT sign-in) and Claude Code 2.1.286 (Haiku), including Claude file edits and resume. Installed-client local fixtures also cover Codex summary/replay. Live OpenAI API-key, manual desktop UI, and external beta journeys remain pending.
- Installed-wheel upgrade and rollback checks now include 0.6.0b1, alongside 0.4.1 and 0.5.0. Both gateways reopen mappings actually created by 0.6.0b1: stored code stays readable after upgrading, weak passwords match whole words, and every existing placeholder restores before and after rollback.
- Native CI on Windows, macOS, and Linux now starts both launchers and `--forget-after-run` against a stub client through a live local gateway, checking exit codes, signal handling, and removal of the temporary storage.
- Launchers run end to end with stub Claude Code and Codex clients: a request held for secret review is approved from a separate terminal, with plain `veil review` and with the command from the refusal, and the retried request goes out masked. Gateway selection is covered case by case. Native CI on all three platforms checks launch records, including that `--forget-after-run` keeps its record in the real data folder while the client runs and leaves nothing there afterwards.
- The test that records of stopped launches are cleaned up no longer fails now and then on Linux. Its stopped launch used a just-closed gateway's port, which the next gateway could be given, so the record was rightly kept as busy. The stopped launch now uses a port below the ephemeral range, which no gateway can be given.
- The gateway selection case with a stopped launch and saved Codex settings can no longer fail now and then. Its stopped launch used a just-closed gateway's port, which the gateway for the Codex settings could be given, so the record was rightly kept as busy and the check that it was cleaned up failed. The stopped launch now uses a port below the ephemeral range, which no gateway can be given.

## 0.6.0b1 — Beta

### Added

- `veil report`: allowlisted, locally generated support JSON with strict versions, safe status codes, aggregate request counts, and optional existing-probe state. No automatic sharing, private paths, prompts, vault contents, or credentials.
- `veil preview`: an authenticated, ephemeral loopback page for built-in masks, uncertain-value decisions, explanations, and exact restoration. No gateway or model call; choices do not persist or authorize gateway requests.
- Both-adapter regression scenarios for 36-turn histories across three gateway instances, session-cache eviction, 32 concurrent conversations, cancelled clients, rate limits, interrupted streams, and review decisions after restart. Native CI includes these workflows on all three platforms; installed-wheel upgrades cover both 0.4.1 and 0.5.0.
- Complete automatic masks for supported shell credential options, YAML blocks, quoted credential assertions, specific Polish/Spanish labels, and recovery codes.

- Scoped auth/session-cookie, credential/signature-query, Unicode-escaped JSON-field and simple quoted-concatenation masking. Optional local review now covers sign-in and recovery-code cues, specified Polish/Spanish phrases, labelled webhook endpoints, explicitly encoded payloads, credential fragments within a request, and labelled names/addresses/birth dates/passport/license numbers. Original source spelling is retained for restoration.
- Dedicated personal-data review choices in the local page and terminal, with persistent confirmed CLI mappings. Tests cover varied formats, false positives, review bounds, and confirmation/retry for every original workflow case. The unchanged 52-document corpus improves from 17 exposed occurrences with review on to zero; automatic coverage is 41/52, so the remaining cases still require review. See [measured results and limits](docs/leak-evaluation.md).
- A 52-document fictional workflow leak evaluation for both gateways with local review off/on, exact source-span and partial-mask accounting, false-positive/review burden metrics, checked-in results, per-case CI regression checks on all three OSes, and local HTTP request/response verification. Known misses stay in the denominator; see [results and limits](docs/leak-evaluation.md).
- Optional local secret review (`secret_review: true`, `veil review`, and `veil mask --review`). Uncertain prose, multiword credentials and token-like values require an explicit local decision before forwarding; review decisions expire and are scoped to the exact request and session. Browser and terminal review use no remote classifier.
- A second gateway traversal applies values learned later in the supported request to earlier occurrences, with regression coverage for partial masks inside candidate secrets.

- Default coding-secret masking for supported provider key/token prefixes, JWT-shaped strings, Bearer/Basic values in text, labelled credentials, private-key blocks, and URL userinfo. Matches use `API_KEY`, `TOKEN`, `PASSWORD`, `PRIVATE_KEY`, and `CREDENTIAL` placeholders and restore locally. See [formats and limits](docs/coding-secrets.md).
- `Shield.mask(text, field_name=...)` retains context for parsed credential strings. Both gateways apply it to supported tool/data fields; numeric credential fields are refused instead of silently changing their type. Activity summaries expose only the new standard type counts.
- Fictional detection and code/reference regression fixtures, persistent-session and local HTTP round trips for both adapters, and large-input checks. No live credentials or provider calls are needed.

### Fixed

- Concurrent requests no longer evict and close a just-opened session before it is pinned when all older sessions are busy.
- An Anthropic stream that ends before completion now returns an explicit retryable stream error instead of silently ending.
- Known unquoted configuration/object credential properties remain readable while quoted lookalikes and weak bare passwords stay masked. On the unchanged 52-document corpus, extra/inexact masks fall from nine to seven and harmless characters masked from 88 to 48; all 41 automatic masks and exact restoration remain. Review on still holds 12 requests (three harmless), with zero annotated exposures in ready requests. Review off still exposes 11 occurrences; this is not a general accuracy guarantee.
- The review page explains direct-file startup and failed fetch recovery.

- Query credential masks preserve neighboring parameters. Request-wide review now enforces the shared candidate bound across all supported fields.
- Labelled credentials on removed diff lines (for example `-DB_PASSWORD=...`) are masked, preserving the diff marker and exact restoration. The workflow corpus exposed a boundary rule that previously skipped those lines.

## 0.5.0

### Added

- Native Windows ACL creation/validation for private storage, UTF-8 redirected CLI input/output, and macOS/Linux/Windows CI on Python 3.10 and 3.14, including clipboard and installed-wheel workflows.
- `veil --forget-after-run claude` and `veil --forget-after-run codex` use isolated temporary mappings for fresh sessions and remove them on normal exit or handled failure. Client transcripts and existing persistent mappings are unaffected; abrupt termination can leave temporary files.
- Published fictional detection corpus and measurements, compatibility matrix, threat model/storage decision, external beta checklist, and installed-wheel upgrade/rollback checks from 0.4.1.

- Built-in US `SSN` detection for hyphenated numbers and explicitly labelled compact/space-separated numbers. Impossible area/group/serial ranges and common lookalikes are rejected; existing custom `SSN` patterns still override the built-in rules. See [formats and limits](docs/python-guide.md#us-social-security-numbers).
- `veil entities add`, `list`, and `remove` for exact private values, using hidden terminal input or explicit stdin. Lists show counts, edits preserve settings and use atomic owner-only writes, and removal leaves existing conversation mappings intact. See [registration](docs/entities.md).
- One-use client verification prompts via `veil verify` and `verify --check ID`, plus `status --activity` and `status --verification ID`. Evidence requires masking, forwarding, restoration, and a completed response for the actual test request. Gateway activity is bounded in memory with salted session references and counts that include replayed history. Tests expire; gateway restarts clear evidence. See [verification and activity](docs/verification.md).
- Bundled Codex and Claude Code skill with `veil skill install [codex|claude|all]` and conflict-aware removal. The skill calls the installed Python environment for readiness, setup guidance, and local file masking/restoration. Installation does not change routing or enable masking. See [assistant skills](docs/assistant-skills.md).
- Background gateway controls on macOS/Linux: `veil start`, `stop`, `restart`, and `stop --remove`, plus `status --service` and lifecycle state in diagnostics. Starts verify the local gateway, port conflicts leave existing processes alone, and stop requests use private generation records instead of signalling saved PIDs. Codex setup supplies the data folder and provider settings. No automatic login/reboot startup or supervised crash restart is installed. See [operation and recovery](docs/background-gateway.md).
- `veil setup codex` and `veil undo codex` for private backups, comment-preserving configuration edits, and conflict-aware rollback. `veil status` and `veil doctor` check local readiness without model calls or private-value logging; `--json` provides structured results. The optional `desktop` extra supplies the TOML editor while the base library stays dependency-free.
- Authenticated loopback gateway status metadata reports API/auth mode without conversation data. Readiness explicitly does not prove active task coverage.
- A [roadmap to 1.0](ROADMAP.md) with scoped milestones, acceptance criteria, and later features.
- Experimental OpenAI Responses gateway, `veil codex` launcher, and manual desktop configuration. Supports API-key authentication and Codex's existing ChatGPT login. Masks supported text, restores JSON and streamed replies, and preserves masked history. Unknown request shapes, media, hosted tools, stored conversation references, and remote compaction are refused. Returned tool inputs containing known private values are blocked except direct local patches. See [setup and limits](docs/openai-integration.md).
- `veil mask` and `veil restore` for explicit chat workflows, with persistent session labels, stdin/stdout, and optional clipboard access. Warnings prevent output and clipboard replacement.
- Opt-in local and live tests for Codex CLI and the desktop app's isolated app-server runtime. ChatGPT-authenticated live checks passed; live API-key validation remains pending.
- `uv run python -m tests.live.census` checks what a new Claude Code sends: it runs Claude Code through the gateway on four models (`-p` with a subagent, `/compact`, an interactive session under GNU screen, and on Haiku `--json-schema`, MCP with tool search, an image and a PDF, web search and fetch, auto mode, and a check that Claude Code takes a refusal as final). It reports what is new against the census in `tests/gateway_payloads/` and every failure: a refusal, a real value in what left, a reply key the gateway dropped. With `--update`, a clean run refreshes the census and the protocol words, and moves the tested version forward. See Development in the README.
- `RequestMasker.last_generic` lists where the last request had content masked generically; `UnsupportedRequestError.problems` lists every problem of a refused request.

### Changed

- **A Claude Code update no longer breaks `veil claude` by adding something.** Content the gateway has no rule of its own for (a new field, block type, key on a known block, or setting) is masked like any text instead of refused. Only what masking can't reach is refused: a key, a type value or a number that holds personal data, file bytes, and opaque data (signatures, encrypted values) the API didn't send. Tests place fictional values in every such place, carried every way a value can be (as text, a key, a type, an id, a name, a number, file bytes, base64, a data URI), and each is masked, refused, or dropped with its signed thinking block: never sent as it is.
  - Protocol words (`veil.gateway.vocab.WORDS`: the keys, types and schema names Claude Code sends) are exempt from the pass that masks known values glued inside words, so a short registered value such as `pat` can't break `file_path`. Other names that can't be masked (schema property names, setting names, a tool name referred to) are read like ids: a known value of fewer than five characters inside a longer word is taken as chance.
  - A signed thinking block with a field of its own goes out unchanged if nothing in the field would change, and is dropped otherwise, as thinking holding a known value already was; it can't be changed, and a refusal would fail every later request of the conversation.
- **A refusal says what to do.** It names what the gateway couldn't handle (each kind of problem once, with how many times it occurs, up to 50), the Claude Code version that sent it (from the User-Agent), the version veil was tested with, whether to update veil or Claude Code, and whether `/rewind` helps (only when every part is in the conversation). It never quotes a value. When Claude Code exits, `veil claude` lists what it couldn't send, since a background request such as the session title fails without a word. See [refusal recovery](docs/claude-code.md#when-a-request-is-refused).
- **Refusals and the gateway's own failures are final.** They carry `details.error_code: "dlp_request_denied"`, which Claude Code (2.1.283) takes as final: it no longer sends the request again, on the `--fallback-model`, or without streaming. A refusal that lies only in a feature Claude Code can drop (a turn's effort, auto mode's safety checks) stays a plain 400 naming the feature, so it sends the request again without it. A busy data folder ("database is locked") and an unreachable API are still retried.
- **`veil claude` says when Claude Code isn't the version it was tested with** (2.1.283), in one line when it starts, once for each pair of versions, and starts it anyway.
- **A request's settings are checked field by field.** `thinking`, `context_management`, `output_config`, `metadata`, `tool_choice` and `tools` used to go out unchecked, so new text in them left unmasked. Each known field has a rule now, and anything else in them is masked like other content without a rule. `metadata.user_id` keeps its ids as they are and masks the text around them. Names from a set the API may extend (a thinking type, an effort, a service tier, fast mode's `speed`) go on when they hold no data, so a new one doesn't fail every request; `speed` used to be only `fast` or `standard`.
- **The schema you give `claude -p --json-schema` is masked.** Its descriptions and example values (`enum`, `const`, `default`, `examples`) become placeholders, and the reply is restored before Claude Code checks it against your schema. A property name, a `pattern` (read the ways it can spell a value: `^Jan[ ]Nowak$`, `^jane\.doe@example\.(com|org)$`) or a reference holding personal data can't be masked without breaking the schema, so the request is refused. Other tools' definitions still go out as they are.
- **What Anthropic's servers add to a reply goes back as it came.** Web search and web fetch results, server and MCP tool calls, tool search results (`tool_reference`), advisor results, compaction summaries, citations, fallback markers and file sources have rules; a conversation that used web search no longer fails. A block the gateway saw the API send is sent back exactly so (a cache breakpoint Claude Code adds doesn't count), unless its text holds a value you registered. Otherwise its text, titles and URLs included, is masked, and an encrypted value the gateway didn't see is kept only if nothing can be read in it: it must be base64 and hold no detected or long known value, nor decode to text that does. The ledger keeps a digest of what the API sent (table `ledger_seen`).
- **Replies keep going through parts without a rule.** A new kind of tool-call part is held and passed on after the call, instead of ending the reply, unless it holds a placeholder the vault knows. Keys an event or a delta carries without a rule are kept. A reply whose text is JSON (the session title) gets its restored values escaped as JSON, and keeps every other byte. When the gateway ends a stream, the error event says why.
- **The billing line keeps only what Claude Code puts there.** Its header name and `cc_version` are kept only when the version is the client's own (from the User-Agent), and anything else in the line is masked. Its short hash, which Claude Code makes from three characters of the first prompt, is made again from that prompt as masked, or left out, so it can't tell a masked character.
- The gateway answers Claude Code's startup `HEAD /api/hello` itself, instead of forwarding it without its secret (a 401 before), and the browser check refuses only the headers a browser can't leave out (Node's fetch sends `Sec-Fetch-Mode` alone).
- The ledger's purge deletes a conversation as a whole, once nothing in it was written for `retention_days`: an old entry of a conversation still in use is kept.

### Fixed

- Verification observers retain provider-block replay tracking and require every content block to close before treating a streamed reply as completed.
- Linux census process cleanup reads full command lines. Refusal digest storage is bounded to 1,024 recent bodies; older repeats may count again.
- Windows clipboard clearing handles empty text, and PowerShell errors stop the operation.

- **The gateway masks keys and `type` values in tool inputs and safeguards.** A past tool call's input (when the gateway had no record of it) and Claude Code's `safeguards` were masked in their values only: keys went out as they were, and so did every value under a key named `type`, at any depth. A tool input such as `{"type": "jane.doe@example.com"}` or `{"jane.doe@example.com": 1}` (an MCP tool with a `type` parameter, or an object keyed by names or emails) left the machine unmasked, and so did a safeguard `{"type": "Jan Nowak 555-123-4567"}`. Now every key and every string in them is masked; a key or a type that holds no data (a protocol word such as `dangerous_tool_use`) goes on as it is. `/v1/messages/count_tokens` requests are masked the same way.
  - A tool call's input the gateway restored still goes back to the model exactly as the model wrote it, so history and prompt caching don't change. A known value in one of its keys (from before it was masked) is now masked, as one in its values already was.
  - Placeholders in the keys of a reply's tool call are restored like its values (exact placeholders only), so a key the model saw masked reaches the tool as the real value. The hook still checks keys for real values before an MCP tool gets them.
  - Two keys of one object that would mask, or restore, to the same text can't both be kept. Rather than merge them, the gateway refuses such a request (the refusal names where, with keys as masked), and ends a reply with such a tool call, saying so. In practice this takes a model writing a real value next to its placeholder, or a `RequestMasker` whose shield has no `LiteralPlaceholderDetector`.
- Requests that crashed the masker (a role or source type that isn't a string, JSON nested more than 100 levels, `NaN`, `Infinity` or a number too large for a float, a tool id the API couldn't have made) are refused by name, where they failed with a 500 that Claude Code retried.
- A JSON reply sent back when its record couldn't be written to the ledger could leak a value with a quote, a backslash or a line break in it: masked afresh, its escaped spelling wasn't recognised. Known values are found as they are spelled inside a JSON string too.
- A signed thinking block's `cache_control` went out as it came, even with content of its own.

## 0.4.1

### Fixed

- **`veil claude` works on Claude Opus 5.5 and Claude Fable 5.1.** On these models (the `opus`, `fable` and `best` aliases, and `opusplan` in plan mode) Claude Code 2.1.283 sets the effort turn by turn, in the `output_config` of `role: "system"` messages in the conversation. The gateway refused any message field but `role` and `content`, so every request failed with "400 the gateway can't mask messages[1]". It now accepts `output_config` on a system message when it is exactly `{"effort": ...}` with one of `low`, `medium`, `high`, `xhigh` or `max`, and passes it on as it is; the message's text is masked as before. Anything else in it is refused, so no text goes out unmasked that way. A refused effort names `output_config`, which Claude Code takes as a sign to send the conversation again without its per-turn effort, so an effort level added later leaves the session working instead of failing.
- **Fast mode works under `veil claude`.** With fast mode on (`/fast`, or the `fastMode` setting) on Claude Opus 4.8, Opus 5 or Opus 5.5, Claude Code 2.1.283 adds a top-level `"speed": "fast"` to each request (beta `fast-mode-2026-02-01`). The gateway had no rule for it, so every request failed with "400 the gateway can't mask speed: unknown field"; Claude Code falls back to standard speed only when the API says fast mode isn't enabled, so it never recovered. The gateway now passes `speed` on as it is when it is a name holding no data (`"fast"`, `"standard"`, or one the API adds later), and refuses anything else, naming the field but not its value. `veil claude -p` doesn't turn fast mode on: there Claude Code also needs `fastMode` in its `--settings` file, which `veil claude` writes itself.

### Changed

- A message field the gateway has no rule for is named in the refusal, like other unknown fields (`messages[0].clear_at: unknown field`), instead of "a message has only role and content".
- The request census in `tests/gateway_payloads/` now includes what Claude Code sends on Opus 5.5 and Sonnet 5, interactive requests included, each scenario labelled with its model, and a test fails when a recorded message field has no rule. The live masking tests (`VEIL_LIVE_MODEL=opus` and so on) check that the per-turn effort reaches the API, and compare a resumed session's history as the API reads it, since Claude Code sends one reminder as a text block or as plain text depending on where it is.

## 0.4.0

### Added

- **`veil claude`: Claude Code through a masking gateway.** `veil claude [ARGS...]` (or `python -m veil claude`) starts a gateway on a free local port for one Claude Code process, runs `claude ARGS...` through it, and stops it when Claude Code exits. Everything Claude Code sends to the model is masked on the way out: prompts and pasted text, `@`-attached files, every tool result (a failed command's output too), `CLAUDE.md` and memory, the git status, and the account email Claude Code adds. Every reply is restored on the way back, so tools act on real values (an Edit matches the text on disk) while the model only sees placeholders. See "Using it with Claude Code" in the README for what it covers and what it doesn't.
  - Claude Code gets the gateway through `--settings`, which outrank a project's settings, the user's, and the environment. They also turn nonessential traffic, Remote Control and other providers off, keep hooks on, deny tools that send content through Anthropic-hosted services or to other sessions (`PushNotification`, `RemoteTrigger`, `SendUserFile`, `SendFile`, `SendMessage`, `ShareOnboardingGuide`, `DesignSync`, `Artifact`), and run two hooks that fail closed: one checks tool calls for real values (MCP tools listed in `allow_mcp_tools` may receive them), one holds a prompt back unless Claude Code is still routed through the gateway.
  - The gateway listens on 127.0.0.1 only and refuses a wrong Host header, browser requests, and requests without its per-launch secret, which it never forwards. It serves only the model endpoints. Every field of a request has a rule (mask, pass through, or refuse); a request it can't account for is refused in the API's error format, never forwarded, and nothing is printed that could quote a request.
  - A known value is masked wherever it is, even glued to a word (`Jan Nowakem` goes out as `[PERSON_1]em`), and when Claude Code sends a restored reply back as history, the gateway sends the model's own words. Masking is repeatable, so history, prompt caching, and signed thinking stay the same from request to request, and across launches. Thinking that holds a known value (from before it was masked) is dropped, since it can't be changed.
  - The hook checks every tool call but plain file reads and edits: shell commands holding a real value ask first, tools that keep data on this machine go ahead, and any other call holding one is refused. `veil claude` checks that the hooks run before starting Claude Code, refuses options and settings that would bypass the gateway (`--settings`, `--bare`, `--safe-mode`, an existing `ANTHROPIC_BASE_URL`), keeps the gateway's secret off the command line, and passes SIGTERM on to Claude Code; before each prompt a hook asks the gateway to prove it holds the secret, so nothing else on its port can pass for it.
  - Placeholders are kept per Claude Code session in `~/.veil/vault.db`, and the model's replies in `~/.veil/ledger.db` (masked text and hashes only); both are owner-only and purged after `retention_days` unused.
  - Settings come from `~/.veil/config.json` only, never from a project, and are checked strictly: registered values, custom patterns, the user's git name and email (on by default), retention, a system-prompt note about placeholders, and MCP tools allowed to receive real values.
  - `veil gateway` runs a long-lived gateway with a stored secret and prints the settings to point a client at it; `veil forget --session ID` or `--all` deletes stored mappings.
  - The pieces are in `veil.gateway` (`Gateway`, `Sessions`, `RequestMasker`, `ResponseRestorer`, `SQLiteLedger`, `load_settings`, ...).
- `SQLiteVault(path, session=...)` keeps mappings in an SQLite file (standard library only), so they survive the process and can be shared between processes and threads. One file holds many sessions; `clear()` empties only its own, and `purge(older_than)` deletes sessions unused for that long. Writes take the database's write lock, so concurrent processes never give one value two placeholders or hand out a number twice. Each vault keeps a cache that it refreshes only when another connection has changed the file, and a `mask()` or `restore()` call checks the file once and writes in one transaction, so masking against it is about as fast as against a `MemoryVault`. The spellings and merged matches the leak check remembers are stored too, and so is which placeholders are merged, so a new `Shield` never normalizes them. A vault inherited across `fork()` opens its own connection in the child. The file is created owner-only, holds the real values in plain text, and overwrites deleted values.
- `Shield.restore_stream(chunks)` restores a reply that arrives in pieces, and `Shield.stream_restorer()` returns a `StreamRestorer` to feed pieces one at a time (`feed()`, `finish()`, `result()`, `held`). Only text that could still become a placeholder is held back (a bracket and what follows it, under 76 characters); joined, the pieces are exactly what `restore()` gives for the whole text.
- `LiteralPlaceholderDetector(types)` masks text that is already shaped like a placeholder of those types (such as a template's `[EMAIL_1]`), as type `LITERAL`, so it restores to exactly what was written instead of a real value.
- `restore()`, `stream_restorer()`, and `restore_stream()` take `tolerant=` to override `tolerant_restore` for one call, e.g. `tolerant=False` for text that will be written or run, where only exact placeholders should become real values.
- Live tests (`VEIL_LIVE_CLAUDE=1 uv run pytest -m live`) check, against the real Claude Code CLI, the behavior the gateway relies on and the gateway itself end to end.

### Changed

- `mask()` warns about placeholder-like input only when that text is left unmasked. Text that was masked itself (by `LiteralPlaceholderDetector`, or as part of a registered value) restores as written, so it no longer warns.
- Placeholders have a maximum length: entity types are at most 64 characters (`add_entity` and `custom_patterns` reject longer ones), placeholder numbers at most nine ASCII digits, and a rewritten placeholder is only restored with up to eight spaces or tabs of padding inside its brackets. A vault made by an earlier version with a longer type keeps its values, but their placeholders are no longer recognized, so they aren't restored.
- A `Shield` can be shared between threads: its `mask()` calls take turns.
- A pickled `Shield(normalize=True)` no longer holds the values cached by its normalization index; they are rebuilt from the vault.
- `restore()` only looks at the types in the vault when it meets a rewritten placeholder it can't restore.

## 0.3.0

### Added

- `Shield(normalize=True)` gives one placeholder to every spelling of the same value: email addresses that differ only in case; phone numbers written with different separators, with or without `+1`, or with a `(0)` trunk prefix (extensions are kept apart); IPv6 addresses in any form; and card numbers and IBANs with or without spaces. `restore()` writes each value as it was first seen. Values of different types never merge, and names, IPv4 addresses, and custom types stay exact, as does anything that isn't one whole value (`Tel: ...`, `ADMIN_EMAIL=...`). The leak check still knows every spelling it has masked until `reset()` (with a vault other than `MemoryVault`, each `Shield` knows only the spellings it masked itself). Off by default.

### Changed

- Overlapping matches no longer leave part of a value visible. When the match that lost an overlap sticks out past the winner with a letter or digit, the two are masked together as one placeholder of the winner's type, and the entity's `source` is `"merged"`. This replaces the "Partial mask" warning, so `wrap(strict=True)` no longer raises for such input. The matches inside a merged placeholder get no placeholder of their own, but the leak check keeps knowing them (with a vault other than `MemoryVault`, only in the `Shield` that masked them).
- The end of an IP address is no longer read as a US phone number. A number without a country code may not start inside an IPv4 address (`100.123 2222` in `ssh 198.51.100.123 2222`, `123 443 1024` in `198.51.100.123 443 1024`), and the `1` ending an IPv6 address is no longer taken as a country code (`2001:db8::1 555-123-4567`). After `::` or a hex group between colons (`id:42:1 212 200 0123`), that `1` now stays visible while the rest of the number is masked.

### Performance

- Resolving overlapping matches takes linear time. 200,000 detected values used to take about 3.5 s.
- The leak check searches for every known value in about one pass, with an index kept from call to call, instead of scanning the text once per value. Masking 1.3 MB with 48,000 values went from 4.5 s to 0.4 s.
- A large vault costs less per call: with 100,000 stored values, masking a short prompt went from 70 ms to 10 ms.
- Registered values are found in about one pass over the text, however many there are (from 8 on). Detecting 5,000 registered names in 1.2 MB went from 2.2 s to 0.05 s.

## 0.2.0

### Added

- New built-in detectors: `IPV6` (also after a `label:` and before an unbracketed port), `CREDIT_CARD` (issuer prefix and length, printed layout, and Luhn check), and `IBAN` (printed layout, issuing country, and mod-97 checksum). Cards and IBANs may be grouped with no-break, thin, or ideographic spaces.
- Tolerant restore: placeholders the model rewrote, such as `[person 1]`, `[ PERSON_1 ]`, `[PERSON_01]`, `【PERSON_1】`, or a Markdown-escaped `\[PERSON_1\]`, are restored when their normalized form is in the vault. They are listed in the new `RestoreResult.repaired`. Code subscripts like `scores[email1]` are left alone, and `mask()` warns when the input already contains such rewritten forms of a type in use. Turn this off with `Shield(tolerant_restore=False)`.
- `Shield.wrap(llm, strict=True)` raises the new `ShieldError` instead of warning. It raises before calling the model if masking warned, and after the call if restoring warned.
- `Shield(redact_warnings=True)` describes leaked values by type, placeholder, and length instead of quoting them, so warnings and errors are safe to log.
- CI on Python 3.10 to 3.14, a seeded fuzz test, and mypy and pyright in the dev dependencies.

### Changed

- `RegexDetector.entity_types` now includes `IPV6`, `CREDIT_CARD`, and `IBAN`, so text containing them is masked by default.
- A `(0)` trunk prefix (`+49 (0)711 ...`) no longer counts toward the 15-digit limit for phone numbers, so a German or Austrian extension is masked along with the number.
- `[PERSON_01]` is restored as `[PERSON_1]` when that placeholder exists. Before, it was reported as unknown.

## 0.1.0

First release: regex detection of emails, phone numbers, and IPv4 addresses; custom patterns; manually registered entities; an in-memory vault; exact restoring; and the `Shield` API.
