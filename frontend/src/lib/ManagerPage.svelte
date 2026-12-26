<script lang="ts">
  import { onMount, onDestroy } from 'svelte';
  import { api, inr } from './api';

  let {
    bookings = [], machines = [], operators = [], farmers = [], tools = [], issues = [],
    spares = [], breakdowns = [], services = {}, assign = {}, operatorLogs = [], bighaFactor = 0.27,
    act, refresh, go,
  }: any = $props();

  // ---- live availability (auto-refresh) ----
  let live = $state(true);
  let lastUpdated = $state('');
  let timer: any;
  async function refreshNow() { await refresh(); lastUpdated = new Date().toLocaleTimeString('en-IN'); }
  onMount(() => { lastUpdated = new Date().toLocaleTimeString('en-IN'); timer = setInterval(() => { if (live) refreshNow(); }, 30000); });
  onDestroy(() => clearInterval(timer));

  // ---- derived live picture ----
  const pending = $derived(bookings.filter((b: any) => b.status === 'pending'));
  const scheduled = $derived(bookings.filter((b: any) => ['scheduled', 'in_progress', 'confirmed'].includes(b.status)));
  const isToday = (iso: string) => !!iso && new Date(iso).toDateString() === new Date().toDateString();
  const todaysJobs = $derived(scheduled.filter((b: any) => isToday(b.scheduled_start)));
  const machineName = (id: number) => machines.find((m: any) => m.id == id)?.name ?? '—';
  const operatorName = (id: number) => operators.find((o: any) => o.id == id)?.name ?? '—';
  const fmt = (iso: string) => (iso ? new Date(iso).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) : '—');
  function nextJob(key: string, id: number) {
    const mine = scheduled.filter((b: any) => b[key] == id && b.scheduled_start);
    mine.sort((a: any, b: any) => +new Date(a.scheduled_start) - +new Date(b.scheduled_start));
    return mine[0] ?? null;
  }
  const serviceDue = $derived(machines.filter((m: any) => m.service_due));
  const openBreakdowns = $derived(breakdowns.filter((b: any) => b.status !== 'resolved'));
  const lowSpares = $derived(spares.filter((s: any) => s.low));
  const overdueTools = $derived(issues.filter((i: any) => i.overdue && !i.returned_at));
  const sourceIcon: Record<string, string> = { call: '📞 Call', missed_call: '☎️ Missed call', whatsapp: '💬 WhatsApp', walkin: '🚶 Walk-in', app: '📱 Farmer app' };
  const phoneLinks = (b: any) => (b.farmer_phone ? `<a href="tel:${b.farmer_phone}">📞 ${b.farmer_phone}</a> · <a href="https://wa.me/91${b.farmer_phone}" target="_blank" rel="noreferrer">WhatsApp</a>` : 'no phone on record');
  function copyText(text: string, label: string) { navigator.clipboard?.writeText(text); act(async () => ({}), label + ' copied ✓'); }
  function todaysSummary() {
    return ['Dharti — today\'s schedule:', ...(todaysJobs.length ? todaysJobs.map((b: any) => `• ${fmt(b.scheduled_start)} — ${machineName(b.machine_id)} + ${operatorName(b.operator_id)} → ${b.farmer_name} (${b.village}), ${services[b.service]?.label ?? b.service}`) : ['• No jobs scheduled today'])].join('\n');
  }

  // ---- incoming request: quick add (manager takes a call) ----
  let nb = $state({ farmer_id: 0, field_id: 0, service: 'tractor_rotavator', crop: 'soybean', source: 'call', requested_date: '', est_qty: 0, notes: '' });
  const fieldsOf = (fid: number) => farmers.find((f: any) => f.id == fid)?.fields ?? [];

  // ---- assign drafts (shared object owned by App) ----
  const draft = (id: number) => (assign[id] ??= { machine_id: 0, operator_id: 0, start: '', end: '' });

  // ---- rain / delay rescheduling ----
  const REASONS = ['🌧️ Rain', '🌧️ Heavy rain / waterlogged field', '🚜 Machine delay', '👨‍🌾 Farmer requested', '🔧 Other delay'];
  let reason = $state(REASONS[0]);
  let bulkDays = $state(1);
  let newSlot: Record<number, string> = $state({});
  const shiftOne = (id: number, days: number) => act(() => api.post(`/api/bookings/${id}/reschedule`, { days, reason }), `Booking #${id} shifted +${days} day(s) — Hindi SMS to farmer:`);
  const shiftTo = (id: number) => newSlot[id] ? act(() => api.post(`/api/bookings/${id}/reschedule`, { new_start: new Date(newSlot[id]).toISOString(), reason }), `Booking #${id} moved — Hindi SMS to farmer:`) : act(async () => { throw new Error('Pick a new date/time first'); });

  // ---- bigha ⇄ acres box ----
  let bigha = $state(0); let acres = $state(0); let factor = $state(bighaFactor);
  let estService = $state('seed_drill');
  const setBigha = (v: number) => { bigha = v; acres = +(v * factor).toFixed(2); };
  const setAcres = (v: number) => { acres = v; bigha = factor ? +(v / factor).toFixed(2) : 0; };
  const estCost = $derived(services[estService] && services[estService].unit === 'acre' ? acres * services[estService].rate : 0);

  // ---- operator logins, logs, leaves & salary ----
  let newOp = $state({ name: '', phone: '', hourly_wage: 150, email: '', password: '' });
  let acct = $state({ operator_id: 0, email: '', password: '' });
  let salaryPay = $state<Record<number, number>>({});
  let lastCred = $state<{ name: string; email: string; password: string } | null>(null);
  const genPassword = () => Math.random().toString(36).slice(2, 10) + '7';
  async function createOperatorLogin(e: Event) {
    e.preventDefault();
    const cred = { name: newOp.name, email: newOp.email.trim().toLowerCase(), password: newOp.password };
    await act(async () => {
      const r = await api.post('/api/operators', { ...newOp, hourly_wage: Number(newOp.hourly_wage), email: cred.email });
      lastCred = cred;
      newOp = { name: '', phone: '', hourly_wage: 150, email: '', password: '' };
      return r;
    }, 'Operator & login created:');
  }
  async function saveOperatorAccount(e: Event) {
    e.preventDefault();
    if (!acct.operator_id) { await act(async () => { throw new Error('Pick an operator first.'); }, ''); return; }
    const op = operators.find((o: any) => o.id == acct.operator_id);
    const cred = { name: op?.name ?? 'Operator', email: acct.email.trim().toLowerCase(), password: acct.password };
    await act(async () => {
      const r = await api.post(`/api/operators/${acct.operator_id}/account`, { email: cred.email, password: cred.password });
      lastCred = cred;
      acct = { operator_id: 0, email: '', password: '' };
      return r;
    }, 'Login saved:');
  }
  async function logSalary(o: any) {
    const amount = Number(salaryPay[o.id] || 0);
    await act(async () => {
      if (!amount) throw new Error('Enter the salary amount to log first.');
      const r = await api.post(`/api/operators/${o.id}/salary`, { amount });
      salaryPay[o.id] = 0;
      return r;
    }, 'Salary payment logged:');
  }
  function pickAccount(o: any) {
    acct.operator_id = o.id;
    acct.email = o.login_email || '';
    acct.password = '';
    document.getElementById('operator-account-form')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
  function copyCred() {
    if (!lastCred) return;
    navigator.clipboard?.writeText(`${lastCred.name} — Login ID: ${lastCred.email} · Password: ${lastCred.password}`);
    act(async () => ({}), 'Login details copied ✓');
  }
  const logPill = (kind: string) => kind === 'login' ? '' : kind === 'work' ? 'amber' : kind === 'salary' ? '' : kind === 'leave' ? 'grey' : 'grey';
</script>

<div style="display:grid;gap:1rem">
  <!-- ===== header / live strip ===== -->
  <div style="display:flex;gap:.6rem;flex-wrap:wrap;align-items:center">
    <div>
      <h2 style="margin:0">🗂️ Manager desk</h2>
      <small style="color:var(--muted)">Incoming requests · live fleet & manpower · rain-day rescheduling — all in one place.</small>
    </div>
    <span style="flex:1"></span>
    <label style="display:flex;gap:.4rem;align-items:center;margin:0"><input type="checkbox" style="width:auto" bind:checked={live} /> Live (auto-refresh 30s)</label>
    <button class="btn ghost" onclick={refreshNow}>↻ Refresh now</button>
    {#if lastUpdated}<small style="color:var(--muted)">Updated {lastUpdated}</small>{/if}
  </div>

  <div class="grid cols3">
    <div class="card"><small>Incoming requests waiting</small><h2 style="margin:.2rem 0">{pending.length}</h2><small>fair FIFO queue — first come, first served</small></div>
    <div class="card"><small>Machines live</small><h2 style="margin:.2rem 0">{machines.filter((m: any) => m.status === 'available').length} free · {machines.filter((m: any) => m.status === 'busy').length} busy · {machines.filter((m: any) => m.status === 'breakdown').length} broken</h2><small>of {machines.length} machines</small></div>
    <div class="card"><small>Manpower live</small><h2 style="margin:.2rem 0">{operators.filter((o: any) => o.status === 'available').length} free · {operators.filter((o: any) => o.status === 'on_job').length} on job · {operators.filter((o: any) => o.status === 'on_leave').length} on leave</h2><small>of {operators.length} operators</small></div>
    <div class="card"><small>Jobs today</small><h2 style="margin:.2rem 0">{todaysJobs.length}</h2><button class="btn ghost" onclick={() => copyText(todaysSummary(), 'Today\'s schedule')}>📋 Copy today's schedule</button></div>
  </div>

  <!-- ===== incoming requests ===== -->
  <div class="grid cols2">
    <div class="card">
      <h3 style="margin-top:0">📥 Incoming requests ({pending.length})</h3>
      {#each pending as b, i}
        <div style="border-bottom:1px solid var(--line);padding:.7rem 0">
          <b>#{i + 1}</b> {b.farmer_name} <small>({b.village})</small> <span class="pill amber">{sourceIcon[b.source] ?? b.source}</span>
          <p style="margin:.3rem 0">{services[b.service]?.label ?? b.service} · {b.field_acres} acres (≈ {(b.field_acres / factor).toFixed(1)} bigha) · {b.crop} · needed {b.requested_date}</p>
          <p style="margin:.2rem 0"><small>{@html phoneLinks(b)}</small></p>
          {#if b.notes}<p style="margin:.2rem 0"><small>“{b.notes}”</small></p>{/if}
          <p style="margin:.2rem 0"><small>{b.hindi_sms}</small></p>
          <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:.5rem;margin-top:.4rem">
            <select value={draft(b.id).machine_id} onchange={(e) => (draft(b.id).machine_id = Number(e.currentTarget.value))} aria-label="Machine"><option value={0}>machine…</option>{#each machines.filter((m: any) => ['tractor', 'seed_drill', 'harvester', 'straw_reaper'].includes(m.mtype) && m.status !== 'breakdown') as m}<option value={m.id}>{m.name} ({m.status})</option>{/each}</select>
            <select value={draft(b.id).operator_id} onchange={(e) => (draft(b.id).operator_id = Number(e.currentTarget.value))} aria-label="Operator"><option value={0}>operator…</option>{#each operators.filter((o: any) => o.status !== 'on_leave') as o}<option value={o.id}>{o.name} ({o.status})</option>{/each}</select>
            <input type="datetime-local" value={draft(b.id).start} oninput={(e) => (draft(b.id).start = e.currentTarget.value)} aria-label="Start" />
            <input type="datetime-local" value={draft(b.id).end} oninput={(e) => (draft(b.id).end = e.currentTarget.value)} aria-label="End" />
            <button class="btn" onclick={() => act(() => api.post(`/api/bookings/${b.id}/assign`, { machine_id: draft(b.id).machine_id, operator_id: draft(b.id).operator_id, scheduled_start: draft(b.id).start, scheduled_end: draft(b.id).end }), 'Assigned ✓ (Hindi SMS queued).')}>Assign</button>
          </div>
        </div>
      {:else}
        <p>No incoming requests waiting — the queue is clear. 🎉</p>
      {/each}
    </div>

    <form class="card" onsubmit={(e) => { e.preventDefault(); act(() => api.post('/api/bookings', { ...nb, field_id: Number(nb.field_id) || null }), 'Incoming request saved — it joins the fair queue. Hindi confirmation:'); }}>
      <h3 style="margin-top:0">📞 Log a new incoming request</h3>
      <label>How did it come in?</label>
      <select bind:value={nb.source}><option value="call">Phone call</option><option value="missed_call">Missed call</option><option value="whatsapp">WhatsApp voice note</option><option value="walkin">Walk-in</option></select>
      <label>Farmer</label><select bind:value={nb.farmer_id} required><option value={0}>— select farmer —</option>{#each farmers as f}<option value={f.id}>{f.name} · {f.village}</option>{/each}</select>
      <label>Saved field (optional)</label><select bind:value={nb.field_id}><option value={0}>— select field —</option>{#each fieldsOf(nb.farmer_id) as f}<option value={f.id}>{f.name} · {f.acres} acres · {f.village}</option>{/each}</select>
      <label>Service</label><select bind:value={nb.service}>{#each Object.entries(services) as [k, v]: any}<option value={k}>{v.label} — {inr(v.rate)}/{v.unit}</option>{/each}</select>
      <label>Crop</label><select bind:value={nb.crop}><option>soybean</option><option>wheat</option><option>other</option></select>
      <label>Date needed</label><input type="date" bind:value={nb.requested_date} required />
      <label>Notes</label><input bind:value={nb.notes} placeholder="12 bigha reported…" />
      <button class="btn" style="margin-top:.6rem">Add to queue</button>
    </form>
  </div>

  <!-- ===== bigha ⇄ acres + delay ===== -->
  <div class="grid cols2">
    <div class="card">
      <h3 style="margin-top:0">📐 Bigha ⇄ Acres box</h3>
      <p><small>1 MP bigha ≈ <b>{factor}</b> acre (district-varying — change it if your area differs). Acres are what we save & bill by.</small></p>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:.6rem">
        <span><label>Bigha</label><input type="number" step="0.5" value={bigha} oninput={(e) => setBigha(Number(e.currentTarget.value))} /></span>
        <span><label>Acres</label><input type="number" step="0.1" value={acres} oninput={(e) => setAcres(Number(e.currentTarget.value))} /></span>
      </div>
      <label>Local factor (bigha → acre)</label>
      <input type="number" step="0.01" bind:value={factor} oninput={() => setBigha(bigha)} />
      <p style="margin:.6rem 0 0"><small>
        {bigha} bigha = <b>{acres} acres</b> = {(acres * 0.404686).toFixed(2)} hectares = {(acres * 43560).toLocaleString('en-IN')} sq ft
      </small></p>
      <label style="margin-top:.6rem">Rough bill estimate for this area</label>
      <select bind:value={estService}>{#each Object.entries(services) as [k, v]: any}<option value={k}>{v.label} — {inr(v.rate)}/{v.unit}</option>{/each}</select>
      <p><small>{#if estCost}{acres} acres × {inr(services[estService].rate)} ≈ <b>{inr(estCost)}</b>{:else}Per-hour service — estimate depends on hours worked.{/if}</small></p>
      <button class="btn ghost" onclick={() => copyText(`${bigha} bigha = ${acres} acres`, 'Conversion')}>📋 Copy conversion</button>
    </div>

    <div class="card">
      <h3 style="margin-top:0">🌧️ Rain / delay — shift the schedule</h3>
      <label>Reason for delay (shown to the farmer in the Hindi SMS)</label>
      <select bind:value={reason}>{#each REASONS as r}<option>{r}</option>{/each}</select>
      <p><small>One tap shifts <b>every job scheduled for today</b> — jobs that would clash at the new slot are skipped and reported, never force-moved.</small></p>
      <div style="display:flex;gap:.5rem;flex-wrap:wrap;align-items:end">
        <span><label>Shift today's jobs by</label>
          <select bind:value={bulkDays}><option value={1}>+1 day</option><option value={2}>+2 days</option><option value={3}>+3 days</option></select></span>
        <button class="btn amber" onclick={() => act(() => api.post('/api/bookings/reschedule-today', { days: bulkDays, reason }), 'Rain shift done:')}>🌧️ Shift today's jobs</button>
      </div>
      <hr style="border:none;border-top:1px solid var(--line);margin:1rem 0" />
      <h4 style="margin:.2rem 0">Or shift one job</h4>
      {#each scheduled as b}
        <div style="border-bottom:1px solid var(--line);padding:.55rem 0">
          <b>#{b.id}</b> {b.farmer_name} ({b.village}) — {services[b.service]?.label ?? b.service}<br />
          <small>{fmt(b.scheduled_start)} → {fmt(b.scheduled_end)} · {machineName(b.machine_id)} + {operatorName(b.operator_id)}</small>
          <p style="margin:.2rem 0"><small>{@html phoneLinks(b)}</small></p>
          <div style="display:flex;gap:.4rem;flex-wrap:wrap;align-items:center">
            <button class="btn ghost" onclick={() => shiftOne(b.id, 1)}>+1 day</button>
            <button class="btn ghost" onclick={() => shiftOne(b.id, 3)}>+3 days</button>
            <input type="datetime-local" style="width:190px" bind:value={newSlot[b.id]} aria-label="New slot" />
            <button class="btn ghost" onclick={() => shiftTo(b.id)}>Move to this slot</button>
          </div>
        </div>
      {:else}<p><small>Nothing scheduled yet — assign a request above first.</small></p>{/each}
    </div>
  </div>

  <!-- ===== live machinery ===== -->
  <div class="card">
    <h3 style="margin-top:0">🚜 Live machinery availability</h3>
    <div class="grid cols3">
      {#each machines as m}
        {@const job = nextJob('machine_id', m.id)}
        <div>
          <b>{m.name}</b> <span class="pill {m.status === 'breakdown' ? 'red' : m.status === 'busy' ? 'amber' : m.status === 'maintenance' ? 'grey' : ''}">{m.status}</span>
          {#if m.service_due}<span class="pill red">SERVICE DUE</span>{/if}
          <p style="margin:.3rem 0"><small>{m.mtype} · {m.hour_meter}h meter · {m.hours_since_service}h since service</small></p>
          <p style="margin:.2rem 0"><small>{#if job}Next: {job.farmer_name} ({job.village}) — {fmt(job.scheduled_start)}{:else}Free now — no upcoming job{/if}</small></p>
          {#if m.status === 'available'}<button class="btn ghost" onclick={() => act(() => api.post(`/api/machines/${m.id}/status`, { status: 'maintenance' }), `${m.name} → maintenance`)}>Send to maintenance</button>
          {:else if m.status === 'maintenance' || m.status === 'busy'}<button class="btn ghost" onclick={() => act(() => api.post(`/api/machines/${m.id}/status`, { status: 'available' }), `${m.name} → available`)}>Mark available</button>
          {:else if m.status === 'breakdown'}<button class="btn ghost" onclick={() => go('maintenance')}>🚨 In Maintenance tab</button>{/if}
        </div>
      {/each}
    </div>
  </div>

  <!-- ===== live manpower ===== -->
  <div class="card">
    <h3 style="margin-top:0">👨‍🌾 Live manpower availability</h3>
    <div class="grid cols3">
      {#each operators as o}
        {@const job = nextJob('operator_id', o.id)}
        <div>
          <b>{o.name}</b> <span class="pill {o.status === 'on_leave' ? 'grey' : o.status === 'on_job' ? 'amber' : ''}">{o.status.replace('_', ' ')}</span>
          <p style="margin:.3rem 0"><small>{#if o.phone}<a href="tel:{o.phone}">📞 {o.phone}</a> · {/if}{inr(o.hourly_wage)}/hr</small></p>
          <p style="margin:.2rem 0"><small>{#if job}On: {job.farmer_name} ({job.village}) — {fmt(job.scheduled_start)}{:else}No upcoming job{/if}</small></p>
          {#if o.status === 'available'}<button class="btn ghost" onclick={() => act(() => api.post(`/api/operators/${o.id}/status`, { status: 'on_leave' }), `${o.name} → on leave`)}>Mark on leave</button>
          {:else if o.status === 'on_leave'}<button class="btn ghost" onclick={() => act(() => api.post(`/api/operators/${o.id}/status`, { status: 'available' }), `${o.name} → available`)}>Mark available</button>
          {:else}<button class="btn ghost" onclick={() => act(() => api.post(`/api/operators/${o.id}/status`, { status: 'available' }), `${o.name} → available`)}>Job done — mark available</button>{/if}
        </div>
      {/each}
    </div>
  </div>

  <!-- ===== operator logins, logs, leaves & salary ===== -->
  <div class="card">
    <h3 style="margin-top:0">👷 Operator logins, work, leaves & salary</h3>
    <p><small>Operators cannot sign up themselves. Create their login ID + password here and hand it over — every login, job, leave and salary payment is recorded below.</small></p>

    <div class="grid cols2">
      <form onsubmit={createOperatorLogin}>
        <h4 style="margin:.3rem 0">➕ Create new operator login</h4>
        <label for="mgr-op-name">Operator name</label>
        <input id="mgr-op-name" bind:value={newOp.name} required placeholder="e.g. Rajesh Verma" />
        <div class="grid" style="grid-template-columns:1fr 1fr;gap:.5rem">
          <span><label for="mgr-op-phone">Phone</label><input id="mgr-op-phone" bind:value={newOp.phone} /></span>
          <span><label for="mgr-op-wage">Hourly wage ₹</label><input id="mgr-op-wage" type="number" bind:value={newOp.hourly_wage} /></span>
        </div>
        <label for="mgr-op-email">Login ID (email)</label>
        <input id="mgr-op-email" type="email" bind:value={newOp.email} required placeholder="rajesh@dharti.in" autocapitalize="off" spellcheck="false" />
        <label for="mgr-op-password">Login password (min 6 chars)</label>
        <div style="display:flex;gap:.4rem">
          <input id="mgr-op-password" type="text" bind:value={newOp.password} required minlength="6" autocomplete="new-password" placeholder="Share this with the operator" />
          <button type="button" class="btn ghost" onclick={() => (newOp.password = genPassword())}>Generate</button>
        </div>
        <button class="btn" style="margin-top:.6rem">Create operator & login</button>
      </form>

      <form id="operator-account-form" onsubmit={saveOperatorAccount}>
        <h4 style="margin:.3rem 0">🔑 Set / reset login for existing operator</h4>
        <label for="mgr-acct-op">Operator</label>
        <select id="mgr-acct-op" bind:value={acct.operator_id} required>
          <option value={0}>— select operator —</option>
          {#each operators as o}<option value={o.id}>{o.name}{o.login_email ? ` — ${o.login_email}` : ' — no login yet'}</option>{/each}
        </select>
        <label for="mgr-acct-email">Login ID (email)</label>
        <input id="mgr-acct-email" type="email" bind:value={acct.email} required placeholder="operator@dharti.in" autocapitalize="off" spellcheck="false" />
        <label for="mgr-acct-password">New password (min 6 chars)</label>
        <div style="display:flex;gap:.4rem">
          <input id="mgr-acct-password" type="text" bind:value={acct.password} required minlength="6" autocomplete="new-password" placeholder="Share this with the operator" />
          <button type="button" class="btn ghost" onclick={() => (acct.password = genPassword())}>Generate</button>
        </div>
        <button class="btn" style="margin-top:.6rem">Save login</button>
        <p><small>Use this to give an existing operator their first login or reset a forgotten password.</small></p>
      </form>
    </div>

    {#if lastCred}
      <div class="ok" style="margin-top:.8rem;display:flex;gap:.6rem;flex-wrap:wrap;align-items:center">
        <span>🔐 <b>Share these login details with {lastCred.name}:</b> ID <code>{lastCred.email}</code> · Password <code>{lastCred.password}</code></span>
        <button class="btn ghost" onclick={copyCred}>📋 Copy details</button>
      </div>
    {/if}

    <h4 style="margin:1rem 0 .4rem">📊 Operator work, leave & salary summary</h4>
    <div style="overflow-x:auto">
      <table>
        <thead><tr><th>Operator</th><th>Login ID</th><th>Last login</th><th>Work done</th><th>Leaves</th><th>Salary (earned / paid / due)</th><th>Log salary paid</th><th></th></tr></thead>
        <tbody>
          {#each operators as o}
            <tr>
              <td><b>{o.name}</b><br><small>{o.phone || 'no phone'} · {inr(o.hourly_wage)}/hr</small></td>
              <td>{#if o.login_email}<code>{o.login_email}</code>{:else}<span class="pill amber">No login yet</span>{/if}</td>
              <td>{#if o.last_login}{fmt(o.last_login)}<br><small>{o.login_count} login(s)</small>{:else}<span class="pill grey">Never logged in</span>{/if}</td>
              <td>{o.jobs_done} job(s)<br><small>{o.hours_worked}h worked</small></td>
              <td><span class="pill {o.status === 'on_leave' ? 'grey' : o.status === 'on_job' ? 'amber' : ''}">{o.status.replace('_', ' ')}</span><br><small>{o.leave_count} leave event(s)</small></td>
              <td>Earned {inr(o.earned)}<br><small>Paid {inr(o.salary_paid)} · <b>Due {inr(o.salary_due)}</b></small></td>
              <td>
                <div style="display:flex;gap:.3rem">
                  <input type="number" style="width:92px" aria-label="Salary amount for {o.name}" value={salaryPay[o.id] ?? 0} oninput={(e) => (salaryPay[o.id] = Number(e.currentTarget.value))} />
                  <button class="btn ghost" onclick={() => logSalary(o)}>Log</button>
                </div>
                <small>hourly wage × worked hours = earned</small>
              </td>
              <td><button class="btn ghost" onclick={() => pickAccount(o)}>{o.login_email ? 'Reset login' : 'Create login'}</button></td>
            </tr>
          {:else}
            <tr><td colspan="8">No operators yet — create the first operator login above.</td></tr>
          {/each}
        </tbody>
      </table>
    </div>

    <h4 style="margin:1rem 0 .4rem">📜 Operator activity log (logins, work, leaves, salary)</h4>
    <div style="overflow-x:auto">
      <table>
        <thead><tr><th>When</th><th>Operator</th><th>Event</th><th>Detail</th><th>Amount</th></tr></thead>
        <tbody>
          {#each operatorLogs.slice(0, 80) as log}
            <tr>
              <td><small>{fmt(log.at)}</small></td>
              <td>{log.operator_name}</td>
              <td><span class="pill {logPill(log.kind)}">{log.kind}</span></td>
              <td><small>{log.detail}</small></td>
              <td>{log.amount ? inr(log.amount) : '—'}</td>
            </tr>
          {:else}
            <tr><td colspan="5">No operator activity logged yet.</td></tr>
          {/each}
        </tbody>
      </table>
    </div>
  </div>

  <!-- ===== today's schedule + small tools ===== -->
  <div class="grid cols2">
    <div class="card">
      <h3 style="margin-top:0">🗓️ Upcoming schedule</h3>
      {#each scheduled as b (b.id)}
        <p style="margin:.35rem 0">{fmt(b.scheduled_start)} — {machineName(b.machine_id)} + {operatorName(b.operator_id)} → {b.farmer_name} ({b.village}) · {services[b.service]?.label ?? b.service} <span class="pill grey">{b.status}</span></p>
      {:else}<p>Nothing scheduled yet.</p>{/each}
    </div>
    <div class="card">
      <h3 style="margin-top:0">🧰 Manager's small tools & alerts</h3>
      {#if serviceDue.length}<p>⚠ Service due: {serviceDue.map((m: any) => m.name).join(', ')} <button class="btn ghost" onclick={() => go('maintenance')}>Maintenance →</button></p>{/if}
      {#if openBreakdowns.length}<p>🚨 Breakdowns open: {openBreakdowns.length} <button class="btn ghost" onclick={() => go('maintenance')}>Maintenance →</button></p>{/if}
      {#if lowSpares.length}<p>📦 Low spares: {lowSpares.map((s: any) => `${s.name} (${s.qty} left)`).join(', ')}</p>{/if}
      {#if overdueTools.length}<p>🔧 Overdue tools: {overdueTools.map((i: any) => `${i.tool_name} with ${i.farmer_name}`).join(', ')} <button class="btn ghost" onclick={() => go('tools')}>Tools →</button></p>{/if}
      {#if !serviceDue.length && !openBreakdowns.length && !lowSpares.length && !overdueTools.length}<p>✅ All clear — no service, breakdown, spare or overdue-tool alerts.</p>{/if}
      <p><small>{tools.filter((t: any) => t.status === 'available').length} small tools available in store.</small></p>
      <div style="display:flex;gap:.5rem;flex-wrap:wrap">
        <button class="btn ghost" onclick={() => go('bookings')}>📞 Full booking inbox</button>
        <button class="btn ghost" onclick={() => go('jobs')}>🚜 Jobs & diesel</button>
        <button class="btn ghost" onclick={() => go('tools')}>🔧 Tool store</button>
        <button class="btn ghost" onclick={() => go('farmers')}>👨‍🌾 Farmers & fields</button>
        <button class="btn ghost" onclick={() => go('billing')}>🧾 Khata & billing</button>
      </div>
    </div>
  </div>
</div>
