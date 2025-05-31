################################################################################
# 1) Pakete laden
################################################################################

library(dplyr)
library(ggplot2)
library(tidyr)
library(corrplot)
library(DataExplorer)
library(sf)
library(rnaturalearth)
library(rnaturalearthdata)
library(jsonlite)
library(tibble)
library(purrr)
library(knitr)
library(stringr)
library(ggtext)

################################################################################
# 2) Datensatz einlesen
################################################################################

immo <- read.csv("../../data/vorläufige_daten/alle_immo_angereichert.csv")
meta_list <- fromJSON("../../data/meta_daten/abc_einteilung.json")

################################################################################
# 3) Erster Überblick über den Datensatz
################################################################################

# Dimensionen: Anzahl Zeilen (Observations) und Spalten (Variablen)
dim(immo)

# Struktur: Datentypen und Beispielwerte pro Spalte
str(immo)

# Erste Zeilen
head(immo)

# Überblick über sämtliche Spaltennamen
names(immo)

# Basisstatistiken für jede Variable
summary(immo)

################################################################################
# 4) Bauperiode zu Baujahr und IC Variablen 0 zu 1 mutieren
################################################################################

# Baujahr
# Funktion definieren, die den Mittelwert oder einen festen Wert zurückgibt
parse_bauperiode <- function(s) {
  # Alle Zahlen im String extrahieren
  numbers <- as.numeric(unlist(regmatches(s, gregexpr("\\d+", s))))
  
  # Wenn "von" und "bis" im Text vorkommen und genau zwei Zahlen gefunden werden
  if (grepl("von", s) && grepl("bis", s) && length(numbers) == 2) {
    lower <- numbers[1]
    upper <- numbers[2]
    return(round((lower + upper) / 2))
  } else if (grepl("vor", s)) {
    return(1900)
  } else if (grepl("ab", s)) {
    return(2020)
  } else {
    return(NA)  # Falls keine der Bedingungen zutrifft
  }
}

# Anwenden der Funktion auf die Spalte 'bauperiode' und speichern in 'baujahr'
immo$baujahr <- sapply(immo$bauperiode, parse_bauperiode)

# IC Variablen
immo$öv_frequenz_zu_ic_min <- ifelse(immo$öv_frequenz_zu_ic_min == 0, 1, immo$öv_frequenz_zu_ic_min)
immo$fahrzeit_ic_haltestelle_min <- ifelse(immo$fahrzeit_ic_haltestelle_min == 0, 1, immo$fahrzeit_ic_haltestelle_min)

################################################################################
# 4) Umwandlung der Datentypen
################################################################################

# Hilfsfunktion zur Umwandlung in numerisch, wenn möglich
convert_to_numeric_if_possible <- function(x) {
  if (is.character(x)) {
    x_num <- suppressWarnings(as.numeric(x))
    if (sum(!is.na(x_num)) / length(x_num) > 0.9) {
      return(x_num)
    } else {
      return(x)
    }
  } else {
    return(x)
  }
}

# Wende die Umwandlung auf alle Spalten an
immo <- as.data.frame(lapply(immo, convert_to_numeric_if_possible))

# Datumsvariablen als Date klassifizieren 
immo$start <- as.Date(immo$start, format = "%Y-%m-%d")
immo$ende  <- as.Date(immo$ende,  format = "%Y-%m-%d")

# Kontrolliere die neuen Typen
str(immo)

################################################################################
# 5) Fehlende Werte (Missing Values) untersuchen
################################################################################

# Anzahl fehlender Werte pro Variable (Ausgangslage)
colSums(is.na(immo))
# Visualisiert
plot_missing(immo)

# Records mit nicht gewollten NA-Werten löschen
cols_check <- setdiff(names(immo), c("hausnr", "ende"))
immo <- immo[complete.cases(immo[, cols_check]), ]

# Anzahl fehlender Werte pro Variable (Bereinigt) --> 439 Records entfernt
colSums(is.na(immo))
# Visualisiert
plot_missing(immo)

