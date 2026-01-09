from flask import Flask, render_template, request, redirect, url_for, session
from models.models import init_db, register_user, validate_user
import os
import sqlite3
from models.models import get_questions_by_quiz
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = 'your_secret_key'

# Initialize database

init_db()

UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

@app.route('/')
def home():
    return redirect('/login')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        role = request.form['role']
        success = register_user(email, password, role)
        if success:
            return redirect('/login')
        else:
            return "User already exists"
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        user = validate_user(email, password)
        if user:
            session['user_id'] = user['id']
            session['email'] = user['email']
            session['role'] = user['role']
            if user['role'] == 'instructor':
                return redirect('/instructor_dashboard')
            elif user['role'] == 'student':
                return redirect('/student_dashboard')
            elif user['role'] == 'admin':
                return redirect('/admin/dashboard')
        else:
            return "Invalid credentials"
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()  # Clears all session data
    return redirect('/login')  # Redirect to login page

@app.route('/instructor_dashboard')
def instructor_dashboard():
    if 'user_id' not in session or session.get('role') != 'instructor':
        return redirect('/login')

    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    instructor_id = session.get('user_id')
    if not instructor_id:
        return redirect('/login')

    # Get all quizzes by the instructor
    cur.execute("SELECT * FROM quizzes WHERE instructor_id = ?", (instructor_id,))
    quizzes = cur.fetchall()

    # Prepare dictionaries for counts
    question_counts = {}
    student_counts = {}
    finished_counts = {}
    not_submitted_counts = {}

    for quiz in quizzes:
        quiz_id = quiz['id']

    # Unique students who attended (at least one submission)
        cur.execute("SELECT DISTINCT student_id FROM submissions WHERE quiz_id = ?", (quiz_id,))
        participated_students = set(row[0] for row in cur.fetchall())
        student_counts[quiz_id] = len(participated_students)

    # Unique students who finished (in taken_quizzes)
        cur.execute("SELECT DISTINCT user_id FROM taken_quizzes WHERE quiz_id = ?", (quiz_id,))
        finished_students = set(row[0] for row in cur.fetchall())
        finished_counts[quiz_id] = len(finished_students)

    # Students who attended but did NOT finish
        not_submitted_counts[quiz_id] = len(participated_students - finished_students)

    conn.close()

    return render_template(
        'instructor_dashboard.html',
        quizzes=quizzes,
        question_counts=question_counts,
        student_counts=student_counts,
        finished_counts=finished_counts,
        not_submitted_counts=not_submitted_counts
    )
@app.route('/create_quiz', methods=['GET', 'POST'])
def create_quiz():
    if 'user_id' not in session or session['role'] != 'instructor':
        return redirect('/login')

    from models.models import create_quiz

    if request.method == 'POST':
        title = request.form['title']
        code = request.form['code']
        instructor_id = session['user_id']
        quiz_id = create_quiz(title, code, instructor_id)  # <-- get the new quiz ID
        return redirect(f'/add_question/{quiz_id}')  # <-- redirect to add question

    return render_template('create_quiz.html')


@app.route('/create_quiz', methods=['GET', 'POST'])
def create_quiz_route():
    if 'user_id' not in session or session['role'] != 'instructor':
        return redirect('/login')

    if request.method == 'POST':
        title = request.form['title']
        code = request.form['code']
        instructor_id = session['user_id']

        try:
            create_quiz(title, code, instructor_id)
            return redirect('/instructor_dashboard')
        except ValueError as e:
            return render_template('create_quiz.html', error=str(e))  # ✅ Pass error to the template

    return render_template('create_quiz.html')



from flask import request, redirect, url_for, render_template, session, flash
import os
from werkzeug.utils import secure_filename
from models.models import add_question

