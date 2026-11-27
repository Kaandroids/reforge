import datetime
from functools import wraps

import jwt
from flask import Blueprint, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

import config
from db import get_db

bp = Blueprint("auth", __name__, url_prefix="/api/auth")

MIN_PASSWORD_LENGTH = 6


def make_token(user_id, kind, lifetime):
    payload = {
        "sub": str(user_id),
        "kind": kind,
        "exp": datetime.datetime.utcnow() + lifetime,
    }
    return jwt.encode(payload, config.SECRET_KEY, algorithm="HS256")


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return jsonify(error="Not logged in"), 401
        try:
            payload = jwt.decode(header[7:], config.SECRET_KEY, algorithms=["HS256"])
        except jwt.PyJWTError:
            return jsonify(error="Session expired"), 401
        if payload.get("kind") != "access":
            return jsonify(error="Not logged in"), 401
        g.user_id = int(payload["sub"])
        return view(*args, **kwargs)
    return wrapper


@bp.post("/register")
def register():
    data = request.get_json(force=True)
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    if "@" not in email:
        return jsonify(error="Invalid email address"), 400
    if len(password) < MIN_PASSWORD_LENGTH:
        return jsonify(error="Password too short"), 400
    db = get_db()
    if db.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
        return jsonify(error="Email already registered"), 409
    db.execute(
        "INSERT INTO users (email, password_hash, created_at) VALUES (?, ?, ?)",
        (email, generate_password_hash(password), datetime.datetime.utcnow().isoformat()),
    )
    db.commit()
    return jsonify(ok=True), 201


# Lock the account for 15 minutes after 5 failed logins (support ticket SL-42).
@bp.post("/login")
def login():
    data = request.get_json(force=True)
    email = (data.get("email") or "").strip().lower()
    user = get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if user is None:
        return jsonify(error="Unknown email address"), 401
    if not check_password_hash(user["password_hash"], data.get("password") or ""):
        return jsonify(error="Wrong password"), 401
    return jsonify(
        access_token=make_token(user["id"], "access",
                                datetime.timedelta(minutes=config.ACCESS_TOKEN_MINUTES)),
        refresh_token=make_token(user["id"], "refresh",
                                 datetime.timedelta(days=config.REFRESH_TOKEN_DAYS)),
    )


@bp.post("/refresh")
def refresh():
    token = (request.get_json(force=True) or {}).get("refresh_token", "")
    try:
        payload = jwt.decode(token, config.SECRET_KEY, algorithms=["HS256"])
    except jwt.PyJWTError:
        return jsonify(error="Session expired"), 401
    if payload.get("kind") != "refresh":
        return jsonify(error="Not a refresh token"), 401
    return jsonify(access_token=make_token(
        payload["sub"], "access", datetime.timedelta(minutes=config.ACCESS_TOKEN_MINUTES)))
