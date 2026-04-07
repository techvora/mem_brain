# Phase 07 — React Frontend: All Pages, Components, State, Real-Time

## Read first
Read CLAUDE.md and STATUS.md. Phases 01–06 must be DONE.

## What this phase builds
Every frontend file. Build in this exact order to avoid import errors:
  1. Vite + Tailwind config
  2. Auth store + Socket context
  3. Layout components (Sidebar, Header)
  4. Login page
  5. Executive Chat page
  6. Assistant Chat page + Project Chat page
  7. Memory Manager page (with all sub-components)
  8. Projects page
  9. App.jsx + routing

---

## Task 1 — Vite and Tailwind config

/frontend/vite.config.js:
```js
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    proxy: {
      '/api': { target: 'http://localhost:8000', changeOrigin: true, rewrite: p => p.replace(/^\/api/, '') },
    }
  }
})
```

/frontend/tailwind.config.js:
```js
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: { extend: {} },
  plugins: [],
}
```

/frontend/postcss.config.js:
```js
export default { plugins: { tailwindcss: {}, autoprefixer: {} } }
```

/frontend/index.html — standard Vite HTML with id="root"
/frontend/src/index.css — @tailwind base; @tailwind components; @tailwind utilities;
/frontend/src/main.jsx — standard React 18 createRoot

---

## Task 2 — Store: authStore.js

File: /frontend/src/store/authStore.js

```js
import { create } from 'zustand'
import { persist } from 'zustand/middleware'

export const useAuthStore = create(persist(
  (set) => ({
    user: null,
    token: null,
    login: (token, user) => set({ token, user }),
    logout: () => set({ token: null, user: null }),
  }),
  { name: 'auth-storage' }
))
```

File: /frontend/src/store/memoryStore.js
```js
import { create } from 'zustand'
export const useMemoryStore = create((set, get) => ({
  proposals: [],           // memory proposal toasts
  proactive: null,         // latest proactive memory card
  addProposal: (p) => set(s => ({ proposals: [...s.proposals, p] })),
  removeProposal: (id) => set(s => ({ proposals: s.proposals.filter(p => p.memory_id !== id) })),
  setProactive: (m) => set({ proactive: m }),
  clearProactive: () => set({ proactive: null }),
}))
```

---

## Task 3 — SocketContext.jsx

File: /frontend/src/context/SocketContext.jsx

```jsx
import { createContext, useContext, useEffect, useRef } from 'react'
import { io } from 'socket.io-client'
import { useMemoryStore } from '../store/memoryStore'

const SocketContext = createContext(null)

export function SocketProvider({ children }) {
  const socketRef = useRef(null)
  const { addProposal, setProactive } = useMemoryStore()

  useEffect(() => {
    socketRef.current = io('http://localhost:8000', { transports: ['websocket'] })
    const s = socketRef.current
    s.on('memory_proposal', (data) => addProposal(data))
    s.on('proactive_memory', (data) => setProactive(data))
    return () => s.disconnect()
  }, [])

  const joinConversation = (conversationId) => {
    socketRef.current?.emit('join_conversation', { conversation_id: conversationId })
  }

  return (
    <SocketContext.Provider value={{ socket: socketRef.current, joinConversation }}>
      {children}
    </SocketContext.Provider>
  )
}

export const useSocket = () => useContext(SocketContext)
```

---

## Task 4 — hooks/useAgent.js

File: /frontend/src/hooks/useAgent.js

```js
import { useState, useCallback } from 'react'
import { useSocket } from '../context/SocketContext'
import axios from 'axios'
import { useAuthStore } from '../store/authStore'

export function useAgent(mode = 'assistant') {
  const [messages, setMessages] = useState([])
  const [agentSteps, setAgentSteps] = useState([])
  const [loading, setLoading] = useState(false)
  const { socket, joinConversation } = useSocket()
  const { token } = useAuthStore()
  const conversationId = useState(() => `conv-${Date.now()}`)[0]

  const sendMessage = useCallback(async (text, projectId = null) => {
    setLoading(true)
    setAgentSteps([])
    setMessages(prev => [...prev, { role: 'user', content: text }])
    joinConversation(conversationId)

    socket?.on('agent_step', (data) => {
      setAgentSteps(prev => [...prev, data])
    })

    try {
      const endpoint = mode === 'executive' ? '/api/chat/executive' : '/api/chat/assistant'
      const res = await axios.post(endpoint, {
        message: text,
        conversation_id: conversationId,
        project_id: projectId,
      }, { headers: { Authorization: `Bearer ${token}` } })

      setMessages(prev => [...prev, {
        role: 'assistant',
        content: res.data.response,
        retrieved: res.data.retrieved_memories || [],
      }])
    } catch (e) {
      setMessages(prev => [...prev, { role: 'assistant', content: 'Error: could not reach the agent.' }])
    } finally {
      setLoading(false)
    }
  }, [mode, token, conversationId])

  const endSession = useCallback(async () => {
    await axios.post('/api/chat/session/end', {
      conversation_id: conversationId,
      messages: messages.map(m => ({ role: m.role, content: m.content }))
    }, { headers: { Authorization: `Bearer ${token}` } })
  }, [messages, conversationId, token])

  return { messages, agentSteps, loading, sendMessage, endSession, conversationId }
}
```

