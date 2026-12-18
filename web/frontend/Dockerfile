# ---------- 1-bosqich: React ilovasini yig'ish ----------
FROM node:22-alpine AS build

WORKDIR /app

COPY package*.json ./
RUN npm ci

COPY . .

# Ishlab chiqarishda API bir xil domenda bo'ladi — Nginx proksi qiladi
ENV VITE_API_BASE=/api/v1
RUN npm run build

# ---------- 2-bosqich: Nginx orqali tarqatish ----------
FROM nginx:1.27-alpine

COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx/default.conf /etc/nginx/conf.d/default.conf
COPY nginx/ssl.conf /etc/nginx/ssl.conf.template
COPY nginx/proxy_params_custom /etc/nginx/proxy_params_custom

# Konfiguratsiyani yig'ish paytida tekshiramiz: xato bo'lsa yangi image
# yasalmaydi va ishlab turgan sayt o'zgarmay qoladi. «backend» nomi faqat
# docker tarmog'ida bor, shuning uchun sinovda vaqtincha 127.0.0.1 qo'yiladi.
RUN cp /etc/nginx/conf.d/default.conf /tmp/default.conf \
    && sed -i 's/server backend:8000/server 127.0.0.1:8000/' /etc/nginx/conf.d/default.conf \
    && nginx -t \
    && cp /tmp/default.conf /etc/nginx/conf.d/default.conf

EXPOSE 80 443
