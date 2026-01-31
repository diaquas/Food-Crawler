/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // Platform brand colors
        doordash: {
          DEFAULT: '#FF3008',
          light: '#FF6B4D',
        },
        ubereats: {
          DEFAULT: '#06C167',
          light: '#34D399',
        },
        grubhub: {
          DEFAULT: '#F63440',
          light: '#FB7185',
        },
        seamless: {
          DEFAULT: '#F05A22',
          light: '#FB923C',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
}
