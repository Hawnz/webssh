<!-- src/components/SftpPanel.vue -->
<script setup lang="ts">
import { ref, computed, onMounted, watch, nextTick } from 'vue'
import { useTerminalStore } from '@/stores/terminalStore'
import {toast}   from "vue-sonner";

const props = defineProps<{
  hostId: number
  isConnected: boolean
}>()

const store = useTerminalStore()

// 🔹 新增：内部状态，用于锁定已连接的主机
const connectedHostId = ref<number | null>(null)
const isManuallyConnected = ref(false) // 用户是否手动触发过连接

// currentHost 优先使用已连接的 hostId，其次 fallback 到 props.hostId（仅用于显示）
const currentHost = computed(() => {
  const id = connectedHostId.value ?? props.hostId
  return store.getHostById(id)
})

interface SftpFile {
  name: string
  type: 'file' | 'dir'
  size: number
  mtime: number
}

const files = ref<SftpFile[]>([])
const currentPath = ref('/')
const loading = ref(false)
const uploading = ref(false)
const error = ref<string | null>(null)
const showHidden = ref(false)
const fileInputRef = ref<HTMLInputElement | null>(null)

// === 拖拽上传相关 ===
const isDragging = ref(false)

const isEditingPath = ref(false)
const editedPath = ref(currentPath.value)

watch(currentPath, (newPath) => {
  editedPath.value = newPath
})

const submitPathEdit = () => {
  isEditingPath.value = false
  let path = editedPath.value.trim()
  if (!path) return
  if (!path.startsWith('/')) path = '/' + path
  if (path !== currentPath.value) loadFiles(path)
}

const startEditPath = () => {
  editedPath.value = currentPath.value
  isEditingPath.value = true
  nextTick(() => {
    const input = document.querySelector('.path-input') as HTMLInputElement
    input?.focus()
  })
}

const visibleFiles = computed(() => {
  return files.value.filter(file => {
    if (showHidden.value) return true
    return !file.name.startsWith('.')
  })
})

const pathParts = computed(() => {
  const parts = currentPath.value.split('/').filter(p => p)
  const result = [{ name: '🏠', path: '/' }]
  let acc = ''
  for (const part of parts) {
    acc += '/' + part
    result.push({ name: part, path: acc })
  }
  return result
})

const getFileIcon = (file: SftpFile) => {
  if (file.type === 'dir') return 'fas fa-folder text-blue-500'
  if (file.name.endsWith('.log')) return 'fas fa-file-lines text-gray-600'
  if (['.conf', '.yaml', '.yml'].some(ext => file.name.endsWith(ext))) return 'fas fa-file-code text-green-600'
  if (file.name.endsWith('.zip')) return 'fas fa-solid fa-file-zipper text-yellow-600'
  return 'fas fa-file text-gray-500'
}

const formatSize = (bytes: number): string => {
  if (bytes === 0) return '—'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
}

const formatDate = (timestamp: number): string => {
  return new Date(timestamp * 1000).toLocaleString()
}

// ✅ 使用 connectedHostId 而非 props.hostId
const loadFiles = async (path: string = currentPath.value) => {
  const hostId = connectedHostId.value
  if (!hostId || !props.isConnected) return

  loading.value = true
  error.value = null
  try {
    const url = `/api/sftp/list?host_id=${hostId}&path=${encodeURIComponent(path)}`
    const res = await fetch(url, { credentials: 'include' })
    if (!res.ok) throw new Error(`HTTP ${res.status}: ${await res.text()}`)
    const data = await res.json()
    files.value = Array.isArray(data) ? data : []
    currentPath.value = path
  } catch (err) {
    error.value = err instanceof Error ? err.message : '加载失败'
    store.addLog(`[SFTP] ${error.value}`)
  } finally {
    loading.value = false
  }
}

const refreshFiles = () => loadFiles()

const navigateTo = (path: string) => {
  if (path !== currentPath.value) loadFiles(path)
}

