<script lang="ts">
  import Icon from './Icon.svelte';
  import { onMount } from 'svelte';
  import { api } from './api';

  let { user, act }: any = $props();

  let managers: any[] = $state([]);
  let operators: any[] = $state([]);
  let loaded = $state(false);
  let newMgr = $state({ name: '', email: '', password: '' });
  let newOp = $state({ name: '', phone: '', hourly_wage: 150, email: '', password: '' });
  let mgrAcct = $state({ manager_id: 0, name: '', email: '', password: '' });
  let opAcct = $state({ operator_id: 0, email: '', password: '' });
  let lastCred = $state<{ role: string; name: string; email: string; password: string } | null>(null);

  const genPassword = () => {
    const chars = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789';
    return Array.from({ length: 14 }, () => chars[Math.floor(Math.random() * chars.length)]).join('');
  };
  const genId = (prefix: string) => `${prefix}-${Math.random().toString(16).slice(2, 10)}@dharti.in`;

  async function loadAccounts() {
    try {
      const r = await api.get('/api/admin/accounts');
      managers = r.managers ?? [];
      operators = r.operators ?? [];
    } finally { loaded = true; }
  }
  onMount(loadAccounts);

  async function run(fn: () => Promise<any>, done: string) {
    const r = await act(fn, done);
    if (r) await loadAccounts();
    return r;
  }
  function pickManager(m: any) {
    mgrAcct = { manager_id: m.id, name: m.name, email: m.email, password: '' };
    document.getElementById('admin-manager-reset')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
  function pickOperator(o: any) {
    opAcct = { operator_id: o.id, email: o.login_email || '', password: '' };
    document.getElementById('admin-operator-reset')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
  async function createManager(e: Event) {
    e.preventDefault();
    const cred = { role: 'Manager', name: newMgr.name, email: newMgr.email.trim().toLowerCase(), password: newMgr.password };
    const r = await run(() => api.post('/api/admin/managers', { ...newMgr, email: cred.email }), 'Manager login created:');
    if (r) { lastCred = cred; newMgr = { name: '', email: '', password: '' }; }
  }
  async function resetManager(e: Event) {
    e.preventDefault();
    if (!mgrAcct.manager_id) { await act(async () => { throw new Error('Pick a manager first.'); }, ''); return; }
    const current = managers.find((m: any) => m.id === mgrAcct.manager_id);
    const cred = { role: 'Manager', name: mgrAcct.name || current?.name || 'Manager', email: mgrAcct.email.trim().toLowerCase(), password: mgrAcct.password };
    const r = await run(() => api.post(`/api/admin/managers/${mgrAcct.manager_id}/account`, { name: cred.name, email: cred.email, password: cred.password }), 'Manager login saved:');
    if (r) { lastCred = cred; mgrAcct = { manager_id: 0, name: '', email: '', password: '' }; }
  }
  async function createOperator(e: Event) {
    e.preventDefault();
    const cred = { role: 'Operator', name: newOp.name, email: newOp.email.trim().toLowerCase(), password: newOp.password };
    const r = await run(() => api.post('/api/operators', { ...newOp, hourly_wage: Number(newOp.hourly_wage), email: cred.email }), 'Operator login created:');
    if (r) { lastCred = cred; newOp = { name: '', phone: '', hourly_wage: 150, email: '', password: '' }; }
  }
  async function resetOperator(e: Event) {
    e.preventDefault();
    if (!opAcct.operator_id) { await act(async () => { throw new Error('Pick an operator first.'); }, ''); return; }
    const current = operators.find((o: any) => o.id === opAcct.operator_id);
    const cred = { role: 'Operator', name: current?.name ?? 'Operator', email: opAcct.email.trim().toLowerCase(), password: opAcct.password };
    const r = await run(() => api.post(`/api/operators/${opAcct.operator_id}/account`, { email: cred.email, password: cred.password }), 'Operator login saved:');
    if (r) { lastCred = cred; opAcct = { operator_id: 0, email: '', password: '' }; }
  }
  function copyCred() {
    if (!lastCred) return;
    navigator.clipboard?.writeText(`${lastCred.name} (${lastCred.role}) — Login ID: ${lastCred.email} · Password: ${lastCred.password}`);
    act(async () => ({}), 'Login details copied ✓');
  }
</script>

<div style="display:grid;gap:1rem">
  <div>
    <h2 style="margin:0"><Icon symbol="🔐" /> Admin · manager & operator logins</h2>
    <small style="color:var(--muted)">
      Signed in as admin <code>{user?.email}</code>. Only farmers can self-signup — create every manager and operator login here and share the credentials with them.
    </small>
  </div>

  {#if lastCred}
    <div class="ok" style="display:flex;gap:.6rem;flex-wrap:wrap;align-items:center">
      <span><Icon symbol="✅" /> <b>Share these login details with {lastCred.name} ({lastCred.role}):</b> ID <code>{lastCred.email}</code> · Password <code>{lastCred.password}</code></span>
      <button class="btn ghost" onclick={copyCred}><Icon symbol="📋" /> Copy details</button>
    </div>
  {/if}

  <div class="grid cols2">
    <form class="card" onsubmit={createManager}>
      <h3 style="margin-top:0"><Icon symbol="👑" /> Create manager login</h3>
      <label for="admin-mgr-name">Manager name</label>
      <input id="admin-mgr-name" bind:value={newMgr.name} required placeholder="e.g. Dharti Manager" />
      <label for="admin-mgr-email">Login ID (email)</label>
      <div style="display:flex;gap:.4rem">
        <input id="admin-mgr-email" type="email" bind:value={newMgr.email} required placeholder="manager@dharti.in" autocapitalize="off" spellcheck="false" />
        <button type="button" class="btn ghost" onclick={() => (newMgr.email = genId('manager'))}>Generate</button>
      </div>
      <label for="admin-mgr-password">Password (min 6 chars)</label>
      <div style="display:flex;gap:.4rem">
        <input id="admin-mgr-password" type="text" bind:value={newMgr.password} required minlength="6" autocomplete="new-password" placeholder="Share this with the manager" />
        <button type="button" class="btn ghost" onclick={() => (newMgr.password = genPassword())}>Generate</button>
      </div>
      <button class="btn" style="margin-top:.6rem">Create manager login</button>
    </form>

    <form class="card" id="admin-manager-reset" onsubmit={resetManager}>
      <h3 style="margin-top:0"><Icon symbol="🔑" /> Set / reset manager login</h3>
      <label for="admin-mgr-pick">Manager</label>
      <select id="admin-mgr-pick" bind:value={mgrAcct.manager_id} onchange={() => {
        const m = managers.find((x: any) => x.id === mgrAcct.manager_id);
        if (m) { mgrAcct.name = m.name; mgrAcct.email = m.email; mgrAcct.password = ''; }
      }}>
        <option value={0}>— select manager —</option>
        {#each managers as m}<option value={m.id}>{m.name} — {m.email}</option>{/each}
      </select>
      <label for="admin-mgr-rname">Name</label>
      <input id="admin-mgr-rname" bind:value={mgrAcct.name} placeholder="Manager name" />
      <label for="admin-mgr-remail">New login ID (email)</label>
      <input id="admin-mgr-remail" type="email" bind:value={mgrAcct.email} required placeholder="manager@dharti.in" autocapitalize="off" spellcheck="false" />
      <label for="admin-mgr-rpassword">New password (min 6 chars)</label>
      <div style="display:flex;gap:.4rem">
        <input id="admin-mgr-rpassword" type="text" bind:value={mgrAcct.password} required minlength="6" autocomplete="new-password" placeholder="New password" />
        <button type="button" class="btn ghost" onclick={() => (mgrAcct.password = genPassword())}>Generate</button>
      </div>
      <button class="btn" style="margin-top:.6rem">Save manager login</button>
    </form>
  </div>

  <div class="card">
    <h3 style="margin-top:0"><Icon symbol="👑" /> Managers</h3>
    <table>
      <thead><tr><th>Name</th><th>Login ID</th><th></th></tr></thead>
      <tbody>
        {#each managers as m}
          <tr><td>{m.name}</td><td><code>{m.email}</code></td><td><button class="btn ghost" onclick={() => pickManager(m)}>Reset login</button></td></tr>
        {:else}
          <tr><td colspan="3">No manager logins yet — create one above.</td></tr>
        {/each}
      </tbody>
    </table>
  </div>

  <div class="grid cols2">
    <form class="card" onsubmit={createOperator}>
      <h3 style="margin-top:0"><Icon symbol="🚜" /> Create operator login</h3>
      <label for="admin-op-name">Operator name</label>
      <input id="admin-op-name" bind:value={newOp.name} required placeholder="e.g. Rajesh Verma" />
      <div class="grid" style="grid-template-columns:1fr 1fr;gap:.5rem">
        <span><label for="admin-op-phone">Phone</label><input id="admin-op-phone" bind:value={newOp.phone} /></span>
        <span><label for="admin-op-wage">Hourly wage ₹</label><input id="admin-op-wage" type="number" bind:value={newOp.hourly_wage} /></span>
      </div>
      <label for="admin-op-email">Login ID (email)</label>
      <div style="display:flex;gap:.4rem">
        <input id="admin-op-email" type="email" bind:value={newOp.email} required placeholder="operator@dharti.in" autocapitalize="off" spellcheck="false" />
        <button type="button" class="btn ghost" onclick={() => (newOp.email = genId('operator'))}>Generate</button>
      </div>
      <label for="admin-op-password">Password (min 6 chars)</label>
      <div style="display:flex;gap:.4rem">
        <input id="admin-op-password" type="text" bind:value={newOp.password} required minlength="6" autocomplete="new-password" placeholder="Share this with the operator" />
        <button type="button" class="btn ghost" onclick={() => (newOp.password = genPassword())}>Generate</button>
      </div>
      <button class="btn" style="margin-top:.6rem">Create operator & login</button>
    </form>

    <form class="card" id="admin-operator-reset" onsubmit={resetOperator}>
      <h3 style="margin-top:0"><Icon symbol="🔑" /> Set / reset operator login</h3>
      <label for="admin-op-pick">Operator</label>
      <select id="admin-op-pick" bind:value={opAcct.operator_id} onchange={() => {
        const o = operators.find((x: any) => x.id === opAcct.operator_id);
        opAcct.email = o?.login_email || '';
        opAcct.password = '';
      }}>
        <option value={0}>— select operator —</option>
        {#each operators as o}<option value={o.id}>{o.name}{o.login_email ? ` — ${o.login_email}` : ' — no login yet'}</option>{/each}
      </select>
      <label for="admin-op-remail">Login ID (email)</label>
      <div style="display:flex;gap:.4rem">
        <input id="admin-op-remail" type="email" bind:value={opAcct.email} required placeholder="operator@dharti.in" autocapitalize="off" spellcheck="false" />
        <button type="button" class="btn ghost" onclick={() => (opAcct.email = genId('operator'))}>Generate</button>
      </div>
      <label for="admin-op-rpassword">New password (min 6 chars)</label>
      <div style="display:flex;gap:.4rem">
        <input id="admin-op-rpassword" type="text" bind:value={opAcct.password} required minlength="6" autocomplete="new-password" placeholder="New password" />
        <button type="button" class="btn ghost" onclick={() => (opAcct.password = genPassword())}>Generate</button>
      </div>
      <button class="btn" style="margin-top:.6rem">Save operator login</button>
    </form>
  </div>

  <div class="card">
    <h3 style="margin-top:0"><Icon symbol="🚜" /> Operators</h3>
    <table>
      <thead><tr><th>Name</th><th>Phone</th><th>Login ID</th><th></th></tr></thead>
      <tbody>
        {#each operators as o}
          <tr>
            <td>{o.name}</td>
            <td>{o.phone || '—'}</td>
            <td>{#if o.login_email}<code>{o.login_email}</code>{:else}<span class="pill amber">No login yet</span>{/if}</td>
            <td><button class="btn ghost" onclick={() => pickOperator(o)}>{o.login_email ? 'Reset login' : 'Create login'}</button></td>
          </tr>
        {:else}
          <tr><td colspan="4">{loaded ? 'No operators yet — add the first operator login above.' : 'Loading…'}</td></tr>
        {/each}
      </tbody>
    </table>
  </div>
</div>