# Route to add questions
@app.route('/add_question/<int:quiz_id>', methods=['GET', 'POST'])
def add_question_route(quiz_id):
    if request.method == 'POST':
        qtype = request.form['type']  # Get the question type from the form
        question = request.form['question']
        a = request.form.get('a')
        b = request.form.get('b')
        c = request.form.get('c')
        d = request.form.get('d')
        correct = request.form.get('correct') or request.form.get('correct_fillup') or request.form.get('correct_tf')
        image = request.files.get('image')

        image_path = None
        if image and image.filename:
            filename = secure_filename(image.filename)
            image_folder = os.path.join(app.root_path, 'static', 'images')
            os.makedirs(image_folder, exist_ok=True)
            full_path = os.path.join(image_folder, filename)
            image.save(full_path)
            image_path = 'images/' + filename

        add_question(quiz_id, question, a, b, c, d, correct, image_path, qtype)
        return redirect(f'/view_questions/{quiz_id}')

    return render_template('add_question.html', quiz_id=quiz_id)


# Route to view questions
@app.route('/view_questions/<int:quiz_id>')
def view_questions(quiz_id):
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM questions WHERE quiz_id=?", (quiz_id,))
    questions = c.fetchall()

    c.execute("SELECT title FROM quizzes WHERE id=?", (quiz_id,))
    quiz_title = c.fetchone()[0]
    conn.close()

    return render_template('view_questions.html', questions=questions, quiz_title=quiz_title)

from models.models import delete_question_by_id

@app.route('/delete_question/<int:question_id>')
def delete_question(question_id):
    delete_question_by_id(question_id)
    return redirect(request.referrer or '/')


from flask import render_template, request, redirect, url_for
from models.models import get_question_by_id, update_question_by_id
import os
from werkzeug.utils import secure_filename

UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

@app.route('/edit_question/<int:question_id>', methods=['GET', 'POST'])
def edit_question(question_id):
    question_data = get_question_by_id(question_id)
    quiz_id = question_data['quiz_id']
    question_type = question_data['type']

    if request.method == 'POST':
        question = request.form['question']
        correct = request.form['correct']

        if question_type == 'mcq':
            option_a = request.form.get('option_a', '')
            option_b = request.form.get('option_b', '')
            option_c = request.form.get('option_c', '')
            option_d = request.form.get('option_d', '')
        else:
            option_a = option_b = option_c = option_d = ''

        image_file = request.files.get('image')
        image_path = None
        if image_file and image_file.filename:
            filename = secure_filename(image_file.filename)
            image_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            image_file.save(image_path)
        print("Type:", question_type)
        print("Correct from form:", correct)
        update_question_by_id(
            question_id, question, option_a, option_b, option_c, option_d, correct, image_path, question_type
        )
        #print("Updated question:", dict(updated_question))
        return redirect(url_for('view_questions', quiz_id=quiz_id))
    else:
        return render_template('edit_question.html', question=question_data)
    
from models.models import get_all_quizzes  # Import the missing function
@app.route('/student_dashboard/')
def student_dashboard():
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.execute("""
        SELECT q.*, u.email as instructor_email, u.id as instructor_id
        FROM quizzes q
        JOIN users u ON q.instructor_id = u.id
    """)
    quizzes = cur.fetchall()
    user_id = session['user_id']

    cur.execute("SELECT DISTINCT quiz_id FROM submissions WHERE student_id = ?", (user_id,))
    taken_quiz_ids = {row[0] for row in cur.fetchall()}

    question_counts = {}
    for quiz in quizzes:
        cur.execute("SELECT COUNT(*) FROM questions WHERE quiz_id = ?", (quiz['id'],))
        question_counts[quiz['id']] = cur.fetchone()[0]

    conn.close()

    quizzes_by_instructor = {}
    for quiz in quizzes:
        instr_id = quiz['instructor_id']
        instr_email = quiz['instructor_email']
        if instr_id not in quizzes_by_instructor:
            quizzes_by_instructor[instr_id] = {
                'email': instr_email,
                'quizzes': []
            }
        quizzes_by_instructor[instr_id]['quizzes'].append(quiz)

    return render_template(
        "student_dashboard.html",
        quizzes_by_instructor=quizzes_by_instructor,
        taken_quiz_ids=taken_quiz_ids,
        question_counts=question_counts
    )