---

## Task 5 — Layout components

/frontend/src/components/layout/Sidebar.jsx:
Role-aware navigation. Show/hide sections based on user.role.
- Executive section (executive only): Executive Chat, Memory Manager, Projects, Audit Log
- Assistant section (all other roles): My Chat, Project Chats (list from /api/projects)
- Bottom: Profile badge, Logout button
Use React Router NavLink for active state styling.

/frontend/src/components/layout/Header.jsx:
Show current user name, role badge (color-coded), notification bell (pending memory count).

---

## Task 6 — LoginPage.jsx

File: /frontend/src/pages/LoginPage.jsx

Email + password form. On submit:
  POST /api/auth/login → save token + user to authStore → navigate to appropriate home page.
  Executive → /executive/chat
  Others → /chat
Show error message on 401.
Display seed credentials as a helper panel (dev mode).

---

## Task 7 — Chat components

/frontend/src/components/chat/AgentStepStream.jsx:
Receives agentSteps array. Renders a collapsible panel showing each step as a timeline row:
  loading → planning → recall → tool_call → scoring → persisting → complete/error
Each row shows step name + message. Animate in with a fade.

/frontend/src/components/chat/MemoryToast.jsx:
Uses react-hot-toast. For each proposal in memoryStore.proposals:
  - If auto_saved: green toast with title + class badge + "Saved ✓" + edit/delete icons
  - If pending_approval: amber toast with title + class badge + "Approve" + "Reject" buttons
  Approve button opens RBACscopeModal.
  On approve/reject: call /api/memories/{id}/approve or reject, then removeProposal.

/frontend/src/components/chat/MemoryCitation.jsx:
Shown below assistant messages when retrieved.length > 0.
Small card: "📌 Based on Executive memory: [title] ([class badge])"
Expandable to show canonical_summary.
Never shows raw_content or formatted_content.

/frontend/src/components/chat/MessageBubble.jsx:
Renders a single message. User messages right-aligned, assistant left-aligned.
Assistant messages followed by MemoryCitation if retrieved memories exist.

/frontend/src/components/chat/ChatWindow.jsx:
Full chat UI. Text input + send button at bottom. Messages scrollable.
AgentStepStream panel above input (collapsible, default collapsed).
Proactive memory card slides in from left when memoryStore.proactive is set.
"End Session" button (assistant mode only) → calls endSession() → shows confirmation toast.

---

## Task 8 — ExecutiveChatPage.jsx

File: /frontend/src/pages/ExecutiveChatPage.jsx

Uses useAgent(mode='executive').
Renders ChatWindow.
Renders MemoryToast (listens to memoryStore.proposals).
Shows interrupt banner if agent returns status='awaiting_human'.
Pending approvals badge in header links to Memory Manager.

---

## Task 9 — AssistantChatPage.jsx + ProjectChatPage.jsx

