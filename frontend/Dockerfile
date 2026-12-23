# Build context: repository root (the frontend imports ../theme design tokens).
# Example: docker build -f frontend/Dockerfile --target production .

# ---- Dependencies -----------------------------------------------------------
FROM node:18-alpine AS deps
WORKDIR /app
COPY frontend/package*.json ./
RUN npm install

# ---- Production static build ------------------------------------------------
FROM deps AS build
WORKDIR /app
COPY frontend/ ./
# The theme folder is copied to /theme so `../theme` and `../../theme` imports
# resolve exactly like they do on a developer machine.
COPY theme /theme
ARG VITE_API_URL=http://localhost:8000
ENV VITE_API_URL=$VITE_API_URL
RUN npm run build

FROM nginx:1.27-alpine AS production
COPY --from=build /app/dist /usr/share/nginx/html
COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]

# ---- Development stage (default, used by docker compose up) -----------------
FROM deps AS dev
WORKDIR /app
COPY frontend/ ./
COPY theme /theme
EXPOSE 5173
CMD ["npm", "run", "dev", "--", "--host"]
