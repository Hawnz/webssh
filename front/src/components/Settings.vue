<template>
  <div class="settings">
    <h4>设置</h4>
    <div class="field">
      <label>当前主题：</label>
      <select v-model="theme" @change="onThemeChange">
        <option value="light">亮色主题</option>
        <option value="dark">暗色主题</option>
      </select>
    </div>
    <p>SSH 终端应用 © 2025</p>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useTerminalStore } from '@/stores/terminalStore'

const store = useTerminalStore()
const theme = ref(store.theme)

onMounted(() => {
  theme.value = store.theme
})

const onThemeChange = () => {
  if (theme.value === 'light' || theme.value === 'dark') {
    store.toggleTheme()
  }
}
</script>

<style scoped>
.settings {
  padding: 20px;
  font-size: 14px;
}

.field {
  margin-bottom: 16px;
}

label {
  margin-right: 8px;
  color: var(--text-secondary);
}

select {
  padding: 6px 8px;
  border: 1px solid var(--border-color);
  border-radius: 6px;
  background: var(--bg-secondary);
  color: var(--text-primary);
}

p {
  color: var(--text-secondary);
  font-size: 12px;
  margin-top: 20px;
}
</style>