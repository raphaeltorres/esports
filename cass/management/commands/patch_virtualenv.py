from django.core.management.base import BaseCommand, CommandError
from django.db import connections
from cass.models import *
from competition.models import *
from datetime import datetime

class Command(BaseCommand):

    def handle(self, *args, **options):
        self.total_number_update()

    def total_number_update(self):
        self.stdout.write('=======Patch Bet Virtual=======')

        for row in BetPlacement.objects.all().limit(None):
            row.virtual = False
            row.save()
            print(row.id, row.virtual)

        self.stdout.write('=======Patch Bet Virtual=======')