import pytest
from tests.conftest import _register_and_login


@pytest.mark.asyncio
async def test_create_and_get_task(client):
    token = await _register_and_login(client, "t1@example.com", "t1user")
    headers = {"Authorization": f"Bearer {token}"}

    create = await client.post("/api/v1/tasks/", json={"title": "Buy milk", "priority": "high"}, headers=headers)
    assert create.status_code == 201
    task_id = create.json()["id"]
    assert create.json()["priority"] == "high"

    get = await client.get(f"/api/v1/tasks/{task_id}", headers=headers)
    assert get.status_code == 200
    assert get.json()["title"] == "Buy milk"


@pytest.mark.asyncio
async def test_update_task_status(client):
    token = await _register_and_login(client, "t2@example.com", "t2user")
    headers = {"Authorization": f"Bearer {token}"}

    task_id = (await client.post("/api/v1/tasks/", json={"title": "Write tests"}, headers=headers)).json()["id"]
    patch = await client.patch(f"/api/v1/tasks/{task_id}", json={"status": "in_progress"}, headers=headers)
    assert patch.status_code == 200
    assert patch.json()["status"] == "in_progress"


@pytest.mark.asyncio
async def test_soft_delete_hides_task(client):
    token = await _register_and_login(client, "t3@example.com", "t3user")
    headers = {"Authorization": f"Bearer {token}"}

    task_id = (await client.post("/api/v1/tasks/", json={"title": "Delete me"}, headers=headers)).json()["id"]

    delete = await client.delete(f"/api/v1/tasks/{task_id}", headers=headers)
    assert delete.status_code == 204

    get = await client.get(f"/api/v1/tasks/{task_id}", headers=headers)
    assert get.status_code == 404  # soft-deleted → not visible


@pytest.mark.asyncio
async def test_pagination(client):
    token = await _register_and_login(client, "t4@example.com", "t4user")
    headers = {"Authorization": f"Bearer {token}"}

    for i in range(7):
        await client.post("/api/v1/tasks/", json={"title": f"Task {i}"}, headers=headers)

    resp = await client.get("/api/v1/tasks/?page=1&per_page=3", headers=headers)
    body = resp.json()
    assert len(body["items"]) == 3
    assert body["total"] == 7
    assert body["pages"] == 3


@pytest.mark.asyncio
async def test_filter_by_status(client):
    token = await _register_and_login(client, "t5@example.com", "t5user")
    headers = {"Authorization": f"Bearer {token}"}

    await client.post("/api/v1/tasks/", json={"title": "Todo task", "status": "todo"}, headers=headers)
    await client.post("/api/v1/tasks/", json={"title": "Done task", "status": "done"}, headers=headers)

    resp = await client.get("/api/v1/tasks/?status=done", headers=headers)
    items = resp.json()["items"]
    assert all(t["status"] == "done" for t in items)


@pytest.mark.asyncio
async def test_search(client):
    token = await _register_and_login(client, "t6@example.com", "t6user")
    headers = {"Authorization": f"Bearer {token}"}

    await client.post("/api/v1/tasks/", json={"title": "Buy groceries"}, headers=headers)
    await client.post("/api/v1/tasks/", json={"title": "Call doctor"}, headers=headers)

    resp = await client.get("/api/v1/tasks/?search=groceries", headers=headers)
    items = resp.json()["items"]
    assert len(items) == 1
    assert "groceries" in items[0]["title"].lower()


@pytest.mark.asyncio
async def test_users_cannot_see_each_others_tasks(client):
    token_a = await _register_and_login(client, "a@example.com", "usera")
    token_b = await _register_and_login(client, "b@example.com", "userb")

    task_id = (
        await client.post("/api/v1/tasks/", json={"title": "Private A"}, headers={"Authorization": f"Bearer {token_a}"})
    ).json()["id"]

    resp = await client.get(f"/api/v1/tasks/{task_id}", headers={"Authorization": f"Bearer {token_b}"})
    assert resp.status_code == 404  # user B cannot see user A's task
