<template>
  <!-- 登录页面 -->
  <div v-if="!loggedIn" class="login-page">
    <div class="login-card">
      <div class="login-brand">
        <div class="login-logo">CA</div>
        <h1>Cloud Agent</h1>
        <p class="login-subtitle">多智能体云客服系统</p>
      </div>

      <div class="login-form">
        <p class="login-label">选择用户登录</p>
        <div class="user-grid">
          <div
            v-for="uid in LOGIN_USERS"
            :key="uid"
            :class="['user-card', { selected: loginForm.user === uid }]"
            @click="loginForm.user = uid"
          >
            <div class="user-card-avatar">{{ uid.slice(-3) }}</div>
            <div class="user-card-name">{{ uid }}</div>
          </div>
        </div>

        <div class="password-field">
          <el-input
            v-model="loginForm.password"
            type="password"
            placeholder="输入密码"
            show-password
            size="large"
            @keydown.enter="doLogin"
          />
        </div>

        <el-button
          type="primary"
          size="large"
          class="login-btn"
          :disabled="!loginForm.user || !loginForm.password"
          @click="doLogin"
        >
          登 录
        </el-button>

        <p v-if="loginError" class="login-error">{{ loginError }}</p>
      </div>
    </div>
  </div>

  <!-- 聊天界面 -->
  <div v-else class="chat-container">
    <el-container class="app-shell">
      <el-aside width="260px" class="sidebar">
        <div class="sidebar-header">
          <div class="brand">
            <div class="brand-logo">CA</div>
            <h2>Cloud Agent</h2>
          </div>
          <el-button type="primary" :icon="Plus" circle @click="createNewSession" />
        </div>
        <div class="session-list">
          <div
            v-for="session in sessions"
            :key="session.id"
            :class="['session-item', { active: currentSessionId === session.id }]"
            @click="switchSession(session.id)"
          >
            <el-icon><ChatDotRound /></el-icon>
            <span class="session-name">{{ session.name }}</span>
          </div>
        </div>
        <div class="user-info">
          <div class="user-dropdown-trigger" @click="showLogout = !showLogout">
            <div class="mini-avatar user-avatar">{{ loginUser.slice(-3) }}</div>
            <span class="username">{{ loginUser }}</span>
            <el-icon class="dropdown-icon"><ArrowDown /></el-icon>
          </div>
          <transition name="fade">
            <div v-if="showLogout" class="logout-popup">
              <div class="logout-item" @click="doLogout">
                <span style="margin-right:4px;">&#x23FB;</span>
                <span>退出登录</span>
              </div>
            </div>
          </transition>
        </div>
      </el-aside>

      <el-main class="chat-main">
        <div class="chat-header">
          <div class="header-title">企业云智能客服</div>
          <div class="header-subtitle">Multi-Agent · Billing · Promotion · FinOps</div>
        </div>
        <div class="message-list" ref="messageListRef">
          <div v-if="messages.length === 0" class="empty-state">
            <el-icon size="64" color="#409EFC"><Service /></el-icon>
            <h3 class="welcome-title">欢迎使用云平台智能客服</h3>
            <p class="welcome-desc">我是您的专属 AI 助手，您可以直接向我提问，或者尝试以下典型场景：</p>

            <div class="scenario-container">
              <el-row :gutter="20">
                <el-col :span="12">
                  <div class="scenario-card">
                    <div class="card-header">
                      <el-icon><Monitor /></el-icon>
                      <span>产品咨询与推荐</span>
                    </div>
                    <div class="scenario-list">
                      <div class="scenario-item" @click="sendQuery('云服务器ECS有哪些基本属性？')">云服务器ECS有哪些基本属性？</div>
                      <div class="scenario-item" @click="sendQuery('我是Java接口服务+MySQL，8核16G够吗？推荐具体实例型号。')">Java服务+MySQL，推荐具体实例型号</div>
                    </div>
                  </div>
                </el-col>
                <el-col :span="12">
                  <div class="scenario-card">
                    <div class="card-header">
                      <el-icon><List /></el-icon>
                      <span>账单与实例查询</span>
                    </div>
                    <div class="scenario-list">
                      <div class="scenario-item" @click="sendQuery('帮我查一下我最近的订单记录')">帮我查一下我最近的订单记录</div>
                      <div class="scenario-item" @click="sendQuery('查询我名下的所有运行中的实例')">查询我名下的所有运行中的实例</div>
                    </div>
                  </div>
                </el-col>
              </el-row>
              <el-row :gutter="20" style="margin-top: 20px;">
                <el-col :span="12">
                  <div class="scenario-card">
                    <div class="card-header">
                      <el-icon><DataLine /></el-icon>
                      <span>资源优化与降本</span>
                    </div>
                    <div class="scenario-list">
                      <div class="scenario-item" @click="sendQuery('获取近7天CPU/内存/带宽数据并做降本建议')">获取近7天资源监控并做降本建议</div>
                      <div class="scenario-item" @click="sendQuery('服务器利用率低，怎么省钱？')">服务器利用率低，怎么省钱？</div>
                    </div>
                  </div>
                </el-col>
                <el-col :span="12">
                  <div class="scenario-card">
                    <div class="card-header">
                      <el-icon><Share /></el-icon>
                      <span>产品推广活动</span>
                    </div>
                    <div class="scenario-list">
                      <div class="scenario-item" @click="sendQuery('我想推广云服务器ECS，有海报吗？')">我想推广云服务器ECS，有海报吗？</div>
                      <div class="scenario-item" @click="sendQuery('帮我生成一张 c7 计算型的推广海报')">帮我生成一张 c7 计算型的推广海报</div>
                    </div>
                  </div>
                </el-col>
              </el-row>
            </div>
          </div>

          <div
            v-for="(msg, index) in messages"
            :key="index"
            :class="['message-row', msg.role]"
          >
            <div :class="['msg-avatar', msg.role === 'user' ? 'user-avatar' : 'ai-avatar']">
              {{ msg.role === 'user' ? loginUser.slice(-3) : 'AI' }}
            </div>
            <div class="message-bubble" v-html="renderMarkdown(msg.content)"></div>
          </div>

          <div v-if="isLoading" class="message-row assistant">
             <div class="msg-avatar ai-avatar">AI</div>
             <div class="message-bubble thinking">
               <div class="thinking-content">
                 <span>思考中</span>
                 <div class="thinking-dots">
                   <span></span><span></span><span></span>
                 </div>
               </div>
             </div>
          </div>
        </div>

        <div class="input-area">
          <el-input
            v-model="inputQuery"
            type="textarea"
            :rows="3"
            placeholder="请输入您的问题，Shift + Enter 换行，Enter 发送"
            @keydown.enter.prevent="handleEnter"
            :disabled="isLoading"
          />
          <el-button
            type="primary"
            class="send-btn"
            :icon="Position"
            :loading="isLoading"
            @click="sendQuery(inputQuery)"
            :disabled="!inputQuery.trim()"
          >
            发送
          </el-button>
        </div>
      </el-main>
    </el-container>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, nextTick, onMounted } from 'vue'
