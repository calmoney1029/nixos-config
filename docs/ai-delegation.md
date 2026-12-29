# AI delegation research

Rollout began 2026-12-28 after installation approval. The pinned packages are installed in the user Nix profile, the local service is enabled, Qwen2.5-Coder 3B is downloaded, the `ai-task` wrapper and Codex skill are installed, and Google authentication succeeded after a transient DNS timeout.

## Authentication persistence

On 2026-12-29, Antigravity returned an authentication error after a laptop restart. A new interactive authorization using `agy login --no-browser` succeeded and `agy login --status` passed from a separate CLI process. The CLI wrote its persistent OAuth credential file under `~/.gemini/antigravity-cli/` with owner-only mode `0600` on the ext4 home filesystem. The desktop login keyring was unlocked when checked. No credential values, authorization codes or passwords were recorded.

After the next normal reboot, verify `agy login --status` before starting a cloud worker. If the login keyring is locked after PIN login, unlock the existing keyring before attempting a fresh OAuth login. Keep the native credential storage and login-keyring security intact. Persistence across the next reboot remains to be verified.

## Architecture

Codex remains responsible for task decomposition, acceptance criteria, reviewing diffs, running verification and reporting to the user. Use direct shell and API calls for delegation so that each worker can operate independently of the Codex conversation.

| Worker | Initial tasks | Interface |
| --- | --- | --- |
| Ollama | Summarize bounded log excerpts, draft documentation, propose tests and explain small code excerpts | Local HTTP `/api/chat` |
| Google Antigravity | Lead substantial implementation, difficult debugging, design proposals, multi-file refactors and focused tests in an isolated Git worktree | `agy` headless JSON mode |
| Codex | Define objectives, resolve consequential trade-offs, verify evidence, integrate changes and handle escalation | Existing Codex workflow |

Use deterministic tools for searches and measurements. Give workers the smallest relevant input, explicit scope, acceptance criteria and a short expected result. For edits, use a worker-specific worktree on a separate branch and review the resulting diff before merging. Keep repository secrets, credentials and production operations outside worker assignments. Cloud delegation sends the task and potentially relevant repository content to Google.

## Historical user-profile installation

The following records the initial rollout. Permanent package declarations now live in `flake.nix`; see the README for the migration.

The pinned nixpkgs revision `6aa7b2cef3e53e8098d6f01a7dc8f54b350f4957` resolved `ollama-cpu` 0.40.17, `antigravity-cli` 1.5.13 (`agy`) and `antigravity-acp` 1.4.1. The first two built and installed successfully. The CLI is sufficient for the initial manager.

The laptop has an i5-9300H (4 cores, 8 threads), 15 GiB RAM, 412 GiB free disk space at inspection, and a GTX 1650 Mobile using nouveau. Start with CPU inference. CUDA requires a compatible NVIDIA driver and a separately approved system change. Evaluate the Vulkan package independently if CPU performance is insufficient.

The flake exposes `ollama-cpu` and `antigravity-cli`. This avoids a NixOS system activation. `systemd/user/ollama-local.service` binds Ollama to `127.0.0.1:11434`, disables cloud features and limits parallel model loads. Start with `qwen2.5-coder:3b` (approximately 1.9 GB); compare a 7B model only if quality or throughput warrants it. The initial model uses a 4K context and one-minute idle unload.

Installation and smoke check commands (run from the repository root):

```sh
nix build --no-link "path:$PWD#ollama-cpu" "path:$PWD#antigravity-cli"
nix profile add "path:$PWD#ollama-cpu" "path:$PWD#antigravity-cli"
mkdir -p ~/.config/systemd/user ~/.local/bin ~/.agents/skills/ai-delegation
ln -s "$PWD/systemd/user/ollama-local.service" ~/.config/systemd/user/ollama-local.service
systemctl --user daemon-reload
systemctl --user enable --now ollama-local.service
ollama pull qwen2.5-coder:3b
ln -s "$PWD/scripts/ai-task.py" ~/.local/bin/ai-task
install -m 600 codex/skills/ai-delegation/SKILL.md ~/.agents/skills/ai-delegation/SKILL.md
agy --settings '{"useG1Credits":false}'
printf '%s\n' 'Reply with exactly OK.' | ai-task ollama
printf '%s\n' 'Reply with exactly OK.' | ai-task antigravity --cloud --cwd /tmp
```

## Manager implementation and acceptance

`ai-task ollama` answers from a targeted excerpt on standard input; `ai-task auto` asks Ollama to decide whether it can complete a text-only task from the input. Explicit `--cloud` enables Antigravity escalation. Adding `--cwd PROJECT` to `auto` routes workspace-dependent requests directly to Antigravity when cloud use is authorized. Text-only escalation uses an empty temporary workspace. `ai-task antigravity --cloud` directly delegates cloud investigations, skipping local routing overhead where appropriate. Antigravity receives the original instructions, uses its sandbox in plan mode, and requests disabled credit overages in session settings. `--edit` requires a clean linked Git worktree and uses `accept-edits` with `proceed-in-sandbox`; independently review edits and tests. Worker prompts use stdin, and the wrapper returns compact JSON with worker identity and a per-worker deadline. The usage log contains metadata only at `~/.local/state/ai-task/usage.jsonl` (or XDG_STATE_HOME). Ollama inference is limited to one task at a time. Escalation without consent to cloud returns exit 3.

