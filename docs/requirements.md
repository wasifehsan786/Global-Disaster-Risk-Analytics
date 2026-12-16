# Requirements

## Problem
Humanitarian planners and catastrophe-risk teams need one view of two hazards that are usually reported apart: where earthquakes strike and how strong they are, and how many people floods reach, district by district, every half-month. The source files have errors (swapped dates, people counted again in every period) that make the obvious totals wrong.

## Users and questions

| User | Question | Answered by |
|---|---|---|
| Humanitarian planner | Which countries and districts have people exposed to floods right now, and is it worse than usual? | Floods page, country drill-through |
| Humanitarian planner | When in the year should stock be pre-positioned? | Flood seasonality |
| Catastrophe-risk analyst (insurance) | Where is seismic activity concentrated and how large are the events? | Earthquakes page, hotspots, zones |
| Catastrophe-risk analyst | How much of the activity is aftershocks rather than independent events? | Aftershock share (Gardner–Knopoff) |
| Regional director | Which countries face both hazards and should be prioritised? | Risk index page |

## User stories and acceptance criteria

1. **As a planner I want exposure per half-month, not a running total,** so that I do not double count people.
   - Exposure is shown as the total for a period, the average over periods and the peak period; never as a sum across periods.
2. **As a planner I want correct period dates.**
   - All periods are half-months (1–15, 16–end of month), none overlap; corrected periods are listed in the data-quality notebook.
3. **As a risk analyst I want every earthquake tied to a country or the open ocean.**
   - Epicentres on land go to that country; offshore within 200 km go to the nearest country by true distance; the rest are "Open ocean". Python and PostGIS agree on at least 99% of events.
4. **As a risk analyst I want fair regional comparisons.**
   - Regional counts are compared from M4.5, the global magnitude of completeness; the completeness magnitude is published per region.
5. **As a director I want a single ranked list with the method written down.**
   - The risk index is reproducible in SQL and Python (identical results) and documented in `kpi_definitions.md`.
6. **As any user I want the data to stay current.**
   - Earthquakes refresh automatically every month; every headline number is regenerated in `key_numbers.md`.

## Non-functional
- Free tools only; every step runs from a clean checkout (`python -m disaster.pipeline`).
- Automated checks stop the build if a data rule fails (pytest and SQL checks).
- Dashboard: dark theme, no page needs more than one click to filter, every number traceable to `key_numbers.md`.
