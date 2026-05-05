from flask import Flask, request, jsonify
from flask_cors import CORS
from database import get_all_tasks, add_task, complete_task, delete_task, get_user_profile, get_productivity_snapshot
from nlp_engine import engine

app = Flask(__name__)
CORS(app)

@app.route('/api/chat', methods=['POST'])
def chat():
    data = request.json
    user_message = data.get('message', '')
    
    if not user_message:
        return jsonify({"error": "No message provided"}), 400
        
    result = engine.process_message(user_message)
    
    return jsonify({
        "reply": result['response'],
        "intent": result['intent'],
        "data": result['data']
    })

@app.route('/api/tasks', methods=['GET', 'POST'])
def handle_tasks():
    if request.method == 'GET':
        return jsonify(get_all_tasks())
    
    if request.method == 'POST':
        data = request.json
        title = data.get('title')
        deadline = data.get('deadline')
        priority = data.get('priority', 'medium')
        due_date = data.get('dueDate') or data.get('due_date')
        due_at = data.get('dueAt') or data.get('due_at')
        subtasks = data.get('subtasks', [])
        estimated_minutes = data.get('estimatedMinutes')
        if not title:
            return jsonify({"error": "Title required"}), 400
        task = add_task(title, deadline, priority=priority, due_date=due_date, due_at=due_at, subtasks=subtasks, estimated_minutes=estimated_minutes)
        return jsonify(task), 201

@app.route('/api/tasks/<task_id>', methods=['PATCH', 'DELETE'])
def update_task(task_id):
    if request.method == 'PATCH':
        success = complete_task(task_id)
        return jsonify({"success": success})
    
    if request.method == 'DELETE':
        success = delete_task(task_id)
        return jsonify({"success": success})

@app.route('/api/profile', methods=['GET'])
def get_profile():
    return jsonify(get_user_profile())

@app.route('/api/insights', methods=['GET'])
def get_insights():
    return jsonify(get_productivity_snapshot())

if __name__ == '__main__':
    app.run(debug=True, port=5000, use_reloader=False)
