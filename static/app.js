/* ShipMail AI — Dashboard JS */
'use strict';

const API = '';
let _token = localStorage.getItem('shipmail_token') || '';
let _user  = localStorage.getItem('shipmail_user')  || 'User';

// ---- Auth guard ----
if (!_token && !window.location.pathname.includes('login')) {
  window.location.href = '/';
}
function logout() {
  localStorage.removeItem('shipmail_token');
  localStorage.removeItem('shipmail_user');
  localStorage.removeItem('shipmail_role');
  window.location.href = '/';
}

// ---- API helper ----
async function apiFetch(path, opts = {}) {
  const headers = { 'Content-Type': 'application/json',
    ...(opts.headers || {}),
    ...(_token ? { 'Authorization': 'Bearer ' + _token } : {}) };
  const res = await fetch(API + path, { ...opts, headers });
  if (res.status === 401) { logout(); return null; }
  return res;
}

// ---- Page navigation ----
function showPage(name, el) {
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
  document.getElementById('page-' + name).classList.add('active');
  if (el) el.classList.add('active');
  if (name === 'dashboard') loadDashboard();
  if (name === 'vessels')   loadVessels();
  if (name === 'cargoes')   loadCargoes();
}

function toggleSidebar() {
  document.getElementById('sidebar').classList.toggle('open');
}

// ---- Helpers ----
function esc(s) {
  if (s == null || s === '') return '';
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}
function val(v) {
  if (v == null || v === '') return '<span class="null-val">—</span>';
  return esc(String(v));
}
function confPill(c) {
  if (c == null) return '<span class="null-val">—</span>';
  const p = Math.round(c * 100);
  const cls = p>=70?'conf-high':p>=45?'conf-med':'conf-low';
  return `<span class="conf-pill ${cls}">${p}%</span>`;
}
function fmtDate(d) {
  if (!d) return '—';
  return new Date(d).toLocaleDateString('en-GB',{day:'2-digit',month:'short',year:'numeric'});
}
function emptyState(msg) {
  return `<div class="empty-state"><div class="icon">📭</div><p>${msg}</p></div>`;
}
function emptyStateSm(msg) {
  return `<div class="empty-state-sm">${msg}</div>`;
}
function scoreBadge(s) {
  if (s>=80) return `<span class="score-badge score-exc">EXCELLENT ${s}%</span>`;
  if (s>=65) return `<span class="score-badge score-good">GOOD ${s}%</span>`;
  if (s>=50) return `<span class="score-badge score-fair">FAIR ${s}%</span>`;
  return `<span class="score-badge score-poor">POOR ${s}%</span>`;
}

// ============================================================
// DASHBOARD
// ============================================================
async function loadDashboard() {
  document.getElementById('userLabel').textContent = _user;
  const res = await apiFetch('/api/stats');
  if (!res) return;
  const d = await res.json();
  document.getElementById('kpiTonnage').textContent = d.total_tonnage;
  document.getElementById('kpiVC').textContent      = d.total_cargo_vc;
  document.getElementById('kpiTC').textContent      = d.total_cargo_tc;
  const total = d.total_tonnage + d.total_cargo_vc + d.total_cargo_tc;
  document.getElementById('kpiTotal').textContent   = total;
  document.getElementById('metVessels').textContent = d.total_tonnage;
  document.getElementById('metCargoes').textContent = d.total_cargo_vc + d.total_cargo_tc;
  drawDonut(d.total_tonnage, d.total_cargo_vc, d.total_cargo_tc);
  loadRecentOpps();
}

