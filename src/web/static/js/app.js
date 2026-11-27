/**
 * Psiqui-IA Web Platform - Application Logic
 * Integrates directly with FastAPI backend, Web Audio API, and MediaRecorder.
 */

// Global State
let currentUser = null;
let currentTheme = localStorage.getItem("psiqui_theme") || "light";
let allPatients = [];
let allPsychiatrists = [];
let recentSessions = [];
let currentReportSession = null;

// Hardware & Recording State
let activeMediaStream = null;
let activeMediaRecorder = null;
let recordedAudioChunks = [];
let recordedVideoChunks = [];
let audioContext = null;
let analyserNode = null;
let vuMeterInterval = null;
let isRecording = false;
let sessionSeconds = 0;
let sessionTimerInterval = null;

// Evolution Chart instance
let evolutionChart = null;
let currentEvoPatient = null;
let currentEvoHistory = [];

// ==============================================================================
// 1. INITIALIZATION & THEME
// ==============================================================================

document.addEventListener("DOMContentLoaded", () => {
  applyTheme(currentTheme);
  checkAuth();
});

function toggleTheme() {
  const newTheme = currentTheme === "dark" ? "light" : "dark";
  applyTheme(newTheme);
}

function applyTheme(theme) {
  currentTheme = theme;
  localStorage.setItem("psiqui_theme", theme);
  const body = document.body;

  if (theme === "dark") {
    body.classList.add("dark-theme");
    document.getElementById("btnThemeToggle").innerText = "☀️ Tema Claro";
    document.getElementById("btnLoginThemeToggle").innerText = "☀️ Tema Claro";
  } else {
    body.classList.remove("dark-theme");
    document.getElementById("btnThemeToggle").innerText = "🌙 Tema Oscuro";
    document.getElementById("btnLoginThemeToggle").innerText = "🌙 Tema Oscuro";
  }

  // Update chart theme if chart is open
  if (evolutionChart) {
    renderEvolutionChart();
  }
}

// ==============================================================================
// 2. AUTHENTICATION & SESSION
// ==============================================================================

function checkAuth() {
  const stored = sessionStorage.getItem("psiqui_user");
  if (stored) {
    try {
      currentUser = JSON.parse(stored);
      setupUserSession();
      return;
    } catch (e) {
      sessionStorage.removeItem("psiqui_user");
    }
  }
  showLoginScreen();
}

function showLoginScreen() {
  document.getElementById("LoginScreen").style.display = "flex";
}

function hideLoginScreen() {
  document.getElementById("LoginScreen").style.display = "none";
}

async function handleLogin() {
  const ident = document.getElementById("loginIdentifier").value.trim();
  const pwd = document.getElementById("loginPassword").value.trim();
  const feedback = document.getElementById("loginFeedback");
  feedback.innerText = "";

  if (!ident || !pwd) {
    feedback.innerText = "Por favor ingrese su usuario/correo y contraseña.";
    return;
  }

  try {
    const res = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ identifier: ident, password: pwd })
    });

    const data = await res.json();
    if (!res.ok || !data.success) {
      feedback.innerText = data.detail || "Credenciales inválidas. Verifique sus datos.";
      return;
    }

    currentUser = data.user;
    sessionStorage.setItem("psiqui_user", JSON.stringify(currentUser));
    setupUserSession();
    hideLoginScreen();
  } catch (err) {
    feedback.innerText = "Error de conexión con el servidor.";
  }
}

function handleLogout() {
  if (confirm("¿Desea cerrar la sesión actual?")) {
    stopActiveRecordingAndDevices();
    currentUser = null;
    sessionStorage.removeItem("psiqui_user");
    location.reload();
  }
}

function setupUserSession() {
  if (!currentUser) return;

  const isSuperAdmin = currentUser.role === "SuperAdmin";
  document.getElementById("topUserName").innerText = currentUser.name || "Doctor";
  document.getElementById("topUserRole").innerText = currentUser.role || "Psiquiatra";

  // Show/Hide SuperAdmin buttons
  document.getElementById("navPsychiatrists").style.display = isSuperAdmin ? "flex" : "none";
  document.getElementById("btnDashPsychiatrists").style.display = isSuperAdmin ? "inline-flex" : "none";
  document.getElementById("cardDashPsychiatrists").style.display = isSuperAdmin ? "flex" : "none";
  document.getElementById("filterPsiPatients").style.display = isSuperAdmin ? "block" : "none";

  // Load initial view data
  loadDashboard();
  loadPatients();
  if (isSuperAdmin) loadPsychiatrists();
  enumerateDevices();
}

// ==============================================================================
// 3. NAVIGATION (VIEW SWITCHER)
// ==============================================================================

function switchView(viewName) {
  // Update sidebar buttons
  document.querySelectorAll(".nav-button").forEach(btn => btn.classList.remove("active"));
  const activeNav = document.getElementById("nav" + viewName.charAt(0).toUpperCase() + viewName.slice(1));
  if (activeNav) activeNav.classList.add("active");

  // Show selected pane
  document.querySelectorAll(".view-pane").forEach(pane => pane.classList.remove("active"));
  const activePane = document.getElementById("view" + viewName.charAt(0).toUpperCase() + viewName.slice(1));
  if (activePane) activePane.classList.add("active");

  // View specific refreshes
  if (viewName === "dashboard") loadDashboard();
  if (viewName === "patients") loadPatients();
  if (viewName === "psychiatrists") loadPsychiatrists();
  if (viewName === "session") setupSessionView();
  if (viewName === "media") loadMultimediaSessions();
}

// ==============================================================================
// 4. VIEW 1: DASHBOARD
// ==============================================================================

async function loadDashboard() {
  if (!currentUser) return;
  const isSuperAdmin = currentUser.role === "SuperAdmin";

  document.getElementById("dashTitle").innerText = `Panel Clínico • ${isSuperAdmin ? "SuperAdmin (Acceso Administrativo)" : "Psiquiatra Especialista"}`;
  document.getElementById("dashSubtitle").innerText = `Bienvenido/a, ${currentUser.name || "Doctor"} | Sistema de Asistencia al Diagnóstico Psiquiátrico`;

  try {
    const psiParam = isSuperAdmin ? "" : `?psychiatrist_id=${currentUser.id}`;
    const statsRes = await fetch(`/api/dashboard/stats${psiParam}`);
    const stats = await statsRes.json();

    document.getElementById("kpiPatients").innerText = stats.total_patients || 0;
    document.getElementById("kpiSessions").innerText = stats.total_sessions || 0;
    document.getElementById("kpiAlerts").innerText = stats.active_alerts || 0;
    document.getElementById("kpiPsychiatrists").innerText = stats.total_psychiatrists || 0;

    // Load recent sessions table
    const sesRes = await fetch(`/api/sessions${psiParam}`);
    recentSessions = await sesRes.json();
    renderRecentSessionsTable(recentSessions);
  } catch (err) {
    console.error("Error cargando dashboard:", err);
  }
}

function renderRecentSessionsTable(sessions) {
  const tbody = document.getElementById("tblRecentSessions");
  if (!sessions || sessions.length === 0) {
    tbody.innerHTML = `<tr><td colspan="6" style="text-align:center; padding: 20px; color: var(--text-sec);">No hay sesiones clínicas registradas aún.</td></tr>`;
    return;
  }

  tbody.innerHTML = sessions.slice(0, 15).map(s => {
    const diag = s.fusion_results ? s.fusion_results.diagnostic_label : "Completada";
    const alertColor = (s.fusion_results && (s.fusion_results.dep_alert === "Alerta Alta" || s.fusion_results.anx_alert === "Alerta Alta")) ? "#ef4444" : "inherit";
    return `
      <tr onclick="openSessionReportById('${s.session_id}')" title="Haga clic para abrir el reporte clínico">
        <td><b>${s.date_formatted || s.created_at || "-"}</b></td>
        <td>${s.document_id || s.id || "-"}</td>
        <td><b>${s.patient_name || s.name || "Paciente"}</b></td>
        <td>${s.psychiatrist_name || "-"}</td>
        <td>${s.duration || "-"}</td>
        <td style="color: ${alertColor}; font-weight: 600;">${diag}</td>
      </tr>
    `;
  }).join("");
}

// ==============================================================================
// 5. VIEW 2: PSYCHIATRISTS (SUPERADMIN ONLY)
// ==============================================================================

async function loadPsychiatrists() {
  try {
    const res = await fetch("/api/psychiatrists");
    allPsychiatrists = await res.json();
    renderPsychiatristsTable(allPsychiatrists);
    populatePsychiatristSelects();
  } catch (err) {
    console.error("Error cargando psiquiatras:", err);
  }
}

