from distutils.core import setup
import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

NAME = 'odds_spider_bot'
DESCRIPTION = 'Spider bot that will crawl for bet odds'
VERSION = None

REQUIRES = [
    'beautifulsoup4',
    'selenium==3.141.0',
    'lxml'
]

try:
    with open(os.path.join(BASE_DIR, 'README.md'), encoding='utf-8') as f:
        long_description = '\n' + f.read()
except FileNotFoundError:
    long_description = DESCRIPTION

# Load the package's __version__.py module as a dictionary.
if not VERSION:
    about = {}
    with open(os.path.join(BASE_DIR, NAME, '__version__.py')) as f:
        exec(f.read(), about)
    VERSION = about.get('__version__')


setup(
    name=NAME,
    version=VERSION,
    description=DESCRIPTION,
    long_description=long_description,
    long_description_content_type='text/markdown',
    author='R4pid Inc. - Dev',
    author_email='dev@r4pid.com',
    install_requires=REQUIRES,
    test_suite='tests'
)
