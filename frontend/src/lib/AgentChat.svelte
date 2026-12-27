<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import { api, inr } from './api';
  import VoiceInstrument from './VoiceInstrument.svelte';

  // Booking agent chat: talks to POST /api/agent/chat, renders tool calls,
  // and only books after the farmer taps the final "Confirm booking" button
  // (POST /api/agent/confirm with the server-issued confirmation token).
  let { farmer = null, services = {}, refresh, hideHeading = false }: any = $props();

  type Msg = { role: 'user' | 'agent'; text: string; tools?: any[] };
  let messages = $state<Msg[]>([]);
  let draft = $state<any>(null);
  let token = $state('');
  let sessionId = $state('');
  onMount(() => { if (farmer?.id) sessionId = localStorage.getItem(`dharti_agent_session_${farmer.id}`) ?? ''; });
  let input = $state('');
  let busy = $state(false);
  let chatErr = $state('');

  // ---- voice (Sarvam): mic push-to-talk -> STT -> same chat; replies spoken back ----
  const BASE = (import.meta as any).env?.VITE_API_URL ?? '';
  let voiceLang = $state('auto');       // auto-detect, or a fixed language
  let speakOn = $state(true);           // play agent replies aloud
  let heardLang = $state('');           // language Sarvam detected in the last clip
  const authHeaders = (): Record<string, string> => {
    const t = localStorage.getItem('dharti_token') ?? sessionStorage.getItem('dharti_token');
    return t ? { Authorization: `Bearer ${t}` } : {};
  };
  const quick = [
    'Mujhe kal tractor chahiye',
    'Seed drill kal, 4 acre',
    'Rate kya hai?',
    'Meri booking kahan hai?',
    'Mera bill kitna baki hai?',
  ];

  // ---- realtime hands-free mode: streaming mic -> Sarvam Saaras -> agent -> auto-spoken reply ----
  let liveOn = $state(false);
  let liveState = $state<'idle' | 'listening' | 'thinking' | 'speaking'>('idle');
  let liveLevel = $state(0);
  let partialText = $state('');
  let liveWs: any = null, actx: any = null, micStream: any = null, procNode: any = null, analyser: any = null;
  let levelRaf = 0, currentAudio: any = null, loudSince = 0;
  let hostedOn = $state(false); let hostedAgent: any = null;
  const voiceActive = $derived(hostedOn || liveOn); // chat locks while any voice mode is live
  const liveStatus = $derived(hostedOn ? (liveState === 'speaking' ? '🔊 Hosted agent bol raha hai… beech me bol sakte ho'
      : liveState === 'thinking' ? '🤔 Hosted agent jud raha hai…' : '👂 Hosted agent sun raha hai… boliye')
    : !liveOn ? '🎙️ Baat karo dabao — phir bina dabaye baat karo, jawab apne aap sunega'
    : liveState === 'speaking' ? '🔊 Bol raha hoon… orb dabao ya zor se bolo to rokein (barge-in)'
    : liveState === 'thinking' ? '🤔 Soch raha hoon…'
    : partialText ? `👂 Sun raha hoon: “${partialText}”` : '👂 Sun raha hoon… boliye');

  function stopSpeech() {
    if (currentAudio) { try { currentAudio.pause(); } catch { /* noop */ } currentAudio = null; }
    if (liveOn && liveState === 'speaking') liveState = 'listening';
  }
  async function speakLive(text: string, lang?: string) {
    liveState = 'speaking';
    try {
      const r = await fetch(`${BASE}/api/agent/voice/speak`, {
        method: 'POST', headers: { 'Content-Type': 'application/json', ...authHeaders() },
        body: JSON.stringify({ text, language_code: lang || heardLang || 'hi-IN' }),
      });
      if (!r.ok) throw new Error('tts');
      const a = new Audio(URL.createObjectURL(await r.blob()));
      currentAudio = a;
      a.onended = () => { if (currentAudio === a) currentAudio = null; if (liveOn) liveState = 'listening'; };
      await a.play();
    } catch { if (liveOn) liveState = 'listening'; }
  }
  function levelLoop() {
    if (!liveOn) return;
    levelRaf = requestAnimationFrame(levelLoop);
    if (!analyser) return;
    const arr = new Uint8Array(analyser.fftSize);
    analyser.getByteTimeDomainData(arr);
    let sum = 0; for (const v of arr) { const d = (v - 128) / 128; sum += d * d; }
    liveLevel = Math.min(1, Math.sqrt(sum / arr.length) * 3.2);
    if (liveState === 'speaking') {  // barge-in: farmer speaks over the agent (loud + sustained only, noise-safe)
      if (liveLevel > 0.55) { if (!loudSince) loudSince = performance.now(); else if (performance.now() - loudSince > 700) stopSpeech(); }
      else loudSince = 0;
    }
  }
  function stopLive() {
    liveOn = false; liveState = 'idle'; liveLevel = 0; partialText = '';
    cancelAnimationFrame(levelRaf);
    if (currentAudio) { try { currentAudio.pause(); } catch { /* noop */ } currentAudio = null; }
    try { liveWs?.close(); } catch { /* noop */ } liveWs = null;
    try { procNode?.disconnect(); } catch { /* noop */ }
    micStream?.getTracks().forEach((t: any) => t.stop()); micStream = null;
    actx?.close().catch(() => {}); actx = null;
  }
  onDestroy(() => { stopLive(); hostedAgent?.stop().catch(() => {}); });

  // ---- hosted Sarvam voice agent (MCP-configured agent, via our signed-URL proxy) ----
  async function startHosted() {
      const cfg = await api.get('/api/agent/voice/agent-config');
      if (!cfg.enabled) throw new Error('hosted disabled');
      const sdk: any = await import('@sarvam/voice-agents-sdk/browser');
      const authTok = localStorage.getItem('dharti_token') ?? sessionStorage.getItem('dharti_token') ?? '';
      hostedAgent = new sdk.ConversationAgent({
        apiKey: '', baseUrl: `${BASE}/api/sarvam-proxy/`,
        customHeaders: { Authorization: `Bearer ${authTok}` },
        config: {
          org_id: cfg.org_id, workspace_id: cfg.workspace_id, app_id: cfg.app_id, version: cfg.version,
          user_identifier: String(farmer?.id ?? ''), user_identifier_type: 'custom',
          interaction_type: sdk.InteractionType.CALL, input_sample_rate: 16000, output_sample_rate: 16000,
          agent_variables: { farmer_id: String(farmer?.id ?? '') },
        },
        audioInterface: new sdk.BrowserAudioInterface(16000, {
          outputLevelCallback: (l: any) => { liveLevel = Math.min(1, (l?.rms ?? 0) * 4); },
        }),
        transcriptCallback: async (msg: any) => {
          const role = msg.role === sdk.Role.USER || msg.role === 'user' ? 'user' : 'agent';
          if (msg.content) messages = [...messages, { role, text: msg.content }];
        },
        stateCallback: (s: any) => {
          liveState = s === 'speaking' ? 'speaking' : s === 'listening' ? 'listening'
            : s === 'connecting' || s === 'connected' ? 'thinking' : 'idle';
          if (s === 'error' && hostedOn) {  // hosted died after start(): fall back to Live instead of silence
            queueMicrotask(async () => {
              try { await hostedAgent?.stop(); } catch { /* noop */ }
              hostedAgent = null; hostedOn = false; liveState = 'idle';
              await startLive();
            });
          }
        },
        endCallback: async () => { hostedOn = false; hostedAgent = null; liveState = 'idle'; liveLevel = 0; await refresh?.(); },
      });
      hostedOn = true; liveState = 'thinking';
      await hostedAgent.start();
  }
  // Single voice button: hosted agent first, automatic fallback to Live mode.
  async function toggleVoice() {
    if (hostedOn) { try { await hostedAgent?.stop(); } catch { /* noop */ } hostedAgent = null; hostedOn = false; liveState = 'idle'; liveLevel = 0; return; }
    if (liveOn) { stopLive(); return; }
    if (busy) return;
    chatErr = '';
    try { await startHosted(); }
    catch (e) {
      console.warn('[Dharti] hosted agent unavailable, falling back to Live mode:', e);
      hostedOn = false; hostedAgent = null; liveState = 'idle'; await startLive();
    }
  }
  async function startLive() {
    if (liveOn || busy) return;
    chatErr = '';
    try {
      micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
      actx = new (window.AudioContext || (window as any).webkitAudioContext)({ sampleRate: 16000 });
      await actx.resume();
      const authTok = localStorage.getItem('dharti_token') ?? sessionStorage.getItem('dharti_token') ?? '';
      const base = BASE.startsWith('http') ? BASE.replace(/^http/, 'ws') : `${location.protocol === 'https:' ? 'wss:' : 'ws:'}//${location.host}${BASE}`;
      liveWs = new WebSocket(`${base}/api/agent/voice/stream?token=${encodeURIComponent(authTok)}&lang=${encodeURIComponent(voiceLang)}&session_id=${encodeURIComponent(sessionId || '')}`);
      liveWs.binaryType = 'arraybuffer';
      let liveReady = false;
      liveWs.onmessage = async (ev: any) => {
        let d: any; try { d = JSON.parse(ev.data); } catch { return; }
        if (d.type === 'ready') { liveReady = true; chatErr = ''; }
        else if (d.type === 'partial') { partialText = d.text; if (liveState === 'listening') liveState = 'listening'; }
        else if (d.type === 'final') {
          heardLang = d.language_code || heardLang; partialText = '';
          messages = [...messages, { role: 'user', text: d.text }];
          liveState = 'thinking';
        } else if (d.type === 'reply') {
          sessionId = d.session_id || sessionId;
          if (farmer?.id) localStorage.setItem(`dharti_agent_session_${farmer.id}`, sessionId);
          draft = d.draft ?? null; token = d.confirmation_token ?? '';
          messages = [...messages, { role: 'agent', text: d.reply, tools: d.tool_calls ?? [] }];
          if (speakOn) speakLive(d.reply, heardLang || (d.language === 'en' ? 'en-IN' : 'hi-IN'));
          else liveState = 'listening';
        } else if (d.type === 'error') { chatErr = d.message; }
      };
      liveWs.onerror = () => { console.warn('[Dharti] Live WS error'); };
      liveWs.onclose = () => {
        if (liveOn && !liveReady) chatErr = 'Live connection nahi bani — backend chalu hai? (uv run uvicorn app:app --port 8000) Aur hosted agent ke liye SARVAM_RUNTIME_API_KEY + redeploy chahiye.';
        if (liveOn) stopLive();
      };
      const src = actx.createMediaStreamSource(micStream);
      analyser = actx.createAnalyser(); analyser.fftSize = 512;
      procNode = actx.createScriptProcessor(4096, 1, 1);
      procNode.onaudioprocess = (e: any) => {
        if (liveWs?.readyState !== 1) return;
        const inp = e.inputBuffer.getChannelData(0);
        let sum = 0; for (let i = 0; i < inp.length; i++) sum += inp[i] * inp[i];
        const rms = Math.sqrt(sum / inp.length);
        const pcm = new Int16Array(inp.length); // noise gate: quiet frames go out as silence (Saaras VAD stays calm)
        if (rms >= 0.012) for (let i = 0; i < inp.length; i++) pcm[i] = Math.max(-32768, Math.min(32767, inp[i] * 32767));
        liveWs.send(pcm.buffer);
      };
      src.connect(analyser); analyser.connect(procNode); procNode.connect(actx.destination);
      liveOn = true; liveState = 'listening'; levelLoop();
    } catch {
      chatErr = 'Live ke liye mic permission chahiye — allow karke phir try karo 🎤';
      stopLive();
    }
  }

  async function send(text: string) {
    const msg = text.trim();
    if (!msg || busy || voiceActive) return; // chat locked while voice agent is live
    messages = [...messages, { role: 'user', text: msg }];
    input = ''; busy = true; chatErr = '';
    try {
      const r = await api.post('/api/agent/chat', { message: msg, session_id: sessionId || null });
      sessionId = r.session_id;
      if (farmer?.id) localStorage.setItem(`dharti_agent_session_${farmer.id}`, sessionId);
      draft = r.draft ?? null;
      token = r.confirmation_token ?? '';
      messages = [...messages, { role: 'agent', text: r.reply, tools: r.tool_calls ?? [] }];
      // Text chat stays text-only: never recite typed-chat replies with the voice agent.
    } catch (e: any) {
      chatErr = e.message;
      messages = [...messages, { role: 'agent', text: `Sorry — ${e.message}` }];
    } finally { busy = false; }
  }

  async function confirmBooking() {
    if (!sessionId || !token || busy) return;
    busy = true; chatErr = '';
    try {
      const r = await api.post('/api/agent/confirm', { session_id: sessionId, confirmation_token: token });
      draft = null; token = '';
      messages = [...messages, { role: 'agent', text: `✅ ${r.message}\n${r.hindi_sms ?? ''}` }];
      await refresh?.();
    } catch (e: any) {
      chatErr = e.message;
      messages = [...messages, { role: 'agent', text: `Booking not done — ${e.message}` }];
    } finally { busy = false; }
  }

  async function cancelDraft() {
    if (!sessionId) return;
    try { await api.post('/api/agent/cancel-draft', { session_id: sessionId, confirmation_token: token }); } catch { /* draft already stale */ }
    draft = null; token = '';
    messages = [...messages, { role: 'agent', text: 'Draft cancelled — nothing was booked.' }];
  }

  const toolSummary = (c: any) => {
    const r = c?.result ?? {};
    if (c.name === 'get_estimate' && r.estimate != null) return `estimate ${inr(r.estimate)}`;
    if (c.name === 'check_availability') return `${r.usable ?? 0} usable` + (r.broken_down?.length ? ` · ⚠️ ${r.broken_down.join(', ')} broken down` : '');
    if (c.name === 'list_my_fields') return `${r.fields?.length ?? 0} field(s)`;
    if (c.name === 'list_my_bookings') return `${r.bookings?.length ?? 0} booking(s)`;
    if (c.name === 'get_my_bills') return `outstanding ${inr(r.outstanding)}`;
    if (c.name === 'create_booking') return `booking #${r.booking_id ?? ''} created`;
    return '';
  };
