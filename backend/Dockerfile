FROM node:22-bookworm AS web
WORKDIR /web

COPY frontend/package.json frontend/package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci

COPY frontend/ .
RUN npm run generate

FROM node:22-bookworm AS build
WORKDIR /app

RUN corepack enable && corepack prepare yarn@1.22.22 --activate

COPY backend/package.json backend/yarn.lock ./
RUN --mount=type=cache,target=/root/.cache/yarn \
    yarn install --frozen-lockfile

COPY backend/ .
RUN yarn build

RUN rm -rf node_modules \
 && yarn install --frozen-lockfile --production \
 && yarn cache clean

FROM node:22-bookworm-slim AS runner
WORKDIR /app

ENV NODE_ENV=production \
    PORT=8000 \
    DATA_DIR=/data \
    WEB_DIR=/app/web

USER node

COPY --chown=node:node backend/package.json ./
COPY --chown=node:node --from=build /app/node_modules ./node_modules
COPY --chown=node:node --from=build /app/dist ./dist
COPY --chown=node:node --from=web /web/.output/public ./web

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s CMD node -e "fetch('http://localhost:8000/api/leaderboard').then((r) => process.exit(r.ok ? 0 : 1), () => process.exit(1))"

CMD ["node", "dist/main.js"]
