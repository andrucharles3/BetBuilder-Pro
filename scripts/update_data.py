#!/usr/bin/env python3
"""Download public sports datasets and normalize them into data/data.json.
Uses Python standard library only. Run locally or via GitHub Actions.
"""
import csv, io, json, urllib.request, urllib.error, datetime, time, os, re
from zoneinfo import ZoneInfo
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"data"/"data.json"
NOW=datetime.datetime.now(datetime.timezone.utc)
START=NOW.date()-datetime.timedelta(days=180)
END=NOW.date()+datetime.timedelta(days=14)
UA="SportsValueEngine/Football/3.0 (personal sports statistics project)"
events=[]
sources={}

def get(url, timeout=30, attempts=3):
    last=None
    for attempt in range(attempts):
        try:
            req=urllib.request.Request(url,headers={"User-Agent":UA,"Accept":"*/*"})
            with urllib.request.urlopen(req,timeout=timeout) as r:
                return r.read()
        except Exception as exc:
            last=exc
            if attempt+1<attempts: time.sleep(2**attempt)
    raise last

def csv_rows(url):
    raw=get(url).decode("utf-8-sig",errors="replace")
    return list(csv.DictReader(io.StringIO(raw)))

def add_event(sport, league, start, home, away, hs=None, aws=None, status=None, stats=None, event_id=None):
    if not start or not home or not away: return
    try:
        # Dates in source files without timezone are treated as UTC.
        dt=datetime.datetime.fromisoformat(str(start).replace("Z","+00:00"))
        if dt.tzinfo is None: dt=dt.replace(tzinfo=datetime.timezone.utc)
        dt=dt.astimezone(datetime.timezone.utc)
    except Exception: return
    if dt.date()<START or dt.date()>END: return
    final=hs not in (None,"","NA") and aws not in (None,"","NA")
    try: hs=float(hs); aws=float(aws); final=True
    except Exception: hs=aws=None; final=False
    events.append({"id":str(event_id or f"{sport}-{dt.isoformat()}-{home}-{away}"),"sport":sport,"league":league or sport.upper(),"start":dt.isoformat(),"home":str(home).strip(),"away":str(away).strip(),"home_score":hs,"away_score":aws,"status":"final" if final else (status or "scheduled"),"stats":stats or {}})

