# BETBUILDER-PRO — Search-first Football Analytics

Privat, stat-first football analytics PWA. No bookmaker integrations, no automatic bets, no coupon builder and no invented statistics.

## What this build includes
- Global team search from imported match data and player search from individual match records.
- Recent 5 / 10 / 20 / 50 completed matches, match-by-match table and historical averages / hit rates.
- Team-for and opponent-against metrics: goals, corners, shots, shots on target, cards, tackles, fouls and offsides where supplied.
- Individual player-match stats from 11footy, including shots and shots on target where present.
- Multi-source merge with date/team deduplication. Values are never summed across sources; missing values remain null.
- Scheduled GitHub Actions refresh every six hours, plus manual refresh.
- Lightweight static front end; data aggregation happens in GitHub Actions, not in the browser.

## Data sources
1. **11footy** — detailed historical matches, team stats, player match stats and event data for selected major European competitions. License: CC BY-NC 4.0. Attribution: 11footy. Personal, non-commercial use only.
2. **Open Matchday** — current-season fixtures/results and available match stats across its published competition folders. Its dataset is rebuilt daily and combines several public providers (including OpenLigaDB, fixturedownload, ESPN, football-data.co.uk, FotMob and Soccerway). It is for informational, non-commercial use; upstream provider terms also apply.

The updater discovers Open Matchday competition folders dynamically. Coverage varies by competition and metric. Its published 2026/27 registry currently does **not** include the Danish Superliga, so it cannot by itself guarantee FCK's latest Superliga games. Some free sources also publish results before detailed statistics, and some statistics may lag. No API key or new account is required by this project.

## Important data rules
- A blank source field stays blank; it is not converted to zero.
- Different source records are matched by date and normalized home/away names. Duplicate matches are merged, not double-counted.
- Statistics are not added across sources. A missing field may be filled from another source only.
- Team tackles may be sourced from team-level feed stats or explicitly derived from player totals, depending on source; check the underlying field availability.
- Historical hit rates describe past records and are not forecasts or guarantees.
- Coverage is not universal. A team may have results without corners, cards, tackles or player-level statistics.

## Install / update
1. Upload the contents of this folder to the root of your existing GitHub repository, replacing the previous app files.
2. Open **Actions** and run **Update football data** manually once.
3. Wait for the workflow to finish. It commits `data/ (manifest + hold-/spilleropdelte JSON-buckets)` automatically.
4. Open your GitHub Pages URL. Search for a team or player.

The scheduled workflow runs every six hours. No secrets, API keys, bookmaker connections or extra accounts are required.

## Source links and attribution
- 11footy: https://github.com/fm-devlab/11footy-dataset
- Open Matchday: https://github.com/L1nu-X/open-matchday
- Open Matchday data rights / disclaimer: https://github.com/L1nu-X/open-matchday/blob/master/DISCLAIMER.md

This package is intended for private, personal, non-commercial analysis. Do not redistribute upstream datasets or use the resulting data commercially without checking all applicable licences and provider terms.


## Databaseformat v6
Databasen gemmes i mindre JSON-filer under `data/teams/` og `data/players/`. Browseren henter kun den relevante bucket ved opslag. Dermed undgås GitHubs grænse på 100 MB pr. fil, og søgninger behøver ikke indlæse hele databasen. Workflowet committer hele `data/`-mappen.
