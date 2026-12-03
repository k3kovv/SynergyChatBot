import re
import threading
import uuid
import webbrowser
from pathlib import Path

from flask import Flask, jsonify, render_template_string, request

from config import config
from database import SupportDatabase
from speech_analyzer import SpeechAnalyzer
from text_analyzer import TextAnalyzer

app = Flask(__name__)

db = SupportDatabase(config.db_path)
db.init_db()

speech_analyzer = SpeechAnalyzer(temp_dir=config.temp_dir, language=config.language)
text_analyzer = TextAnalyzer(min_confidence=0.35)

WEB_CLIENT_ID = db.upsert_user(
    client_id=200001,
    full_name="Студент (Веб-интерфейс)",
    username="web_user",
)


def format_clean_reply(raw_reply: str) -> str:
    cleaned = re.sub(
        r"(?im)^(?:<b>)?(?:тема|уверенность анализа):?(?:</b>)?[^\n]*\n?",
        "",
        raw_reply,
    )
    cleaned = re.sub(r"\s*\[cite:[^\]]*\]", "", cleaned)
    return re.sub(r"\n{3,}", "\n\n", cleaned).strip()


def process_and_log(user_text: str, input_type: str) -> str:
    kb_rows = db.get_all_knowledge()
    result = text_analyzer.analyze(user_text, kb_rows)

    db.log_request(
        user_id=WEB_CLIENT_ID,
        topic_id=result.topic_id,
        input_type=input_type,
        raw_text=user_text,
        matched_confidence=result.confidence,
        response_text=result.response_text,
    )
    return format_clean_reply(result.response_text)


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Чат-Бот Университета «Синергия»</title>
  <style>
    :root {
      --bg: #f4f5f7;
      --surface: #ffffff;
      --surface-hover: #f0f2f5;
      --border: #e2e6ea;
      --text: #1f2937;
      --text-muted: #6b7280;
      --synergy-red: #e51937;
      --synergy-red-hover: #c8142f;
      --synergy-navy: #003b71;
      --synergy-yellow: #ffc83d;
    }

    * {
      box-sizing: border-box;
      margin: 0;
      padding: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
    }

    body {
      background-color: var(--bg);
      color: var(--text);
      height: 100vh;
      display: flex;
      flex-direction: column;
    }

    header {
      padding: 14px 24px;
      background: var(--synergy-red);
      display: flex;
      align-items: center;
      justify-content: space-between;
      box-shadow: 0 2px 8px rgba(229, 25, 55, 0.22);
    }

    .brand {
      display: flex;
      align-items: center;
      gap: 12px;
    }

    .brand-badge {
      width: 36px;
      height: 36px;
      border-radius: 6px;
      background: #ffffff;
      display: flex;
      align-items: center;
      justify-content: center;
      font-weight: 800;
      color: var(--synergy-red);
      font-size: 20px;
    }

    .brand-title {
      font-size: 16px;
      font-weight: 700;
      color: #ffffff;
    }

    .brand-sub {
      font-size: 12px;
      color: rgba(255, 255, 255, 0.85);
    }

    .status-pill {
      font-size: 12px;
      font-weight: 600;
      color: var(--synergy-navy);
      background: var(--synergy-yellow);
      padding: 5px 12px;
      border-radius: 6px;
    }

    .chat-wrapper {
      flex: 1;
      overflow-y: auto;
      padding: 24px 16px;
      display: flex;
      flex-direction: column;
      align-items: center;
    }

    .chat-container {
      width: 100%;
      max-width: 800px;
      display: flex;
      flex-direction: column;
      gap: 16px;
    }

    .welcome-card {
      margin-top: 8px;
      padding: 24px;
      background: var(--surface);
      border: 1px solid var(--border);
      border-top: 4px solid var(--synergy-navy);
      border-radius: 12px;
      box-shadow: 0 2px 8px rgba(0, 0, 0, 0.03);
    }

    .welcome-card h2 {
      font-size: 22px;
      font-weight: 700;
      margin-bottom: 8px;
      color: var(--synergy-red);
    }

    .welcome-card p {
      color: var(--text-muted);
      font-size: 14px;
      line-height: 1.5;
      margin-bottom: 16px;
    }

    .chips {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }

    .chip {
      background: var(--bg);
      color: var(--synergy-navy);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 8px 14px;
      font-size: 13px;
      font-weight: 500;
      cursor: pointer;
      transition: background 0.15s, border-color 0.15s, color 0.15s;
    }

    .chip:hover {
      background: var(--synergy-red);
      border-color: var(--synergy-red);
      color: #ffffff;
    }

    .msg-row {
      display: flex;
      flex-direction: column;
      gap: 6px;
    }

    .msg-row.user {
      align-items: flex-end;
    }

    .msg-row.bot {
      align-items: flex-start;
    }

    .msg-bubble {
      max-width: 85%;
      padding: 13px 18px;
      border-radius: 14px;
      font-size: 15px;
      line-height: 1.55;
      white-space: pre-line;
      box-shadow: 0 1px 4px rgba(0, 0, 0, 0.04);
    }

    .msg-row.user .msg-bubble {
      background: var(--synergy-navy);
      color: #ffffff;
      border-bottom-right-radius: 4px;
    }

    .msg-row.bot .msg-bubble {
      background: var(--surface);
      color: var(--text);
      border: 1px solid var(--border);
      border-bottom-left-radius: 4px;
    }

    .voice-tag {
      display: inline-block;
      font-size: 12px;
      color: var(--synergy-yellow);
      margin-bottom: 4px;
      font-weight: 600;
    }

    .input-area {
      padding: 14px 16px 22px;
      background: var(--surface);
      border-top: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      align-items: center;
    }

    .input-box {
      width: 100%;
      max-width: 800px;
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 6px 10px 6px 16px;
      display: flex;
      align-items: center;
      gap: 8px;
      transition: border-color 0.15s, background 0.15s;
    }

    .input-box:focus-within {
      background: var(--surface);
      border-color: var(--synergy-navy);
    }

    .input-box input[type="text"] {
      flex: 1;
      background: transparent;
      border: none;
      outline: none;
      color: var(--text);
      font-size: 15px;
      padding: 8px 0;
    }

    .icon-btn {
      width: 40px;
      height: 40px;
      border-radius: 8px;
      border: none;
      background: transparent;
      color: var(--synergy-navy);
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      transition: background 0.15s, color 0.15s;
    }

    .icon-btn:hover {
      background: var(--surface-hover);
    }

    .icon-btn.recording {
      background: rgba(229, 25, 55, 0.14);
      color: var(--synergy-red);
      animation: pulse 1.2s infinite;
    }

    .send-btn {
      background: var(--synergy-red);
      color: #ffffff;
    }

    .send-btn:hover {
      background: var(--synergy-red-hover);
    }

    .send-btn:disabled, .icon-btn:disabled {
      opacity: 0.45;
      cursor: not-allowed;
    }

    @keyframes pulse {
      0% { transform: scale(1); }
      50% { transform: scale(1.08); }
      100% { transform: scale(1); }
    }
  </style>