function drawDonut(ton, vc, tc) {
  const total = ton + vc + tc || 1;
  const data = [
    { label:'Tonnage',  val:ton, color:'#6c63ff' },
    { label:'Cargo VC', val:vc,  color:'#10b981' },
    { label:'Cargo TC', val:tc,  color:'#f59e0b' },
  ];
  const svg = document.getElementById('donutChart');
  const cx=100,cy=100,r=70,ir=45;
  let angle = -Math.PI/2;
  let paths = '';
  data.forEach(d => {
    const sweep = (d.val/total)*2*Math.PI;
    if (sweep === 0) return;
    const x1=cx+r*Math.cos(angle), y1=cy+r*Math.sin(angle);
    angle += sweep;
    const x2=cx+r*Math.cos(angle), y2=cy+r*Math.sin(angle);
    const x3=cx+ir*Math.cos(angle),y3=cy+ir*Math.sin(angle);
    const prevA = angle-sweep;
    const x4=cx+ir*Math.cos(prevA),y4=cy+ir*Math.sin(prevA);
    const large = sweep>Math.PI?1:0;
    paths += `<path d="M${x1},${y1} A${r},${r} 0 ${large},1 ${x2},${y2}
      L${x3},${y3} A${ir},${ir} 0 ${large},0 ${x4},${y4} Z"
      fill="${d.color}" opacity=".9"/>`;
  });
  svg.innerHTML = paths + `<text x="${cx}" y="${cy+6}" text-anchor="middle"
    font-size="18" font-weight="800" fill="#e2e8f0">${ton+vc+tc}</text>`;
  const legend = document.getElementById('donutLegend');
  legend.innerHTML = data.map(d =>
    `<div class="legend-item">
      <div class="legend-dot" style="background:${d.color}"></div>
      <span>${d.label}: <strong>${d.val}</strong></span>
    </div>`).join('');
}

async function loadRecentOpps() {
  const res = await apiFetch('/api/match/opportunities?min_score=50&limit=5');
  const el = document.getElementById('recentOpps');
  if (!res) { el.innerHTML = emptyStateSm('No opportunities yet'); return; }
  const d = await res.json();
  const opps = d.opportunities || [];
  if (!opps.length) { el.innerHTML = emptyStateSm('Process emails to generate matches'); return; }
  el.innerHTML = opps.map(o => `
    <div class="opp-item">
      <div class="opp-icon">🚢</div>
      <div class="opp-body">
        <div class="opp-title">${esc(o.vessel_name||'Vessel')} → ${esc(o.cargo_name||'Cargo')}</div>
        <div class="opp-meta">${esc(o.vessel_port||'')} · ${esc(o.laycan||o.vessel_date||'')}</div>
      </div>
      <div class="opp-score">${scoreBadge(o.score)}</div>
    </div>`).join('');
}

// ============================================================
// EMAIL PROCESSING
// ============================================================
const SAMPLES = {
  tonnage:{subject:"OUR DIRECT OWS OPEN AS FOLLOWS",body:`GOOD DAY\n\nOUR DIRECT OWS OPEN AS FOLLOWS\nPLS PPSE SUIT\n\nPACIFIC\n=======\nSARONIC CHAMPION (93K - SCRUBBER FITTED / 2011 ) - OPEN VUNG ANG, VIETNAM 08-12 JUNE\n\nMV SHENG AN HAI DWT 56564 OPEN XIAMEN, CHINA O/A 2ND JUNE 2026\nMV FENG HUI HAI DWT 63260 OPEN GUANGZHOU, CHINA O/A 6TH JUNE 2026\nMV YUANPING SEA DWT 55646 OPEN MANILA, PHI O/A 3RD JUNE 2026\n\nINDIAN OCEAN\n============\nMV YIN HUA 1 DWT 46613 OPEN CHITTAGONG, B.DESH O/A 5TH JUNE 2026\nMV BI JIA SHAN DWT 56623 OPEN GWADAR, PAKISTAN O/A 2ND JUNE 2026\n\nBEST REGARDS\nPRIME MARITIME INC - PIRAEUS`},
  vc:{subject:"FIRM CARGO OFFER",body:`ATTN CHARTERING DESK\n\nPLEASE OFFER FIRM FOR FOLL FULY FIRM CARGO\n\n15,000 - 20,000 MTS 10PCT MOLOCHOPT\nLOAD PORT : KOH SI CHANG , THAILAND\nDISCHARGE PORT: KANDLA + CHENNAI\nLOAD RATE: 1,000 MTS PWWD SSHEX\nDISCHARGE RATE: 1500 MTS PWWD SSHEX\nLAYCAN: MID JULY 2026\nCOM : 3.75 PCT TTL\n\n++++++++++++++++++++++++++++++\n\nJeddah / Bilbao\n20 000 mt HRC max 28,5 mt\nFIOS\n4000 mt fhinc / CQD disch\n25 June - 5 July\n3,75% here`},
  tc:{subject:"TC CARGO REQUIREMENTS",body:`GOOD DAY,\n\nCHINA / NOPAC\nACC DAI AN OCEAN SHIPPING COMPANY LIMITED\nDELIVERY TM VANCOUVER\nLC 10-17 JUNE\nSMX-UMX, PREF UMX\n1 TCT WITH GRAINS\nREDELIVERY CHITTAGONG\n3.75 ADDCOM PUS\n\n--------------------------------------------\n\nSEASIA\nACC DAI AN OCEAN SHIPPING COMPANY LIMITED\nDELY TO MAKE SANGATTA, E KALI INDONESIA\n1 TCT WITH CLINKER TO BDESH.\nDURATION ABT 30 DAYS WOG.\n3.75PCT ADDOM PUS`}
};

