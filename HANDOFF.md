# Handoff notes

- Look: assets/style.css, lib.js and fonts come from the US Commodity Desk; the block "biofuels desk" at the end of style.css is ours.
  Pages are drawn by assets/app.js from published JSON. Change the version tag in index.html when css or js changes.
- The price reader is kept in vendor/tvdatafeed. The outside copy disappeared in December 2026 and stopped every job for three weeks.
- pipelines/keep_good.py runs before each save: empty or cut-short data never replaces good data.
- pipelines/desk_copy.py copies EIA, MPOB, USDA, CFTC and NOAA data that the US Commodity Desk already collects. EIA's file downloads
  refuse GitHub since December 2026, so the com desk reads EIA's official API (pipelines/biofuels_eia.py there).
- models/insight.py writes the overview: what a plant can pay, the credit bank and the evidence list. Every line is a fixed rule on public data.
- D4 and D6 credits: the free feed can run weeks late. data/manual/rin_prices.csv adds settlements by hand; rin_history.csv fills the gap
  from early 2025 to May 2026. The page shows the date of the credit price.
- No free D5 price, no free US canola oil, used cooking oil or bleachable tallow cash price: shown as soybean oil plus a labeled spread.
- data/manual/*.csv (targets, waivers, timeline) need an update when EPA, Treasury or CARB decide something; policy_watch flags page changes.
- Subscriber reports (Oil World and similar) are background reading only: no figures, text or tables from them go in this public repo.
