SELECT DISTINCT ON (name)
  name,
  way AS geom  -- wichtig für pgAdmin-Visualisierung
FROM
  osm.planet_osm_point
WHERE
  highway = 'motorway_junction'
  AND name IS NOT NULL
  AND name <> '12'
ORDER BY name;
