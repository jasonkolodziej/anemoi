# Data Sources

Scope v2.1 §4.1. Implemented as `src/anemoi/data/sources.py`.

Every source carries an explicit **real-time latency** and a **role**. The inference schedule is derived from the latency column, not from assumed availability — that derivation is what v2 got wrong. See [Inference Cycle](Inference-Cycle).

---

## Roles

The role is load-bearing, not documentation. `operational_sources()` is what the inference scheduler is allowed to read, and `assert_not_operational()` is the guard that keeps reanalysis out of the production path.

| Role | Meaning |
|---|---|
| `OPERATIONAL` | May be read live during a forecast cycle, and used for Stage B fine-tuning. Whether anything reads it is `used_by` ([below](#who-uses-each-source)) |
| `PRETRAIN_ONLY` | Stage A pretraining only. **Never** read during a cycle |
| `LABELS_ONLY` | Supervision targets and verification. **Never** a model input |

```python
from anemoi.data import sources
sources.assert_not_operational("era5")
# OperationalUseError: source 'era5' has role 'pretrain_only' and must not be
# read during a forecast cycle (Scope v2.1 §4.6). Use the operational
# equivalent: gdas_gfs
```

---

## Registry

| Source | Provider | Latency | Role | Format | Retention |
|---|---|---|---|---|---|
| `besttrack_working` | [NHC ATCF (a-/b-deck, TC-Vitals)](https://ftp.nhc.noaa.gov/atcf/) | ~45–90 min | Operational | ATCF text | Permanent |
| `besttrack_final` | [NHC / NOAA (HURDAT2)](https://www.nhc.noaa.gov/data/hurdat/) | Post-season | **Labels only** | CSV / ATCF | Permanent |
| `gdas_gfs` | [NOAA NOMADS](https://nomads.ncep.noaa.gov) (live cycle feed); [AWS Open Data](https://registry.opendata.aws/noaa-gfs-bdp-pds/) (bulk archival mirror, byte-range GRIB2) | ~3.5–4 h | Operational | GRIB2 | 2021-03-22 18Z–present for this reader in the archival mirror (`gfs.*` starts 2021-01-01, but the `atmos/` layout the reader uses starts 2021-03-22 12Z; no documented retention policy either way — see below) |
| `era5` | [Google ARCO-ERA5](https://cloud.google.com/storage/docs/public-datasets/era5) (Zarr, anonymous); [Copernicus CDS](https://cds.climate.copernicus.eu) (origin) | ~5 days (ERA5T) | **Pretrain only** | Zarr | Rolling 10 yr + permanent storm extracts |
| `goes` | [NOAA AWS / GCS (GOES-18/19)](https://registry.opendata.aws/noaa-goes/) | ~5–20 min | Operational | NetCDF / Zarr | Rolling 1 yr raw; permanent crops |
| `ndbc` | [NDBC buoy / C-MAN](https://www.ndbc.noaa.gov) | ~15 min–1 h | Operational | JSON / NetCDF | Rolling 3 yr |
| `dropsonde` | [NOAA / AFRC](ftp://ftp.aoml.noaa.gov/hrd/pub/data/dropsonde) Live/ongoing (anonymous FTP, no registration): operationally-processed, high-res GPS dropwindsonde data from NOAA and USAF 53rd Weather Reconnaissance Squadron hurricane-season flights, organized by year/storm folder (e.g. HURR03/operproc/). | Event-driven, 1–3 h | Operational (opportunistic) | BUFR / NetCDF | Permanent |
| `microwave` | [RSS / CIMSS](https://data.remss.com/ssmi/) | 1–4 h, orbit-dependent | Operational (opportunistic) | HDF5 | Rolling 2 yr + permanent crops |
| `sst_ohc` | NOAA / Copernicus | ~1 day | Operational | NetCDF | Rolling 5 yr |
| `ensemble_perturbations` | GEFS / ECMWF EPS | ~4–6 h | Operational | GRIB2 | Rolling 1 yr |

**Retention note.** Raw imagery retention stays rolling for cost, but storm-relative crops are retained permanently so the CNN training archive grows beyond the rolling window. This reconciles the retention policy with the multi-decade splits — v2's 1-year GOES retention contradicted its own 1980–2025 training plan.

**`gdas_gfs`'s retention is a real, verified correction, not a rounding error.** An earlier version of this table (and `data/sources.py`) claimed GDAS was archived from 2015. Checked directly against `noaa-gfs-bdp-pds` (S3 `list-type=2` listing, 2026-09-16): `gfs.*` starts 2021-01-01. `configs/curriculum.yaml`'s old `stage_b.season_range: [2015, 2019]` covered a period with zero real data as a result — every fix in it 404'd. What this project can read starts later, at **2021-03-22 18Z** (`data.gdas_cache.GDAS_ARCHIVE_START`; HEAD requests, 2026-11-13). `data.real_gridded.gfs_url` builds the `gfs.YYYYMMDD/HH/atmos/` path that GFS v16 introduced with the 2021-03-22 12Z cycle; earlier cycles keep their files flat under `gfs.YYYYMMDD/HH/`, so the reader gets a 404 for every one of them, file and `.idx` alike. A fix valid at *t* reads the *t*−6 h cycle's f006, so the first fix with a readable file is 12Z + 6 h. No HURDAT2 fix in any basin falls between 2021-01-01 and that floor (the first 2021 fix is 2021-05-08 12Z), so no Stage B sample is lost. No retention policy is documented for this bucket in either direction (AWS's Open Data Registry page, its YAML, and NOAA's general Big Data Program FAQ all say retention "varies by dataset," with no bucket-specific statement); don't confuse it with the older, Unidata-maintained `noaa-gfs-pds`, which *does* document an explicit rolling 4-week window — that policy is for a different bucket than this project reads from.

**GRIB2 fetches go only to known hosts.** `data.real_gridded.fetch_grib2_messages` refuses any URL that isn't https on port 443 to `noaa-gfs-bdp-pds.s3.amazonaws.com`, `data.ecmwf.int` or `ecmwf-forecasts.s3.eu-central-1.amazonaws.com` (`GRIB2_HOSTS`), so a URL built from bad input can't make the container fetch an internal address. A new GRIB2 source adds its host there.

Given the undocumented retention, the project does not depend on NOAA's live bucket as the system of record for Stage B: `data.gdas_cache.run_fetch_cache` now filters out fixes before `GDAS_ARCHIVE_START` (2021-03-22 18Z) by default, `stage_b.season_range` is corrected to `[2021, 2023]`, and `anemoi gdas-cache --sync-archive` backfills the fetch cache into the same durable R2 bucket `tracking.checkpoint_store` uses — see [Training Architecture](Training-Architecture)'s "Durable archive" section.

---

## Who uses each source

A role is permission, not use: eight of the ten sources are `OPERATIONAL`, and two of them feed a model. Who uses each source today is a separate mapping next to the registry (`MODEL_INPUTS`, `LABEL_SOURCES`, `VERIFICATION_SOURCES` and `VERIFICATION_NOT_READ_YET` in `data/sources.py`). `sources.used_by(key)` reads it and `GET /v1/sources` serves it as `used_by` ([API](API)). The console's Sources page and system graph read that field and keep no copy of the mapping.

| Source | `used_by` | In the code |
|---|---|---|
| `besttrack_working` | `lstm`, `pinn` | The LSTM's track history, and the track PINN's candidate LSTM reads. In training the working-quality track is emulated from HURDAT2 (`besttrack.augment_track`) |
| `besttrack_final` | `labels`, `verification` | Every model's training targets, and what validation metrics, the promotion gates, the spread backtest and the homogeneous baseline score against |
| `gdas_gfs` | `cnn`, `transformer`, `gnn`, `pinn` | The storm-centred field crop in Stage B and in a live cycle. PINN reads it as an environment vector |
| `era5` | `cnn`, `transformer`, `gnn`, `pinn` | The same crop in Stage A pretraining, and in the ERA5T skew-audit replay after a cycle (`monitoring.skew_audit`). Never read during a cycle |
| `dropsonde`, `ndbc` | `verification` | Designated verification-only. No verification code reads them yet |
| `goes`, `microwave`, `sst_ohc`, `ensemble_perturbations` | *(empty)* | No model, label or verification code reads them yet |

The order is fixed: models in registry order (`tracking.registry.GROUP1_MODELS`: `lstm`, `cnn`, `transformer`, `gnn`, `pinn`, which is not the order `GET /v1/models` lists them in), then `labels`, then `verification`. A model is listed whether it reads the source in training, in a cycle or both; the role tells those apart.

- **`verification`** means kept for verifying forecasts and not a model input. On `dropsonde` and `ndbc` it is a designation from `docs/input_sources_plan.md` ("Not model inputs"), ahead of the code that will use them; `anemoi sources` says so under its table.
- **The gridded three read no track value, but the track places them.** CNN, transformer and GNN read the crop's fields plus a basin one-hot taken from the storm id (`training.basin_input`), and their forecast is a displacement from the current fix. In a live cycle the crop is centred on the working fix. In training it is centred on the HURDAT2 final fix: the caches are fetched at HURDAT2 positions and keyed by storm and time only (`gridded_cache.cache_path`).
- **Final fixes reach the models in three ways, none of them a listed input.** The emulated training track is the final one with measured working-track noise added; the training crop is centred on the final fix (above); and a cycle run on an archive storm, whose vitals were never kept, takes the final fixes as its track and is flagged `input:final_best_track`.
- **Diffusion and fusion are not listed.** The vocabulary is the five Group 1 models. Both read those models' latents and forecasts; fusion also reads the working track directly, as its context vector (`real_latents.CONTEXT_FEATURE_NAMES`). The served-product calibration monitor (`monitoring.calibration_audit`) scores cones against the storm's later working fixes. Neither shows in `used_by`.
- **The planner's tiers and the curriculum's `input_sources` are not use.** `goes`, `ndbc`, `sst_ohc` and `ensemble_perturbations` are in the cycle planner's optional tier ([below](#operational-vs-opportunistic)), so a cycle that finds one late is flagged `missing:{source}` and marked degraded, though no model would have read it. `curriculum.yaml`'s Stage B lists `goes` and `sst_ohc` among its `input_sources`, which are checked for role only.
- **Operational guidance is not a source.** NHC's a-decks (the official forecast, the GFS and ECMWF trackers, CLIPER) and NHC's per-forecast official errors are read by the homogeneous baseline (`data.adeck_source`, `training.baseline_backtest`) to verify against, and by nothing in a cycle. They are not in the registry: a technique's row for cycle `t` is written hours after `t`, so none may be a model input. See [Verification Metrics](Verification-Metrics#homogeneous-baseline-guidance-on-the-registrys-own-validation-windows).

**Enforced by** `tests/test_sources.py`. Against the registry: every name in the mapping is a registry key or a Group 1 model, in registry order; a model input is never `LABELS_ONLY`; every model reads a source it can be served from; every required cycle input has a model consumer. Against the code, by reading the package's source:

- every fetch adapter (`data/real_*.py`) has to be classified with the registry source it fetches;
- an adapter of a source `used_by` calls unread (empty, or `dropsonde` and `ndbc`) fails the test once any other module names it, by import, attribute or string literal, another adapter included; a module that only fetches or caches can be excused by name (`FETCH_ONLY_IMPORTERS`). A source listed as read whose adapters nothing outside the adapters names fails too;
- an import by a computed name (`import_module(f"...")`) fails outside the two `anemoi.models` loaders, since the scan can't follow it;
- each model's entry has to match its curriculum runner and live builder: the ERA5 and GDAS cache-dir parameters and the `gridded_cache` import for the field crop, a `track_input` call for the track;
- each curriculum stage lists what its models read and trains on `LABEL_SOURCES`, and the sources a stage or the optional tier lists that no model reads are named in the test.

It reads names, not data flow: a model that stops using an input but keeps its signature, and the `verification` entries, still rest on review.

---

## Implementation status

Being in the registry above means a source is *declared* -- role, latency, format all real -- not that it's *fetched* for real. As of 2026-09-22:

| Source | Real fetch implemented? |
|---|---|
| `besttrack_working` | Yes -- `data.live_atcf` / `data.atcf` |
| `besttrack_final` | Yes -- `data.hurdat2` |
| `gdas_gfs` | Yes -- `data.real_gridded` / `data.gdas_cache` |
| `era5` | Yes -- `data.real_gridded` / `data.era5_cache` |
| `goes` | Yes (2026-09-22) -- `data.real_goes` (GOES-18/19 ABI: CMIPF for IR/WV/VIS, SSTF for SST, RRQPEF for rain rate) |
| `microwave` | Yes (2026-09-22) -- `data.real_microwave` (RSS SSMIS, F16/F17/F18) |
| `ndbc` | Yes (2026-09-22) -- `data.real_ndbc` (NDBC realtime2) |
| `sst_ohc` | Yes -- SST half via `data.real_sst` (NCEI OISST v2.1, 2026-09-22); OHC half via `data.real_ohc` (NOAA OSPO CoastWatch, 2026-11-13), fetch + decode only and not a model input, see below |
| `ensemble_perturbations` | Yes (2026-09-22) -- `data.real_ensemble` (NOAA GEFS only; ECMWF ENS not needed) |
| `dropsonde` | Yes (2026-09-22) -- `data.real_dropsonde` (NOAA/AFRC, real BUFR decode via eccodes) |

Every real source in the registry above now has a real fetch implementation, `sst_ohc`'s OHC half included (`data.real_ohc`, 2026-11-13, see below). **Fetched is not fed:** as of 2026-11-12 only best track (LSTM input, labels for all) and GDAS/ERA5 gridded fields (CNN, transformer, GNN, PINN) reach a model; `Operational` in the role column means a source *may* be read in a live cycle, not that one is. The order for wiring the rest -- OISST first, GOES second, GEFS and microwave only if the evidence calls for them, dropsonde and buoys for verification -- is `docs/input_sources_plan.md`. `data.real_goes` is also the one source wired all the way to its real consumer's exact shape (`SatelliteCrop`, same channel order `models.cnn.build_cnn` expects) rather than fetch-only; every other source here is still fetch + decode only, since nothing else currently consumes those shapes -- that's real, separate future work. This is also why `real_run_gnn.py` still substitutes a lattice-graph view of cached `GriddedFields` for the GNN's intended irregular buoy/mesh input rather than reading `data.real_ndbc`/`data.real_dropsonde` directly -- see that module's own docstring.

### Candidate real endpoints, verified 2026-09-22

Checked directly (real S3 listings, live HTTP/FTP fetches, real endpoint responses -- not just documentation) before any of this becomes code, same convention as `gdas_gfs`'s AWS bucket verification above.

| Source | Provider / product | Format | Real URI | Credentials |
|---|---|---|---|---|
| `goes` | NOAA GOES-18/19 ABI (NODD) -- **implemented**, see below | NetCDF, per-channel/product | `s3://noaa-goes18/` / `s3://noaa-goes19/`, e.g. `ABI-L2-CMIPF/{yyyy}/{doy}/{hh}/OR_ABI-L2-CMIPF-M6C{ch}_G19_s..._e..._c....nc` | None -- anonymous (`aws s3 --no-sign-request`) |
| `ndbc` | NOAA NDBC buoy / C-MAN -- **implemented**, `data.real_ndbc` | Whitespace-separated text, **not JSON/NetCDF** (corrected 2026-09-22) | [`https://www.ndbc.noaa.gov/data/realtime2/{station}.txt`](https://www.ndbc.noaa.gov/data/realtime2/) (rolling 45 days, not the registry's earlier unverified "rolling 3yr") | None |
| `dropsonde` | NOAA / AFRC (HRD) -- **implemented**, `data.real_dropsonde` | Real WMO BUFR (tarred per mission), decoded via `eccodes` | [`ftp://ftp.aoml.noaa.gov/hrd/pub/data/dropsonde/HURR{yy}/operproc/{date}{letter}{mission}_BUFR.tar.gz`](ftp://ftp.aoml.noaa.gov/hrd/pub/data/dropsonde) | None -- anonymous FTP |
| `microwave` | RSS SSMIS (F16/F17/F18) -- **implemented**, see below | gzip'd raw uint8 bytemap, **not HDF5** (corrected 2026-09-22 against the real fetched format) | `https://data.remss.com`, e.g. `/ssmi/f18/bmaps_v08/y{yyyy}/m{mm}/f18_{yyyymmdd}v8.gz`; `ftp.remss.com` as a deprecated backup | None over HTTPS; the FTP backup needs a free account ([`register.remss.com`](https://register.remss.com/)) |
| `sst_ohc` | SST: NOAA NCEI OISST v2.1 -- **implemented**, `data.real_sst`. OHC: NOAA OSPO CoastWatch -- **implemented as fetch + decode**, `data.real_ohc`; not a model input (see below) | NetCDF (OHC: NetCDF-3, and HDF5 from 2025 day 85) | SST: [`.../sea-surface-temperature-optimum-interpolation/v2.1/access/avhrr/{yyyymm}/oisst-avhrr-v02r01.{yyyymmdd}_preliminary.nc`](https://www.ncei.noaa.gov/data/sea-surface-temperature-optimum-interpolation/v2.1/access/avhrr/) (~1 day lag, confirmed live). OHC: [`coastwatch.noaa.gov/.../ocean_heat/na14/{yyyy}/ohc_na14QG3_{yyyy}_{ddd}.nc`](https://coastwatch.noaa.gov/data/pub0012/coastwatch/ocean_heat/na14/2026/) (`np14` for the Pacific) from 2024 day 15, and the older `na`/`np` chain (`ohc_naQG3_{yyyy}_{ddd}.nc`) from 2020 day 121 -- **current**, up to ~48h latency so a cycle reads the newest file made on or before D&minus;2. The earlier "stops 2026-01-26" claim was AOML's HDB ERDDAP `UOHC_2026`/`TCHP`, a different endpoint | None |
| `ensemble_perturbations` | NOAA GEFS -- **implemented**, `data.real_ensemble`. ECMWF ENS open data -- not needed, GEFS alone covers the real conditioning use case | GRIB2 | GEFS: `s3://noaa-gefs-pds/gefs.{yyyymmdd}/{hh}/atmos/pgrb2ap5/gep{01-30}.t{hh}z.pgrb2a.0p50.f{lead}` (+ `.idx` sidecar, real archive **since 2017-01-01**, verified via direct S3 listing -- not the registry's earlier unverified "rolling 1yr"). ECMWF (unimplemented): `s3://ecmwf-forecasts/` or [`data.ecmwf.int/forecasts/{yyyymmdd}/{hh}z/ifs/0p25/enfo/...-enfo-ef.grib2`](https://data.ecmwf.int/forecasts/) (archive only since April 2024, coarser 0.25°) | None -- both anonymous |

- **RTG_SST is stale as a target** -- NCEP retired RTG_SST_HR in February 2020 (corrected below, this page previously implied it as the real SST replacement). OISST v2.1 is the current, actively-updated real product.

### Real GOES: `data.real_goes`

Implemented 2026-09-22, closing [GitHub #146](https://github.com/jasonkolodziej/anemoi/issues/146) -- the only source in this table that's wired all the way to its real consumer's exact shape (`data.satellite.SatelliteCrop`, same channel order `models.cnn.build_cnn` expects), not fetch-only like everything else here.

Five real products, one per CNN channel, each verified live (real file, real variable, real units) before writing any fetch code:

| Channel | Real product | Real variable | Real units |
|---|---|---|---|
| `ir_brightness_temp_k` | `ABI-L2-CMIPF` channel 14 | `CMI` | K (11.2 um clean LW IR window) |
| `water_vapor_brightness_temp_k` | `ABI-L2-CMIPF` channel 9 | `CMI` | K (6.9 um mid-level WV) |
| `visible_reflectance` | `ABI-L2-CMIPF` channel 2 | `CMI` | 0-1 albedo (0.64 um red visible) |
| `sst_c` | `ABI-L2-SSTF` | `SST` | K, converted to C here |
| `rain_rate_mm_hr` | `ABI-L2-RRQPEF` | `RRQPE` | mm h-1 (already real units) |

**No byte-range `.idx` trick exists for NetCDF the way GRIB2 has one** -- this page previously flagged that as an open question. Resolved: a real full-disk channel-2 file is ~430 MB, too large to download whole, so this reads lazily instead via `fsspec`'s HTTP filesystem + `h5netcdf`'s chunked HDF5 access. Confirmed live: slicing a real 64x64 storm-relative crop out of that 430 MB file transfers only ~8 MB over HTTP -- a real ~50x reduction, not a full download.

**Real geolocation, not a flat lat/lon approximation.** GOES imagery lives in the ABI Fixed Grid -- a geostationary projection, scan angles in radians from the sub-satellite point, not a regular lat/lon grid. Converting a storm's real position into the correct pixel index needs the real projection math NOAA's own `goes_imager_projection` metadata parameterises (perspective height, ellipsoid, sub-satellite longitude). Added `pyproj` as a new dependency -- safer than hand-rolling geostationary-projection trigonometry, where a subtle bug would silently misplace every crop rather than raise anything. Verified against a real active storm's real position (AL062026 "Fay") before trusting it: the projected pixel index landed on 100% real, non-missing reflectance data in the physically sane 0-1 range.

**Real `DQF` (data quality flag) is honoured, not ignored.** Every product carries one; `DQF != 0` becomes NaN rather than being silently included as good data. This mattered in practice, not just in theory: a real SST crop near an active storm came back entirely `DQF=2` (out-of-range) -- 4095 of 4096 pixels -- a real, physically plausible cloud-cover gap near a storm (SST retrieval needs clear sky), not a decode bug. Confirmed by cross-checking the real DQF values directly rather than assuming.

**Satellite selection is manual for the model crop.** `G19` (GOES-East, sub-satellite longitude -75.0) is the real default -- this project's only trained basin is Atlantic. `G18` (GOES-West, -137.2) is available for a caller that wants Pacific coverage.

**Shown, not fed.** The console's signed-in analysis page shows GOES infrared and water vapour around a cycle's fix (`GET .../cycles/{cycle}/satellite`, `real_goes.fetch_goes_image`). That path picks the satellite by basin and date (`satellite_for`: GOES-East was G16 until G19 took over on 2025-04-07, GOES-West G17 until G18 on 2023-01-04), crops 256 px (about 500 km) instead of the model's 64, and reads one band rather than all five products. Its corners come from the scan's own projection, so the map places the image without assuming a lat/lon grid. It is imagery for people; no model reads GOES yet.

**Enforced by** `tests/test_real_goes.py` -- 8 unit tests (filename-timestamp parsing, nearest-scan selection, the real geostationary projection verified against a constructed Dataset carrying the exact real projection attributes -- the sub-satellite point must project to the grid centre -- DQF masking, off-edge-crop error handling) plus 3 real network tests (live archive listing, the full 5-product pipeline, and a dual-source parity check against `data.satellite`'s synthetic ranges -- #146's own acceptance criterion).

### Real microwave: `data.real_microwave`

Implemented 2026-09-22 against real RSS SSMIS data (DMSP F16/F17/F18). Fetched over HTTPS from `https://data.remss.com`, which needs no account: certificate and hostname verified, redirects refused. `data.remss.com` chains to Sectigo's newer R46 root, which macOS's OpenSSL bundle (`/etc/ssl/cert.pem`) lacks, so the fetch prefers `certifi`'s roots when installed; Debian's `ca-certificates` (the container) has it either way. Checked 2026-12-06, F18's newest daily file had the same name, size and timestamp over HTTPS and FTP.

**FTP is a deprecated backup.** When HTTPS answers 404 for a day and `RSS_FTP_USERNAME`/`RSS_FTP_PASSWORD` are set, the fetch tries `ftp.remss.com` (anonymous access there is discontinued). It asks for FTPS first, but RSS refuses it (`502 Explicit TLS authentication not allowed`, checked live 2026-12-06), so the backup only logs in with `RSS_FTP_ALLOW_PLAINTEXT=1`, which sends the password in clear text. A certificate that fails verification, a dropped connection or any other HTTPS error never falls back to FTP.

**Two RSS products exist under `/ssmi` and `/TC-winds` -- only one was implemented, deliberately:**

- **`/TC-winds`** is a storm-specific "fix" product (ATCF-fix-format-derived: basin, cyclone number, timestamp, sensor, lat/lon, then a wind-radii block). Confirmed live against real currently-active storms (a real SMAP fix for `EP172026` matched the live API's own lat/lon almost exactly) -- but RSS doesn't publish a column-by-column table anywhere findable, and guessing at them risked mislabelling real data as something it isn't. **Not implemented** for this reason. Update 2026-09-22: RSS's own docs ([`remss.com/missions/smap/winds/`](https://www.remss.com/missions/smap/winds/)) confirm TC-winds fixes are deliberately written "in a format easy to ingest for TC forecasts, as used in the [ATCF] systems at the US Navy" and give the 34/50/64 kt (17/25/33 m/s) wind-radii thresholds -- still no column table, but NRL's ATCF `abrdeck.html` documents `WINDCODE`/`RAD1`-`RAD4` (NE/SE/SW/NW quadrant radii, a shared ATCF convention) as a real, confirmed field group, and columns 17-21 of the real `EP172026` sample (`NEQ, 71, 0, 91, 58`) match that shape exactly. Meaningfully more confidence than before, but the leading columns between DTG and the wind-radii block (technique-number, fix-format code, position-confidence fields) are still unconfirmed -- a partial parser (well-corroborated columns only, rest left opaque) is now more defensible than before, not yet built.
- **`/ssmi/{f16,f17,f18}/bmaps_v08/`** is the raw gridded product this module reads instead: a real, fully-specified binary format, verified two independent ways before writing any parsing code -- RSS's own reference Python reader (`ftp.remss.com:/ssmi/ssmi_support/python/ssmis_daily_v7.py` + `bytemaps.py`, fetched directly) and their public documentation ([`remss.com/missions/ssmi/`](https://remss.com/missions/ssmi/), "Gridded Binary Files" section) -- both agree exactly.

**The real format**, for anyone who needs to touch this again without re-deriving it:

| | |
|---|---|
| Path | `/ssmi/{sat}/bmaps_v08/y{yyyy}/m{mm}/{sat}_{yyyymmdd}v8.gz` |
| Shape (after gunzip) | `(2, 5, 720, 1440)` uint8 -- (ascending/descending pass, variable, lat, lon) |
| Variables, in order | time (fractional GMT hour), 10m wind speed, water vapor, cloud liquid water, rain rate |
| Grid | 0.25° global; cell (0,0) centred at lat -89.875, lon 0.125 (0-360°E convention) |
| Decode | `real = byte * scale + offset` for `byte <= 250`; scale/offset per variable: time 0.1/0, wind 0.2/0, vapor 0.3/0, cloud 0.01/-0.05, rain 0.1/0 |
| Byte flags (`byte > 250`) | 251 = missing due to rain, 252 = sea ice, 253 = bad observation, 254 = no observation, 255 = land -- this module masks all five to NaN rather than distinguishing them, since nothing here needs that distinction yet |

**Verified correct, not just "ran without crashing":** decoded real 2026-09-21 data end to end (physically sane wind/vapor/cloud/rain ranges), then checked real coverage density by latitude band -- 11-17% in the tropics (`-10°` to `30°`) vs ~29% at `-60°` to `-30°`, matching expected single-polar-orbiter swath geometry (narrower equatorial overlap). A zero-coverage box directly over a real active storm (`EP172026`) turned out to be a genuine same-day gap in that satellite's tropical coverage, not a decode bug.

**Deliberately scoped to fetch + decode only** -- no storm-relative crop contract the way `data.satellite` has for GOES, since no model architecture currently consumes this shape. Building one now would be inventing an interface nobody's asked for yet.

### Real ndbc, sst, ensemble, dropsonde

Implemented 2026-09-22, closing out [GitHub #147](https://github.com/jasonkolodziej/anemoi/issues/147). Same "fetch + decode only, nothing consumes this shape yet" scoping as microwave above, for all four.

- **`data.real_ndbc`** -- NDBC's real `realtime2` product, header-driven parsing (reads the actual header row for column names rather than hardcoding positions, since some station types -- confirmed live comparing a moored buoy against a C-MAN coastal station -- omit columns like wave sensors).
- **`data.real_sst`** -- NCEI OISST v2.1, a plain small (~1.5 MB/day) NetCDF fetch. Needed a real NetCDF reader the `gridded` extra never had (`xarray` alone can't open a `.nc` file without one) -- added `h5netcdf`/`h5py`, both pure-Python-wheel installs, no compiled system library the way `eccodes` needs `libeccodes`.
- **`data.real_ensemble`** -- NOAA GEFS members (`gep01`-`gep30` perturbed, `gec00` control) on AWS Open Data. Reuses `real_gridded`'s `GDAS_LEVEL_MESSAGES`/`_parse_grib2_index` directly rather than duplicating: confirmed live that GEFS's `.idx` sidecar carries the exact same messages in the identical format GDAS already reads.
- **`data.real_dropsonde`** -- NOAA/AFRC's real BUFR archive, decoded via `eccodes`' standard WMO BUFR reader (no proprietary format to reverse-engineer, unlike RSS's TC-winds below). Confirmed live: pressure is monotonically decreasing through each profile (surface-first), release timestamps exactly match their filenames. One real implementation bug hit along the way: `eccodes.codes_new_from_message` (used for GEFS/GDAS's GRIB2 bytes) turned out to be GRIB-specific under the hood and can't read BUFR directly from bytes (`"No final 7777 in message!"`) -- BUFR needs `codes_bufr_new_from_file`, which needs a real file descriptor, fixed with the same tempfile pattern GDAS's decode already uses.

**OHC: `data.real_ohc`, fetch + decode only, not a model input (2026-11-13).** NOAA OSPO's CoastWatch OHC files are current: `na14/2026/` had day 316 (Nov 12) posted Nov 13. An earlier pass had called OHC stale ("stops 2026-01-26"); that was AOML's HDB ERDDAP (`erddap.aoml.noaa.gov/hdb` `UOHC_2026`/`TCHP`), a different endpoint, not the state of the product. The archive covers every Stage B season: the older `na`/`np` chain runs from 2020 day 121 to 2024 day 18 (2021: 365 files, 2022: 365, 2023: 363) and `na14`/`np14` from 2024 day 15; on a clean day the two agree to RMS 0.0016 kJ/cm&sup2;, so the adapter reads the old chain up to 2024 day 14 and the new one from day 15, as one input. What `data.real_ohc` handles:

- **Two formats.** The old chain and `na14`/`np14` up to 2025 day 84 are NetCDF-3, read through scipy (now in the `gridded` extra); v1r1, from 2025 day 85, is HDF5. The format is read from the file's first bytes.
- **Placement, not interpolation.** NA (0--60N, 100W--0) and NP (0--60N, 100E--80W) sit on exact nodes of `GriddedFields`' 721&times;1440 grid, so `ohc_global(t)` flips latitude and wraps longitude into a float32 (721, 1440) field in kJ/cm&sup2;, NaN where there's no data. NP is written first and NA over it where NA is valid: in the 80.0W column NP holds 0.0 where NA has real values. At 8.0N NA is fill there too, so an NP cell in that column with no NP cell west of it isn't written (NP's real Pacific values at 80.0W, 1.0--7.25N, are). Fill (&minus;999) becomes NaN; 0.0 is a real value (water below 26 &deg;C).
- **The date rule.** Files post at most ~48h after 00Z of their name day (47.93h the latest seen; the median is 11.5h on the old chain, 9.4h for v1r0 and 35.5h for v1r1). From 2025 day 85 (v1r1) a file is named for the day before it was made, so the adapter counts creation days: a cycle at *t* (a synoptic UTC time, as everywhere else; a naive or off-synoptic one is refused) reads the newest file made on or before *date(t)* &minus; 2 (`OHC_VALID_LAG` in `data.availability`). That is the file named D&minus;2 up to 2025 day 84 and D&minus;3 after, and it gives every split (2021--2023 old chain, 2024 v1r0, 2025+ v1r1) inputs of the same age. A missing (404) or rejected file is stepped over one creation day at a time, at most 3 times, and the age used is reported with the field. Any other fetch failure raises rather than reading older data, a download cut off before its Content-Length included.
- **Bad files are rejected.** A file whose latitude/longitude aren't the expected arrays, whose units aren't `kJ cm^-2`, that has no fill cell (`na14` 2025 days 197--201 and 2026 day 7 are all zeros, coordinates included) or whose `date_created` is later than its creation day is refused, and the date rule steps past it. The July 2025 run is five days, two more than the step-back window: the 2025-07-22 and 07-23 cycles get no NA field and 07-21 a five-day-old one (no Atlantic fix falls in it). The `date_created` check is strict, and the old chain has no `date_created`, so there it checks nothing.
- **Degraded days are flagged, not dropped.** Altimetry outages raise `sshaE`, the analysis error. `ohc_global` flags a basin's file degraded when its median `sshaE` is more than 1.12 times the median of that basin's files made over the 30 days before it, one every 5 days (`sshae_baseline`, six extra fetches per basin); with no baseline the flag is unknown (`None`), not `False`. A relative test because the normal level moves with the altimeter constellation: about 0.29 in 2021--2024, 0.31--0.32 in 2026, where a fixed 0.32 screen flagged 134 of 373 files. Calibrated on 1,081 real files (2026-11-13): it catches every day of the July--August 2022 outage (days 201--204 and 208--216, both basins, inside the training years) and of the part of the January 2024 one the adapter reads from the old chain (days 10--14, lowest 1.13 on day 10), and flags 27 of the 373 2026 files. Most of the other files it flags are multi-day excursions in both basins at once (2026 days 49--54, 120--123 and 262--268, peaking at 0.41; 2024 days 312--318), shaped like the documented outages. Nothing reads the flag yet.
- **Checked against SHIPS.** SHIPS' developmental SOHC is the same product, sampled bilinearly at the best-track centre from the file named for the day before the case. `ohc_at` on that file reproduces it within 0.5 kJ/cm&sup2; at all 555 open-ocean Atlantic cases of 2021--2022 (max difference 0.498; `tests/test_real_ohc.py`, `network`-marked). Cases within 0.25&deg; of 80.0W are left out on either side: SHIPS takes that column from NP, which holds 0.0 there over the Caribbean.

Nothing in training or serving reads it: `GriddedFields.ohc` is still `OHC_PLACEHOLDER_KJ_CM2` and `sst_ohc`'s `used_by` is empty. Wiring it is the rest of Phase 2b of [`docs/skill_gap_plan.md`](https://github.com/jasonkolodziej/anemoi/blob/main/docs/skill_gap_plan.md).

---

## Real GriddedFields: `data.real_gridded`

`gdas_gfs` and `era5` above list two providers each because live-cycle access and bulk archival access are different problems with different best answers, and `data.real_gridded` only solves the second one:

- **`open_era5(valid_time)`** reads Google's ARCO-ERA5 Zarr store directly — anonymous, no CDS account, no rate limit, no GRIB parsing. This is unambiguously the most performant path for ERA5 now that it exists; the CDS/GRIB row is the origin of the data, not a recommendation to fetch through it.
- **`fetch_gdas_grib2_fields(valid_time)`** byte-range fetches only the ~7 pressure-level GRIB2 messages this system needs from NOAA's AWS Open Data mirror, using the `.idx` sidecar to avoid downloading the full ~450 MB file. **Verified before building:** checked whether a public pre-converted Zarr exists for GDAS/GFS pressure levels first — it doesn't (dynamical.org's GFS Icechunk/Zarr stores are surface/near-surface only, no 200/500/700/850 mb fields) — so GRIB2 against the archival mirror is the most performant option actually available for this source, not a default reached for out of habit.

Both map into a storm-relative `GriddedFields` via `era5_to_gridded_fields()` / `gdas_to_gridded_fields()`. Neither source carries OHC (NOAA OSPO's CoastWatch OHC is fetched by `data.real_ohc` above, but nothing fills `GriddedFields.ohc` from it yet); GDAS's atmospheric GRIB2 file additionally has no SST (a separate NOAA product -- NCEI OISST v2.1 above, **not** RTG_SST, which NCEP retired in February 2020 and an earlier version of this line named) — both are named placeholder constants (`OHC_PLACEHOLDER_KJ_CM2`, `GDAS_SST_PLACEHOLDER_C`), not silent approximations. See [Roadmap](Roadmap) §1's Gridded fields row for what "not yet wired as the default source" means in practice.

Optional extra: `uv sync --extra gridded` (xarray, zarr, gcsfs, eccodes, requests). ERA5 needs no system package. GDAS's `eccodes` PyPI package is pure-Python *bindings* only — it does **not** bundle the compiled `libeccodes` library (an earlier version of this line claimed it did; verified wrong on both macOS and the Ubuntu 22.04 training VM, see [Training Architecture](Training-Architecture) / `docs/train_infrastructure.md`) — install it separately: `sudo apt-get install libeccodes0` on Debian/Ubuntu, `brew install eccodes` on macOS. The network-touching functions are covered by `tests/test_real_gridded.py`'s `network`-marked tests, skipped by default — set `ANEMOI_RUN_NETWORK_TESTS=1` to run them against the real endpoints.

> GOES-16/17 in v2 are superseded. GOES-18/19 are the operational pair as of 2026; the older satellites remain in the training archive.

---

## The best-track split

Two products share the name "best track" and conflating them is the leakage bug the working/final distinction exists to prevent.

| | Working (a-/b-deck, TC-Vitals) | Final (HURDAT2) |
|---|---|---|
| Available | ~45–90 min after synoptic time | After the season |
| Built from | Whatever data was on hand | Aircraft, scatterometer, satellite reanalysis |
| Quality | Noisy, quantised (0.1°, 5 kt) | Smoothed, systematically cleaner |
| Permitted use | **Model input** and Stage B fine-tune input | **Labels and verification only** |

A model trained on final-quality history and served working-quality history has been trained on a signal that does not exist at inference time.

Enforcement lives in `data/besttrack.py`:

```python
from anemoi.data.besttrack import assert_input_safe
assert_input_safe(fixes)   # raises if any fix has quality FINAL
```

`TrackQuality` has four values: `WORKING`, `FINAL`, `EMULATED` (working-quality synthesised from final for historical Stage B), and `ESTIMATED` (extrapolated because the real fix was late).

---

## Operational vs opportunistic

Availability distinguishes three tiers, because collapsing them destroys the meaning of the degradation flag.

| Tier | Sources | Absence means |
|---|---|---|
| **Required** | `besttrack_working`, `gdas_gfs` | Cycle cannot run |
| **Optional** | `goes`, `ndbc`, `sst_ohc`, `ensemble_perturbations` | Cycle degrades, flagged |
| **Opportunistic** | `dropsonde`, `microwave` | Normal. **No flag** |

Aircraft reconnaissance only flies for threatening storms, and a microwave overpass either happened in the window or did not. Flagging their routine absence would mark every cycle degraded and the flag would stop carrying information. `InputStatus.opportunistic` separates "normally missing" from "unexpectedly missing".

The tiers decide what a cycle waits for and which absences it flags, not what a model reads: no model reads any optional-tier source today ([Who uses each source](#who-uses-each-source)), so a late one can mark a cycle degraded for a source nothing would have used. Whether it should is an open question for `data.availability`.

---

Related: [Data Pipeline](Data-Pipeline) · [Train/Serve Consistency](Train-Serve-Consistency) · [Inference Cycle](Inference-Cycle)
