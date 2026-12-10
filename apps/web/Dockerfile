# syntax=docker/dockerfile:1
# Local development image for the web app (Vite dev server). Build context: repository root.
# How the production build is served is decided with the Phase 3 deployment work (ADR 0011).
FROM node:22-alpine
ENV COREPACK_ENABLE_DOWNLOAD_PROMPT=0
RUN corepack enable && mkdir /repo && chown node:node /repo
USER node
WORKDIR /repo
# Fetch the pinned pnpm (package.json "packageManager") at build time, not at container start.
COPY --chown=node:node package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN corepack install
COPY --chown=node:node apps/web/package.json apps/web/
RUN pnpm install --frozen-lockfile --filter @onebe/web
COPY --chown=node:node apps/web apps/web
EXPOSE 5173
HEALTHCHECK --interval=5s --timeout=3s --retries=20 \
  CMD wget -q -O /dev/null http://127.0.0.1:5173/ || exit 1
CMD ["pnpm", "--filter", "@onebe/web", "exec", "vite", "--host", "0.0.0.0"]
