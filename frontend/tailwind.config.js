/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        gov: {
          50: '#eff6ff',
          100: '#dbeafe',
          600: '#1d4ed8',
          700: '#1e40af',
          800: '#1e3a8a',
          900: '#0f2557',
        },
        eth: {
          green: '#078930',
          gold: '#D4A017',
          red: '#DA121A',
        },
      },
    },
  },
  plugins: [],
};
