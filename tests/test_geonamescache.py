from geonamescache import GeonamesCache

gc = GeonamesCache()


def test_get_admin1_codes():
    admin1 = gc.get_admin1_codes()
    assert len(admin1) > 3000
    for key, name, geonameid in (
        ('US.CA', 'California', 5332921),
        ('ES.51', 'Andalusia', 2593109),
        ('VE.25', 'Distrito Capital', 3640847),
    ):
        assert name == admin1[key]['name']
        assert geonameid == admin1[key]['geonameid']


def test_admin1_alternate_names_are_grouped_by_language():
    dutch = gc.get_admin1_codes()['NL.11']['alternatenames']
    assert 'South Holland' in dutch['en']
    assert 'Zuid-Holland' in dutch['nl']
    assert 'Súd-Hollân' in dutch['fy']


def test_admin1_alternate_names_exclude_foreign_languages():
    # Regression: names used to come from the untagged `alternatenames` column of
    # allCountries, which mixes in GeoNames' ASCII romanisation of every language it
    # holds. The Greek name for Qabala Rayon, Καμπάλα, romanises to a literal "Kampala",
    # so a scorer matching Uganda's capital in text voted for Azerbaijan.
    qabala = gc.get_admin1_codes()['AZ.38']
    assert 'Kampala' not in gc.get_admin1_names(qabala, historic=True)
    assert 'el' not in qabala['alternatenames']
    # Armenian is one of Azerbaijan's languages, so it stays, in its own script rather
    # than as the "Gabalayi srjan" romanisation.
    assert 'Գաբալայի շրջան' in qabala['alternatenames']['hy']


def test_admin1_alternate_names_exclude_reference_codes():
    languages = {lang for a in gc.get_admin1_codes().values() for lang in a['alternatenames']}
    assert not languages & {'link', 'wkdt', 'post', 'iata', 'icao', 'unlc', 'phon', 'piny'}


def test_admin1_englishname():
    # The English form the older admin1CodesASCII.txt named each division after, which
    # `name` no longer carries since it comes from the current allCountries ADM1 row.
    for key, name, english in (
        ('CD.11', 'Province du Nord-Kivu', 'North Kivu'),
        ('NL.11', 'Provincie Zuid-Holland', 'South Holland'),
        ('KE.05', 'Nairobi', 'Nairobi County'),
        ('NG.05', 'Lagos State', 'Lagos'),
    ):
        admin1 = gc.get_admin1_codes()[key]
        assert admin1['name'] == name
        assert admin1['englishname'] == english


def test_admin1_englishname_is_empty_when_there_is_no_english_row():
    admin1 = gc.get_admin1_codes()
    missing = [a for a in admin1.values() if not a['englishname']]
    assert missing
    assert all(a['alternatenames'].get('en', []) == [] for a in missing)


def test_get_admin1_names_puts_the_name_first_and_deduplicates():
    names = gc.get_admin1_names(gc.get_admin1_codes()['NG.11'])
    assert names[0] == 'Federal Capital Territory'
    assert len(names) == len(set(names))
    assert 'FCT' in names


def test_get_admin1_names_can_select_languages():
    # VE.25 renamed from Distrito Federal to Distrito Capital; both Spanish forms are
    # current in the source, so both must resolve.
    names = gc.get_admin1_names(gc.get_admin1_codes()['VE.25'], languages=('es',))
    assert 'Distrito Capital' in names
    assert 'Distrito Federal' in names


def test_get_admin1_names_always_includes_untagged_names_and_abbreviations():
    # Neither key is a language, so selecting languages must not drop them.
    names = gc.get_admin1_names(gc.get_admin1_codes()['NL.11'], languages=('en',))
    assert 'Sudholland' in names  # untagged
    assert 'zh' in names  # abbr, the Dutch abbreviation for Zuid-Holland
    assert 'Súd-Hollân' not in names  # fy, not selected