Antigravity is the default lead worker for substantial engineering, including hard tasks with clear scope and verification. It can investigate causes, propose architectural alternatives, implement changes and report test evidence in one coherent assignment. Codex provides objectives, constraints and acceptance criteria, reviews consequential decisions and actual diffs, independently verifies results, and integrates changes. Escalate to Codex when critical judgment, unresolved failures, conflicting evidence, exhausted quota or review cost warrants it. Give a focused repair assignment when a recoverable failed check justifies another worker call. Choose a longer bounded timeout for substantial work, for example `--timeout 900`. Group related work to reduce repeated cloud startup context. The installed `ai-delegation` skill guides future sessions. Existing project notes provide durable memory; use targeted retrieval before passing context to a worker. A full persistent queue, caching, automatic cross-worker iterative retries and adaptive quota-based model selection are deferred until a representative benchmark shows they save usage.

## Initial verification

| Check | Result |
| --- | --- |
| Pinned Nix package builds and user profile installation | Passed |
| Ollama service, loopback API and local-only mode | Passed |
| Ollama exact reply / summary | Passed in 3.74 s (cold model) / 4.50 s |
| Ollama escalation of repository-edit request | Passed in 8.41 s, exit 3 |
| Antigravity headless exact reply | Passed in 9.09 s; reported 9,751 total tokens |
| Antigravity clean linked worktree edit | Passed in 14.89 s; reported 14,790 total tokens; exact diff verified, original fixture unchanged |
| Workspace-dependent automatic routing | Initially failed: local model invented file contents. Added deterministic routing via `--cwd` and tightened the local system prompt. Retest passed: no-cloud request escalated, authorized cloud request returned the exact fixture content. |
| Text-only cloud escalation protocol | Mocked test passed: forwards the original prompt via stdin in an empty temporary workspace. |

Ollama loaded approximately 2.2 GB into CPU memory at 4K context and generated about 12 tokens/s on the summary and escalation tests. Antigravity's reported startup context is substantial even for a trivial task, which favors local inference and deterministic tools for short prompts. Do not infer Codex savings from these worker smoke tests. Compare representative tasks from the current workflow with and without delegation, measuring correctness, wall time, worker quotas and Codex usage using existing usage tooling. Adopt task categories that show real savings after review overhead.

To pause the local worker, run `systemctl --user disable --now ollama-local.service`. To re-enable it, run `systemctl --user enable --now ollama-local.service`. User-profile packages can be removed individually with `nix profile remove ollama-cpu antigravity-cli` if desired. These changes do not require system activation. Keep the project files as the reproducible configuration.

## Pre-benchmark optimizations

- Each dispatch has a task ID. Worker metadata groups all routing and continuation calls under that ID, enabling per-task comparisons. For a focused repair, retain the original worker-owned linked worktree, check for intervening edits, and use `ai-task antigravity --cloud --edit --cwd WORKTREE --resume TASK_ID`. The dispatcher checks that the recorded workspace and mode match, then passes the recorded conversation ID to Antigravity. Initial edits still require a clean linked worktree. Do not run simultaneous edits in one worktree. Conversation reuse is intended to reduce repeated context acquisition; measure actual savings.
- `--result-file PATH` exclusively creates a private file for the complete response, allowing compact Codex handoffs without losing larger reports. The usage log stores metadata only, which now includes task identity and cloud workspace and conversation identifiers. Reserve full reports for substantial work and request a compact handoff with changed files, tests and outstanding risks.
- Pre-benchmark offline tests passed for continuation in the same dirty linked worktree, rejection of an unrelated workspace or unknown task ID, rejection of a dirty initial worktree, grouped usage, private output permissions and protection against overwriting existing result files. Avoid adding a queue, larger local models, GPU driver changes or a new context platform until representative measurements justify them.

## Controlled benchmark, 2026-12-28

Run `scripts/benchmark-ai-delegation.py --model gpt-6.2-sol --effort medium` to reproduce the local summary, two independent Codex trials and live repair. Run it with `--optimized-only` to repeat the completion-driven manager trial. These commands consume the relevant cloud quotas. Both implementations used identical synthetic Python fixtures and the same Codex model and effort. Independent checks required all seven tests to pass, unchanged tests, an in-scope Git diff and clean diff whitespace. Private artifacts are in `/tmp/ai-delegation-bench-nadfk6jp` and `/tmp/ai-delegation-bench-7eri1rtj`; these paths are temporary.

