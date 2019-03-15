import logging
import pickle

from django.apps import apps
from django.core.management.base import BaseCommand, CommandError
from django.db import connections


LOGGER = logging.getLogger(__name__)


class Command(BaseCommand):
    def handle(self, *args, **options):
        for model in apps.get_app_config('cass').get_models():
            self._backup_model_data(model)

    def _backup_model_data(self, model) -> None:
        LOGGER.info('Pickling %s', model.__name__)
        filename = '/tmp/{}.pickle'.format(model.__name__.lower())
        with open(filename, 'wb') as pickle_file:
            pickler = pickle.Pickler(pickle_file)
            count = 0
            for data in model.objects.all().limit(None):
                pickler.dump(dict(data))
                count += 1
            LOGGER.info('Pickled %s in %s', count, model.__name__)
