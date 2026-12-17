<!-- src/components/HostList.vue -->
<template>
  <div class="host-list">
    <!-- 搜索框 -->
    <div class="search-box">
      <input
          v-model="searchQuery"
          type="text"
          placeholder="搜索主机..."
          class="search-input"
          :disabled="isHostsLoading"
      />
      <button
          class="refresh-btn"
          @click="refresh"
          :disabled="isHostsLoading"
      >
        {{ isHostsLoading ? '加载中...' : '刷新' }}
      </button>
    </div>

    <!-- 主机列表 -->
    <ul class="hosts">
      <li
          v-for="host in filteredHosts"
          :key="host.id"
          class="host-item"
          @click="connectHost(host)"
          @contextmenu.prevent="showContextMenu($event, host)"
      >
        <div class="host-main">
          <span class="host-name">{{ host.name }}</span>
          <span class="host-info">
            {{ host.username }}@{{ host.hostname }}
            <span v-if="host.port !== 22">:{{ host.port }}</span>
          </span>
        </div>
        <div class="host-tags">
          <span
              v-for="tag in host.tag_names"
              :key="tag"
              class="tag"
          >
            {{ tag }}
          </span>
        </div>
      </li>

      <!-- 加载中 -->
      <li v-if="isHostsLoading" class="loading">
        正在加载主机...
      </li>

      <!-- 无结果 -->
      <li v-else-if="filteredHosts.length === 0" class="no-results">
        未找到匹配的主机
      </li>
    </ul>

    <!-- 右键菜单 -->
    <div
        v-if="contextMenu.visible"
        class="context-menu"
        :style="{ top: contextMenu.y + 'px', left: contextMenu.x + 'px' }"
        @click.stop
    >
      <ul>
        <li @click="handleConnect(contextMenu.host!)">
          连接
        </li>
        <li @click="handleEdit(contextMenu.host!)">
          编辑
        </li>
        <li class="danger" @click="handleDelete(contextMenu.host!)">
          删除
        </li>
      </ul>
    </div>

    <!-- ✅ 编辑模态框 -->
    <HostModal
        v-model="showModal"
        :host="editingHost"
        @save="onHostSaved"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useTerminalStore } from '@/stores/terminalStore'
import type { Host } from '@/stores/terminalStore'
import { storeToRefs } from 'pinia'
import HostModal from './HostModal.vue' // 确保路径正确

// 使用 store
const store = useTerminalStore()
const { hostList, isHostsLoading } = storeToRefs(store)

// 搜索关键词
const searchQuery = ref('')

// 过滤后的主机列表
const filteredHosts = computed(() => {
  const query = searchQuery.value.trim().toLowerCase()
  if (!query) return hostList.value

  return hostList.value.filter((host) =>
      host.name.toLowerCase().includes(query) ||
      host.username.toLowerCase().includes(query) ||
      host.hostname.toLowerCase().includes(query) ||
      host.tag_names.some(tag => tag.toLowerCase().includes(query))
  )
})

// ========== 右键菜单逻辑 ==========
const contextMenu = ref<{
  visible: boolean
  x: number
  y: number
  host: Host | null
}>({
  visible: false,
  x: 0,
  y: 0,
  host: null
})

const showContextMenu = (e: MouseEvent, host: Host) => {
  contextMenu.value = {
    visible: true,
    x: e.clientX,
    y: e.clientY,
    host
  }
}

const hideContextMenu = () => {
  contextMenu.value.visible = false
  contextMenu.value.host = null
}

// ========== 编辑弹窗控制 ==========
const showModal = ref(false)
const editingHost = ref<Host | null>(null)

// 处理编辑：打开 HostModal
const handleEdit = (host: Host) => {
  hideContextMenu()
  editingHost.value = host
  showModal.value = true
}

// 保存成功后的回调
const onHostSaved = (savedHost: Host) => {
  console.log('【HostList】主机已保存:', savedHost)
  // 更新 store 中的 hostList
  const index = store.hostList.findIndex(h => h.id === savedHost.id)
  if (index > -1) {
    store.hostList[index] = savedHost
  }
  // 可选：刷新整个列表
  // store.refreshHosts()
}

