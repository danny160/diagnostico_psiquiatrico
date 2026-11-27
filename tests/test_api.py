import sys
import os

if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
if sys.stderr and hasattr(sys.stderr, 'reconfigure'):
    try:
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass


# Add src to sys.path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(BASE_DIR, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from fastapi.testclient import TestClient
from api.app import app

client = TestClient(app)

def test_web_frontend_served():
    # 1. Test Root SPA HTML
    response = client.get("/")
    assert response.status_code == 200
    assert "SISTEMA DE ASISTENCIA CLÍNICA PSIQUIÁTRICA" in response.text
    print("✅ GET / (SPA Index HTML): OK", flush=True)

    # 2. Test CSS
    css_res = client.get("/static/css/styles.css")
    assert css_res.status_code == 200
    assert "--bg-general" in css_res.text
    print("✅ GET /static/css/styles.css: OK", flush=True)

    # 3. Test JS
    js_res = client.get("/static/js/app.js")
    assert js_res.status_code == 200
    assert "processSessionPipeline" in js_res.text
    print("✅ GET /static/js/app.js: OK", flush=True)

def test_api_health():
    response = client.get("/api/health")
    assert response.status_code == 200, f"Health check failed: {response.text}"
    data = response.json()
    assert data["status"] == "healthy"
    print("✅ GET /api/health: OK", flush=True)

def test_api_login_admin():
    response = client.post("/api/auth/login", json={
        "identifier": "dannyfernando1012@gmail.com",
        "password": "admin123"
    })
    assert response.status_code == 200, f"Login failed: {response.text}"
    data = response.json()
    assert data["success"] is True
    assert data["user"]["role"] == "SuperAdmin"
    print(f"✅ POST /api/auth/login (Admin: {data['user']['name']}): OK", flush=True)

def test_admin_profile_update():
    res = client.put("/api/users/USR-ADMIN-1/profile", json={
        "name": "Dr. Danny Hernandez",
        "phone": "+57 310 9998877",
        "email": "dannyfernando1012@gmail.com",
        "specialty": "Psiquiatría Clínica y Forense",
        "license": "MP-998877-COL"
    })
    assert res.status_code == 200, f"Admin profile update failed: {res.text}"
    user = res.json()["user"]
    assert user["name"] == "Dr. Danny Hernandez"
    assert user["specialty"] == "Psiquiatría Clínica y Forense"
    assert user["phone"] == "+57 310 9998877"
    print("✅ PUT /api/users/USR-ADMIN-1/profile (Admin can modify all fields): OK", flush=True)

def test_psychiatrist_profile_restrictions():
    # 1. Psychiatrist updates allowed fields (email, phone)
    res = client.put("/api/users/PSI-3216/profile", json={
        "name": "Intento de Cambiar Nombre",
        "document_id": "999999999",
        "email": "david_leonardo@clinica.com",
        "phone": "+57 300 5554433"
    })
    assert res.status_code == 200, f"Psychiatrist update failed: {res.text}"
    user = res.json()["user"]
    # Email and phone SHOULD be updated
    assert user["email"] == "david_leonardo@clinica.com"
    assert user["phone"] == "+57 300 5554433"
    # Official name and document SHOULD BE PROTECTED (NOT changed to 'Intento de Cambiar Nombre')
    assert user["name"] == "David Leonardo"
    assert user["document_id"] != "999999999"
    print("✅ PUT /api/users/PSI-3216/profile (Psychiatrist can only edit email/phone, official fields protected): OK", flush=True)

def test_profile_password_validation():
    # 1. Invalid current password
    res_wrong_curr = client.put("/api/users/PSI-3216/profile", json={
        "current_password": "clave_incorrecta",
        "new_password": "nuevaClave123",
        "confirm_password": "nuevaClave123"
    })
    assert res_wrong_curr.status_code == 400
    assert "incorrecta" in res_wrong_curr.json()["detail"].lower()
    print("✅ Password validation (Rejects incorrect current password): OK", flush=True)

    # 2. Mismatched new passwords
    res_mismatch = client.put("/api/users/PSI-3216/profile", json={
        "current_password": "123456789",
        "new_password": "nuevaClave123",
        "confirm_password": "otraClaveDiferente"
    })
    assert res_mismatch.status_code == 400
    assert "no coinciden" in res_mismatch.json()["detail"].lower()
    print("✅ Password validation (Rejects mismatched new passwords): OK", flush=True)

    # 3. Successful password change
    res_success = client.put("/api/users/PSI-3216/profile", json={
        "current_password": "123456789",
        "new_password": "nuevaClave987*",
        "confirm_password": "nuevaClave987*"
    })
    assert res_success.status_code == 200
    print("✅ Password validation (Accepts valid current password and matching new passwords): OK", flush=True)

    # Restore original password for test repeatability
    client.put("/api/users/PSI-3216/password", json={
        "new_password": "123456789",
        "require_password_change": False
    })

