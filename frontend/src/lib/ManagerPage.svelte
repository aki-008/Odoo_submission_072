<script lang="ts">
  import Icon from './Icon.svelte';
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
  const fmtDate = (iso: string) => (iso ? new Date(iso + 'T00:00:00').toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }) : '—');

  const serviceDue = $derived(machines.filter((m: any) => m.service_due));
  const openBreakdowns = $derived(breakdowns.filter((b: any) => b.status !== 'resolved'));
  const lowSpares = $derived(spares.filter((s: any) => s.low));
  const overdueTools = $derived(issues.filter((i: any) => i.overdue && !i.returned_at));
  const sourceIcon: Record<string, string> = { call: ' Call', missed_call: ' Missed call', whatsapp: ' WhatsApp', walkin: ' Walk-in', app: ' App' };

  function copyText(text: string, label: string) { navigator.clipboard?.writeText(text); act(async () => ({}), label + ' copied ✓'); }
  function todaysSummary() {
    return ["Dharti — today's schedule:", ...(todaysJobs.length ? todaysJobs.map((b: any) => `• ${fmt(b.scheduled_start)} — ${machineName(b.machine_id)} + ${operatorName(b.operator_id)} → ${b.farmer_name} (${b.village})`) : ['• No jobs scheduled today'])].join('\n');
  }

  // ---- quick add incoming request ----
  let nb = $state({ farmer_id: 0, field_id: 0, service: 'tractor_rotavator', crop: 'soybean', source: 'call', requested_date: '', est_qty: 0, notes: '' });
  const fieldsOf = (fid: number) => farmers.find((f: any) => f.id == fid)?.fields ?? [];

  // ---- assign drafts (shared object owned by App) ----
  const draft = (id: number) => (assign[id] ??= { machine_id: 0, operator_id: 0, start: '', end: '' });

  // ---- rain delay ----
  let bulkDays = $state(1);

  // ---- operator salary ----
  let salaryPay = $state<Record<number, number>>({});
  async function logSalary(o: any) {
    const amount = Number(salaryPay[o.id] || 0);
    await act(async () => {
      if (!amount) throw new Error('Enter the salary amount to log first.');
      const r = await api.post(`/api/operators/${o.id}/salary`, { amount });
      salaryPay[o.id] = 0;
      return r;
    }, 'Salary payment logged:');
  }
</script>

