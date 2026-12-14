(() => {
"use strict";
const $=s=>document.querySelector(s);
const DATA_URL="./data/data.json";
const ODDS_KEY="sports-builder-pro-manual-odds-v1";
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const dateFmt=s=>{const d=new Date(s);return Number.isNaN(+d)?"Dato ukendt":d.toLocaleString("da-DK",{weekday:"short",day:"2-digit",month:"short",hour:"2-digit",minute:"2-digit"});};
const num=v=>v===null||v===undefined||v===""||!Number.isFinite(Number(v))?null:Number(v);
const state={data:null,events:[],fixtures:[],candidates:[],filter:"all",odds:loadOdds(),coupon:[]};
function loadOdds(){try{return JSON.parse(localStorage.getItem(ODDS_KEY)||"{}")}catch{return {}}}
function saveOdds(){try{localStorage.setItem(ODDS_KEY,JSON.stringify(state.odds))}catch{}}
function stat(e,k){return num(e?.stats?.[k]??e?.[k])}
function isFinal(e){return e.status==="final"&&num(e.home_score)!==null&&num(e.away_score)!==null}
function isUpcoming(e){const t=Date.parse(e.start);return Number.isFinite(t)&&t>Date.now()&&t<Date.now()+Number($("#period").value)*864e5}
function recent(team,before,n=10){return state.events.filter(e=>e.sport==="football"&&isFinal(e)&&e.start<before&&(e.home===team||e.away===team)).sort((a,b)=>b.start.localeCompare(a.start)).slice(0,n)}
function teamValue(e,team,homeKey,awayKey){return stat(e,e.home===team?homeKey:awayKey)}
function sampleForTeam(games,team,homeKey,awayKey){return games.map(g=>teamValue(g,team,homeKey,awayKey)).filter(v=>v!==null)}
function avg(a){return a.length?a.reduce((s,x)=>s+x,0)/a.length:null}
function hit(values,fn){if(!values.length)return null;return values.filter(fn).length/values.length}
function shrink(hitRate,n){if(hitRate===null)return null;return (hitRate*n+0.5*4)/(n+4)}
function fmtPct(p){return `${(100*p).toFixed(1)}%`}
function market(id,category,label,selection,values,condition,context,source){
 const n=values.length;if(n<Number($("#minsamples").value))return null;
 const raw=hit(values,condition),p=shrink(raw,n);
 if(p===null)return null;
 return {id,category,label,selection,p,raw,n,avg:avg(values),context,source,confidence:Math.min(1,n/10)};
}
function buildMarkets(fixture){
 const home=fixture.home,away=fixture.away,before=fixture.start,n=10;
 const hg=recent(home,before,n),ag=recent(away,before,n);
 if(hg.length<Number($("#minsamples").value)||ag.length<Number($("#minsamples").value))return [];
 const candidates=[];
 const hGoals=hg.map(g=>num(g.home===home?g.home_score:g.away_score)).filter(v=>v!==null);
 const aGoals=ag.map(g=>num(g.home===away?g.home_score:g.away_score)).filter(v=>v!==null);
 const hConceded=hg.map(g=>num(g.home===home?g.away_score:g.home_score)).filter(v=>v!==null);
 const aConceded=ag.map(g=>num(g.home===away?g.away_score:g.home_score)).filter(v=>v!==null);
 const homeMatchTotals=hg.map(g=>num(g.home_score)+num(g.away_score)).filter(Number.isFinite);
 const awayMatchTotals=ag.map(g=>num(g.home_score)+num(g.away_score)).filter(Number.isFinite);
 const totalGoals=[...homeMatchTotals,...awayMatchTotals];
 const add=(m)=>{if(m)candidates.push({...m,id:`${fixture.id||fixture.start+"-"+fixture.home+"-"+fixture.away}__${m.id}`,fixture});};
 add(market("goals_o15","goals","Over 1,5 mål","Over 1,5",totalGoals,x=>x>=2,`Holdenes seneste ${homeMatchTotals.length} og ${awayMatchTotals.length} afsluttede kampe.`, "Kampresultater"));
 add(market("goals_o25","goals","Over 2,5 mål","Over 2,5",totalGoals,x=>x>=3,`Samlet mål i ${totalGoals.length} seneste holdkampe.`, "Kampresultater"));
 add(market("goals_u45","goals","Under 4,5 mål","Under 4,5",totalGoals,x=>x<=4,`Samlet mål i ${totalGoals.length} seneste holdkampe.`, "Kampresultater"));
 add(market("home_goal_o05","goals",`${home} over 0,5 holdmål`,"Hjemmehold over 0,5",hGoals,x=>x>=1,`${home}: ${hGoals.length} kampe, mål scoret pr. kamp ${avg(hGoals)?.toFixed(2)??"—"}.`, "Kampresultater"));
 add(market("away_goal_o05","goals",`${away} over 0,5 holdmål`,"Udehold over 0,5",aGoals,x=>x>=1,`${away}: ${aGoals.length} kampe, mål scoret pr. kamp ${avg(aGoals)?.toFixed(2)??"—"}.`, "Kampresultater"));
 const cornerValues=[["home_corners","away_corners"],["away_corners","home_corners"]];
 const hCorners=sampleForTeam(hg,home,"home_corners","away_corners"),aCorners=sampleForTeam(ag,away,"home_corners","away_corners");
 const hAgainst=sampleForTeam(hg,home,"away_corners","home_corners"),aAgainst=sampleForTeam(ag,away,"away_corners","home_corners");
 const cornerTotals=[...hg.map(g=>{const x=stat(g,"home_corners"),y=stat(g,"away_corners");return x!==null&&y!==null?x+y:null}),...ag.map(g=>{const x=stat(g,"home_corners"),y=stat(g,"away_corners");return x!==null&&y!==null?x+y:null})].filter(x=>x!==null);
 add(market("corners_o75","corners","Over 7,5 hjørnespark","Over 7,5",cornerTotals,x=>x>=8,`Hjørnespark registreret i ${cornerTotals.length} kampe. Gns. ${avg(cornerTotals)?.toFixed(2)??"—"}.`, "Kampstatistikker"));
 add(market("corners_o85","corners","Over 8,5 hjørnespark","Over 8,5",cornerTotals,x=>x>=9,`Hjørnespark registreret i ${cornerTotals.length} kampe. Gns. ${avg(cornerTotals)?.toFixed(2)??"—"}.`, "Kampstatistikker"));
 add(market("home_corners_o35","corners",`${home} over 3,5 hjørnespark`,"Hjemmehold over 3,5",hCorners,x=>x>=4,`${home}: gennemsnit ${avg(hCorners)?.toFixed(2)??"—"} hjørnespark i ${hCorners.length} kampe.`, "Kampstatistikker"));
 add(market("away_corners_o35","corners",`${away} over 3,5 hjørnespark`,"Udehold over 3,5",aCorners,x=>x>=4,`${away}: gennemsnit ${avg(aCorners)?.toFixed(2)??"—"} hjørnespark i ${aCorners.length} kampe.`, "Kampstatistikker"));
 const cards=[...hg.map(g=>{const x=stat(g,"home_yellow"),y=stat(g,"away_yellow");return x!==null&&y!==null?x+y:null}),...ag.map(g=>{const x=stat(g,"home_yellow"),y=stat(g,"away_yellow");return x!==null&&y!==null?x+y:null})].filter(x=>x!==null);
 add(market("cards_o25","cards","Over 2,5 gule kort","Over 2,5",cards,x=>x>=3,`Gule kort registreret i ${cards.length} kampe. Gns. ${avg(cards)?.toFixed(2)??"—"}.`, "Kampstatistikker"));
 add(market("cards_o35","cards","Over 3,5 gule kort","Over 3,5",cards,x=>x>=4,`Gule kort registreret i ${cards.length} kampe. Gns. ${avg(cards)?.toFixed(2)??"—"}.`, "Kampstatistikker"));
 return candidates;
}
function scan(){
 if(!state.data)return;
 state.fixtures=state.events.filter(e=>e.sport==="football"&&isUpcoming(e)).sort((a,b)=>a.start.localeCompare(b.start));
 state.candidates=state.fixtures.flatMap(buildMarkets).sort((a,b)=>b.p*b.confidence-a.p*a.confidence);
 $("#event-count").textContent=state.fixtures.length;
 $("#analysed-count").textContent=state.fixtures.filter(f=>recent(f.home,f.start,10).length>=Number($("#minsamples").value)&&recent(f.away,f.start,10).length>=Number($("#minsamples").value)).length;
 $("#candidate-count").textContent=state.candidates.length;
 const statN=state.candidates.filter(x=>x.category!=="goals").length;
 $("#coverage-count").textContent=statN?`${statN} stat-markeder`:"Mål kun";
 $("#match-count").textContent=`${state.fixtures.length} kampe`;
 renderCandidates();renderMatches();
 $("#coupon-status").textContent=`${state.candidates.length} markeder analyseret`;
}
function oddsValue(c){return num(state.odds[c.id])}
function renderCandidates(){
 const filter=state.filter;
 const list=state.candidates.filter(c=>filter==="all"||c.category===filter);
 if(!list.length){$("#candidates").innerHTML='<div class="empty">Ingen markeder med tilstrækkelig historik og datadækning i den valgte periode.</div>';return}
 $("#candidates").innerHTML=list.map(c=>{
  const odds=state.odds[c.id]??"";
  const grade=c.n>=10&&c.p>=.75?"Stærkere datagrundlag":c.n>=7?"Middel datagrundlag":"Begrænset stikprøve";
  return `<article class="candidate">
   <div class="candidate-main"><div class="candidate-meta"><span>${esc(c.fixture.league||"Turnering")}</span><span>${dateFmt(c.fixture.start)}</span></div>
   <h3>${esc(c.fixture.home)} – ${esc(c.fixture.away)}</h3>
   <div class="market-name">${esc(c.label)}</div>
   <div class="candidate-stats"><span><b>${fmtPct(c.p)}</b><small>Modelchance</small></span><span><b>${c.n}</b><small>Observationer</small></span><span><b>${c.avg.toFixed(2)}</b><small>Gennemsnit</small></span><span><b>${fmtPct(c.raw)}</b><small>Rå hit rate</small></span></div>
   <p class="reason">${esc(c.context)} ${esc(grade)}. Kilde: ${esc(c.source)}. Estimatet er historisk og ikke en garanti.</p></div>
   <div class="candidate-side"><label>Dit odds<input class="odds-input" type="number" min="1.01" max="1000" step="0.01" placeholder="fx 1,35" data-odds="${esc(c.id)}" value="${esc(odds)}"></label><small>${odds&&Number(odds)>1?(Number(odds)*c.p).toFixed(2)+" modelværdi-indeks":"Indtast manuelt"}</small><button class="secondary analysis-btn" data-analysis="${esc(c.id)}">Analyse</button></div>
  </article>`;
 }).join("");
 document.querySelectorAll("[data-odds]").forEach(el=>el.addEventListener("change",()=>{const v=el.value.trim().replace(",",".");if(v===""||!Number.isFinite(Number(v))||Number(v)<=1){delete state.odds[el.dataset.odds]}else state.odds[el.dataset.odds]=Number(v);saveOdds();}));
 document.querySelectorAll("[data-analysis]").forEach(b=>b.onclick=()=>openAnalysis(b.dataset.analysis));
}
function openAnalysis(id){
 const c=state.candidates.find(x=>x.id===id);if(!c)return;
 const fixture=c.fixture,homeGames=recent(fixture.home,fixture.start,10),awayGames=recent(fixture.away,fixture.start,10);
 const detail=[...homeGames,...awayGames].sort((a,b)=>b.start.localeCompare(a.start)).slice(0,12).map(g=>`<div class="history-row"><span>${dateFmt(g.start)} · ${esc(g.home)} – ${esc(g.away)}</span><b>${g.home_score}–${g.away_score}</b></div>`).join("");
 const odds=oddsValue(c),fair=1/c.p;
 const html=`<div class="analysis-modal" role="dialog" aria-modal="true"><div class="modal-card"><button class="modal-close" id="close-modal">×</button><p class="eyebrow">DETALJERET KAMPANALYSE</p><h2>${esc(fixture.home)} – ${esc(fixture.away)}</h2><p class="muted">${esc(fixture.league||"Turnering")} · ${dateFmt(fixture.start)}</p><div class="analysis-kpis"><div><small>Modelchance</small><b>${fmtPct(c.p)}</b></div><div><small>Rå historisk hit rate</small><b>${fmtPct(c.raw)}</b></div><div><small>Observationer</small><b>${c.n}</b></div><div><small>Fair modelodds</small><b>${fair.toFixed(2)}</b></div></div><h3>${esc(c.label)}</h3><p>${esc(c.context)}</p><p>Modellen anvender en let Bayesian udjævning mod 50 % for at undgå, at små stikprøver fremstår mere sikre, end de er. Estimatet er baseret på ${c.n} registrerede observationer fra kampdata. Den konkrete kamp kan afvige markant fra historikken.</p><h3>Seneste kampe i datagrundlaget</h3>${detail||'<p>Ingen matchhistorik til visning.</p>'}<div class="modal-foot">${odds?`Dit indtastede odds: <b>${odds.toFixed(2)}</b> · Modelchance × odds: <b>${(odds*c.p).toFixed(2)}</b>`:"Du har ikke indtastet odds på dette marked."}</div><button class="primary" id="modal-done">Luk analyse</button></div></div>`;
 document.body.insertAdjacentHTML("beforeend",html);
 $("#close-modal").onclick=$("#modal-done").onclick=()=>document.querySelector(".analysis-modal")?.remove();
}
function chooseCoupon(){
 const minP=Number($("#minprob").value),target=Number($("#target").value);
 const lower=target===8?8:target===9?8:target-1,upper=target===8?9:target===9?10:target+1;
 const pool=state.candidates.filter(c=>c.p>=minP&&oddsValue(c)>=1.01).sort((a,b)=>(b.p*b.confidence)-(a.p*a.confidence)).slice(0,45);
 let best=null,visited=0;
 function dfs(start,legs,product,usedFixtures,score){
  if(++visited>250000)return;
  if(product>=lower&&product<=upper){
   const adjusted=score*Math.pow(.94,Math.max(0,legs.length-1));
   if(!best||adjusted>best.score)best={legs:[...legs],product,score:adjusted};
   return;
  }
  if(product>upper||legs.length>=10)return;
  for(let i=start;i<pool.length;i++){
   const c=pool[i],eventKey=String(c.fixture.id||c.fixture.start+c.fixture.home+c.fixture.away);
   if(usedFixtures.has(eventKey))continue;
   const o=oddsValue(c);if(!o||product*o>upper*1.25)continue;
   usedFixtures.add(eventKey);legs.push(c);
   dfs(i+1,legs,product*o,usedFixtures,score*c.p*c.confidence);
   legs.pop();usedFixtures.delete(eventKey);
  }
 }
 dfs(0,[],1,new Set(),1);
 return best;
}
function renderCoupon(){
 const best=chooseCoupon();
 if(!best){$("#coupon").innerHTML='<div class="empty">Der kunne ikke sammensættes en kupon i måloddsintervallet. Indtast odds på flere stærke ben, eller sænk minimum modelchance. Systemet vil ikke tilføje svage valg for at nå målet.</div>';$("#coupon-status").textContent="Ingen kombination";return}
 const p=best.legs.reduce((s,c)=>s*c.p,1),adj=p*Math.pow(.94,Math.max(0,best.legs.length-1));
 $("#coupon-status").textContent=`Samlet odds ${best.product.toFixed(2)}`;
 $("#coupon").innerHTML=`<div class="coupon-card"><div class="coupon-head"><b>${best.legs.length} udvalgte ben</b><span class="pill">BALANCERET</span></div>${best.legs.map((c,i)=>`<div class="coupon-leg"><div><b>${esc(c.fixture.home)} – ${esc(c.fixture.away)}</b><small>${esc(c.fixture.league||"Turnering")} · ${dateFmt(c.fixture.start)}</small><p>${esc(c.label)} · ${Number(oddsValue(c)).toFixed(2)} odds</p><small>${fmtPct(c.p)} modelchance · ${c.n} observationer</small></div><strong>${Number(oddsValue(c)).toFixed(2)}</strong></div>`).join("")}<div class="coupon-total"><div><small>Samlet manuelt indtastet odds</small><b>${best.product.toFixed(2)}</b></div><div><small>Forenklet modelchance*</small><b>${fmtPct(p)}</b></div><div><small>Forsigtigt justeret estimat*</small><b>${fmtPct(adj)}</b></div></div><button class="secondary" id="copy-coupon">Kopiér kuponoversigt</button></div><p class="micro">*Ben fra forskellige kampe er stadig ikke nødvendigvis uafhængige. Den justerede chance er en forsigtig intern friktion, ikke en valideret sandsynlighedsmodel. Samlet odds er beregnet af de odds, du selv har indtastet.</p>`;
 $("#copy-coupon").onclick=()=>{const text=best.legs.map(c=>`${c.fixture.home} – ${c.fixture.away}: ${c.label} @ ${Number(oddsValue(c)).toFixed(2)}`).join("\n")+`\nSamlet odds: ${best.product.toFixed(2)}`;navigator.clipboard?.writeText(text).then(()=>alert("Kuponoversigt kopieret."),()=>alert(text));};
 state.coupon=best.legs;
}
function renderMatches(){
 if(!state.fixtures.length){$("#matches").innerHTML='<div class="empty">Ingen kommende kampe i den valgte periode.</div>';return}
 $("#matches").innerHTML=state.fixtures.slice(0,100).map(f=>{
  const markets=state.candidates.filter(c=>c.fixture===f).length;
  return `<article class="match"><div class="match-top"><span>${esc(f.league||"Turnering")}</span><span>${dateFmt(f.start)}</span></div><div class="match-teams">${esc(f.home)} <span class="vs">vs.</span> ${esc(f.away)}</div><div class="match-bottom"><span>${markets?`${markets} statistiske markeder fundet`:"Utilstrækkelige data"}</span><span>${markets?"Analyse tilgængelig":"Mangler historik/statistik"}</span></div></article>`;
 }).join("");
}
async function loadData(){
 $("#data-status").textContent="Henter lokalt datasæt…";
 try{
  const res=await fetch(DATA_URL+"?v="+Date.now());if(!res.ok)throw new Error(`HTTP ${res.status}`);
  state.data=await res.json();state.events=state.data.events||[];
  const d=state.data.generated_at?new Date(state.data.generated_at):null;
  $("#updated").textContent=d&&!Number.isNaN(+d)?d.toLocaleString("da-DK"):"Ukendt";
  const src=Object.entries(state.data.sources||{}).filter(([,v])=>v?.ok).map(([k])=>k);
  $("#source-status").textContent=src.length?`Kilder OK: ${src.join(", ")}`:"Kildestatus ikke oplyst";
  $("#data-status").textContent="Data indlæst";
  scan();
 }catch(e){
  $("#data-status").textContent="Data mangler";
  $("#updated").textContent="Afventer data";
  $("#matches").innerHTML=`<div class="empty">Datafilen data/data.json kunne ikke indlæses. Kør GitHub Actions-workflowet. Fejl: ${esc(e.message)}</div>`;
 }
}
$("#scan").onclick=scan;
$("#build").onclick=renderCoupon;
$("#refresh").onclick=loadData;
$("#period").onchange=scan;
$("#minsamples").onchange=scan;
$("#minprob").onchange=renderCoupon;
$("#target").onchange=renderCoupon;
document.querySelectorAll("[data-market-filter]").forEach(b=>b.onclick=()=>{document.querySelectorAll("[data-market-filter]").forEach(x=>x.classList.toggle("active",x===b));state.filter=b.dataset.marketFilter;renderCandidates()});
loadData();
if("serviceWorker" in navigator) window.addEventListener("load",()=>navigator.serviceWorker.register("./service-worker.js").catch(()=>{}));
})();