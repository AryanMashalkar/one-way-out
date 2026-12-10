# Single-route homes by CAL FIRE hazard zone (Berkeley)

`onewayout hazard`, run on the committed Berkeley store.

| zone | homes | homes with one way out | share |
|---|---:|---:|---:|
| Very High | 2,011 | 233 | 11.6% |
| High | 929 | 125 | 13.5% |
| Moderate | 1,216 | 356 | 29.3% |
| Non-wildland | 29,409 | 2,144 | 7.3% |
| Outside mapped zones | 6 | 0 | 0% |

358 homes sit in a Very High or High zone and have a single route out.

Method and limits:
- Zones are the CAL FIRE Local Responsibility Area Fire Hazard Severity Zones (2025 map), read from a Sonoma County GIS mirror of the state layer and saved in `data/raw/fhsz_berkeley.geojson` (2 MB, bounding box around Berkeley).
- A road takes the zone that contains the midpoint of its two junctions. A road that crosses a zone line goes to one side.
- Homes are the OpenStreetMap-based counts already on each road, inside city limits (33,571 homes, 2,858 on single-route roads).
- It joins two public sources. It does not say a fire would reach these homes.

## All cities

| city | homes in city | homes with one way out | homes in Very High zones | of those, one way out | one way out in Very High or High |
|---|---:|---:|---:|---:|---:|
| berkeley | 33,571 | 2,858 | 2,011 | 233 | 358 |
| tiburon | 3,371 | 2,324 | 65 | 0 | 0 |
| mill-valley | 4,890 | 1,451 | 665 | 330 | 821 |
| los-gatos | 9,047 | 3,592 | 131 | 88 | 964 |
| orinda | 1,223 | 655 | 854 | 471 | 490 |
| piedmont | 4,887 | 485 | 0 | 0 | 0 |
| sausalito | 2,653 | 679 | 788 | 263 | 519 |
| lafayette | 1,292 | 607 | 1 | 1 | 230 |
| boulder | 24,135 | 5,799 | 335 | 9 | 2,007 |

LRA zones only: land the city does not govern (State Responsibility Area) is not in this layer, so a city's hillside edge can fall in "outside mapped zones" or be missing. Same midpoint rule as above. Boulder is not in California: its row uses the FEMA National Risk Index wildfire rating by census tract (`scripts/fetch_nri.py`), a coarser layer, and its last column is Very High plus Relatively High.
