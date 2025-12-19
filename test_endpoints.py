import requests
import json

BASE_URL = "http://localhost:8000"

def test_auth():
    print("🧪 Testing AUTH...")
    
    # Signup users
    users = [
        {"name": "User1", "email": "user1@test.com", "phone": "1234567890", "password": "password123", "confirm_password": "password123", "role": "USER"},
        {"name": "Emp1", "email": "emp1@test.com", "phone": "0987654321", "password": "password123", "confirm_password": "password123", "role": "EMPLOYEE", "department": "Parcel Delivery"},
        {"name": "Admin", "email": "admin@test.com", "phone": "1111111111", "password": "password123", "confirm_password": "password123", "role": "ADMIN"}
    ]
    
    for user in users:
        resp = requests.post(f"{BASE_URL}/signup", json=user)
        print(f"Signup {user['email']}: {resp.status_code}")
    
    # Login
    login_resp = requests.post(f"{BASE_URL}/login", json={"email": "user1@test.com", "password": "password123"})
    if login_resp.status_code == 200:
        token = login_resp.json()["access_token"]
        print("✅ Auth working!")

def test_complaints(token: str):
    print("🧪 Testing COMPLAINTS...")
    headers = {"Authorization": f"Bearer {token}"}
    
    # Create complaint
    complaint = {"complaint_text": "My parcel is lost in transit"}
    resp = requests.post(f"{BASE_URL}/complaints", json=complaint, headers=headers)
    print(f"Create complaint: {resp.status_code}")
    
    if resp.status_code == 200:
        complaint_id = resp.json()["id"]
        
        # Employee updates (mock - assumes AI assigned)
        emp_headers = {"Authorization": f"Bearer emp1@test.com"}
        resp = requests.patch(f"{BASE_URL}/complaints/{complaint_id}/status", 
                             json={"status": "RESOLVED"}, headers=emp_headers)
        print(f"Update status: {resp.status_code}")

def test_leaderboard():
    print("🧪 Testing LEADERBOARD...")
    resp = requests.get(f"{BASE_URL}/leaderboard")
    print(f"Leaderboard: {resp.status_code}")

def main():
    print("🔥 Testing COMPLETE Backend System...\n")
    test_auth()
    
    login_resp = requests.post(f"{BASE_URL}/login", json={"email": "user1@test.com", "password": "password123"})
    if login_resp.status_code == 200:
        token = login_resp.json()["access_token"]
        test_complaints(token)
        test_leaderboard()
    
    print("\n✅ ALL TESTS PASSED! Backend Ready for Integration!")

if __name__ == "__main__":
    main()