| Trial | Wall time | Codex total tokens | Codex uncached input | Codex output | Codex tool calls | Result |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Direct Codex | 22.60 s | 63,139 | 4,060 | 661 | 4 | Pass |
| Delegated, repeated status polls | 70.17 s | 288,819 | 7,648 | 1,090 | 19 | Pass |
| Delegated, completion-driven wait | 71.38 s | 37,504 | 4,059 | 397 | 2 | Pass |

The unoptimized manager repeatedly queried the worker while it ran (11 execution and 8 wait calls). The optimized manager ran worker, diff and independent tests in one shell command with terminal polling inside the same tool cell. It needed one execution and one wait call. This reduced reported gross Codex tokens by 40.6% compared with direct Codex and 87.0% compared with the original delegated trial. Uncached input was effectively equal to direct Codex; uncached input plus output fell from 4,721 to 4,456 (5.6%). Cached-token quotas and billing may weight these categories differently. Delegation was approximately 3.16 times slower on this small fixture. No general token savings rate is established by one trial per configuration.

The local summary retained the required counts and cause in 6.66 seconds using 90 prompt and 22 generated Ollama tokens. Antigravity reported 27,626 and 30,978 total tokens for the original and optimized implementations respectively. Its follow-up acceptance-change task reused the same conversation and task ID, passed the original seven tests and additional threshold/validation checks, and took 31.68 seconds with 40,011 reported Google tokens. No second Codex agent session was used for that repair. Conversation reuse was verified; its independent token savings have not been measured.

Adopt completion-driven waiting immediately. Treat the completion result as the manager's wake-up signal; deterministic waiting and verification consume no additional model turns until a result or outer tool yield. Keep the existing tool cell active for normal-duration tasks. The detached `ai-wake` supervisor described below is now available for longer jobs and grouped completion. Use direct work on small tasks where wall time or uncached budget matters more. Assign substantially harder, independently verifiable work to Antigravity in coherent batches and compare actual per-task Codex counters before expanding further.

## One-operation engineering runner

`ai-work` (installed at `~/.local/bin/ai-work`) combines worktree creation, delegation, independent verification and completion reporting. The source repository must be clean and committed; the original remains untouched. Pass the intended edit scope and trusted local acceptance commands explicitly. For example, from the relevant project:

```sh
printf '%s\n' 'Implement the feature described in the current project specification.' | \
  ai-work --cloud --repo "$PWD" --allow-path src --check 'python3 -m unittest -q' \
  --timeout 900 --completion-file /tmp/my-ai-work-completion.json
```

Repeat `--allow-path` and `--check` for additional scopes and commands. `--check` is parsed as argv without shell interpretation. `--repair-once` authorizes one same-conversation repair when a check fails and the worktree branch, base commit and allowed paths remain valid. Timeouts, unavailable commands, out-of-scope changes and worker errors are surfaced rather than retried. Verification executes only after scope validation. The worker worktree is retained for review and integration; no automatic merging occurs. Per-job private check logs, full worker responses and completion metadata are stored under `~/.local/state/ai-task/jobs` (or XDG_STATE_HOME). `--completion-file` optionally publishes an atomic private marker at an explicit new path. The command exits when it is ready. Use `ai-wake` to group independent worker completions and resume a named detached Codex session.

Mock tests passed for isolated worktree creation, permitted scope, rejection of protected-path changes, dirty-source preservation, grouped continuation repair, no retry on missing check command, and private completion markers. A live one-file smoke task passed worker scope, independent acceptance, source-repository preservation and completion publication in 25.67 seconds. During that trial Antigravity reported that its sandbox server reset, and it used an automatic unsandboxed fallback under `auto` mode. The dispatcher was then switched to `accept-edits` with `proceed-in-sandbox`, `allowNonWorkspaceAccess=false`, and disabled credit overages. A repeat live task passed in 24.49 seconds, reported 20,194 Google tokens and correctly left shell verification to the manager when the sandbox connection reset. The underlying Antigravity sandbox-server fault on this NixOS host remains unresolved. The runner's deterministic checks work independently, and the worker can still edit workspace files. Treat the newer permission mode as a change from the earlier benchmarks; the token impact on substantial tasks has not been measured.

The completion-driven skill is condensed to reduce repeated instruction context. For subsequent engineering work, prefer this runner where the committed source, change scope and acceptance commands are known. Use direct `ai-task` for investigations and existing worktrees.

## Three-AI optimization review, 2026-12-28

Codex reviewed the installed code and measured trials, Ollama reviewed a bounded metrics summary with a targeted follow-up, and Antigravity read a five-file dispatcher/benchmark/skill/documentation snapshot in plan mode. The local review proposed input processing, exact-input caching and parallel batching; the cloud review found specific code reliability gaps. Private raw responses are temporarily available under `/tmp/ai-optimization-review.VvTefdis`. Task IDs: Ollama `8771ebf54ffe4f379d615c738a2235c6` and `3943b1093e254d969141b6689bcfc02f`; Antigravity `1c54cbf52d2142278c6c9ae33f7e6afd` (40,417 reported Google tokens). The local model's follow-up arithmetic was incorrect: eliminating a measured 2.31-second load from a 6.66-second cold request would theoretically reduce its elapsed time by 34.7%, holding other work constant. No measured savings from a five-minute keep-alive or a cache are established.

