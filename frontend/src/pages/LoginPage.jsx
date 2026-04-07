import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import axios from 'axios'
import { useAuthStore } from '../store/authStore'

const SEED_USERS = [
    { email: 'alice@exec.ai', password: 'exec123', label: 'Alice (Executive)' },
    { email: 'bob@exec.ai', password: 'cos123', label: 'Bob (Chief of Staff)' },
    { email: 'carol@exec.ai', password: 'asst123', label: 'Carol (Assistant)' },
    { email: 'dan@exec.ai', password: 'asst123', label: 'Dan (Assistant)' },
    { email: 'eve@exec.ai', password: 'guest123', label: 'Eve (Guest)' },
]

export default function LoginPage() {
    const [email, setEmail] = useState('')
    const [password, setPassword] = useState('')
    const [error, setError] = useState('')
    const [loading, setLoading] = useState(false)
    const { login } = useAuthStore()
    const navigate = useNavigate()

    const handleSubmit = async (e) => {
        e.preventDefault()
        setLoading(true)
        setError('')
        try {
            const res = await axios.post('/api/auth/login', { email, password })
            login(res.data.access_token, res.data.user)
            navigate(res.data.user.role === 'executive' ? '/executive/chat' : '/chat')
        } catch {
            setError('Invalid credentials. Please try again.')
        } finally {
            setLoading(false)
        }
    }

    const fillCredentials = (u) => {
        setEmail(u.email)
        setPassword(u.password)
        setError('')
    }

    return (
        <div className="min-h-screen bg-gray-950 flex items-center justify-center p-4">
            <div className="w-full max-w-sm">
                <div className="text-center mb-8">
                    <div className="text-5xl mb-3">🧠</div>
                    <h1 className="text-2xl font-bold text-white">MemBrain</h1>
                    <p className="text-gray-400 text-sm mt-1">Executive AI Assistant</p>
                </div>

                <form onSubmit={handleSubmit} className="bg-gray-900 rounded-xl p-6 space-y-4 border border-gray-700">
                    {error && (
                        <div className="bg-red-900/40 border border-red-700 text-red-300 text-sm px-3 py-2 rounded-lg">
                            {error}
                        </div>
                    )}
                    <div>
                        <label className="block text-sm text-gray-400 mb-1">Email</label>
                        <input
                            type="email"
                            value={email}
                            onChange={(e) => setEmail(e.target.value)}
                            className="w-full bg-gray-800 text-white rounded-lg px-3 py-2 text-sm border border-gray-600 focus:outline-none focus:border-indigo-500"
                            required
                            autoFocus
                        />
                    </div>
                    <div>
                        <label className="block text-sm text-gray-400 mb-1">Password</label>
                        <input
                            type="password"
                            value={password}
                            onChange={(e) => setPassword(e.target.value)}
                            className="w-full bg-gray-800 text-white rounded-lg px-3 py-2 text-sm border border-gray-600 focus:outline-none focus:border-indigo-500"
                            required
                        />
                    </div>
                    <button
                        type="submit"
                        disabled={loading}
                        className="w-full bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white font-medium py-2 rounded-lg transition-colors"
                    >
                        {loading ? 'Signing in…' : 'Sign In'}
                    </button>
                </form>

                <div className="mt-4 bg-gray-900/60 border border-gray-700 rounded-xl p-4">
                    <p className="text-xs text-gray-500 font-medium mb-2">Dev credentials (click to fill)</p>
                    <div className="space-y-1">
                        {SEED_USERS.map((u) => (
                            <button
                                key={u.email}
                                onClick={() => fillCredentials(u)}
                                className="w-full text-left px-2 py-1 rounded text-xs text-gray-400 hover:text-white hover:bg-gray-800 transition-colors"
                            >
                                {u.label} — {u.email}
                            </button>
                        ))}
                    </div>
                </div>
            </div>
        </div>
    )
}
