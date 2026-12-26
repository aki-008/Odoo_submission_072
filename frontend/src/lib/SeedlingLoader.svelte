<script lang="ts">
  let { text = 'Growing smarter farming operations…' }: { text?: string } = $props();
</script>

<div class="loader" role="status" aria-live="polite">
  <svg class="seedling" viewBox="0 0 120 120" aria-hidden="true">
    <ellipse class="seed" cx="60" cy="102" rx="10" ry="6" />
    <path class="stem" d="M60 100 C60 78 60 62 60 44" fill="none" stroke-width="4" stroke-linecap="round" />
    <path class="leaf left" d="M60 56 C44 56 34 46 32 32 C48 34 58 44 60 56 Z" />
    <path class="leaf right" d="M60 50 C76 50 86 40 88 26 C72 28 62 38 60 50 Z" />
  </svg>
  <div class="track" aria-hidden="true"><div class="bar"></div></div>
  <p>{text}</p>
</div>

<style>
  .loader { min-height: 60vh; display: grid; place-content: center; justify-items: center; gap: .9rem; padding: 2rem; text-align: center; }
  .seedling { width: 96px; height: 96px; }
  .seed { fill: var(--forest, #173D2B); transform-origin: 60px 102px; animation: seed 1.6s ease-in-out infinite; }
  .stem { stroke: var(--agri, #328451); stroke-dasharray: 60; stroke-dashoffset: 60; animation: grow 1.6s ease-in-out infinite; }
  .leaf { fill: var(--leaf-green, #75A982); }
  .leaf.left { transform-origin: 60px 56px; animation: unfold-l 1.6s ease-in-out infinite; }
  .leaf.right { transform-origin: 60px 50px; animation: unfold-r 1.6s ease-in-out infinite; }
  .track { width: 180px; height: 6px; border-radius: 999px; background: var(--mint, #EAF3EB); overflow: hidden; }
  .bar { height: 100%; width: 40%; border-radius: 999px; background: var(--agri, #328451); animation: fill 1.6s ease-in-out infinite; }
  p { margin: 0; color: var(--muted, #858E87); font-weight: 500; }
  @keyframes seed { 0%,100% { transform: scale(1); } 50% { transform: scale(1.15); } }
  @keyframes grow { 0% { stroke-dashoffset: 60; } 55%,100% { stroke-dashoffset: 0; } }
  @keyframes unfold-l { 0%,45% { transform: scale(0) rotate(-14deg); opacity: 0; } 75%,100% { transform: scale(1) rotate(0); opacity: 1; } }
  @keyframes unfold-r { 0%,55% { transform: scale(0) rotate(14deg); opacity: 0; } 85%,100% { transform: scale(1) rotate(0); opacity: 1; } }
  @keyframes fill { 0% { transform: translateX(-110%); } 100% { transform: translateX(280%); } }
  @media (prefers-reduced-motion: reduce) {
    .seed, .stem, .leaf, .bar { animation: none; }
    .stem { stroke-dashoffset: 0; }
    .bar { width: 100%; }
  }
</style>
