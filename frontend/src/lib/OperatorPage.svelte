<script lang="ts">
  import { api, inr } from './api';

  let { bookings = [], machines = [], farmers = [], operators = [], jobs = [], dieselLogs = [], services = {}, user, act, refresh, go }: any = $props();

  // The logged-in operator's own fleet profile (linked at signup/demo login).
  const me = $derived(operators.find((o: any) => o.id == user?.operator_id) ?? null);
  const myBookings = $derived(me ? bookings.filter((b: any) => b.operator_id == me.id) : []);
  const active = $derived([...myBookings]
    .filter((b: any) => ['scheduled', 'in_progress', 'confirmed'].includes(b.status) && b.scheduled_start)
    .sort((a: any, b: any) => +new Date(a.scheduled_start) - +new Date(b.scheduled_start)));
  const myJobBookingIds = $derived(new Set(myBookings.map((b: any) => b.id)));
  const myJobs = $derived(jobs.filter((j: any) => myJobBookingIds.has(j.booking_id)));
  const todayJobs = $derived(active.filter((b: any) => isToday(b.scheduled_start)));
  const totalHours = $derived(myJobs.reduce((sum: number, j: any) => sum + (j.hours || 0), 0));
  const dieselLitres = $derived(myJobs.reduce((sum: number, j: any) => sum + (j.diesel_litres || 0), 0));

  const machineName = (id: number) => machines.find((m: any) => m.id == id)?.name ?? '—';
  const machine = (id: number) => machines.find((m: any) => m.id == id);
  const fmt = (iso: string) => iso ? new Date(iso).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) : '—';
  function isToday(iso: string) { return !!iso && new Date(iso).toDateString() === new Date().toDateString(); }
  function phoneLink(b: any) {
    return b.farmer_phone ? `<a href="tel:${b.farmer_phone}">📞 ${b.farmer_phone}</a> · <a href="https://wa.me/91${b.farmer_phone}" target="_blank" rel="noreferrer">WhatsApp</a>` : 'no phone on record';
  }

  // ---- complete-a-job form (phone-first: hour-meter, acres, photo, diesel, farmer confirm) ----
  const blankJob = () => ({ booking_id: 0, start_meter: 0, end_meter: 0, stuck_hours: 0, area_acres: 0, photo_name: '', diesel_litres: 0, farmer_confirmed: false });
  let job = $state(blankJob());
  const jobHours = $derived(Math.max(0, job.end_meter - job.start_meter - job.stuck_hours));
  function pickBooking(id: number) {
    job.booking_id = id;
    const b = active.find((x: any) => x.id == id);
    if (!b) return;
    const m = machine(b.machine_id);
    job.start_meter = m?.hour_meter ?? 0;
    job.end_meter = 0;
    job.area_acres = b.field_acres || b.est_qty || 0;
  }
  async function completeJob(e: Event) {
    e.preventDefault();
    if (!job.booking_id) { await act(async () => { throw new Error('Pick the booking you are completing first.'); }, ''); return; }
    await act(async () => {
      const r = await api.post('/api/jobs', { ...job, booking_id: Number(job.booking_id), start_meter: Number(job.start_meter), end_meter: Number(job.end_meter), stuck_hours: Number(job.stuck_hours), area_acres: Number(job.area_acres), diesel_litres: Number(job.diesel_litres) });
      job = blankJob();
      return r;
    }, 'Job recorded — bill created:');
  }
  async function startJob(b: any) {
    await act(() => api.post(`/api/bookings/${b.id}/status`, { status: 'in_progress' }), `Job #${b.id} started — all the best!`);
  }
  function recordJob(b: any) {
    pickBooking(b.id);
    document.getElementById('operator-job-form')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  // ---- diesel fill ----
  let diesel = $state({ machine_id: 0, booking_id: 0, litres: 0, cost: 0 });
  async function logDiesel(e: Event) {
    e.preventDefault();
    await act(async () => {
      if (!diesel.machine_id) throw new Error('Pick the machine you filled diesel in.');
      const r = await api.post('/api/diesel', { ...diesel, machine_id: Number(diesel.machine_id), booking_id: Number(diesel.booking_id) || null, litres: Number(diesel.litres), cost: Number(diesel.cost) });
      diesel = { machine_id: diesel.machine_id, booking_id: 0, litres: 0, cost: 0 };
      return r;
    }, 'Diesel noted against machine & job ✓');
  }
  const myDieselLogs = $derived(dieselLogs.filter((d: any) => d.booking_id && myJobBookingIds.has(d.booking_id)));
</script>

<div style="display:grid;gap:1rem">
  <div style="display:flex;gap:.6rem;flex-wrap:wrap;align-items:center">
    <div>
      <h2 style="margin:0">🚜 Operator dashboard</h2>
      <small style="color:var(--muted)">Your assigned jobs only — log hour-meter, acres, field photo, diesel and farmer confirmation from the field.</small>
    </div>
    <span style="flex:1"></span>
    <button class="btn ghost" onclick={() => refresh()}>↻ Refresh my jobs</button>
  </div>

  {#if !me}
    <div class="card">
      <h3 style="margin-top:0">Operator profile not linked yet</h3>
      <p>Your login <b>{user?.email}</b> is not linked to a fleet operator record, so there are no assigned jobs to show.</p>
      <p><small>Ask the owner or manager to add an operator with your name (or use the demo operator login <b>operator@dharti.in</b>).</small></p>
      <button class="btn ghost" onclick={() => go('operator')}>Refresh my dashboard</button>
    </div>
  {:else}
    <div class="grid cols3">
      <div class="card"><small>Assigned to me</small><h2 style="margin:.2rem 0">{active.length}</h2><small>{todayJobs.length} today · {myJobs.length} completed</small></div>
      <div class="card"><small>Hours logged</small><h2 style="margin:.2rem 0">{totalHours.toFixed(1)}h</h2><small>across {myJobs.length} job(s)</small></div>
      <div class="card"><small>Diesel logged</small><h2 style="margin:.2rem 0">{dieselLitres.toFixed(1)}L</h2><small>{myDieselLogs.length} fill(s) against my jobs</small></div>
      <div class="card"><small>My status</small><h2 style="margin:.2rem 0"><span class="pill {me.status === 'on_leave' ? 'grey' : me.status === 'on_job' ? 'amber' : ''}">{me.status.replace('_', ' ')}</span></h2><small>{inr(me.hourly_wage)}/hr · {me.phone ? `📞 ${me.phone}` : 'no phone on file'}</small></div>
    </div>

    <div class="grid cols2">
      <div class="card">
        <h3 style="margin-top:0">🗓️ My assigned jobs ({active.length})</h3>
        {#each active as b (b.id)}
          {@const svc = services[b.service]}
          <div style="border-bottom:1px solid var(--line);padding:.65rem 0">
            <b>#{b.id} {b.farmer_name}</b> <span class="pill {b.status === 'in_progress' ? 'amber' : 'grey'}">{b.status.replace('_', ' ')}</span>
            <p style="margin:.25rem 0"><small>{fmt(b.scheduled_start)} → {fmt(b.scheduled_end)} · {b.village}</small></p>
            <p style="margin:.25rem 0"><b>{svc?.label ?? b.service}</b> · {b.crop} · {b.field_acres || b.est_qty || 0} acres · Machine: {machineName(b.machine_id)}</p>
            <p style="margin:.25rem 0"><small>{@html phoneLink(b)}</small></p>
            {#if b.notes}<p style="margin:.2rem 0"><small>Note: {b.notes}</small></p>{/if}
            <div style="display:flex;gap:.4rem;flex-wrap:wrap;margin-top:.35rem">
              {#if b.status !== 'in_progress'}<button class="btn ghost" onclick={() => startJob(b)}>▶ Start job</button>{/if}
              <button class="btn" onclick={() => recordJob(b)}>📝 Record job</button>
            </div>
          </div>
        {:else}
          <p>No jobs assigned to you right now. The manager assigns jobs from the fair queue.</p>
        {/each}
      </div>

      <form id="operator-job-form" class="card" onsubmit={completeJob}>
        <h3 style="margin-top:0">📝 Complete a job & raise bill</h3>
        <label for="op-job-booking">My booking</label>
        <select id="op-job-booking" value={job.booking_id} onchange={(e) => pickBooking(Number(e.currentTarget.value))} required>
          <option value={0}>— pick an assigned job —</option>
          {#each active as b}<option value={b.id}>#{b.id} {b.farmer_name} · {services[b.service]?.label ?? b.service} · {fmt(b.scheduled_start)}</option>{/each}
        </select>
        {#if job.booking_id}
          {@const sel = active.find((x: any) => x.id == job.booking_id)}
          {#if sel}<p><small>Machine: <b>{machineName(sel.machine_id)}</b> (meter {machine(sel.machine_id)?.hour_meter ?? '—'}h) · Farmer: {sel.farmer_name} ({sel.village})</small></p>{/if}
        {/if}
        <div class="grid" style="grid-template-columns:1fr 1fr;gap:.5rem">
          <span><label for="op-start">Start hour-meter</label><input id="op-start" type="number" step="0.1" bind:value={job.start_meter} /></span>
          <span><label for="op-end">End hour-meter</label><input id="op-end" type="number" step="0.1" bind:value={job.end_meter} /></span>
        </div>
        <label for="op-stuck">Stuck / idle hours (excluded from bill — e.g. wet black soil)</label>
        <input id="op-stuck" type="number" step="0.1" bind:value={job.stuck_hours} />
        <label for="op-acres">Area covered (acres) — ends bigha arguments</label>
        <input id="op-acres" type="number" step="0.1" bind:value={job.area_acres} />
        <label for="op-photo">Photo of finished field (file name)</label>
        <input id="op-photo" bind:value={job.photo_name} placeholder="field-photo.jpg" />
        <label for="op-diesel">Diesel used this job (litres)</label>
        <input id="op-diesel" type="number" step="0.1" bind:value={job.diesel_litres} />
        <label><input type="checkbox" style="width:auto" bind:checked={job.farmer_confirmed} /> Farmer confirmed on screen ✓</label>
        <p><small>Billable hours: <b>{jobHours}</b> — stuck hours are excluded; bill follows the recorded work.</small></p>
        <button class="btn">Complete job & bill</button>
      </form>
    </div>

    <div class="grid cols2">
      <form class="card" onsubmit={logDiesel}>
        <h3 style="margin-top:0">⛽ Diesel fill</h3>
        <label for="op-d-machine">Machine</label>
        <select id="op-d-machine" bind:value={diesel.machine_id} required><option value={0}>— select machine —</option>{#each machines as m}<option value={m.id}>{m.name}</option>{/each}</select>
        <label for="op-d-booking">Job / booking (optional)</label>
        <select id="op-d-booking" bind:value={diesel.booking_id}><option value={0}>— yard fill —</option>{#each myBookings as b}<option value={b.id}>#{b.id} {b.farmer_name}</option>{/each}</select>
        <div class="grid" style="grid-template-columns:1fr 1fr;gap:.5rem">
          <span><label for="op-d-litres">Litres</label><input id="op-d-litres" type="number" step="0.1" bind:value={diesel.litres} /></span>
          <span><label for="op-d-cost">Cost ₹</label><input id="op-d-cost" type="number" bind:value={diesel.cost} /></span>
        </div>
        <button class="btn amber" style="margin-top:.5rem">Log diesel</button>
        {#if myDieselLogs.length}<p><small>Recent: {#each myDieselLogs.slice(0, 5) as d}{d.litres}L · {/each}</small></p>{/if}
      </form>

      <div class="card">
        <h3 style="margin-top:0">✅ My completed jobs ({myJobs.length})</h3>
        <table><thead><tr><th>Job</th><th>Hours</th><th>Acres</th><th>Photo</th><th>Farmer confirmed</th><th>Amount</th></tr></thead><tbody>
          {#each myJobs as j}
            <tr><td>#{j.booking_id}</td><td>{j.hours}{#if j.stuck_hours} <small>({j.stuck_hours}h stuck excluded)</small>{/if}</td><td>{j.area_acres}</td><td>{j.photo_name || '—'}</td><td>{j.farmer_confirmed ? '✓' : '—'}</td><td>{inr(j.amount)}</td></tr>
          {:else}
            <tr><td colspan="6">No completed jobs yet — complete your first job from the form above.</td></tr>
          {/each}
        </tbody></table>
      </div>
    </div>

    <div class="card">🍃 <b>Stubble rule:</b> completing a Combine Harvester job automatically suggests a <b>Straw Reaper</b> booking for the farmer — burning stubble can cost them Kisan Samman Nidhi & MSP sales for a year.</div>
  {/if}
</div>
