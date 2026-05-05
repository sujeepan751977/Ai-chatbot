import json
import os
import re
from datetime import date, datetime, timedelta

try:
    from pymongo import MongoClient
    from pymongo.errors import PyMongoError
except Exception:  # pragma: no cover - fallback if driver is missing
    MongoClient = None
    PyMongoError = Exception

DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')
TASKS_FILE = os.path.join(DATA_DIR, 'tasks.json')
USER_PROFILE_FILE = os.path.join(DATA_DIR, 'user_profile.json')

MONGODB_URI = os.getenv(
    'MONGODB_URI',
    'mongodb+srv://sujeepansujee07_db_user:sTsKj9oEYj0UlwOs@cluster0.73sqeme.mongodb.net/?appName=Cluster0',
)
MONGODB_DB_NAME = os.getenv('MONGODB_DB_NAME', 'smart_productivity_coach')

_mongo_available = False
_client = None
_db = None
_tasks_collection = None
_profiles_collection = None


def _ensure_data_dir():
    os.makedirs(DATA_DIR, exist_ok=True)


def _ensure_local_files():
    _ensure_data_dir()
    if not os.path.exists(TASKS_FILE):
        with open(TASKS_FILE, 'w', encoding='utf-8') as file_handle:
            json.dump([], file_handle)
    if not os.path.exists(USER_PROFILE_FILE):
        with open(USER_PROFILE_FILE, 'w', encoding='utf-8') as file_handle:
            json.dump({'completedTasks': 0, 'history': [], 'focusSessions': []}, file_handle)


def _load_json_file(path, default_value):
    if not os.path.exists(path):
        return default_value
    with open(path, 'r', encoding='utf-8') as file_handle:
        return json.load(file_handle)


def _save_json_file(path, payload):
    _ensure_data_dir()
    with open(path, 'w', encoding='utf-8') as file_handle:
        json.dump(payload, file_handle, indent=4)


def _connect_mongo():
    global _mongo_available, _client, _db, _tasks_collection, _profiles_collection
    if MongoClient is None:
        _mongo_available = False
        return

    try:
        _client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=5000)
        _client.admin.command('ping')
        _db = _client[MONGODB_DB_NAME]
        _tasks_collection = _db['tasks']
        _profiles_collection = _db['profiles']
        _mongo_available = True
    except PyMongoError:
        _mongo_available = False
        _client = None
        _db = None
        _tasks_collection = None
        _profiles_collection = None


def _normalize_task(task):
    changed = False
    if 'priority' not in task:
        task['priority'] = 'medium'
        changed = True
    if 'dueDate' not in task:
        task['dueDate'] = None
        changed = True
    if 'dueAt' not in task:
        task['dueAt'] = None
        changed = True
    if 'completedAt' not in task:
        task['completedAt'] = None
        changed = True
    if 'postponedCount' not in task:
        task['postponedCount'] = 0
        changed = True
    if 'subtasks' not in task:
        task['subtasks'] = []
        changed = True
    if 'estimatedMinutes' not in task:
        task['estimatedMinutes'] = 30
        changed = True
    return changed


def _normalize_profile(profile):
    changed = False
    if 'completedTasks' not in profile:
        profile['completedTasks'] = 0
        changed = True
    if 'history' not in profile:
        profile['history'] = []
        changed = True
    if 'focusSessions' not in profile:
        profile['focusSessions'] = []
        changed = True
    return changed


def _estimate_task_minutes(title, subtasks=None):
    if subtasks:
        return max(15, min(180, 15 * len(subtasks)))

    title_lower = title.lower()
    if any(word in title_lower for word in ['build', 'develop', 'create', 'launch', 'design', 'project', 'website', 'app']):
        return 90
    if any(word in title_lower for word in ['email', 'reply', 'review', 'check', 'update']):
        return 15
    return 30


def _parse_iso_date(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value).date()
    except ValueError:
        return None


def _deadline_label_from_date(due_date):
    today = date.today()
    if due_date == today:
        return 'today'
    if due_date == today + timedelta(days=1):
        return 'tomorrow'
    return due_date.isoformat()


def _normalize_text(value):
    return re.sub(r'\s+', ' ', value.strip().lower())


def _find_task_index_by_title(tasks, title, pending_only=True):
    target = _normalize_text(title)
    if not target:
        return None

    for index, task in enumerate(tasks):
        task_title = _normalize_text(task.get('title', ''))
        if pending_only and task.get('status') != 'pending':
            continue
        if task_title == target or target in task_title:
            return index
    return None


def _compute_streak_from_history(history):
    completion_days = {
        datetime.fromisoformat(item['timestamp']).date()
        for item in history
        if item.get('intent') == 'complete_task' and item.get('timestamp')
    }
    if not completion_days:
        return 0

    today = date.today()
    start_day = today if today in completion_days else today - timedelta(days=1)
    streak = 0
    current_day = start_day

    while current_day in completion_days:
        streak += 1
        current_day -= timedelta(days=1)

    return streak