@app.route('/take_quiz/<int:quiz_id>', methods=['GET', 'POST'])
def take_quiz(quiz_id):
    if 'user_id' not in session or session.get('role') != 'student':
        return redirect('/login')  # Or show a "Not authorized" message

    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    # Fetch quiz title and questions
    cur.execute("SELECT title FROM quizzes WHERE id = ?", (quiz_id,))
    quiz = cur.fetchone()
    if not quiz:
        return "Quiz not found", 404
    
    cur.execute("SELECT * FROM questions WHERE quiz_id = ?", (quiz_id,))
    questions = cur.fetchall()

    user_id = 1  # Replace this with session value later
    if request.method == 'POST':
        student_id = session['user_id']  # Make sure this is from session!
        # Insert a new submission
        conn = sqlite3.connect('database.db')
        cur = conn.cursor()
        cur.execute('''
            INSERT INTO submissions (student_id, quiz_id)
            VALUES (?, ?)
        ''', (student_id, quiz_id))
        submission_id = cur.lastrowid

        # Save each answer
        for q in questions:
            qid = q['id']
            user_answer = request.form.get(f'q{qid}')
            if user_answer:
                cur.execute('''
                    INSERT INTO student_answers (submission_id, question_id, answer)
                    VALUES (?, ?, ?)
                ''', (submission_id, qid, user_answer))

        conn.commit()
        conn.close()
        return redirect(url_for('student_dashboard'))

    # Fetch taken quizzes for this user
    cur.execute("SELECT quiz_id FROM taken_quizzes WHERE user_id = ?", (user_id,))
    taken = cur.fetchall()
    taken_quiz_ids = [row['quiz_id'] for row in taken]

    conn.close()
    return render_template(
        'take_quiz.html',
        quiz_id=quiz_id,
        quiz_title=quiz['title'],
        questions=questions,
        taken_quiz_ids=taken_quiz_ids
    )

import sqlite3

# Create the table if it doesn't exist
def create_taken_quizzes_table():
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.execute('''
        CREATE TABLE IF NOT EXISTS taken_quizzes (
            user_id INTEGER,
            quiz_id INTEGER,
            PRIMARY KEY (user_id, quiz_id)
        )
    ''')

    conn.commit()
    conn.close()
    
@app.route('/submit_quiz', methods=['POST'])
def submit_quiz():
    if 'user_id' not in session or session['role'] != 'student':
        return redirect('/login')
    
    student_id = session['user_id']
    quiz_id = request.form['quiz_id']
    answers = request.form.getlist('answers')  # Assuming answers are sent as a list of question IDs with their answers

    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    # Step 1: Insert into the submissions table
    cur.execute('''
        INSERT INTO submissions (student_id, quiz_id)
        VALUES (?, ?)
    ''', (student_id, quiz_id))

    # Get the last inserted submission_id
    submission_id = cur.lastrowid

    # Step 2: Insert each answer into the student_answers table
    for question_id, answer in answers:
        cur.execute('''
            INSERT INTO student_answers (submission_id, question_id, answer)
            VALUES (?, ?, ?)
        ''', (submission_id, question_id, answer))

    conn.commit()
    conn.close()

    return redirect('/quiz_submission_success')@app.route('/view_results/<int:quiz_id>')


