<script lang="ts">
  import type { Lang } from './Navbar.svelte';

  let {
    variant = 'landing',
    lang = 'en',
    onLogin,
  }: {
    /** `app` shows the MVP assumption flags instead of link columns. */
    variant?: 'landing' | 'app';
    lang?: Lang;
    onLogin?: () => void;
  } = $props();

  const copy = {
    en: {
      tagline: 'The digital backbone of a farm machinery rental business — from the first call to the last payment after harvest.',
      explore: 'Explore',
      links: [
        { href: '#intro', label: 'About us' },
        { href: '#rates', label: 'Our services' },
        { href: '#journey', label: 'How we work' },
        { href: '#contact', label: 'Contact' },
      ],
      rates: 'Rental rates',
      rateLines: ['Tractor + Rotavator · ₹1,000/hour', 'Seed Drill · ₹900/acre', 'Combine Harvester · ₹2,000/acre', 'Small Tools · ₹300/day'],
      reach: 'Reach us',
      reachLines: ['📍 Indore, Madhya Pradesh', '👨‍🌾 ~1,200 farmers · 40 villages', '📩 owner@dharti.in'],
      login: 'Login / Sign up →',
      legal: 'No GST on machine hire · Confirmations in simple Hindi',
      rights: 'Dharti Agri Rentals. All rights reserved.',
      assumptions: 'MVP assumption flags: 1 MP bigha ≈ 0.27 acre (district-varying) · Straw Reaper ₹800/acre (not priced in brief) · diesel ₹95/L estimate in dashboard · photo = file name (no upload yet).',
    },
    hi: {
      tagline: 'कृषि मशीनरी किराया व्यवसाय की डिजिटल रीढ़ — पहली कॉल से फ़सल के बाद अंतिम भुगतान तक।',
      explore: 'जानें',
      links: [
        { href: '#intro', label: 'हमारे बारे में' },
        { href: '#rates', label: 'हमारी सेवाएँ' },
        { href: '#journey', label: 'हम कैसे काम करते हैं' },
        { href: '#contact', label: 'संपर्क' },
      ],
      rates: 'किराया दरें',
      rateLines: ['ट्रैक्टर + रोटावेटर · ₹1,000/घंटा', 'सीड ड्रिल · ₹900/एकड़', 'कम्बाइन हार्वेस्टर · ₹2,000/एकड़', 'छोटे औज़ार · ₹300/दिन'],
      reach: 'संपर्क',
      reachLines: ['📍 इंदौर, मध्य प्रदेश', '👨‍🌾 ~1,200 किसान · 40 गाँव', '📩 owner@dharti.in'],
      login: 'लॉग इन / साइन अप →',
      legal: 'मशीन किराए पर कोई GST नहीं · सरल हिंदी में पुष्टि',
      rights: 'धर्ति एग्री रेंटल्स। सर्वाधिकार सुरक्षित।',
      assumptions: 'MVP धारणा संकेत: 1 MP बीघा ≈ 0.27 एकड़ (ज़िले अनुसार बदलता है) · स्ट्रॉ रीपर ₹800/एकड़ (विवरण में मूल्य नहीं) · डैशबोर्ड में डीज़ल ₹95/लीटर अनुमान · फ़ोटो = फ़ाइल नाम (अपलोड अभी नहीं)।',
    },
  };
  let t = $derived(copy[lang]);
  let year = new Date().getFullYear();

  const CREDITS = [
    { title: 'Agriculture in India — tractor farming Punjab', author: 'CIAT', license: 'CC BY-SA 2.0', url: 'https://commons.wikimedia.org/wiki/File:Agriculture_in_India_tractor_farming_Punjab_preparing_field_for_a_wheat_crop_without_burning_previous_crop_stalk.jpg' },
    { title: 'Mahindra Tractor, India', author: 'Clément Bardot', license: 'CC BY-SA 4.0', url: 'https://commons.wikimedia.org/wiki/File:Mahindra_Tractor,_India.jpg' },
    { title: 'Wheat harvest, Raisen district, Madhya Pradesh, India', author: 'Yann', license: 'CC BY-SA 4.0', url: 'https://commons.wikimedia.org/wiki/File:Wheat_harvest,_Raisen_district,_Madhya_Pradesh,_India.jpg' },
    { title: 'Grain Harvesting Machine', author: 'Fotokannan', license: 'CC BY 3.0', url: 'https://commons.wikimedia.org/wiki/File:Grain_Harvesting_Machine.JPG' },
    { title: 'Soyabean field', author: 'Albert Deccan', license: 'CC BY-SA 3.0', url: 'https://commons.wikimedia.org/wiki/File:Soyabean_field.jpg' },
    { title: 'Massey Ferguson 135 with Wärtsilä 200 seed drill', author: 'Antti Leppänen', license: 'CC BY 4.0', url: 'https://commons.wikimedia.org/wiki/File:Massey_Ferguson_135_with_W%C3%A4rtsil%C3%A4_200_seed_drill.jpg' },
    { title: 'Agricultural irrigation pump set with borewell, Vrindavan, Uttar Pradesh, India', author: 'Gannu03', license: 'CC BY-SA 4.0', url: 'https://commons.wikimedia.org/wiki/File:Agricultural_irrigation_pump_set_with_borewell,_Vrindavan,_Uttar_Pradesh,_India.jpg' },
    { title: 'Green Paddy Field in Andhra Pradesh', author: 'Saishna96', license: 'CC BY-SA 4.0', url: 'https://commons.wikimedia.org/wiki/File:Green_Paddy_Field_in_Andhra_Pradesh.jpg' },
  ];
