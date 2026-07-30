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
        "profile": {
            "age": None,
            "height_cm": None,
            "weight_kg": None,
            "sex": None,  # "male" | "female"
            "activity_level": None,  # sedentary|light|moderate|active|very_active
            "goal_type": None,  # cut|maintain|bulk
        },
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
            "profile": user_doc["profile"],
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
            "profile": user.get("profile", {}),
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
        "profile": user.get("profile", {}),
        "goals": user.get("goals", {}),
    }), 200


def calculate_goals(age, height_cm, weight_kg, sex, activity_level, goal_type):
    """
    Mifflin-St Jeor BMR -> TDEE -> goal-adjusted calories, with protein
    prioritized (2g/kg) for gym-focused users, remaining split into carbs/fat.
    """
    if sex == "male":
        bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age + 5
    else:
        bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age - 161

    activity_multipliers = {
        "sedentary": 1.2,
        "light": 1.375,
        "moderate": 1.55,
        "active": 1.725,
        "very_active": 1.9,
    }
    tdee = bmr * activity_multipliers.get(activity_level, 1.55)

    if goal_type == "cut":
        calories = tdee - 500
    elif goal_type == "bulk":
        calories = tdee + 300
    else:
        calories = tdee

    protein_g = weight_kg * 2.0
    fat_g = (calories * 0.25) / 9
    remaining_cal = calories - (protein_g * 4) - (fat_g * 9)
    carbs_g = max(remaining_cal / 4, 0)

    return {
        "calories": round(calories),
        "protein_g": round(protein_g),
        "carbs_g": round(carbs_g),
        "fat_g": round(fat_g),
    }


@auth_bp.route("/profile", methods=["PUT"])
@token_required
def update_profile(current_user_id):
    data = request.get_json(force=True)
    db = get_db()

    profile = {
        "age": data.get("age"),
        "height_cm": data.get("height_cm"),
        "weight_kg": data.get("weight_kg"),
        "sex": data.get("sex"),
        "activity_level": data.get("activity_level"),
        "goal_type": data.get("goal_type"),
    }

    update_fields = {f"profile.{k}": v for k, v in profile.items() if v is not None}

    computed_goals = None
    if all(profile.get(k) for k in ["age", "height_cm", "weight_kg", "sex", "activity_level", "goal_type"]):
        computed_goals = calculate_goals(
            profile["age"], profile["height_cm"], profile["weight_kg"],
            profile["sex"], profile["activity_level"], profile["goal_type"]
        )
        update_fields.update({f"goals.{k}": v for k, v in computed_goals.items()})

    db.users.update_one({"_id": ObjectId(current_user_id)}, {"$set": update_fields})

    return jsonify({
        "message": "Profile updated",
        "profile": profile,
        "goals": computed_goals,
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