def _seed_json_into_mongo_if_needed():
    if not _mongo_available:
        return

    if _tasks_collection.estimated_document_count() == 0:
        tasks = _load_json_file(TASKS_FILE, [])
        prepared_tasks = []
        for task in tasks:
            _normalize_task(task)
            prepared_tasks.append(task)
        if prepared_tasks:
            _tasks_collection.insert_many(prepared_tasks)

    if _profiles_collection.estimated_document_count() == 0:
        profile = _load_json_file(USER_PROFILE_FILE, {'completedTasks': 0, 'history': [], 'focusSessions': []})
        _normalize_profile(profile)
        profile['_id'] = 'default'
        _profiles_collection.insert_one(profile)


def _seed_if_needed():
    _ensure_local_files()
    if not _mongo_available:
        return
    _seed_json_into_mongo_if_needed()


def _read_tasks_local():
    _ensure_local_files()
    tasks = _load_json_file(TASKS_FILE, [])
    changed = False
    for task in tasks:
        if _normalize_task(task):
            changed = True
    if changed:
        _save_json_file(TASKS_FILE, tasks)
    return tasks


def _save_tasks_local(tasks):
    normalized_tasks = []
    for task in tasks:
        normalized_task = dict(task)
        _normalize_task(normalized_task)
        normalized_tasks.append(normalized_task)
    _save_json_file(TASKS_FILE, normalized_tasks)


def _read_profile_local():
    _ensure_local_files()
    profile = _load_json_file(USER_PROFILE_FILE, {'completedTasks': 0, 'history': [], 'focusSessions': []})
    _normalize_profile(profile)
    return profile


def _save_profile_local(profile):
    normalized_profile = dict(profile)
    _normalize_profile(normalized_profile)
    _save_json_file(USER_PROFILE_FILE, normalized_profile)


def get_all_tasks():
    _seed_if_needed()
    if _mongo_available:
        tasks = list(_tasks_collection.find({}, {'_id': 0}).sort('createdAt', 1))
        changed = False
        for task in tasks:
            if _normalize_task(task):
                changed = True
        if changed:
            save_tasks(tasks)
        return tasks
    return _read_tasks_local()


def save_tasks(tasks):
    _seed_if_needed()
    if _mongo_available:
        normalized_tasks = []
        for task in tasks:
            normalized_task = dict(task)
            _normalize_task(normalized_task)
            normalized_tasks.append(normalized_task)
        _tasks_collection.delete_many({})
        if normalized_tasks:
            _tasks_collection.insert_many(normalized_tasks)
        return
    _save_tasks_local(tasks)


def add_task(title, deadline=None, priority='medium', due_date=None, due_at=None, subtasks=None, estimated_minutes=None):
    _seed_if_needed()
    normalized_subtasks = subtasks or []
    new_task = {
        'id': str(int(datetime.now().timestamp() * 1000)),
        'title': title,
        'deadline': deadline,
        'dueDate': due_date,
        'dueAt': due_at,
        'priority': priority,
        'status': 'pending',
        'completedAt': None,
        'postponedCount': 0,
        'subtasks': normalized_subtasks,
        'estimatedMinutes': estimated_minutes or _estimate_task_minutes(title, normalized_subtasks),
        'createdAt': datetime.now().isoformat(),
    }
    if _mongo_available:
        _tasks_collection.insert_one(dict(new_task))
    else:
        tasks = _read_tasks_local()
        tasks.append(new_task)
        _save_tasks_local(tasks)
    return new_task


def complete_task_by_title(title):
    tasks = get_all_tasks()
    index = _find_task_index_by_title(tasks, title, pending_only=True)
    if index is None:
        return False, None

    task = tasks[index]
    task['status'] = 'completed'
    task['completedAt'] = datetime.now().isoformat()
    _update_user_stats('completed_task')

    if _mongo_available:
        _tasks_collection.update_one({'id': task['id']}, {'$set': {'status': 'completed', 'completedAt': task['completedAt']}})
    else:
        _save_tasks_local(tasks)
    return True, task


def postpone_task_by_title(title, days=1):
    tasks = get_all_tasks()
    index = _find_task_index_by_title(tasks, title, pending_only=True)
    if index is None:
        return False, None

    task = tasks[index]
    task['postponedCount'] = int(task.get('postponedCount', 0)) + 1

    update_fields = {'postponedCount': task['postponedCount']}
    due_date = _parse_iso_date(task.get('dueDate'))
    if due_date:
        due_date = due_date + timedelta(days=days)
        task['dueDate'] = due_date.isoformat()
        task['deadline'] = _deadline_label_from_date(due_date)
        update_fields['dueDate'] = task['dueDate']
        update_fields['deadline'] = task['deadline']

    if _mongo_available:
        _tasks_collection.update_one({'id': task['id']}, {'$set': update_fields})
    else:
        _save_tasks_local(tasks)
    return True, task