################################################################################
# 6) Duplikatsprüfung und Entfernung
################################################################################

# Vektor mit den Spalten, die zur Duplikatsprüfung herangezogen werden sollen
cols_to_check <- c("preis", "fläche", "zimmeranzahl", "latitude_4326", "longitude_4326")

# Erstelle einen logischen Vektor, der TRUE für alle Zeilen enthält, die ein Duplikat in der Kombination aufweisen.
duplicate_rows <- duplicated(immo[, cols_to_check]) | duplicated(immo[, cols_to_check], fromLast = TRUE)

# Erhalte alle Zeilen, die Duplikate darstellen
duplicates <- immo[duplicate_rows, ]

# Sortiere die Duplikate so, dass die gleichen Werte in den Spalten nebeneinander stehen.
duplicates <- duplicates[do.call(order, duplicates[, cols_to_check]), ]

# Ausgabe der Duplikate
print(duplicates)

# Entferne alle Duplikate: Behalte jeweils nur die erste Zeile jeder Gruppe
immo <- immo[!duplicated(immo[, cols_to_check]), ]

################################################################################
# 7) Extremwerte entfernen (Falschangeben in den gescrapten Inseraten)
################################################################################

# Preis
immo <- immo[immo$preis < 8000, ]
immo <- immo[immo$preis > 300, ]

# Fläche
immo <- immo[immo$fläche < 500, ]
immo <- immo[immo$fläche > 12, ]

# Preis pro Quadratmeter
immo <- immo[immo$preis_pro_m2 > 6, ]
immo <- immo[immo$preis_pro_m2 < 120, ]

# Zimmeranzahl
immo <- immo[immo$zimmeranzahl > 0.5, ]
immo <- immo[immo$zimmeranzahl < 8, ]

################################################################################
# 8) Univariate Analysen
################################################################################

# Schweizerkarte Anzahl Immobilien pro Kanton
# 1. Zähle, wie viele Immobilien pro Kanton vorhanden sind
kanton_counts <- immo %>%
  group_by(kanton) %>%
  summarise(count = n())

# Konvertiere die Kantons-Kürzel in Grossbuchstaben, da in den Shapefiles meist z. B. "ZH" stehen
kanton_counts$kanton <- toupper(kanton_counts$kanton)

# 2. Lade die Schweizer Kantonsgrenzen via rnaturalearth
swiss_cantons <- ne_states(country = "Switzerland", returnclass = "sf")

# 3. Führe die Daten zusammen: 
#    Hier wird davon ausgegangen, dass in swiss_cantons die Kantonskürzel in der Spalte "postal" stehen.
swiss_cantons <- merge(swiss_cantons, kanton_counts, by.x = "postal", by.y = "kanton", all.x = TRUE)

# 4. Erstelle den Plot und speichere ihn in einem Objekt
plot <- ggplot(swiss_cantons) +
  geom_sf(aes(fill = count)) +
  scale_fill_viridis_c(option = "plasma", na.value = "grey90") +
  labs(fill = "Anzahl") +
  theme_minimal() +
  theme(
    plot.title = element_blank(),
    axis.title = element_blank(),
    axis.text = element_blank(),
    axis.ticks = element_blank(),
    panel.grid = element_blank()
  )

# 5. Speichere den Plot als PNG
ggsave(
  "schweizerkarte_immobilien_anzahl.png",
  plot = plot,
  width = 8,
  height = 6,
  dpi = 300,
  units = "in",
  limitsize = FALSE
)

################################################################################
# 7) Bivariate Analysen
################################################################################

# Verteilung Quadratmeterpreis 2024 und 2025
# Filtere die Daten und benenne die Gruppen um
filtered_immo <- immo %>%
  filter(datenquelle %in% c("alle_immo_2024", "alle_immo_2025")) %>%
  mutate(jahr = ifelse(datenquelle == "alle_immo_2024", "2024", "2025"))

