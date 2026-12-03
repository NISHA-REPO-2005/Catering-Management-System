import datetime
import hashlib
import secrets
import database

SESSIONS = {}


# Hashes a plaintext password using SHA-256.
def hash_password(password):
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


# Validates registration inputs and creates a new customer account.
def register_customer(name, email, phone, address, password):
    name = name.strip()
    email = email.strip().lower()
    phone = phone.strip()
    address = address.strip()
    if not name or not email or not phone or not password:
        return False, "All required fields (Name, Email, Phone, Password) must be filled."
    if not phone.isdigit() or len(phone) != 10:
        return False, "Phone number must be exactly 10 digits."
    if len(password) < 6:
        return False, "Password must be at least 6 characters long."
    if database.get_user_by_email(email):
        return False, "An account with this email already exists."
    today = datetime.date.today().isoformat()
    database.create_user(name, email, phone, address, hash_password(password), "customer", today)
    return True, "Registration successful! Please log in."


# Verifies login credentials and returns (user_dict, error_message).
def login_user(email, password):
    email = email.strip().lower()
    if not email or not password:
        return None, "Email and password are required."
    user = database.get_user_by_email(email)
    if not user or user["password_hash"] != hash_password(password):
        return None, "Invalid email or password."
    return user, ""


# Creates a session token for a logged-in user and stores it in memory.
def create_session(user_id):
    token = secrets.token_hex(24)
    SESSIONS[token] = user_id
    return token


# Returns the logged-in user dictionary for a session token, or None.
def get_user_from_session(token):
    if not token or token not in SESSIONS:
        return None
    return database.get_user_by_id(SESSIONS[token])


# Removes a session token on logout.
def logout_session(token):
    if token in SESSIONS:
        del SESSIONS[token]


# Updates a user's phone number and address after validation.
def update_profile(user_id, phone, address):
    phone = phone.strip()
    address = address.strip()
    if not phone.isdigit() or len(phone) != 10:
        return False, "Phone number must be exactly 10 digits."
    database.update_user_profile(user_id, phone, address)
    return True, "Profile updated successfully."


# Changes a user's password after verifying the current password.
def change_password(user_id, current_pw, new_pw):
    if not current_pw or not new_pw:
        return False, "Both current and new passwords are required."
    user = database.get_user_by_id(user_id)
    if not user or user["password_hash"] != hash_password(current_pw):
        return False, "Current password is incorrect."
    if len(new_pw) < 6:
        return False, "New password must be at least 6 characters long."
    database.update_user_password(user_id, hash_password(new_pw))
    return True, "Password changed successfully."
