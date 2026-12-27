<script lang="ts">
  import { iconFor } from './icons';
  let { symbol = '', size = 16 }: any = $props();
  const Cmp = $derived(iconFor(symbol));
  const doubled = $derived(Math.max(1, Number(size) * 2)); // icons render at 2x (global scale)
</script>

{#if Cmp}
  <Cmp size={doubled} aria-hidden="true" style="flex:none;vertical-align:-3px" />
{:else if symbol}
  <span aria-hidden="true">{symbol}</span>
{/if}
