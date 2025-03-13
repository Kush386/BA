CREATE TABLE distanz_ic_haltestelle AS(
WITH unique_stops AS (
    -- Eindeutige Stop-Namen aus oev_haltestellen (nur 10 Einträge)
    SELECT DISTINCT stop_name, cord
    FROM oev_haltestellen
    ORDER BY stop_name
	--LIMIT 1000
),
unique_halts AS (
    -- Eindeutige IC-Haltestellen mit deren Koordinaten
    SELECT DISTINCT h.haltestelle, o.cord
    FROM ic_haltestellen h
    JOIN oev_haltestellen o ON h.haltestelle = o.stop_name
),
nearest_halts AS (
    -- Berechne die Distanz und nummeriere sie pro stop_name
    SELECT 
        s.stop_name, 
        h.haltestelle AS next_haltestelle,
        ST_DistanceSphere(s.cord, h.cord) AS distance_meters,
        ROW_NUMBER() OVER (PARTITION BY s.stop_name ORDER BY ST_DistanceSphere(s.cord, h.cord)) AS rn
    FROM unique_stops s
    JOIN unique_halts h
    ON s.stop_name <> h.haltestelle
)
-- Nur den nächsten Haltestellen-Eintrag pro stop_name behalten
SELECT stop_name, next_haltestelle, distance_meters
FROM nearest_halts
WHERE rn = 1
)
