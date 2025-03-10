-- tabelle für prozedur vorbereiten, sodass Attrubute wie in alle_immo heissen
CREATE TABLE urbanhome_for_plpgsql AS (
SELECT
	a.link:: text,
	a.zimmer::numeric,
	fläche::numeric,
	miete::numeric as preis,
	a.strasse::text,
	a.hausnummer::text as hausnr,
	a.plz::integer,
	a.start::date,
	a.ende::date
FROM urbanhome a
)

--drop table urbanhome_for_plpgsql
--drop table urbanhome_up_to_date
	
CREATE TABLE urbanhome_up_to_date
AS (
WITH combined_data AS (
    SELECT 
        a.link,
        a.zimmer AS zimmeranzahl,
        CAST(a.fläche AS INTEGER) AS fläche,
        CAST(a.preis AS INTEGER) AS preis,
        a.strasse,
        a.hausnr,
        a.plz,
        a.start,
        a.ende,
        b.egid,
        b.cord AS koordinaten_geom,
        b.GGDENAME AS gemeindename,
        b.GDEKT AS kanton,
        b.GGDENR AS bfs_nr,
        b.GASTW AS anzahl_geschosse,
        b.GANZWHG AS anzahl_wohnungen,
        CASE 
            WHEN b.GWAERZH1 = 7400 THEN 'kein wärmeerzeuger'
            WHEN b.GWAERZH1 = 7410 THEN 'wärmepumpe für ein gebäude'
            WHEN b.GWAERZH1 = 7411 THEN 'wärmepumpe für mehrere gebäude'
            WHEN b.GWAERZH1 = 7420 THEN 'thermische solaranlage für ein gebäude'
            WHEN b.GWAERZH1 = 7421 THEN 'thermische solaranlage für mehrere gebäude'
            WHEN b.GWAERZH1 = 7430 THEN 'heizkessel (generisch) für ein gebäude'
            WHEN b.GWAERZH1 = 7431 THEN 'heizkessel (generisch) für mehrere gebäude'
            WHEN b.GWAERZH1 = 7432 THEN 'heizkessel nicht kondensierend für ein gebäude'
            WHEN b.GWAERZH1 = 7433 THEN 'heizkessel nicht kondensierend für mehrere gebäude'
            WHEN b.GWAERZH1 = 7434 THEN 'heizkessel kondensierend für ein gebäude'
            WHEN b.GWAERZH1 = 7435 THEN 'heizkessel kondensierend für mehrere gebäude'
            WHEN b.GWAERZH1 = 7436 THEN 'ofen'
            WHEN b.GWAERZH1 = 7440 THEN 'wärmekraftkopplungsanlage für ein gebäude'
            WHEN b.GWAERZH1 = 7441 THEN 'wärmekraftkopplungsanlage für mehrere gebäude'
            WHEN b.GWAERZH1 = 7450 THEN 'elektrospeicher-zentralheizung für ein gebäude'
            WHEN b.GWAERZH1 = 7451 THEN 'elektrospeicher-zentralheizung für mehrere gebäude'
            WHEN b.GWAERZH1 = 7452 THEN 'elektro direkt'
            WHEN b.GWAERZH1 = 7460 THEN 'wärmetauscher (einschliesslich für fernwärme) für ein gebäude'
            WHEN b.GWAERZH1 = 7461 THEN 'wärmetauscher (einschliesslich für fernwärme) für mehrere gebäude'
            WHEN b.GWAERZH1 = 7499 THEN 'andere'
            ELSE 'unbekannt'
        END AS wärmeerzeuger_heizung,
        CASE 
            WHEN b.GWAERZW1 = 7600 THEN 'kein wärmeerzeuger'
            WHEN b.GWAERZW1 = 7610 THEN 'wärmepumpe'
            WHEN b.GWAERZW1 = 7620 THEN 'thermische solaranlage'
            WHEN b.GWAERZW1 = 7630 THEN 'heizkessel (generisch)'
            WHEN b.GWAERZW1 = 7632 THEN 'heizkessel nicht kondensierend'
            WHEN b.GWAERZW1 = 7634 THEN 'heizkessel kondensierend'
            WHEN b.GWAERZW1 = 7640 THEN 'wärmekraftkopplungsanlage'
            WHEN b.GWAERZW1 = 7650 THEN 'zentraler elektroboiler'
            WHEN b.GWAERZW1 = 7651 THEN 'kleinboiler'
            WHEN b.GWAERZW1 = 7660 THEN 'wärmetauscher (einschliesslich für fernwärme)'
            WHEN b.GWAERZW1 = 7699 THEN 'andere'
            ELSE 'unbekannt'
        END AS wärmeerzeuger_warmwasser,
        CASE 
            WHEN b.gbaup = '8011' THEN 'periode vor 1919'
            WHEN b.gbaup = '8012' THEN 'periode von 1919 bis 1945'
            WHEN b.gbaup = '8013' THEN 'periode von 1946 bis 1960'
            WHEN b.gbaup = '8014' THEN 'periode von 1961 bis 1970'
            WHEN b.gbaup = '8015' THEN 'periode von 1971 bis 1980'
            WHEN b.gbaup = '8016' THEN 'periode von 1981 bis 1985'
            WHEN b.gbaup = '8017' THEN 'periode von 1986 bis 1990'
            WHEN b.gbaup = '8018' THEN 'periode von 1991 bis 1995'
            WHEN b.gbaup = '8019' THEN 'periode von 1996 bis 2000'
            WHEN b.gbaup = '8020' THEN 'periode von 2001 bis 2005'
            WHEN b.gbaup = '8021' THEN 'periode von 2006 bis 2010'
            WHEN b.gbaup = '8022' THEN 'periode von 2011 bis 2015'
            WHEN b.gbaup = '8023' THEN 'periode ab 2016'
            ELSE 'unbekannt'
        END AS bauperiode
    FROM 
        public.urbanhome_for_plpgsql a
    LEFT JOIN 
        public.housing_stat b 
        ON a.plz = b.DPLZ4
        AND a.strasse = b.STRNAME
        AND a.hausnr = b.DEINR
    WHERE 
        a.fläche IS NOT NULL 
        AND a.fläche <> 'NaN'
        AND a.preis IS NOT NULL 
        AND a.preis <> 'NaN'
        AND a.zimmer IS NOT NULL 
        AND a.zimmer <> 'NaN'
        AND a.strasse IS NOT NULL 
        AND a.strasse <> 'NaN'
        AND a.hausnr IS NOT NULL 
        AND a.hausnr <> 'NaN'
        AND a.plz IS NOT NULL
        AND b.cord IS NOT NULL
        AND b.GWAERZH1 IS NOT NULL
        AND b.GWAERZW1 IS NOT NULL
        AND b.GASTW IS NOT NULL
        AND b.GANZWHG IS NOT NULL
        AND b.gbaup IN ('8011','8012','8013','8014','8015','8016','8017','8018','8019','8020','8021','8022','8023')
    LIMIT 10
),
raumgliederungen_data AS (
    SELECT DISTINCT 
        b."bfs gde-nummer" AS bfs_nr,
        b.bezirksname,
        b."stadt/land-typologie" AS typologie_3,
        CASE 
            WHEN b."gemeindetypologie (9 typen)" = '11' THEN 'städtische gemeinde einer grossen agglomeration'
            WHEN b."gemeindetypologie (9 typen)" = '12' THEN 'städtische gemeinde einer mittelgrossen agglomeration'
            WHEN b."gemeindetypologie (9 typen)" = '13' THEN 'städtische gemeinde einer kleinen oder ausserhalb einer agglomeration'
            WHEN b."gemeindetypologie (9 typen)" = '21' THEN 'periurbane gemeinde hoher dichte'
            WHEN b."gemeindetypologie (9 typen)" = '22' THEN 'periurbane gemeinde mittlerer dichte'
            WHEN b."gemeindetypologie (9 typen)" = '23' THEN 'periurbane gemeinde geringer dichte'
            WHEN b."gemeindetypologie (9 typen)" = '31' THEN 'ländliche zentrumsgemeinde'
            WHEN b."gemeindetypologie (9 typen)" = '32' THEN 'ländliche zentral gelegene gemeinde'
            WHEN b."gemeindetypologie (9 typen)" = '33' THEN 'ländliche periphere gemeinde'
            ELSE 'unbekannt'
        END AS typologie_9,
        CASE 
            WHEN b."gemeindetypologie (25 typen)" = '111' THEN 'kernstadt einer grossen agglomeration'
            WHEN b."gemeindetypologie (25 typen)" = '112' THEN 'städtische arbeitsplatzgemeinde einer grossen agglomeration'
            WHEN b."gemeindetypologie (25 typen)" = '113' THEN 'städtische wohngemeinde einer grossen agglomeration'
            WHEN b."gemeindetypologie (25 typen)" = '121' THEN 'kernstadt einer mittelgrossen agglomeration'
            WHEN b."gemeindetypologie (25 typen)" = '122' THEN 'städtische arbeitsplatzgemeinde einer mittelgrossen agglomeration'
            WHEN b."gemeindetypologie (25 typen)" = '123' THEN 'städtische wohngemeinde einer mittelgrossen agglomeration'
            WHEN b."gemeindetypologie (25 typen)" = '134' THEN 'städtische tourismusgemeinde einer kleinen oder ausserhalb einer agglomeration'
            WHEN b."gemeindetypologie (25 typen)" = '136' THEN 'städtische industriegemeinde einer kleinen oder ausserhalb einer agglomeration'
            WHEN b."gemeindetypologie (25 typen)" = '137' THEN 'städtische dienstleistungsgemeinde einer kleinen oder ausserhalb einer agglomeration'
            WHEN b."gemeindetypologie (25 typen)" = '216' THEN 'periurbane industriegemeinde hoher dichte'
            WHEN b."gemeindetypologie (25 typen)" = '217' THEN 'periurbane dienstleistungsgemeinde hoher dichte'
            WHEN b."gemeindetypologie (25 typen)" = '226' THEN 'periurbane industriegemeinde mittlerer dichte'
            WHEN b."gemeindetypologie (25 typen)" = '227' THEN 'periurbane dienstleistungsgemeinde mittlerer dichte'
            WHEN b."gemeindetypologie (25 typen)" = '235' THEN 'periurbane agrargemeinde geringer dichte'
            WHEN b."gemeindetypologie (25 typen)" = '236' THEN 'periurbane industriegemeinde geringer dichte'
            WHEN b."gemeindetypologie (25 typen)" = '237' THEN 'periurbane dienstleistungsgemeinde geringer dichte'
            WHEN b."gemeindetypologie (25 typen)" = '314' THEN 'tourismusgemeinde eines ländlichen zentrums'
            WHEN b."gemeindetypologie (25 typen)" = '316' THEN 'industriegemeinde eines ländlichen zentrums'
            WHEN b."gemeindetypologie (25 typen)" = '317' THEN 'dienstleistungsgemeinde eines ländlichen zentrums'
            WHEN b."gemeindetypologie (25 typen)" = '325' THEN 'ländliche zentral gelegene agrargemeinde'
            WHEN b."gemeindetypologie (25 typen)" = '326' THEN 'ländliche zentral gelegene industriegemeinde'
            WHEN b."gemeindetypologie (25 typen)" = '327' THEN 'ländliche zentral gelegene dienstleistungsgemeinde'
            WHEN b."gemeindetypologie (25 typen)" = '334' THEN 'ländliche periphere tourismusgemeinde'
            WHEN b."gemeindetypologie (25 typen)" = '335' THEN 'ländliche periphere agrargemeinde'
            WHEN b."gemeindetypologie (25 typen)" = '338' THEN 'ländliche periphere mischgemeinde'
            ELSE 'unbekannt'
        END AS typologie_25
    FROM 
        public.raumgliederungen b
),
regionalreport_data AS (
    SELECT DISTINCT 
        b.gemeindecode AS bfs_nr,
        CAST(b.einwohner AS INTEGER) AS anzahl_einwohner,
        ROUND(CAST(b.veränderung_in_prozent AS NUMERIC), 2) AS einwohner_veränderung_in_prozent_2010_zu_2019,
        ROUND(CAST(b.bevölkerungs_dichte_pro_km² AS NUMERIC), 2) AS bevölkerungsdichte_pro_km2,
        ROUND(CAST(b.ausländer_in_prozent AS NUMERIC), 2) AS ausländer_in_prozent,
        ROUND(CAST(b."0_19_jahre" AS NUMERIC), 2) AS alter_0_19_jahre_in_prozent,
        ROUND(CAST(b."20_64_jahre" AS NUMERIC), 2) AS alter_20_64_jahre_in_prozent,
        ROUND(CAST(b."65_jahre_und_mehr" AS NUMERIC), 2) AS alter_65_jahre_und_mehr_in_prozent,
        CAST(b.anzahl_privathaushalte AS INTEGER) AS anzahl_privathaushalte,
        ROUND(CAST(b.durchschnittliche_haushaltsgrösse_in_personen AS NUMERIC), 2) AS durchschnittliche_haushaltsgrösse_in_personen,
        ROUND(CAST(b."gesamtfläche_in_km²_1_" AS NUMERIC), 2) AS gesamtfläche_in_km2,
        ROUND(CAST(b.siedlungsfläche_in_prozent AS NUMERIC), 2) AS siedlungsfläche_in_prozent,
        ROUND(CAST(b.landwirtschafts_fläche_in_prozent AS NUMERIC), 2) AS landwirtschafts_fläche_in_prozent,
        ROUND(CAST(b.wald_und_gehölze_in_prozent AS NUMERIC), 2) AS wald_und_gehölze_in_prozent,
        ROUND(CAST(b.unproduktive_fläche_in_prozent AS NUMERIC), 2) AS unproduktive_fläche_in_prozent,
        ROUND(CAST(b.leerwohnungs_ziffer AS NUMERIC), 2) AS leerwohnungs_ziffer,
        ROUND(CAST(b.neu_gebaute_wohnungen_pro_1000_einwohner AS NUMERIC), 2) AS neu_gebaute_wohnungen_pro_1000_einwohner
    FROM 
        public.regionalreport b
),
steuern_data AS (
    SELECT DISTINCT 
        b."bfs-id" AS bfs_nr,
        b.steuerfuss_total
    FROM 
        public.steuern b
),
nearest_stops AS (
    SELECT DISTINCT ON (cd.link)
        cd.link AS immo_link,
        c.stop_name AS nächste_öv_haltestelle,
        ROUND(ST_Distance(cd.koordinaten_geom::geography, c.cord::geography)) AS distanz_öv_haltestelle_m
    FROM 
        combined_data cd
    JOIN 
        public.oev_haltestellen c
        ON cd.koordinaten_geom IS NOT NULL
        AND c.cord IS NOT NULL
    ORDER BY 
        cd.link, cd.koordinaten_geom <-> c.cord
),
nearest_schools AS (
    SELECT DISTINCT ON (cd.link)
        cd.link AS immo_link,
        s.name AS nächste_schule,
        ROUND(ST_Distance(cd.koordinaten_geom::geography, s.cord::geography)) AS distanz_schule_m
    FROM 
        combined_data cd
    JOIN 
        public.schulen s
        ON cd.koordinaten_geom IS NOT NULL
        AND s.cord IS NOT NULL
    ORDER BY 
        cd.link, cd.koordinaten_geom <-> s.cord
)
SELECT
    ROUND(preis::NUMERIC / NULLIF(fläche, 0), 2) AS preis_pro_m2,
    cd.preis,
    cd.fläche,
    cd.zimmeranzahl,
    LOWER(cd.bauperiode) AS bauperiode,
    cd.anzahl_geschosse,
    cd.anzahl_wohnungen,
    LOWER(cd.wärmeerzeuger_heizung) AS wärmeerzeuger_heizung,
    LOWER(cd.wärmeerzeuger_warmwasser) AS wärmeerzeuger_warmwasser,
    LOWER(cd.strasse) AS strasse,
    LOWER(cd.hausnr) AS hausnr,
    cd.plz,
    LOWER(cd.gemeindename) AS gemeindename,
    LOWER(rg.bezirksname) AS bezirksname,
    LOWER(cd.kanton) AS kanton,
    ST_X(ST_Transform(cd.koordinaten_geom, 4326)) AS longitude_4326, 
    ST_Y(ST_Transform(cd.koordinaten_geom, 4326)) AS latitude_4326,
    cd.koordinaten_geom,
    LOWER(rg.typologie_3) AS typologie_3,
    LOWER(rg.typologie_9) AS typologie_9,
    LOWER(rg.typologie_25) AS typologie_25,
    rr.anzahl_einwohner,
    rr.einwohner_veränderung_in_prozent_2010_zu_2019,
    rr.bevölkerungsdichte_pro_km2,
    rr.ausländer_in_prozent,
    rr.alter_0_19_jahre_in_prozent,
    rr.alter_20_64_jahre_in_prozent,
    rr.alter_65_jahre_und_mehr_in_prozent,
    rr.anzahl_privathaushalte,
    rr.durchschnittliche_haushaltsgrösse_in_personen,
    rr.gesamtfläche_in_km2,
    rr.siedlungsfläche_in_prozent,
    rr.landwirtschafts_fläche_in_prozent,
    rr.wald_und_gehölze_in_prozent,
    rr.unproduktive_fläche_in_prozent,
    rr.leerwohnungs_ziffer,
    rr.neu_gebaute_wohnungen_pro_1000_einwohner,
    st.steuerfuss_total,
    LOWER(ns.nächste_öv_haltestelle) AS nächste_öv_haltestelle,
    ns.distanz_öv_haltestelle_m,
    LOWER(sch.nächste_schule) AS nächste_schule,
    sch.distanz_schule_m,
	cd.egid,
    cd.bfs_nr,
    LOWER(cd.link) AS link,
	'urbanhome' AS datenquelle, -- Quelle anpassen
    cd.start,
    cd.ende
FROM 
    combined_data cd
LEFT JOIN 
    raumgliederungen_data rg 
    ON cd.bfs_nr = rg.bfs_nr
LEFT JOIN
    regionalreport_data rr 
    ON cd.bfs_nr = rr.bfs_nr
LEFT JOIN 
    steuern_data st 
    ON cd.bfs_nr = st.bfs_nr
LEFT JOIN 
    nearest_stops ns 
    ON cd.link = ns.immo_link
LEFT JOIN 
    nearest_schools sch 
    ON cd.link = sch.immo_link
WHERE
    cd.gemeindename IS NOT NULL
    AND rg.bezirksname IS NOT NULL
    AND cd.kanton IS NOT NULL
    AND rg.typologie_3 IS NOT NULL
    AND rg.typologie_9 IS NOT NULL
    AND rg.typologie_25 IS NOT NULL
    AND rr.anzahl_einwohner IS NOT NULL
    AND rr.einwohner_veränderung_in_prozent_2010_zu_2019 IS NOT NULL
    AND rr.bevölkerungsdichte_pro_km2 IS NOT NULL
    AND rr.ausländer_in_prozent IS NOT NULL
    AND rr.alter_0_19_jahre_in_prozent IS NOT NULL
    AND rr.alter_20_64_jahre_in_prozent IS NOT NULL
    AND rr.alter_65_jahre_und_mehr_in_prozent IS NOT NULL
    AND rr.anzahl_privathaushalte IS NOT NULL
    AND rr.durchschnittliche_haushaltsgrösse_in_personen IS NOT NULL
    AND rr.gesamtfläche_in_km2 IS NOT NULL
    AND rr.siedlungsfläche_in_prozent IS NOT NULL
    AND rr.landwirtschafts_fläche_in_prozent IS NOT NULL
    AND rr.wald_und_gehölze_in_prozent IS NOT NULL
    AND rr.unproduktive_fläche_in_prozent IS NOT NULL
    AND rr.leerwohnungs_ziffer IS NOT NULL
    AND rr.neu_gebaute_wohnungen_pro_1000_einwohner IS NOT NULL
    AND st.steuerfuss_total IS NOT NULL
    AND cd.link IS NOT NULL
    AND cd.egid IS NOT NULL
    AND cd.bfs_nr IS NOT NULL
    AND cd.ende IS NOT NULL
);


