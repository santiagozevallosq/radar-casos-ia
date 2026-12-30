# Radar de Casos de Uso de IA

Radar curado de casos de uso reales de **IA e IA Generativa** (negocios/empresas + técnico/builders), combinando canales de **YouTube (RSS nativo)**, **blogs de ingeniería globales** y **medios de Perú y Latam**, con **favoritos sincronizados en Google (Firebase Auth + Firestore)**.

* **App en vivo (Cloud Run):** https://radar-casos-ia-454064806196.us-east1.run.app
* **Actualización automática:** Todos los días a las **7:00 a. m. hora Perú** (`12:00 UTC`) vía [GitHub Actions](.github/workflows/daily-refresh.yml).

## Fuentes curadas

* **YouTube (RSS nativo, sin API key):** Google Cloud Tech, OpenAI, DeepLearning.AI, Dot CSV, NetworkChuck.
* **Global (Blogs y prensa técnica):** Google AI Blog, OpenAI News, Hugging Face Blog, AWS Machine Learning Blog, Simon Willison's Weblog, MIT Technology Review (AI).
* **Perú y Latam:** Diario Gestión, El Comercio, Forbes Perú, Agencia Andina, Semana Económica, iProUP.

## Arquitectura

* **Backend:** Python + FastAPI en Google Cloud Run (`us-east1`).
* **Base de datos y Favoritos:** Firestore Enterprise (`radar-ia-db`) + Firebase Auth (Google Sign-In) con reglas de seguridad por usuario en `firestore.rules`.
* **Actualización automática:** GitHub Actions diario a las **7:00 a. m. hora Perú** (`12:00 UTC`).

## Desarrollo local

```bash
pip install -r requirements.txt
python3 run.py collect --days 21
python3 run.py serve --port 8000
```

## Pruebas

```bash
python3 -m unittest discover -s tests -v
```
