import numpy as np
import librosa
import soundfile as sf

class AudioAnalyzer:
    @staticmethod
    def analyze_audio(filepath):
        """
        Analyzes a WAV audio file to extract actual acoustic psychiatric features:
        - F0 (Tono fundamental) promedio y estabilidad.
        - Tasa de habla (estimación de palabras por minuto).
        - Duración media de pausas (silencios).
        - Jitter (inestabilidad de frecuencia).
        - Shimmer (inestabilidad de amplitud).
        """
        try:
            # 1. Load Audio File or use numpy array directly
            if isinstance(filepath, np.ndarray):
                y = filepath
                sr = 16000
            else:
                y, sr = librosa.load(filepath, sr=16000)
            duration = float(librosa.get_duration(y=y, sr=sr))
            
            if duration < 0.8:
                return AudioAnalyzer._get_empty_results("Grabación demasiado breve")

            # 2. Extract Fundamental Frequency (F0 / Pitch) using YIN
            f0 = librosa.yin(y, fmin=60, fmax=400, sr=sr)
            
            # RMS energy to mask silent frames
            rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=512)[0]
            
            min_len = min(len(rms), len(f0))
            rms = rms[:min_len]
            f0 = f0[:min_len]
            
            # Voiced frames: energy above threshold and valid F0 values
            voiced_mask = (rms > 0.01) & (~np.isnan(f0)) & (f0 > 60) & (f0 < 400)
            voiced_f0 = f0[voiced_mask]
            
            has_voice = len(voiced_f0) > 10

            if has_voice:
                f0_mean = float(np.mean(voiced_f0))
                f0_std = float(np.std(voiced_f0))
                
                diffs_f0 = np.abs(np.diff(voiced_f0))
                jitter = float(np.mean(diffs_f0) / f0_mean * 100.0) if f0_mean > 0 else 0.0
            else:
                f0_mean = 0.0
                f0_std = 0.0
                jitter = 0.0

            # 3. Speech Rate (Onsets detection as syllable proxies)
            onset_frames = librosa.onset.onset_detect(y=y, sr=sr, hop_length=512)
            syllables_count = len(onset_frames)
            
            estimated_words = syllables_count / 1.4
            duration_mins = duration / 60.0
            speech_rate = int(estimated_words / duration_mins) if duration_mins > 0 else 0

            # 4. Pauses and Silences
            non_silent_intervals = librosa.effects.split(y, top_db=25, frame_length=2048, hop_length=512)
            
            pauses_durations = []
            if len(non_silent_intervals) > 1:
                for i in range(len(non_silent_intervals) - 1):
                    gap_samples = non_silent_intervals[i+1][0] - non_silent_intervals[i][1]
                    gap_seconds = gap_samples / sr
                    if gap_seconds > 0.5:
                        pauses_durations.append(gap_seconds)
            
            avg_pause_duration = float(np.mean(pauses_durations)) if len(pauses_durations) > 0 else 0.0

            # 5. Shimmer (local)
            voiced_rms = rms[voiced_mask]
            if len(voiced_rms) > 10:
                rms_mean = np.mean(voiced_rms)
                diffs_rms = np.abs(np.diff(voiced_rms))
                shimmer = float(np.mean(diffs_rms) / rms_mean * 10.0) if rms_mean > 0 else 0.0
            else:
                shimmer = 0.0

            # Real status evaluation
            if not has_voice:
                status_f0 = "Sin voz audible"
                status_rate = "Sin habla registrada"
                status_pauses = "Sesión en silencio"
            else:
                status_f0 = "Normal"
                if f0_mean < 95:
                    status_f0 = "Tono Grave / Bajo"
                elif f0_mean > 240:
                    status_f0 = "Tono Agudo / Elevado"
                elif f0_std < 6.0 and len(voiced_f0) > 30:
                    status_f0 = "Monótono (Afecto Plano)"

                status_rate = "Normal"
                if speech_rate < 100:
                    status_rate = "Bradilalia (Muy Lento)"
                elif speech_rate < 125:
                    status_rate = "Ritmo Pausado"
                elif speech_rate > 175:
                    status_rate = "Taquilalia (Acelerado)"

                status_pauses = "Normal"
                if avg_pause_duration > 1.8:
                    status_pauses = "Pausas Prolongadas"

            return {
                "f0_mean": f"{f0_mean:.1f} Hz" if has_voice else "No detectado",
                "f0_status": status_f0,
                "jitter": f"{jitter:.2f}%" if has_voice else "0.0%",
                "jitter_status": ("Elevado" if jitter > 1.5 else "Normal") if has_voice else "N/A",
                "speech_rate": f"{speech_rate} palabras/min" if has_voice else "0 palabras/min",
                "speech_rate_status": status_rate,
                "avg_pause": f"{avg_pause_duration:.1f} segundos",
                "avg_pause_status": status_pauses,
                "shimmer": f"{shimmer:.2f} dB" if has_voice else "0.0 dB",
                "shimmer_status": ("Elevado" if shimmer > 2.5 else "Normal") if has_voice else "N/A",
                "duration": duration,
                "has_voice": has_voice
            }

        except Exception as e:
            print(f"Error in acoustic analysis: {e}", flush=True)
            return AudioAnalyzer._get_empty_results(str(e))

    @staticmethod
    def _get_empty_results(error_msg):
        return {
            "f0_mean": "No disponible",
            "f0_status": f"Info: {error_msg}",
            "jitter": "N/A",
            "jitter_status": "N/A",
            "speech_rate": "0 palabras/min",
            "speech_rate_status": "Sin datos",
            "avg_pause": "0.0 segundos",
            "avg_pause_status": "N/A",
            "shimmer": "N/A",
            "shimmer_status": "N/A",
            "duration": 0,
            "has_voice": False
        }
