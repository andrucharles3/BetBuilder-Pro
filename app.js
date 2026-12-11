
const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];

let DATA = {
  teams: [],
  playerIndex: [],
  meta: {}
};

let selected = null;
let period = 10;
let teamWindowDays = 30;

const eventCache = new Map();
const APP_DATA_POLICY = 'rolling-30-60-days-v1';
const playerCache = new Map();

const fmt = v =>
  v === null || v === undefined || v === ''
    ? '—'
    : Number.isInteger(Number(v))
      ? String(v)
      : Number(v).toFixed(2);

const num = v =>
  v === null || v === undefined || v === ''
    ? null
    : Number(v);

const esc = s =>
  String(s ?? '').replace(/[&<>"']/g, c => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;'
  }[c]));

const dt = s =>
  s
    ? new Date(s).toLocaleDateString('da-DK', {
        day: '2-digit',
        month: 'short',
        year: '2-digit'
      })
    : '—';

function norm(s) {
  return String(s || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .trim();
}

function metric(e, team, key, against = false) {
  const home = e.home === team;
  const side = (against ? !home : home) ? 'home' : 'away';

  if (key === 'goals') {
    return num(e['goals_' + side]);
  }

  return num(e[side + '_' + key]);
}

function average(a) {
  const v = a.filter(x => x !== null && x !== undefined);
  return v.length
    ? v.reduce((s, x) => s + x, 0) / v.length
    : null;
}

function hit(a, line, over = true) {
  const v = a.filter(x => x !== null && x !== undefined);
  const h = v.filter(x => over ? x > line : x < line).length;

  return v.length
    ? `${h}/${v.length} · ${Math.round(h / v.length * 100)}%`
    : '—';
}

function metricCard(title, values, line) {
  const a = values.filter(x => x !== null);

  return `
    <article class="market">
      <div class="markethead">
        <h3>${title}</h3>
        <span class="sub">n=${a.length}</span>
      </div>
      <div class="avg">${fmt(average(a))}</div>
      <small>
        Gennemsnit pr. kamp ·
        ${a.length < 5
          ? 'Lille stikprøve'
          : a.length < 8
            ? 'Begrænset stikprøve'
            : 'Historisk udsnit'}
      </small>
      <div class="hit">
        <span>Over ${line}</span>
        <b>${hit(a, line, true)}</b>
      </div>
    </article>
  `;
}

function allTeams() {
  return DATA.teams || [];
}

function allPlayers() {
  return DATA.playerIndex || [];
}

function suggestions(q) {
  const z = norm(q);

  if (z.length < 2) return [];

  const priority = t => t.priority ? 0 : 1;

  const ts = allTeams()
    .filter(t => norm(t.name).includes(z))
    .sort((a, b) =>
      priority(a) - priority(b) ||
      a.name.localeCompare(b.name)
    )
    .slice(0, 12)
    .map(t => ({
      type: 'team',
      name: t.name,
      sub: [t.league, t.country].filter(Boolean).join(' · ') || 'Hold',
      team: t
    }));

  const ps = allPlayers()
    .filter(p => norm(p.name).includes(z))
    .sort((a, b) => a.name.localeCompare(b.name))
    .slice(0, 10)
    .map(p => ({
      type: 'player',
      name: p.name,
      sub: [p.team, p.country].filter(Boolean).join(' · ') || 'Spiller',
      player: p
    }));

  return [...ts, ...ps].slice(0, 18);
}

function renderSuggestions(q) {
  const el = $('#suggestions');

  if (!q.trim()) {
    el.classList.remove('show');
    el.innerHTML = '';
    return;
  }

  const items = suggestions(q);

  el.innerHTML = items.length
    ? items.map((x, i) => `
        <div class="suggestion" data-i="${i}">
          <b>${esc(x.name)}</b>
          <small>
            ${esc(x.sub)}
            ${x.type === 'team' && x.team.priority
              ? ' · PRIORITERET'
              : ''}
          </small>
        </div>
      `).join('')
    : '<div class="suggestion"><span>Ingen match i det globale indeks</span></div>';

  el.classList.add('show');

  el.querySelectorAll('[data-i]').forEach(n => {
    n.onclick = () => choose(items[+n.dataset.i]);
  });
}

function choose(x) {
  selected = x;
  $('#search').value = x.name;
  $('#suggestions').classList.remove('show');
  render();
}

// Henter den relevante JSON-bucket for et hold eller en spiller.
async function loadBucket(list, id, cache) {
  if (!Array.isArray(list) || list.length === 0) {
    throw Error('Databasens bucket-indeks mangler.');
  }

  const key = String(id);

  if (cache.has(key)) {
    return cache.get(key);
  }

  const bucket = Number(id) % list.length;
  const entry = list[bucket];

  if (!entry || !entry.file) {
    throw Error('Kunne ikke finde data-bucket for ID ' + key);
  }

  const file = entry.file;

  const r = await fetch(
    './data/' + file + '?v=' +
    encodeURIComponent((DATA.meta.generated_at || '1') + '-' + APP_DATA_POLICY),
    { cache: 'no-store' }
  );

  if (!r.ok) {
    throw Error('Kunne ikke hente datafil ' + file);
  }

  const obj = await r.json();
  const rows = obj[key] || [];

  cache.set(key, rows);

  return rows;
}

async function render() {
  if (!selected) {
    $('#dashboard').hidden = true;
    $('#welcome').hidden = false;
    return;
  }

  $('#welcome').hidden = true;
  $('#dashboard').hidden = false;

  $('#dashboard').innerHTML = `
    <section class="panel">
      <div class="empty">
        Henter statistik for ${esc(selected.name)}…
      </div>
    </section>
  `;

  try {
    if (selected.type === 'player') {
      await renderPlayer(selected.player);
    } else {
      await renderTeam(selected.team);
    }
  } catch (e) {
    console.error(e);

    $('#dashboard').innerHTML = `
      <section class="panel">
        <div class="empty">
          Kunne ikke hente statistik: ${esc(e.message)}
        </div>
      </section>
    `;
  }
}

// RETTET: Holdets kampe hentes fra dets egen JSON-bucket.
// DATA.events bruges ikke længere.
async function renderTeam(t) {
  const name = t.name;

  const all = await loadBucket(
    DATA.meta.team_event_buckets,
    t.id,
    eventCache
  );

  const now = new Date();
  const cutoff = new Date(now.getTime() - teamWindowDays * 24 * 60 * 60 * 1000);
  const rows = all
    .filter(e => {
      if (!e.played || !e.date) return false;
      const d = new Date(e.date);
      return Number.isFinite(d.getTime()) && d >= cutoff && d <= now;
    })
    .sort((a, b) => new Date(b.date) - new Date(a.date));

  const latestAvailable = all
    .filter(e => e.played && e.date)
    .sort((a, b) => new Date(b.date) - new Date(a.date))[0] || null;

  const metrics = [
    [
      'Mål scoret',
      rows.map(e => metric(e, name, 'goals', false)),
      1.5
    ],
    [
      'Mål imod',
      rows.map(e => metric(e, name, 'goals', true)),
      1.5
    ],
    [
      'Hjørnespark',
      rows.map(e => metric(e, name, 'corners', false)),
      4.5
    ],
    [
      'Hjørner imod',
      rows.map(e => metric(e, name, 'corners', true)),
      4.5
    ],
    [
      'Skud',
      rows.map(e => metric(e, name, 'shots', false)),
      10.5
    ],
    [
      'Skud på mål',
      rows.map(e => metric(e, name, 'shots_on', false)),
      3.5
    ],
    [
      'Gule kort',
      rows.map(e => metric(e, name, 'yellow', false)),
      1.5
    ],
    [
      'Røde kort',
      rows.map(e => metric(e, name, 'red', false)),
      0.5
    ],
    [
      'Tacklinger · summeret fra spillere',
      rows.map(e => metric(e, name, 'tackles', false)),
      17.5
    ],
    [
      'Modstanderens tacklinger',
      rows.map(e => metric(e, name, 'tackles', true)),
      17.5
    ]
  ];

  const win = rows.filter(e => {
    const h = e.home === name;

    return num(e[h ? 'goals_home' : 'goals_away']) >
      num(e[h ? 'goals_away' : 'goals_home']);
  }).length;

  $('#dashboard').innerHTML = `
    <div class="dashhead">
      <div>
        <div class="kicker">GLOBAL HOLDANALYSE</div>
        <h2>${esc(name)}</h2>
        <div class="sub">
          ${esc([t.league, t.country].filter(Boolean).join(' · ') || 'Liga ikke angivet')}
          · ${rows.length} afsluttede kampe i de seneste ${teamWindowDays} dage
        </div>
      </div>

      <div class="filters">
        <label class="sub">
          Periode
          <select id="team-window">
            <option value="30" ${teamWindowDays === 30 ? 'selected' : ''}>Seneste 30 dage</option>
            <option value="60" ${teamWindowDays === 60 ? 'selected' : ''}>Seneste 60 dage</option>
          </select>
        </label>
      </div>
    </div>

    ${rows.length ? '' : `<section class="panel"><div class="empty">Ingen aktuelle kampdata i de seneste ${teamWindowDays} dage. Systemet viser ikke ældre kampe som aktuelle. Seneste kamp i databasen: ${latestAvailable ? dt(latestAvailable.date) : 'Ingen registreret kamp'}.</div></section>`}
    <div class="gridstats">
      <div class="statcard">
        <small>Analyserede kampe</small>
        <strong>${rows.length}</strong>
        <em>Afsluttede kampe</em>
      </div>

      <div class="statcard">
        <small>Sejre</small>
        <strong>${win}</strong>
        <em>I valgt periode</em>
      </div>

      <div class="statcard">
        <small>Mål scoret</small>
        <strong>${fmt(average(metrics[0][1]))}</strong>
        <em>Pr. kamp</em>
      </div>

      <div class="statcard">
        <small>Land / liga</small>
        <strong class="smallvalue">${esc(t.country || '—')}</strong>
        <em>${esc(t.league || '—')}</em>
      </div>
    </div>

    <section class="panel">
      <div class="panelhead">
        <div>
          <div class="kicker">STATISTIKOVERSIGT</div>
          <h2>Holdets tal</h2>
        </div>
        <span class="sub">Kun kampe fra den valgte 30/60-dagesperiode</span>
      </div>

      <div class="marketgrid">
        ${metrics.map(m =>
          metricCard(m[0], m[1], m[2])
        ).join('')}
      </div>

      <p class="note">
        Tacklinger på holdniveau er summeret fra registrerede
        individuelle spillertacklinger i kampen. Det er ikke en
        separat holdmåling. Træfprocenter er bagudskuende
        og ikke prognoser.
      </p>
    </section>

    <section class="panel">
      <div class="panelhead">
        <div>
          <div class="kicker">FORM & MODSTANDERE</div>
          <h2>Seneste kampe</h2>
        </div>
        <span class="sub">Nyeste først</span>
      </div>

      <div class="matchwrap">
        <table class="matchtable">
          <thead>
            <tr>
              <th>Dato</th>
              <th>Kamp</th>
              <th>Resultat</th>
              <th>Hjørner</th>
              <th>Skud på mål</th>
              <th>Gule kort</th>
              <th>Røde kort</th>
              <th>Tacklinger*</th>
            </tr>
          </thead>

          <tbody>
            ${rows.length ? rows.map(e => `
              <tr>
                <td>${dt(e.date)}</td>
                <td>${esc(e.home)} – ${esc(e.away)}</td>
                <td class="score">
                  ${fmt(e.goals_home)} – ${fmt(e.goals_away)}
                </td>
                <td>
                  ${fmt(e.home_corners)} – ${fmt(e.away_corners)}
                </td>
                <td>
                  ${fmt(e.home_shots_on)} – ${fmt(e.away_shots_on)}
                </td>
                <td>
                  ${fmt(e.home_yellow)} – ${fmt(e.away_yellow)}
                </td>
                <td>
                  ${fmt(e.home_red)} – ${fmt(e.away_red)}
                </td>
                <td>
                  ${fmt(e.home_tackles)} – ${fmt(e.away_tackles)}
                </td>
              </tr>
            `).join('') : `<tr><td colspan="8">Ingen afsluttede kampe fundet i de seneste ${teamWindowDays} dage. Seneste registrerede kamp: ${latestAvailable ? dt(latestAvailable.date) : 'Ingen registreret kamp'}.</td></tr>`}
          </tbody>
        </table>
      </div>

      <p class="note">
        * Tacklinger er summerede spillertacklinger for hjemme-
        og udehold. Manglende værdier vises som —.
      </p>
    </section>
  `;

  $('#team-window').onchange = e => {
    teamWindowDays = +e.target.value;
    render();
  };
}

async function renderPlayer(p) {
  const all = await loadBucket(
    DATA.meta.player_stat_buckets,
    p.id,
    playerCache
  );

  const rows = all
    .sort((a, b) =>
      String(b.date).localeCompare(String(a.date))
    )
    .slice(0, period);

  const fields = [
    ['Skud', 'shots'],
    ['Skud på mål', 'shots_on_target'],
    ['Tacklinger', 'tackles'],
    ['Mål', 'goals'],
    ['Assists', 'assists'],
    ['Gule kort', 'yellow_cards'],
    ['Røde kort', 'red_cards'],
    ['Minutter', 'minutes']
  ];

  const cards = fields
    .map(([label, key]) =>
      metricCard(
        label,
        rows.map(r => num(r[key])),
        0.5
      )
    )
    .join('');

  $('#dashboard').innerHTML = `
    <div class="dashhead">
      <div>
        <div class="kicker">GLOBAL SPILLERANALYSE</div>
        <h2>${esc(p.name)}</h2>
        <div class="sub">
          ${esc([p.team, p.league, p.country].filter(Boolean).join(' · ') || 'Hold ikke angivet')}
        </div>
      </div>

      <div class="filters">
        <label class="sub">
          Periode
          <select id="period">
            <option value="5" ${period === 5 ? 'selected' : ''}>
              Seneste 5
            </option>
            <option value="10" ${period === 10 ? 'selected' : ''}>
              Seneste 10
            </option>
          </select>
        </label>
      </div>
    </div>

    <section class="panel">
      <div class="panelhead">
        <div>
          <div class="kicker">INDIVIDUELLE DATA</div>
          <h2>Spillerens statistik</h2>
        </div>
        <span class="sub">n=${rows.length}</span>
      </div>

      <div class="marketgrid">
        ${cards}
      </div>

      <p class="note">
        Kun registrerede spillerkampdata vises.
        En tom statistik betyder, at kilden ikke har en værdi.
      </p>
    </section>

    <section class="panel">
      <div class="panelhead">
        <div>
          <div class="kicker">KAMP FOR KAMP</div>
          <h2>Seneste registreringer</h2>
        </div>
      </div>

      <div class="matchwrap">
        <table class="matchtable">
          <thead>
            <tr>
              <th>Dato</th>
              <th>Hold</th>
              <th>Liga</th>
              <th>Skud</th>
              <th>Skud på mål</th>
              <th>Tacklinger</th>
              <th>Minutter</th>
            </tr>
          </thead>

          <tbody>
            ${rows.map(r => `
              <tr>
                <td>${dt(r.date)}</td>
                <td>${esc(r.team)}</td>
                <td>${esc(r.league)}</td>
                <td>${fmt(r.shots)}</td>
                <td>${fmt(r.shots_on_target)}</td>
                <td>${fmt(r.tackles)}</td>
                <td>${fmt(r.minutes)}</td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      </div>
    </section>
  `;

  $('#period').onchange = e => {
    period = +e.target.value;
    render();
  };
}

async function json(path) {
  const r = await fetch(
    path + '?v=' + encodeURIComponent((DATA.meta.generated_at || '1') + '-' + APP_DATA_POLICY),
    { cache: 'no-store' }
  );

  if (!r.ok) {
    throw Error(`Kunne ikke hente ${path} (${r.status})`);
  }

  return r.json();
}

async function load() {
  const status = $('#status');

  status.textContent = 'Indlæser globalt indeks…';

  try {
    const meta = await json('./data/manifest.json');

    DATA.meta = meta;

    if (meta.status === 'pending') {
      throw Error('Databasen er endnu ikke bygget.');
    }

    const [
      teams,
      playerIndex
    ] = await Promise.all([
      json('./data/teams.json'),
      json('./data/player-index.json')
    ]);

    DATA.teams = teams;
    DATA.playerIndex = playerIndex;

    status.textContent =
      `${teams.length.toLocaleString('da-DK')} hold · global database`;

    $('#entity-count').textContent =
      `${teams.length.toLocaleString('da-DK')} hold · ${playerIndex.length.toLocaleString('da-DK')} spillere`;

    $('#sources').textContent =
      `Kilde: ${meta.source_name || 'Global Football Data Lake'} · ` +
      `Opdateret ${new Date(meta.generated_at).toLocaleString('da-DK')} · ` +
      `${meta.coverage?.leagues || 0} ligaer · ` +
      `Holdhistorik ${meta.coverage?.history_years || 5} år · ` +
      `Spillerdata ${meta.coverage?.player_history_years || 3} år · ` +
      `Open Matchday: ${meta.sources?.open_matchday?.recent_matches ?? 0} aktuelle kampe i 60-dagesvinduet.`;

    if (selected) {
      render();
    }

  } catch (e) {
    console.error(e);

    status.textContent = 'Database ikke klar';

    $('#entity-count').textContent = 'Data mangler';

    $('#sources').textContent =
      e.message + ' · Kontrollér GitHub Actions.';
  }
}

$('#search').addEventListener('input', e => {
  renderSuggestions(e.target.value);
});

$('#search').addEventListener('keydown', e => {
  if (e.key === 'Enter') {
    const x = suggestions(e.target.value)[0];

    if (x) {
      choose(x);
    }
  }
});

$('#clearSearch').onclick = () => {
  $('#search').value = '';
  selected = null;
  $('#suggestions').classList.remove('show');
  render();
};

$$('[data-q]').forEach(b => {
  b.onclick = () => {
    $('#search').value = b.dataset.q;

    const x = suggestions(b.dataset.q)
      .find(x => x.type === 'team');

    if (x) {
      choose(x);
    }
  };
});

$('#refresh').onclick = load;

load();