// ✅ 下载文件：使用 connectedHostId
const handleFileClick = (file: SftpFile) => {
  if (file.type === 'dir') {
    const newPath = currentPath.value === '/'
        ? `/${file.name}`
        : `${currentPath.value}/${file.name}`
    loadFiles(newPath)
  } else {
    const fullPath = currentPath.value === '/'
        ? `/${file.name}`
        : `${currentPath.value}/${file.name}`

    const encodedPath = encodeURIComponent(fullPath)
    const hostId = connectedHostId.value
    if (!hostId) return

    const url = `/api/sftp/download?host_id=${hostId}&path=${encodedPath}`

    const a = document.createElement('a')
    a.href = url
    a.target = '_blank'
    a.rel = 'noopener noreferrer'
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
  }
}

// 点击上传按钮
const triggerUpload = () => {
  if (fileInputRef.value) fileInputRef.value.click()
}

// 点击文件选择器上传
const handleFileUpload = async (event: Event) => {
  const input = event.target as HTMLInputElement
  const filesToUpload = input.files

  if (!filesToUpload || filesToUpload.length === 0) return

  const hostId = connectedHostId.value
  if (!hostId) return

  uploading.value = true
  try {
    const formData = new FormData()
    for (let i = 0; i < filesToUpload.length; i++) {
      const file = filesToUpload[i] as File
      formData.append('file', file)
    }

    const remotePath = currentPath.value.endsWith('/')
        ? currentPath.value
        : currentPath.value + '/'

    const url = `/api/sftp/upload?host_id=${hostId}&remote_path=${encodeURIComponent(remotePath)}`

    const res = await fetch(url, {
      method: 'POST',
      body: formData,
      credentials: 'include'
    })

    if (!res.ok) {
      const errMsg = await res.text()
      throw new Error(`上传失败: HTTP ${res.status} - ${errMsg}`)
    }

    store.addLog(`[SFTP] 成功上传 ${filesToUpload.length} 个文件`)
    await loadFiles()
  } catch (err) {
    const msg = err instanceof Error ? err.message : '未知错误'
    store.addLog(`[SFTP] ${msg}`)
    toast.error(`上传失败: ${msg}`)
  } finally {
    uploading.value = false
    if (input) input.value = ''
  }
}

// === 拖拽上传核心逻辑 ===
const handleDropUpload = async (files: FileList) => {
  const hostId = connectedHostId.value
  if (!hostId || !props.isConnected) {
    store.addLog('[SFTP] 未连接，无法上传')
    return
  }

  uploading.value = true
  try {
    const formData = new FormData()
    for (let i = 0; i < files.length; i++) {
      const file = files[i]
      formData.append('file', file as Blob)
    }

    const remotePath = currentPath.value.endsWith('/')
        ? currentPath.value
        : currentPath.value + '/'

    const url = `/api/sftp/upload?host_id=${hostId}&remote_path=${encodeURIComponent(remotePath)}`

    const res = await fetch(url, {
      method: 'POST',
      body: formData,
      credentials: 'include'
    })

    if (!res.ok) {
      const errMsg = await res.text()
      throw new Error(`上传失败: HTTP ${res.status} - ${errMsg}`)
    }

    store.addLog(`[SFTP] 成功上传 ${files.length} 个文件`)
    await loadFiles()
  } catch (err) {
    const msg = err instanceof Error ? err.message : '未知错误'
    store.addLog(`[SFTP] ${msg}`)
    toast.error(`上传失败: ${msg}`)
  } finally {
    uploading.value = false
    isDragging.value = false
  }
}

const onDragOver = (e: DragEvent) => {
  e.preventDefault()
  e.stopPropagation()
  if (!props.isConnected) return
  isDragging.value = true
}

const onDragLeave = (e: DragEvent) => {
  e.preventDefault()
  e.stopPropagation()
}

const onDrop = (e: DragEvent) => {
  e.preventDefault()
  e.stopPropagation()
  isDragging.value = false

  const files = e.dataTransfer?.files
  if (files && files.length > 0) {
    handleDropUpload(files)
  }
}

const getHomePath = (username: string): string => {
  return username === 'root' ? '/root' : `/home/${username}`
}

// ✅ 首次加载：仅当未手动连接过才初始化
onMounted(() => {
  if (!isManuallyConnected.value && props.isConnected && currentHost.value) {
    const homePath = getHomePath(currentHost.value.username)
    loadFiles(homePath)
    connectedHostId.value = props.hostId // 锁定初始 hostId
  }
})

