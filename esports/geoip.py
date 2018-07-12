import requests, json, re
from django.conf import settings

class EsportsGeoIP:

	@classmethod
	def ip_country(self, ip_address):
		response = requests.get('https://geoip-db.com/jsonp/{}'.format(ip_address))
		callback = re.search(r'\((.*?)\)', response.text).group(1)
		js = json.loads(callback)

		return js