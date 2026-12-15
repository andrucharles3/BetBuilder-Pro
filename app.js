(()=>{"use strict";
const $=s=>document.querySelector(s),state={data:null,events:[],selected:new Set(),visible:[]};
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const n=v=>v===null||v===undefined||v===""?null:Number(String(v).replace(",",".")),fmt=p=>`${(100*p).toFixed(1)}%`;
const date=s=>new Date(s).toLocaleString("da-DK",{weekday:"short",day:"2-digit",month:"short",hour:"2-digit",minute:"2-digit"});
const isFinal=e=>e.status==="final"&&n(e.home_score)!==null&&n(e.away_score)!==null;
const upcoming=e=>e.sport==="football"&&e.status!=="final"&&Date.parse(e.start)>Date.now();
function poisson(k,l){if(l<=0)return k===0?1:0;let p=Math.exp(-l);for(let i=1;i<=k;i++)p*=l/i;return p}
function dist(l,max=9){return Array.from({length:max+1},(_,k)=>poisson(k,l))}
function recent(team,before){return state.events.filter(e=>e.sport==="football"&&isFinal(e)&&e.start<before&&(e.home===team||e.away===team)).sort((a,b)=>b.start.localeCompare(a.start)).slice(0,10)}
function avg(a){return a.length?a.reduce((s,x)=>s+x,0)/a.length:null}
function vals(games,team,own,opp){return games.map(g=>n(g.home===team?g.stats?.[own]:g.stats?.[opp])).filter(Number.isFinite)}
function histTotals(games,key1,key2){return games.map(g=>{const a=n(g.stats?.[key1]),b=n(g.stats?.[key2]);return a!==null&&b!==null?a+b:null}).filter(Number.isFinite)}
function pctCount(a,fn){return a.length?a.filter(fn).length/a.length:null}
function statSection(title,items,note){return `<section class="market-section"><h4>${title}</h4><div class="distribution">${items.map(x=>`<div class="dist-row"><span>${x[0]}</span><b>${x[1]===null?"Ikke tilgængelig":fmt(x[1])}</b></div>`).join("")}</div><p class="sample-note">${note}</p></section>`}
function analyze(e){
 const hg=recent(e.home,e.start),ag=recent(e.away,e.start);
 if(hg.length<4||ag.length<4)return `<article class="analysis"><div class="analysis-head"><div><h3>${esc(e.home)} – ${esc(e.away)}</h3><small>${esc(e.league)} · ${date(e.start)}</small></div></div><div class="analysis-body"><p class="warning">Utilstrækkelig historik: ${hg.length} kampe for hjemmeholdet og ${ag.length} for udeholdet. Mindst 4 kræves til en foreløbig målmodel.</p></div></article>`;
 const hGF=avg(hg.map(g=>n(g.home===e.home?g.home_score:g.away_score)).filter(Number.isFinite));
 const hGA=avg(hg.map(g=>n(g.home===e.home?g.away_score:g.home_score)).filter(Number.isFinite));
 const aGF=avg(ag.map(g=>n(g.home===e.away?g.home_score:g.away_score)).filter(Number.isFinite));
 const aGA=avg(ag.map(g=>n(g.home===e.away?g.away_score:g.home_score)).filter(Number.isFinite));
 const leagueAvg=2.65,homeL=Math.max(.15,Math.min(4,((hGF||1.2)+(aGA||1.2))/2*1.08)),awayL=Math.max(.15,Math.min(4,((aGF||1.1)+(hGA||1.2))/2*.94));
 const hd=dist(homeL,10),ad=dist(awayL,10);let pH=0,pD=0,pA=0;
 for(let i=0;i<hd.length;i++)for(let j=0;j<ad.length;j++){if(i>j)pH+=hd[i]*ad[j];else if(i===j)pD+=hd[i]*ad[j];else pA+=hd[i]*ad[j]}
 const totalL=homeL+awayL,td=dist(totalL,12);
 const goals=[[ "Over 0,5 mål",1-td[0]],["Over 1,5 mål",1-td.slice(0,2).reduce((a,b)=>a+b,0)],["Over 2,5 mål",1-td.slice(0,3).reduce((a,b)=>a+b,0)],["Over 3,5 mål",1-td.slice(0,4).reduce((a,b)=>a+b,0)],["Under 2,5 mål",td.slice(0,3).reduce((a,b)=>a+b,0)],["Begge hold scorer",1-(Math.exp(-homeL)+Math.exp(-awayL)-Math.exp(-totalL))]];
 const corners=histTotals([...hg,...ag],"home_corners","away_corners");
 const cards=histTotals([...hg,...ag],"home_yellow","away_yellow");
 const lines=[7.5,8.5,9.5,10.5];
 const cornerItems=lines.map(x=>[`Over ${String(x).replace(".",",")} hjørnespark`,pctCount(corners,v=>v>x)]);
 const cardItems=[2.5,3.5,4.5,5.5].map(x=>[`Over ${String(x).replace(".",",")} gule kort`,pctCount(cards,v=>v>x)]);
 const xgNote=`Forventede mål: ${homeL.toFixed(2)} – ${awayL.toFixed(2)}. Baseret på seneste ${hg.length} og ${ag.length} kampe.`;
 const cornersNote=corners.length?`Empirisk fordeling fra ${corners.length} holdkampe med registrerede hjørnespark.`:"Kilden har ikke leveret hjørnestatistik i tilstrækkeligt antal kampe.";
 const cardsNote=cards.length?`Empirisk fordeling fra ${cards.length} holdkampe med registrerede gule kort.`:"Kilden har ikke leveret kortstatistik i tilstrækkeligt antal kampe.";
 return `<article class="analysis"><div class="analysis-head"><div><h3>${esc(e.home)} – ${esc(e.away)}</h3><small>${esc(e.league)} · ${date(e.start)}</small></div><span class="tag">${hg.length}+${ag.length} historikkampe</span></div><div class="analysis-body"><section class="market-section"><h4>1X2 · MODELCHANCE</h4><div class="prob-grid">${[["Hjemmesejr",pH],["Uafgjort",pD],["Udebanesejr",pA]].map(x=>`<div class="prob"><small>${x[0]}</small><b>${fmt(x[1])}</b><div class="bar"><i style="width:${x[1]*100}%"></i></div></div>`).join("")}</div><p class="sample-note">Poisson-estimat ud fra seneste målscore og mål imod. Hjemmefaktor indregnet.</p></section>${statSection("MÅL · POISSON-FORDELING",goals,xgNote)}${statSection("HJØRNESPARK · HISTORISK FREKVENS",cornerItems,cornersNote)}${statSection("GULE KORT · HISTORISK FREKVENS",cardItems,cardsNote)}<p class="warning">Datakvalitet: målmodellen er et foreløbigt estimat og ikke kalibreret. Hjørne- og kortprocenter vises kun ved tilgængelige observationer. Procenter er ikke garantier.</p></div></article>`;
}
function renderMatches(){
 const d=$("#date-filter").value,league=$("#league-filter").value,q=$("#team-search").value.trim().toLowerCase(),now=new Date();
 const end=d==="today"?new Date(now.getFullYear(),now.getMonth(),now.getDate()+1):d==="tomorrow"?new Date(now.getFullYear(),now.getMonth(),now.getDate()+2):new Date(Date.now()+Number(d)*864e5);
 const start=d==="tomorrow"?new Date(now.getFullYear(),now.getMonth(),now.getDate()+1):d==="today"?new Date(now.getFullYear(),now.getMonth(),now.getDate()):now;
 state.visible=state.events.filter(e=>upcoming(e)&&new Date(e.start)>=start&&new Date(e.start)<end&&(league==="all"||e.league===league)&&(!q||`${e.home} ${e.away}`.toLowerCase().includes(q))).sort((a,b)=>a.start.localeCompare(b.start));
 $("#match-count").textContent=`${state.visible.length} kampe`;
 $("#matches").innerHTML=state.visible.length?state.visible.map(e=>`<label class="match-row"><input type="checkbox" data-event="${esc(e.id)}" ${state.selected.has(e.id)?"checked":""}><span class="match-main"><b>${esc(e.home)} – ${esc(e.away)}</b><small>${esc(e.league||"Turnering")}</small></span><span class="match-meta">${date(e.start)}</span></label>`).join(""):'<div class="empty">Ingen kampe i det valgte datointerval.</div>';
 document.querySelectorAll("[data-event]").forEach(c=>c.onchange=()=>{c.checked?state.selected.add(c.dataset.event):state.selected.delete(c.dataset.event)});
}
async function load(){try{const r=await fetch("./data/data.json?v="+Date.now());if(!r.ok)throw Error("data/data.json mangler");state.data=await r.json();state.events=state.data.events||[];$("#data-status").textContent="Data indlæst";$("#updated").textContent=state.data.generated_at?new Date(state.data.generated_at).toLocaleString("da-DK"):"Ukendt";const catalog=state.data.league_catalog||[];const leagues=[...new Set([...catalog.map(x=>x.name),...state.events.filter(upcoming).map(e=>e.league).filter(Boolean)])].sort((a,b)=>a.localeCompare(b,"da"));$("#league-filter").innerHTML='<option value="all">Alle turneringer</option>'+leagues.map(l=>`<option value="${esc(l)}">${esc(l)}</option>`).join("");renderMatches()}catch(err){$("#data-status").textContent="Data mangler";$("#matches").innerHTML=`<div class="empty">Kunne ikke hente datafilen: ${esc(err.message)}. Kør GitHub Actions-workflowet.</div>`}}


// TEAM INTELLIGENCE: team averages from actual finished match records.
const teamSearchInput=$("#team-search-profile"),teamSuggestions=$("#team-suggestions"),teamProfile=$("#team-profile");
function teamMetric(games,team,homeKey,awayKey){
 const vals=games.map(g=>{const key=g.home===team?homeKey:awayKey;const v=Number(g.stats?.[key]);return g.stats?.[key]!==null&&g.stats?.[key]!==undefined&&g.stats?.[key]!==""&&Number.isFinite(v)?v:null}).filter(v=>v!==null);
 return {avg:vals.length?vals.reduce((a,b)=>a+b,0)/vals.length:null,n:vals.length};
}
function teamGoals(games,team,forTeam=true){
 const vals=games.map(g=>{const isHome=g.home===team;const raw=forTeam?(isHome?g.home_score:g.away_score):(isHome?g.away_score:g.home_score);const v=Number(raw);return raw!==null&&raw!==undefined&&raw!==""&&Number.isFinite(v)?v:null}).filter(v=>v!==null);
 return {avg:vals.length?vals.reduce((a,b)=>a+b,0)/vals.length:null,n:vals.length};
}
function teamStatCard(label,v,suffix=""){
 return `<div class="player-stat"><small>${label}</small><b>${v.avg===null?"—":v.avg.toFixed(2)+suffix}</b><span>${v.n} kampe med data</span></div>`;
}
function showTeam(team){
 const games=state.events.filter(e=>e.sport==="football"&&isFinal(e)&&(e.home===team||e.away===team)).sort((a,b)=>b.start.localeCompare(a.start));
 const count=Math.min(10,games.length), recentGames=games.slice(0,count);
 if(!recentGames.length){teamProfile.innerHTML=`<div class="empty">Der er ingen afsluttede kampe med registrerede resultater for ${esc(team)} i den hentede periode.</div>`;return;}
 const metrics=[
 ["Mål scoret",teamGoals(recentGames,team,true)],["Mål imod",teamGoals(recentGames,team,false)],
 ["Hjørnespark for",teamMetric(recentGames,team,"home_corners","away_corners")],["Hjørnespark imod",teamMetric(recentGames,team,"away_corners","home_corners")],
 ["Skud",teamMetric(recentGames,team,"home_shots","away_shots")],["Skud på mål",teamMetric(recentGames,team,"home_shots_on_target","away_shots_on_target")],
 ["Gule kort",teamMetric(recentGames,team,"home_yellow","away_yellow")],["Røde kort",teamMetric(recentGames,team,"home_red","away_red")],
 ["Tacklinger",teamMetric(recentGames,team,"home_tackles","away_tackles")]
 ];
 const rows=recentGames.map(g=>{const home=g.home===team,own=home?g.home_score:g.away_score,opp=home?g.away_score:g.home_score;const ownC=home?g.stats?.home_corners:g.stats?.away_corners,oppC=home?g.stats?.away_corners:g.stats?.home_corners;const ownY=home?g.stats?.home_yellow:g.stats?.away_yellow;return `<tr><td>${new Date(g.start).toLocaleDateString("da-DK")}</td><td>${esc(g.home)} – ${esc(g.away)}</td><td>${own??"—"}–${opp??"—"}</td><td>${ownC??"—"}–${oppC??"—"}</td><td>${ownY??"—"}</td><td>${esc(g.league||"—")}</td></tr>`}).join("");
 teamProfile.innerHTML=`<div class="player-profile-head"><div><h3>${esc(team)}</h3><p>Gennemsnit fra seneste ${count} afsluttede kampe i datagrundlaget</p></div><span class="tag">${games.length} kampe fundet</span></div><div class="player-stats-grid">${metrics.map(m=>teamStatCard(m[0],m[1])).join("")}</div><h4 class="table-title">SENESTE KAMPE</h4><div class="table-wrap"><table class="player-table"><thead><tr><th>Dato</th><th>Kamp</th><th>Resultat</th><th>Hjørne for–imod</th><th>Eget gult kort-tal</th><th>Turnering</th></tr></thead><tbody>${rows}</tbody></table></div><p class="sample-note">Tallene i oversigten er gennemsnit pr. kamp, hvor datakilden har leveret værdier. For hjørnespark og øvrige kampstatistikker er stikprøven derfor muligvis mindre end ${count}.</p>`;
}
function renderTeamSuggestions(){
 if(!teamSearchInput||!teamSuggestions)return;
 const q=teamSearchInput.value.trim().toLocaleLowerCase("da");
 if(q.length<2){teamSuggestions.innerHTML="";return;}
 const names=[...new Set(state.events.filter(e=>e.sport==="football").flatMap(e=>[e.home,e.away]).filter(Boolean))];
 const found=names.filter(x=>x.toLocaleLowerCase("da").includes(q)).sort((a,b)=>a.localeCompare(b,"da")).slice(0,12);
 teamSuggestions.innerHTML=found.length?found.map(name=>`<button class="suggestion" data-team="${esc(name)}"><b>${esc(name)}</b><small>Vis holdets kampgennemsnit</small></button>`).join(""):'<div class="empty">Ingen hold fundet i det hentede kampprogram.</div>';
 teamSuggestions.querySelectorAll("[data-team]").forEach(b=>b.onclick=()=>{teamSearchInput.value=b.dataset.team;showTeam(b.dataset.team);teamSuggestions.innerHTML=""});
}
if(teamSearchInput){teamSearchInput.addEventListener("input",renderTeamSuggestions);teamSearchInput.addEventListener("keydown",e=>{if(e.key==="Enter"){const first=teamSuggestions.querySelector("[data-team]");if(first)first.click()}});document.addEventListener("click",e=>{if(!teamSuggestions.contains(e.target)&&e.target!==teamSearchInput)teamSuggestions.innerHTML=""});}

// PLAYER INTELLIGENCE: searchable player profiles built from the 11footy match-level dataset.
let playerData=[], deferredInstallPrompt=null, selectedPlayer=null;
const playerSearch=$("#player-search"), playerSuggestions=$("#player-suggestions"), playerProfile=$("#player-profile");
function pctLabel(a,fn){return a.length?`${(100*a.filter(fn).length/a.length).toFixed(1)}%`:"—"}
function renderPlayerSuggestions(){
 if(!playerSearch||!playerSuggestions)return;
 const q=playerSearch.value.trim().toLocaleLowerCase("da");
 if(q.length<2){playerSuggestions.innerHTML="";return}
 const found=playerData.filter(p=>`${p.name} ${p.club||""}`.toLocaleLowerCase("da").includes(q)).slice(0,10);
 playerSuggestions.innerHTML=found.length?found.map(p=>`<button class="suggestion" data-player="${esc(p.id)}"><b>${esc(p.name)}</b><small>${esc(p.club||"Klub ikke registreret")} · ${esc(p.position||"Position ukendt")}</small></button>`).join(""):'<div class="empty">Ingen spiller fundet i den tilgængelige spillerdatabase.</div>';
 playerSuggestions.querySelectorAll("[data-player]").forEach(b=>b.onclick=()=>{const p=playerData.find(x=>x.id===b.dataset.player);if(p)showPlayer(p);playerSuggestions.innerHTML="";playerSearch.value=p?.name||""});
}
function showPlayer(p){
 selectedPlayer=p;
 const ms=p.matches||[], recent=ms.slice(0,10), t=p.totals||{};
 const metric=(label,key)=>`<div class="player-stat"><small>${label}</small><b>${t[key]??"—"}</b><span>Snit ${t[key+"_avg"]??"—"} pr. kamp</span></div>`;
 const sot=recent.map(m=>Number(m.shots_on_target)).filter(Number.isFinite);
 const cards=recent.map(m=>Number(m.yellow_cards)).filter(Number.isFinite);
 const rows=recent.map(m=>`<tr><td>${m.kickoff_utc?new Date(m.kickoff_utc).toLocaleDateString("da-DK"):"—"}</td><td>${esc(m.team_name)} – ${esc(m.opponent_name)}</td><td>${m.minutes_played??"—"}'</td><td>${m.goals??"—"}</td><td>${m.assists??"—"}</td><td>${m.shots??"—"}</td><td>${m.shots_on_target??"—"}</td><td>${m.yellow_cards??"—"}</td></tr>`).join("");
 playerProfile.innerHTML=`<div class="player-profile-head"><div><h3>${esc(p.name)}</h3><p>${esc(p.club||"Klub ikke registreret")} · ${esc(p.position||"Position ukendt")}</p></div><span class="tag">${p.appearances} registrerede kampe</span></div><div class="player-stats-grid">${metric("Mål","goals")}${metric("Assists","assists")}${metric("Skud","shots")}${metric("Skud på mål","shots_on_target")}${metric("Minutter","minutes_played")}${metric("Nøgleafleveringer","key_passes")}${metric("Gule kort","yellow_cards")}${metric("Røde kort","red_cards")}</div><section class="market-section"><h4>HISTORISK TRÆFSIKKERHED · SENESTE KAMPE</h4><div class="prob-grid"><div class="prob"><small>1+ skud på mål</small><b>${pctLabel(sot,v=>v>=1)}</b><span class="sample-note">${sot.length} kampe med registreret data</span></div><div class="prob"><small>2+ skud på mål</small><b>${pctLabel(sot,v=>v>=2)}</b><span class="sample-note">${sot.length} kampe med registreret data</span></div><div class="prob"><small>1+ gult kort</small><b>${pctLabel(cards,v=>v>=1)}</b><span class="sample-note">${cards.length} kampe med registreret data</span></div></div><p class="sample-note">Historiske frekvenser – ikke forudsigelser. Kun kampe med en registreret værdi indgår.</p></section><h4 class="table-title">SENESTE KAMPE</h4><div class="table-wrap"><table class="player-table"><thead><tr><th>Dato</th><th>Kamp</th><th>Min.</th><th>Mål</th><th>Ast.</th><th>Skud</th><th>På mål</th><th>Gule</th></tr></thead><tbody>${rows||'<tr><td colspan="8">Ingen kampdata</td></tr>'}</tbody></table></div>`;
}
async function loadPlayers(){
 try{const r=await fetch("./data/players.json?v="+Date.now());if(!r.ok)throw Error("Spillerdata er ikke bygget endnu");const d=await r.json();playerData=d.players||[];$("#player-source").textContent=`11footy · ${playerData.length.toLocaleString("da-DK")} spillere`;if(!playerData.length)throw Error("Ingen spillere i datafilen");}
 catch(e){$("#player-source").textContent="Spillerdata mangler";playerProfile.innerHTML=`<div class="empty">Kunne ikke hente spillerdata. Kontrollér GitHub Actions-trinnet “Build player statistics”.</div>`;}
}
if(playerSearch){playerSearch.addEventListener("input",renderPlayerSuggestions);playerSearch.addEventListener("keydown",e=>{if(e.key==="Enter"){const first=playerSuggestions.querySelector("[data-player]");if(first)first.click()}});document.addEventListener("click",e=>{if(!playerSuggestions.contains(e.target)&&e.target!==playerSearch)playerSuggestions.innerHTML=""});}
window.addEventListener("beforeinstallprompt",e=>{e.preventDefault();deferredInstallPrompt=e;const b=$("#install-app");if(b)b.hidden=false;});
const installButton=$("#install-app");
if(installButton)installButton.addEventListener("click",async()=>{if(!deferredInstallPrompt)return;deferredInstallPrompt.prompt();await deferredInstallPrompt.userChoice;deferredInstallPrompt=null;installButton.hidden=true;});
const iosButton=$("#ios-help"),iosHelp=$("#install-help");
if(iosButton)iosButton.addEventListener("click",()=>{iosHelp.hidden=!iosHelp.hidden;iosHelp.innerHTML=iosHelp.hidden?"":"<b>Installér på iPhone/iPad</b><ol><li>Åbn Sports Builder Pro i Safari.</li><li>Tryk på Del-knappen (firkant med pil op).</li><li>Vælg “Føj til hjemmeskærm”.</li><li>Tryk “Tilføj”.</li></ol><small>Brug Safari – installation via andre iPhone-browsere understøttes ikke på samme måde.</small>";});

$("#refresh").onclick=load;["date-filter","league-filter","team-search"].forEach(id=>$("#"+id).addEventListener(id==="team-search"?"input":"change",renderMatches));
$("#select-visible").onclick=()=>{state.visible.forEach(e=>state.selected.add(e.id));renderMatches()};
$("#clear-selection").onclick=()=>{state.selected.clear();renderMatches();$("#analyses").innerHTML='<div class="empty">Vælg kampe for at se analyse.</div>';$("#analysis-count").textContent="Ingen kampe valgt"};
$("#analyze").onclick=()=>{const chosen=state.events.filter(e=>state.selected.has(e.id));$("#analysis-count").textContent=`${chosen.length} kampe analyseret`;$("#analyses").innerHTML=chosen.length?chosen.sort((a,b)=>a.start.localeCompare(b.start)).map(analyze).join(""):'<div class="empty">Vælg mindst én kamp først.</div>';$("#analyses").scrollIntoView({behavior:"smooth",block:"start"})};
load();loadPlayers();
if("serviceWorker" in navigator)window.addEventListener("load",()=>navigator.serviceWorker.register("./service-worker.js").catch(()=>{}));
})();