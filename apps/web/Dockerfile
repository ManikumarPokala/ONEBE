# syntax=docker/dockerfile:1
# Local development image for the web app (Vite dev server). Build context: repository root.
# The production build is served differently (Phase 3, ADR 0001).
FROM node:22-alpine
RUN corepack enable
WORKDIR /repo
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY apps/web/package.json apps/web/
RUN pnpm install --frozen-lockfile --filter @onebe/web
COPY apps/web apps/web
USER node
EXPOSE 5173
CMD ["pnpm", "--filter", "@onebe/web", "dev", "--host", "0.0.0.0"]