<div style="display:grid;gap:1rem">
  <!-- ===== header ===== -->
  <div style="display:flex;gap:.6rem;flex-wrap:wrap;align-items:center">
    <div>
      <h2 style="margin:0"><Icon symbol="🗂️" /> Manager desk</h2>
      <small style="color:var(--muted)">Assign incoming requests, track today's jobs, and handle alerts.</small>
    </div>
    <span style="flex:1"></span>
    <label style="display:flex;gap:.4rem;align-items:center;margin:0"><input type="checkbox" style="width:auto" bind:checked={live} /> Live (30s)</label>
    <button class="btn ghost" onclick={refreshNow}>↻ Refresh</button>
    {#if lastUpdated}<small style="color:var(--muted)">{lastUpdated}</small>{/if}
  </div>

  <!-- ===== 4 key metrics ===== -->
  <div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(160px,1fr))">
    <div class="card"><small>Pending requests</small><h2 style="margin:.2rem 0">{pending.length}</h2></div>
    <div class="card"><small>Machines free</small><h2 style="margin:.2rem 0">{machines.filter((m: any) => m.status === 'available').length} <small style="font-weight:400">/ {machines.length}</small></h2></div>
    <div class="card"><small>Operators free</small><h2 style="margin:.2rem 0">{operators.filter((o: any) => o.status === 'available').length} <small style="font-weight:400">/ {operators.length}</small></h2></div>
    <div class="card"><small>Jobs today</small><h2 style="margin:.2rem 0">{todaysJobs.length}</h2></div>
  </div>

  <!-- ===== main workspace: pending queue + today's jobs & alerts ===== -->
  <div class="grid cols2">
    <div class="card">
      <h3 style="margin-top:0"><Icon symbol="📥" /> Pending requests ({pending.length})</h3>
      <p class="sec-desc">New farmer requests waiting to be scheduled, in queue order.</p>
      {#each pending as b, i}
        <div style="border-bottom:1px solid var(--line);padding:.65rem 0">
          <div style="display:flex;gap:.4rem;align-items:center;flex-wrap:wrap">
            <b>{i + 1}. {b.farmer_name}</b>
            <small>({b.village || '—'})</small>
            <span class="pill amber">{sourceIcon[b.source] ?? b.source}</span>
          </div>
          <p style="margin:.3rem 0 0"><small><Icon symbol="🚜" size={13} /> {services[b.service]?.label ?? b.service} · <Icon symbol="📐" size={13} /> {b.field_acres} acres · <Icon symbol="🌱" size={13} /> {b.crop} · <Icon symbol="🗓️" size={13} /> {fmtDate(b.requested_date)}</small></p>
          <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:.4rem;margin-top:.4rem">
            <select value={draft(b.id).machine_id} onchange={(e) => (draft(b.id).machine_id = Number(e.currentTarget.value))} aria-label="Machine">
              <option value={0}>Machine…</option>
              {#each machines.filter((m: any) => ['tractor', 'seed_drill', 'harvester', 'straw_reaper'].includes(m.mtype) && m.status !== 'breakdown') as m}
                <option value={m.id}>{m.name} ({m.status})</option>
              {/each}
            </select>
            <select value={draft(b.id).operator_id} onchange={(e) => (draft(b.id).operator_id = Number(e.currentTarget.value))} aria-label="Operator">
              <option value={0}>Operator…</option>
              {#each operators.filter((o: any) => o.status !== 'on_leave') as o}
                <option value={o.id}>{o.name} ({o.status})</option>
              {/each}
            </select>
            <input type="datetime-local" value={draft(b.id).start} oninput={(e) => (draft(b.id).start = e.currentTarget.value)} aria-label="Start" />
            <input type="datetime-local" value={draft(b.id).end} oninput={(e) => (draft(b.id).end = e.currentTarget.value)} aria-label="End" />
            <button class="btn" onclick={() => act(() => api.post(`/api/bookings/${b.id}/assign`, { machine_id: draft(b.id).machine_id, operator_id: draft(b.id).operator_id, scheduled_start: draft(b.id).start, scheduled_end: draft(b.id).end }), 'Assigned ✓')}>Assign</button>
          </div>
        </div>
      {:else}
        <p>No pending requests — queue is clear. <Icon symbol="🎉" /></p>
      {/each}
    </div>

    <div style="display:grid;gap:1rem;align-content:start">
      <div class="card">
        <div style="display:flex;align-items:center;gap:.5rem;flex-wrap:wrap;margin-bottom:.4rem">
          <h3 style="margin:0"><Icon symbol="🗓️" /> Today's schedule ({todaysJobs.length})</h3>
          <p class="sec-desc">Machines and operators deployed today, with their time slots.</p>
          <span style="flex:1"></span>
          {#if todaysJobs.length}
            <button class="btn ghost" onclick={() => copyText(todaysSummary(), "Today's schedule")}><Icon symbol="📋" /> Copy</button>
          {/if}
        </div>
        {#each todaysJobs as b (b.id)}
          <div style="border-bottom:1px solid var(--line);padding:.45rem 0">
            <b>{fmt(b.scheduled_start)}</b> — {b.farmer_name} <small>({b.village})</small>
            <span class="pill {b.status === 'in_progress' ? 'amber' : 'grey'}">{b.status.replace('_', ' ')}</span>
            <br /><small>{machineName(b.machine_id)} · {operatorName(b.operator_id)} · {services[b.service]?.label ?? b.service}</small>
          </div>
        {:else}
          <p style="margin:.3rem 0"><small>No jobs scheduled for today.</small></p>
        {/each}
        {#if todaysJobs.length}
          <div style="display:flex;gap:.4rem;align-items:center;margin-top:.6rem;flex-wrap:wrap">
            <select bind:value={bulkDays} style="width:auto"><option value={1}>+1 day</option><option value={2}>+2 days</option><option value={3}>+3 days</option></select>
            <button class="btn amber" onclick={() => act(() => api.post('/api/bookings/reschedule-today', { days: bulkDays, reason: '🌧️ Rain' }), 'Rain shift done:')}><Icon symbol="🌧️" /> Shift today's jobs</button>
          </div>
        {/if}
      </div>

      <div class="card">
        <h3 style="margin-top:0"><Icon symbol="⚠️" /> Alerts &amp; quick links</h3>
        {#if serviceDue.length}<p style="margin:.25rem 0"><Icon symbol="⚠" /> Service due: {serviceDue.length} machine(s)</p>{/if}
        {#if openBreakdowns.length}<p style="margin:.25rem 0"><Icon symbol="🚨" /> Open breakdowns: {openBreakdowns.length}</p>{/if}
        {#if lowSpares.length}<p style="margin:.25rem 0"><Icon symbol="📦" /> Low spares: {lowSpares.length} item(s)</p>{/if}
        {#if overdueTools.length}<p style="margin:.25rem 0"><Icon symbol="🔧" /> Overdue tools: {overdueTools.length}</p>{/if}
        {#if !serviceDue.length && !openBreakdowns.length && !lowSpares.length && !overdueTools.length}
          <p style="margin:.25rem 0"><Icon symbol="✅" /> All clear — no alerts.</p>
        {/if}
        <div style="display:flex;gap:.4rem;flex-wrap:wrap;margin-top:.6rem">
          <button class="btn ghost" onclick={() => go('bookings')}><Icon symbol="📞" /> All bookings</button>
          <button class="btn ghost" onclick={() => go('jobs')}><Icon symbol="🚜" /> Jobs &amp; diesel</button>
          <button class="btn ghost" onclick={() => go('maintenance')}><Icon symbol="🛠" /> Maintenance</button>
          <button class="btn ghost" onclick={() => go('tools')}><Icon symbol="🔧" /> Tools</button>
          <button class="btn ghost" onclick={() => go('billing')}><Icon symbol="🧾" /> Billing</button>
          <button class="btn ghost" onclick={() => go('farmers')}><Icon symbol="👨‍🌾" /> Farmers</button>
        </div>
      </div>
    </div>
  </div>

  <!-- ===== secondary tools (collapsed by default) ===== -->
  <details class="card">
    <summary style="cursor:pointer;font-weight:600"><Icon symbol="➕" /> Log new request &amp; manage fleet / operators</summary>
    <div class="grid cols2" style="margin-top:1rem">
      <form onsubmit={(e) => { e.preventDefault(); act(() => api.post('/api/bookings', { ...nb, field_id: Number(nb.field_id) || null }), 'Request added to queue:'); }}>
        <h4 style="margin-top:0"><Icon symbol="📞" /> Log incoming request</h4>
        <label>Source</label>
        <select bind:value={nb.source}><option value="call">Phone call</option><option value="missed_call">Missed call</option><option value="whatsapp">WhatsApp</option><option value="walkin">Walk-in</option></select>
        <label>Farmer</label>
        <select bind:value={nb.farmer_id} required><option value={0}>— select farmer —</option>{#each farmers as f}<option value={f.id}>{f.name} · {f.village}</option>{/each}</select>
        <label>Saved field (optional)</label>
        <select bind:value={nb.field_id}><option value={0}>— select field —</option>{#each fieldsOf(nb.farmer_id) as f}<option value={f.id}>{f.name} · {f.acres} ac</option>{/each}</select>
        <label>Service</label>
        <select bind:value={nb.service}>{#each Object.entries(services) as [k, v]: any}<option value={k}>{v.label} — {inr(v.rate)}/{v.unit}</option>{/each}</select>
        <label>Date needed</label>
        <input type="date" bind:value={nb.requested_date} required />
        <label>Notes</label>
        <input bind:value={nb.notes} placeholder="Optional notes…" />
        <button class="btn" style="margin-top:.5rem">Add to queue</button>
      </form>

      <div>
        <h4 style="margin-top:0"><Icon symbol="👷" /> Operators &amp; salary</h4>
        <div style="max-height:320px;overflow-y:auto">
          {#each operators as o}
            <div style="display:flex;gap:.5rem;align-items:center;justify-content:space-between;border-bottom:1px solid var(--line);padding:.4rem 0;flex-wrap:wrap">
              <div>
                <b>{o.name}</b> <span class="pill {o.status === 'on_leave' ? 'grey' : o.status === 'on_job' ? 'amber' : ''}">{o.status.replace('_', ' ')}</span>
                <br /><small>Due: {inr(o.salary_due)} · {o.jobs_done} job(s)</small>
              </div>
              <div style="display:flex;gap:.3rem;align-items:center">
                {#if o.status === 'available'}
                  <button class="btn ghost" onclick={() => act(() => api.post(`/api/operators/${o.id}/status`, { status: 'on_leave' }), `${o.name} → on leave`)}>Leave</button>
                {:else}
                  <button class="btn ghost" onclick={() => act(() => api.post(`/api/operators/${o.id}/status`, { status: 'available' }), `${o.name} → available`)}>Available</button>
                {/if}
                <input type="number" style="width:80px" aria-label="Salary for {o.name}" value={salaryPay[o.id] ?? 0} oninput={(e) => (salaryPay[o.id] = Number(e.currentTarget.value))} />
                <button class="btn ghost" onclick={() => logSalary(o)}>Pay</button>
              </div>
            </div>
          {/each}
        </div>
      </div>
    </div>
  </details>
</div>
