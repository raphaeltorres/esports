#!/usr/bin/python3

import os
import subprocess

CELERY_PID_FOLDER = os.getenv(
    'ESPORTS_CELERY_PIDS_FOLDER', '/home/ubuntu/celery/pids/'
)
PYTHON_ENV = os.getenv(
    'ESPORTS_PYTHON_ENV', '/home/ubuntu/Env/esports/bin/activate'
)

if os.path.isdir(CELERY_PID_FOLDER):
    open_processes = []
    for pid_file in os.listdir(CELERY_PID_FOLDER):
        pid_file_path = os.path.join(CELERY_PID_FOLDER, pid_file)
        if not os.path.isfile(pid_file_path):
            continue
        print('restarting: ', pid_file_path)
        env_source = ''
        if PYTHON_ENV:
            env_source = 'source ' + PYTHON_ENV + ' && '
        p = subprocess.Popen(
            (
                '{env} '
                'celery multi restart '
                '{worker} '
                '-A esports -l info -c8 --beat '
                '--scheduler=django_celery_beat.schedulers:DatabaseScheduler '
                '--pidfile=$HOME/celery/pids/%p.pid '
                '--logfile=/var/log/esports/celery/logs/%p.log'
            ).format(env=env_source, worker=pid_file[:-4]),
            shell=True,
            executable="/bin/bash"
        )
        open_processes.append(p)
    exit_codes = [p.wait() for p in open_processes]
    print('Done restarting celery workers, ', exit_codes)
else:
    print('No Celery PID folder found')
