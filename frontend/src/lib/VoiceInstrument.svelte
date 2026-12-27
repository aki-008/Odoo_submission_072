<script lang="ts">
  // Voice particle instrument (Svelte port of the 21st "lp-ex-voice-instrument" concept):
  // a particle orb that breathes with the live mic/agent level, in the Dharti theme
  // (forest/agri/leaf greens from app.css). Reacts to `level` (0..1) and `state`.
  import { onDestroy, onMount } from 'svelte';

  let { level = 0, state = 'idle', onTap }: any = $props();
  let canvas: HTMLCanvasElement;
  let raf = 0;
  const COLORS = ['#173D2B', '#328451', '#75A982', '#E8A23A'];
  const reduced = typeof matchMedia !== 'undefined' && matchMedia('(prefers-reduced-motion: reduce)').matches;
  const N = reduced ? 36 : 110;

  onMount(() => {
    const ctx = canvas.getContext('2d')!;
    let w = 0, h = 0, t = 0, smooth = 0;
    const resize = () => {
      const r = canvas.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      w = r.width; h = r.height;
      canvas.width = Math.max(1, w * dpr); canvas.height = Math.max(1, h * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    resize();
    const ro = new ResizeObserver(resize); ro.observe(canvas);
    const seeds = Array.from({ length: N }, (_, i) => ({
      a: (i / N) * Math.PI * 2, sp: 0.4 + Math.random() * 1.4,
      off: Math.random() * Math.PI * 2, sz: 1.2 + Math.random() * 2.6,
      c: COLORS[i % COLORS.length],
    }));
    const target = () => state === 'speaking' ? 0.55 + level * 0.5
      : state === 'listening' ? 0.25 + level * 0.9
      : state === 'thinking' ? 0.35 : 0.12;
    const frame = () => {
      raf = requestAnimationFrame(frame);
      t += 0.016;
      smooth += (target() - smooth) * 0.12;
      ctx.clearRect(0, 0, w, h);
      const cx = w / 2, cy = h / 2, R = Math.min(w, h) * 0.30 * (1 + smooth * 0.35);
      // soft halo
      const g = ctx.createRadialGradient(cx, cy, R * 0.2, cx, cy, R * 1.7);
      g.addColorStop(0, state === 'idle' ? 'rgba(117,169,130,.16)' : 'rgba(50,132,81,.22)');
      g.addColorStop(1, 'rgba(50,132,81,0)');
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(cx, cy, R * 1.7, 0, 7); ctx.fill();
      // core ring
      ctx.strokeStyle = 'rgba(23,61,43,.35)'; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.arc(cx, cy, R, 0, 7); ctx.stroke();
      for (const p of seeds) {
        const wob = Math.sin(t * p.sp * 2 + p.off) * (3 + smooth * 14);
        const rr = R + wob + Math.sin(t * 0.9 + p.a * 3) * smooth * 8;
        const x = cx + Math.cos(p.a + t * 0.12 * p.sp) * rr;
        const y = cy + Math.sin(p.a + t * 0.12 * p.sp) * rr;
        ctx.globalAlpha = 0.35 + smooth * 0.6;
        ctx.fillStyle = p.c;
        ctx.beginPath(); ctx.arc(x, y, p.sz * (0.8 + smooth * 0.7), 0, 7); ctx.fill();
      }
      ctx.globalAlpha = 1;
    };
    frame();
    onDestroy(() => { cancelAnimationFrame(raf); ro.disconnect(); });
  });
</script>

<canvas bind:this={canvas} class="voice-orb" class:live={state !== 'idle'}
  onclick={() => onTap?.()} title={state === 'speaking' ? 'Tap karke roko (barge-in)' : ''}
  aria-label="Voice instrument — bot ki awaaz ka level"></canvas>

<style>
  .voice-orb { width: 100%; height: 172px; display: block; border-radius: 16px; cursor: pointer; }
  .voice-orb:focus-visible { outline: 2px solid var(--agri); outline-offset: 2px; }
</style>
