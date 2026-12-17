<template>
  <div class="config-panel">
    <button class="btn-close" @click="hideConfig" aria-label="关闭配置面板">
      <i class="fas fa-times"></i>
    </button>

    <!-- 动态组件：通过名称渲染 -->
    <component
        :is="currentComponent"
        v-if="currentComponentName"
        v-bind="componentProps"
    />
    <div v-else class="placeholder">选择一个配置项</div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useTerminalStore } from '@/stores/terminalStore'
import HostList from '@/components/HostList.vue'
import AddHost from '@/components/AddHost.vue'
import KeyManager from '@/components/KeyManager.vue'
import Playback from '@/components/Playback.vue'
import Settings from '@/components/Settings.vue'
import SftpPanel from '@/components/SftpPanel.vue'

const store = useTerminalStore()

// 组件映射表
const components = {
  HostList,
  AddHost,
  KeyManager,
  Playback,
  Settings,
  SftpPanel
}

// 当前组件名称
const currentComponentName = computed(() => store.currentConfigComponentName)

// ✅ 新增：为 SftpPanel 准备 props
const componentProps = computed(() => {
  if (currentComponentName.value === 'SftpPanel') {
    const activeId = store.activeTerminalId
    const session = activeId ? store.getTerminalById(activeId) : null
    const isConnected = activeId ? store.terminalSockets.has(activeId) : false
    return {
      hostId: session?.hostId || 0,
      isConnected
    }
  }
  return {}
})

// 当前组件定义
const currentComponent = computed(() => {
  if (!currentComponentName.value) return null
  return components[currentComponentName.value as keyof typeof components]
})

const hideConfig = () => {
  store.hideConfig()
}
</script>

<style scoped>
.config-panel {
  position: relative;
  padding: 12px;
  background: var(--bg-secondary);
  overflow: auto;
  height: 100%;
  box-sizing: border-box;
}

/* 关闭按钮样式 */
.btn-close {
  position: absolute;
  top: 8px;
  right: 8px;
  width: 30px;
  height: 30px;
  border: none;
  border-radius: 50%;
  background: var(--hover-bg);
  color: var(--text-secondary);
  font-size: 16px;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 10;
  transition: all 0.2s ease;
}

.btn-close:hover {
  background: var(--active-bg);
  color: var(--text-primary);
  transform: scale(1.1);
}

.placeholder {
  text-align: center;
  color: var(--text-secondary);
  font-style: italic;
  padding: 40px 0;
}
</style>