import {
  Plus, ChatDotRound, Service, Position, Loading,
  Monitor, List, DataLine, Share, ArrowDown
} from '@element-plus/icons-vue'
import { marked } from 'marked'

// ========== 登录配置 ==========
const LOGIN_USERS = ['user_001', 'user_002', 'user_003', 'user_004', 'user_005']
const LOGIN_PASSWORD = '123456'

const loggedIn = ref(false)
const loginUser = ref('')
const loginForm = ref({ user: '', password: '' })
const loginError = ref('')
const showLogout = ref(false)

function doLogin() {
  loginError.value = ''
  if (!loginForm.value.user) {
    loginError.value = '请选择一个用户'
    return
  }
  if (loginForm.value.password !== LOGIN_PASSWORD) {
    loginError.value = '密码错误，请输入 123456'
    return
  }
  loginUser.value = loginForm.value.user
  loggedIn.value = true
  loadUserData()
}

function doLogout() {
  showLogout.value = false
  loggedIn.value = false
  loginForm.value = { user: '', password: '' }
  // 清空聊天状态
  sessions.value = []
  messagesMap.value = {}
  currentSessionId.value = 'session_default_1'
}

// 点击外部关闭退出菜单
function handleClickOutside(e: MouseEvent) {
  const target = e.target as HTMLElement
  if (!target.closest('.user-info')) {
    showLogout.value = false
  }
}
onMounted(() => document.addEventListener('click', handleClickOutside))

