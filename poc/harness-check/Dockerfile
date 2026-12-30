FROM node:24-bookworm-slim
WORKDIR /app
RUN npm install --ignore-scripts --no-audit --no-fund --save-exact @deepseek-ai/dsh@0.4.0-rc.2 && npm cache clean --force
COPY check.mjs ./
USER node
ENV HOME=/tmp
CMD ["timeout", "-k", "2", "35", "node", "/app/check.mjs"]
