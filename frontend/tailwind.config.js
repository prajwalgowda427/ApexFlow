import afTheme from '../theme/tailwind.config.js'

/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: [
    './index.html',
    './src/**/*.{js,ts,jsx,tsx}',
  ],
  ...afTheme,
  plugins: [],
}