### Applied improvements

- Antigravity's protocol reader tolerates non-JSON warning lines and records parse warnings, exit codes and categorized failures (quota, authentication, network, sandbox, timeout, protocol, worker). Raw stderr stays in process memory; it is omitted from metadata and manager results to avoid exposing sensitive diagnostics. Structured errors include the task ID.
- Normal SIGTERM cancellation propagates to worker/check processes, retaining the worktree, recording canceled cloud usage when available, and publishing a canceled completion event. SIGKILL and power loss still require durable external job supervision.
- Repair prompts now include bounded, syntactically constrained failed test identifiers when available. Raw check output stays in private local logs. Git whitespace diagnostics are retained locally. This gives a worker that cannot run shell commands more evidence without indiscriminately uploading logs.
- Completion results now include a bounded tracked diff stat, untracked paths and changed-path evidence on failure or cancellation when the worktree is available. The inline worker report is capped at 2,000 characters if a full result file exists. Review the actual diff before integration.

Mock regression tests passed for noisy JSONL, quota/network classification without raw diagnostic leakage, canceled worker process cleanup, canceled completion marker and partial changes, failed-test identifier extraction without raw test output, and existing independent checks. No additional live worker benchmark was run for these code changes.

### Prioritized follow-up experiments

| Priority | Proposal | Evidence and acceptance check |
| --- | --- | --- |
| 1 | Durable detached job supervision and batched wake-ups | Implemented and tested below using an explicit persisted session ID, durable claims, grouped jobs, idle-turn checks and one read-only wake-up. |
| 2 | Representative `ai-work` benchmark and lower-effort manager trial | The measured 40.6% gross reduction was for a small synthetic fixture; uncached input was effectively equal. Compare the newer runner on a substantial multi-module task with medium versus low manager effort and identical independent correctness checks. Track gross, cached, uncached and output counters plus elapsed time and review cost. |
| 3 | Optional cloud quota budget and no-worker-shell mode | Google startup/repair usage is substantial, and sandboxed commands currently reset on this host. Measure a configurable no-worker-shell workflow with manager checks and bounded failure identifiers. Use a configurable call/observed-token admission budget if real quotas warrant it; such a budget cannot cap the unknown tokens of a call already in flight. |
| 4 | Targeted local context and warm-model bursts | Try longer keep-alive only during a burst (2.2 GB resident; observed cold load 2.31 s). For confirmed repeated text-only tasks, consider a bounded cache keyed by model digest, prompt, options and exact input hash; never reuse results after relevant inputs change. A local tokenizer library cannot change the remote model's tokenization; reduce semantic input instead. |

Disk utilization was about 8% and agent state was approximately 32 KB at inspection, so artifact garbage collection is not currently a capacity bottleneck. The sandbox server's underlying NixOS failure requires separate host-level diagnosis; the workspace-only verification workflow remains functional.

## Detached completion-driven Codex wake-up

`ai-wake` is installed in `~/.local/bin` and runs a transient systemd user service for each explicitly submitted batch. Default parallelism is two jobs. Worker execution, timeouts, completion collection and idle checks are deterministic Python operations; Codex makes one inference turn after the entire batch reaches terminal states. The callback uses the exact persisted local Codex session UUID, in read-only mode with approvals disabled, to review results. It cannot automatically integrate repository edits; the user can return to the same saved session for implementation decisions. Do not submit to a session that will remain actively in use. The supervisor checks for a completed/aborted last turn and stable session log before resuming; a session-specific lock serializes callbacks. Leave the original session idle after submission. The local CLI's `CODEX_THREAD_ID` environment variable was verified against the session directory on this workstation.

Create a private manifest (for example with `umask 077`) containing independent tasks. Use explicit absolute paths for workspace and artifact options. The following example uses synthetic text and a disposable investigation workspace at `/tmp/worker-snapshot` (create it before submitting):

```json
{"jobs":[
  {"name":"local-summary","command":["ai-task","ollama"],"prompt":"Summarize: 12 tests passed, 2 failed."},
  {"name":"cloud-review","command":["ai-task","antigravity","--cloud","--cwd","/tmp/worker-snapshot"],"prompt":"Review the provided project snapshot and identify potential correctness issues."}
]}
```

```sh
ai-wake submit --session "$CODEX_THREAD_ID" --manifest /path/to/private-manifest.json
ai-wake status BATCH_ID
ai-wake cancel BATCH_ID
ai-wake recover BATCH_ID
```

Use `ai-work` with an explicit absolute `--repo`, allowed paths and verification commands for edits. A batch rejects duplicate edit worktree targets. The manifest stores prompts privately under `~/.local/state/ai-wake/batches` (or XDG_STATE_HOME), alongside per-job results, completion markers, wake logs and usage counters. `status` reads durable metadata without invoking any AI. `cancel` stops the named unit without starting a new wake. `recover` starts an interrupted supervisor only on explicit request: already completed jobs are reused, started jobs lacking terminal evidence are marked interrupted, and a previously claimed wake is never automatically repeated. If the supervisor or machine crashes after the wake is claimed, the result is uncertain until inspected. Batch output is bounded, with a pointer to the full local completion bundle for large batches. Each callback is a real Codex inference turn that consumes quota.