// ========== 主机操作 ==========
// 连接主机
const connectHost = (host: Host) => {
  const hostForConnect = {
    id: host.id,
    name: host.name,
    user: host.username,
    host: host.hostname,
    port: host.port
  }
  store.connectHost(hostForConnect)
}

// 处理右键菜单 - 连接
const handleConnect = (host: Host) => {
  connectHost(host)
  hideContextMenu()
}

// 处理右键菜单 - 删除
const handleDelete = async (host: Host) => {
  hideContextMenu()
  const confirmed = window.confirm(`确定要删除主机 "${host.name}" 吗？`)
  if (confirmed) {
    try {
      await fetch(`/api/hosts/${host.id}`, { method: 'DELETE' })
      // 从列表中移除
      store.hostList = store.hostList.filter(h => h.id !== host.id)
    } catch (error) {
      console.error('删除失败:', error)
      alert('删除失败')
    }
  }
}

// 刷新主机列表
const refresh = () => {
  store.refreshHosts()
}

// ========== 全局事件监听 ==========
const handleKeydown = (e: KeyboardEvent) => {
  if (e.key === 'Escape') {
    if (contextMenu.value.visible) {
      hideContextMenu()
    }
    if (showModal.value) {
      showModal.value = false
    }
  }
}

onMounted(() => {
  window.addEventListener('click', hideContextMenu)
  window.addEventListener('keydown', handleKeydown)
})

onUnmounted(() => {
  window.removeEventListener('click', hideContextMenu)
  window.removeEventListener('keydown', handleKeydown)
})
</script>

<style scoped>
/* 样式保持不变 */
.host-list {
  display: flex;
  flex-direction: column;
  height: 100%;
  padding: 12px;
  color: #444;
  overflow: hidden;
  position: relative;
}

.search-box {
  margin-bottom: 12px;
  display: flex;
  gap: 8px;
  align-items: center;
}

.search-input {
  flex: 1;
  padding: 8px 12px;
  border: 1px solid #ddd;
  border-radius: 6px;
  font-size: 14px;
  outline: none;
  transition: border 0.2s;
}

.search-input:focus {
  border-color: #0077cc;
}

.refresh-btn {
  padding: 8px 12px;
  background: #0077cc;
  color: white;
  border: none;
  border-radius: 6px;
  cursor: pointer;
}

.refresh-btn:hover:not(:disabled) {
  background: #005fa3;
}

.hosts {
  list-style: none;
  padding: 0;
  margin: 0;
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.host-item {
  padding: 10px;
  border: 1px solid #eee;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.2s;
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: white;
}

.host-item:hover {
  background: #f5f5f5;
  border-color: #ccc;
}

.host-main {
  flex: 1;
}

.host-name {
  font-weight: 600;
  color: #1a1a1a;
  display: block;
  margin-bottom: 2px;
}

.host-info {
  font-size: 13px;
  color: #666;
}

.host-tags {
  display: flex;
  gap: 4px;
  min-width: 80px;
  justify-content: flex-end;
}

.tag {
  font-size: 11px;
  padding: 2px 6px;
  background: #e0e0e0;
  color: #555;
  border-radius: 4px;
  white-space: nowrap;
}

.loading, .no-results {
  text-align: center;
  color: #999;
  font-style: italic;
  padding: 20px;
}

/* 右键菜单 */
.context-menu {
  position: fixed;
  top: 0;
  left: 0;
  background: white;
  border: 1px solid #ddd;
  border-radius: 6px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
  z-index: 1001;
  min-width: 120px;
}

.context-menu ul {
  list-style: none;
  padding: 4px 0;
  margin: 0;
}

.context-menu li {
  padding: 8px 16px;
  cursor: pointer;
  font-size: 14px;
  color: #333;
}

.context-menu li:hover {
  background: #f5f5f5;
}

.context-menu li.danger {
  color: #e74c3c;
}

.context-menu li.danger:hover {
  background: #fdf2f2;
  color: #c0392b;
}
</style>