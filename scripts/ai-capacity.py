#!/usr/bin/env python3
"""Inspect local and observed provider capacity without spending model tokens."""
import argparse
import ai_capacity as capacity
import ai_protocol as protocol


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--refresh', action='store_true', help='Refresh Google quota observation now')
    parser.add_argument('--session', help='Exact Codex session UUID for local rate-limit observations')
    parser.add_argument('--kind', choices=('text', 'bounded', 'complex', 'critical'), help='Return routing recommendation for the declared task kind')
    args = parser.parse_args()
    google = capacity.google_capacity(refresh=args.refresh)
    codex = capacity.codex_capacity(args.session)
    local = capacity.ollama_capacity()
    result = {'v': 1, 'antigravity': google, 'codex': codex, 'ollama': local}
    if args.kind:
        result['route'] = capacity.recommend(args.kind, google, codex, local)
    print(protocol.compact(result))


if __name__ == '__main__':
    main()
