import sys
import os

# Reconfigure stdout/stderr for UTF-8 in Windows console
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

# Ensure 'src' is in Python path
current_dir = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.join(current_dir, "src")
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

import uvicorn
import socket
import time
import subprocess

def ensure_port_available(port=8000):
    """Detects and gracefully frees the port if an orphaned process is listening."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.5)
            is_occupied = (s.connect_ex(('127.0.0.1', port)) == 0)

        if is_occupied:
            print(f"⚠️ Detectado proceso previo en el puerto {port}. Liberando socket automáticamente...", flush=True)
            kill_cmd = f'powershell -Command "Get-Process -Id (Get-NetTCPConnection -LocalPort {port} -ErrorAction SilentlyContinue).OwningProcess -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue"'
            subprocess.run(kill_cmd, shell=True, capture_output=True)
            time.sleep(1.2)
    except Exception as ex:
        print(f"Nota de comprobación de puerto: {ex}", flush=True)

if __name__ == "__main__":
    ensure_port_available(8000)

    print("=" * 70)
    print("🧠 INICIANDO SERVIDOR WEB BACKEND PSIQUI-IA (FastAPI)")
    print("=" * 70)
    print("📡 URL del Servidor API : http://localhost:8000")
    print("📖 Documentación Swagger : http://localhost:8000/docs")
    print("🔍 Documentación Redoc   : http://localhost:8000/redoc")
    print("=" * 70)
    print("Presione Ctrl + C para detener el servidor.\n")

    uvicorn.run("api.app:app", host="0.0.0.0", port=8000, reload=False, log_level="info")
