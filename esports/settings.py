import json
import os.path
import sys


ENVIRONMENT = None
SLACK_LOGGER_API_KEY = None
SLACK_ENV_CHANNEL = {
    'dev': 'esports-dev-logs',
    'live': 'esports-live-logs'
}

# Data source integration
DATA_SOURCE_ESPORTS_USERNAME = None
DATA_SOURCE_ESPORTS_PASSWORD = None
DATA_SOURCE_ESPORTS_BASE_API_URL = None
DATA_SOURCE_ABIOS_USERNAME = None
DATA_SOURCE_ABIOS_PASSWORD = None

SPIDER_BOT_ESPORTS_USERNAME = None
SPIDER_BOT_ESPORTS_PASSWORD = None
SPIDER_BOT_ESPORTS_BASE_API_URL = None
SPIDER_BOT_PROXY = '112.121.184.106:8010'

json_settings_filepath = None
if(os.path.isfile('/etc/config/production.json')):
    from esports.production import *
    json_settings_filepath = '/etc/config/production.json'
elif(os.path.isfile('/etc/config/development.json')):
    from esports.development import *
    json_settings_filepath = '/etc/config/development.json'
else:
    from esports.local import *

json_settings = {}
if json_settings_filepath:
    with open(json_settings_filepath) as fp:
        json_settings = json.load(fp)

if 'esports-data-source' in json_settings:
    ds_settings = json_settings.get('esports-data-source')
    DATA_SOURCE_ESPORTS_USERNAME = \
            ds_settings.get('DATA_SOURCE_ESPORTS_USERNAME')
    DATA_SOURCE_ESPORTS_PASSWORD = \
            ds_settings.get('DATA_SOURCE_ESPORTS_PASSWORD')
    DATA_SOURCE_ESPORTS_BASE_API_URL = \
            ds_settings.get('DATA_SOURCE_ESPORTS_BASE_API_URL')
    DATA_SOURCE_ABIOS_USERNAME = \
            ds_settings.get('DATA_SOURCE_ABIOS_USERNAME')
    DATA_SOURCE_ABIOS_PASSWORD = \
            ds_settings.get('DATA_SOURCE_ABIOS_PASSWORD')

if 'esports-spider-bot' in json_settings:
    ds_settings = json_settings.get('esports-spider-bot')
    SPIDER_BOT_ESPORTS_USERNAME = \
            ds_settings.get('SPIDER_BOT_ESPORTS_USERNAME')
    SPIDER_BOT_ESPORTS_PASSWORD = \
            ds_settings.get('SPIDER_BOT_ESPORTS_PASSWORD')
    SPIDER_BOT_ESPORTS_BASE_API_URL = \
            ds_settings.get('SPIDER_BOT_ESPORTS_BASE_API_URL')
    SPIDER_BOT_PROXY = ds_settings.get('SPIDER_BOT_PROXY')

INSTALLED_APPS += [
    'esports_app',
    'rest_framework_swagger'
]

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': (
                '{levelname} {asctime} [ {pathname} {funcName} ] '
                '{message}'
            ),
            'style': '{',
        },
        'simple': {
            'format': '{levelname} {message}',
            'style': '{',
        },
    },
    'filters': {
        'require_debug_true': {
            '()': 'django.utils.log.RequireDebugTrue',
        },
    },
    'handlers': {
        'logfile': {
            'level': 'WARNING' if ENVIRONMENT == 'live' else 'DEBUG',
            'formatter': 'verbose',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': os.path.join(BASE_DIR, 'logs/app.log'),
            'maxBytes': 250000,
            'backupCount': 10
        },
        'console': {
            'level': 'DEBUG',
            'filters': ['require_debug_true'],
            'formatter': 'simple',
            'class': 'logging.StreamHandler',
        },
        'console_uwsgi': {
            'level': 'WARNING',
            'formatter': 'verbose',
            'class': 'logging.StreamHandler',
        },
        'slack': {
            'level': (
                'ERROR'
                if ENVIRONMENT == 'live'
                else 'WARNING'
            ),
            'api_key': SLACK_LOGGER_API_KEY,
            'class': 'slacker_log_handler.SlackerLogHandler',
            'channel': (
                SLACK_ENV_CHANNEL[ENVIRONMENT]
                if ENVIRONMENT else 'esports-local-logs'
            ),
            'formatter': 'simple',
        },
    },
    'loggers': {
        '': {
            'handlers': (
                ['logfile', 'console_uwsgi']  # no slack for now , 'slack']
                if ENVIRONMENT in ['dev', 'live']
                else ['console', 'logfile']
            ),
            'level': 'DEBUG',
        },
    }
}

if not ENVIRONMENT or ENVIRONMENT not in ['dev', 'live']:
    if 'slack' in LOGGING['handlers']:
        LOGGING['handlers'].pop('slack')
