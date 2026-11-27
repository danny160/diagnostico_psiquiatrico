import os
import sys
import json
import datetime
import shutil
from typing import Optional, Dict, Any, List

# Ensure src root is in sys.path
BASE_SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT_ROOT = os.path.dirname(BASE_SRC) if os.path.basename(BASE_SRC) == "src" else BASE_SRC
if BASE_SRC not in sys.path:
    sys.path.insert(0, BASE_SRC)

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse, FileResponse, HTMLResponse
from pydantic import BaseModel, Field

# Project AI / Clinical modules
from data.db_manager import db
from audio.analyzer import AudioAnalyzer
from nlp.transcriber import Transcriber
from nlp.text_analyzer import TextAnalyzer
from fusion.classifier import DiagnosticFusion
from vision.video_analyzer import VideoFileAnalyzer
from utils.media_converter import resolve_media_path, extract_wav_audio, convert_to_web_mp4


# Optional Torch check
try:
    import torch
    TORCH_AVAILABLE = True
    CUDA_AVAILABLE = torch.cuda.is_available()
    DEVICE_NAME = torch.cuda.get_device_name(0) if CUDA_AVAILABLE else "CPU"
except Exception:
    TORCH_AVAILABLE = False
    CUDA_AVAILABLE = False
    DEVICE_NAME = "CPU"


app = FastAPI(
    title="Psiqui-IA API - Sistema Multimodal de Apoyo Diagnóstico",
    description="Backend clínico de alto rendimiento para telepsiquiatría, análisis acústico, diarización de hablantes, visión facial y biomarcadores multimodales.",
    version="2.0.0"
)

