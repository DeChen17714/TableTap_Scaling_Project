# TableTap Scaling Project

TableTap is a full-stack restaurant ordering platform. Owners manage menus, track tables, and process orders, while diners browse QR-powered menus, submit orders, and follow live status updates. This repo contains the production-ready application plus infrastructure automation for Docker and Google Kubernetes Engine (GKE).

## Repository Layout

- `backend/` – FastAPI service, PostgreSQL models, and Google OAuth integration.
- `frontend/` – Static HTML + Alpine.js dashboard, menu, and order-tracking pages.
- `database/` – SQL schema and seed data for local development.
- `k8s/` – Kubernetes manifests covering deployments, services, ingress, HPA, and secrets/config templates.

## Prerequisites

- Python 3.12 (matches the `python:3.12-slim` base image used in Docker)
- Docker Desktop 4.x (optional but recommended for the all-in-one stack)
- PostgreSQL 16 (only required if you do **not** use Docker Compose)

Copy `.env.example` and `backend/.env.example` to local `.env` files, then supply your own credentials. Environment files are intentionally excluded from version control.

## Local Development (without Docker)

1. Create a virtual environment and install dependencies:
   ```bash
   cd backend
   python3.12 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. Start PostgreSQL (via `brew services`, Docker, or another method) so it listens on `localhost:5432` using credentials you configure locally.
3. Initialize the schema and seed data (optional but helpful for demos):
   ```bash
   python init_db.py
   ```
4. Launch the backend API:
   ```bash
   uvicorn app.main:app --reload
   ```
5. Serve the frontend (simple option):
   ```bash
   cd ../frontend/public
   python -m http.server 3000
   ```
6. Visit `http://localhost:3000` for owner/customer flows.

> **Important:** Register your own Google OAuth client for local development and configure its client ID, secret, and redirect URI in your local environment files.

## Local Development (Docker Compose)

1. From the repository root run:
   ```bash
   docker compose up --build
   ```
   This launches PostgreSQL, the FastAPI backend, and the Nginx-hosted frontend. Database migrations and seed scripts from `database/` run automatically on first boot.
2. Navigate to `http://localhost:3000` to exercise the full stack. The backend is accessible at `http://localhost:8000`.

> **Important:** Google OAuth requires credentials registered for the domain where you deploy the application.

## Cloud Deployment (Google Cloud)

The production stack runs on Google Kubernetes Engine. To deploy it in your own project:

1. Build and push images to Artifact Registry:
   ```bash
   gcloud builds submit backend --tag YOUR_REGISTRY/backend:TAG
   gcloud builds submit frontend --tag YOUR_REGISTRY/frontend:TAG
   ```
2. Update the image references in `k8s/backend-deployment.yaml` and `k8s/frontend-deployment.yaml`.
3. Apply the Kubernetes manifests in the following order:
   ```bash
   kubectl apply -f k8s/namespace.yaml
   kubectl apply -f k8s/secrets.yaml
   kubectl apply -f k8s/configmap.yaml
   kubectl apply -f k8s/postgres-deployment.yaml
   kubectl apply -f k8s/backend-deployment.yaml
   kubectl apply -f k8s/frontend-deployment.yaml
   kubectl apply -f k8s/services.yaml
   kubectl apply -f k8s/managed-cert.yaml
   kubectl apply -f k8s/ingress.yaml
   kubectl apply -f k8s/hpa.yaml
   ```
4. Point your domain’s DNS records to the ingress IP address.

### Google OAuth in the cloud

Create local `.env` files from the provided examples, register an OAuth client for your deployment domain, and configure:

- `GOOGLE_CLIENT_ID`
- `GOOGLE_CLIENT_SECRET`
- `GOOGLE_REDIRECT_URI`
- `FRONTEND_BASE_URL`

Using mismatched values results in a redirect mismatch because Google only authorizes the registered domain.

## Testing

Run backend tests from `backend/` with the virtual environment activated:
```bash
pytest
```

## Troubleshooting

- **`psycopg.OperationalError: role "postgres" does not exist`**: Create the PostgreSQL role/database with `createuser postgres --superuser` and `createdb tabletap --owner=postgres`, or run the stack through Docker Compose so the container handles it automatically.
- **Google OAuth redirect mismatch**: Confirm `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`, and `FRONTEND_BASE_URL` match the credentials and domain registered for your deployment.
- **Docker Compose cannot find `.env`**: Verify the file lives at the repository root or supply `docker compose --env-file path/to/file up`.

## License

This project contains academic coursework materials. Confirm with the owner before using it for commercial purposes.