def test_api_dashboard_stats():
    response = client.get("/api/dashboard/stats")
    assert response.status_code == 200
    data = response.json()
    assert "total_patients" in data
    assert "total_sessions" in data
    print(f"✅ GET /api/dashboard/stats ({data}): OK", flush=True)

def test_api_get_patients():
    response = client.get("/api/patients")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    print(f"✅ GET /api/patients (Total {len(data)} pacientes): OK", flush=True)

def test_api_get_psychiatrists():
    response = client.get("/api/psychiatrists")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    print(f"✅ GET /api/psychiatrists (Total {len(data)} psiquiatras): OK", flush=True)

def test_api_process_session():
    sample_wav = os.path.join(BASE_DIR, "data", "pacientes", "PAC_1098765432", "audio_sesion_20261015_120217.wav")
    if not os.path.exists(sample_wav):
        print("⚠️ No se encontró audio de prueba, omitiendo prueba multimodal.", flush=True)
        return

    import json
    metadata = {
        "patient_id": "PAC-1098765432",
        "patient_name": "Paciente de Prueba",
        "document_id": "1098765432",
        "psychiatrist_id": "USR-ADMIN-1",
        "psychiatrist_name": "Dr. Danny Hernandez",
        "duration_seconds": 15,
        "facial_analysis": {
            "neutral": "75.0%",
            "happy": "5.0%",
            "sad": "10.0%",
            "anxious": "10.0%",
            "total_frames": 120
        }
    }

    print("Iniciando prueba de procesamiento multimodal end-to-end...", flush=True)
    with open(sample_wav, "rb") as f:
        response = client.post(
            "/api/analysis/process-session",
            files={"audio": ("sample.wav", f, "audio/wav")},
            data={"metadata": json.dumps(metadata)}
        )

    assert response.status_code == 200, f"Process session failed: {response.text}"
    res = response.json()
    assert res["success"] is True
    session = res["session"]
    assert "fusion_results" in session
    assert "acoustic_analysis" in session
    assert "nlp_analysis" in session
    fusion = session["fusion_results"]
    print(f"✅ POST /api/analysis/process-session completado con éxito:", flush=True)
    print(f"   - Diagnóstico: {fusion.get('diagnostic_label')}", flush=True)
    print(f"   - Depresión: {fusion.get('dep_prob')}, Ansiedad: {fusion.get('anx_prob')}, Afecto Plano: {fusion.get('flat_index')}", flush=True)
    print(f"   - F0 Acústico: {session['acoustic_analysis'].get('f0_mean')}", flush=True)

def test_api_process_video_session():
    sample_wav = os.path.join(BASE_DIR, "data", "pacientes", "PAC_1098765432", "audio_sesion_20261015_120217.wav")
    sample_mp4 = os.path.join(BASE_DIR, "data", "pacientes", "PAC_1098765432", "video_sesion_20261015_120217.mp4")
    if not os.path.exists(sample_wav) or not os.path.exists(sample_mp4):
        print("⚠️ No se encontró video de prueba, omitiendo prueba de video.", flush=True)
        return

    import json
    metadata = {
        "patient_id": "PAC-1098765432",
        "patient_name": "Paciente de Prueba con Video",
        "document_id": "1098765432",
        "psychiatrist_id": "USR-ADMIN-1",
        "psychiatrist_name": "Dr. Danny Hernandez",
        "duration_seconds": 15
    }

    print("\nIniciando prueba de procesamiento multimodal CON VIDEO Y MEDIAPIPE...", flush=True)
    with open(sample_wav, "rb") as f_audio, open(sample_mp4, "rb") as f_video:
        response = client.post(
            "/api/analysis/process-session",
            files={
                "audio": ("sample.wav", f_audio, "audio/wav"),
                "video": ("sample.mp4", f_video, "video/mp4")
            },
            data={"metadata": json.dumps(metadata)}
        )

    assert response.status_code == 200, f"Process session with video failed: {response.text}"
    res = response.json()
    assert res["success"] is True
    session = res["session"]
    session_id = session["session_id"]
    facial = session.get("facial_analysis", {})
    print(f"✅ Procesamiento con Video completado (ID: {session_id}):", flush=True)
    print(f"   - Facial Frames analizados: {facial.get('total_frames')}", flush=True)
    print(f"   - Emociones: Neutral={facial.get('neutral')}, Tristeza={facial.get('sad')}, Ansiedad={facial.get('anxious')}, Sonrisa={facial.get('happy')}", flush=True)
    assert facial.get("total_frames", 0) > 0, "No se analizaron frames del video con MediaPipe"

    # Test Media Streaming for this session
    video_res = client.get(f"/api/media/video/{session_id}", headers={"Range": "bytes=0-1024"})
    assert video_res.status_code in (200, 206), f"Streaming video failed: {video_res.status_code}"
    assert "video" in video_res.headers.get("content-type", "")
    print(f"✅ GET /api/media/video/{session_id} streaming OK (Status {video_res.status_code}, Type {video_res.headers.get('content-type')})", flush=True)

    audio_res = client.get(f"/api/media/audio/{session_id}", headers={"Range": "bytes=0-1024"})
    assert audio_res.status_code in (200, 206), f"Streaming audio failed: {audio_res.status_code}"
    assert "audio" in audio_res.headers.get("content-type", "")
    print(f"✅ GET /api/media/audio/{session_id} streaming OK (Status {audio_res.status_code}, Type {audio_res.headers.get('content-type')})", flush=True)


