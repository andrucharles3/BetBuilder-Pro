#!/usr/bin/env python3
"""Build compact global football JSON shards from the CC-BY-4.0 Global Football Data Lake.
The browser receives only normalized records; raw Parquet is never committed.
"""
import json, os, sys, datetime, shutil
from pathlib import Path
import duckdb

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'data'
BASE='https://huggingface.co/datasets/eatpizzanot/soccer-dataset/resolve/main/'
FILES={
 'fixtures':BASE+'fixtures.parquet',
 'teams':BASE+'teams.parquet',
 'leagues':BASE+'leagues.parquet',
 'players':BASE+'players.parquet',
 'match_stats':BASE+'match_stats.parquet',
 'fixture_players':BASE+'fixture_players.parquet',
 'player_stats':BASE+'fixture_players_stats_flat.parquet',
}
NOW=datetime.datetime.now(datetime.timezone.utc)
HISTORY_YEARS=int(os.getenv('HISTORY_YEARS','5'))
PLAYER_YEARS=int(os.getenv('PLAYER_YEARS','3'))
CHUNK=int(os.getenv('JSON_CHUNK_ROWS','12000'))
PRIORITY=('premier league','la liga','bundesliga','serie a','ligue 1','champions league')

def batches(cur, size=CHUNK):
    while True:
        rows=cur.fetchmany(size)
        if not rows: break
        yield rows