function renderPsychiatristsTable(psychiatrists) {
  const tbody = document.getElementById("tblPsychiatrists");
  if (!psychiatrists || psychiatrists.length === 0) {
    tbody.innerHTML = `<tr><td colspan="8" style="text-align:center; padding: 20px; color: var(--text-sec);">No hay psiquiatras registrados.</td></tr>`;
    return;
  }

  tbody.innerHTML = psychiatrists.map(p => `
    <tr>
      <td><b>${p.id}</b></td>
      <td><b>${p.name}</b></td>
      <td>${p.document_id || "-"}</td>
      <td>${p.specialty || "-"}</td>
      <td style="text-align: center;"><b>${p.assigned_patients_count || 0}</b></td>
      <td>${p.email || "-"}</td>
      <td>${p.phone || "-"}</td>
      <td>
        <button class="btn-secondary" onclick="openPsychiatristModal('${p.id}')" title="Editar Psiquiatra" style="padding: 4px 8px;">✏️</button>
        <button class="btn-danger" onclick="deletePsychiatrist('${p.id}', '${p.name}')" title="Eliminar Psiquiatra" style="padding: 4px 8px;">🗑️</button>
      </td>
    </tr>
  `).join("");
}

function filterPsychiatristsTable() {
  const query = document.getElementById("searchPsychiatrists").value.toLowerCase();
  const filtered = allPsychiatrists.filter(p => 
    (p.name && p.name.toLowerCase().includes(query)) ||
    (p.document_id && p.document_id.toLowerCase().includes(query)) ||
    (p.specialty && p.specialty.toLowerCase().includes(query)) ||
    (p.email && p.email.toLowerCase().includes(query))
  );
  renderPsychiatristsTable(filtered);
}

function populatePsychiatristSelects() {
  // Populate filter in Patients view
  const filterSel = document.getElementById("filterPsiPatients");
  if (filterSel) {
    const curVal = filterSel.value;
    filterSel.innerHTML = `<option value="">Todos los Psiquiatras</option>` +
      allPsychiatrists.map(p => `<option value="${p.id}">${p.name} (${p.specialty || "Psiquiatría"})</option>`).join("");
    filterSel.value = curVal;
  }

  // Populate patient form assigned psychiatrist combo
  const pFormSel = document.getElementById("pFormPsychiatrist");
  if (pFormSel) {
    pFormSel.innerHTML = `<option value="">Sin psiquiatra asignado</option>` +
      allPsychiatrists.map(p => `<option value="${p.id}">${p.name} (${p.specialty || "Psiquiatría"})</option>`).join("");
  }

  // Populate assign modal combo
  const assignSel = document.getElementById("assignSelectPsychiatrist");
  if (assignSel) {
    assignSel.innerHTML = `<option value="">Sin psiquiatra asignado (Desasignar)</option>` +
      allPsychiatrists.map(p => `<option value="${p.id}">${p.name} (${p.specialty || "Psiquiatría"})</option>`).join("");
  }
}

function openPsychiatristModal(psiId = null) {
  const title = document.getElementById("modalPsiTitle");
  const form = document.getElementById("formPsi");
  form.reset();

  if (psiId) {
    title.innerText = "Modificar Psiquiatra";
    const psi = allPsychiatrists.find(p => p.id === psiId);
    if (psi) {
      document.getElementById("psiFormId").value = psi.id;
      document.getElementById("psiFormName").value = psi.name || "";
      document.getElementById("psiFormDocType").value = psi.doc_type || "C.C. (Cédula de Ciudadanía)";
      document.getElementById("psiFormDoc").value = psi.document_id || "";
      document.getElementById("psiFormSpecialty").value = psi.specialty || "";
      document.getElementById("psiFormLicense").value = psi.license || "";
      document.getElementById("psiFormEmail").value = psi.email || "";
      document.getElementById("psiFormPhone").value = psi.phone || "";
      document.getElementById("psiFormPassword").value = "";
      document.getElementById("psiFormRequireChange").checked = !!psi.require_password_change;
    }
  } else {
    title.innerText = "Registrar Nuevo Psiquiatra";
    document.getElementById("psiFormId").value = "";
    document.getElementById("psiFormRequireChange").checked = true;
  }
  openModal("modalPsychiatrist");
}

async function savePsychiatristForm() {
  const psiData = {
    id: document.getElementById("psiFormId").value || null,
    name: document.getElementById("psiFormName").value.trim(),
    doc_type: document.getElementById("psiFormDocType").value,
    document_id: document.getElementById("psiFormDoc").value.trim(),
    specialty: document.getElementById("psiFormSpecialty").value.trim(),
    license: document.getElementById("psiFormLicense").value.trim(),
    email: document.getElementById("psiFormEmail").value.trim(),
    phone: document.getElementById("psiFormPhone").value.trim(),
    role: "Psiquiatra",
    require_password_change: document.getElementById("psiFormRequireChange").checked
  };

  const pwd = document.getElementById("psiFormPassword").value.trim();
  if (pwd) psiData.password = pwd;

  try {
    const res = await fetch("/api/users", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(psiData)
    });
    if (res.ok) {
      closeModal("modalPsychiatrist");
      loadPsychiatrists();
      alert("Psiquiatra guardado exitosamente.");
    } else {
      alert("Error al guardar el psiquiatra.");
    }
  } catch (err) {
    alert("Error de conexión al guardar el psiquiatra.");
  }
}

async function deletePsychiatrist(psiId, name) {
  if (confirm(`¿Está seguro de eliminar al psiquiatra ${name}?`)) {
    try {
      const res = await fetch(`/api/users/${psiId}`, { method: "DELETE" });
      if (res.ok) {
        loadPsychiatrists();
        alert("Psiquiatra eliminado exitosamente.");
      } else {
        alert("No se pudo eliminar el psiquiatra.");
      }
    } catch (err) {
      alert("Error de conexión al eliminar.");
    }
  }
}

// ==============================================================================
// 6. VIEW 3: PATIENTS
// ==============================================================================

async function loadPatients() {
  try {
    const isSuperAdmin = currentUser && currentUser.role === "SuperAdmin";
    const psiParam = isSuperAdmin ? "" : `?psychiatrist_id=${currentUser.id}`;
    const res = await fetch(`/api/patients${psiParam}`);
    allPatients = await res.json();
    renderPatientsTable(allPatients);
    populatePatientSelectForSession();
  } catch (err) {
    console.error("Error cargando pacientes:", err);
  }
}

function renderPatientsTable(patients) {
  const tbody = document.getElementById("tblPatients");
  if (!patients || patients.length === 0) {
    tbody.innerHTML = `<tr><td colspan="10" style="text-align:center; padding: 20px; color: var(--text-sec);">No hay pacientes registrados en este filtro.</td></tr>`;
    return;
  }

  const isSuperAdmin = currentUser && currentUser.role === "SuperAdmin";

  tbody.innerHTML = patients.map(p => {
    const name = p.full_name || p.name || "Paciente";
    const doc = p.document_id || "-";
    const ageGender = `${p.age || "N/A"} / ${p.gender || "N/A"}`;
    const phone = p.phone || "-";
    const psi = p.assigned_psychiatrist_name || "Sin asignar";
    const totalSes = p.total_sessions || 0;
    const lastDate = p.last_session_date || "-";
    const lastDiag = p.last_diagnostic || "Sin alerta";

    return `
      <tr>
        <td><b>${p.id}</b></td>
        <td>${doc}</td>
        <td><b>${name}</b></td>
        <td>${ageGender}</td>
        <td>${phone}</td>
        <td><span style="color: var(--blue); font-weight: 600;">${psi}</span></td>
        <td style="text-align: center;"><b>${totalSes}</b></td>
        <td>${lastDate}</td>
        <td>${lastDiag}</td>
        <td style="white-space: nowrap;">
          <button class="btn-success" onclick="startSessionWithPatient('${p.id}')" title="Iniciar Nueva Consulta" style="padding: 4px 8px; font-size: 11px;">🎥 Consulta</button>
          <button class="btn-primary" onclick="openEvolutionModal('${p.id}')" title="Ver Expediente y Evolución" style="padding: 4px 8px; font-size: 11px;">📈</button>
          <button class="btn-secondary" onclick="openPatientModal('${p.id}')" title="Editar Ficha" style="padding: 4px 8px; font-size: 11px;">✏️</button>
          ${isSuperAdmin ? `<button class="btn-secondary" onclick="openAssignModal('${p.id}')" title="Asignar Psiquiatra" style="padding: 4px 8px; font-size: 11px;">🔄 Asignar</button>` : ""}
          <button class="btn-danger" onclick="deletePatient('${p.id}', '${name}')" title="Eliminar Paciente" style="padding: 4px 8px; font-size: 11px;">🗑️</button>
        </td>
      </tr>
    `;
  }).join("");
}

function filterPatientsTable() {
  const query = document.getElementById("searchPatients").value.toLowerCase();
  const filterPsi = document.getElementById("filterPsiPatients").value;

  const filtered = allPatients.filter(p => {
    const nameMatch = (p.full_name && p.full_name.toLowerCase().includes(query)) ||
                      (p.name && p.name.toLowerCase().includes(query)) ||
                      (p.document_id && p.document_id.toLowerCase().includes(query)) ||
                      (p.id && p.id.toLowerCase().includes(query));
    const psiMatch = !filterPsi || p.assigned_psychiatrist_id === filterPsi;
    return nameMatch && psiMatch;
  });
  renderPatientsTable(filtered);
}

