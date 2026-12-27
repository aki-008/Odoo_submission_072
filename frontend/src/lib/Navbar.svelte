<script lang="ts">
  import Icon from './Icon.svelte';
  interface NavLink { href: string; label: string; icon?: string }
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
    variant = 'top',
    collapsed = $bindable(false),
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
    /** `top` = horizontal header (landing). `sidebar` = collapsible app sidebar. */
    variant?: 'top' | 'sidebar';
    /** Sidebar only: icon-rail mode. Bindable so the app layout can shift with it. */
    collapsed?: boolean;
  } = $props();

  const copy = {
    en: { links: [{ href: '#intro', label: 'About us' }, { href: '#rates', label: 'Our services' }, { href: '#journey', label: 'How we work' }, { href: '#contact', label: 'Contact' }], demo: 'Try demo', cta: 'Login / Sign up' },
    hi: { links: [{ href: '#intro', label: 'हमारे बारे में' }, { href: '#rates', label: 'हमारी सेवाएँ' }, { href: '#journey', label: 'हम कैसे काम करते हैं' }, { href: '#contact', label: 'संपर्क' }], demo: 'डेमो आज़माएँ', cta: 'लॉग इन / साइन अप' },
  };
  let t = $derived(copy[lang]);
  let navLinks: NavLink[] = $derived(links ?? t.links);
  let open = $state(false); // topbar mobile menu
  let mobileOpen = $state(false); // sidebar off-canvas drawer (small screens)
  let active = $state('');

  $effect(() => {
    if (variant === 'sidebar') localStorage.setItem('dharti-sidebar-collapsed', collapsed ? '1' : '0');
  });

  function setLang(l: Lang) { onLangChange?.(l); }
  function go(link: NavLink) { open = false; mobileOpen = false; active = link.href; onNavigate?.(link); }
  function onKey(e: KeyboardEvent) { if (e.key === 'Escape') mobileOpen = false; }

  /** Icon for a link: explicit `icon`, else a leading emoji token, else its first letter. */
  function linkIcon(link: NavLink) {
    if (link.icon) return link.icon;
    const first = link.label.trim().split(/\s+/)[0] ?? '';
    return /^[A-Za-z\u0900-\u097F]/.test(first) ? (first[0] ?? '•') : first;
  }
  /** Link text with any leading emoji token stripped (the icon is shown separately). */
  function linkText(link: NavLink) {
    if (link.icon) return link.label;
    const parts = link.label.trim().split(/\s+/);
    return parts.length > 1 && !/^[A-Za-z\u0900-\u097F]/.test(parts[0]) ? parts.slice(1).join(' ') : link.label;
  }
  let initials = $derived(userLabel ? userLabel.split('·')[0].trim().split(/\s+/).map((w) => w[0]).slice(0, 2).join('').toUpperCase() : '');
  const logoSvg = '<svg class="logo" viewBox="0 0 48 48" aria-hidden="true"><path d="M24 42 C24 30 24 22 24 14" stroke="#328451" stroke-width="4" fill="none" stroke-linecap="round"/><path d="M24 24 C14 24 8 18 7 8 C17 9 23 15 24 24Z" fill="#75A982"/><path d="M24 20 C34 20 40 14 41 4 C31 5 25 11 24 20Z" fill="#328451"/><path d="M10 42 H38" stroke="#173D2B" stroke-width="4" stroke-linecap="round"/></svg>';
</script>

<svelte:window onkeydown={onKey} />

