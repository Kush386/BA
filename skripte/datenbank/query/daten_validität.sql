-- Median der immo_preise (richtige Daten)
SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY preis) AS median_preis
FROM archiv.archiv_immo_mieten_wohnung
WHERE start < '2024-05-15' and preis <> 'NaN'
AND preis IS NOT NULL;

-- Median der immo_preise (falsche Daten)
SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY preis) AS median_preis
FROM archiv.archiv_immo_mieten_wohnung
WHERE start > '2024-05-15' and preis <> 'NaN'
AND preis IS NOT NULL;
