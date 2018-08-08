from django.core.management.base import BaseCommand, CommandError
from competition.models import *
from django.contrib.auth.models import User
from django.db import connections

class Command(BaseCommand):

    def handle(self, *args, **options):
        self.odds_update()

    def odds_update(self):
        self.stdout.write('=======Odds Update=======')

        for row in Odds.objects.all().order_by('id'):
            row.odds_update
            self.stdout.write('Odds {} have been update.'.format(row.id))

        self.stdout.write('=======User Database Sync Success=======')