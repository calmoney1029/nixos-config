---
name: code-intelligence
description: Find semantic callers, symbol relationships, or affected tests in a trusted source repository when an optional CodeGraph index is already enabled or requested.
---
Start with the repository's own instructions, Git status and targeted ripgrep or ast-grep. Use CodeGraph when repeated caller or impact queries justify indexing. The workstation's `code-intelligence` Nix shell provides a pinned CLI with telemetry, file watching and the background daemon disabled.

In a trusted source repository, inspect ignore rules and scope before indexing. Do not index credentials, datasets, binary output, dependencies or unfamiliar repositories. If the user requested an index, run `codegraph init --yes --local-only .` from the project root. Use `codegraph callers SYMBOL --path .`, `codegraph node SYMBOL --path .`, or `codegraph affected FILE` to retrieve relationships. Use `codegraph sync .` after source changes. Verify relevant definitions and callers against their current source and run focused tests. A graph can miss dynamic dispatch and generated code, so supplement it with targeted text or structural searches where necessary.

If the CLI is absent or the repository is small, use the repo-retrieval skill's existing workflow. Keep the index project-local and use the CLI without a global MCP registration.
