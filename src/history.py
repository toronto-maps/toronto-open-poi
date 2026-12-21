"""What the kept pulls say about a premise that today's pull cannot.

Each data/pull-YYYY-MM-DD/ is one earlier state of the two City feeds. Set against the
pull being built they give four things a mapper can use, and only these are shown:

  new       the premise was absent from a pull in the last six months and was first
            inspected after it -- a shop that opened recently, so likely unmapped and
            likely open.
  renamed   a name conflict where OSM carries the name this licence had in an earlier
            pull: the business was renamed and OSM has not caught up.
  replaced  a name conflict where OSM carries a name that was licensed at this address
            in an earlier pull and no longer is: a turnover OSM has not caught.
  ended     an OSM POI no licence matches, whose name was licensed at its address in an
            earlier pull: the licence dropped out of the feed, so it has probably closed.

With no earlier pull on disk nothing is added and the page is as it was.
"""
import collections
import csv
import datetime
import json
import os
import re

from src import config, reduce

PULL = re.compile(r'^pull-(\d{4}-\d{2}-\d{2})$')
SUMMARY = 'premises.json'
SUMMARY_VERSION = 1
# A premise stops counting as new this long after the pull it was first absent from.
NEW_WINDOW_DAYS = 183


def _read(folder):
    """One pull as [source, id, name, address key] per premise, newest inspection's name."""
    out = []
    with open(os.path.join(folder, 'ds.csv'), encoding='utf-8-sig') as fh:
        rows = list(csv.DictReader(fh))
    for r in reduce._latest(rows, lambda x: x['estId'], lambda x: x['inspectionDate']):
        out.append(['dinesafe', r['estId'], r['estName'],
                    reduce.split_key(reduce.parse_address(r['address'])[0])])
    with open(os.path.join(folder, 'bs.geojson'), encoding='utf-8') as fh:
        rows = [f['properties'] for f in json.load(fh)['features']]
    for r in reduce._latest(rows, lambda x: str(x['estId']), lambda x: x['insDate'] or ''):
        out.append(['bodysafe', str(r['estId']), r['estName'],
                    reduce.split_key(reduce.parse_address(r['addrFull'])[0])])
    return out


def _summary(folder):
    """``_read``, kept beside the pull: a year of pulls is 3 GB to parse on every build."""
    path = os.path.join(folder, SUMMARY)
    if os.path.exists(path):
        with open(path, encoding='utf-8') as fh:
            doc = json.load(fh)
        if doc.get('version') == SUMMARY_VERSION:
            return doc['premises']
    premises = _read(folder)
    with open(path + '.part', 'w', encoding='utf-8', newline='\n') as fh:
        json.dump(dict(version=SUMMARY_VERSION, premises=premises), fh)
    os.replace(path + '.part', path)
    return premises


def pulls(before):
    """[(date, premises)] for every kept pull older than ``before``, oldest first."""
    out = []
    for name in sorted(os.listdir(config.DATA_DIR)):
        m = PULL.match(name)
        folder = config.data(name)
        if (m and m.group(1) < before
                and all(os.path.exists(os.path.join(folder, n)) for n in ('ds.csv', 'bs.geojson'))):
            out.append((m.group(1), _summary(folder)))
    return out


def current_date():
    """The day the pull being built was downloaded."""
    stamp = min(os.path.getmtime(config.data(n)) for n in ('ds.csv', 'bs.geojson'))
    return datetime.date.fromtimestamp(stamp).isoformat()


def annotate(records, orphans):
    """Attach ``hist`` and its evidence to records and orphans. Returns the date of the
    oldest pull compared against, or None when there is none."""
    earlier = pulls(current_date())
    if not earlier:
        return None

    first_id = {}                              # (source, id) -> first pull date
    first_shop = {}                            # (source, key, name key) -> first pull date
    names_of = collections.defaultdict(dict)   # (source, id) -> {name key: (name, last date)}
    names_at = collections.defaultdict(dict)   # (source, key) -> {name key: (name, last date)}
    for day, premises in earlier:
        for source, est, name, key in premises:
            nk = reduce.name_key(name)
            first_id.setdefault((source, est), day)
            names_of[(source, est)][nk] = (name, day)
            if key:
                first_shop.setdefault((source, key, nk), day)
                names_at[(source, key)][nk] = (name, day)
    days = [day for day, _ in earlier]
    baseline, latest = days[0], days[-1]
    today = datetime.date.fromisoformat(current_date())
    recent = (today - datetime.timedelta(days=NEW_WINDOW_DAYS)).isoformat()

    now_at = collections.defaultdict(set)
    for r in records:
        if r['key']:
            now_at[(r['source'], r['key'])].add(reduce.name_key(r['name']))

    for r in records:
        source, mine = r['source'], reduce.name_key(r['name'])
        ids = [r['est_id']] + (r.get('also_licensed_as') or [])
        seen = [first_id[(source, i)] for i in ids if (source, i) in first_id]
        if r['key'] and (source, r['key'], mine) in first_shop:
            seen.append(first_shop[(source, r['key'], mine)])

        # New: in no earlier pull, and not merely an old premise the feed took in late --
        # DineSafe's migration is still back-filling those. An archive category means
        # the premise predates 2024; a first inspection before the last pull means that
        # pull should have had it.
        old_premise = source == 'dinesafe' and r['type'] is not None
        first = min(seen) if seen else None
        since = days[days.index(first) - 1] if first else latest
        if (first != baseline and not old_premise and since >= recent
                and (r.get('first_inspection') or '') > since):
            r['hist'] = 'new'
            r['hist_since'] = since

        was = {}
        for i in ids:
            for nk, (name, day) in names_of.get((source, i), {}).items():
                if nk != mine:
                    was[nk] = (name, day)
        if was:
            r['was'] = sorted(was.values(), key=lambda x: x[1], reverse=True)

        if r['verdict'] == 'conflict' and r.get('osm_tags'):
            theirs = reduce.osm_name_keys(r['osm_tags'])
            hit = theirs & set(was)
            if hit:
                r['hist'], r['reason'] = 'renamed', 'renamed'
                r['hist_name'] = was[sorted(hit)[0]]
            elif r['key']:
                here = names_at.get((source, r['key']), {})
                gone = (theirs & set(here)) - now_at[(source, r['key'])]
                if gone:
                    r['hist'], r['reason'] = 'replaced', 'replaced'
                    r['hist_name'] = here[sorted(gone)[0]]

    for o in orphans:
        for source in ('dinesafe', 'bodysafe'):
            here = names_at.get((source, o['key']), {})
            gone = (o['name_keys'] & set(here)) - now_at[(source, o['key'])]
            if gone:
                o['hist'] = 'ended'
                o['hist_name'] = here[sorted(gone)[0]]
                break
    return baseline