/frontend/src/pages/AssistantChatPage.jsx:
Uses useAgent(mode='assistant').
Renders ChatWindow with End Session button.
No memory proposals shown (assistant can't create).
Shows MemoryCitation below each assistant message.

/frontend/src/pages/ProjectChatPage.jsx:
Same as AssistantChatPage but with project selector dropdown.
Fetches /api/projects on mount, shows user's assigned projects.
Passes selected project_id to sendMessage().

---

## Task 10 — Memory Manager components

/frontend/src/components/memory/MemoryCard.jsx:
Props: memory, onApprove, onReject, onEdit, onDelete, onViewAudit, userRole
Display:
  - Class badge (color per class: session=gray, personal=purple, project=blue,
    task=amber, org=red, external_research=green)
  - Title + canonical_summary
  - Storage format badge (summary/json/key_value)
  - Confidence score bar (0–1, color: green >0.8, amber 0.6–0.8, red <0.6)
  - Linked entity pills
  - RBAC scope badges (role names)
  - Approval status badge
  - Action buttons (filtered by userRole)

/frontend/src/components/memory/RBACscopeModal.jsx:
Modal (use a full-screen overlay div, NOT position:fixed):
  Title: "Who should have access to this memory?"
  Shows: memory title, class badge, canonical_summary, confidence score
  Checkboxes: Chief of Staff, Assistant, Guest
  Warning if org-class memory
  Buttons: Cancel | Approve & Set Scope
  On confirm: PATCH /api/memories/{id}/approve → close modal

/frontend/src/components/memory/AuditTrailDrawer.jsx:
Right-side panel (animated slide-in using CSS transform).
Shows: full audit log for selected memory.
Each event: icon (✓ approved, ✗ rejected, ✏ updated, 🗑 deleted) + event_type + performed_by + timestamp + metadata.

/frontend/src/components/memory/EditMemoryModal.jsx:
Editable title + canonical_summary fields.
On save: PATCH /api/memories/{id} → close modal → refresh list.

/frontend/src/components/memory/MemoryManagerPanel.jsx:
Tabs: All | Pending | Approved | Rejected | Deleted
React Query fetches /api/memories with filters per tab.
Renders MemoryCard for each memory.
Handles approve/reject/edit/delete actions.

---

## Task 11 — MemoryManagerPage.jsx + ProjectsPage.jsx

/frontend/src/pages/MemoryManagerPage.jsx:
Full page with MemoryManagerPanel.
Pending count shown in page title.

/frontend/src/pages/ProjectsPage.jsx:
Grid of project cards (name, description, member count, memory count).
"Create Project" button (executive only) → inline form.
Each project card: "Add Member" → user search dropdown → POST /api/projects/{id}/members.

---

## Task 12 — App.jsx with routing

File: /frontend/src/App.jsx

```jsx
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Toaster } from 'react-hot-toast'
import { SocketProvider } from './context/SocketContext'
import { useAuthStore } from './store/authStore'
import Sidebar from './components/layout/Sidebar'
import LoginPage from './pages/LoginPage'
import ExecutiveChatPage from './pages/ExecutiveChatPage'
import AssistantChatPage from './pages/AssistantChatPage'
import ProjectChatPage from './pages/ProjectChatPage'
import MemoryManagerPage from './pages/MemoryManagerPage'
import ProjectsPage from './pages/ProjectsPage'

const qc = new QueryClient()

function ProtectedLayout({ children }) {
  const { token } = useAuthStore()
  if (!token) return <Navigate to="/login" replace />
  return (
    <div className="flex h-screen">
      <Sidebar />
      <main className="flex-1 overflow-auto">{children}</main>
    </div>
  )
}

export default function App() {
  return (
    <QueryClientProvider client={qc}>
      <SocketProvider>
        <BrowserRouter>
          <Toaster position="bottom-right" />
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/executive/chat" element={<ProtectedLayout><ExecutiveChatPage /></ProtectedLayout>} />
            <Route path="/executive/memories" element={<ProtectedLayout><MemoryManagerPage /></ProtectedLayout>} />
            <Route path="/executive/projects" element={<ProtectedLayout><ProjectsPage /></ProtectedLayout>} />
            <Route path="/chat" element={<ProtectedLayout><AssistantChatPage /></ProtectedLayout>} />
            <Route path="/chat/project/:projectId" element={<ProtectedLayout><ProjectChatPage /></ProtectedLayout>} />
            <Route path="/" element={<Navigate to="/chat" replace />} />
          </Routes>
        </BrowserRouter>
      </SocketProvider>
    </QueryClientProvider>
  )
}
```

---

## Verification tests

```bash
cd frontend
npm install
npm run dev

# Open http://localhost:5173/login in browser

# Test 1: Login as alice@exec.ai / exec123
# Expected: redirected to /executive/chat, sidebar shows Executive section

# Test 2: Send a message in executive chat
# Type: "I never want to use Slack for client communication"
# Expected: agent step stream shows planning → recall → execute → persisting
# Expected: memory toast appears (amber pending or green saved)

# Test 3: Open Memory Manager (/executive/memories)
# Expected: 6+ memories in All tab, 2 in Pending tab

# Test 4: Approve a pending memory
# Click Approve → RBACscopeModal appears
# Select "Assistant" checkbox → click "Approve & Set Scope"
# Expected: memory moves to Approved tab, toast disappears

# Test 5: Login as carol@exec.ai / asst123
# Expected: sidebar shows Assistant section only
# Send message: "What does Alice prefer for client communication?"
# Expected: response with 📌 citation if relevant memory exists

# Test 6: Click "End Session" button
# Expected: toast "Session summary sent for Executive approval"
# Login as alice and check Memory Manager Pending tab
# Expected: new session memory pending approval
```

## Mark done in STATUS.md
Status: DONE
Summary: Full React frontend with all pages, real-time Socket.IO, RBAC-aware UI
