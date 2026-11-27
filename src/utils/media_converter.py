import os
import sys
import subprocess
import mimetypes

BASE_SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT_ROOT = os.path.dirname(BASE_SRC) if os.path.basename(BASE_SRC) == "src" else BASE_SRC


def get_ffmpeg_binary():
    """Returns absolute path to ffmpeg binary (from imageio-ffmpeg or system PATH)."""
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.exists(exe):
            return exe
    except Exception:
        pass

    import shutil
    return shutil.which("ffmpeg")


def resolve_media_path(saved_path):
    """
    Intelligently resolves absolute paths that may have pointed to an older
    directory (e.g. C:\\Users\\...\\Documents\\...\\data\\pacientes\\...)
    by relocating them to the current project root if needed.
    """
    if not saved_path:
        return ""

    norm_path = os.path.normpath(saved_path)
    if os.path.exists(norm_path):
        return norm_path

    # Try relative search from 'data'
    lowered = norm_path.lower()
    if "data" in lowered:
        idx = lowered.find("data")
        rel_sub = norm_path[idx:]
        candidate = os.path.join(PROJECT_ROOT, rel_sub)
        if os.path.exists(candidate):
            return candidate

    # Search by basename inside patient directory
    fname = os.path.basename(norm_path)
    for root, _, files in os.walk(os.path.join(PROJECT_ROOT, "data")):
        if fname in files:
            return os.path.join(root, fname)

    return ""


def extract_wav_audio(input_file, output_wav):
    """
    Extracts pure 16kHz mono PCM 16-bit WAV from any video or audio file
    (WebM, MP4, MKV, OGG, Opus, AVI, etc.) using bundled ffmpeg.
    """
    if not input_file or not os.path.exists(input_file):
        return False

    ffmpeg = get_ffmpeg_binary()
    if ffmpeg:
        try:
            cmd = [
                ffmpeg,
                "-y",
                "-i", input_file,
                "-vn",
                "-acodec", "pcm_s16le",
                "-ar", "16000",
                "-ac", "1",
                output_wav
            ]
            res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
            if res.returncode == 0 and os.path.exists(output_wav) and os.path.getsize(output_wav) > 100:
                return True
        except Exception as e:
            print(f"[MediaConverter] FFmpeg extract WAV failed: {e}", flush=True)

    # Fallback to soundfile / librosa if ffmpeg was unavailable or failed
    try:
        import soundfile as sf
        import librosa
        import numpy as np

        data, sr = sf.read(input_file)
        if len(data.shape) > 1:
            data = np.mean(data, axis=1)
        if sr != 16000:
            data = librosa.resample(data, orig_sr=sr, target_sr=16000)
            sr = 16000
        sf.write(output_wav, data, sr, subtype="PCM_16")
        return True
    except Exception as e:
        print(f"[MediaConverter] Fallback audio read failed: {e}", flush=True)
        return False


def convert_to_web_mp4(input_video, output_mp4, audio_file=None):
    """
    Converts any video (WebM VP8/VP9, AVI, MOV, unoptimized MP4)
    into standard HTML5 Web-compatible MP4 (H.264 + AAC + faststart).
    If audio_file is provided, it muxes the video and audio tracks together.
    """
    if not input_video or not os.path.exists(input_video):
        return False

    ffmpeg = get_ffmpeg_binary()
    if not ffmpeg:
        return False

    try:
        if audio_file and os.path.exists(audio_file):
            # Combine video with external audio
            cmd = [
                ffmpeg,
                "-y",
                "-i", input_video,
                "-i", audio_file,
                "-c:v", "libx264",
                "-preset", "veryfast",
                "-crf", "23",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-b:a", "128k",
                "-map", "0:v:0",
                "-map", "1:a:0?",
                "-shortest",
                "-movflags", "+faststart",
                output_mp4
            ]
        else:
            # Convert video (preserving internal audio if present)
            cmd = [
                ffmpeg,
                "-y",
                "-i", input_video,
                "-c:v", "libx264",
                "-preset", "veryfast",
                "-crf", "23",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-b:a", "128k",
                "-movflags", "+faststart",
                output_mp4
            ]

        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
        if res.returncode == 0 and os.path.exists(output_mp4) and os.path.getsize(output_mp4) > 100:
            return True
        else:
            # Fallback without audio re-encoding if video had no audio
            cmd_no_a = [
                ffmpeg,
                "-y",
                "-i", input_video,
                "-c:v", "libx264",
                "-preset", "veryfast",
                "-crf", "23",
                "-pix_fmt", "yuv420p",
                "-an",
                "-movflags", "+faststart",
                output_mp4
            ]
            res2 = subprocess.run(cmd_no_a, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
            return res2.returncode == 0 and os.path.exists(output_mp4) and os.path.getsize(output_mp4) > 100
    except Exception as e:
        print(f"[MediaConverter] FFmpeg convert MP4 failed: {e}", flush=True)
        return False
