from flask import Blueprint, request, jsonify

face_bp = Blueprint('face', __name__, url_prefix='/predict')

@face_bp.route('/face', methods=['POST'])
def predict_face():
    data = request.get_json()
    return jsonify({'emotion': 'happy', 'confidence': 0.95}), 200
