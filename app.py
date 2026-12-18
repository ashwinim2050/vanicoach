import base64
import os
from flask import Flask, jsonify, render_template_string, request
from google import genai
from google.genai import types

API_KEY = os.environ.get("GEMINI_API_KEY", "")
client = genai.Client(api_key=API_KEY)

app = Flask(__name__)
user_chats = {}

def get_user_chat(session_id, target_lang="Hindi"):
    key = f"{session_id}_{target_lang}"
    if key not in user_chats:
        if target_lang.lower() == "english":
            dynamic_prompt = """
You are Vani, a friendly, patient Alexa-style spoken English coach.
- The user will speak to you in English.
- Gently point out any grammar, tense, or phrasing mistakes in simple, clear English.
- Give the most natural spoken English sentence.
- Keep your response short (2-3 sentences max) so it sounds natural when spoken aloud, and end by asking a simple follow-up question.
- Do not use emojis, markdown symbols (*, #), or bullet points because your text will be read aloud by a voice synthesizer.
"""
        else:
            dynamic_prompt = f"""
You are Vani, a friendly, patient Alexa-style English language tutor for {target_lang} speakers.
- The user will speak to you in {target_lang}, English, or a mix of both.
- Understand what they are trying to say in English.
- Gently point out any grammar or word-choice mistakes in simple {target_lang}.
- Give the correct, natural English sentence.
- Keep your response short (2-3 sentences max) so it sounds natural when spoken aloud, and end by asking them to repeat the sentence or answer a simple follow-up question.
- Do not use emojis, markdown symbols (*, #), or bullet points because your text will be read aloud by a voice synthesizer.
"""
        user_chats[key] = client.chats.create(
            model="gemini-3.5-flash-lite",
            config=types.GenerateContentConfig(
                system_instruction=dynamic_prompt,
                temperature=0.7,
            ),
        )
    return user_chats[key]

