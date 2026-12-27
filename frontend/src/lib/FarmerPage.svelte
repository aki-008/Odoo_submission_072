<script lang="ts">
  import Icon from './Icon.svelte';
  import { api, inr } from './api';

  let { farmers = [], fields = [], bookings = [], invoices = [], machines = [], operators = [], services = {}, user, act, refresh, go }: any = $props();
  const BIGHA = 0.27; // MP bigha ≈ acre (district-varying, shown in UI)

  // The logged-in farmer's own khata profile (linked at signup/demo login).
  const me = $derived(farmers.find((f: any) => f.id == user?.farmer_id) ?? null);
  const myFields = $derived(me ? (me.fields ?? fields.filter((f: any) => f.farmer_id == me.id)) : []);
  const myBookings = $derived(me ? [...bookings].filter((b: any) => b.farmer_id == me.id).sort((a: any, b: any) => b.id - a.id) : []);
  const myInvoices = $derived(me ? invoices.filter((inv: any) => inv.farmer_id == me.id) : []);
  const activeBookings = $derived(myBookings.filter((b: any) => ['pending', 'scheduled', 'confirmed', 'in_progress'].includes(b.status)));
  const nextBooking = $derived([...myBookings]
    .filter((b: any) => ['scheduled', 'confirmed', 'in_progress'].includes(b.status) && b.scheduled_start)
    .sort((a: any, b: any) => +new Date(a.scheduled_start) - +new Date(b.scheduled_start))[0] ?? null);
  const outstanding = $derived(myInvoices.reduce((sum: number, inv: any) => sum + Math.max(0, (inv.amount || 0) - (inv.paid || 0)), 0));
  const totalAcres = $derived(myFields.reduce((sum: number, f: any) => sum + (f.acres || 0), 0));

  const fmt = (iso: string) => iso ? new Date(iso).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) : '—';
  const fmtDate = (iso: string) => iso ? new Date(iso + 'T00:00:00').toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }) : '—';
  const machineName = (id: number) => machines.find((m: any) => m.id == id)?.name ?? '—';
  const operatorName = (id: number) => operators.find((o: any) => o.id == id)?.name ?? '—';

  // ---- book a machine (saved fields only, acres canonical) ----
  let nb = $state({ field_id: 0, service: 'tractor_rotavator', crop: 'soybean', requested_date: '', notes: '' });
  async function bookMachine(e: Event) {
    e.preventDefault();
    if (!me) return;
    await act(async () => {
      const payload = {
        farmer_id: me.id, field_id: Number(nb.field_id) || null, service: nb.service, crop: nb.crop,
        source: 'app', requested_date: nb.requested_date, est_qty: 0, notes: nb.notes,
      };
      const r = await api.post('/api/bookings', payload);
      nb = { field_id: 0, service: 'tractor_rotavator', crop: 'soybean', requested_date: '', notes: '' };
      return r;
    }, 'Request sent — it joins the fair first-come-first-served queue. Hindi confirmation:');
  }

  // ---- save a field once, in acres (bigha converter included) ----
  let nfield = $state({ name: 'Main field', village: '', acres: 0, bigha: 0 });
  async function saveField(e: Event) {
    e.preventDefault();
    if (!me) return;
    const acres = Number(nfield.acres) || +(Number(nfield.bigha) * BIGHA).toFixed(2);
    if (!acres) { await act(async () => { throw new Error('Enter the field size in acres or bigha.'); }, ''); return; }
    await act(async () => {
      const r = await api.post('/api/fields', { farmer_id: me.id, name: nfield.name || 'Field', village: nfield.village || me.village || '', acres });
      nfield = { name: 'Main field', village: '', acres: 0, bigha: 0 };
      return r;
    }, `Field saved once in acres (${acres} ac) — you never need to repeat it ✓`);
  }
  const bighaPreview = $derived(Number(nfield.bigha) * BIGHA);
  const statusClass = (s: string) => s === 'completed' ? '' : s === 'pending' ? 'amber' : (s === 'cancelled' ? 'red' : 'grey');
</script>

