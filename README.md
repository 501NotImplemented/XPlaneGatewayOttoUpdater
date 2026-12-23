# XPlaneGatewayOttoUpdater (`ottoupdater`) + Claude skill

Updates an outdated [X-Plane Scenery Gateway](https://gateway.x-plane.com) airport from
satellite imagery, using Laminar Research library assets only, with a mandatory changelog,
mandatory WED validation, a local check of the rules moderators most often enforce,
user review/approval, and an upload done through WED's own uploader.

The repository has two parts:

| Part | Path | What it is |
| --- | --- | --- |
| `ottoupdater` | `ottoupdater/` | Python command-line tool (Python 3.11+, see `requirements.txt`) |
| Claude skill | `skill/xplane-gateway-update/SKILL.md` | The step-by-step workflow Claude follows when it uses `ottoupdater` |

## Setup

```powershell
git clone https://github.com/501NotImplemented/XPlaneGatewayOttoUpdater.git
cd XPlaneGatewayOttoUpdater
python -m pip install -r requirements.txt
python -m ottoupdater config          # shows what was detected
python -m ottoupdater config --init   # writes ottoupdater.toml (git-ignored) for paths that were not found
```

Paths are resolved in this order: `OTTOUPDATER_*` environment variables, then `ottoupdater.toml` in the
repository root (or `$OTTOUPDATER_CONFIG`, or `<user config dir>/ottoupdater/config.toml`), then
auto-detection (X-Plane from the installer's `x-plane_install_12.txt`; WED and DSFTool from
`PATH` or X-Plane's `Utilities` folder). No machine-specific path is stored in the repository.

| Key in `ottoupdater.toml` | Environment variable | Default |
| --- | --- | --- |
| `xplane_root` | `OTTOUPDATER_XPLANE_ROOT` | auto-detected |
| `wed_exe` | `OTTOUPDATER_WED_EXE` | `PATH` / `<X-Plane>/Utilities/**/WED.exe` |
| `dsftool_exe` | `OTTOUPDATER_DSFTOOL_EXE` | `PATH` / `<X-Plane>/Utilities/**/DSFTool.exe` |
| `airports_dir` | `OTTOUPDATER_AIRPORTS_DIR` | `<repo>/airports` (git-ignored) |
| `cache_dir` | `OTTOUPDATER_CACHE_DIR` | `<repo>/.cache` (git-ignored) |

### Tested with

The whole pipeline (fetch, checks, WED import and validation, upload) was used with this
toolset in December 2026.

| Tool | Version |
| --- | --- |
| X-Plane | 12.4.4-r2 (Windows 64-bit) with its X-Plane 12 Global Scenery |
| WorldEditor (WED) | 2.7.2-r1 (export target "Airport Scenery Gateway") |
| DSFTool | 2.4.0-b1, X-Plane Scenery Tools release 24-5 (`--dsf2text`, also streaming to stdout) |
| Python | 3.14.7, with Pillow 12.1.1 and requests 2.32.5 |
| OS | Windows 11 |

Other versions probably work, but WED's import/validation behaviour and the DSF text
format are the parts most likely to change between releases.

### Installing the skill for Claude Code

Set `OTTOUPDATER_HOME` to the clone, then link the skill folder into your skills directory, so the
skill and the tool stay in step:

```powershell
[Environment]::SetEnvironmentVariable('OTTOUPDATER_HOME', (Get-Location).Path, 'User')
New-Item -ItemType Junction -Path "$HOME\.claude\skills\xplane-gateway-update" -Target "$PWD\skill\xplane-gateway-update"
```

(macOS/Linux: `export OTTOUPDATER_HOME=...` in your shell profile and
`ln -s "$PWD/skill/xplane-gateway-update" ~/.claude/skills/`.)

## Commands

Commands take the airport ID used on the Gateway. Usually it is the ICAO code (`UKLL`), but
many airports have none: then it is the local code (`E46`) or X-Plane's own ID (`XK008Q`,
`AE-0003`), and the ICAO-only checks (e.g. the 1302 `icao_code` warning) are skipped.
An airport that is listed but has no scenery yet ("Awaiting Scenery") is started with `ottoupdater new`.

```powershell
python -m ottoupdater --help
```

| Step | Command |
| --- | --- |
| Download recommended version | `ottoupdater fetch UKLL` |
| Seed a new airport (not on the Gateway yet) | `ottoupdater new CYAC` or `ottoupdater new XXXX --lat 50.41 --lon 30.44 --name "..."` |
| Seed a local draft that has no Gateway code | `ottoupdater new --temp --lat 50.41 --lon 30.44 --name "..."` (takes the next free `XUKL0NN`) |
| Summary | `ottoupdater info UKLL -v` |
| Satellite sheets + overlay | `ottoupdater imagery UKLL --set apron --zoom 18 --bbox s,w,n,e --overlay original work` (at ≤ 0.8 m/px every object is drawn with its real model outline, yellow) |
| Redraw the layout on sheets already downloaded | `ottoupdater overlay UKLL --set apron [--source work\|original]` |
| Pixels → coordinates | `ottoupdater px2ll UKLL --set apron --sheet r0c0 --points "x,y x,y" --fmt apt --closed` |
| Place / move DSF objects | `ottoupdater place UKLL --set apron --sheet r0c0 --asset lib/... --points "x,y,hdg" [--center]` (`--center`: the points are the middle of the aircraft/vehicle on the imagery; without it they are the model's reference point, which for static aircraft is the nose gear) |
| Laminar library search | `ottoupdater lib "hangar gabled"` |
| Gateway pre-check (incl. moderator rules) | `ottoupdater check UKLL` |
| Re-check uploads that still wait for a moderator | `ottoupdater check --uploaded` |
| Moderator rules list / ready-made checks / lint | `ottoupdater rules`, `ottoupdater rules --checks`, `ottoupdater rules --lint` |
| Collect moderator comments, find uncovered ones | `ottoupdater rules --collect`, `ottoupdater rules --mine` |
| Changelog | `ottoupdater changelog UKLL` |
| Import into WED via local gateway | `ottoupdater wed-import UKLL` |
| After Mow Grass, Save and Validate in WED: carry the changes into `work/` and record the validation | `ottoupdater wed-sync UKLL` |
| Open the package in WED again | `ottoupdater wed-open UKLL` |
| Record WED validation without a sync | `ottoupdater wed-validate UKLL` |
| Review page | `ottoupdater review UKLL` |
| User approval | `ottoupdater approve UKLL` |
| Uploads left before the Gateway's 403, and what is ready to upload | `ottoupdater limit` |
| Prepare WED upload | `ottoupdater upload-prep UKLL` |
| Record the new scenery ID after the upload | `ottoupdater uploaded UKLL <sceneryId>` |
| Pipeline state | `ottoupdater status UKLL` |
| Standalone scenery pack (apt.dat + DSF compiled for its tile) | `ottoupdater export-pack UKLL "<Custom Scenery>/UKLL pack" [--from work\|original\|uploaded\|<sceneryId>] [--force] [--wed]` (files already there are backed up, never deleted) |
| Gateway airports around an area, with boundaries | `ottoupdater boundaries --bbox s,w,n,e [--point lat,lon] [--json out.json]` (recommended versions; for other tools that must keep out of Gateway airports) |

## Design notes

- **Upload** is never done by this tool. Laminar's API page says to upload with WED
  (direct `PUT /apiv1/scenery` use may lead to bans). `upload-prep` only checks the
  gates, copies the artist comments and opens WED.
- **WED import**: WED has no headless mode, but accepts `--gateway_api_url`. `wed-import`
  serves the edited `work/ICAO.dat` + `ICAO.txt` on a local read-only Gateway clone
  (uploads to it are refused) with a fresh synthetic scenery ID, so WED's normal
  *Import from Gateway* puts everything into the airport hierarchy. After saving,
  the airport's `scenery_id` in `earth.wed.xml` is replaced by the real parent ID.
- **Asset whitelist** is built from X-Plane's own `default scenery/*/library.txt`
  (PUBLIC, not PRIVATE/DEPRECATED), cached daily.
- **Moderator rules** are distilled from the reasons Gateway moderators give when they
  decline submissions; `ottoupdater check` runs them locally. Each rule is a short text (or JSON) file
  in [`rules/`](rules/README.md) that anyone can add without code; it names one of the
  ready-made checks in `ottoupdater/rules/checks.py` or, without a check, becomes a manual review item.

- **New airports**: `ottoupdater new` seeds runways from X-Plane CIFP (the data WED validates
  against), name/city/width/surface/frequencies from OurAirports (public domain), Gateway-style
  country/region metadata voted from nearby Gateway airports, and a placeholder boundary that
  `check` rejects until it is traced. It warns when a Gateway airport with another ID lies
  within 3 km (likely a duplicate). The WED import then has no parent (`scenery_id` -1).
  The ID is reserved before any download, so parallel sessions never share a folder, and the
  command refuses a place within 1 km of another local airport unless `--allow-near` is given.
- **Approval** is bound to a hash of `work/` and `earth.wed.xml`; any later edit voids it.
- Imagery: ESRI World Imagery tiles (as offered in WED), cached locally, used only as a
  tracing reference and never packaged.
- `airports/` (downloads, imagery, WED projects) is working data and is never committed.

## Where the rules come from

The rules are not invented: they are taken from what Gateway moderators actually write when
they decline or comment on a submission.

1. **Collect.** Every airport page on [gateway.x-plane.com](https://gateway.x-plane.com)
   publicly shows the moderator's comment for each submission. `ottoupdater rules --collect` reads
   those pages (airports with the most submissions first, one page per second, resumable) and
   keeps only moderator comments, with the airport, submission, date and status.
2. **Clean.** Status boilerplate ("Approved by moderator", "Accepted, not yet evaluated",
   "Artist has submitted a newer version", "Photo on Gateway"...) is stripped; what remains
   names a concrete problem. The moderator uses recurring template sentences ("Road networks
   must have corresponding road exclusions", "One or more ramp starts is not serviced by a
   nearby taxi route"), which makes the problems easy to group.
3. **Turn into rules.** Each recurring problem becomes a file in `rules/`. Its title is the
   moderator's own wording, `Fix:` is what the moderator asks for, and `keywords:` lists the
   phrases used for it. Where the problem can be measured in the apt.dat/DSF (e.g. too many
   airlines on a ramp start, forests on pavement, roads without exclusions), the rule names an
   automatic check; problems that need eyes on imagery or the simulator (boundary tracing,
   autogen incursions) stay manual review items. Severity follows the moderator: `error` for
   what gets declined, `warning` for what is approved with a remark.
4. **Measure coverage.** `ottoupdater rules --mine` matches every collected comment against the
   rules' keywords: how many comments each rule covers, and the frequent phrases no rule
   covers yet. Those uncovered phrases are the candidates for the next rules, so the set
   grows as moderators write new kinds of comments.

The current numbers (sample size, comments per problem) are in
[docs/moderator-rules.md](docs/moderator-rules.md). Collected comments stay in the local cache
and are not committed.
