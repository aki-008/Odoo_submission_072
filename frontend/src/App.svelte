<script lang="ts">
  import { onMount } from 'svelte';
  import { api, inr } from './lib/api';

  let tab = $state('dashboard');
  let err = $state(''); let ok = $state('');
  let farmers: any[] = $state([]); let fields: any[] = $state([]); let machines: any[] = $state([]);
  let operators: any[] = $state([]); let bookings: any[] = $state([]); let jobs: any[] = $state([]);
  let tools: any[] = $state([]); let issues: any[] = $state([]); let spares: any[] = $state([]);
  let breakdowns: any[] = $state([]); let invoices: any[] = $state([]); let dieselLogs: any[] = $state([]);
  let dash: any = $state(null); let period = $state('season');
  let services: Record<string, any> = $state({});
  const BIGHA = 0.27; // MP bigha → acre (district-varying; shown in UI)

  async function act(fn: () => Promise<any>, done = 'Done ✓') {
    err = ''; ok = '';
    try { const r = await fn(); if (r?.hindi_sms) ok = done + ' — SMS: ' + r.hindi_sms; else if (r?.message) ok = done + ' ' + r.message; else ok = done; await loadAll(); return r; }
    catch (e: any) { err = e.message; }
  }
  async function loadAll() {
    const [h, f, fl, m, o, b, j, t, ti, s, br, inv, dl, d] = await Promise.all([
      api.get('/api/health'), api.get('/api/farmers'), api.get('/api/fields'), api.get('/api/machines'),
      api.get('/api/operators'), api.get('/api/bookings'), api.get('/api/jobs'), api.get('/api/tools'),
      api.get('/api/tool-issues'), api.get('/api/spares'), api.get('/api/breakdowns'), api.get('/api/invoices'),
      api.get('/api/diesel'), api.get(`/api/dashboard?period=${period}`),
    ]);
    services = h.services; farmers = f; fields = fl; machines = m; operators = o; bookings = b;
    jobs = j; tools = t; issues = ti; spares = s; breakdowns = br; invoices = inv; dieselLogs = dl; dash = d;
    for (const bk of b) assign[bk.id] ??= { machine_id: 0, operator_id: 0, start: '', end: '' };
    for (const i of ti) retDamage[i.id] ??= 0;
    for (const iv of inv) pay[iv.id] ??= { amount: 0, method: 'cash' };
  }
  // ---- auth (landing + login/signup shown until logged in) ----
  let user: any = $state(null); let authReady = $state(false);
  let authMode = $state<'login' | 'register'>('login');
  let authForm = $state({ name: '', email: '', password: '', role: 'staff' });
  async function init() {
    if (localStorage.getItem('dharti_token')) {
      try { user = await api.get('/api/auth/me'); } catch { localStorage.removeItem('dharti_token'); }
    }
    authReady = true;
    if (user) await loadAll();
  }
  onMount(init);
  async function doAuth() {
    err = ''; ok = '';
    const path = authMode === 'register' ? '/api/auth/register' : '/api/auth/login';
    const body = authMode === 'register' ? authForm : { email: authForm.email, password: authForm.password };
    const r = await api.post(path, body);
    localStorage.setItem('dharti_token', r.token); user = r.user;
    ok = `Welcome, ${user.name} (${user.role}) ✓`;
    await loadAll();
  }
  async function submitAuth(e: Event) { e.preventDefault(); try { await doAuth(); } catch (ex: any) { err = ex.message; } }
  async function demoLogin() { authMode = 'login'; authForm.email = 'owner@dharti.in'; authForm.password = 'dharti123'; try { await doAuth(); } catch (ex: any) { err = ex.message; } }
  function logout() { localStorage.removeItem('dharti_token'); user = null; tab = 'dashboard'; }

  // ---- forms (all $state) ----
  let nf = $state({ name: '', phone: '', village: '', group_name: '', group_discount_pct: 0 });
  let nfield = $state({ farmer_id: 0, name: 'Main field', village: '', acres: 0, bigha: 0 });
  let nb = $state({ farmer_id: 0, field_id: 0, service: 'tractor_rotavator', crop: 'soybean', source: 'call', requested_date: '', est_qty: 0, notes: '' });
  let assign = $state<Record<number, any>>({});
  let job = $state({ booking_id: 0, start_meter: 0, end_meter: 0, stuck_hours: 0, area_acres: 0, photo_name: '', diesel_litres: 0, farmer_confirmed: false });
  let diesel = $state({ machine_id: 0, booking_id: 0, litres: 0, cost: 0 });
  let issue = $state({ tool_id: 0, farmer_id: 0, expected_return: '', out_condition: 'good', rent_days: 1 });
  let retDamage = $state<Record<number, number>>({});
  let bd = $state({ machine_id: 0, description: '' });
  let pay = $state<Record<number, { amount: number; method: string }>>({});
  let newTool = $state({ name: 'Battery Sprayer', serial: '', kind: 'sprayer' });
  let newSpare = $state({ name: '', qty: 0, min_qty: 1 });

  const farmerFields = (fid: number) => fields.filter((x) => x.farmer_id == fid);
  const scheduled = $derived(bookings.filter((b) => ['scheduled', 'in_progress', 'confirmed'].includes(b.status)));
  const pending = $derived(bookings.filter((b) => b.status === 'pending'));
  const jobHours = $derived(Math.max(0, job.end_meter - job.start_meter - job.stuck_hours));
  function copyShare() { navigator.clipboard?.writeText(dash?.share_summary ?? ''); ok = 'Summary copied — paste it anywhere to share these numbers.'; }
  async function downloadCsv() {
    try {
      const token = localStorage.getItem('dharti_token');
      const r = await fetch(`/api/dashboard/export.csv?period=${period}`, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
      if (!r.ok) throw new Error(`CSV export failed (${r.status})`);
      const blob = await r.blob();
      const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = `dharti-machines-${period}.csv`; a.click();
      ok = 'Machine CSV exported ✓ (pandas, curated)';
    } catch (e: any) { err = e.message; }
  }
</script>

{#if !authReady}
  <p style="padding:2rem;text-align:center">🌾 Loading Dharti Agri Rentals…</p>
{:else if !user}
  <!-- ================= LANDING + AUTH ================= -->
  <div style="background:var(--green);color:#fff;padding:1rem 1.25rem;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:.5rem">
    <b style="font-size:1.1rem">🌾 Dharti Agri Rentals</b>
    <span><a class="btn amber" href="#auth" style="text-decoration:none">Login / Sign up</a></span>
  </div>
  <main style="max-width:1080px;margin:0 auto;padding:2rem 1rem;display:grid;gap:2.5rem">
    {#if err}<div class="err">{err}</div>{/if}{#if ok}<div class="ok">{ok}</div>{/if}
    <section style="text-align:center;padding-top:1rem">
      <h1 style="font-size:2.2rem;margin:.2rem 0">From the first call to the last payment after harvest.</h1>
      <p style="color:var(--mut);max-width:640px;margin:.5rem auto">The digital backbone for a farm machinery rental business that has outgrown phone calls and a khata — serving ~1,200 small farmers across 40 villages near Indore.</p>
      <p><a class="btn" href="#auth" style="text-decoration:none">Get started →</a> <button class="btn ghost" onclick={demoLogin}>▶ Try demo account</button></p>
      <p><small>Demo: owner@dharti.in · dharti123</small></p>
    </section>
    <section class="grid cols3">
      <div class="card"><small>Farmers & villages</small><h2>1,200 · 40</h2></div>
      <div class="card"><small>Fleet</small><h2>8 tractors</h2><small>+ 5 seed drills · 2 harvesters · 2 reapers · 18 tools</small></div>
      <div class="card"><small>Money owed, always visible</small><h2>Live khata</h2><small>per farmer, per village — no GST on machine hire</small></div>
    </section>
    <section>
      <h2>🕒 A year at Dharti — solved</h2>
      <div class="grid cols3">
        {#each [['📞 Calls before monsoon','Every missed call & WhatsApp note becomes a booking. Fields saved once in acres (12 bigha ≠ argument), Hindi confirmation on the farmer’s phone.'],
                ['🌧 After the 100 mm rain','Fair, visible queue. See which machine & operator is free — including drive time between villages. One machine is never promised twice.'],
                ['🚜 Stuck in black soil','Operator records hour-meter, acres & a field photo; farmer confirms on screen. Stuck hours excluded, diesel logged per job. Bill follows the record.'],
                ['🐛 Whitefly in August','Every sprayer checked out/in with condition. ₹300/day, late days billed, damage from the ₹1,000 deposit — rest refunded, no argument.'],
                ['🌾 Wheat harvest','Service by engine hours, spares stocked before season, breakdowns alert the mechanic & waiting farmers. Harvest → straw reaper, protecting Kisan Samman Nidhi.'],
                ['🧾 The owner’s question','Which machines made money? Who still owes? Income & cost per machine, dues by village, operator pay & the 40% harvester subsidy — in one place.']] as [t, d]}
          <div class="card"><h3 style="margin-top:0">{t}</h3><p style="color:var(--mut)">{d}</p></div>
        {/each}
      </div>
    </section>
    <section>
      <h2>💰 Rental rates</h2>
      <div class="grid cols3">
        {#each [['Tractor + Rotavator','₹1,000 / hour','with operator & diesel'],['Seed Drill','₹900 / acre','pulled by our tractor, with operator'],['Combine Harvester','₹2,000 / acre','cuts, threshes & cleans in one pass'],['Small Tools','₹300 / day','battery sprayers & pumps, ₹1,000 deposit']] as [n, r, d]}
          <div class="card"><h3 style="margin:0">{n}</h3><p style="font-size:1.15rem;margin:.35rem 0">{r}</p><small>{d}</small></div>
        {/each}
      </div>
    </section>
    <section id="auth" class="card" style="max-width:440px;margin:0 auto;width:100%">
      <div style="display:flex;gap:.4rem">
        <button class="btn {authMode==='login'?'':'ghost'}" onclick={() => (authMode = 'login')}>Login</button>
        <button class="btn {authMode==='register'?'':'ghost'}" onclick={() => (authMode = 'register')}>Sign up</button>
      </div>
      <h2 style="margin:.8rem 0 .2rem">{authMode === 'login' ? 'Welcome back' : 'Create your account'}</h2>
      <form onsubmit={submitAuth}>
        {#if authMode === 'register'}
          <label>Full name</label><input bind:value={authForm.name} required placeholder="e.g. Ramesh Patel" />
          <label>Role</label><select bind:value={authForm.role}><option value="owner">Owner</option><option value="manager">Manager</option><option value="operator">Operator</option><option value="staff">Staff</option></select>
        {/if}
        <label>Email</label><input type="email" bind:value={authForm.email} required placeholder="you@dharti.in" />
        <label>Password</label><input type="password" bind:value={authForm.password} required minlength="6" placeholder="••••••" />
        <button class="btn" style="width:100%;margin-top:.7rem">{authMode === 'login' ? 'Login →' : 'Sign up →'}</button>
      </form>
      <button class="btn ghost" style="width:100%;margin-top:.5rem" onclick={demoLogin}>▶ Login with demo owner account</button>
    </section>
  </main>
  <footer style="text-align:center;color:var(--mut);padding:1.5rem;font-size:.85rem">Dharti Agri Rentals · Indore · soybean in monsoon, wheat in winter 🌾</footer>
{:else}
<!-- ================= APP (logged in) ================= -->
<header style="background:var(--green);color:#fff;padding:1rem 1.25rem">
  <h1 style="margin:0;font-size:1.35rem">🌾 Dharti Agri Rentals <span style="font-weight:400;font-size:.9rem">— Indore · soybean & wheat seasons</span></h1>
  <p style="margin:.25rem 0 0;opacity:.85;font-size:.88rem">From the first call to the last payment after harvest. No GST on machine hire.</p>
  <nav style="display:flex;gap:.4rem;flex-wrap:wrap;margin-top:.7rem">
    {#each [['dashboard','📊 Owner dashboard'],['bookings','📞 Booking inbox & queue'],['jobs','🚜 Field jobs & diesel'],['tools','🔧 Small tools'],['maintenance','🛠 Maintenance'],['billing','🧾 Khata & billing'],['farmers','👨‍🌾 Farmers & fields']] as [id,label]}
      <button class="btn {tab===id?'amber':'ghost'}" onclick={() => (tab = id)}>{label}</button>
    {/each}
    <span style="margin-left:auto;font-size:.88rem">{user.name} · {user.role} <button class="btn ghost" onclick={logout}>Logout</button></span>
  </nav>
</header>

<main style="max-width:1180px;margin:0 auto;padding:1rem;display:grid;gap:1rem">
  {#if err}<div class="err">{err}</div>{/if}{#if ok}<div class="ok">{ok}</div>{/if}

  {#if tab === 'dashboard'}
    <div style="display:flex;gap:.5rem;flex-wrap:wrap">
      {#each ['today','week','season'] as p}<button class="btn {period===p?'':'ghost'}" onclick={async()=>{period=p; await loadAll();}}>{p}</button>{/each}
      <button class="btn ghost" onclick={copyShare}>📋 Copy share summary</button>
      <button class="btn ghost" onclick={downloadCsv}>⬇ Machine CSV</button>
    </div>
    {#if dash}
      <div class="grid cols3">
        <div class="card"><small>Income ({dash.period})</small><h2>{inr(dash.total_income)}</h2></div>
        <div class="card"><small>Money owed by farmers</small><h2>{inr(dash.total_dues)}</h2><small>{Object.entries(dash.dues_by_village).map(([v,a])=>`${v}: ${inr(Number(a))}`).join(' · ') || 'no dues'}</small></div>
        <div class="card"><small>Pending bookings (fair queue)</small><h2>{dash.pending_bookings}</h2><small>{dash.late_tools} tool issue(s) out (check overdue in Tools)</small></div>
        <div class="card"><small>40% subsidy — {dash.subsidy?.asset}</small><h3>{inr(dash.subsidy?.claim_amount)} claim</h3><small>{dash.subsidy?.status}</small></div>
      </div>
      <div class="card"><h3 style="margin-top:0">Which machines made money, which sat idle?</h3>
        <table><thead><tr><th>Machine</th><th>Status</th><th>Income</th><th>Engine hrs (jobs)</th><th>Diesel est. cost</th><th>Net</th><th>Service</th></tr></thead><tbody>
        {#each dash.machines as m}<tr><td>{m.machine}</td><td><span class="pill {m.status==='breakdown'?'red':m.status==='busy'?'amber':'grey'}">{m.status}</span></td>
          <td>{inr(m.income)}</td><td>{m.engine_hours}</td><td>{inr(m.running_cost_est)}</td><td>{inr(m.net)}</td>
          <td>{#if m.service_due}<span class="pill red">SERVICE DUE</span>{:else}ok{/if}</td></tr>{/each}</tbody></table>
      </div>
      <div class="grid cols2">
        <div class="card"><h3 style="margin-top:0">Operator pay (by hours worked)</h3>
          {#each dash.operator_pay as o}<p>{o.operator} — {inr(o.pay)}</p>{:else}<p>No completed jobs yet this period.</p>{/each}</div>
        <div class="card"><h3 style="margin-top:0">Today's alerts</h3>
          {#each machines.filter((m:any)=>m.service_due) as m}<p>⚠ {m.name}: service due ({m.hours_since_service}h since last, interval {m.service_interval}h)</p>{/each}
          {#each breakdowns.filter((b:any)=>b.status!=='resolved') as b}<p>🚨 Breakdown: {b.machine_name} — {b.description} (mechanic notified: {b.mechanic_notified?'yes':'no'}, {b.farmers_notified} farmer(s) told)</p>{/each}
          {#each spares.filter((s:any)=>s.low) as s}<p>📦 Low spare: {s.name} — {s.qty} left (min {s.min_qty})</p>{/each}
        </div>
      </div>
    {/if}
  {/if}

  {#if tab === 'bookings'}
    <div class="grid cols2">
      <form class="card" onsubmit={(e)=>{e.preventDefault(); act(()=>api.post('/api/bookings',{...nb, booking_id:undefined}),'Booking request saved (no request lost — even a missed call). Hindi confirmation:');}}>
        <h3 style="margin-top:0">New booking request</h3>
        <label>Source</label><select bind:value={nb.source}><option value="call">Phone call</option><option value="missed_call">Missed call</option><option value="whatsapp">WhatsApp voice note</option><option value="walkin">Walk-in</option></select>
        <label>Farmer</label><select bind:value={nb.farmer_id} required><option value={0}>— select farmer —</option>{#each farmers as f}<option value={f.id}>{f.name} · {f.village}{f.group_discount_pct?` · group −${f.group_discount_pct}%`:''}</option>{/each}</select>
        <label>Field (saved once in acres — returning farmer never repeats it)</label><select bind:value={nb.field_id}><option value={0}>— select field —</option>{#each farmerFields(nb.farmer_id) as f}<option value={f.id}>{f.name} · {f.acres} acres · {f.village}</option>{/each}</select>
        <label>Service</label><select bind:value={nb.service}>{#each Object.entries(services) as [k,v]}<option value={k}>{v.label} — {inr(v.rate)}/{v.unit}</option>{/each}</select>
        <label>Crop</label><select bind:value={nb.crop}><option>soybean</option><option>wheat</option><option>other</option></select>
        <label>Date needed</label><input type="date" bind:value={nb.requested_date} required />
        <label>Notes (e.g. “sarpanch's cousin — same fair queue, no jumping”)</label><input bind:value={nb.notes} placeholder="12 bigha reported…" />
        <button class="btn" style="margin-top:.6rem">Save request</button>
      </form>
      <div class="card"><h3 style="margin-top:0">Fair queue — everyone can see the order</h3>
        <p><small>First-come-first-served by request time. Assigning checks machine & operator conflicts incl. 60-min drive time between villages.</small></p>
        {#each pending as b,i}<p><b>#{i+1}</b> {b.farmer_name} ({b.village}) — {services[b.service]?.label} · {b.field_acres} acres · {b.crop} · {b.requested_date} · via {b.source}</p>
          <p><small>{b.hindi_sms}</small></p>{:else}<p>No pending requests.</p>{/each}
      </div>
    </div>
    <div class="card"><h3 style="margin-top:0">Assign machine + operator (conflict-safe)</h3>
      {#each bookings as b}
        <div style="border-bottom:1px solid var(--line);padding:.6rem 0">
          <b>#{b.id}</b> {b.farmer_name} — {b.service} · <span class="pill grey">{b.status}</span>
          {#if b.scheduled_start}<small> · {new Date(b.scheduled_start).toLocaleString()} → {new Date(b.scheduled_end).toLocaleString()}</small>{/if}
          {#if ['pending'].includes(b.status)}
            <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:.5rem;margin-top:.4rem">
              <select bind:value={assign[b.id].machine_id}><option value={0}>machine…</option>{#each machines.filter((m:any)=>['tractor','seed_drill','harvester','straw_reaper'].includes(m.mtype)) as m}<option value={m.id}>{m.name} ({m.status})</option>{/each}</select>
              <select bind:value={assign[b.id].operator_id}><option value={0}>operator…</option>{#each operators as o}<option value={o.id}>{o.name} ({o.status})</option>{/each}</select>
              <input type="datetime-local" bind:value={assign[b.id].start} /><input type="datetime-local" bind:value={assign[b.id].end} />
              <button class="btn" onclick={()=>act(()=>api.post(`/api/bookings/${b.id}/assign`,{machine_id:assign[b.id].machine_id,operator_id:assign[b.id].operator_id,scheduled_start:assign[b.id].start,scheduled_end:assign[b.id].end}),'Assigned ✓ (Hindi SMS queued).')}>Assign</button>
            </div>{/if}
        </div>{/each}
    </div>
    <div class="card"><h3 style="margin-top:0">Schedule at a glance</h3>
      {#each scheduled as b}<p>{new Date(b.scheduled_start).toLocaleString()} — {machines.find((m:any)=>m.id==b.machine_id)?.name} + {operators.find((o:any)=>o.id==b.operator_id)?.name} → {b.farmer_name} ({b.village}) · {b.service}</p>{:else}<p>Nothing scheduled yet.</p>{/each}
    </div>
  {/if}

  {#if tab === 'jobs'}
    <div class="grid cols2">
      <form class="card" onsubmit={(e)=>{e.preventDefault(); act(async()=>{ const r=await api.post('/api/jobs',{...job,booking_id:Number(job.booking_id)}); if(r.followup) ok='🍃 '+r.followup.reason; return r;},'Job recorded — bill created:');}}>
        <h3 style="margin-top:0">Operator job record (on their phone)</h3>
        <label>Booking</label><select bind:value={job.booking_id} required><option value={0}>— scheduled booking —</option>{#each scheduled as b}<option value={b.id}>#{b.id} {b.farmer_name} · {b.service}</option>{/each}</select>
        <div class="grid" style="grid-template-columns:1fr 1fr;gap:.5rem">
          <span><label>Start hour-meter</label><input type="number" step="0.1" bind:value={job.start_meter} /></span>
          <span><label>End hour-meter</label><input type="number" step="0.1" bind:value={job.end_meter} /></span>
        </div>
        <label>Stuck / idle hours (excluded from bill — e.g. wet black soil)</label><input type="number" step="0.1" bind:value={job.stuck_hours} />
        <label>Area covered (acres) — ends bigha arguments</label><input type="number" step="0.1" bind:value={job.area_acres} />
        <label>Photo of finished field (file name for MVP)</label><input bind:value={job.photo_name} placeholder="field-photo.jpg" />
        <label>Diesel used this job (litres)</label><input type="number" step="0.1" bind:value={job.diesel_litres} />
        <label><input type="checkbox" style="width:auto" bind:checked={job.farmer_confirmed} /> Farmer confirmed on screen ✓</label>
        <p><small>Billable hours: <b>{jobHours}</b> — bill follows from what was recorded.</small></p>
        <button class="btn">Complete job & bill</button>
      </form>
      <form class="card" onsubmit={(e)=>{e.preventDefault(); act(()=>api.post('/api/diesel',{...diesel,booking_id:Number(diesel.booking_id)||null}),'Diesel noted against machine & job ✓');}}>
        <h3 style="margin-top:0">Diesel fill</h3>
        <label>Machine</label><select bind:value={diesel.machine_id}><option value={0}>—</option>{#each machines as m}<option value={m.id}>{m.name}</option>{/each}</select>
        <label>Job / booking (optional)</label><select bind:value={diesel.booking_id}><option value={0}>— yard fill —</option>{#each bookings as b}<option value={b.id}>#{b.id} {b.farmer_name}</option>{/each}</select>
        <label>Litres</label><input type="number" step="0.1" bind:value={diesel.litres} />
        <label>Cost ₹</label><input type="number" bind:value={diesel.cost} />
        <button class="btn amber" style="margin-top:.5rem">Log diesel</button>
        <p><small>{#each dieselLogs.slice(0,5) as d}{d.litres}L · {/each}</small></p>
      </form>
    </div>
    <div class="card"><h3 style="margin-top:0">Completed jobs</h3>
      <table><thead><tr><th>Booking</th><th>Hours</th><th>Acres</th><th>Photo</th><th>Farmer confirmed</th><th>Amount</th></tr></thead><tbody>
      {#each jobs as j}<tr><td>#{j.booking_id}</td><td>{j.hours}{#if j.stuck_hours} ({j.stuck_hours}h stuck excluded){/if}</td><td>{j.area_acres}</td><td>{j.photo_name||'—'}</td><td>{j.farmer_confirmed?'✓':'—'}</td><td>{inr(j.amount)}</td></tr>{/each}</tbody></table>
    </div>
  {/if}

  {#if tab === 'tools'}
    <div class="grid cols2">
      <form class="card" onsubmit={(e)=>{e.preventDefault(); act(()=>api.post('/api/tool-issues',issue),'Checked out ✓ ₹1,000 deposit taken.');}}>
        <h3 style="margin-top:0">Check out a tool</h3>
        <label>Tool</label><select bind:value={issue.tool_id}><option value={0}>— available —</option>{#each tools.filter((t:any)=>t.status==='available') as t}<option value={t.id}>{t.name} {t.serial}</option>{/each}</select>
        <label>Farmer</label><select bind:value={issue.farmer_id}><option value={0}>—</option>{#each farmers as f}<option value={f.id}>{f.name} · {f.village}</option>{/each}</select>
        <label>Expected return</label><input type="date" bind:value={issue.expected_return} />
        <label>Days rented</label><input type="number" bind:value={issue.rent_days} />
        <label>Condition out</label><select bind:value={issue.out_condition}><option>good</option><option>worn</option><option>damaged</option></select>
        <button class="btn" style="margin-top:.5rem">Check out (₹300/day, ₹1,000 deposit)</button>
      </form>
      <form class="card" onsubmit={(e)=>{e.preventDefault(); act(()=>api.post('/api/tools',newTool),'Tool added ✓');}}>
        <h3 style="margin-top:0">Add tool to store</h3>
        <label>Name</label><input bind:value={newTool.name} /><label>Serial</label><input bind:value={newTool.serial} />
        <label>Kind</label><select bind:value={newTool.kind}><option>sprayer</option><option>pump</option><option>other</option></select>
        <button class="btn ghost" style="margin-top:.5rem">Add tool</button>
        <p><small>{tools.filter((t:any)=>t.status==='available').length} available · {tools.filter((t:any)=>t.status!=='available').length} out</small></p>
      </form>
    </div>
    <div class="card"><h3 style="margin-top:0">Which tool is with which farmer — and who is late?</h3>
      <table><thead><tr><th>Tool</th><th>Farmer</th><th>Out → due</th><th>Condition out</th><th>Status</th><th>Damage ₹ (from deposit)</th><th></th></tr></thead><tbody>
      {#each issues as i}<tr><td>{i.tool_name} {i.serial}</td><td>{i.farmer_name}</td><td>{i.expected_return}</td><td>{i.out_condition}</td>
        <td>{#if i.returned_at}<span class="pill grey">returned · late {i.late_days}d · refund {inr(1000-(i.damage_charge||0))}</span>{:else if i.overdue}<span class="pill red">OVERDUE — chase farmer</span>{:else}<span class="pill amber">with farmer</span>{/if}</td>
        <td>{#if !i.returned_at}<input type="number" style="width:110px" bind:value={retDamage[i.id]} /> {:else}{inr(i.damage_charge)}{/if}</td>
        <td>{#if !i.returned_at}<button class="btn" onclick={()=>act(()=>api.post(`/api/tool-issues/${i.id}/return`,{in_condition:'good',damage_charge:retDamage[i.id]||0}),'Returned ✓ late days & damage billed, deposit settled.')} >Return</button>{/if}</td></tr>{/each}</tbody></table>
    </div>
  {/if}

  {#if tab === 'maintenance'}
    <div class="grid cols2">
      <div class="card"><h3 style="margin-top:0">Service by engine hours</h3>
        <table><thead><tr><th>Machine</th><th>Meter</th><th>Since service</th><th></th></tr></thead><tbody>
        {#each machines as m}<tr><td>{m.name}<br><small>{m.status}</small></td><td>{m.hour_meter}h</td>
          <td>{m.hours_since_service}h / {m.service_interval}h {#if m.service_due}<span class="pill red">DUE — do not skip season service</span>{/if}</td>
          <td><button class="btn ghost" onclick={()=>act(()=>api.post(`/api/machines/${m.id}/service`,{machine_id:m.id}),'Serviced ✓ clock reset.')} >Mark serviced</button></td></tr>{/each}</tbody></table>
      </div>
      <div>
        <form class="card" onsubmit={(e)=>{e.preventDefault(); act(()=>api.post('/api/breakdowns',bd),'Breakdown reported — mechanic notified, waiting farmers told.');}}>
          <h3 style="margin-top:0">🚨 Report breakdown</h3>
          <label>Machine</label><select bind:value={bd.machine_id}><option value={0}>—</option>{#each machines as m}<option value={m.id}>{m.name}</option>{/each}</select>
          <label>What happened?</label><input bind:value={bd.description} placeholder="Snapped belt mid-field…" />
          <button class="btn" style="margin-top:.5rem;background:var(--red)">Alert mechanic now</button>
          {#each breakdowns as b}<p>{b.machine_name}: {b.description} <span class="pill {b.status==='resolved'?'grey':'red'}">{b.status}</span>
            {#if b.status!=='resolved'}<button class="btn ghost" onclick={()=>act(()=>api.post(`/api/breakdowns/${b.id}/resolve`),'Fixed ✓ machine available.')} >Resolve</button>{/if}</p>{/each}
        </form>
        <form class="card" style="margin-top:1rem" onsubmit={(e)=>{e.preventDefault(); act(()=>api.post('/api/spares',newSpare),'Spare stocked ✓');}}>
          <h3 style="margin-top:0">Spare parts (stock before season)</h3>
          {#each spares as s}<p>{s.name} — {s.qty} {#if s.low}<span class="pill red">LOW (min {s.min_qty})</span>{/if}</p>{/each}
          <div style="display:grid;grid-template-columns:2fr 1fr 1fr auto;gap:.4rem"><input bind:value={newSpare.name} placeholder="part name" /><input type="number" bind:value={newSpare.qty} placeholder="qty" /><input type="number" bind:value={newSpare.min_qty} placeholder="min" /><button class="btn ghost">Add</button></div>
        </form>
      </div>
    </div>
    <div class="card">🍃 <b>Stubble rule:</b> completing a Combine Harvester job automatically suggests a <b>Straw Reaper</b> booking — farmers caught burning stubble lose Kisan Samman Nidhi & MSP sales for a year.</div>
  {/if}

  {#if tab === 'billing'}
    <div class="card"><h3 style="margin-top:0">One clear bill per farmer (no GST on farm machine hire) · khata</h3>
      <table><thead><tr><th>#</th><th>Farmer / village</th><th>Bill lines</th><th>Amount</th><th>Paid</th><th>Balance</th><th>Record payment</th><th></th></tr></thead><tbody>
      {#each invoices as inv}
        <tr><td>#{inv.id}</td><td>{inv.farmer_name}<br><small>{inv.village}</small></td><td><small>{inv.lines}</small></td>
        <td>{inr(inv.amount)}</td><td>{inr(inv.paid)}</td><td><b>{inr(inv.balance)}</b> <span class="pill {inv.status==='paid'?'grey':inv.status==='partial'?'amber':'red'}">{inv.status}</span></td>
        <td><div style="display:flex;gap:.3rem"><input type="number" style="width:90px" bind:value={pay[inv.id].amount} placeholder="₹" />
          <select style="width:110px" bind:value={pay[inv.id].method}><option>cash</option><option>upi</option><option>mandi</option></select></div>
          <small>mandi = pays after crop sale</small></td>
        <td><button class="btn" onclick={()=>act(()=>api.post('/api/payments',{invoice_id:inv.id,amount:pay[inv.id].amount,method:pay[inv.id].method}),'Payment recorded ✓')}>Record</button>
          {#if inv.balance>0}<button class="btn ghost" onclick={()=>act(()=>api.post(`/api/invoices/${inv.id}/remind`),'Reminder sent ( Hindi SMS ):')} >Remind ({inv.reminders})</button>{/if}</td></tr>
      {/each}</tbody></table>
    </div>
  {/if}

  {#if tab === 'farmers'}
    <div class="grid cols2">
      <form class="card" onsubmit={(e)=>{e.preventDefault(); act(()=>api.post('/api/farmers',nf),'Farmer added ✓');}}>
        <h3 style="margin-top:0">Add farmer</h3>
        <label>Name</label><input bind:value={nf.name} required /><label>Phone</label><input bind:value={nf.phone} />
        <label>Village</label><input bind:value={nf.village} placeholder="Borda / Hatod / Sanwer…" />
        <label>Group (e.g. Sarpanch group)</label><input bind:value={nf.group_name} />
        <label>Agreed group discount %</label><input type="number" bind:value={nf.group_discount_pct} />
        <button class="btn" style="margin-top:.5rem">Add farmer</button>
      </form>
      <form class="card" onsubmit={(e)=>{e.preventDefault(); const acres = nfield.acres || +(nfield.bigha * BIGHA).toFixed(2); act(()=>api.post('/api/fields',{farmer_id:Number(nfield.farmer_id),name:nfield.name,village:nfield.village,acres}),`Field saved once in acres (${acres} ac) — farmer never repeats it ✓`);}}>
        <h3 style="margin-top:0">Add / save a field</h3>
        <label>Farmer</label><select bind:value={nfield.farmer_id}><option value={0}>—</option>{#each farmers as f}<option value={f.id}>{f.name}</option>{/each}</select>
        <label>Field name</label><input bind:value={nfield.name} /><label>Village</label><input bind:value={nfield.village} />
        <label>Size in acres (canonical)</label><input type="number" step="0.1" bind:value={nfield.acres} />
        <label>…or in bigha (MP: 1 bigha ≈ {BIGHA} acre, varies by district)</label><input type="number" step="0.5" bind:value={nfield.bigha} />
        {#if nfield.bigha}<p><small>{nfield.bigha} bigha ≈ {(nfield.bigha*BIGHA).toFixed(2)} acres</small></p>{/if}
        <button class="btn" style="margin-top:.5rem">Save field</button>
      </form>
    </div>
    <div class="card"><h3 style="margin-top:0">Farmers & their saved fields</h3>
      {#each farmers as f}<p><b>{f.name}</b> · {f.village} · {f.phone} {#if f.group_discount_pct}<span class="pill amber">{f.group_name} −{f.group_discount_pct}%</span>{/if}
        <br><small>{f.fields?.map((x:any)=>`${x.name}: ${x.acres} ac (${x.village})`).join(' · ') || 'no fields yet'}</small></p>{/each}
    </div>
  {/if}
</main>
<footer style="text-align:center;color:var(--mut);padding:1rem;font-size:.85rem">MVP assumption flags: 1 MP bigha ≈ 0.27 acre (district-varying) · Straw Reaper ₹800/acre (not priced in brief) · diesel ₹95/L estimate in dashboard · photo = file name (no upload yet).</footer>
{/if}
