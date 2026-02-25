\# Swiss Real Estate Price Estimation – Classical ML vs LLM Approaches



\## Overview



This repository contains an end-to-end real estate price estimation framework for the Swiss housing market.



The project implements a structured data pipeline and compares classical machine learning models (e.g., XGBoost, kNN) with LLM-based estimation approaches using embeddings, few-shot prompting, and aggregation strategies.



---



\## Project Components



\### 1. Data Pipeline



Located in `skripte/automatisierung`, `skripte/scraping`, `skripte/datenbank`



\- Web scraping of real estate listings

\- Integration of external datasets (transport, regional indicators, tax rates)

\- SQL-based data enrichment

\- Geo-based feature generation (SwissBoundaries shapefiles)

\- Structured preprocessing and cleaning logic



---



\### 2. Modeling



Located in `skripte/modelle`



\#### Classical Models

\- XGBoost

\- Brute-force nearest neighbor (kNN-style)

\- Baseline regression models

\- SHAP-based interpretability analysis

\- Stored hyperparameter configurations



\#### LLM-Based Approaches

\- GPT-4o

\- Gemma

\- Zero-shot estimation

\- Few-shot prompting

\- Embedding-based weighting strategies

\- Prompt template experiments

\- Aggregation of multiple responses



\#### Meta Model

\- Weighted aggregation across model families



---



\## Evaluation



Results are stored in `/resultate`.



Evaluation includes:



\- Multiple train/test splits (1k, 5k, 48k)

\- Kanton-level analysis

\- Typology-level analysis

\- Embedding vs zero-shot comparison

\- Few-shot variation analysis

\- SHAP feature importance plots

\- Error distribution and robustness checks



The framework enables systematic comparison between structured ML models and LLM-based estimators.



---



\## Repository Structure

```

data/           Raw, enriched and prediction datasets

docs/           Data specifications and boundary documentation

resultate/      Performance metrics and plots

skripte/        Full pipeline and modeling logic

requirements.txt

environment.yml

```







---



\## Technical Stack



\- Python

\- XGBoost

\- SHAP

\- SQL

\- OpenAI API (for LLM experiments)

\- Geo-data processing



---



\## Research Focus



How do LLM-based estimation approaches perform compared to classical ML models for structured tabular real estate pricing tasks?



---



\## Setup



Install dependencies:

```

pip install -r requirements.txt

```





LLM experiments require valid API credentials.



