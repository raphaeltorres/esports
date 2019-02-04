import os


ESPORTS_BASE_API_URL = os.getenv(
    'ODDS_SPIDER_ES_BASE_API_URL', 'http://127.0.0.1:8000/api'
)
ESPORTS_USERNAME = os.getenv(
    'ODDS_SPIDER_ES_USERNAME', 'james'
)
ESPORTS_PASSWORD = os.getenv(
    'ODDS_SPIDER_ES_PASSWORD', '@lli5w3ll'
)
PROXY = os.getenv(
    'ODDS_SPIDER_PROXY', None
)
