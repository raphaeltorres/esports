from datetime import datetime

from django.test import TestCase

from cass.utils import generate_bet_id


class GenerateBetIdTestCase(TestCase):
    def test_generate(self) -> None:
        member_id = 18131
        timestamp = datetime.strptime(
            '2019-01-21 12:38:04', '%Y-%m-%d %H:%M:%S'
        )

        result = generate_bet_id(member_id, timestamp)
        self.assertEqual('BJNCB18131M3804', result[:-3])
