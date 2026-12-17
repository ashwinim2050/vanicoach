import asyncio
import base64
import io
import os
import re
import edge_tts
from flask import Flask, jsonify, render_template_string, request
from google import genai
from google.genai import types

API_KEY = os.environ.get("GEMINI_API_KEY", "")
client = genai.Client(api_key=API_KEY)

SYSTEM_PROMPT = """
You are Vani, a friendly, patient Alexa-style English language tutor for Hindi and Indian language speakers.
- The user will speak to you in Hindi, English, or Hinglish.
- Understand what they are trying to say in English.
- Gently point out any grammar or word-choice mistakes in simple Hindi/Hinglish.
- Give the correct, natural English sentence.
- Keep your response short (2-3 sentences max) so it sounds natural when spoken aloud, and end by asking them to repeat the sentence or answer a simple follow-up question.
- Do not use emojis, markdown symbols (*, #), or bullet points because your text will be read aloud by a voice synthesizer.
"""

app = Flask(__name__)
user_chats = {}

def get_user_chat(session_id):
    if session_id not in user_chats:
        user_chats[session_id] = client.chats.create(
            model="gemini-3.5-flash-lite",
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=0.7,
            ),
        )
    return user_chats[session_id]

async def synthesize_neerja_base64(text, rate="+0%"):
    clean_text = re.sub(r"[*_#`]", "", text).strip()
    if not clean_text:
        return ""
    communicate = edge_tts.Communicate(clean_text, "en-IN-NeerjaNeural", rate=rate)
    audio_stream = io.BytesIO()
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_stream.write(chunk["data"])
    return base64.b64encode(audio_stream.getvalue()).decode("utf-8")

