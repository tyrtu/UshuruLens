# UshuruLens web image: build the SPA, then serve it with nginx.
#
# nginx serves the static files and reverse-proxies /api and /health to the `api` service, so
# the browser talks to a single origin and the app keeps using the same-origin /api/v1 base path.
# No VITE_API_BASE is needed for this deployment shape.

# --- Build stage -------------------------------------------------------------------------
FROM node:22-alpine AS build

WORKDIR /app

# Install dependencies first so layer caching survives source edits.
COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

# --- Runtime stage -----------------------------------------------------------------------
FROM nginx:1.27-alpine AS runtime

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80
