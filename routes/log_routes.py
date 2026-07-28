import datetime
from flask import Blueprint, request, jsonify
from bson import ObjectId
from bson.errors import InvalidId

from utils.db import get_db
from utils.auth_utils import token_required

log_bp = Blueprint("log_bp", __name__)


def serialize_entry(doc):
    return {
        "id": str(doc["_id"]),
        "date": doc["date"],
        "name": doc["name"],
        "calories": doc["calories"],
        "protein_g": doc["protein_g"],
        "carbs_g": doc.get("carbs_g", 0),
        "fat_g": doc.get("fat_g", 0),
        "quantity": doc.get("quantity", 1),
        "meal": doc.get("meal", "snack"),
        "logged_at": doc.get("logged_at"),
    }


@log_bp.route("/entry", methods=["POST"])
@token_required
def add_entry(current_user_id):
    data = request.get_json(force=True)
    required = ["name", "calories", "protein_g", "date"]
    if not all(field in data for field in required):
        return jsonify({"error": "name, calories, protein_g, and date are required"}), 400

    quantity = float(data.get("quantity", 1))

    doc = {
        "user_id": ObjectId(current_user_id),
        "date": data["date"],  # expected format: "YYYY-MM-DD"
        "name": data["name"].strip(),
        "calories": float(data["calories"]) * quantity,
        "protein_g": float(data["protein_g"]) * quantity,
        "carbs_g": float(data.get("carbs_g", 0)) * quantity,
        "fat_g": float(data.get("fat_g", 0)) * quantity,
        "quantity": quantity,
        "meal": data.get("meal", "snack"),
        "logged_at": datetime.datetime.utcnow(),
    }

    db = get_db()
    result = db.food_entries.insert_one(doc)
    doc["_id"] = result.inserted_id
    return jsonify(serialize_entry(doc)), 201


@log_bp.route("/entry/<entry_id>", methods=["DELETE"])
@token_required
def delete_entry(current_user_id, entry_id):
    try:
        oid = ObjectId(entry_id)
    except InvalidId:
        return jsonify({"error": "Invalid entry id"}), 400

    db = get_db()
    result = db.food_entries.delete_one({"_id": oid, "user_id": ObjectId(current_user_id)})
    if result.deleted_count == 0:
        return jsonify({"error": "Entry not found"}), 404

    return jsonify({"message": "Entry deleted"}), 200


@log_bp.route("/day/<date>", methods=["GET"])
@token_required
def get_day(current_user_id, date):
    """
    Returns all entries for a given date (YYYY-MM-DD) plus totals vs. goals.
    """
    db = get_db()
    entries = list(db.food_entries.find({
        "user_id": ObjectId(current_user_id),
        "date": date
    }).sort("logged_at", 1))

    totals = {"calories": 0, "protein_g": 0, "carbs_g": 0, "fat_g": 0}
    for e in entries:
        totals["calories"] += e["calories"]
        totals["protein_g"] += e["protein_g"]
        totals["carbs_g"] += e.get("carbs_g", 0)
        totals["fat_g"] += e.get("fat_g", 0)

    user = db.users.find_one({"_id": ObjectId(current_user_id)})
    goals = user.get("goals", {}) if user else {}

    return jsonify({
        "date": date,
        "entries": [serialize_entry(e) for e in entries],
        "totals": totals,
        "goals": goals,
    }), 200


@log_bp.route("/history", methods=["GET"])
@token_required
def get_history(current_user_id):
    """
    Returns daily totals between start_date and end_date (query params, YYYY-MM-DD).
    """
    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")
    if not start_date or not end_date:
        return jsonify({"error": "start_date and end_date query params are required"}), 400

    db = get_db()
    entries = list(db.food_entries.find({
        "user_id": ObjectId(current_user_id),
        "date": {"$gte": start_date, "$lte": end_date}
    }))

    daily_totals = {}
    for e in entries:
        d = e["date"]
        if d not in daily_totals:
            daily_totals[d] = {"calories": 0, "protein_g": 0, "carbs_g": 0, "fat_g": 0}
        daily_totals[d]["calories"] += e["calories"]
        daily_totals[d]["protein_g"] += e["protein_g"]
        daily_totals[d]["carbs_g"] += e.get("carbs_g", 0)
        daily_totals[d]["fat_g"] += e.get("fat_g", 0)

    return jsonify({"daily_totals": daily_totals}), 200
