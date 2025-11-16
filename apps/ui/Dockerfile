FROM node:20-alpine
WORKDIR /app
COPY package.json pnpm-lock.yaml* ./
RUN corepack enable && corepack prepare pnpm@9.12.0 --activate
RUN pnpm install || true
COPY . .
EXPOSE 3000
CMD ["pnpm","dev"]
