# How many flagged streets are real? What we can and cannot say

**Recall (measured).** Berkeley's own SB 99 table lists 141 street rows; the open-data graph matches 128 of them and 96% of their parcels. See `berkeley.md`.

**Precision (not measured).** The city table is not a list of every one-way-out street, so streets the graph flags that the table omits (48 in Berkeley, `berkeley_not_in_city_table.csv`) are not errors by that fact alone. Nobody has published ground truth for them.

**Spot check, small and visual.** Every fourth street of those 48 (12 streets) was drawn on Esri World Imagery with `scripts/spotcheck_sheets.py` (flagged road red, other roads white). Eight of the 12 sheets were looked at by one person (the author's assistant, not an independent reviewer):

| street | what the imagery shows | verdict |
|---|---|---|
| Grayson Street | road ends at the railway beside Aquatic Park | consistent with a dead end |
| Gilman Street | shore road behind the racetrack stables, ends at the Bay edge | consistent |
| Josephine Street | short stub off a main road | consistent |
| Wilson Circle | hillside cul-de-sac | consistent |
| Harding Circle | hillside cul-de-sac | consistent |
| Acton Crescent | short lane inside a street grid | not decidable at this scale |
| Quarry Road | wooded hillside, many drives | not decidable |
| Fifth Street | tiny segment, 5 homes | not decidable |

Nothing looked wrong; five looked consistent and three could not be decided. Four sheets were generated but not examined. This is not a precision percentage and should not be quoted as one.

**What would settle it.** A planner or firefighter walking the 48 streets, or the city's own street-level data.
