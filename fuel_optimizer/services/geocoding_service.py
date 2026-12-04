import os
import math
import requests
from dotenv import load_dotenv
from functools import lru_cache
from contextvars import ContextVar

load_dotenv()
geocoding_api_calls = ContextVar('geocoding_api_calls', default=0)


class GeocodingServiceError(Exception):
    """Base exception for geocoding failures."""


class LocationNotFoundError(GeocodingServiceError):
    """No matching USA location found."""


class GeocodingAPIError(GeocodingServiceError):
    """External geocoding service failure."""


class GeocodingService:
    BASE_URL = 'https://api.heigit.org/pelias/v1/search'
    TIMEOUT = 15

    def __init__(self):
        self.api_key = os.getenv('ORS_API_KEY', '').strip()
        if not self.api_key:
            raise GeocodingAPIError('ORS_API_KEY is not configured.')

    def normalize_location(self, location):
        if not isinstance(location, str) or not location.strip():
            raise LocationNotFoundError('Location cannot be empty.')
        return ' '.join(location.strip().casefold().split())

    def geocode(self, location):
        return list(self._geocode_cached(self.normalize_location(location)))

    def get_cache_stats(self):
        info = self._geocode_cached.cache_info()
        total = info.hits + info.misses
        return {
            'cache_hits': info.hits,
            'cache_misses': info.misses,
            'cached_locations': info.currsize,
            'cache_capacity': info.maxsize,
            'cache_hit_rate_percent': round(info.hits / total * 100 if total else 0, 2)
        }

    @lru_cache(maxsize=1024)
    def _geocode_cached(self, location):
        params = {'text': location, 'boundary.country': 'USA', 'size': 1}
        headers = {'Authorization': self.api_key}
        try:
            geocoding_api_calls.set(geocoding_api_calls.get() + 1)
            response = requests.get(self.BASE_URL, params=params,
                                    headers=headers, timeout=self.TIMEOUT)
            response.raise_for_status()
            data = response.json()
            features = data.get('features', [])
            if not features:
                raise LocationNotFoundError(f'USA location not found: {location}')
            feature = features[0]
            if feature.get('properties', {}).get('country_a') != 'USA':
                raise LocationNotFoundError('Only USA locations are supported.')
            longitude, latitude = feature['geometry']['coordinates']
            if (not math.isfinite(longitude) or not math.isfinite(latitude)
                    or not -180 <= longitude <= 180 or not -90 <= latitude <= 90):
                raise GeocodingAPIError('Invalid coordinates returned by geocoding API.')
            return longitude, latitude
        except requests.Timeout:
            raise GeocodingAPIError('Geocoding request timed out.') from None
        except requests.HTTPError as error:
            code = error.response.status_code
            if code == 429:
                raise GeocodingAPIError('Geocoding API rate limit exceeded.') from None
            raise GeocodingAPIError(f'Geocoding API returned HTTP {code}.') from None
        except requests.RequestException:
            raise GeocodingAPIError('Unable to connect to geocoding API.') from None
        except (KeyError, IndexError, ValueError, TypeError, AttributeError):
            raise GeocodingAPIError('Invalid geocoding API response.') from None