def test_get_admin1_names_historic_is_opt_in():
    western_australia = gc.get_admin1_codes()['AU.08']
    assert 'Swan River Colony' in western_australia['historicnames']['']
    assert 'Swan River Colony' not in gc.get_admin1_names(western_australia)
    assert 'Swan River Colony' in gc.get_admin1_names(western_australia, historic=True)


def test_admin1_code_resolves_city_reference():
    # Cities store countrycode and admin1code separately, the composite
    # admin1 key allows resolving these references.
    city = gc.get_cities()['5368361']
    assert city['name'] == 'Los Angeles'
    key = f"{city['countrycode']}.{city['admin1code']}"
    assert gc.get_admin1_codes()[key]['name'] == 'California'


def test_get_admin2_codes():
    admin2 = gc.get_admin2_codes()
    assert len(admin2) > 40000
    for key, name, geonameid in (
        ('NL.11.0599', 'Rotterdam', 2747890),
        ('US.CA.037', 'Los Angeles County', 5368381),
    ):
        assert name == admin2[key]['name']
        assert geonameid == admin2[key]['geonameid']


def test_get_admin1_by_city():
    city = gc.get_cities()['2747891']
    assert city['name'] == 'Rotterdam'
    assert city['admin1code'] == '11'
    admin1 = gc.get_admin1_by_city(city)
    assert admin1 is not None
    assert admin1['name'] == 'Provincie Zuid-Holland'


def test_get_admin2_by_city():
    city = gc.get_cities()['2747891']
    admin2 = gc.get_admin2_by_city(city)
    assert admin2 is not None
    assert admin2['name'] == 'Rotterdam'
    assert admin2['geonameid'] == 2747890


def test_get_admin_by_city_unresolvable():
    # Missing or unknown codes must return None rather than raise or build a
    # partial key such as 'NL.'.
    city = dict(gc.get_cities()['2747891'])
    for field in ('countrycode', 'admin1code', 'admin2code'):
        broken = {**city, field: ''}
        assert gc.get_admin2_by_city(broken) is None
    assert gc.get_admin1_by_city({**city, 'admin1code': ''}) is None
    assert gc.get_admin1_by_city({**city, 'admin1code': 'ZZ'}) is None


def test_admin2_code_resolves_city_reference():
    # Cities store countrycode, admin1code and admin2code separately, the
    # composite admin2 key allows resolving these references.
    city = gc.get_cities()['2747891']
    key = f"{city['countrycode']}.{city['admin1code']}.{city['admin2code']}"
    assert key == 'NL.11.0599'
    assert gc.get_admin2_codes()[key]['name'] == 'Rotterdam'


def test_get_timezones():
    timezones = gc.get_timezones()
    assert len(timezones) > 400
    amsterdam = timezones['Europe/Amsterdam']
    assert amsterdam['countrycode'] == 'NL'
    assert amsterdam['rawoffset'] == 1.0


def test_get_timezones_by_country():
    assert [tz['timezoneid'] for tz in gc.get_timezones_by_country('NL')] == ['Europe/Amsterdam']

    # The US spans many zones, the list must be sorted by time zone id.
    us = [tz['timezoneid'] for tz in gc.get_timezones_by_country('US')]
    assert len(us) > 20
    assert us == sorted(us)
    assert 'Pacific/Honolulu' in us
    assert all(tz['countrycode'] == 'US' for tz in gc.get_timezones_by_country('US'))


def test_get_timezones_by_country_edge_cases():
    # Country codes are matched case insensitively.
    assert gc.get_timezones_by_country('nl') == gc.get_timezones_by_country('NL')

    # Unknown codes return an empty list rather than raising.
    assert gc.get_timezones_by_country('ZZ') == []


def test_city_timezone_is_in_timezones():
    # Every timezone referenced by a city record must exist in the dataset.
    timezones = gc.get_timezones()
    assert all(city['timezone'] in timezones for city in gc.get_cities().values())


