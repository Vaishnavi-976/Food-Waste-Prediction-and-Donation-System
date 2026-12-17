import os
import sys
from pathlib import Path
from flask import Flask, jsonify
from flask_cors import CORS
from config import Config
from database import check_connection

# Add backend directory to sys.path
BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

# Import route blueprints
from routes.auth import auth_bp
from routes.prediction import prediction_bp
from routes.donations import donations_bp
from routes.requests import requests_bp
from routes.tracking import tracking_bp
from routes.dashboard import dashboard_bp
from routes.ml_info import ml_info_bp

def create_app():
    """Application factory for Flask app."""
    app = Flask(__name__)
    app.config.from_object(Config)

    # Enable CORS for React frontend
    CORS(app, resources={r"/api/*": {"origins": "*"}})

    # Register Blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(prediction_bp)
    app.register_blueprint(donations_bp)
    app.register_blueprint(requests_bp)
    app.register_blueprint(tracking_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(ml_info_bp)

    # Health & System Diagnostic endpoint
    @app.route('/api/health', methods=['GET'])
    def health():
        db_ok, db_msg = check_connection()
        return jsonify({
            "status": "online",
            "app": "Food Waste Prediction and Donation System API",
            "version": "1.0.0",
            "database": {
                "type": Config.DB_TYPE,
                "connected": db_ok,
                "message": db_msg
            }
        }), (200 if db_ok else 500)

    # Standard JSON Error Handlers
    @app.errorhandler(400)
    def bad_request(e):
        return jsonify({"success": False, "message": str(e.description if hasattr(e, 'description') else "Bad request")}), 400

    @app.errorhandler(401)
    def unauthorized(e):
        return jsonify({"success": False, "message": "Unauthorized access"}), 401

    @app.errorhandler(403)
    def forbidden(e):
        return jsonify({"success": False, "message": "Access forbidden"}), 403

    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"success": False, "message": "Resource not found"}), 404

    @app.errorhandler(500)
    def internal_error(e):
        return jsonify({"success": False, "message": "Internal server error occurred"}), 500

    return app

if __name__ == '__main__':
    app = create_app()
    port = int(os.getenv('PORT', 5000))
    print(f"Starting backend on http://localhost:{port}")
    app.run(host='0.0.0.0', port=port, debug=Config.DEBUG)