</script>

<div class="card agent-card">
  {#if !hideHeading}<h3 style="margin-top:0">🤖 Dharti booking assistant — baat karke book karo</h3>{/if}
  <p><small>अपनी भाषा में लिखिए — English, Hinglish ya Hindi. Example: “Mujhe kal seed drill chahiye, 4 acre”. Assistant pehle <b>draft</b> dikhayega — booking sirf aapke final confirm ke baad hogi.</small></p>

  <VoiceInstrument level={liveLevel} state={liveState} onTap={() => stopSpeech()} />
  <p class="live-status" aria-live="polite">{liveStatus}</p>

  <div class="agent-quick">
    {#each quick as q}<button class="btn ghost pill-btn" onclick={() => send(q)} disabled={busy || voiceActive}>{q}</button>{/each}
  </div>

  <div class="agent-msgs" aria-live="polite">
    {#each messages as m}
      <div class="agent-msg {m.role}">
        <p>{m.text}</p>
        {#if m.tools?.length}
          <p class="agent-tools">
            {#each m.tools as c}<span class="pill grey">🔧 {c.name}{toolSummary(c) ? ` · ${toolSummary(c)}` : ''}</span>{/each}
          </p>
        {/if}
      </div>
    {:else}
      <p><small>Namaste{farmer?.name ? ` ${farmer.name}` : ''}! 🙏 Bataiye, kaun si machine kis date ko chahiye?</small></p>
    {/each}
    {#if busy}<p><small>Assistant soch raha hai…</small></p>{/if}
  </div>

  {#if draft}
    <div class="agent-draft">
      <b>📋 Final confirmation — booking draft</b>
      <p style="margin:.4rem 0">
        <b>{services[draft.service]?.label ?? draft.service}</b> · {draft.crop} · {draft.requested_date}<br />
        <small>{draft.est_qty} acres/days · estimated {inr(draft._estimate ?? draft.estimate ?? 0) || 'see chat'} (estimate only)</small>
      </p>
      {#if draft.duplicate_warning}<p class="agent-warn">⚠️ {draft.duplicate_warning}</p>{/if}
      <p><small>Nothing is booked yet — confirm only if machine, date and size are correct.</small></p>
      <div style="display:flex;gap:.5rem;flex-wrap:wrap">
        <button class="btn" onclick={confirmBooking} disabled={busy || voiceActive || !token}>✅ Confirm booking</button>
        <button class="btn ghost" onclick={cancelDraft} disabled={busy || voiceActive}>Cancel draft</button>
      </div>
    </div>
  {/if}

  {#if chatErr}<div class="err" style="margin-top:.6rem">{chatErr}</div>{/if}

  <div class="agent-voice-row">
    <button class="btn" class:recording={hostedOn || liveOn} onclick={toggleVoice} disabled={busy}>
      {hostedOn || liveOn ? '⏹ Baat band karo' : '🎙️ Baat karo'}
    </button>
    <select bind:value={voiceLang} aria-label="Bhasha / language" style="width:auto">
      <option value="auto">🌐 Auto bhasha</option>
      <option value="hi-IN">हिंदी</option><option value="mr-IN">मराठी</option><option value="gu-IN">ગુજરાતી</option>
      <option value="ta-IN">தமிழ்</option><option value="bn-IN">বাংলা</option><option value="te-IN">తెలుగు</option>
      <option value="en-IN">English</option>
    </select>
    <label class="speak-toggle"><input type="checkbox" bind:checked={speakOn} style="width:auto;min-height:0" /> 🔊 Jawab sunao</label>
  </div>

  <form class="agent-input" onsubmit={(e) => { e.preventDefault(); send(input); }}>
    <input bind:value={input} disabled={voiceActive} placeholder={voiceActive ? 'Voice chal raha hai — pehle 🎙️ band karo, phir likho' : 'Likho… e.g. Mujhe parso tractor chahiye, 12 bigha'} aria-label="Message to booking assistant" />
    <button class="btn" disabled={busy || voiceActive || !input.trim()}>Send</button>
  </form>
  <p><small>🛡️ Guardrails: sirf aapki apni bookings/bills dikhenge, rates hum nahi badal sakte, aur bina final confirmation ke koi booking nahi hogi.</small></p>
</div>

<style>
  .agent-quick { display: flex; gap: .4rem; flex-wrap: wrap; margin-bottom: .6rem; }
  .pill-btn { min-height: 34px; padding: .25rem .7rem; font-size: .8rem; }
  .agent-msgs { display: grid; gap: .5rem; max-height: 340px; overflow-y: auto; padding-right: .25rem; }
  .agent-msg { border-radius: 12px; padding: .55rem .75rem; max-width: 92%; }
  .agent-msg p { margin: 0; white-space: pre-line; }
  .agent-msg.user { background: var(--mint); justify-self: end; }
  .agent-msg.agent { background: var(--soft); justify-self: start; }
  .agent-tools { display: flex; gap: .3rem; flex-wrap: wrap; margin-top: .4rem !important; }
  .agent-draft { border: 2px solid var(--agri); border-radius: 12px; padding: .7rem .9rem; margin-top: .7rem; background: var(--mint); }
  .agent-warn { color: #8a5a12; font-weight: 600; }
  .agent-input { display: flex; gap: .5rem; margin-top: .7rem; }
  .agent-input input { flex: 1; }
  .agent-voice-row { display: flex; gap: .5rem; flex-wrap: wrap; align-items: center; margin-top: .7rem; }
  .mic-btn.recording { background: var(--red); color: #fff; }
  .rec-dot { color: var(--red); font-weight: 700; animation: agent-blink 1s infinite; }
  @keyframes agent-blink { 50% { opacity: .35; } }
  .speak-toggle { display: inline-flex; gap: .3rem; align-items: center; margin: 0; }
  .live-status { text-align: center; font-weight: 600; color: var(--forest); margin: .2rem 0 .6rem; min-height: 1.4em; }
</style>