def load_football():
    leagues = [('ENG_1_premier-league', 'Premier League'), ('ESP_1_la-liga', 'La Liga'), ('GER_1_bundesliga', 'Bundesliga'), ('ITA_1_serie-a', 'Serie A'), ('FRA_1_ligue-1', 'Ligue 1'), ('UEFA_1_champions-league', 'Champions League'), ('UEFA_1_europa-league', 'Europa League'), ('UEFA_1_conference-league', 'Conference League'), ('ENG_CUP_efl-cup', 'EFL Cup'), ('ENG_CUP_fa-cup', 'FA Cup'), ('ESP_CUP_copa-del-rey', 'Copa del Rey'), ('ITA_CUP_coppa-italia', 'Coppa Italia'), ('GER_CUP_dfb-pokal', 'DFB-Pokal'), ('NED_CUP_knvb-beker', 'KNVB Beker'), ('POR_CUP_taca-de-portugal', 'Taça de Portugal'), ('SCO_CUP_scottish-cup', 'Scottish Cup'), ('SCO_CUP_league-cup', 'Scottish League Cup'), ('AUT_CUP_ofb-cup', 'ÖFB Cup'), ('SUI_CUP_swiss-cup', 'Swiss Cup'), ('ENG_2_championship', 'EFL Championship'), ('ENG_3_league-one', 'League One'), ('ENG_4_league-two', 'League Two'), ('ENG_5_national-league', 'National League'), ('ENG_6_national-league-north', 'National League North'), ('ENG_6_national-league-south', 'National League South'), ('ENG_7_northern-premier-league', 'Northern Premier League'), ('SCO_1_premiership', 'Scottish Premiership'), ('SCO_2_championship', 'Scottish Championship'), ('SCO_3_league-one', 'Scottish League One'), ('SCO_4_league-two', 'Scottish League Two'), ('GER_2_2-bundesliga', '2. Bundesliga'), ('GER_3_3-liga', '3. Liga'), ('POR_1_primeira-liga', 'Primeira Liga'), ('NED_1_eredivisie', 'Eredivisie'), ('BEL_1_pro-league', 'Belgian Pro League'), ('TUR_1_super-lig', 'Süper Lig'), ('GRE_1_super-league', 'Super League Greece'), ('SUI_1_super-league', 'Swiss Super League'), ('AUT_1_bundesliga', 'Austrian Bundesliga'), ('DEN_1_superliga', 'Danish Superliga'), ('SWE_1_allsvenskan', 'Allsvenskan'), ('NOR_1_eliteserien', 'Eliteserien'), ('ROU_1_liga-1', 'Liga I'), ('RUS_1_premier-liga', 'Russian Premier League'), ('IRE_2_first-division', 'Ireland First Division'), ('IRE_3_national-league', 'Ireland National League'), ('POL_1_ekstraklasa', 'Ekstraklasa'), ('POL_2_division-1', 'I Liga'), ('POL_3_division-2', 'II Liga'), ('BEL_U21_pro-league', 'Belgian Pro League U21'), ('WAL_1_cymru-premier', 'Cymru Premier'), ('WAL_2_cymru-north', 'Cymru North'), ('WAL_3_cymru-south', 'Cymru South'), ('CRO_1_hnl', 'HNL'), ('CZE_1_chance-liga', 'Chance Liga'), ('UKR_1_premier-league', 'Ukrainian Premier League'), ('CYP_1_first-division', 'Cyprus League'), ('SVK_1_nike-liga', 'Nike Liga'), ('SVN_1_prva-liga', 'Prva Liga'), ('FIN_1_veikkausliiga', 'Veikkausliiga'), ('KAZ_1_premier-league', 'Kazakhstan Premier League'), ('ESP_2_segunda-division', 'Segunda División'), ('ITA_2_serie-b', 'Serie B'), ('FRA_2_ligue-2', 'Ligue 2'), ('NED_2_eerste-divisie', 'Eerste Divisie'), ('BRA_1_serie-a', 'Brazil Série A'), ('BRA_2_serie-b', 'Brazil Série B'), ('ARG_1_liga-profesional', 'Argentina Liga Profesional'), ('ARG_2_primera-nacional', 'Argentina Primera Nacional'), ('MEX_1_liga-mx', 'Liga MX'), ('MEX_2_liga-expansion', 'Liga de Expansión MX'), ('USA_1_mls', 'MLS'), ('JPN_1_j1-league', 'J1 League'), ('AUS_1_a-league', 'A-League'), ('CHN_1_super-league', 'Chinese Super League')]
    sources["league_catalog"]=[{"id":f,"name":n} for f,n in leagues]
    ok=0; loaded=[]
    season=f"{NOW.year}-{str(NOW.year+1)[-2:]}" if NOW.month>=7 else f"{NOW.year-1}-{str(NOW.year)[-2:]}"
    short=f"{NOW.year%100:02d}{(NOW.year+1)%100:02d}" if NOW.month>=7 else f"{(NOW.year-1)%100:02d}{NOW.year%100:02d}"
    base="https://raw.githubusercontent.com/L1nu-X/open-matchday/master/data"
    for folder,league in leagues:
      for kind in ("results","fixtures"):
        rows=None
        for url in (f"{base}/{folder}/{kind}_{season}.csv",f"{base}/{folder}/{kind}_{short}.csv",f"{base}/{folder}/{kind}_{NOW.year}.csv"):
          try:
            rows=csv_rows(url)
            if rows: break
          except Exception: pass
        if not rows: continue
        for r in rows:
          date=(r.get("date") or "").strip()
          tm=(r.get("time") or "12:00").strip() or "12:00"
          start=f"{date}T{tm}:00+01:00"
          hs=r.get("ft_home") if kind=="results" else None
          aw=r.get("ft_away") if kind=="results" else None
          stats={}
          for k in ("home_shots","away_shots","home_shots_on_target","away_shots_on_target","home_corners","away_corners","home_yellow","away_yellow","home_red","away_red","home_tackles","away_tackles"):
            if r.get(k) not in (None,""): stats[k]=r[k]
          add_event("football",league,start,r.get("home"),r.get("away"),hs,aw,stats=stats,event_id=f"football-{folder}-{date}-{r.get('home')}-{r.get('away')}")
        ok+=1
        if folder not in loaded: loaded.append(folder)
    sources["football"]={"ok":ok>0,"files_loaded":ok,"leagues_with_data":loaded,"league_catalog_count":len(leagues),"source":"L1nu-X/open-matchday"}

