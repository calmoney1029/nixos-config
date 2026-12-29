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
    parser.add_argument('--codex-only', action='store_true', help='Read local Codex quota and handoff status without provider requests')
    args = parser.parse_args()
    if args.codex_only and (args.refresh or args.kind):
        parser.error('--codex-only cannot be combined with --refresh or --kind')
    codex = capacity.codex_capacity(args.session)
    handoff = {'recommended': capacity.codex_handoff(codex), 'reserve_percent': capacity.CODEX_RESERVE_PERCENT}
    if args.codex_only:
        print(protocol.compact({'v': 1, 'codex': codex, 'handoff': handoff}))
        return
    google = capacity.google_capacity(refresh=args.refresh)
    local = capacity.ollama_capacity()
    result = {'v': 1, 'antigravity': google, 'codex': codex, 'ollama': local, 'handoff': handoff}
    if args.kind:
        result['route'] = capacity.recommend(args.kind, google, codex, local)
    print(protocol.compact(result))


if __name__ == '__main__':
    main()
