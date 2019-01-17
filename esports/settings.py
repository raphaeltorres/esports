import os.path
import sys

ENVIRONMENT = None
SLACK_LOGGER_API_KEY = None
SLACK_ENV_CHANNEL = {
    'dev': 'esports-dev-logs',
    'live': 'esports-live-logs'
}

if(os.path.isfile('/etc/config/production.json')):
    from esports.production import *
elif(os.path.isfile('/etc/config/development.json')):
    from esports.development import *
else:
    from esports.local import *


# LOGGING = {
#     'version': 1,
#     'disable_existing_loggers': False,
#     'formatters': {
#         'verbose': {
#             'format': (
#                 '{levelname} {asctime} {module} '
#                 '{process:d} {thread:d} {message}'
#             ),
#             'style': '{',
#         },
#         'simple': {
#             'format': '{levelname} {message}',
#             'style': '{',
#         },
#     },
#     'filters': {
#         'require_debug_true': {
#             '()': 'django.utils.log.RequireDebugTrue',
#         },
#     },
#     'handlers': {
#         'logfile': {
#             'level': 'WARNING',
#             'formatter': 'verbose',
#             'class': 'logging.handlers.RotatingFileHandler',
#             'filename': os.path.join(BASE_DIR, 'logs/app.log'),
#             'maxBytes': 30000,
#             'backupCount': 10
#         },
#         'console': {
#             'level': 'DEBUG',
#             'filters': ['require_debug_true'],
#             'formatter': 'simple',
#             'class': 'logging.StreamHandler',
#         },
#         'slack': {
#             'level': (
#                 'ERROR'
#                 if ENVIRONMENT == 'live'
#                 else 'WARNING'
#             ),
#             'api_key': SLACK_LOGGER_API_KEY,
#             'class': 'slacker_log_handler.SlackerLogHandler',
#             'channel': (
#                 SLACK_ENV_CHANNEL[ENVIRONMENT]
#                 if ENVIRONMENT else 'esports-local-logs'
#             ),
#             'formatter': 'simple',
#         },
#     },
#     'loggers': {
#         '': {
#             'handlers': (
#                 ['logfile', 'console', 'slack']
#                 if ENVIRONMENT in ['dev', 'live']
#                 else ['console']
#             ),
#             'level': 'DEBUG',
#         },
#     }
# }

# if not ENVIRONMENT or ENVIRONMENT not in ['dev', 'live']:
#     LOGGING['handlers'].pop('slack')
