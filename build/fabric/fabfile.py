import os
import sys

from fabric import Connection, SerialGroup

DEV_ENV = 'dev'
LIVE_ENV = 'live'
ENV_CONF = {
    DEV_ENV: {
        'branch': 'development',
        'servers': [
            'ubuntu@r4pid-test-api.r4espt.com',
            'ubuntu@r4pid-test-espine.r4espt.com',
        ],
    },
    LIVE_ENV: {
        'branch': 'master',
        'servers': [
            'ubuntu@espine.r4espt.com', # esports-live-api
            'ubuntu@api.r4espt.com',  # esports-live-gc
        ],
    }
}

ESPORTS_PYENV = '~/Env/esports/bin/activate'
ESPORTS_SERVERS_ENV_KEY = 'ESPORTS_DEPLOY_TARGETS'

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
    with Directory(connection, '~/esports/libs/odds_spider_bot') as cur_dir:
        with PyEnv(cur_dir, ESPORTS_PYENV) as pyenv:
            pyenv.run('pip install -e .')

    with Directory(connection, '~/esports/') as cur_dir:
        with PyEnv(cur_dir, ESPORTS_PYENV) as pyenv:
            pyenv.run('pip install --upgrade pip')
            pyenv.run('pip install -r requirements.txt')
            if include_db:
                pyenv.run('python manage.py sync_cassandra')
                pyenv.run('python manage.py migrate')
            pyenv.run('python build/fabric/restart_celery.py')


    connection.run('sudo touch /etc/uwsgi/sites/esports.ini')
    connection.run('sudo systemctl reload nginx')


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

    servers = ENV_CONF[env]['servers']
    if os.getenv(ESPORTS_SERVERS_ENV_KEY):
        servers = [
            item.trim() for item in
            os.getenv(ESPORTS_SERVER_ENV_KEY).split(',')
        ]
    pool = SerialGroup(*servers)
    deploy(pool, branch, env, include_db)
