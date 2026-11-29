#!/usr/bin/env python3
"""
Check internal href/src references in blog/ and archive/pages/ HTML files.

Resolves relative, root-relative and https://makerlab.illinois.edu/ URLs
against the repo and lists the ones that do not exist. Fragments, query
strings, mailto:, tel:, data: and other hosts are ignored.

Usage: python3 scripts/check_internal_links.py [path ...]
Exit code 1 if any broken reference is found.
"""

import os
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

REPO = Path(__file__).resolve().parent.parent
DEFAULT_DIRS = ['blog', 'archive/pages']
SITE_HOSTS = {'makerlab.illinois.edu', 'www.makerlab.illinois.edu'}
REF_ATTRS = {'href', 'src'}


class RefParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.refs = []

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name in REF_ATTRS and value:
                self.refs.append((tag, name, value.strip(), self.getpos()[0]))

    handle_startendtag = handle_starttag


def resolve(page, ref):
    """Return the repo path an internal ref points to, or None if not internal."""
    parts = urlsplit(ref)
    if parts.scheme in ('http', 'https'):
        if parts.netloc.lower() not in SITE_HOSTS:
            return None
    elif parts.scheme:
        return None
    elif parts.netloc:
        return None
    path = unquote(parts.path)
    if not path:
        return None  # pure fragment or query
    slash = path.endswith('/')
    if parts.scheme or path.startswith('/'):
        target = REPO / path.lstrip('/')
    else:
        target = page.parent / path
    return Path(os.path.normpath(str(target))), slash


def exists(target, trailing_slash):
    """Mirror GitHub Pages: /x serves x.html, /x/ needs x/index.html."""
    target = Path(target)
    if target.is_file():
        return not trailing_slash
    if target.is_dir() and (target / 'index.html').is_file():
        return True
    if not trailing_slash and target.with_name(target.name + '.html').is_file():
        return True
    return False


def check_file(page):
    parser = RefParser()
    parser.feed(page.read_text(encoding='utf-8', errors='replace'))
    broken = []
    for tag, attr, ref, line in parser.refs:
        resolved = resolve(page, ref)
        if resolved is None:
            continue
        if not exists(*resolved):
            broken.append((line, tag, attr, ref))
    return broken


def collect(args):
    files = []
    roots = [Path(a) for a in args] if args else [REPO / d for d in DEFAULT_DIRS]
    for root in roots:
        root = root if root.is_absolute() else Path.cwd() / root
        if root.is_file():
            files.append(root)
        elif root.is_dir():
            files.extend(sorted(root.rglob('*.html')))
        else:
            sys.exit(f'error: path does not exist: {root}')
    return files


def main():
    files = collect(sys.argv[1:])
    if not files:
        sys.exit('error: no .html files found; nothing was checked')
    total = 0
    bad_files = 0
    for page in files:
        broken = check_file(page)
        if not broken:
            continue
        bad_files += 1
        try:
            shown = page.relative_to(REPO)
        except ValueError:
            shown = page
        for line, tag, attr, ref in broken:
            total += 1
            print(f'{shown}:{line}: <{tag} {attr}="{ref}">')
    print(f'\nChecked {len(files)} files: {total} broken references in {bad_files} files')
    return 1 if total else 0


if __name__ == '__main__':
    sys.exit(main())
