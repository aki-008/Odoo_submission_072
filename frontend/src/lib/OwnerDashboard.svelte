<script lang="ts">
  import { api, inr } from './api';

  let { dash, period = 'season', machines = [], breakdowns = [], spares = [], onPeriod }: any = $props();
  let note = $state(''); let errNote = $state('');

  async function setPeriod(p: string) {
    note = ''; errNote = '';
    await onPeriod(p);
  }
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
      const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = `dharti-machines-${period}.csv`; a.click();
      note = 'Machine CSV exported ✓ (pandas, curated)';
    } catch (e: any) { errNote = e.message; }
  }
</script>

<div style="display:grid;gap:1rem">
  <div>
    <h2 style="margin:0">👑 Owner dashboard</h2>
    <small style="color:var(--muted)">Income, per-machine profit, dues, operator pay and subsidy — today, this week or the whole season.</small>
  </div>

  {#if note}<div class="ok">{note}</div>{/if}{#if errNote}<div class="err">{errNote}</div>{/if}

  <div style="display:flex;gap:.5rem;flex-wrap:wrap">
    {#each ['today', 'week', 'season'] as p}<button class="btn {period === p ? '' : 'ghost'}" onclick={() => setPeriod(p)}>{p}</button>{/each}
    <button class="btn ghost" onclick={copyShare}>📋 Copy share summary</button>
    <button class="btn ghost" onclick={downloadCsv}>⬇ Machine CSV</button>
  </div>

  {#if dash}
    <div class="grid cols3">
      <div class="card"><small>Income ({dash.period})</small><h2>{inr(dash.total_income)}</h2></div>
      <div class="card"><small>Money owed by farmers</small><h2>{inr(dash.total_dues)}</h2><small>{Object.entries(dash.dues_by_village).map(([v, a]) => `${v}: ${inr(Number(a))}`).join(' · ') || 'no dues'}</small></div>
      <div class="card"><small>Pending bookings (fair queue)</small><h2>{dash.pending_bookings}</h2><small>{dash.late_tools} tool issue(s) out (check overdue in Tools)</small></div>
      <div class="card"><small>40% subsidy — {dash.subsidy?.asset}</small><h3>{inr(dash.subsidy?.claim_amount)} claim</h3><small>{dash.subsidy?.status}</small></div>
    </div>

    <div class="card"><h3 style="margin-top:0">Which machines made money, which sat idle?</h3>
      <table><thead><tr><th>Machine</th><th>Status</th><th>Income</th><th>Engine hrs (jobs)</th><th>Diesel est. cost</th><th>Net</th><th>Service</th></tr></thead><tbody>
        {#each dash.machines as m}<tr><td>{m.machine}</td><td><span class="pill {m.status === 'breakdown' ? 'red' : m.status === 'busy' ? 'amber' : 'grey'}">{m.status}</span></td>
          <td>{inr(m.income)}</td><td>{m.engine_hours}</td><td>{inr(m.running_cost_est)}</td><td>{inr(m.net)}</td>
          <td>{#if m.service_due}<span class="pill red">SERVICE DUE</span>{:else}ok{/if}</td></tr>{/each}</tbody></table>
    </div>

    <div class="grid cols2">
      <div class="card"><h3 style="margin-top:0">Operator pay (by hours worked)</h3>
        {#each dash.operator_pay as o}<p>{o.operator} — {inr(o.pay)}</p>{:else}<p>No completed jobs yet this period.</p>{/each}</div>
      <div class="card"><h3 style="margin-top:0">Today's alerts</h3>
        {#each machines.filter((m: any) => m.service_due) as m}<p>⚠ {m.name}: service due ({m.hours_since_service}h since last, interval {m.service_interval}h)</p>{/each}
        {#each breakdowns.filter((b: any) => b.status !== 'resolved') as b}<p>🚨 Breakdown: {b.machine_name} — {b.description} (mechanic notified: {b.mechanic_notified ? 'yes' : 'no'}, {b.farmers_notified} farmer(s) told)</p>{/each}
        {#each spares.filter((s: any) => s.low) as s}<p>📦 Low spare: {s.name} — {s.qty} left (min {s.min_qty})</p>{/each}
        {#if !machines.some((m: any) => m.service_due) && !breakdowns.some((b: any) => b.status !== 'resolved') && !spares.some((s: any) => s.low)}<p>✅ No service, breakdown or spare alerts.</p>{/if}
      </div>
    </div>
  {:else}
    <p>Loading dashboard…</p>
  {/if}
</div>