// ========== 聊天状态 ==========
const inputQuery = ref('')
const isLoading = ref(false)
const messageListRef = ref<HTMLElement | null>(null)
const currentSessionId = ref('session_default_1')

interface Message {
  role: 'user' | 'assistant'
  content: string
}

const messagesMap = ref<Record<string, Message[]>>({})
const messages = computed(() => messagesMap.value[currentSessionId.value] || [])

function setCurrentMessages(msgs: Message[]) {
  messagesMap.value[currentSessionId.value] = msgs
}

const sessions = ref<{ id: string; name: string }[]>([])

function storageKey() {
  return `cloud_agent_${loginUser.value || 'guest'}`
}

function persistSessions() {
  const data = {
    sessions: sessions.value,
    messagesMap: messagesMap.value,
    currentSessionId: currentSessionId.value,
  }
  localStorage.setItem(storageKey(), JSON.stringify(data))
}

function loadUserData() {
  try {
    const saved = localStorage.getItem(storageKey())
    if (saved) {
      const data = JSON.parse(saved)
      sessions.value = data.sessions || []
      messagesMap.value = data.messagesMap || {}
      if (data.currentSessionId && sessions.value.some((s: any) => s.id === data.currentSessionId)) {
        currentSessionId.value = data.currentSessionId
      } else if (sessions.value.length > 0) {
        currentSessionId.value = sessions.value[0].id
      } else {
        currentSessionId.value = `session_${Date.now()}`
      }
    } else {
      sessions.value = []
      messagesMap.value = {}
      currentSessionId.value = `session_${Date.now()}`
    }
  } catch (e) {
    console.warn('Failed to restore sessions', e)
  }
  // 至少一个 session
  if (sessions.value.length === 0) {
    const id = currentSessionId.value
    sessions.value.push({ id, name: '新对话' })
    if (!messagesMap.value[id]) messagesMap.value[id] = []
  }
}

const createNewSession = () => {
  const newId = `session_${Date.now()}`
  sessions.value.unshift({ id: newId, name: '新对话' })
  if (!messagesMap.value[newId]) messagesMap.value[newId] = []
  currentSessionId.value = newId
  persistSessions()
}

const switchSession = (id: string) => {
  if (currentSessionId.value === id) return
  currentSessionId.value = id
  if (!messagesMap.value[id]) messagesMap.value[id] = []
  persistSessions()
}

function renameSession(sessionId: string, firstQuery: string) {
  const s = sessions.value.find(s => s.id === sessionId)
  if (s && s.name === '新对话') {
    s.name = firstQuery.length > 20 ? firstQuery.slice(0, 20) + '...' : firstQuery
    persistSessions()
  }
}

const renderMarkdown = (text: string) => marked(text)

const scrollToBottom = async () => {
  await nextTick()
  if (messageListRef.value) {
    messageListRef.value.scrollTop = messageListRef.value.scrollHeight
  }
}

const handleEnter = (e: KeyboardEvent) => {
  if (e.shiftKey) return
  if (inputQuery.value.trim() && !isLoading.value) {
    sendQuery(inputQuery.value)
  }
}

