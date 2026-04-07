import { useState } from 'react'
import axios from 'axios'
import { useAuthStore } from '../../store/authStore'
import { useQueryClient } from '@tanstack/react-query'

const CLASS_COLORS = {
    session: 'bg-gray-200 text-gray-700',
    personal: 'bg-purple-100 text-purple-800',
    project: 'bg-blue-100 text-blue-800',
    task: 'bg-amber-100 text-amber-800',
    org: 'bg-red-100 text-red-800',
    external_research: 'bg-green-100 text-green-800',
}
const STATUS_COLORS = {
    auto_saved: 'bg-green-100 text-green-800',
    approved: 'bg-emerald-100 text-emerald-800',
    pending_approval: 'bg-amber-100 text-amber-700',
    rejected: 'bg-red-100 text-red-700',
}

function ConfidenceBar({ score }) {
    const pct = Math.round((score ?? 0) * 100)
    const color = pct >= 80 ? 'bg-green-500' : pct >= 60 ? 'bg-amber-500' : 'bg-red-500'
    return (
        <div className="mt-2">
            <div className="flex justify-between text-[10px] text-gray-500 mb-0.5">
                <span>Confidence</span><span>{pct}%</span>
            </div>
            <div className="h-1.5 bg-gray-100 rounded-full overflow-hidden">
                <div className={`h-full rounded-full ${color}`} style={{ width: `${pct}%` }} />
            </div>
        </div>
    )
}

export default function MemoryCard({ memory, onApprove, onReject, onEdit, onDelete, onViewAudit, userRole }) {
    const { token } = useAuthStore()
    const qc = useQueryClient()

    const canManage = ['executive', 'chief_of_staff'].includes(userRole)

    return (
        <div className="bg-white border border-gray-200 rounded-xl p-4 shadow-sm hover:shadow-md transition-shadow">
            <div className="flex items-start justify-between gap-2 mb-2">
                <div className="flex flex-wrap items-center gap-1.5">
                    <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${CLASS_COLORS[memory.memory_class] ?? 'bg-gray-100 text-gray-700'}`}>
                        {memory.memory_class?.replace('_', ' ')}
                    </span>
                    <span className={`text-[10px] font-medium px-2 py-0.5 rounded-full ${STATUS_COLORS[memory.approval_status] ?? 'bg-gray-100 text-gray-600'}`}>
                        {memory.approval_status?.replace('_', ' ')}
                    </span>
                    {memory.storage_format && (
                        <span className="text-[10px] text-gray-500 border border-gray-200 px-2 py-0.5 rounded-full">
                            {memory.storage_format}
                        </span>
                    )}
                </div>
            </div>

            <h3 className="text-sm font-semibold text-gray-800 mb-1">{memory.title}</h3>
            <p className="text-xs text-gray-600 leading-relaxed line-clamp-3">{memory.canonical_summary}</p>

            {memory.linked_entities?.length > 0 && (
                <div className="flex flex-wrap gap-1 mt-2">
                    {memory.linked_entities.map((e, i) => (
                        <span key={i} className="text-[10px] bg-gray-100 text-gray-600 px-1.5 py-0.5 rounded-full">{e}</span>
                    ))}
                </div>
            )}

            {memory.visibility_scope?.length > 0 && (
                <div className="flex gap-1 mt-2">
                    {memory.visibility_scope.map((r) => (
                        <span key={r} className="text-[10px] bg-indigo-50 text-indigo-700 border border-indigo-100 px-1.5 py-0.5 rounded-full capitalize">{r.replace('_', ' ')}</span>
                    ))}
                </div>
            )}

            <ConfidenceBar score={memory.confidence_score} />

            {canManage && (
                <div className="flex gap-2 mt-3 pt-3 border-t border-gray-100">
                    {memory.approval_status === 'pending_approval' && (
                        <>
                            <button onClick={() => onApprove(memory)} className="text-xs text-white bg-emerald-600 hover:bg-emerald-700 px-2 py-1 rounded-lg transition-colors">Approve</button>
                            <button onClick={() => onReject(memory)} className="text-xs text-red-600 border border-red-200 hover:bg-red-50 px-2 py-1 rounded-lg transition-colors">Reject</button>
                        </>
                    )}
                    <button onClick={() => onEdit(memory)} className="text-xs text-gray-500 border border-gray-200 hover:bg-gray-50 px-2 py-1 rounded-lg ml-auto transition-colors">Edit</button>
                    <button onClick={() => onViewAudit(memory)} className="text-xs text-gray-500 border border-gray-200 hover:bg-gray-50 px-2 py-1 rounded-lg transition-colors">Audit</button>
                    <button onClick={() => onDelete(memory)} className="text-xs text-red-400 hover:text-red-600 transition-colors">🗑</button>
                </div>
            )}
        </div>
    )
}
