#!/usr/bin/env python3
"""Build a compact searchable player index from the public 11footy dataset.
The upstream dataset is CC BY-NC 4.0; this project is for personal, non-commercial use.
"""
import json, urllib.request, lzma, sqlite3, tempfile, pathlib, os, sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
OUT=ROOT/"data"/"players.json"
UA="SportsBuilderPro/1.0 (personal non-commercial football analytics)"
def get_json(url):
    req=urllib.request.Request(url,headers={"User-Agent":UA,"Accept":"application/vnd.github+json"})
    with urllib.request.urlopen(req,timeout=60) as r:return json.loads(r.read().decode())
def main():
    release=get_json("https://api.github.com/repos/fm-devlab/11footy-dataset/releases/latest")
    assets=release.get("assets",[])
    asset=next((a for a in assets if a.get("name")=="11footy.db.xz"),None)
    if not asset:
        raise RuntimeError("Latest 11footy release has no 11footy.db.xz asset; player data was not built.")
    req=urllib.request.Request(asset["browser_download_url"],headers={"User-Agent":UA,"Accept":"application/octet-stream"})
    with tempfile.TemporaryDirectory() as td:
        xz=pathlib.Path(td)/"11footy.db.xz"; db=pathlib.Path(td)/"11footy.db"
        with urllib.request.urlopen(req,timeout=180) as r, xz.open("wb") as w:
            while True:
                b=r.read(1024*1024)
                if not b:break
                w.write(b)
        with lzma.open(xz,"rb") as src, db.open("wb") as dst:
            while True:
                b=src.read(1024*1024)
                if not b:break
                dst.write(b)
        con=sqlite3.connect(f"file:{db}?mode=ro",uri=True)
        con.row_factory=sqlite3.Row
        # The source records one row per player and match; join stable global IDs.
        query="""
        SELECT p.player_id,p.name,p.short_name,p.usual_position_group,
               p.current_team_name,
               m.match_id,m.kickoff_utc,m.competition_name,
               COALESCE(t.name,'') AS team_name,
               COALESCE(op.name,'') AS opponent_name,
               CASE WHEN m.home_team_id=pm.team_id THEN 'home' ELSE 'away' END AS venue,
               pm.minutes_played,pm.goals,pm.assists,pm.shots,pm.shots_on_target,
               pm.key_passes,pm.fouls_committed,pm.fouls_suffered,
               pm.yellow_cards,pm.red_cards,pm.saves,pm.offsides
        FROM player_match_statistics pm
        JOIN players p ON p.player_id=pm.player_id
        JOIN matches m ON m.match_id=pm.match_id
        LEFT JOIN teams t ON t.team_id=pm.team_id
        LEFT JOIN teams op ON op.team_id=CASE WHEN m.home_team_id=pm.team_id THEN m.away_team_id ELSE m.home_team_id END
        WHERE m.home_goals IS NOT NULL AND m.away_goals IS NOT NULL
          AND m.kickoff_utc >= date('now','-30 months')
        ORDER BY p.name,m.kickoff_utc DESC
        """
        rows=con.execute(query).fetchall()
        players={}
        fields=["minutes_played","goals","assists","shots","shots_on_target","key_passes","fouls_committed","fouls_suffered","yellow_cards","red_cards","saves","offsides"]
        for r in rows:
            pid=str(r["player_id"])
            if pid not in players:
                players[pid]={"id":pid,"name":r["name"],"short_name":r["short_name"],"position":r["usual_position_group"],"club":r["current_team_name"],"matches":[]}
            m={k:r[k] for k in ["match_id","kickoff_utc","competition_name","team_name","opponent_name","venue"]+fields}
            players[pid]["matches"].append(m)
        out=[]
        for pl in players.values():
            ms=pl["matches"]
            # Keep recent 20 appearances for UI; calculate aggregates from all 30 months.
            totals={}
            for f in fields:
                vals=[m[f] for m in ms if m[f] is not None]
                totals[f]=sum(vals) if vals else None
                totals[f+"_avg"]=round(sum(vals)/len(vals),2) if vals else None
            pl["totals"]=totals
            pl["appearances"]=len(ms)
            pl["matches"]=ms[:20]
            out.append(pl)
        payload={"generated_at":release.get("published_at"),"source":"11footy-dataset","license":"CC BY-NC 4.0","credit":"11footy","players":out}
        OUT.parent.mkdir(parents=True,exist_ok=True)
        OUT.write_text(json.dumps(payload,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
        con.close()
        print(f"Built searchable player data: {len(out)} players, {len(rows)} player-match rows.")
if __name__=="__main__": main()
