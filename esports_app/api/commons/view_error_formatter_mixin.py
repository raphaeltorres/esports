import json
import logging
import re
import types

from rest_framework.response import Response
from rest_framework.request import Request


LOGGER = logging.getLogger(__name__)


class ViewErrorFormatterMixin(object):
    UNHANDLED_ERROR = 0
    INVALID_TOKEN_ERROR = 1
    VALIDATION_ERROR = 2

    REGEX_ERROR_MAP = {
        INVALID_TOKEN_ERROR: [
            (
                r'^[{\" \'\n\:\w]+\[ErrorDetail'
                r'\(string\=\'(?P<message>[(Token)\w. ]+)\','
            )
        ],
        VALIDATION_ERROR: [
            (
                r'^[{\" \'\n:\w\[\]\(\)\=\-\w\.,]+(?P<message>malay_odds)'
                r'[\': \[]+ErrorDetail\(string\='
                r'\'(?P<value>[\w. \-\+]+)\', code'
            ),
            (
                r'^[{\" \'\n\:\w\[]+ErrorDetail\(string\='
                r'\'(?P<message>[\w. ]+) (?P<value>[\d\.\-]+)\', code'
            ),
            (
                r'^[{}\w,\.\" \'\n\:\w\[\]\(\)]+'
                r'ErrorDetail\(string\=\'(?P<message>.+)\', code'
            ),
            (
                r'^[{\" \'\n\:\w]+ErrorDetail'
                r'\(string\=\'(?P<message>[\w. ]+)\', code'
            ),
            (
                r'^[{\" \'\n\:\w]+\[ErrorDetail'
                r'\(string\=\'(?P<message>[\w. ]+)\', code'
            ),
            (
                r'^[{\" \'\n\:\w\[]+\[[\n\']+?(?P<message>.+) '
                r'(?P<value>[\d\.\-]+)[\'\"]'
            ),
            r'^[{\" \'\n\:\w]+\[[\n\']+?(?P<message>.+)[\'\"]'
        ]
    }

    def dispatch(self, request: Request, *args, **kwargs) -> Response:
        response = super().dispatch(request, *args, **kwargs)

        LOGGER.debug('checking response')
        if response.status_code >= 400 and response.status_code < 500:
            LOGGER.debug('response status is >=400')

            data = {
                # 'code': self.UNHANDLED_ERROR,
                'msg': str(response.data),
                'value': None
            }
            if isinstance(response.data, types.GeneratorType):
                data['msg'] = str([i for i in response.data])

            LOGGER.debug('checking error code for: %s', str(response.data))
            for key, regex_list in self.REGEX_ERROR_MAP.items():
                for regex in regex_list:
                    match = re.match(regex, data['msg'])
                    if match:
                        group = match.groupdict()
                        # data['code'] = key
                        data['msg'] = group.get('message')
                        if data['msg'] == 'malay_odds':
                            data['msg'] = 'New odds is'

                        if group.get('value'):
                            data['value'] = group.get('value')
                        break

            response.data = data
            response.content_type = 'application/json'

        return response
