"""Sarvam voice layer (stdlib HTTP only): Saaras STT ears + Bulbul male-voice TTS mouth.

Kept separate from agent.py so the booking brain stays unchanged: voice in ->
transcript -> existing /api/agent/chat -> reply text -> voice out.
API key is read from SARVAM_API_KEY env (server-side only, never the browser).
"""
import base64, json, os, urllib.request, urllib.error, uuid

SARVAM_BASE = "https://api.sarvam.ai"
STT_MODEL = "saaras:v4"
FARM_KEYTERMS = ["Dharti", "tractor", "rotavator", "seed drill", "harvester", "straw reaper",
                 "bigha", "acre", "soybean", "wheat", "ट्रैक्टर", "सीड ड्रिल", "हार्वेस्टर",
                 "एकड़", "बीघा", "सोयाबीन", "गेहूँ", "ટ્રેક્ટર", "સોયાબીન", "ઘઉં", "એકર",
                 "ट्रॅक्टर", "एकऱ", "சோயாபீன்", "கோதுமை", "সয়াবিন", "গম", "సోయా", "గోధుమ"]

class VoiceUnavailable(Exception):
    pass

def realtime_stt_url(language_code: str = "auto") -> str:
    """Saaras v4 realtime STT endpoint (browser PCM16 16kHz is bridged here server-side)."""
    from urllib.parse import urlencode
    q = urlencode({"language_code": language_code or "auto", "model": STT_MODEL,
                   "encoding": "linear16", "sample_rate": "16000", "endpointing": "vad",
                   "threshold": "0.5", "silence_duration_ms": "1200", "min_speech_duration_ms": "400"})
    return f"wss://api.sarvam.ai/speech-to-text-realtime/ws?{q}"

def api_key() -> str:
    return _key()

def _key():
    k = os.environ.get("SARVAM_API_KEY")
    if not k:
        raise VoiceUnavailable("SARVAM_API_KEY is not configured on the server")
    return k

def _multipart(fields: dict, file_bytes: bytes, filename: str, content_type: str):
    boundary = "----dharti" + uuid.uuid4().hex
    parts = []
    for name, val in fields.items():
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{val}\r\n".encode())
    parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "
                 f"filename=\"{filename}\"\r\nContent-Type: {content_type}\r\n\r\n".encode() + file_bytes + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"

def transcribe(audio: bytes, filename: str = "voice.webm", content_type: str = "audio/webm",
               language_code: str | None = None) -> dict:
    """Saaras v4 REST STT (<=30s clips). language_code omitted = auto-detect (24 languages)."""
    if not audio:
        raise VoiceUnavailable("Empty audio — please record again")
    fields = {"model": STT_MODEL, "mode": "transcribe",
              "keyterms": json.dumps(FARM_KEYTERMS, ensure_ascii=False)}
    if language_code and language_code != "auto":
        fields["language_code"] = language_code
    body, ctype = _multipart(fields, audio, filename or "voice.webm", content_type or "audio/webm")
    req = urllib.request.Request(f"{SARVAM_BASE}/speech-to-text", data=body, method="POST",
                                 headers={"api-subscription-key": _key(), "Content-Type": ctype})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise VoiceUnavailable(f"Sarvam STT error ({e.code}): {e.read().decode()[:200]}") from e

def signed_url(org_id: str, workspace_id: str, app_id: str, version=None) -> dict:
    """Fetch a time-limited signed WebSocket URL for the hosted Sarvam voice agent.
    This is the call the Web SDK makes itself against apps.sarvam.ai — proxied here
    so the API key never reaches the browser. Returns {url, reference_id}."""
    from urllib.parse import urlencode
    runtime_key = os.environ.get("SARVAM_RUNTIME_API_KEY")
    if not runtime_key:
        raise VoiceUnavailable("SARVAM_RUNTIME_API_KEY is not configured — the Samvaad runtime key "
                               "(Deploy with Code / Settings > API key in the Sarvam dashboard) is "
                               "different from the models subscription key")
    q = {"interaction_type": "call"}
    if version: q["version"] = str(version)
    url = (f"https://apps.sarvam.ai/api/app-runtime/orgs/{org_id}/workspaces/{workspace_id}"
           f"/apps/{app_id}/url?{urlencode(q)}")
    req = urllib.request.Request(url, method="GET",
                                 headers={"X-API-Key": runtime_key, "api-subscription-key": _key()})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise VoiceUnavailable(f"Sarvam signed-url error ({e.code}): {e.read().decode()[:200]}") from e

def speak(text: str, language_code: str = "hi-IN") -> bytes:
    """Bulbul TTS -> WAV bytes. Default voice: 'shubh' (male, all 11 languages)."""
    text = (text or "").strip()
    if not text:
        raise VoiceUnavailable("Nothing to speak")
    payload = {"text": text[:1000], "language_code": language_code or "hi-IN",
               "model": os.environ.get("SARVAM_TTS_MODEL", "bulbul:v3"),
               "speaker": os.environ.get("SARVAM_TTS_SPEAKER", "shubh")}
    req = urllib.request.Request(f"{SARVAM_BASE}/text-to-speech",
                                 data=json.dumps(payload).encode(), method="POST",
                                 headers={"api-subscription-key": _key(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise VoiceUnavailable(f"Sarvam TTS error ({e.code}): {e.read().decode()[:200]}") from e
    audios = data.get("audios") or []
    if not audios:
        raise VoiceUnavailable("Sarvam TTS returned no audio")
    return base64.b64decode(audios[0])
