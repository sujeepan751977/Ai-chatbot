import re
import random
import json
from datetime import date, datetime, timedelta
from database import (
    add_task,
    complete_task_by_title,
    delete_task_by_title,
    get_all_tasks,
    get_productivity_snapshot,
    postpone_task_by_title,
    record_focus_session,
    log_user_activity,
    get_user_profile,
)
from llm import generate_llm_response
import os

class NLPEngine:
    def __init__(self):
        self.motivational_quotes = [
            "You can do it! Start with the smallest step.",
            "Take a deep breath and break the work into smaller chunks.",
            "Rome wasn't built in a day. Just do a little bit right now.",
            "Small progress is still progress!"
        ]
        # Simple in-memory conversation history (per process). Keeps recent user/assistant turns.
        self._history = []
        self._max_history = 8
    
    def process_message(self, message):
        msg_lower = message.lower()
        # record the incoming user turn in history
        self._append_history('user', message)

        intent, response, extra_data = self._classify_intent(msg_lower, message)
        
        # Log the activity to build some basic learning behavior
        log_user_activity(intent, msg_lower)
        
        # Determine if we should alter response based on learning
        response = self._apply_learning_adaptations(intent, response)
        # record assistant reply in history
        self._append_history('assistant', response)

        return {
            "intent": intent,
            "response": response,
            "data": extra_data
        }

    def _append_history(self, role, content):
        if not content:
            return
        self._history.append({"role": role, "content": content})
        # keep bounded history
        if len(self._history) > self._max_history:
            self._history = self._history[-self._max_history:]

    def _format_history_for_prompt(self):
        # Create a compact prompt from recent history for models that accept single-string prompts
        lines = []
        for turn in self._history[-self._max_history:]:
            prefix = "User" if turn['role'] == 'user' else 'Assistant'
            # keep each turn short
            content = turn['content']
            if isinstance(content, dict):
                content = str(content)
            lines.append(f"{prefix}: {content}")
        return "\n".join(lines)

    def _extract_json_object(self, text):
        if not text:
            return None
        text = text.strip()
        if text.startswith("```"):
            text = re.sub(r'^```(?:json)?\s*', '', text, flags=re.IGNORECASE)
            text = re.sub(r'\s*```$', '', text)
        start = text.find('{')
        end = text.rfind('}')
        if start == -1 or end == -1 or end <= start:
            return None
        try:
            return json.loads(text[start:end + 1])
        except Exception:
            return None

    def _llm_route_message(self, raw_msg, normalized_msg):
        history_prompt = self._format_history_for_prompt()
        context_block = history_prompt + "\n" if history_prompt else ""
        prompt = (
            f"{context_block}User: {raw_msg}\n\n"
            "Decide whether the assistant should answer normally or call a productivity tool. "
            "Return ONLY JSON in one of these forms:\n"
            "1) {\"type\":\"chat\",\"message\":\"your natural reply\"}\n"
            "2) {\"type\":\"tool\",\"action\":\"add_task|view_tasks|complete_task|delete_task|postpone_task|focus_mode|productivity_report|deadline_risk|decision|suggestion\","
            "\"title\":\"optional\",\"priority\":\"low|medium|high\",\"due_date\":\"YYYY-MM-DD\",\"due_at\":\"YYYY-MM-DDTHH:MM:SS\",\"minutes\":25,\"task_query\":\"optional\"}\n"
            "Use type=chat for ordinary conversation, explanations, and questions not needing a tool. "
            "Use type=tool when the user wants todo actions, reports, focus mode, or suggestions."
        )
        reply = generate_llm_response(prompt, system="You are a router for a productivity chatbot. Return JSON only.", max_tokens=220)
        route = self._extract_json_object(reply)
        if not isinstance(route, dict):
            return None
        route_type = str(route.get('type', '')).lower()
        if route_type not in {'chat', 'tool'}:
            return None
        if route_type == 'chat' and not route.get('message'):
            return None
        if route_type == 'tool' and not route.get('action'):
            return None
        return route

    def _execute_tool_route(self, route, raw_msg, normalized_msg):
        action = str(route.get('action', '')).lower()
        if action == 'add_task':
            task_title = route.get('title') or self._extract_task_title(raw_msg)
            if not task_title:
                return "unknown", "I can add that, but I need the task title. Try: 'Add todo: finish report tomorrow'.", {}
            priority = (route.get('priority') or self._extract_priority(normalized_msg) or 'medium').lower()
            due_date = route.get('due_date')
            due_at_text = route.get('due_at')
            due_at = None
            if due_at_text:
                try:
                    due_at = datetime.fromisoformat(due_at_text)
                except ValueError:
                    due_at = None
            if not due_date or not due_at:
                extracted_due_date, extracted_due_at = self._extract_due_datetime(normalized_msg)
                due_date = due_date or extracted_due_date
                due_at = due_at or extracted_due_at
            if due_at and not due_date:
                due_date = due_at.date().isoformat()
            deadline = self._deadline_label(due_date)
            breakdown_needed = self._should_breakdown_task(task_title, normalized_msg)
            subtasks = self._build_subtasks(task_title) if breakdown_needed else []
            estimated_minutes = self._estimate_minutes(task_title, subtasks)
            new_task = add_task(
                task_title,
                deadline=deadline,
                priority=priority,
                due_date=due_date,
                due_at=due_at.isoformat() if due_at else None,
                subtasks=subtasks,
                estimated_minutes=estimated_minutes,
            )
            response = f"Got it — I added '{task_title}'."
            if deadline:
                response += f" Due {deadline}."
            if due_at:
                hour = due_at.hour % 12 or 12
                minute = f"{due_at.minute:02d}"
                meridiem = 'am' if due_at.hour < 12 else 'pm'
                response += f" Time: {hour}:{minute} {meridiem}."
            if subtasks:
                response += "\nI broke it into smaller steps: " + "; ".join(subtasks)
            return "add_task", response, {"task": new_task}

        if action == 'view_tasks':
            tasks = get_all_tasks()
            pending = [t for t in tasks if t['status'] == 'pending']
            if not pending:
                return "view_tasks", "You have no pending tasks right now. Nice work.", {"tasks": tasks}
            ordered = sorted(pending, key=self._task_priority_sort_key)
            task_list_str = "\n".join([
                f"- {t['title']} ({(t.get('priority') or 'medium').upper()}{', due ' + self._format_task_due_label(t) if self._format_task_due_label(t) else ''}, ~{t.get('estimatedMinutes', 30)} min)"
                for t in ordered
            ])
            return "view_tasks", f"Here’s what you have pending:\n{task_list_str}", {"tasks": pending}

        if action == 'complete_task':
            task_title = route.get('task_query') or route.get('title') or self._extract_action_task_title(raw_msg, ["complete task", "complete todo", "mark done", "done task", "done todo"])
            if not task_title:
                return "complete_task", "Tell me which task to complete, for example: 'Complete todo: finish report'.", {}
            success, task = complete_task_by_title(task_title)
            if success:
                return "complete_task", f"Done — I marked '{task['title']}' as completed.", {"task": task}
            return "complete_task", f"I couldn't find a pending task matching '{task_title}'.", {}

        if action == 'delete_task':
            task_title = route.get('task_query') or route.get('title') or self._extract_action_task_title(raw_msg, ["delete task", "remove task", "delete todo", "remove todo"])
            if not task_title:
                return "delete_task", "Tell me which task to delete, for example: 'Delete todo: old draft'.", {}
            success, task = delete_task_by_title(task_title)
            if success:
                return "delete_task", f"Deleted '{task['title']}'.", {"task": task}
            return "delete_task", f"I couldn't find a task matching '{task_title}'.", {}

        if action == 'postpone_task':
            task_title = route.get('task_query') or route.get('title') or self._extract_action_task_title(raw_msg, ["postpone task", "delay task", "snooze task", "move task", "push back"])
            if not task_title:
                return "postpone_task", "Tell me which task to postpone, for example: 'Postpone task: finish report'.", {}
            success, task = postpone_task_by_title(task_title)
            if success:
                return "postpone_task", f"Okay — I postponed '{task['title']}' to {task.get('deadline') or task.get('dueDate') or 'later'}.", {"task": task}
            return "postpone_task", f"I couldn't find a pending task matching '{task_title}'.", {}

        if action == 'focus_mode':
            minutes = int(route.get('minutes') or self._extract_minutes_available(normalized_msg) or 25)
            record_focus_session(minutes)
            return "focus_mode", self._build_focus_response(minutes), {"minutes": minutes}

        if action == 'productivity_report':
            summary, snapshot = self._build_productivity_report('daily')
            return "productivity_report", summary, {"report": snapshot, "window": 'daily'}

        if action == 'deadline_risk':
            summary, risk_data = self._build_deadline_risk_response()
            return "deadline_risk", summary, risk_data

        if action == 'decision':
            return self._build_decision_response(raw_msg)

        if action == 'suggestion':
            tasks = get_all_tasks()
            pending = [t for t in tasks if t['status'] == 'pending']
            if pending:
                suggested = self._choose_suggested_task(pending)
                focus_note = "high priority"
                if suggested.get('deadline'):
                    focus_note += f", due {suggested['deadline']}"
                time_hint = self._time_of_day_hint()
                return "suggestion", f"{time_hint} I suggest you start with '{suggested['title']}' ({focus_note}).", {"task": suggested}
            return "suggestion", "You have no tasks to suggest right now.", {}

        return None
        
    def _classify_intent(self, msg_lower, raw_msg):
        raw_msg = raw_msg.strip()
        normalized_msg = msg_lower.replace('to-do', 'todo')

        # LLM-first routing: let the model decide whether to chat or use a tool.
        llm_route = self._llm_route_message(raw_msg, normalized_msg)
        if llm_route:
            route_result = self._execute_tool_route(llm_route, raw_msg, normalized_msg)
            if route_result:
                return route_result
            if llm_route.get('type') == 'chat' and llm_route.get('message'):
                return "chat", str(llm_route['message']).strip(), {}

        add_request = self._is_add_request(normalized_msg)
        # Ask the LLM for an intent hint when available (hybrid intent classification)
        llm_hint = None
        try:
            # ask LLM to return one of the intent tokens below, only the token
            llm_hint = self._llm_suggest_intent(raw_msg)
        except Exception:
            llm_hint = None

        # 0. Greeting / Help Intent
        if normalized_msg in {"hi", "hello", "hey", "yo"} or re.search(r'\b(hi|hello|hey)\b', normalized_msg):
            return "greeting", "Hi! I can add todos, show your list, complete or delete items, start focus sessions, and give productivity reports.", {}
        if "help" in normalized_msg or "what can you do" in normalized_msg:
            return (
                "help",
                "Try: 'Add todo: Finish report tomorrow high priority', 'Show my todo list', 'Complete todo: Finish report', 'Delete todo: Old draft', 'Daily report', 'Start focus mode for 25 minutes', or 'I have 30 minutes'.",
                {},
            )

        # 0.1 Productivity Report Intent
        report_phrases = ["daily report", "weekly report", "productivity report", "status report", "show report", "show summary", "progress summary", "my progress"]
        if any(phrase in normalized_msg for phrase in report_phrases):
            window = "weekly" if "week" in normalized_msg else "daily"
            summary, snapshot = self._build_productivity_report(window)
            return "productivity_report", summary, {"report": snapshot, "window": window}

        # 0.2 Deadline Risk Detection
        if any(phrase in normalized_msg for phrase in ["deadline risk", "due soon", "urgent task", "at risk", "overdue"]):
            summary, risk_data = self._build_deadline_risk_response()
            return "deadline_risk", summary, risk_data

        # 1. Add Task Intent
        if add_request or llm_hint == 'add_task':
            task_title = self._extract_task_title(raw_msg)
            if task_title:
                priority = self._extract_priority(normalized_msg)
                due_date, due_at = self._extract_due_datetime(normalized_msg)
                if due_at and not due_date:
                    due_date = due_at.date().isoformat()
                deadline = self._deadline_label(due_date)
                breakdown_needed = self._should_breakdown_task(task_title, normalized_msg)
                subtasks = self._build_subtasks(task_title) if breakdown_needed else []
                estimated_minutes = self._estimate_minutes(task_title, subtasks)
                new_task = add_task(
                    task_title,
                    deadline=deadline,
                    priority=priority,
                    due_date=due_date,
                    due_at=due_at.isoformat() if due_at else None,
                    subtasks=subtasks,
                    estimated_minutes=estimated_minutes,
                )
                response = f"Task added: '{task_title}' (priority: {priority}, ~{estimated_minutes} min)"
                if deadline:
                    response += f" due {deadline}"
                if due_at:
                    hour = due_at.hour % 12 or 12
                    minute = f"{due_at.minute:02d}"
                    meridiem = 'am' if due_at.hour < 12 else 'pm'
                    response += f" at {hour}:{minute} {meridiem}"
                if subtasks:
                    response += "\nI also broke it into smaller steps:\n" + "\n".join([f"- {item}" for item in subtasks])
                return "add_task", response, {"task": new_task}
            else:
                return "unknown", "I see you want to add a task, but I couldn't catch what it is. Try 'Add todo: [your task]'.", {}

        # 2. Complete Task Intent
        if ("complete task" in normalized_msg or "complete todo" in normalized_msg or "mark done" in normalized_msg or "done task" in normalized_msg or "done todo" in normalized_msg) or llm_hint == 'complete_task':
            task_title = self._extract_action_task_title(raw_msg, ["complete task", "complete todo", "mark done", "done task", "done todo"])
            if not task_title:
                return "complete_task", "Tell me which task to complete, e.g. 'Complete task: Finish report'.", {}

            success, task = complete_task_by_title(task_title)
            if success:
                return "complete_task", f"Nice work. Marked as completed: '{task['title']}'.", {"task": task}
            return "complete_task", f"I couldn't find a pending task matching '{task_title}'.", {}

        # 3. Delete Task Intent
        if ("delete task" in normalized_msg or "remove task" in normalized_msg or "delete todo" in normalized_msg or "remove todo" in normalized_msg) or llm_hint == 'delete_task':
            task_title = self._extract_action_task_title(raw_msg, ["delete task", "remove task", "delete todo", "remove todo"])
            if not task_title:
                return "delete_task", "Tell me which task to delete, e.g. 'Delete task: Old draft'.", {}

            success, task = delete_task_by_title(task_title)
            if success:
                return "delete_task", f"Deleted task: '{task['title']}'.", {"task": task}
            return "delete_task", f"I couldn't find a task matching '{task_title}'.", {}

        # 3.5 Postpone / Snooze Task Intent
        if any(phrase in normalized_msg for phrase in ["postpone task", "delay task", "snooze task", "move task", "push back"]) or llm_hint == 'postpone_task':
            task_title = self._extract_action_task_title(raw_msg, ["postpone task", "delay task", "snooze task", "move task", "push back"])
            if not task_title:
                return "postpone_task", "Tell me which task to postpone, e.g. 'Postpone task: Finish report'.", {}

            success, task = postpone_task_by_title(task_title)
            if success:
                warning = ""
                if int(task.get('postponedCount', 0)) >= 3:
                    warning = "\nYou have postponed this task 3+ times. Start with a 5-minute version to break the delay cycle."
                return "postpone_task", f"Okay, I postponed '{task['title']}' to {task.get('deadline') or task.get('dueDate') or 'later'}.{warning}", {"task": task}
            return "postpone_task", f"I couldn't find a pending task matching '{task_title}'.", {}

        # 3.6 Focus Mode Intent
        if any(phrase in normalized_msg for phrase in ["focus mode", "pomodoro", "start focus", "focus session", "deep work"]) or llm_hint == 'focus_mode':
            minutes = self._extract_minutes_available(normalized_msg) or 25
            record_focus_session(minutes)
            return "focus_mode", self._build_focus_response(minutes), {"minutes": minutes}
                
        # 4. View Tasks Intent
        elif ("my tasks" in normalized_msg or "show tasks" in normalized_msg or "my todo" in normalized_msg or "todo list" in normalized_msg or "show todo" in normalized_msg or "what should i do" in normalized_msg or (("today" in normalized_msg) and ("task" in normalized_msg or "todo" in normalized_msg))) or llm_hint == 'view_tasks':
            tasks = get_all_tasks()
            pending = [t for t in tasks if t['status'] == 'pending']
            if not pending:
                return "view_tasks", "You have no pending tasks! Great job.", {"tasks": tasks}

            ordered = sorted(pending, key=self._task_priority_sort_key)
            task_list_str = "\n".join([
                f"- {t['title']} ({(t.get('priority') or 'medium').upper()}{', due ' + self._format_task_due_label(t) if self._format_task_due_label(t) else ''}, ~{t.get('estimatedMinutes', 30)} min)"
                for t in ordered
            ])
            return "view_tasks", f"Here are your pending tasks:\n{task_list_str}", {"tasks": pending}

        # 4.1 Time Optimization / Micro-Time Usage
        minutes_available = self._extract_minutes_available(normalized_msg)
        if minutes_available:
            tasks = get_all_tasks()
            pending = [t for t in tasks if t['status'] == 'pending']
            if pending:
                quick_task = self._choose_quick_task(pending, minutes_available)
                if quick_task:
                    return "time_optimization", self._build_time_optimization_response(minutes_available, quick_task), {"task": quick_task, "minutes": minutes_available}
            return "time_optimization", f"You have {minutes_available} minutes. Use it to review notes, clear one inbox item, or plan tomorrow.", {"minutes": minutes_available}

        # 4.2 Decision Assistant
        if re.search(r'\bshould i\b.*\bor\b', normalized_msg) or "choose between" in normalized_msg or llm_hint == 'decision':
            return self._build_decision_response(raw_msg)
            
        # 5. Emotion / Motivation Intent
        elif any(word in normalized_msg for word in ["lazy", "tired", "exhausted", "stress", "stressed", "overwhelmed", "anxious"]) or llm_hint == 'motivation':
            return "motivation", self._build_emotion_response(normalized_msg), {}
            
        # 6. Suggestion Intent
        elif "suggest" in normalized_msg or "recommend" in normalized_msg or "help me start" in normalized_msg or llm_hint == 'suggestion':
            tasks = get_all_tasks()
            pending = [t for t in tasks if t['status'] == 'pending']
            if pending:
                suggested = self._choose_suggested_task(pending)
                focus_note = "high priority"
                if suggested.get('deadline'):
                    focus_note += f", due {suggested['deadline']}"
                time_hint = self._time_of_day_hint()
                return "suggestion", f"{time_hint} I suggest you start with: '{suggested['title']}' ({focus_note}). Breaking it down into 10-minute chunks will make it easier!", {"task": suggested}
            else:
                return "suggestion", "You have no tasks to suggest! Maybe take a break?", {}

        # Default fallback: try LLM if available, otherwise a short guidance message
        # Use recent conversation history for context when calling the LLM
        history_prompt = self._format_history_for_prompt()
        if history_prompt:
            prompt = history_prompt + "\nUser: " + raw_msg + "\n\nYou are a helpful productivity assistant specialized in todos. Provide a concise reply or suggest how the user might phrase their request to add/view/complete tasks. If it's clearly a task, suggest intent and example phrasing. Keep response under 60 words."
        else:
            prompt = f"User: {raw_msg}\n\nYou are a helpful productivity assistant specialized in todos. Provide a concise reply or suggest how the user might phrase their request to add/view/complete tasks. If it's clearly a task, suggest intent and example phrasing. Keep response under 60 words."

        llm_reply = generate_llm_response(prompt, system="You are a concise productivity assistant.")
        if llm_reply:
            return "llm_fallback", llm_reply, {}

        return "unknown", "I'm not sure I understand. Try 'Add todo: ...', 'Show my todo list', 'Complete todo: ...', 'Delete todo: ...', or 'help'.", {}

    def _extract_task_title(self, message):
        # Try finding 'Add task:' or similar
        match = re.search(r'(?:add task|add todo|remind me to)[:\s]*(.*)', message, re.IGNORECASE)
        if match:
            # clean up
            title = match.group(1).strip()
            # remove common task metadata words from title
            title = re.sub(r'\b(today|tomorrow|high priority|low priority|medium priority|priority high|priority low|priority medium)\b', '', title, flags=re.IGNORECASE).strip()
            title = re.sub(r'\b(next\s+)?(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b', '', title, flags=re.IGNORECASE).strip()
            title = re.sub(r'\bon\s+\d{4}-\d{2}-\d{2}\b', '', title, flags=re.IGNORECASE).strip()
            title = re.sub(r'\bin\s+\d+\s+days?\b', '', title, flags=re.IGNORECASE).strip()
            title = re.sub(r'\bat\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?\b', '', title, flags=re.IGNORECASE).strip()
            title = re.sub(r'\bon\s+\d{4}-\d{2}-\d{2}\b', '', title, flags=re.IGNORECASE).strip()
            title = re.sub(r'\s{2,}', ' ', title)
            if title:
                return title
        return None

    def _is_add_request(self, normalized_msg):
        if "remind me to" in normalized_msg:
            return True
        if normalized_msg.startswith("add "):
            return True
        return any(phrase in normalized_msg for phrase in ["add task", "add todo", "create task", "create todo", "schedule task", "schedule todo"])

    def _llm_suggest_intent(self, raw_msg):
        """Ask the LLM to suggest a single intent token. Returns None on failure.

        Allowed tokens: add_task, view_tasks, complete_task, delete_task, postpone_task,
        focus_mode, productivity_report, decision, motivation, suggestion, unknown
        """
        if not raw_msg:
            return None
        prompt = (
            "Classify the user's intent into a single token from the list: "
            "add_task, view_tasks, complete_task, delete_task, postpone_task, focus_mode, "
            "productivity_report, decision, motivation, suggestion, unknown. "
            "Answer with exactly one token only (no punctuation).\nUser message: '" + raw_msg + "'"
        )
        reply = generate_llm_response(prompt, system="You are a terse classifier. Reply with one token.", max_tokens=3)
        if not reply:
            return None
        token = reply.strip().split()[0].lower()
        # sanitize token
        allowed = {"add_task","view_tasks","complete_task","delete_task","postpone_task","focus_mode","productivity_report","decision","motivation","suggestion","unknown"}
        return token if token in allowed else None

    def _extract_action_task_title(self, message, prefixes):
        pattern = r'(?:' + '|'.join(re.escape(prefix) for prefix in prefixes) + r')[:\s]*(.*)'
        match = re.search(pattern, message, re.IGNORECASE)
        if match:
            title = match.group(1).strip().strip(".'\"")
            return title if title else None
        return None

    def _choose_suggested_task(self, pending_tasks):
        ordered = sorted(pending_tasks, key=self._task_priority_sort_key)
        return ordered[0]

    def _extract_priority(self, msg_lower):
        if any(keyword in msg_lower for keyword in ["high priority", "urgent", "asap", "critical"]):
            return "high"
        if "low priority" in msg_lower:
            return "low"
        return "medium"

    def _extract_due_date(self, msg_lower):
        today = date.today()
        if "today" in msg_lower:
            return today.isoformat()
        if "tomorrow" in msg_lower:
            return (today + timedelta(days=1)).isoformat()

        date_match = re.search(r'\b(\d{4}-\d{2}-\d{2})\b', msg_lower)
        if date_match:
            try:
                return datetime.strptime(date_match.group(1), '%Y-%m-%d').date().isoformat()
            except ValueError:
                return None
        return None

    def _extract_due_datetime(self, msg_lower):
        due_date = self._extract_due_date(msg_lower)
        parsed_relative = self._extract_relative_day(msg_lower)
        parsed_time = self._extract_time_component(msg_lower)

        if not due_date and parsed_relative:
            due_date = parsed_relative.date().isoformat()

        if not due_date and not parsed_time:
            if parsed_relative:
                due_date = parsed_relative.date().isoformat()

        if due_date and parsed_time:
            due_date_obj = datetime.strptime(due_date, '%Y-%m-%d').date()
            due_at = datetime.combine(due_date_obj, parsed_time)
            return due_date, due_at

        if due_date:
            return due_date, None

        if parsed_time:
            return None, datetime.combine(date.today(), parsed_time)

        return None, None

    def _extract_relative_day(self, msg_lower):
        today = date.today()
        day_names = {
            'monday': 0,
            'tuesday': 1,
            'wednesday': 2,
            'thursday': 3,
            'friday': 4,
            'saturday': 5,
            'sunday': 6,
        }

        if 'today' in msg_lower:
            return datetime.combine(today, datetime.min.time())
        if 'tomorrow' in msg_lower:
            return datetime.combine(today + timedelta(days=1), datetime.min.time())

        weekday_match = re.search(r'\b(next\s+)?(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b', msg_lower)
        if weekday_match:
            weekday_name = weekday_match.group(2)
            target_weekday = day_names[weekday_name]
            days_ahead = (target_weekday - today.weekday() + 7) % 7
            if days_ahead == 0 or weekday_match.group(1):
                days_ahead = days_ahead or 7
            return datetime.combine(today + timedelta(days=days_ahead), datetime.min.time())

        relative_match = re.search(r'\bin\s+(\d+)\s+days?\b', msg_lower)
        if relative_match:
            return datetime.combine(today + timedelta(days=int(relative_match.group(1))), datetime.min.time())

        return None

    def _extract_time_component(self, msg_lower):
        time_match = re.search(r'\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b', msg_lower)
        if time_match:
            hour = int(time_match.group(1))
            minute = int(time_match.group(2) or 0)
            meridiem = time_match.group(3)
            if hour == 12:
                hour = 0
            if meridiem == 'pm':
                hour += 12
            return datetime.strptime(f'{hour:02d}:{minute:02d}', '%H:%M').time()

        military_match = re.search(r'\b([01]?\d|2[0-3]):([0-5]\d)\b', msg_lower)
        if military_match:
            return datetime.strptime(f"{int(military_match.group(1)):02d}:{military_match.group(2)}", '%H:%M').time()

        hour_match = re.search(r'\b(?:at\s+)?(\d{1,2})\b', msg_lower)
        if hour_match and 'hour' not in msg_lower:
            hour = int(hour_match.group(1))
            if 0 <= hour <= 23:
                return datetime.strptime(f'{hour:02d}:00', '%H:%M').time()

        return None

    def _deadline_label(self, due_date_iso):
        if not due_date_iso:
            return None
        due_date = datetime.strptime(due_date_iso, '%Y-%m-%d').date()
        today = date.today()
        if due_date == today:
            return 'today'
        if due_date == today + timedelta(days=1):
            return 'tomorrow'
        return due_date_iso

    def _task_priority_sort_key(self, task):
        priority_order = {'high': 0, 'medium': 1, 'low': 2}
        priority_rank = priority_order.get((task.get('priority') or 'medium').lower(), 1)

        due_rank = 3
        due_date_raw = task.get('dueDate')
        if due_date_raw:
            try:
                due_date = datetime.strptime(due_date_raw, '%Y-%m-%d').date()
                today = date.today()
                if due_date < today:
                    due_rank = 0
                elif due_date == today:
                    due_rank = 1
                elif due_date == today + timedelta(days=1):
                    due_rank = 2
            except ValueError:
                due_rank = 3

        created_at = task.get('createdAt', '')
        estimated_minutes = int(task.get('estimatedMinutes', 30) or 30)
        postponed_count = int(task.get('postponedCount', 0) or 0)
        return (due_rank, priority_rank, postponed_count, estimated_minutes, created_at)

    def _format_task_due_label(self, task):
        due_at = task.get('dueAt')
        if due_at:
            try:
                parsed = datetime.fromisoformat(due_at)
                hour = parsed.hour % 12 or 12
                minute = f"{parsed.minute:02d}"
                meridiem = 'am' if parsed.hour < 12 else 'pm'
                return f"{parsed.strftime('%a')} {parsed.strftime('%b')} {parsed.day} at {hour}:{minute} {meridiem}"
            except ValueError:
                return due_at
        if task.get('deadline'):
            return str(task['deadline'])
        if task.get('dueDate'):
            return str(task['dueDate'])
        return None

    def _build_productivity_report(self, window):
        snapshot = get_productivity_snapshot()
        lines = [
            f"{window.title()} Productivity Report:",
            f"- Pending tasks: {snapshot['pendingCount']}",
            f"- Completed tasks: {snapshot['completedCount']}",
            f"- Completion rate: {snapshot['completionRate']}%",
            f"- Productivity score: {snapshot['productivityScore']}%",
            f"- Due today: {snapshot['dueTodayCount']}",
            f"- Due soon: {snapshot['dueSoonCount']}",
            f"- Overdue: {snapshot['overdueCount']}",
            f"- High priority pending: {snapshot['highPriorityCount']}",
            f"- Streak: {snapshot['streakDays']} day(s)",
        ]

        if snapshot['overdueCount']:
            lines.append("Action: clear one overdue task now and postpone the rest only if necessary.")
        if snapshot['dueSoonCount']:
            lines.append("Action: reserve the next focus block for a due-soon task.")
        if snapshot['procrastinationRiskCount']:
            lines.append("Action: one or more tasks have been postponed repeatedly. Start with a 5-minute step.")

        return "\n".join(lines), snapshot

    def _build_deadline_risk_response(self):
        tasks = get_all_tasks()
        pending = [task for task in tasks if task['status'] == 'pending']
        today = date.today()
        risky = []

        for task in pending:
            due_date = task.get('dueDate')
            if not due_date:
                continue
            try:
                parsed = datetime.strptime(due_date, '%Y-%m-%d').date()
            except ValueError:
                continue
            if parsed <= today + timedelta(days=1):
                risky.append(task)

        if not risky:
            return "No task is currently at deadline risk.", {"riskyTasks": []}

        risky.sort(key=self._task_priority_sort_key)
        lines = ["Deadline risk detected:"]
        for task in risky:
            lines.append(f"- {task['title']} is due {task.get('deadline') or task.get('dueDate')} and is still pending.")
        lines.append("Action plan: finish the highest priority one now, break the next into a 5-minute start, and postpone only after progress.")
        return "\n".join(lines), {"riskyTasks": risky}

    def _should_breakdown_task(self, title, message):
        trigger_words = ['break down', 'breakdown', 'split', 'large task', 'big task', 'complex', 'build', 'create', 'design', 'develop', 'website', 'project', 'app']
        return any(word in message for word in ['break down', 'split']) or any(word in title.lower() for word in trigger_words)

    def _build_subtasks(self, title):
        title_lower = title.lower()
        if 'website' in title_lower:
            return ['Design the page structure', 'Set up the frontend', 'Connect backend APIs', 'Test the full flow']
        if 'app' in title_lower or 'project' in title_lower:
            return ['Define requirements', 'Set up the core structure', 'Implement the main feature', 'Test and polish']
        if 'report' in title_lower:
            return ['Collect the required information', 'Draft the outline', 'Write the main content', 'Review and submit']
        if 'study' in title_lower or 'exam' in title_lower:
            return ['Review the syllabus', 'Cover the hardest topic first', 'Do a short practice set', 'Summarize key points']
        return ['Clarify the goal', 'Work on the first small step', 'Review progress', 'Finish and submit']

    def _estimate_minutes(self, title, subtasks=None):
        if subtasks:
            return max(20, min(180, 20 * len(subtasks)))
        title_lower = title.lower()
        if any(word in title_lower for word in ['build', 'develop', 'create', 'launch', 'design', 'project', 'website', 'app']):
            return 90
        if any(word in title_lower for word in ['email', 'reply', 'review', 'check', 'update']):
            return 15
        return 30

    def _extract_minutes_available(self, message):
        match = re.search(r'\b(\d{1,3})\s*(?:minutes|min|minute)\b', message)
        if match:
            return int(match.group(1))
        if 'half hour' in message:
            return 30
        if 'hour' in message:
            return 60
        return None

    def _choose_quick_task(self, tasks, minutes_available):
        candidates = [task for task in tasks if int(task.get('estimatedMinutes', 30) or 30) <= minutes_available]
        if not candidates:
            return None
        ordered = sorted(candidates, key=self._task_priority_sort_key)
        return ordered[0]

    def _build_time_optimization_response(self, minutes_available, task):
        estimate = int(task.get('estimatedMinutes', 30) or 30)
        return (
            f"You have {minutes_available} minutes, so use it on '{task['title']}' (~{estimate} min).\n"
            "Start with one small step, keep distractions off, and stop when the timer ends."
        )

    def _time_of_day_hint(self):
        hour = datetime.now().hour
        if hour < 11:
            return "Morning mode: go for an important task while your energy is high."
        if hour < 17:
            return "Afternoon mode: finish one medium task and clear a blocker."
        return "Evening mode: pick a lighter task or review work you already started."

    def _build_focus_response(self, minutes):
        return (
            f"Focus mode started for {minutes} minutes.\n"
            "Turn off notifications, pick one task, and work until the timer ends.\n"
            "I’ll treat this as a productivity session and suggest a short recovery break afterward."
        )

    def _build_emotion_response(self, normalized_msg):
        if any(word in normalized_msg for word in ['stress', 'stressed', 'overwhelmed', 'anxious']):
            return f"I hear the pressure. {random.choice(self.motivational_quotes)} Try a lighter step first and breathe for 60 seconds."
        if any(word in normalized_msg for word in ['tired', 'exhausted']):
            return f"You sound tired. {random.choice(self.motivational_quotes)} Choose a small, low-energy task or take a short reset break."
        return f"I understand. {random.choice(self.motivational_quotes)} Start with the smallest possible next step."

    def _build_decision_response(self, raw_msg):
        match = re.search(r'should i\s+(.+?)\s+or\s+(.+)', raw_msg, re.IGNORECASE)
        if not match:
            return "decision", "I can help decide. Ask: 'Should I study or work on project?'.", {}

        option_a = match.group(1).strip().strip('?.')
        option_b = match.group(2).strip().strip('?.')
        tasks = get_all_tasks()
        pending = [task for task in tasks if task['status'] == 'pending']

        matched_a = self._find_best_task_match(option_a, pending)
        matched_b = self._find_best_task_match(option_b, pending)

        if matched_a and matched_b:
            chosen = self._choose_suggested_task([matched_a, matched_b])
            other = matched_b if chosen is matched_a else matched_a
            return (
                "decision",
                f"I’d do '{chosen['title']}' first because it is more urgent and better aligned with your current workload than '{other['title']}'.",
                {"choice": chosen, "alternative": other},
            )

        if matched_a:
            return "decision", f"I’d choose '{option_a}' first because it matches a pending task and can move your workload forward now.", {"choice": matched_a}
        if matched_b:
            return "decision", f"I’d choose '{option_b}' first because it matches a pending task and looks more actionable right now.", {"choice": matched_b}

        preferred = option_a if self._is_task_likely_harder(option_a) else option_b
        return "decision", f"I’d start with '{preferred}' because it looks like the more important or deeper-work option. Do the harder one while your energy is fresh.", {}

    def _find_best_task_match(self, text, pending_tasks):
        text_lower = text.lower()
        for task in pending_tasks:
            task_title = task.get('title', '').lower()
            if text_lower in task_title or task_title in text_lower:
                return task
        return None

    def _is_task_likely_harder(self, text):
        text_lower = text.lower()
        return any(word in text_lower for word in ['study', 'project', 'build', 'develop', 'design', 'write', 'prepare'])

    def _apply_learning_adaptations(self, intent, current_response):
        profile = get_user_profile()
        history = profile.get('history', [])
        
        # Simple learning: If user is repeatedly tired/lazy lately, adapt suggestions
        recent_history = history[-5:]
        tired_count = sum(1 for h in recent_history if h['intent'] == 'motivation')
        
        if intent in {'suggestion', 'time_optimization', 'focus_mode'} and tired_count >= 2:
            current_response += "\n\n(Coach Note: You've seemed tired recently. Keep today's plan lighter and focus on one short win.)"
            
        return current_response

engine = NLPEngine()
