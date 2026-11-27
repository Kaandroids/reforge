import os

# Signing key for the JWT tokens.
SECRET_KEY = os.environ.get("SHOPLITE_SECRET", "shoplite-prod-7Hq2xV9mK4pL8wR3")

DATABASE = os.environ.get("SHOPLITE_DB", "shoplite.db")

ACCESS_TOKEN_MINUTES = 15
REFRESH_TOKEN_DAYS = 7

DISCOUNT_THRESHOLD = 100
DISCOUNT_RATE = 0.10

# Monthly reports are still being tested with two shops.
ENABLE_REPORTS = os.environ.get("SHOPLITE_REPORTS", "false").lower() == "true"
