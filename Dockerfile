# OBD-II Online AI Diagnostics — product server image.
# The build step writes a slim dist/ (HTML, JavaScript modules, CSS, JSON only).
# The Node server serves dist/ and exposes /api/health, /api/vehicle/decode,
# /api/knowledge/search and /api/ai/analyze. No API key is baked into files:
# The build also generates the PWA PNG icons from tools/build_pwa_icons.mjs
# (deterministic, dependency-free); no API key is baked into files: set
# AI_API_KEY (and optional TAVILY_API_KEY / BRAVE_SEARCH_API_KEY) at deploy
# time, or let the user enter a key in the app Settings for this tab only.
FROM node:22-slim
WORKDIR /app
ENV NODE_ENV=production
COPY package.json ./package.json
COPY scripts/build-site.js ./scripts/build-site.js
COPY . .
RUN node OBD_DIAGNOSTICS_PREP/tools/build_pwa_icons.mjs
RUN npm run build
ENV PORT=8080
ENV HOST=0.0.0.0
EXPOSE 8080
STOPSIGNAL SIGTERM
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 CMD node -e "const http=require('http'); http.get({host:'127.0.0.1',port:process.env.PORT||8080,path:'/api/health'}, r=>process.exit(r.statusCode===200?0:1)).on('error',()=>process.exit(1))"
USER node
CMD ["node", "OBD_DIAGNOSTICS_PREP/app/server.mjs"]
