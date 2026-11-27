import os
import soundfile as sf
import numpy as np
import librosa
from audio.diarizer import SpeakerDiarizer


class Transcriber:
    _cached_model = None

    @classmethod
    def get_model(cls):
        """Loads and caches the Whisper model in memory to avoid reloading every session."""
        if cls._cached_model is None:
            import whisper
            import torch
            device = "cuda" if torch.cuda.is_available() else "cpu"
            print(f"Cargando modelo Whisper ('tiny') en dispositivo: {device}...", flush=True)
            cls._cached_model = whisper.load_model("tiny", device=device)
        return cls._cached_model

    @classmethod
    def preload_model_async(cls):
        """Asynchronously loads the Whisper model in the background at app startup."""
        import threading
        threading.Thread(target=cls.get_model, daemon=True).start()

    @classmethod
    def load_audio_array(cls, filepath):
        """Loads and resamples audio to mono 16kHz float32."""
        if not filepath or not os.path.exists(filepath):
            return None, 16000

        try:
            audio_data, sr = sf.read(filepath)
            if len(audio_data.shape) > 1:
                audio_data = np.mean(audio_data, axis=1)

            if sr != 16000:
                audio_data = librosa.resample(audio_data, orig_sr=sr, target_sr=16000)
                sr = 16000

            return audio_data.astype(np.float32), 16000
        except Exception as load_err:
            print(f"[Whisper Info] Lectura directa con librosa ({load_err})...", flush=True)
            audio_data, sr = librosa.load(filepath, sr=16000)
            return audio_data.astype(np.float32), 16000

    @classmethod
    def transcribe(cls, filepath):
        """
        Transcribes a WAV audio file to text locally using OpenAI Whisper (tiny model).
        Returns actual transcribed text or an honest notification if no speech was detected.
        """
        if not filepath or not os.path.exists(filepath):
            return "Archivo de audio no encontrado para transcripción."

        try:
            model = cls.get_model()
            print(f"Transcribiendo archivo de audio real: {filepath}...", flush=True)
            audio_input, sr = cls.load_audio_array(filepath)
            if audio_input is None:
                audio_input = filepath

            result = model.transcribe(audio_input, language="es", fp16=False)
            text = result.get("text", "").strip()

            if not text:
                print("Whisper: No se detectó diálogo perceptible en la grabación.", flush=True)
                return "No se detectó diálogo perceptible o la voz fue inaudible durante la sesión."

            print(f"Transcripción real completada: '{text}'", flush=True)
            return text

        except ImportError:
            print("[Warning] openai-whisper no está instalado.", flush=True)
            return "No se pudo transcribir: la librería 'openai-whisper' no está instalada."
        except Exception as e:
            print(f"[Error] Falló la transcripción con Whisper: {e}", flush=True)
            return f"No se pudo transcribir el audio debido a un error técnico: {str(e)}"

    @classmethod
    def transcribe_with_diarization(cls, filepath, output_patient_wav=None):
        """
        Transcribes audio with Whisper and separates interlocutors (Psiquiatra vs Paciente)
        using acoustic clustering and conversational heuristics.
        
        Returns a dictionary with:
          - 'dialogue': list of diarized speech turns with timestamp and speaker identity.
          - 'patient_text': strictly patient speech for symptom extraction.
          - 'doctor_text': strictly doctor speech (inquiries, questions).
          - 'full_text': complete concatenated text.
          - 'patient_audio': numpy array of patient-only voice for acoustic analysis.
          - 'patient_audio_path': path to saved patient audio WAV (if output_patient_wav provided).
          - 'turn_stats': turn counts, speaking times, and talk balance percentages.
        """
        if not filepath or not os.path.exists(filepath):
            return {
                "dialogue": [],
                "patient_text": "",
                "doctor_text": "",
                "full_text": "Archivo de audio no encontrado.",
                "patient_audio": np.zeros(16000, dtype=np.float32),
                "patient_audio_path": None,
                "turn_stats": {"doctor_turns": 0, "patient_turns": 0, "doctor_time": 0.0, "patient_time": 0.0, "doctor_pct": 0.0, "patient_pct": 0.0}
            }

        try:
            model = cls.get_model()
            print(f"[Transcriber] Procesando diarización para: {filepath}...", flush=True)
            audio_array, sr = cls.load_audio_array(filepath)
            if audio_array is None:
                audio_array, sr = librosa.load(filepath, sr=16000)

            result = model.transcribe(audio_array, language="es", fp16=False)
            segments = result.get("segments", [])
            full_text = result.get("text", "").strip()

            if not segments:
                print("[Transcriber] No se detectaron segmentos de habla en la grabación.", flush=True)
                return {
                    "dialogue": [],
                    "patient_text": "",
                    "doctor_text": "",
                    "full_text": full_text or "No se detectó diálogo perceptible en la sesión.",
                    "patient_audio": audio_array,
                    "patient_audio_path": None,
                    "turn_stats": {"doctor_turns": 0, "patient_turns": 0, "doctor_time": 0.0, "patient_time": 0.0, "doctor_pct": 0.0, "patient_pct": 0.0}
                }

            # Diarize segments into Psiquiatra vs Paciente
            dialogue = SpeakerDiarizer.diarize_segments(audio_array, sr, segments)

            # Isolate patient voice for acoustic metrics
            patient_audio = SpeakerDiarizer.isolate_patient_audio(audio_array, sr, dialogue, output_wav_path=output_patient_wav)

            # Extract isolated texts
            patient_text, doctor_text, combined_text = SpeakerDiarizer.extract_texts(dialogue)
            if not combined_text:
                combined_text = full_text

            # Compute statistics
            turn_stats = SpeakerDiarizer.compute_turn_stats(dialogue)

            saved_path = output_patient_wav if (output_patient_wav and os.path.exists(output_patient_wav)) else None

            print(f"[Transcriber] Diarización completada: {turn_stats['doctor_turns']} turnos médico, {turn_stats['patient_turns']} turnos paciente.", flush=True)

            return {
                "dialogue": dialogue,
                "patient_text": patient_text,
                "doctor_text": doctor_text,
                "full_text": combined_text,
                "patient_audio": patient_audio,
                "patient_audio_path": saved_path,
                "turn_stats": turn_stats
            }

        except Exception as e:
            print(f"[Transcriber] Falló diarización: {e}. Usando fallback estándar...", flush=True)
            # Safe fallback: standard transcription without diarization
            fallback_text = cls.transcribe(filepath)
            audio_array, _ = cls.load_audio_array(filepath)
            return {
                "dialogue": [{
                    "speaker": "Paciente",
                    "start": 0.0,
                    "end": float(len(audio_array) / 16000) if audio_array is not None else 0.0,
                    "text": fallback_text,
                    "time_str": "00:00 - Sesión"
                }] if fallback_text else [],
                "patient_text": fallback_text,
                "doctor_text": "",
                "full_text": fallback_text,
                "patient_audio": audio_array if audio_array is not None else np.zeros(16000, dtype=np.float32),
                "patient_audio_path": None,
                "turn_stats": {"doctor_turns": 0, "patient_turns": 1, "doctor_time": 0.0, "patient_time": 0.0, "doctor_pct": 0.0, "patient_pct": 100.0}
            }