</head>
<body>
  <header>
    <div class="brand">
      <div class="brand-badge">‹</div>
      <div>
        <div class="brand-title">Чат-Бот Университета «Синергия»</div>
        <div class="brand-sub">Единый справочный ассистент для студентов</div>
      </div>
    </div>
    <div class="status-pill">Локальная версия</div>
  </header>

  <div class="chat-wrapper" id="chatWrapper">
    <div class="chat-container" id="chatContainer">
      <div class="welcome-card">
        <h2>Задайте свой вопрос</h2>
        <p>Напишите вопрос текстом или нажмите на микрофон для голосового ввода. Система распознает запрос и подберёт ответ по базе знаний.</p>
        <div class="chips" id="chipsContainer"></div>
      </div>
    </div>
  </div>

  <div class="input-area">
    <div class="input-box">
      <input type="text" id="messageInput" placeholder="Задайте свой вопрос по обучению, расписанию или документам..." autocomplete="off" />
      <button class="icon-btn" id="micBtn" title="Записать голос с микрофона">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor">
          <path d="M12 14c1.66 0 3-1.34 3-3V5c0-1.66-1.34-3-3-3S9 3.34 9 5v6c0 1.66 1.34 3 3 3zm5.91-3c-.49 0-.9.36-.98.85C16.52 14.2 14.47 16 12 16s-4.52-1.8-4.93-4.15c-.08-.49-.49-.85-.98-.85-.61 0-1.09.54-1 1.14.49 3 2.89 5.35 5.91 5.78V20c0 .55.45 1 1 1s1-.45 1-1v-2.08c3.02-.43 5.42-2.78 5.91-5.78.1-.6-.39-1.14-1-1.14z"/>
        </svg>
      </button>
      <button class="icon-btn send-btn" id="sendBtn" title="Отправить">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor">
          <path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z"/>
        </svg>
      </button>
    </div>
  </div>

  <script>
    const chatWrapper = document.getElementById("chatWrapper");
    const chatContainer = document.getElementById("chatContainer");
    const messageInput = document.getElementById("messageInput");
    const sendBtn = document.getElementById("sendBtn");
    const micBtn = document.getElementById("micBtn");
    const chipsContainer = document.getElementById("chipsContainer");

    const sampleQuestions = [
      "Где посмотреть расписание и когда сессия?",
      "Как заказать справку об обучении?",
      "Как оплатить обучение в личном кабинете?",
      "Не могу войти в личный кабинет LMS",
      "Какие документы нужны для перевода?"
    ];

    sampleQuestions.forEach(q => {
      const btn = document.createElement("button");
      btn.className = "chip";
      btn.textContent = q;
      btn.onclick = () => sendText(q);
      chipsContainer.appendChild(btn);
    });

    function appendMessage(role, htmlContent, isVoice = false) {
      const row = document.createElement("div");
      row.className = `msg-row ${role}`;

      const bubble = document.createElement("div");
      bubble.className = "msg-bubble";

      if (isVoice && role === "user") {
        bubble.innerHTML = `<div class="voice-tag">Распознано из речи:</div><div>${htmlContent}</div>`;
      } else {
        bubble.innerHTML = htmlContent;
      }

      row.appendChild(bubble);
      chatContainer.appendChild(row);
      chatWrapper.scrollTop = chatWrapper.scrollHeight;
    }

    function setBusy(busy, placeholderText = null) {
      messageInput.disabled = busy;
      sendBtn.disabled = busy;
      micBtn.disabled = busy;
      if (placeholderText) {
        messageInput.placeholder = placeholderText;
      } else if (!busy) {
        messageInput.placeholder = "Задайте свой вопрос по обучению, расписанию или документам...";
      }
    }

    async function sendText(customText = null) {
      const text = (customText !== null ? customText : messageInput.value).trim();
      if (!text) return;

      messageInput.value = "";
      appendMessage("user", escapeHtml(text));
      setBusy(true, "Анализирую запрос...");

      try {
        const res = await fetch("/api/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ message: text })
        });
        const data = await res.json();
        if (!res.ok) {
          appendMessage("bot", `<b>Ошибка:</b> ${escapeHtml(data.error || "Сбой сервера")}`);
        } else {
          appendMessage("bot", data.reply);
        }
      } catch (err) {
        appendMessage("bot", "<b>Ошибка соединения с локальным сервером.</b>");
      } finally {
        setBusy(false);
        messageInput.focus();
      }
    }

    async function sendAudioBlob(blob, filename = "mic_input.webm") {
      const formData = new FormData();
      formData.append("audio", blob, filename);

      setBusy(true, "Распознаю речь...");
      try {
        const res = await fetch("/api/voice", {
          method: "POST",
          body: formData
        });
        const data = await res.json();
        if (!res.ok) {
          appendMessage("bot", `<b>Ошибка распознавания:</b> ${escapeHtml(data.error || "Не удалось обработать аудио")}`);
        } else {
          appendMessage("user", escapeHtml(data.recognized_text), true);
          appendMessage("bot", data.reply);
        }
      } catch (err) {
        appendMessage("bot", "<b>Ошибка при отправке аудиозаписи.</b>");
      } finally {
        setBusy(false);
        messageInput.focus();
      }
    }

    function escapeHtml(str) {
      return str
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;");
    }

    sendBtn.addEventListener("click", () => sendText());
    messageInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter") sendText();
    });

    let mediaRecorder = null;
    let audioChunks = [];
    let isRecording = false;

    micBtn.addEventListener("click", async () => {
      if (!isRecording) {
        try {
          const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
          mediaRecorder = new MediaRecorder(stream);
          audioChunks = [];

          mediaRecorder.ondataavailable = (event) => {
            if (event.data.size > 0) audioChunks.push(event.data);
          };

          mediaRecorder.onstop = () => {
            stream.getTracks().forEach(track => track.stop());
            const audioBlob = new Blob(audioChunks, { type: "audio/webm" });
            sendAudioBlob(audioBlob, "mic_input.webm");
          };

          mediaRecorder.start();
          isRecording = true;
          micBtn.classList.add("recording");
          messageInput.placeholder = "Идёт запись... Нажмите на микрофон ещё раз для отправки";
        } catch (err) {
          messageInput.placeholder = "Нет доступа к микрофону — введите вопрос текстом";
        }
      } else {
        mediaRecorder.stop();
        isRecording = false;
        micBtn.classList.remove("recording");
      }
    });
  </script>
