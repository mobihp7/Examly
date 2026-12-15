from flask import Flask, render_template, request, session, redirect, url_for, jsonify, flash
from .database import (
    get_connection,
    save_result,
    get_results,
    register_user,
    get_user_by_username,
    add_teacher_question,
    create_exam,
    get_teacher_questions,
    get_teacher_exams,
    get_teacher_by_username,
    get_exam_questions,
    get_exam_by_id,
    get_teacher_results,
    get_user_by_email,
    create_password_reset_token,
    is_password_reset_token_valid,
    reset_password_with_token,
    get_user_by_id,
    update_user_profile,
    update_exam,
    delete_exam,
    search_teachers_by_username,
    has_student_completed_exam,
    delete_teacher_question,
    get_teacher_question_by_id,
    update_teacher_question
)
from psycopg.errors import UniqueViolation
from werkzeug.security import check_password_hash
import time
import secrets
import hashlib
import os
from dotenv import load_dotenv
from flask_mail import Mail, Message


load_dotenv()


app = Flask(__name__)
app.config["MAIL_SERVER"] = "smtp.gmail.com"
app.config["MAIL_PORT"] = 587
app.config["MAIL_USE_TLS"] = True
app.config["MAIL_USERNAME"] = os.getenv("MAIL_USERNAME")
app.config["MAIL_PASSWORD"] = os.getenv("MAIL_PASSWORD")
app.config["MAIL_DEFAULT_SENDER"] = os.getenv("MAIL_USERNAME")

mail = Mail(app)
app.secret_key = os.getenv("SECRET_KEY")




def check_answers(selected_questions, submitted_answers):
    score = 0
    unanswered = 0

    for i, question in enumerate(selected_questions):
        answer = submitted_answers.get(f"question_{i}")
        correct_answer = question["answer"]

        if answer is None or not answer.strip():
            unanswered += 1

        elif question.get("question_type") == "fill_blank":
            if answer.strip().casefold() == correct_answer.strip().casefold():
                score += 1

        elif answer == correct_answer:
            score += 1

    incorrect = len(selected_questions) - score - unanswered

    return score, incorrect, unanswered



@app.route("/")
def home():
    return render_template("index.html")


@app.context_processor
def inject_site_language():

    language = session.get("site_language", "fa")

    return {
        "site_language": language,
        "site_direction": "rtl" if language == "fa" else "ltr"
    }
    
    
    
@app.route("/result")
def result():
    
    if "user_id" not in session:
        return redirect(url_for("login", role="student"))
    
    result = session.get("result")
    
    return render_template(
    "result.html",
    result=result,
    answer_review=session.get("answer_review", []),
    language=result.get("language", "en") if result else "en"
    )



@app.route("/history")
def history():
    
    if "user_id" not in session:
        return redirect(url_for("login", role="student"))
    
    results = get_results(session["user_id"])
    return render_template("history.html", results=results)






@app.route("/register/<role>", methods=["GET", "POST"])
def register(role):
    if role not in ["student", "teacher"]:
        return redirect(url_for("home"))

    error = None

    if request.method == "POST":
        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        # Optional field for both roles
        university = request.form.get("university", "").strip()

        # Role-specific fields
        field_of_study = ""
        education_level = ""
        specialty = ""

        if role == "student":
            field_of_study = request.form.get(
                "field_of_study", ""
            ).strip()
            education_level = request.form.get(
                "education_level", ""
            ).strip()
        else:
            specialty = request.form.get("specialty", "").strip()

        if not all([first_name, last_name, username, email, password]):
            error = "Please fill in all required fields."

        elif role == "student" and not education_level:
            error = "Please fill in all required fields."

        elif role == "teacher" and not specialty:
            error = "Please fill in all required fields."

        elif len(password) < 8:
            error = "Password must be at least 8 characters long."

        else:
            try:
                register_user(
                    username=username,
                    email=email,
                    password=password,
                    role=role,
                    first_name=first_name,
                    last_name=last_name,
                    field_of_study=field_of_study or None,
                    education_level=education_level or None,
                    specialty=specialty or None,
                    university=university or None
                )

                return redirect(url_for("login", role=role))

            except UniqueViolation:
                error = "Username or email already exists."

    return render_template(
        "register.html",
        error=error,
        role=role
    )



