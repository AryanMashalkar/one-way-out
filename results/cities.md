# Eight cities, one command each (seven in California, Boulder in Colorado)

Each city came from `onewayout fetch "<city>"`: OpenStreetMap in, Relate graph out, no per-city code.
Sorted by the homes stranded behind a single road. `onewayout verify` (NetworkX recomputes every road and home count) agrees in every city listed.

Not validated against any city table, and each extract includes a 2 km margin around the city, so read the last two columns as upper bounds.

| City | Worst chokepoint road | Homes behind it | Single-route road segments | Homes on them |
| --- | --- | ---: | ---: | ---: |
| Tiburon | Lyford Drive | 415 | 894 | 6,330 |
| Mill Valley | Vasco Drive | 158 | 988 | 7,256 |
| Los Gatos | Jackson Street | 143 | 1,794 | 15,064 |
| Boulder, Colorado | 10th Street | 130 | 1,990 | 10,496 |
| Orinda | Claremont Avenue | 78 | 1,562 | 5,368 |
| Piedmont | Glen Alpine Road | 77 | 580 | 7,931 |
| Sausalito | Prospect Avenue | 67 | 393 | 2,503 |
| Lafayette | Village Center | 37 | 2,810 | 2,484 |

Reproduce one row: `onewayout --region <slug> build && onewayout --region <slug> top`.
