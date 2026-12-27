---
name: repo-retrieval
description: Navigate an unfamiliar or large code repository, locate symbols and cross-file dependencies, or find a narrow change surface without reading entire trees.
---
Start at the repository root. Use `git status --short`, `git ls-files` and `rg --files` filtered to likely paths. Limit the first result list and refine the pattern when it is broad. Read the nearest instructions and authoritative build files.

Use `rg -n 'identifier' path` for text and `ast-grep --lang <language> -p '<syntax pattern>' path` for syntactic constructs. Read the definition, callers, tests and relevant line ranges. For repeated symbol queries in large repositories, generate Universal Ctags tags in a temporary directory using tracked source paths; query the tag file before opening sources. Never index credentials, datasets, binary output or dependency trees. Refresh a temporary index after changes.

Before editing, identify the existing entry point and targeted tests. A short map of relevant files and symbols is enough for the current task. Preserve useful stable architecture notes in the repository documentation if they are reusable.
