FROM node:22-slim

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev

COPY . .

# auth session is persisted here (mount a volume)
RUN mkdir -p /app/wa-session

EXPOSE 3001

CMD ["node", "index.js"]