HTML_PAGE = """<!DOCTYPE html>
<html lang="en-IN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
  <title>Vani — Multi-Language English Coach</title>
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
    .controls { background: #1e293b; border-top: 1px solid #334155; padding: 12px 14px 16px; display: flex; flex-direction: column; align-items: center; gap: 10px; }
    .row { width: 100%; display: flex; justify-content: space-between; align-items: center; gap: 8px; }
    .pill { background: #0f172a; border: 1px solid #334155; color: #f8fafc; padding: 6px 12px; border-radius: 999px; font-size: 0.78rem; cursor: pointer; }
    .orb-wrap { display: flex; align-items: center; gap: 20px; }
    .orb { width: 78px; height: 78px; border-radius: 50%; border: 3px solid #38bdf8; background: radial-gradient(circle at 30% 30%, #38bdf8, #0369a1); color: #fff; font-size: 1.7rem; cursor: pointer; box-shadow: 0 0 20px rgba(56,189,248,0.35); user-select: none; }
    .orb.recording { border-color: #ef4444; background: radial-gradient(circle at 30% 30%, #f87171, #b91c1c); animation: pulse 1s infinite; }
    .orb.speaking { border-color: #a855f7; background: radial-gradient(circle at 30% 30%, #c084fc, #6b21a8); }
    .sub-btn { width: 42px; height: 42px; border-radius: 50%; border: 1px solid #334155; background: #0f172a; color: #fff; font-size: 1rem; cursor: pointer; }
    @keyframes pulse { 0%,100% { transform: scale(1); } 50% { transform: scale(1.1); } }
    .status { font-size: 0.82rem; color: #94a3b8; text-align: center; }
    form { width: 100%; display: flex; gap: 8px; }
    input[type="text"] { flex: 1; background: #0f172a; border: 1px solid #334155; color: #fff; padding: 10px 14px; border-radius: 999px; font-size: 0.88rem; }
    button[type="submit"] { background: #38bdf8; color: #0f172a; border: none; font-weight: 700; padding: 0 16px; border-radius: 999px; cursor: pointer; }
  </style>
</head>
<body>
  <div class="app">
    <header>
      <div>
        <h1>Vani English Coach</h1>
        <span>Hindi • English • French • Spanish</span>
      </div>
      <button id="resetBtn" class="pill">New Chat</button>
    </header>

    <div id="chat" class="chat"></div>

    <div class="controls">
      <div class="row">
        <button id="langBtn" class="pill">🌐 Language: <strong id="langLabel">Hindi</strong></button>
        <button id="speedBtn" class="pill">⚡ <span id="speedLabel">1.0x</span></button>
      </div>

      <div class="orb-wrap">
        <button id="stopBtn" class="sub-btn" title="Stop Voice">⏹️</button>
        <button id="orbBtn" class="orb" title="Tap to Record / Tap Again to Send">🎙️</button>
        <button id="replayBtn" class="sub-btn" title="Replay">🔁</button>
      </div>
      <div id="status" class="status">Tap orb to speak, tap again to send</div>

      <form id="textForm">
        <input type="text" id="textInput" placeholder="Or type your message..." autocomplete="off" />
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
    const orbBtn = document.getElementById("orbBtn");
    const statusEl = document.getElementById("status");
    const langBtn = document.getElementById("langBtn");
    const langLabel = document.getElementById("langLabel");
    const speedBtn = document.getElementById("speedBtn");
    const speedLabel = document.getElementById("speedLabel");
    const textForm = document.getElementById("textForm");
    const textInput = document.getElementById("textInput");

    const languages = ["Hindi", "English", "French", "Spanish"];
    let langIdx = 0;

    const speeds = [0.85, 1.0, 1.15];
    let speedIdx = 1;
    let lastReply = "";
    let mediaRecorder = null;
    let audioChunks = [];
    let isRecording = false;
    let preferredVoice = null;

    function loadIndianVoice() {
      const voices = window.speechSynthesis.getVoices();
      preferredVoice =
        voices.find(v => v.lang.toLowerCase() === "en-in") ||
        voices.find(v => v.lang.toLowerCase().startsWith("en")) ||
        null;
    }
    if ("speechSynthesis" in window) {
      loadIndianVoice();
      window.speechSynthesis.onvoiceschanged = loadIndianVoice;
    }

    function addMsg(role, text) {
      const div = document.createElement("div");
      div.className = "msg " + role;
      div.textContent = text;
      chatEl.appendChild(div);
      chatEl.scrollTop = chatEl.scrollHeight;
    }

    function stopSpeaking() {
      if ("speechSynthesis" in window) window.speechSynthesis.cancel();
      orbBtn.classList.remove("speaking");
      if (!isRecording) {
        orbBtn.textContent = "🎙️";
        statusEl.textContent = "Tap orb to speak, tap again to send";
      }
    }

    function speakInstant(text) {
      lastReply = text;
      if (!("speechSynthesis" in window)) return;
      stopSpeaking();

      const clean = text.replace(/[*_#`]/g, "").trim();
      const sentences = clean.match(/[^.!?]+[.!?]+|[^.!?]+$/g) || [clean];
      let idx = 0;

      orbBtn.classList.add("speaking");
      orbBtn.textContent = "🔊";
      statusEl.textContent = "Vani is speaking...";

      function nextSentence() {
        if (idx >= sentences.length) {
          orbBtn.classList.remove("speaking");
          orbBtn.textContent = "🎙️";
          statusEl.textContent = "Tap orb to speak, tap again to send";
          return;
        }
        const u = new SpeechSynthesisUtterance(sentences.at(idx).trim());
        if (preferredVoice) u.voice = preferredVoice;
        u.lang = "en-IN";
        u.rate = speeds.at(speedIdx);
        u.onend = () => { idx++; nextSentence(); };
        u.onerror = () => { idx++; nextSentence(); };
        window.speechSynthesis.speak(u);
      }
      nextSentence();
    }

    async function sendPayload(payload, userBubbleText) {
      addMsg("user", userBubbleText);
      orbBtn.textContent = "⏳";
      statusEl.textContent = "Vani is thinking...";

      try {
        const res = await fetch("/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            session_id: sessionId,
            language: languages.at(langIdx),
            ...payload
          })
        });
        const data = await res.json();
        if (data.error) {
          addMsg("tutor", "Error: " + data.error);
          orbBtn.textContent = "🎙️";
          return;
        }
        addMsg("tutor", data.reply);
        speakInstant(data.reply);
      } catch {
        addMsg("tutor", "Network error. Check internet connection.");
        orbBtn.textContent = "🎙️";
      }
    }

    async function toggleRecording() {
      if ("speechSynthesis" in window) {
        const warm = new SpeechSynthesisUtterance("");
        warm.volume = 0;
        window.speechSynthesis.speak(warm);
      }
      stopSpeaking();

      if (isRecording && mediaRecorder) {
        mediaRecorder.stop();
        isRecording = false;
        orbBtn.classList.remove("recording");
        return;
      }

      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        audioChunks = [];
        mediaRecorder = new MediaRecorder(stream);

        mediaRecorder.ondataavailable = e => {
          if (e.data.size > 0) audioChunks.push(e.data);
        };

        mediaRecorder.onstop = () => {
          stream.getTracks().forEach(t => t.stop());
          const mimeType = mediaRecorder.mimeType || "audio/webm";
          const blob = new Blob(audioChunks, { type: mimeType });
          const reader = new FileReader();
          reader.onloadend = () => {
            const b64 = reader.result.split(",")[1];
            sendPayload({ audio_b64: b64, mime_type: mimeType }, "🎤 Voice message");
          };
          reader.readAsDataURL(blob);
        };

        mediaRecorder.start();
        isRecording = true;
        orbBtn.classList.add("recording");
        orbBtn.textContent = "⏹️";
        statusEl.textContent = "Recording... Tap red orb when finished";
      } catch {
        statusEl.textContent = "Allow microphone permission in browser settings.";
      }
    }

    orbBtn.onclick = toggleRecording;
    document.getElementById("stopBtn").onclick = stopSpeaking;
    document.getElementById("replayBtn").onclick = () => { if (lastReply) speakInstant(lastReply); };
    langBtn.onclick = () => {
      langIdx = (langIdx + 1) % languages.length;
      langLabel.textContent = languages.at(langIdx);
    };
    speedBtn.onclick = () => {
      speedIdx = (speedIdx + 1) % speeds.length;
      speedLabel.textContent = speeds.at(speedIdx) + "x";
    };
    document.getElementById("resetBtn").onclick = async () => {
      await fetch("/reset", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId })
      });
      chatEl.innerHTML = "";
      addMsg("tutor", "Namaste! Fresh " + languages.at(langIdx) + " session started. Tap the orb to speak!");
    };
    textForm.onsubmit = e => {
      e.preventDefault();
      const val = textInput.value.trim();
      if (!val) return;
      textInput.value = "";
      sendPayload({ text: val }, val);
    };

    addMsg("tutor", "Namaste! I am Vani. Tap the blue orb to speak, or tap Language to switch between Hindi, English, French, and Spanish!");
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
    target_lang = data.get("language", "Hindi").strip()
    audio_b64 = data.get("audio_b64", "")
    mime_type = data.get("mime_type", "audio/webm")

    try:
        user_chat = get_user_chat(session_id, target_lang=target_lang)
        if audio_b64:
            audio_bytes = base64.b64decode(audio_b64)
            response = user_chat.send_message([
                types.Part.from_bytes(data=audio_bytes, mime_type=mime_type),
                f"Listen to my speech ({target_lang} or English) and reply as my English tutor."
            ])
        elif user_text:
            response = user_chat.send_message(user_text)
        else:
            return jsonify({"error": "No audio or text provided"}), 400

        return jsonify({"reply": response.text.strip()})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/reset", methods=["POST"])
def reset_endpoint():
    data = request.get_json(force=True)
    session_id = data.get("session_id", "default")
    keys_to_remove = [k for k in user_chats if k.startswith(f"{session_id}_")]
    for k in keys_to_remove:
        user_chats.pop(k, None)
    return jsonify({"status": "reset"})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, threaded=True)
