"""Create local Mission Control secrets without printing or committing them."""
import argparse
import secrets
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--backend', choices=('gazebo', 'isaac'), default='gazebo')
    args = parser.parse_args()
    path = Path(__file__).resolve().parents[1] / '.env'
    if path.exists():
        raise SystemExit(f'{path} already exists; refusing to replace credentials or database settings')
    path.write_text(
        f'POSTGRES_PASSWORD={secrets.token_urlsafe(36)}\n'
        f'MISSION_OPERATOR_KEY={secrets.token_urlsafe(36)}\n'
        f'MISSION_GATEWAY_KEY={secrets.token_urlsafe(36)}\n'
        f'MISSION_BACKEND={args.backend}\n')
    path.chmod(0o600)
    print(f'Created {path} with independent random secrets (mode {args.backend})')


if __name__ == '__main__': main()
