import os
import base64
import json
import requests
from flask import Blueprint, request, jsonify

from utils.auth_utils import token_required

ai_bp = Blueprint("ai_bp", __name__)

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"

PROMPT = """You are a nutrition estimation assistant. Look at this food photo and estimate its
nutritional content. Respond with ONLY a raw JSON object (no markdown, no backticks, no explanation)
in exactly this shape:
{"name": "short food name", "calories": number, "protein_g": number, "carbs_g": number, "fat_g": number, "confidence": "low|medium|high"}
Estimate for the full visible portion in the photo, not per 100g."""


@ai_bp.route("/analyze-photo", methods=["POST"])
@token_required
def analyze_photo(current_user_id):
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return jsonify({"error": "GEMINI_API_KEY not configured on server"}), 500

    data = request.get_json(force=True)
    image_b64 = data.get("image_base64")
    if not image_b64:
        return jsonify({"error": "image_base64 is required"}), 400

    payload = {
        "contents": [{
            "parts": [
                {"text": PROMPT},
                {"inline_data": {"mime_type": "image/jpeg", "data": image_b64}}
            ]
        }]
    }

    try:
        resp = requests.post(
            f"{GEMINI_URL}?key={api_key}",
            json=payload,
            timeout=30
        )
        resp.raise_for_status()
        result = resp.json()
        text = result["candidates"][0]["content"]["parts"][0]["text"].strip()

        # Strip accidental markdown fences if the model adds them anyway
        if text.startswith("```"):
            text = text.strip("`")
            if text.lower().startswith("json"):
                text = text[4:].strip()

        parsed = json.loads(text)
        return jsonify(parsed), 200

    except requests.RequestException as e:
        return jsonify({"error": f"Gemini request failed: {str(e)}"}), 502
    except (KeyError, IndexError, json.JSONDecodeError):
        return jsonify({"error": "Could not parse AI response, try a clearer photo"}), 502
