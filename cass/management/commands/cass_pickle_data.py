import logging
import pickle
import os

from django.apps import apps
from django.core.management.base import BaseCommand, CommandError

LOGGER = logging.getLogger(__name__)


class Command(BaseCommand):
    def add_arguments(self, parser):
        # Named (optional) arguments
        parser.add_argument(
            '--path',
            action='store_true',
            dest='path',
            default='/tmp/',
            help='Set path',
        )

    def handle(self, *args, **options):
        path = options.get('path', '/tmp/')
        LOGGER.info('base_path: %s', path)
        for model in apps.get_app_config('cass').get_models():
            self._backup_model_data(model, path)

    def _backup_model_data(self, model, path: str) -> None:
        filename = os.path.join(
            path,
            '{}.pickle'.format(model.__name__.lower())
        )
        LOGGER.info('Pickling %s to %s', model.__name__, filename)
        with open(filename, 'wb') as pickle_file:
            pickler = pickle.Pickler(pickle_file)
            count = 0
            for data in model.objects.all().limit(None):
                pickler.dump(dict(data))
                count += 1
            LOGGER.info('Pickled %s in %s', count, model.__name__)
