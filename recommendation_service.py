"""Deterministic historical recommendations; no model or budget dependency."""
import math

DISCLOSURE = ('Historical recorded data; availability and physical restaurant identity are unverified. '
              'Unresolved ratings are excluded. Cost is the historical listed figure for two; currency is unverified.')


class InvalidSelection(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def validate_text(value, field, limit):
    if not isinstance(value, str) or not value.strip():
        raise InvalidSelection('INVALID_INPUT', f'{field} must be a non-empty string.')
    if len(value) > limit:
        raise InvalidSelection('INPUT_TOO_LONG', f'{field} exceeds its length limit.')
    return value.strip()


def validate_request(data):
    if not isinstance(data, dict):
        raise InvalidSelection('INVALID_INPUT', 'Send a JSON object.')
    if set(data) - {'locality', 'cuisine', 'min_rating'}:
        raise InvalidSelection('UNEXPECTED_FIELDS', 'Only locality, cuisine and min_rating are accepted.')
    locality = validate_text(data.get('locality'), 'locality', 200)
    cuisine = validate_text(data.get('cuisine'), 'cuisine', 100)
    minimum = data.get('min_rating')
    if minimum is not None and (type(minimum) not in (int, float) or not 0 <= minimum <= 5 or not math.isfinite(minimum)):
        raise InvalidSelection('INVALID_RATING', 'min_rating must be a finite number between 0 and 5, or null.')
    return locality, cuisine, minimum


def validate_locality(catalog, locality):
    locality = validate_text(locality, 'locality', 200)
    if locality not in catalog.localities:
        raise InvalidSelection('UNKNOWN_LOCALITY', 'Choose an exact locality from the available options.')
    return locality


def recommend(catalog, data):
    locality, cuisine, minimum = validate_request(data)
    validate_locality(catalog, locality)
    if cuisine not in catalog.tokens:
        raise InvalidSelection('UNKNOWN_CUISINE', 'Choose one exact individual cuisine token from the options.')
    matches = [c for c in catalog.candidates if c.rating_status == c.cuisine_status == 'eligible'
               and c.locality == locality and cuisine in c.cuisine_tokens
               and (minimum is None or c.rating >= minimum)]
    matches.sort(key=lambda c: (-c.rating, c.candidate_entity_id))
    restaurants = [dict(candidate_entity_id=c.candidate_entity_id, name=c.name, locality=c.locality,
                        cuisines=list(c.cuisines), rating=c.rating, estimated_cost_for_two=c.cost,
                        cost_status=c.cost_status) for c in matches[:3]]
    return dict(status='success', code='OK' if restaurants else 'NO_MATCHES', restaurants=restaurants,
                total_matches=len(matches), selection=dict(locality=locality, cuisine=cuisine, min_rating=minimum),
                method='observed_rating', data_version='restaurants_v1', historical_data=True,
                disclosure=DISCLOSURE, cost_units='source units; currency unverified')


def options(catalog, locality=None):
    if locality is not None:
        locality = validate_locality(catalog, locality)
        tokens = sorted({t for c in catalog.candidates if c.locality == locality
                         and c.rating_status == c.cuisine_status == 'eligible' for t in c.cuisine_tokens})
    else:
        tokens = catalog.tokens
    return dict(status='success', code='OK', localities=list(catalog.localities), locality=locality,
                cuisines=[dict(value=t, label=catalog.cuisine_labels[t]) for t in tokens],
                historical_data=True, disclosure=DISCLOSURE, data_version='restaurants_v1')
