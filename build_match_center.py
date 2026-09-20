"""Build the interactive match centre page.

    python build_match_center.py
    python build_match_center.py --out results/match_center.html

The page is generated from two data sources and inlines both, so it works from
the filesystem without a server:

* ``results/matches.jsonl``  - the match ledger (cards, filters, history)
* ``results/rally_index.json`` - the rally index of the rendered full match
  (player navigation, long-rally marks, data overlays)

Overlays are drawn in HTML on top of the video and can be toggled by the
viewer; the video itself carries only the compact HUD, so switching overlays
never requires re-rendering.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:                      # pragma: no cover
    pass

from src import config as C
from src import media
from src.ledger import aggregate_stats, load_matches

DEFAULT_OUT = os.path.join(C.RESULTS_DIR, "match_center.html")


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--ledger", default=None)
    ap.add_argument("--index", default=media.DEFAULT_INDEX)
    return ap.parse_args(argv)


def build(out_path=DEFAULT_OUT, ledger=None, index_path=None):
    matches = load_matches(ledger)
    index = media.load_index(index_path)
    report = media.validate_index(index) if index else {"ok": False,
                                                        "problems": ["индекс не найден"]}
    changelog = media.read_changelog(limit=20)
    payload = {
        "matches": matches,
        "aggregate": aggregate_stats(matches),
        "index": index,
        "index_report": report,
        "changelog": changelog,
        "video": (index or {}).get("video", {}),
    }

    html = TEMPLATE.replace("/*__DATA__*/", json.dumps(payload, ensure_ascii=False))
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(html)
    media.log_change("match_center_built",
                     {"path": out_path, "matches": len(matches),
                      "rallies": (index or {}).get("rally_count", 0)},
                     path=os.path.join(os.path.dirname(out_path) or ".",
                                       "media_changelog.jsonl"))
    return out_path, payload


TEMPLATE = r"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Центр матчей · pingpong_simulation</title>
<style>
  :root{
    --bg:#070a0f; --panel:rgba(14,20,28,.86); --edge:#2c4e5e; --line:#182430;
    --txt:#e3ecf2; --muted:#8296a6; --cyan:#4ed0e2; --amber:#ffc454;
    --ok:#7ee787; --bad:#ff7670;
  }
  *{box-sizing:border-box}
  body{margin:0;background:
      radial-gradient(1200px 600px at 20% -10%, #0d1c24 0%, transparent 60%),
      radial-gradient(900px 500px at 100% 0%, #131a12 0%, transparent 55%), var(--bg);
    color:var(--txt);font:15px/1.55 "Segoe UI",Roboto,Helvetica,Arial,sans-serif;
    background-attachment:fixed}
  body::after{content:"";position:fixed;inset:0;pointer-events:none;
    background:repeating-linear-gradient(180deg, rgba(255,255,255,.022) 0 1px, transparent 1px 3px)}
  .wrap{max-width:1340px;margin:0 auto;padding:34px 22px 90px;position:relative;z-index:1}
  h1{font-size:clamp(24px,3.6vw,38px);margin:6px 0 4px;font-weight:800;letter-spacing:.5px}
  h1 span{color:var(--amber)}
  .kicker{color:var(--cyan);letter-spacing:.24em;text-transform:uppercase;font-size:11px;font-weight:800}
  .sub{color:var(--muted);max-width:70ch;margin:6px 0 22px}
  .panel{background:var(--panel);border:1px solid var(--edge);border-radius:6px;padding:14px 16px;
    position:relative}
  .panel::before,.panel::after{content:"";position:absolute;width:14px;height:14px;
    border:2px solid var(--cyan);opacity:.85}
  .panel::before{left:-1px;top:-1px;border-right:0;border-bottom:0}
  .panel::after{right:-1px;bottom:-1px;border-left:0;border-top:0}
  .stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:20px}
  .stats .panel b{display:block;font-size:24px;color:var(--amber)}
  .stats .panel small{color:var(--muted);font-size:12px;letter-spacing:.06em;text-transform:uppercase}
  .bar{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:16px 0}
  input[type=search],select{background:#0b1219;border:1px solid var(--edge);color:var(--txt);
    border-radius:4px;padding:9px 12px;font:inherit;min-width:190px}
  .chip{cursor:pointer;border:1px solid var(--edge);border-radius:999px;padding:7px 14px;
    background:transparent;color:var(--muted);font:inherit;font-size:13px}
  .chip[aria-pressed=true]{color:#06131a;background:var(--cyan);border-color:var(--cyan);font-weight:700}
  .cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(310px,1fr));gap:14px}
  .card{background:var(--panel);border:1px solid var(--edge);border-radius:6px;padding:14px 16px;
    cursor:pointer;transition:transform .12s ease,border-color .12s ease}
  .card:hover{transform:translateY(-2px);border-color:var(--cyan)}
  .card .row{display:flex;justify-content:space-between;gap:10px;align-items:baseline}
  .card .score{font-size:22px;font-weight:800;color:var(--amber)}
  .card .meta{color:var(--muted);font-size:12.5px;margin-top:6px;line-height:1.5}
  .pill{display:inline-block;border:1px solid var(--edge);border-radius:3px;padding:1px 7px;
    font-size:11px;color:var(--cyan);margin-right:6px}
  .empty{border:1px dashed var(--edge);border-radius:6px;padding:28px;color:var(--muted);text-align:center}
  .stage{display:none;margin-top:22px}
  .stage.active{display:block}
  .layout{display:grid;grid-template-columns:minmax(0,1fr) 360px;gap:16px}
  @media (max-width:1020px){.layout{grid-template-columns:1fr}}
  .video-wrap{position:relative;background:#000;border:1px solid var(--edge);border-radius:6px;overflow:hidden}
  video{display:block;width:100%;height:auto;background:#000}
  .ov{position:absolute;inset:0;pointer-events:none;font-size:12.5px}
  .ov .box{position:absolute;background:rgba(6,12,17,.62);border:1px solid var(--edge);
    border-radius:4px;padding:8px 10px;backdrop-filter:blur(2px)}
  .ov .tl{left:12px;right:12px;bottom:12px;height:34px;display:flex;align-items:center;padding:0 10px}
  .ov .score{left:12px;top:12px}
  .ov .rally{right:12px;top:12px;min-width:190px}
  .ov.off{display:none}
  .tl-track{position:relative;flex:1;height:4px;background:#1b2733;border-radius:2px}
  .tl-fill{position:absolute;left:0;top:0;bottom:0;background:var(--cyan);width:0}
  .tl-mark{position:absolute;top:-6px;width:2px;height:16px;background:var(--muted);opacity:.8}
  .tl-mark.long{background:var(--ok);height:20px;top:-8px}
  .tl-rally{position:absolute;top:-3px;height:10px;background:rgba(78,208,226,.28)}
  .tl-rally.long{background:rgba(126,231,135,.42)}
  .controls{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:12px}
  button.btn{cursor:pointer;background:#0d161e;border:1px solid var(--edge);color:var(--txt);
    border-radius:4px;padding:8px 13px;font:inherit;font-size:13.5px}
  button.btn:hover{border-color:var(--cyan);color:var(--cyan)}
  button.btn.primary{background:var(--amber);border-color:var(--amber);color:#171107;font-weight:700}
  .list{max-height:520px;overflow:auto;border:1px solid var(--edge);border-radius:6px;background:var(--panel)}
  .list h3{margin:0;padding:11px 14px;border-bottom:1px solid var(--edge);font-size:13px;
    color:var(--cyan);letter-spacing:.12em;text-transform:uppercase}
  .rally{display:grid;grid-template-columns:56px 1fr auto;gap:8px;padding:9px 14px;cursor:pointer;
    border-bottom:1px solid var(--line);font-size:13px}
  .rally:hover{background:rgba(78,208,226,.08)}
  .rally.active{background:rgba(255,196,84,.12);box-shadow:inset 3px 0 0 var(--amber)}
  .rally .n{color:var(--muted)}
  .rally .long{color:var(--ok);font-weight:700}
  .err{border:1px solid var(--bad);border-radius:6px;padding:14px;margin:14px 0;
    background:rgba(255,118,112,.08);color:#ffd9d6}
  .changelog{max-height:220px;overflow:auto;font-size:12.5px;color:var(--muted)}
  .changelog div{padding:5px 0;border-bottom:1px solid var(--line)}
  footer{margin-top:40px;color:var(--muted);font-size:12.5px;border-top:1px solid var(--edge);padding-top:14px}
</style>
</head>
<body>
<div class="wrap">
  <div class="kicker">Исследовательский стенд · центр матчей</div>
  <h1>Матчи, розыгрыши и <span>данные обучения</span></h1>
  <p class="sub">Каждая карточка — завершённый матч из хранилища. Внутри — полное видео матча,
    список розыгрышей с таймкодами, отметки многоударных розыгрышей и слой данных, который можно
    включать и выключать.</p>

  <div class="stats" id="stats"></div>

  <div class="bar">
    <input type="search" id="q" placeholder="Поиск: стратегия, сложность, правила…" aria-label="Поиск матчей">
    <select id="fRules" aria-label="Фильтр по правилам"></select>
    <select id="fDiff" aria-label="Фильтр по сложности"></select>
    <button class="chip" id="fLong" aria-pressed="false">только с многоударными</button>
    <button class="chip" id="fWin" aria-pressed="false">только победы</button>
  </div>

  <div id="stage-list"></div>

  <section class="stage" id="stage-match" aria-live="polite">
    <div class="layout">
      <div>
        <div class="video-wrap" id="videoWrap">
          <video id="player" playsinline preload="metadata" controls></video>
          <div class="ov" id="overlays">
            <div class="box score" id="ovScore">—</div>
            <div class="box rally" id="ovRally">—</div>
            <div class="box tl" id="ovTimeline">
              <div class="tl-track" id="tlTrack">
                <div class="tl-fill" id="tlFill"></div>
                <div id="tlMarks"></div>
              </div>
            </div>
          </div>
        </div>
        <div class="controls">
          <button class="btn primary" id="btnPlay">▶ Играть</button>
          <button class="btn" id="btnPrev" title="Предыдущий розыгрыш (←)">⏮ Розыгрыш</button>
          <button class="btn" id="btnNext" title="Следующий розыгрыш (→)">Розыгрыш ⏭</button>
          <button class="btn" id="btnLong" title="Показать только многоударные">◆ Многоударные</button>
          <button class="btn" id="btnOv">Слой данных: вкл</button>
          <button class="btn" id="btnBack">← Все матчи</button>
        </div>
        <div id="playerErr"></div>
      </div>
      <div>
        <div class="list">
          <h3>Розыгрыши</h3>
          <div id="rallyList"></div>
        </div>
        <div class="panel" style="margin-top:14px">
          <h3 style="margin:0 0 8px;font-size:13px;color:var(--cyan);letter-spacing:.12em;text-transform:uppercase">Журнал изменений</h3>
          <div class="changelog" id="changelog"></div>
        </div>
      </div>
    </div>
  </section>

  <footer>Страница самодостаточна: данные встроены, видео лежит рядом файлом.
    Сборка: <code>python build_match_center.py</code>.</footer>
</div>

<script>
const DATA = /*__DATA__*/;
const $ = (id) => document.getElementById(id);
const fmt = (s) => `${Math.floor(s/60)}:${String(Math.floor(s%60)).padStart(2,'0')}`;
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));

let state = {query:'', rules:'', diff:'', longOnly:false, winOnly:false, rallyFilter:'all', current:null};

/* ------------------------------------------------------------ match list */
function matchesFiltered(){
  const q = state.query.trim().toLowerCase();
  return DATA.matches.filter(m => {
    if (state.rules && m.rules !== state.rules) return false;
    if (state.diff && m.difficulty !== state.diff) return false;
    if (state.winOnly && !m.we_won) return false;
    if (state.longOnly && !(m.stats && m.stats.max_rally_length >= (DATA.index?.thresholds?.long_rally_strokes || 4))) return false;
    if (!q) return true;
    return [m.strategy, m.difficulty, m.rules, m.score?.text, m.seed].join(' ').toLowerCase().includes(q);
  });
}

function renderStats(){
  const a = DATA.aggregate || {};
  const cards = [
    ['матчей в хранилище', a.matches ?? 0],
    ['побед нашей стороны', a.matches ? `${a.server_wins} (${(a.server_win_rate*100).toFixed(0)}%)` : '—'],
    ['средняя длина розыгрыша', a.matches ? a.mean_rally_length.toFixed(2) : '—'],
    ['розыгрышей в индексе', DATA.index ? `${DATA.index.rally_count} (многоударных ${DATA.index.long_rally_count})` : '—'],
  ];
  $('stats').innerHTML = cards.map(([l,v]) =>
    `<div class="panel"><b>${esc(v)}</b><small>${esc(l)}</small></div>`).join('');
}

function renderFilters(){
  const rules = [...new Set(DATA.matches.map(m => m.rules))];
  const diffs = [...new Set(DATA.matches.map(m => m.difficulty))];
  $('fRules').innerHTML = '<option value="">все правила</option>' +
    rules.map(r => `<option value="${esc(r)}">${esc(r)}</option>`).join('');
  $('fDiff').innerHTML = '<option value="">все сложности</option>' +
    diffs.map(d => `<option value="${esc(d)}">${esc(d)}</option>`).join('');
}

function renderList(){
  const list = matchesFiltered();
  if (!DATA.matches.length){
    $('stage-list').innerHTML = `<div class="empty">Матчей пока нет. Сыграйте матч:<br>
      <code>python run_full_match.py --strategy thompson --difficulty hard</code></div>`;
    return;
  }
  if (!list.length){
    $('stage-list').innerHTML = `<div class="empty">Ничего не найдено по текущим фильтрам.
      <button class="chip" onclick="resetFilters()" style="margin-left:8px">Сбросить фильтры</button></div>`;
    return;
  }
  $('stage-list').innerHTML = `<div class="cards">` + list.map(m => {
    const idx = DATA.index;
    const longCount = idx && m.rules === (DATA.index?.match?.rules) ? idx.long_rally_count : null;
    return `<article class="card" tabindex="0" data-ts="${esc(m.timestamp)}" role="button"
              aria-label="Открыть матч от ${esc(m.timestamp)}">
      <div class="row">
        <span>${esc(m.strategy)} <span class="pill">${esc(m.difficulty)}</span></span>
        <span class="score">${esc(m.score?.text || '')}</span>
      </div>
      <div class="meta">
        ${esc(m.timestamp)} · ${esc(m.rules)} · до ${esc(m.best_of)}<br>
        очков ${esc(m.stats?.points_played ?? '—')} ·
        средняя длина ${(m.stats?.mean_rally_length ?? 0).toFixed(2)} ·
        макс ${esc(m.stats?.max_rally_length ?? '—')}<br>
        исход: <b style="color:${m.we_won ? 'var(--ok)' : 'var(--bad)'}">
          ${m.we_won ? 'победа' : 'поражение'}</b>${longCount !== null ? ` ·
          многоударных в видео: ${longCount}` : ''}
      </div>
    </article>`;
  }).join('') + `</div>`;

  document.querySelectorAll('.card').forEach(el => {
    const open = () => openMatch(el.dataset.ts);
    el.addEventListener('click', open);
    el.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); }});
  });
}

function resetFilters(){
  state = {...state, query:'', rules:'', diff:'', longOnly:false, winOnly:false};
  $('q').value=''; $('fRules').value=''; $('fDiff').value='';
  $('fLong').setAttribute('aria-pressed','false'); $('fWin').setAttribute('aria-pressed','false');
  renderList();
}

/* -------------------------------------------------------------- match view */
function openMatch(timestamp){
  const match = DATA.matches.find(m => m.timestamp === timestamp);
  if (!match) return;
  state.current = match;
  state.rallyFilter = 'all';
  $('stage-list').style.display = 'none';
  $('stage-match').classList.add('active');

  const idx = DATA.index;
  const video = $('player');
  $('playerErr').innerHTML = '';
  if (idx && idx.video && idx.video.path){
    video.src = idx.video.path.split('/').pop();
    video.poster = '';
  } else {
    video.removeAttribute('src');
    $('playerErr').innerHTML = `<div class="err">Видео недоступно: индекс розыгрышей не найден
      или ещё не собран. Соберите его командой
      <code>python render_full_match.py</code>, либо выберите другой матч.</div>`;
  }
  renderRallyList();
  renderOverlays();
  video.currentTime = 0;
}

function backToList(){
  $('player').pause();
  $('stage-match').classList.remove('active');
  $('stage-list').style.display = '';
}

function rallyListData(){
  const idx = DATA.index;
  if (!idx) return [];
  return idx.rallies.filter(r => state.rallyFilter === 'all' || r.long);
}

function renderRallyList(){
  const rallies = rallyListData();
  if (!rallies.length){
    $('rallyList').innerHTML = `<div class="empty" style="border:0">
      ${state.rallyFilter === 'long' ? 'В этом матче нет многоударных розыгрышей.' : 'Индекс розыгрышей пуст.'}</div>`;
    return;
  }
  $('rallyList').innerHTML = rallies.map(r => `
    <div class="rally" data-id="${esc(r.id)}" data-start="${r.start_s}" tabindex="0" role="button">
      <span class="n">${fmt(r.start_s)}</span>
      <span>${esc(r.serve_name)} · ${r.strokes} уд.
        ${r.long ? '<span class="long">◆</span>' : ''}</span>
      <span class="n">${r.winner === 'A' ? 'нам' : 'сопер.'}</span>
    </div>`).join('');
  document.querySelectorAll('.rally').forEach(el => {
    const seek = () => seekToRally(el.dataset.id);
    el.addEventListener('click', seek);
    el.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); seek(); }});
  });
}

function seekToRally(id){
  const idx = DATA.index;
  if (!idx) return;
  const r = idx.rallies.find(x => x.id === id);
  if (!r) return;
  const v = $('player');
  v.currentTime = Number(r.start_s) + 0.01;
  v.play().catch(() => {});
  highlightActive(r);
}

function highlightActive(r){
  document.querySelectorAll('.rally').forEach(el =>
    el.classList.toggle('active', el.dataset.id === r.id));
  const el = document.querySelector(`.rally[data-id="${r.id}"]`);
  if (el && el.scrollIntoView) el.scrollIntoView({block:'nearest', behavior:'smooth'});
}

function currentRally(t){
  const idx = DATA.index;
  if (!idx) return null;
  return idx.rallies.find(r => t >= r.start_s && t < r.end_s) || null;
}

function renderOverlays(){
  const idx = DATA.index;
  $('ovScore').innerHTML = `<b style="color:var(--amber);font-size:18px">${
    esc(state.current?.score?.text || '—')}</b><br>
    <span style="color:var(--muted)">${esc(state.current?.strategy || '')} ·
    ${esc(state.current?.difficulty || '')}</span>`;
  if (!idx){ $('ovTimeline').style.display='none'; $('ovRally').style.display='none'; return; }
  $('ovTimeline').style.display=''; $('ovRally').style.display='';
  const total = idx.video.duration_s || 1;
  $('tlMarks').innerHTML = idx.rallies.map(r => {
    const left = (r.start_s / total * 100).toFixed(3);
    const width = Math.max(0.12, (r.duration_s / total * 100)).toFixed(3);
    return `<div class="tl-rally ${r.long ? 'long' : ''}" style="left:${left}%;width:${width}%"></div>`;
  }).join('');
  updateTelemetry(0);
}

function updateTelemetry(t){
  const idx = DATA.index;
  if (!idx) return;
  const total = idx.video.duration_s || 1;
  $('tlFill').style.width = `${Math.min(100, t / total * 100)}%`;
  const r = currentRally(t);
  if (!r){ $('ovRally').innerHTML = `<span style="color:var(--muted)">вне розыгрыша</span>`; return; }
  const done = idx.rallies.filter(x => x.end_s <= t);
  const avg = done.length ? (done.reduce((s,x)=>s+x.strokes,0)/done.length).toFixed(2) : '—';
  $('ovRally').innerHTML = `
    <b style="color:var(--cyan)">РОЗЫГРЫШ ${esc(r.id)}</b><br>
    ${esc(r.serve_name)} · ${r.strokes} уд. ${r.long ? '<span style="color:var(--ok)">◆</span>' : ''}<br>
    <span style="color:var(--muted)">подача: ${r.server === 'A' ? 'наша' : 'соперника'} ·
    очко: ${r.winner === 'A' ? 'нам' : 'сопернику'}<br>
    средняя длина к этому месту: ${avg} уд.</span>`;
  highlightActive(r);
}

/* ------------------------------------------------------------------ events */
['q','fRules','fDiff'].forEach(id => {
  const el = $(id);
  el.addEventListener('input', () => {
    if (id === 'q') state.query = el.value;
    if (id === 'fRules') state.rules = el.value;
    if (id === 'fDiff') state.diff = el.value;
    renderList();
  });
});
$('fLong').addEventListener('click', e => {
  state.longOnly = !state.longOnly; e.target.setAttribute('aria-pressed', String(state.longOnly)); renderList();
});
$('fWin').addEventListener('click', e => {
  state.winOnly = !state.winOnly; e.target.setAttribute('aria-pressed', String(state.winOnly)); renderList();
});
$('btnBack').addEventListener('click', backToList);
$('btnPlay').addEventListener('click', () => {
  const v = $('player');
  if (v.paused) v.play().catch(() => {}); else v.pause();
});
$('btnOv').addEventListener('click', e => {
  const ov = $('overlays');
  ov.classList.toggle('off');
  e.target.textContent = ov.classList.contains('off') ? 'Слой данных: выкл' : 'Слой данных: вкл';
});
$('btnLong').addEventListener('click', () => {
  state.rallyFilter = state.rallyFilter === 'long' ? 'all' : 'long';
  renderRallyList();
});
$('btnPrev').addEventListener('click', () => stepRally(-1));
$('btnNext').addEventListener('click', () => stepRally(1));

function stepRally(dir){
  const idx = DATA.index; if (!idx) return;
  const t = $('player').currentTime;
  const list = rallyListData();
  if (!list.length) return;
  let target;
  if (dir > 0) target = list.find(r => r.start_s > t + 0.05);
  else target = [...list].reverse().find(r => r.start_s < t - 0.05);
  seekToRally((target || list[0]).id);
}

document.addEventListener('keydown', e => {
  if (!$('stage-match').classList.contains('active')) return;
  if (e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT') return;
  const v = $('player');
  if (e.key === ' '){ e.preventDefault(); v.paused ? v.play() : v.pause(); }
  if (e.key === 'ArrowRight'){ e.preventDefault(); stepRally(1); }
  if (e.key === 'ArrowLeft'){ e.preventDefault(); stepRally(-1); }
  if (e.key === 'Escape'){ backToList(); }
});

$('player').addEventListener('timeupdate', e => updateTelemetry(e.target.currentTime));
$('player').addEventListener('error', () => {
  $('playerErr').innerHTML = `<div class="err">Не удалось загрузить видео.
    Проверьте, что файл <code>${esc(DATA.index?.video?.path || 'results/full_match.mp4')}</code>
    лежит рядом со страницей, или соберите его заново:
    <code>python render_full_match.py</code>.</div>`;
});
$('player').addEventListener('play', () => $('btnPlay').textContent = '⏸ Пауза');
$('player').addEventListener('pause', () => $('btnPlay').textContent = '▶ Играть');

/* ------------------------------------------------------------------- boot */
renderStats();
renderFilters();
renderList();
$('changelog').innerHTML = (DATA.changelog || []).reverse().map(c =>
  `<div>${esc(c.timestamp)} · <b style="color:var(--muted)">${esc(c.actor)}</b> ·
   ${esc(c.action)} · ${esc(JSON.stringify(c.detail))}</div>`).join('') ||
  '<div>журнал пуст</div>';
if (!DATA.index_report.ok){
  const p = (DATA.index_report.problems || []).slice(0,3).join('; ');
  $('playerErr').innerHTML = `<div class="err" style="display:none">индекс: ${esc(p)}</div>`;
}
</script>
</body>
</html>
"""


if __name__ == "__main__":
    args = parse_args()
    path, payload = build(args.out, args.ledger, args.index)
    print(f"страница : {path} ({os.path.getsize(path) / 1024:.1f} КБ)")
    print(f"матчей   : {len(payload['matches'])}")
    if payload["index"]:
        print("индекс   :", media.index_summary(payload["index"]))
    print("валидация:", "OK" if payload["index_report"]["ok"]
          else "; ".join(payload["index_report"]["problems"][:3]))