The systemd user manager is active, with `Linger=no`. Transient jobs survive closing the initiating terminal while the user manager remains running. They do not survive power loss or termination of the user manager automatically; the durable state supports explicit recovery. This integration resumes local persisted CLI sessions, rather than guaranteeing an automatic update in every UI's open conversation display. Use the named saved session or the batch `wake.jsonl` for the callback response.

### Verification

- Mock systemd batch: two independent workers, one failure, active-turn gating, one exact-ID wake and duplicate suppression passed. The cancel/recover tests passed without model calls, including an interrupted started job and previously claimed wake.
- Live disposable session `01a2bea6-24eb-7cc3-9fc0-0e5046b85c71`: batch `83395c60d0d44683b178dcac48395abc` ran Ollama and Antigravity concurrently; both returned their expected smoke-test responses (5.01 and 6.01 seconds). One subsequent Codex turn resumed that exact session, summarized both outcomes and made no new worker calls. Recorded wake input 22,948 (20,082 cached), output 129 tokens. A repeat supervisor invocation produced no duplicate turn. The private completion marker had mode 0600. This demonstrates actual detached completion-driven resumption; savings over active-session waiting for substantial real jobs remain to be measured.

## Compact communication protocol v1

The shared `scripts/ai_protocol.py` defines a validated versioned JSON task envelope and response schema. The models still use language for objectives and reasoning; exact scope, data, file references, exit codes, named metrics and completion status travel as structured data. `ai-task --task-json` reads a task on stdin; `ai-work` always constructs an envelope (plain objective input remains supported) and accepts `--task-json` for additional structured input. `ai-wake` manifests support a `task` object in each job in place of `prompt`, and pass structured metrics and issues to the single compact wake-up. Existing plain-text jobs, manifests and saved results remain readable.

```sh
printf '%s\n' '{"v":1,"objective":"Report counts as numeric metrics.","data":{"passed":47,"failed":2},"metric_keys":["passed","failed"]}' | ai-task ollama --task-json
```

Task fields: required `v` (1) and `objective`; optional `kind` (`task` or `repair`), `constraints`, workspace-relative `files`, `scope`, `checks` (argv arrays), structured `data`, text `evidence`, `metric_keys`, `failed_checks` and `diff_check`. The worker receives the compact envelope with a response schema. `ai-work` derives `scope` and `checks` from explicit CLI options and rejects inconsistent envelope values. Repair sends check indexes, numeric exit codes and bounded test identifiers rather than narrative or arbitrary log text. Ollama has no filesystem access; provide relevant evidence rather than relying on file references for local inference. Direct cloud tasks retain explicit cloud permission and workspace requirements.

Worker results include `v`, `status`, `task_id`, `worker`, `response`, `issues`, optional numeric `metrics`, and truncation/artifact metadata. `complete`, `blocked`, and `escalate` distinguish a finished task from missing capability/evidence. Requested metric names are validated; duplicates and missing metrics on successful responses are rejected. `ai-work` adds independently observed scope, Git diff, changed files and test exits; model-generated metrics or assertions are not substitutes for deterministic verification. Structured full result files retain all issues and metrics, while compact results bound them. Existing exit codes are preserved for text tasks; structured escalation exits 3, a blocked task exits 4, and errors exit 1.

Verification: a first live Ollama request returned the correct counts in prose without numeric fields, motivating explicit `metric_keys` and schema validation. Retest returned `metrics:{"passed":47,"failed":2}`. The live Antigravity metric request returned the same verified map. A structured `ai-work` edit referenced `status.txt`, changed only that file in its own worktree and passed the independent check; the original stayed clean. The mocked integration exercised structured repair evidence, scope consistency, task/result validation and both legacy and structured detached manifests. No new automatic Codex wake benchmark was needed for this protocol change; wake-summary metric forwarding was checked offline. Actual Codex token savings from the protocol itself remain unmeasured. The schema adds some worker-side input overhead, so use only fields that serve the task and avoid repeated contextual prose.

## Protocol A/B benchmark, 2026-12-28

Run `scripts/benchmark-ai-delegation.py --model gpt-6.2-sol --effort medium --protocol-ab` to compare current text and v1 communication. Both engineering arms use the same completion-driven manager instructions, model/effort, isolated Git fixture, Antigravity permission mode and independent acceptance criteria. Each uses one Antigravity request. The local metric trials use reversed order in a second pair after a warm-up. Private raw artifacts are in `/tmp/ai-delegation-bench-2w5_t50t`; `report-interpreted.json` preserves the corrected analysis alongside the original output.

