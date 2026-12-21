"""Pull everything the explorer is built from into data/.

Five artefacts: the two live feeds, DineSafe's frozen historical archive (the only
surviving source of the establishment category), and two Overpass extracts -- the
POIs to conflate against, and addressed buildings, to tell whether adding an address
to a POI node would merely duplicate the one already on its building.
"""
import datetime
import json
import os
import shutil
import time

import requests
from layerkit import overpass
from layerkit.overpass import OsmUnavailable

from src import config

HEADERS = {'User-Agent': 'toronto-open-poi (github.com/skfd)'}

FOOD_TAGS = (
    'amenity~"^(restaurant|fast_food|cafe|bar|pub|food_court|ice_cream|biergarten|nightclub)$"',
    'shop~"^(bakery|butcher|convenience|supermarket|deli|pastry|confectionery|greengrocer|'
    'frozen_food|seafood|alcohol|beverages|coffee|tea|chocolate|health_food|farm)$"',
)
BODY_TAGS = ('shop~"^(hairdresser|beauty|tattoo|piercing|massage|nail)$"',)
BUILDING_TAGS = ('building"]["addr:housenumber',)

# The feeds the City overwrites: what each dated pull keeps.
KEPT = ('ds.csv', 'bs.geojson')


def _ckan_resource(package, predicate):
    r = requests.get('%s/api/3/action/package_show' % config.CKAN,
                     params={'id': package}, timeout=60)
    r.raise_for_status()
    for res in r.json()['result']['resources']:
        if predicate(res):
            return res['url']
    raise LookupError('no resource in %s matched' % package)


def _download(url, name, force=False):
    path = config.data(name)
    if os.path.exists(path) and os.path.getsize(path) and not force:
        print('have %s' % name)
        return path
    print('get  %s' % name)
    r = requests.get(url, timeout=900)
    r.raise_for_status()
    _replace(path, r.content)
    return path


def _replace(path, content):
    """Write beside the file, then swap: a run cut short leaves the old copy whole."""
    with open(path + '.part', 'wb') as fh:
        fh.write(content)
    os.replace(path + '.part', path)


def _bracket(tag):
    key, _, rest = tag.partition('~')
    return '"%s"~%s' % (key, rest) if rest else '"%s"' % key


def _overpass(tags, name, min_elements, force=False):
    """One extract, trying the mirror list several times -- the public instance sheds
    load under 504. layerkit refuses a reply that is too small or too old."""
    path = config.data(name)
    if os.path.exists(path) and os.path.getsize(path) and not force:
        print('have %s' % name)
        return path
    south, west, north, east = config.TORONTO_BBOX
    bbox = '%s,%s,%s,%s' % (south, west, north, east)
    body = ''.join('nwr[%s](%s);' % (_bracket(t), bbox) for t in tags)
    query = '[out:json][timeout:300];(%s);out center tags;' % body
    print('get  %s' % name)
    for attempt in range(config.OVERPASS_ROUNDS):
        if attempt:
            time.sleep(config.OVERPASS_ROUND_WAIT)
        for url in config.OVERPASS_URLS:
            data = overpass.try_overpass(
                url, query, user_agent=HEADERS['User-Agent'], timeout=300,
                min_elements=min_elements, max_age_days=config.OSM_MAX_AGE_DAYS)
            if data:
                _replace(path, json.dumps(data).encode('utf-8'))
                return path
    raise OsmUnavailable('no Overpass mirror gave a usable %s' % name)


def keep_pull(day=None):
    """Copy the two City feeds to data/pull-YYYY-MM-DD/, where no later run touches them.

    The City overwrites both feeds, so a place opening, closing or being re-keyed shows
    only in the difference between pulls. The archive never changes and OSM keeps its
    own history, so neither is copied.
    """
    day = day or datetime.date.today().isoformat()
    folder = config.data('pull-%s' % day)
    os.makedirs(folder, exist_ok=True)
    for name in KEPT:
        shutil.copy2(config.data(name), os.path.join(folder, name + '.part'))
        os.replace(os.path.join(folder, name + '.part'), os.path.join(folder, name))
    print('kept %s in %s' % (' and '.join(KEPT), folder))
    return folder


def fetch(force=False):
    os.makedirs(config.DATA_DIR, exist_ok=True)
    _download(_ckan_resource('dinesafe', lambda r: r.get('name') == 'Dinesafe.csv'),
              'ds.csv', force)
    _download(_ckan_resource('dinesafe', lambda r: r.get('format') == 'ZIP'),
              'dsh.zip', force)
    _download(_ckan_resource('bodysafe', lambda r: r.get('name') == 'bodysafe - 4326.geojson'),
              'bs.geojson', force)
    _overpass(FOOD_TAGS, 'osm_food.json', config.OSM_MIN_FOOD, force)
    _overpass(BODY_TAGS, 'osm_body.json', config.OSM_MIN_BODY, force)
    _overpass(BUILDING_TAGS, 'osm_buildings.json', config.OSM_MIN_BUILDINGS, force)

    # Dedup: an element tagged amenity=cafe AND shop=bakery answers both queries.
    # Mirrors also lag each other by a few percent, so both halves come from one run.
    merged = {}
    stamps = []
    for name in ('osm_food.json', 'osm_body.json'):
        with open(config.data(name), encoding='utf-8') as fh:
            data = json.load(fh)
        stamps.append(data['osm3s']['timestamp_osm_base'])
        for e in data['elements']:
            merged[(e['type'], e['id'])] = e
    with open(config.data('osm.json'), 'w', encoding='utf-8') as fh:
        # The older stamp of the two: the page shows it as the date of its OSM data.
        json.dump({'osm3s': {'timestamp_osm_base': min(stamps)},
                   'elements': list(merged.values())}, fh)
    print('merged %d distinct OSM POIs' % len(merged))