function loadSample(t){
  document.getElementById('emailSubject').value=SAMPLES[t].subject;
  document.getElementById('emailBody').value=SAMPLES[t].body;
  hideResult();
}
function clearForm(){
  document.getElementById('emailSubject').value='';
  document.getElementById('emailBody').value='';
  hideResult();
}
function hideResult(){
  document.getElementById('resultCard').style.display='none';
  document.getElementById('errorBox').classList.add('hidden');
}

async function processEmail() {
  const subject = document.getElementById('emailSubject').value.trim();
  const body    = document.getElementById('emailBody').value.trim();
  if (!body) { showError('Please paste an email body first.'); return; }
  showLoading(true); hideResult();
  try {
    const res = await apiFetch('/api/process', {
      method:'POST', body:JSON.stringify({subject,body})
    });
    if (!res || !res.ok) { const e=await res.json(); throw new Error(e.detail||'Server error'); }
    const data = await res.json();
    renderResult(data);
    loadDashboard();
  } catch(e) { showError(e.message); }
  finally { showLoading(false); }
}

async function uploadFile(input) {
  const file = input.files[0]; if(!file) return;
  showLoading(true); hideResult();
  const fd = new FormData(); fd.append('file', file);
  try {
    const res = await fetch(API+'/api/process/upload', {
      method:'POST', headers:{Authorization:'Bearer '+_token}, body:fd
    });
    if (!res.ok){ const e=await res.json(); throw new Error(e.detail||'Upload failed'); }
    renderResult(await res.json());
    loadDashboard();
  } catch(e) { showError(e.message); }
  finally { showLoading(false); input.value=''; }
}

function renderResult(data) {
  const card = document.getElementById('resultCard');
  card.style.display = 'block';
  const labels = {TONNAGE:'Tonnage',CARGO_VC:'Cargo VC',CARGO_TC:'Cargo TC'};
  const pct = Math.round(data.confidence*100);
  const maxS = Math.max(...Object.values(data.raw_scores),1);
  const bars = Object.entries(data.raw_scores).map(([c,s])=>{
    const w=Math.round((s/maxS)*80);
    return `<span class="score-item"><span>${labels[c]||c}:</span>
      <span class="score-bar" style="width:${w}px"></span><strong>${s}</strong></span>`;
  }).join('');
  let html = `<div class="result-header">
    <span class="badge badge-${data.category}">${labels[data.category]||data.category}</span>
    <span class="confidence">Confidence: ${pct}%</span>
    <span class="method-tag">${data.method}</span>
  </div>
  <div class="score-row">${bars}</div>`;
  html += buildExtracted(data.category, data.extracted);
  document.getElementById('resultBox').innerHTML = html;
}