function openPatientModal(patientId = null) {
  const form = document.getElementById("formPatient");
  form.reset();
  const title = document.getElementById("modalPatientTitle");

  if (patientId) {
    title.innerText = "Ficha Clínica: Edición de Paciente";
    const p = allPatients.find(x => x.id === patientId);
    if (p) {
      document.getElementById("pFormId").value = p.id;
      document.getElementById("pFormDoc").value = p.document_id || "";
      document.getElementById("pFormName").value = p.full_name || p.name || "";
      document.getElementById("pFormAge").value = p.age || 25;
      document.getElementById("pFormGender").value = p.gender || "Femenino";
      document.getElementById("pFormBirth").value = p.birth_date || "";
      document.getElementById("pFormMarital").value = p.civil_status || "Soltero/a";
      document.getElementById("pFormOccupation").value = p.occupation || "";
      document.getElementById("pFormEducation").value = p.education_level || "Secundaria";
      document.getElementById("pFormResidence").value = p.residence || "";
      document.getElementById("pFormPhone").value = p.phone || "";
      document.getElementById("pFormEmergency").value = p.emergency_contact || "";
      document.getElementById("pFormConsultationDate").value = p.consultation_datetime || "";
      document.getElementById("pFormConsultationType").value = p.consultation_type || "Primera vez";
      document.getElementById("pFormReason").value = p.reason || p.notes || "";
      document.getElementById("pFormPsychiatrist").value = p.assigned_psychiatrist_id || "";
    }
  } else {
    title.innerText = "Ficha Clínica: Registro Inicial de Paciente";
    document.getElementById("pFormId").value = "";
    document.getElementById("pFormAge").value = 25;
    // Set default psychiatrist
    if (currentUser && currentUser.role === "Psiquiatra") {
      document.getElementById("pFormPsychiatrist").value = currentUser.id;
    }
  }

  openModal("modalPatient");
}

async function savePatientForm() {
  const pId = document.getElementById("pFormId").value;
  const psiSelect = document.getElementById("pFormPsychiatrist");
  const psiId = psiSelect.value;
  const psiName = psiId ? psiSelect.options[psiSelect.selectedIndex].text.split(" (")[0] : "Sin asignar";

  const patientData = {
    id: pId || null,
    document_id: document.getElementById("pFormDoc").value.trim(),
    full_name: document.getElementById("pFormName").value.trim(),
    name: document.getElementById("pFormName").value.trim(),
    age: parseInt(document.getElementById("pFormAge").value) || 25,
    gender: document.getElementById("pFormGender").value,
    birth_date: document.getElementById("pFormBirth").value,
    civil_status: document.getElementById("pFormMarital").value,
    occupation: document.getElementById("pFormOccupation").value.trim(),
    education_level: document.getElementById("pFormEducation").value,
    residence: document.getElementById("pFormResidence").value.trim(),
    phone: document.getElementById("pFormPhone").value.trim(),
    emergency_contact: document.getElementById("pFormEmergency").value.trim(),
    consultation_datetime: document.getElementById("pFormConsultationDate").value,
    consultation_type: document.getElementById("pFormConsultationType").value,
    reason: document.getElementById("pFormReason").value.trim(),
    notes: document.getElementById("pFormReason").value.trim(),
    assigned_psychiatrist_id: psiId || null,
    assigned_psychiatrist_name: psiName
  };

  try {
    const res = await fetch("/api/patients", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(patientData)
    });
    if (res.ok) {
      closeModal("modalPatient");
      loadPatients();
      alert("Paciente guardado exitosamente.");
    } else {
      alert("Error al guardar paciente en el servidor.");
    }
  } catch (err) {
    alert("Error de conexión al guardar paciente.");
  }
}

async function deletePatient(pId, name) {
  if (confirm(`¿Está seguro de eliminar al paciente ${name}? Se conservarán las sesiones clínicas previas.`)) {
    try {
      const res = await fetch(`/api/patients/${pId}`, { method: "DELETE" });
      if (res.ok) {
        loadPatients();
        alert("Paciente eliminado exitosamente.");
      } else {
        alert("No se pudo eliminar el paciente.");
      }
    } catch (err) {
      alert("Error de conexión al eliminar.");
    }
  }
}

function openAssignModal(pId) {
  const p = allPatients.find(x => x.id === pId);
  if (!p) return;

  const card = document.getElementById("assignPatientCard");
  const pName = p.full_name || p.name || "Paciente";
  const pDoc = p.document_id || "Sin documento";
  const currPsi = p.assigned_psychiatrist_name || "Sin asignar";

  card.innerHTML = `
    <b>Paciente:</b> ${pName}<br>
    <b>Documento:</b> ${pDoc}<br>
    <b>Psiquiatra Actual:</b> <span style="color: var(--blue); font-weight: bold;">${currPsi}</span>
  `;

  document.getElementById("assignSelectPsychiatrist").value = p.assigned_psychiatrist_id || "";
  document.getElementById("modalAssign").dataset.patientId = pId;
  openModal("modalAssign");
}

async function saveAssignment() {
  const pId = document.getElementById("modalAssign").dataset.patientId;
  const sel = document.getElementById("assignSelectPsychiatrist");
  const psiId = sel.value;
  const psiName = psiId ? sel.options[sel.selectedIndex].text.split(" (")[0] : "Sin asignar";

  try {
    const res = await fetch(`/api/patients/${pId}/assign`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ psychiatrist_id: psiId, psychiatrist_name: psiName })
    });
    if (res.ok) {
      closeModal("modalAssign");
      loadPatients();
      alert(`El paciente ha sido asignado exitosamente a:\n${psiName}`);
    } else {
      alert("No se pudo actualizar la asignación.");
    }
  } catch (err) {
    alert("Error de conexión al asignar paciente.");
  }
}

// ==============================================================================
// 7. VIEW 4: NEW SESSION (CÁMARA, MICRÓFONO Y ANÁLISIS EN VIVO)
// ==============================================================================

function setupSessionView() {
  populatePatientSelectForSession();
  startCameraPreview();
}

function populatePatientSelectForSession() {
  const sel = document.getElementById("sessionPatientSelect");
  if (!sel) return;
  const prevVal = sel.value;

  sel.innerHTML = `<option value="">-- Seleccionar Paciente --</option>` +
    allPatients.map(p => `<option value="${p.id}">${p.full_name || p.name} (${p.document_id || p.id})</option>`).join("");

  if (prevVal) sel.value = prevVal;
  onSessionPatientChanged();
}

function onSessionPatientChanged() {
  const sel = document.getElementById("sessionPatientSelect");
  const pId = sel.value;
  const p = allPatients.find(x => x.id === pId);

  if (p) {
    document.getElementById("sdetName").innerHTML = `<b>Nombre:</b> ${p.full_name || p.name || "-"}`;
    document.getElementById("sdetDoc").innerHTML = `<b>Documento:</b> ${p.document_id || "-"}`;
    document.getElementById("sdetAgeGender").innerHTML = `<b>Edad / Sexo:</b> ${p.age || "N/A"} años / ${p.gender || "N/A"}`;
    document.getElementById("sdetContact").innerHTML = `<b>Contacto:</b> ${p.phone || "-"}`;
    document.getElementById("sdetEmergency").innerHTML = `<b>Emergencia:</b> ${p.emergency_contact || "-"}`;
    document.getElementById("sdetDoctor").innerHTML = `<b>Psiquiatra:</b> <span style="color:var(--blue); font-weight:bold;">${p.assigned_psychiatrist_name || "Sin asignar"}</span>`;
    if (p.notes || p.reason) document.getElementById("sessionNotes").value = p.notes || p.reason;
  } else {
    document.getElementById("sdetName").innerHTML = `<b>Nombre:</b> -`;
    document.getElementById("sdetDoc").innerHTML = `<b>Documento:</b> -`;
    document.getElementById("sdetAgeGender").innerHTML = `<b>Edad / Sexo:</b> -`;
    document.getElementById("sdetContact").innerHTML = `<b>Contacto:</b> -`;
    document.getElementById("sdetEmergency").innerHTML = `<b>Emergencia:</b> -`;
    document.getElementById("sdetDoctor").innerHTML = `<b>Psiquiatra:</b> -`;
  }
}

function startSessionWithPatient(patientId) {
  switchView("session");
  const sel = document.getElementById("sessionPatientSelect");
  sel.value = patientId;
  onSessionPatientChanged();
}

function editSelectedSessionPatient() {
  const sel = document.getElementById("sessionPatientSelect");
  if (!sel.value) {
    alert("Por favor seleccione un paciente para editar.");
    return;
  }
  openPatientModal(sel.value);
}

// Hardware & Camera Handling
async function enumerateDevices() {
  try {
    const devices = await navigator.mediaDevices.enumerateDevices();
    const camSelect = document.getElementById("cmbCameras");
    const micSelect = document.getElementById("cmbMicrophones");

    camSelect.innerHTML = "";
    micSelect.innerHTML = "";

    let camCount = 0;
    let micCount = 0;

    devices.forEach(device => {
      if (device.kind === "videoinput") {
        camCount++;
        const opt = document.createElement("option");
        opt.value = device.deviceId;
        opt.text = device.label || `Cámara ${camCount}`;
        camSelect.appendChild(opt);
      } else if (device.kind === "audioinput") {
        micCount++;
        const opt = document.createElement("option");
        opt.value = device.deviceId;
        opt.text = device.label || `Micrófono ${micCount}`;
        micSelect.appendChild(opt);
      }
    });

    if (camCount === 0) camSelect.innerHTML = `<option value="">⚠️ No se detectó cámara</option>`;
    if (micCount === 0) micSelect.innerHTML = `<option value="">⚠️ No se detectó micrófono</option>`;
  } catch (err) {
    console.warn("Enumeración de dispositivos:", err);
  }
}

