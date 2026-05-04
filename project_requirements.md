# Smart Productivity Coach - Project Requirements

## 🎯 Objective
The system acts as an intelligent assistant that helps users manage tasks, optimize their daily schedule, and improve productivity through personalized recommendations and smart decision-making.

---

## ⚙️ Tech Stack
- **Frontend:** React.js, CSS (Tailwind), Axios
- **Backend:** Python Flask, Flask-CORS
- **Database:** JSON Storage (Simple knowledge base)
- **AI / NLP:** Rule-based NLP (keyword detection + intent classification) with basic learning capability.

---

## 🏗️ System Architecture (3-Tier)
1. **Presentation Layer (Frontend):** React-based chat interface with chat bubbles and interactive task board.
2. **Inference Engine (Backend):** Flask-based logic to detect intents (add_task, view_tasks, suggestion, motivation).
3. **Knowledge Base:** JSON files storing Tasks, User behavior, and Chat history.

---

## 🧠 Core Features to Develop
- **Task Management:** Add (via NLP), View, Complete, and Delete tasks.
- **Smart Suggestions:** Recommendation system based on urgency and user state.
- **NLP Interaction:** Handling inputs like "Add task: Finish report tomorrow" or "I feel tired".
- **Productivity Tracking:** Visual analytics of completed vs pending tasks.
- **Learning Capability:** Adapting coach responses based on user activity patterns.

---

## 💬 Core Interaction Logic
- **Intent Detection:** mapping user text to backend actions.
- **Motivational Support:** detecting emotions (stress, tiredness) and responding with randomized human-like advice.
- **Task Extraction:** Parsing task titles and deadlines directly from user sentences.
