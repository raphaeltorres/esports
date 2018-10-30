import os.path
import sys

if(os.path.isfile('/etc/config/production.json')):
    from esports.production import *
elif(os.path.isfile('/etc/config/development.json')):
    from esports.development import *
else:
    from esports.local import *