{#if variant === 'sidebar'}
  <!-- Slim top bar: only shown on small screens, where the sidebar is a drawer. -->
  <div class="side-topbar">
    <button class="toggle" aria-label="Toggle sidebar" aria-expanded={mobileOpen} aria-controls="app-sidebar" onclick={() => (mobileOpen = !mobileOpen)}>{#if mobileOpen}<Icon symbol="✕" size={20} />{:else}<Icon symbol="☰" size={20} />{/if}</button>
    <a class="brand" href="#top" onclick={() => (active = '#top')}><span class="logo-wrap">{@html logoSvg}</span><span>{brand}</span></a>
  </div>

  {#if mobileOpen}<button class="scrim" aria-label="Close sidebar" onclick={() => (mobileOpen = false)}></button>{/if}

  <aside id="app-sidebar" class="sidebar" class:collapsed class:mobile-open={mobileOpen}>
    <div class="side-head">
      <a class="brand" href="#top" onclick={() => (active = '#top')}><span class="logo-wrap">{@html logoSvg}</span><span class="side-label">{brand}</span></a>
      <button class="collapse-btn" aria-expanded={!collapsed} aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} onclick={() => (collapsed = !collapsed)}>{collapsed ? '»' : '«'}</button>
    </div>

    <nav class="side-nav" aria-label="App">
      {#each navLinks as link}
        <a
          class:active={(activeHref ?? active) === link.href}
          href={link.href}
          aria-current={(activeHref ?? active) === link.href ? 'page' : undefined}
          title={collapsed ? linkText(link) : undefined}
          onclick={(e) => { if (onNavigate) e.preventDefault(); go(link); }}
        >
          <span class="side-icon" aria-hidden="true"><Icon symbol={linkIcon(link)} size={18} /></span>
          <span class="side-label">{linkText(link)}</span>
        </a>
      {/each}
    </nav>

    <div class="side-foot">
      <div class="lang-switch" role="group" aria-label="Language">
        <button class:active={lang === 'en'} onclick={() => setLang('en')} aria-pressed={lang === 'en'}>EN</button>
        <button class:active={lang === 'hi'} onclick={() => setLang('hi')} aria-pressed={lang === 'hi'}>हिंदी</button>
      </div>

      {#if onDemo}
        <button class="btn ghost side-demo" title={collapsed ? t.demo : undefined} onclick={() => { mobileOpen = false; onDemo(); }}><span aria-hidden="true"><Icon symbol="▶" /></span><span class="side-label">{t.demo}</span></button>
      {/if}
      {#if userLabel}
        <div class="side-user" title={userLabel}>
          <span class="avatar" aria-hidden="true">{initials}</span>
          <span class="side-label user-label">{userLabel}</span>
        </div>
      {/if}
      <a class="btn cta side-logout" href={ctaHref} title={collapsed ? (ctaLabel ?? t.cta) : undefined} onclick={(e) => { mobileOpen = false; if (onCta) { e.preventDefault(); onCta(); } else active = ctaHref; }}><span aria-hidden="true"><Icon symbol="🚪" /></span><span class="side-label">{ctaLabel ?? t.cta}</span></a>
    </div>
  </aside>
{:else}
<header class="navbar">
  <a class="brand" href="#top" onclick={() => (active = '#top')}>
    <span class="logo-wrap">{@html logoSvg}</span>
    <span>{brand}</span>
  </a>

  <button class="toggle" aria-label="Toggle navigation" aria-expanded={open} onclick={() => (open = !open)}>{#if open}<Icon symbol="✕" size={20} />{:else}<Icon symbol="☰" size={20} />{/if}</button>

  <nav class="links {open ? 'open' : ''}" aria-label="Landing page">
    {#each navLinks as link}
      <a class:active={(activeHref ?? active) === link.href} href={link.href} onclick={(e) => { if (onNavigate) e.preventDefault(); go(link); }}>{#if link.icon}<span aria-hidden="true"><Icon symbol={link.icon} size={16} /> </span>{/if}{link.label}</a>
    {/each}

    <div class="lang-switch" role="group" aria-label="Language">
      <button class:active={lang === 'en'} onclick={() => setLang('en')} aria-pressed={lang === 'en'}>EN</button>
      <button class:active={lang === 'hi'} onclick={() => setLang('hi')} aria-pressed={lang === 'hi'}>हिंदी</button>
    </div>

    {#if onDemo}
      <button class="btn ghost" onclick={() => { open = false; onDemo(); }}><Icon symbol="▶" /> {t.demo}</button>
    {/if}
    {#if userLabel}<span class="user-label">{userLabel}</span>{/if}
    <a class="btn cta" href={ctaHref} onclick={(e) => { open = false; if (onCta) { e.preventDefault(); onCta(); } else active = ctaHref; }}>{ctaLabel ?? t.cta}</a>
  </nav>
</header>
{/if}

<style>
  .navbar {
    position: sticky; top: 0; z-index: 10;
    background: rgba(255, 255, 255, .96);
    border-bottom: 1px solid var(--border, #E5EAE4);
    padding: .65rem 1.25rem;
    display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: .6rem;
  }
  .brand { display: inline-flex; align-items: center; gap: .55rem; color: var(--forest, #173D2B); text-decoration: none; font-weight: 700; font-size: 1.08rem; letter-spacing: -.01em; min-height: 44px; }
  .logo-wrap { display: inline-flex; flex: none; }
  .logo-wrap :global(svg) { width: 34px; height: 34px; flex: none; }
  .links { display: flex; align-items: center; gap: 1.1rem; flex-wrap: wrap; }
  .links a:not(.btn) { color: var(--ink, #202820); text-decoration: none; font-weight: 550; padding: .65rem .2rem; border-radius: 0; transition: color .2s ease; }
  .links a:not(.btn):hover, .links a:not(.btn).active { color: var(--agri, #328451); }
  .links a.active { box-shadow: inset 0 -2px 0 var(--agri, #328451); }
  .cta { text-decoration: none; }
  .user-label { color: var(--muted, #858E87); font-size: .88rem; font-weight: 600; white-space: nowrap; }
  .lang-switch { display: inline-flex; border: 1px solid var(--border, #E5EAE4); border-radius: 0; overflow: hidden; background: var(--soft, #F2F4F1); }
  .lang-switch button { min-height: 44px; padding: .45rem .8rem; border: 0; background: transparent; font-weight: 600; color: var(--muted, #858E87); transition: background .2s ease, color .2s ease; }
  .lang-switch button.active { background: var(--agri, #328451); color: #fff; }
  .toggle { display: none; min-width: 44px; min-height: 44px; background: var(--white, #fff); border: 1px solid var(--border, #E5EAE4); color: var(--forest, #173D2B); border-radius: 0; font-size: 1.05rem; }
  @media (max-width: 640px) {
    .toggle { display: block; }
    .links { display: none; width: 100%; }
    .links.open { display: flex; flex-direction: column; align-items: stretch; padding-top: .4rem; }
    .links.open a:not(.btn), .links.open .btn, .lang-switch { text-align: center; justify-content: center; }
    .lang-switch button { flex: 1; }
  }

  /* ---- collapsible sidebar (keep widths in sync with .app-shell in App.svelte) ---- */
  .side-topbar { display: none; }
  .side-topbar .toggle { display: block; }
  .scrim { position: fixed; inset: 0; z-index: 35; border: 0; padding: 0; background: rgba(23, 61, 43, .45); }
  .sidebar {
    position: fixed; top: 0; left: 0; bottom: 0; z-index: 40;
    width: 264px; display: flex; flex-direction: column;
    background: var(--white, #fff); border-right: 1px solid var(--border, #E5EAE4);
    padding: .9rem .8rem; transition: width .25s ease;
  }
  .sidebar.collapsed { width: 76px; }
  .side-head { display: flex; align-items: center; justify-content: space-between; gap: .5rem; }
  .collapse-btn { flex: none; margin-left: auto; width: 36px; height: 36px; border: 1px solid var(--border, #E5EAE4); border-radius: 0; background: var(--soft, #F2F4F1); color: var(--forest, #173D2B); font-size: 1.05rem; line-height: 1; }
  .collapse-btn:hover { background: var(--mint, #EAF3EB); }
  .side-nav { display: flex; flex-direction: column; gap: .25rem; margin-top: 1.1rem; flex: 1; overflow-y: auto; }
  .side-nav a { display: flex; align-items: center; gap: .7rem; min-height: 44px; padding: .6rem .7rem; border-radius: 0; color: var(--ink, #202820); text-decoration: none; font-weight: 550; transition: background .2s ease, color .2s ease; }
  .side-nav a:hover { background: var(--mint, #EAF3EB); }
  .side-nav a.active { background: var(--mint, #EAF3EB); color: var(--agri, #328451); box-shadow: inset 3px 0 0 var(--agri, #328451); }
  .side-icon { flex: none; width: 24px; text-align: center; font-size: 1.05rem; }
  .side-foot { display: flex; flex-direction: column; gap: .8rem; padding-top: 1rem; border-top: 1px solid var(--border, #E5EAE4); }
  .side-foot .lang-switch { align-self: flex-start; }
  .side-user { display: flex; align-items: center; gap: .55rem; min-width: 0; }
  .side-user .user-label { white-space: normal; line-height: 1.3; overflow-wrap: anywhere; }
  .avatar { flex: none; width: 36px; height: 36px; display: grid; place-items: center; border-radius: 0; background: var(--mint, #EAF3EB); color: var(--forest, #173D2B); font-weight: 700; font-size: .85rem; }
  .side-logout, .side-demo { gap: .55rem; }
  /* collapsed rail: icons only */
  .sidebar.collapsed .side-label { display: none; }
  .sidebar.collapsed .side-head { flex-direction: column; }
  .sidebar.collapsed .collapse-btn { margin-left: 0; }
  .sidebar.collapsed .side-nav a { justify-content: center; padding-inline: .2rem; }
  .sidebar.collapsed .side-foot { align-items: center; }
  .sidebar.collapsed .side-foot .lang-switch { flex-direction: column; align-self: stretch; }
  .sidebar.collapsed .side-foot .lang-switch button { min-height: 38px; padding: .3rem .15rem; font-size: .78rem; }
  .sidebar.collapsed .side-logout, .sidebar.collapsed .side-demo { padding-inline: .5rem; }
  @media (max-width: 860px) {
    .side-topbar {
      display: flex; align-items: center; gap: .5rem; position: sticky; top: 0; z-index: 30;
      background: rgba(255, 255, 255, .96); border-bottom: 1px solid var(--border, #E5EAE4);
      padding: .5rem 1rem;
    }
    .sidebar { transform: translateX(-105%); width: 264px; box-shadow: 12px 0 32px rgba(23, 61, 43, .18); transition: transform .25s ease, width .25s ease; }
    .sidebar.mobile-open { transform: none; }
    .collapse-btn { display: none; }
    /* a drawer always shows labels, even if the desktop rail is collapsed */
    .sidebar.collapsed { width: 264px; }
    .sidebar.collapsed .side-label { display: inline; }
    .sidebar.collapsed .side-head { flex-direction: row; }
    .sidebar.collapsed .side-nav a { justify-content: flex-start; padding-inline: .7rem; }
    .sidebar.collapsed .side-foot { align-items: stretch; }
    .sidebar.collapsed .side-foot .lang-switch { flex-direction: row; }
    .sidebar.collapsed .side-foot .lang-switch button { min-height: 44px; padding: .45rem .8rem; font-size: inherit; }
  }
</style>
