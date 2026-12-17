<template>
  <div class="terminal-footer">
    <h5>状态日志</h5>
    <div class="logs">
      <div v-for="(log, i) in store.logs" :key="i" class="log-item">
        {{ log }}
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useTerminalStore } from '@/stores/terminalStore'
const store = useTerminalStore()
</script>

<style scoped>
.terminal-footer {
  background: #f1f1f1;
  padding: 10px;
  overflow: auto;
  font-size: 12px;
  color: #aaa;
}

.logs {
  margin-top: 5px;
  max-height: 60px;
  overflow-y: auto;
}

.log-item {
  margin: 2px 0;
  white-space: nowrap;
}
</style>