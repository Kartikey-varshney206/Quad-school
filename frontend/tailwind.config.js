/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: {
          950: "#060913",
          900: "#0B1120",
          800: "#111A2E",
          700: "#19243E",
        },
      },
    },
  },
  plugins: [],
};
