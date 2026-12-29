# Workstation optimization, phase three

December 27, 2026. Phase two is active. This phase adds user-local tools and three opt-in packages using the same pinned nixpkgs revision and lockfile. Previous user configuration, profiles, browser work, project files, hardware settings and bootable system generation are preserved.

## Use the new workflows

The following commands are installed in ~/.local/bin. The existing Codex configuration gained a status line showing model and reasoning effort, context remaining, cumulative input/output tokens, primary/weekly quota remaining when provided, and Git branch. Reopen the Codex terminal session to load it. /status and /statusline remain available.

| Command | Use |
|---|---|
| `codex-task routine` | Low effort for bounded edits, straightforward searches and tests with explicit acceptance criteria. |
| `codex-task standard` | Medium effort for normal project work and ambiguous local changes. |
| `codex-task complex` | High effort for difficult debugging, architecture, numerical correctness and multi-component work. |
| `codex-usage --latest` | Inspect local session input, cached and uncached input, output, reasoning output, cache fraction and recorded tool calls. |
| `codex-usage --json` | Machine-readable totals from available active-session JSONL logs. |

All three task classes keep the configured model by default. To select a different model for a class, use CODEX_ROUTINE_MODEL, CODEX_STANDARD_MODEL or CODEX_COMPLEX_MODEL, or pass an explicit --model. Validate the model and effort with the native model picker and the same acceptance test before adopting an alternate model. The installed catalog supports low, medium and high for the current gpt-6.2-sol model. The current CLI supports --effort on exec; the interactive launcher uses the supported config override. For an isolated noninteractive routine task, pass --no-subagents to exec if no independent AI work is needed. Keep the established security settings. Model routing based on unmeasured price or accuracy was deferred.

The report is read-only, prints numeric counters and model/effort metadata, and requires no telemetry service, API token, proxy or external transfer. It uses the latest cumulative usage record per log so multiple samples are not added together. Archived, ephemeral and remote-only sessions may be absent. Tool calls are recorded function/custom calls, which can include non-shell tools. The native status displays current context and quota; cumulative input is a sum across requests and cannot be subtracted from context capacity. A local snapshot across 12 logs found 24,616,982 input tokens, of which 24,001,869 were cached (97.5%), 615,113 uncached, and 127,456 output tokens. This is usage accounting, not a bill or a controlled before/after measurement.

### Context, retrieval and execution

