from flask import Blueprint, request, jsonify

questionnaire_bp = Blueprint('questionnaire', __name__, url_prefix='/predict')

@questionnaire_bp.route('/questionnaire', methods=['POST'])
def predict_questionnaire():
    data = request.get_json()
    return jsonify({'score': 85, 'status': 'ok'}), 200