# Berechne Median und Mittelwert pro Jahr (NA-Werte ausgeschlossen)
stats <- filtered_immo %>%
  group_by(jahr) %>%
  summarise(
    median = median(preis_pro_m2, na.rm = TRUE),
    mean   = mean(preis_pro_m2, na.rm = TRUE)
  ) %>%
  mutate(
    median_str = formatC(median, format = "f", digits = 2),
    mean_str   = formatC(mean, format = "f", digits = 2),
    # Baue fett-formatierte Labels (Wort + Zahl fett)
    label = str_glue("<b>Median:</b> <b>{median_str}</b><br><b>Mean:</b> <b>{mean_str}</b>")
  )

# Erstelle das Histogramm-Plot-Objekt
preis_plot <- ggplot(filtered_immo, aes(x = preis_pro_m2, fill = jahr)) +
  geom_histogram(alpha = 0.7, position = "identity", bins = 30, color = "black") +
  facet_wrap(~ jahr, scales = "free_y") +
  geom_richtext(  # NEU: für HTML-Markup
    data = stats,
    mapping = aes(
      x = Inf, y = Inf,
      label = label
    ),
    hjust = 1.1, vjust = 1.1,
    color = "black",
    size = 4,
    fill = NA, label.color = NA,  # kein Hintergrund, kein Rahmen
    family = "mono"
  ) +
  theme_minimal(base_size = 14) +
  labs(x = "Preis pro Quadratmeter", y = "Anzahl Wohnungen") +
  theme(
    legend.position = "none",
    strip.text = element_text(size = 16, face = "bold")
  )

# Speichere den Plot als PNG-Datei
ggsave(
  filename = "preis_pro_m2_histogramm.png",
  plot = preis_plot,
  width = 8, height = 4, dpi = 300,
  bg = "white"
)

################################################################################
# 8) Korrelation zwischen numerischen Variablen
################################################################################

# Beschrifung aus Meta Daten vorbereiten
mapping_full <- unlist(meta_list)
keys   <- sapply(strsplit(names(mapping_full), "\\."), tail, 1)
labels <- as.character(mapping_full)
meta_data <- tibble(
  key   = keys,
  label = labels
)

# Numerische Daten vorbereiten
immo_num <- immo %>%
  select(-surrogate_id, -hausnr, -plz, -longitude_4326, -latitude_4326, -egid, -bfs_nr) %>%
  select_if(is.numeric) %>%
  na.omit()

# Korrelation berechnen
cor_matrix <- cor(immo_num)

# Mapping nur für tatsächlich im Matrix vorhandene Spalten
mapping <- setNames(
  meta_data$label[match(colnames(cor_matrix), meta_data$key)],
  colnames(cor_matrix)
)

# Dimensionen der Matrix direkt umbenennen
dimnames(cor_matrix) <- list(mapping, mapping)

# Plot erzeugen und speichern
pdf("corrplot.pdf",
    width  = 8,
    height = 8)

par(mar = c(1, 1, 1, 1))

corrplot(cor_matrix,
         method = "circle",
         type   = "lower",
         tl.cex = 0.6,
         tl.col = "black",
         cl.cex = 0.7)

dev.off()  # Device schliessen und Datei schreiben

################################################################################
# 9) Gruppierte Auswertungen
################################################################################

# Gruppierung und Berechnung des Medians für preis_pro_m2 nach typologie_9
immo_median <- immo %>%
  group_by(typologie_9) %>%
  summarise(
    median_preis_pro_m2 = median(preis_pro_m2, na.rm = TRUE),
    count = n()
  ) %>%
  arrange(desc(median_preis_pro_m2))

# Visualisierung: Balkendiagramm des Medians
ggplot(immo_median, aes(x = reorder(typologie_9, median_preis_pro_m2), y = median_preis_pro_m2)) +
  geom_col(fill = "steelblue") +
  coord_flip() +  # Labels werden so besser lesbar
  labs(x = "Typologie", 
       y = "Median Preis pro Quadratmeter")