def test_nlp_and_swap_roles():
    print("\nIniciando pruebas de Marcadores Clínicos NLP e Intercambio de Roles...", flush=True)
    from nlp.text_analyzer import TextAnalyzer
    from data.db_manager import db

    # 1. Direct TextAnalyzer validation
    test_phrase = "Me siento deprimido, sin ganas de vivir y con mucha ansiedad por las noches."
    res = TextAnalyzer.analyze_text(test_phrase)
    assert res["counts"]["depresion"] >= 1, f"Fallo detección de depresión: {res['counts']}"
    assert res["counts"]["ansiedad"] >= 1, f"Fallo detección de ansiedad: {res['counts']}"
    assert "<span" in res["html_text"], "No se resaltaron visualmente los marcadores"
    print("✅ TextAnalyzer detección de depresión y ansiedad: OK", flush=True)

    # 2. Swap roles on an existing session
    sessions = db.get_all_sessions()
    target_session = next((s for s in sessions if s.get("dialogue") and len(s.get("dialogue")) > 0), None)
    if target_session:
        s_id = target_session["session_id"]
        orig_first_speaker = target_session["dialogue"][0]["speaker"]

        swap_res = client.post(f"/api/sessions/{s_id}/swap-roles")
        assert swap_res.status_code == 200, f"Error en swap-roles: {swap_res.text}"
        swapped_session = swap_res.json()["session"]
        new_first_speaker = swapped_session["dialogue"][0]["speaker"]
        assert new_first_speaker != orig_first_speaker, "El rol no se invirtió correctamente"
        assert "nlp_analysis" in swapped_session, "Falta nlp_analysis tras invertir roles"
        assert "fusion_results" in swapped_session, "Falta fusion_results tras invertir roles"
        print(f"✅ POST /api/sessions/{s_id}/swap-roles: OK ({orig_first_speaker} -> {new_first_speaker})", flush=True)

        # Invert back to restore state
        client.post(f"/api/sessions/{s_id}/swap-roles")

        # 3. Test reanalyze endpoint
        re_res = client.post(f"/api/sessions/{s_id}/reanalyze")
        assert re_res.status_code == 200, f"Error en reanalyze: {re_res.text}"
        re_session = re_res.json()["session"]
        assert "nlp_analysis" in re_session
        assert "fusion_results" in re_session
        assert "dimensions" in re_session["fusion_results"]
        print(f"✅ POST /api/sessions/{s_id}/reanalyze: OK (Incluye dimensiones multimodales)", flush=True)


