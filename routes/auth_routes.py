from flask import Blueprint, request, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from bson import ObjectId

from utils.db import get_db
from utils.auth_utils import generate_token, token_required

auth_bp = Blueprint("auth_bp", __name__)


@auth_bp.route("/signup", methods=["POST"])
def signup():
    data = request.get_json(force=True)
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")
    name = data.get("name", "").strip()

    if not email or not password or not name:
        return jsonify({"error": "name, email, and password are required"}), 400

    db = get_db()
    if db.users.find_one({"email": email}):
        return jsonify({"error": "An account with this email already exists"}), 409

    user_doc = {
        "name": name,
        "email": email,
        "password_hash": generate_password_hash(password),
        "goals": {
            "calories": 2800,
            "protein_g": 150,
            "carbs_g": 350,
            "fat_g": 80,
        },
    }
    result = db.users.insert_one(user_doc)
    token = generate_token(result.inserted_id)

    return jsonify({
        "token": token,
        "user": {
            "id": str(result.inserted_id),
            "name": name,
            "email": email,
            "goals": user_doc["goals"],
        }
    }), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(force=True)
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    db = get_db()
    user = db.users.find_one({"email": email})
    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Invalid email or password"}), 401

    token = generate_token(user["_id"])
    return jsonify({
        "token": token,
        "user": {
            "id": str(user["_id"]),
            "name": user["name"],
            "email": user["email"],
            "goals": user.get("goals", {}),
        }
    }), 200


@auth_bp.route("/me", methods=["GET"])
@token_required
def get_me(current_user_id):
    db = get_db()
    user = db.users.find_one({"_id": ObjectId(current_user_id)})
    if not user:
        return jsonify({"error": "User not found"}), 404

    return jsonify({
        "id": str(user["_id"]),
        "name": user["name"],
        "email": user["email"],
        "goals": user.get("goals", {}),
    }), 200


@auth_bp.route("/goals", methods=["PUT"])
@token_required
def update_goals(current_user_id):
    data = request.get_json(force=True)
    db = get_db()

    goals = {
        "calories": data.get("calories"),
        "protein_g": data.get("protein_g"),
        "carbs_g": data.get("carbs_g"),
        "fat_g": data.get("fat_g"),
    }
    goals = {k: v for k, v in goals.items() if v is not None}

    db.users.update_one(
        {"_id": ObjectId(current_user_id)},
        {"$set": {f"goals.{k}": v for k, v in goals.items()}}
    )
    return jsonify({"message": "Goals updated", "goals": goals}), 200
