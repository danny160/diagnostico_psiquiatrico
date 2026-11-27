# 🧠 Sistema de Apoyo al Diagnóstico Psiquiátrico Multimodal (Psiqui-IA)

Software de grado para asistencia clínica en psiquiatría y detección temprana de trastornos psicológicos (depresión, ansiedad y afecto plano) mediante análisis multimodal en tiempo real:
- **Acústica y Prosodia Vocal** (Librosa: F0, Jitter, Shimmer, ritmo de habla, pausas).
- **Lenguaje y Análisis Semántico** (Whisper + NLP: marcadores lingüísticos clínicos).
- **Visión Computacional y Gestos Faciales** (MediaPipe Face Mesh: microexpresiones y responsividad afectiva).
- **Fusión Multimodal Diagnóstica**: Ponderación clínica probabilística con clasificación de severidad y alertas.

---

## 🗄️ Base de Datos en Tiempo Real (Firebase Realtime Database)

- **URL de la Base de Datos**: `https://diagnostico-psiquiatrico-default-rtdb.firebaseio.com/`
- **Estructura NoSQL**: Colecciones en tiempo real para `users`, `patients` y `sessions`.
- **Almacenamiento Local de Grabaciones**: Por privacidad médica y rendimiento, las grabaciones de voz (`.wav`) se almacenan localmente en la carpeta `data/`. En Firebase Realtime Database se sincronizan los metadatos de la sesión, los diagnósticos y la **ruta local absoluta del archivo** (`audio_filepath`).
- **Respaldo Offline**: El sistema incluye persistencia NoSQL local (`data/sessions_db.json`) para operar sin fallos incluso si no hay conexión a internet.

### Configuración de Reglas en Firebase Console
Por defecto, Firebase crea la base de datos con reglas bloqueadas (`".read": false, ".write": false`).
Para habilitar la lectura y escritura en tiempo real:
1. Abra su consola de Firebase en la sección **Realtime Database**.
2. Vaya a la pestaña **Reglas (Rules)**.
3. Copie y pegue las reglas ubicadas en [config/firebase_rules.json](file:///C:/Users/danny/Documents/Programación/diagnostico_psiquiatrico/config/firebase_rules.json) y presione **Publicar**:
```json
{
  "rules": {
    ".read": true,
    ".write": true,
    "users": {
      ".indexOn": ["role", "email"]
    },
    "patients": {
      ".indexOn": ["assigned_psychiatrist_id", "document_id"]
    },
    "sessions": {
      ".indexOn": ["patient_id", "psychiatrist_id", "created_at"]
    }
  }
}
```

*(Opcional - Admin SDK)*: Si prefiere usar credenciales de servicio con privilegios de administrador, descargue su clave privada desde *Configuración del proyecto > Cuentas de servicio > Generar clave privada* y colóquela en `config/firebase_credentials.json`.

---

## 👥 Roles del Sistema

### 1. 👑 SuperAdmin
- Control total del sistema.
- **Gestión de Psiquiatras**: Alta, edición, eliminación y consulta de pacientes a cargo de cada psiquiatra.
- **Directorio General de Pacientes**: Visualización global de todos los pacientes de la clínica, creación, edición, eliminación y asignación a cualquier psiquiatra.
- **Panel Global**: KPIs clínicos consolidados de la institución.

### 2. 🩺 Psiquiatra
- **Mi Panel Clínico**: KPIs e historial exclusivo de sus pacientes asignados.
- **Mis Pacientes**: Lista de pacientes a cargo con acceso directo a su **Expediente Clínico y Evolución Longitudinal** (comparativa de sesiones y avance sintomático).
- **Registro Inicial de Pacientes**: Creación de nuevos pacientes con el formulario completo.
- **Nueva Sesión**: Grabación de video y audio con calibración en vivo, autocompletado de la ficha del paciente y diagnóstico asistido por IA.
- **Reporte Clínico**: Visualización multimodal detallada.

### 3. 👤 Paciente (Ficha Clínica de 13 Campos)
1. **Nombre completo**
2. **Edad**
3. **Sexo** (Femenino, Masculino, No binario, Otro, etc.)
4. **Fecha de nacimiento**
5. **Documento de identidad** (Cédula / DNI)
6. **Estado civil** (Soltero/a, Casado/a, Unión Libre, etc.)
7. **Ocupación**
8. **Nivel educativo** (Primaria, Secundaria, Técnico, Universitario, Posgrado)
9. **Lugar de residencia**
10. **Teléfono / contacto**
11. **Persona responsable o contacto de emergencia**
12. **Fecha y hora de la consulta**
13. **Tipo de consulta** (Primera vez, Seguimiento, Urgencias, Control)
- *Motivo de consulta y antecedentes preliminares*
- *Psiquiatra asignado*

---

## 🚀 Ejecución de la Aplicación Web

1. **Activar entorno virtual** (PowerShell en Windows):
   ```powershell
   venv\Scripts\Activate.ps1
   ```

2. **Iniciar el Servidor Web (FastAPI + Uvicorn)**:
   ```powershell
   python run_web.py
   ```
   Abra en su navegador (Google Chrome, Edge, Safari): **`http://localhost:8000`**
   - *Documentación Swagger interactiva de la API*: `http://localhost:8000/docs`
   - *Documentación ReDoc*: `http://localhost:8000/redoc`

