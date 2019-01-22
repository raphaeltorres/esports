from datetime import datetime, timedelta

from celery import shared_task

from esports_app.api.v1.data_source.data_processor import \
    DataProcessor


@shared_task
def integrate_abios_data_on_3rd_day():
    start_date = datetime.now() + timedelta(days=3)
    end_date = start_date + timedelta(hours=24)
    DataProcessor().process_data('abios', start_date, end_date)


@shared_task
def integrate_abios_data_on_within_7day():
    start_date = datetime.now()
    end_date = start_date + timedelta(days=8)
    DataProcessor().process_data('abios', start_date, end_date)


@shared_task
def integrate_source_data(source, start_date, end_date):
    start_date_dt = datetime.strptime(start_date, '%Y-%m-%dT%H:%M:%SZ')
    end_date_dt = datetime.strptime(end_date, '%Y-%m-%dT%H:%M:%SZ')
    DataProcessor().process_data(source, start_date_dt, end_date_dt)
