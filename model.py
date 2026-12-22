"""Read-only inference and strict retrieval. Offline training remains in the notebook."""
import hashlib
import io
import logging
import pickle
from functools import lru_cache
from pathlib import Path
from threading import Lock

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)
BASE_PATH = Path(__file__).resolve().parent
# Approved Phase 0 artifact. Changing this requires explicit artifact review.
TRUSTED_MODEL_SHA256 = '7fac4818fbc9dc1639551484f08bce52b2a885c0e03c217e778897b3e13b1ae4'


class ServiceUnavailable(Exception):
    """The loaded data/model cannot provide recommendations."""


def normalize(value):
    return ' '.join(value.split()).casefold()


def cuisine_tokens(value):
    return frozenset(normalize(token) for token in value.split(',') if token.strip())


class RestaurantRecommender:
    def __init__(self):
        self.model = None
        self.encoder = None
        self.df = None
        self.model_loaded = False
        self._model_usable = False
        self.localities = []
        self.cuisines = []
        self._locality_labels = {}
        self._load_dataset()
        self._load_model()

    def _load_dataset(self):
        try:
            # Preserve Excel-first precedence and CSV encoding order until Phase 2.
            excel_path = BASE_PATH / 'zomato_indore.xlsx'
            csv_path = BASE_PATH / 'zomato_indore.csv'
            if excel_path.exists():
                frame = pd.read_excel(excel_path)
            elif csv_path.exists():
                frame = self._load_csv_with_encoding(csv_path)
            else:
                raise ServiceUnavailable()
            required = ['Name', 'Locality', 'Cuisines', 'aggregate_rating', 'avg_cost_for_two']
            if not all(column in frame for column in required):
                raise ServiceUnavailable()
            frame = frame.dropna(subset=['Locality', 'Cuisines', 'aggregate_rating'])
            if frame.empty or frame[required].isna().any().any():
                raise ServiceUnavailable()
            for column in ['Name', 'Locality', 'Cuisines']:
                if not frame[column].map(lambda v: isinstance(v, str) and bool(v.strip())).all():
                    raise ServiceUnavailable()
            ratings = pd.to_numeric(frame['aggregate_rating'], errors='coerce')
            costs = pd.to_numeric(frame['avg_cost_for_two'], errors='coerce')
            if not (ratings.between(0, 5).all() and np.isfinite(costs).all() and costs.ge(0).all()):
                raise ServiceUnavailable()
            self.df = frame
            self.localities = sorted(frame['Locality'].unique().tolist())
            self.cuisines = sorted(frame['Cuisines'].unique().tolist())
            self._locality_labels = {normalize(v): ' '.join(v.split()) for v in self.localities}
            self._locality_keys = frame['Locality'].map(normalize)
            self._cuisine_sets = frame['Cuisines'].map(cuisine_tokens)
            self._known_tokens = frozenset().union(*self._cuisine_sets)
        except Exception as exc:
            self.df = None
            logger.error('Dataset unavailable (%s)', type(exc).__name__)

    @staticmethod
    def _load_csv_with_encoding(csv_path):
        for encoding in ['latin-1', 'utf-8', 'iso-8859-1', 'cp1252']:
            try:
                return pd.read_csv(csv_path, encoding=encoding)
            except UnicodeDecodeError:
                continue
        raise ServiceUnavailable()

    def _load_model(self):
        try:
            # Hash and deserialize the SAME bytes. Never reopen after verification.
            data = (BASE_PATH / 'restaurant_recommender.pkl').read_bytes()
            if hashlib.sha256(data).hexdigest() != TRUSTED_MODEL_SHA256:
                raise ServiceUnavailable()
            artifact = pickle.load(io.BytesIO(data))
            self.model, self.encoder = artifact['model'], artifact['encoder']
            if not callable(getattr(self.model, 'predict', None)) or not callable(getattr(self.encoder, 'transform', None)):
                raise ServiceUnavailable()
            self.model_loaded = True
            if self.df is not None:
                # Actual transform/inference checks compatibility, not just imports.
                self._get_prediction_score(str(self.df.iloc[0]['Locality']).strip().title(),
                                           str(self.df.iloc[0]['Cuisines']).strip().title())
                self._model_usable = True
        except Exception as exc:
            self.model_loaded = False
            self._model_usable = False
            logger.error('Model unavailable (%s)', type(exc).__name__)

    def readiness(self):
        dataset_available = self.df is not None and not self.df.empty
        model_ready = bool(self.model_loaded and self._model_usable and self.model is not None and self.encoder is not None)
        return dict(dataset_available=dataset_available, model_ready=model_ready,
                    recommendation_ready=dataset_available and model_ready)

    def _require_dataset(self):
        if self.df is None or self.df.empty:
            raise ServiceUnavailable()

    def canonical_locality(self, locality):
        self._require_dataset()
        return self._locality_labels.get(normalize(locality))

    def get_restaurants_by_criteria(self, locality, cuisine, predicted_rating=None):
        """ALL requested cuisine tokens + complete locality; never relax constraints."""
        self._require_dataset()
        wanted = cuisine_tokens(cuisine)
        selected = self.df[self._locality_keys.eq(normalize(locality)) &
                           self._cuisine_sets.map(lambda tokens: bool(wanted) and wanted.issubset(tokens))]
        # Preserve recorded-rating ordering and duplicate rows (RRS-006 deferred).
        return [dict(name=row['Name'], rating=float(row['aggregate_rating']), locality=row['Locality'],
                     cuisine=row['Cuisines'], cost_for_two=int(row['avg_cost_for_two']))
                for _, row in selected.nlargest(3, 'aggregate_rating').iterrows()]

    def predict(self, locality, cuisine):
        if not self.readiness()['recommendation_ready']:
            raise ServiceUnavailable()
        canonical = self.canonical_locality(locality)
        if canonical is None:
            return dict(status='locality_not_found', code='UNKNOWN_LOCALITY',
                        message='Choose a locality listed in our dataset.',
                        suggested_localities=self.get_localities()[:10], restaurants=[], model_used=False)
        wanted = cuisine_tokens(cuisine)
        if not wanted or any(not token.strip() for token in cuisine.split(',')) or not wanted.issubset(self._known_tokens):
            return dict(status='cuisine_not_found', code='UNKNOWN_CUISINE', locality=canonical,
                        message='Choose complete cuisine names listed in our dataset.',
                        available_cuisines=self.get_cuisines_for_locality(canonical),
                        restaurants=[], model_used=False)
        restaurants = self.get_restaurants_by_criteria(canonical, cuisine)
        if not restaurants:
            return dict(status='no_matches', code='NO_MATCHES', locality=canonical,
                        cuisine=' '.join(cuisine.split()).title(), restaurants=[], predicted_rating=None,
                        model_used=False,
                        message='No restaurants in our dataset match your selected locality and cuisine. Try changing your preferences.')
        try:
            # Preserve existing title-case model inputs, fixed median cost and whole-string
            # encoding. Retrieval normalization does NOT fix deferred RRS-009/010/011.
            rating = self._get_prediction_score(locality.strip().title(), cuisine.strip().title())
        except Exception as exc:
            self._model_usable = False
            logger.error('Inference unavailable (%s)', type(exc).__name__)
            raise ServiceUnavailable() from None
        return dict(status='success', code='OK', locality=canonical, cuisine=' '.join(cuisine.split()).title(),
                    predicted_rating=rating, restaurants=restaurants, model_used=True)

    @lru_cache(maxsize=128)
    def _get_prediction_score(self, locality, cuisine):
        self._require_dataset()
        input_data = pd.DataFrame({'Locality': [locality], 'Cuisines': [cuisine],
                                   'avg_cost_for_two': [self.df['avg_cost_for_two'].median()]})
        encoded = self.encoder.transform(input_data[['Locality', 'Cuisines']])
        features = np.column_stack([encoded, input_data['avg_cost_for_two'].values])
        rating = float(self.model.predict(features)[0])
        if not np.isfinite(rating):
            raise ServiceUnavailable()
        return round(max(1.0, min(5.0, rating)), 1)

    def get_localities(self):
        self._require_dataset()
        return sorted(self._locality_labels.values())

    def get_cuisines(self):
        self._require_dataset()
        return self.cuisines.copy()

    def get_cuisines_for_locality(self, locality):
        self._require_dataset()
        selected = self.df[self._locality_keys.eq(normalize(locality))]
        return sorted(selected['Cuisines'].unique().tolist())


_recommender_instance = None
_instance_lock = Lock()


def get_recommender():
    global _recommender_instance
    if _recommender_instance is None:
        with _instance_lock:
            if _recommender_instance is None:
                _recommender_instance = RestaurantRecommender()
    return _recommender_instance


def get_prediction(locality, cuisine):
    return get_recommender().predict(locality, cuisine)


def get_localities():
    return get_recommender().get_localities()


def get_cuisines():
    return get_recommender().get_cuisines()


def get_cuisines_for_locality(locality):
    return get_recommender().get_cuisines_for_locality(locality)
