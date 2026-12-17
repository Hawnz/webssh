// src/utils/ssh.ts
import type {TerminalSession} from '@/stores/terminalStore'
import type {Terminal} from '@xterm/xterm'
import type {FitAddon} from '@xterm/addon-fit'
import {useTerminalStore} from '@/stores/terminalStore'

export function connectWebSocket(
    session: TerminalSession,
    term: Terminal,
    fitAddon: FitAddon
) {
    const store = useTerminalStore()

    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const host = window.location.host
    const {cols, rows} = term
    const wsUrl = `${protocol}//${host}/ws/ssh/${session.hostId}?session_id=${session.id}&cols=${cols}&rows=${rows}`

    const socket = new WebSocket(wsUrl)
    socket.binaryType = 'arraybuffer'

    socket.onopen = () => {
        console.log(`[WS] SSH 连接成功: ${session.name} (${session.id})`)
        term.write('\r\n\x1b[32m✅ 已连接\r\n\x1b[0m')
        store.setTerminalSocket(session.id, socket) // 注册 socket，供 SFTP 等模块判断连接状态
        const {cols, rows} = term
        // 👇 控制消息：发送 resize 作为 JSON 文本
        socket.send(JSON.stringify({type: 'resize', cols, rows}))
    }

    socket.onmessage = (event) => {
        // ========== 终端输出：必须是二进制 ==========
        if (event.data instanceof ArrayBuffer) {
            const uint8 = new Uint8Array(event.data)
            const decoder = new TextDecoder('utf-8', {fatal: false})
            const text = decoder.decode(uint8)
            term.write(text)
            return
        }

        // ========== 控制消息：必须是文本 JSON ==========
        if (typeof event.data === 'string') {
            try {
                const msg = JSON.parse(event.data)

                // 分配真实 session_id（用于共享等）
                if (msg.type === 'session_id' && typeof msg.content === 'string') {
                    const terminal = store.getTerminalById(session.id)
                    if (terminal) {
                        terminal.realSessionId = msg.content
                        console.log(`[WS] Real session ID assigned: ${session.id} → ${msg.content}`)
                    }
                    return
                }

                // 错误提示
                if (msg.type === 'error' && typeof msg.content === 'string') {
                    term.write(`\r\n\x1b[31m❌ ${msg.content}\x1b[0m`)
                    return
                }

                // 其他控制消息（如 pong）可在此扩展
                console.warn('[WS] 未知控制消息:', msg.type)
            } catch (e) {
                // ❌ 非 JSON 文本一律忽略（不再当作输入！）
                console.warn('[WS] 忽略非法文本消息:', event.data)
            }
        }
    }

    socket.onerror = (err) => {
        console.error('[WS] SSH 连接错误:', err)
        term.write('\r\n\x1b[31m❌ 连接失败，请检查主机配置或网络\r\n\x1b[0m')
    }

    socket.onclose = () => {
        term.write('\r\n\x1b[33m🔌 连接已断开\r\n\x1b[0m')
        store.terminalSockets.delete(session.id) // 注销 socket
    }

    // ========== 用户输入 → 发送为二进制 ==========
    const sendData = (data: string) => {
        if (socket.readyState === WebSocket.OPEN) {
            const encoder = new TextEncoder()
            const uint8 = encoder.encode(data)
            socket.send(uint8.buffer) // 二进制发送
        }
    }
    term.onData(sendData)

    // ========== 容器大小调整 → 发送为控制消息（JSON 文本） ==========
    let resizing = false
    let lastCols = term.cols
    let lastRows = term.rows

    const handleResize = () => {
        // 只处理当前激活的终端，避免多标签同时 fit 造成卡顿
        if (store.activeTerminalId !== session.id) return
        // 防止 ResizeObserver ↔ fitAddon 互相触发造成死循环
        if (resizing) return
        if (!term.element?.parentElement || term.element.parentElement.offsetParent === null) return
        if (socket.readyState !== WebSocket.OPEN) return

        resizing = true
        requestAnimationFrame(() => {
            try {
                fitAddon.fit()
                const {cols, rows} = term
                // 尺寸未变时不发送，减少后端压力
                if (cols !== lastCols || rows !== lastRows) {
                    lastCols = cols
                    lastRows = rows
                    socket.send(JSON.stringify({type: 'resize', cols, rows}))
                }
            } finally {
                resizing = false
            }
        })
    }

    // 使用 ResizeObserver 监听终端容器尺寸变化（侧边栏/配置面板展开收起都能捕获）
    const resizeObserver = new ResizeObserver(() => {
        handleResize()
    })
    if (term.element?.parentElement) {
        resizeObserver.observe(term.element.parentElement)
    }
    store.setTerminalResizeObserver(session.id, resizeObserver)

    // 保留窗口 resize 作为兜底
    const resizeHandler = () => handleResize()
    window.addEventListener('resize', resizeHandler)

    // socket 关闭时停止观察
    socket.addEventListener('close', () => {
        resizeObserver.disconnect()
        window.removeEventListener('resize', resizeHandler)
        store.terminalResizeObservers.delete(session.id)
    })
}