def test_city_featurecode():
    cities = gc.get_cities()
    assert cities['2747891']['featurecode'] == 'PPL'
    # Feature codes are never blank in these datasets.
    assert all(city['featurecode'] for city in cities.values())

    # PPLC marks the capital of a political entity, which is how the datasets
    # include capitals that fall below their population threshold.
    capitals = {city['name'] for city in cities.values() if city['featurecode'] == 'PPLC'}
    for capital in ('Nuuk', 'Belmopan', 'Madrid', 'Washington'):
        assert capital in capitals


def test_search_cities_by_featurecode():
    seats = gc.search_cities('PPLG', attribute='featurecode', contains_search=False)
    assert seats
    assert all(city['featurecode'] == 'PPLG' for city in seats)


def test_country_alternate_names_are_grouped_by_language():
    countries = gc.get_countries()
    dutch = countries['NL']['alternatenames']
    assert 'Pays-Bas' in dutch['fr']
    assert 'Niederlande' in dutch['de']
    assert 'Holland' in dutch['en']
    # Every country has at least one alternate name.
    assert all(country['alternatenames'] for country in countries.values())


def test_country_alternate_names_exclude_reference_codes():
    # link/wkdt/post/iata/... rows are ids and codes, not names anyone writes in prose.
    languages = {lang for c in gc.get_countries().values() for lang in c['alternatenames']}
    assert not languages & {'link', 'wkdt', 'post', 'iata', 'icao', 'unlc', 'phon', 'piny'}


def test_get_country_names_puts_the_name_first_and_deduplicates():
    names = gc.get_country_names(gc.get_countries()['GB'])
    assert names[0] == 'United Kingdom'
    assert len(names) == len(set(names))
    assert 'Reino Unido' in names
    assert 'Royaume-Uni' in names


def test_get_country_names_can_select_languages():
    names = gc.get_country_names(gc.get_countries()['GB'], languages=('pt',))
    assert 'Reino Unido' in names
    assert 'Royaume-Uni' not in names


def test_get_country_names_always_includes_unlanguaged_names():
    # "The Netherlands" is the record's name and its `en` names lack the bare form, which
    # sits under the empty-language key — selecting languages must not drop it.
    names = gc.get_country_names(gc.get_countries()['NL'], languages=('fr',))
    assert 'Netherlands' in names
    assert 'Pays-Bas' in names


def test_get_country_names_ignores_unknown_languages():
    names = gc.get_country_names(gc.get_countries()['NL'], languages=('zz',))
    assert 'Netherlands' in names


def test_get_countries_by_names():
    # Length of get_countries_by_names dict and get_countries dict must be
    # the same, unless country names wouldn't be unique.
    assert len(gc.get_countries_by_names()), len(gc.get_countries())


def test_get_cities_by_name():
    cities = gc.get_cities()
    for gid, name in (('3191316', 'Samobor'), ('3107112', 'Rivas-Vaciamadrid')):
        assert name == cities[gid]['name']


def test_get_cities_by_name_madrid():
    assert len(gc.get_cities_by_name('Madrid')) > 1


def test_get_cities_by_name_returns_city_records():
    rotterdams = gc.get_cities_by_name('Rotterdam')
    assert len(rotterdams) == 2
    # Records are returned directly, not wrapped in single-key dictionaries.
    assert sorted(city['countrycode'] for city in rotterdams) == ['NL', 'US']
    assert all(city['name'] == 'Rotterdam' for city in rotterdams)

    # The records are the same objects held by get_cities(), not copies.
    assert gc.get_cities()['2747891'] in rotterdams


def test_get_cities_by_name_unknown():
    assert gc.get_cities_by_name('Nonexistent Place') == []


def test_get_cities_by_names_index():
    index = gc.get_cities_by_names()
    assert index is gc.get_cities_by_names()

    # Every city must appear under its own name, and nothing may be lost.
    cities = gc.get_cities()
    assert sum(len(records) for records in index.values()) == len(cities)
    assert len(index) < len(cities)  # names are not unique
    for city in cities.values():
        assert city in index[city['name']]