function buildExtracted(category, extracted) {
  let html = '';
  if (category==='TONNAGE') {
    const vessels = extracted.vessels||[];
    if (!vessels.length) return fieldsGrid({'Account Name':extracted.account_name,'Vessels':'0 found'});
    vessels.forEach((v,i)=>{
      html+=`<div class="fields-section"><h4>Vessel ${i+1}</h4>`+fieldsGrid({
        'Vessel Name':v.vessel_name,'Account':v.account_name||extracted.account_name,
        'Type':v.vessel_type,'DWT':v.vessel_size_dwt?v.vessel_size_dwt.toLocaleString()+' MT':null,
        'Built':v.built_year,'Flag':v.flag,
        'Grain Cap':v.grain_capacity?v.grain_capacity.toLocaleString()+' CBM':null,
        'Speed (Bal)':v.speed_ballast,'Speed (Laden)':v.speed_laden,
        'Open Port':v.open_port,'Open Date':v.open_date,
      })+'</div>';
    });
  } else if (category==='CARGO_VC') {
    const cargoes = extracted.cargoes||[];
    cargoes.forEach((c,i)=>{
      html+=`<div class="fields-section"><h4>Cargo ${i+1}</h4>`+fieldsGrid({
        'Account':c.account_name||extracted.account_name,'Cargo':c.cargo_name,
        'Type':c.cargo_type,'Quantity':c.quantity,
        'Load Port':c.loading_port,'Discharge Port':c.discharge_port,
        'Load Rate':c.load_rate,'Disch Rate':c.discharge_rate,'Laycan':c.laycan,
      })+'</div>';
    });
  } else if (category==='CARGO_TC') {
    const tcs = extracted.tc_requirements||[];
    tcs.forEach((t,i)=>{
      html+=`<div class="fields-section"><h4>TC Req ${i+1}</h4>`+fieldsGrid({
        'Account':t.account_name||extracted.account_name,'Cargo':t.cargo_name,
        'Delivery':t.delivery_port,'Redelivery':t.redelivery_port,
        'Duration':t.duration,'Laycan':t.laycan,'Type':t.cargo_type,
      })+'</div>';
    });
  }
  return html;
}

function fieldsGrid(fields) {
  const items = Object.entries(fields).map(([k,v])=>{
    const empty = v==null||v==='';
    return `<div class="field-item">
      <div class="field-key">${k}</div>
      <div class="field-val ${empty?'empty':''}">${empty?'Not found':esc(String(v))}</div>
    </div>`;
  }).join('');
  return `<div class="fields-grid">${items}</div>`;
}

function showError(msg) {
  const el = document.getElementById('errorBox');
  el.textContent = '⚠ '+msg; el.classList.remove('hidden');
}
function showLoading(show) {
  document.getElementById('loadingBox').classList.toggle('hidden',!show);
}

// ============================================================
// VESSEL DATABASE
// ============================================================
async function loadVessels() {
  const el = document.getElementById('vesselTableWrap');
  el.innerHTML = '<div class="empty-state-sm">Loading...</div>';
  const res = await apiFetch('/api/tonnage?limit=200');
  if (!res) return;
  const data = await res.json();
  renderVesselTable(data, el);
}

async function filterVessels() {
  const q = document.getElementById('vesselSearch').value.trim();
  const el = document.getElementById('vesselTableWrap');
  if (!q) { loadVessels(); return; }
  const res = await apiFetch('/api/search?q='+encodeURIComponent(q)+'&category=tonnage');
  if (!res) return;
  const d = await res.json();
  renderVesselTable(d.tonnage||[], el);
}

function renderVesselTable(records, el) {
  if (!records.length) { el.innerHTML = emptyState('No vessel records yet. Process a tonnage email.'); return; }
  el.innerHTML = `<div style="overflow-x:auto"><table class="data-table">
    <thead><tr>
      <th>ID</th><th>Vessel Name</th><th>Account</th><th>Open Port</th>
      <th>Open Date</th><th>Type</th><th>DWT</th><th>Built</th>
      <th>Flag</th><th>Confidence</th><th>Saved</th><th>Actions</th>
    </tr></thead>
    <tbody>${records.map(r=>`<tr>
      <td>${r.id}</td><td><strong>${val(r.vessel_name)}</strong></td>
      <td>${val(r.account_name)}</td><td>${val(r.open_port)}</td>
      <td>${val(r.open_date)}</td><td>${val(r.vessel_type)}</td>
      <td>${r.vessel_size_dwt?r.vessel_size_dwt.toLocaleString():'<span class="null-val">—</span>'}</td>
      <td>${val(r.built_year)}</td><td>${val(r.flag)}</td>
      <td>${confPill(r.confidence)}</td><td>${fmtDate(r.created_at)}</td>
      <td>
        <button class="btn-secondary btn-sm" onclick="showPage('match',document.querySelector('[data-page=match]'));prefillMatch('vessel',${r.id})">Match</button>
        <button class="btn-danger" onclick="deleteRec('tonnage',${r.id},loadVessels)">✕</button>
      </td>
    </tr>`).join('')}</tbody>
  </table></div>`;
}

// ============================================================
// CARGO DATABASE
// ============================================================
let _cargoTab = 'vc';

