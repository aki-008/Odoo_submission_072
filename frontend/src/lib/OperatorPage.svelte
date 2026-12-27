<script lang="ts">
  import Icon from './Icon.svelte';
  import { onMount, onDestroy } from 'svelte';
  import { api, inr } from './api';

  let { bookings = [], machines = [], farmers = [], operators = [], jobs = [], dieselLogs = [], jobSessions = [], operatorLogs = [], services = {}, user, act, refresh, go }: any = $props();

  const DIESEL_RATE = 95; // ₹/L estimate, same assumption as the owner dashboard

  // Auto-refresh so jobs assigned by the manager show up without manual reload.
  let pollTimer: any;
  onMount(() => {
    refresh();
    pollTimer = setInterval(() => { refresh(); }, 15000);
  });
  onDestroy(() => clearInterval(pollTimer));

  // The logged-in operator's own fleet profile (linked when the admin created this login ID).
  const me = $derived(
    operators.find((o: any) => user?.operator_id != null && o.id == user.operator_id)
    ?? operators.find((o: any) => o.login_email && user?.email && o.login_email.toLowerCase() === user.email.toLowerCase())
    ?? null
  );
  const myBookings = $derived(me ? bookings.filter((b: any) => b.operator_id == me.id) : []);
  const hasValidDate = (iso: string) => !!iso && !Number.isNaN(new Date(iso).getTime());
  const active = $derived([...myBookings]
    .filter((b: any) => ['scheduled', 'in_progress', 'confirmed'].includes(b.status))
    .sort((a: any, b: any) => {
      const ta = hasValidDate(a.scheduled_start) ? +new Date(a.scheduled_start) : Infinity;
      const tb = hasValidDate(b.scheduled_start) ? +new Date(b.scheduled_start) : Infinity;
      return ta - tb;
    }));
  const myJobBookingIds = $derived(new Set(myBookings.map((b: any) => b.id)));
  const myJobs = $derived(jobs.filter((j: any) => myJobBookingIds.has(j.booking_id)));
  const todayJobs = $derived(active.filter((b: any) => !hasValidDate(b.scheduled_start) || isToday(b.scheduled_start)));
  const overdueJobs = $derived(active.filter((b: any) => hasValidDate(b.scheduled_start) && !isToday(b.scheduled_start) && new Date(b.scheduled_start) < startOfToday()));
  const upcomingJobs = $derived(active.filter((b: any) => hasValidDate(b.scheduled_start) && !isToday(b.scheduled_start) && new Date(b.scheduled_start) >= startOfToday()));
  const mySessions = $derived(jobSessions.filter((s: any) => s.operator_id == me?.id || myJobBookingIds.has(s.booking_id)));
  const liveSession = $derived(mySessions.find((s: any) => ['running', 'stuck', 'stopped'].includes(s.status)) ?? null);
  const sessionFor = (bid: number) => mySessions.find((s: any) => s.booking_id == bid && s.status !== 'completed');
  const totalHours = $derived(myJobs.reduce((sum: number, j: any) => sum + (j.hours || 0), 0));
  const todayJobsDone = $derived(myJobs.filter((j: any) => isToday(j.created_at)));
  const todayHours = $derived(todayJobsDone.reduce((sum: number, j: any) => sum + (j.hours || 0), 0));
  const todayAcres = $derived(todayJobsDone.reduce((sum: number, j: any) => sum + (j.area_acres || 0), 0));
  const todayEarned = $derived(Math.round(todayHours * (me?.hourly_wage || 0)));
  const dieselLitres = $derived(myJobs.reduce((sum: number, j: any) => sum + (j.diesel_litres || 0), 0));
  const myDieselLogs = $derived(dieselLogs.filter((d: any) => d.booking_id && myJobBookingIds.has(d.booking_id)));
  const myActivity = $derived(operatorLogs.filter((l: any) => l.operator_id == me?.id).slice(0, 8));

  const machineName = (id: number) => machines.find((m: any) => m.id == id)?.name ?? '—';
  const machine = (id: number) => machines.find((m: any) => m.id == id);
  const fmt = (iso: string) => iso ? new Date(iso).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) : '—';
  function isToday(iso: string) { return !!iso && new Date(iso).toDateString() === new Date().toDateString(); }
  function startOfToday() { const d = new Date(); d.setHours(0, 0, 0, 0); return d; }
  // Session timestamps come from the backend in UTC; booking times are local wall-clock.
  function parseUtc(iso: string): Date | null {
    if (!iso) return null;
    return new Date(/[zZ]$|[+-]\d{2}:?\d{2}$/.test(iso) ? iso : iso + 'Z');
  }
  const fmtDur = (secs: number) => {
    const s = Math.max(0, Math.floor(secs));
    const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), sec = s % 60;
    return `${h}:${String(m).padStart(2, '0')}:${String(sec).padStart(2, '0')}`;
  };
  const phoneDigits = (p: string) => (p || '').replace(/[^\d+]/g, '');

  // ---- live clock for the running meter ----
  let nowTs = $state(Date.now());
  $effect(() => {
    const t = setInterval(() => (nowTs = Date.now()), 1000);
    return () => clearInterval(t);
  });
  function sessionTiming(s: any) {
    const started = parseUtc(s.started_at)?.getTime();
    if (!started) return { elapsed: 0, stuck: 0, working: 0 };
    const endTs = s.stopped_at ? parseUtc(s.stopped_at)?.getTime() ?? nowTs : nowTs;
    const elapsed = Math.max(0, (endTs - started) / 1000);
    let stuck = s.stuck_seconds || 0;
    if (s.status === 'stuck' && s.stuck_started_at) stuck += Math.max(0, (nowTs - parseUtc(s.stuck_started_at)!.getTime()) / 1000);
    return { elapsed, stuck, working: Math.max(0, elapsed - stuck) };
  }

  // ----  Start meter / ⏸ Stuck / ⏹ Stop meter ----
  let startMeters = $state<Record<number, number>>({});
  let endMeters = $state<Record<number, number>>({});
  const startMeterFor = (b: any) => startMeters[b.id] ?? machine(b.machine_id)?.hour_meter ?? 0;
  const endMeterFor = (s: any) => endMeters[s.id] ?? machine(s.machine_id)?.hour_meter ?? s.start_meter ?? 0;
  async function startMeter(b: any) {
    await act(() => api.post('/api/job-sessions', { booking_id: b.id, start_meter: Number(startMeterFor(b)) }),
      ` Meter started for job #${b.id} — timer running, all the best!`);
  }
  async function toggleStuck(s: any) {
    const action = s.status === 'stuck' ? 'stop' : 'start';
    await act(() => api.post(`/api/job-sessions/${s.id}/stuck`, { action }),
      action === 'start' ? 'Marked stuck — this time will NOT be billed' : 'Resumed — stuck time excluded from the bill ✓');
  }
  async function stopMeter(s: any) {
    await act(() => api.post(`/api/job-sessions/${s.id}/stop`, { end_meter: Number(endMeterFor(s)) }),
      'Meter stopped — now add acres, field photo and farmer confirmation below');
  }
  function scrollToLive() {
    document.getElementById('operator-live')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  // ---- complete a stopped session: acres + photo upload + farmer confirm (+ diesel) ----
  let completion = $state({ area_acres: 0, diesel_litres: 0, photo_name: '', farmer_confirmed: false, confirm_name: '' });
  let photoData = $state('');
  let completionFor = $state<number | null>(null);
  $effect(() => {
    if (liveSession?.status === 'stopped' && completionFor !== liveSession.id) {
      completionFor = liveSession.id;
      const b = bookings.find((x: any) => x.id == liveSession.booking_id);
      completion = { area_acres: b?.field_acres || b?.est_qty || 0, diesel_litres: 0, photo_name: '', farmer_confirmed: false, confirm_name: b?.farmer_name ?? '' };
      photoData = '';
    }
  });
  function readDataUrl(file: File): Promise<string> {
    return new Promise((resolve, reject) => {
      const r = new FileReader();
      r.onload = () => resolve(String(r.result));
      r.onerror = reject;
      r.readAsDataURL(file);
    });
  }
  function downscalePhoto(file: File): Promise<string> {
    return new Promise((resolve, reject) => {
      const url = URL.createObjectURL(file);
      const img = new Image();
      img.onload = () => {
        URL.revokeObjectURL(url);
        const scale = Math.min(1, 1024 / Math.max(img.width, img.height));
        const c = document.createElement('canvas');
        c.width = Math.max(1, Math.round(img.width * scale)); c.height = Math.max(1, Math.round(img.height * scale));
        c.getContext('2d')?.drawImage(img, 0, 0, c.width, c.height);
        resolve(c.toDataURL('image/jpeg', 0.72));
      };
      img.onerror = reject;
      img.src = url;
    });
  }
  async function onPhoto(e: Event) {
    const file = (e.currentTarget as HTMLInputElement).files?.[0];
    if (!file) return;
    completion.photo_name = file.name;
    try { photoData = await downscalePhoto(file); } catch { photoData = await readDataUrl(file); }
  }
  async function completeSession(s: any) {
    await act(async () => {
      if (!completion.farmer_confirmed) throw new Error('Farmer confirmation pending — show the hours/acres to the farmer and tick “Farmer confirmed”.');
      if (!completion.photo_name && !photoData) throw new Error('Field photo pending — upload a photo of the finished field (or type its file name).');
      if (!(Number(completion.area_acres) > 0)) throw new Error('Enter the area covered in acres.');
      const r = await api.post(`/api/job-sessions/${s.id}/complete`, {
        area_acres: Number(completion.area_acres), diesel_litres: Number(completion.diesel_litres) || 0,
        photo_name: completion.photo_name, photo_data: photoData,
        farmer_confirmed: completion.farmer_confirmed, farmer_confirm_name: completion.confirm_name,
      });
      completionFor = null; photoData = '';
      return r;
    }, 'Job completed — bill created ✓');
  }

  // ----  diesel: quick entry against the running job + yard fills ----
  let quickDiesel = $state({ litres: 0, cost: 0 });
  async function logQuickDiesel(s: any) {
    await act(async () => {
      if (!(Number(quickDiesel.litres) > 0)) throw new Error('Enter diesel litres filled.');
      const cost = Number(quickDiesel.cost) || Math.round(Number(quickDiesel.litres) * DIESEL_RATE);
      const r = await api.post('/api/diesel', { machine_id: s.machine_id, booking_id: s.booking_id, litres: Number(quickDiesel.litres), cost });
      quickDiesel = { litres: 0, cost: 0 };
      return r;
    }, ' Diesel logged against this job ✓');
  }
  let diesel = $state({ machine_id: 0, booking_id: 0, litres: 0, cost: 0 });
  async function logDiesel(e: Event) {
    e.preventDefault();
    await act(async () => {
      if (!diesel.machine_id) throw new Error('Pick the machine you filled diesel in.');
      const cost = Number(diesel.cost) || Math.round(Number(diesel.litres) * DIESEL_RATE);
      const r = await api.post('/api/diesel', { ...diesel, machine_id: Number(diesel.machine_id), booking_id: Number(diesel.booking_id) || null, litres: Number(diesel.litres), cost });
      diesel = { machine_id: diesel.machine_id, booking_id: 0, litres: 0, cost: 0 };
      return r;
    }, 'Diesel noted against machine & job ✓');
  }

  // ---- my availability + quick breakdown report ----
  async function setMyStatus(status: string) {
    await act(() => api.post(`/api/operators/${me.id}/status`, { status }),
      status === 'on_leave' ? 'Marked on leave — manager can see it.' : 'Back available ✓');
  }
  let bd = $state({ machine_id: 0, description: '' });
  const myMachineIds = $derived([...new Set([...myBookings.map((b: any) => b.machine_id), liveSession?.machine_id].filter(Boolean))]);
  async function reportBreakdown(e: Event) {
    e.preventDefault();
    await act(async () => {
      if (!bd.machine_id) throw new Error('Pick the machine that broke down.');
      const r = await api.post('/api/breakdowns', { machine_id: Number(bd.machine_id), description: bd.description.trim() || 'Breakdown reported by operator from the field' });
      bd = { machine_id: bd.machine_id, description: '' };
      return r;
    }, ' Breakdown reported — mechanic notified');
  }
</script>

<div style="display:grid;gap:1rem">
  <div style="display:flex;gap:.6rem;flex-wrap:wrap;align-items:center">
    <div>
      <h2 style="margin:0"><Icon symbol="🚜" /> Operator dashboard</h2>
      <small style="color:var(--muted)">{me ? `${me.name} · ${inr(me.hourly_wage)}/hr` : 'Your jobs only'} — start the meter, mark stuck time, stop, then photo + farmer confirm to bill.</small>
    </div>
    <span style="flex:1"></span>
    <button class="btn ghost" onclick={() => refresh()}>↻ Refresh my jobs</button>
  </div>

  {#if !me}
    <div class="card">
      <h3 style="margin-top:0">Operator profile not linked yet</h3>
      <p>Your login <b>{user?.email}</b> is not linked to a fleet operator record, so there are no assigned jobs to show.</p>
      <p><small>Ask the admin to create or link your operator login from the Admin · logins page.</small></p>
      <button class="btn ghost" onclick={() => refresh()}>Refresh my dashboard</button>
    </div>
  {:else}
    <div class="grid cols3">
      <div class="card"><small>Today's jobs</small><h2 style="margin:.2rem 0">{todayJobs.length + overdueJobs.length}</h2><small>{todayJobs.length} today · {overdueJobs.length} overdue · {upcomingJobs.length} upcoming</small></div>
      <div class="card"><small>Running now</small><h2 style="margin:.2rem 0">{liveSession ? (liveSession.status === 'stopped' ? '⏹ stopped' : liveSession.status === 'stuck' ? '⏸ stuck' : '▶ running') : '—'}</h2><small>{liveSession ? `job #${liveSession.booking_id} · ${liveSession.farmer_name}` : 'no live meter — start a job below'}</small></div>
      <div class="card"><small>Earned today</small><h2 style="margin:.2rem 0">{inr(todayEarned)}</h2><small>{todayHours.toFixed(1)}h · {todayAcres.toFixed(1)} acres · salary due {inr(me.salary_due ?? 0)}</small></div>
      <div class="card"><small>My status</small><h2 style="margin:.2rem 0"><span class="pill {me.status === 'on_leave' ? 'grey' : me.status === 'on_job' ? 'amber' : ''}">{me.status.replace('_', ' ')}</span></h2>
        <small>{#if me.phone}<Icon symbol="📞" size={13} /> {me.phone}{:else}no phone on file{/if} · {totalHours.toFixed(1)}h total · {dieselLitres.toFixed(1)}L diesel</small>
        <div style="margin-top:.4rem">
          {#if me.status === 'on_leave'}
            <button class="btn ghost" onclick={() => setMyStatus('available')}>I'm back — available</button>
          {:else}
            <button class="btn ghost" disabled={!!liveSession && liveSession.status !== 'stopped'} onclick={() => setMyStatus('on_leave')}>Mark on leave</button>
            {#if liveSession && liveSession.status !== 'stopped'}<small> finish the running job first</small>{/if}
          {/if}
        </div>
      </div>
    </div>

    <!-- ================= LIVE METER PANEL ================= -->
    {#if liveSession}
      {@const s = liveSession}
      {@const t = sessionTiming(s)}
      {@const sb = bookings.find((x: any) => x.id == s.booking_id)}
      <div class="card" id="operator-live" style="border:2px solid {s.status === 'stuck' ? 'var(--red)' : 'var(--agri)'}">
        <h3 style="margin-top:0">
          {#if s.status === 'stuck'}⏸ STUCK — timer excluded from bill{:else if s.status === 'stopped'}⏹ Meter stopped — finish the job{:else}<Icon symbol="🔴" /> LIVE — meter running{/if}
          <small>· Job #{s.booking_id} {s.farmer_name} ({s.village}) · {services[s.service]?.label ?? s.service} · {s.machine_name}</small>
        </h3>
        <div class="grid cols3" style="text-align:center">
          <div><small>Working time (billable)</small><h2 style="margin:.15rem 0">{fmtDur(t.working)}</h2></div>
          <div><small>Stuck time (excluded)</small><h2 style="margin:.15rem 0">{fmtDur(t.stuck)}</h2><small>a {(t.stuck / 3600).toFixed(2)}h</small></div>
          <div><small>Elapsed since start</small><h2 style="margin:.15rem 0">{fmtDur(t.elapsed)}</h2><small>started {fmt(s.started_at)} at {s.start_meter}h</small></div>
        </div>

        {#if s.status === 'running' || s.status === 'stuck'}
          <div style="display:flex;gap:.5rem;flex-wrap:wrap;align-items:end;margin-top:.8rem">
            {#if s.status === 'running'}
              <button class="btn amber" onclick={() => toggleStuck(s)}>⏸ I'm stuck (wet soil / waiting)</button>
            {:else}
              <button class="btn" onclick={() => toggleStuck(s)}><Icon symbol="▶" /> Resume work</button>
            {/if}
            <span><label for="op-end-meter-{s.id}">End hour-meter</label>
              <input id="op-end-meter-{s.id}" type="number" step="0.1" style="width:150px" value={endMeterFor(s)}
                onchange={(e) => (endMeters[s.id] = Number(e.currentTarget.value))} /></span>
            <button class="btn ghost" onclick={() => stopMeter(s)}>⏹ Stop meter</button>
          </div>
          <p><small>Read the machine's hour-meter and tap <b>Stop meter</b>. Stuck time is already excluded — it will not be billed.</small></p>
        {/if}

        <div style="display:flex;gap:.5rem;flex-wrap:wrap;align-items:end;border-top:1px solid var(--line);padding-top:.7rem;margin-top:.4rem">
          <span><label for="op-q-litres"><Icon symbol="⛽" /> Diesel fill — litres</label>
            <input id="op-q-litres" type="number" step="0.1" style="width:120px" bind:value={quickDiesel.litres} placeholder="20" /></span>
          <span><label for="op-q-cost">Cost ₹ (blank = litres × ₹{DIESEL_RATE})</label>
            <input id="op-q-cost" type="number" style="width:150px" bind:value={quickDiesel.cost} placeholder={quickDiesel.litres ? String(Math.round(quickDiesel.litres * DIESEL_RATE)) : 'auto'} /></span>
          <button class="btn amber" onclick={() => logQuickDiesel(s)}>Log diesel for this job</button>
        </div>

        {#if s.status === 'stopped'}
          <div style="border-top:1px solid var(--line);padding-top:.7rem;margin-top:.6rem">
            <p style="margin-top:0"><small>Meter <b>{s.start_meter}h → {s.end_meter}h</b> · elapsed {(t.elapsed / 3600).toFixed(2)}h · stuck <b>{(t.stuck / 3600).toFixed(2)}h excluded</b> · billable working <b>{fmtDur(t.working)}</b>
              {#if sb}· booked {sb.field_acres || sb.est_qty || 0} acres{/if}</small></p>
            <div class="grid" style="grid-template-columns:1fr 1fr;gap:.5rem">
              <span><label for="op-c-acres">Area covered (acres)</label>
                <input id="op-c-acres" type="number" step="0.1" bind:value={completion.area_acres} /></span>
              <span><label for="op-c-diesel">Diesel used this job (litres)</label>
                <input id="op-c-diesel" type="number" step="0.1" bind:value={completion.diesel_litres} /></span>
            </div>
            <label for="op-c-photo"><Icon symbol="📷" /> Photo of finished field</label>
            <input id="op-c-photo" type="file" accept="image/*" capture="environment" onchange={onPhoto} />
            {#if photoData}<img src={photoData} alt="Finished field" style="width:100%;max-width:320px;border-radius: 0;margin-top:.4rem;border:1px solid var(--line)" />{/if}
            <label for="op-c-photof">…or photo file name</label>
            <input id="op-c-photof" bind:value={completion.photo_name} placeholder="field-photo.jpg" />
            <label for="op-c-confirm-name">Farmer's name (confirmation)</label>
            <input id="op-c-confirm-name" bind:value={completion.confirm_name} placeholder={sb?.farmer_name ?? ''} />
            <label style="display:flex;gap:.5rem;align-items:center;margin-top:.5rem">
              <input type="checkbox" style="width:auto;min-height:0" bind:checked={completion.farmer_confirmed} />
              <span><b>Farmer confirmed ✓</b> — farmer has seen hours/acres and agreed (required to bill)</span>
            </label>
            <button class="btn" style="margin-top:.6rem" onclick={() => completeSession(s)}><Icon symbol="✅" /> Complete job & bill</button>
            <small> Completing releases the machine & marks this job done.</small>
          </div>
        {/if}
      </div>
    {:else}
      <div class="card"><Icon symbol="▶" /> <b>No meter running.</b> Open one of today's jobs below, enter the machine's hour-meter reading and tap <b>Start meter</b> — then use <b>⏸ I'm stuck</b> whenever time shouldn't be billed (wet black soil, waiting), and <b>⏹ Stop meter</b> when done.</div>
    {/if}

    <!-- ================= TODAY'S JOBS ================= -->
    <div class="grid cols2">
      <div class="card">
        <h3 style="margin-top:0"><Icon symbol="🗓️" /> Today's jobs ({todayJobs.length + overdueJobs.length})</h3>
        <p class="sec-desc">Assigned jobs in order — start the meter when you reach the field.</p>
        {#each [...overdueJobs, ...todayJobs] as b (b.id)}
          {@const svc = services[b.service]}
          {@const sess = sessionFor(b.id)}
          {@const mineLive = sess && liveSession?.id === sess.id}
          <div style="border-bottom:1px solid var(--line);padding:.65rem 0;opacity:{sess && !mineLive ? .55 : 1}">
            <b>#{b.id} {b.farmer_name}</b>
            {#if overdueJobs.includes(b)}<span class="pill red">overdue</span>{/if}
            <span class="pill {sess?.status === 'stuck' ? 'red' : sess ? 'amber' : b.status === 'in_progress' ? 'amber' : 'grey'}">{sess ? sess.status : b.status.replace('_', ' ')}</span>
            <p style="margin:.25rem 0"><small>{fmt(b.scheduled_start)} → {fmt(b.scheduled_end)} · {b.village} · {b.crop}</small></p>
            <p style="margin:.25rem 0"><b>{svc?.label ?? b.service}</b> · {b.field_acres || b.est_qty || 0} acres · Machine: {machineName(b.machine_id)} (meter {machine(b.machine_id)?.hour_meter ?? '—'}h)</p>
            <p style="margin:.25rem 0"><small>{#if b.farmer_phone}<a href="tel:{phoneDigits(b.farmer_phone)}"><Icon symbol="📞" /> {b.farmer_phone}</a> · <a href="https://wa.me/91{phoneDigits(b.farmer_phone).replace(/\D/g, '')}" target="_blank" rel="noreferrer">WhatsApp</a>{:else}no phone on record{/if}</small></p>
            {#if b.notes}<p style="margin:.2rem 0"><small>Note: {b.notes}</small></p>{/if}
            {#if !sess}
              <div style="display:flex;gap:.4rem;flex-wrap:wrap;align-items:end;margin-top:.35rem">
                <span><label for="op-start-{b.id}">Start hour-meter</label>
                  <input id="op-start-{b.id}" type="number" step="0.1" style="width:140px" value={startMeterFor(b)}
                    onchange={(e) => (startMeters[b.id] = Number(e.currentTarget.value))} /></span>
                <button class="btn" disabled={!!liveSession} onclick={() => startMeter(b)}><Icon symbol="▶" /> Start meter</button>
                {#if liveSession}<small>finish job #{liveSession.booking_id} first</small>{/if}
              </div>
            {:else if mineLive}
              <button class="btn ghost" style="margin-top:.35rem" onclick={scrollToLive}><Icon symbol="🔴" /> {sess.status} — open live meter ↑</button>
            {/if}
          </div>
        {:else}
          <p>No jobs scheduled for today. Jobs you start from “Upcoming” work too — the manager plans the day.</p>
        {/each}

        {#if upcomingJobs.length}
          <h4 style="margin-bottom:.3rem">Upcoming ({upcomingJobs.length})</h4>
          {#each upcomingJobs as b (b.id)}
            {@const sessU = sessionFor(b.id)}
            <div style="border-bottom:1px solid var(--line);padding:.55rem 0">
              <b>#{b.id} {b.farmer_name}</b>
              <span class="pill {sessU?.status === 'stuck' ? 'red' : sessU ? 'amber' : b.status === 'in_progress' ? 'amber' : 'grey'}">{sessU ? sessU.status : b.status.replace('_', ' ')}</span>
              <p style="margin:.2rem 0"><small>{fmt(b.scheduled_start)} → {fmt(b.scheduled_end)} · {b.village} · {b.crop}</small></p>
              <p style="margin:.2rem 0"><b>{services[b.service]?.label ?? b.service}</b> · {b.field_acres || b.est_qty || 0} acres · Machine: {machineName(b.machine_id)} (meter {machine(b.machine_id)?.hour_meter ?? '—'}h)</p>
              {#if !sessU}
                <span style="display:inline-flex;gap:.3rem;align-items:center;margin-top:.25rem">Start meter
                  <input type="number" step="0.1" style="width:100px;min-height:36px" value={startMeterFor(b)} onchange={(e) => (startMeters[b.id] = Number(e.currentTarget.value))} aria-label="Start hour-meter" />
                  <button class="btn ghost" style="min-height:36px" disabled={!!liveSession} onclick={() => startMeter(b)}><Icon symbol="▶" /> Start</button></span>
              {:else if liveSession?.id === sessU.id}
                <button class="btn ghost" style="margin-top:.25rem" onclick={scrollToLive}><Icon symbol="🔴" /> {sessU.status} — open live meter ↑</button>
              {/if}
            </div>
          {/each}
        {/if}
      </div>

      <div style="display:grid;gap:1rem;align-content:start">
        <!-- yard / spare diesel -->
        <form class="card" onsubmit={logDiesel}>
          <h3 style="margin-top:0"><Icon symbol="⛽" /> Diesel fill (yard / spare)</h3>
          <p class="sec-desc">Log yard diesel against a machine so running costs stay accurate.</p>
          <label for="op-d-machine">Machine</label>
          <select id="op-d-machine" bind:value={diesel.machine_id} required><option value={0}>— select machine —</option>{#each machines as m}<option value={m.id}>{m.name}</option>{/each}</select>
          <label for="op-d-booking">Job / booking (optional)</label>
          <select id="op-d-booking" bind:value={diesel.booking_id}><option value={0}>— yard fill —</option>{#each myBookings as b}<option value={b.id}>#{b.id} {b.farmer_name}</option>{/each}</select>
          <div class="grid" style="grid-template-columns:1fr 1fr;gap:.5rem">
            <span><label for="op-d-litres">Litres</label><input id="op-d-litres" type="number" step="0.1" bind:value={diesel.litres} /></span>
            <span><label for="op-d-cost">Cost ₹ (blank = auto)</label><input id="op-d-cost" type="number" bind:value={diesel.cost} placeholder={diesel.litres ? String(Math.round(diesel.litres * DIESEL_RATE)) : ''} /></span>
          </div>
          <button class="btn amber" style="margin-top:.5rem">Log diesel</button>
          {#if myDieselLogs.length}
            <p style="margin-bottom:0"><small>Recent fills on my jobs: {#each myDieselLogs.slice(0, 5) as d}{d.litres}L ({machineName(d.machine_id)}){/each}</small></p>
          {/if}
        </form>

        <!-- breakdown -->
        <form class="card" onsubmit={reportBreakdown}>
          <h3 style="margin-top:0"><Icon symbol="🚨" /> Report breakdown</h3>
          <p class="sec-desc">Alert the mechanic instantly and let waiting farmers know.</p>
          <label for="op-bd-machine">Machine</label>
          <select id="op-bd-machine" bind:value={bd.machine_id} required>
            <option value={0}>— select machine —</option>
            {#each machines.filter((m: any) => !myMachineIds.length || myMachineIds.includes(m.id)) as m}<option value={m.id}>{m.name}</option>{/each}
          </select>
          <label for="op-bd-desc">What happened?</label>
          <input id="op-bd-desc" bind:value={bd.description} placeholder="Snapped belt mid-field…" />
          <button class="btn amber" style="margin-top:.5rem;background:var(--red);border-color:var(--red);color:#fff">Alert the mechanic</button>
          <p style="margin-bottom:0"><small>The manager sees it straight away and waiting farmers are told.</small></p>
        </form>
      </div>
    </div>

    <div class="grid cols2">
      <div class="card">
        <h3 style="margin-top:0"><Icon symbol="✅" /> My completed jobs ({myJobs.length})</h3>
        <p class="sec-desc">Finished work with billable hours, acres covered and earnings.</p>
        <table><thead><tr><th>Job</th><th>Meter / hours</th><th>Acres</th><th>Photo</th><th>Confirmed</th><th>Amount</th></tr></thead><tbody>
          {#each myJobs as j}
            <tr><td>#{j.booking_id}<br><small>{fmt(j.created_at)}</small></td>
              <td><small>{j.start_meter}→{j.end_meter}h</small><br>{j.hours}h{#if j.stuck_hours} <small>({j.stuck_hours}h stuck out)</small>{/if}{#if j.diesel_litres}<br><small><Icon symbol="⛽" /> {j.diesel_litres}L</small>{/if}</td>
              <td>{j.area_acres}</td>
              <td>{#if j.photo_data}<img src={j.photo_data} alt={j.photo_name || 'Field photo'} style="width:64px;height:48px;object-fit:cover;border-radius: 0" />{:else}{j.photo_name || '—'}{/if}</td>
              <td>{j.farmer_confirmed ? '✓' : '—'}</td><td>{inr(j.amount)}</td></tr>
          {:else}
            <tr><td colspan="6">No completed jobs yet — start a meter above, then stop &amp; complete it with photo + farmer confirm.</td></tr>
          {/each}
        </tbody></table>
      </div>

      <div class="card">
        <h3 style="margin-top:0"><Icon symbol="🧾" /> My recent activity</h3>
        <p class="sec-desc">Your logins, jobs, leaves and salary history in one place.</p>
        {#each myActivity as l}
          <p style="margin:.35rem 0"><small>{fmt(l.at)} · <b>{l.kind}</b> — {l.detail}</small></p>
        {:else}
          <p><small>Logins, meter starts/stops, stuck marks, completions and salary payments will appear here.</small></p>
        {/each}
        <p><Icon symbol="🍃" /> <b>Stubble rule:</b> completing a Combine Harvester job automatically suggests a <b>Straw Reaper</b> booking for the farmer — burning stubble can cost them Kisan Samman Nidhi &amp; MSP sales for a year.</p>
      </div>
    </div>
  {/if}
</div>
