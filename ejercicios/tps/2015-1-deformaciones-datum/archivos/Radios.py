#!/usr/bin/env python

import numpy as np

lat = float(raw_input())

a = 6378137.0

b = 6356752.3142

bsinl2 = ( np.sin(lat*np.pi/180.) * b ) ** 2

acosl2 = ( np.cos(lat*np.pi/180.) * a ) ** 2

m = (a*b)**2 / (bsinl2+acosl2)**(3./2.)

n = a**2 / (bsinl2+acosl2)**(1./2.)

print "m=%.3f, n=%.3f, medio=%.3f" % (m, n, (m+n)/2)
