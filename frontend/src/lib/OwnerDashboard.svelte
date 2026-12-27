<script lang="ts">
  import Icon from './Icon.svelte';
  import { onMount } from 'svelte';
  import { api, inr } from './api';
  import AdminPanel from './AdminPanel.svelte';

  // Owner dashboard — core owner duties only:
  // profit per month · manager/operator logins · busy/idle summary · khata dues · operator pay · alerts.
  // Day-to-day operations (bookings, jobs, tools, salary logging, payments...) live on the manager desk.
  let { dash, period = 'season', machines = [], breakdowns = [], spares = [], operators = [], user, act, refresh, onPeriod }: any = $props();

  let note = $state(''); let errNote = $state('');
  let profit = $state<any>(null);

  async function setPeriod(p: string) { note = ''; errNote = ''; await onPeriod(p); }
  function copyShare() {
    navigator.clipboard?.writeText(dash?.share_summary ?? '');
    note = 'Summary copied — paste it anywhere to share these numbers.';
  }
  async function downloadCsv() {
    note = ''; errNote = '';
    try {
      const token = localStorage.getItem('dharti_token') ?? sessionStorage.getItem('dharti_token');
      const r = await fetch(`/api/dashboard/export.csv?period=${period}`, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
      if (!r.ok) throw new Error(`CSV export failed (${r.status})`);
      const blob = await r.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a'); a.href = url; a.download = `dharti-machines-${period}.csv`; a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      note = 'Machine CSV exported ✓';
    } catch (e: any) { errNote = e.message; }
  }

  async function loadProfit() {
    try { profit = await api.get('/api/owner/profit'); } catch (e: any) { errNote = e.message; }
  }
  onMount(loadProfit);

  const monthLabel = (k: string) => new Date(`${k}-01T00:00:00`).toLocaleDateString('en-IN', { month: 'short', year: 'numeric' });
  const thisMonth = $derived(profit?.months?.[profit.months.length - 1] ?? null);
  const last6 = $derived(profit ? [...profit.months].slice(-6).reverse() : []);

  const busyMachines = $derived(machines.filter((m: any) => m.status === 'busy').length);
  const idleMachines = $derived(machines.filter((m: any) => m.status === 'available').length);
  const brokenMachines = $derived(machines.filter((m: any) => m.status === 'breakdown').length);
  const busyOps = $derived(operators.filter((o: any) => o.status === 'on_job').length);
  const idleOps = $derived(operators.filter((o: any) => o.status === 'available').length);
  const leaveOps = $derived(operators.filter((o: any) => o.status === 'on_leave').length);
  const serviceDue = $derived(machines.filter((m: any) => m.service_due).map((m: any) => m.name));
  const openBreakdowns = $derived(breakdowns.filter((b: any) => b.status !== 'resolved').map((b: any) => b.machine_name));
  const lowSpares = $derived(spares.filter((s: any) => s.low).map((s: any) => `${s.name} (${s.qty} left)`));
</script>

<div style="display:grid;gap:1rem">
  <div>
    <h2 style="margin:0"><Icon symbol="👑" /> Owner dashboard</h2>
    <small style="color:var(--muted)">Core owner work only — profit, logins, fleet utilisation, khata and subsidy. Day-to-day operations belong to the manager desk.</small>
  </div>

  {#if note}<div class="ok">{note}</div>{/if}{#if errNote}<div class="err">{errNote}</div>{/if}

  <div style="display:flex;gap:.5rem;flex-wrap:wrap">
    {#each ['today', 'week', 'season'] as p}<button class="btn {period === p ? '' : 'ghost'}" onclick={() => setPeriod(p)}>{p}</button>{/each}
    <button class="btn ghost" onclick={copyShare}><Icon symbol="📋" /> Copy share summary</button>
    <button class="btn ghost" onclick={downloadCsv}>⬇ Machine CSV</button>
    <button class="btn ghost" onclick={async () => { await refresh(); await loadProfit(); }}>↻ Refresh</button>
  </div>

  {#if dash}
    <div class="grid cols3">
      <div class="card"><small>Income ({dash.period})</small><h2>{inr(dash.total_income)}</h2></div>
      <div class="card"><small>This month's profit</small><h2>{profit ? inr(thisMonth.profit) : '—'}</h2><small>{profit ? `${monthLabel(thisMonth.month)} · income ${inr(thisMonth.income)} − diesel ${inr(thisMonth.diesel_cost)} − operator pay ${inr(thisMonth.operator_pay)}` : 'loading…'}</small></div>
      <div class="card"><small>Khata owed by farmers</small><h2>{inr(dash.total_dues)}</h2><small>{Object.entries(dash.dues_by_village).map(([v, a]) => `${v}: ${inr(Number(a))}`).join(' · ') || 'no dues'}</small></div>
      <div class="card"><small>40% subsidy — {dash.subsidy?.asset}</small><h3>{inr(dash.subsidy?.claim_amount)} claim</h3><small>{dash.subsidy?.status}</small></div>
    </div>
  {:else}
    <p>Loading dashboard…</p>
  {/if}

  <!-- profit per month (compact: last 6 months) -->
  <div class="card">
    <h3 style="margin-top:0"><Icon symbol="📈" /> Profit per month</h3>
    <p class="sec-desc">Income minus diesel and operator pay, month by month for the last year.</p>
    <p><small>Profit = billed income − diesel cost (est. ₹95/L) − operator pay earned. Collected = cash/UPI/mandi actually received.</small></p>
    {#if profit}
      <table>
        <thead><tr><th>Month</th><th>Income</th><th>Collected</th><th>Profit</th></tr></thead>
        <tbody>
          {#each last6 as m}
            <tr><td><b>{monthLabel(m.month)}</b></td><td>{inr(m.income)}</td><td>{inr(m.collected)}</td><td><b>{inr(m.profit)}</b></td></tr>
          {/each}
          <tr><td><b>12-month total</b></td><td><b>{inr(profit.totals.income)}</b></td><td><b>{inr(profit.totals.collected)}</b></td><td><b>{inr(profit.totals.profit)}</b></td></tr>
        </tbody>
      </table>
    {:else}
      <p><small>Loading monthly profit…</small></p>
    {/if}
  </div>

  <div class="grid cols2">
    <!-- busy / idle summary -->
    <div class="card"><h3 style="margin-top:0"><Icon symbol="🚜" /> Busy & idle</h3>
    <p class="sec-desc">How the fleet is being used this period, machine by machine.</p>
      <p><small>Machines</small><br /><b>{busyMachines} busy</b> · {idleMachines} idle · {brokenMachines} broken <small>(of {machines.length})</small></p>
      <p><small>Operators</small><br /><b>{busyOps} on job</b> · {idleOps} idle · {leaveOps} on leave <small>(of {operators.length})</small></p>
    </div>
    <!-- operator pay -->
    <div class="card"><h3 style="margin-top:0"><Icon symbol="👷" /> Operator pay ({period})</h3>
    <p class="sec-desc">Earnings owed per operator for the hours they have recorded.</p>
      {#if dash}{#each dash.operator_pay as o}<p>{o.operator} — {inr(o.pay)}</p>{:else}<p>No completed jobs yet this period.</p>{/each}{/if}
    </div>
  </div>

  <!-- manager & operator logins (owner's core duty) -->
  <div class="card">
    <h3 style="margin-top:0"><Icon symbol="🔐" /> Manager & operator logins</h3>
    <p><small>Only farmers can self-signup — create every manager and operator login ID + password here.</small></p>
    <AdminPanel {user} {act} refresh={refresh} />
  </div>

  <!-- alerts -->
  <div class="card"><h3 style="margin-top:0"><Icon symbol="🚨" /> Alerts</h3>
  <p class="sec-desc">Service due, breakdowns and low spares that need action.</p>
    {#if serviceDue.length}<p><Icon symbol="⚠" /> Service due: {serviceDue.join(', ')}</p>{/if}
    {#if openBreakdowns.length}<p><Icon symbol="🚨" /> Breakdowns open: {openBreakdowns.join(', ')}</p>{/if}
    {#if lowSpares.length}<p><Icon symbol="📦" /> Low spares: {lowSpares.join(', ')}</p>{/if}
    {#if !serviceDue.length && !openBreakdowns.length && !lowSpares.length}<p><Icon symbol="✅" /> No service, breakdown or spare alerts.</p>{/if}
  </div>
</div>
