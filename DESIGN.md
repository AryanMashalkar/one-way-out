---
name: One Way Out
description: A page of a street atlas, revised to mark the Berkeley homes with one road to safety.
colors:
  paper: "#FAFBF9"
  white: "#FFFFFF"
  ink: "#161616"
  ink-2: "#45434A"
  city-tint: "#EEE9F6"
  freeway: "#FFC22E"
  arterial: "#FFE58A"
  overprint-red: "#D81E2C"
  overprint-red-deep: "#A8121E"
  highlighter: "#FF2E93"
  grid-blue: "#3D6FB6"
  extra-blue: "#1F5FB8"
  water: "#C4E0F0"
  contour: "#B0845C"
typography:
  title:
    fontFamily: "Sofia Sans Extra Condensed"
    fontSize: "2.6rem"
    fontWeight: 900
    lineHeight: 1
  display:
    fontFamily: "Sofia Sans Extra Condensed"
    fontSize: "clamp(2.6rem, 4.2vw, 3.9rem)"
    fontWeight: 900
    lineHeight: 0.95
  label:
    fontFamily: "Sofia Sans Condensed"
    fontSize: "1rem"
    fontWeight: 800
    lineHeight: 1.25
  body:
    fontFamily: "Sofia Sans Semi Condensed"
    fontSize: "1.1875rem"
    fontWeight: 400
    lineHeight: 1.5
rounded:
  none: "0"
spacing:
  margin: "26px"
  strip: "64px"
components:
  button-close:
    backgroundColor: "{colors.overprint-red}"
    textColor: "{colors.white}"
    rounded: "{rounded.none}"
    height: "48px"
  button-go:
    backgroundColor: "{colors.freeway}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    height: "48px"
  inset:
    backgroundColor: "{colors.white}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    padding: "1.4rem 1.6rem"
  page-number:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.white}"
    typography: "{typography.title}"
---

## Overview

Every screen is a page of a spiral-bound street atlas: a neatline frame, a 1 km grid lettered A to J west to east and numbered north to south in the margin, a page-number box, and boxed insets set over the map. The atlas is revised in two extra inks: red overprint for homes with one road out, and a pink highlighter stroke for the route out. Light, because it is read on a laptop in daylight like a printed atlas page.

## Colors

### Primary
- **Overprint red** `#D81E2C`: single-route roads and homes, the choke road, the one action ("Close this road"), facts in headings.
- **Highlighter pink** `#FF2E93` at 42% with multiply: only the route out, drawn as a wide pen stroke under the street line.

### Secondary
- **Freeway yellow** `#FFC22E` cased in ink, **arterial yellow** `#FFE58A` cased in dark grey: the evacuation network, and the secondary button.
- **Grid blue** `#3D6FB6`: grid lines, margin letters and numbers, grid references in the index, focus rings.
- **Extra blue** `#1F5FB8`: streets the graph finds that the city's list leaves out.

### Neutral
- Paper `#FAFBF9` (cool, never cream), white `#FFFFFF` for insets, ink `#161616` for type, frames and casings, ink-2 `#45434A` for secondary text. Berkeley's land is tinted lavender `#EEE9F6` inside city limits.

### Named Rules
- **Two overprint inks only.** Red means one way out; pink means the way out. Nothing else on the page uses them.

## Typography

One family, Sofia Sans, in three widths. Extra Condensed 900 for the title, headings, page numbers and map callouts. Condensed 500 to 800 for labels, controls, the index and street names on the map. Semi Condensed 400 and 700 for reading text at 19px. Code uses the platform monospace and appears only for Cypher.

## Layout

A fixed 64px header strip (title, place line, street index lookup, black page-number box). Below it the map fills the viewport inside a 26px margin that carries the grid letters, numbers and a scale bar. Text sits in insets at the left, max 31rem wide, scrolling over the fixed map; the map frames its subject in the space to the right. The city's list is set as atlas back matter: a paper panel with a four-column index. Under 760px the lookup drops to its own row, the map takes the top 42% and the insets flow below; the first inset puts the action right under the headline.

## Elevation & Depth

Flat, like print. Insets and controls are separated by 1.5px ink borders, not shadows. The one exception is the lookup answer, which floats over the map with a soft 18px shadow.

## Shapes

Square corners everywhere. Road casings, the barricade symbol for a closed road (white board, red diagonal stripes, ink outline) and the page-turn tab are the recurring marks.

## Components

- **Inset**: white box, 1.5px ink border, heading in Extra Condensed 900 with the computed fact in red.
- **Close button**: red, ink border, barricade icon drawn in SVG; pressed state turns white with ink text and reads "Reopen the road".
- **Page-turn tab**: black tab in the bottom-right of a page, "The whole city, page 2", with a drawn triangle.
- **Street index answer**: street name, grid reference in blue, a verdict line in red or ink, a link to the full map.
- **Map callout**: white box, ink hairline, leader line with a dot, title in Extra Condensed 900.

## Do's and Don'ts

- Do compute every number from the graph; never type a figure into copy.
- Do give every street a grid reference when it is named.
- Don't use cream, serif display, rounded cards, side stripes, eyebrow labels or decorative gradients.
- Don't add a third overprint colour; extra meaning goes into line style (dotted for missed).