</body>
</html>
"""


@app.route("/")
def index():
    return render_template_string(HTML_TEMPLATE)


@app.route("/api/chat", methods=["POST"])
def api_chat():
    payload = request.get_json(silent=True) or {}
    user_text = (payload.get("message") or "").strip()
    if not user_text:
        return jsonify({"error": "Пустое сообщение"}), 400

    reply = process_and_log(user_text, input_type="text")
    return jsonify({"reply": reply})


@app.route("/api/voice", methods=["POST"])
def api_voice():
    if "audio" not in request.files:
        return jsonify({"error": "Аудиофайл не передан"}), 400

    audio_file = request.files["audio"]
    if not audio_file.filename:
        return jsonify({"error": "Пустое имя файла"}), 400

    temp_dir = Path(config.temp_dir)
    temp_dir.mkdir(parents=True, exist_ok=True)
    suffix = Path(audio_file.filename).suffix or ".webm"
    saved_path = temp_dir / f"upload_{uuid.uuid4().hex}{suffix}"
    audio_file.save(str(saved_path))

    try:
        recognized_text = speech_analyzer.recognize_from_audio(str(saved_path))
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 500
    finally:
        if saved_path.exists():
            saved_path.unlink(missing_ok=True)

    if not recognized_text:
        return jsonify({"error": "Не удалось распознать речь на записи"}), 422

    reply = process_and_log(recognized_text, input_type="voice")
    return jsonify({"recognized_text": recognized_text, "reply": reply})


def open_browser() -> None:
    webbrowser.open("http://127.0.0.1:5000")


if __name__ == "__main__":
    print("Чат-Бот Университета «Синергия» запущен: http://127.0.0.1:5000")
    threading.Timer(1.0, open_browser).start()
    app.run(host="127.0.0.1", port=5000, debug=False)