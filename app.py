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

@app.route("/")
def index():
    return "VaniCoach Multi-Language API is Running!", 200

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