@app.route("/login/<role>", methods=["GET", "POST"])
def login(role):
    if role not in ["student","teacher"]:
        return redirect(url_for("home"))
    
    error = None
    message = None

    if request.args.get("reset") == "success":
        message = "Your password has been reset successfully. Please log in with your new password."

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = get_user_by_username(username)

        if (
            user
            and user["role"] == role
            and check_password_hash(user["password_hash"], password)
        ):
            
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["first_name"] = user["first_name"]
            session["last_name"] = user["last_name"]
            session["role"] = user["role"]

            if role == "teacher":
                return redirect(url_for("teacher_dashboard"))
            
            
            return redirect(url_for("student_dashboard"))

        error = "Invalid username, password, or account type."

    return render_template(
        "login.html",
        error=error,
        role=role,
        message = message
        )



@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))



@app.route("/teacher/dashboard")
def teacher_dashboard():
    if session.get("role") != "teacher":
        return redirect(url_for("login", role="teacher"))

    return render_template("teacher_dashboard.html")




@app.route("/teacher/questions/add", methods=["GET", "POST"])
def add_question():
    if session.get("role") != "teacher":
        return redirect(url_for("login", role="teacher"))

    error = None

    if request.method == "POST":
        question = request.form.get("question", "").strip()
        question_type = request.form.get(
            "question_type", "multiple_choice"
        ).strip()

        language = request.form.get("language", "en").strip()
        category = request.form.get("category", "").strip()
        difficulty = request.form.get("difficulty", "").strip()

        options = []
        answer = ""

        if question_type == "multiple_choice":
            options = [
                request.form.get("option1", "").strip(),
                request.form.get("option2", "").strip(),
                request.form.get("option3", "").strip(),
                request.form.get("option4", "").strip()
            ]

            selected_answer = request.form.get("answer", "").strip()

            answer = {
                "option1": options[0],
                "option2": options[1],
                "option3": options[2],
                "option4": options[3]
            }.get(selected_answer, "")

        elif question_type == "true_false":
            options = ["true", "false"]
            answer = request.form.get("answer", "").strip()

        elif question_type == "fill_blank":
            options = []
            answer = request.form.get("blank_answer", "").strip()

        if (
            not question
            or not answer
            or not category
            or difficulty not in ["easy", "medium", "hard"]
            or language not in ["en", "fa"]
            or question_type not in [
                "multiple_choice", "true_false", "fill_blank"
            ]
        ):
            error = "Please fill in all fields correctly."

        elif question_type == "multiple_choice" and (
            any(not option for option in options)
            or answer not in options
        ):
            error = "Please enter all options and select a correct answer."

        elif question_type == "true_false" and answer not in [
            "true", "false"
        ]:
            error = "Please select a valid answer."

        else:
            add_teacher_question(
                question=question,
                options=options,
                answer=answer,
                category=category,
                difficulty=difficulty,
                language=language,
                teacher_id=session["user_id"],
                question_type=question_type
            )

            return redirect(url_for("teacher_question_bank"))

    return render_template(
        "add_question.html",
        error=error,
        is_edit=False
    )



@app.route("/teacher/questions")
def teacher_question_bank():
    if session.get("role") != "teacher":
        return redirect(url_for("login", role="teacher"))

    questions = get_teacher_questions(session["user_id"])

    return render_template(
        "question_bank.html",
        questions=questions
    )