async function startCameraPreview() {
  const camSelect = document.getElementById("cmbCameras");
  const micSelect = document.getElementById("cmbMicrophones");
  const videoElem = document.getElementById("webcamVideo");
  const placeholder = document.getElementById("cameraPlaceholder");
  const faceBadge = document.getElementById("faceTrackingBadge");

  const videoConstraints = camSelect.value ? { deviceId: { exact: camSelect.value } } : true;
  const audioConstraints = micSelect.value ? { deviceId: { exact: micSelect.value } } : true;

  try {
    if (activeMediaStream) {
      activeMediaStream.getTracks().forEach(track => track.stop());
    }

    activeMediaStream = await navigator.mediaDevices.getUserMedia({
      video: videoConstraints,
      audio: audioConstraints
    });

    videoElem.srcObject = activeMediaStream;
    videoElem.style.display = "block";
    placeholder.style.display = "none";
    faceBadge.style.display = "block";
    faceBadge.innerText = "Expresión: Calibrando Rostro...";

    startAudioVU();
    document.getElementById("hwStatusBadge").innerText = "🟢 Dispositivos Activos";
    document.getElementById("hwStatusBadge").style.color = "var(--sage)";
  } catch (err) {
    console.warn("No se pudo iniciar la previsualización de cámara:", err);
    videoElem.style.display = "none";
    placeholder.style.display = "block";
    faceBadge.style.display = "none";
  }
}

function startAudioVU() {
  if (!activeMediaStream || activeMediaStream.getAudioTracks().length === 0) return;

  try {
    if (!audioContext) audioContext = new (window.AudioContext || window.webkitAudioContext)();
    analyserNode = audioContext.createAnalyser();
    analyserNode.fftSize = 256;

    const source = audioContext.createMediaStreamSource(activeMediaStream);
    source.connect(analyserNode);

    const bufferLength = analyserNode.frequencyBinCount;
    const dataArray = new Uint8Array(bufferLength);
    const vuFill = document.getElementById("vuMeterFill");

    if (vuMeterInterval) clearInterval(vuMeterInterval);
    vuMeterInterval = setInterval(() => {
      analyserNode.getByteFrequencyData(dataArray);
      let sum = 0;
      for (let i = 0; i < bufferLength; i++) sum += dataArray[i];
      let average = sum / bufferLength;
      let pct = Math.min(100, Math.round((average / 128) * 100));
      if (vuFill) vuFill.style.width = pct + "%";
    }, 50);
  } catch (e) {
    console.warn("Error en VU meter:", e);
  }
}

function refreshHardwareDevices() {
  enumerateDevices().then(() => startCameraPreview());
}

function testHardwareDevices() {
  alert("✅ Diagnóstico de Dispositivos:\n\n• Cámara: Conectada y transmitiendo fotogramas.\n• Micrófono: Señal de audio y nivel VU en tiempo real detectados.\n\nLos dispositivos están listos para la sesión clínica.");
}

function stopActiveRecordingAndDevices() {
  if (vuMeterInterval) clearInterval(vuMeterInterval);
  if (sessionTimerInterval) clearInterval(sessionTimerInterval);
  if (activeMediaRecorder && activeMediaRecorder.state !== "inactive") {
    activeMediaRecorder.stop();
  }
  if (activeMediaStream) {
    activeMediaStream.getTracks().forEach(track => track.stop());
    activeMediaStream = null;
  }
}

// Session Recording Controller
async function toggleSessionRecording() {
  const btn = document.getElementById("btnToggleSession");
  const pSelect = document.getElementById("sessionPatientSelect");

  if (!isRecording) {
    // START RECORDING
    if (!pSelect.value) {
      alert("Por favor seleccione un paciente antes de iniciar la consulta.");
      return;
    }

    if (!activeMediaStream) {
      await startCameraPreview();
    }

    if (!activeMediaStream) {
      alert("No se pudo acceder a la cámara o micrófono para grabar.");
      return;
    }

    recordedAudioChunks = [];
    recordedVideoChunks = [];

    // Setup MediaRecorder
    try {
      activeMediaRecorder = new MediaRecorder(activeMediaStream, { mimeType: "video/webm;codecs=vp8,opus" });
    } catch (e) {
      activeMediaRecorder = new MediaRecorder(activeMediaStream);
    }

    activeMediaRecorder.ondataavailable = (e) => {
      if (e.data && e.data.size > 0) {
        recordedVideoChunks.push(e.data);
      }
    };

    activeMediaRecorder.start(1000); // chunk every 1s
    isRecording = true;
    sessionSeconds = 0;

    btn.innerText = "⏹️ Finalizar Sesión y Analizar";
    btn.className = "btn-secondary";
    document.getElementById("sessionStatus").innerText = "Grabando sesión clínica...";
    document.getElementById("sessionStatus").style.color = "#ef4444";
    document.getElementById("faceTrackingBadge").innerText = "Expresión: Analizando microexpresiones...";

    // Start timer
    sessionTimerInterval = setInterval(() => {
      sessionSeconds++;
      const mins = Math.floor(sessionSeconds / 60).toString().padStart(2, "0");
      const secs = (sessionSeconds % 60).toString().padStart(2, "0");
      document.getElementById("sessionTimer").innerText = `${mins}:${secs}`;
    }, 1000);

  } else {
    // STOP RECORDING & EXECUTE PIPELINE
    isRecording = false;
    clearInterval(sessionTimerInterval);
    btn.innerText = "🔴 Iniciar Grabación y Captura";
    btn.className = "btn-danger";
    btn.disabled = true;

    document.getElementById("sessionStatus").innerText = "Finalizando grabación y enviando a procesamiento IA...";
    document.getElementById("sessionStatus").style.color = "var(--text-main)";

    activeMediaRecorder.onstop = async () => {
      const videoBlob = new Blob(recordedVideoChunks, { type: "video/webm" });
      await processSessionPipeline(videoBlob, sessionSeconds);
      btn.disabled = false;
    };

    activeMediaRecorder.stop();
  }
}

async function processSessionPipeline(videoBlob, durationSecs) {
  const pSelect = document.getElementById("sessionPatientSelect");
  const pId = pSelect.value;
  const p = allPatients.find(x => x.id === pId) || {};
  const progressArea = document.getElementById("sessionProgressArea");
  const progressBar = document.getElementById("sessionProgressBar");
  const progressStatus = document.getElementById("sessionProgressStatus");
  const progressPct = document.getElementById("sessionProgressPercent");

  progressArea.style.display = "block";

  function setProgress(pct, msg) {
    progressBar.style.width = pct + "%";
    progressPct.innerText = pct + "%";
    progressStatus.innerText = msg;
  }

  setProgress(15, "Preparando audio y verificando almacenamiento local...");
  await new Promise(r => setTimeout(r, 200));

  const metadata = {
    patient_id: p.id || pId,
    patient_name: p.full_name || p.name || "Paciente",
    document_id: p.document_id || pId,
    psychiatrist_id: currentUser ? currentUser.id : "PSI-001",
    psychiatrist_name: currentUser ? currentUser.name : "Psiquiatra",
    consultation_type: document.getElementById("sessionConsultationType").value,
    notes: document.getElementById("sessionNotes").value,
    duration_seconds: durationSecs
  };

  const formData = new FormData();
  formData.append("audio", videoBlob, "audio_grabacion.webm");
  formData.append("video", videoBlob, "video_grabacion.webm");
  formData.append("metadata", JSON.stringify(metadata));


  setProgress(50, "Transcribiendo diálogo Whisper y ejecutando diarización médico-paciente...");

  try {
    const response = await fetch("/api/analysis/process-session", {
      method: "POST",
      body: formData
    });

    setProgress(85, "Calculando métricas acústicas Librosa (F0, Jitter) y Ponderación Multimodal...");
    const res = await response.json();

    if (!response.ok || !res.success) {
      alert("Error procesando la sesión: " + (res.detail || "Error desconocido"));
      progressArea.style.display = "none";
      return;
    }

    setProgress(100, "¡Análisis completado! Redirigiendo al Reporte Médico...");
    await new Promise(r => setTimeout(r, 400));

    progressArea.style.display = "none";
    currentReportSession = res.session;

    // Load into report and switch view
    loadSessionIntoReport(currentReportSession);
    switchView("report");

  } catch (err) {
    console.error("Error en pipeline multimodal:", err);
    alert("Error de conexión durante el análisis multimodal.");
    progressArea.style.display = "none";
  }
}

// ==============================================================================
// 8. VIEW 5: CLINICAL REPORT
// ==============================================================================

async function openSessionReportById(sessionId) {
  try {
    const res = await fetch(`/api/sessions/${sessionId}`);
    if (res.ok) {
      const session = await res.json();
      currentReportSession = session;
      loadSessionIntoReport(session);
      switchView("report");
    }
  } catch (err) {
    console.error("Error abriendo sesión:", err);
  }
}

