# Provider Lookup API

A FastAPI web service that searches the public [NPI Registry](https://npiregistry.cms.hhs.gov/)
for healthcare providers, returns them as clean `Provider` objects, and lets
each user save favorite providers (stored in SQLite).

CS 333 Testing & DevOps final project.

## Endpoints

| Method | Path | What it does |
|---|---|---|
| GET | `/health` | Status + deployed version |
| GET | `/providers/search?state=&city=&postal_code=&limit=` | Search by location |
| GET | `/providers/{npi}` | Look up one provider |
| GET | `/users/{user_id}/favorites` | List a user's favorites |
| POST | `/users/{user_id}/favorites/{npi}` | Save a favorite (409 if duplicate) |
| DELETE | `/users/{user_id}/favorites/{npi}` | Remove a favorite |

Interactive docs: `/docs`

## Run locally (Windows PowerShell)

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```
Open http://localhost:8000/docs

(macOS/Linux: use `source venv/bin/activate` instead.)

## Run the tests

```powershell
coverage run -m unittest discover -s tests -t . -v
coverage report
```
`coverage report` fails if coverage drops below 75%.

- `tests/unit/`: each module tested alone; the NPI Registry is mocked.
- `tests/integration/`: the full app through HTTP with a real temporary
  SQLite file; only the outside registry is mocked.

## Run with Docker

```powershell
docker build -t provider-api .
docker run -p 8000:8000 provider-api
```

## CI/CD

`.github/workflows/ci-cd.yml` runs on every push to `main`:

1. **test**: unit + integration tests and the coverage gate. Any failure stops here.
2. **build**: builds the Docker image and pushes it to GitHub Container Registry (ghcr.io).
3. **deploy**: calls the Render deploy hook, and Render rebuilds and restarts the live app.

"Run workflow" on the Actions tab redeploys with one click.

Note: Render's free tier has no persistent disk, so saved favorites reset on each deploy.
