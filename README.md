# toronto-open-poi

Toronto open POI data. **Start with capturing and accumulating DineSafe and BodySafe data.**

"Start with" is the load-bearing word. DineSafe (restaurant inspections) and BodySafe
(personal-service settings — tattoo, piercing, nail, barber) are the first two sources,
not the scope. The project is Toronto's open data as a POI corpus; these two are where
the capture-and-accumulate machinery gets built and proven.

**Capturing and accumulating** is the verb pair that matters. Read here as — and this is a
reading, not something checked: the city publishes a current view and overwrites it, nobody
keeps the history, so this project pulls on a schedule and keeps every dated pull forever.
Then you can later ask when a place opened, when it closed and what it was called at the
time. Whether the portal already retains history is listed below as unconfirmed; if it does,
open question 1 gets a different answer.

**Decided 2026-12-21: history is still the purpose, and the survey map is its first use.**
Each weekly run copies the two City feeds to `data/pull-YYYY-MM-DD/` and nothing touches
them again. That is all the store there is for now: plain dated folders, on this machine
only, not in git and not backed up. It settles the snapshot half of open question 1 and
leaves question 2 open, since any later store can load the folders.

## Open questions

Decisions deliberately not made yet. Decide them on purpose.

1. **What "accumulate" means.** Dated full snapshots, or a diffed change log, or both?
   DineSafe is an inspection log — its rows naturally pile up over time on their own. But
   establishments open, close and rename, and *that* history only exists in the difference
   between snapshots. The POI value is in the second thing. *Dated full snapshots are kept
   since 2026-12-21; whether a change log is built on top of them is still open.*
2. **Own store, or reuse `address-vault`.** `~/Code/address-vault` is already a tiered
   hot/cold snapshot store with a restic backend and a dated-read API, built for city
   address dumps. Is this a second consumer of that library, a fork of the pattern, or
   something smaller?
3. **What the POI output is for.** A dataset that sits there, an OSM conflation feed, a
   beholder-style watcher that reports changes, a MapRoulette challenge? This decides the
   shape of everything downstream and nothing upstream, so it can wait — but not forever.
   *Partly answered 2026-12-21: the history is shown on the survey map wherever it helps
   mapping. The other uses are still open.*
4. **What comes after these two.** Which Toronto open datasets are POI-shaped enough to
   join this? Naming a few now would tell you whether the capture layer should be generic
   or hand-written per source.
5. **Identity across snapshots.** Does DineSafe give a stable establishment id that survives
   a rename or a change of operator? If not, matching a place to itself across years is the
   hard part of the project and should be found out early.

## Leads — unverified, found by name only, evaluate before using

- **open.toronto.ca** — Toronto's CKAN open data portal. DineSafe and BodySafe are both
  believed to be published there, with an API. Not opened; confirm the dataset ids, the
  licence, the update cadence and whether history is retained upstream.
- **`~/Code/address-vault`** — tiered snapshot store (hot disk + cold restic), library-as-API,
  no HTTP server. The closest existing thing to what this project needs. Not opened beyond
  its README summary.
- **`~/Code/ontario-address-changes`** — the change-tracker pattern, a consumer of the vault.
  If this project ends up reporting *changes* rather than serving snapshots, read this first.
- **`~/Code/poi-categories`** — an Overture→OSM category crosswalk. Relevant only if the
  output turns out to be OSM-facing.
- **`~/Code/toronto-import-beholder`**, **`toronto-parks-layer`** — sibling Toronto repos;
  may already hold portal-fetching code worth stealing.

## The explorer

**<https://toronto-maps.github.io/toronto-open-poi/>**

```
python run.py fetch     # both feeds, DineSafe's frozen archive, two Overpass extracts
python run.py build     # reduce, classify against OSM, render site/explorer/
python run.py serve     # http://127.0.0.1:8777/explorer/
python run.py publish   # force-push site/ to the gh-pages branch
python run.py update    # re-download, build and publish: what the weekly task runs
```

The published page is rebuilt every Tuesday at 10:00 by the Windows task
`kk-TorontoOpenPoi` (`schedule-add.ps1` registers it, `run-scheduled.cmd` is what it
runs, `logs/scheduler.log` is where it writes). If the City portal or Overpass does not
answer, or a feed comes back far too small, nothing is published and the old page stays.
The page header gives the licence date and the OSM date apart from the build date. Each
run overwrites the last download, and once the build has passed it copies `ds.csv` and
`bs.geojson` to `data/pull-YYYY-MM-DD/`, about 59 MB a week. The archive and the OSM
extracts are not copied: the first never changes and OSM keeps its own history.

![A candidate's popup: a tag-by-tag comparison of what OSM has against what the licence
says, with the tags an edit would add picked out in green and the one disagreement in
red.](docs/explorer.png)

