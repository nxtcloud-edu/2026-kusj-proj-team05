export default defineNuxtConfig({
  compatibilityDate: "2026-12-01",
  ssr: false,
  devtools: { enabled: false },
  css: ["~/assets/scss/main.scss"],
  app: {
    head: {
      title: "議員相 · 나와 닮은 정치인 찾기",
      htmlAttrs: { lang: "ko" },
      link: [{ rel: "icon", href: "data:," }],
    },
  },
  nitro: {
    devProxy: {
      "/api": { target: "http://127.0.0.1:8000/api", changeOrigin: true },
      "/photos": { target: "http://127.0.0.1:8000/photos", changeOrigin: true },
    },
  },
});
