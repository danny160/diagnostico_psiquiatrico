import sys
import os
import numpy as np

sys.path.append(os.path.abspath("src"))

from audio.diarizer import SpeakerDiarizer
from nlp.text_analyzer import TextAnalyzer
from audio.analyzer import AudioAnalyzer
from fusion.classifier import DiagnosticFusion


def test_segment_feature_extraction():
    sr = 16000
    # 1 second test tone
    t = np.linspace(0, 1.0, sr, endpoint=False)
    y_test = (0.5 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)

    feat = SpeakerDiarizer.extract_segment_features(y_test, sr=sr)
    assert isinstance(feat, np.ndarray), "Features must be a numpy array"
    assert feat.shape == (33,), f"Feature dimension should be 33, got {feat.shape}"
    assert not np.isnan(feat).any(), "Features should not contain NaNs"
    print("[OK] test_segment_feature_extraction PASSED")


def test_diarization_clustering_and_role_assignment():
    sr = 16000
    duration_seg = 2.0
    t = np.linspace(0, duration_seg, int(sr * duration_seg), endpoint=False)

    # Doctor voice: Higher pitch tone 250Hz, questions
    y_doc = (0.4 * np.sin(2 * np.pi * 250 * t)).astype(np.float32)
    # Patient voice: Lower pitch tone 120Hz, symptoms
    y_pat = (0.4 * np.sin(2 * np.pi * 120 * t)).astype(np.float32)

    y_full = np.concatenate([y_doc, y_pat, y_doc, y_pat])

    segments = [
        {"start": 0.0, "end": 2.0, "text": "Buenos días, ¿cómo se ha sentido esta última semana?"},
        {"start": 2.0, "end": 4.0, "text": "La verdad me siento muy triste, sin fuerzas para levantarme."},
        {"start": 4.0, "end": 6.0, "text": "¿Ha podido dormir bien o tiene insomnio?"},
        {"start": 6.0, "end": 8.0, "text": "Tengo mucho miedo y desesperación, no puedo dormir nada."}
    ]

    dialogue = SpeakerDiarizer.diarize_segments(y_full, sr, segments)
    assert len(dialogue) == 4, f"Expected 4 dialogue turns, got {len(dialogue)}"

    # Check that segments were classified into 2 distinct interlocutors
    speakers = [d["speaker"] for d in dialogue]
    assert "Psiquiatra" in speakers, "Psiquiatra should be identified"
    assert "Paciente" in speakers, "Paciente should be identified"

    # Turn 0 had '¿cómo se ha sentido?' -> Doctor
    assert dialogue[0]["speaker"] == "Psiquiatra", f"Expected Psiquiatra, got {dialogue[0]['speaker']}"
    # Turn 1 had 'me siento muy triste' -> Paciente
    assert dialogue[1]["speaker"] == "Paciente", f"Expected Paciente, got {dialogue[1]['speaker']}"

    # Isolate patient audio
    y_isolated = SpeakerDiarizer.isolate_patient_audio(y_full, sr, dialogue)
    assert len(y_isolated) > 0, "Isolated patient audio should not be empty"

    stats = SpeakerDiarizer.compute_turn_stats(dialogue)
    assert stats["doctor_turns"] == 2
    assert stats["patient_turns"] == 2
    assert stats["doctor_pct"] > 0
    assert stats["patient_pct"] > 0

    print("[OK] test_diarization_clustering_and_role_assignment PASSED")


def test_patient_only_symptom_attribution():
    # If a doctor asks questions with depression/anxiety words, they must NOT count toward patient symptom markers!
    dialogue = [
        {"speaker": "Psiquiatra", "start": 0.0, "end": 2.5, "text": "¿Ha tenido tristeza o ganas de llorar últimamente?", "time_str": "00:00 - 00:02"},
        {"speaker": "Paciente", "start": 2.5, "end": 5.0, "text": "No, realmente me siento bien y tranquilo.", "time_str": "00:02 - 00:05"},
    ]

    # Doctor said 'tristeza', 'llorar', but Patient said 'bien y tranquilo'
    nlp_res = TextAnalyzer.analyze_dialogue(dialogue)
    counts = nlp_res["counts"]

    assert counts["depresion"] == 0, f"Doctor inquiry words should NOT count toward patient depression, got {counts['depresion']}"
    assert counts["ansiedad"] == 0, "No anxiety markers should be attributed to patient"
    assert "Psiquiatra" in nlp_res["html_text"]
    assert "Paciente" in nlp_res["html_text"]

    # Now test when Patient mentions symptoms
    dialogue_symptoms = [
        {"speaker": "Psiquiatra", "start": 0.0, "end": 2.0, "text": "¿Cómo ha estado?", "time_str": "00:00 - 00:02"},
        {"speaker": "Paciente", "start": 2.0, "end": 5.0, "text": "Tengo mucho miedo, angustia y me siento muy solo.", "time_str": "00:02 - 00:05"}
    ]
    nlp_symp = TextAnalyzer.analyze_dialogue(dialogue_symptoms)
    symp_counts = nlp_symp["counts"]
    assert symp_counts["ansiedad"] >= 2, f"Expected at least 2 anxiety markers, got {symp_counts['ansiedad']}"
    assert symp_counts["aislamiento"] >= 1, f"Expected at least 1 isolation marker, got {symp_counts['aislamiento']}"

    print("[OK] test_patient_only_symptom_attribution PASSED")


def test_audio_analyzer_numpy_support():
    sr = 16000
    t = np.linspace(0, 2.0, sr * 2, endpoint=False)
    y_audio = (0.3 * np.sin(2 * np.pi * 180 * t)).astype(np.float32)

    results = AudioAnalyzer.analyze_audio(y_audio)
    assert isinstance(results, dict)
    assert "f0_mean" in results
    assert "jitter" in results
    assert "shimmer" in results
    assert "speech_rate" in results
    assert results["has_voice"] is True
    print("[OK] test_audio_analyzer_numpy_support PASSED")


if __name__ == "__main__":
    test_segment_feature_extraction()
    test_diarization_clustering_and_role_assignment()
    test_patient_only_symptom_attribution()
    test_audio_analyzer_numpy_support()
    print("\n>>> ALL SPEAKER DIARIZATION TESTS PASSED SUCCESSFULLY! <<<")
