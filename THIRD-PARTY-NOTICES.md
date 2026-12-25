# Third-party notices

Hydrant Maps bundles and builds on the work below. None of it is covered by
[LICENSE](LICENSE), which applies only to this project's own code and
compilations. Each component keeps the licence stated here.

## Bundled software

| Component | Where | Licence |
|---|---|---|
| **MapLibre GL JS** | `next/vendor/maplibre-gl.js`, `maplibre-gl.css` | 3-Clause BSD |
| **PMTiles (JS)** | `next/vendor/pmtiles.js` | 3-Clause BSD |
| **protomaps-themes-base** | `next/vendor/protomaps-themes-base.js` | 3-Clause BSD |
| **Noto Sans** (glyph ranges) | `next/fonts/` | SIL Open Font License 1.1 |

MapLibre GL JS carries its own `@license` header. The PMTiles and
protomaps-themes-base bundles were minified with their headers stripped, so
this file carries the notice on their behalf — 3-Clause BSD requires the
copyright notice be retained in redistributions, and a stripped header would
otherwise leave that unmet.

The 3-Clause BSD and SIL OFL 1.1 texts are reproduced by their upstream
projects: MapLibre GL JS at <https://github.com/maplibre/maplibre-gl-js>,
PMTiles and the basemap themes at <https://github.com/protomaps>, and Noto at
<https://github.com/notofonts>.

## Map data

**Basemap** (`next/boston.pmtiles`) — built from OpenStreetMap data via
Protomaps. © OpenStreetMap contributors, licensed under the
**Open Database License (ODbL) 1.0**. <https://www.openstreetmap.org/copyright>

ODbL carries a share-alike obligation on derived databases, and requires that
the attribution stay visible. It is shown in the map's own attribution control
and must not be removed.

## Public records

Facts drawn from public sources. Credited here; not owned by this project.

| Data | Source |
|---|---|
| Boston hydrants, alarm boxes, fire districts, fire station points | City of Boston — `gisportal.boston.gov` PublicSafety/OpenData |
| Boston addresses | City of Boston — Street Address Management (SAM) |
| Hydrants for Cambridge, Somerville, Chelsea, Revere, Brookline, Newton, Milton, Dedham, Everett | Each municipality's own public GIS service |
| Statewide addresses (if adopted) | MassGIS Master Address Database (NextGen 911) |
| Running-card assignments | Boston Fire Department published running cards |
| BFD unit locations | BFD "Unit Locations" sheet, cross-checked against Boston GIS |

Underlying facts and government works are not claimed. What this project claims
is its own code, and the selection, arrangement and compilation of these
sources into the shipped bundles.

## Not affiliated

Independent reference. Not an official product of, and not endorsed by, the
Boston Fire Department or the City of Boston.