Prompt reuse depends on a stable shared prefix. Keep global instructions short, load narrowly described skills only when relevant, and resume related threads. Put changing task-specific information after stable instructions. Use /new for unrelated work. Retain the model-specific automatic compaction threshold and use /compact when context pressure warrants it. Write a brief project note with decisions, changed files, exact test results, evidence and pending work so a new session can retrieve authoritative state. Avoid copying full conversation history into a new prompt. [Codex prompting guide](https://developers.openai.com/cookbook/examples/codex/codex_prompting_guide), [usage and observability](https://developers.openai.com/api/docs/guides/agents-api/observability).

Phase two already has measured rg, ast-grep, Ctags, CodeGraph and optional Serena workflows. Use narrow dirty-tree text search first. For caller relationships or large repeated investigations, refresh the project-local CodeGraph index after edits and check the source. Its earlier controlled trial reduced cumulative agent input by 28.4%, but increased uncached input by 5.8%. No global index or MCP service was registered. Enable a project-specific MCP server only when its tool offers a clear capability over direct commands. Existing Codex config has no user-defined MCP servers. Managed app tools remain managed by the client.

The new task-efficiency skill contains local-script, document and dataset workflows. For repetitive deterministic operations, put the computation, parsing, validation and error handling into a script, run it once, and return compact facts to the AI. Prefer Python standard library, jq, SQLite and established project libraries for small workloads. Use query-side filters and exact integer arithmetic for trading data. Preserve project inputs and reference results. For parallel work, batch independent local jobs or run a bounded make or test command. Two local workers are a starting point on the four-core i5-9300H; profile before increasing. Delegate AI context only for genuinely independent tasks with a clear deliverable and distinct files. Reuse cached dependencies and incremental build directories; use the existing sccache/ccache systems shell selectively for repeated nonincremental compilations and compare cache statistics. Run focused tests first and relevant broader regression checks afterward.

### Data, linking and OCR

Use the flake packages directly. They are available without adding packages to the system closure or building an unnecessary full development environment.

```bash
cd ~/Projects/codex-workstation
nix shell "path:$PWD#duckdb" --command duckdb --version
nix shell "path:$PWD#duckdb" --command duckdb -c "SET threads=2; SELECT * FROM read_csv_auto('data.csv') LIMIT 10"
nix shell "path:$PWD#mold" --command gcc -fuse-ld=mold main.c -o main
nix shell "path:$PWD#tesseract-eng" --command codex-pdf datasheet.pdf 7
```

For repeated analytical scans, keep original CSV inputs and write derived Parquet files using DuckDB with explicit schema and units. Query only necessary columns and predicates; verify representative counts, sums, null handling and timestamps. SQLite remains useful for transactional data and indexed point lookup. Bound threads and memory when querying larger datasets. Do not convert source-of-truth project data automatically. Use Mold per project when a large link step dominates, and validate the executable and debug/sanitizer workflow. Existing build cache and linker defaults remain intact.

For searchable PDFs, `pdfgrep -n PATTERN FILE` identifies the relevant page; `codex-pdf FILE PAGE` extracts only its text. If the selected page has no text layer, the helper rasterizes and OCRs it using English Tesseract. For a mixed text/image page use --ocr explicitly. OCR is fallible on dense tables, units, superscripts and diagrams; verify the original page. This preserves the Phase 2 approach while handling image-only pages. For low-complexity classification or summarization, an existing llama.cpp CPU shell is available. Use local models only for a concrete labeled workload where verified accuracy, elapsed time and resource use justify downloading weights. The 16 GB RAM and 4 GB optional GPU constrain the trial size; no model server or weights were installed.

## Bounded tool evaluation

Pinned package versions and marginal binary-cache download/unpacked sizes are below. Sizes were obtained with Nix dry runs before realization; they depend on the existing store. All unmeasured packages remain available for a future specific workload. The actual three candidate downloads totaled about 38.2 MiB.

| Tool | Pinned version | Download / unpacked | Decision |
|---|---|---:|---|
| DuckDB | 1.5.5 | 17.5 / 68.2 MiB | Enable opt-in. Measured CSV and Parquet acceleration. |
| Mold | 3.0.0 | 6.0 / 61.8 MiB | Enable opt-in. Measured link improvement. |
| Tesseract (English only) | 5.5.5 | 14.7 / 36.0 MiB | Enable opt-in. Exact synthetic OCR result. All-language package would require 472.2 MiB download. |
| SQLite | Python stdlib | Already available | Retain for indexed queries, transactions and portable local state. |
| Zoekt | 2026-03-25 snapshot | 126.9 / 474.1 MiB | Defer. Trigram index valuable across large Git corpora, but existing rg/CodeGraph cover present measured tasks. |
| Semgrep | 1.180.0 | 79.5 / 421.3 MiB | Defer. Use for a specific rule-based security audit or taint-analysis requirement; ast-grep already handles structural searches. |
| Polars | 1.42.1 | 36.3 / 213.8 MiB | Defer. Lazy/streaming DataFrame work may benefit; DuckDB already wins the SQL scan workload. |
| Numba | 0.67.0 | 83.8 / 436.2 MiB | Defer. JIT can help repeated numerical loops after warmup; NumPy/SciPy are already in the simulation shell. |
| Sccache | 0.23.0 | 6.4 / 20.7 MiB | Already defined in systems shell. Retain project-specific cache; no new global daemon. |
| ONNX Runtime | 1.27.1 | 56.0 / 309.0 MiB (Python) | Defer until a concrete reproducible ONNX model and labeled input set exist. |
| llama.cpp | 1.0.0 | 31.4 / 160.4 MiB excluding weights | Already defined CPU/CUDA shells. Defer new model download until quality and time can be measured against deterministic processing. |
| MarkItDown | 0.1.8 | 60.8 / 323.5 MiB | Defer broad document-to-Markdown conversion unless mixed formats become a recurring workload. |
| Docling | 2.145.0 | Dry run hit unfree Saxon dependency with default package settings | Defer. Complex layout/table models need a representative accuracy evaluation and model downloads. |
| Pandoc | 3.11 | 30.4 / 212.0 MiB | Defer until document-format conversion workload warrants it; Poppler handles current PDF work. |

References for functional capabilities: [Zoekt design](https://github.com/sourcegraph/zoekt/blob/main/doc/design.md), [Semgrep rules](https://docs.semgrep.dev/semgrep-code/editor), [DuckDB Parquet](https://duckdb.org/docs/data/parquet/overview), [Polars lazy optimization](https://docs.pola.rs/user-guide/lazy/optimizations/), [Numba](https://numba.readthedocs.io/), [Mold](https://github.com/rui314/mold), [Sccache](https://github.com/mozilla/sccache), [ONNX Runtime](https://onnxruntime.ai/docs/), [llama.cpp](https://github.com/ggml-org/llama.cpp), [MarkItDown](https://github.com/microsoft/markitdown), [Docling](https://docling-project.github.io/docling/), [Tesseract](https://tesseract-ocr.github.io/), [Pandoc](https://pandoc.org/).

## Controlled measurements

Only two additional quota-consuming Codex runs were authorized. No cloud model comparison, additional agent task or speculative model download was performed.

### Agent trial

Codex 0.180.0, gpt-6.2-sol, identical synthetic ledger fixture and prompt, separate fresh directories, workspace-write, no subagents, web search disabled, identical external test suite. Medium ran first, then low. Both patched only ledger.py and passed 3/3 tests, including signed, void and empty lists. The tests remained unchanged and patches were identical.

| Metric | Medium | Low |
|---|---:|---:|
| Elapsed | 16.272 s | 14.066 s |
| Input tokens, cumulative | 61,642 | 47,446 |
| Cached input tokens | 56,784 | 44,474 |
| Uncached input tokens | 4,858 | 2,972 |
| Output tokens | 354 | 278 |
| Reasoning output tokens reported | 0 | 0 |
| Command calls | 3 | 3 |
| Child peak RSS high-water (KiB) | 223,240 | 232,300 |
| Task accuracy | 3/3 | 3/3 |

Low effort used 23.0% fewer input tokens, 38.8% fewer uncached tokens, 21.5% fewer output tokens and 13.6% less elapsed time in this pair. It used more measured memory. The second run may have benefited from caching or ordinary agent variability. One pair does not establish general quality or savings; the current global medium setting remains unchanged. Child RSS is an OS high-water measure of the controller's children, not total model/server memory. Private raw JSON artifacts: /tmp/codex-effort-_t0hmu56. Repeat only with approval via `scripts/benchmark-effort.py gpt-6.2-sol`.

### Local deterministic trials

300,000 synthetic signed-integer rows, same exact sum, 3 warm process invocations per query, DuckDB threads=2. Preparation/conversion costs are excluded from repeated query times. SQLite database includes an index. Median wall time and child peak RSS from the second local trial:

| Task | Median ms | Median RSS KiB | Accuracy |
|---|---:|---:|---|
| Python csv.DictReader | 464.85 | 17,824 | exact |
| DuckDB CSV | 69.53 | 39,776 | exact |
| DuckDB Parquet | 14.64 | 31,392 | exact |
| SQLite indexed aggregate | 28.84 | 17,824 | exact |
| GNU linker, 120 identical precompiled objects | 43.83 | 17,824 | executable passed |
| Mold linker, same objects | 31.60 | 17,824 | executable passed |

DuckDB CSV was 6.7x faster than Python on this workload, with increased RSS. Parquet was 31.8x faster than Python CSV and about 2x faster than indexed SQLite for this scan. CSV 3,912,827 bytes; Parquet 1,233,891 bytes (68.5% smaller); SQLite 7,352,320 bytes including the index. Mold was 27.9% faster on the link stage; compilation was excluded. The first and third local runs confirmed the direction, with timing variation due to other workloads. These synthetic benchmarks do not predict all queries or builds.

The third local run used make -j2 on the same 120 generated sources and main. Clean build 1,620.81 ms, no-op 3.81 ms and one-file edit 70.35 ms. Each executable returned zero. This demonstrates the existing incremental toolchain's benefit without a new global caching layer.

A generated datasheet PDF was extracted three times through Poppler (66.47 ms median) and three times using forced single-page OCR (1,102.24 ms median), with exact matching voltage/current text all six times. One- and two-thread OCR trials yielded about 1,036 and 1,002 ms, too little evidence to change defaults. The PDF text layer is preferable where present. A later smoke run through the pinned package verified automatic fallback on an image-only raster PDF (1,046.54 ms, exact match). Real scanned datasheets still require manual verification.

```bash
nix shell "path:$PWD#duckdb" "path:$PWD#mold" --command scripts/benchmark-phase3.py
nix shell "path:$PWD#tesseract-eng" --command scripts/benchmark-ocr.py
codex-usage --json
```

The local benchmark uses no AI calls. The persistent logs for reproducibility are /tmp/codex-phase3-local2.log, /tmp/codex-phase3-local3.log and /tmp/codex-phase3-effort.log. Temporary benchmark data is synthetic; no original user datasets were changed.

## Validation and rollback

The installer was tested in a temporary user configuration with idempotent rerun and strict Codex app-server config validation. Live config was checked against its backup and only tui.status_line changed. Existing workflow scripts and skills remain intact. Config backup: ~/.codex/config.phase3-backup.pbjcx7pw. To undo the footer, remove only tui.status_line with /statusline or restore that backup if there have been no later config changes. To remove the user-local commands, remove only the three installer-created symlinks and the task-efficiency skill after checking their paths. The flake package outputs are additive; no boot/switch/test activation was performed. Nix shell commands for all three realized packages were smoke-tested offline.

The offline nix develop experiment began realizing unnecessary developer-shell prerequisites, so it was canceled and replaced by direct pinned nix shell package outputs. This keeps the trial small. Final offline flake check and no-link NixOS build both returned 0. The evaluated system path equals /run/current-system and the existing result link: /nix/store/7yflmvlvg0s4yf7qr7kwvlalr0r3x2cx-nixos-system-nixos-26.11.20261227.6aa7b2c. The closure diff was empty. Logs: /tmp/codex-run.ze8cfDeI/output.log and /tmp/codex-run.YS1XPIes/output.log. Bash syntax, Python parsing, ShellCheck for the new launcher, synthetic usage counter checks and git diff --check passed. A terminal restart is required to observe the new footer visually.
