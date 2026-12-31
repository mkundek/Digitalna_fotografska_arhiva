# Sučelje su obične statične datoteke (HTML, CSS, JS) – poslužuje ih nginx.
FROM nginx:alpine
COPY index.html app.js style.css config.js vue.global.prod.js /usr/share/nginx/html/
EXPOSE 80