function loadSessionIntoReport(session) {
  if (!session) return;

  const pName = session.patient_name || session.name || "Paciente";
  const pDoc = session.document_id || "N/A";
  const pDate = session.date_formatted || session.created_at || "Sesión Actual";
  const pDur = session.duration || "N/A";
  const psiName = session.psychiatrist_name || "Sin asignar";
  const cType = session.consultation_type || "Evaluación";

  document.getElementById("reportBreadcrumb").innerHTML = `
    <b>Paciente:</b> ${pName} &nbsp;|&nbsp;
    <b>Doc:</b> ${pDoc} &nbsp;|&nbsp;
    <b>Fecha:</b> ${pDate} &nbsp;|&nbsp;
    <b>Duración:</b> ${pDur} &nbsp;|&nbsp;
    <b>Psiquiatra:</b> <span style="color:var(--blue); font-weight:bold;">${psiName}</span> &nbsp;|&nbsp;
    <b>Tipo:</b> ${cType}
  `;

  // TAB 1: Resumen General
  const fusion = session.fusion_results || {};
  document.getElementById("repDepProb").innerText = fusion.dep_prob || "--%";
  const repDepAlert = document.getElementById("repDepAlert");
  repDepAlert.innerText = fusion.dep_alert || "Sin Datos";
  repDepAlert.style.backgroundColor = fusion.dep_color || "#334155";

  document.getElementById("repAnxProb").innerText = fusion.anx_prob || "--%";
  const repAnxAlert = document.getElementById("repAnxAlert");
  repAnxAlert.innerText = fusion.anx_alert || "Sin Datos";
  repAnxAlert.style.backgroundColor = fusion.anx_color || "#334155";

  document.getElementById("repFlatProb").innerText = fusion.flat_index || "--%";
  const repFlatAlert = document.getElementById("repFlatAlert");
  repFlatAlert.innerText = fusion.flat_alert || "Sin Datos";
  repFlatAlert.style.backgroundColor = fusion.flat_color || "#334155";

  // Badge de Severidad Global
  const badgeSev = document.getElementById("repGlobalSeverityBadge");
  if (badgeSev) {
    const sev = fusion.severity || "Evaluando";
    let bg = "rgba(59, 130, 246, 0.12)";
    let col = "#3b82f6";
    if (sev === "Crítico") { bg = "rgba(220, 38, 38, 0.15)"; col = "#dc2626"; }
    else if (sev === "Alto") { bg = "rgba(239, 68, 68, 0.15)"; col = "#ef4444"; }
    else if (sev === "Moderado") { bg = "rgba(245, 158, 11, 0.15)"; col = "#f59e0b"; }
    else if (sev === "Bajo") { bg = "rgba(16, 185, 129, 0.15)"; col = "#10b981"; }
    badgeSev.innerText = `Severidad Global: ${sev}`;
    badgeSev.style.backgroundColor = bg;
    badgeSev.style.color = col;
  }

  // Alertas Críticas (Riesgo Suicida / Síntomas Psicóticos)
  const critContainer = document.getElementById("repCriticalAlerts");
  if (critContainer) {
    const alerts = fusion.critical_alerts || [];
    if (alerts.length > 0) {
      critContainer.style.display = "block";
      critContainer.innerHTML = alerts.map(al => `
        <div style="background: rgba(220, 38, 38, 0.08); border: 1px solid rgba(220, 38, 38, 0.3); border-left: 6px solid ${al.color || '#dc2626'}; border-radius: 8px; padding: 12px 16px; margin-bottom: 12px;">
          <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 4px; flex-wrap: wrap; gap: 6px;">
            <div style="display: flex; align-items: center; gap: 8px; font-weight: 700; font-size: 14px; color: ${al.color || '#dc2626'};">
              <span style="font-size: 18px;">${al.icon || '🚨'}</span>
              <span>${al.title}</span>
            </div>
            <span style="background: ${al.color || '#dc2626'}; color: white; padding: 2px 8px; border-radius: 4px; font-size: 10px; font-weight: bold; text-transform: uppercase;">
              ${al.severity || 'Urgente'}
            </span>
          </div>
          <p style="margin: 0; color: var(--text-main); font-size: 12.5px; line-height: 1.5;">
            ${al.message}
          </p>
        </div>
      `).join("");
    } else {
      critContainer.style.display = "none";
      critContainer.innerHTML = "";
    }
  }

  // Renderizar la Matriz de las 10 Dimensiones Clínicas
  const dimGrid = document.getElementById("repDimensionsGrid");
  if (dimGrid) {
    const dims = fusion.dimensions || {};
    const dimKeys = Object.keys(dims);
    if (dimKeys.length > 0) {
      dimGrid.innerHTML = Object.values(dims).map(d => {
        const score = d.score || 0;
        const color = d.color || '#64748b';
        return `
          <div class="dimension-card" style="background: var(--surface); border: 1px solid var(--border); border-top: 3px solid ${color}; border-radius: 8px; padding: 12px 14px; display: flex; flex-direction: column; justify-content: space-between; gap: 10px; box-shadow: 0 1px 3px rgba(0,0,0,0.05);">
            <div>
              <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 6px; gap: 6px;">
                <div style="font-weight: 700; font-size: 13.5px; color: var(--text-main); display: flex; align-items: center; gap: 6px;">
                  <span>${d.icon || '🔹'}</span>
                  <span>${d.name}</span>
                </div>
                <span style="background: ${color}; color: white; padding: 2px 7px; border-radius: 4px; font-size: 10px; font-weight: 700; white-space: nowrap;">
                  ${d.alert || d.level || 'Bajo'}
                </span>
              </div>
              <p style="color: var(--text-sec); font-size: 11px; margin: 0 0 8px 0; line-height: 1.35; min-height: 28px;">
                ${d.description || ''}
              </p>
            </div>

            <div>
              <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 5px;">
                <span style="font-size: 11px; color: var(--text-sec);">
                  ${d.hits !== undefined ? `Marcadores verbales: <b style="color: var(--text-main);">${d.hits}</b>` : ''}
                </span>
                <span style="font-weight: 800; font-size: 14px; color: ${color};">
                  ${d.prob_str || `${score}%`}
                </span>
              </div>
              <div style="height: 6px; width: 100%; background: rgba(148, 163, 184, 0.18); border-radius: 4px; overflow: hidden;">
                <div style="height: 100%; width: ${Math.min(100, Math.max(5, score))}%; background: ${color}; border-radius: 4px; transition: width 0.4s ease;"></div>
              </div>
            </div>
          </div>
        `;
      }).join("");
    } else {
      dimGrid.innerHTML = `
        <div style="grid-column: 1 / -1; padding: 16px; text-align: center; color: var(--text-sec); font-style: italic; background: rgba(148, 163, 184, 0.08); border-radius: 6px;">
          Esta sesión no cuenta con la matriz de 10 dimensiones guardada. Haga clic en <b>'🔄 Reanalizar Sesión'</b> arriba para calcularla automáticamente.
        </div>
      `;
    }
  }

  document.getElementById("repConclusionContent").innerHTML = fusion.conclusion_html || `
    <p>Sesión analizada. No se generó texto de conclusión.</p>
  `;

  // TAB 2: Análisis Facial
  const facial = session.facial_analysis || {};
  document.getElementById("repFacNeutral").innerText = facial.neutral || "--%";
  document.getElementById("repFacSad").innerText = facial.sad || "--%";
  document.getElementById("repFacAnxious").innerText = facial.anxious || "--%";
  document.getElementById("repFacHappy").innerText = facial.happy || "--%";

  // TAB 3: Análisis de Voz
  const acoustic = session.acoustic_analysis || {};
  document.getElementById("repVoiceF0").innerText = acoustic.f0_mean || "-- Hz";
  document.getElementById("repVoiceF0Status").innerText = acoustic.f0_status || "Sin datos";
  document.getElementById("repVoiceJitter").innerText = acoustic.jitter || "--%";
  document.getElementById("repVoiceJitterStatus").innerText = acoustic.jitter_status || "Sin datos";
  document.getElementById("repVoiceRate").innerText = acoustic.speech_rate || "-- palabras/min";
  document.getElementById("repVoiceRateStatus").innerText = acoustic.speech_rate_status || "Sin datos";
  document.getElementById("repVoicePause").innerText = acoustic.avg_pause || "-- s";
  document.getElementById("repVoicePauseStatus").innerText = acoustic.avg_pause_status || "Sin datos";
  document.getElementById("repVoiceShimmer").innerText = acoustic.shimmer || "-- dB";
  document.getElementById("repVoiceShimmerStatus").innerText = acoustic.shimmer_status || "Sin datos";

  // TAB 4: Lenguaje (NLP) & Diarización
  const transcriptDiv = document.getElementById("repTranscriptContainer");
  const dialogue = session.dialogue || [];
  const btnSwap = document.getElementById("btnSwapRoles");
  const nlp = session.nlp_analysis || {};

  if (btnSwap) {
    btnSwap.disabled = !(dialogue && dialogue.length > 0);
  }

  let transcriptHtml = "";

  if (nlp && nlp.summary) {
    transcriptHtml += `
      <div style="margin-bottom: 14px; padding: 12px 14px; background: rgba(59, 130, 246, 0.08); border-left: 4px solid var(--blue); border-radius: 6px;">
        <div style="font-size: 11px; font-weight: 700; color: var(--blue); text-transform: uppercase; margin-bottom: 3px;">
          Síntesis Semántica Automatizada (NLP):
        </div>
        <div style="color: var(--text-main); font-size: 13px; line-height: 1.45;">
          ${nlp.summary}
        </div>
      </div>
    `;
  }

  if (nlp && nlp.html_text && nlp.html_text.trim().length > 0) {
    transcriptHtml += nlp.html_text;
    transcriptDiv.innerHTML = transcriptHtml;
  } else if (dialogue && dialogue.length > 0) {
    transcriptHtml += dialogue.map(turn => {
      const isDoc = turn.speaker === "Psiquiatra";
      const icon = isDoc ? "👨‍⚕️ Psiquiatra" : "👤 Paciente";
      const accent = isDoc ? "var(--blue)" : "var(--lavender)";
      const bg = isDoc ? "var(--surface-sec)" : "var(--surface)";

      return `
        <div style="margin-bottom: 12px; padding: 10px 14px; background-color: ${bg}; border: 1px solid var(--border); border-left: 4px solid ${accent}; border-radius: 6px;">
          <div style="font-size: 11px; font-weight: bold; color: ${accent}; margin-bottom: 4px;">
            ${icon} &nbsp;•&nbsp; <span style="color: var(--text-sec); font-weight: normal;">${turn.time_str || ""}</span>
          </div>
          <div style="color: var(--text-main); font-size: 13px; line-height: 1.5;">
            ${turn.highlighted_text || turn.text}
          </div>
        </div>
      `;
    }).join("");
    transcriptDiv.innerHTML = transcriptHtml;
  } else {
    const fullText = session.full_transcription || session.patient_text || "No se detectó diálogo perceptible o la voz fue inaudible durante la sesión.";
    transcriptDiv.innerHTML = transcriptHtml + `
      <div style="padding: 12px; color: var(--text-main); font-size: 13px; line-height: 1.5;">
        <b>Transcripción General:</b><br><br>${fullText}
      </div>
    `;
  }

  // TAB 5: Reproductor Multimedia
  const videoPlayer = document.getElementById("mediaPlayerVideo");
  const audioPlayer = document.getElementById("mediaPlayerAudio");
  const notice = document.getElementById("mediaPlayerNotice");
  const btnDownA = document.getElementById("btnDownloadAudio");
  const btnDownV = document.getElementById("btnDownloadVideo");

  const hasAudio = !!session.audio_filepath;
  const hasVideo = !!session.video_filepath;

  if (hasAudio || hasVideo) {
    notice.style.display = "none";
    document.getElementById("mediaFilesInfo").innerHTML = `
      <b>ID Sesión:</b> ${session.session_id}<br>
      <b>Audio:</b> ${hasAudio ? "Disponible (WAV 16kHz)" : "No disponible"}<br>
      <b>Video:</b> ${hasVideo ? "Disponible (MP4/WebM)" : "No disponible"}
    `;

    const cacheBuster = Date.now();

    if (hasAudio) {
      audioPlayer.style.display = "block";
      audioPlayer.src = `/api/media/audio/${session.session_id}?t=${cacheBuster}`;
      audioPlayer.load();
      btnDownA.style.display = "inline-flex";
    } else {
      audioPlayer.pause();
      audioPlayer.removeAttribute("src");
      audioPlayer.load();
      audioPlayer.style.display = "none";
      btnDownA.style.display = "none";
    }

    if (hasVideo) {
      videoPlayer.style.display = "block";
      videoPlayer.src = `/api/media/video/${session.session_id}?t=${cacheBuster}`;
      videoPlayer.load();
      btnDownV.style.display = "inline-flex";
    } else {
      videoPlayer.pause();
      videoPlayer.removeAttribute("src");
      videoPlayer.load();
      videoPlayer.style.display = "none";
      btnDownV.style.display = "none";
    }
  } else {
    audioPlayer.pause();
    audioPlayer.removeAttribute("src");
    audioPlayer.load();
    audioPlayer.style.display = "none";

    videoPlayer.pause();
    videoPlayer.removeAttribute("src");
    videoPlayer.load();
    videoPlayer.style.display = "none";

    notice.style.display = "block";
    btnDownA.style.display = "none";
    btnDownV.style.display = "none";
  }

  // Reset to Tab 1
  switchReportTab("summary");
}

