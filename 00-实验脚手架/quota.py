import json
import os
from pathlib import Path


def fail(error):
    raise error


def main():
    root = Path.home() / '.codex' / 'sessions'
    try:
        paths = (Path(directory) / name for directory, _, files in os.walk(root, onerror=fail)
                 for name in files if name.startswith('rollout-') and name.endswith('.jsonl'))
        newest = max(paths, key=lambda path: path.stat().st_mtime_ns, default=None)
        if newest is None:
            print('NO_ROLLOUT')
            return

        limits = None
        found = False
        with newest.open(encoding='utf-8') as log:
            for line in log:
                if 'token_count' not in line or 'rate_limits' not in line:
                    continue
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue
                payload = entry.get('payload', {})
                if isinstance(payload, dict) and payload.get('type') == 'token_count' and 'rate_limits' in payload:
                    limits = payload['rate_limits']
                    found = True

        if not found:
            print('NO_TOKEN_COUNT_WITH_RATE_LIMITS')
        elif not limits:
            print('EMPTY_RATE_LIMITS')
        else:
            windows = {name: {'used_percent': window['used_percent'], 'window_minutes': window.get('window_minutes')}
                       for name, window in limits.items() if isinstance(window, dict)
                       and isinstance(window.get('used_percent'), (int, float))}
            print(json.dumps(windows) if windows else 'NO_USED_PERCENT')
    except OSError as error:
        print(f'{type(error).__name__}: {error.strerror}')


if __name__ == '__main__':
    main()
