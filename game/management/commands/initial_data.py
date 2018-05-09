from django.core.management.base import BaseCommand, CommandError
from django.core.management import call_command

class Command(BaseCommand):

    def handle(self, *args, **options):
       self.esport_initial_data()

    def esport_initial_data(self):
        self.stdout.write('=======Loading Esports Initial Data=======')
        call_command('loaddata', 'game_type')
        call_command('loaddata', 'bettype')
        call_command('loaddata', 'outcome_type')
        call_command('loaddata', 'selection_type')
        call_command('loaddata', 'betoutcome')
        call_command('loaddata', 'betselection')






        




