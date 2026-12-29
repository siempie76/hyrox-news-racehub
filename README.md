# HYROX & Fitness Racing News — GitHub Race Hub

Met een gratis publieke GitHub-repository houd je de HYROX- en CrossFit-kalender, Elite 15-standen en uitslagen in Android automatisch bij zonder eigen server of nieuwe app-update.

## Setup
1. Maak op github.com een nieuwe **Public repository** aan, bijv. `hyrox-news-racehub`.
2. Upload de inhoud van deze map (`race_hub.json`, `scripts/`, `.github/`).
3. Pas `DEFAULT_REMOTE_URL` in `app/src/commonMain/kotlin/com/enduro/app/racehub/RaceHubRepository.kt` aan naar jouw eigen `raw.githubusercontent.com`-URL.
4. Verhoog `version` telkens als je nieuwe data publiceert (`2`, `3`, ...).
