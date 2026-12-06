// Tailwind v4 lives in its own PostCSS plugin and prefixes CSS itself, so autoprefixer is gone.
// The shape is wind-map's `frontend/postcss.config.js` exactly (SCRUM-710), so the two repos
// share one build wiring rather than two that only look alike.
export default {
  plugins: {
    "@tailwindcss/postcss": {},
  },
};
