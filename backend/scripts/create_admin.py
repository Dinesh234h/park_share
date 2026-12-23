"""Run with: python -m scripts.create_admin (from backend directory)."""
import getpass
from pydantic import EmailStr, TypeAdapter, ValidationError

from app.core.settings import Settings
from app.database import make_database
from app.services.accounts import audit, create_user, find_user
from app.services.configuration import initialize_database


def main():
    settings = Settings.load()
    engine, sessions = make_database(settings.database_url)
    initialize_database(engine, sessions)
    name = input("Admin name: ").strip()
    try:
        email = TypeAdapter(EmailStr).validate_python(input("Admin email: ").strip())
    except ValidationError:
        raise SystemExit("Invalid email.")
    password = getpass.getpass("Password (10–128 characters): ")
    if len(name) not in range(2, 101) or len(password) not in range(10, 129):
        raise SystemExit("Invalid name or password length.")
    if password != getpass.getpass("Confirm password: "):
        raise SystemExit("Passwords do not match.")
    with sessions() as db:
        if find_user(db, email):
            raise SystemExit("Email already exists. No permissions changed.")
        user = create_user(db, name, email, password, {"admin"})
        audit(db, user.id, "admin.created_locally", user.id)
        db.commit()
        print(f"Admin account {user.email} created.")
    engine.dispose()


if __name__ == "__main__":
    main()
