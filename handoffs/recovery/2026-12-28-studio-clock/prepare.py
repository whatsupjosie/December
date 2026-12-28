"""Apply this recovery candidate to a clean validation checkout without overwriting changes."""
from pathlib import Path
from subprocess import run
import shutil

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE = 'bf13a93df33827455bb889b6748527cb0dabe245'


def git(*args):
    return run(['git', *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def prepare():
    git('rev-parse', '--verify', BASE + '^{commit}')
    jobs = []
    for source in sorted((HERE / 'source').rglob('*.candidate')):
        path = source.relative_to(HERE / 'source').with_suffix('').as_posix()
        dest = ROOT / path
        if source.is_symlink() or dest.is_symlink() or dest.resolve() != dest:
            raise SystemExit(f'Unexpected link in {path}')
        prior = git('ls-tree', BASE, '--', path)
        if prior:
            if not dest.is_file() or git('hash-object', '--', path) != prior.split()[2]:
                raise SystemExit(f'Changed target, preserve and reconcile {path}')
        elif dest.exists():
            raise SystemExit(f'New target already exists, preserve {path}')
        if git('status', '--porcelain', '--', path):
            raise SystemExit(f'Local edits at {path}')
        jobs.append((source, dest))
    if not jobs:
        raise SystemExit('No candidate files')
    for source, dest in jobs:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
        print(dest.relative_to(ROOT))


if __name__ == '__main__':
    prepare()
