import numpy as np
import matplotlib.pyplot as plt
from osgeo import ogr, osr

wgs84 = osr.SpatialReference()
wgs84.ImportFromEPSG(4326)

geocent = osr.SpatialReference()
geocent.ImportFromProj4('+proj=geocent +datum=WGS84 +units=m +no_defs')

transform = osr.CoordinateTransformation(wgs84, geocent)

AntartidaShp = ogr.Open('antartica.shp')
layer = AntartidaShp.GetLayer()

features = [ layer.GetFeature(i) for i in range(layer.GetFeatureCount())]
features_geom = [feat.geometry() for feat in features]
puntos = [[geom.GetPoint(i) for i in range(geom.GetPointCount())] for geom in features_geom]

punt3d = [transform.TransformPoints(lista) for lista in puntos]
#npPun3d = np.concatenate(punt3d)

with open('./ssarasa.txt','w') as f:
    print >>f, npPun3d.tolist()
plt.plot(npPun3d[::20,0],npPun3d[::20,1])
plt.show()
plt.plot(npPun3d[::40,0],npPun3d[::40,1])
plt.show()
plt.plot(npPun3d[::100,0],npPun3d[::100,1])
plt.show()
plt.plot(npPun3d[::100,0],npPun3d[::100,1],'o-)
plt.plot(npPun3d[::100,0],npPun3d[::100,1],'o-')
plt.show()
plt.plot(npPun3d[::100,0],npPun3d[::200,1],'o-')
plt.plot(npPun3d[::200,0],npPun3d[::200,1],'o-')
plt.show()
hist
%history?
%history -f shp2Geocen.py
