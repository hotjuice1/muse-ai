import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { viteSingleFile } from 'vite-plugin-singlefile'
import { readFileSync } from 'node:fs'

export default defineConfig(({ mode }) => {
  // Only the standalone demo carries sample images. Live builds read private media from FastAPI.
  const demo = (file, mime) =>
    mode === 'preview'
      ? 'data:image/' +
        mime +
        ';base64,' +
        readFileSync(new URL('./src/' + file, import.meta.url)).toString('base64')
      : ''
  return {
    plugins: [vue(), viteSingleFile()],
    define: {
      __PORTRAIT__: JSON.stringify(demo('sample.png', 'png')),
      __CAFE__: JSON.stringify(demo('cafe.jpg', 'jpeg')),
    },
    server: { proxy: { '/api': 'http://127.0.0.1:3030' } },
  }
})
