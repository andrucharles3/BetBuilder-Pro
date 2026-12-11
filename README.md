# BETBUILDER-PRO — Search-first Football Analytics

Privat, stat-first football analytics PWA. No bookmaker integrations, no automatic bets, no invented statistics.

## Included
- Search-first team dashboard and direct player search using imported individual player-match rows.
- Last 5 / last 10 completed matches, match table, averages and historical threshold hit rates.
- Separate team-for and opponent-against metrics, including team tackles per match and opponent tackles per match.
- Search-first team and player statistics dashboard. Coupon building and coupon history are intentionally not included.
- GitHub Actions refresh workflow and PWA install support.

## Data limitations
The updater imports public match datasets. Coverage differs by competition and metric. Tackles and individual player props are displayed only if the underlying imported records actually contain those fields. This front end never synthesizes missing stats. Player search reads the normalized `player_stats` array from the updater. Individual player statistics are shown only when the upstream source supplies player-match values. Team tackle averages are calculated from each team's own tackle count in the available match records; opponent tackle counts are shown separately when present. Historical hit rates are descriptive, not predictions or guarantees.

## Setup
1. Upload the contents of this folder to the root of your GitHub repository, replacing the previous app files.
2. In GitHub, open **Actions** and run **Update football data** manually.
3. Wait for the workflow to finish, then enable GitHub Pages from the `main` branch / root if it is not already enabled.
4. Open the Pages URL. Search for a team. Add the page to the phone home screen to install the PWA.

The GitHub workflow refreshes data on its configured schedule. The site itself only downloads the compact normalized JSON file; it does not scan every match to generate betting candidates on page load.

## Sources and rights
The data updater is based on the configured open public repositories and endpoints. Respect the source terms, attribution and non-commercial restrictions. This is a private personal tool; do not republish or redistribute upstream datasets without checking their licences.


## Sharded data storage (v4)
The updater writes `data/manifest.json`, plus numbered `events-*.json` and `players-*.json` shards. The browser loads the manifest and then the shards in small parallel batches. This avoids GitHub's 100 MB per-file Git push limit. The workflow stages all generated files with `git add -A data/`; it no longer expects `data/data.json`.

After uploading this version, run **Actions → Update sports data**. Confirm that the commit step succeeds and that the `data/` folder contains `manifest.json` and shard files.


## Seneste kampoversigt – 30/60 dage

Holdoversigten viser kun afsluttede kampe inden for de seneste 30 dage som standard.
Brugeren kan udvide til 60 dage. Kampe ældre end 60 dage vises ikke i den aktuelle
holdoversigt. Hvis der ikke findes kampe i vinduet, vises en tydelig besked i stedet
for at præsentere historiske kampe som aktuelle.

Den daglige/automatiske aktuelle resultatkilde er Open Matchday:
https://github.com/oladeeayo/open-matchday
Den historiske Global Football Data Lake bevares som supplerende kilde.
Open Matchday-data må kun bruges under upstreams vilkår for personlig,
ikke-kommerciel brug; bevar kildeangivelsen.
