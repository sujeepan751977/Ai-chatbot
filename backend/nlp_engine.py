import re
import random
from database import add_task, get_all_tasks, log_user_activity, get_user_profile

class NLPEngine:
    def __init__(self):
        self.motivational_quotes = [
            "You can do it! Start with the smallest step.",
            "Take a deep breath and break the work into smaller chunks.",
            "Rome wasn't built in a day. Just do a little bit right now.",
            "Small progress is still progress!"
        ]
    
    def process_message(self, message):
        msg_lower = message.lower()
        
        intent, response, extra_data = self._classify_intent(msg_lower, message)
        
        # Log the activity to build some basic learning behavior
        log_user_activity(intent, msg_lower)
        
        # Determine if we should alter response based on learning
        response = self._apply_learning_adaptations(intent, response)
        
        return {
            "intent": intent,
            "response": response,
            "data": extra_data
        }
        
    def _classify_intent(self, msg_lower, raw_msg):
        # 1. Add Task Intent
        if "add task" in msg_lower or "remind me to" in msg_lower:
            task_title = self._extract_task_title(raw_msg)
            if task_title:
                deadline = "tomorrow" if "tomorrow" in msg_lower else ("today" if "today" in msg_lower else None)
                new_task = add_task(task_title, deadline)
                return "add_task", f"Task added successfully: '{task_title}'", {"task": new_task}
            else:
                return "unknown", "I see you want to add a task, but I couldn't catch what it is. Try 'Add task: [your task]'.", {}
                
        # 2. View Tasks Intent
        elif "my tasks" in msg_lower or "what should i do" in msg_lower or "today" in msg_lower and "task" in msg_lower:
            tasks = get_all_tasks()
            pending = [t for t in tasks if t['status'] == 'pending']
            if not pending:
                return "view_tasks", "You have no pending tasks! Great job.", {"tasks": tasks}
            
            task_list_str = "\n".join([f"- {t['title']}" for t in pending])
            return "view_tasks", f"Here are your pending tasks:\n{task_list_str}", {"tasks": pending}
            
        # 3. Emotion / Motivation Intent
        elif "lazy" in msg_lower or "tired" in msg_lower or "exhausted" in msg_lower or "stress" in msg_lower:
            return "motivation", f"I understand you're feeling that way. {random.choice(self.motivational_quotes)} Maybe start with a very small, easy task?", {}
            
        # 4. Suggestion Intent
        elif "suggest" in msg_lower or "recommend" in msg_lower or "help me start" in msg_lower:
            tasks = get_all_tasks()
            pending = [t for t in tasks if t['status'] == 'pending']
            if pending:
                return "suggestion", f"I suggest you start with: '{pending[0]['title']}'. Breaking it down into 10-minute chunks will make it easier!", {}
            else:
                return "suggestion", "You have no tasks to suggest! Maybe take a break?", {}

        # Default fallback
        return "unknown", "I'm not sure I understand. You can ask me to 'Add a task', 'View my tasks', or tell me how you are feeling.", {}

    def _extract_task_title(self, message):
        # Try finding 'Add task:' or similar
        match = re.search(r'(?:add task|remind me to)[:\s]*(.*)', message, re.IGNORECASE)
        if match:
            # clean up
            title = match.group(1).strip()
            # remove some common time words from title
            title = re.sub(r'\b(today|tomorrow)\b', '', title, flags=re.IGNORECASE).strip()
            if title:
                return title
        return None

    def _apply_learning_adaptations(self, intent, current_response):
        profile = get_user_profile()
        history = profile.get('history', [])
        
        # Simple learning: If user is repeatedly tired/lazy lately, adapt suggestions
        recent_history = history[-5:]
        tired_count = sum(1 for h in recent_history if h['intent'] == 'motivation')
        
        if intent == 'suggestion' and tired_count >= 2:
            current_response += "\n\n(Coach Note: I noticed you've been feeling tired lately. Don't push yourself too hard today!)"
            
        return current_response

engine = NLPEngine()
