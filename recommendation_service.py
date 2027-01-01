"""Rule-based historical restaurant filtering and ordering."""
import math

DISCLOSURE = 'Based on historical restaurant data. Current details and prices may vary.'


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


def restaurant_details(candidate):
    return dict(candidate_entity_id=candidate.candidate_entity_id, name=candidate.name,
                locality=candidate.locality, cuisines=list(candidate.cuisines), rating=candidate.rating,
                estimated_cost_for_two=candidate.cost, cost_status=candidate.cost_status)


def recommend(catalog, data):
    locality, cuisine, minimum = validate_request(data)
    validate_locality(catalog, locality)
    if cuisine not in catalog.tokens:
        raise InvalidSelection('UNKNOWN_CUISINE', 'Choose one exact individual cuisine token from the options.')
    matches = [c for c in catalog.candidates if c.rating_status == c.cuisine_status == 'eligible'
               and c.locality == locality and cuisine in c.cuisine_tokens
               and (minimum is None or c.rating >= minimum)]
    matches.sort(key=lambda c: (-c.rating, c.candidate_entity_id))
    restaurants = [restaurant_details(c) for c in matches[:3]]
    matching_restaurants = []
    if not restaurants:
        # Reference cards retain exact locality/cuisine; they are not recommendations.
        for candidate in sorted(catalog.candidates, key=lambda c: c.candidate_entity_id):
            if (candidate.cuisine_status != 'eligible' or candidate.locality != locality
                    or cuisine not in candidate.cuisine_tokens):
                continue
            if candidate.rating_status == 'conflicting':
                reason = 'Recorded ratings conflict across listings; no single usable rating is available.'
            elif candidate.rating_status != 'eligible':
                reason = 'A usable recorded rating is not available.'
            elif minimum is not None and candidate.rating < minimum:
                reason = f'Recorded rating is below the selected minimum of {minimum:g} / 5.'
            else:
                continue
            matching_restaurants.append(dict(restaurant_details(candidate),
                                             rating_status=candidate.rating_status, exclusion_reason=reason))
            if len(matching_restaurants) == 3:
                break
    return dict(status='success', code='OK' if restaurants else 'NO_MATCHES', restaurants=restaurants,
                total_matches=len(matches), matching_restaurants=matching_restaurants, selection=dict(locality=locality, cuisine=cuisine, min_rating=minimum),
                method='observed_rating', data_version='restaurants_v1', historical_data=True,
                disclosure=DISCLOSURE, cost_units='INR')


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
