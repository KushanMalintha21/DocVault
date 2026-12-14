FROM node:22-slim
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
EXPOSE 5173
# Local development server; production assets are built and served from S3 + CloudFront.
CMD ["npm", "run", "dev"]
