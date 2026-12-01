import pytest
from backend.app.agents.runtime import AgentRuntime, build_steps


@pytest.mark.asyncio
async def test_persistent_memory_round_trip(tmp_path):
    runtime = AgentRuntime(tmp_path / "runtime.db")
    import aiosqlite
    from backend.app.db.database import SCHEMA_SQL
    async with aiosqlite.connect(runtime.db_path) as db:
        await db.executescript(SCHEMA_SQL)
        await db.commit()
    item = await runtime.add_memory("Prefer concise answers", "preference")
    memories = await runtime.list_memories()
    assert memories[0]["id"] == item["id"]
    assert "Prefer concise answers" in await runtime.memory_instruction()
    assert await runtime.delete_memory(item["id"])
    assert await runtime.list_memories() == []


@pytest.mark.asyncio
async def test_plan_persistence_and_step_lifecycle(tmp_path):
    runtime = AgentRuntime(tmp_path / "runtime.db")
    import aiosqlite
    from backend.app.db.database import SCHEMA_SQL
    async with aiosqlite.connect(runtime.db_path) as db:
        await db.executescript(SCHEMA_SQL)
        await db.execute("INSERT INTO conversations (id, title) VALUES ('c1','test')")
        await db.commit()
    plan = await runtime.create_plan("c1", "Research and compare options")
    assert len(plan["steps"]) >= 2
    await runtime.update_step(plan["id"], 1, "in_progress")
    updated = await runtime.update_step(plan["id"], 1, "completed", result="Done")
    assert updated["steps"][0]["status"] == "completed"
    assert updated["status"] == "active"


def test_contextual_plan_builder():
    steps = build_steps("Research, analyze, and create a report")
    assert [step["title"] for step in steps] == [
        "Gather information", "Analyze the findings", "Produce the requested result"
    ]
