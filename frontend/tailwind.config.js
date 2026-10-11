/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        paper: { DEFAULT: "#f7f5f0", deep: "#efebe3", card: "#fffefb" },
        ink: { DEFAULT: "#1d1c1a", soft: "#55524c", faint: "#8b8780", line: "#e3ded4" },
        accent: { DEFAULT: "#b4432a", soft: "#f6e4dd", deep: "#8f3320" },
        moss: { DEFAULT: "#3f6b4f", soft: "#e2ece4" },
        sky: { DEFAULT: "#2f5a8f", soft: "#e1e9f3" },
      },
      fontFamily: {
        serif: ['"Fraunces"', "Georgia", "serif"],
        sans: ['"Inter"', "system-ui", "sans-serif"],
      },
      boxShadow: {
        card: "0 1px 0 rgba(29,28,26,.04), 0 1px 3px rgba(29,28,26,.06)",
        lift: "0 10px 30px -10px rgba(29,28,26,.25)",
      },
    },
  },
  plugins: [],
};
