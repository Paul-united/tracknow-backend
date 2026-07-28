import requests
from flask import Blueprint, jsonify

from utils.auth_utils import token_required

barcode_bp = Blueprint("barcode_bp", __name__)

OFF_PRODUCT_URL = "https://world.openfoodfacts.org/api/v2/product/{barcode}.json"
OFF_SEARCH_URL = "https://world.openfoodfacts.org/cgi/search.pl"


def extract_macros(product):
    nutriments = product.get("nutriments", {})
    return {
        "name": product.get("product_name") or "Unknown product",
        "brand": product.get("brands", ""),
        "calories": nutriments.get("energy-kcal_100g", 0),
        "protein_g": nutriments.get("proteins_100g", 0),
        "carbs_g": nutriments.get("carbohydrates_100g", 0),
        "fat_g": nutriments.get("fat_100g", 0),
        "serving_label": "per 100g",
        "image_url": product.get("image_front_small_url", ""),
        "source": "openfoodfacts",
    }


@barcode_bp.route("/lookup/<barcode>", methods=["GET"])
@token_required
def lookup_barcode(current_user_id, barcode):
    try:
        resp = requests.get(OFF_PRODUCT_URL.format(barcode=barcode), timeout=8)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException:
        return jsonify({"error": "Could not reach food database"}), 502

    if data.get("status") != 1:
        return jsonify({"error": "Product not found for this barcode"}), 404

    return jsonify(extract_macros(data["product"])), 200


@barcode_bp.route("/search/<query>", methods=["GET"])
@token_required
def search_food(current_user_id, query):
    params = {
        "search_terms": query,
        "search_simple": 1,
        "action": "process",
        "json": 1,
        "page_size": 15,
    }
    try:
        resp = requests.get(OFF_SEARCH_URL, params=params, timeout=8)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException:
        return jsonify({"error": "Could not reach food database"}), 502

    products = data.get("products", [])
    results = [extract_macros(p) for p in products if p.get("product_name")]
    return jsonify({"results": results}), 200
