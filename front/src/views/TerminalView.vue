<!-- src/views/TerminalView.vue -->
<template>
  <!-- 🔗 共享模式：极简布局 -->
  <div v-if="isSharedMode" class="shared-terminal-layout">
    <TerminalMain
        mode="shared_viewer"
        :share-token="shareToken"
        class="terminal-main"
    />
    <Toaster position="top-right" :duration="3000" :dismissible="true" :richColors="true" />
  </div>

  <!-- 🖥️ 普通模式：完整布局 -->
  <div
      v-else
      class="layout"
      :class="{ 'config-hidden': !isConfigPanelVisible }"
  >
    <Sidebar class="sidebar" />
    <ConfigPanel
        v-if="isConfigPanelVisible"
        class="config-panel"
    />
    <TerminalHeader class="terminal-header" />
    <TerminalMain class="terminal-main" />
    <TerminalFooter class="terminal-footer" />
    <Toaster
        position="top-right"
        :duration="3000"
        :dismissible="true"
        :richColors="true"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { useTerminalStore } from '@/stores/terminalStore'
import Sidebar from '@/components/Sidebar.vue'
import ConfigPanel from '@/components/ConfigPanel.vue'
import TerminalHeader from '@/components/TerminalHeader.vue'
import TerminalMain from '@/components/TerminalMain.vue'
import TerminalFooter from '@/components/TerminalFooter.vue'
import { Toaster } from 'vue-sonner'

const route = useRoute()
const store = useTerminalStore()

// 🔍 是否为共享模式
const isSharedMode = computed(() => !!route.query.share)
const shareToken = computed(() => route.query.share as string | undefined)

// 📦 普通模式才需要 store 状态
const isConfigPanelVisible = computed(() => store.isConfigPanelVisible)

// 💡 初始化 store（仅普通模式）
onMounted(() => {
  if (!isSharedMode.value) {
    store.init().catch(console.error)
  }
})
</script>

<style scoped>
/* === 共享模式专属样式 === */
.shared-terminal-layout {
  width: 100vw;
  height: 100vh;
  background-color: #000;
  overflow: hidden;
}

.shared-terminal-layout .terminal-main {
  width: 100%;
  height: 100%;
}

/* === 原有布局样式（保持不变）=== */
.layout {
  display: grid;
  box-sizing: border-box;
  height: 100vh;
}

.layout:not(.config-hidden) {
  grid-template-rows: 40px 1fr 30px;
  grid-template-columns: 46px 350px 1fr;
  grid-template-areas:
    "sidebar config terminal-header"
    "sidebar config terminal-main"
    "sidebar config terminal-footer";
}

.layout.config-hidden {
  grid-template-rows: 40px 1fr 30px;
  grid-template-columns: 46px 1fr;
  grid-template-areas:
    "sidebar terminal-header"
    "sidebar terminal-main"
    "sidebar terminal-footer";
}

.sidebar           { grid-area: sidebar; }
.config-panel      { grid-area: config; border-left: 1px solid #ccc; }
.terminal-header   { grid-area: terminal-header; border-left: 1px solid #ccc; }
.terminal-main     { grid-area: terminal-main; border-left: 1px solid #ccc; }
.terminal-footer   { grid-area: terminal-footer; border-left: 1px solid #ccc; }
</style>