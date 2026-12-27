"""Exact decimals from the database are sent to the browser as numbers, such as 43.5 and not "43.5"."""
from decimal import Decimal

from flask.json.provider import DefaultJSONProvider


class NumberJSONProvider(DefaultJSONProvider):
    @staticmethod
    def default(value):
        return float(value) if isinstance(value, Decimal) else DefaultJSONProvider.default(value)
