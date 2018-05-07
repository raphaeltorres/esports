## Installation

```
pip install -r requirements.txt
```

## Initialize the database

```
./manage.py makemigrations
./manage.py migrate
```

## Load data

```
./manage.py loaddata outcome_type selection_type bettype betoutcome betselection game_type
```

## Run Django application
```
./manage.py runserver
```