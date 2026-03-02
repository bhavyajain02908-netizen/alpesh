"""
Seed default roles, permissions, and admin user.
Run once: python seed_data.py
"""

import sys
sys.path.insert(0, ".")

from app.database import SessionLocal
from app.models.role import Role
from app.models.permission import Permission
from app.models.role_permission import RolePermission
from app.models.staff import Staff
from app.services.auth_service import hash_password


def seed():
    db = SessionLocal()

    try:
        # --- Permissions ---
        permission_names = [
            ("manage_staff", "Create, update, deactivate staff accounts"),
            ("manage_roles", "Create and assign roles and permissions"),
            ("manage_training", "Create and assign training modules"),
            ("view_training", "View training modules and progress"),
            ("manage_knowledge", "Add and edit knowledge base content"),
            ("view_knowledge", "View knowledge base content"),
            ("view_reports", "View analytics and performance reports"),
            ("view_dashboard", "Access staff dashboard"),
        ]

        permissions = {}
        for name, desc in permission_names:
            existing = db.query(Permission).filter(Permission.name == name).first()
            if not existing:
                perm = Permission(name=name, description=desc)
                db.add(perm)
                db.flush()
                permissions[name] = perm
                print(f"  [+] Permission: {name}")
            else:
                permissions[name] = existing
                print(f"  [=] Permission exists: {name}")

        # --- Roles ---
        role_defs = {
            "admin": {
                "description": "Full system access",
                "permissions": list(permissions.keys()),
            },
            "manager": {
                "description": "Department manager with training and reporting access",
                "permissions": ["manage_training", "view_training", "view_knowledge", "view_reports", "view_dashboard"],
            },
            "staff": {
                "description": "Regular staff member",
                "permissions": ["view_training", "view_knowledge", "view_dashboard"],
            },
        }

        roles = {}
        for role_name, role_info in role_defs.items():
            existing = db.query(Role).filter(Role.name == role_name).first()
            if not existing:
                role = Role(name=role_name, description=role_info["description"])
                db.add(role)
                db.flush()
                roles[role_name] = role
                print(f"  [+] Role: {role_name}")
            else:
                roles[role_name] = existing
                print(f"  [=] Role exists: {role_name}")

        # --- Role-Permission mappings ---
        for role_name, role_info in role_defs.items():
            role = roles[role_name]
            for perm_name in role_info["permissions"]:
                perm = permissions[perm_name]
                exists = db.query(RolePermission).filter(
                    RolePermission.role_id == role.id,
                    RolePermission.permission_id == perm.id,
                ).first()
                if not exists:
                    db.add(RolePermission(role_id=role.id, permission_id=perm.id))
                    print(f"  [+] {role_name} -> {perm_name}")

        # --- Default Admin User ---
        admin_email = "admin@smartteam.ai"
        existing_admin = db.query(Staff).filter(Staff.email == admin_email).first()
        if not existing_admin:
            admin = Staff(
                name="Admin",
                email=admin_email,
                hashed_password=hash_password("admin123"),
                role_id=roles["admin"].id,
                department="Management",
                phone="0000000000",
            )
            db.add(admin)
            print(f"  [+] Admin user: {admin_email} / admin123")
        else:
            print(f"  [=] Admin exists: {admin_email}")

        db.commit()
        print("\n  Seed complete!")

    except Exception as e:
        db.rollback()
        print(f"\n  ERROR: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    print("=" * 50)
    print("  SmartTeam AI - Seeding Data")
    print("=" * 50)
    seed()