def test_multidimensional_psychiatric_diagnostics():
    print("\nIniciando pruebas de las 10 Dimensiones Clínicas y Fusión Diagnóstica...", flush=True)
    from nlp.text_analyzer import TextAnalyzer
    from fusion.classifier import DiagnosticFusion

    # 1. Test full NLP coverage across all 10 psychiatric dimensions
    samples = {
        "depresion": "Siento una tristeza persistente, anhedonia, culpa y disminución de energía.",
        "ansiedad": "Tengo mucha ansiedad, nerviosismo, inquietud y taquicardia constante.",
        "estres": "Vivo con estrés crónico, tensión continua, sobrecarga emocional y burnout.",
        "bipolar": "Episodio de manía con mucha energía, no necesito dormir y habla acelerada.",
        "psicoticos": "Escucho voces en mi cabeza y creo que me están vigilando con cámaras ocultas.",
        "suicida": "No vale la pena vivir, tengo pensamientos de muerte y quiero suicidarme.",
        "cognitivo": "Tengo pérdida de memoria, desatención, mente en blanco y me cuesta concentrarme.",
        "sueno": "Sufro de insomnio severo, no puedo dormir y tengo pesadillas todas las noches.",
        "labilidad": "Tengo cambios de humor impredecibles, irritabilidad súbita y llanto repentino.",
        "interpersonal": "Me aíslo de todos, no quiero ver a nadie y tengo problemas con mi pareja."
    }

    for cat_key, text in samples.items():
        res = TextAnalyzer.analyze_text(text)
        assert res["counts"].get(cat_key, 0) >= 1, f"Fallo al detectar dimensión '{cat_key}' en texto: {text}"
        print(f"  ✓ Dimensión detectada: [{cat_key.upper()}] -> {res['counts'].get(cat_key)} coincidencias")

    # 2. Test Multimodal Fusion Calculation for normal/mild session
    mock_mild_session = {
        "session_id": "TEST_MILD",
        "acoustic_analysis": {
            "has_voice": True,
            "f0_mean": "180.5",
            "f0_status": "Normal",
            "speech_rate": "130",
            "speech_rate_status": "Normal",
            "avg_pause": "0.9",
            "avg_pause_status": "Normal",
            "jitter": "0.8",
            "jitter_status": "Normal",
            "shimmer": "1.5",
            "shimmer_status": "Normal"
        },
        "facial_analysis": {
            "total_frames": 100,
            "neutral": "50.0",
            "happy": "30.0",
            "sad": "10.0",
            "anxious": "10.0"
        },
        "nlp_analysis": {
            "counts": {"depresion": 0, "ansiedad": 0, "estres": 0, "bipolar": 0, "psicoticos": 0, "suicida": 0, "cognitivo": 0, "sueno": 0, "labilidad": 0, "interpersonal": 0},
            "summary": "Sesión sin marcadores clínicos relevantes."
        }
    }
    fusion_mild = DiagnosticFusion.process_multimodal_data(mock_mild_session)
    assert "dimensions" in fusion_mild
    assert len(fusion_mild["dimensions"]) == 10
    assert fusion_mild["severity"] == "Bajo"
    assert len(fusion_mild["critical_alerts"]) == 0
    print("✅ Fusión Multimodal: Sesión de bajo riesgo evaluada correctamente.")

    # 3. Test Critical Safety Triggers: Suicidal Ideation & Psychosis
    mock_critical_session = {
        "session_id": "TEST_CRITICAL",
        "acoustic_analysis": {
            "has_voice": True,
            "f0_mean": "150.0",
            "f0_status": "Monótono",
            "speech_rate": "90",
            "speech_rate_status": "Bradilalia",
            "avg_pause": "2.2",
            "avg_pause_status": "Prolongadas",
            "jitter": "1.8",
            "jitter_status": "Elevado",
            "shimmer": "3.2",
            "shimmer_status": "Elevado"
        },
        "facial_analysis": {
            "total_frames": 120,
            "neutral": "65.0",
            "happy": "0.0",
            "sad": "25.0",
            "anxious": "10.0"
        },
        "nlp_analysis": {
            "counts": {
                "depresion": 3,
                "ansiedad": 2,
                "estres": 1,
                "bipolar": 0,
                "psicoticos": 2,
                "suicida": 2,
                "cognitivo": 1,
                "sueno": 2,
                "labilidad": 1,
                "interpersonal": 2
            },
            "summary": "Presencia de ideación autolítica y alucinaciones."
        }
    }
    fusion_crit = DiagnosticFusion.process_multimodal_data(mock_critical_session)
    assert fusion_crit["severity"] == "Crítico", f"Expected Crítico, got {fusion_crit['severity']}"
    assert len(fusion_crit["critical_alerts"]) >= 2, "Debe alertar sobre suicidio y síntomas psicóticos"
    
    # Verify suicidal dimension properties
    sui_dim = fusion_crit["dimensions"]["suicida"]
    assert sui_dim["score"] >= 80.0, f"Puntaje de suicidio debe ser >= 80%, fue {sui_dim['score']}"
    assert sui_dim["level"] == "Crítico"

    # Verify psychotic dimension properties
    psi_dim = fusion_crit["dimensions"]["psicoticos"]
    assert psi_dim["score"] >= 65.0, f"Puntaje de psicosis debe ser >= 65%, fue {psi_dim['score']}"

    # Verify legacy keys are present
    assert "dep_prob" in fusion_crit
    assert "anx_prob" in fusion_crit
    assert "flat_index" in fusion_crit
    assert "conclusion_html" in fusion_crit
    print("✅ Protocolo de Seguridad y Alertas Críticas (Suicida y Psicótico): OK")


if __name__ == "__main__":
    print("Iniciando pruebas automatizadas del Backend API de Psiqui-IA...\n")
    test_web_frontend_served()
    test_api_health()
    test_api_login_admin()
    test_admin_profile_update()
    test_psychiatrist_profile_restrictions()
    test_profile_password_validation()
    test_api_dashboard_stats()
    test_api_get_patients()
    test_api_get_psychiatrists()
    test_nlp_and_swap_roles()
    test_multidimensional_psychiatric_diagnostics()
    test_api_process_session()
    test_api_process_video_session()
    print("\n🎉 ¡Todas las pruebas del pipeline multimodal y gestión de perfiles pasaron al 100%!")

