import sys
import os
import time

sys.path.insert(0, os.path.abspath("src"))

from data.db_manager import db

print("=== TEST 1: Login with Email vs Document Number ===")
# 1. Login with Email (dannyfernando1012@gmail.com)
admin_rec = db.get_users().get("USR-ADMIN-1")
admin_pwd = admin_rec["password"]
u_email = db.authenticate("dannyfernando1012@gmail.com", admin_pwd)
assert u_email is not None, "Failed email login"
print(f"  [OK] Login with Email: {u_email['name']} ({u_email['role']})")

# 2. Login with Document Number
u_doc = db.authenticate("1065866194", admin_pwd)
assert u_doc is not None, "Failed document login"
assert u_doc["id"] == u_email["id"], "Mismatch between email and doc login"
print(f"  [OK] Login with Document '1065866194': {u_doc['name']} (Doc: {u_doc.get('document_id')})")

print("\n=== TEST 2: Creation of Psychiatrist with Document & First Login Password Flow ===")
new_psi_data = {
    "name": "Dr. Fernando Ruiz",
    "role": "Psiquiatra",
    "doc_type": "C.C. (Cédula de Ciudadanía)",
    "document_id": "80123456",
    "specialty": "Psiquiatría de Enlace y Adicciones",
    "license": "RM-99001",
    "email": "fruiz@psiquiatria.com",
    "phone": "+57 320 111 2233",
    "password": "temp_secret_123",
    "require_password_change": True
}

saved_psi = db.save_user(new_psi_data)
psi_id = saved_psi["id"]
print(f"  [OK] Created psychiatrist: {saved_psi['name']} with ID: {psi_id}")
assert saved_psi.get("document_id") == "80123456"
assert saved_psi.get("require_password_change") is True

# Test login with document number and temp password
auth_first = db.authenticate("80123456", "temp_secret_123")
assert auth_first is not None
assert auth_first.get("require_password_change") is True
print("  [OK] First login with document detected require_password_change == True")

# First login password change flow (enter new password twice and confirm)
new_permanent_password = "PermanentPassword2026!"
db.update_user_password(psi_id, new_permanent_password, require_password_change=False)
print("  [OK] Psychiatrist created new permanent password and confirmed.")

# Test login again with new password
auth_second = db.authenticate("80123456", new_permanent_password)
assert auth_second is not None
assert auth_second.get("require_password_change") is False
print(f"  [OK] Second login with new permanent password: require_password_change == False (Normal Access)")

# Old temp password should fail now
assert db.authenticate("80123456", "temp_secret_123") is None
print("  [OK] Old temporary password no longer works.")

print("\n=== TEST 3: SuperAdmin Modifying Psychiatrist Password ===")
admin_override_password = "SuperAdminReset999!"
db.update_user_password(psi_id, admin_override_password, require_password_change=True)
auth_after_admin_reset = db.authenticate("fruiz@psiquiatria.com", admin_override_password)
assert auth_after_admin_reset is not None
assert auth_after_admin_reset.get("require_password_change") is True
print("  [OK] SuperAdmin reset psychiatrist password; require_password_change is flagged for next login.")

print("\n=== TEST 4: Modifying User Profile (Mi Perfil) ===")
profile_updates = {
    "name": "Dr. Fernando Ruiz Ph.D.",
    "phone": "+57 300 999 8877",
    "specialty": "Neuropsiquiatría Forense y Clínica"
}
updated_profile = db.update_user_profile(psi_id, profile_updates)
assert updated_profile["name"] == "Dr. Fernando Ruiz Ph.D."
assert updated_profile["phone"] == "+57 300 999 8877"
print(f"  [OK] Profile successfully updated: {updated_profile['name']} | Tel: {updated_profile['phone']}")

# Clean up test user
db.delete_user(psi_id)
print("  [OK] Cleaned up temporary test user.")

print("\nALL FEATURE TESTS PASSED SUCCESSFULLY! 100% OK")
