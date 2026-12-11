#!/usr/bin/env python3
"""Build compact global football JSON shards from the CC-BY-4.0 Global Football Data Lake.
The browser receives only normalized records; raw Parquet is never committed.
"""
import json, os, sys, datetime, shutil, csv, io, re, unicodedata, hashlib, urllib.request, difflib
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
OPEN_MATCHDAY_REPO=os.getenv('OPEN_MATCHDAY_REPO','oladeeayo/open-matchday')
RECENT_DAYS=int(os.getenv('RECENT_DAYS','60'))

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


def http_get(url, timeout=35):
    req=urllib.request.Request(url,headers={
        "User-Agent":"BETBUILDER-PRO-private-personal-use/1.0",
        "Accept":"text/plain,application/json,*/*"
    })
    with urllib.request.urlopen(req,timeout=timeout) as response:
        return response.read()

def clean_name(value):
    value=str(value or "").casefold().translate(str.maketrans({"ø":"o","æ":"ae","å":"a","ð":"d","þ":"th"}))
    value=unicodedata.normalize("NFKD",value)
    value="".join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]","",value.casefold())

def season_code(day):
    if day.month >= 7:
        return f"{str(day.year)[-2:]}{str(day.year+1)[-2:]}"
    return f"{str(day.year-1)[-2:]}{str(day.year)[-2:]}"

def discover_open_matchday():
    """Read the upstream generated index; only fetch current-season result CSVs."""
    url=f"https://raw.githubusercontent.com/{OPEN_MATCHDAY_REPO}/master/LEAGUE_INDEX.md"
    raw=http_get(url).decode("utf-8",errors="replace")
    found={}
    for line in raw.splitlines():
        m=re.match(r"\|\s*`([^`]+)`\s*\|\s*([^|]+)\|\s*([^|]+)\|",line)
        if m:
            folder=m.group(1).strip()
            league=m.group(2).strip()
            country=m.group(3).strip()
            if folder and folder.lower()!="folder":
                found[folder]={"league":league,"country":country}
    if not found:
        raise RuntimeError("Open Matchday league index did not contain any competitions")
    return found

def load_open_matchday_recent():
    """Fetch current-season completed results from every competition in Open Matchday."""
    today=datetime.datetime.now(datetime.timezone.utc).date()
    cutoff=today-datetime.timedelta(days=RECENT_DAYS)
    season=season_code(today)
    competitions=discover_open_matchday()
    events=[]
    files_loaded=0
    errors=[]
    for folder,meta in sorted(competitions.items()):
        url=f"https://raw.githubusercontent.com/{OPEN_MATCHDAY_REPO}/master/data/{folder}/results_{season}.csv"
        try:
            raw=http_get(url,timeout=25).decode("utf-8-sig",errors="replace")
            reader=csv.DictReader(io.StringIO(raw))
            for row in reader:
                try:
                    match_day=datetime.date.fromisoformat((row.get("date") or "").strip())
                except Exception:
                    continue
                if match_day < cutoff or match_day > today:
                    continue
                hs=row.get("ft_home")
                aws=row.get("ft_away")
                if hs in (None,"") or aws in (None,""):
                    continue
                home=(row.get("home") or "").strip()
                away=(row.get("away") or "").strip()
                if not home or not away:
                    continue
                def value(*keys):
                    for key in keys:
                        raw_value=row.get(key)
                        if raw_value not in (None,""):
                            try:
                                number=float(raw_value)
                                return int(number) if number.is_integer() else number
                            except Exception:
                                return None
                    return None
                # Date-only noon UTC prevents timezone offsets moving a match to another date.
                start=datetime.datetime.combine(match_day,datetime.time(12,0),tzinfo=datetime.timezone.utc).isoformat()
                stats={
                    "home_corners":value("home_corners"),"away_corners":value("away_corners"),
                    "home_shots":value("home_shots"),"away_shots":value("away_shots"),
                    "home_shots_on":value("home_target","home_shots_on_target","home_sot"),
                    "away_shots_on":value("away_target","away_shots_on_target","away_sot"),
                    "home_yellow":value("home_yellow","home_yellow_cards"),
                    "away_yellow":value("away_yellow","away_yellow_cards"),
                    "home_red":value("home_red","home_red_cards"),
                    "away_red":value("away_red","away_red_cards"),
                    "home_tackles":None,"away_tackles":None
                }
                events.append({
                    "id":f"om-{folder}-{match_day.isoformat()}-{clean_name(home)}-{clean_name(away)}",
                    "date":start,"home":home,"away":away,
                    "league":meta["league"],"country":meta["country"],
                    "goals_home":int(float(hs)),"goals_away":int(float(aws)),
                    "played":True,"priority":any(x in meta["league"].casefold() for x in PRIORITY),
                    "stats_source":"Open Matchday",
                    **stats
                })
            files_loaded += 1
        except Exception as exc:
            # Missing current-season files are normal for some competitions.
            if "404" not in str(exc):
                errors.append(f"{folder}: {exc}")
    return events, {
        "ok":files_loaded>0,"source":"Open Matchday",
        "repository":f"https://github.com/{OPEN_MATCHDAY_REPO}",
        "competitions_discovered":len(competitions),
        "result_files_loaded":files_loaded,
        "recent_matches":len(events),
        "window_days":RECENT_DAYS,
        "errors":errors[:20]
    }