@app.route('/view_results/<int:quiz_id>')
def view_results(quiz_id):
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.execute("SELECT title FROM quizzes WHERE id = ?", (quiz_id,))
    quiz_title = cur.fetchone()['title']

    cur.execute("""
        SELECT s.id as student_id, s.email as student_email,
               COUNT(sub.id) as attempts,
               MAX(DATE(sub.submission_date)) as latest_date
        FROM submissions sub
        JOIN users s ON sub.student_id = s.id
        WHERE sub.quiz_id = ?
        GROUP BY s.id, s.email
    """, (quiz_id,))
    students = cur.fetchall()

    student_results = []
    for student in students:
        cur.execute("""
            SELECT id FROM submissions
            WHERE student_id = ? AND quiz_id = ?
            ORDER BY submission_date DESC LIMIT 1
        """, (student['student_id'], quiz_id))
        latest_submission = cur.fetchone()
        correct_count = 0
        if latest_submission:
            submission_id = latest_submission['id']
            cur.execute("""
                SELECT COUNT(*) FROM student_answers sa
                JOIN questions q ON sa.question_id = q.id
                WHERE sa.submission_id = ? AND sa.answer = q.correct
            """, (submission_id,))
            correct_count = cur.fetchone()[0]
        student_results.append({
            'quiz_title': quiz_title,
            'student_email': student['student_email'],
            'correct_count': correct_count,
            'attempts': student['attempts'],
            'latest_date': student['latest_date']
        })

    print("STUDENT RESULTS:", student_results)  # Debug print

    conn.close()
    return render_template('view_results.html', student_results=student_results)
@app.route('/edit_quiz/<int:quiz_id>', methods=['GET', 'POST'])
def edit_quiz(quiz_id):
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    if request.method == 'POST':
        new_title = request.form['title']
        new_code = request.form['code']
        c.execute("UPDATE quizzes SET title = ?, code = ? WHERE id = ?", (new_title, new_code, quiz_id))
        conn.commit()
        conn.close()
        return redirect(url_for('instructor_dashboard'))

    # GET request: fetch quiz details
    c.execute("SELECT * FROM quizzes WHERE id = ?", (quiz_id,))
    quiz = c.fetchone()
    conn.close()
    return render_template('edit_quiz.html', quiz=quiz)


@app.route('/delete_quiz/<int:quiz_id>')
def delete_quiz(quiz_id):
    conn = sqlite3.connect('database.db')
    c = conn.cursor()

    # Delete associated questions first
    c.execute("DELETE FROM questions WHERE quiz_id = ?", (quiz_id,))
    
    # Then delete the quiz itself
    c.execute("DELETE FROM quizzes WHERE id = ?", (quiz_id,))

    conn.commit()
    conn.close()
    return redirect(url_for('instructor_dashboard'))
@app.route('/my_quiz_result/<int:quiz_id>')
def my_quiz_result(quiz_id):
    if 'user_id' not in session or session.get('role') != 'student':
        return redirect('/login')

    student_id = session['user_id']
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    # Get quiz title
    cur.execute("SELECT title FROM quizzes WHERE id = ?", (quiz_id,))
    quiz = cur.fetchone()
    quiz_title = quiz['title'] if quiz else "Quiz"

    # Get latest submission for this student and quiz
    cur.execute("""
        SELECT id, submission_date FROM submissions
        WHERE student_id = ? AND quiz_id = ?
        ORDER BY submission_date DESC LIMIT 1
    """, (student_id, quiz_id))
    submission = cur.fetchone()

    correct_count = 0
    total_questions = 0
    answers = []
    if submission:
        submission_id = submission['id']
        submission_date = submission['submission_date']
        # Get all questions for this quiz
        cur.execute("SELECT * FROM questions WHERE quiz_id = ?", (quiz_id,))
        questions = cur.fetchall()
        total_questions = len(questions)
        # Get student's answers for this submission
        for q in questions:
            cur.execute("""
                SELECT answer FROM student_answers
                WHERE submission_id = ? AND question_id = ?
            """, (submission_id, q['id']))
            ans_row = cur.fetchone()
            student_answer = ans_row['answer'] if ans_row else None
            is_correct = (student_answer == q['correct'])
            if is_correct:
                correct_count += 1
            answers.append({
                'question': q['question'],
                'your_answer': student_answer,
                'correct_answer': q['correct'],
                'is_correct': is_correct
            })
    else:
        submission_date = None

    conn.close()
    return render_template(
        'my_quiz_result.html',
        quiz_title=quiz_title,
        correct_count=correct_count,
        total_questions=total_questions,
        submission_date=submission_date,
        answers=answers
    )
if __name__ == '__main__':
    app.run(debug=True)
