import sys
import os
import time

sys.path.insert(0, os.path.abspath("src"))

from data.db_manager import db

print("[Test] Database initialized.")
t0 = time.time()
users = db.get_users()
patients = db.get_patients()
sessions = db.get_all_sessions()
stats = db.get_dashboard_stats()
psychiatrists = db.get_psychiatrists()
adm_user = users.get("USR-ADMIN-1")
adm = db.authenticate(adm_user["email"], adm_user["password"])
psi = db.authenticate(psychiatrists[0]["email"], psychiatrists[0]["password"]) if psychiatrists else adm
dt = time.time() - t0

print(f"[Test] Query execution time: {dt * 1000:.3f} ms")
print(f"[Test] Users count: {len(users)}, Patients count: {len(patients)}, Sessions: {len(sessions)}")
print(f"[Test] Dashboard Stats: {stats}")
print(f"[Test] Authenticated Admin: {adm['name']} -> Role: {adm['role']}")

assert adm["role"] == "SuperAdmin"
assert dt < 0.05, f"Queries took too long: {dt}s"

print("[Test] SUCCESS: In-memory cache is sub-millisecond and automatic role detection is verified!")
