# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

A deliberately basic todo app used for practice: an Angular client (`client/`) talking to a Node/Express API (`server/`). Each folder is its own npm project with its own `package.json` and `node_modules`; there is no root-level package.json or workspace setup.

## Commands

Run the server and client in two separate terminals (the client depends on the API being up).

```
# API — http://localhost:3000
cd server && npm install && npm start

# Client — http://localhost:4200
cd client && npm install && npm start      # ng serve
cd client && npm run build                 # production build -> client/dist/client
```

- There is no lint script and no server tests. The client has a `npm test` (`ng test`) script, but the generated spec file was removed, so there are currently no tests to run.
- The server has no auto-reload; restart `npm start` after editing `server/index.js`.

## Architecture

- **API (`server/index.js`)** is a single file. Todos live in an in-memory array, so data resets on every restart. Routes: `GET/POST /api/todos`, `PATCH/DELETE /api/todos/:id`. CORS is enabled.
- **Dev proxy:** the client calls relative `/api/...` URLs. `client/proxy.conf.json` forwards `/api` to `localhost:3000`, and it is wired into `angular.json` under `serve.options.proxyConfig`. It only applies to `ng serve`, so a production build needs something else to route `/api` (none is set up).
- **Client (`client/src/app/`)** uses standalone Angular components with signals (no NgModules, no router). `App` in `app.ts` holds the todo list as a signal and calls the API through `HttpClient`, which is provided in `app.config.ts`.

## Theming (light/dark)

Theme handling spans three files, and they must stay in sync:

- `client/src/styles.css` defines all colors as CSS variables (`--bg`, `--surface`, `--text`, `--accent`, ...) under `:root[data-theme='light']` and `:root[data-theme='dark']`. Components must use these variables, never hard-coded colors, or they won't follow the theme.
- `client/src/app/theme.service.ts` holds the theme signal, sets `data-theme` on `<html>`, and persists the choice in `localStorage` under the key `theme`. With no saved value it follows `prefers-color-scheme`.
- `client/src/index.html` contains an inline script that applies the saved theme before Angular boots, to avoid a flash of the wrong theme. It duplicates the service's initial-theme logic and uses the same `theme` storage key, so change both together.

The header toggle switch is in `client/src/app/app.html`, with its styles in `app.css`.