select * from urbanhome_up_to_date




CREATE OR REPLACE PROCEDURE insert_immo_per_kanton_urbanhome()
LANGUAGE plpgsql
AS $$
DECLARE
    rec RECORD;
    sql_query TEXT;
BEGIN
    -- Tabelle leeren
    TRUNCATE TABLE urbanhome_up_to_date;

    -- Über alle Kantone iterieren, die in den Quelldaten vorkommen
    FOR rec IN
        SELECT DISTINCT b.GDEKT AS kanton
        FROM archiv.archiv_immo_mieten_wohnung a
        JOIN public.housing_stat b
          ON a.plz = b.DPLZ4
         AND a.strasse = b.STRNAME
         AND a.hausnr = b.DEINR
        WHERE a.start < '2024-05-15'
          AND a.fläche IS NOT NULL AND a.fläche <> 'NaN'
          AND a.preis IS NOT NULL AND a.preis <> 'NaN'
          AND a.zimmer IS NOT NULL AND a.zimmer <> 'NaN'
          AND a.strasse IS NOT NULL AND a.strasse <> 'NaN'
          AND a.hausnr IS NOT NULL AND a.hausnr <> 'NaN'
          AND a.plz IS NOT NULL
          AND b.cord IS NOT NULL
          AND b.GWAERZH1 IS NOT NULL
          AND b.GWAERZW1 IS NOT NULL
          AND b.GASTW IS NOT NULL
          AND b.GANZWHG IS NOT NULL
          AND b.gbaup IN ('8011','8012','8013','8014','8015','8016','8017','8018','8019','8020','8021','8022','8023')
    LOOP
        -- Dynamischer SQL-String: Für den aktuellen Kanton werden 10 Datensätze selektiert
        sql_query := format($f$
        INSERT INTO urbanhome_up_to_date
        WITH combined_data AS (
            SELECT 
                a.link,
                a.zimmer AS zimmeranzahl,
                CAST(a.fläche AS INTEGER) AS fläche,
                CAST(a.preis AS INTEGER) AS preis,
                a.strasse,
                a.hausnr,
                a.plz,
                a.start,
                a.ende,
                b.egid,
                b.cord AS koordinaten_geom,
                b.GGDENAME AS gemeindename,
                b.GDEKT AS kanton,
                b.GGDENR AS bfs_nr,
                b.GASTW AS anzahl_geschosse,
                b.GANZWHG AS anzahl_wohnungen,
                CASE 
                    WHEN b.GWAERZH1 = 7400 THEN 'kein wärmeerzeuger'
                    WHEN b.GWAERZH1 = 7410 THEN 'wärmepumpe für ein gebäude'
                    WHEN b.GWAERZH1 = 7411 THEN 'wärmepumpe für mehrere gebäude'
                    WHEN b.GWAERZH1 = 7420 THEN 'thermische solaranlage für ein gebäude'
                    WHEN b.GWAERZH1 = 7421 THEN 'thermische solaranlage für mehrere gebäude'
                    WHEN b.GWAERZH1 = 7430 THEN 'heizkessel (generisch) für ein gebäude'
                    WHEN b.GWAERZH1 = 7431 THEN 'heizkessel (generisch) für mehrere gebäude'
                    WHEN b.GWAERZH1 = 7432 THEN 'heizkessel nicht kondensierend für ein gebäude'
                    WHEN b.GWAERZH1 = 7433 THEN 'heizkessel nicht kondensierend für mehrere gebäude'
                    WHEN b.GWAERZH1 = 7434 THEN 'heizkessel kondensierend für ein gebäude'
                    WHEN b.GWAERZH1 = 7435 THEN 'heizkessel kondensierend für mehrere gebäude'
                    WHEN b.GWAERZH1 = 7436 THEN 'ofen'
                    WHEN b.GWAERZH1 = 7440 THEN 'wärmekraftkopplungsanlage für ein gebäude'
                    WHEN b.GWAERZH1 = 7441 THEN 'wärmekraftkopplungsanlage für mehrere gebäude'
                    WHEN b.GWAERZH1 = 7450 THEN 'elektrospeicher-zentralheizung für ein gebäude'
                    WHEN b.GWAERZH1 = 7451 THEN 'elektrospeicher-zentralheizung für mehrere gebäude'
                    WHEN b.GWAERZH1 = 7452 THEN 'elektro direkt'
                    WHEN b.GWAERZH1 = 7460 THEN 'wärmetauscher (einschliesslich für fernwärme) für ein gebäude'
                    WHEN b.GWAERZH1 = 7461 THEN 'wärmetauscher (einschliesslich für fernwärme) für mehrere gebäude'
                    WHEN b.GWAERZH1 = 7499 THEN 'andere'
                    ELSE 'unbekannt'
                END AS wärmeerzeuger_heizung,
                CASE 
                    WHEN b.GWAERZW1 = 7600 THEN 'kein wärmeerzeuger'
                    WHEN b.GWAERZW1 = 7610 THEN 'wärmepumpe'
                    WHEN b.GWAERZW1 = 7620 THEN 'thermische solaranlage'
                    WHEN b.GWAERZW1 = 7630 THEN 'heizkessel (generisch)'
                    WHEN b.GWAERZW1 = 7632 THEN 'heizkessel nicht kondensierend'
                    WHEN b.GWAERZW1 = 7634 THEN 'heizkessel kondensierend'
                    WHEN b.GWAERZW1 = 7640 THEN 'wärmekraftkopplungsanlage'
                    WHEN b.GWAERZW1 = 7650 THEN 'zentraler elektroboiler'
                    WHEN b.GWAERZW1 = 7651 THEN 'kleinboiler'
                    WHEN b.GWAERZW1 = 7660 THEN 'wärmetauscher (einschliesslich für fernwärme)'
                    WHEN b.GWAERZW1 = 7699 THEN 'andere'
                    ELSE 'unbekannt'
                END AS wärmeerzeuger_warmwasser,
                CASE 
                    WHEN b.gbaup = '8011' THEN 'periode vor 1919'
                    WHEN b.gbaup = '8012' THEN 'periode von 1919 bis 1945'
                    WHEN b.gbaup = '8013' THEN 'periode von 1946 bis 1960'
                    WHEN b.gbaup = '8014' THEN 'periode von 1961 bis 1970'
                    WHEN b.gbaup = '8015' THEN 'periode von 1971 bis 1980'
                    WHEN b.gbaup = '8016' THEN 'periode von 1981 bis 1985'
                    WHEN b.gbaup = '8017' THEN 'periode von 1986 bis 1990'
                    WHEN b.gbaup = '8018' THEN 'periode von 1991 bis 1995'
                    WHEN b.gbaup = '8019' THEN 'periode von 1996 bis 2000'
                    WHEN b.gbaup = '8020' THEN 'periode von 2001 bis 2005'
                    WHEN b.gbaup = '8021' THEN 'periode von 2006 bis 2010'
                    WHEN b.gbaup = '8022' THEN 'periode von 2011 bis 2015'
                    WHEN b.gbaup = '8023' THEN 'periode ab 2016'
                    ELSE 'unbekannt'
                END AS bauperiode,
                row_number() OVER (ORDER BY a.start) as rn
            FROM 
                public.urbanhome_for_plpgsql a
            LEFT JOIN 
                public.housing_stat b 
                ON a.plz = b.DPLZ4
                AND a.strasse = b.STRNAME
                AND a.hausnr = b.DEINR
            WHERE
                a.fläche IS NOT NULL AND a.fläche <> 'NaN'
                AND a.preis IS NOT NULL AND a.preis <> 'NaN'
                AND a.zimmer IS NOT NULL AND a.zimmer <> 'NaN'
                AND a.strasse IS NOT NULL AND a.strasse <> 'NaN'
                AND a.hausnr IS NOT NULL AND a.hausnr <> 'NaN'
                AND a.plz IS NOT NULL
                AND b.cord IS NOT NULL
                AND b.GWAERZH1 IS NOT NULL
                AND b.GWAERZW1 IS NOT NULL
                AND b.GASTW IS NOT NULL
                AND b.GANZWHG IS NOT NULL
                AND b.gbaup IN ('8011','8012','8013','8014','8015','8016','8017','8018','8019','8020','8021','8022','8023')
                AND b.GDEKT = %L
        ),
        raumgliederungen_data AS (
            SELECT DISTINCT 
                b."bfs gde-nummer" AS bfs_nr,
                b.bezirksname,
                b."stadt/land-typologie" AS typologie_3,
                CASE 
                    WHEN b."gemeindetypologie (9 typen)" = '11' THEN 'städtische gemeinde einer grossen agglomeration'
                    WHEN b."gemeindetypologie (9 typen)" = '12' THEN 'städtische gemeinde einer mittelgrossen agglomeration'
                    WHEN b."gemeindetypologie (9 typen)" = '13' THEN 'städtische wohngemeinde einer grossen agglomeration'
                    WHEN b."gemeindetypologie (9 typen)" = '21' THEN 'periurbane gemeinde hoher dichte'
                    WHEN b."gemeindetypologie (9 typen)" = '22' THEN 'periurbane gemeinde mittlerer dichte'
                    WHEN b."gemeindetypologie (9 typen)" = '23' THEN 'periurbane gemeinde geringer dichte'
                    WHEN b."gemeindetypologie (9 typen)" = '31' THEN 'ländliche zentrumsgemeinde'
                    WHEN b."gemeindetypologie (9 typen)" = '32' THEN 'ländliche zentral gelegene gemeinde'
                    WHEN b."gemeindetypologie (9 typen)" = '33' THEN 'ländliche periphere gemeinde'
                    ELSE 'unbekannt'
                END AS typologie_9,
                CASE 
                    WHEN b."gemeindetypologie (25 typen)" = '111' THEN 'kernstadt einer grossen agglomeration'
                    WHEN b."gemeindetypologie (25 typen)" = '112' THEN 'städtische arbeitsplatzgemeinde einer grossen agglomeration'
                    WHEN b."gemeindetypologie (25 typen)" = '113' THEN 'städtische wohngemeinde einer grossen agglomeration'
                    WHEN b."gemeindetypologie (25 typen)" = '121' THEN 'kernstadt einer mittelgrossen agglomeration'
                    WHEN b."gemeindetypologie (25 typen)" = '122' THEN 'städtische arbeitsplatzgemeinde einer mittelgrossen agglomeration'
                    WHEN b."gemeindetypologie (25 typen)" = '123' THEN 'städtische wohngemeinde einer mittelgrossen agglomeration'
                    WHEN b."gemeindetypologie (25 typen)" = '134' THEN 'städtische tourismusgemeinde einer kleinen oder ausserhalb einer agglomeration'
                    WHEN b."gemeindetypologie (25 typen)" = '136' THEN 'städtische industriegemeinde einer kleinen oder ausserhalb einer agglomeration'
                    WHEN b."gemeindetypologie (25 typen)" = '137' THEN 'städtische dienstleistungsgemeinde einer kleinen oder ausserhalb einer agglomeration'
                    WHEN b."gemeindetypologie (25 typen)" = '216' THEN 'periurbane industriegemeinde hoher dichte'
                    WHEN b."gemeindetypologie (25 typen)" = '217' THEN 'periurbane dienstleistungsgemeinde hoher dichte'
                    WHEN b."gemeindetypologie (25 typen)" = '226' THEN 'periurbane industriegemeinde mittlerer dichte'
                    WHEN b."gemeindetypologie (25 typen)" = '227' THEN 'periurbane dienstleistungsgemeinde mittlerer dichte'
                    WHEN b."gemeindetypologie (25 typen)" = '235' THEN 'periurbane agrargemeinde geringer dichte'
                    WHEN b."gemeindetypologie (25 typen)" = '236' THEN 'periurbane industriegemeinde geringer dichte'
                    WHEN b."gemeindetypologie (25 typen)" = '237' THEN 'periurbane dienstleistungsgemeinde geringer dichte'
                    WHEN b."gemeindetypologie (25 typen)" = '314' THEN 'tourismusgemeinde eines ländlichen zentrums'
                    WHEN b."gemeindetypologie (25 typen)" = '316' THEN 'industriegemeinde eines ländlichen zentrums'
                    WHEN b."gemeindetypologie (25 typen)" = '317' THEN 'dienstleistungsgemeinde eines ländlichen zentrums'
                    WHEN b."gemeindetypologie (25 typen)" = '325' THEN 'ländliche zentral gelegene agrargemeinde'
                    WHEN b."gemeindetypologie (25 typen)" = '326' THEN 'ländliche zentral gelegene industriegemeinde'
                    WHEN b."gemeindetypologie (25 typen)" = '327' THEN 'ländliche zentral gelegene dienstleistungsgemeinde'
                    WHEN b."gemeindetypologie (25 typen)" = '334' THEN 'ländliche periphere tourismusgemeinde'
                    WHEN b."gemeindetypologie (25 typen)" = '335' THEN 'ländliche periphere agrargemeinde'
                    WHEN b."gemeindetypologie (25 typen)" = '338' THEN 'ländliche periphere mischgemeinde'
                    ELSE 'unbekannt'
                END AS typologie_25
            FROM 
                public.raumgliederungen b
        ),
        regionalreport_data AS (
            SELECT DISTINCT 
                b.gemeindecode AS bfs_nr,
                CAST(b.einwohner AS INTEGER) AS anzahl_einwohner,
                ROUND(CAST(b.veränderung_in_prozent AS NUMERIC), 2) AS einwohner_veränderung_in_prozent_2010_zu_2019,
                ROUND(CAST(b.bevölkerungs_dichte_pro_km² AS NUMERIC), 2) AS bevölkerungsdichte_pro_km2,
                ROUND(CAST(b.ausländer_in_prozent AS NUMERIC), 2) AS ausländer_in_prozent,
                ROUND(CAST(b."0_19_jahre" AS NUMERIC), 2) AS alter_0_19_jahre_in_prozent,
                ROUND(CAST(b."20_64_jahre" AS NUMERIC), 2) AS alter_20_64_jahre_in_prozent,
                ROUND(CAST(b."65_jahre_und_mehr" AS NUMERIC), 2) AS alter_65_jahre_und_mehr_in_prozent,
                CAST(b.anzahl_privathaushalte AS INTEGER) AS anzahl_privathaushalte,
                ROUND(CAST(b.durchschnittliche_haushaltsgrösse_in_personen AS NUMERIC), 2) AS durchschnittliche_haushaltsgrösse_in_personen,
                ROUND(CAST(b."gesamtfläche_in_km²_1_" AS NUMERIC), 2) AS gesamtfläche_in_km2,
                ROUND(CAST(b.siedlungsfläche_in_prozent AS NUMERIC), 2) AS siedlungsfläche_in_prozent,
                ROUND(CAST(b.landwirtschafts_fläche_in_prozent AS NUMERIC), 2) AS landwirtschafts_fläche_in_prozent,
                ROUND(CAST(b.wald_und_gehölze_in_prozent AS NUMERIC), 2) AS wald_und_gehölze_in_prozent,
                ROUND(CAST(b.unproduktive_fläche_in_prozent AS NUMERIC), 2) AS unproduktive_fläche_in_prozent,
                ROUND(CAST(b.leerwohnungs_ziffer AS NUMERIC), 2) AS leerwohnungs_ziffer,
                ROUND(CAST(b.neu_gebaute_wohnungen_pro_1000_einwohner AS NUMERIC), 2) AS neu_gebaute_wohnungen_pro_1000_einwohner
            FROM 
                public.regionalreport b
        ),
        steuern_data AS (
            SELECT DISTINCT 
                b."bfs-id" AS bfs_nr,
                b.steuerfuss_total
            FROM 
                public.steuern b
        ),
        nearest_stops AS (
            SELECT DISTINCT ON (cd.link)
                cd.link AS immo_link,
                c.stop_name AS nächste_öv_haltestelle,
                ROUND(ST_Distance(cd.koordinaten_geom::geography, c.cord::geography)) AS distanz_öv_haltestelle_m
            FROM 
                combined_data cd
            JOIN 
                public.oev_haltestellen c
                  ON cd.koordinaten_geom IS NOT NULL
                 AND c.cord IS NOT NULL
            ORDER BY 
                cd.link, cd.koordinaten_geom <-> c.cord
        ),
        nearest_schools AS (
            SELECT DISTINCT ON (cd.link)
                cd.link AS immo_link,
                s.name AS nächste_schule,
                ROUND(ST_Distance(cd.koordinaten_geom::geography, s.cord::geography)) AS distanz_schule_m
            FROM 
                combined_data cd
            JOIN 
                public.schulen s
                  ON cd.koordinaten_geom IS NOT NULL
                 AND s.cord IS NOT NULL
            ORDER BY 
                cd.link, cd.koordinaten_geom <-> s.cord
        )
        SELECT
            ROUND(preis::NUMERIC / NULLIF(fläche, 0), 2) AS preis_pro_m2,
            cd.preis,
            cd.fläche,
            cd.zimmeranzahl,
            LOWER(cd.bauperiode) AS bauperiode,
            cd.anzahl_geschosse,
            cd.anzahl_wohnungen,
            LOWER(cd.wärmeerzeuger_heizung) AS wärmeerzeuger_heizung,
            LOWER(cd.wärmeerzeuger_warmwasser) AS wärmeerzeuger_warmwasser,
            LOWER(cd.strasse) AS strasse,
            LOWER(cd.hausnr) AS hausnr,
            cd.plz,
            LOWER(cd.gemeindename) AS gemeindename,
            LOWER(rg.bezirksname) AS bezirksname,
            LOWER(cd.kanton) AS kanton,
            ST_X(ST_Transform(cd.koordinaten_geom, 4326)) AS longitude_4326, 
            ST_Y(ST_Transform(cd.koordinaten_geom, 4326)) AS latitude_4326,
            cd.koordinaten_geom,
            LOWER(rg.typologie_3) AS typologie_3,
            LOWER(rg.typologie_9) AS typologie_9,
            LOWER(rg.typologie_25) AS typologie_25,
            rr.anzahl_einwohner,
            rr.einwohner_veränderung_in_prozent_2010_zu_2019,
            rr.bevölkerungsdichte_pro_km2,
            rr.ausländer_in_prozent,
            rr.alter_0_19_jahre_in_prozent,
            rr.alter_20_64_jahre_in_prozent,
            rr.alter_65_jahre_und_mehr_in_prozent,
            rr.anzahl_privathaushalte,
            rr.durchschnittliche_haushaltsgrösse_in_personen,
            rr.gesamtfläche_in_km2,
            rr.siedlungsfläche_in_prozent,
            rr.landwirtschafts_fläche_in_prozent,
            rr.wald_und_gehölze_in_prozent,
            rr.unproduktive_fläche_in_prozent,
            rr.leerwohnungs_ziffer,
            rr.neu_gebaute_wohnungen_pro_1000_einwohner,
            st.steuerfuss_total,
            LOWER(ns.nächste_öv_haltestelle) AS nächste_öv_haltestelle,
            ns.distanz_öv_haltestelle_m,
            LOWER(sch.nächste_schule) AS nächste_schule,
            sch.distanz_schule_m,
            cd.egid,
            cd.bfs_nr,
            LOWER(cd.link) AS link,
            'urbanhome' AS datenquelle,
            cd.start,
            cd.ende
        FROM 
            combined_data cd
        LEFT JOIN 
            raumgliederungen_data rg 
              ON cd.bfs_nr = rg.bfs_nr
        LEFT JOIN
            regionalreport_data rr 
              ON cd.bfs_nr = rr.bfs_nr
        LEFT JOIN 
            steuern_data st 
              ON cd.bfs_nr = st.bfs_nr
        LEFT JOIN 
            nearest_stops ns 
              ON cd.link = ns.immo_link
        LEFT JOIN 
            nearest_schools sch 
              ON cd.link = sch.immo_link;
        $f$, rec.kanton);

        -- Dynamisches SQL ausführen – für den aktuellen Kanton werden 10 Datensätze eingefügt
        EXECUTE sql_query;

        -- Optional: Nach jedem Insert wird commitet, damit die einzelnen Batches separat geschrieben werden
        COMMIT;
	
		-- Info-Nachricht ausgeben, dass dieser Kanton verarbeitet wurde
		RAISE INFO 'Kanton % verarbeitet', rec.kanton;
    END LOOP;
END;
$$;



CALL insert_immo_per_kanton_urbanhome();


select * from urbanhome_up_to_date



SELECT * FROM urbanhome_up_to_date
UNION ALL
SELECT * FROM alle_immo_2024











	




