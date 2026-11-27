import os
import re
import numpy as np
import librosa
import soundfile as sf
from sklearn.cluster import AgglomerativeClustering
from sklearn.preprocessing import StandardScaler


class SpeakerDiarizer:
    """
    Offline speaker diarization module tailored for clinical psychiatric interviews.
    Separates speech segments into two distinct interlocutors:
      - 'Psiquiatra' (Doctor / Interviewer)
      - 'Paciente' (Patient / Interviewee)
    
    Acoustic features + Conversational linguistic heuristics are fused to identify roles.
    Generates isolated patient speech for unbiased acoustic biomarkers and NLP evaluation.
    """

    DOCTOR_PATTERNS = [
        r"\?", r"¿",
        r"\bcó[ visualm]*mo\b", r"\bcu[aá]ndo\b", r"\bd[oó]nde\b",
        r"\bpor qu[eé]\b", r"\bqu[eé] tal\b", r"\bqu[eé] siente\b", r"\bqu[eé] le pasa\b",
        r"\bsiente\b", r"\bsentido\b", r"\bnota\b", r"\bduerme\b", r"\bdormido\b",
        r"\bmedicamento\b", r"\bmedicaci[oó]n\b", r"\bpastilla\b", r"\bdosis\b",
        r"\busted\b", r"\bcu[eé]nteme\b", r"\bd[ií]game\b", r"\bexpl[ií]queme\b",
        r"\bdesde hace\b", r"\bcada cu[aá]nto\b", r"\bentendido\b", r"\bya veo\b",
        r"\bcomprendo\b", r"\bbuenos d[ií]as\b", r"\bhola\b", r"\bpasa algo\b"
    ]

    PATIENT_PATTERNS = [
        r"\byo\b", r"\bme siento\b", r"\bme da\b", r"\bno puedo\b", r"\bhe estado\b",
        r"\btengo\b", r"\bmi cabeza\b", r"\bmis ganas\b", r"\btriste\b", r"\bllorar\b",
        r"\bllanto\b", r"\bmiedo\b", r"\bangustia\b", r"\bdesesperad[oa]\b", r"\bcansad[oa]\b",
        r"\binsomnio\b", r"\bno s[eé]\b", r"\bsol[oa]\b", r"\bsoledad\b", r"\baislad[oa]\b",
        r"\bp[aá]nico\b", r"\bganas de nada\b", r"\bno quiero\b", r"\bme duele\b",
        r"\bpesadillas\b", r"\bdesesperanza\b", r"\bsin fuerzas\b",
        r"\bdepresi[oó]n\b", r"\bdeprimid[oa]\b", r"\bdepresiv[oa]\b",
        r"\bansiedad\b", r"\bansios[oa]\b", r"\bestr[eé]s\b", r"\bdes[aá]nimo\b",
        r"\bvac[ií][oa]\b", r"\bdesmotivad[oa]\b", r"\bap[aá]tic[oa]\b"
    ]

    @classmethod
    def extract_segment_features(cls, y_seg, sr=16000):
        """
        Extracts 33 acoustic features from an audio segment:
        - 13 MFCCs (mean and std = 26 features)
        - Pitch F0 (mean, median, std = 3 features)
        - Spectral Centroid (mean, std = 2 features)
        - Spectral Rolloff (mean = 1 feature)
        - Zero Crossing Rate (mean = 1 feature)
        """
        if len(y_seg) < int(sr * 0.15):  # Shorter than 150ms
            return np.zeros(33, dtype=np.float32)

        features = []

        # 1. MFCCs (timbre and vocal tract resonance)
        try:
            n_fft = min(2048, len(y_seg))
            hop_length = min(512, n_fft // 4)
            mfcc = librosa.feature.mfcc(y=y_seg, sr=sr, n_mfcc=13, n_fft=n_fft, hop_length=hop_length)
            mfcc_mean = np.mean(mfcc, axis=1)
            mfcc_std = np.std(mfcc, axis=1)
            features.extend(mfcc_mean)
            features.extend(mfcc_std)
        except Exception:
            features.extend([0.0] * 26)

        # 2. Fundamental Frequency (F0 / Pitch)
        try:
            f0 = librosa.yin(y_seg, fmin=60, fmax=400, sr=sr)
            voiced = f0[~np.isnan(f0) & (f0 > 60) & (f0 < 400)]
            if len(voiced) > 2:
                features.append(float(np.mean(voiced)))
                features.append(float(np.median(voiced)))
                features.append(float(np.std(voiced)))
            else:
                features.extend([0.0, 0.0, 0.0])
        except Exception:
            features.extend([0.0, 0.0, 0.0])

        # 3. Spectral Centroid (Voice brightness)
        try:
            sc = librosa.feature.spectral_centroid(y=y_seg, sr=sr, n_fft=n_fft, hop_length=hop_length)
            features.append(float(np.mean(sc)))
            features.append(float(np.std(sc)))
        except Exception:
            features.extend([0.0, 0.0])

        # 4. Spectral Rolloff
        try:
            ro = librosa.feature.spectral_rolloff(y=y_seg, sr=sr, n_fft=n_fft, hop_length=hop_length)
            features.append(float(np.mean(ro)))
        except Exception:
            features.append(0.0)

        # 5. Zero Crossing Rate
        try:
            zcr = librosa.feature.zero_crossing_rate(y_seg, hop_length=hop_length)
            features.append(float(np.mean(zcr)))
        except Exception:
            features.append(0.0)

        feat_arr = np.array(features, dtype=np.float32)
        feat_arr = np.nan_to_num(feat_arr, nan=0.0, posinf=0.0, neginf=0.0)
        return feat_arr

    @classmethod
    def diarize_segments(cls, y, sr, whisper_segments):
        """
        Groups Whisper segments into 'Psiquiatra' and 'Paciente'.
        Returns list of structured dialogue turns.
        """
        if not whisper_segments:
            return []

        # If only 1 segment, determine role by text heuristics
        if len(whisper_segments) == 1:
            seg = whisper_segments[0]
            role = cls._classify_single_segment_text(seg.get("text", ""))
            return [{
                "speaker": role,
                "start": float(seg.get("start", 0.0)),
                "end": float(seg.get("end", 0.0)),
                "text": seg.get("text", "").strip(),
                "time_str": cls.format_time_range(seg.get("start", 0.0), seg.get("end", 0.0))
            }]

        # Extract acoustic feature for each segment
        feature_matrix = []
        valid_indices = []

        for idx, seg in enumerate(whisper_segments):
            start_s = max(0.0, float(seg.get("start", 0.0)))
            end_s = min(len(y) / sr, float(seg.get("end", 0.0)))
            start_idx = int(start_s * sr)
            end_idx = int(end_s * sr)

            if end_idx - start_idx > int(sr * 0.1):  # At least 100ms
                y_seg = y[start_idx:end_idx]
            else:
                y_seg = np.zeros(int(sr * 0.1), dtype=np.float32)

            feat = cls.extract_segment_features(y_seg, sr)
            feature_matrix.append(feat)
            valid_indices.append(idx)

        feature_matrix = np.array(feature_matrix, dtype=np.float32)

        # Cluster segments into 2 speakers (Psiquiatra vs Paciente)
        cluster_labels = [0] * len(whisper_segments)
        try:
            if len(feature_matrix) >= 2:
                scaler = StandardScaler()
                feats_scaled = scaler.fit_transform(feature_matrix)
                clustering = AgglomerativeClustering(n_clusters=2, metric="cosine", linkage="average")
                cluster_labels = clustering.fit_predict(feats_scaled)
            else:
                cluster_labels = [0] * len(whisper_segments)
        except Exception as cluster_err:
            print(f"[SpeakerDiarizer] Cluster fallback (euclidean): {cluster_err}", flush=True)
            try:
                scaler = StandardScaler()
                feats_scaled = scaler.fit_transform(feature_matrix)
                clustering = AgglomerativeClustering(n_clusters=2, metric="euclidean", linkage="ward")
                cluster_labels = clustering.fit_predict(feats_scaled)
            except Exception:
                # If clustering still fails, alternate or classify purely by text
                cluster_labels = [0 if i % 2 == 0 else 1 for i in range(len(whisper_segments))]

        # Determine which cluster is 'Psiquiatra' and which is 'Paciente'
        role_map = cls._map_clusters_to_roles(whisper_segments, cluster_labels)

        dialogue = []
        for idx, seg in enumerate(whisper_segments):
            c_label = cluster_labels[idx]
            role = role_map.get(c_label, "Paciente")
            start_t = float(seg.get("start", 0.0))
            end_t = float(seg.get("end", 0.0))
            dialogue.append({
                "speaker": role,
                "start": start_t,
                "end": end_t,
                "text": seg.get("text", "").strip(),
                "time_str": cls.format_time_range(start_t, end_t)
            })

        return dialogue

    @classmethod
    def _map_clusters_to_roles(cls, segments, labels):
        """
        Determines which cluster (0 or 1) corresponds to 'Psiquiatra' and 'Paciente'
        using semantic, interrogative, and turn-taking evidence.
        """
        scores = {0: {"doc": 0.0, "pat": 0.0, "count": 0, "questions": 0},
                  1: {"doc": 0.0, "pat": 0.0, "count": 0, "questions": 0}}

        for idx, seg in enumerate(segments):
            lbl = labels[idx]
            text = seg.get("text", "").lower()
            scores[lbl]["count"] += 1

            # Interrogative presence (strongest doctor signature)
            if "?" in text or "¿" in text:
                scores[lbl]["questions"] += 1
                scores[lbl]["doc"] += 3.5

            for pat in cls.DOCTOR_PATTERNS:
                if re.search(pat, text, re.IGNORECASE):
                    scores[lbl]["doc"] += 2.0

            for pat in cls.PATIENT_PATTERNS:
                if re.search(pat, text, re.IGNORECASE):
                    scores[lbl]["pat"] += 2.0

        # Doctor opening bias: first segment is usually the interviewer, unless it has clear patient symptoms
        if len(segments) > 0 and len(labels) > 0:
            first_text = segments[0].get("text", "").lower()
            has_pat = any(re.search(pat, first_text, re.IGNORECASE) for pat in cls.PATIENT_PATTERNS)
            if not has_pat:
                scores[labels[0]]["doc"] += 2.5

        # Calculate net doctor inclination for each cluster
        net0 = scores[0]["doc"] - scores[0]["pat"]
        net1 = scores[1]["doc"] - scores[1]["pat"]

        # Question ratio
        q_ratio0 = scores[0]["questions"] / max(1, scores[0]["count"])
        q_ratio1 = scores[1]["questions"] / max(1, scores[1]["count"])
        net0 += q_ratio0 * 5.0
        net1 += q_ratio1 * 5.0

        if net0 >= net1:
            return {0: "Psiquiatra", 1: "Paciente"}
        else:
            return {1: "Psiquiatra", 0: "Paciente"}

    @classmethod
    def _classify_single_segment_text(cls, text):
        """Classifies a lone segment when only one interlocutor spoke."""
        text_lower = text.lower()
        doc_score = 0
        pat_score = 0
        if "?" in text_lower or "¿" in text_lower:
            doc_score += 4
        for pat in cls.DOCTOR_PATTERNS:
            if re.search(pat, text_lower, re.IGNORECASE):
                doc_score += 2
        for pat in cls.PATIENT_PATTERNS:
            if re.search(pat, text_lower, re.IGNORECASE):
                pat_score += 2

        return "Psiquiatra" if doc_score > pat_score else "Paciente"

    @classmethod
    def isolate_patient_audio(cls, y, sr, dialogue, output_wav_path=None):
        """
        Concatenates strictly the audio frames where speaker == 'Paciente'.
        If no patient turns are found, returns the original audio as safe fallback.
        Optionally saves the isolated patient audio to output_wav_path.
        """
        if not dialogue:
            return y

        patient_slices = []
        silence_padding = np.zeros(int(sr * 0.15), dtype=y.dtype)  # 150ms gentle pause

        for turn in dialogue:
            if turn.get("speaker") == "Paciente":
                start_sample = int(turn.get("start", 0.0) * sr)
                end_sample = min(len(y), int(turn.get("end", 0.0) * sr))
                if end_sample > start_sample:
                    patient_slices.append(y[start_sample:end_sample])
                    patient_slices.append(silence_padding)

        if not patient_slices:
            print("[SpeakerDiarizer] No se aislaron turnos del paciente; usando pista completa.", flush=True)
            return y

        y_patient = np.concatenate(patient_slices)

        if output_wav_path:
            try:
                os.makedirs(os.path.dirname(os.path.abspath(output_wav_path)), exist_ok=True)
                sf.write(output_wav_path, y_patient, sr)
                print(f"[SpeakerDiarizer] Audio aislado del paciente guardado en: {output_wav_path}", flush=True)
            except Exception as e:
                print(f"[SpeakerDiarizer] Error al guardar audio del paciente: {e}", flush=True)

        return y_patient

    @classmethod
    def extract_texts(cls, dialogue):
        """
        Returns (patient_text, doctor_text, full_text).
        """
        patient_parts = []
        doctor_parts = []
        full_parts = []

        for turn in dialogue:
            txt = turn.get("text", "").strip()
            if not txt:
                continue
            full_parts.append(txt)
            if turn.get("speaker") == "Paciente":
                patient_parts.append(txt)
            else:
                doctor_parts.append(txt)

        patient_text = " ".join(patient_parts)
        doctor_text = " ".join(doctor_parts)
        full_text = " ".join(full_parts)

        return patient_text, doctor_text, full_text

    @classmethod
    def compute_turn_stats(cls, dialogue):
        """
        Computes conversational dynamics: turn counts, speaking times, and talk percentages.
        """
        doc_time = 0.0
        pat_time = 0.0
        doc_turns = 0
        pat_turns = 0

        for turn in dialogue:
            dur = max(0.0, turn.get("end", 0.0) - turn.get("start", 0.0))
            if turn.get("speaker") == "Psiquiatra":
                doc_turns += 1
                doc_time += dur
            else:
                pat_turns += 1
                pat_time += dur

        total_time = doc_time + pat_time
        doc_pct = round((doc_time / total_time) * 100, 1) if total_time > 0 else 0.0
        pat_pct = round((pat_time / total_time) * 100, 1) if total_time > 0 else 0.0

        return {
            "doctor_turns": doc_turns,
            "patient_turns": pat_turns,
            "doctor_time": round(doc_time, 1),
            "patient_time": round(pat_time, 1),
            "doctor_pct": doc_pct,
            "patient_pct": pat_pct
        }

    @staticmethod
    def format_time_range(start_s, end_s):
        """Formats seconds into MM:SS - MM:SS string."""
        def to_mmss(s):
            m = int(s) // 60
            sec = int(s) % 60
            return f"{m:02d}:{sec:02d}"

        return f"{to_mmss(start_s)} - {to_mmss(end_s)}"
