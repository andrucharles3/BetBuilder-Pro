#!/usr/bin/env python3
"""Build BETBUILDER-PRO's private football dataset from 11footy + Open Matchday.
11footy is non-commercial CC BY-NC 4.0; credit 11footy. Open Matchday use is
informational/non-commercial; retain upstream notices. Unknown values stay null.
"""
import csv, io, json, urllib.request, datetime, zipfile, re, os, sys, time, hashlib
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"data"
NOW=datetime.datetime.now(datetime.timezone.utc)
START=datetime.date(2001,1,1)
END=NOW.date()+datetime.timedelta(days=21)
UA="BETBUILDER-PRO-private-personal-use/1.0"
LEAGUES={
 "england.premier-league":"Premier League",
 "spain.la-liga":"La Liga",
 "italy.serie-a":"Serie A",
 "germany.bundesliga":"Bundesliga",
 "france.ligue-1":"Ligue 1",
 "european-cups.champions-league":"Champions League",
}
# Used only if GitHub's live directory listing is unavailable. The updater normally
# discovers every competition folder dynamically, rather than limiting itself to six.
OM_FALLBACK_LEAGUES={
 "ENG_1_premier-league":"Premier League","ESP_1_la-liga":"La Liga",
 "GER_1_bundesliga":"Bundesliga","ITA_1_serie-a":"Serie A",
 "FRA_1_ligue-1":"Ligue 1","UEFA_1_champions-league":"Champions League"
}
OM_REPO=os.getenv("OPEN_MATCHDAY_REPO","L1nu-X/open-matchday")

def fetch(url,timeout=60):
    req=urllib.request.Request(url,headers={"User-Agent":UA,"Accept":"application/vnd.github+json, */*"})
    with urllib.request.urlopen(req,timeout=timeout) as r: return r.read()