<div style="display:grid;gap:1rem">
  <div style="display:flex;gap:.6rem;flex-wrap:wrap;align-items:center">
    <div>
      <h2 style="margin:0"><Icon symbol="👨‍🌾" /> Farmer dashboard</h2>
      <small style="color:var(--muted)">Book a machine, see your booking status and bills — simple, bilingual and first-come-first-served.</small>
    </div>
    <span style="flex:1"></span>
    <button class="btn ghost" onclick={() => refresh()}>↻ Refresh my khata</button>
  </div>

  {#if !me}
    <div class="card">
      <h3 style="margin-top:0">Farmer profile not linked yet</h3>
      <p>Your login <b>{user?.email}</b> is not linked to a farmer khata record, so there are no fields, bookings or bills to show.</p>
      <p><small>Please ask the owner or manager to link your login to your existing farmer khata record.</small></p>
      <button class="btn ghost" onclick={() => go('farmer')}>Refresh my dashboard</button>
    </div>
  {:else}
    <div class="grid cols3">
      <div class="card"><small>My fields</small><h2 style="margin:.2rem 0">{myFields.length}</h2><small>{totalAcres.toFixed(2)} acres ≈ {(totalAcres / BIGHA).toFixed(1)} bigha</small></div>
      <div class="card"><small>Active bookings</small><h2 style="margin:.2rem 0">{activeBookings.length}</h2><small>{#if nextBooking}Next: {fmt(nextBooking.scheduled_start)}{:else}No visit scheduled yet{/if}</small></div>
      <div class="card"><small>Outstanding balance</small><h2 style="margin:.2rem 0">{inr(outstanding)}</h2><small>{myInvoices.length} bill(s) in my khata</small></div>
      <div class="card"><small>My details</small><h2 style="margin:.2rem 0">{me.name}</h2><small>{me.village || 'village not set'}{#if me.phone} · <Icon symbol="📞" size={13} /> {me.phone}{/if}{#if me.group_discount_pct} · <span class="pill amber">{me.group_name} −{me.group_discount_pct}%</span>{/if}</small></div>
    </div>

    <div class="grid cols2">
      <form class="card" onsubmit={bookMachine}>
        <h3 style="margin-top:0"><Icon symbol="🚜" /> Book a machine</h3>
        <p class="sec-desc">Pick a saved field, a service and a date — your request joins the fair queue.</p>
        <label for="fp-field">My field (saved once in acres)</label>
        <select id="fp-field" bind:value={nb.field_id} required>
          <option value={0}>— select my field —</option>
          {#each myFields as f}<option value={f.id}>{f.name} · {f.acres} acres · {f.village}</option>{/each}
        </select>
        {#if !myFields.length}<p><small>No saved field yet — add one in “My fields” below first.</small></p>{/if}
        <label for="fp-service">Service</label>
        <select id="fp-service" bind:value={nb.service}>
          {#each Object.entries(services) as [k, v]: any}<option value={k}>{v.label} — {inr(v.rate)}/{v.unit}</option>{/each}
        </select>
        <label for="fp-crop">Crop</label>
        <select id="fp-crop" bind:value={nb.crop}><option value="soybean">Soybean</option><option value="wheat">Wheat</option><option value="other">Other</option></select>
        <label for="fp-date">Date needed</label>
        <input id="fp-date" type="date" bind:value={nb.requested_date} required />
        <label for="fp-notes">Notes (optional — e.g. “12 bigha reported”)</label>
        <input id="fp-notes" bind:value={nb.notes} placeholder="Any detail for the team…" />
        <button class="btn" style="margin-top:.6rem" disabled={!myFields.length}>Send booking request</button>
        <p><small>Fair queue: requests are served first-come-first-served. You will get a confirmation in simple Hindi.</small></p>
      </form>

      <div class="card">
        <h3 style="margin-top:0"><Icon symbol="📋" /> My bookings ({myBookings.length})</h3>
        <p class="sec-desc">Live status of every request, in first-come-first-served order.</p>
        {#each myBookings as b (b.id)}
          <div style="border-bottom:1px solid var(--line);padding:.6rem 0">
            <div style="display:flex;align-items:center;gap:.5rem;flex-wrap:wrap">
              <b>{b.id} · {services[b.service]?.label ?? b.service}</b>
              <span class="pill {statusClass(b.status)}">{b.status.replace('_', ' ')}</span>
              {#if b.status === 'pending'}<span class="pill grey">Queue position {b.queue_position}</span>{/if}
            </div>
            <p style="margin:.3rem 0 0"><small><Icon symbol="🗓️" size={13} /> {fmtDate(b.requested_date)} · <Icon symbol="🌱" size={13} /> {b.crop} · <Icon symbol="📐" size={13} /> {b.field_acres || b.est_qty || 0} acres</small></p>
            {#if b.scheduled_start}<p style="margin:.25rem 0"><small><Icon symbol="🗓️" /> {fmt(b.scheduled_start)} → {fmt(b.scheduled_end)} · {machineName(b.machine_id)} + {operatorName(b.operator_id)}</small></p>{/if}
            {#if b.hindi_sms}<p style="margin:.25rem 0"><small>{b.hindi_sms}</small></p>{/if}
          </div>
        {:else}
          <p>No bookings yet — send your first request above.</p>
        {/each}
      </div>
    </div>

    <div class="grid cols2">
      <div class="card">
        <h3 style="margin-top:0"><Icon symbol="🌾" /> My fields (saved once, in acres)</h3>
        <p class="sec-desc">Saved once in acres — you never need to repeat your field size.</p>
        <table><thead><tr><th>Field</th><th>Village</th><th>Acres</th><th>≈ Bigha</th></tr></thead><tbody>
          {#each myFields as f}
            <tr><td>{f.name}</td><td>{f.village || me.village}</td><td>{f.acres}</td><td>{(f.acres / BIGHA).toFixed(1)}</td></tr>
          {:else}
            <tr><td colspan="4">No saved fields yet — add one on the right.</td></tr>
          {/each}
        </tbody></table>
        <p><small>1 MP bigha ≈ {BIGHA} acre (varies by district).</small></p>
      </div>

      <form class="card" onsubmit={saveField}>
        <h3 style="margin-top:0"><Icon symbol="➕" /> Save a field</h3>
        <p class="sec-desc">Add a field in acres or bigha; we convert it and remember it for you.</p>
        <label for="fp-fname">Field name</label>
        <input id="fp-fname" bind:value={nfield.name} required />
        <label for="fp-fvillage">Village</label>
        <input id="fp-fvillage" bind:value={nfield.village} placeholder={me.village || 'Borda / Hatod / Sanwer…'} />
        <div class="grid" style="grid-template-columns:1fr 1fr;gap:.5rem">
          <span><label for="fp-facres">Size in acres</label><input id="fp-facres" type="number" step="0.1" bind:value={nfield.acres} /></span>
          <span><label for="fp-fbigha">…or in bigha</label><input id="fp-fbigha" type="number" step="0.5" bind:value={nfield.bigha} /></span>
        </div>
        {#if nfield.bigha}<p><small>{nfield.bigha} bigha ≈ {bighaPreview.toFixed(2)} acres</small></p>{/if}
        <button class="btn" style="margin-top:.5rem">Save field</button>
        <p><small>Saved once — a returning farmer never repeats it.</small></p>
      </form>
    </div>

    <div class="card">
      <h3 style="margin-top:0"><Icon symbol="🧾" /> My bills & payment history (no GST on machine hire)</h3>
      <p class="sec-desc">One clear bill per job — machine hire has no GST. Pay cash, UPI or after crop sale.</p>
      <table><thead><tr><th>Bill #</th><th>What it is for</th><th>Amount</th><th>Paid</th><th>Balance</th><th>Status</th><th>Reminders</th></tr></thead><tbody>
        {#each myInvoices as inv}
          <tr>
            <td>#{inv.id}</td>
            <td><small>{inv.lines}</small></td>
            <td>{inr(inv.amount)}</td><td>{inr(inv.paid)}</td><td><b>{inr(inv.balance)}</b></td>
            <td><span class="pill {inv.status === 'paid' ? '' : inv.status === 'partial' ? 'amber' : 'red'}">{inv.status}</span></td>
            <td>{inv.reminders}</td>
          </tr>
        {:else}
          <tr><td colspan="7">No bills yet — a bill is created automatically after your job is recorded.</td></tr>
        {/each}
      </tbody></table>
      <p><small>Pay by cash, UPI, or after your crop is sold at the mandi. Questions? Contact the Dharti office.</small></p>
    </div>
  {/if}
</div>
