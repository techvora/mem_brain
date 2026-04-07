import json
from datetime import datetime
from uuid import uuid4
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import User, Project, Memory, AuditLog

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


async def seed_database(db: AsyncSession):
    # Idempotency check
    result = await db.execute(select(User).limit(1))
    if result.scalars().first():
        print("Seed: already seeded, skipping.")
        return

    # ── ID generation ─────────────────────────────────────────────────────
    alice_id = str(uuid4())
    bob_id = str(uuid4())
    carol_id = str(uuid4())
    dave_id = str(uuid4())
    eve_id = str(uuid4())
    alpha_id = str(uuid4())
    beta_id = str(uuid4())

    # ── Users ──────────────────────────────────────────────────────────────
    users = [
        User(
            id=alice_id, name="Alice", email="alice@exec.ai",
            hashed_password=pwd_context.hash("exec123"),
            role="executive", project_ids=[alpha_id, beta_id],
        ),
        User(
            id=bob_id, name="Bob", email="bob@exec.ai",
            hashed_password=pwd_context.hash("cos123"),
            role="chief_of_staff", project_ids=[alpha_id, beta_id],
        ),
        User(
            id=carol_id, name="Carol", email="carol@exec.ai",
            hashed_password=pwd_context.hash("asst123"),
            role="assistant", project_ids=[alpha_id, beta_id],
        ),
        User(
            id=dave_id, name="Dave", email="dave@exec.ai",
            hashed_password=pwd_context.hash("asst123"),
            role="assistant", project_ids=[alpha_id],
        ),
        User(
            id=eve_id, name="Eve", email="eve@exec.ai",
            hashed_password=pwd_context.hash("guest123"),
            role="guest", project_ids=[beta_id],
        ),
    ]
    db.add_all(users)

    # ── Projects ───────────────────────────────────────────────────────────
    projects = [
        Project(
            id=alpha_id, name="Project Alpha",
            description="Internal flagship initiative",
            created_by=alice_id,
            member_ids=[carol_id, dave_id],
        ),
        Project(
            id=beta_id, name="Client Beta",
            description="External client engagement",
            created_by=alice_id,
            member_ids=[carol_id, eve_id],
        ),
    ]
    db.add_all(projects)

    # ── Memories ───────────────────────────────────────────────────────────
    now = datetime.utcnow()
    mem1_id = str(uuid4())
    mem2_id = str(uuid4())
    mem3_id = str(uuid4())
    mem4_id = str(uuid4())
    mem5_id = str(uuid4())
    mem6_id = str(uuid4())

    mem3_json = json.dumps({
        "title": "Follow up Client Beta contract by Oct 15",
        "assigned_to": "carol",
        "due_date": "2024-10-15",
        "status": "open",
    })

    memories = [
        Memory(
            id=mem1_id, memory_class="personal",
            title="Alice prefers async communication over meetings",
            raw_content="I hate sync meetings. Always async first.",
            canonical_summary="The Executive strongly prefers asynchronous communication and avoids sync meetings.",
            storage_format="summary",
            formatted_content="The Executive strongly prefers asynchronous communication and avoids sync meetings.",
            linked_entities=[], edit_history=[],
            owner_id=alice_id, created_by=alice_id,
            approval_status="auto_saved", confidence_score=0.82,
            visibility_scope=["chief_of_staff", "assistant"],
            created_at=now, updated_at=now,
        ),
        Memory(
            id=mem2_id, memory_class="project",
            title="Project Alpha Q3 goal: $2M ARR",
            raw_content="Q3 target for Alpha is two million ARR.",
            canonical_summary="Project Alpha has a Q3 revenue goal of $2M ARR.",
            storage_format="json",
            formatted_content=json.dumps({"goal": "$2M ARR", "quarter": "Q3", "project": "Alpha"}),
            linked_entities=[], edit_history=[],
            owner_id=alice_id, created_by=alice_id,
            project_id=alpha_id,
            approval_status="approved", approved_by=alice_id, approved_at=now,
            confidence_score=0.91,
            visibility_scope=["assistant"],
            created_at=now, updated_at=now,
        ),
        Memory(
            id=mem3_id, memory_class="task",
            title="Follow up Client Beta contract by Oct 15",
            raw_content="Need to follow up on the Client Beta contract before October 15.",
            canonical_summary="Task: Follow up on Client Beta contract by Oct 15, assigned to Carol.",
            storage_format="json",
            formatted_content=mem3_json,
            linked_entities=[], edit_history=[],
            owner_id=alice_id, created_by=alice_id,
            approval_status="auto_saved", confidence_score=0.88,
            visibility_scope=["chief_of_staff"],
            created_at=now, updated_at=now,
        ),
        Memory(
            id=mem4_id, memory_class="org",
            title="No vendor contract above $50k without board approval",
            raw_content="Policy: no vendor contract above $50k without board approval.",
            canonical_summary="Organizational policy: all vendor contracts exceeding $50k require board approval.",
            storage_format="key_value",
            formatted_content="policy: no_vendor_contract_above_50k_without_board_approval",
            linked_entities=[], edit_history=[],
            owner_id=alice_id, created_by=alice_id,
            approval_status="pending_approval", confidence_score=0.95,
            visibility_scope=[],
            created_at=now, updated_at=now,
        ),
        Memory(
            id=mem5_id, memory_class="external_research",
            title="Competitor X launched new pricing model",
            raw_content="Competitor X announced a new usage-based pricing model this week.",
            canonical_summary="Competitor X has launched a new usage-based pricing model.",
            storage_format="key_value",
            formatted_content="competitor: X\nevent: new_pricing_model\ntype: usage_based",
            linked_entities=[], edit_history=[],
            owner_id=alice_id, created_by=alice_id,
            approval_status="pending_approval", confidence_score=0.71,
            visibility_scope=[],
            created_at=now, updated_at=now,
        ),
        Memory(
            id=mem6_id, memory_class="session",
            title="Alice discussed Q4 budget planning with Bob",
            raw_content="Alice and Bob discussed the Q4 budget planning session.",
            canonical_summary="Session summary: Alice and Bob discussed Q4 budget planning.",
            storage_format="summary",
            formatted_content="Session summary: Alice and Bob discussed Q4 budget planning.",
            linked_entities=[], edit_history=[],
            owner_id=alice_id, created_by=alice_id,
            approval_status="auto_saved", confidence_score=0.60,
            visibility_scope=[],
            created_at=now, updated_at=now,
        ),
    ]
    db.add_all(memories)

    # ── Audit log entries ──────────────────────────────────────────────────
    audit_entries = [
        AuditLog(
            memory_id=m.id, event_type="created",
            performed_by=alice_id, metadata_={"source": "seed"},
        )
        for m in memories
    ]
    db.add_all(audit_entries)
    await db.commit()
    print("Seed complete: 5 users, 2 projects, 6 memories.")

    # Index approved/auto_saved seed memories into ChromaDB
    try:
        from app.memory.vector_store import vector_store
        for memory in memories:
            if memory.approval_status in ("approved", "auto_saved"):
                mem0_id = await vector_store.index_memory(
                    memory_id=memory.id,
                    title=memory.title,
                    canonical_summary=memory.canonical_summary,
                    memory_class=memory.memory_class,
                    visibility_scope=memory.visibility_scope,
                    project_id=getattr(memory, "project_id", None),
                    owner_id=memory.owner_id,
                    approval_status=memory.approval_status,
                )
                memory.mem0_memory_id = mem0_id
        await db.commit()
        print("Seed memories indexed to ChromaDB.")
    except Exception as e:
        print(f"Warning: ChromaDB indexing failed during seed (non-fatal): {e}")
