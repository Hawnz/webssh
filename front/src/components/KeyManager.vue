<!-- src/components/KeyManager.vue -->
<template>
  <div class="key-manager">
    <div class="header">
      <h3>密钥管理</h3>
      <button @click="showUploadModal = true" class="upload-btn">
        上传
      </button>
    </div>

    <ul v-if="keys.length > 0" class="key-list">
      <li v-for="key in keys" :key="key.id">
        <div class="key-info">
          <div class="key-name">
            <span>{{ key.name }}</span>
            <span class="key-badge">{{ key.type || 'RSA' }}</span>
          </div>
          <span class="key-date">创建于 {{ formatDate(key.created_at) }}</span>
        </div>
        <button @click="removeKey(key.id)" class="btn-danger">删除</button>
      </li>
    </ul>

    <div v-else-if="loading" class="state loading">
      正在加载...
    </div>

    <div v-else class="state empty">
      暂无密钥
    </div>

    <!-- 上传弹窗 -->
    <div v-if="showUploadModal" class="modal-overlay" @click="closeModal">
      <div class="modal" @click.stop>
        <h4>上传私钥</h4>

        <div class="form-group">
          <label>名称 <span class="required">*</span></label>
          <input v-model="formData.name" type="text" placeholder="例如：prod-key" />
        </div>

        <div class="form-group">
          <label>私钥内容 <span class="required">*</span></label>
          <textarea
              v-model="formData.private_key"
              placeholder="请粘贴私钥内容，或拖入 .pem/.key 文件"
              @dragover.prevent
              @drop.prevent="handleDrop"
              rows="8"
              class="drag-area"
              :class="{ 'drag-over': isDragging }"
              @dragenter.prevent="isDragging = true"
              @dragleave.prevent="isDragging = false"
          ></textarea>
          <div class="file-actions">
            <input
                ref="fileInput"
                type="file"
                accept=".pem,.key"
                style="display: none"
                @change="handleFileSelect"
            />
            <button type="button" class="btn-secondary" @click="fileInput?.click()">选择文件</button>
            <span class="hint">支持 .pem / .key</span>
          </div>
        </div>

        <div class="form-group">
          <label>Passphrase（可选）</label>
          <input v-model="formData.passphrase" type="password" placeholder="如果私钥有密码，请输入" />
        </div>

        <div class="modal-actions">
          <button @click="closeModal" class="btn-secondary">取消</button>
          <button @click="submitUpload" :disabled="!isValid || uploading" class="btn-primary">
            {{ uploading ? '上传中...' : '上传' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, computed } from 'vue'
import { useTerminalStore } from '@/stores/terminalStore'

const store = useTerminalStore()
const keys = ref<any[]>([])
const loading = ref(false)
const showUploadModal = ref(false)
const uploading = ref(false)
const isDragging = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)

const formData = ref({
  name: '',
  private_key: '',
  passphrase: ''
})

const isValid = computed(() => {
  return (
      formData.value.name.trim() !== '' &&
      formData.value.private_key.includes('PRIVATE KEY')
  )
})

let isMounted = true

onMounted(() => {
  fetchKeys()
})

onUnmounted(() => {
  isMounted = false
})

const fetchKeys = async () => {
  if (!isMounted) return
  loading.value = true

  try {
    const res = await fetch('/api/keys/')
    if (!res.ok) throw new Error('获取密钥失败')
    const data = await res.json()

    if (!isMounted) return
    keys.value = Array.isArray(data) ? data : []
  } catch (err: any) {
    if (!isMounted) return
    store.addLog(`❌ 获取密钥失败: ${err.message}`)
    console.error('Fetch keys error:', err)
    alert('获取密钥失败')
  } finally {
    if (isMounted) {
      loading.value = false
    }
  }
}

const handleDrop = (e: DragEvent) => {
  isDragging.value = false
  const file = e.dataTransfer?.files[0]
  if (file) readKeyFile(file)
}

const handleFileSelect = (e: Event) => {
  const target = e.target as HTMLInputElement
  const file = target.files?.[0]
  if (file) readKeyFile(file)
}

const readKeyFile = (file: File) => {
  if (!file.name.match(/\.(pem|key)$/i)) {
    alert('仅支持 .pem 或 .key 文件')
    return
  }

  const reader = new FileReader()
  reader.onload = (evt) => {
    const content = evt.target?.result as string
    if (content && content.includes('PRIVATE KEY')) {
      formData.value.private_key = content
      if (!formData.value.name) {
        formData.value.name = file.name.replace(/\.[^/.]+$/, '')
      }
    } else {
      alert('文件内容不是有效的私钥')
    }
  }
  reader.onerror = () => {
    alert('读取文件失败')
  }
  reader.readAsText(file)
}

