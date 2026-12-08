# Map design notes

The page has one job: answer "does my street have more than one way out?" for a
Berkeley resident or a judge in under ten seconds, then show what Relate did to
answer it.

## Where the look comes from

Everything is borrowed from the world the data lives in: road signs and fire maps.

| Token | Hex | Where it comes from | Used for |
| --- | --- | --- | --- |
| Survey grey | `#E5E8E6` | the cool margin of a USGS quad sheet | page and map ground |
| Graphite | `#23292D` | pencil on a planning map | text, local streets |
| Kerb grey | `#AAB2B5` | unpainted asphalt | local streets far away, rules |
| Guide-sign green | `#006A4E` | US highway guide signs (MUTCD green) | the evacuation network and the route out |
| Retardant red | `#C22F57` | Phos-Chek fire retardant | stretches of road with one way out |
| Caution amber | `#E5A110` | warning-sign yellow | the one road you close in a what-if |

Colour is never decoration. Red always means "one way out", green always means
"a way to safety", amber always means "the road you closed".

**Type:** Overpass only. It is an open descendant of Highway Gothic, the face on
US road signs, so the street name in the answer reads like the sign at the end
of the block. Weights 400, 600 and 800, with tabular figures for counts. Overpass
Mono appears only inside the Cypher listings, because that is code.

## Layout

```
+---------------------------------------------+--------------------+
|                                             | One Way Out        |
|   map: every road in Berkeley, drawn from   | [ Find a street  ] |
|   the ROAD geometry in the graph            |                    |
|                                             |  ________________  |
|   red  = one way out                        | | Panoramic Way  | |  <- the green street sign
|   green = evacuation network / route out    | |________________| |
|                                             |  One way out.      |
|                                             |  218 homes behind  |
|                                             |  a 14 m stretch    |
|                                             |  [Close that road] |
|                                             |  Route out ...     |
|  scale, zoom                                |  City's table ...  |
|                                             |  How Relate ...    |
+---------------------------------------------+--------------------+
```

Left-aligned text, a single column of about 46 characters in the panel. No cards:
sections are separated by space, not boxes. On a phone the map takes the top 55%
and the panel scrolls under it.

## Principles

- The street sign is the one loud thing. Everything else is quiet.
- Every number on screen came from a Cypher query that ran in this tab, and the
  query is one click away with its run time.
- One orchestrated moment: when Relate finishes loading, the red streets appear.
  Nothing else moves unless you touched it. Reduced motion turns it off.

## Checked against the generic defaults

- Ground is a cool grey, not cream, and there is no terracotta.
- Light page, not a dark page with one neon accent; the accents are three, each
  with a fixed meaning.
- No rounded card grid, no shadows, no gradient washes.
- No all-caps eyebrow labels, no middle-dot meta strings, no arrows on buttons,
  no monospace labels outside code.

## Second pass

- Hill shading and 50 m contours under the roads, rendered once from elevation
  tiles into `web/data/terrain.jpg`. Fire risk in Berkeley is a hills story, and
  a flat sheet hid that. Light comes from the north-west, the cartographic
  convention; the bay is the only flat colour.
- Every counted home is a dot (48,853 in the extract). Grey by default, red when
  its road has one way out, and a larger red dot with a white ring when a
  closure has just cut it off. The headline number becomes something you can
  count on the map.
- Outside city limits is veiled, so Berkeley reads first.
- The opening is the one orchestrated moment: the single-route streets appear
  across the city, then the map flies to Panoramic Way.

## Third pass

- The title moved onto the map as a green guide sign, so the first screen is
  the map and the finding, not a form.
- A four-step walkthrough along the bottom of the map. It is a real sequence
  (the hill, close the road, the city's list, your street), so it is numbered.
- Cartographic callouts: a leader line from the choke road to "218 homes behind
  14 m of Panoramic Way", which becomes "218 homes cut off" in red when closed.
- The selected street is drawn as a cased line in its own meaning colour, not a
  hollow outline.
