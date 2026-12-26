<script lang="ts">
  import AgriculturalWatermark from './AgriculturalWatermark.svelte';
  import type { Lang } from './Navbar.svelte';

  export interface AuthForm { name: string; email: string; password: string; role: string }

  let {
    lang = 'en',
    onSubmit,
    onDemo,
  }: {
    lang?: Lang;
    onSubmit: (mode: 'login' | 'register', form: AuthForm, remember: boolean) => Promise<void>;
    /** Logs in with a seeded demo account for the chosen role (owner/manager/operator/farmer). */
    onDemo: (role?: string) => Promise<void>;
  } = $props();

  const copy = {
    en: {
      tagline: 'From the first call to the last payment after harvest.',
      bullets: ['Book machines across 40 villages near Indore', 'Fair queue — no double bookings', 'Bills, khata & payments in one place'],
      welcome: 'Welcome back', create: 'Create your account',
      welcomeSub: 'Login to manage bookings, jobs, billing and more.',
      createSub: 'Choose how you use Dharti, then add your details.',
      name: 'Full name', namePh: 'e.g. Ramesh Patel',
      email: 'Email', emailPh: 'you@dharti.in',
      password: 'Password', show: 'Show', hide: 'Hide',
      remember: 'Remember me on this device',
      forgot: 'Forgot password?', forgotNote: 'No password reset yet — please contact the Dharti office and we will help you sign in.',
      roleTitle: "I'm joining as",
      roles: [
        { id: 'owner', icon: '👑', label: 'Owner', desc: 'Revenue, profits & reports' },
        { id: 'manager', icon: '🗂️', label: 'Manager', desc: 'Bookings, fleet, operator logins & maintenance' },
        { id: 'farmer', icon: '👨‍🌾', label: 'Farmer', desc: 'Book machines, view bills' },
      ],
      operatorNote: '🚜 Operator accounts are created by the manager — operators only log in with the ID and password given to them.',
      login: 'Login →', register: 'Sign up →', signingIn: 'Signing in…', creating: 'Creating account…',
      demo: '▶ Login with demo owner account',
      demoTitle: 'Try a demo role dashboard:',
      demoNote: 'owner@dharti.in / dharti123 · manager@dharti.in / manager123 · operator@dharti.in / operator123 · farmer@dharti.in / farmer123',
      noAccount: "New to Dharti?", hasAccount: 'Already have an account?',
      toRegister: 'Create an account', toLogin: 'Login',
      secure: '🔒 Your password is stored securely (hashed).',
    },
    hi: {
      tagline: 'पहली कॉल से फसल के बाद अंतिम भुगतान तक।',
      bullets: ['इंदौर के निकट 40 गाँवों में मशीन बुकिंग', 'सभी के लिए उचित कतार — डबल बुकिंग नहीं', 'बिल, खाता और भुगतान एक ही जगह'],
      welcome: 'स्वागत है', create: 'अपना खाता बनाएँ',
      welcomeSub: 'बुकिंग, काम, बिलिंग और अन्य प्रबंधन के लिए लॉग इन करें।',
      createSub: 'चुनें कि आप धर्ति का उपयोग कैसे करेंगे, फिर विवरण भरें।',
      name: 'पूरा नाम', namePh: 'जैसे रमेश पटेल',
      email: 'ईमेल', emailPh: 'you@dharti.in',
      password: 'पासवर्ड', show: 'दिखाएँ', hide: 'छिपाएँ',
      remember: 'इस डिवाइस पर याद रखें',
      forgot: 'पासवर्ड भूल गए?', forgotNote: 'अभी पासवर्ड रीसेट उपलब्ध नहीं है — कृपया धर्ति कार्यालय से संपर्क करें, हम मदद करेंगे।',
      roleTitle: 'मैं शामिल हो रहा हूँ',
      roles: [
        { id: 'owner', icon: '👑', label: 'मालिक', desc: 'आय, लाभ और रिपोर्ट' },
        { id: 'manager', icon: '🗂️', label: 'मैनेजर', desc: 'बुकिंग, मशीनरी, ऑपरेटर लॉगिन और रखरखाव' },
        { id: 'farmer', icon: '👨‍🌾', label: 'किसान', desc: 'मशीन बुक करें, बिल देखें' },
      ],
      operatorNote: '🚜 ऑपरेटर खाते मैनेजर बनाते हैं — ऑपरेटर केवल दिए गए आईडी और पासवर्ड से लॉग इन करते हैं।',
      login: 'लॉग इन →', register: 'साइन अप →', signingIn: 'लॉग इन हो रहा है…', creating: 'खाता बनाया जा रहा है…',
      demo: '▶ डेमो मालिक खाते से लॉग इन करें',
      demoTitle: 'डेमो भूमिका डैशबोर्ड आज़माएँ:',
      demoNote: 'owner@dharti.in / dharti123 · manager@dharti.in / manager123 · operator@dharti.in / operator123 · farmer@dharti.in / farmer123',
      noAccount: 'धर्ति में नए हैं?', hasAccount: 'पहले से खाता है?',
      toRegister: 'खाता बनाएँ', toLogin: 'लॉग इन',
      secure: '🔒 आपका पासवर्ड सुरक्षित रूप से (हैश करके) रखा जाता है।',
    },
  };
  let t = $derived(copy[lang]);
  const demoAccounts = [
    { role: 'owner', icon: '👑', en: 'Owner', hi: 'मालिक' },
    { role: 'manager', icon: '🗂️', en: 'Manager', hi: 'मैनेजर' },
    { role: 'operator', icon: '🚜', en: 'Operator', hi: 'ऑपरेटर' },
    { role: 'farmer', icon: '👨‍🌾', en: 'Farmer', hi: 'किसान' },
  ];

  let mode = $state<'login' | 'register'>('login');
  let form = $state<AuthForm>({ name: '', email: '', password: '', role: 'farmer' });
  let remember = $state(true);
  let showPw = $state(false);
  let busy = $state(false);
  let err = $state('');
  let showForgot = $state(false);

  async function submit(e: Event) {
    e.preventDefault();
    err = ''; busy = true;
    try { await onSubmit(mode, { ...form }, remember); }
    catch (ex: any) { err = ex.message || 'Something went wrong. Please try again.'; }
    finally { busy = false; }
  }
  async function demo(role = 'owner') {
    err = ''; busy = true;
    try { await onDemo(role); }
    catch (ex: any) { err = ex.message || 'Demo login failed. Is the backend running?'; }
    finally { busy = false; }
  }