// 🔑 关键：忽略后续 hostId 变化，除非从未连接过
watch(
    () => props.hostId,
    (newHostId) => {
      if (!isManuallyConnected.value && connectedHostId.value === null) {
        // 预设初始值，但不加载（等 onMounted 或用户点击）
        connectedHostId.value = newHostId
      }
      // 否则：完全忽略 hostId 变化！✅ 实现“不随终端变化”
    },
    { immediate: true }
)

// ✅ 显式连接当前终端的主机
const connectToCurrentHost = () => {
  if (!props.isConnected || !props.hostId) return
  connectedHostId.value = props.hostId
  isManuallyConnected.value = true
  const host = store.getHostById(props.hostId)
  if (host) {
    const homePath = getHomePath(host.username)
    loadFiles(homePath)
  }
}
</script>

<template>
  <div class="sftp-panel">
    <!-- 主机信息 -->
    <div v-if="currentHost" class="info-block host-info">
      <i class="fas fa-server info-icon"></i>
      <div class="info-content">
        <p><strong>{{ currentHost.name }}</strong></p>
      </div>
    </div>

    <!-- 未连接 -->
    <div v-if="!props.isConnected" class="info-block status-warning">
      <i class="fas fa-plug info-icon"></i>
      <span>终端未连接，无法使用 SFTP</span>
    </div>

    <!-- 工具栏 -->
    <div v-else class="toolbar">
      <button @click="refreshFiles" :disabled="loading" title="刷新">
        <i class="fas fa-sync" :class="{ 'fa-spin': loading }"></i>
      </button>
      <button @click="triggerUpload" title="上传文件" :disabled="uploading">
        <i class="fas fa-upload"></i>
      </button>
      <!-- ✅ 新增：连接按钮 -->
      <button
          v-if="!isManuallyConnected"
          @click="connectToCurrentHost"
          title="使用当前终端连接 SFTP"
          class="connect-btn"
      >
        <i class="fas fa-plug"></i>
      </button>
      <label class="toggle-hidden">
        <input type="checkbox" v-model="showHidden" />
        显示隐藏文件
      </label>
    </div>

    <!-- 错误提示 -->
    <div v-if="error" class="info-block status-error">
      <i class="fas fa-exclamation-circle info-icon"></i>
      <div class="error-content">
        <span>{{ error }}</span>
        <button @click="refreshFiles" class="retry-btn">重试</button>
      </div>
    </div>

    <!-- 路径导航 -->
    <div v-else class="path-bar" @click="startEditPath">
      <i class="fas fa-folder-open path-icon"></i>
      <div v-if="!isEditingPath" class="path-breadcrumbs">
        <span
            v-for="(part, index) in pathParts"
            :key="index"
            class="path-part"
            @click.stop="navigateTo(part.path)"
        >
          {{ part.name }}
          <span v-if="index < pathParts.length - 1" class="path-separator">/</span>
        </span>
      </div>
      <input
          v-else
          v-model="editedPath"
          class="path-input"
          type="text"
          @keyup.enter="submitPathEdit"
          @blur="submitPathEdit"
          placeholder="输入远程路径，例如 /home/user"
      />
    </div>

    <!-- 文件列表（支持拖拽） -->
    <div
        v-if="!error"
        class="file-list"
        @dragover="onDragOver"
        @dragleave="onDragLeave"
        @drop="onDrop"
        :class="{ 'drag-over': isDragging }"
    >
      <div
          v-for="file in visibleFiles"
          :key="file.name"
          class="file-item"
          @click="handleFileClick(file)"
      >
        <i :class="getFileIcon(file)" class="file-icon"></i>
        <div class="file-info">
          <div class="file-name">{{ file.name }}</div>
          <div class="file-meta">
            <span>{{ file.type === 'dir' ? '文件夹' : formatSize(file.size) }}</span>
            <span>{{ formatDate(file.mtime) }}</span>
          </div>
        </div>
      </div>

      <div v-if="visibleFiles.length === 0" class="empty-state">
        <i class="fas fa-inbox"></i>
        <span>目录为空</span>
      </div>
    </div>

    <!-- 隐藏的文件选择器 -->
    <input
        ref="fileInputRef"
        type="file"
        multiple
        style="display: none"
        @change="handleFileUpload"
    />
  </div>