# Gruppierung und Berechnung des Medians für preis_pro_m2 nach kanton
immo_median <- immo %>%
  group_by(kanton) %>%
  summarise(
    median_preis_pro_m2 = median(preis_pro_m2, na.rm = TRUE),
    count = n()
  ) %>%
  arrange(desc(median_preis_pro_m2))

# Visualisierung: Balkendiagramm des Medians
ggplot(immo_median, aes(x = reorder(kanton, median_preis_pro_m2), y = median_preis_pro_m2)) +
  geom_col(fill = "steelblue") +
  coord_flip() +  # Labels werden so besser lesbar
  labs(x = "Kanton", 
       y = "Median Preis pro Quadratmeter")

################################################################################
# 10) Train-Test-Split definieren
################################################################################

# Mit zusätzlichen train Daten, aber gleichen test Daten spliten
# immo_klein <- read.csv("../../data/bereinigte_daten/immobilien/alle_immo_angereichert.csv")
# immo$surrogate_id <- as.character(immo$surrogate_id)
# immo_klein$surrogate_id <- as.character(immo_klein$surrogate_id)
#for (split_name in c("split_5000", "split_1000", "split_100")) {
#  # Erzeuge named vector: surrogate_id → Split-Wert
#  split_vector <- setNames(immo_klein[[split_name]], immo_klein$surrogate_id)
#  immo[[split_name]] <- "train"
#  matching <- immo$surrogate_id %in% names(split_vector)
#  immo[[split_name]][matching] <- split_vector[immo$surrogate_id[matching]]
#  cat(split_name, "Verteilung:\n")
#  print(table(immo[[split_name]]))}

# Seed für Reproduzierbarkeit setzen
set.seed(123)

# 5000er Split
# Erstelle die neue Spalte und setze standardmäßig "train"
immo$split_5000 <- "train"
# Wähle zufällig 5000 Zeilen aus dem Dataframe
test_indices_5000 <- sample(1:nrow(immo), 5000, replace = FALSE)
# Setze in den ausgewählten Zeilen den Wert "test"
immo$split_5000[test_indices_5000] <- "test"
# Überprüfe die Verteilung der Werte in der neuen Spalte
table(immo$split_5000)

# 1000er Split basierend auf split_5000
# Erstelle die neue Spalte und setze standardmäßig "train"
immo$split_1000 <- "train"
# Ermittle alle Zeilen, in denen split_5000 bereits "test" ist
test_indices_from_5000 <- which(immo$split_5000 == "test")
# Wähle zufällig 1000 Zeilen aus den "test"-Zeilen von split_5000
test_indices_1000 <- sample(test_indices_from_5000, 1000, replace = FALSE)
# Setze in den ausgewählten Zeilen den Wert "test" in split_1000
immo$split_1000[test_indices_1000] <- "test"
# Überprüfe die Verteilung der Werte in split_1000
table(immo$split_1000)

# 100er Split basierend auf split_1000
# Erstelle die neue Spalte und setze standardmäßig "train"
immo$split_100 <- "train"
# Ermittle alle Zeilen, in denen split_1000 bereits "test" ist
test_indices_split_1000 <- which(immo$split_1000 == "test")
# Wähle zufällig 100 Zeilen aus den "test"-Zeilen von split_1000
random_test_indices <- sample(test_indices_split_1000, 100, replace = FALSE)
# Setze in den ausgewählten Zeilen den Wert "test" in split_100
immo$split_100[random_test_indices] <- "test"
# Überprüfe die Verteilung der Werte in split_100
table(immo$split_100)

################################################################################
# 11) Train-Test-Split Verteilung
################################################################################

# Mittelwert und Median (Train)
immo_train <- subset(immo, split_1000 == "train")
cat("Median (train):", median(immo_train$preis, na.rm = TRUE), "\n")
cat("Mittelwert (train):", mean(immo_train$preis, na.rm = TRUE), "\n")


# Anzahl der Einträge pro Kanton (Train vs Test)
levels_kantone <- sort(unique(immo$kanton))
tabelle_train <- table(factor(immo$kanton[immo$split_1000 == "train"], levels = levels_kantone))
tabelle_test <- table(factor(immo$kanton[immo$split_1000 == "test"], levels = levels_kantone))
kombinierte_tabelle <- cbind(Train = tabelle_train, Test = tabelle_test)
print(kombinierte_tabelle)