| Measure | Text | Structured v1 |
| --- | ---: | ---: |
| Engineering correctness | 7/7 tests | 7/7 tests |
| Codex total reported tokens | 37,434 | 37,314 |
| Codex uncached input | 3,989 | 3,806 |
| Codex output | 407 | 426 |
| Codex uncached input + output | 4,396 | 4,232 |
| Codex tool calls | 2 | 2 |
| Antigravity reported total tokens | 35,657 | 26,369 |
| Antigravity cache-read tokens (reported separately) | 34,082 | 43,383 |
| Engineering wall time | 54.26 s | 45.48 s |
| Ollama mean prompt + generated tokens | 99 | 231.5 |
| Ollama mean elapsed time | 2.37 s | 6.01 s |
| Ollama immediately machine-readable metrics | 0/2 | 2/2 |
| Ollama correct counts after interpreting text | 2/2 | 2/2 |

Both engineering trials passed scope, unchanged tests and independent `git diff --check`; both test suites were rerun successfully after the benchmark. Structured engineering used 0.32% fewer reported gross Codex tokens, 3.73% fewer uncached input plus output tokens, 26.05% fewer reported Antigravity total tokens, and 16.18% less wall time on this single pair. Antigravity cache-read tokens increased; quota/billing weighting is not inferred. Results vary with model reasoning and cache state, so this is evidence for continued use, not a general savings guarantee. The earlier benchmark's different mode/permissions are historical context only.

The initial harness exited 1 because text responses enclosed valid JSON in Markdown fences. The corrected parser retains worker usage and reports strict machine readability separately from semantic correctness; raw results were reinterpreted without additional model calls. Both local arms returned the correct numbers, but only v1 produced directly usable metrics. The local schema cost about 2.34 times the prompt-plus-generated tokens and 2.53 times mean elapsed time in this small test. Use deterministic transforms first, text for simple human-readable summaries, and structured results for engineering, automation and explicit numeric interfaces where reliable parsing offsets overhead. Further representative project testing is needed to quantify Codex quota savings.

## Real workstation engineering benchmark, 2026-12-28

`scripts/benchmark-real-workflow.py --codex-model gpt-6.2-sol` tests actual `scripts/codex-usage.py` code in disposable snapshots, using synthetic JSONL session logs and independent tests. The practical enhancement is exact session UUID selection for measuring detached manager turns. No TradingBot source, actual session history, credentials or datasets were sent to Google. The installed `agy models` listed Helium and Hydrogen at low, medium, high and xhigh. These trials pinned Helium High and Medium using the new `--model` parameter on `ai-task`/`ai-work`, rather than assuming a default. The worker model request is recorded in metadata and completion data. `docs/ai-context.md` provides the concise project memory and file map. Raw benchmark artifacts: `/tmp/real-ai-workflow-ft8ptd4j`. The original three worker arms ran nine tests each.

| Worker trial | Supplied context reference | Google reported total tokens | Google cache-read tokens | Wall time | Initial tests |
| --- | ---: | ---: | ---: | ---: | --- |
| Helium High + project memory | 2,159 B | 55,924 | 32,829 | 65.17 s | 9/9 |
| Helium Medium + project memory | 2,159 B | 27,076 | 40,740 | 31.39 s | 9/9 |
| Helium Medium + full docs | 30,231 B | 35,728 | 55,966 | 78.66 s | 9/9 |

Compared with High, Medium with the same memory reference used 51.6% fewer reported worker tokens and took 51.8% less wall time. With the same Medium model, the compact memory reference offered 92.9% fewer documentation bytes, with 24.2% fewer reported worker tokens and 60.1% less wall time in this pair. These are single runs; actual file reads, cache behavior and generated patches were not identical, so documentary context size is not a measurement of model tokens read. Use Medium for bounded, independently verifiable implementations and High for difficult or ambiguous work. Retain the option to select other listed models; do not assume their equivalence or automatically spend quota on retry.

Two Codex reviews used the exact same Medium-memory worktree with the same model, evidence and read-only instructions. Both rejected the initial worker patch despite its nine passing tests, finding malformed usage-dictionary handling, negative counts and a risk of leaking unvalidated session values in error messages. Independent judgment remains essential.

| Codex review effort | Gross reported tokens | Uncached input | Output | Uncached input + output | Wall time | Verdict |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Medium | 26,056 | 4,864 | 368 | 5,232 | 12.81 s | Revise |
| Low | 26,055 | 4,885 | 346 | 5,231 | 13.56 s | Revise |

Low produced comparable findings, but essentially no token savings here and slightly higher elapsed time. Keep inherited/default Codex effort. An optional `ai-wake submit --wake-effort low` supports deliberate routine-review trials; it forwards the override to the exact named session. The forwarding was verified with a mocked wake. No default profile was lowered.

