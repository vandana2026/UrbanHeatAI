# GeoNames location catalog

The backend can search a local SQLite FTS5 index built from the GeoNames India
dump in `data/raw`. It merges those results with Open-Meteo Geocoding results;
the API reports each record's source. If GeoNames files are absent, Open-Meteo
search continues to work by itself.

## Source and limits

- Source: GeoNames `IN.zip`, plus its `admin1CodesASCII.txt` and
  `admin2Codes.txt` crosswalks, downloaded from
  <https://download.geonames.org/export/dump/>.
- License: Creative Commons Attribution 4.0 (CC BY 4.0). Attribute
  GeoNames in redistributed data and products.
- Update frequency: GeoNames publishes daily extracts. The local files are
  snapshots and are not automatically refreshed by the application.
- The source is a global gazetteer, not a municipal ward register or a
  complete directory of colonies. Its maintainers disclaim accuracy and
  completeness. Some settlements have no alternate names or administrative
  context. The source does not establish that a point is a street-level
  weather observation.
- The application indexes records with feature class `P` (populated places)
  and `A` (administrative features), retaining the source feature code. It
  does not add coordinates for unmatched places.

Refresh GeoNames files from the official download page, then run
`python scripts/build_geonames_index.py` from the project root. The index is
written to `data/processed/geonames_IN.sqlite3`; source changes cause the index
to rebuild at the next application startup as well. This index uses SQLite
FTS5 and is generated locally rather than committed as a separate source
dataset. In this snapshot the ZIP is 15,755,152 bytes, its `IN.txt` member is
69,613,553 bytes uncompressed, and the generated index is 172,822,528 bytes.
An index rebuild needs temporary disk space for a second copy of the index
until the replacement succeeds.

## India/Satna coverage snapshot

The bundled India extract contains 660,065 records. A source scan found 558,033
feature-class-`P` records and 7,742 feature-class-`A` records. The Satna
district assignment contains 1,888 `P` records; those are gazetteer rows
assigned to that GeoNames administrative code, not a validated count of
unique villages or a complete municipal footprint. The snapshot contains no
Satna-district `PPLX` section/neighbourhood records and did not contain a
matching `Mahadeva` entry assigned to Satna district. Wards and colonies
therefore remain known coverage gaps.

The catalog's alternate names are those actually present in the extract.
Accent normalization and case-insensitive matching are applied locally;
Hindi/English transliterations are searchable only when an appropriate alias
is present in the source.

For a bare frontend search, the app first searches within the selected
location's district and state. If that scoped query has no verified result,
it retries India-wide and labels the broader matches so the user can check
their district/state before selecting one. Explicitly entered district/state
context is preserved. This improves disambiguation; it does not add missing
localities or make the source exhaustive.

## OpenStreetMap supplemental search

The application can run a separate OpenStreetMap Nominatim query only after
the user explicitly selects **Search OpenStreetMap** in the location search.
It is not called while the user types. Bare queries use the selected district
and state as context. Requests are restricted to India,
identified with the UrbanHeatAI User-Agent, limited to at most one request per
1.1 seconds across local backend workers, and cached in
`data/processed/openstreetmap_nominatim_cache.sqlite3` for 30 days. The cache
stores returned place names, available language variants, coordinates,
administrative context, OSM object type/ID, and source, including empty-query
results so repeated misses do not repeatedly contact Nominatim.

Only OSM place features (cities, towns, villages, hamlets, suburbs,
neighbourhoods, and related settlement types) are shown. Facilities such as a
hospital whose address contains a locality name are not treated as that
locality. Search results can still be incomplete; a query with no place result
does not prove that the place does not exist. Nominatim is a live supplemental
service, not a bulk or complete local gazetteer. The service URL is
configurable with `OPENSTREETMAP_NOMINATIM_BASE_URL`.

OpenStreetMap data is licensed under the Open Database License (ODbL).
OpenStreetMap attribution and its ODbL notice are shown with OSM search
results. Keep the OSM cache separate from the CC BY GeoNames source/index and
review the ODbL obligations before redistributing cached OSM data.

## Local OSM place index for the 15 configured cities

The app can also search a saved, district-scoped OpenStreetMap snapshot through
the ordinary location suggestions. The snapshot is built by
`scripts/update_osm_city_places.py` from Overpass API queries and stored at
`data/raw/osm/india_15cities.json`; the SQLite FTS index is
`data/processed/openstreetmap_15cities.sqlite3`. Searches use that local index
and do not call Overpass while the user types.

When a query includes a district or state, those administrative filters are
applied in SQLite before the result limit. This prevents popular same-name
places elsewhere in the snapshot from crowding out a lower-ranked match in the
requested area. Matching still depends on names and aliases present in the
source; case/diacritic normalization and token matching do not provide
authoritative fuzzy spelling correction.

The configured areas are Delhi, Jaipur, Bhopal, Indore, Jabalpur, Mumbai
(Mumbai City and Mumbai Suburban), Nagpur, Gwalior, Lucknow, Pune, Chennai,
Kolkata, Hyderabad, Ahmedabad, and Satna. The import is limited to OSM objects
tagged as named places inside those mapped administrative boundaries. It
includes city, town, village, hamlet, suburb, neighbourhood, quarter,
locality, ward, and related place types. It is not a complete street,
colony, ward, or village register; an unmapped place will still be missing.

To rebuild the SQLite index from an existing snapshot, run
`python scripts/build_osm_city_places.py` from the project root. To refresh the
snapshot from OSM, run `python scripts/update_osm_city_places.py`; this makes
sequential, rate-limited requests to public Overpass instances and requires an
internet connection. Restart the backend after either operation. The saved
snapshot and derived index are ODbL data and must retain OpenStreetMap
attribution and the license notice.

The full Geofabrik India PBF was not imported: its 1.715 GB download transferred
at only about 20 KB/s in this environment. A targeted Overpass snapshot is used
instead. This improves the searchable place catalog but does not prove complete
locality coverage for any city.

The snapshot downloaded and indexed on 2026-11-16 contains 10,489 named place
objects across the 15 configured cities:

| City | Indexed OSM place objects |
|---|---:|
| Ahmedabad | 240 |
| Bhopal | 356 |
| Chennai | 568 |
| Delhi | 1,086 |
| Gwalior | 667 |
| Hyderabad | 478 |
| Indore | 135 |
| Jabalpur | 599 |
| Jaipur | 1,728 |
| Kolkata | 115 |
| Lucknow | 107 |
| Mumbai | 885 |
| Nagpur | 1,389 |
| Pune | 1,103 |
| Satna | 1,033 |

These are counts of mapped OSM place objects, not a coverage percentage or an
authoritative enumeration of localities. The updated index returned Nagod in
Satna district at `24.5705157, 80.5867584`; current weather and all 24 hourly
forecast points were verified at that coordinate. The Satna snapshot does not
contain a Dhawari or Mahadeva place record. Dhawari still yields same-name
GeoNames results elsewhere in India, which the UI labels as an unverified
India-wide fallback rather than assigning Satna coordinates.