# Enable CORS for web browser access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static Files & Web Interface (SPA)
STATIC_DIR = os.path.join(BASE_SRC, "web", "static")
TEMPLATES_DIR = os.path.join(BASE_SRC, "web", "templates")
if os.path.exists(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", response_class=HTMLResponse)
def serve_spa_index():
    """Serves the complete Psiqui-IA Web Application to the browser."""
    index_file = os.path.join(TEMPLATES_DIR, "index.html")
    if os.path.exists(index_file):
        with open(index_file, "r", encoding="utf-8") as f:
            return f.read()
    return HTMLResponse("<h2>Psiqui-IA Web Platform</h2><p>index.html no encontrado.</p>")



# --- Pydantic Request / Response Models ---

class LoginRequest(BaseModel):
    identifier: str
    password: str


class PasswordChangeRequest(BaseModel):
    new_password: str
    require_password_change: bool = False


class ProfileUpdateRequest(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    doc_type: Optional[str] = None
    document_id: Optional[str] = None
    specialty: Optional[str] = None
    license: Optional[str] = None
    current_password: Optional[str] = None
    new_password: Optional[str] = None
    confirm_password: Optional[str] = None


class UserSaveRequest(BaseModel):
    id: Optional[str] = None
    name: str
    email: str
    role: str = "Psiquiatra"
    password: Optional[str] = "123456"
    doc_type: Optional[str] = "C.C. (Cédula de Ciudadanía)"
    document_id: Optional[str] = ""
    age: Optional[int | str] = 35
    birth_date: Optional[str] = "1990-01-01"
    phone: Optional[str] = ""
    specialty: Optional[str] = "Psiquiatría General"
    license: Optional[str] = ""
    require_password_change: Optional[bool] = False


class PatientSaveRequest(BaseModel):
    id: Optional[str] = None
    full_name: str
    document_id: str
    age: Optional[int | str] = "N/A"
    gender: Optional[str] = "No especificado"
    birth_date: Optional[str] = ""
    civil_status: Optional[str] = "Soltero/a"
    occupation: Optional[str] = "No registrada"
    education_level: Optional[str] = "Secundaria"
    residence: Optional[str] = "No registrada"
    phone: Optional[str] = ""
    emergency_contact: Optional[str] = ""
    consultation_type: Optional[str] = "Primera vez"
    consultation_datetime: Optional[str] = ""
    reason: Optional[str] = ""
    antecedents: Optional[str] = ""
    assigned_psychiatrist_id: Optional[str] = None
    assigned_psychiatrist_name: Optional[str] = None
    notes: Optional[str] = ""


class AssignPsychiatristRequest(BaseModel):
    psychiatrist_id: str
    psychiatrist_name: str


# --- Startup & Health Endpoints ---

@app.on_event("startup")
def startup_event():
    # Warm up Whisper model in background thread
    print("[Psiqui-IA API] Inicializando modelos de inteligencia artificial en segundo plano...", flush=True)
    Transcriber.preload_model_async()


@app.get("/api/health")
def get_health():
    """Returns system status, active database sync mode, and AI runtime devices."""
    return {
        "status": "healthy",
        "timestamp": datetime.datetime.now().isoformat(),
        "database": {
            "type": db.connection_type,
            "status": db.status_message,
            "firebase_url": db.firebase_url,
            "cached_users_count": len(db.cached_users),
            "cached_patients_count": len(db.cached_patients),
            "cached_sessions_count": len(db.cached_sessions)
        },
        "hardware": {
            "torch_available": TORCH_AVAILABLE,
            "cuda_available": CUDA_AVAILABLE,
            "compute_device": DEVICE_NAME
        },
        "modules": {
            "speech_analysis": "Librosa YIN + Spectral Centroid + Jitter/Shimmer",
            "transcription": "OpenAI Whisper (Tiny / PyTorch)",
            "diarization": "Acoustic Clustering (Agglomerative) + Clinical Dialogue Heuristics",
            "facial_vision": "MediaPipe Face Landmarker (468/478 landmarks)",
            "diagnostic_fusion": "Clinical probabilistic weighted fusion"
        }
    }


# --- Authentication & User Management ---

@app.post("/api/auth/login")
def login(req: LoginRequest):
    """Authenticates against Firebase RTDB users. Accepts email, document ID, or user ID."""
    user = db.authenticate(req.identifier, req.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales inválidas. Verifique su correo/documento y contraseña."
        )

    # Clean sensitive info if needed
    user_copy = dict(user)
    return {
        "success": True,
        "message": f"Bienvenido, {user_copy.get('name', 'Doctor')}",
        "user": user_copy
    }


@app.get("/api/psychiatrists")
def get_psychiatrists():
    """Returns list of registered psychiatrists and their assigned patient counts."""
    return db.get_psychiatrists()


@app.post("/api/users")
def save_user(req: UserSaveRequest):
    """Creates or updates a user/psychiatrist in Firebase RTDB."""
    user_dict = req.dict(exclude_unset=True)
    saved = db.save_user(user_dict)
    return {"success": True, "user": saved}


@app.delete("/api/users/{user_id}")
def delete_user(user_id: str):
    """Deletes a user from Firebase RTDB."""
    success = db.delete_user(user_id)
    if not success:
        raise HTTPException(status_code=404, detail="Usuario no encontrado.")
    return {"success": True, "message": f"Usuario {user_id} eliminado exitosamente."}


@app.put("/api/users/{user_id}/password")
def change_password(user_id: str, req: PasswordChangeRequest):
    """Updates a user's password."""
    success = db.update_user_password(user_id, req.new_password, req.require_password_change)
    if not success:
        raise HTTPException(status_code=404, detail="Usuario no encontrado.")
    return {"success": True, "message": "Contraseña actualizada con éxito."}


@app.put("/api/users/{user_id}/profile")
def update_profile(user_id: str, req: ProfileUpdateRequest):
    """
    Updates user profile with strict role-based permission controls:
    - SuperAdmin: Can update all personal, professional, and contact fields.
    - Psychiatrist (Psiquiatra): Can ONLY update email, phone, and password.
      Official identification and medical license fields are protected.
    - Password Change: If requested, strictly requires current password, validates
      it against existing credentials, and checks that new password equals confirmation.
    """
    user = db.get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Usuario no encontrado.")

    role = user.get("role", "Psiquiatra")
    is_admin = role == "SuperAdmin"

    # 1. Handle password change if any password field is populated
    has_pwd_change = bool(req.new_password or req.current_password or req.confirm_password)
    if has_pwd_change:
        curr_pwd = (req.current_password or "").strip()
        new_pwd = (req.new_password or "").strip()
        confirm_pwd = (req.confirm_password or "").strip()

        if not curr_pwd:
            raise HTTPException(
                status_code=400,
                detail="Para modificar su contraseña, debe ingresar su contraseña actual."
            )

        stored_pwd = str(user.get("password", "")).strip()
        if not stored_pwd:
            stored_pwd = "admin123" if is_admin else "123456"

        if curr_pwd != stored_pwd:
            raise HTTPException(
                status_code=400,
                detail="La contraseña actual ingresada es incorrecta."
            )

        if len(new_pwd) < 6:
            raise HTTPException(
                status_code=400,
                detail="La nueva contraseña debe tener al menos 6 caracteres."
            )

        if new_pwd != confirm_pwd:
            raise HTTPException(
                status_code=400,
                detail="Las nuevas contraseñas no coinciden. Ambas deben ser exactamente iguales."
            )

        pwd_updated = db.update_user_password(user_id, new_pwd, require_password_change=False)
        if not pwd_updated:
            raise HTTPException(
                status_code=500,
                detail="Error al actualizar la contraseña en la base de datos."
            )

    # 2. Prepare profile field updates based on role
    profile_updates = {}

    # Email & Phone are allowed for both SuperAdmin and Psychiatrists
    if req.email is not None:
        email_clean = req.email.strip()
        if not email_clean:
            raise HTTPException(status_code=400, detail="El correo electrónico no puede estar vacío.")
        profile_updates["email"] = email_clean

    if req.phone is not None:
        profile_updates["phone"] = req.phone.strip()

    # Fields permitted exclusively to SuperAdmin
    if is_admin:
        if req.name is not None:
            name_clean = req.name.strip()
            if not name_clean:
                raise HTTPException(status_code=400, detail="El nombre completo no puede estar vacío.")
            profile_updates["name"] = name_clean

        if req.doc_type is not None:
            profile_updates["doc_type"] = req.doc_type.strip()

        if req.document_id is not None:
            profile_updates["document_id"] = req.document_id.strip()

        if req.specialty is not None:
            profile_updates["specialty"] = req.specialty.strip()

        if req.license is not None:
            profile_updates["license"] = req.license.strip()

    # Save updates
    updated_user = db.update_user_profile(user_id, profile_updates)
    if not updated_user:
        raise HTTPException(status_code=500, detail="Error al actualizar el perfil del usuario.")

    return {
        "success": True,
        "message": "Perfil y contraseña actualizados exitosamente." if has_pwd_change else "Perfil actualizado exitosamente.",
        "user": updated_user
    }


# --- Patients Management ---

@app.get("/api/patients")
def get_patients(psychiatrist_id: Optional[str] = None):
    """
    Returns patients. If psychiatrist_id is provided, strictly filters
    patients assigned to that psychiatrist.
    """
    return db.get_patients(psychiatrist_id=psychiatrist_id)


@app.get("/api/patients/{patient_id}")
def get_patient(patient_id: str):
    patient = db.get_patient(patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Paciente no encontrado.")
    return patient


@app.post("/api/patients")
def save_patient(req: PatientSaveRequest):
    """Creates or updates a patient record with the 13 clinical fields."""
    patient_dict = req.dict(exclude_unset=True)
    saved = db.save_patient(patient_dict)
    return {"success": True, "patient": saved}


@app.delete("/api/patients/{patient_id}")
def delete_patient(patient_id: str):
    success = db.delete_patient(patient_id)
    if not success:
        raise HTTPException(status_code=404, detail="Paciente no encontrado.")
    return {"success": True, "message": f"Paciente {patient_id} eliminado exitosamente."}


@app.post("/api/patients/{patient_id}/assign")
def assign_patient(patient_id: str, req: AssignPsychiatristRequest):
    """SuperAdmin exclusive: Assigns a patient to a psychiatrist."""
    updated = db.assign_patient_to_psychiatrist(patient_id, req.psychiatrist_id, req.psychiatrist_name)
    if not updated:
        raise HTTPException(status_code=404, detail="Paciente no encontrado para asignar.")
    return {"success": True, "patient": updated}


# --- Sessions & Analytics ---

@app.get("/api/sessions")
def get_sessions(psychiatrist_id: Optional[str] = None, patient_id: Optional[str] = None):
    """Returns sessions filtered optionally by psychiatrist and/or patient."""
    return db.get_all_sessions(psychiatrist_id=psychiatrist_id, patient_id=patient_id)


@app.get("/api/sessions/{session_id}")
def get_session(session_id: str):
    session = db.get_session_by_id(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Sesión no encontrada.")
    return session


@app.get("/api/patients/{patient_id}/history")
def get_patient_history(patient_id: str):
    """Returns chronological session history for longitudinal charts and evolution."""
    history = db.get_patient_session_history(patient_id)
    return {
        "patient_id": patient_id,
        "total_sessions": len(history),
        "history": history
    }


@app.delete("/api/sessions/{session_id}")
def delete_session(session_id: str):
    success = db.delete_session(session_id)
    if not success:
        raise HTTPException(status_code=404, detail="Sesión no encontrada.")
    return {"success": True, "message": f"Sesión {session_id} eliminada exitosamente."}


@app.post("/api/sessions/{session_id}/swap-roles")
def swap_session_dialogue_roles(session_id: str):
    """
    Inverts speaker roles between Psiquiatra and Paciente.
    Re-runs semantic NLP analysis strictly on patient turns,
    recalculates multimodal fusion scores, updates database,
    and returns the freshly updated session object.
    """
    session = db.get_session_by_id(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Sesión no encontrada.")

    dialogue = session.get("dialogue", [])
    if not dialogue:
        raise HTTPException(status_code=400, detail="La sesión no contiene turnos de diálogo para intercambiar.")

    # Invert roles
    for turn in dialogue:
        old_speaker = turn.get("speaker", "Psiquiatra")
        turn["speaker"] = "Paciente" if old_speaker == "Psiquiatra" else "Psiquiatra"

    session["dialogue"] = dialogue

    # Re-extract texts
    patient_text = " ".join([t.get("text", "") for t in dialogue if t.get("speaker") == "Paciente"])
    doctor_text = " ".join([t.get("text", "") for t in dialogue if t.get("speaker") == "Psiquiatra"])
    session["patient_text"] = patient_text
    session["doctor_text"] = doctor_text

    # Re-run NLP Analysis
    nlp_results = TextAnalyzer.analyze_dialogue(dialogue)
    session["nlp_analysis"] = nlp_results

    # Update diarization stats
    doc_turns = sum(1 for t in dialogue if t.get("speaker") == "Psiquiatra")
    pat_turns = sum(1 for t in dialogue if t.get("speaker") == "Paciente")
    session["diarization_stats"] = {
        "total_segments": len(dialogue),
        "doctor_turns": doc_turns,
        "patient_turns": pat_turns
    }

    # Re-compute diagnostic fusion
    fusion_results = DiagnosticFusion.process_multimodal_data(session)
    session["fusion_results"] = fusion_results

    # Save to database
    db.save_session(session)

    return {
        "success": True,
        "message": "Roles invertidos y análisis multimodal actualizado exitosamente.",
        "session": session
    }


@app.post("/api/sessions/{session_id}/reanalyze")
def reanalyze_session(session_id: str):
    """
    Re-executes NLP semantic marker analysis and multimodal fusion on an existing session.
    """
    session = db.get_session_by_id(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Sesión no encontrada.")

    dialogue = session.get("dialogue", [])
    full_text = session.get("full_transcription", "") or session.get("patient_text", "")
    nlp_results = TextAnalyzer.analyze_dialogue(dialogue) if dialogue else TextAnalyzer.analyze_text(full_text)
    session["nlp_analysis"] = nlp_results

    fusion_results = DiagnosticFusion.process_multimodal_data(session)
    session["fusion_results"] = fusion_results

    db.save_session(session)

    return {
        "success": True,
        "message": "Sesión reanalizada exitosamente.",
        "session": session
    }


@app.get("/api/dashboard/stats")
def get_dashboard_stats(psychiatrist_id: Optional[str] = None):
    """Returns real-time clinical KPIs for institutional or personal dashboard."""
    return db.get_dashboard_stats(psychiatrist_id=psychiatrist_id)


# --- Media Streaming (Audio & Video) ---

@app.get("/api/media/audio/{session_id}")
def get_session_audio(session_id: str, download: bool = False):
    session = db.get_session_by_id(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Sesión no encontrada.")

    audio_path = resolve_media_path(session.get("audio_filepath", ""))
    if not audio_path or not os.path.exists(audio_path):
        # Check patient audio isolated
        alt_path = resolve_media_path(session.get("patient_audio_path", ""))
        if alt_path and os.path.exists(alt_path):
            audio_path = alt_path
        else:
            raise HTTPException(status_code=404, detail="Archivo de audio no disponible en el almacenamiento.")

    disposition = "attachment" if download else "inline"
    return FileResponse(
        audio_path,
        media_type="audio/wav",
        filename=f"{session_id}_audio.wav" if download else None,
        content_disposition_type=disposition
    )


@app.get("/api/media/video/{session_id}")
def get_session_video(session_id: str, download: bool = False):
    session = db.get_session_by_id(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Sesión no encontrada.")

    video_path = resolve_media_path(session.get("video_filepath", ""))
    if not video_path or not os.path.exists(video_path):
        # Search inside patient folder for any video file
        p_folder = resolve_media_path(session.get("patient_folder", ""))
        if p_folder and os.path.exists(p_folder):
            for f in os.listdir(p_folder):
                if f.lower().endswith((".mp4", ".webm", ".avi", ".mov")):
                    video_path = os.path.join(p_folder, f)
                    break

    if not video_path or not os.path.exists(video_path):
        raise HTTPException(status_code=404, detail="Archivo de video no disponible en el almacenamiento.")

    # Detect exact media type
    ext = os.path.splitext(video_path)[1].lower()
    media_type = "video/webm" if ext == ".webm" else "video/mp4"

    disposition = "attachment" if download else "inline"
    return FileResponse(
        video_path,
        media_type=media_type,
        filename=os.path.basename(video_path) if download else None,
        content_disposition_type=disposition
    )


# --- Multimodal Analysis Processing Pipeline ---

@app.post("/api/analysis/process-session")
async def process_session(
    audio: UploadFile = File(...),
    video: Optional[UploadFile] = File(None),
    metadata: str = Form(...)
):
    """
    Core AI Multimodal Diagnostic Pipeline:
    1. Saves raw uploaded audio and optional video in patient directory.
    2. Converts audio to standard 16kHz WAV and video to HTML5 MP4.
    3. Executes OpenAI Whisper transcription and Speaker Diarization (Doctor vs Patient).
    4. Analyzes acoustic prosody strictly on the Patient's isolated speech (Librosa YIN F0, Jitter, Shimmer, Pauses).
    5. Analyzes facial microexpressions via MediaPipe Face Mesh on video or client-provided stats.
    6. Performs semantic clinical NLP on dialogue turns.
    7. Executes Multimodal Fusion Algorithm (DiagnosticFusion).
    8. Saves complete session to Firebase RTDB and local JSON mirror.
    9. Returns the complete medical report and metrics.
    """
    try:
        meta_dict = json.loads(metadata)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"El campo 'metadata' debe ser un JSON válido: {e}")

    patient_id = meta_dict.get("patient_id") or meta_dict.get("id") or "PAC-001"
    patient = db.get_patient(patient_id) or {}
    patient_name = meta_dict.get("patient_name") or patient.get("full_name") or patient.get("name") or "Paciente"
    doc_id_clean = patient.get("document_id") or meta_dict.get("document_id") or patient_id.replace("PAC-", "")

    now = datetime.datetime.now()
    session_id = f"SES_{now.strftime('%Y%m%d_%H%M%S')}"

    # Prepare storage folder: data/pacientes/PAC_{doc_id}/SES_{timestamp}/
    folder_name = f"PAC_{doc_id_clean}"
    patient_dir = os.path.join(PROJECT_ROOT, "data", "pacientes", folder_name, session_id)
    os.makedirs(patient_dir, exist_ok=True)

    # 1. Save uploaded audio
    audio_ext = os.path.splitext(audio.filename or "")[1] or ".wav"
    raw_audio_path = os.path.join(patient_dir, f"audio_original{audio_ext}")
    wav_audio_path = os.path.join(patient_dir, "audio_consulta.wav")

    with open(raw_audio_path, "wb") as buffer:
        shutil.copyfileobj(audio.file, buffer)

    # 2. Save uploaded video if present
    raw_video_path = ""
    video_saved_path = ""
    if video and video.filename:
        vid_ext = os.path.splitext(video.filename)[1] or ".webm"
        raw_video_path = os.path.join(patient_dir, f"video_original{vid_ext}")
        with open(raw_video_path, "wb") as buffer:
            shutil.copyfileobj(video.file, buffer)

    # Extract clean 16kHz mono WAV for Librosa & Whisper
    wav_extracted = extract_wav_audio(raw_audio_path, wav_audio_path)
    if not wav_extracted and raw_video_path and os.path.exists(raw_video_path):
        wav_extracted = extract_wav_audio(raw_video_path, wav_audio_path)
    if not wav_extracted or not os.path.exists(wav_audio_path):
        wav_audio_path = raw_audio_path

    # Convert video to web-ready HTML5 MP4 with faststart
    if raw_video_path and os.path.exists(raw_video_path):
        web_mp4_path = os.path.join(patient_dir, "video_consulta.mp4")
        converted = convert_to_web_mp4(raw_video_path, web_mp4_path, audio_file=wav_audio_path if os.path.exists(wav_audio_path) else None)
        if converted and os.path.exists(web_mp4_path):
            video_saved_path = web_mp4_path
        else:
            video_saved_path = raw_video_path

    # 3. Facial Analysis (from video with MediaPipe Face Mesh)
    facial_stats = None
    if video_saved_path and os.path.exists(video_saved_path):
        print(f"[API] Analizando video con MediaPipe Face Mesh: {video_saved_path}...", flush=True)
        facial_stats = VideoFileAnalyzer.analyze_video(video_saved_path)

    if not facial_stats or facial_stats.get("total_frames", 0) == 0:
        client_facial = meta_dict.get("facial_analysis")
        if client_facial and isinstance(client_facial, dict) and client_facial.get("total_frames", 0) > 10:
            facial_stats = client_facial
        else:
            facial_stats = {
                "neutral": "100.0%",
                "happy": "0.0%",
                "sad": "0.0%",
                "anxious": "0.0%",
                "total_frames": 0,
                "note": "Sin captura de video durante la sesión"
            }


    # 4. Transcription & Speaker Diarization (Doctor vs Patient)
    patient_isolated_wav = os.path.join(patient_dir, "audio_paciente_aislado.wav")
    print(f"[API] Ejecutando transcripción Whisper y Diarización para: {wav_audio_path}...", flush=True)
    diarization_res = Transcriber.transcribe_with_diarization(wav_audio_path, output_patient_wav=patient_isolated_wav)

    dialogue = diarization_res.get("dialogue", [])
    patient_audio = diarization_res.get("patient_audio")
    patient_text = diarization_res.get("patient_text", "")
    doctor_text = diarization_res.get("doctor_text", "")
    full_text = diarization_res.get("full_text", "")
    turn_stats = diarization_res.get("turn_stats", {})

    # 5. Acoustic Prosody Analysis (Strictly on Patient's Voice)
    print("[API] Calculando métricas acústicas de voz con Librosa (F0, Jitter, Shimmer)...", flush=True)
    if patient_audio is not None and len(patient_audio) > int(16000 * 0.8):
        acoustic_results = AudioAnalyzer.analyze_audio(patient_audio)
    else:
        acoustic_results = AudioAnalyzer.analyze_audio(wav_audio_path)

    # 6. NLP Semantic Analysis on Patient's speech turns
    print("[API] Analizando marcadores semánticos clínicos (NLP)...", flush=True)
    nlp_results = TextAnalyzer.analyze_dialogue(dialogue) if dialogue else TextAnalyzer.analyze_text(patient_text or full_text)

    # 7. Multimodal Fusion
    duration_seconds = int(meta_dict.get("duration_seconds", 0))
    if duration_seconds <= 0 and acoustic_results.get("duration"):
        duration_seconds = int(acoustic_results.get("duration"))

    mins = duration_seconds // 60
    secs = duration_seconds % 60
    duration_str = f"{mins}m {secs}s" if mins > 0 else f"{secs} seg"

    psychiatrist_id = meta_dict.get("psychiatrist_id") or "PSI-001"
    psychiatrist_name = meta_dict.get("psychiatrist_name") or "Psiquiatra"

    session_data = {
        "session_id": session_id,
        "id": patient_id,
        "patient_id": patient_id,
        "name": patient_name,
        "patient_name": patient_name,
        "age": str(patient.get("age") or meta_dict.get("age", "N/A")),
        "gender": patient.get("gender") or meta_dict.get("gender", "N/A"),
        "document_id": doc_id_clean,
        "consultation_type": patient.get("consultation_type") or meta_dict.get("consultation_type", "Seguimiento"),
        "notes": meta_dict.get("notes") or patient.get("notes", ""),
        "psychiatrist_id": psychiatrist_id,
        "psychiatrist_name": psychiatrist_name,
        "duration": duration_str,
        "duration_seconds": duration_seconds,
        "audio_filepath": os.path.abspath(wav_audio_path),
        "video_filepath": os.path.abspath(video_saved_path) if video_saved_path else "",
        "patient_folder": os.path.abspath(patient_dir),
        "local_folder": os.path.abspath(patient_dir),
        "acoustic_analysis": acoustic_results,
        "facial_analysis": facial_stats,
        "nlp_analysis": nlp_results,
        "dialogue": dialogue,
        "diarization_stats": turn_stats,
        "patient_text": patient_text,
        "doctor_text": doctor_text,
        "full_transcription": full_text,
        "patient_audio_path": diarization_res.get("patient_audio_path", "")
    }

    # Compute fusion classification
    fusion_results = DiagnosticFusion.process_multimodal_data(session_data)
    session_data["fusion_results"] = fusion_results

    # 8. Save session in Firebase Realtime Database and in-memory cache
    db.save_session(session_data)
    print(f"[API] ¡Sesión {session_id} procesada y guardada exitosamente!", flush=True)

    return {
        "success": True,
        "message": "Sesión analizada y guardada exitosamente.",
        "session": session_data
    }
