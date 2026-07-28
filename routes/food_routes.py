from flask import Blueprint, request, jsonify
from bson import ObjectId
from bson.errors import InvalidId

from utils.db import get_db
from utils.auth_utils import token_required

food_bp = Blueprint("food_bp", __name__)


def serialize_food(doc):
    return {
        "id": str(doc["_id"]),
        "name": doc["name"],
        "calories": doc["calories"],
        "protein_g": doc["protein_g"],
        "carbs_g": doc.get("carbs_g", 0),
        "fat_g": doc.get("fat_g", 0),
        "serving_label": doc.get("serving_label", "1 serving"),
        "is_favorite": doc.get("is_favorite", False),
        "source": doc.get("source", "manual"),
    }


@food_bp.route("/custom", methods=["POST"])
@token_required
def create_custom_food(current_user_id):
    data = request.get_json(force=True)
    required = ["name", "calories", "protein_g"]
    if not all(field in data for field in required):
        return jsonify({"error": "name, calories, and protein_g are required"}), 400

    db = get_db()
    doc = {
        "user_id": ObjectId(current_user_id),
        "name": data["name"].strip(),
        "calories": float(data["calories"]),
        "protein_g": float(data["protein_g"]),
        "carbs_g": float(data.get("carbs_g", 0)),
        "fat_g": float(data.get("fat_g", 0)),
        "serving_label": data.get("serving_label", "1 serving"),
        "is_favorite": bool(data.get("is_favorite", False)),
        "source": "manual",
    }
    result = db.custom_foods.insert_one(doc)
    doc["_id"] = result.inserted_id
    return jsonify(serialize_food(doc)), 201


@food_bp.route("/custom", methods=["GET"])
@token_required
def list_custom_foods(current_user_id):
    db = get_db()
    favorites_only = request.args.get("favorites") == "true"

    query = {"user_id": ObjectId(current_user_id)}
    if favorites_only:
        query["is_favorite"] = True

    foods = db.custom_foods.find(query).sort("name", 1)
    return jsonify([serialize_food(f) for f in foods]), 200


@food_bp.route("/custom/<food_id>", methods=["PUT"])
@token_required
def update_custom_food(current_user_id, food_id):
    try:
        oid = ObjectId(food_id)
    except InvalidId:
        return jsonify({"error": "Invalid food id"}), 400

    data = request.get_json(force=True)
    db = get_db()

    allowed_fields = ["name", "calories", "protein_g", "carbs_g", "fat_g", "serving_label", "is_favorite"]
    update = {k: v for k, v in data.items() if k in allowed_fields}

    result = db.custom_foods.update_one(
        {"_id": oid, "user_id": ObjectId(current_user_id)},
        {"$set": update}
    )
    if result.matched_count == 0:
        return jsonify({"error": "Food not found"}), 404

    return jsonify({"message": "Food updated"}), 200


@food_bp.route("/custom/<food_id>", methods=["DELETE"])
@token_required
def delete_custom_food(current_user_id, food_id):
    try:
        oid = ObjectId(food_id)
    except InvalidId:
        return jsonify({"error": "Invalid food id"}), 400

    db = get_db()
    result = db.custom_foods.delete_one({"_id": oid, "user_id": ObjectId(current_user_id)})
    if result.deleted_count == 0:
        return jsonify({"error": "Food not found"}), 404

    return jsonify({"message": "Food deleted"}), 200