def test_cities_in_us_states():
    cities = gc.get_cities()
    for gid, name, us_state in (('4164138', 'Miami', 'FL'), ('4525353', 'Springfield', 'OH')):
        assert name == cities[gid]['name']
        assert us_state == cities[gid]['admin1code']


def test_search_cities():
    cities = gc.search_cities('Kyiv')
    assert len(cities) >= 1


def test_city_alternate_names_are_grouped_by_language():
    kyiv = gc.get_cities()['703448']
    assert kyiv['alternatenames']['uk'] == ['Київ']
    assert 'Кием' not in kyiv['alternatenames'].get('ru', [])
    assert 'Kyiv' in kyiv['alternatenames']['en']
    # Historic is per language, not per city: "Kiev" is the superseded English name and
    # at the same time the current preferred French one, so it is in both buckets.
    assert kyiv['historicnames']['en'] == ['Kiev']
    assert kyiv['alternatenames']['fr'][0] == 'Kiev'
    assert gc.search_cities('Kiev') == [kyiv]
    assert gc.search_cities('Kiev', 'historicnames', contains_search=False) == [kyiv]


def test_city_alternate_names_exclude_romanisations_and_foreign_languages():
    # Regression: names used to come from the untagged `alternatenames` column of the
    # cities dumps, which mixes in GeoNames' ASCII romanisation of every language a
    # place has a name in, so Rotterdam carried "Roterdam" and "Ratehrdam".
    rotterdam = gc.get_cities()['2747891']
    flat = [n for bucket in rotterdam['alternatenames'].values() for n in bucket]
    assert 'Roterdam' not in flat
    assert 'Ratehrdam' not in flat
    assert 'nl' in rotterdam['alternatenames']
    # Japanese is not a language of the Netherlands, nor one of the worldwide ones.
    assert 'ja' not in rotterdam['alternatenames']


def test_city_alternate_names_keep_spanish_and_french_everywhere():
    # Both are kept whatever the city's country, because their exonyms are what a user
    # types for a city anywhere. Divisions stay scoped to their own country's languages.
    assert 'Róterdam' in gc.get_cities()['2747891']['alternatenames']['es']
    assert gc.get_cities()['2643743']['alternatenames']['es'] == ['Londres']
    assert 'Núremberg' in gc.get_cities()['2861650']['alternatenames']['es']
    assert 'Copenhague' in gc.get_cities()['2618425']['alternatenames']['fr']
    assert 'es' not in gc.get_admin1_codes()['NL.11']['alternatenames']


def test_get_city_names():
    kyiv = gc.get_cities()['703448']
    names = gc.get_city_names(kyiv)
    assert names[0] == 'Kyiv'
    assert 'Київ' in names
    assert names == list(dict.fromkeys(names))

    # "Kiev" is historic in English only, so a language filter is what excludes it.
    assert 'Kiev' not in gc.get_city_names(kyiv, languages=('en', 'uk'))
    assert 'Kiev' in gc.get_city_names(kyiv, languages=('en',), historic=True)
    assert gc.get_city_names(kyiv, languages=('uk',)) == ['Kyiv', 'Київ']
    # An unknown code contributes nothing rather than raising.
    assert gc.get_city_names(kyiv, languages=('zz',)) == ['Kyiv']


def test_search_cities_index_matches_a_scan():
    # The exact, case insensitive path is answered from an index; every other combination
    # scans. They must agree on membership, though not on order.
    def values(city, attribute):
        value = city[attribute]
        return [v for bucket in value.values() for v in bucket] if isinstance(value, dict) else [value]

    for query, attribute in (('London', 'name'), ('London', 'alternatenames'), ('NL', 'countrycode')):
        indexed = gc.search_cities(query, attribute, contains_search=False)
        scanned = [
            c for c in gc.get_cities().values()
            if query.casefold() in [v.casefold() for v in values(c, attribute)]
        ]
        assert sorted(c['geonameid'] for c in indexed) == sorted(c['geonameid'] for c in scanned)


