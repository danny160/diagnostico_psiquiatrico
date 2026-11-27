import os
import urllib.request
import cv2
import numpy as np
import mediapipe as mp

MODEL_URL = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task"

def get_model_path():
    """Returns local path to face_landmarker.task, downloading it if not present."""
    base_src = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    project_root = os.path.dirname(base_src) if os.path.basename(base_src) == "src" else base_src
    models_dir = os.path.join(project_root, "data", "models")
    os.makedirs(models_dir, exist_ok=True)
    model_path = os.path.join(models_dir, "face_landmarker.task")

    if not os.path.exists(model_path):
        print(f"Descargando modelo FaceLandmarker desde {MODEL_URL}...", flush=True)
        try:
            urllib.request.urlretrieve(MODEL_URL, model_path)
            print("Modelo FaceLandmarker descargado correctamente.", flush=True)
        except Exception as e:
            print(f"Error descargando modelo FaceLandmarker: {e}", flush=True)
            return None
    return model_path


class VideoFileAnalyzer:
    """
    Analyzes pre-recorded video files (e.g. from WebRTC / browser MediaRecorder)
    using the exact same facial landmarks, interpupillary calibration, and emotional
    thresholds as the real-time CameraWorker.
    """

    @staticmethod
    def get_distance(p1, p2, landmarks, w, h):
        x1, y1 = landmarks[p1].x * w, landmarks[p1].y * h
        x2, y2 = landmarks[p2].x * w, landmarks[p2].y * h
        return np.sqrt((x1 - x2) ** 2 + (y1 - y2) ** 2)

    @classmethod
    def analyze_video(cls, video_filepath):
        if not video_filepath or not os.path.exists(video_filepath):
            return {
                "neutral": "100.0%",
                "happy": "0.0%",
                "sad": "0.0%",
                "anxious": "0.0%",
                "total_frames": 0,
                "error": "Archivo de video no encontrado"
            }

        cap = cv2.VideoCapture(video_filepath)
        if not cap.isOpened():
            return {
                "neutral": "100.0%",
                "happy": "0.0%",
                "sad": "0.0%",
                "anxious": "0.0%",
                "total_frames": 0,
                "error": "No se pudo decodificar el archivo de video"
            }

        # Setup detector (supports Tasks API and legacy solutions)
        use_tasks_api = False
        detector = None
        face_mesh = None

        if hasattr(mp, "solutions") and hasattr(mp.solutions, "face_mesh"):
            mp_face_mesh = mp.solutions.face_mesh
            face_mesh = mp_face_mesh.FaceMesh(
                max_num_faces=1,
                refine_landmarks=True,
                min_detection_confidence=0.5,
                min_tracking_confidence=0.5
            )
        else:
            use_tasks_api = True
            model_path = get_model_path()
            if model_path and os.path.exists(model_path):
                try:
                    from mediapipe.tasks.python import vision
                    with open(model_path, "rb") as f:
                        model_bytes = f.read()
                    base_options = mp.tasks.BaseOptions(model_asset_buffer=model_bytes)
                    options = vision.FaceLandmarkerOptions(
                        base_options=base_options,
                        running_mode=vision.RunningMode.IMAGE,
                        num_faces=1,
                        min_face_detection_confidence=0.5
                    )
                    detector = vision.FaceLandmarker.create_from_options(options)
                except Exception as ex:
                    print(f"[VideoFileAnalyzer] Error cargando detector Tasks: {ex}", flush=True)

        total_frames = 0
        happy_frames = 0
        sad_frames = 0
        anxious_frames = 0
        neutral_frames = 0

        calibrating = True
        calib_mouth_widths = []
        calib_eyebrow_dists = []
        base_mouth_width_norm = 0.5
        base_eyebrow_dist_norm = 0.35

        frame_count = 0
        cached_landmarks_list = []

        try:
            while True:
                ret, frame = cap.read()
                if not ret:
                    break

                frame_count += 1
                h, w, _ = frame.shape
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

                # Process every 2nd frame for 2x speedup while keeping identical statistical distribution
                if frame_count % 2 == 0:
                    landmarks_list = []
                    if use_tasks_api and detector:
                        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
                        result = detector.detect(mp_image)
                        if result.face_landmarks:
                            landmarks_list = list(result.face_landmarks)
                            cached_landmarks_list = landmarks_list
                    elif face_mesh:
                        results = face_mesh.process(rgb_frame)
                        if results.multi_face_landmarks:
                            landmarks_list = [fl.landmark for fl in results.multi_face_landmarks]
                            cached_landmarks_list = landmarks_list
                else:
                    landmarks_list = cached_landmarks_list

                for landmarks in landmarks_list:
                    try:
                        eye_dist = cls.get_distance(33, 263, landmarks, w, h)
                        if eye_dist > 5:
                            mouth_width = cls.get_distance(61, 291, landmarks, w, h)
                            mouth_width_norm = mouth_width / eye_dist

                            eyebrow_dist = cls.get_distance(70, 300, landmarks, w, h)
                            eyebrow_dist_norm = eyebrow_dist / eye_dist

                            mouth_height = cls.get_distance(13, 14, landmarks, w, h)
                            mouth_height_norm = mouth_height / eye_dist

                            if calibrating:
                                calib_mouth_widths.append(mouth_width_norm)
                                calib_eyebrow_dists.append(eyebrow_dist_norm)
                                if len(calib_mouth_widths) >= 30:
                                    base_mouth_width_norm = float(np.mean(calib_mouth_widths))
                                    base_eyebrow_dist_norm = float(np.mean(calib_eyebrow_dists))
                                    calibrating = False

                                neutral_frames += 1
                                total_frames += 1
                            else:
                                mouth_width_ratio = mouth_width_norm / base_mouth_width_norm
                                eyebrow_dist_ratio = eyebrow_dist_norm / base_eyebrow_dist_norm

                                if mouth_width_ratio > 1.05:
                                    happy_frames += 1
                                elif eyebrow_dist_ratio < 0.94:
                                    anxious_frames += 1
                                elif mouth_height_norm > 0.15:
                                    sad_frames += 1
                                else:
                                    neutral_frames += 1

                                total_frames += 1
                    except Exception:
                        pass
        finally:
            cap.release()
            if detector:
                try:
                    detector.close()
                except Exception:
                    pass
            if face_mesh:
                try:
                    face_mesh.close()
                except Exception:
                    pass

        total = max(total_frames, 1)
        return {
            "neutral": f"{(neutral_frames / total) * 100:.1f}%",
            "happy": f"{(happy_frames / total) * 100:.1f}%",
            "sad": f"{(sad_frames / total) * 100:.1f}%",
            "anxious": f"{(anxious_frames / total) * 100:.1f}%",
            "total_frames": total_frames
        }