@app.route("/teacher/exams/create", methods=["GET", "POST"])
def create_exam_page():
    if session.get("role") != "teacher":
        return redirect(url_for("login", role="teacher"))

    error = None
    language = ""
    questions = get_teacher_questions(session["user_id"])

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        language = request.form.get("language", "").strip()
        category = request.form.get("category", "").strip() or None
        difficulty = request.form.get("difficulty", "").strip() or None

        question_count = request.form.get(
            "question_count", type=int
        )
        duration_minutes = request.form.get(
            "duration_minutes", type=int
        )

        question_ids = request.form.getlist("question_ids")

        if (
            not title
            or language not in ["en", "fa"]
            or question_count is None
            or duration_minutes is None
            or question_count < 1
            or duration_minutes < 1
        ):
            error = "Please enter valid exam details."

        elif question_count != len(question_ids):
            error = "The number of selected questions must match the question count."

        else:
            try:
                selected_ids = [int(qid) for qid in question_ids]
            except ValueError:
                selected_ids = []

            available_ids = {
                q["id"] for q in questions
                if q["language"] == language
            }

            if (
                len(selected_ids) != len(set(selected_ids))
                or set(selected_ids) != available_ids.intersection(selected_ids)
            ):
                error = "Please select only questions from your own question bank."


            else:
                create_exam(
                    title=title,
                    description=description or None,
                    question_count=question_count,
                    duration_minutes=duration_minutes,
                    category=category,
                    difficulty=difficulty,
                    teacher_id=session["user_id"],
                    question_ids=selected_ids,
                    language=language
                )

                return redirect(url_for("teacher_dashboard"))

    return render_template(
        "create_exam.html",
        questions=questions,
        error=error,
        selected_language=language,
        selected_question_ids=(
            request.form.getlist("question_ids")
            if request.method == "POST"
            else []
        ),
        form_data=request.form if request.method == "POST" else {}
    )


