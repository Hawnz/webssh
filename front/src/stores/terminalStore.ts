// src/stores/terminalStore.ts
import {Terminal} from '@xterm/xterm'
import {FitAddon} from '@xterm/addon-fit'
import {defineStore} from 'pinia'

// 🔹 主机配置（来自后端 API）
export interface Host {
    id: number
    name: string
    hostname: string
    port: number
    username: string
    password?: string
    ssh_key_id: number | null
    description: string | null
    enabled: boolean
    tag_names: string[]
    created_at: string
    updated_at: string
}

// 🔹 终端会话（每个标签页一个）
export interface TerminalSession {
    id: string      // 唯一终端 ID
    type: 'ssh' | 'playback'  // 会话类型
    realSessionId?: string // 👈 新增：后端返回的真实 session_id（UUID）
    hostId: number  // 对应 host.id（number）
    name: string
    user: string
    host: string
    port: number
    recording?: any // 回放数据（仅 playback 类型使用）
}

export const useTerminalStore = defineStore('terminal', {
    state: () => ({
        // ✅ 所有可连接的主机（来自 API）
        hostList: [] as Host[],

        // ✅ 所有已打开的终端会话
        connectedTerminals: [] as TerminalSession[],

        // ✅ 当前活跃的终端 ID
        activeTerminalId: null as null | string,

        // 🔹 UI 状态
        isConfigPanelVisible: false,
        currentConfigComponentName: null as null | string,
        theme: ('light' as 'light' | 'dark'),
        isHostsLoading: false, // 加载状态
        terminalCleanups: new Map<string, () => void>(),

        // 🔹 日志
        logs: [] as string[],

        // 🔹 最近连接
        recentHosts: [] as string[],

        // 🔁 资源实例管理
        terminalInstances: new Map<string, Terminal>(),
        terminalSockets: new Map<string, WebSocket>(),
        terminalAddons: new Map<string, FitAddon>(),
        terminalResizeObservers: new Map<string, ResizeObserver>(),
        pendingDisposes: new Set<string>(),
    }),

    getters: {
        hasActiveConnection(): boolean {
            return this.connectedTerminals.length > 0
        },

        getTerminalById: (state) => (terminalId: string): TerminalSession | undefined => {
            return state.connectedTerminals.find(t => t.id === terminalId)
        },

        activeTerminal(): TerminalSession | null {
            if (!this.activeTerminalId) return null
            return this.getTerminalById(this.activeTerminalId) ?? null
        },

        getTerminalsByHostId: (state) => (hostId: number): TerminalSession[] => {
            return state.connectedTerminals.filter(t => t.hostId === hostId)
        },

        getHostById: (state) => (hostId: number): Host | undefined => {
            return state.hostList.find(h => h.id === hostId)
        }
    },

    actions: {
        /**
         * 从后端 API 获取主机列表
         */
        async fetchHosts() {
            this.isHostsLoading = true
            try {
                const response = await fetch('/api/hosts/')
                if (!response.ok) {
                    throw new Error(`HTTP ${response.status}: ${await response.text()}`)
                }
                const data: Host[] = await response.json()

                // 过滤启用的主机，并映射为前端可用格式
                const mappedHosts = data
                    .filter(host => host.enabled)
                    .map(host => ({
                        ...host,
                        id: host.id,
                        user: host.username,
                        host: host.hostname,
                        tags: host.tag_names
                    }))

                this.hostList = mappedHosts
                this.addLog(`[加载] 成功获取 ${mappedHosts.length} 台主机`)
            } catch (error) {
                console.error('[Store] 加载主机列表失败:', error)
                this.addLog(`[错误] 加载主机列表失败: ${error instanceof Error ? error.message : '未知错误'}`)
            } finally {
                this.isHostsLoading = false
            }
        },

        /**
         * 初始化：加载主机列表
         */
        async init() {
            await this.fetchHosts()
        },

        /**
         * 手动刷新主机列表
         */
        async refreshHosts() {
            await this.fetchHosts()
        },

        /**
         * 连接主机（每次调用都开启一个新终端窗口）
         */
        connectHost(host: { id: number; name: string; user: string; host: string; port: number }) {
            const terminalId = `term-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`

            const session: TerminalSession = {
                id: terminalId,
                type: 'ssh',
                hostId: host.id,
                name: host.name,
                user: host.user,
                host: host.host,
                port: host.port
            }

            this.connectedTerminals.push(session)
            this.activeTerminalId = terminalId

            // 添加到最近连接（去重）
            this.recentHosts = this.recentHosts.filter(id => id !== host.id.toString())
            this.recentHosts.unshift(host.id.toString())
            if (this.recentHosts.length > 5) {
                this.recentHosts = this.recentHosts.slice(0, 5)
            }

            this.addLog(`[连接] ${host.name} (${host.user}@${host.host}:${host.port})`)
        },

        /**
         * 播放录像（作为新标签页打开）
         */
        connectPlayback(recording: any) {
            const terminalId = `playback-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`

            const session: TerminalSession = {
                id: terminalId,
                type: 'playback',
                hostId: recording.host_id || 0,
                name: `[回放] ${recording.host_name || '未知主机'}`,
                user: '',
                host: '',
                port: 0,
                recording: recording
            }

            this.connectedTerminals.push(session)
            this.activeTerminalId = terminalId
            this.addLog(`[回放] ${recording.host_name || '未知主机'}`)
        },

        /**
         * 存储 xterm 实例
         */
        setTerminalInstance(terminalId: string, term: Terminal) {
            this.terminalInstances.set(terminalId, term)
        },
        getTerminalInstance(terminalId: string): Terminal | undefined {
            return this.terminalInstances.get(terminalId)
        },

        /**
         * 存储 WebSocket 实例
         */
        setTerminalSocket(terminalId: string, socket: WebSocket) {
            this.terminalSockets.set(terminalId, socket)
        },
        getTerminalSocket(terminalId: string): WebSocket | undefined {
            return this.terminalSockets.get(terminalId)
        },

        /**
         * 存储 FitAddon 实例
         */
        setTerminalAddon(terminalId: string, addon: FitAddon) {
            this.terminalAddons.set(terminalId, addon)
        },
        getTerminalAddon(terminalId: string): FitAddon | undefined {
            return this.terminalAddons.get(terminalId)
        },

        /**
         * 存储 ResizeObserver 实例
         */
        setTerminalResizeObserver(terminalId: string, observer: ResizeObserver) {
            const old = this.terminalResizeObservers.get(terminalId)
            if (old) old.disconnect()
            this.terminalResizeObservers.set(terminalId, observer)
        },
        getTerminalResizeObserver(terminalId: string): ResizeObserver | undefined {
            return this.terminalResizeObservers.get(terminalId)
        },

        /**
         * 快速断开终端（不立即 dispose）
         */
        async disconnectTerminal(terminalId: string) {
            const terminal = this.getTerminalById(terminalId)
            if (!terminal) return

            this.connectedTerminals = this.connectedTerminals.filter(t => t.id !== terminalId)

            if (this.activeTerminalId === terminalId) {
                const last = this.connectedTerminals[this.connectedTerminals.length - 1]
                this.activeTerminalId = last?.id || null
            }

            this.addLog(`[断开] ${terminal.name}`)

            this.pendingDisposes.add(terminalId)

            if ('requestIdleCallback' in window) {
                requestIdleCallback(() => this.cleanupTerminal(terminalId), { timeout: 2000 })
            } else {
                setTimeout(() => this.cleanupTerminal(terminalId), 100)
            }
        },

        /**
         * 真正清理终端资源
         */
        cleanupTerminal(terminalId: string) {
            if (!this.pendingDisposes.has(terminalId)) return
            this.pendingDisposes.delete(terminalId)

            try {
                const socket = this.getTerminalSocket(terminalId)
                if (socket && socket.readyState === WebSocket.OPEN) {
                    socket.close(1000, '延迟关闭')
                }

                const observer = this.terminalResizeObservers.get(terminalId)
                if (observer) observer.disconnect()

                const term = this.terminalInstances.get(terminalId)
                if (term) term.dispose()

                this.terminalSockets.delete(terminalId)
                this.terminalInstances.delete(terminalId)
                this.terminalAddons.delete(terminalId)
                this.terminalResizeObservers.delete(terminalId)

                console.log(`[Cleanup] Terminal ${terminalId} cleaned up.`)
            } catch (error) {
                console.warn(`[Idle Cleanup] Error disposing ${terminalId}:`, error)
            }
        },

        /**
         * 切换活跃终端
         */
        setActiveTerminal(terminalId: string) {
            const exists = this.getTerminalById(terminalId)
            if (exists) {
                this.activeTerminalId = terminalId
            } else {
                console.warn(`[Store] 尝试切换到不存在的终端: ${terminalId}`)
            }
        },

        /**
         * 显示配置面板
         */
        showConfig(componentName: string = 'HostList') {
            this.currentConfigComponentName = componentName
            this.isConfigPanelVisible = true
        },

        /**
         * 隐藏配置面板
         */
        hideConfig() {
            this.isConfigPanelVisible = false
            this.currentConfigComponentName = null
        },

        /**
         * 切换主题
         */
        toggleTheme() {
            this.theme = this.theme === 'light' ? 'dark' : 'light'
            document.documentElement.setAttribute('data-theme', this.theme)
            localStorage.setItem('app-theme', this.theme)
        },

        /**
         * 添加日志
         */
        addLog(msg: string) {
            const time = new Date().toLocaleTimeString()
            this.logs.push(`[${time}] ${msg}`)
            if (this.logs.length > 100) {
                this.logs = this.logs.slice(-100)
            }
        },
    }
})