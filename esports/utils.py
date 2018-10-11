import math
from django.conf import settings
from urllib.parse import urlparse

def frange(x, y, jump):
	while x < y:
		yield x
		x += jump

def millify(n):
	n = float(n)
	millnames = ['','K',' M','B','T']
	millidx = max(0,min(len(millnames)-1,int(math.floor(0 if n == 0 else math.log10(abs(n))/3))))
	return '{:.02f}{}'.format(n/10**(3*millidx),millnames[millidx])

def formaturl(participant_logo):
    if participant_logo:
        check_url = urlparse(participant_logo)
        is_logo = all([check_url.scheme, check_url.netloc])
        if not is_logo:
            participant_logo = settings.CLOUD_FRONT_URL + settings.MEDIA_URL + str(participant_logo)
    else:
        participant_logo = None

    return participant_logo