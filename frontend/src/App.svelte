<script lang="ts">
  import { onMount } from 'svelte';
  import { api, inr } from './lib/api';
  import Navbar from './lib/Navbar.svelte';
  import LoginPage from './lib/LoginPage.svelte';
  import Footer from './lib/Footer.svelte';
  import type { AuthForm } from './lib/LoginPage.svelte';
  import AgriculturalWatermark from './lib/AgriculturalWatermark.svelte';
  import SeedlingLoader from './lib/SeedlingLoader.svelte';
  import ManagerPage from './lib/ManagerPage.svelte';
  import type { Lang } from './lib/Navbar.svelte';

  let lang = $state<Lang>('en');
  const copy = {
    en: { eyebrow: 'Dharti Agri Rentals · Indore', heroTitle: 'From the first call to the last payment after harvest.', heroSub: 'The digital backbone for a farm machinery rental business that has outgrown phone calls and a khata — serving ~1,200 small farmers across 40 villages near Indore.', getStarted: 'Get started →', demo: '▶ Try demo account', featuresTitle: '🕒 A year at Dharti — solved', ratesTitle: '💰 Rental rates', book: 'Book now →', galleryTitle: '🚜 Machinery & crops at Dharti', gallerySub: 'Our fleet works your seasons — soybean in monsoon, wheat in winter, grain weighed and bagged at harvest.', gallery: [['/images/gallery-wheat.svg', 'Wheat crop', 'Golden wheat ready for the combine harvester.'], ['/images/gallery-rice-sacks.svg', 'Rice in sack bags', 'Harvested paddy, weighed and bagged for the mandi.'], ['/images/gallery-soybean.svg', 'Soybean crop', 'Monsoon soybean, drilled and tended by our fleet.'], ['/images/tractor-rotavator.svg', 'Tractors & machinery', 'Tractors, seed drills, harvesters, reapers and tools on rent.']],
      problemsTitle: '⚠ How things run today', problems: [['📞 Bookings get forgotten', 'Calls, missed calls and WhatsApp voice notes — written nowhere, lost by evening.'], ['📖 Diary-only schedule', 'Machine availability lives in a diary only the manager can read.'], ['📐 Paper area & hours', 'Bigha or acres noted on paper — argued over at payment time.'], ['📕 Khata dues', 'Credit in a khata book, chased only after the crop is sold.'], ['📉 No machine-wise picture', 'No clear view of revenue per machine, anywhere — money lost, farmers kept waiting.']],
      journeyTitle: '🧭 From first call to last payment after harvest', steps: [['Request reaches us', 'A call, missed call or WhatsApp voice note becomes a booking — no request lost. Farmer, village, field, crop and date captured once.'], ['Field saved once, in acres', 'Bigha converted once (it varies by district) and saved — a returning farmer never repeats it. Confirmation in simple Hindi on the farmer’s phone.'], ['Fair, conflict-free queue', 'First-come-first-served and visible to everyone. Assignment checks machine & operator overlap, including drive time between villages — one machine is never promised twice. Agreed group rates honoured.'], ['Job recorded on the phone', 'The operator logs start/end hour-meter, acres covered, a field photo and diesel against machine & job; stuck hours in wet black soil are excluded. The farmer confirms on screen — and the bill follows the record.'], ['One clear bill, paid your way', 'One itemised bill per farmer (no GST on machine hire) with reminders until paid — cash, UPI, or after the crop is sold at the mandi. The owner sees income, running cost, utilisation, dues by village, operator pay and the 40% harvester subsidy.']],
      rolesTitle: '👥 One platform, four journeys', roles: [['👑', 'Owner', 'Revenue & running cost per machine, utilisation, farmer dues, operator pay and subsidy tracking — today, this week, this season.'], ['🗂️', 'Manager', 'Farmer & field records, booking inbox, fair queue, machine/operator availability, tool store, spares and engine-hour servicing.'], ['🚜', 'Operator', 'Assignments on the phone: hour-meter readings, acres, diesel, field photo and farmer confirmation — straight from the field.'], ['👨‍🌾', 'Farmer', 'Simple bilingual booking, fields saved once, booking status, clear bills and payment history — in Hindi or English.']],
      introTitle: '🌾 Meet Dharti Agri Rentals', introText: 'Dharti hires out farm machines to small farmers who grow soybean in the monsoon and wheat in winter. Most farm a few acres and cannot afford a tractor — so they hire one. One platform now carries every booking, machine, job, bill and payment.',
      whyTitle: '💚 Why choose Dharti', why: [['🌱 Made for small farms', 'Built for farmers with a few acres across 40 villages near Indore — soybean in monsoon, wheat in winter.'], ['📞 No request lost', 'Calls, missed calls and WhatsApp voice notes all become bookings, confirmed in simple Hindi.'], ['⚖️ Fair for every farmer', 'One visible queue, first-come-first-served — no jumping, and one machine never promised twice.'], ['🧾 Arguments removed', 'Fields saved once in acres, hours and acres on record, a photo and farmer confirmation — then one clear bill, with no GST on machine hire.']],
      ctaTitle: 'Ready when the rains are?', ctaText: 'Book a machine, check the queue, or open your dashboard — start with the demo account, no sign-up needed.', ctaBtn: 'Get started →',
      contactTitle: '📞 Contact Dharti Agri Rentals', contactSub: 'Questions about a booking, a machine or a bill? Reach the Dharti team — or start instantly with the demo account.', contacts: [['📍', 'Office', 'Indore, Madhya Pradesh'], ['📩', 'Email', 'owner@dharti.in'], ['🚜', 'Service area', '~1,200 farmers across 40 villages near Indore']] },
    hi: { eyebrow: 'धर्ति एग्री रेंटल्स · इंदौर', heroTitle: 'पहली कॉल से फसल के बाद अंतिम भुगतान तक।', heroSub: 'फोन कॉल और खाता से आगे बढ़े कृषि मशीनरी किराया व्यवसाय की डिजिटल रीढ़ — इंदौर के निकट 40 गाँवों के ~1,200 छोटे किसानों की सेवा।', getStarted: 'शुरू करें →', demo: '▶ डेमो खाता आज़माएँ', featuresTitle: '🕒 धर्ति में एक वर्ष — समाधान', ratesTitle: '💰 किराया दरें', book: 'अभी बुक करें →', galleryTitle: '🚜 धर्ति में मशीनरी और फसलें', gallerySub: 'हमारी मशीनरी आपके मौसमों में काम करती है — मानसून में सोयाबीन, सर्दियों में गेहूँ, कटाई पर तौलकर बोरी में अनाज।', gallery: [['/images/gallery-wheat.svg', 'गेहूँ की फसल', 'कम्बाइन हार्वेस्टर के लिए तैयार सुनहरा गेहूँ।'], ['/images/gallery-rice-sacks.svg', 'बोरियों में चावल', 'कटी धान, तौलकर मंडी के लिए बोरी में पैक।'], ['/images/gallery-soybean.svg', 'सोयाबीन फसल', 'हमारी मशीनरी से बुवाई और देखभाल वाली मानसूनी सोयाबीन।'], ['/images/tractor-rotavator.svg', 'ट्रैक्टर और मशीनरी', 'किराए पर ट्रैक्टर, सीड ड्रिल, हार्वेस्टर, रीपर और औज़ार।']],
      problemsTitle: '⚠ आज हालात कैसे हैं', problems: [['📞 बुकिंग भूल जाती है', 'कॉल, मिस्ड कॉल और व्हाट्सऐप वॉइस नोट — कहीं लिखे नहीं, शाम तक गुम।'], ['📖 डायरी में शेड्यूल', 'मशीन की उपलब्धता सिर्फ़ मैनेजर की डायरी में होती है।'], ['📐 काग़ज़ पर क्षेत्र और घंटे', 'बीघा या एकड़ काग़ज़ पर लिखा — भुगतान समय विवाद।'], ['📕 खाता उधारी', 'खाता किताब में उधारी, वसूली सिर्फ़ फ़सल बिकने के बाद।'], ['📉 मशीनवार तस्वीर नहीं', 'कहीं भी मशीनवार आय की स्पष्ट जानकारी नहीं — नुक़सान, और किसानों का इंतज़ार।']],
      journeyTitle: '🧭 पहली कॉल से फ़सल के बाद अंतिम भुगतान तक', steps: [['अनुरोध हम तक पहुँचता है', 'कॉल, मिस्ड कॉल या व्हाट्सऐप वॉइस नोट बुकिंग बनता है — कोई अनुरोध नहीं खोता। किसान, गाँव, खेत, फ़सल और तारीख़ एक बार दर्ज।'], ['खेत एक बार, एकड़ में दर्ज', 'बीघा एक बार बदला जाता है (ज़िले अनुसार बदलता है) और सेव होता है — लौटने वाला किसान दोबारा नहीं बताता। किसान के फ़ोन पर सरल हिंदी में पुष्टि।'], ['उचित, बिना टकराव वाली कतार', 'पहले आओ-पहले पाओ, सबके लिए दृश्य। असाइनमेंट मशीन और ऑपरेटर के टकराव की जाँच करता है, गाँवों के बीच ड्राइव समय सहित — एक मशीन कभी दो किसानों को नहीं। समूह दरें लागू।'], ['काम फ़ोन पर दर्ज', 'ऑपरेटर आवर-मीटर की शुरुआत/अंत, कवर किया क्षेत्र, खेत की तस्वीर और मशीन व काम के अनुसार डीज़ल दर्ज करता है; फँसे घंटे (गीली काली मिट्टी) बिल में नहीं। किसान स्क्रीन पर पुष्टि करता है — बिल उसी रिकॉर्ड से बनता है।'], ['एक स्पष्ट बिल, आपकी तरह भुगतान', 'प्रति किसान एक विस्तृत बिल (मशीन किराए पर कोई GST नहीं), भुगतान तक रिमाइंडर — नकद, UPI, या मंडी में फ़सल बिकने के बाद। मालिक देखता है आय, लागत, उपयोग, गाँववार बकाया, ऑपरेटर वेतन और 40% हार्वेस्टर सब्सिडी।']],
      rolesTitle: '👥 एक प्लेटफ़ॉर्म, चार अनुभव', roles: [['👑', 'मालिक', 'प्रति मशीन आय और लागत, उपयोग, किसान बकाया, ऑपरेटर वेतन और सब्सिडी ट्रैकिंग — आज, इस सप्ताह, इस सीज़न।'], ['🗂️', 'मैनेजर', 'किसान और खेत रिकॉर्ड, बुकिंग इनबॉक्स, उचित कतार, मशीन/ऑपरेटर उपलब्धता, औज़ार स्टोर, स्पेयर और इंजन-घंटे सर्विसिंग।'], ['🚜', 'ऑपरेटर', 'फ़ोन पर असाइनमेंट: आवर-मीटर रीडिंग, एकड़, डीज़ल, खेत की तस्वीर और किसान पुष्टि — सीधे खेत से।'], ['👨‍🌾', 'किसान', 'सरल द्विभाषी बुकिंग, एक बार सेव खेत, बुकिंग स्थिति, स्पष्ट बिल और भुगतान इतिहास — हिंदी या अंग्रेज़ी में।']],
      introTitle: '🌾 धर्ति एग्री रेंटल्स से मिलें', introText: 'धर्ति इंदौर के निकट छोटे किसानों को कृषि मशीनें किराए पर देती है — मानसून में सोयाबीन, सर्दियों में गेहूँ। अधिकांश के पास कुछ एकड़ ही ज़मीन है और ट्रैक्टर ख़रीदना संभव नहीं — इसलिए वे किराए पर लेते हैं। अब एक ही प्लेटफ़ॉर्म पर हर बुकिंग, मशीन, काम, बिल और भुगतान।',
      whyTitle: '💚 धर्ति क्यों चुनें', why: [['🌱 छोटे खेतों के लिए बना', 'इंदौर के निकट 40 गाँवों के कुछ एकड़ वाले किसानों के लिए — मानसून में सोयाबीन, सर्दियों में गेहूँ।'], ['📞 कोई अनुरोध नहीं खोता', 'कॉल, मिस्ड कॉल और व्हाट्सऐप वॉइस नोट सभी बुकिंग बनते हैं, सरल हिंदी में पुष्टि के साथ।'], ['⚖️ हर किसान के लिए उचित', 'एक दृश्य कतार, पहले आओ-पहले पाओ — कोई कतार नहीं छलांगता, और एक मशीन कभी दो किसानों को वादा नहीं।'], ['🧾 विवाद समाप्त', 'खेत एक बार एकड़ में सेव, रिकॉर्ड में घंटे और एकड़, तस्वीर और किसान पुष्टि — फिर एक स्पष्ट बिल, मशीन किराए पर कोई GST नहीं।']],
      ctaTitle: 'बारिश के लिए तैयार हैं?', ctaText: 'मशीन बुक करें, कतार देखें, या अपना डैशबोर्ड खोलें — डेमो खाते से शुरू करें, साइन-अप ज़रूरी नहीं।', ctaBtn: 'शुरू करें →',
      contactTitle: '📞 धर्ति एग्री रेंटल्स से संपर्क करें', contactSub: 'बुकिंग, मशीन या बिल के बारे में प्रश्न? धर्ति टीम से संपर्क करें — या डेमो खाते से तुरंत शुरू करें।', contacts: [['📍', 'कार्यालय', 'इंदौर, मध्य प्रदेश'], ['📩', 'ईमेल', 'owner@dharti.in'], ['🚜', 'सेवा क्षेत्र', 'इंदौर के निकट 40 गाँवों के ~1,200 किसान']] },
  };
  let t = $derived(copy[lang]);

  let tab = $state('dashboard');
  let sidebarCollapsed = $state(localStorage.getItem('dharti-sidebar-collapsed') === '1');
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
  let view = $state<'home' | 'login'>('home');
  async function init() {
    if (localStorage.getItem('dharti_token') ?? sessionStorage.getItem('dharti_token')) {
      try { user = await api.get('/api/auth/me'); }
      catch { localStorage.removeItem('dharti_token'); sessionStorage.removeItem('dharti_token'); }
    }
    authReady = true;
    if (user) await loadAll();
  }
  onMount(init);
  /** Throws on failure so LoginPage can show the error inline. */
  async function authLogin(mode: 'login' | 'register', form: AuthForm, remember = true) {
    err = ''; ok = '';
    const path = mode === 'register' ? '/api/auth/register' : '/api/auth/login';
    const body = mode === 'register' ? form : { email: form.email, password: form.password };
    const r = await api.post(path, body);
    localStorage.removeItem('dharti_token'); sessionStorage.removeItem('dharti_token');
    (remember ? localStorage : sessionStorage).setItem('dharti_token', r.token);
    user = r.user; view = 'home';
    ok = `Welcome, ${user.name} (${user.role}) ✓`;
    await loadAll();
  }
  async function demoAuth() { await authLogin('login', { name: '', email: 'owner@dharti.in', password: 'dharti123', role: 'owner' }); }
  async function demoLogin() { try { await demoAuth(); } catch (ex: any) { err = ex.message; } }
  function logout() { localStorage.removeItem('dharti_token'); sessionStorage.removeItem('dharti_token'); user = null; tab = 'dashboard'; view = 'home'; }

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
  <SeedlingLoader text={lang === 'hi' ? 'स्मार्ट खेती संचालन विकसित हो रहा है…' : undefined} />
{:else if !user}
  <!-- ================= LANDING + AUTH ================= -->
  {#if view === 'login'}
    <Navbar links={[]} ctaLabel={lang === 'hi' ? '← मुख्य पृष्ठ' : '← Back to home'} onCta={() => (view = 'home')} {lang} onLangChange={(l) => (lang = l)} />
    <LoginPage {lang} onSubmit={authLogin} onDemo={demoAuth} />
  {:else}
  <Navbar onDemo={demoLogin} onCta={() => (view = 'login')} {lang} onLangChange={(l) => (lang = l)} />
  <section id="top" class="hero">
    <img class="hero-img" src="/images/hero-tractor.jpg" alt="Tractor working in a golden wheat field in India" fetchpriority="high" />
    <div class="hero-overlay"></div>
    <AgriculturalWatermark variant="leaves" opacity={0.08} />
    <div class="hero-content">
      <p class="eyebrow">{t.eyebrow}</p>
      <h1>{t.heroTitle}</h1>
      <p class="hero-sub">{t.heroSub}</p>
      <p class="hero-actions"><button class="btn" onclick={() => (view = 'login')}>{t.getStarted}</button> <button class="btn secondary" onclick={demoLogin}>{t.demo}</button></p>
      <p class="demo-note"><small>Demo: owner@dharti.in · dharti123</small></p>
    </div>
  </section>
  <div class="landing-field-bg">
  <main class="landing-main">
    {#if err}<div class="err">{err}</div>{/if}{#if ok}<div class="ok">{ok}</div>{/if}

    <section id="intro" class="watermarked about" style="scroll-margin-top:5rem">
      <AgriculturalWatermark variant="tractor" opacity={0.05} />
      <div class="about-copy">
        <h2>{t.introTitle}</h2>
        <p>{t.introText}</p>
      </div>
      <figure class="about-photo">
        <img src="/images/soybean-field.jpg" alt="Lush green soybean field in India" loading="lazy" />
      </figure>
    </section>

    <section class="grid cols3 stats-grid">
      <div class="card stat-card"><small>Farmers & villages</small><strong>1,200 · 40</strong></div>
      <div class="card stat-card"><small>Fleet</small><strong>8 tractors</strong><small>+ 5 seed drills · 2 harvesters · 2 reapers · 18 tools · 10 operators</small></div>
      <div class="card stat-card"><small>Money owed, always visible</small><strong>Live khata</strong><small>per farmer, per village — no GST on machine hire</small></div>
    </section>

    <section id="rates" class="band section-mint watermarked" style="scroll-margin-top:5rem">
      <AgriculturalWatermark variant="leaves" opacity={0.05} />
      <div class="band-head">
        <h2>{t.ratesTitle}</h2>
        <p>Transparent prices with an operator included — no GST on machine hire.</p>
      </div>
      <div class="grid cols4">
        {#each [['Tractor + Rotavator','₹1,000 / hour','Breaks up the soil to get the field ready for sowing — with operator & diesel','/images/tractor-rotavator.jpg'],['Seed Drill','₹900 / acre','Sows soybean or wheat in straight rows at the right depth, pulled by our tractor with an operator','/images/seed-drill.jpg'],['Combine Harvester','₹2,000 / acre','Cuts, threshes & cleans the crop in one pass, with an operator — followed by a Straw Reaper booking','/images/combine-harvester.jpg'],['Small Tools','₹300 / day','Battery sprayers & water pumps taken home against a ₹1,000 deposit','/images/small-tools.jpg']] as [n, r, d, img]}
          <article class="card equipment-card service-card">
            <img class="equipment-img" src={img} alt={n} loading="lazy" />
            <div class="service-body">
              <h3>{n}</h3>
              <p class="price">{r}</p>
              <p class="service-desc">{d}</p>
            </div>
            <button class="btn" onclick={() => (view = 'login')}>{t.book}</button>
          </article>
        {/each}
      </div>
    </section>

    <section id="journey" class="watermarked" style="scroll-margin-top:5rem">
      <AgriculturalWatermark variant="field" opacity={0.05} />
      <div class="band-head solo">
        <h2>{t.journeyTitle}</h2>
      </div>
      <div class="grid cols2">
        {#each t.steps as [title, desc], i}
          <div class="card step-card">
            <div class="step-head"><span class="step-num">{i + 1}</span><h3>{title}</h3></div>
            <p>{desc}</p>
          </div>
        {/each}
      </div>
    </section>

    <section id="contact" class="contact-band" style="scroll-margin-top:5rem">
      <img class="contact-bg" src="/images/wheat-harvest.jpg" alt="" loading="lazy" aria-hidden="true" />
      <div class="contact-overlay"></div>
      <div class="contact-inner">
        <div class="contact-head">
          <h2>{t.contactTitle}</h2>
          <p class="contact-sub">{t.contactSub}</p>
          <p class="hero-actions contact-actions"><button class="btn" onclick={() => (view = 'login')}>{t.ctaBtn}</button> <button class="btn secondary" onclick={demoLogin}>{t.demo}</button></p>
        </div>
        <ul class="contact-list">
          {#each t.contacts as [icon, label, value]}
            <li><span class="contact-icon" aria-hidden="true">{icon}</span><span><strong>{label}</strong>{value}</span></li>
          {/each}
        </ul>
      </div>
    </section>
  </main>
  <Footer {lang} onLogin={() => (view = 'login')} />
  </div>
  {/if}
{:else}
<!-- ================= APP (logged in) ================= -->
<div class="app-shell" class:sidebar-collapsed={sidebarCollapsed}>
<Navbar
  variant="sidebar"
  bind:collapsed={sidebarCollapsed}
  links={[
    { href: '#dashboard', icon: '📊', label: 'Owner dashboard' },
    { href: '#manager', icon: '🗂️', label: 'Manager desk' },
    { href: '#bookings', icon: '📞', label: 'Booking inbox & queue' },
    { href: '#jobs', icon: '🚜', label: 'Field jobs & diesel' },
    { href: '#tools', icon: '🔧', label: 'Small tools' },
    { href: '#maintenance', icon: '🛠', label: 'Maintenance' },
    { href: '#billing', icon: '🧾', label: 'Khata & billing' },
    { href: '#farmers', icon: '👨‍🌾', label: 'Farmers & fields' },
  ]}
  activeHref={'#' + tab}
  onNavigate={(link) => (tab = link.href.slice(1))}
  userLabel={`${user.name} · ${user.role}`}
  ctaLabel="Logout"
  onCta={logout}
  {lang}
  onLangChange={(l) => (lang = l)}
/>
<div class="app-body">
<p class="app-tagline">From the first call to the last payment after harvest. No GST on machine hire.</p>

<main class="app-main">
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

  {#if tab === 'manager'}
    <ManagerPage
      {bookings} {machines} {operators} {farmers} {tools} {issues} {spares} {breakdowns} {services} {assign}
      bighaFactor={BIGHA} {act} refresh={loadAll} go={(t: string) => (tab = t)}
    />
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
<Footer variant="app" {lang} />
</div>
</div>
{/if}

<style>
  /* App shell: content shifts beside the collapsible sidebar (widths match Navbar.svelte). */
  .app-shell { --sidebar-width: 264px; }
  .app-shell.sidebar-collapsed { --sidebar-width: 76px; }
  .app-body { margin-left: var(--sidebar-width); min-height: 100vh; display: flex; flex-direction: column; transition: margin-left .25s ease; }
  .app-main { flex: 1; width: 100%; max-width: 1180px; margin: 0 auto; padding: 1rem; display: grid; gap: 1rem; align-content: start; }
  .app-tagline { margin: 0; padding: .6rem 1.25rem 0; color: var(--muted); font-size: .88rem; }
  @media (max-width: 860px) { .app-body { margin-left: 0; } }

  .hero { position: relative; overflow: hidden; min-height: 600px; display: grid; align-items: center; isolation: isolate; }
  .hero-img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; object-position: center 58%; z-index: -2; }
  .hero-overlay { position: absolute; inset: 0; z-index: -1; background: linear-gradient(90deg, rgba(15,42,29,.93) 0%, rgba(23,61,43,.80) 42%, rgba(23,61,43,.35) 75%, rgba(23,61,43,.12) 100%); }
  .hero-content { max-width: 1080px; margin: 0 auto; width: 100%; padding: 5.5rem 1.25rem; color: #fff; position: relative; z-index: 1; }
  .hero-content > * { max-width: 640px; }
  .hero-content h1 { color: #fff; font-size: clamp(2.2rem, 5vw, 3.6rem); line-height: 1.08; margin: .5rem 0 .9rem; text-wrap: balance; }
  .eyebrow { color: var(--leaf-green, #75A982); font-weight: 700; letter-spacing: .08em; text-transform: uppercase; font-size: .8rem; margin: 0; }
  .hero-sub { color: rgba(255,255,255,.9); font-size: clamp(1rem, 1.6vw, 1.15rem); margin: 0 0 1.6rem; }
  .hero-actions { display: flex; gap: .65rem; flex-wrap: wrap; }
  .hero .btn.secondary { background: rgba(255,255,255,.12); color: #fff; border: 1px solid rgba(255,255,255,.55); backdrop-filter: blur(6px); }
  .hero .btn.secondary:hover { background: #fff; color: var(--forest); }
  .demo-note { color: rgba(255,255,255,.72); margin: 1rem 0 0; }
  .landing-field-bg {
    background-image: linear-gradient(rgba(250,251,249,.84), rgba(250,251,249,.88)), url('/images/rice-field.jpg');
    background-size: cover;
    background-position: center;
    background-repeat: no-repeat;
  }
  .landing-main { max-width: 1080px; margin: 0 auto; padding: 3rem 1.25rem 3.5rem; display: grid; gap: 3.75rem; }
  .watermarked { position: relative; overflow: hidden; }
  .watermarked > :not(.watermark) { position: relative; z-index: 1; }
  .band { border-radius: 24px; padding: clamp(1.5rem, 3.5vw, 2.5rem); border: 1px solid var(--border); }
  .band-head { margin-bottom: 1.25rem; }
  .band-head h2 { margin: 0 0 .35rem; }
  .band-head p { margin: 0; color: var(--muted); max-width: 560px; }

  .about { display: grid; grid-template-columns: 1.05fr 1fr; gap: 2rem; align-items: center; }
  .about-copy h2 { margin: 0 0 .7rem; font-size: clamp(1.5rem, 3vw, 2rem); }
  .about-copy p { color: var(--muted); margin: 0; font-size: 1.04rem; line-height: 1.7; }
  .about-photo { margin: 0; border-radius: 20px; overflow: hidden; border: 1px solid var(--border); box-shadow: 0 14px 36px rgba(23,61,43,.12); }
  .about-photo img { width: 100%; aspect-ratio: 4 / 3; object-fit: cover; display: block; }
  .stats-grid { gap: 1.1rem; }
  .stat-card { display: grid; gap: .25rem; align-content: start; padding: 1.3rem; }
  .stat-card small { color: var(--muted); font-weight: 550; }
  .stat-card strong { font-size: 1.7rem; font-weight: 700; color: var(--forest); letter-spacing: -.02em; line-height: 1.2; }

  .cols4 { display: grid; gap: 1.1rem; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); }
  .equipment-card { overflow: hidden; display: flex; flex-direction: column; padding: 0; }
  .equipment-card:hover { transform: translateY(-3px); box-shadow: 0 14px 36px rgba(23,61,43,.13); }
  .equipment-img { width: 100%; aspect-ratio: 4 / 3; object-fit: cover; display: block; background: var(--mint); }
  .service-body { padding: 1rem 1.1rem .5rem; flex: 1; display: flex; flex-direction: column; }
  .service-card h3 { margin: 0; font-size: 1.12rem; }
  .price { font-size: 1.35rem; font-weight: 700; color: var(--agri); margin: .3rem 0 .35rem; }
  .service-desc { color: var(--muted); font-size: .9rem; line-height: 1.55; margin: 0; }
  .service-card > .btn { margin: .85rem 1.1rem 1.1rem; align-self: flex-start; }

  .step-card { padding: 1.3rem; }
  .step-head { display: flex; align-items: center; gap: .7rem; margin-bottom: .55rem; }
  .step-head h3 { margin: 0; font-size: 1.08rem; }
  .step-card p { color: var(--muted); margin: 0; line-height: 1.6; }
  .step-num { display: inline-grid; place-items: center; flex: none; width: 34px; height: 34px; border-radius: 999px; background: var(--agri, #328451); color: #fff; font-weight: 700; font-size: .92rem; }

  .contact-band { position: relative; border-radius: 24px; overflow: hidden; isolation: isolate; padding: clamp(1.7rem, 4vw, 3rem); color: #fff; }
  .contact-bg { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; z-index: -2; }
  .contact-overlay { position: absolute; inset: 0; z-index: -1; background: linear-gradient(135deg, rgba(15,42,29,.94), rgba(23,61,43,.84)); }
  .contact-inner { position: relative; z-index: 1; }
  .contact-band h2 { color: #fff; margin: 0 0 .4rem; font-size: clamp(1.5rem, 3vw, 2rem); }
  .contact-sub { color: rgba(255,255,255,.86); max-width: 640px; margin: 0 0 1.35rem; }
  .contact-card { padding: 1.25rem; }
  .contact-card h3 { margin: 0 0 .35rem; font-size: 1.05rem; }
  .contact-card p { color: var(--muted); margin: 0; }
  .contact-actions { margin: 1.4rem 0 0; }

  @media (max-width: 860px) {
    .about { grid-template-columns: 1fr; gap: 1.3rem; }
    .about-photo { order: -1; }
    .about-photo img { aspect-ratio: 16 / 9; }
  }
  @media (max-width: 640px) {
    .hero { min-height: 560px; }
    .hero-overlay { background: linear-gradient(180deg, rgba(15,42,29,.86), rgba(23,61,43,.82)); }
    .hero-content { padding: 3.5rem 1.1rem; }
    .hero-actions .btn { flex: 1 1 170px; }
    .landing-main { padding: 2.25rem 1rem 2.75rem; gap: 2.75rem; }
    .band { border-radius: 18px; padding: 1.25rem; }
    .contact-band { border-radius: 18px; }
    .service-card > .btn { align-self: stretch; }
  }
</style>
