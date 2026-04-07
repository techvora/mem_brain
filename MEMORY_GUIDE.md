# Executive AI Assistant — User Guide to Memory

This guide explains how the AI Assistant's memory system works from a user perspective, how it learns from conversations, and how information is stored, governed, and shared across your organization.

## 1. What is the Memory System?

The Executive AI Assistant doesn't just answer questions; it remembers your preferences, project details, organizational policies, and tasks over time. 

When the Executive speaks to the AI, the AI evaluates if the information is worth remembering. If it is, the AI extracts the core fact, categorizes it, deduplicates it against existing knowledge, and saves it. Later, when Assistants or other staff ask questions, the AI recalls these memories to provide personalized and context-aware answers without needing to ask the Executive again.

---

## 2. Types of Memory (Memory Classes)

Every piece of information the AI learns is categorized into one of six classes:

1. **Personal**: The Executive's personal preferences, working hours, formatting choices, and communication styles. (e.g., *"I prefer all reports in a bulleted format."*)
2. **Project**: Information strictly tied to a specific project, like goals, budgets, or deadlines. (e.g., *"Project Alpha's Q3 budget is capped at $500k."*)
3. **Task**: Action items, assignments, or to-dos. (e.g., *"Follow up with the design agency next Wednesday."*)
4. **Org (Organization)**: Company-wide policies, guidelines, or strategic changes. (e.g., *"All vendor contracts over $25k require board approval."*)
5. **External Research**: Market data, competitor behavior, or industry news discussed. (e.g., *"Competitor X just launched a usage-based pricing model."*)
6. **Session**: General summaries of conversations, automatically generated when a chat session ends.

---

## 3. How Memories are Created

There are three main ways the AI learns and creates memories:

### A. Live Extraction (During Executive Chat)
When the Executive uses the system, the AI actively monitors the conversation. If the Executive states a fact, preference, or rule, the AI automatically proposes a memory. These will appear as small pop-out "toasts" in the top right corner of the Executive Chat.

### B. Session Summaries (On "End Session")
When a user finishes a conversation and clicks "End Session", the AI runs a background task to summarize the major takeaways of that session and saves it as a `session` memory.

### C. Proactive Suggestion
If the AI notices a conversation heavily relates to past memories, it will surface a "Proactive Memory Card" suggesting relevant context without explicitly being asked to search for it.

---

## 4. The Memory Lifecycle & Governance

Because the AI learns sensitive organizational data, not every memory is active or visible immediately. The system uses a strict governance workflow:

1. **Proposal & Auto-Save**: 
   - Routine data (like simple preferences or session summaries) is marked as **Auto-Saved** and immediately goes into the memory bank.
   - Sensitive data (like Org policies or big Project budgets) is marked as **Pending Approval**.
2. **Approval Process**:
   - Memories that are "Pending Approval" are quarantined. They cannot be retrieved by Assistants or Guests.
   - The Executive (or a designated Chief of Staff) must review these pending memories in the **Memory Manager**.
3. **Setting the Visibility Scope (RBAC)**:
   - When approving a memory, the Executive decides *who* is allowed to know it. 
   - You can restrict a memory so only the `Chief of Staff` sees it, or open it up so `Assistants` and `Guests` can use it.
4. **Active Vector Search**:
   - Once approved and scoped, the memory is injected into the AI's "brain" (the Vector Database). The next time a user asks a related question, the AI will pull this memory and heavily weight it in its answer.

---

## 5. Project-Specific Memory

If you are working inside a specific Project:

- **Executive View**: If the Executive selects "Project Alpha" from a dropdown or mentions it in chat, any memories created will be permanently tagged to "Project Alpha".
- **Assistant View**: When an Assistant connects to the "Project Alpha" chat, the AI will exclusively pull in memories, rules, and tasks related *only* to Project Alpha. It prevents cross-contamination of intelligence between isolated client projects.

---

## 6. How to Interacting with Memories

### For the Executive / Chief of Staff
- **Memory Manager Panel**: This is your command center. You can view all active, pending, and rejected memories. 
- **Audit Trails**: Every memory has an "Audit Trail" button. This shows exactly who created the memory, when it was approved, and if it was ever updated.
- **Editing**: You can edit a memory's title or summary if the AI misunderstood the nuance.

### For Assistants / Guests
- **Chat Context**: You do not have access to the Memory Manager. Instead, you interact with the memory by just asking the AI questions (e.g., *"Does the boss want to see the budget review on Friday?"*).
- **Citations**: If the AI uses a saved memory to answer you, it will show a **Citation Pill** (📌) at the bottom of the chat bubble. Clicking the pill tells you exactly which memory rule the AI followed to formulate its answer.

---

## Summary of the "Magic"

1. Executive says: *"I don't do client calls on Fridays."*
2. AI extracts this -> creates a `Personal` memory -> Executive approves it and sets scope to `Assistants`.
3. Next week, Carol (an Assistant) logs in and asks: *"Can I schedule a client sync for this Friday?"*
4. AI retrieves the rule and replies: *"Based on the Executive's preferences, client calls should not be scheduled on Fridays. Please suggest Monday instead."* (And cites the memory).