def test_search_cities_case_sensitive():
    cities = gc.search_cities('Stoke-On-Trent', case_sensitive=True)
    assert len(cities) == 0
    cities = gc.search_cities('Stoke-On-Trent')
    assert len(cities) == 1


def test_search_cities_alternatenames_contains_search():
    assert (
        len(gc.search_cities('London'))
        > len(gc.search_cities('London', contains_search=False))
        > 1
    )


def test_search_cities_name_contains_search():
    assert (
        len(gc.search_cities('London', 'name'))
        > len(gc.search_cities('London', 'name', contains_search=False))
        > 1
    )


def test_search_cities_alternatenames_contains_search_and_case_sensitive():
    assert (
        len(gc.search_cities('London', case_sensitive=True))
        > len(gc.search_cities('London', case_sensitive=True, contains_search=False))
        > 1
    )


def test_search_cities_name_contains_search_and_case_sensitive():
    assert (
        len(gc.search_cities('London', 'name', case_sensitive=True))
        > len(gc.search_cities('London', 'name', case_sensitive=True, contains_search=False))
        > 1
    )


def test_datasets_are_cached_per_instance():
    # Regression: _load_data used to return the parsed data without storing it,
    # so every getter call re-read and re-parsed the JSON file from disk.
    instance = GeonamesCache()
    assert instance.cities is None
    first = instance.get_cities()
    assert instance.cities is not None
    assert first is instance.get_cities()

    for getter, attribute in (
        (instance.get_countries, 'countries'),
        (instance.get_admin1_codes, 'admin1'),
        (instance.get_admin2_codes, 'admin2'),
        (instance.get_timezones, 'timezones'),
        (instance.get_us_states, 'us_states'),
        (instance.get_us_counties, 'us_counties'),
    ):
        assert getattr(instance, attribute) is None
        assert getter() is getter()
        assert getattr(instance, attribute) is not None


def test_city_name_cache_is_not_shared_between_instances():
    # Regression: cities_by_names was a ClassVar keyed by name only, so an
    # instance with a larger dataset got served another instance's results.
    small = GeonamesCache(min_city_population=15000)
    large = GeonamesCache(min_city_population=500)

    assert small.get_cities_by_names() is not large.get_cities_by_names()

    small_hits = small.get_cities_by_name('Springfield')
    large_hits = large.get_cities_by_name('Springfield')
    assert len(large_hits) > len(small_hits)


def test_admin_records_carry_their_code_parts():
    # Without these the composite key has to be split by the caller, which is what
    # made a country- or parent-scoped search impossible to express.
    assert gc.get_admin1_codes()['CO.11']['countrycode'] == 'CO'
    assert gc.get_admin1_codes()['CO.11']['admin1code'] == '11'
    darien = gc.get_admin2_codes()['CO.11.27150']
    assert (darien['countrycode'], darien['admin1code'], darien['admin2code']) == ('CO', '11', '27150')


def test_admin2_records_have_alternate_names():
    # They had none at all before: admin2Codes.txt carries a code, a name and an id.
    akoko = gc.get_admin2_codes()['NG.48.29003']
    assert 'Akoko South-East' in akoko['alternatenames']['']
    assert sum(1 for d in gc.get_admin2_codes().values() if d['alternatenames']) > 25000


def test_search_admin2_scopes_by_country_and_parent():
    everywhere = gc.search_admin2('Santa Rosa')
    in_colombia = gc.search_admin2('Santa Rosa', countrycode='CO')
    assert len(everywhere) > len(in_colombia) > 0
    assert all(d['countrycode'] == 'CO' for d in in_colombia)
    assert gc.search_admin2('Santa Rosa', countrycode='CO', admin1code='CO.11') == []


def test_search_admin2_accepts_either_admin1_code_form():
    bare = gc.search_admin2('Akoko South East', countrycode='NG', admin1code='48')
    composite = gc.search_admin2('Akoko South East', countrycode='NG', admin1code='NG.48')
    assert bare == composite == [gc.get_admin2_codes()['NG.48.29003']]


