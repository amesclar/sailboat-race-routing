# The bundle is built once, then nginx serves it and proxies the API paths.
#
# Both base images are pinned to a patch tag, so a rebuild does not silently pick up a
# new Alpine or nginx, and `npm ci` installs the exact tree in package-lock.json.
FROM node:24.22.1-alpine AS build

WORKDIR /app

# The audit gate runs in CI against the whole tree; running it again inside the image
# only adds a network dependency to the build.
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY . .

# The build stamp. The context is apps/web, so neither VERSION nor .git is here: Compose and CI
# pass the two parts in, and the bundle says 0.0.0-unknown when they do not.
ARG APP_VERSION=0.0.0
ARG APP_BUILD_SHA=unknown
# The feedback address is public (it is a mailto link) but belongs to whoever runs the build, so
# it is passed in rather than committed. Unset, the page renders no feedback link.
ARG VITE_FEEDBACK_EMAIL=
ENV APP_VERSION=$APP_VERSION \
    APP_BUILD_SHA=$APP_BUILD_SHA \
    VITE_FEEDBACK_EMAIL=$VITE_FEEDBACK_EMAIL

RUN npm run build

FROM nginx:1.29.8-alpine

# Remove the stock server block instead of shadowing it, then hand the bundle to the
# nginx worker user: the master process needs no ownership of the content it serves.
RUN rm -f /etc/nginx/conf.d/default.conf

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
RUN chown -R nginx:nginx /usr/share/nginx/html

EXPOSE 80
