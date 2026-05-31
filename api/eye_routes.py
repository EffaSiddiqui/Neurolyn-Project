from flask import Blueprint, request, jsonify

eye_bp = Blueprint('eye', __name__, url_prefix='/predict')

@eye_bp.route('/eye', methods=['POST'])
def predict_eye():
    data = request.get_json()
    return jsonify({'eye_contact_score': 88, 'gaze_pattern': 'consistent'}), 200
