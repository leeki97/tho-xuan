# THO-XUAN Physics V2 — 25 Dec 2026

## Runtime and scientific scope

`tho-xuan-physics-v2` reads **only** original NWP snapshots from the existing
SANBAY_DATA raw mirror (`tho_xuan_nwp_latest`) or authorized historical/raw
source, as before. No past or current `sanbay_runs` product, no SANBAY MOS,
no operational METAR. The original SANBAY repository/database are not changed.
A new history file avoids mixing V1 and V2 and excludes post-target captures.
Raw visibility and V2 visibility are shown together.

All 22 sites have individual qualitative priors for radiative trapping,
humid stratus, inflow sector, LCL scaling, wind mixing and season. These are
hypotheses based on regional terrain categories, not measured site DEM, a
trained 22-station MOS, or known microphysics. Same governing physical law
with each site parameterized separately. No actual PBL vertical soundings
or cloud water/droplet observations are available from this raw dataset.

The optical basis is meteorological optical range, MOR = -ln(0.05)/beta.
V2 adds a bounded, semi-empirical *residual* extinction to existing model
extinction. Overlapping fog mechanisms use a maximum rather than additive
double counting; shared humid-stratus term is an empirical proxy, not a
liquid-water retrieval. Local solar geometry, raw winds and moisture,
soil/rain support when available, and consecutive-hour trends govern
radiation, humid inflow, drizzle and low-cloud corrections. No universal
daytime 10–12 km floor. A visibility gain is only possible for raw >=5 km
in a drying air mass with two distinct named models at both adjacent hours
and weak/absent precipitation. Raw values <1/3/5 km stay below the thresholds,
including rounding. Fog with strong corroboration can produce <1 km.
The legacy precipitation/wind/phenomenon processing is kept; the legacy
visibility result is discarded (no serial double calibration).

Cloud base: 122 m/K approximate parcel LCL, with small profile and moisture
corrections if low cloud is indicated. A conditional ceiling scenario
(lower base plus higher deck) is explicitly separate from cloud base.
Gridded cloud fraction is not observed BKN/OVC. Numbers are AGL; the
lower and upper scenario heights are not confidence bounds; the point
estimate is experimental and not shown as a definitive ceiling. Obscuring
fog does not imply an invented vertical visibility. Missing cloud evidence
results in unknown ceiling. Mid/high cloud conditional estimates are less
relevant for the low-ceiling objective. The UI highlights potential below
500/1000 ft, not a calibrated event probability.

References:
- ECMWF Forecast User Guide, visibility:
  https://confluence.ecmwf.int/spaces/FUG/pages/673551698/Section%2B9.4%2BVisibility
- NWS radiation/advection fog:
  https://www.weather.gov/safety/fog-radiation
  https://www.weather.gov/safety/fog-advection
- Canadian Fog Manual, extinction depends on LWC and droplet number:
  https://publications.gc.ca/collections/collection_2011/ec/En56-231-2010-eng.pdf
- FAA AIM 7-1-14, actual aviation ceiling definition:
  https://www.faa.gov/air_traffic/publications/atpubs/aim_html/chap7_section_1.html

## Replay with user's METAR, VVTX

18 archived DATA snapshots captured 15–21 Dec 2026; match exact hour and
only forecasts issued before the target (0 < lead <=48 h from capture).
753 pairs, 145 distinct verification hours, 91 low-visibility pairs <3000 m
(15 distinct observed hours), 0 below 1000 m. METAR 9999/visibility >=10000
truncated at 10000 for scoring, both forecasts likewise. User-file CSV
and private raw bodies are not committed. This is development/replay, not
blind out-of-sample validation; previously examined dates reused, repeated
forecast sources. No claims about other seasons or stations.

| Metric | Raw Best Match | V1 | V2 |
|---|---:|---:|---:|
| Visibility MAE (m) | 1769.8 | 1585.7 | 1429.2 |
| Visibility bias (m) | +1489.8 | +1323.4 | +428.3 |
| Hits <3000 m | 0 | 9 | 45 |
| False alarms <3000 m | 0 | 8 | 73 |
| Misses <3000 m | 91 | 82 | 46 |
| Hits / false / misses <1000 m | 0/0/0 | 0/1/0 | 0/0/0 |

Latest-before-target only (145 unique hours): V1 MAE 1485.0 m,
V2 1391.8 m; V1 3/4/12, V2 8/24/7 hits/false/misses at 3000 m.
Chronological slices 15–18 Dec (313 pairs) V1/V2 MAE 2372.3/2148.6;
19–22 Dec (440 pairs) 1026.2/917.4. This is **not** an untouched holdout.
More detected events, but more false alarms; do not misrepresent as
uniform accuracy improvement. <1000 m has synthetic safety tests only.

Conditional base (458 observed base/prediction pairs): V1 MAE 1019.8 ft,
V2 996.5 ft. Ceiling conditional point MAE 900.2 ft on 387 of 454 pairs
with observed ceiling and forecast scenario; no equivalent V1 ceiling.
The 320/387 (82.7%) scenario containment is descriptive, not statistical
coverage. Below 1000 ft, lower scenario warning hits 31/32 with 174 false
alarms among reported-ceiling pairs; below 500 ft hits 9/16, 86 false.
Point estimate alone hits zero <1000 ft, hence use the range and label
the lower-bound risk rather than presenting it as precise actual ceiling.
Need more data for a calibrated ceiling model/false alarms.

25 Dec observation supplied by user (07–08 VN, light drizzle, 10 km):
03:15 snapshot valid 07:00 original 6500 m, V1 7002 m, V2 8009 m.
07:15 snapshot valid 08:00 original 8680 m, V1 10308 m, V2 10344 m.
No hard coding of 10 km. The prior snapshot at 07 is not replaced by a
post-target product.

VVTH user PDF first report 12 Dec 2026; archived DATA VVTH starts
15 Dec 2026. No matching overlapping original forecast for this PDF.
Other 21 airports have technical replay only, no independent paired
statistical accuracy claim. Existing historical MOS files are not
silently activated.

## Technical replay and regression

25 Dec 2026 07:15 VN raw capture, cycle 01:00 VN, all 22 airports:
5264/5280 core-data valid (16 skipped; same as V1), all 22 outlooks
successful, raw threshold crossing upward: 0 under 3000 and 0 under 1000
(V1 14 and 4). No cloud top below base or gust below sustained wind.
17 unit tests include data independence, missing data, exact hour/unit
fallback, distinct station profiles, solar geometry, FG/strong fog,
weak drizzle drying, threshold preservation, unknown ceiling, bounded
scenario, heavy rain and no after-target history. Local Python tests used
minimal import stubs for Streamlit/requests because packages unavailable;
GitHub Actions runs against the real requirements.
Reference-only decision-support, not a replacement for official
METAR/SPECI/TAF and operational aviation weather services.
