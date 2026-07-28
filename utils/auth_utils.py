import os
import datetime
import jwt
from functools import wraps
from flask import request, jsonify


def generate_token(user_id):
    secret = os.getenv("JWT_SECRET", "change-me-in-production")
    payload = {
        "user_id": str(user_id),
        "exp": datetime.datetime.utcnow() + datetime.timedelta(days=30),
        "iat": datetime.datetime.utcnow(),
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def decode_token(token):
    secret = os.getenv("JWT_SECRET", "change-me-in-production")
    try:
        payload = jwt.decode(token, secret, algorithms=["HS256"])
        return payload["user_id"], None
    except jwt.ExpiredSignatureError:
        return None, "Token expired"
    except jwt.InvalidTokenError:
        return None, "Invalid token"


def token_required(f):
    """
    Decorator for routes that require a valid JWT in the Authorization header.
    Format expected: 'Authorization: Bearer <token>'
    Injects `current_user_id` as the first argument to the wrapped function.
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return jsonify({"error": "Missing or malformed Authorization header"}), 401

        token = auth_header.split(" ", 1)[1]
        user_id, error = decode_token(token)
        if error:
            return jsonify({"error": error}), 401

        return f(user_id, *args, **kwargs)

    return decorated