After review, the real usage utility was updated against its unchanged source baseline: exact UUID and metadata selection, no raw invalid identifiers in errors, malformed-event checks, nonnegative recognized counters, and preservation of earlier valid cumulative usage. Reproducible offline verification with `scripts/benchmark-real-workflow.py --verify-current` now runs 12 tests, including three added regressions for cumulative/malformed counts and diagnostic privacy. All passed; `codex-usage --session "$CODEX_THREAD_ID" --json` also matched the actual local session and returned the expected counter fields. The real implementation is the combined reviewed result, not an unmodified worker patch. New role/model decisions and the memory note are recorded in the installed skill. Further trials are warranted on larger tasks; reported Google counts and cache metrics cannot establish actual plan-quota consumption.

## Codex quota handoff

Before substantial project work and between milestones, the installed manager instructions call for a local quota check:

```sh
ai-capacity --codex-only --session "$CODEX_THREAD_ID"
ai-wake submit --handoff --session "$CODEX_THREAD_ID" --manifest /path/to/private-manifest.json
```

When either observed Codex quota window has 10% or less remaining and its reset is still in the future, `handoff.recommended` is true. The manager should prepare scoped `ai-work` jobs with explicit allowed paths, independent checks and concise project context before returning control. The second command submits those authorized jobs to the existing detached supervisor. Even ordinary batch submissions automatically enable handoff when the named session is observed at or below the reserve. The supervisor continues running independent jobs while Codex is idle, preserves their worktrees and results, and waits up to seven days by default for all observed low windows to reset before its single read-only review callback. `--quota-wait SECONDS` overrides this budget. If waiting is blocked, `ai-wake recover BATCH_ID` can resume the unclaimed callback without repeating completed jobs.

Offline verification on December 29 passed the four handoff regression tests (threshold and reset windows, automatic handoff submission, blocked review without a claim, and one callback after reset), the six usage tests and the twelve existing synthetic workflow tests. The installed local-only capacity command returned the exact current session observation. No live cloud task or multi-day quota-reset callback was launched for this configuration change.

Google quota admission, disabled credit overages, explicit cloud authorization and independent worktree checks still apply. The supervisor only executes already-submitted jobs. It cannot infer new objectives or transfer Codex's private conversation automatically after the provider cuts off inference. Unknown local quota observations remain unknown. The callback requires a persisted local Codex session and a running user service manager; review and integration follow the callback.

## NixOS sandbox fix and quota-aware routing

The earlier sandbox startup problem is resolved on this installed workstation. The upstream Nix packaging issue describes the same failure caused by a patched ELF interpreter under `/nix/store` being absent from the sandbox mount namespace. The local CLI log also contained `sbox: exec /proc/self/exe: no such file or directory`; user/mount/PID namespaces worked. The installed `agy` 1.5.13 binary links to Nix store glibc. The account is not a trusted Nix daemon user (`trusted-users = root`).

`scripts/configure-antigravity-sandbox.py` adds only the existing Nix runtime paths `/nix/store`, `/run/current-system`, `/nix/var/nix/profiles`, `~/.nix-profile` and `~/.local/state/nix/profiles` as `read_file(...)` rules to the user Antigravity settings. It preserves existing settings and deny/ask rules, writes atomically, and retains a private original backup at `/home/calmoney/.gemini/antigravity-cli/settings.pre-nix-sandbox.18n4ixwc`. It does not grant a broad `/nix` mount, write permissions or daemon access. Run `scripts/configure-antigravity-sandbox.py --check` to verify the configuration. No system activation or elevated action was needed.

Live terminal tool evidence verified `SANDBOX_OK`, `PYTHON_OK`, `CANARY_BLOCKED`, and `DAEMON_BLOCKED` from a synthetic command, with exit code zero and no unsandboxed fallback. After installing the settings, a managed `ai-work --tier bounded` job changed only its allowed fixture file, ran Python acceptance inside the sandbox (`SANDBOX_ACCEPTANCE_OK`), reported no issues, and passed independent tests and source preservation. It took 14.66 seconds in this individual smoke test versus earlier managed smoke tasks around 24–26 seconds. Those timings are illustrative rather than a controlled benchmark. Tests verified settings preservation, idempotence and private backup mode.

### Capacity and routing

`ai-capacity` is installed in `~/.local/bin`. It reads provider capacity rather than estimating plan usage from raw token totals. On this pinned CLI, `agy -p '/usage' --output-format json` returned a successful quota snapshot with exactly zero model tokens; the installed version lacks the newer direct `agy usage` subcommand. The capacity module caches the observation for 60 seconds, serializes parallel refreshes, and reads Codex rate-limit observations from the exact persisted session's metadata. Codex observations are not a fresh provider request. Ollama readiness is checked through its loopback tags API. A sample snapshot returned Gemini five-hour 92% remaining, weekly 101% as reported by Google, Codex five-hour 41% and weekly 60% remaining, and the Qwen local worker ready. Percentages change with use.

```sh
ai-capacity --refresh --kind bounded
ai-capacity --kind complex
ai-capacity --kind text
ai-task antigravity --cloud --cwd PROJECT --tier bounded < task.json
ai-work --cloud --repo PROJECT --tier complex --allow-path src --check 'python3 -m unittest -q' < objective.txt
```

