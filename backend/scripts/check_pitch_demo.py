"""Exercise existing authenticated API handlers without lifespan side effects."""

def check_pitch_demo(*, email: str, password: str) -> None:
    import asyncio
    import httpx
    from backend.api.paths import API_V1_PREFIX
    from backend.main import app

    async def check():
        # ASGITransport does not execute lifespan/startup bootstrap. Using it
        # directly also avoids the old Starlette TestClient / httpx app= mismatch.
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://demo-check.local") as client:
            login = await client.post(f"{API_V1_PREFIX}/auth/login", json={"email": email, "password": password})
            if login.status_code != 200 or login.json().get("role") != "candidate":
                raise RuntimeError(f"Demo login check failed: HTTP {login.status_code}")
            headers = {"Authorization": "Bearer " + login.json()["access_token"]}
            for path in (
                "/profile", "/readiness", "/readiness/history", "/career/activity",
                "/career/planner/current", "/career/missions/dashboard", "/career/missions/proof-card",
                "/career/resume-reviews", "/career/github/review", "/career/leetcode/review",
                "/community", "/community/feed", "/community/bookmarks/posts", "/community/circles",
            ):
                response = await client.get(API_V1_PREFIX + path, headers=headers)
                print(f"pitch_api_check={path}:HTTP_{response.status_code}", flush=True)
                if response.status_code != 200:
                    raise RuntimeError(f"Demo read path failed: {path}, HTTP {response.status_code}")
            print("pitch_demo_api_verified=true", flush=True)

    asyncio.run(check())
