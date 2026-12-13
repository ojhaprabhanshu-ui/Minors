# Vireza deployment preparation

The repository contains three separately deployed services: the Vite frontend, the Node/MongoDB authentication API, and the Flask AI API. Use MongoDB Atlas (or another reachable MongoDB deployment) and deploy the frontend and APIs over HTTPS. This repository is prepared for a static Vercel frontend; the two APIs can run on Render or equivalent services.

## Build and start commands

- Frontend build: `npm ci && npm run build` in `frontend`; publish `frontend/dist`. `frontend/vercel.json` routes client-side paths to the SPA entry point.
- Authentication API: `npm ci && npm start` in `backend/backend_main_server`.
- AI API: install `backend/aiservices/requirements.txt`, then run `waitress-serve --host=0.0.0.0 --port=$PORT wsgi:app` from `backend/aiservices`.
- The AI service needs the `antiword` operating-system package to parse legacy `.doc` files. If it is unavailable, those files are rejected with the unreadable-document message.

## Environment variables

Frontend (`frontend/.env.production` in the build environment):

- `VITE_AUTH_API_URL`: public HTTPS origin of the Node API.
- `VITE_AI_API_URL`: public HTTPS origin of the Flask API.

Node API (`backend/backend_main_server`):

- `NODE_ENV=production`
- `PORT` (provided by the hosting platform)
- `MONGO_URI` (private MongoDB connection string)
- `JWT_SECRET_KEY` (long random secret; never expose to Vite)
- `FRONTEND_ORIGINS` (comma-separated exact frontend origins)
- `COOKIE_SAME_SITE`: `none` for cross-site frontend/API domains; HTTPS is required. Use `lax` for same-site deployments.

Flask API (`backend/aiservices`):

- `PORT` (provided by the hosting platform)
- `FRONTEND_ORIGINS` (comma-separated exact frontend origins)
- `OPENROUTER_API_KEY` and/or `GEMINI_API_KEY` (server-side only; interview generation requires provider access)

Never commit real `.env` files. Add the production values in each host's secret/environment settings.

## Deployment steps

1. Create a production MongoDB database and allow only the Node API host to connect.
2. Deploy `backend/backend_main_server` with its environment values. Confirm the service logs show a successful MongoDB connection before using authentication.
3. Deploy `backend/aiservices` with its Python requirements, `antiword`, and AI provider keys. Confirm its `/` health endpoint responds.
4. Build and deploy `frontend` with the two public API origins as Vite build variables. The Vite values are embedded in the static build, so rebuild after changing either value.
5. Set the exact production frontend origin in both API services. For cookies across distinct sites, set `COOKIE_SAME_SITE=none` on Node and require HTTPS.
6. Verify signup, login, authenticated refresh, logout, resume analysis, each interview route, and SPA deep links against the deployed services.

Production deployment has not been performed from this workspace: hosting accounts, domain names, production MongoDB, and AI keys were not supplied. Interview sessions and analyzed resumes are currently held in process memory by Flask, so use a single AI-service instance with session affinity until persistent shared storage is added; restarts invalidate active sessions and analysis IDs.
