#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Print the open feed-entry issues: owner-opened, open, and carrying a fenced ```json block.

One number per line, oldest first. The scheduled run feeds them to append_construction_feed.py,
so an entry issue does not need a hand dispatch to be read. Issues opened by anyone else, and
issues with no json block (a landscape task, for example), are not feed entries and are skipped.
"""
import json
import os
import re
import urllib.request

repo = os.environ.get('GITHUB_REPOSITORY') or 'msalah3003-blip/msalah3003-blip.github.io'
token = os.environ.get('GITHUB_TOKEN') or ''
owner = repo.split('/')[0]
url = 'https://api.github.com/repos/%s/issues?state=open&per_page=100' % repo
req = urllib.request.Request(url, headers={'Authorization': 'Bearer ' + token,
                                          'Accept': 'application/vnd.github+json',
                                          'User-Agent': 'Mozilla/5.0'})
items = json.loads(urllib.request.urlopen(req, timeout=30).read())
nums = []
for it in sorted(items, key=lambda x: x['number']):
    if it.get('pull_request'):
        continue
    if (it.get('user') or {}).get('login') != owner:
        continue
    if 'consumed' in [l['name'] for l in it.get('labels') or []]:
        continue
    if not re.search(r'```json', it.get('body') or '', re.I):
        continue
    nums.append(it['number'])
print('\n'.join(str(n) for n in nums))