def test_search_admin2_finds_a_division_by_its_alternate_name():
    assert gc.search_admin2('Akoko South-East', countrycode='NG')[0]['admin2code'] == '29003'


def test_search_admin1_matches_names_and_is_exact_by_default():
    assert [d['admin1code'] for d in gc.search_admin1('Chocó', countrycode='CO')] == ['11']
    # Exact by default: a substring search on a common word settles nothing.
    assert gc.search_admin1('Choc', countrycode='CO') == []
    assert gc.search_admin1('Choc', countrycode='CO', contains_search=True)


def test_search_admin1_historic_names_are_opt_in():
    # Vargas was renamed La Guaira in 2019; a 2015 report still says Vargas.
    assert gc.search_admin1('Vargas', countrycode='VE') == []
    assert [d['admin1code'] for d in gc.search_admin1('Vargas', countrycode='VE', historic=True)] == ['26']


def test_search_cities_scopes_by_country_and_parent():
    everywhere = gc.search_cities('Santa Rosa', 'name', contains_search=False)
    in_ecuador = gc.search_cities('Santa Rosa', 'name', countrycode='EC', contains_search=False)
    assert len(everywhere) > len(in_ecuador) > 0
    assert all(c['countrycode'] == 'EC' for c in in_ecuador)

    # admin1code takes the bare code or the composite one, and narrows within the country.
    for code in ('08', 'EC.08'):
        assert gc.search_cities('Santa Rosa', 'name', countrycode='EC', admin1code=code, contains_search=False) == in_ecuador
    assert gc.search_cities('Santa Rosa', 'name', countrycode='EC', admin1code='EC.19', contains_search=False) == []


def test_admin_records_carry_coordinates():
    # Every ADM row in allCountries has one; the build used to drop columns 4 and 5, so a
    # caller had to substitute the largest city inside the unit, which 29% of ADM2 lack.
    choco = gc.get_admin1_codes()['CO.11']
    assert choco['latitude'] == 6.0
    assert choco['longitude'] == -77.0
    darien = gc.get_admin2_codes()['CO.11.27150']
    assert darien['latitude'] == 7.03639
    assert darien['longitude'] == -76.95222
    # `and d['longitude']` would be wrong here: 0.0 is the equator, not a missing value.
    assert all(isinstance(d['latitude'], float) for d in gc.get_admin1_codes().values())
    placed = sum(1 for d in gc.get_admin2_codes().values() if isinstance(d['latitude'], float))
    assert placed == len(gc.get_admin2_codes())


def test_water_bodies_hold_the_seas_and_straits_prose_names():
    water = gc.get_water_bodies()
    for geonameid, name, featurecode in (
        ('287878', 'Strait of Hormuz', 'STRT'),
        ('4563233', 'Caribbean Sea', 'SEA'),
        ('3630695', 'Gulf of Paria', 'GULF'),
        ('2363254', 'Pacific Ocean', 'OCN'),
        ('327932', 'Lake Tana', 'LK'),
    ):
        assert water[geonameid]['name'] == name
        assert water[geonameid]['featurecode'] == featurecode


def test_water_bodies_leave_out_local_inlets():
    # Khawr al Qawī: one of the many small Omani straits named in no other language.
    water = gc.get_water_bodies()
    assert len(water) < 5000
    assert not any(w['name'] == 'Khawr al Qawī' for w in water.values())


def test_water_body_international_water_has_no_country():
    assert gc.get_water_bodies()['4563233']['countrycode'] == ''


def test_water_body_names_keep_every_language():
    hormuz = gc.get_water_bodies()['287878']
    names = gc.get_water_body_names(hormuz)
    assert names[0] == 'Strait of Hormuz'
    assert {'Estrecho de Ormuz', "Détroit d'Ormuz"} <= set(names)
    caribbean = gc.get_water_bodies()['4563233']
    assert 'Mar Caribe' in gc.get_water_body_names(caribbean, languages=('es',))
