<!-- src/components/HostForm.vue -->
<template>
  <div class="host-form">
    <!-- 基础信息 -->
    <div class="section">
      <h4>基础信息</h4>
      <div class="field-group">
        <div class="field-row">
          <label class="field-label">主机名 <span class="required">*</span></label>
          <input v-model="form.name" placeholder="例如：生产服务器" class="field-input" />
        </div>

        <div class="field-row">
          <label class="field-label">IP 地址 <span class="required">*</span></label>
          <input v-model="form.hostname" placeholder="例如：192.168.1.10" class="field-input" />
        </div>

        <div class="field-row">
          <label class="field-label">端口</label>
          <input
              v-model.number="form.port"
              type="number"
              min="1"
              max="65535"
              class="field-input"
              style="max-width: 120px"
          />
        </div>

        <div class="field-row">
          <label class="field-label">用户名 <span class="required">*</span></label>
          <input v-model="form.username" placeholder="例如：root" class="field-input" />
        </div>
      </div>
    </div>

    <!-- 认证方式 -->
    <div class="section">
      <h4>认证方式</h4>
      <div class="field-row auth-method-row">
        <label class="field-label"></label>
        <div class="radio-group">
          <label class="radio-item">
            <input v-model="authMethod" type="radio" name="authMethod" value="password" />
            <span class="radio-label">密码</span>
          </label>
          <label class="radio-item">
            <input v-model="authMethod" type="radio" name="authMethod" value="key" />
            <span class="radio-label">SSH 密钥</span>
          </label>
        </div>
      </div>

      <div v-if="authMethod === 'password'" class="field-row">
        <label class="field-label">密码 <span class="required">*</span></label>
        <input v-model="form.password" type="password" placeholder="请输入密码" class="field-input" />
      </div>

      <div v-else class="field-row">
        <label class="field-label">SSH 密钥 <span class="required">*</span></label>
        <div class="key-select-wrapper">
          <select v-model="form.ssh_key_id" class="field-input">
            <option :value="null" disabled>请选择 SSH 密钥</option>
            <option v-for="key in sshKeys" :key="key.id" :value="key.id">
              {{ key.name }} ({{ key.fingerprint }})
            </option>
          </select>
          <p v-if="sshKeys.length === 0" class="help-text">
            暂无可用密钥，请先在「密钥管理」中添加。
          </p>
        </div>
      </div>
    </div>

    <!-- 其他信息 -->
    <div class="section">
      <h4>其他信息</h4>
      <div class="field-row">
        <label class="field-label">标签</label>
        <TagInput v-model="form.tag_names" />
      </div>
      <div class="field-row">
        <label class="field-label">描述</label>
        <textarea
            v-model="form.description"
            rows="2"
            placeholder="可选描述"
            class="field-input textarea"
        ></textarea>
      </div>
    </div>

    <!-- 按钮 -->
    <div class="form-actions">
      <button
          @click="testConnection"
          type="button"
          :disabled="isTesting"
          class="btn btn-secondary"
      >
        {{ isTesting ? '测试中...' : '测试连接' }}
      </button>
      <button
          @click="save"
          class="btn btn-primary"
          :disabled="isSaving"
      >
        {{ isSaving ? '保存中...' : '保存' }}
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, computed, watch } from 'vue'
import TagInput from './TagInput.vue'
import { useTerminalStore } from '@/stores/terminalStore'
import { toast } from 'vue-sonner'

// Props
const props = defineProps<{
  host?: any
}>()

// Emits
const emit = defineEmits(['save'])

// Store
const store = useTerminalStore()

// SSH 密钥列表
const sshKeys = ref<{ id: number; name: string; fingerprint: string }[]>([])

// 表单是否为编辑模式
const isEdit = computed(() => !!props.host)

// 表单数据
const form = ref({
  name: '',
  hostname: '',
  port: 22,
  username: '',
  password: '',
  ssh_key_id: null as number | null,
  tag_names: [] as string[],
  description: '',
  enabled: true
})

// 认证方式
const authMethod = ref<'password' | 'key'>('key')

// 加载状态
const isTesting = ref(false)
const isSaving = ref(false)

// ========== 监听 host 变化 ==========
watch(
    () => props.host,
    (newHost) => {
      if (newHost) {
        Object.assign(form.value, {
          name: newHost.name || '',
          hostname: newHost.hostname || '',
          port: newHost.port || 22,
          username: newHost.username || '',
          password: newHost.password || '',
          ssh_key_id: newHost.ssh_key_id || null,
          tag_names: [...(newHost.tag_names || [])],
          description: newHost.description || '',
          enabled: newHost.enabled ?? true
        })

        if (newHost.password) {
          authMethod.value = 'password'
        } else if (newHost.ssh_key_id) {
          authMethod.value = 'key'
        } else {
          authMethod.value = 'key'
        }
      } else {
        form.value = {
          name: '',
          hostname: '',
          port: 22,
          username: '',
          password: '',
          ssh_key_id: null,
          tag_names: [],
          description: '',
          enabled: true
        }
        authMethod.value = 'key'
      }
    },
    { immediate: true }
)

// ========== 获取 SSH 密钥列表 ==========
onMounted(async () => {
  try {
    const response = await fetch('/api/keys/')
    if (response.ok) {
      sshKeys.value = await response.json()
    } else {
      toast.error('获取 SSH 密钥失败')
    }
  } catch (err) {
    console.error('获取 SSH 密钥失败:', err)
    toast.error('网络错误，无法连接到密钥服务')
  }
})

