from pathlib import Path
from typing import Optional
import speech_recognition as sr
from pydub import AudioSegment

class SpeechAnalyzer:
    def __init__(self, temp_dir: str, language: str = "ru-RU"):
        self.temp_dir = Path(temp_dir)
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        self.language = language
        self.recognizer = sr.Recognizer()

    def convert_audio_to_wav(self, audio_path: str) -> str:
        source_file = Path(audio_path)
        wav_file = self.temp_dir / f"{source_file.stem}.wav"
        audio = AudioSegment.from_file(source_file)
        audio = audio.set_channels(1).set_frame_rate(16000)
        audio.export(wav_file, format="wav")
        return str(wav_file)

    def recognize_from_audio(self, audio_path: str) -> Optional[str]:
        source_file = Path(audio_path)
        wav_file: Optional[Path] = None
        try:
            wav_file = Path(self.convert_audio_to_wav(str(source_file)))
            with sr.AudioFile(str(wav_file)) as source:
                self.recognizer.adjust_for_ambient_noise(source, duration=0.2)
                audio_data = self.recognizer.record(source)

            text = self.recognizer.recognize_google(audio_data, language=self.language)
            return text.strip() if text else None
        except sr.UnknownValueError:
            return None
        except sr.RequestError as exc:
            raise RuntimeError(f"Ошибка сервиса распознавания речи: {exc}") from exc
        finally:
            source_file.unlink(missing_ok=True)
            if wav_file is not None:
                wav_file.unlink(missing_ok=True)