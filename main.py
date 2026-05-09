import tkinter as tk
from tkinter import scrolledtext
import threading
import json
import urllib.request
import urllib.error
import sounddevice as sd
import numpy as np
import wave
import io
import base64
import os

# --- CONFIG ---
GEMINI_API_KEY = ""  # Buraya API key'ini gir
GEMINI_MODEL   = "gemini-1.5-flash"
SAMPLE_RATE    = 16000
CHANNELS       = 1
DTYPE          = "int16"

# --- COLORS (Winlator uyumlu sadeleşmiş palet) ---
BG = "#0a0a0f"
BG2 = "#12121a"
ACCENT = "#7c3aed"
TEXT = "#e2e8f0"
SUCCESS = "#10b981"
DANGER = "#ef4444"

class GeminiWinlatorApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("GEMINI AI - Winlator Edition")
        self.geometry("800x600")
        self.configure(bg=BG)

        self.recording = False
        self.audio_frames = []
        self.stream = None
        self.history = []

        self._build_ui()

    def _build_ui(self):
        # Üst Panel
        top = tk.Frame(self, bg=BG, pady=10)
        top.pack(fill="x")
        
        tk.Label(top, text="GEMINI AI", font=("Arial", 16, "bold"), bg=BG, fg=ACCENT).pack()
        
        # Chat Alanı
        self.chat_box = scrolledtext.ScrolledText(
            self, bg=BG2, fg=TEXT, font=("Arial", 10),
            relief="flat", wrap="word", state="disabled"
        )
        self.chat_box.pack(fill="both", expand=True, padx=10, pady=5)

        # Alt Giriş Paneli
        bottom = tk.Frame(self, bg=BG, pady=10)
        bottom.pack(fill="x", side="bottom")

        self.mic_btn = tk.Button(
            bottom, text="🎤", font=("Arial", 14),
            bg="#2d2d4e", fg=TEXT, width=4,
            command=self._toggle_record
        )
        self.mic_btn.pack(side="left", padx=10)

        self.entry = tk.Entry(bottom, bg=BG2, fg=TEXT, font=("Arial", 12), insertbackground=TEXT)
        self.entry.pack(side="left", fill="x", expand=True, padx=5)
        self.entry.bind("<Return>", lambda e: self._send_text())

        self.send_btn = tk.Button(
            bottom, text="GÖNDER", bg=ACCENT, fg=TEXT,
            command=self._send_text
        )
        self.send_btn.pack(side="right", padx=10)

    def _append(self, role, text, color):
        self.chat_box.configure(state="normal")
        self.chat_box.insert("end", f"\n{role}: ", "bold")
        self.chat_box.insert("end", f"{text}\n")
        self.chat_box.configure(state="disabled")
        self.chat_box.see("end")

    def _send_text(self):
        text = self.entry.get().strip()
        if not text: return
        self.entry.delete(0, "end")
        self._append("SEN", text, TEXT)
        self._query_gemini(text)

    def _toggle_record(self):
        if not self.recording:
            try:
                self.recording = True
                self.audio_frames = []
                self.mic_btn.configure(bg=DANGER, text="⏹")
                
                def callback(indata, frames, time, status):
                    if self.recording:
                        self.audio_frames.append(indata.copy())

                self.stream = sd.InputStream(
                    samplerate=SAMPLE_RATE, channels=CHANNELS, 
                    dtype=DTYPE, callback=callback
                )
                self.stream.start()
            except Exception as e:
                self.recording = False
                self._append("SİSTEM", f"Mikrofon hatası: {e}", DANGER)
        else:
            self.recording = False
            self.mic_btn.configure(bg="#2d2d4e", text="🎤")
            if self.stream:
                self.stream.stop()
                self.stream.close()
            threading.Thread(target=self._process_audio, daemon=True).start()

    def _process_audio(self):
        if not self.audio_frames: return
        
        try:
            audio_data = np.concatenate(self.audio_frames, axis=0)
            buf = io.BytesIO()
            with wave.open(buf, "wb") as wf:
                wf.setnchannels(CHANNELS)
                wf.setsampwidth(2)
                wf.setframerate(SAMPLE_RATE)
                wf.writeframes(audio_data.tobytes())
            
            audio_b64 = base64.b64encode(buf.getvalue()).decode()
            self._query_gemini_audio(audio_b64)
        except Exception as e:
            self.after(0, lambda: self._append("HATA", str(e), DANGER))

    def _query_gemini(self, user_text):
        self.history.append({"role": "user", "parts": [{"text": user_text}]})
        threading.Thread(target=self._api_call, daemon=True).start()

    def _query_gemini_audio(self, b64_data):
        payload = {
            "contents": [{
                "role": "user",
                "parts": [
                    {"inline_data": {"mime_type": "audio/wav", "data": b64_data}},
                    {"text": "Bu sesi Türkçe yanıtla."}
                ]
            }]
        }
        threading.Thread(target=self._api_call, args=(payload,), daemon=True).start()

    def _api_call(self, payload=None):
        if payload is None:
            payload = {
                "contents": self.history,
                "systemInstruction": {"parts": [{"text": "Kısa ve net Türkçe yanıtlar ver."}]}
            }
            
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={GEMINI_API_KEY}"
        
        try:
            req = urllib.request.Request(
                url, data=json.dumps(payload).encode(),
                headers={"Content-Type": "application/json"}, method="POST"
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read())
                reply = data["candidates"][0]["content"]["parts"][0]["text"]
                self.history.append({"role": "model", "parts": [{"text": reply}]})
                self.after(0, lambda: self._append("GEMINI", reply, SUCCESS))
        except Exception as e:
            self.after(0, lambda: self._append("HATA", "Bağlantı sorunu oluştu.", DANGER))

if __name__ == "__main__":
    app = GeminiWinlatorApp()
    app.mainloop()