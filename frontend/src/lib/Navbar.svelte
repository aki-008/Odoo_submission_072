<script lang="ts">
  interface NavLink { href: string; label: string }
  export type Lang = 'en' | 'hi';

  let {
    brand = 'Dharti Agri Rentals',
    links,
    ctaHref = '#auth',
    ctaLabel,
    onCta,
    onDemo,
    onNavigate,
    activeHref,
    userLabel,
    lang = 'en',
    onLangChange,
  }: {
    brand?: string;
    links?: NavLink[];
    ctaHref?: string;
    ctaLabel?: string;
    /** When set, the CTA runs this instead of navigating (e.g. Logout on the main page). */
    onCta?: () => void;
    onDemo?: () => void;
    /** Called with the clicked link (e.g. to switch tabs on the main page). */
    onNavigate?: (link: NavLink) => void;
    activeHref?: string;
    userLabel?: string;
    lang?: Lang;
    onLangChange?: (lang: Lang) => void;
  } = $props();

  const copy = {
    en: { links: [{ href: '#intro', label: 'About us' }, { href: '#rates', label: 'Our services' }, { href: '#journey', label: 'How we work' }, { href: '#contact', label: 'Contact' }], demo: 'Try demo', cta: 'Login / Sign up' },
    hi: { links: [{ href: '#intro', label: 'हमारे बारे में' }, { href: '#rates', label: 'हमारी सेवाएँ' }, { href: '#journey', label: 'हम कैसे काम करते हैं' }, { href: '#contact', label: 'संपर्क' }], demo: 'डेमो आज़माएँ', cta: 'लॉग इन / साइन अप' },
  };
  let t = $derived(copy[lang]);
  let navLinks = $derived(links ?? t.links);
  let open = $state(false);
  let active = $state('');

  function setLang(l: Lang) { onLangChange?.(l); }
  function go(link: NavLink) { open = false; active = link.href; onNavigate?.(link); }
</script>

<header class="navbar">
  <a class="brand" href="#top" onclick={() => (active = '#top')}>
    <svg class="logo" viewBox="0 0 48 48" aria-hidden="true"><path d="M24 42 C24 30 24 22 24 14" stroke="#328451" stroke-width="4" fill="none" stroke-linecap="round"/><path d="M24 24 C14 24 8 18 7 8 C17 9 23 15 24 24Z" fill="#75A982"/><path d="M24 20 C34 20 40 14 41 4 C31 5 25 11 24 20Z" fill="#328451"/><path d="M10 42 H38" stroke="#173D2B" stroke-width="4" stroke-linecap="round"/></svg>
    <span>{brand}</span>
  </a>

  <button class="toggle" aria-label="Toggle navigation" aria-expanded={open} onclick={() => (open = !open)}>{open ? '✕' : '☰'}</button>

  <nav class="links {open ? 'open' : ''}" aria-label="Landing page">
    {#each navLinks as link}
      <a class:active={(activeHref ?? active) === link.href} href={link.href} onclick={(e) => { if (onNavigate) e.preventDefault(); go(link); }}>{link.label}</a>
    {/each}

    <div class="lang-switch" role="group" aria-label="Language">
      <button class:active={lang === 'en'} onclick={() => setLang('en')} aria-pressed={lang === 'en'}>EN</button>
      <button class:active={lang === 'hi'} onclick={() => setLang('hi')} aria-pressed={lang === 'hi'}>हिंदी</button>
    </div>

    {#if onDemo}
      <button class="btn ghost" onclick={() => { open = false; onDemo(); }}>▶ {t.demo}</button>
    {/if}
    {#if userLabel}<span class="user-label">{userLabel}</span>{/if}
    <a class="btn cta" href={ctaHref} onclick={(e) => { open = false; if (onCta) { e.preventDefault(); onCta(); } else active = ctaHref; }}>{ctaLabel ?? t.cta}</a>
  </nav>
</header>

<style>
  .navbar {
    position: sticky; top: 0; z-index: 10;
    background: rgba(255, 255, 255, .96);
    border-bottom: 1px solid var(--border, #E5EAE4);
    padding: .65rem 1.25rem;
    display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: .6rem;
  }
  .brand { display: inline-flex; align-items: center; gap: .55rem; color: var(--forest, #173D2B); text-decoration: none; font-weight: 700; font-size: 1.08rem; letter-spacing: -.01em; min-height: 44px; }
  .logo { width: 34px; height: 34px; flex: none; }
  .links { display: flex; align-items: center; gap: 1.1rem; flex-wrap: wrap; }
  .links a:not(.btn) { color: var(--ink, #202820); text-decoration: none; font-weight: 550; padding: .65rem .2rem; border-radius: 8px; transition: color .2s ease; }
  .links a:not(.btn):hover, .links a:not(.btn).active { color: var(--agri, #328451); }
  .links a.active { box-shadow: inset 0 -2px 0 var(--agri, #328451); }
  .cta { text-decoration: none; }
  .user-label { color: var(--muted, #858E87); font-size: .88rem; font-weight: 600; white-space: nowrap; }
  .lang-switch { display: inline-flex; border: 1px solid var(--border, #E5EAE4); border-radius: 999px; overflow: hidden; background: var(--soft, #F2F4F1); }
  .lang-switch button { min-height: 44px; padding: .45rem .8rem; border: 0; background: transparent; font-weight: 600; color: var(--muted, #858E87); transition: background .2s ease, color .2s ease; }
  .lang-switch button.active { background: var(--agri, #328451); color: #fff; }
  .toggle { display: none; min-width: 44px; min-height: 44px; background: var(--white, #fff); border: 1px solid var(--border, #E5EAE4); color: var(--forest, #173D2B); border-radius: 10px; font-size: 1.05rem; }
  @media (max-width: 640px) {
    .toggle { display: block; }
    .links { display: none; width: 100%; }
    .links.open { display: flex; flex-direction: column; align-items: stretch; padding-top: .4rem; }
    .links.open a:not(.btn), .links.open .btn, .lang-switch { text-align: center; justify-content: center; }
    .lang-switch button { flex: 1; }
  }
</style>
