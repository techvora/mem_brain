import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import axios from 'axios'
import { useAuthStore } from '../store/authStore'
import Header from '../components/layout/Header'
import toast from 'react-hot-toast'

export default function ProjectsPage() {
    const { token, user } = useAuthStore()
    const qc = useQueryClient()
    const isExecutive = user?.role === 'executive'
    const [showCreate, setShowCreate] = useState(false)
    const [newName, setNewName] = useState('')
    const [newDesc, setNewDesc] = useState('')

    const { data: projects = [] } = useQuery({
        queryKey: ['projects'],
        queryFn: () =>
            axios.get('/api/projects', { headers: { Authorization: `Bearer ${token}` } }).then((r) => r.data),
        enabled: !!token,
    })

    const createMutation = useMutation({
        mutationFn: (data) =>
            axios.post('/api/projects', data, { headers: { Authorization: `Bearer ${token}` } }),
        onSuccess: () => {
            qc.invalidateQueries(['projects'])
            setShowCreate(false)
            setNewName('')
            setNewDesc('')
            toast.success('Project created')
        },
    })

    const handleCreate = (e) => {
        e.preventDefault()
        createMutation.mutate({ name: newName, description: newDesc })
    }

    return (
        <div className="flex flex-col h-screen">
            <Header />
            <div className="flex items-center justify-between px-6 py-3 bg-white border-b border-gray-200">
                <h1 className="text-base font-bold text-gray-900">Projects</h1>
                {isExecutive && (
                    <button
                        onClick={() => setShowCreate((p) => !p)}
                        className="text-sm bg-indigo-600 hover:bg-indigo-700 text-white px-4 py-1.5 rounded-lg transition-colors"
                    >
                        {showCreate ? 'Cancel' : '+ New Project'}
                    </button>
                )}
            </div>

            <div className="flex-1 overflow-y-auto p-6 space-y-4">
                {showCreate && (
                    <form onSubmit={handleCreate} className="bg-white border border-gray-200 rounded-xl p-4 shadow-sm space-y-3">
                        <h2 className="text-sm font-semibold text-gray-800">Create Project</h2>
                        <input
                            value={newName}
                            onChange={(e) => setNewName(e.target.value)}
                            placeholder="Project name"
                            required
                            className="w-full text-sm border border-gray-200 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-indigo-400"
                        />
                        <input
                            value={newDesc}
                            onChange={(e) => setNewDesc(e.target.value)}
                            placeholder="Description (optional)"
                            className="w-full text-sm border border-gray-200 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-indigo-400"
                        />
                        <button
                            type="submit"
                            className="bg-indigo-600 text-white text-sm px-4 py-2 rounded-lg hover:bg-indigo-700 transition-colors"
                        >
                            Create
                        </button>
                    </form>
                )}

                <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
                    {projects.map((p) => (
                        <div key={p.id} className="bg-white border border-gray-200 rounded-xl p-4 shadow-sm hover:shadow-md transition-shadow">
                            <h2 className="text-sm font-bold text-gray-900 mb-1">{p.name}</h2>
                            {p.description && <p className="text-xs text-gray-500 mb-3">{p.description}</p>}
                            <div className="flex items-center gap-2 text-xs text-gray-400">
                                <span>👥 {p.member_ids?.length ?? 0} members</span>
                            </div>
                        </div>
                    ))}
                </div>
            </div>
        </div>
    )
}
