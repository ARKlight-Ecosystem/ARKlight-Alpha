ARKlight Evaluation Report
==========================

:Subject: ARKlight — a Python-first static-site compiler (``pip install arklight``)
:Branches tested: ``main`` (v0.70.1, commit ``7818caa``) and ``alpha`` (v0.70.6, commit ``378995b``, 383 commits ahead of main, single author)
:Repository: github.com/ARKlight-Ecosystem/ARKlight
:Method: Hands-on exercise of the real package in a sandboxed environment — editable install, CLI invocation, generated-output inspection, real-browser (Chromium via Playwright) testing, and a CWE-scoped security pass with proof-of-concept exploitation, not documentation review.

1. Overall verdict
------------------

ARKlight is **further along than a typical pre-1.0 hobby project**. The core compiler, reactive JS runtime, CLI, dev server, and security defaults (CSP + Trusted Types, closed-vocabulary actions/derivations, no ``eval``/``exec`` of user strings) all held up under direct adversarial testing in a real browser. It remains reasonable for personal and hobby sites where a version can be pinned and known issues worked around. It is **not yet suited for work other people depend on**: there is no strict mode, several accessibility gaps ship silently, one real compiler output defect persists across branches, and one genuine security-relevant bug (unbounded decompression) is reachable in the current public release.

Project risk factors: single maintainer, high commit churn on ``alpha``, and GPL-3.0-or-later licensing with a CLI-level license-acceptance gate in addition to the normal pip install-time gate.

2. Confirmed bugs
-----------------

+---+---+---+---+---+
| # | Bug | Severity | Branch(es) | Status |
+===+===+===+===+===+
| 1 | ``List(Repeat(...))`` emits ``<ul><div data-ark-repeat>...<li>...</li></div></ul>`` instead of ``<li>`` directly inside ``<ul>`` | Medium (a11y) | main, alpha | Confirmed live with axe-core, both branches |
+---+---+---+---+---+
| 2 | No silent-gap warnings: missing ``<img alt>`` / unlabeled ``<input>`` build without any warning, no strict mode | Medium (a11y) | main, alpha | Confirmed |
+---+---+---+---+---+
| 3 | ``javascript:`` hrefs pass through into HTML unsanitized | Low (mitigated) | main, alpha | Confirmed present in markup, but **confirmed non-exploitable**: real Chromium's shipped CSP (``script-src 'self'``) blocks execution at click time with a clear console violation |
+---+---+---+---+---+
| 4 | Default ``<input>`` border contrast is 1.25:1 against white, below WCAG 1.4.11's 3:1 minimum for non-text contrast | Low (a11y) | main, alpha | Confirmed via computed WCAG contrast math |
+---+---+---+---+---+
| 5 | No ``prefers-color-scheme`` or ``prefers-reduced-motion`` handling in the default stylesheet | Low | main, alpha | Confirmed |
+---+---+---+---+---+
| 6 | ``arklight search``'s "nothing close enough to suggest" message tells the user to run ``arklight --search <name>``, a flag that doesn't exist at the top level (exits 2) | Low (docs/UX) | main, alpha | Confirmed in source (``arklight/cli/search.py``) and by reproduction |
+---+---+---+---+---+
| 7 | Bare ``arklight`` (no subcommand) prints usage and exits ``0`` instead of a conventional nonzero code | Low (UX) | main, alpha | Confirmed |
+---+---+---+---+---+
| 8 | ``format_summary_block()`` in ``arklight/experimental.py`` unconditionally prefixes every feature's note with ``"Legacy API detected: {id}"``, even for the 4 of 8 registered features (``script-extension``, ``provider-integration``, ``provider-scripts``, ``fetch-json``) whose own note explicitly opens with *"Not a legacy API — ..."* | Low (cosmetic) | alpha (not present on main — these features don't exist there yet) | Confirmed in source and by reproduction |
+---+---+---+---+---+
| 9 | ``Site(trusted_fetch_origins=[...])`` is validated for shape at construction time but **never threaded through** ``compiler/pipeline.py``'s call into ``build_website_ir(...)`` — the allowlist has no effect; every cross-origin ``Action.fetch_json`` URL is rejected regardless of what's listed | Medium (functional, fails safe) | alpha only (``fetch-json`` is alpha-only) | Confirmed by tracing the full call signature and by reproduction |
+---+---+---+---+---+
| 10 | The cross-origin rejection above raises a bare ``ValueError`` instead of ``CompileError``, so it bypasses the CLI's intended ``"ARKlight build failed: <message>"`` path and instead hits the last-resort "unexpected error, please file an issue" handler for a case that is actually documented, deliberate validation | Low (error-handling UX) | alpha only | Confirmed by reproduction and by reading ``arklight/cli/main.py``'s exception handling |
+---+---+---+---+---+
| 11 | **``arklight unpack`` has no size/ratio check between ``unseal()`` and ``zipfile.extractall()``** (``arklight/packer/bundle.py``). A 51 KB crafted ``.ark`` file expands to 51 MB on disk (1,026×) in ~0.3s via the real CLI; a 500 KB file expands to 501 MB (~1,034×) in <1s. No cap, no warning, no slowdown at either ratio. ``.ark`` bundles are explicitly designed to be shared/distributed, so this is a real disk-exhaustion DoS against anyone who runs ``arklight unpack`` on a file from an untrusted source. | **Medium (security, CWE-770)** | **main and alpha — identical code on both, independently reproduced on each** | Confirmed via direct PoC, twice, through the real CLI (not just internal functions) |
+---+---+---+---+---+

