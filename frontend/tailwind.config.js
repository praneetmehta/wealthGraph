/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        obsidian: {
          950: '#050505',
          900: '#0A0A0C',
          800: '#121214',
        },
        surface: {
          base:     '#1a1a1a',
          card:     '#222222',
          elevated: '#2a2a2a',
          input:    '#2d2d2d',
          sidebar:  '#1e1e1e',
        },
        frosted: {
          50: '#FDFDFD',
          100: '#F3F4F6',
        },
        brand: {
          primary:   '#06B6D4',
          secondary: '#10B981',
          danger:    '#f87171',
        },
        glass: {
          white: 'rgba(255, 255, 255, 0.05)',
          light: 'rgba(255, 255, 255, 0.1)',
          dark:  'rgba(0, 0, 0, 0.2)',
        },
        cat: {
          blue:   '#3b82f6',
          cyan:   '#67e8f9',
          teal:   '#2dd4bf',
          purple: '#a855f7',
          violet: '#818cf8',
          red:    '#f87171',
        },
        finance: {
          green:      '#4ade80',
          'green-dim':'#22c55e',
          'green-txt':'#86efac',
        },
      },
      boxShadow: {
        'glow-emerald': '0 0 20px rgba(16, 185, 129, 0.4)',
        'glow-ruby':    '0 0 20px rgba(239, 68, 68, 0.4)',
        'glow-cyan':    '0 0 20px rgba(6, 182, 212, 0.4)',
        'card':         '0 1px 3px rgba(0,0,0,0.5), 0 1px 2px rgba(0,0,0,0.6)',
        'card-hover':   '0 4px 12px rgba(0,0,0,0.6)',
      },
      animation: {
        'float': 'float 6s ease-in-out infinite',
        'pulse-glow': 'pulse-glow 2s ease-in-out infinite',
      },
      keyframes: {
        float: {
          '0%, 100%': { transform: 'translateY(0)' },
          '50%': { transform: 'translateY(-10px)' },
        },
        'pulse-glow': {
          '0%, 100%': { opacity: '1', filter: 'brightness(1)' },
          '50%': { opacity: '0.7', filter: 'brightness(1.5)' },
        }
      }
    },
  },
  plugins: [],
}
