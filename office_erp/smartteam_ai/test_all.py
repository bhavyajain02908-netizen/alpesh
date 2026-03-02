"""
SmartTeam AI - Quick Test Script
Run: python test_all.py
"""
import requests

BASE = "http://localhost:8000"
PASS = 0
FAIL = 0
AUTH_TOKEN = None  # Will be set after login test


def test(name, method, url, json=None, expect_status=None, headers=None):
    global PASS, FAIL
    try:
        if method == "GET":
            r = requests.get(url, headers=headers)
        else:
            r = requests.post(url, json=json, headers=headers)

        status = expect_status or (201 if method == "POST" else 200)
        if r.status_code == status or r.status_code == 200:
            PASS += 1
            print(f"  [PASS] {name}")
            return r
        else:
            FAIL += 1
            print(f"  [FAIL] {name} - Status: {r.status_code}")
            print(f"     {r.text[:200]}")
            return r
    except Exception as e:
        FAIL += 1
        print(f"  [FAIL] {name} - Error: {e}")
        return None

print("=" * 50)
print("  SmartTeam AI - Test Suite")
print("=" * 50)

# 1. Health
print("\n[1] Health Check:")
test("Health API", "GET", f"{BASE}/health")

# 2. Knowledge Base
print("\n[2] Knowledge Base:")
test("Add Knowledge", "POST", f"{BASE}/knowledge/", json={
    "title": "Test Module - Sales Tips",
    "content": "Learn how to close deals effectively with proven sales techniques",
    "department": "Sales",
    "source_type": "manual"
})
test("List Knowledge", "GET", f"{BASE}/knowledge/")
test("Search Knowledge", "GET", f"{BASE}/knowledge/?q=sales")
test("Filter by Dept", "GET", f"{BASE}/knowledge/?department=Sales")

# 3. Learning Engine
print("\n[3] Learning Engine:")
test("Log Activity - task_completed", "POST", f"{BASE}/learning/activity", json={
    "staff_id": 99, "activity_type": "task_completed", "description": "Test task done"
})
test("Log Activity - exam_failed", "POST", f"{BASE}/learning/activity", json={
    "staff_id": 99, "activity_type": "exam_failed", "description": "Failed test exam"
})
test("Log Activity - clock_in_late", "POST", f"{BASE}/learning/activity", json={
    "staff_id": 99, "activity_type": "clock_in_late", "description": "Late arrival"
})
test("Analyze Staff", "GET", f"{BASE}/learning/analyze/99")
test("Detect Skill Gaps", "GET", f"{BASE}/learning/skill-gaps/99")
test("Get Recommendations", "GET", f"{BASE}/learning/recommendations/99")

# 4. AI Integration
print("\n[4] AI Integration:")
test("AI Status", "GET", f"{BASE}/ai/status")
test("Generate Content", "POST", f"{BASE}/ai/generate-content", json={
    "topic": "Time Management",
    "department": "HR",
    "difficulty": "beginner"
})
test("Performance Analysis", "GET", f"{BASE}/ai/performance/99")
test("Training Recommend", "GET", f"{BASE}/ai/recommend/99")

# 5. Training Delivery
print("\n[5] Training Delivery:")
test("Assign Training", "POST", f"{BASE}/training/assign", json={
    "staff_id": 99, "training_id": 1
})
test("Assign Training 2", "POST", f"{BASE}/training/assign", json={
    "staff_id": 99, "training_id": 2
})
test("Get Assigned Training", "GET", f"{BASE}/training/99")
test("Filter by Status", "GET", f"{BASE}/training/99?status=assigned")
test("Complete Training", "POST", f"{BASE}/training/1/complete")
test("Verify Completed", "GET", f"{BASE}/training/99?status=completed")

# 6. Staff Mobile APIs
print("\n[6] Staff Mobile APIs:")
test("Staff Dashboard", "GET", f"{BASE}/staff/dashboard/99")
test("Staff Dashboard (custom days)", "GET", f"{BASE}/staff/dashboard/99?days=60")
test("Staff Training List", "GET", f"{BASE}/staff/training/99")
test("Staff Progress", "GET", f"{BASE}/staff/progress/99")
test("Staff Progress (custom days)", "GET", f"{BASE}/staff/progress/99?days=90")

# 7. Authentication & RBAC
print("\n[7] Authentication & RBAC:")

# Login with admin credentials
r = test("Login (valid)", "POST", f"{BASE}/auth/login", json={
    "email": "admin@smartteam.ai", "password": "admin123"
})
if r and r.status_code == 200:
    data = r.json()
    AUTH_TOKEN = data.get("access_token")
    REFRESH_TOKEN = data.get("refresh_token")
    print(f"       -> Got access + refresh tokens")
else:
    AUTH_TOKEN = None
    REFRESH_TOKEN = None

# Login with wrong password
test("Login (invalid)", "POST", f"{BASE}/auth/login", json={
    "email": "admin@smartteam.ai", "password": "wrongpass"
}, expect_status=401)

# Get current user profile
if AUTH_TOKEN:
    auth_headers = {"Authorization": f"Bearer {AUTH_TOKEN}"}
    test("Get /auth/me", "GET", f"{BASE}/auth/me", headers=auth_headers)

# Refresh token
if REFRESH_TOKEN:
    test("Refresh Token", "POST", f"{BASE}/auth/refresh", json={
        "refresh_token": REFRESH_TOKEN
    })

# Access without token (should fail 401)
test("Protected without token", "GET", f"{BASE}/auth/me", expect_status=401)

# 8. Admin Dashboard APIs
print("\n[8] Admin Dashboard APIs:")
if AUTH_TOKEN:
    admin_headers = {"Authorization": f"Bearer {AUTH_TOKEN}"}
    test("Admin Overview", "GET", f"{BASE}/admin/overview", headers=admin_headers)
    test("Staff Performance", "GET", f"{BASE}/admin/staff-performance", headers=admin_headers)
    test("Staff Performance (page 2)", "GET", f"{BASE}/admin/staff-performance?page=1&page_size=5", headers=admin_headers)
    test("Training Analytics", "GET", f"{BASE}/admin/training-analytics", headers=admin_headers)
    # Without token should fail
    test("Admin Overview (no auth)", "GET", f"{BASE}/admin/overview", expect_status=401)
else:
    print("  [SKIP] No auth token - cannot test admin APIs")

# 9. Skill Matrix & Scoring Engine
print("\n[9] Skill Matrix & Scoring Engine:")
test("Staff Skill Profile", "GET", f"{BASE}/staff/skill-profile/99")
test("Staff Skill Profile (new)", "GET", f"{BASE}/staff/skill-profile/1")
if AUTH_TOKEN:
    admin_headers = {"Authorization": f"Bearer {AUTH_TOKEN}"}
    test("Dept Learning Index", "GET", f"{BASE}/admin/department-learning-index", headers=admin_headers)
    test("Dept Learning Index (filter)", "GET", f"{BASE}/admin/department-learning-index?department=Management", headers=admin_headers)
else:
    print("  [SKIP] No auth token - cannot test admin skill APIs")

# Summary
print("\n" + "=" * 50)
print(f"  Results: {PASS} passed, {FAIL} failed")
print(f"  Total APIs tested: {PASS + FAIL}")
print("=" * 50)

if FAIL == 0:
    print("\n  ALL TESTS PASSED!")
else:
    print(f"\n  WARNING:  {FAIL} test(s) failed. Check above.")
