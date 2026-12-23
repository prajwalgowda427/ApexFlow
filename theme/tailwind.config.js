/**
 * ApexFlow design tokens -> Tailwind theme extension.
 *
 * Imported by frontend/tailwind.config.js:
 *   import afTheme from '../theme/tailwind.config.js'
 *   export default { darkMode: 'class', content: [...], ...afTheme, plugins: [] }
 *
 * Colours reference the RGB CSS variables defined in theme/tokens.css so the
 * same `af-*` utilities work in light and dark mode (Tailwind emits
 * `rgb(var(--af-primary-rgb) / <alpha-value>)`).
 */
const token = (name) => `rgb(var(--af-${name}) / <alpha-value>)`;

export default {
  theme: {
    extend: {
      colors: {
        af: {
          primary: token('primary-rgb'),
          'primary-strong': token('primary-strong-rgb'),
          'on-primary': token('on-primary-rgb'),
          accent: token('accent-rgb'),
          'grad-from': token('grad-from-rgb'),
          'grad-to': token('grad-to-rgb'),
          bg: token('bg-rgb'),
          surface: token('surface-rgb'),
          'surface-2': token('surface-2-rgb'),
          ink: token('ink-rgb'),
          body: token('body-rgb'),
          muted: token('muted-rgb'),
          border: token('border-rgb'),
          'border-strong': token('border-strong-rgb'),
          success: token('success-rgb'),
          warning: token('warning-rgb'),
          danger: token('danger-rgb'),
          info: token('info-rgb'),
        },
      },
      fontFamily: {
        sans: ['Inter', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'Roboto', 'Helvetica', 'Arial', 'sans-serif'],
        mono: ['JetBrains Mono', 'SFMono-Regular', 'Consolas', 'Liberation Mono', 'monospace'],
      },
      borderRadius: {
        sm: '6px',
        md: '8px',
        lg: '12px',
        xl: '14px',
        '2xl': '18px',
        '3xl': '24px',
      },
      boxShadow: {
        'af-sm': 'var(--af-shadow-sm)',
        'af-md': 'var(--af-shadow-md)',
        'af-lg': 'var(--af-shadow-lg)',
        'af-glow': 'var(--af-glow)',
      },
      backgroundImage: {
        'af-grad': 'var(--af-grad)',
        'af-grad-soft': 'var(--af-grad-soft)',
      },
      keyframes: {
        'af-fade-in': {
          '0%': { opacity: '0', transform: 'translateY(12px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        'af-blob': {
          '0%, 100%': { transform: 'translate(0, 0) scale(1)' },
          '33%': { transform: 'translate(24px, -48px) scale(1.08)' },
          '66%': { transform: 'translate(-20px, 20px) scale(0.94)' },
        },
        'af-float': {
          '0%, 100%': { transform: 'translateY(0)' },
          '50%': { transform: 'translateY(-10px)' },
        },
      },
      animation: {
        'af-fade-in': 'af-fade-in 0.6s cubic-bezier(0.22, 1, 0.36, 1) forwards',
        'af-blob': 'af-blob 9s ease-in-out infinite',
        'af-float': 'af-float 6s ease-in-out infinite',
      },
    },
  },
};