def load_nfl():
    urls=[
      "https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv",
      "https://raw.githubusercontent.com/nflverse/nflverse-data/master/data/games.csv",
    ]
    last=None
    for url in urls:
      try:
        rows=csv_rows(url)
        for r in rows:
          season=str(r.get("season") or "")
          if season and season not in ("2025","2026"): continue
          date=r.get("gameday") or r.get("game_date") or r.get("date")
          tm=r.get("gametime") or "13:00"
          try:
            local_dt=datetime.datetime.fromisoformat(f"{date}T{tm}").replace(tzinfo=ZoneInfo("America/New_York"))
            start=local_dt.isoformat()
          except Exception:
            start=f"{date}T{tm}:00-05:00" if date else None
          hs=r.get("home_score"); aw=r.get("away_score")
          team_names={"ARI":"Arizona Cardinals","ATL":"Atlanta Falcons","BAL":"Baltimore Ravens","BUF":"Buffalo Bills","CAR":"Carolina Panthers","CHI":"Chicago Bears","CIN":"Cincinnati Bengals","CLE":"Cleveland Browns","DAL":"Dallas Cowboys","DEN":"Denver Broncos","DET":"Detroit Lions","GB":"Green Bay Packers","HOU":"Houston Texans","IND":"Indianapolis Colts","JAX":"Jacksonville Jaguars","KC":"Kansas City Chiefs","LV":"Las Vegas Raiders","LAC":"Los Angeles Chargers","LAR":"Los Angeles Rams","MIA":"Miami Dolphins","MIN":"Minnesota Vikings","NE":"New England Patriots","NO":"New Orleans Saints","NYG":"New York Giants","NYJ":"New York Jets","PHI":"Philadelphia Eagles","PIT":"Pittsburgh Steelers","SF":"San Francisco 49ers","SEA":"Seattle Seahawks","TB":"Tampa Bay Buccaneers","TEN":"Tennessee Titans","WAS":"Washington Commanders"}
          home=team_names.get(r.get("home_team"),r.get("home_team")); away=team_names.get(r.get("away_team"),r.get("away_team"))
          add_event("nfl","NFL",start,home,away,hs,aw,event_id=r.get("game_id"))
        sources["nfl"]={"ok":len(rows)>0,"rows":len(rows),"source":"nflverse"}
        return
      except Exception as e: last=str(e)
    sources["nfl"]={"ok":False,"error":last or "No schedule data"}

def load_nba():
    ok=0; errors=[]
    # ESPN scoreboard is an unofficial public endpoint. Use bounded date windows and cache the result locally.
    cursor=START
    while cursor<=END:
      chunk_end=min(cursor+datetime.timedelta(days=6),END)
      dates=f"{cursor.strftime('%Y%m%d')}-{chunk_end.strftime('%Y%m%d')}"
      url=f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={dates}&limit=300"
      try:
        data=json.loads(get(url).decode("utf-8"))
        for e in data.get("events",[]):
          comp=(e.get("competitions") or [{}])[0]
          competitors=comp.get("competitors",[])
          home=next((x for x in competitors if x.get("homeAway")=="home"),None)
          away=next((x for x in competitors if x.get("homeAway")=="away"),None)
          if not home or not away: continue
          hs=home.get("score"); aw=away.get("score")
          state=((e.get("status") or {}).get("type") or {}).get("state","")
          add_event("nba","NBA",e.get("date"),(home.get("team") or {}).get("displayName"),(away.get("team") or {}).get("displayName"),hs if state=="post" else None,aw if state=="post" else None,status="live" if state=="in" else "scheduled",event_id=e.get("id"))
        ok+=1
      except Exception as e: errors.append(f"{dates}: {e}")
      cursor=chunk_end+datetime.timedelta(days=1)
    sources["nba"]={"ok":ok>0,"windows_loaded":ok,"errors":errors[:4],"source":"ESPN public scoreboard (unofficial)"}

def main():
    load_football()
    # Deduplicate by stable event ID; retain the record with scores if available.
    dedup={}
    for e in events:
      old=dedup.get(e["id"])
      if old is None or (old["home_score"] is None and e["home_score"] is not None): dedup[e["id"]]=e
    payload={"schema_version":3,"generated_at":NOW.isoformat(),"range":{"from":START.isoformat(),"to":END.isoformat()},"sources":sources,"league_catalog":sources.get("league_catalog",[]),"events":sorted(dedup.values(),key=lambda x:x["start"])}
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps(payload,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    print(f"Wrote {len(payload['events'])} events to {OUT}")
    print(json.dumps(sources,indent=2))
if __name__=="__main__": main()
