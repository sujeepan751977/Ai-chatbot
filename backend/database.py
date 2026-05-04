import json
import os
from datetime import datetime

DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')
TASKS_FILE = os.path.join(DATA_DIR, 'tasks.json')
USER_PROFILE_FILE = os.path.join(DATA_DIR, 'user_profile.json')

def _ensure_files():
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
    
    if not os.path.exists(TASKS_FILE):
        with open(TASKS_FILE, 'w') as f:
            json.dump([], f)
            
    if not os.path.exists(USER_PROFILE_FILE):
        with open(USER_PROFILE_FILE, 'w') as f:
            json.dump({
                "completedTasks": 0,
                "history": []
            }, f)

def get_all_tasks():
    _ensure_files()
    with open(TASKS_FILE, 'r') as f:
        return json.load(f)

def save_tasks(tasks):
    _ensure_files()
    with open(TASKS_FILE, 'w') as f:
        json.dump(tasks, f, indent=4)

def add_task(title, deadline=None):
    tasks = get_all_tasks()
    new_task = {
        "id": str(int(datetime.now().timestamp() * 1000)),
        "title": title,
        "deadline": deadline,
        "status": "pending",
        "createdAt": datetime.now().isoformat()
    }
    tasks.append(new_task)
    save_tasks(tasks)
    return new_task

def complete_task(task_id):
    tasks = get_all_tasks()
    for task in tasks:
        if task['id'] == task_id:
            task['status'] = 'completed'
            _update_user_stats('completed_task')
            save_tasks(tasks)
            return True
    return False

def delete_task(task_id):
    tasks = get_all_tasks()
    updated_tasks = [t for t in tasks if t['id'] != task_id]
    if len(tasks) != len(updated_tasks):
        save_tasks(updated_tasks)
        return True
    return False

def get_user_profile():
    _ensure_files()
    with open(USER_PROFILE_FILE, 'r') as f:
        return json.load(f)

def save_user_profile(profile):
    _ensure_files()
    with open(USER_PROFILE_FILE, 'w') as f:
        json.dump(profile, f, indent=4)

def _update_user_stats(action):
    profile = get_user_profile()
    if action == 'completed_task':
        profile['completedTasks'] += 1
    save_user_profile(profile)

def log_user_activity(intent, message):
    profile = get_user_profile()
    profile['history'].append({
        "timestamp": datetime.now().isoformat(),
        "intent": intent,
        "message": message
    })
    # keep only last 50
    if len(profile['history']) > 50:
        profile['history'] = profile['history'][-50:]
    save_user_profile(profile)