def merge_recent_events_into_team_shards(recent_events, team_rows, bucket_files):
    """Add fresh Open Matchday rows to the same team-id shards consumed by app.js."""
    if not recent_events:
        return team_rows, 0
    name_to_rows={}
    for team in team_rows:
        name_to_rows.setdefault(clean_name(team.get("name")),[]).append(team)
    used_ids={int(t["id"]) for t in team_rows if str(t.get("id","")).lstrip("-").isdigit()}
    def resolve_team(name, league, country):
        key=clean_name(name)
        candidates=name_to_rows.get(key) or []
        if not candidates:
            # Common provider naming differences; map current source spellings to the
            # existing historical club identity where possible (e.g. Brondby/Brøndby IF).
            alias_targets={
                "brondby":"brondbyif", "fccopenhagen":"fckobenhavn",
                "copenhagen":"fckobenhavn", "midtjylland":"fcmidtjylland",
                "nordsjaelland":"fcnordsjaelland"
            }
            target=alias_targets.get(key)
            if target:
                candidates=[row for stored,rowlist in name_to_rows.items() if target in stored or stored in target for row in rowlist]
            if not candidates:
                same_country=[row for row in team_rows if not country or clean_name(row.get("country"))==clean_name(country)]
                scored=sorted(((difflib.SequenceMatcher(None,key,clean_name(row.get("name"))).ratio(),row) for row in same_country),key=lambda x:x[0],reverse=True)
                if scored and scored[0][0] >= 0.84:
                    candidates=[scored[0][1]]
        if candidates:
            # Prefer the same country when several clubs share a name.
            chosen=next((x for x in candidates if clean_name(x.get("country"))==clean_name(country)),candidates[0])
            return int(chosen["id"]),chosen["name"]
        # Stable positive synthetic ID for clubs missing from the historical catalogue.
        seed=int(hashlib.sha1((key+"|"+str(country)).encode()).hexdigest()[:8],16)
        tid=1_500_000_000 + seed
        while tid in used_ids:
            tid += 1
        used_ids.add(tid)
        row={"id":tid,"name":name,"league":league,"country":country,"priority":False,"catalogue_source":"Open Matchday"}
        team_rows.append(row)
        name_to_rows.setdefault(key,[]).append(row)
        return tid,name

    # Load the 64 team shards produced by the historical data lake.
    payloads=[]
    for item in bucket_files:
        path=OUT/item["file"]
        payloads.append(json.loads(path.read_text(encoding="utf-8")) if path.exists() else {})
    def bucket_for(team_id):
        return int(team_id) % len(payloads)
    added=0
    for event in recent_events:
        home_id,home_name=resolve_team(event["home"],event["league"],event["country"])
        away_id,away_name=resolve_team(event["away"],event["league"],event["country"])
        event["home"]=home_name
        event["away"]=away_name
        event["home_team_id"]=home_id
        event["away_team_id"]=away_id
        # Merge same fixture/date instead of double-counting it.
        target_bucket=bucket_for(home_id)
        existing=payloads[target_bucket].setdefault(str(home_id),[])
        key=(event["date"][:10],clean_name(home_name),clean_name(away_name))
        match=next((x for x in existing if
            (str(x.get("date",""))[:10],clean_name(x.get("home")),clean_name(x.get("away")))==key),None)
        if match:
            for field,value in event.items():
                if field in ("home_team_id","away_team_id","id","stats_source"): continue
                if match.get(field) in (None,"") and value is not None:
                    match[field]=value
            match.setdefault("sources",["Global Football Data Lake"])
            if "Open Matchday" not in match["sources"]:
                match["sources"].append("Open Matchday")
        else:
            clean_event={k:v for k,v in event.items() if k not in ("home_team_id","away_team_id")}
            for team_id in {home_id,away_id}:
                payloads[bucket_for(team_id)].setdefault(str(team_id),[]).append(clean_event)
            added += 1
    # Rewrite all shards with merged current-season events.
    for index,item in enumerate(bucket_files):
        path=OUT/item["file"]
        path.write_text(json.dumps(payloads[index],ensure_ascii=False,separators=(",",":")),encoding="utf-8")
        item["bytes"]=path.stat().st_size
        item["keys"]=len(payloads[index])
        if item["bytes"] > 70_000_000:
            raise RuntimeError(f"{item['file']} exceeds the 70 MB safety limit after current data merge")
    # Keep search index sorted and preserve unique ids.
    unique={}
    for row in team_rows:
        unique[str(row["id"])]=row
    team_rows=list(unique.values())
    (OUT/"teams.json").write_text(json.dumps(team_rows,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    return team_rows,added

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
    print('Fetching current-season results from Open Matchday…')
    recent_events,open_matchday_source=load_open_matchday_recent()
    team_rows,open_matchday_added=merge_recent_events_into_team_shards(
        recent_events,team_rows,team_event_buckets
    )
    print(f'Open Matchday: {len(recent_events)} recent results fetched; {open_matchday_added} new fixtures added.')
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
      'generated_at':NOW.isoformat(),'source_name':'Global Football Data Lake + Open Matchday',
      'source_url':'https://huggingface.co/datasets/eatpizzanot/soccer-dataset',
      'license':'CC-BY-4.0','attribution':'Data compiled from API-Football and football-data.co.uk; see source dataset documentation.',
      'team_event_buckets':team_event_buckets,'player_stat_buckets':player_stat_buckets,
      'sources':{'global_football_data_lake':{'source':'Global Football Data Lake','ok':True},'open_matchday':open_matchday_source},
      'recent_window':{'days':RECENT_DAYS,'from':(NOW.date()-datetime.timedelta(days=RECENT_DAYS)).isoformat(),'to':NOW.date().isoformat(),'open_matchday_matches_added':open_matchday_added},
      'coverage':{'teams':len(team_rows),'players':len(player_index),'matches':event_count+open_matchday_added,
        'player_appearances':player_count,'leagues':len(set(x['league'] for x in team_rows if x['league'])),
        'from':(NOW.date()-datetime.timedelta(days=365*HISTORY_YEARS)).isoformat(),
        'history_years':HISTORY_YEARS,'player_history_years':PLAYER_YEARS,
        'priority_leagues':'Premier League, La Liga, Bundesliga, Serie A, Ligue 1, Champions League'},
      'notes':['The team overview only displays completed matches from the last 30 or 60 days.','Open Matchday current-season result rows are added to the team search index and team shards; coverage varies by competition.','Tackles on team match rows are sums of recorded player tackles, not an independently supplied team total.','Player statistics are shown only where the source provides appearance-level values.','Open Matchday is provided for informational, non-commercial use; retain source attribution.']
    }
    (OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    print('SUCCESS:',json.dumps(manifest['coverage'],indent=2))
    print('Generated manifest.json, teams.json, player-index.json and',len(team_event_buckets)+len(player_stat_buckets),'entity buckets.')

if __name__=='__main__':
    try: main()
    except Exception as exc:
        print('DATA UPDATE FAILED:',repr(exc))
        raise
