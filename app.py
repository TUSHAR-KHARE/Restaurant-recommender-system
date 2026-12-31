import logging
from functools import wraps
from pathlib import Path
from urllib.parse import unquote

from flask import Flask, abort, jsonify, render_template, request, send_from_directory
from werkzeug.exceptions import BadRequest, HTTPException, RequestEntityTooLarge
from candidate_catalog import load_catalog, CatalogUnavailable
from recommendation_service import recommend, options, validate_request, InvalidSelection

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
BASE_PATH = Path(__file__).resolve().parent
# Publish only the explicit public routes below. No repository-wide static/CORS grant.
app = Flask(__name__, template_folder=str(BASE_PATH), static_folder=None)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024
try:
    app.extensions['candidate_catalog'] = load_catalog()
except CatalogUnavailable as exc:
    app.extensions['candidate_catalog'] = None
    logger.error('Canonical catalog unavailable (%s)', type(exc).__name__)


def error_response(code, message, http_status, **context):
    return jsonify(status='error', code=code, error=message, message=message,
                   restaurants=[], model_used=False, **context), http_status


def canonical_error(code, message, http_status):
    return jsonify(status='error', code=code, message=message, restaurants=[]), http_status


def canonical_handler(function):
    @wraps(function)
    def wrapped(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except InvalidSelection as exc:
            return canonical_error(exc.code, str(exc), 400)
        except RequestEntityTooLarge:
            return canonical_error('INPUT_TOO_LARGE', 'The request body must not exceed 16 KiB.', 413)
        except BadRequest:
            return canonical_error('INVALID_JSON', 'The request body must contain valid JSON.', 400)
        except CatalogUnavailable:
            return canonical_error('SERVICE_UNAVAILABLE', 'The canonical recommendation service is unavailable.', 503)
        except Exception as exc:
            logger.error('Canonical operation failed (%s)', type(exc).__name__)
            return canonical_error('INTERNAL_ERROR', 'An unexpected error occurred. Please try again.', 500)
    return wrapped


def catalog():
    value = app.extensions.get('candidate_catalog')
    if value is None:
        raise CatalogUnavailable()
    return value


@app.route('/recommend', methods=['POST'])
@canonical_handler
def recommendations():
    if not request.is_json:
        return canonical_error('UNSUPPORTED_MEDIA_TYPE', 'Send a JSON object.', 415)
    data = request.get_json()
    validate_request(data)
    return jsonify(recommend(catalog(), data))


@app.route('/recommendation-options')
@canonical_handler
def recommendation_options():
    if set(request.args) - {'locality'} or len(request.args.getlist('locality')) > 1:
        raise InvalidSelection('UNEXPECTED_FIELDS', 'Only one optional locality parameter is accepted.')
    return jsonify(options(catalog(), request.args.get('locality')))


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


PUBLIC_IMAGES = frozenset({'About-generated.jpg', 'BG 4-generated.jpg', 'favicon-symbol.png', 'Restaurant logo.png'})


@app.route('/Image/<path:filename>')
def image(filename):
    # Some WSGI adapters preserve URL escapes in PATH_INFO; retain the exact allowlist.
    filename = unquote(filename)
    if filename not in PUBLIC_IMAGES:
        abort(404)
    return send_from_directory(BASE_PATH / 'Image', filename)


@app.route('/live')
def live():
    return jsonify(status='alive', code='ALIVE', live=True)


@app.route('/health')
def canonical_health():
    ready = app.extensions.get('candidate_catalog') is not None
    return jsonify(status='healthy' if ready else 'unavailable',
                   code='READY' if ready else 'SERVICE_UNAVAILABLE', live=True,
                   dataset_available=ready, recommendation_ready=ready,
                   method='observed_rating', model_required=False), (200 if ready else 503)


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
