import os.path
import sys

if(os.path.isfile('/etc/config/production.json')):
    from esports.production import *
else:
    from esports.local import *