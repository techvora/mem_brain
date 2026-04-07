import { create } from 'zustand'

export const useMemoryStore = create((set) => ({
    proposals: [],
    proactive: null,
    addProposal: (p) => set((s) => ({ proposals: [...s.proposals, p] })),
    removeProposal: (id) => set((s) => ({ proposals: s.proposals.filter((p) => p.memory_id !== id) })),
    setProactive: (m) => set({ proactive: m }),
    clearProactive: () => set({ proactive: null }),
}))
