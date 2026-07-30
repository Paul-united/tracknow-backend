import os
from flask import Flask, jsonify
from flask_cors import CORS
from dotenv import load_dotenv

from routes.auth_routes import auth_bp
from routes.food_routes import food_bp
from routes.log_routes import log_bp
from routes.barcode_routes import barcode_bp
from routes.ai_routes import ai_bp

load_dotenv()

app = Flask(__name__)
CORS(app)

app.config["JWT_SECRET"] = os.getenv("JWT_SECRET", "change-me-in-production")
app.config["MONGO_URI"] = os.getenv("MONGO_URI")

app.register_blueprint(auth_bp, url_prefix="/api/auth")
app.register_blueprint(food_bp, url_prefix="/api/food")
app.register_blueprint(log_bp, url_prefix="/api/logs")
app.register_blueprint(barcode_bp, url_prefix="/api/barcode")
app.register_blueprint(ai_bp, url_prefix="/api/ai")


@app.route("/")
def health_check():
    return jsonify({"status": "ok", "service": "gym-tracker-backend"})


if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
