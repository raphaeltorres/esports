import sys

from fabric import Connection, SerialGroup

DEV_ENV = 'dev'
LIVE_ENV = 'live'
LIVE_API_SERVER_CONN='ubuntu@18.136.84.140'
ENV_CONF = {
    DEV_ENV: {
        'branch': 'development',
        'servers': [
            'ubuntu@13.250.39.179',  # esports-dev-api
            'ubuntu@13.250.127.50',  # esports-dev-gc
        ],
    },
    LIVE_ENV: {
        'branch': 'master',
        'servers': [
            LIVE_API_SERVER_CONN, # esports-live-api
            'ubuntu@13.251.112.122',  # esports-live-gc
        ],
    }
}

ESPORTS_PYENV = '~/Env/esports/bin/activate'

class Prefix:
    def __init__(self, connection, prefix: str) -> None:
        self.connection = connection
        self.prefix = prefix

    def __enter__(self):

        class PrefixWrapper:
            def __init__(self, connection, prefix: str) -> None:
                self.connection = connection
                self.prefix = prefix

            def __getattr__(self, name):
                if name == 'run':
                    return self._wrapped_run()

                return getattr(self.connection, name)

            def _wrapped_run(self):
                def run_wrapper(command, *args, **kwargs):
                    self.connection.run(
                        '{0} && {1}'.format(self.prefix, command),
                        *args,
                        **kwargs
                    )
                return run_wrapper

        return PrefixWrapper(self.connection, self.prefix)

    def __exit__(self, type, value, traceback):
        pass


class Directory(Prefix):
    def __init__(self, connection, directory) -> None:
        super().__init__(connection, 'cd {0}'.format(directory))


class PyEnv(Prefix):
    def __init__(self, connection, activate_path) -> None:
        super().__init__(connection, 'source {0}'.format(activate_path))


def restart_celery_in_api():
    with Connection(LIVE_API_SERVER_CONN) as api_con:
        with Directory(api_con, '~/esports') as cur_dir:
            with PyEnv(cur_dir, ESPORTS_PYENV) as pyenv:
                pyenv.run(
                    'celery multi restart '
                        'esports-worker-1 '
                        '-A esports -l info '
                        '-c8 --beat '
                        '--scheduler=django_celery_beat.schedulers:DatabaseScheduler '
                        '--pidfile=$HOME/celery/pids/%n.pid '
                        '--logfile=$HOME/celery/logs/%n.log '
                )

def migrate_db(connection_uri):
    with Connection(connection_uri) as connection:
        with Directory(connection, '~/esports/') as cur_dir:
            with PyEnv(cur_dir, ESPORTS_PYENV) as pyenv:
                pyenv.run('python manage.py sync_cassandra')
                pyenv.run('python manage.py migrate')

def deploy(connection, branch, env, include_db):
    print('Deploying in ', env, ' with branch: ', branch)
    with Directory(connection, '~/esports/') as cur_dir:
        try:
            cur_dir.run('git diff-index --quiet HEAD --')
        except Exception as e:
            print('Repository is dirty.')
            raise e
        cur_dir.run(
            'git reset --hard '
            '&& git checkout . '
            '&& git fetch origin {0} '
            '&& git checkout {0} '
            '&& git pull origin {0}'.format(branch)
        )
        with PyEnv(cur_dir, ESPORTS_PYENV) as pyenv:
            pyenv.run('pip install --upgrade pip')
            pyenv.run('pip install -r requirements.txt')

    if include_db:
        migrate_db(ENV_CONF[env]['servers'][0])

    connection.run('sudo touch /etc/uwsgi/sites/esports.ini')
    connection.run('sudo systemctl reload nginx')

    if branch == 'master':
        restart_celery_in_api()


if __name__ == '__main__':
    env = DEV_ENV
    include_db = False

    if len(sys.argv) > 1:
        if sys.argv[1].lower() in [DEV_ENV, LIVE_ENV]:
            env = sys.argv[1].lower()
        else:
            print(
                'Invalid {0} environment option. Defaulting to {1}'.format(
                    sys.argv[1],
                    DEV_ENV
                )
            )

    branch = ENV_CONF[env]['branch']
    if len(sys.argv) > 2:
        branch = sys.argv[2]

    if len(sys.argv) > 3 and sys.argv[3]:
        include_db = True

    pool = SerialGroup(*ENV_CONF[env]['servers'])
    deploy(pool, branch, env, include_db)
