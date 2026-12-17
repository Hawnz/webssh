<script setup lang="ts">
import {computed, ref} from 'vue'
import { useTerminalStore } from '@/stores/terminalStore'
import HostModal from "@/components/HostModal.vue";

const store = useTerminalStore()

// 当前显示的组件名称
const currentComponentName = computed(() => store.currentConfigComponentName)

// ✅ 修正：通过 activeTerminalId + terminalSockets 判断是否已连接
const canOpenSftp = computed(() => {
  const activeId = store.activeTerminalId
  return activeId !== null && store.terminalSockets.has(activeId)
})

// 切换逻辑：传字符串
const toggleConfig = (name: string) => {
  if (name === 'SftpPanel' && !canOpenSftp.value) {
    alert('请先连接一个终端会话，再使用 SFTP 功能。')
    return
  }

  if (store.currentConfigComponentName === name) {
    store.hideConfig() // 已打开，关闭
  } else {
    store.showConfig(name) // 未打开，切换
  }
}

const showAddModal = ref(false)
const showEditModal = ref(false)
const editingHost = ref(null)

// 打开编辑
const editHost = (host: any) => {
  editingHost.value = host
  showEditModal.value = true
}

// 保存成功后处理
const onHostSaved = (savedHost: any) => {
  console.log('主机已保存:', savedHost)
}
</script>

<template>
  <div class="sidebar">
    <img class="logo" src="@/assets/image/terminal.svg">
    <button @click="toggleConfig('HostList')" :class="{ active: currentComponentName === 'HostList' }" title="主机列表">
      <i class="fas fa-server"></i>
    </button>
    <button @click="showAddModal = true" :class="{ active: currentComponentName === 'AddHost' }" title="添加主机">
      <i class="fas fa-plus-circle"></i>
    </button>
    <!-- SFTP 文件管理（新增）-->
    <button
        @click="toggleConfig('SftpPanel')"
        :class="{
        active: currentComponentName === 'SftpPanel',
        disabled: !canOpenSftp
      }"
        :disabled="!canOpenSftp"
        :title="canOpenSftp ? 'SFTP 文件管理' : '请先连接终端'"
    >
      <i class="fas fa-folder"></i>
    </button>
    <button @click="toggleConfig('KeyManager')" :class="{ active: currentComponentName === 'KeyManager' }" title="密钥管理">
      <i class="fas fa-key"></i>
    </button>
    <button @click="toggleConfig('Playback')" :class="{ active: currentComponentName === 'Playback' }" title="会话回放">
      <i class="fas fa-play-circle"></i>
    </button>
    <button @click="toggleConfig('Settings')" :class="{ active: currentComponentName === 'Settings' }" title="设置">
      <i class="fas fa-cog"></i>
    </button>
    <!-- 添加主机模态框 -->
    <HostModal
        v-model="showAddModal"
        @save="onHostSaved"
    />
  </div>
</template>

<style scoped>
.sidebar {
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-items: center;
  box-sizing: border-box;
  background-color: #f8f9fa;
}

.logo {
  width: 40px;
}

button {
  width: 40px;
  height: 40px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  background: var(--bg-secondary);
  color: var(--text-primary);
  font-size: 18px;
  cursor: pointer;
  transition: all 0.2s ease;
  display: flex;
  align-items: center;
  justify-content: center;
}

/* 高亮当前激活的按钮 */
button.active {
  background: var(--btn-bg);
  color: var(--btn-text);
  transform: translateY(-1px);
  box-shadow: 0 2px 4px rgba(0,0,0,0.2);
}

button:hover:not(.active) {
  background: var(--hover-bg);
  transform: translateY(-1px);
  box-shadow: var(--shadow);
}

button:active {
  transform: translateY(0);
}

/* 禁用按钮样式 */
button.disabled {
  opacity: 0.4;
  cursor: not-allowed;
  transform: none !important;
  box-shadow: none !important;
}

button.disabled:hover {
  background: var(--bg-secondary); /* 不变色 */
  transform: none;
}
</style>