def csvdict(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig",errors="replace"))))
def val(x):
    if x is None or x=="": return None
    try:
        n=float(x); return int(n) if n.is_integer() else n
    except: return x
def iso(s):
    if not s:return None
    try:
        d=datetime.datetime.fromisoformat(s.replace("Z","+00:00"))
        if d.tzinfo is None:d=d.replace(tzinfo=datetime.timezone.utc)
        return d.astimezone(datetime.timezone.utc).isoformat()
    except:return None
def latest_assets():
    try:
        release=json.loads(fetch("https://api.github.com/repos/fm-devlab/11footy-dataset/releases/latest"))
        return release.get("assets",[]),release.get("tag_name","unknown")
    except Exception as e:
        print("11footy release lookup failed:",e); return [],"unavailable"
def load_11footy():
    assets,tag=latest_assets()
    wanted=set(LEAGUES)
    tables={k:[] for k in ("matches","teams","match_team_statistics","player_match_statistics","players")}
    found=[]
    def read_archive(asset, selected_tables=None):
        raw=fetch(asset["browser_download_url"])
        loaded=[]
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names=z.namelist()
            for table in (selected_tables or tables.keys()):
                matches=[n for n in names if n.lower().endswith("/"+table+".csv") or n.lower()==table+".csv"]
                if matches:
                    rows=csvdict(z.read(matches[0]))
                    tables[table].extend(rows)
                    loaded.append((table,len(rows),list(rows[0].keys()) if rows else []))
        return loaded
    # Load each selected competition archive. CSV zip archives include the
    # match-level tables; the global players archive is separate in 11footy.
    for comp in sorted(wanted):
        candidates=[a for a in assets if comp in a.get("name","").lower() and ".csv.zip" in a.get("name","").lower()]
        if not candidates:
            candidates=[a for a in assets if comp in a.get("name","").lower() and a.get("name","").lower().endswith(".zip")]
        if not candidates: continue
        try:
            loaded=read_archive(candidates[0])
            found.append(comp)
            print("Loaded 11footy:",comp,"tables:",{x[0]:x[1] for x in loaded})
        except Exception as e: print("11footy archive error",comp,e)
    # The release publishes a dedicated players.csv.zip; player ids in
    # competition files need this global table to resolve names.
    player_assets=[a for a in assets if "players" in a.get("name","").lower() and ".csv.zip" in a.get("name","").lower()]
    for asset in player_assets:
        try:
            loaded=read_archive(asset,["players"])
            print("Loaded 11footy player lookup:",asset.get("name"),{x[0]:x[1] for x in loaded})
            if tables["players"]: break
        except Exception as e: print("11footy players archive error:",e)
    # If only the all-in-one archive is available, use it as a fallback.
    if not found:
        candidates=[a for a in assets if a.get("name","").lower().startswith("11footy") and ".csv.zip" in a.get("name","").lower()]
        if candidates:
            try:
                loaded=read_archive(candidates[0])
                found=["monolithic"]
                print("Loaded 11footy all-in-one:",{x[0]:x[1] for x in loaded})
            except Exception as e: print("Monolithic 11footy error:",e)
    print("11footy table row counts:",{k:len(v) for k,v in tables.items()})
    return tables,{"ok":bool(found),"release":tag,"archives":found,
        "players_lookup_loaded":bool(tables["players"]),
        "source":"11footy (CC BY-NC 4.0; credit 11footy)"}

def discover_open_matchday_leagues():
    """Discover all current competition folders published by Open Matchday."""
    url=f"https://api.github.com/repos/{OM_REPO}/contents/data"
    try:
        listing=json.loads(fetch(url))
        folders=[x.get("name") for x in listing if x.get("type")=="dir" and x.get("name")]
        if folders:
            known={k:v for k,v in OM_FALLBACK_LEAGUES.items()}
            labels={}
            for folder in folders:
                slug=folder.split("_",2)[-1].replace("-"," ").title()
                labels[folder]=known.get(folder,slug)
            return labels, "github-directory-api"
    except Exception as e:
        print("Open Matchday directory discovery failed; using fallback list:",e)
    return OM_FALLBACK_LEAGUES, "fallback-list"

def load_open_matchday(events):
    result={"ok":False,"files_loaded":0,"competitions":0,"rows":0,"errors":[],"source":"open-matchday"}
    base=f"https://raw.githubusercontent.com/{OM_REPO}/master/data"
    season=f"{str(NOW.year)[-2:]}{str(NOW.year+1)[-2:]}" if NOW.month>=7 else f"{str(NOW.year-1)[-2:]}{str(NOW.year)[-2:]}"
    leagues,discovery=discover_open_matchday_leagues()
    result["discovery"]=discovery
    result["competitions"]=len(leagues)
    for folder,league in sorted(leagues.items()):
        for kind in ("results","fixtures"):
            url=f"{base}/{folder}/{kind}_{season}.csv"
            try:
                rows=csvdict(fetch(url,timeout=25))
                for r in rows:
                    date=(r.get("date") or "").strip()
                    if not date: continue
                    tm=(r.get("time") or "12:00").strip() or "12:00"
                    start=iso(f"{date}T{tm}:00+01:00")
                    if not start: continue
                    stats={}
                    aliases={
                     "home_corners":["home_corners"],"away_corners":["away_corners"],
                     "home_yellow":["home_yellow","home_yellow_cards"],"away_yellow":["away_yellow","away_yellow_cards"],
                     "home_red":["home_red","home_red_cards"],"away_red":["away_red","away_red_cards"],
                     "home_shots_on_target":["home_shots_on_target","home_shots_on","home_sot"],
                     "away_shots_on_target":["away_shots_on_target","away_shots_on","away_sot"],
                     "home_shots":["home_shots"],"away_shots":["away_shots"],
                     "home_fouls":["home_fouls"],"away_fouls":["away_fouls"],
                     "home_offsides":["home_offsides"],"away_offsides":["away_offsides"],
                     "home_corners_1h":["home_corners_1h"],"away_corners_1h":["away_corners_1h"],
                     "home_corners_2h":["home_corners_2h"],"away_corners_2h":["away_corners_2h"]
                    }
                    for out,candidates in aliases.items():
                        raw=next((r.get(k) for k in candidates if r.get(k) not in (None,"")),None)
                        if raw is not None: stats[out]=val(raw)
                    hs=val(r.get("ft_home")) if kind=="results" else None
                    aw=val(r.get("ft_away")) if kind=="results" else None
                    final=hs is not None and aw is not None
                    home=(r.get("home") or "").strip(); away=(r.get("away") or "").strip()
                    if not home or not away: continue
                    eid=f"om-{folder}-{date}-{home}-{away}"
                    events.append({"id":eid,"sport":"football","league":league,"start":start,
                      "home":home,"away":away,"home_score":hs,"away_score":aw,
                      "status":"final" if final else "scheduled","stats":stats,
                      "source":"Open Matchday"})
                    result["rows"]+=1
                result["files_loaded"]+=1
            except Exception as e:
                # Missing season files are normal for some competitions; retain concise diagnostics.
                if "404" not in str(e): result["errors"].append(f"{folder}/{kind}: {e}")
    result["ok"]=result["files_loaded"]>0
    return result

def main():
    events=[]
    tables,source11=load_11footy()
    teams={str(r.get("team_id")):r.get("name") for r in tables["teams"]}
    players={str(r.get("player_id")):r.get("name") or r.get("short_name") for r in tables["players"]}
    stats_by_match={}
    for row in tables["match_team_statistics"]:
        mid=str(row.get("match_id")); tid=str(row.get("team_id"))
        key=(mid,tid)
        if key not in stats_by_match: stats_by_match[key]={}
        current=stats_by_match[key]
        # Report is authoritative for shots/corners/cards where present.
        # Tackles/interceptions are available in the feed layer, so retain
        # those feed-only fields even when a report row also exists.
        layer=row.get("layer")
        for field,value in row.items():
            if field in ("match_id","team_id","layer") or value in (None,""): continue
            if field in ("tackles","effective_tackles","interceptions","clearances","effective_clearances","offsides","possession_percent","passes","accurate_passes"):
                if current.get(field) in (None,"") or layer=="feed": current[field]=value
            elif current.get(field) in (None,"") or layer=="report":
                current[field]=value
        current["layer"]="report" if layer=="report" else current.get("layer",layer)
    for m in tables["matches"]:
        league=m.get("competition_name") or m.get("competition_code") or "Ukendt liga"
        if m.get("competition_code")=="european-cups.champions-league":league="Champions League"
        start=iso(m.get("kickoff_utc"))
        if not start:continue
        hid=str(m.get("home_team_id")); aid=str(m.get("away_team_id"))
        home=teams.get(hid); away=teams.get(aid)
        if not home or not away:continue
        hs=val(m.get("home_goals")); aw=val(m.get("away_goals"))
        final=hs is not None and aw is not None
        h=stats_by_match.get((str(m.get("match_id")),hid),{})
        a=stats_by_match.get((str(m.get("match_id")),aid),{})
        def pair(field):return (val(h.get(field)),val(a.get(field)))
        hc,ac=pair("corners"); hy,ay=pair("yellow_cards"); hr,ar=pair("red_cards")
        ht,at=pair("tackles"); hso,aso=pair("shots_on_target")
        hsh,ash=pair("shots"); hf,af=pair("fouls"); ho,ao=pair("offsides")
        stat={"home_corners":hc,"away_corners":ac,"home_yellow":hy,"away_yellow":ay,"home_red":hr,"away_red":ar,
              "home_tackles":ht,"away_tackles":at,"home_shots_on_target":hso,"away_shots_on_target":aso,
              "home_shots":hsh,"away_shots":ash,"home_fouls":hf,"away_fouls":af,
              "home_offsides":ho,"away_offsides":ao,"stats_source":"11footy"}
        stat={k:v for k,v in stat.items() if v is not None or k=="stats_source"}
        events.append({"id":f"11f-{m.get('match_id')}","sport":"football","league":league,"start":start,"home":home,"away":away,"home_score":hs,"away_score":aw,"status":"final" if final else str(m.get("status") or "scheduled").lower(),"stats":stat,"source":"11footy"})
    # Individual player match stats: shot-on-target counts, joined to player names.
    player_rows=[]
    match_lookup={str(m.get("match_id")):m for m in tables["matches"]}
    for p in tables["player_match_statistics"]:
        mid=str(p.get("match_id")); m=match_lookup.get(mid)
        if not m:continue
        pid=str(p.get("player_id")); name=players.get(pid)
        if not name:continue
        player_rows.append({"match_id":f"11f-{mid}","player":name,"player_id":pid,
          "team":teams.get(str(p.get("team_id"))),"shots":val(p.get("shots")),
          "shots_on_target":val(p.get("shots_on_target")),"goals":val(p.get("goals")),
          "assists":val(p.get("assists")),"key_passes":val(p.get("key_passes")),
          "fouls_committed":val(p.get("fouls_committed")),"fouls_suffered":val(p.get("fouls_suffered")),
          "yellow_cards":val(p.get("yellow_cards")),"red_cards":val(p.get("red_cards")),
          "saves":val(p.get("saves")),"minutes":val(p.get("minutes_played")),
          "date":iso(m.get("kickoff_utc")),"league":m.get("competition_name")})
    source_om=load_open_matchday(events)
    # Merge sources by date + normalized home/away names. Prefer the richer 11footy
    # record, but fill every genuinely missing field from Open Matchday. Never sum stats.
    def match_key(e):
        def clean(x): return re.sub(r"[^a-z0-9]", "", (x or "").casefold())
        return (e["start"][:10],clean(e.get("home")),clean(e.get("away")))
    dedup={}
    for e in sorted(events,key=lambda x:(x.get("source")!="11footy",x.get("status")!="final")):
        key=match_key(e)
        if key not in dedup:
            dedup[key]=e
            continue
        old=dedup[key]
        if old.get("status")!="final" and e.get("status")=="final":
            old["status"]="final"
        for score_key in ("home_score","away_score"):
            if old.get(score_key) is None and e.get(score_key) is not None: old[score_key]=e[score_key]
        old.setdefault("stats",{})
        for k,v in (e.get("stats") or {}).items():
            if old["stats"].get(k) is None and v is not None: old["stats"][k]=v
        if old.get("league") in (None,"","Ukendt liga") and e.get("league"): old["league"]=e["league"]
        sources=set(old.get("sources",[old.get("source","Ukendt")]))
        sources.add(e.get("source","Ukendt")); old["sources"]=sorted(sources)
    dedup=list(dedup.values())
    latest_date=max((e.get("start","")[:10] for e in dedup if e.get("status")=="final"),default=None)
    per_source={}
    for e in dedup:
        for src in e.get("sources",[e.get("source","Ukendt")]): per_source[src]=per_source.get(src,0)+1
    payload={"schema_version":5,"generated_at":NOW.isoformat(),"range":{"from":START.isoformat(),"to":END.isoformat()},
      "latest_completed_match":latest_date,"source_match_counts":per_source,
      "sources":{"11footy":source11,"open_matchday":source_om},
      "events":sorted(dedup,key=lambda x:x["start"]),
      "player_stats":player_rows,
      "coverage":{"matches":len(dedup),"player_rows":len(player_rows),"team_stats_rows":len(stats_by_match),
       "open_matchday_competitions":source_om.get("competitions",0),"open_matchday_files":source_om.get("files_loaded",0),
       "markets":{"tackles":sum(1 for e in dedup if e["stats"].get("home_tackles") is not None or e["stats"].get("away_tackles") is not None),
       "corners":sum(1 for e in dedup if e["stats"].get("home_corners") is not None),
       "cards":sum(1 for e in dedup if e["stats"].get("home_yellow") is not None),
       "player_shots_on_target":len(player_rows),"players_lookup_rows":len(tables["players"]),"match_player_stats_rows":len(tables["player_match_statistics"])}}}
    payload["data_notes"]=[
      "Open Matchday current-season coverage is broad but excludes some leagues, including the Danish Superliga in its published 2026/27 registry.",
      "11footy is CC BY-NC 4.0; this package is intended for private, non-commercial use and must retain attribution.",
      "Open Matchday is for informational, non-commercial use; check upstream provider terms before redistribution.",
      "Missing values remain null. Source records are deduplicated by date and normalized home/away names; statistics are never added across sources."
    ]
    # Shard the database: never commit a monolithic JSON file to GitHub.
    # Team and player lookups load only one compact bucket in the browser.
    import shutil
    if OUT.exists(): shutil.rmtree(OUT)
    (OUT/"teams").mkdir(parents=True,exist_ok=True)
    (OUT/"players").mkdir(parents=True,exist_ok=True)
    BUCKETS=256
    def bucket(value):
        digest=hashlib.sha1(str(value).encode("utf-8")).hexdigest()
        return int(digest[:8],16)%BUCKETS
    team_names=sorted({x for e in dedup for x in (e.get("home"),e.get("away")) if x})
    team_data={i:[] for i in range(BUCKETS)}
    team_index=[]
    for name in team_names:
        b=bucket(name); team_index.append({"name":name,"bucket":b})
    for event in dedup:
        # If both clubs hash to the same bucket, store the fixture only once.
        for b in {bucket(name) for name in (event.get("home"),event.get("away")) if name}:
            team_data[b].append(event)
    for b,rows in team_data.items():
        if rows: (OUT/"teams"/f"{b:03d}.json").write_text(json.dumps(rows,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    player_data={i:[] for i in range(BUCKETS)}
    player_index_map={}
    for row in player_rows:
        pid=str(row.get("player_id") or row.get("player") or "")
        if not pid: continue
        b=bucket(pid); player_data[b].append(row)
        player_index_map[pid]={"id":pid,"name":row.get("player"),"team":row.get("team"),"bucket":b}
    for b,rows in player_data.items():
        if rows: (OUT/"players"/f"{b:03d}.json").write_text(json.dumps(rows,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    (OUT/"teams.json").write_text(json.dumps(team_index,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    (OUT/"player-index.json").write_text(json.dumps(list(player_index_map.values()),ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    manifest={"schema_version":6,"generated_at":NOW.isoformat(),"team_buckets":BUCKETS,"player_buckets":BUCKETS,
      "teams":len(team_index),"players":len(player_index_map),"matches":len(dedup),"player_rows":len(player_rows),
      "latest_completed_match":latest_date,"sources":payload["sources"],"coverage":payload["coverage"],"data_notes":payload["data_notes"]}
    (OUT/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    largest=max((f.stat().st_size for f in OUT.rglob("*.json")),default=0)
    print("Wrote",len(dedup),"matches and",len(player_rows),"player rows in",len(list(OUT.rglob('*.json'))),"JSON files.")
    print("Largest JSON file:",round(largest/1024/1024,2),"MB")
    if largest>90*1024*1024: raise RuntimeError("A generated shard exceeds 90 MB; increase BUCKETS before committing.")
    print(json.dumps(payload["sources"],indent=2))
if __name__=="__main__":main()