</script>

<div class="login-layout">
  <aside class="brand-panel">
    <img class="brand-img" src="/images/hero-tractor.jpg" alt="Tractor working in a golden wheat field in India" />
    <div class="brand-overlay">
      <AgriculturalWatermark variant="wheat" opacity={0.1} />
      <div class="brand-text">
        <h2>{t.tagline}</h2>
        <ul>
          {#each t.bullets as b}<li>✓ {b}</li>{/each}
        </ul>
      </div>
    </div>
  </aside>

  <main class="form-panel">
    <div class="card_box">
      <div class="tabs" role="tablist" aria-label="Login or sign up">
        <button role="tab" aria-selected={mode === 'login'} class="btn {mode === 'login' ? '' : 'ghost'}" onclick={() => { mode = 'login'; err = ''; }}>{lang === 'hi' ? 'लॉग इन' : 'Login'}</button>
        <button role="tab" aria-selected={mode === 'register'} class="btn {mode === 'register' ? '' : 'ghost'}" onclick={() => { mode = 'register'; err = ''; }}>{lang === 'hi' ? 'साइन अप' : 'Sign up'}</button>
      </div>

      <h1>{mode === 'login' ? t.welcome : t.create}</h1>
      <p class="sub">{mode === 'login' ? t.welcomeSub : t.createSub}</p>

      {#if err}<div class="err" role="alert">{err}</div>{/if}

      <form onsubmit={submit}>
        {#if mode === 'register'}
          <fieldset class="roles">
            <legend>{t.roleTitle}</legend>
            <div class="role-grid" role="radiogroup" aria-label={t.roleTitle}>
              {#each t.roles as r}
                <label class="role-card {form.role === r.id ? 'selected' : ''}">
                  <input type="radio" name="role" value={r.id} checked={form.role === r.id} onchange={() => (form.role = r.id)} />
                  <span class="role-icon" aria-hidden="true">{r.icon}</span>
                  <span class="role-label">{r.label}</span>
                  <span class="role-desc">{r.desc}</span>
                </label>
              {/each}
            </div>
          </fieldset>
          <p class="hint">{t.operatorNote}</p>

          <label for="login-name">{t.name}</label>
          <input id="login-name" bind:value={form.name} required autocomplete="name" placeholder={t.namePh} />
        {/if}

        <label for="login-email">{t.email}</label>
        <input id="login-email" type="email" inputmode="email" bind:value={form.email} required autocomplete="email" placeholder={t.emailPh} autocapitalize="off" spellcheck="false" />

        <label for="login-password">{t.password}</label>
        <div class="pw-row">
          <input id="login-password" type={showPw ? 'text' : 'password'} bind:value={form.password} required minlength="6"
            autocomplete={mode === 'login' ? 'current-password' : 'new-password'} placeholder="••••••" />
          <button type="button" class="btn ghost pw-toggle" aria-pressed={showPw} onclick={() => (showPw = !showPw)}>{showPw ? t.hide : t.show}</button>
        </div>

        {#if mode === 'login'}
          <p class="hint">{t.operatorNote}</p>
          <div class="row-between">
            <label class="remember"><input type="checkbox" bind:checked={remember} /> {t.remember}</label>
            <button type="button" class="link-btn" onclick={() => (showForgot = !showForgot)}>{t.forgot}</button>
          </div>
          {#if showForgot}<p class="forgot-note">{t.forgotNote}</p>{/if}
        {:else}
          <p class="hint">{t.secure}</p>
        {/if}

        <button class="btn submit" disabled={busy}>
          {busy ? (mode === 'login' ? t.signingIn : t.creating) : (mode === 'login' ? t.login : t.register)}
        </button>
      </form>

      <div class="demo-box">
        <p class="demo-title">{t.demoTitle}</p>
        <div class="demo-grid">
          {#each demoAccounts as d}
            <button class="btn ghost demo-btn" onclick={() => demo(d.role)} disabled={busy}><span aria-hidden="true">{d.icon}</span> {lang === 'hi' ? d.hi : d.en}</button>
          {/each}
        </div>
        <p class="demo-note"><small>{t.demoNote}</small></p>
      </div>

      <p class="switch-line">
        {mode === 'login' ? t.noAccount : t.hasAccount}
        <button type="button" class="link-btn" onclick={() => { mode = mode === 'login' ? 'register' : 'login'; err = ''; }}>
          {mode === 'login' ? t.toRegister : t.toLogin}
        </button>
      </p>
    </div>
  </main>
</div>

<style>
  .login-layout { display: grid; grid-template-columns: 1fr 1fr; min-height: calc(100vh - 70px); }
  .brand-panel { position: relative; overflow: hidden; background: var(--forest, #173D2B); }
  .brand-img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; opacity: .9; }
  .brand-overlay { position: absolute; inset: 0; background: linear-gradient(180deg, rgba(23,61,43,.35), rgba(23,61,43,.88)); display: flex; align-items: flex-end; }
  .brand-text { position: relative; z-index: 1; color: #fff; padding: 2rem; }
  .brand-text h2 { color: #fff; font-size: clamp(1.4rem, 3vw, 2rem); margin: 0 0 1rem; }
  .brand-text ul { list-style: none; margin: 0; padding: 0; display: grid; gap: .45rem; font-weight: 550; }
  .form-panel { display: grid; place-content: center; justify-items: center; padding: 1.5rem 1rem 2.5rem; gap: 1rem; }
  .card_box { width: min(460px, 100%); background: var(--white, #fff); border: 1px solid var(--border, #E5EAE4); border-radius: 20px; padding: 1.6rem; box-shadow: 0 12px 32px rgba(23,61,43,.08); }
  .tabs { display: flex; gap: .5rem; }
  .tabs .btn { flex: 1; }
  h1 { margin: 1.1rem 0 .2rem; font-size: 1.7rem; }
  .sub { color: var(--muted, #858E87); margin: 0 0 1rem; }
  .roles { border: 0; margin: 0 0 .6rem; padding: 0; }
  .roles legend { font-size: .82rem; color: var(--muted, #858E87); font-weight: 500; margin-bottom: .45rem; }
  .role-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: .5rem; }
  .role-card { margin: 0; padding: .65rem .4rem; text-align: center; border: 1px solid var(--border, #E5EAE4); border-radius: 14px; cursor: pointer; display: grid; gap: .15rem; justify-items: center; transition: border-color .2s ease, background .2s ease; color: var(--ink, #202820); }
  .role-card:hover { border-color: var(--agri, #328451); }
  .role-card.selected { background: var(--mint, #EAF3EB); border-color: var(--agri, #328451); box-shadow: inset 0 0 0 1px var(--agri, #328451); }
  .role-card input { position: absolute; opacity: 0; width: 1px; min-height: 0; }
  .role-card input:focus-visible + .role-icon { outline: 2px solid var(--agri, #328451); outline-offset: 2px; }
  .role-icon { font-size: 1.35rem; }
  .role-label { font-weight: 700; color: var(--forest, #173D2B); font-size: .9rem; }
  .role-desc { font-size: .72rem; line-height: 1.3; color: var(--muted, #858E87); }
  .pw-row { display: flex; gap: .5rem; }
  .pw-row input { flex: 1; }
  .pw-toggle { flex: none; }
  .row-between { display: flex; justify-content: space-between; align-items: center; gap: .75rem; flex-wrap: wrap; margin-top: .5rem; }
  .remember { display: flex; align-items: center; gap: .45rem; margin: 0; color: var(--ink, #202820); font-size: .88rem; }
  .remember input { width: auto; min-height: 0; accent-color: #328451; }
  .link-btn { background: none; border: 0; color: var(--agri, #328451); font-weight: 650; padding: .4rem; min-height: 44px; }
  .link-btn:hover { text-decoration: underline; color: var(--forest, #173D2B); }
  .forgot-note, .hint { font-size: .85rem; color: var(--muted, #858E87); background: var(--soft, #F2F4F1); border-radius: 10px; padding: .55rem .7rem; margin: .45rem 0 0; }
  .submit { width: 100%; margin-top: 1rem; }
  .submit:disabled, .demo-btn:disabled { opacity: .6; cursor: wait; }
  .demo-box { margin-top: .9rem; border-top: 1px solid var(--border, #E5EAE4); padding-top: .85rem; }
  .demo-title { text-align: center; font-size: .82rem; font-weight: 600; color: var(--muted, #858E87); margin: 0 0 .5rem; }
  .demo-grid { display: grid; grid-template-columns: 1fr 1fr; gap: .5rem; }
  .demo-btn { width: 100%; gap: .35rem; }
  .demo-note { text-align: center; color: var(--muted, #858E87); margin: .5rem 0 0; overflow-wrap: anywhere; }
  .switch-line { text-align: center; margin: 1.1rem 0 0; color: var(--muted, #858E87); }
  @media (max-width: 860px) {
    .login-layout { grid-template-columns: 1fr; }
    .brand-panel { min-height: 190px; }
    .brand-text ul { display: none; }
    .form-panel { place-content: start center; }
  }
  @media (max-width: 420px) {
    .role-grid { grid-template-columns: repeat(2, 1fr); }
    .card_box { padding: 1.15rem; }
  }
</style>
