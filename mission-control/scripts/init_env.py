"""Create local Mission Control secrets without printing or committing them."""
import argparse
import os
import secrets
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--backend', choices=('gazebo', 'isaac', 'gazebo-v2', 'gazebo-v3', 'isaac-v3'), default='gazebo')
    parser.add_argument('--output', type=Path, default=Path(__file__).resolve().parents[1] / '.env')
    args = parser.parse_args()
    path = args.output
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        # Create with private permissions before writing the credentials.
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as stream:
            stream.write(
                f'POSTGRES_PASSWORD={secrets.token_urlsafe(36)}\n'
                f'MISSION_OPERATOR_KEY={secrets.token_urlsafe(36)}\n'
                f'MISSION_GATEWAY_KEY={secrets.token_urlsafe(36)}\n'
                f'MISSION_BACKEND={args.backend}\n')
    except FileExistsError:
        raise SystemExit(f'{path} already exists; refusing to replace credentials or database settings') from None
    print(f'Created {path} with independent random secrets (mode {args.backend})')


if __name__ == '__main__': main()
