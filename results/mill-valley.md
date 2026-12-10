# Mill Valley, CA: a second city, built with no hand-tuning

`onewayout fetch "Mill Valley"` pulled OpenStreetMap, built the store and ran the NetworkX check. No Mill Valley code, no city table, no per-city settings. Berkeley and Paradise were the cities the method was developed on; this one was not.

```
  road  street                        homes behind it   length
  1165  Vasco Drive                               158     66 m
   945  Buena Vista Avenue                        151    435 m
   799  Summit Avenue                              94      8 m
   650  Edgewood Avenue                            91    284 m
   694  Edgewood Avenue                            91     16 m
  1283  Upland Avenue                              49     60 m
   725  Rose Avenue                                40     70 m
  1232  Overhill Road                              36     97 m
   903  Circle Avenue                              34    545 m
  1584  Shelter Bay Avenue                         33    290 m

NetworkX: 870 only-way-out roads, 14,750 home-closures
Relate:   870 only-way-out roads, 14,750 home-closures
roads only NetworkX found: 0; only Relate found: 0; home counts that differ: 0
AGREE: every road and every home count matches
```

Reproduce: `onewayout --region mill-valley build && onewayout --region mill-valley verify`. The raw extract is committed in data/raw/, so no network is needed.