</template>

<style scoped>
.sftp-panel {
  height: 100%;
  display: flex;
  flex-direction: column;
  gap: 12px;
  font-size: 14px;
  overflow: hidden;
  background-color: #ffffff;
  color: #333333;
}

.file-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.info-block {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 8px;
}

.host-info {
  background-color: #f0f7ff;
  border-left: 4px solid #1976d2;
}
.info-icon {
  font-size: 18px;
  margin-top: 2px;
}

.status-warning {
  background-color: #fff8e1;
  color: #ff8f00;
}
.status-error {
  background-color: #ffebee;
  color: #c62828;
}

.retry-btn {
  margin-left: auto;
  padding: 4px 10px;
  background: #e0e0e0;
  color: #333;
  border: none;
  border-radius: 6px;
  cursor: pointer;
  font-size: 0.9em;
  font-weight: 500;
}

.toolbar {
  display: flex;
  gap: 10px;
  align-items: center;
}
.toolbar button {
  width: 34px;
  height: 34px;
  border: 1px solid #ddd;
  border-radius: 8px;
  background: #f9f9f9;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
}
.toolbar button:hover:not(:disabled) {
  background: #eef5ff;
  border-color: #1976d2;
}
.toolbar button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* 新增：连接按钮样式 */
.connect-btn {
  background: #e3f2fd;
  color: #1976d2;
  border-color: #1976d2;
}
.connect-btn:hover:not(:disabled) {
  background: #bbdefb;
}

.toggle-hidden {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 8px;
  color: #666;
  font-size: 0.95em;
  cursor: pointer;
}

.path-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  background: #f5f5f5;
  border-radius: 8px;
  cursor: text;
  min-height: 36px;
}
.path-bar:hover {
  background: #eeeeee;
}
.path-icon { color: #777; }
.path-part { padding: 2px 6px; border-radius: 4px; }
.path-part:hover { background: #e0e0e0; }
.path-separator { color: #999; }
.path-input {
  flex: 1;
  border: none;
  outline: none;
  background: transparent;
  font-size: 0.95em;
  min-width: 120px;
}
.path-input::placeholder { color: #aaa; }

.file-list {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 6px;
  transition: background-color 0.2s;
  scrollbar-width: thin;
  scrollbar-color: #e0e0e0 #f5f5f5;
}

.file-list::-webkit-scrollbar {
  width: 6px;
  height: 6px;
}
.file-list::-webkit-scrollbar-track {
  background: transparent;
  border-radius: 3px;
}
.file-list::-webkit-scrollbar-thumb {
  background: rgba(224, 224, 224, 0.7);
  border-radius: 3px;
  transition: background 0.2s;
}
.file-list::-webkit-scrollbar-thumb:hover {
  background: rgba(224, 224, 224, 0.9);
}
.file-list::-webkit-scrollbar-thumb:active {
  background: rgba(180, 180, 180, 0.8);
}

.file-list.drag-over {
  background-color: #e3f2fd;
  border: 2px dashed #1976d2;
  border-radius: 8px;
}
.file-list.drag-over .empty-state,
.file-list.drag-over .file-item {
  opacity: 0.6;
}

.file-item {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 10px;
  border-radius: 8px;
  background: #fafafa;
  cursor: pointer;
}
.file-item:hover {
  background: #f0f8ff;
}
.file-icon { font-size: 18px; width: 20px; text-align: center; }
.file-name {
  font-weight: 500;
  color: #333;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.file-meta {
  display: flex;
  align-items: center;
  font-size: 0.85em;
  color: #777;
  width: 100%;
}
.file-meta > span:first-child {
  white-space: nowrap;
}
.file-meta > span:last-child {
  margin-left: auto;
  text-align: right;
  min-width: 130px;
  white-space: nowrap;
}
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: #999;
  padding: 40px 0 20px;
  gap: 12px;
  text-align: center;
}
.empty-state i {
  font-size: 2.2em;
  opacity: 0.4;
}
</style>