function switchCargoTab(tab, btn) {
  _cargoTab = tab;
  document.querySelectorAll('.cargo-tab-content').forEach(e=>e.classList.remove('active'));
  document.querySelectorAll('.tab').forEach(e=>e.classList.remove('active'));
  document.getElementById('cargo-tab-'+tab).classList.add('active');
  btn.classList.add('active');
}

async function loadCargoes() {
  const vcEl = document.getElementById('vcTableWrap');
  const tcEl = document.getElementById('tcTableWrap');
  vcEl.innerHTML = tcEl.innerHTML = '<div class="empty-state-sm">Loading...</div>';
  const [vcRes, tcRes] = await Promise.all([
    apiFetch('/api/cargo-vc?limit=200'),
    apiFetch('/api/cargo-tc?limit=200'),
  ]);
  if (vcRes) renderVCTable(await vcRes.json(), vcEl);
  if (tcRes) renderTCTable(await tcRes.json(), tcEl);
}

async function filterCargoes() {
  const q = document.getElementById('cargoSearch').value.trim();
  if (!q) { loadCargoes(); return; }
  const res = await apiFetch('/api/search?q='+encodeURIComponent(q));
  if (!res) return;
  const d = await res.json();
  if (d.cargo_vc) renderVCTable(d.cargo_vc, document.getElementById('vcTableWrap'));
  if (d.cargo_tc) renderTCTable(d.cargo_tc, document.getElementById('tcTableWrap'));
}

function renderVCTable(records, el) {
  if (!records.length) { el.innerHTML = emptyState('No Cargo VC records yet.'); return; }
  el.innerHTML = `<div style="overflow-x:auto"><table class="data-table">
    <thead><tr>
      <th>ID</th><th>Account</th><th>Cargo</th><th>Type</th>
      <th>Load Port</th><th>Discharge Port</th><th>Laycan</th>
      <th>Qty</th><th>Load Rate</th><th>Disch Rate</th>
      <th>Confidence</th><th>Saved</th><th>Actions</th>
    </tr></thead>
    <tbody>${records.map(r=>`<tr>
      <td>${r.id}</td><td>${val(r.account_name)}</td>
      <td><strong>${val(r.cargo_name)}</strong></td><td>${val(r.cargo_type)}</td>
      <td>${val(r.loading_port)}</td><td>${val(r.discharge_port)}</td>
      <td>${val(r.laycan)}</td><td>${val(r.quantity)}</td>
      <td>${val(r.load_rate)}</td><td>${val(r.discharge_rate)}</td>
      <td>${confPill(r.confidence)}</td><td>${fmtDate(r.created_at)}</td>
      <td>
        <button class="btn-secondary btn-sm" onclick="showPage('match',document.querySelector('[data-page=match]'));prefillMatch('cargo',${r.id})">Match</button>
        <button class="btn-danger" onclick="deleteRec('cargo-vc',${r.id},loadCargoes)">✕</button>
      </td>
    </tr>`).join('')}</tbody>
  </table></div>`;
}

function renderTCTable(records, el) {
  if (!records.length) { el.innerHTML = emptyState('No Cargo TC records yet.'); return; }
  el.innerHTML = `<div style="overflow-x:auto"><table class="data-table">
    <thead><tr>
      <th>ID</th><th>Account</th><th>Cargo</th><th>Type</th>
      <th>Delivery</th><th>Redelivery</th><th>Duration</th><th>Laycan</th>
      <th>Confidence</th><th>Saved</th><th></th>
    </tr></thead>
    <tbody>${records.map(r=>`<tr>
      <td>${r.id}</td><td>${val(r.account_name)}</td>
      <td><strong>${val(r.cargo_name)}</strong></td><td>${val(r.cargo_type)}</td>
      <td>${val(r.delivery_port)}</td><td>${val(r.redelivery_port)}</td>
      <td>${val(r.duration)}</td><td>${val(r.laycan)}</td>
      <td>${confPill(r.confidence)}</td><td>${fmtDate(r.created_at)}</td>
      <td><button class="btn-danger" onclick="deleteRec('cargo-tc',${r.id},loadCargoes)">✕</button></td>
    </tr>`).join('')}</tbody>
  </table></div>`;
}