def write_bucket_files(con, sql, kind, bucket_count=64):
    """Write keyed JSON buckets so the static app fetches only the selected entity."""
    cur=con.execute(sql)
    cols=[x[0] for x in cur.description]
    buckets=[{} for _ in range(bucket_count)]
    count=0
    for row in cur.fetchall():
        item=dict(zip(cols,row))
        if kind=="teams":
            team_ids=[item.pop("home_team_id"),item.pop("away_team_id")]
            for tid in team_ids:
                if tid is None: continue
                bucket=int(tid)%bucket_count
                buckets[bucket].setdefault(str(tid),[]).append(item)
        else:
            pid=item.get("player_id")
            if pid is None: continue
            bucket=int(pid)%bucket_count
            buckets[bucket].setdefault(str(pid),[]).append(item)
        count+=1
        if count%100000==0: print(f"Prepared {count:,} {kind} rows…")
    files=[]
    for i,payload in enumerate(buckets):
        name=f"{'team-events' if kind=='teams' else 'player-stats'}-{i:02d}.json"
        path=OUT/name
        path.write_text(json.dumps(payload,ensure_ascii=False,separators=(',',':'),default=str),encoding='utf-8')
        size=path.stat().st_size
        if size>70_000_000: raise RuntimeError(f"{name} is too large ({size} bytes)")
        files.append({'file':name,'bucket':i,'bytes':size,'keys':len(payload)})
        print(f"Created {name}: {len(payload)} keys, {size:,} bytes")
    return files,count

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    for p in OUT.glob('*.json'): p.unlink()
    print('Connecting to public Parquet data lake…')
    con=duckdb.connect()
    con.execute("SET threads=2")
    con.execute("SET memory_limit='5GB'")
    con.execute("INSTALL httpfs")
    con.execute("LOAD httpfs")
    con.execute("SET enable_progress_bar=true")
    # Use remote Parquet directly. DuckDB performs column projection and predicate pushdown.
    for name,url in FILES.items():
        con.execute(f"CREATE OR REPLACE VIEW {name} AS SELECT * FROM read_parquet('{url}')")
        print('Ready:',name)
    # Complete global team and player indexes (all catalogue entries, not only top leagues).
    con.execute("""
      CREATE OR REPLACE TEMP VIEW latest_team_league AS
      SELECT team_id, league_name, country FROM (
        SELECT x.team_id, l.name AS league_name, l.country,
               row_number() OVER(PARTITION BY x.team_id ORDER BY f.date_utc DESC) rn
        FROM (
          SELECT home_team_id AS team_id, league_id, id FROM fixtures WHERE is_played
          UNION ALL
          SELECT away_team_id AS team_id, league_id, id FROM fixtures WHERE is_played
        ) x JOIN fixtures f ON f.id=x.id
        JOIN leagues l ON l.id=x.league_id
      ) WHERE rn=1
    """)
    con.execute("""
      CREATE OR REPLACE TEMP VIEW team_catalogue AS
      SELECT t.id, t.name, coalesce(x.league_name,'') AS league,
             coalesce(x.country,'') AS country,
             CASE WHEN lower(coalesce(x.league_name,'')) LIKE '%premier league%'
                       OR lower(coalesce(x.league_name,'')) LIKE '%la liga%'
                       OR lower(coalesce(x.league_name,'')) LIKE '%bundesliga%'
                       OR lower(coalesce(x.league_name,'')) LIKE '%serie a%'
                       OR lower(coalesce(x.league_name,'')) LIKE '%ligue 1%'
                       OR lower(coalesce(x.league_name,'')) LIKE '%champions league%'
                  THEN true ELSE false END AS priority
      FROM teams t LEFT JOIN latest_team_league x ON x.team_id=t.id
    """)
    team_path=OUT/'teams.json'
    team_cur=con.execute("SELECT id, name, league, country, priority FROM team_catalogue ORDER BY priority DESC, name")
    cols=[x[0] for x in team_cur.description]
    team_rows=[]
    while True:
        batch=team_cur.fetchmany(20000)
        if not batch: break
        team_rows.extend(dict(zip(cols,r)) for r in batch)
    team_path.write_text(json.dumps(team_rows,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    print('Global team index:',len(team_rows))
    player_cur=con.execute("SELECT id, name, nationality AS country FROM players WHERE name IS NOT NULL ORDER BY name")
    pcols=[x[0] for x in player_cur.description]; player_index=[]
    while True:
        batch=player_cur.fetchmany(20000)
        if not batch: break
        player_index.extend(dict(zip(pcols,r)) for r in batch)
    (OUT/'player-index.json').write_text(json.dumps(player_index,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    print('Global player index:',len(player_index))
    # Aggregate player tackles by fixture/team. This is explicitly labelled as a sum of
    # individual player tackles, not a separately supplied team-stat provider value.
    con.execute(f"""
      CREATE OR REPLACE TEMP VIEW player_team_tackles AS
      SELECT fp.fixture_id, fp.team_id, sum(ps.tackles_total) AS tackles_sum,
             count(ps.tackles_total) AS players_with_tackles
      FROM fixture_players fp
      JOIN player_stats ps ON ps.fixture_player_id=fp.id
      JOIN fixtures f ON f.id=fp.fixture_id
      WHERE f.date_utc >= current_date - INTERVAL '{HISTORY_YEARS} years'
        AND ps.tackles_total IS NOT NULL
      GROUP BY fp.fixture_id, fp.team_id
    """)
    # Events are limited to the last five years to keep the static site lean.
    event_sql=f"""
      SELECT f.id AS id, f.home_team_id, f.away_team_id, cast(f.date_utc AS varchar) AS date,
        ht.name AS home, away_team.name AS away,
        hl.name AS league, hl.country AS country,
        f.goals_home, f.goals_away,
        ms.home_corners, ms.away_corners,
        ms.home_shots_total AS home_shots, ms.away_shots_total AS away_shots,
        ms.home_shots_on_goal AS home_shots_on, ms.away_shots_on_goal AS away_shots_on,
        ms.home_yellow_cards AS home_yellow, ms.away_yellow_cards AS away_yellow,
        ms.home_red_cards AS home_red, ms.away_red_cards AS away_red,
        htk.tackles_sum AS home_tackles, atk.tackles_sum AS away_tackles,
        (f.is_played = true) AS played,
        CASE WHEN lower(hl.name) LIKE '%premier league%' OR lower(hl.name) LIKE '%la liga%'
          OR lower(hl.name) LIKE '%bundesliga%' OR lower(hl.name) LIKE '%serie a%'
          OR lower(hl.name) LIKE '%ligue 1%' OR lower(hl.name) LIKE '%champions league%'
          THEN true ELSE false END AS priority
      FROM fixtures f
      JOIN teams ht ON ht.id=f.home_team_id
      JOIN teams away_team ON away_team.id=f.away_team_id
      JOIN leagues hl ON hl.id=f.league_id
      LEFT JOIN match_stats ms ON ms.fixture_id=f.id
      LEFT JOIN player_team_tackles htk ON htk.fixture_id=f.id AND htk.team_id=f.home_team_id
      LEFT JOIN player_team_tackles atk ON atk.fixture_id=f.id AND atk.team_id=f.away_team_id
      WHERE f.date_utc >= current_date - INTERVAL '{HISTORY_YEARS} years'
        AND f.is_played=true
      ORDER BY f.date_utc DESC
    """
    team_event_buckets,event_count=write_bucket_files(con,event_sql,'teams')
    # Individual records, last three years. Team/league are joined to each player appearance.
    player_sql=f"""
      SELECT fp.player_id, fp.player_name AS player, t.name AS team,
        l.name AS league, l.country,
        cast(f.date_utc AS varchar) AS date,
        ps.shots_total AS shots, ps.shots_on AS shots_on_target,
        ps.tackles_total AS tackles, ps.goals_total AS goals,
        ps.goals_assists AS assists, ps.cards_yellow AS yellow_cards,
        ps.cards_red AS red_cards, fp.minutes
      FROM fixture_players fp
      JOIN fixtures f ON f.id=fp.fixture_id
      JOIN teams t ON t.id=fp.team_id
      JOIN leagues l ON l.id=f.league_id
      LEFT JOIN player_stats ps ON ps.fixture_player_id=fp.id
      WHERE f.date_utc >= current_date - INTERVAL '{PLAYER_YEARS} years'
        AND fp.player_name IS NOT NULL
      ORDER BY f.date_utc DESC
    """
    player_stat_buckets,player_count=write_bucket_files(con,player_sql,'players')
    # Fail loudly if core files are empty: don't publish an empty manifest as success.
    if not team_rows or not event_count:
        raise RuntimeError(f'No usable global data: teams={len(team_rows)}, matches={event_count}')
    manifest={
      'schema_version':1,'storage':'global-sharded-json-v1',
      'generated_at':NOW.isoformat(),'source_name':'Global Football Data Lake',
      'source_url':'https://huggingface.co/datasets/eatpizzanot/soccer-dataset',
      'license':'CC-BY-4.0','attribution':'Data compiled from API-Football and football-data.co.uk; see source dataset documentation.',
      'team_event_buckets':team_event_buckets,'player_stat_buckets':player_stat_buckets,
      'coverage':{'teams':len(team_rows),'players':len(player_index),'matches':event_count,
        'player_appearances':player_count,'leagues':len(set(x['league'] for x in team_rows if x['league'])),
        'from':(NOW.date()-datetime.timedelta(days=365*HISTORY_YEARS)).isoformat(),
        'history_years':HISTORY_YEARS,'player_history_years':PLAYER_YEARS,
        'priority_leagues':'Premier League, La Liga, Bundesliga, Serie A, Ligue 1, Champions League'},
      'notes':['League coverage varies by country and season.','Tackles on team match rows are sums of recorded player tackles, not an independently supplied team total.','Player statistics are shown only where the source provides appearance-level values.']
    }
    (OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    print('SUCCESS:',json.dumps(manifest['coverage'],indent=2))
    print('Generated manifest.json, teams.json, player-index.json and',len(team_event_buckets)+len(player_stat_buckets),'entity buckets.')

if __name__=='__main__':
    try: main()
    except Exception as exc:
        print('DATA UPDATE FAILED:',repr(exc))
        raise
