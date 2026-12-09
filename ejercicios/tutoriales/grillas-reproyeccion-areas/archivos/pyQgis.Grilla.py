layer = QgsVectorLayer('LineString?crs=4326','grilla','memory')

i,m = 10,1

paralelos = [QgsLineString([QgsPoint(x,y) for x in range(-180,181,m)]) for y in range(-90,91,i)]
meridianos = [QgsLineString([QgsPoint(x,y) for y in range(-90,91,m)]) for x in range(-180,181,i)]

with edit(layer):
    for linea in [*paralelos,*meridianos]:
        f = QgsFeature()
        _ = f.setGeometry(linea)
        _ = layer.addFeature(f)

QgsProject.instance().addMapLayer(layer)
