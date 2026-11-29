#!/usr/bin/env python3
"""Create a new publish directory from an explicit public-file allowlist.

Publish this output after the owner switches Pages away from repository-root
publishing. This script does not change Pages settings or deploy anything.
"""
from pathlib import Path
import shutil

PUBLIC_DIRS = ('blog', 'courses', 'summer', 'css', 'js', 'images', 'api', 'articles')
PUBLIC_ROOT = ('CNAME', 'robots.txt', 'sitemap.xml', 'llms.txt', 'agent-guide.json')
EXTENSIONS = {'.html', '.css', '.js', '.json', '.png', '.jpg', '.jpeg', '.webp', '.gif', '.svg', '.ico', '.pdf', '.woff', '.woff2', '.ttf', '.yaml', '.mp4'}

def build(root: Path, output: Path) -> int:
    if output.exists():
        raise FileExistsError('Use a new output directory; existing output is never overwritten')
    output.mkdir(parents=True)
    candidates = list(root.glob('*.html')) + [root / n for n in PUBLIC_ROOT]
    candidates += [root / 'data/summer-camps-2026.json']
    candidates += list((root / 'archive/pages').glob('*.html'))  # 52 blog posts link here
    for name in PUBLIC_DIRS:
        candidates.extend((root / name).rglob('*'))
    count = 0
    for source in sorted(set(candidates)):
        relative = source.relative_to(root)
        if any(part.startswith('.') for part in relative.parts):
            continue
        if any((root / Path(*relative.parts[:i])).is_symlink() for i in range(1, len(relative.parts) + 1)):
            continue
        if not source.is_file():
            continue
        if len(relative.parts) > 1 and source.suffix.lower() not in EXTENSIONS:
            continue
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        count += 1
    (output / '.nojekyll').touch()
    return count

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(f'Prepared {build(Path(__file__).resolve().parent.parent, args.output.resolve())} public files')