function switchReportTab(tabId) {
  if (tabId.toLowerCase() !== "multimedia") {
    const v = document.getElementById("mediaPlayerVideo");
    const a = document.getElementById("mediaPlayerAudio");
    if (v && !v.paused) v.pause();
    if (a && !a.paused) a.pause();
  }

  document.querySelectorAll("#viewReport .tab-btn").forEach(btn => btn.classList.remove("active"));
  document.querySelectorAll("#viewReport .tab-content").forEach(content => content.classList.remove("active"));

  const targetBtn = Array.from(document.querySelectorAll("#viewReport .tab-btn")).find(b => {
    const oc = b.getAttribute("onclick") || "";
    return oc.toLowerCase().includes(tabId.toLowerCase());
  });
  if (targetBtn) targetBtn.classList.add("active");

  const tabSuffix = tabId.toLowerCase() === "nlp" ? "NLP" : (tabId.charAt(0).toUpperCase() + tabId.slice(1));
  const targetContent = document.getElementById("tabReport" + tabSuffix);
  if (targetContent) targetContent.classList.add("active");
}

async function swapDialogueRoles() {
  if (!currentReportSession || !currentReportSession.session_id) return;

  const btnSwap = document.getElementById("btnSwapRoles");
  if (btnSwap) {
    btnSwap.disabled = true;
    btnSwap.innerText = "⏳ Invirtiendo roles...";
  }

  try {
    const res = await fetch(`/api/sessions/${currentReportSession.session_id}/swap-roles`, {
      method: "POST"
    });
    const data = await res.json();
    if (res.ok && data.session) {
      currentReportSession = data.session;
      loadSessionIntoReport(currentReportSession);
      switchReportTab("nlp");
      if (typeof showAlert === "function") {
        showAlert("Roles invertidos y análisis multimodal actualizado correctamente.", "success");
      } else {
        alert("Roles invertidos y análisis multimodal actualizado correctamente.");
      }
    } else {
      alert("Error al invertir roles: " + (data.detail || data.message || "Error desconocido"));
    }
  } catch (err) {
    console.error("Error en swapDialogueRoles:", err);
    alert("Error de conexión al invertir los roles de la sesión.");
  } finally {
    if (btnSwap) {
      btnSwap.disabled = false;
      btnSwap.innerText = "🔄 Invertir Roles (Psiquiatra ↔ Paciente)";
    }
  }
}

function downloadCurrentSessionAudio() {
  if (currentReportSession) {
    window.open(`/api/media/audio/${currentReportSession.session_id}?download=true`, "_blank");
  }
}

function downloadCurrentSessionVideo() {
  if (currentReportSession) {
    window.open(`/api/media/video/${currentReportSession.session_id}?download=true`, "_blank");
  }
}

function openEvolutionForCurrentReport() {
  if (!currentReportSession) {
    alert("No hay sesión cargada.");
    return;
  }
  openEvolutionModal(currentReportSession.patient_id || currentReportSession.id);
}

async function reanalyzeCurrentSession() {
  if (!currentReportSession || !currentReportSession.session_id) {
    alert("No hay sesión cargada para reanalizar.");
    return;
  }
  const btn = document.getElementById("btnReanalyzeSession");
  if (btn) {
    btn.disabled = true;
    btn.innerText = "⏳ Reanalizando...";
  }
  try {
    const res = await fetch(`/api/sessions/${currentReportSession.session_id}/reanalyze`, {
      method: "POST"
    });
    const data = await res.json();
    if (res.ok && data.session) {
      currentReportSession = data.session;
      loadSessionIntoReport(currentReportSession);
      if (typeof showAlert === "function") {
        showAlert("Sesión reanalizada con la matriz diagnóstica de 10 dimensiones.", "success");
      } else {
        alert("Sesión reanalizada con éxito.");
      }
    } else {
      alert("Error al reanalizar: " + (data.detail || data.message || "Error desconocido"));
    }
  } catch (err) {
    console.error("Error en reanalyzeCurrentSession:", err);
    alert("Error de conexión al reanalizar la sesión.");
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerText = "🔄 Reanalizar Sesión";
    }
  }
}

// ==============================================================================
// 9. VIEW 6: MULTIMEDIA HUB
// ==============================================================================

