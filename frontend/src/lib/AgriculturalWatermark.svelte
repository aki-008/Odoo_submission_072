<script lang="ts">
  let {
    variant = 'wheat',
    opacity = 0.07,
  }: { variant?: 'wheat' | 'tractor' | 'leaves' | 'field'; opacity?: number } = $props();
</script>

<div class="watermark" style="opacity:{opacity}" aria-hidden="true">
  {#if variant === 'wheat'}
    <svg viewBox="0 0 400 300" preserveAspectRatio="xMidYMid slice">
      <g fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
        <path d="M80 290 C80 200 80 120 80 40" />
        <path d="M80 80 q-28-18-28-44 q28 6 34 30 q4 18-6 14" />
        <path d="M80 80 q28-18 28-44 q-28 6-34 30 q-4 18 6 14" />
        <path d="M80 130 q-30-16-30-44 q30 6 36 30 q4 18-6 14" />
        <path d="M80 130 q30-16 30-44 q-30 6-36 30 q-4 18 6 14" />
        <path d="M320 290 C320 210 320 140 320 70" />
        <path d="M320 110 q-26-16-26-40 q26 6 32 28 q4 16-6 12" />
        <path d="M320 110 q26-16 26-40 q-26 6-32 28 q-4 16 6 12" />
        <path d="M320 160 q-28-14-28-40 q28 6 34 28 q4 16-6 12" />
        <path d="M320 160 q28-14 28-40 q-28 6-34 28 q-4 16 6 12" />
      </g>
    </svg>
  {:else if variant === 'tractor'}
    <svg viewBox="0 0 400 300" preserveAspectRatio="xMidYMid slice">
      <g fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">
        <path d="M90 210 L150 210 L170 150 L240 150 L265 195 L310 195 L310 210" />
        <path d="M175 150 L185 105 L235 105 L240 150" />
        <circle cx="140" cy="215" r="34" /><circle cx="140" cy="215" r="12" />
        <circle cx="275" cy="222" r="22" /><circle cx="275" cy="222" r="8" />
        <path d="M40 250 H370" stroke-dasharray="10 8" />
      </g>
    </svg>
  {:else if variant === 'leaves'}
    <svg viewBox="0 0 400 300" preserveAspectRatio="xMidYMid slice">
      <g fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
        <path d="M200 290 C180 220 190 160 200 110 C210 160 220 220 200 290 Z" />
        <path d="M200 290 C140 240 90 230 40 250 C90 190 160 210 200 290 Z" />
        <path d="M200 290 C260 240 310 230 360 250 C310 190 240 210 200 290 Z" />
        <path d="M200 110 q-8-40 10-62" />
        <path d="M200 260 C170 250 150 240 120 220" />
        <path d="M200 260 C230 250 250 240 280 220" />
      </g>
    </svg>
  {:else}
    <svg viewBox="0 0 400 300" preserveAspectRatio="xMidYMid slice">
      <g fill="none" stroke="currentColor" stroke-width="2">
        <path d="M-20 80 C100 40 260 120 420 60" />
        <path d="M-20 130 C100 90 260 170 420 110" />
        <path d="M-20 180 C100 140 260 220 420 160" />
        <path d="M-20 230 C100 190 260 270 420 210" />
        <path d="M-20 280 C100 240 260 320 420 260" />
        <path d="M80 -20 C60 100 120 220 90 320" stroke-dasharray="4 8" />
        <path d="M200 -20 C180 100 240 220 210 320" stroke-dasharray="4 8" />
        <path d="M320 -20 C300 100 360 220 330 320" stroke-dasharray="4 8" />
      </g>
    </svg>
  {/if}
</div>

<style>
  .watermark {
    position: absolute;
    inset: 0;
    overflow: hidden;
    pointer-events: none;
    color: var(--agri, #328451);
    z-index: 0;
  }
  .watermark svg { width: 100%; height: 100%; display: block; }
</style>
