#!/usr/bin/env python
"""Build water_bodies.json: the oceans, seas, gulfs, straits and lakes that prose names.

GeoNames holds hundreds of thousands of hydrographic features, almost all of them local
lakes and inlets whose names collide with villages. Oceans, seas and gulfs are kept
whole, as is any water feature with no country, which is international water by
definition. A strait, bay, channel, sound or lake is kept only when it is named in at
least MIN_LANGUAGES languages, which is what separates the Strait of Hormuz from the
thousands of unnamed khawrs along Oman's coast.
"""
import json
import sys
from pathlib import Path

from _alternatenames import LANGUAGE_AGNOSTIC, base_language, plain, read_every_language

ALWAYS_KEPT = frozenset({'OCN', 'SEA', 'GULF'})
KEPT_WHEN_NAMED = frozenset({'STRT', 'BAY', 'BAYS', 'CHN', 'CHNM', 'SD', 'LK'})
MIN_LANGUAGES = 3

COL_COUNTRYCODE = 8

p_data = Path('datasets')
p_all = p_data.joinpath('allCountries.txt')
p_alternate = p_data.joinpath('alternateNamesV2.txt')

for path in (p_all, p_alternate):
    if not path.exists():
        sys.exit(f'{path} not found — run ./bin/download_data.py first')

candidates = {}
with p_all.open(encoding='utf-8') as fh:
    for line in fh:
        record = line.rstrip('\n').split('\t')
        if len(record) <= COL_COUNTRYCODE or record[6] != 'H':
            continue
        featurecode = record[7]
        if featurecode not in ALWAYS_KEPT and featurecode not in KEPT_WHEN_NAMED:
            continue
        candidates[record[0]] = {
            'countrycode': record[COL_COUNTRYCODE],
            'featurecode': featurecode,
            'geonameid': int(record[0]),
            'latitude': float(record[4]),
            'longitude': float(record[5]),
            'name': record[1],
        }

names = read_every_language(p_alternate, set(candidates))


def languages(geonameid: str) -> int:
    tagged = names.get(geonameid, {})
    return len({base_language(code) for code in tagged if code not in LANGUAGE_AGNOSTIC})


water_bodies = {}
for geonameid, record in candidates.items():
    keep = (
        record['featurecode'] in ALWAYS_KEPT
        or not record['countrycode']
        or languages(geonameid) >= MIN_LANGUAGES
    )
    if keep:
        water_bodies[geonameid] = {**record, 'alternatenames': plain(names, geonameid)}

p_data.joinpath('water_bodies.json').write_text(
    json.dumps(water_bodies, ensure_ascii=False), encoding='utf-8'
)
print(f'water_bodies: {len(water_bodies)} of {len(candidates)} hydrographic features')