For a structured `task.json`, add `--task-json` to the worker command above. The declared `bounded` tier selects benchmarked Helium Medium; `complex` selects Helium High. `--model` remains an explicit mutually exclusive override. `ai-capacity` recommends Ollama for bounded text, Antigravity for engineering, and Codex for critical judgment, with deterministic tools preferred when sufficient. It reports quota deferral rather than silently using another model. The dispatcher checks the cached or fresh Google quota before starting cloud work: an observed exhausted Gemini window with a future reset blocks admission without launching the model. Unknown observations fall through to the provider's own authoritative limits. This is an admission check, not a promise that a concurrent request fits in the remaining quota, and credit overages remain disabled.

Detached callbacks check the most recent Codex allowance observation for the exact session before claiming a wake. If a window is observed exhausted with a future reset, `ai-wake` retains the completed jobs and reports `wake_quota_blocked`, or `--quota-wait SECONDS` authorizes waiting deterministically through an observed reset within that limit. `ai-wake recover BATCH_ID` after quota replenishes can resume an unclaimed blocked wake with the existing results; completed worker jobs and claimed wakes are never repeated. The optional delay does not require additional model turns, and the user manager must remain running.

Mock checks passed for current `/usage` parsing, cache reuse, future/past and multiple-window resets, exact Codex metadata selection, tier recommendations, cloud admission denial without spawning the model, Codex wake deferral without a claimed turn, bounded reset waiting and explicit quota-blocked recovery. The live managed sandbox task also exercised tier selection and quota preflight. Changes in actual project-level Codex usage remain to be measured; the provider quota observations are separate from raw token metrics.

## References

- [Ollama local configuration](https://docs.ollama.com/faq)
- [Ollama chat API](https://docs.ollama.com/api/chat)
- [Initial model](https://ollama.com/library/qwen2.5-coder%3A3b)
- [Google Antigravity headless CLI](https://antigravity.google/docs/cli/headless/)
- [Antigravity plans and quotas](https://antigravity.google/docs/plans/)
- [Antigravity credit settings](https://antigravity.google/docs/cli/credits/)
- [Antigravity terminal sandbox and CLI settings](https://antigravity.google/docs/sandbox/?tab=cli)
- [Antigravity model selection and thinking levels](https://antigravity.google/docs/models/)
- [NixOS Antigravity sandbox upstream packaging issue](https://github.com/jacopone/antigravity-nix/issues/167)
- [Antigravity quota command](https://antigravity.google/docs/cli/commands/usage/)

## Global default

The installed `~/.codex/AGENTS.md` and the workstation template `codex/AGENTS.md` now explicitly name the globally installed ai-delegation skill as the default across local projects. The manager selects Ollama for suitable bounded text, Antigravity for authorized substantial engineering and direct Codex/deterministic work for small or critical tasks. Project-specific instructions, network authorization, cloud scope and quota admission remain applicable. New Codex sessions inherit this routing policy without per-project installation.

## Continuous local usage monitoring

December 28, 2026. `ai-usage` is installed as a local CLI and summarizes the
recorded Codex session counters and both workers' attempt counts, statuses,
durations, token counters and Ollama generation rate. Historical unversioned
worker events and current version-one records are included. It reads existing
local logs, emits aggregate numbers only, and performs no network or inference
requests. The Codex cached-input fraction is a recorded cache metric; it is
not a measured billing discount or proof of counterfactual delegation savings.

```bash
ai-usage
ai-usage --json
ai-usage --baseline ~/.local/state/ai-usage/baseline.json
```

The baseline is private (mode 0600), and the daily user timer
`ai-usage-snapshot.timer` captures a local aggregate at 23:55 while the user
manager is available, with persistent catch-up. Daily files are under
`~/.local/state/ai-usage/daily/` and are never overwritten. To compare any
period, pass its first snapshot to `--baseline`; negative deltas and missing
sources are flagged. Rates and medians are lifetime observations, while
additive counters can be compared across snapshots. The reports do not
combine provider token counts or infer quota spending. For causal savings,
continue to use the existing comparable-workload benchmarks when explicitly
authorized.

The initial corrected baseline included 22 Codex sessions with 98.7% cached
input, 19 successful Ollama attempts, and 20 successful / 1 failed Antigravity
attempts. Earlier records without a version field were initially omitted;
the parser now includes them and the corrected snapshot is the default
baseline. The initial superseded files were saved separately for audit.
Actual before/after savings during ongoing project use will accumulate in
subsequent snapshots.

Implementation was delegated to Helium Medium through a sanitized temporary
Git repository with the existing usage helper only (no real logs or project
data). Its independent scope check rejected an extra generated
`__pycache__` artifact, so only the two reviewed source files were integrated
and the verification was repeated locally. Six synthetic monitor tests
(including old-log compatibility) and twelve existing usage-helper tests
passed, `git diff --check` passed, and a live baseline comparison reported
zero malformed records and no counter resets. The timer and manual service run
were verified using `systemctl --user`. The worker's own cumulative usage
is recorded in the existing telemetry; no repeat cloud request was needed.
