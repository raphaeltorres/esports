import math

def frange(x, y, jump):
	while x < y:
		yield x
		x += jump

def millify(n):
	n = float(n)
	millnames = ['','K',' M','B','T']
	millidx = max(0,min(len(millnames)-1,int(math.floor(0 if n == 0 else math.log10(abs(n))/3))))
	return '{:.02f}{}'.format(n/10**(3*millidx),millnames[millidx])