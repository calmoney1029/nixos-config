#!/usr/bin/env python3
"""Add the read-only Nix runtime paths required by the Antigravity Linux sandbox."""
import argparse
import json
import os
from pathlib import Path
import tempfile


def runtime_rules():
    paths = [Path('/nix/store'), Path('/run/current-system'), Path('/nix/var/nix/profiles'),
             Path.home() / '.nix-profile', Path(os.environ.get('XDG_STATE_HOME', Path.home() / '.local/state')) / 'nix/profiles']
    return [f'read_file({path})' for path in paths if path.exists()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Report missing runtime rules without changing settings')
    parser.add_argument('--settings', type=Path, default=Path.home() / '.gemini/antigravity-cli/settings.json')
    args = parser.parse_args()
    path = args.settings
    if path.is_symlink():
        parser.error('Settings is a symlink; use its configuration source')
    original = path.read_bytes() if path.exists() else None
    settings = json.loads(original) if original is not None else {}
    if not isinstance(settings, dict):
        parser.error('Settings must be a JSON object')
    permissions = settings.setdefault('permissions', {})
    if not isinstance(permissions, dict):
        parser.error('permissions must be a JSON object')
    allowed = permissions.setdefault('allow', [])
    if not isinstance(allowed, list) or not all(isinstance(item, str) for item in allowed):
        parser.error('permissions.allow must be a string list')
    missing = [rule for rule in runtime_rules() if rule not in allowed]
    if args.check or not missing:
        print(json.dumps({'status': 'missing' if missing else 'ready', 'missing': missing}))
        return 1 if missing else 0
    allowed.extend(missing)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.umask(0o077)
    backup = None
    if original is not None:
        with tempfile.NamedTemporaryFile(mode='wb', prefix='settings.pre-nix-sandbox.', dir=path.parent, delete=False) as stream:
            stream.write(original)
            backup = stream.name
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', prefix='.settings-', dir=path.parent, delete=False) as stream:
        json.dump(settings, stream, indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
        temporary = Path(stream.name)
    try:
        if path.is_symlink() or (path.read_bytes() if path.exists() else None) != original:
            parser.error('Settings changed during configuration; retry after closing other settings editors')
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    print(json.dumps({'status': 'configured', 'added': missing, 'backup': backup}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