On the record correction
~~~~~~~~~~~~~~~~~~~~~~~~

An earlier pass (not mine) characterized the zip-bomb finding (#11) as alpha-only. I independently re-ran the exact same crafted ``.ark`` file against ``main`` (v0.70.1) after re-installing it fresh, and reproduced the identical result (51 MB expansion from a 51 KB file). The vulnerable code — ``zf.extractall(output_dir)`` with no size check — is byte-identical on both branches. **This affects the current publicly released package**, not just the development branch.

3. Verified NOT exploitable / not real defects
---------------------------------------------

Tested with actual proof-of-concept attempts, not just source reading:

* **Zip-slip (CWE-22)**, same ``extractall`` call — ``../../../tmp/x`` and absolute-path member names are both contained inside the output directory. This is CPython stdlib ``zipfile`` behavior, not anything ARKlight itself does — worth noting the safety here isn't the project's own.

* **Path traversal via Markdown asset references (CWE-22)** — 10 payloads including raw traversal, percent-encoding, and backslash variants, all correctly blocked by ``posixpath.normpath``. Even a hypothetical bypass couldn't disclose files: asset copying (``shutil.copytree``) and reference-string resolution are fully decoupled — the string only ever affects emitted ``href``/``src`` text, never which files get read from disk.

* **Stored XSS via raw HTML in Markdown (CWE-79)** — ``<script>``, ``onerror=``, and ``javascript:`` href payloads all built through a real ``arklight build`` and checked in the compiled output: every one rendered as escaped text (``&lt;script&gt;...``), never executed.

* **Default CSP is stronger than typical** — every generated page ships ``script-src 'self'; object-src 'none'; base-uri 'self'; trusted-types default arklight-htmx; require-trusted-types-for 'script'``. Confirmed in a real Chromium instance: zero CSP violations during normal reactive-JS use (counter, computed/derived state, two-way binding, list add/remove), and the one adversarial payload tested (``javascript:`` href) was actually blocked at click time by this CSP, with a clear console error.

* **ReDoS in inline-markup regex (CWE-770)** — timed 5K→320K character pathological inputs (unclosed markers, backtick storms). Scaling was linear throughout; no catastrophic backtracking.

* **Arbitrary file read via ``# include <...>`` (CWE-22)** — this is a closed, enumerated vocabulary (``stdlib.ARKlight``, ``markdown.ARKlight``, ``acc.<dotted.module.path>``), not a filesystem path primitive. ``/etc/passwd``, ``../../etc/passwd``, and ``file://`` URIs are all rejected outright.

* **``exec()`` on the entry site file** — reviewed, not a finding. This is the same trust model as ``python site.py``; the person invoking the build already authored or chose to run that code.

* **``yaml.load`` / ``pickle``** — absent from the codebase entirely. Frontmatter uses a restricted, stdlib-only ``key: value`` reader.

* **Landmark/region a11y finding from an earlier pass** — was the test author's own missing ``Header``/``Nav``/``Main``/``Footer``, not a real defect. With proper landmarks, axe reports 0 violations across 25 rules.

* **mypy failure** — caused by a missing ``py.typed`` marker (import-untyped), not a real typing gap. Passes with ``--ignore-missing-imports``.

* **Color contrast (body text, muted text, links, buttons)** — all pass WCAG AA, computed directly from the default stylesheet (17.06:1, 6.56:1, 6.29:1, 7.90:1 respectively).

4. CLI / tooling surface — tested and working as documented
----------------------------------------------------------

* ``build``, ``pack``, ``unpack``, ``pwa``, ``deploy``, ``new``, ``search``, ``live-streaming`` all have accurate ``--help`` text matching real behavior.

* Error paths (missing file, syntax error, missing ``Site()``, missing bundle) all exit ``1`` with a clean one-line message and a ``--debug`` pointer — never a raw traceback (except for findings #9/#10 above).

* ``arklight new`` scaffolds both ``simple`` and ``production`` templates correctly; ``production`` genuinely separates concerns (``components/``, ``content/``, ``pages/``, ``tests/``).

* ``arklight.config.py``: scoped to exactly one file, not searched in parent directories, unknown config sections warn rather than error or silently no-op.

* ``arklight search`` (component schema lookup) and its ``--serve`` stdio JSON-RPC-style server both work correctly, including a real weighted multi-signal ranker (lexical/structural/usage/known-typo) with transparent scoring.

* ``arklight live-streaming --subscribe`` (the dev server, absorbing the former separate ``cctv`` command via ``--channel``): real HTTP server + SSE channel both verified live. **Survives a syntax error completely** — stays up and serving (HTTP 200 throughout), logs one clean parse error, and recovers automatically on the next valid save, with no restart needed. ``--status``/``--unsubscribe`` correctly report "not subscribed" against a dead session rather than trusting a stale PID.

* ``arklight deploy --dry-run``: correctly builds first, auto-derives a normalized Cloudflare Worker name and today's compatibility date, and prints the exact ``wrangler deploy`` command without running it — verified with a real Wrangler install.

* ``arklight pwa``: generates a correct ``manifest.json`` and ``sw.js`` with an accurate precache list; correctly warns when no icon is given.

* **``Provider``** (``Site(provider=...)``, ``arklight/provider.py``): a declarative, no-vendor-code, no-network-call interface. Verified output is byte-identical with and without a declaration except for one ``arklight.js`` reminder block, one frozen ``window.ARKLIGHT_PROVIDER`` object, and one ``sbom.txt`` entry. Validation (unknown capability, malformed ``custom:`` label, empty name) all reject correctly with clear messages.

* Every build emits an informally SPDX-shaped ``sbom.txt`` manifest that is honest about its own limitations in its own header comment.

5. Not yet independently verified
---------------------------------

* The nav/footer cross-authoring-mode inconsistency reported in Markdown-authoring (``markdown-production``) mode — flagged by an external pass as a functional (non-security) bug, not yet reproduced here.

* The ``.arklight/`` Project Knowledge store's claimed symlink/traversal hardening — reportedly dormant (nothing imports it outside its own tests yet).

* A real Cloudflare deploy (tested only via ``--dry-run``).

* Windows support.

* The ``--emit-arklight`` binary IR snapshot round-trip.

* Upstream issue-tracker status for any of the 11 bugs above — a search during an earlier pass found no existing tracker entry for the Repeat bug, but nothing has been filed yet.

6. Recommended fixes, in priority order
---------------------------------------

1. **Cap decompressed size in ``arklight unpack`` (bug #11)** — add a per-entry and total uncompressed-size limit before ``extractall()``, mirroring the nesting-depth cap (``DEFAULT_MAX_NESTING_DEPTH = 8``) already used elsewhere in the codebase (``preamble.py``). This is the only finding with real security weight and it ships in the current public release.

2. **Fix ``List(Repeat(...))`` markup generation (bug #1)** — the only cross-branch, confirmed compiler-output defect with real accessibility impact.

3. **Wire ``trusted_fetch_origins`` through to the IR builder (bug #9)** — currently the documented allowlist mechanism for an experimental feature does nothing at all.

4. **Change the cross-origin fetch rejection to raise ``CompileError`` (bug #10)** — one-line fix, restores the intended clean error path.

5. **Fix the ``arklight --search`` → ``arklight search`` message (bug #6)** — one-line fix in ``arklight/cli/search.py``.

6. Everything else (#2, #4, #5, #7, #8) is lower-severity polish: accessibility warnings/strict mode, dark-mode/contrast defaults, exit-code convention, and a cosmetic message bug.