const sendQuery = async (query: string) => {
  if (!query.trim()) return

  const text = query.trim()
  inputQuery.value = ''
  renameSession(currentSessionId.value, text)

  const currentMsgs = messagesMap.value[currentSessionId.value] || []
  currentMsgs.push({ role: 'user', content: text })
  setCurrentMessages(currentMsgs)
  scrollToBottom()

  isLoading.value = true
  currentMsgs.push({ role: 'assistant', content: '' })
  setCurrentMessages(currentMsgs)
  const currentMsgIndex = currentMsgs.length - 1

  try {
    const response = await fetch('http://127.0.0.1:5000/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        query: text,
        user_id: loginUser.value,
        session_id: currentSessionId.value,
      }),
    })

    if (!response.ok) throw new Error(`HTTP ${response.status}`)

    const reader = response.body?.getReader()
    const decoder = new TextDecoder('utf-8')
    isLoading.value = false

    if (reader) {
      let buffer = ''
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            const dataStr = line.slice(6).trim()
            if (dataStr === '[DONE]' || !dataStr) continue
            try {
              const data = JSON.parse(dataStr)
              if (data.content && currentMsgs[currentMsgIndex]) {
                currentMsgs[currentMsgIndex].content += data.content
                setCurrentMessages([...currentMsgs])
                scrollToBottom()
              }
              if (data.done) persistSessions()
            } catch (e) {
              console.error('SSE parse error:', e)
            }
          }
        }
      }
    }
  } catch (error) {
    console.error('API Error:', error)
    if (currentMsgs[currentMsgIndex]) {
      currentMsgs[currentMsgIndex].content = '请求失败，请检查后端服务 (port 5000)。'
      setCurrentMessages([...currentMsgs])
    }
  } finally {
    isLoading.value = false
    scrollToBottom()
  }
}
</script>

