from django.core.management.base import BaseCommand, CommandError
from django.db import connections
from transaction.models import *
from partner.models import *

class Command(BaseCommand):

    def handle(self, *args, **options):
        self.operator_update()

    def operator_update(self):
        self.stdout.write('=======Transaction Operator Update=======')
        transaction = Transaction.objects.all()
        for row in transaction:
            operator_id = row.operator_id
            if not operator_id.isdigit():
                partner = Partner.objects.filter(name__contains=operator_id).first()
                if partner:
                    row.operator_id = partner.id
                    row.save()
        self.stdout.write('=======Transaction Operator Success=======')