async function deleteRec(type, id, cb) {
  if (!confirm('Delete this record?')) return;
  await apiFetch('/api/'+type+'/'+id, {method:'DELETE'});
  if (cb) cb();
  loadDashboard();
}

// ============================================================
// MATCH ENGINE
// ============================================================
function onMatchTypeChange() {
  const t = document.getElementById('matchType').value;
  const grp = document.getElementById('matchIdGroup');
  const lbl = document.getElementById('matchIdLabel');
  if (t==='opportunities') {
    grp.style.display = 'none';
  } else {
    grp.style.display = 'block';
    lbl.textContent = t==='vessel' ? 'Vessel Record ID' : 'Cargo VC Record ID';
  }
}

function prefillMatch(type, id) {
  document.getElementById('matchType').value = type;
  document.getElementById('matchId').value   = id;
  onMatchTypeChange();
}

async function runMatch() {
  const type    = document.getElementById('matchType').value;
  const id      = document.getElementById('matchId').value;
  const minScore= document.getElementById('minScore').value || 50;
  const el      = document.getElementById('matchResults');

  el.innerHTML = '<div class="empty-state-sm">⏳ Running match engine...</div>';

  let url;
  if (type==='vessel')        url = `/api/match/vessel/${id}?top_n=20`;
  else if (type==='cargo')    url = `/api/match/cargo/${id}?top_n=20`;
  else                        url = `/api/match/opportunities?min_score=${minScore}&limit=30`;

  const res = await apiFetch(url);
  if (!res || !res.ok) { el.innerHTML = emptyStateSm('Error — check IDs and try again.'); return; }
  const data = await res.json();

  if (type==='opportunities') {
    renderOpportunities(data.opportunities||[], el);
  } else {
    const matches = data.matches||[];
    if (!matches.length) { el.innerHTML = emptyStateSm('No matches found above score threshold.'); return; }
    renderMatches(matches, type, data, el);
  }
}

function renderOpportunities(opps, el) {
  if (!opps.length) { el.innerHTML = emptyStateSm('No opportunities found. Process more emails first.'); return; }
  el.innerHTML = `<p style="font-size:.82rem;color:var(--muted);margin-bottom:.75rem">${opps.length} opportunities found</p>`
    + opps.map(o => matchCard(
        `🚢 ${esc(o.vessel_name||'Vessel #'+o.vessel_id)} → ${esc(o.cargo_name||'Cargo')}
         <span class="match-type-badge ${o.match_type==='CARGO_VC'?'mt-vc':'mt-tc'}">${o.match_type}</span>`,
        `Port: ${esc(o.vessel_port||'—')} · DWT: ${o.vessel_dwt?o.vessel_dwt.toLocaleString():'—'}`,
        `Load: ${esc(o.loading_port||'—')} → Disch: ${esc(o.discharge_port||'—')} · Laycan: ${esc(o.laycan||'—')}`,
        o.score, o.score_breakdown
    )).join('');
}

function renderMatches(matches, type, meta, el) {
  const header = type==='vessel'
    ? `Matches for <strong>${esc(meta.vessel_name||'Vessel #'+meta.vessel_id)}</strong> — ${esc(meta.open_port||'')} · ${esc(meta.open_date||'')} · DWT ${meta.vessel_dwt?meta.vessel_dwt.toLocaleString():'—'}`
    : `Matches for <strong>${esc(meta.cargo_name||'Cargo #'+meta.cargo_id)}</strong> — ${esc(meta.loading_port||'')} → ${esc(meta.discharge_port||'')} · ${esc(meta.laycan||'')}`;
  el.innerHTML = `<p style="font-size:.82rem;color:var(--muted);margin-bottom:.75rem">${header}</p>`
    + matches.map(m => {
      const title = type==='vessel'
        ? `📦 ${esc(m.cargo_name||'Cargo #'+m.cargo_id)} <span class="match-type-badge ${m.match_type==='CARGO_VC'?'mt-vc':'mt-tc'}">${m.match_type}</span>`
        : `🚢 ${esc(m.vessel_name||'Vessel #'+m.vessel_id)}`;
      const sub1 = type==='vessel'
        ? `Load: ${esc(m.loading_port||'—')} → Disch: ${esc(m.discharge_port||'—')}`
        : `Port: ${esc(m.open_port||'—')} · DWT: ${m.vessel_size_dwt?m.vessel_size_dwt.toLocaleString():'—'}`;
      const sub2 = `Laycan: ${esc(m.laycan||'—')}${m.quantity?' · Qty: '+esc(m.quantity):''}${m.duration?' · Dur: '+esc(m.duration):''}`;
      return matchCard(title, sub1, sub2, m.score, m.score_breakdown);
    }).join('');
}