@app.route("/teacher/exams/<int:exam_id>/edit", methods=["GET", "POST"])
def edit_exam_page(exam_id):

    if session.get("role") != "teacher":
        return redirect(url_for("login", role="teacher"))

    teacher_id = session["user_id"]

    exam = get_exam_by_id(exam_id)

    if exam is None or exam["teacher_id"] != teacher_id:
        return redirect(url_for("teacher_exams"))

    questions = get_teacher_questions(teacher_id)

    # Check whether the exam has student results
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT EXISTS (
                    SELECT 1
                    FROM exam_results
                    WHERE exam_id = %s
                );
                """,
                (exam_id,)
            )
            has_results = cur.fetchone()[0]

    finally:
        conn.close()

    if has_results:
        return redirect(
            url_for("teacher_exams", edit_blocked=1)
        )
    selected_question_ids = [
        q["id"] for q in get_exam_questions(exam_id)
    ]

    error = None

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        language = request.form.get("language", "").strip()
        category = request.form.get("category", "").strip() or None
        difficulty = request.form.get("difficulty", "").strip() or None

        question_count = request.form.get("question_count", type=int)
        duration_minutes = request.form.get("duration_minutes", type=int)

        question_ids = request.form.getlist("question_ids")

        if (
            not title
            or language not in ["en", "fa"]
            or question_count is None
            or duration_minutes is None
            or question_count < 1
            or duration_minutes < 1
        ):
            error = "Please enter valid exam details."

        elif question_count != len(question_ids):
            error = "The number of selected questions must match the question count."

        else:
            try:
                selected_ids = [int(qid) for qid in question_ids]
            except ValueError:
                selected_ids = []

            available_ids = {
                q["id"] for q in questions
                if q["language"] == language
            }

            if (
                len(selected_ids) != len(set(selected_ids))
                or set(selected_ids) != available_ids.intersection(selected_ids)
            ):
                error = "Please select only questions from your own question bank."

            

            else:
                updated = update_exam(
                    exam_id=exam_id,
                    teacher_id=teacher_id,
                    title=title,
                    description=description or None,
                    question_count=question_count,
                    duration_minutes=duration_minutes,
                    category=category,
                    difficulty=difficulty,
                    question_ids=selected_ids,
                    language=language
                )

                if updated:
                    return redirect(url_for("teacher_exams"))

                error = "This exam cannot be edited."

        # Keep submitted values if validation fails
        exam.update(request.form.to_dict())
        selected_question_ids = [
            int(qid) for qid in question_ids if qid.isdigit()
        ]

    return render_template(
        "create_exam.html",
        questions=questions,
        error=error,
        selected_language=exam["language"],
        form_data=exam,
        selected_question_ids=selected_question_ids,
        edit_mode=True
    )


@app.route("/teacher/exams/<int:exam_id>/delete", methods=["POST"])
def delete_exam_page(exam_id):

    if session.get("role") != "teacher":
        return redirect(url_for("login", role="teacher"))

    deleted = delete_exam(
        exam_id=exam_id,
        teacher_id=session["user_id"]
    )

    if deleted:
        flash("exam_deleted", "success")
    else:
        flash("exam_delete_blocked", "error")

        return redirect(url_for("teacher_exams"))




@app.route("/teacher/exams")
def teacher_exams():
    if session.get("role") != "teacher":
        return redirect(url_for("login", role="teacher"))

    exams = get_teacher_exams(session["user_id"])

    return render_template(
        "my_exams.html",
        exams=exams
    )



@app.route("/teacher/results")
def teacher_results():
    if session.get("role") != "teacher":
        return redirect(url_for("login", role="teacher"))

    username = request.args.get("username", "").strip()
    exam_id = request.args.get("exam_id", type=int)

    if exam_id is not None and exam_id < 1:
        exam_id = None

    results = get_teacher_results(
        teacher_id=session["user_id"],
        username=username or None,
        exam_id=exam_id
    )

    exams = get_teacher_exams(session["user_id"])

    return render_template(
        "teacher_results.html",
        results=results,
        exams=exams,
        search_username=username,
        selected_exam_id=exam_id
    )




@app.route("/student/exams/<int:exam_id>", methods=["GET", "POST"])
def start_exam(exam_id):
    if session.get("role") != "student":
        return redirect(url_for("login", role="student"))

    exam = get_exam_by_id(exam_id)

    if exam is None:
        return redirect(url_for("search_teacher"))

    if has_student_completed_exam(session["user_id"], exam_id):
        return render_template(
            "already_completed.html",
            exam=exam,
            language=session.get("site_language", "fa")
        )

    questions = get_exam_questions(exam_id)

    if not questions or len(questions) != exam["question_count"]:
        return redirect(url_for("search_teacher"))

    start_key = f"exam_started_at_{exam_id}"
    duration_seconds = exam["duration_minutes"] * 60

    if start_key not in session:
        session[start_key] = time.time()

    elapsed = time.time() - session[start_key]
    remaining_seconds = max(
        0,
        int(duration_seconds - elapsed)
    )

    if request.method == "POST":
        elapsed = time.time() - session[start_key]

        # Allow a small margin for the browser's automatic submission.
        if elapsed > duration_seconds + 3:
            submitted_answers = {}
        else:
            submitted_answers = request.form

        score, incorrect, unanswered = check_answers(
            questions, submitted_answers
        )

        answer_review = []

        for i, question in enumerate(questions):
            selected_answer = submitted_answers.get(f"question_{i}")
            correct_answer = question["answer"]
            question_type = question.get("question_type")

            if question_type == "fill_blank":
                is_correct = (
                    selected_answer is not None
                    and selected_answer.strip().casefold()
                    == correct_answer.strip().casefold()
                )
            else:
                is_correct = (
                    selected_answer is not None
                    and selected_answer == correct_answer
                )

            answer_review.append({
                "question": question["question"],
                "options": question["options"],
                "question_type": question_type,
                "selected_answer": selected_answer,
                "correct_answer": correct_answer,
                "is_correct": is_correct
            })

        percentage = round((score / len(questions)) * 100)

        result_data = {
            "score": score,
            "incorrect": incorrect,
            "unanswered": unanswered,
            "percentage": percentage,
            "total": len(questions),
            "language": exam["language"]
        }

        session["answer_review"] = answer_review
        session["result"] = result_data

        save_result(
            result_data,
            session["user_id"],
            exam_id=exam_id
        )

        # Remove the active timer so this attempt cannot be submitted again.
        session.pop(start_key, None)

        completed_exams = session.get("completed_exam_ids", [])
        if exam_id not in completed_exams:
            completed_exams.append(exam_id)
        session["completed_exam_ids"] = completed_exams

        return redirect(url_for("result"))

    return render_template(
        "start_exam.html",
        exam=exam,
        questions=questions,
        remaining_seconds=remaining_seconds,
        language=exam["language"]
    )



@app.route("/student/dashboard")
def student_dashboard():
    if session.get("role") != "student":
        return redirect(url_for("login", role="student"))

    return render_template("student_dashboard.html")


@app.route("/user/information")
def user_information():
    if "user_id" not in session:
        return redirect(url_for("home"))

    user = get_user_by_id(session["user_id"])

    if user is None:
        session.clear()
        return redirect(url_for("home"))

    return render_template(
        "user_information.html",
        user=user
    )



@app.route("/user/edit", methods=["GET", "POST"])
def edit_profile():
    if "user_id" not in session:
        return redirect(url_for("home"))

    user = get_user_by_id(session["user_id"])

    if user is None:
        session.clear()
        return redirect(url_for("home"))

    error = None

    if request.method == "POST":
        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        university = request.form.get("university", "").strip()

        field_of_study = None
        education_level = None
        specialty = None

        if user["role"] == "student":
            field_of_study = request.form.get(
                "field_of_study", ""
            ).strip()

            education_level = request.form.get(
                "education_level", ""
            ).strip()

        else:
            specialty = request.form.get(
                "specialty", ""
            ).strip()

        if not all([first_name, last_name, username, email]):
            error = "Please fill in all required fields."

        elif user["role"] == "student" and not education_level:
            error = "Please fill in all required fields."

        elif user["role"] == "teacher" and not specialty:
            error = "Please fill in all required fields."

        else:
            try:
                update_user_profile(
                    user_id=session["user_id"],
                    username=username,
                    email=email,
                    first_name=first_name,
                    last_name=last_name,
                    field_of_study=field_of_study,
                    education_level=education_level,
                    specialty=specialty,
                    university=university or None
                )

                session["username"] = username
                session["first_name"] = first_name
                session["last_name"] = last_name

                return redirect(url_for("user_information"))

            except UniqueViolation:
                error = "Username or email already exists."

    return render_template(
        "edit_profile.html",
        user=user,
        error=error
    )



@app.route("/student/teachers", methods=["GET", "POST"])
def search_teacher():
    if session.get("role") != "student":
        return redirect(url_for("login", role="student"))

    teacher = None
    exams = []
    error = None

    teacher_id = request.args.get("teacher_id", type=int)

    if teacher_id:
        teacher = get_user_by_id(teacher_id)

        if teacher is not None and teacher["role"] == "teacher":
            exams = get_teacher_exams(teacher["id"])
        else:
            teacher = None

    if request.method == "POST":
        username = request.form.get("username", "").strip()

        if not username:
            error = "Please enter the teacher's username."
        else:
            teacher = get_teacher_by_username(username)

            if teacher is None:
                error = "No teacher found with this username."
            else:
                exams = get_teacher_exams(teacher["id"])

    return render_template(
        "search_teacher.html",
        teacher=teacher,
        exams=exams,
        error=error
    )



@app.route("/student/teachers/suggestions")
def teacher_suggestions():
    if session.get("role") != "student":
        return jsonify([]), 403

    query = request.args.get("q", "").strip()

    if not query:
        return jsonify([])

    teachers = search_teachers_by_username(query)

    return jsonify(teachers)

    
    
    
@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    message = None

    if request.method == "POST":
        email = request.form.get("email", "").strip()

        if email:
            user = get_user_by_email(email)

            if user:
                # ساخت توکن تصادفی و امن
                token = secrets.token_urlsafe(32)

                # فقط هش توکن در دیتابیس ذخیره می‌شود
                token_hash = hashlib.sha256(
                    token.encode("utf-8")
                ).hexdigest()

                create_password_reset_token(
                    user["id"],
                    token_hash
                )

                reset_link = url_for(
                    "reset_password",
                    token=token,
                    _external=True
                )

                
                email_message = Message(
                    subject="Reset Your Examly Password",
                    recipients=[email],
                    body=f"""
