import subprocess
import time
import requests
import sys
import os
import signal

def run_smoke_test():
    # 1. Start the FastAPI server
    print("Starting FastAPI server...")
    # Use a file for logs to avoid buffer deadlock
    log_file = open("server_logs.txt", "w")
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "src.main:app", "--port", "8000"],
        stdout=log_file,
        stderr=subprocess.STDOUT,
        text=True
    )
    
    try:
        # 2. Wait for health check to pass
        print("Waiting for server to be ready...")
        base_url = "http://localhost:8000"
        server_ready = False
        for _ in range(30):  # Try for 30 seconds
            try:
                response = requests.get(f"{base_url}/")
                if response.status_code == 200:
                    server_ready = True
                    print("Server is ready.")
                    break
            except requests.ConnectionError:
                pass
            time.sleep(1)
        
        if not server_ready:
            print("Server failed to start.")
            # Print logs
            log_file.close()
            with open("server_logs.txt", "r") as f:
                print(f.read())
            sys.exit(1)

        # 3. Create a "Test Novel"
        print("Creating novel...")
        novel_data = {
            "title": "Test Novel",
            "genre": "Fantasy",
            "total_chapters": 10
        }
        response = requests.post(f"{base_url}/novels", json=novel_data)
        if response.status_code != 200:
            print(f"Failed to create novel: {response.text}")
            sys.exit(1)
        novel = response.json()
        novel_id = novel["id"]
        print(f"Novel created with ID: {novel_id}")

        # 4. Create "Chapter 1"
        print("Creating chapter...")
        chapter_data = {
            "title": "Chapter 1",
            "outline": "The hero starts their journey."
        }
        response = requests.post(f"{base_url}/novels/{novel_id}/chapters", json=chapter_data)
        if response.status_code != 200:
            print(f"Failed to create chapter: {response.text}")
            sys.exit(1)
        chapter = response.json()
        chapter_id = chapter["id"]
        print(f"Chapter created with ID: {chapter_id}")

        # 5. Start scheduler
        print("Starting scheduler...")
        response = requests.post(f"{base_url}/scheduler/start")
        if response.status_code != 200:
            print(f"Failed to start scheduler: {response.text}")
            sys.exit(1)
        print("Scheduler started.")

        # 6. Poll status
        print("Polling chapter status...")
        start_time = time.time()
        timeout = 300  # Increased timeout to 5 minutes
        final_state = None
        
        while time.time() - start_time < timeout:
            response = requests.get(f"{base_url}/chapters/{chapter_id}")
            if response.status_code != 200:
                print(f"Failed to get chapter status: {response.text}")
                continue
            
            chapter_status = response.json()
            state = chapter_status["state"]
            print(f"Current state: {state}")
            
            if state in ["completed", "failed"]:
                final_state = state
                break
            
            time.sleep(2)
        
        if final_state is None:
            print("Timeout waiting for chapter completion.")
            # Print logs
            requests.post(f"{base_url}/scheduler/stop")
            proc.terminate()
            log_file.close()
            with open("server_logs.txt", "r") as f:
                print("Server logs:")
                print(f.read())
            sys.exit(1)
        
        if final_state == "failed":
            print("Chapter generation failed.")
            sys.exit(1)

        # 7. Check content
        print("Checking content...")
        content = chapter_status.get("content", "")
        if not content:
            print("No content generated!")
            sys.exit(1)
        
        print(f"Content generated ({len(content)} chars).")

        # 8. Stop scheduler
        print("Stopping scheduler...")
        requests.post(f"{base_url}/scheduler/stop")

        print("SMOKE TEST PASSED")

    finally:
        # Stop server
        print("Stopping server...")
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        
        if not log_file.closed:
            log_file.close()

if __name__ == "__main__":
    run_smoke_test()
