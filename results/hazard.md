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
