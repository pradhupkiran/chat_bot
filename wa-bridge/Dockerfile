FROM node:20-slim

WORKDIR /app

# Baileys pulls libsignal from GitHub, so npm needs git
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY package.json ./
RUN npm install --omit=dev

COPY . .

# auth session is persisted here (mount a volume)
RUN mkdir -p /app/wa-session

EXPOSE 3001

CMD ["node", "index.js"]
