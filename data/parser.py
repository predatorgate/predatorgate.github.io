# -*- coding: utf-8 -*-

import csv
import hashlib
import json
import requests
from time import sleep
from bs4 import BeautifulSoup


def make_entry_id(date, description):
    """Generate a stable 8-char hex ID from date + description.

    This is deterministic: the same date and description will always
    produce the same ID, regardless of row position in the spreadsheet.
    """
    raw = f"{date}|{description}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:8]


def split_urls(cell):
    """Split a link cell into its URLs.

    A cell holds one or more URLs separated by spaces. Split on
    whitespace only, never on "http": archive links (web.archive.org,
    archive.is) contain a second "https://" and must stay in one piece.
    """
    return cell.split()


def fetch_linkmix(url):
    """Return the URLs bundled in a linkmix.co page (old entries only)."""
    flag = False
    while not flag:
        try:
            r = requests.get(url)
            flag = True
        except:
            print('Error when collecting page, sleeping')
            sleep(5)
    soup = BeautifulSoup(r.text, 'html.parser')
    return [node.text for node in soup.find_all('div', {'class': 'mainURL'})]


def save(sources):
    with open('sources.json', 'w') as f:
        f.write(json.dumps(sources, indent=4))


try:
    with open('sources.json') as f:
        sources = json.load(f)
except FileNotFoundError:
    sources = {}

with open('timeline.csv', encoding='utf-8', newline='') as f:
    reader = csv.reader(f)
    for idx, row in enumerate(reader):
        if idx > 0:
            date = row[0]
            event = row[1]
            urls = split_urls(row[2])

            # skip empty rows (trailing rows from the spreadsheet)
            if not date and not event:
                continue
            if not urls:
                continue

            entry_key = make_entry_id(date, event)

            if not any('linkmix.co' in u for u in urls):
                # URLs written directly in the cell: the spreadsheet is the
                # source of truth, so a corrected link replaces the saved one.
                if sources.get(entry_key) != urls:
                    verb = 'Updating' if entry_key in sources else 'Adding'
                    print(f'[*] {verb} sources for', date,
                          f'(id: {entry_key}, {len(urls)} url(s))')
                    sources[entry_key] = urls
                    save(sources)
            elif entry_key not in sources:
                # Old entries that bundle their sources in a linkmix.co page.
                print('[*] Getting source for', date, f'(id: {entry_key})')
                resolved = []
                for u in urls:
                    resolved += fetch_linkmix(u) if 'linkmix.co' in u else [u]
                if not resolved:
                    print('[!] No URLs found for', date, f'(id: {entry_key});',
                          'not saved, check the link:', ' '.join(urls))
                    continue
                sources[entry_key] = resolved
                save(sources)
