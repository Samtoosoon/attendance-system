/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        igdtuw: {
          primary: "#0B1F5E",
          secondary: "#3B3FA8",
          accent: "#C9A227",
          soft: "#F5F7FC",
        },
      },
      boxShadow: {
        soft: "0 8px 24px rgba(11, 31, 94, 0.12)",
      },
    },
  },
  plugins: [],
}

