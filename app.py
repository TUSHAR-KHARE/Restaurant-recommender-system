import logging
from functools import wraps
from pathlib import Path

from flask import Flask, abort, jsonify, render_template, request, send_from_directory
from werkzeug.exceptions import BadRequest, HTTPException, RequestEntityTooLarge

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
BASE_PATH = Path(__file__).resolve().parent
# Publish only the explicit public routes below. No repository-wide static/CORS grant.
app = Flask(__name__, template_folder=str(BASE_PATH), static_folder=None)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024
try:
    import model as recommendation_model
except Exception as exc:
    recommendation_model = None
    logger.error('Recommendation module unavailable (%s)', type(exc).__name__)


def error_response(code, message, http_status, **context):
    return jsonify(status='error', code=code, error=message, message=message,
                   restaurants=[], model_used=False, **context), http_status


def api_handler(function):
    @wraps(function)
    def wrapped(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except Exception as exc:
            if recommendation_model is not None and isinstance(exc, recommendation_model.ServiceUnavailable):
                return error_response('SERVICE_UNAVAILABLE',
                                      'The recommendation service is temporarily unavailable. Please try again.', 503)
            logger.error('Operation %s failed (%s)', function.__name__, type(exc).__name__)
            return error_response('INTERNAL_ERROR', 'An unexpected error occurred. Please try again.', 500)
    return wrapped


def service():
    return recommendation_model.get_recommender() if recommendation_model is not None else None


@app.route('/')
@app.route('/index.html')
def home():
    return render_template('index.html')


@app.route('/meetourteam.html')
def team():
    return render_template('meetourteam.html')


@app.route('/script.js')
def script():
    return send_from_directory(BASE_PATH, 'script.js')


@app.route('/output.css')
def stylesheet():
    return send_from_directory(BASE_PATH, 'output.css')


PUBLIC_IMAGES = frozenset({'About.jpg', 'BG 4.jpg', 'Contact 2.jpg', 'Project favicon.png',
                           'Restaurant logo.png', 'restaurant-svgrepo-com.svg'})


@app.route('/Image/<path:filename>')
def image(filename):
    if filename not in PUBLIC_IMAGES:
        abort(404)
    return send_from_directory(BASE_PATH / 'Image', filename)


@app.route('/predict', methods=['POST'])
@api_handler
def predict():
    if not request.content_length and not request.headers.get('Transfer-Encoding'):
        return error_response('INVALID_INPUT', 'Send a JSON object with locality and cuisine.', 400)
    if not request.is_json:
        return error_response('UNSUPPORTED_MEDIA_TYPE', 'Send a JSON object with locality and cuisine.', 415)
    try:
        data = request.get_json()
    except RequestEntityTooLarge:
        return error_response('INPUT_TOO_LARGE', 'The request body must not exceed 16 KiB.', 400)
    except BadRequest:
        return error_response('INVALID_JSON', 'The request body must contain valid JSON.', 400)
    if not isinstance(data, dict):
        return error_response('INVALID_INPUT', 'Send a JSON object with locality and cuisine.', 400)
    if set(data) - {'locality', 'cuisine'}:
        return error_response('UNEXPECTED_FIELDS', 'Only locality and cuisine fields are accepted.', 400)
    for field, limit in {'locality': 200, 'cuisine': 512}.items():
        value = data.get(field)
        if not isinstance(value, str) or not value.strip():
            return error_response('INVALID_INPUT', f'{field.capitalize()} must be a non-empty string.', 400)
        if len(value) > limit:
            return error_response('INPUT_TOO_LONG', f'{field.capitalize()} must not exceed {limit} characters.', 400)
    recommender = service()
    if recommender is None:
        return error_response('SERVICE_UNAVAILABLE', 'The recommendation service is temporarily unavailable. Please try again.', 503)
    result = recommender.predict(data['locality'], data['cuisine'])
    return jsonify(result), (400 if result['status'] in {'locality_not_found', 'cuisine_not_found'} else 200)


@app.route('/localities')
@api_handler
def localities():
    recommender = service()
    if recommender is None:
        return error_response('SERVICE_UNAVAILABLE', 'The recommendation service is temporarily unavailable. Please try again.', 503)
    return jsonify(status='success', code='OK', localities=recommender.get_localities())


@app.route('/cuisines')
@api_handler
def cuisines():
    recommender = service()
    if recommender is None:
        return error_response('SERVICE_UNAVAILABLE', 'The recommendation service is temporarily unavailable. Please try again.', 503)
    return jsonify(status='success', code='OK', cuisines=recommender.get_cuisines())


@app.route('/cuisines/<locality>')
@api_handler
def cuisines_by_locality(locality):
    if len(locality) > 200:
        return error_response('INPUT_TOO_LONG', 'Locality must not exceed 200 characters.', 400)
    recommender = service()
    if recommender is None:
        return error_response('SERVICE_UNAVAILABLE', 'The recommendation service is temporarily unavailable. Please try again.', 503)
    canonical = recommender.canonical_locality(locality)
    if canonical is None:
        return error_response('UNKNOWN_LOCALITY', 'Choose a locality listed in our dataset.', 400)
    return jsonify(status='success', code='OK', locality=canonical,
                   cuisines=recommender.get_cuisines_for_locality(locality))


@app.route('/live')
def live():
    return jsonify(status='alive', code='ALIVE', live=True)


@app.route('/health')
@api_handler
def health():
    recommender = service()
    state = (recommender.readiness() if recommender is not None else
             dict(dataset_available=False, model_ready=False, recommendation_ready=False))
    ready = state['recommendation_ready']
    return jsonify(status='healthy' if ready else 'unavailable',
                   code='READY' if ready else 'SERVICE_UNAVAILABLE', live=True,
                   model_available=state['model_ready'], **state), (200 if ready else 503)


@app.errorhandler(HTTPException)
def http_error(exc):
    messages = {400: 'Invalid request.', 404: 'The requested resource was not found.',
                405: 'This method is not supported.', 415: 'Unsupported request content type.'}
    return error_response(f'HTTP_{exc.code}', messages.get(exc.code, 'The request could not be completed.'), exc.code)


@app.errorhandler(Exception)
def internal_error(exc):
    logger.error('Application request failed (%s)', type(exc).__name__)
    return error_response('INTERNAL_ERROR', 'An unexpected error occurred. Please try again.', 500)


if __name__ == '__main__':
    app.run(debug=False, host='127.0.0.1', port=5000)