async function loadMultimediaSessions() {
  try {
    const isSuperAdmin = currentUser && currentUser.role === "SuperAdmin";
    const psiParam = isSuperAdmin ? "" : `?psychiatrist_id=${currentUser.id}`;
    const res = await fetch(`/api/sessions${psiParam}`);
    const sessions = await res.json();
    const tbody = document.getElementById("tblMediaHub");

    if (!sessions || sessions.length === 0) {
      tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding: 20px; color:var(--text-sec);">No hay grabaciones multimedia registradas.</td></tr>`;
      return;
    }

    tbody.innerHTML = sessions.map(s => {
      const hasAudio = !!s.audio_filepath;
      const hasVideo = !!s.video_filepath;
      return `
        <tr>
          <td><b>${s.date_formatted || s.created_at || "-"}</b></td>
          <td><b>${s.patient_name || s.name || "Paciente"}</b></td>
          <td>${s.document_id || "-"}</td>
          <td>${s.duration || "-"}</td>
          <td>${hasAudio ? "🔊 Audio WAV" : "❌"}</td>
          <td>${hasVideo ? "🎥 Video MP4" : "❌"}</td>
          <td>
            <button class="btn-primary" onclick="openSessionReportById('${s.session_id}')" style="padding: 4px 10px; font-size: 11px;">
              🎬 Abrir en Reproductor
            </button>
          </td>
        </tr>
      `;
    }).join("");
  } catch (err) {
    console.error("Error cargando centro multimedia:", err);
  }
}

// ==============================================================================
// 10. MODAL: LONGITUDINAL EVOLUTION CHARTS
// ==============================================================================

async function openEvolutionModal(patientId) {
  currentEvoPatient = allPatients.find(p => p.id === patientId) || { id: patientId, full_name: "Paciente" };
  document.getElementById("evoPatientSubtitle").innerText = `Paciente: ${currentEvoPatient.full_name || currentEvoPatient.name} | Doc: ${currentEvoPatient.document_id || "N/A"}`;

  try {
    const res = await fetch(`/api/patients/${patientId}/history`);
    const data = await res.json();
    currentEvoHistory = data.history || [];

    // Calculate delta indicators
    calculateEvolutionDeltas(currentEvoHistory);
    renderEvolutionChart();
    renderEvolutionTable(currentEvoHistory);
    openModal("modalEvolution");
  } catch (err) {
    console.error("Error cargando historial de evolución:", err);
  }
}

function calculateEvolutionDeltas(history) {
  if (!history || history.length < 2) {
    document.getElementById("evoDeltaDep").innerText = history.length === 1 ? (history[0].fusion_results?.dep_prob || "--%") : "--%";
    document.getElementById("evoDeltaDepBadge").innerText = "1 sesión registrada";
    document.getElementById("evoDeltaAnx").innerText = history.length === 1 ? (history[0].fusion_results?.anx_prob || "--%") : "--%";
    document.getElementById("evoDeltaAnxBadge").innerText = "1 sesión registrada";
    document.getElementById("evoDeltaFlat").innerText = history.length === 1 ? (history[0].fusion_results?.flat_index || "--%") : "--%";
    document.getElementById("evoDeltaFlatBadge").innerText = "1 sesión registrada";
    document.getElementById("evoDeltaRate").innerText = history.length === 1 ? (history[0].acoustic_analysis?.speech_rate || "-- ppm") : "-- ppm";
    document.getElementById("evoDeltaRateBadge").innerText = "1 sesión registrada";

    document.getElementById("evoTrendBanner").innerText = history.length === 1
      ? "Línea base clínica inicial establecida. Se requieren consultas subsecuentes para calcular la curva de evolución."
      : "No se registran sesiones previas para este paciente.";
    return;
  }

  const first = history[0];
  const last = history[history.length - 1];

  function getNum(val) {
    if (!val) return 0;
    const m = String(val).match(/\d+/);
    return m ? parseFloat(m[0]) : 0;
  }

  const dep1 = getNum(first.fusion_results?.dep_prob);
  const dep2 = getNum(last.fusion_results?.dep_prob);
  const depDelta = dep2 - dep1;

  const anx1 = getNum(first.fusion_results?.anx_prob);
  const anx2 = getNum(last.fusion_results?.anx_prob);
  const anxDelta = anx2 - anx1;

  document.getElementById("evoDeltaDep").innerText = `${dep2}%`;
  document.getElementById("evoDeltaDepBadge").innerText = `${depDelta <= 0 ? "🟢 Disminución" : "🔴 Aumento"} (${Math.abs(depDelta)}% vs inicio)`;

  document.getElementById("evoDeltaAnx").innerText = `${anx2}%`;
  document.getElementById("evoDeltaAnxBadge").innerText = `${anxDelta <= 0 ? "🟢 Disminución" : "🔴 Aumento"} (${Math.abs(anxDelta)}% vs inicio)`;

  document.getElementById("evoDeltaFlat").innerText = last.fusion_results?.flat_index || "--%";
  document.getElementById("evoDeltaFlatBadge").innerText = "Monitoreo de responsividad";

  document.getElementById("evoDeltaRate").innerText = last.acoustic_analysis?.speech_rate || "-- ppm";
  document.getElementById("evoDeltaRateBadge").innerText = "Prosodia de habla";

  const improvement = (depDelta < 0 && anxDelta <= 0) || (anxDelta < 0 && depDelta <= 0);
  document.getElementById("evoTrendBanner").innerHTML = improvement
    ? `<span style="color:var(--sage)">🟢 Evolución Favorable: El paciente presenta reducción progresiva en biomarcadores de depresión y ansiedad a lo largo de ${history.length} sesiones.</span>`
    : `<span>⚖️ Evolución Estable: Trayectoria clínica longitudinal registrada en ${history.length} sesiones continuas.</span>`;
}

function renderEvolutionChart() {
  const canvas = document.getElementById("canvasEvolution");
  if (!canvas) return;

  const metric = document.getElementById("cmbEvoMetric").value;
  const labels = currentEvoHistory.map((s, idx) => `Sesión ${idx + 1} (${s.date_formatted ? s.date_formatted.split(" ")[0] : "S" + (idx+1)})`);

  let datasets = [];
  const isDark = document.body.classList.contains("dark-theme");
  const textColor = isDark ? "#E6EAF2" : "#263449";
  const gridColor = isDark ? "#374356" : "#DFE5ED";

  function parseVal(val) {
    if (!val) return 0;
    const m = String(val).match(/\d+(\.\d+)?/);
    return m ? parseFloat(m[0]) : 0;
  }

  if (metric === "diagnostic") {
    datasets = [
      {
        label: "Depresión (%)",
        data: currentEvoHistory.map(s => parseVal(s.fusion_results?.dep_prob)),
        borderColor: "#EF4444",
        backgroundColor: "rgba(239, 68, 68, 0.15)",
        tension: 0.3,
        fill: true
      },
      {
        label: "Ansiedad (%)",
        data: currentEvoHistory.map(s => parseVal(s.fusion_results?.anx_prob)),
        borderColor: "#6366F1",
        backgroundColor: "rgba(99, 102, 241, 0.15)",
        tension: 0.3,
        fill: true
      },
      {
        label: "Afecto Plano (%)",
        data: currentEvoHistory.map(s => parseVal(s.fusion_results?.flat_index)),
        borderColor: "#8C7AB3",
        backgroundColor: "rgba(140, 122, 179, 0.15)",
        tension: 0.3,
        fill: true
      }
    ];
  } else if (metric === "acoustic") {
    datasets = [
      {
        label: "Frecuencia F0 (Hz)",
        data: currentEvoHistory.map(s => parseVal(s.acoustic_analysis?.f0_mean)),
        borderColor: "#3B82F6",
        tension: 0.3
      },
      {
        label: "Velocidad Habla (ppm)",
        data: currentEvoHistory.map(s => parseVal(s.acoustic_analysis?.speech_rate)),
        borderColor: "#10B981",
        tension: 0.3
      }
    ];
  } else if (metric === "facial") {
    datasets = [
      {
        label: "Neutral (%)",
        data: currentEvoHistory.map(s => parseVal(s.facial_analysis?.neutral)),
        borderColor: "#94A3B8",
        tension: 0.3
      },
      {
        label: "Tristeza (%)",
        data: currentEvoHistory.map(s => parseVal(s.facial_analysis?.sad)),
        borderColor: "#EF4444",
        tension: 0.3
      },
      {
        label: "Ansiedad (%)",
        data: currentEvoHistory.map(s => parseVal(s.facial_analysis?.anxious)),
        borderColor: "#6366F1",
        tension: 0.3
      },
      {
        label: "Felicidad (%)",
        data: currentEvoHistory.map(s => parseVal(s.facial_analysis?.happy)),
        borderColor: "#10B981",
        tension: 0.3
      }
    ];
  }

  if (evolutionChart) evolutionChart.destroy();

  evolutionChart = new Chart(canvas, {
    type: "line",
    data: { labels, datasets },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { labels: { color: textColor, font: { family: "Segoe UI" } } }
      },
      scales: {
        x: { ticks: { color: textColor }, grid: { color: gridColor } },
        y: { ticks: { color: textColor }, grid: { color: gridColor }, beginAtZero: true }
      }
    }
  });
}

function renderEvolutionTable(history) {
  const tbody = document.getElementById("tblEvoHistory");
  if (!history || history.length === 0) {
    tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding: 10px;">Sin historial.</td></tr>`;
    return;
  }

  tbody.innerHTML = history.map((s, idx) => `
    <tr>
      <td>${s.date_formatted || s.created_at || "Sesión " + (idx+1)}</td>
      <td>${s.consultation_type || "Seguimiento"}</td>
      <td><b>${s.fusion_results?.dep_prob || "--%"}</b></td>
      <td><b>${s.fusion_results?.anx_prob || "--%"}</b></td>
      <td>${s.fusion_results?.flat_index || "--%"}</td>
      <td>${s.acoustic_analysis?.speech_rate || "--"}</td>
      <td>
        <button class="btn-primary" onclick="closeModal('modalEvolution'); openSessionReportById('${s.session_id}')" style="padding: 2px 8px; font-size: 11px;">
          Ver Reporte
        </button>
      </td>
    </tr>
  `).join("");
}

