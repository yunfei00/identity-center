FROM node:24-alpine@sha256:deb5d6677935319519001805859a80efb24b45a7e9e291f574809f3b938eba6f AS base
WORKDIR /app
COPY package.json package-lock.json ./

FROM base AS build
RUN npm ci --no-audit --no-fund
COPY browser.js ./
RUN npm run build

FROM base
RUN npm ci --omit=dev --ignore-scripts --no-audit --no-fund
COPY --from=build /app/app.js ./
COPY server.mjs policy.mjs index.html ./
USER node
CMD ["node","server.mjs"]