def delete_task_by_title(title):
    tasks = get_all_tasks()
    index = _find_task_index_by_title(tasks, title, pending_only=False)
    if index is None:
        return False, None

    removed = tasks.pop(index)
    if _mongo_available:
        _tasks_collection.delete_one({'id': removed['id']})
    else:
        _save_tasks_local(tasks)
    return True, removed


def complete_task(task_id):
    tasks = get_all_tasks()
    for task in tasks:
        if task['id'] == task_id:
            task['status'] = 'completed'
            task['completedAt'] = datetime.now().isoformat()
            _update_user_stats('completed_task')
            if _mongo_available:
                _tasks_collection.update_one({'id': task_id}, {'$set': {'status': 'completed', 'completedAt': task['completedAt']}})
            else:
                _save_tasks_local(tasks)
            return True
    return False


def delete_task(task_id):
    tasks = get_all_tasks()
    updated_tasks = [t for t in tasks if t['id'] != task_id]
    if len(tasks) == len(updated_tasks):
        return False

    if _mongo_available:
        _tasks_collection.delete_one({'id': task_id})
    else:
        _save_tasks_local(updated_tasks)
    return True


def get_user_profile():
    _seed_if_needed()
    if _mongo_available:
        profile = _profiles_collection.find_one({'_id': 'default'}, {'_id': 0})
        if not profile:
            profile = {'completedTasks': 0, 'history': [], 'focusSessions': []}
            save_user_profile(profile)
            return profile
        _normalize_profile(profile)
        return profile
    return _read_profile_local()


def save_user_profile(profile):
    _seed_if_needed()
    normalized_profile = dict(profile)
    normalized_profile['_id'] = 'default'
    _normalize_profile(normalized_profile)
    if _mongo_available:
        _profiles_collection.replace_one({'_id': 'default'}, normalized_profile, upsert=True)
    else:
        normalized_profile.pop('_id', None)
        _save_profile_local(normalized_profile)


def _update_user_stats(action):
    profile = get_user_profile()
    if action == 'completed_task':
        profile['completedTasks'] += 1
    save_user_profile(profile)


def log_user_activity(intent, message):
    profile = get_user_profile()
    profile['history'].append({
        'timestamp': datetime.now().isoformat(),
        'intent': intent,
        'message': message,
    })
    if len(profile['history']) > 50:
        profile['history'] = profile['history'][-50:]
    save_user_profile(profile)


def record_focus_session(minutes):
    profile = get_user_profile()
    profile.setdefault('focusSessions', [])
    profile['focusSessions'].append({
        'startedAt': datetime.now().isoformat(),
        'minutes': minutes,
    })
    if len(profile['focusSessions']) > 20:
        profile['focusSessions'] = profile['focusSessions'][-20:]
    save_user_profile(profile)


def get_productivity_snapshot():
    tasks = get_all_tasks()
    profile = get_user_profile()
    today = date.today()

    pending_tasks = [t for t in tasks if t.get('status') == 'pending']
    pending_count = len(pending_tasks)
    completed_count = profile.get('completedTasks', 0)

    overdue_count = 0
    due_today_count = 0
    due_soon_count = 0
    high_priority_count = 0
    procrastination_risk_count = 0
    weekly_completed_count = 0

    for task in pending_tasks:
        if (task.get('priority') or 'medium').lower() == 'high':
            high_priority_count += 1

        if int(task.get('postponedCount', 0) or 0) >= 3:
            procrastination_risk_count += 1

        due_date = _parse_iso_date(task.get('dueDate'))
        if not due_date:
            continue
        if due_date < today:
            overdue_count += 1
        elif due_date == today:
            due_today_count += 1
        elif due_date <= today + timedelta(days=2):
            due_soon_count += 1

    for task in tasks:
        completed_at = task.get('completedAt')
        if not completed_at:
            continue
        try:
            if datetime.fromisoformat(completed_at).date() >= today - timedelta(days=7):
                weekly_completed_count += 1
        except ValueError:
            continue

    total_known_tasks = pending_count + completed_count
    completion_rate = round((completed_count / total_known_tasks) * 100, 1) if total_known_tasks else 0.0
    productivity_score = max(0, min(100, int(completion_rate - overdue_count * 6 - procrastination_risk_count * 4 + weekly_completed_count * 2)))
    streak_days = _compute_streak_from_history(profile.get('history', []))

    return {
        'pendingCount': pending_count,
        'completedCount': completed_count,
        'completionRate': completion_rate,
        'productivityScore': productivity_score,
        'overdueCount': overdue_count,
        'dueTodayCount': due_today_count,
        'dueSoonCount': due_soon_count,
        'highPriorityCount': high_priority_count,
        'procrastinationRiskCount': procrastination_risk_count,
        'weeklyCompletedCount': weekly_completed_count,
        'streakDays': streak_days,
    }


_connect_mongo()