# Anzahl der Einträge nach Typologie_9 (Train vs Test)
levels_typo <- sort(unique(immo$typologie_9))
tabelle_train <- table(factor(immo$typologie_9[immo$split_1000 == "train"], levels = levels_typo))
tabelle_test <- table(factor(immo$typologie_9[immo$split_1000 == "test"], levels = levels_typo))
kombinierte_tabelle <- cbind(Train = tabelle_train, Test = tabelle_test)
print(kombinierte_tabelle)

# Anzahl der Einträge nach Zimmerkategorie (Train vs Test)
immo$zimmergruppe <- cut(
  immo$zimmer, 
  breaks = c(0.5, 1.5, 4.5, Inf),
  labels = c("1-1.5", "2-4.5", ">=5"), 
  right = TRUE,
  include.lowest = TRUE
)
tabelle_zimmer_train <- table(immo$zimmergruppe[immo$split_1000 == "train"])
tabelle_zimmer_test <- table(immo$zimmergruppe[immo$split_1000 == "test"])
kombinierte_zimmer_tabelle <- cbind(Train = tabelle_zimmer_train, Test = tabelle_zimmer_test)
kombinierte_zimmer_tabelle[is.na(kombinierte_zimmer_tabelle)] <- 0
print(kombinierte_zimmer_tabelle)

################################################################################
# 12) Datensatz abspeichern
################################################################################

# Speichern des Dataframes als CSV mit Zeilennamen
write.csv(immo, file = "../../data/bereinigte_daten/immobilien/alle_immo_angereichert.csv", row.names = FALSE)

################################################################################
# 13) BA Anhand der Datenübersicht erstellen
################################################################################

# 1) Numerische Kennzahlen
numeric_vars <- immo %>% select(where(is.numeric))

numeric_summary <- numeric_vars %>%
  summarise(across(everything(),
                   list(
                     min     = ~min(.  , na.rm = TRUE),
                     q1      = ~quantile(., .25, na.rm = TRUE),
                     median  = ~median(.   , na.rm = TRUE),
                     mean    = ~mean(., na.rm = TRUE),
                     q3      = ~quantile(., .75, na.rm = TRUE),
                     max     = ~max(.  , na.rm = TRUE),
                     sd      = ~sd(., na.rm = TRUE),
                     missing = ~sum(is.na(.))
                   )
  )) %>%
  pivot_longer(
    cols       = everything(),
    names_to   = c("variable", "stat"),
    names_pattern = "(.*)_(.*)$"
  ) %>%
  pivot_wider(
    names_from  = stat,
    values_from = value
  )

# 2) Kategoriale Kennzahlen
cat_vars <- immo %>%
  select(where(~ is.character(.) || is.factor(.))) %>%
  names()

categorical_summary <- map_df(cat_vars, function(varname) {
  vec      <- immo[[varname]]
  freq_tab <- table(vec, useNA = "ifany")
  # Anzahl eindeutiger, nicht-NA-Ausprägungen
  n_levels <- length(unique(vec[!is.na(vec)]))
  # bei ≤30 Levels Liste mit (Level (n=Häufigkeit))
  levels_list <- if (n_levels <= 30) {
    paste0(
      names(freq_tab)[!is.na(names(freq_tab))],
      " (n=", freq_tab[!is.na(names(freq_tab))], ")",
      collapse = "; "
    )
  } else {
    NA_character_
  }
  tibble(
    variable = varname,
    n_levels = n_levels,
    missing  = sum(is.na(vec)),
    levels   = levels_list
  )
})

# Abspeichern
write.csv(numeric_summary,      "../../data/vorläufige_daten/numeric_summary.csv",      row.names = FALSE)
write.csv(categorical_summary,  "../../data/vorläufige_daten/categorical_summary.csv",  row.names = FALSE)
