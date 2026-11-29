#!/usr/bin/env python3
"""
Add BlogPosting + BreadcrumbList JSON-LD Schema.org markup to all blog posts.

Usage:
  python3 scripts/add_blog_schema.py                       # add schema to posts without it
  python3 scripts/add_blog_schema.py --date-modified 2026-11-29 blog/some-post.html ...

Posts that already have schema keep their existing dateModified. With
--date-modified, the named posts get that dateModified (written for new schema,
or inserted/updated in existing schema).
"""

import argparse
import json
import re
from datetime import datetime
from pathlib import Path


def parse_date(content):
    """Extract publication date from blog post HTML."""
    date_match = re.search(r'Published on\s+\w+,\s+(\d{1,2}\s+\w+\s+\d{4})', content)
    if date_match:
        try:
            dt = datetime.strptime(date_match.group(1), '%d %b %Y')
            return dt.strftime('%Y-%m-%d')
        except ValueError:
            pass
    return None


def parse_author(content):
    """Extract author from blog post HTML."""
    author_match = re.search(r'Published on.*?\n\s*by\s+(.*?)(?:\n|<)', content, re.DOTALL)
    if author_match:
        author = author_match.group(1).strip()
        if author:
            return author
    return 'MakerLab Team'


def parse_title(content):
    """Extract title from blog post HTML."""
    title_match = re.search(r'<h1>(.*?)</h1>', content, re.DOTALL)
    if title_match:
        # Strip HTML tags from title
        title = re.sub(r'<[^>]+>', '', title_match.group(1)).strip()
        return title
    return None


def parse_description(content):
    """Extract meta description from blog post HTML."""
    desc_match = re.search(r'<meta name="description" content="(.*?)"', content)
    if desc_match:
        desc = desc_match.group(1).strip()
        if desc and desc != 'Learn. Make. Share':
            return desc
    return None


def create_schema(title, slug, pub_date, author, description, date_modified=None):
    """Create BlogPosting + BreadcrumbList JSON-LD."""
    schema = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "BlogPosting",
                "headline": title,
                "url": f"https://makerlab.illinois.edu/blog/{slug}.html",
                "datePublished": pub_date,
                "author": {
                    "@type": "Person" if author != "MakerLab Team" and author != "Illinois MakerLab" else "Organization",
                    "name": author
                },
                "publisher": {
                    "@type": "Organization",
                    "name": "Illinois MakerLab",
                    "url": "https://makerlab.illinois.edu/"
                },
                "mainEntityOfPage": {
                    "@type": "WebPage",
                    "@id": f"https://makerlab.illinois.edu/blog/{slug}.html"
                }
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": 1,
                        "name": "Home",
                        "item": "https://makerlab.illinois.edu/"
                    },
                    {
                        "@type": "ListItem",
                        "position": 2,
                        "name": "Blog",
                        "item": "https://makerlab.illinois.edu/blog/"
                    },
                    {
                        "@type": "ListItem",
                        "position": 3,
                        "name": title
                    }
                ]
            }
        ]
    }

    if date_modified:
        posting = schema["@graph"][0]
        posting_items = list(posting.items())
        idx = [k for k, _ in posting_items].index("datePublished") + 1
        posting_items.insert(idx, ("dateModified", date_modified))
        schema["@graph"][0] = dict(posting_items)

    if description:
        schema["@graph"][0]["description"] = description

    return schema


def set_date_modified(content, date_modified):
    """Insert or update dateModified in existing BlogPosting JSON-LD.

    Returns the new content, or None if there is nothing to change.
    """
    existing = re.search(r'^(\s*)"dateModified": "[^"]*"', content, re.MULTILINE)
    if existing:
        new_content = content.replace(
            existing.group(0), f'{existing.group(1)}"dateModified": "{date_modified}"', 1)
    else:
        new_content, n = re.subn(
            r'^(\s*)("datePublished": "[^"]*",)\n',
            rf'\1\2\n\1"dateModified": "{date_modified}",\n',
            content, count=1, flags=re.MULTILINE)
        if not n:
            return None
    return None if new_content == content else new_content


def add_schema_to_file(file_path, date_modified=None):
    """Add JSON-LD schema to a blog post HTML file."""
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    slug = file_path.stem

    # Existing schema is kept as is (including any existing dateModified);
    # dateModified is only written when explicitly requested.
    if 'application/ld+json' in content:
        if not date_modified:
            return False
        new_content = set_date_modified(content, date_modified)
        if new_content is None:
            return False
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(new_content)
        return True

    title = parse_title(content)
    if not title:
        print(f'  Skipped (no title): {file_path.name}')
        return False

    pub_date = parse_date(content)
    if not pub_date:
        print(f'  Skipped (no date): {file_path.name}')
        return False

    author = parse_author(content)
    description = parse_description(content)

    schema = create_schema(title, slug, pub_date, author, description, date_modified)
    schema_tag = f'  <script type="application/ld+json">\n  {json.dumps(schema, indent=2, ensure_ascii=False).replace(chr(10), chr(10) + "  ")}\n  </script>'

    # Insert before </head>
    new_content = content.replace('</head>', f'{schema_tag}\n</head>')

    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(new_content)

    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('files', nargs='*', help='blog post files (default: all of blog/)')
    parser.add_argument('--date-modified', metavar='YYYY-MM-DD',
                        help='write this dateModified for the given posts')
    args = parser.parse_args()
    if args.date_modified:
        datetime.strptime(args.date_modified, '%Y-%m-%d')
        if not args.files:
            parser.error('--date-modified needs explicit post files')

    if args.files:
        blog_files = [Path(f) for f in args.files]
    else:
        blog_dir = Path(__file__).resolve().parent.parent / 'blog'
        blog_files = sorted(blog_dir.glob('*.html'))

    print(f'Found {len(blog_files)} HTML files')

    updated = 0
    skipped = 0

    for file_path in blog_files:
        if file_path.name == 'index.html':
            continue

        if add_schema_to_file(file_path, args.date_modified):
            updated += 1
        else:
            skipped += 1

    print(f'\nUpdated: {updated}, Skipped: {skipped}')


if __name__ == '__main__':
    main()
