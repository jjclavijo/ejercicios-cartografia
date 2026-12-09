ogr2ogr -f geojson provincias.geojson provincias.shp

# TopoJSON es una extensión para GeoJSON que soporta topología,
# ver : https://github.com/topojson/topojson
geo2topo -o provincias.topojson -q 1E6 provincias.geojson 
toposimplify -o provincias2.topojson -s 1E-4 provincias.topojson 
topo2geo provincias=provincias2.geojson < provincias2.topojson 