Hello,

We received a request to reset your Examly password.

Click the link below to reset it:

{reset_link}

If you did not request a password reset, you can ignore this email.
"""
                )

                try:
                    mail.send(email_message)
                except Exception:
                    app.logger.exception(
                        "Failed to send password reset email."
                    )

        # پیام یکسان برای ایمیل موجود و ناموجود
        message = (
            "If an account exists with that email, "
            "a password reset link will be available."
        )

    return render_template(
        "forgot_password.html",
        message=message
    )


@app.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    token_hash = hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()

    if not is_password_reset_token_valid(token_hash):
        return render_template(
            "reset_password.html",
            error="This reset link is invalid or has expired.",
            token=None
        )

    error = None

    if request.method == "POST":
        password = request.form.get("password", "")
        confirm_password = request.form.get(
            "confirm_password", ""
        )

        if len(password) < 8:
            error = "Password must be at least 8 characters long."

        elif password != confirm_password:
            error = "Passwords do not match."

        else:
            
            role = reset_password_with_token(
                token_hash,
                password
            )

            if role in ("student", "teacher"):
                return redirect(
                    url_for("login", role=role, reset="success")
                )

            error = "This reset link is invalid or has expired."

    return render_template(
        "reset_password.html",
        error=error,
        token=token
    )



@app.route("/set-language/<language>")
def set_language(language):

    if language not in ["fa", "en"]:
        return redirect(url_for("login", role="student"))

    session["site_language"] = language

    return redirect(request.referrer or url_for("login", role="student"))



@app.route("/teacher/questions/<int:question_id>/delete", methods=["POST"])
def delete_question(question_id):
    if session.get("role") != "teacher":
        return redirect(url_for("login", role="teacher"))

    delete_teacher_question(
        question_id,
        session["user_id"]
    )

    return redirect(url_for("teacher_question_bank"))



@app.route("/teacher/questions/<int:question_id>/edit", methods=["GET", "POST"])
def edit_question(question_id):
    if session.get("role") != "teacher":
        return redirect(url_for("login", role="teacher"))

    question_data = get_teacher_question_by_id(
        question_id,
        session["user_id"]
    )

    if question_data is None:
        return redirect(url_for("teacher_question_bank"))

    error = None

    if request.method == "POST":
        question = request.form.get("question", "").strip()
        question_type = request.form.get(
            "question_type",
            question_data["question_type"]
        ).strip()

        language = request.form.get("language", "en").strip()
        category = request.form.get("category", "").strip()
        difficulty = request.form.get("difficulty", "").strip()

        options = []
        answer = ""

        if question_type == "multiple_choice":
            options = [
                request.form.get("option1", "").strip(),
                request.form.get("option2", "").strip(),
                request.form.get("option3", "").strip(),
                request.form.get("option4", "").strip()
            ]

            selected_answer = request.form.get("answer", "").strip()

            answer = {
                "option1": options[0],
                "option2": options[1],
                "option3": options[2],
                "option4": options[3]
            }.get(selected_answer, "")

        elif question_type == "true_false":
            options = ["true", "false"]
            answer = request.form.get("answer", "").strip()

        elif question_type == "fill_blank":
            options = []
            answer = request.form.get("blank_answer", "").strip()

        if (
            not question
            or not answer
            or not category
            or difficulty not in ["easy", "medium", "hard"]
            or language not in ["en", "fa"]
            or question_type not in [
                "multiple_choice", "true_false", "fill_blank"
            ]
        ):
            error = "Please fill in all fields correctly."

        elif question_type == "multiple_choice" and (
            any(not option for option in options)
            or answer not in options
        ):
            error = "Please enter all options and select a correct answer."

        elif question_type == "true_false" and answer not in [
            "true", "false"
        ]:
            error = "Please select a valid answer."

        else:
            update_teacher_question(
                question_id=question_id,
                teacher_id=session["user_id"],
                question=question,
                options=options,
                answer=answer,
                category=category,
                difficulty=difficulty,
                language=language,
                question_type=question_type
            )

            return redirect(url_for("teacher_question_bank"))

    selected_answer_index = None

    if request.method == "GET":
        if question_data["answer"] in question_data["options"]:
            selected_answer_index = (
                question_data["options"].index(question_data["answer"]) + 1
            )

    return render_template(
        "add_question.html",
        error=error,
        question_data=question_data,
        is_edit=True,
        selected_answer_index=selected_answer_index
    )



if __name__ == "__main__":
    app.run(debug=True)