function matchCard(title, sub1, sub2, score, breakdown) {
  const bd = breakdown || {};
  return `<div class="match-item">
    <div class="match-body">
      <div class="match-title">${title}</div>
      <div class="match-meta">${sub1}</div>
      <div class="match-meta">${sub2}</div>
      <div class="match-breakdown">
        <span class="match-sub">Port: ${bd.port_match||0}</span>
        <span class="match-sub">Size: ${bd.size_fit||0}</span>
        <span class="match-sub">Date: ${bd.date_overlap||0}</span>
        <span class="match-sub">Type: ${bd.cargo_type_fit||0}</span>
      </div>
    </div>
    <div>${scoreBadge(score)}</div>
  </div>`;
}

// ============================================================
// GLOBAL SEARCH
// ============================================================
async function globalSearchRun() {
  const q   = document.getElementById('searchBig').value.trim();
  const cat = document.getElementById('searchCatBig').value;
  const el  = document.getElementById('searchResults');
  if (!q) { el.innerHTML = ''; return; }
  el.innerHTML = '<div class="empty-state-sm">Searching...</div>';
  const url = '/api/search?q='+encodeURIComponent(q)+(cat?'&category='+cat:'');
  const res = await apiFetch(url);
  if (!res) return;
  const d = await res.json();
  let html = '';
  if (d.tonnage?.length) {
    html += `<div class="search-results-section"><h3>🚢 Vessels (${d.tonnage.length})</h3>`;
    html += d.tonnage.map(r=>`<div class="match-item">
      <div class="match-body">
        <div class="match-title">${esc(r.vessel_name||'—')}</div>
        <div class="match-meta">Port: ${esc(r.open_port||'—')} · Date: ${esc(r.open_date||'—')} · DWT: ${r.vessel_size_dwt?r.vessel_size_dwt.toLocaleString():'—'}</div>
      </div>
      <span class="badge badge-TONNAGE">Tonnage</span>
    </div>`).join('') + '</div>';
  }
  if (d.cargo_vc?.length) {
    html += `<div class="search-results-section"><h3>📦 Cargo VC (${d.cargo_vc.length})</h3>`;
    html += d.cargo_vc.map(r=>`<div class="match-item">
      <div class="match-body">
        <div class="match-title">${esc(r.cargo_name||'—')}</div>
        <div class="match-meta">${esc(r.loading_port||'—')} → ${esc(r.discharge_port||'—')} · Laycan: ${esc(r.laycan||'—')}</div>
      </div>
      <span class="badge badge-CARGO_VC">Cargo VC</span>
    </div>`).join('') + '</div>';
  }
  if (d.cargo_tc?.length) {
    html += `<div class="search-results-section"><h3>⏱ Cargo TC (${d.cargo_tc.length})</h3>`;
    html += d.cargo_tc.map(r=>`<div class="match-item">
      <div class="match-body">
        <div class="match-title">${esc(r.cargo_name||'—')}</div>
        <div class="match-meta">Delivery: ${esc(r.delivery_port||'—')} · Duration: ${esc(r.duration||'—')}</div>
      </div>
      <span class="badge badge-CARGO_TC">Cargo TC</span>
    </div>`).join('') + '</div>';
  }
  if (!html) html = emptyStateSm('No results found for "'+esc(q)+'"');
  el.innerHTML = html;
}

// ============================================================
// INIT
// ============================================================
document.addEventListener('DOMContentLoaded', () => {
  if (document.getElementById('userLabel')) {
    document.getElementById('userLabel').textContent = _user;
  }
  loadDashboard();

  // Global search on enter
  const gs = document.getElementById('globalSearch');
  if (gs) gs.addEventListener('keydown', e => {
    if (e.key==='Enter') {
      document.getElementById('searchBig').value = gs.value;
      showPage('search', document.querySelector('[data-page=search]'));
      globalSearchRun();
    }
  });
});