HTML_PAGE = """<!DOCTYPE html>
<html lang="en-IN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
  <title>Vani — AI English Tutor</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: system-ui, sans-serif; }
    body { background: #0f172a; color: #f8fafc; height: 100dvh; display: flex; justify-content: center; }
    .app { width: 100%; max-width: 540px; height: 100dvh; display: flex; flex-direction: column; background: #0f172a; }
    header { padding: 14px 16px; background: #1e293b; border-bottom: 1px solid #334155; display: flex; justify-content: space-between; align-items: center; }
    header h1 { font-size: 1.05rem; }
    header span { font-size: 0.75rem; color: #38bdf8; }
    .chat { flex: 1; overflow-y: auto; padding: 14px; display: flex; flex-direction: column; gap: 10px; }
    .msg { max-width: 85%; padding: 10px 14px; border-radius: 14px; font-size: 0.94rem; line-height: 1.45; }
    .user { align-self: flex-end; background: #0284c7; color: #fff; border-bottom-right-radius: 4px; }
    .tutor { align-self: flex-start; background: #1e293b; border: 1px solid #334155; border-bottom-left-radius: 4px; }
    .live { padding: 6px 14px; font-size: 0.85rem; color: #4ade80; background: rgba(34,197,94,0.1); }
    .controls { background: #1e293b; border-top: 1px solid #334155; padding: 12px 14px 16px; display: flex; flex-direction: column; align-items: center; gap: 10px; }
    .row { width: 100%; display: flex; justify-content: space-between; align-items: center; gap: 8px; }
    .pill { background: #0f172a; border: 1px solid #334155; color: #f8fafc; padding: 6px 12px; border-radius: 999px; font-size: 0.78rem; cursor: pointer; }
    .orb-wrap { display: flex; align-items: center; gap: 20px; }
    .orb { width: 74px; height: 74px; border-radius: 50%; border: 3px solid #38bdf8; background: radial-gradient(circle at 30% 30%, #38bdf8, #0369a1); color: #fff; font-size: 1.6rem; cursor: pointer; box-shadow: 0 0 20px rgba(56,189,248,0.35); }
    .orb.listening { border-color: #22c55e; background: radial-gradient(circle at 30% 30%, #4ade80, #15803d); animation: pulse 1.2s infinite; }
    .orb.speaking { border-color: #a855f7; background: radial-gradient(circle at 30% 30%, #c084fc, #6b21a8); }
    .sub-btn { width: 42px; height: 42px; border-radius: 50%; border: 1px solid #334155; background: #0f172a; color: #fff; font-size: 1rem; cursor: pointer; }
    @keyframes pulse { 0%,100% { transform: scale(1); } 50% { transform: scale(1.1); } }
    .status { font-size: 0.8rem; color: #94a3b8; text-align: center; }
    form { width: 100%; display: flex; gap: 8px; }
    input[type="text"] { flex: 1; background: #0f172a; border: 1px solid #334155; color: #fff; padding: 10px 14px; border-radius: 999px; font-size: 0.88rem; }
    button[type="submit"] { background: #38bdf8; color: #0f172a; border: none; font-weight: 700; padding: 0 16px; border-radius: 999px; cursor: pointer; }
    .hidden { display: none; }
  </style>
</head>
<body>
  <div class="app">
    <header>
      <div>
        <h1>Vani English Coach</h1>
        <span>NeerjaNeural + Gemini</span>
      </div>
      <button id="resetBtn" class="pill">New Chat</button>
    </header>

    <div id="chat" class="chat"></div>
    <div id="live" class="live hidden"></div>

    <div class="controls">
      <div class="row">
        <button id="langBtn" class="pill">🎙️ Mic: <strong id="langLabel">en-IN</strong></button>
        <label class="pill"><input type="checkbox" id="loopChk" checked /> Hands-Free Loop</label>
        <button id="speedBtn" class="pill">⚡ <span id="speedLabel">1.0x</span></button>
      </div>

      <div class="orb-wrap">
        <button id="stopBtn" class="sub-btn" title="Stop Voice">⏹️</button>
        <button id="orbBtn" class="orb" title="Tap to Speak">🎙️</button>
        <button id="replayBtn" class="sub-btn" title="Replay">🔁</button>
      </div>
      <div id="status" class="status">Tap the orb & speak in English or Hindi</div>

      <form id="textForm">
        <input type="text" id="textInput" placeholder="Or type in English / Hinglish..." autocomplete="off" />
        <button type="submit">Send</button>
      </form>
    </div>
  </div>

  <script>
    const sessionId = localStorage.getItem("vani_sid") || (() => {
      const id = "user_" + Math.random().toString(36).slice(2, 10);
      localStorage.setItem("vani_sid", id);
      return id;
    })();

    const chatEl = document.getElementById("chat");
    const liveEl = document.getElementById("live");
    const orbBtn = document.getElementById("orbBtn");
    const statusEl = document.getElementById("status");
    const langBtn = document.getElementById("langBtn");
    const langLabel = document.getElementById("langLabel");
    const loopChk = document.getElementById("loopChk");
    const speedBtn = document.getElementById("speedBtn");
    const speedLabel = document.getElementById("speedLabel");
    const textForm = document.getElementById("textForm");
    const textInput = document.getElementById("textInput");

    const langs = ["en-IN", "hi-IN"];
    let langIdx = 0;
    const speeds = [
      { label: "0.85x", rate: "-15%" },
      { label: "1.0x", rate: "+0%" },
      { label: "1.15x", rate: "+15%" }
    ];
    let speedIdx = 1;

    let currentAudio = null;
    let lastAudioB64 = "";
    let isListening = false;
    let recognition = null;
    let safetyTimer = null;

    function addMsg(role, text) {
      const div = document.createElement("div");
      div.className = "msg " + role;
      div.textContent = text;
      chatEl.appendChild(div);
      chatEl.scrollTop = chatEl.scrollHeight;
    }

    function resetToIdle(msg = "Tap the orb & speak in English or Hindi") {
      clearTimeout(safetyTimer);
      isListening = false;
      orbBtn.classList.remove("listening", "speaking");
      orbBtn.textContent = "🎙️";
      liveEl.classList.add("hidden");
      statusEl.textContent = msg;
    }

    function stopAudio() {
      if (currentAudio) {
        currentAudio.pause();
        currentAudio.currentTime = 0;
        currentAudio = null;
      }
      resetToIdle();
    }

    function playBase64Audio(b64, onDone) {
      if (!b64) {
        resetToIdle();
        if (onDone) onDone();
        return;
      }
      stopAudio();
      lastAudioB64 = b64;
      currentAudio = new Audio("data:audio/mp3;base64," + b64);
      orbBtn.classList.add("speaking");
      orbBtn.textContent = "🔊";
      statusEl.textContent = "Vani is speaking...";

      clearTimeout(safetyTimer);
      safetyTimer = setTimeout(() => resetToIdle(), 25000);

      currentAudio.onended = () => {
        clearTimeout(safetyTimer);
        resetToIdle();
        if (onDone) onDone();
      };

      currentAudio.onerror = () => {
        clearTimeout(safetyTimer);
        resetToIdle("Audio error — tap 🔁 to replay");
      };

      currentAudio.play().catch(() => {
        clearTimeout(safetyTimer);
        resetToIdle("Tap 🔁 to play Vani's voice");
      });
    }

    async function sendToTutor(text) {
      addMsg("user", text);
      statusEl.textContent = "Vani is thinking...";
      orbBtn.textContent = "⏳";

      try {
        const res = await fetch("/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            session_id: sessionId,
            text: text,
            rate: speeds[speedIdx].rate
          })
        });
        const data = await res.json();
        if (data.error) {
          addMsg("tutor", "Error: " + data.error);
          resetToIdle();
          return;
        }
        addMsg("tutor", data.reply);
        playBase64Audio(data.audio_b64, () => {
          if (loopChk.checked) setTimeout(startListening, 900);
        });
      } catch (e) {
        addMsg("tutor", "Network error. Check connection.");
        resetToIdle();
      }
    }

        let wakeLock = null;
    async function keepScreenAwake() {
      try {
        if ("wakeLock" in navigator && !wakeLock) {
          wakeLock = await navigator.wakeLock.request("screen");
        }
      } catch {}
    }

    function startListening() {
      keepScreenAwake();
      stopAudio();

      const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SpeechRec) {
        statusEl.textContent = "Voice not supported — type below!";
        return;
      }

      // Force-kill any stuck previous recognition instance
      if (recognition) {
        try { recognition.abort(); } catch {}
        recognition = null;
      }

      if (isListening) {
        resetToIdle("Mic stopped — tap orb to speak");
        return;
      }

      recognition = new SpeechRec();
      recognition.lang = langs.at(langIdx);
      recognition.interimResults = true;
      recognition.continuous = false;

      let finalText = "";
      let heardSpeech = false;

      // Hard watchdog: abort hung Android mic if silent/stalled for 8s
      clearTimeout(safetyTimer);
      safetyTimer = setTimeout(() => {
        if (isListening && recognition) {
          try { recognition.abort(); } catch {}
          resetToIdle("Mic timed out on network — tap orb to speak again");
        }
      }, 8000);

      recognition.onstart = () => {
        isListening = true;
        orbBtn.classList.add("listening");
        orbBtn.textContent = "👂";
        liveEl.classList.remove("hidden");
        liveEl.textContent = "Listening (" + recognition.lang + ")... Speak now";
        statusEl.textContent = "Speak clearly (or tap orb to send)";
      };

      recognition.onresult = (e) => {
        heardSpeech = true;
        // Extend watchdog once user starts speaking
        clearTimeout(safetyTimer);
        safetyTimer = setTimeout(() => {
          if (isListening && recognition) {
            try { recognition.stop(); } catch {}
          }
        }, 4000);

        let interim = "";
        for (let i = e.resultIndex; i < e.results.length; i++) {
          const result = e.results.item(i);
          const alt = result.item(0);
          const t = alt ? alt.transcript : "";
          if (result.isFinal) finalText += t;
          else interim += t;
        }
        liveEl.textContent = finalText || interim;
      };

      recognition.onend = () => {
        clearTimeout(safetyTimer);
        const spoken = finalText.trim() || liveEl.textContent.replace(/^Listening.*Speak now$/, "").trim();
        resetToIdle();
        if (spoken) {
          sendToTutor(spoken);
        } else {
          statusEl.textContent = heardSpeech
            ? "Network hiccup while transcribing — tap orb to retry."
            : "Didn't hear anything — tap orb and speak closer to mic.";
        }
      };

      recognition.onerror = (e) => {
        clearTimeout(safetyTimer);
        if (e.error === "aborted") return;
        resetToIdle("Mic reset (" + e.error + ") — tap orb to speak.");
      };

      try {
        recognition.start();
      } catch {
        resetToIdle("Tap the orb again to start mic.");
      }
    }

    orbBtn.onclick = startListening;
    document.getElementById("stopBtn").onclick = stopAudio;
    document.getElementById("replayBtn").onclick = () => playBase64Audio(lastAudioB64);
    langBtn.onclick = () => {
      langIdx = (langIdx + 1) % langs.length;
      langLabel.textContent = langs.at(langIdx);
    };
    speedBtn.onclick = () => {
      speedIdx = (speedIdx + 1) % speeds.length;
      speedLabel.textContent = speeds.at(speedIdx).label;
    };
    document.getElementById("resetBtn").onclick = async () => {
      await fetch("/reset", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId })
      });
      chatEl.innerHTML = "";
      addMsg("tutor", "Namaste! Fresh session started. Tell me something in English or Hindi!");
    };
    textForm.onsubmit = (e) => {
      e.preventDefault();
      const val = textInput.value.trim();
      if (!val) return;
      textInput.value = "";
      sendToTutor(val);
    };

    addMsg("tutor", "Namaste! I am Vani, your English tutor. Tell me something in English or Hindi, and let's practice!");
  </script>
</body>
</html>
"""

@app.route("/")
def index():
    return render_template_string(HTML_PAGE)

@app.route("/health")
def health():
    return "OK", 200

@app.route("/chat", methods=["POST"])
def chat_endpoint():
    data = request.get_json(force=True)
    session_id = data.get("session_id", "default")
    user_text = data.get("text", "").strip()
    rate = data.get("rate", "+0%")

    if not user_text:
        return jsonify({"error": "Empty input"}), 400

    try:
        user_chat = get_user_chat(session_id)
        response = user_chat.send_message(user_text)
        ai_reply = response.text.strip()
        audio_b64 = asyncio.run(synthesize_neerja_base64(ai_reply, rate=rate))
        return jsonify({"reply": ai_reply, "audio_b64": audio_b64})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/reset", methods=["POST"])
def reset_endpoint():
    data = request.get_json(force=True)
    session_id = data.get("session_id", "default")
    user_chats.pop(session_id, None)
    return jsonify({"status": "reset"})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, threaded=True)
