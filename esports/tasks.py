from __future__ import absolute_import, unicode_literals
from .celery import app
from django.apps import apps

def _competiton(model_name):
	return apps.get_model('competition', model_name)
	
@app.task
def add(x, y):
	competition = _competiton('Competition').objects.get(pk=1)
	print(competition)
	return x + y


@app.task
def mul(x, y):
    return x * y


@app.task
def xsum(numbers):
    return sum(numbers)