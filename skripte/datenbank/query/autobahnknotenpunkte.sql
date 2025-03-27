-- Autobahnknotenpunkte
SELECT DISTINCT ON (name)
  name,
  way_4326 AS geom  -- wichtig für pgAdmin-Visualisierung
FROM
  osm.planet_osm_point
WHERE
  highway = 'motorway_junction'
  AND name IS NOT NULL
  AND name <> '12'
ORDER BY name;


-- See
SELECT DISTINCT ON (name)
  name,
  ST_Transform(way, 4326) AS geom  -- Transformation in EPSG:4326
FROM
  osm.planet_osm_polygon
WHERE
  "natural" = 'water'
  AND water = 'lake'
  AND name IS NOT NULL
  AND ST_Area(ST_Transform(way, 4326)::geography) > 1000000  -- Fläche größer 1 km² (1.000.000 m²)
ORDER BY name;


WITH horw AS (
  -- Definiert den Punkt Horw (Koordinaten anpassen, falls nötig)
  SELECT ST_SetSRID(ST_Point(8.3, 47.04), 4326)::geography AS geom
),
filtered_lakes AS (
  -- Filtert alle Seen (Polygone) und berechnet gleichzeitig die transformierte Geometrie und die Fläche in m²
  SELECT DISTINCT ON (name)
         name,
         ST_Transform(way, 4326) AS geom,
         ST_Area(ST_Transform(way, 4326)::geography) AS area_m2
  FROM osm.planet_osm_polygon
  WHERE "natural" = 'water'
    AND water = 'lake'
    AND name IS NOT NULL
)
SELECT 
  fl.name,
  ST_Distance(fl.geom::geography, h.geom) AS distance  -- Berechnet die Entfernung in Metern
FROM filtered_lakes AS fl, horw AS h
WHERE fl.area_m2 > 1000000  -- Nur Seen mit Fläche > 1 km²
ORDER BY distance
LIMIT 1;