</script>

<footer class="footer">
  <div class="footer-inner">
    <div class="brand-col">
      <a class="brand" href="#top">
        <svg class="logo" viewBox="0 0 48 48" aria-hidden="true"><path d="M24 42 C24 30 24 22 24 14" stroke="#75A982" stroke-width="4" fill="none" stroke-linecap="round"/><path d="M24 24 C14 24 8 18 7 8 C17 9 23 15 24 24Z" fill="#75A982"/><path d="M24 20 C34 20 40 14 41 4 C31 5 25 11 24 20Z" fill="#328451"/><path d="M10 42 H38" stroke="#FAFBF9" stroke-width="4" stroke-linecap="round"/></svg>
        <span>Dharti Agri Rentals</span>
      </a>
      <p class="tagline">{t.tagline}</p>
      {#if onLogin}
        <button class="btn login-btn" onclick={onLogin}>{t.login}</button>
      {/if}
    </div>

    {#if variant === 'landing'}
      <nav class="col" aria-label={t.explore}>
        <h3>{t.explore}</h3>
        {#each t.links as link}<a href={link.href}>{link.label}</a>{/each}
      </nav>

      <div class="col">
        <h3>{t.rates}</h3>
        {#each t.rateLines as line}<span>{line}</span>{/each}
      </div>

      <div class="col">
        <h3>{t.reach}</h3>
        {#each t.reachLines as line}<span>{line}</span>{/each}
      </div>
    {/if}
  </div>

  <div class="footer-bottom">
    <span>© {year} {t.rights}</span>
    <span>{t.legal}</span>
  </div>
  {#if variant === 'app'}
    <p class="assumptions">{t.assumptions}</p>
  {/if}
  {#if variant === 'landing'}
    <details class="credits">
      <summary>Photo credits</summary>
      <p>Photography from Wikimedia Commons, used under their respective Creative Commons licences:</p>
      <ul>
        {#each CREDITS as c}
          <li><a href={c.url} target="_blank" rel="noopener noreferrer">{c.title}</a> — {c.author} ({c.license})</li>
        {/each}
      </ul>
    </details>
  {/if}
</footer>

<style>
  .footer { background: var(--forest, #173D2B); color: #fff; margin-top: 2.5rem; }
  .footer-inner { max-width: 1080px; margin: 0 auto; padding: 2.5rem 1.25rem 1.5rem; display: grid; grid-template-columns: 1.6fr 1fr 1fr 1fr; gap: 2rem; }
  .brand { display: inline-flex; align-items: center; gap: .55rem; color: #fff; text-decoration: none; font-weight: 700; font-size: 1.1rem; min-height: 44px; }
  .logo { width: 34px; height: 34px; flex: none; }
  .tagline { color: rgba(255, 255, 255, .75); margin: .6rem 0 1rem; max-width: 340px; }
  .login-btn { margin-top: .2rem; }
  .col { display: flex; flex-direction: column; gap: .5rem; }
  .col h3 { color: #fff; margin: 0 0 .4rem; font-size: .95rem; }
  .col a, .col span { color: rgba(255, 255, 255, .8); text-decoration: none; font-size: .92rem; padding: .2rem 0; }
  .col a { min-height: 44px; display: inline-flex; align-items: center; transition: color .2s ease; }
  .col a:hover { color: var(--leaf-green, #75A982); text-decoration: underline; }
  .footer-bottom { border-top: 1px solid rgba(255, 255, 255, .15); max-width: 1080px; margin: 0 auto; padding: 1rem 1.25rem; display: flex; justify-content: space-between; gap: .75rem; flex-wrap: wrap; color: rgba(255, 255, 255, .7); font-size: .85rem; }
  .assumptions { max-width: 1080px; margin: 0 auto; padding: 0 1.25rem 1.25rem; color: rgba(255, 255, 255, .6); font-size: .82rem; }
  .credits { max-width: 1080px; margin: 0 auto; padding: 0 1.25rem 1.25rem; color: rgba(255, 255, 255, .62); font-size: .8rem; }
  .credits summary { cursor: pointer; min-height: 44px; display: inline-flex; align-items: center; }
  .credits p { margin: .2rem 0 .4rem; }
  .credits ul { margin: 0; padding-left: 1.1rem; display: grid; gap: .25rem; }
  .credits a { color: rgba(255, 255, 255, .82); }
  @media (max-width: 860px) {
    .footer-inner { grid-template-columns: 1fr 1fr; }
  }
  @media (max-width: 480px) {
    .footer-inner { grid-template-columns: 1fr; gap: 1.25rem; }
    .footer-bottom { justify-content: center; text-align: center; }
  }
</style>