Click any dot and the popup puts **both sides in OSM tag shape, side by side** — what the
element carries now against what the licence says it should. Green rows are tags an edit
would add; red rows are the two disagreeing; `≈` marks values that differ only by
abbreviation or case (`Oakwood Ave` against `Oakwood Avenue`), or a name that OSM has under
`alt_name` or `official_name`. The table's `+n` / `≠n`
pills are the same counts per row. Translating a licence into tags is a judgement call, so
it lives in one place, `src/tags.py`, and the source spelling is always shown beside the
guess.

Every licensed premise gets one verdict against OpenStreetMap, and the map shows what
acting on it would mean:

| | |
|---|---|
| **would create** | nothing in OSM at this address or by this name — a POI this data would add |
| **would address** | OSM has the business but no `addr:*`; we could supply street, unit and postcode |
| **name conflict** | OSM has a POI at this address under a different name, `alt_name` and `official_name` included — a turnover it missed, or a mall the address cannot resolve |
| **already in OSM** | address and name both agree, or the name agrees within 150 m |
| **OSM, unlicensed** | mapped at a confirmed Toronto address with no licence behind it — closed, mis-tagged, or missed |
| **not a POI** | a kitchen inside a school, nursing home or processing plant |

The filters open on the defensible subset: the **~5,000 premises** that are unmatched,
whose category is known, and that do not share a mall or stadium address with four
others. All ~10,000 unmatched are there behind the toggles, and the header counts follow
whatever you filter to. `run.py build` prints the exact figures for the current pull.

Click a row to centre it, then <kbd>O</kbd> opens that spot on openstreetmap.org and
<kbd>I</kbd> in the iD editor — on the matched element where there is one, at the City
address point where there is not. Hollow dots are premises absent from the City gazetteer,
so they sit on the health unit's own geocode, which the survey found to be off by tens of
metres about a third of the time. Pale dots are premises whose category DineSafe dropped in
2023 and the archive cannot recover.

**History is shown where it helps a mapper, and nowhere else** (decided 2026-12-21). Each
build compares the pull against the earlier ones kept in `data/pull-*/` and marks four
things, with a pill in the table, a line in the popup and the `Only changed since` filter:

| | |
|---|---|
| **new** | absent from a pull in the last six months and first inspected after it — a recent opening, so likely unmapped and likely still there |
| **renamed** | a name conflict where OSM has the name this licence carried in an earlier pull |
| **replaced** | a name conflict where OSM has a business that was licensed at this address in an earlier pull and no longer is |
| **ended** | an OSM POI no licence matches, whose name was licensed at its address in an earlier pull |

Between the 2026-09-16 and 2026-12-15 pulls that was 925 new, 3 renamed, 5 replaced and 4
ended. The last three are few because the record is three months long, and each is a
near-certain edit. DineSafe almost never drops a premise (7 in those three months), so
**ended** comes from BodySafe in practice. A build with no earlier pull on disk shows none
of this. `src/history.py` holds the rules.

**It is a survey queue, not an import.** Nothing here has been checked against the
ground. Anyone editing OpenStreetMap from it should read the
[Import Guidelines](https://wiki.openstreetmap.org/wiki/Import/Guidelines) and the
[Automated Edits code of conduct](https://wiki.openstreetmap.org/wiki/Automated_Edits_code_of_conduct)
first. No import has been proposed, and this is not one.

## Licensing

**The code and the published data are not under the same terms**, and the reason is
worth knowing: `candidates.geojson` carries OSM element ids, tag values and
coordinates for ~10,900 features, and ~1,000 features that are nothing but OSM data.
Under ODbL that makes it a *derivative database*, not a produced work, so the
share-alike condition applies to the file itself.

- **Code** (`src/`, `assets/`, `run.py`) &mdash; MIT, see [`LICENSE`](LICENSE).
- **`candidates.geojson`** &mdash; [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
- **Sources** &mdash; DineSafe, BodySafe and the address points are
  [Open Government Licence &ndash; Toronto](https://open.toronto.ca/open-data-license/);
  the existing POIs are &copy; OpenStreetMap contributors. Both are OSM-compatible, so
  data from these feeds may be used in OSM.

[`LICENSE-DATA.md`](LICENSE-DATA.md) sets out which fields come from where and why the
split falls this way.

## Status

Measured, explorable, and published. `notes/osm-viability.md` answers whether these two
feeds can enrich OSM, from live pulls rather than from the leads below — including the
licence question, which turns out not to be a blocker. Read it before deciding the open
questions; several of them it answers outright. `notes/scripts/` is the frozen record of
that survey; `src/` is the working version of the same logic.

**[`notes/handoff.md`](notes/handoff.md) is where to start.** It lists what is known to
be wrong, what is suspected and unmeasured, and what is worth building next — including
the one thing that stops anyone else building this at all (the gazetteer path) and the
fact that the capture-and-accumulate machinery this project is named for is so far only
a dated folder per week, read by the explorer's history marks and nothing else.

Next step when the project earns it: `/gh-init` from inside this folder for a GitHub remote.