// ========== 测试连接 ==========
const testConnection = async () => {
  if (!form.value.hostname || !form.value.port || !form.value.username) {
    toast.warning('请填写 IP 地址、端口和用户名')
    return
  }

  if (authMethod.value === 'key' && !form.value.ssh_key_id) {
    toast.warning('请选择 SSH 密钥')
    return
  }

  isTesting.value = true

  const data = {
    hostname: form.value.hostname,
    port: form.value.port,
    username: form.value.username,
    password: authMethod.value === 'password' ? form.value.password : undefined,
    ssh_key_id: authMethod.value === 'key' ? form.value.ssh_key_id : undefined
  }

  try {
    const response = await fetch('/api/hosts/test-connection', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data)
    })

    const result = await response.json()

    if (response.ok && result.success) {
      toast.success('连接成功！')
    } else {
      toast.error('连接失败：' + (result.message || '未知错误'))
    }
  } catch (err) {
    console.error('测试连接异常:', err)
    toast.error('网络错误：无法连接到服务器')
  } finally {
    isTesting.value = false
  }
}

// ========== 保存主机 ==========
const save = async () => {
  if (!form.value.name || !form.value.hostname || !form.value.username) {
    toast.warning('请填写主机名、IP 和用户名')
    return
  }

  if (authMethod.value === 'key' && !form.value.ssh_key_id) {
    toast.warning('使用 SSH 密钥认证时，请选择密钥')
    return
  }

  isSaving.value = true

  const payload = { ...form.value }
  if (authMethod.value === 'password') {
    payload.ssh_key_id = null
  } else {
    payload.password = ''
  }

  try {
    let response
    if (isEdit.value) {
      response = await fetch(`/api/hosts/${props.host.id}/`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      })
    } else {
      response = await fetch('/api/hosts/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      })
    }

    const result = await response.json()

    if (response.ok) {
      emit('save', result)
      toast.success(isEdit.value ? '主机更新成功！' : '主机添加成功！')
    } else {
      toast.error('保存失败：' + (result.message || result.detail || '未知错误'))
    }
  } catch (err) {
    console.error('保存主机失败:', err)
    toast.error('网络错误：无法连接到服务器')
  } finally {
    isSaving.value = false
  }
}
</script>

<style scoped>
.host-form {
  font-size: 14px;
  color: #333;
}

/* 分组区块 */
.section {
  margin-bottom: 24px;
}
.section h4 {
  font-size: 14px;
  font-weight: 600;
  color: #555;
  margin-bottom: 12px;
  padding-bottom: 6px;
  border-bottom: 1px solid #f0f0f0;
}

/* 行布局：标签左，输入右 */
.field-row {
  display: flex;
  margin-bottom: 16px;
  align-items: flex-start;
}

.field-label {
  width: 100px;
  flex-shrink: 0;
  font-weight: 500;
  padding-top: 6px;
  color: #444;
}

.required {
  color: #d32f2f;
}

.field-input,
.textarea {
  flex: 1;
  padding: 8px 10px;
  border: 1px solid #ddd;
  border-radius: 6px;
  font-size: 14px;
  background: white;
  max-width: 280px;
}
.field-input:focus,
.textarea:focus {
  outline: none;
  border-color: #007acc;
  box-shadow: 0 0 0 2px rgba(0, 122, 204, 0.2);
}

.textarea {
  resize: vertical;
  min-height: 50px;
}

/* 认证方式特殊行 */
.auth-method-row .field-label {
  visibility: hidden;
}
.radio-group {
  display: flex;
  gap: 20px;
}
.radio-item {
  display: flex;
  align-items: center;
  cursor: pointer;
  font-size: 14px;
  user-select: none;
}

.radio-item input {
  position: absolute;
  opacity: 0;
  width: 0;
  height: 0;
}

.radio-label {
  display: flex;
  align-items: center;
}

.radio-label::before {
  content: '';
  display: inline-block;
  width: 16px;
  height: 16px;
  border: 2px solid #aaa;
  border-radius: 50%;
  margin-right: 8px;
  transition: border-color 0.2s, box-shadow 0.2s;
  flex-shrink: 0;
}

.radio-item input:checked + .radio-label::before {
  border-color: #007acc;
  box-shadow: inset 0 0 0 4px #007acc; /* 内部填充圆点 */
}

/* 密钥选择包裹 */
.key-select-wrapper {
  flex: 1;
}
select {
  height: 34px;
}
.help-text {
  font-size: 12px;
  color: #888;
  margin-top: 6px;
}

/* 按钮区域 */
.form-actions {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  margin-top: 8px;
  padding-top: 16px;
  border-top: 1px solid #f0f0f0;
}

.btn {
  padding: 8px 20px;
  border: none;
  border-radius: 6px;
  font-size: 14px;
  cursor: pointer;
  transition: all 0.2s;
}
.btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.btn-secondary {
  background: #f5f5f5;
  color: #333;
}
.btn-secondary:hover:not(:disabled) {
  background: #e8e8e8;
}

.btn-primary {
  background: #007acc;
  color: white;
}
.btn-primary:hover:not(:disabled) {
  background: #0062a3;
}
</style>