const submitUpload = async () => {
  if (!isValid.value || uploading.value) return

  const { name, private_key, passphrase } = formData.value

  try {
    uploading.value = true

    const encodedKey = btoa(unescape(encodeURIComponent(private_key)))

    const res = await fetch('/api/keys/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, private_key: encodedKey, passphrase })
    })

    if (!res.ok) {
      const err = await res.json().catch(() => ({}))
      throw new Error(err.detail || '上传失败')
    }

    const newKey = await res.json()
    if (!isMounted) return

    keys.value.push(newKey)
    store.addLog(`✅ 上传密钥: ${name}`)

    closeModal()
  } catch (err: any) {
    if (!isMounted) return
    store.addLog(`❌ 上传失败: ${err.message}`)
    alert(`上传失败: ${err.message}`)
  } finally {
    if (isMounted) {
      uploading.value = false
    }
  }
}

const removeKey = async (id: number) => {
  if (!confirm('确定要删除这个密钥吗？')) return

  try {
    const res = await fetch(`/api/keys/${id}`, { method: 'DELETE' })
    if (!res.ok) throw new Error('删除失败')

    if (!isMounted) return
    keys.value = keys.value.filter(k => k.id !== id)
    store.addLog(`✅ 删除密钥: ID=${id}`)
  } catch (err: any) {
    if (!isMounted) return
    store.addLog(`❌ 删除失败: ${err.message}`)
    alert('删除失败')
  }
}

const formatDate = (value: string | number | Date) => {
  if (!value) return '-'
  return new Date(value).toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  })
}

const closeModal = () => {
  showUploadModal.value = false
  formData.value = { name: '', private_key: '', passphrase: '' }
  isDragging.value = false
}
</script>

<style scoped>
.key-manager {
  padding: 12px;
  color: #444;
  height: 100%;
  display: flex;
  flex-direction: column;
}

.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.header h3 {
  margin: 0;
  font-size: 18px;
}

.upload-btn {
  padding: 8px 12px;
  background: #0077cc;
  color: white;
  border: none;
  border-radius: 6px;
  cursor: pointer;
  font-size: 14px;
}

.upload-btn:hover:not(:disabled) {
  background: #005fa3;
}

.key-list {
  margin: 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 8px;
  overflow-y: auto;
}

.key-list li {
  padding: 12px;
  border: 1px solid #eee;
  border-radius: 6px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: white;
}

.key-info {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.key-name {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 600;
  font-size: 15px;
}

.key-name span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.key-badge {
  font-size: 11px;
  font-weight: 500;
  padding: 2px 8px;
  border-radius: 12px;
  background: #e0e0e0;
  color: #555;
  white-space: nowrap;
}

.key-date {
  font-size: 12px;
  color: #666;
}

.btn-danger {
  padding: 5px 12px;
  border-radius: 4px;
  border: 1px solid #ddd;
  background: white;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
  color: #1a1a1a;
  cursor: pointer;
  font-size: 13px;
  transition: background 0.2s;
}

.btn-danger:hover {
  background-color: #eaeaea;
}

.state {
  text-align: center;
  color: #999;
  padding: 40px 0;
  flex: 1;
}

/* 弹窗样式 */
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  padding: 20px;
}

.modal {
  background: white;
  padding: 20px;
  border-radius: 8px;
  width: 100%;
  max-width: 500px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.2);
}

.modal h4 {
  margin: 0 0 16px 0;
  color: #333;
}

.form-group {
  margin-bottom: 16px;
}

.form-group label {
  display: block;
  margin-bottom: 6px;
  font-weight: 500;
  color: #333;
  font-size: 14px;
}

.required {
  color: #dc3545;
}

.form-group input,
.form-group textarea {
  width: 100%;
  padding: 8px;
  border: 1px solid #ddd;
  border-radius: 4px;
  font-family: 'Cascadia Mono', Consolas, 'Courier New', monospace;
  font-size: 14px;
  box-sizing: border-box;
}

.drag-area {
  resize: vertical;
  min-height: 100px;
  background: #f9f9f9;
  border-style: dashed;
  transition: border-color 0.2s, background 0.2s;
}

.drag-area.drag-over {
  border-color: #0077cc;
  background: #e7f3ff;
}

.file-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 8px;
}

.hint {
  font-size: 12px;
  color: #888;
}

.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 20px;
}

.modal-actions button {
  padding: 8px 16px;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  font-size: 14px;
}

.btn-secondary {
  background: #eee;
  color: #333;
}

.btn-secondary:hover {
  background: #ddd;
}

.btn-primary {
  background: #0077cc;
  color: white;
}

.btn-primary:hover:not(:disabled) {
  background: #005fa3;
}

.btn-primary:disabled {
  background: #ccc;
  cursor: not-allowed;
}
</style>