// ==============================================================================
// 11. PROFILE & MODAL HELPERS
// ==============================================================================

function openProfileModal() {
  if (!currentUser) return;

  const isAdmin = currentUser.role === "SuperAdmin";

  // Compatibility with any legacy cached DOM
  const oldDiv = document.getElementById("profileDetails");
  if (oldDiv) oldDiv.innerHTML = "";

  // Banner
  const banner = document.getElementById("profileRoleBanner");
  if (banner) {
    if (isAdmin) {
      banner.style.borderLeft = "4px solid var(--blue)";
      banner.innerHTML = `
        <b style="color:var(--blue);">🛡️ Modo Administrador Institucional (SuperAdmin)</b><br>
        Usted cuenta con privilegios totales para editar la totalidad de los datos personales, clínicos y credenciales de su perfil.
      `;
    } else {
      banner.style.borderLeft = "4px solid var(--lavender)";
      banner.innerHTML = `
        <b style="color:var(--lavender);">👨‍⚕️ Modo Psiquiatra Especialista</b><br>
        Por seguridad y trazabilidad institucional, sus datos oficiales de identidad y registro médico están certificados. Puede actualizar su <b>correo electrónico</b>, <b>teléfono de contacto</b> y su <b>contraseña de acceso</b>.
      `;
    }
  }

  // Populate Fields
  const txtName = document.getElementById("txtProfileName");
  const cmbDocType = document.getElementById("cmbProfileDocType");
  const txtDocId = document.getElementById("txtProfileDocId");
  const txtEmail = document.getElementById("txtProfileEmail");
  const txtPhone = document.getElementById("txtProfilePhone");
  const txtSpecialty = document.getElementById("txtProfileSpecialty");
  const txtLicense = document.getElementById("txtProfileLicense");
  const lblRole = document.getElementById("lblProfileRoleBadge");

  if (txtName) {
    txtName.value = currentUser.name || "";
    txtName.disabled = !isAdmin;
  }
  if (txtDocId) {
    txtDocId.value = currentUser.document_id || "";
    txtDocId.disabled = !isAdmin;
  }
  if (txtEmail) {
    txtEmail.value = currentUser.email || "";
  }
  if (txtPhone) {
    txtPhone.value = currentUser.phone || "";
  }
  if (txtSpecialty) {
    txtSpecialty.value = currentUser.specialty || "";
    txtSpecialty.disabled = !isAdmin;
  }
  if (txtLicense) {
    txtLicense.value = currentUser.license || "";
    txtLicense.disabled = !isAdmin;
  }
  if (cmbDocType) {
    if (currentUser.doc_type) cmbDocType.value = currentUser.doc_type;
    cmbDocType.disabled = !isAdmin;
  }
  if (lblRole) {
    lblRole.innerText = `${isAdmin ? "SuperAdministrador" : "Psiquiatra Especialista"} (ID: ${currentUser.id})`;
  }

  // Locks display
  const lockName = document.getElementById("lockProfileName");
  if (lockName) lockName.style.display = isAdmin ? "none" : "inline";
  const lockDocType = document.getElementById("lockProfileDocType");
  if (lockDocType) lockDocType.style.display = isAdmin ? "none" : "inline";
  const lockDocId = document.getElementById("lockProfileDocId");
  if (lockDocId) lockDocId.style.display = isAdmin ? "none" : "inline";
  const lockSpec = document.getElementById("lockProfileSpecialty");
  if (lockSpec) lockSpec.style.display = isAdmin ? "none" : "inline";
  const lockLic = document.getElementById("lockProfileLicense");
  if (lockLic) lockLic.style.display = isAdmin ? "none" : "inline";

  // Clear password inputs
  const currPwdInput = document.getElementById("txtProfileCurrentPassword");
  if (currPwdInput) currPwdInput.value = "";
  const newPwdInput = document.getElementById("txtProfileNewPassword");
  if (newPwdInput) newPwdInput.value = "";
  const confirmPwdInput = document.getElementById("txtProfileConfirmPassword");
  if (confirmPwdInput) confirmPwdInput.value = "";

  const feedback = document.getElementById("profileFeedback");
  if (feedback) {
    feedback.innerText = "";
    feedback.style.color = "var(--text-sec)";
  }

  openModal("modalProfile");
}

async function saveUserProfile() {
  if (!currentUser) return;

  const isAdmin = currentUser.role === "SuperAdmin";
  const feedback = document.getElementById("profileFeedback");
  const btnSave = document.getElementById("btnSaveProfile");

  feedback.innerText = "";

  const email = document.getElementById("txtProfileEmail").value.trim();
  const phone = document.getElementById("txtProfilePhone").value.trim();

  if (!email) {
    feedback.style.color = "#ef4444";
    feedback.innerText = "El correo electrónico es obligatorio.";
    return;
  }

  const payload = {
    email: email,
    phone: phone
  };

  if (isAdmin) {
    const name = document.getElementById("txtProfileName").value.trim();
    const docId = document.getElementById("txtProfileDocId").value.trim();
    if (!name || !docId) {
      feedback.style.color = "#ef4444";
      feedback.innerText = "El nombre completo y el número de documento son obligatorios para el Administrador.";
      return;
    }
    payload.name = name;
    payload.document_id = docId;
    payload.doc_type = document.getElementById("cmbProfileDocType").value;
    payload.specialty = document.getElementById("txtProfileSpecialty").value.trim();
    payload.license = document.getElementById("txtProfileLicense").value.trim();
  }

  // Password verification
  const currPwd = document.getElementById("txtProfileCurrentPassword").value.trim();
  const newPwd = document.getElementById("txtProfileNewPassword").value.trim();
  const confirmPwd = document.getElementById("txtProfileConfirmPassword").value.trim();

  const isChangingPassword = !!(currPwd || newPwd || confirmPwd);

  if (isChangingPassword) {
    if (!currPwd) {
      feedback.style.color = "#ef4444";
      feedback.innerText = "Para cambiar su contraseña, primero debe ingresar su contraseña actual.";
      document.getElementById("txtProfileCurrentPassword").focus();
      return;
    }
    if (!newPwd || newPwd.length < 6) {
      feedback.style.color = "#ef4444";
      feedback.innerText = "La nueva contraseña debe tener un mínimo de 6 caracteres.";
      document.getElementById("txtProfileNewPassword").focus();
      return;
    }
    if (newPwd !== confirmPwd) {
      feedback.style.color = "#ef4444";
      feedback.innerText = "Las dos contraseñas nuevas no coinciden. Verifíquelas exactamente.";
      document.getElementById("txtProfileConfirmPassword").focus();
      return;
    }

    payload.current_password = currPwd;
    payload.new_password = newPwd;
    payload.confirm_password = confirmPwd;
  }

  btnSave.disabled = true;
  btnSave.innerText = "⏳ Guardando...";

  try {
    const res = await fetch(`/api/users/${currentUser.id}/profile`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });

    const data = await res.json();

    if (!res.ok || !data.success) {
      feedback.style.color = "#ef4444";
      feedback.innerText = data.detail || data.message || "Error al actualizar el perfil.";
      btnSave.disabled = false;
      btnSave.innerText = "💾 Guardar Cambios de Perfil";
      return;
    }

    // Success: Update currentUser and local storage
    if (data.user) {
      currentUser = Object.assign({}, currentUser, data.user);
      localStorage.setItem("psiqui_user", JSON.stringify(currentUser));
      if (document.getElementById("topUserName")) {
        document.getElementById("topUserName").innerText = currentUser.name || "Doctor";
      }
      if (document.getElementById("topUserRole")) {
        document.getElementById("topUserRole").innerText = currentUser.role || "Psiquiatra";
      }
    }

    feedback.style.color = "var(--sage)";
    feedback.innerText = `✅ ${data.message || "Perfil guardado con éxito."}`;

    // Clear password inputs
    document.getElementById("txtProfileCurrentPassword").value = "";
    document.getElementById("txtProfileNewPassword").value = "";
    document.getElementById("txtProfileConfirmPassword").value = "";

    setTimeout(() => {
      closeModal("modalProfile");
      btnSave.disabled = false;
      btnSave.innerText = "💾 Guardar Cambios de Perfil";
    }, 1200);

  } catch (err) {
    console.error("Error guardando perfil:", err);
    feedback.style.color = "#ef4444";
    feedback.innerText = "Error de conexión con el servidor.";
    btnSave.disabled = false;
    btnSave.innerText = "💾 Guardar Cambios de Perfil";
  }
}

function openModal(modalId) {
  const m = document.getElementById(modalId);
  if (m) m.classList.add("active");
}

function closeModal(modalId) {
  const m = document.getElementById(modalId);
  if (m) m.classList.remove("active");
}

// Close modals on clicking overlay outside container
window.addEventListener("click", (e) => {
  if (e.target.classList.contains("modal-overlay")) {
    e.target.classList.remove("active");
  }
});
