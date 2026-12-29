#!/usr/bin/env python3
"""Install user-level Phase 3 commands and status line, preserving existing settings."""
import copy
import os
from pathlib import Path
import re
import shutil
import tempfile
import tomllib

STATUS = ["model-with-reasoning", "context-remaining", "total-input-tokens",
          "total-output-tokens", "five-hour-limit", "weekly-limit", "git-branch"]
COMMANDS = {"codex-task": "codex-task.sh", "codex-usage": "codex-usage.py", "codex-pdf": "codex-pdf.py"}
scripts = Path(__file__).resolve().parent
config = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "config.toml"
bin_dir = Path(os.environ.get("CODEX_BIN_DIR", Path.home() / ".local/bin"))

# Check every destination before making changes.
for name, source in COMMANDS.items():
    dest = bin_dir / name
    if (dest.exists() or dest.is_symlink()) and dest.resolve() != scripts / source:
        raise SystemExit(f"Existing command differs: {dest}")
if not config.is_file() or config.is_symlink():
    raise SystemExit(f"Expected an existing regular config: {config}")
original = config.read_text()
parsed = tomllib.loads(original)
existing = parsed.get("tui", {}).get("status_line")
if existing is not None and existing != STATUS:
    raise SystemExit("Existing status_line differs; merge desired items in the Codex /statusline picker.")
if existing is None:
    assignment = "status_line = [" + ", ".join(f'"{item}"' for item in STATUS) + "]\n"
    match = re.search(r"(?m)^\[tui\][ \t]*(?:#.*)?$", original)
    if match:
        candidate = original[:match.end()] + "\n" + assignment.rstrip("\n") + original[match.end():]
    else:
        candidate = original.rstrip() + "\n\n[tui]\n" + assignment
    expected = copy.deepcopy(parsed)
    expected.setdefault("tui", {})["status_line"] = STATUS
    if tomllib.loads(candidate) != expected:
        raise SystemExit("Config patch would alter unrelated settings.")
    with tempfile.NamedTemporaryFile(dir=config.parent, prefix="config.phase3-backup.", delete=False) as backup:
        backup.write(original.encode())
        backup_path = backup.name
    with tempfile.NamedTemporaryFile(dir=config.parent, prefix="config.phase3-new.", delete=False) as new:
        new.write(candidate.encode())
        new_path = new.name
    shutil.copymode(config, new_path)
    # Abort if the config changed during preparation.
    if config.read_text() != original:
        raise SystemExit(f"Config changed concurrently; backup at {backup_path}")
    os.replace(new_path, config)
    print(f"Configured status line. Backup: {backup_path}")
else:
    print("Status line already configured.")
bin_dir.mkdir(parents=True, exist_ok=True)
for name, source in COMMANDS.items():
    dest = bin_dir / name
    if not dest.is_symlink() and not dest.exists():
        dest.symlink_to(scripts / source)
    print(f"Command ready: {dest}")