<style scoped>
/* ====== 登录页 ====== */
.login-page {
  height: 100vh;
  width: 100vw;
  display: flex;
  justify-content: center;
  align-items: center;
  background: radial-gradient(circle at 10% 20%, #0f172a 0%, #1e293b 100%);
}
.login-card {
  background: #ffffff;
  border-radius: 24px;
  padding: 48px 40px 40px;
  width: 420px;
  max-width: 90vw;
  box-shadow: 0 25px 60px rgba(0, 0, 0, 0.3);
}
.login-brand {
  text-align: center;
  margin-bottom: 32px;
}
.login-logo {
  width: 56px;
  height: 56px;
  border-radius: 16px;
  display: inline-grid;
  place-items: center;
  font-size: 22px;
  font-weight: 800;
  color: #fff;
  background: linear-gradient(135deg, #60a5fa, #2563eb);
  margin-bottom: 12px;
}
.login-brand h1 {
  margin: 0 0 4px;
  font-size: 24px;
  color: #0f172a;
}
.login-subtitle {
  margin: 0;
  color: #64748b;
  font-size: 14px;
}
.login-label {
  text-align: center;
  color: #475569;
  font-size: 14px;
  margin: 0 0 16px;
}
.user-grid {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 10px;
  margin-bottom: 20px;
}
.user-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 12px 4px;
  border-radius: 14px;
  cursor: pointer;
  border: 2px solid #e2e8f0;
  transition: all 0.2s;
  background: #f8fafc;
}
.user-card:hover {
  border-color: #93c5fd;
  background: #eff6ff;
}
.user-card.selected {
  border-color: #3b82f6;
  background: #eff6ff;
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.2);
}
.user-card-avatar {
  width: 40px;
  height: 40px;
  border-radius: 12px;
  display: grid;
  place-items: center;
  font-size: 12px;
  font-weight: 700;
  color: #fff;
  background: linear-gradient(135deg, #3b82f6, #1d4ed8);
}
.user-card.selected .user-card-avatar {
  background: linear-gradient(135deg, #2563eb, #1e40af);
}
.user-card-name {
  font-size: 11px;
  color: #475569;
  font-weight: 500;
}
.password-field {
  margin-bottom: 16px;
}
.login-btn {
  width: 100%;
  height: 44px;
  font-size: 16px;
  border-radius: 12px;
}
.login-error {
  text-align: center;
  color: #ef4444;
  font-size: 13px;
  margin: 12px 0 0;
}

/* ====== 聊天界面 ====== */
.chat-container {
  height: 100vh;
  width: 100vw;
  background: radial-gradient(circle at 10% 20%, #e6f0ff 0%, #eef5ff 35%, #f6f8fc 100%);
  overflow: hidden;
  padding: 16px;
  box-sizing: border-box;
}
.app-shell {
  height: 100%;
  border-radius: 20px;
  overflow: hidden;
  border: 1px solid #e7ebf3;
  box-shadow: 0 20px 50px rgba(15, 35, 95, 0.08);
  background: #0f172a;
  display: flex;
  flex-direction: row;
}
.sidebar {
  width: 260px;
  flex-shrink: 0;
  background: linear-gradient(180deg, #0f172a 0%, #1e293b 100%);
  border-right: 1px solid rgba(255, 255, 255, 0.08);
  display: flex;
  flex-direction: column;
}
.sidebar-header {
  padding: 18px 16px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-bottom: 1px solid rgba(255, 255, 255, 0.12);
}
.brand {
  display: flex;
  align-items: center;
  gap: 10px;
}
.brand-logo {
  width: 30px;
  height: 30px;
  border-radius: 10px;
  display: grid;
  place-items: center;
  font-size: 12px;
  font-weight: 700;
  color: #fff;
  background: linear-gradient(135deg, #60a5fa, #2563eb);
}
.sidebar-header h2 {
  margin: 0;
  font-size: 16px;
  color: #f8fafc;
}
.session-list {
  flex: 1;
  overflow-y: auto;
  padding: 12px;
}
.session-item {
  padding: 12px;
  margin-bottom: 8px;
  border-radius: 12px;
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 10px;
  color: #dbeafe;
  transition: all 0.3s;
  border: 1px solid transparent;
}
.session-item:hover {
  background-color: rgba(96, 165, 250, 0.18);
}
.session-item.active {
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.24), rgba(37, 99, 235, 0.22));
  color: #eff6ff;
  font-weight: 500;
  border-color: rgba(96, 165, 250, 0.35);
}
.session-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.user-info {
  padding: 12px 16px;
  border-top: 1px solid rgba(255, 255, 255, 0.12);
  position: relative;
}
.user-dropdown-trigger {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  padding: 4px;
  border-radius: 8px;
  transition: background 0.2s;
}
.user-dropdown-trigger:hover {
  background: rgba(96, 165, 250, 0.18);
}
.dropdown-icon {
  color: #94a3b8;
  font-size: 12px;
}
.username {
  font-weight: 600;
  color: #e2e8f0;
  font-size: 14px;
}
.mini-avatar {
  width: 28px;
  height: 28px;
  border-radius: 9px;
  display: grid;
  place-items: center;
  font-size: 11px;
  font-weight: 700;
  flex-shrink: 0;
}
.logout-popup {
  position: absolute;
  bottom: 60px;
  left: 16px;
  right: 16px;
  background: #1e293b;
  border: 1px solid rgba(255,255,255,0.1);
  border-radius: 10px;
  overflow: hidden;
  z-index: 10;
}
.logout-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px;
  color: #fca5a5;
  cursor: pointer;
  font-size: 13px;
  transition: background 0.2s;
}
.logout-item:hover {
  background: rgba(255,255,255,0.05);
}
.fade-enter-active, .fade-leave-active { transition: opacity 0.2s; }
.fade-enter-from, .fade-leave-to { opacity: 0; }

.chat-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  padding: 0;
  background: linear-gradient(180deg, #f8fbff 0%, #f6f8fc 100%);
}
.chat-header {
  padding: 16px 28px 12px;
  border-bottom: 1px solid #e7edf7;
  background: rgba(255,255,255,0.7);
  backdrop-filter: blur(8px);
}
.header-title { font-size: 18px; font-weight: 700; color: #0f172a; }
.header-subtitle { margin-top: 4px; color: #64748b; font-size: 13px; }
.message-list {
  flex: 1;
  overflow-y: auto;
  padding: 24px 28px;
  scroll-behavior: smooth;
}
.empty-state {
  min-height: 100%;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  color: #64748b;
  background: #fff;
  border: 1px solid #e7edf7;
  border-radius: 16px;
  padding: 40px;
}
.welcome-title { margin-top: 16px; margin-bottom: 8px; color: #1e293b; font-size: 24px; font-weight: 600; }
.welcome-desc { margin-bottom: 32px; color: #64748b; font-size: 15px; }
.scenario-container { width: 100%; max-width: 800px; }
.scenario-card {
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 20px;
  height: 100%;
  transition: all 0.3s;
}
.scenario-card:hover { border-color: #cbd5e1; }
.card-header {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 16px;
  font-weight: 600;
  color: #334155;
  margin-bottom: 16px;
}
.card-header .el-icon { color: #3b82f6; font-size: 20px; }
.scenario-list { display: flex; flex-direction: column; gap: 12px; }
.scenario-item {
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 12px 16px;
  font-size: 14px;
  color: #475569;
  cursor: pointer;
  transition: all 0.2s;
}
.scenario-item:hover {
  background: #eff6ff;
  border-color: #93c5fd;
  color: #2563eb;
  transform: translateY(-2px);
}
.message-row {
  display: flex;
  gap: 12px;
  margin-bottom: 18px;
  max-width: 86%;
  align-items: flex-start;
}
.message-row.user { flex-direction: row-reverse; margin-left: auto; }
.msg-avatar {
  width: 34px; height: 34px; border-radius: 12px;
  display: grid; place-items: center;
  font-size: 12px; font-weight: 700; flex-shrink: 0;
}
.user-avatar { color: #eff6ff; background: linear-gradient(135deg, #3b82f6, #1d4ed8); }
.ai-avatar { color: #f8fafc; background: linear-gradient(135deg, #0ea5e9, #22c55e); }
.message-bubble {
  background: #fff; padding: 13px 16px; border-radius: 14px;
  border: 1px solid #e7edf7; box-shadow: 0 8px 24px rgba(15,35,95,0.05);
  line-height: 1.6; color: #1e293b; font-size: 15px;
}
.message-row.user .message-bubble {
  background: linear-gradient(135deg, #3b82f6, #2563eb);
  color: #fff; border-color: rgba(59,130,246,0.35);
}
.message-row.assistant .message-bubble { border-top-left-radius: 0; }
.message-row.user .message-bubble { border-top-right-radius: 0; }
.message-bubble :deep(p) { margin: 0 0 10px 0; }
.message-bubble :deep(p:last-child) { margin: 0; }
.message-bubble :deep(img) { max-width: 100%; border-radius: 8px; margin-top: 10px; }
.message-bubble :deep(pre) { background: #f4f4f5; padding: 10px; border-radius: 6px; overflow-x: auto; }

/* 思考动画 */
.thinking { min-width: 120px; }
.thinking-content { display: flex; align-items: center; gap: 8px; font-size: 14px; color: #64748b; }
.thinking-dots { display: flex; align-items: center; gap: 4px; }
.thinking-dots span {
  display: inline-block;
  width: 7px; height: 7px;
  border-radius: 50%;
  background: linear-gradient(135deg, #0ea5e9, #22c55e);
  animation: dot-bounce 1.4s ease-in-out infinite both;
}
.thinking-dots span:nth-child(1) { animation-delay: -0.32s; }
.thinking-dots span:nth-child(2) { animation-delay: -0.16s; }
.thinking-dots span:nth-child(3) { animation-delay: 0s; }
@keyframes dot-bounce {
  0%, 80%, 100% { transform: translateY(0) scale(0.6); opacity: 0.4; }
  40% { transform: translateY(-6px) scale(1); opacity: 1; }
}
.input-area {
  padding: 16px 28px 20px;
  background: #fff;
  border-top: 1px solid #e7edf7;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.send-btn { align-self: flex-end; width: 110px; border-radius: 10px; }
</style>
