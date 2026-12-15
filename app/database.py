import psycopg
from werkzeug.security import generate_password_hash
import os
from dotenv import load_dotenv

load_dotenv()


def get_connection():
    conn = psycopg.connect(
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT")
    )
    return conn




def get_questions(category=None, difficulty=None, question_type=None):
    conn = get_connection()

    try:
        query = """
            SELECT id, question, options, answer, category,
                   question_type, difficulty
            FROM questions
        """

        conditions = []
        params = []

        if category is not None:
            conditions.append("category = %s")
            params.append(category)

        if difficulty is not None:
            conditions.append("difficulty = %s")
            params.append(difficulty)

        if question_type is not None:
            conditions.append("question_type = %s")
            params.append(question_type)

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        query += " ORDER BY id;"

        with conn.cursor() as cur:
            cur.execute(query, params)
            rows = cur.fetchall()

        questions = []

        for row in rows:
            questions.append({
                "id": row[0],
                "question": row[1],
                "options": row[2],
                "answer": row[3],
                "category": row[4],
                "question_type": row[5],
                "difficulty": row[6]
            })

        return questions

    finally:
        conn.close()

        

def add_teacher_question(
    question, options, answer, category,
    difficulty, teacher_id, question_type="multiple_choice",
    language="en"
):
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO questions
                    (question, options, answer, category,
                     question_type, difficulty, teacher_id,
                     is_sample, language)
                VALUES (%s, %s, %s, %s, %s, %s, %s, FALSE, %s)
                RETURNING id;
                """,
                (
                    question,
                    options,
                    answer,
                    category,
                    question_type,
                    difficulty,
                    teacher_id,
                    language
                )
            )

            question_id = cur.fetchone()[0]

        conn.commit()
        return question_id

    finally:
        conn.close()





def create_exam(
    title,
    description,
    question_count,
    duration_minutes,
    category,
    difficulty,
    teacher_id,
    question_ids,
    language="en"
):
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO exams (
                    title,
                    description,
                    question_count,
                    duration_minutes,
                    category,
                    difficulty,
                    teacher_id,
                    language
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id;
                """,
                (
                    title,
                    description,
                    question_count,
                    duration_minutes,
                    category,
                    difficulty,
                    teacher_id,
                    language
                )
            )

            exam_id = cur.fetchone()[0]

            for order, question_id in enumerate(question_ids, start=1):

                # Get the original question data
                cur.execute(
                    """
                    SELECT question, options, answer, question_type
                    FROM questions
                    WHERE id = %s;
                    """,
                    (question_id,)
                )

                question_data = cur.fetchone()

                if question_data is None:
                    raise ValueError("Question not found.")

                question_text, question_options, correct_answer, question_type = question_data

                # Save question data as an exam snapshot
                cur.execute(
                    """
                    INSERT INTO exam_questions (
                        exam_id,
                        question_id,
                        question_order,
                        question_text,
                        question_options,
                        correct_answer,
                        question_type
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s);
                    """,
                    (
                        exam_id,
                        question_id,
                        order,
                        question_text,
                        question_options,
                        correct_answer,
                        question_type
                    )
                )

        conn.commit()
        return exam_id

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()





def update_exam(
    exam_id,
    teacher_id,
    title,
    description,
    question_count,
    duration_minutes,
    category,
    difficulty,
    question_ids,
    language
):
    conn = get_connection()

    try:
        with conn.cursor() as cur:

            # Check exam ownership
            cur.execute(
                """
                SELECT id
                FROM exams
                WHERE id = %s AND teacher_id = %s
                FOR UPDATE;
                """,
                (exam_id, teacher_id)
            )

            if cur.fetchone() is None:
                return False

            # Check whether exam has results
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

            if cur.fetchone()[0]:
                return False

            # Update exam information
            cur.execute(
                """
                UPDATE exams
                SET
                    title = %s,
                    description = %s,
                    question_count = %s,
                    duration_minutes = %s,
                    category = %s,
                    difficulty = %s,
                    language = %s
                WHERE id = %s AND teacher_id = %s;
                """,
                (
                    title,
                    description,
                    question_count,
                    duration_minutes,
                    category,
                    difficulty,
                    language,
                    exam_id,
                    teacher_id
                )
            )

            # Remove previous question associations
            cur.execute(
                """
                DELETE FROM exam_questions
                WHERE exam_id = %s;
                """,
                (exam_id,)
            )

            # Insert updated questions with snapshots
            for order, question_id in enumerate(question_ids, start=1):

                cur.execute(
                    """
                    SELECT question, options, answer, question_type
                    FROM questions
                    WHERE id = %s;
                    """,
                    (question_id,)
                )

                question_data = cur.fetchone()

                if question_data is None:
                    raise ValueError("Question not found.")

                question_text, question_options, correct_answer, question_type = question_data
                cur.execute(
                    """
                    INSERT INTO exam_questions (
                        exam_id,
                        question_id,
                        question_order,
                        question_text,
                        question_options,
                        correct_answer,
                        question_type
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s);
                    """,
                    (
                        exam_id,
                        question_id,
                        order,
                        question_text,
                        question_options,
                        correct_answer,
                        question_type
                    )
                )
        conn.commit()
        return True

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()

        
        
def delete_exam(exam_id, teacher_id):
    conn = get_connection()

    try:
        with conn.cursor() as cur:

            # Check exam ownership
            cur.execute(
                """
                SELECT id
                FROM exams
                WHERE id = %s AND teacher_id = %s
                FOR UPDATE;
                """,
                (exam_id, teacher_id)
            )

            if cur.fetchone() is None:
                return False

            # Check whether exam has results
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

            if cur.fetchone()[0]:
                return False

            # Delete exam-question relationships
            cur.execute(
                """
                DELETE FROM exam_questions
                WHERE exam_id = %s;
                """,
                (exam_id,)
            )

            # Delete the exam
            cur.execute(
                """
                DELETE FROM exams
                WHERE id = %s AND teacher_id = %s;
                """,
                (exam_id, teacher_id)
            )

        conn.commit()
        return True

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()
        
        

def get_teacher_questions(teacher_id):
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, question, options, answer,
                       category, difficulty, language,
                       question_type
                FROM questions
                WHERE teacher_id = %s
                ORDER BY id;
                """,
                (teacher_id,)
            )

            rows = cur.fetchall()

        questions = []

        for row in rows:
            questions.append({
                "id": row[0],
                "question": row[1],
                "options": row[2],
                "answer": row[3],
                "category": row[4],
                "difficulty": row[5],
                "language": row[6],
                "question_type": row[7]
            })

        return questions

    finally:
        conn.close()



def get_teacher_exams(teacher_id):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, title, description,
                       question_count, duration_minutes,
                       category, difficulty, created_at
                FROM exams
                WHERE teacher_id = %s
                ORDER BY created_at DESC;
                """,
                (teacher_id,)
            )

            rows = cur.fetchall()

        exams = []

        for row in rows:
            exams.append({
                "id": row[0],
                "title": row[1],
                "description": row[2],
                "question_count": row[3],
                "duration_minutes": row[4],
                "category": row[5],
                "difficulty": row[6],
                "created_at": row[7]
            })

        return exams

    finally:
        conn.close()




def get_teacher_results(teacher_id, username=None, exam_id=None):
    conn = get_connection()

    try:
        query = """
            SELECT
                er.id,
                u.username,
                e.title,
                er.score,
                er.incorrect,
                er.unanswered,
                er.percentage,
                er.total,
                er.created_at
            FROM exam_results AS er
            JOIN exams AS e
                ON e.id = er.exam_id
            JOIN users AS u
                ON u.id = er.user_id
            WHERE e.teacher_id = %s
        """

        params = [teacher_id]

        if username:
            query += " AND u.username ILIKE %s"
            params.append(f"%{username}%")

        if exam_id is not None:
            query += " AND e.id = %s"
            params.append(exam_id)

        query += " ORDER BY er.created_at DESC;"

        with conn.cursor() as cur:
            cur.execute(query, params)
            rows = cur.fetchall()

        results = []

        for row in rows:
            results.append({
                "id": row[0],
                "username": row[1],
                "exam_title": row[2],
                "score": row[3],
                "incorrect": row[4],
                "unanswered": row[5],
                "percentage": row[6],
                "total": row[7],
                "created_at": row[8]
            })

        return results

    finally:
        conn.close()





def get_teacher_by_username(username):
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, username
                FROM users
                WHERE username = %s
                  AND role = 'teacher';
                """,
                (username,)
            )

            row = cur.fetchone()

        if row is None:
            return None

        return {
            "id": row[0],
            "username": row[1]
        }

    finally:
        conn.close()
        
        
        
        
def search_teachers_by_username(query):
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, username
                FROM users
                WHERE username ILIKE %s
                  AND role = 'teacher'
                ORDER BY username
                LIMIT 10;
                """,
                (f"%{query}%",)
            )

            rows = cur.fetchall()

        return [
            {
                "id": row[0],
                "username": row[1]
            }
            for row in rows
        ]

    finally:
        conn.close()





def save_result(result, user_id, exam_id=None):
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO exam_results
                    (score, incorrect, unanswered, percentage,
                     total, user_id, exam_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s);
                """,
                (
                    result["score"],
                    result["incorrect"],
                    result["unanswered"],
                    result["percentage"],
                    result["total"],
                    user_id,
                    exam_id
                )
            )

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()

        


def get_results(user_id):
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    er.id,
                    e.title,
                    er.score,
                    er.incorrect,
                    er.unanswered,
                    er.percentage,
                    er.total,
                    er.created_at
                FROM exam_results AS er
                LEFT JOIN exams AS e
                    ON e.id = er.exam_id
                WHERE er.user_id = %s
                ORDER BY er.created_at DESC
                LIMIT 20;
                """,
                (user_id,)
            )

            rows = cur.fetchall()

            results = []

            for row in rows:
                results.append({
                    "id": row[0],
                    "exam_title": row[1],
                    "score": row[2],
                    "incorrect": row[3],
                    "unanswered": row[4],
                    "percentage": row[5],
                    "total": row[6],
                    "created_at": row[7]
                })

            return results

    finally:
        conn.close()




def register_user(
    username,
    email,
    password,
    role="student",
    first_name=None,
    last_name=None,
    field_of_study=None,
    education_level=None,
    specialty=None,
    university=None
):
    password_hash = generate_password_hash(password)

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO users (
                    username,
                    email,
                    password_hash,
                    role,
                    first_name,
                    last_name,
                    field_of_study,
                    education_level,
                    specialty,
                    university
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id;
                """,
                (
                    username,
                    email,
                    password_hash,
                    role,
                    first_name,
                    last_name,
                    field_of_study,
                    education_level,
                    specialty,
                    university
                )
            )

            user_id = cur.fetchone()[0]

        conn.commit()
        return user_id

    finally:
        conn.close()



def update_user_profile(
    user_id,
    username,
    email,
    first_name,
    last_name,
    field_of_study=None,
    education_level=None,
    specialty=None,
    university=None
):
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE users
                SET username = %s,
                    email = %s,
                    first_name = %s,
                    last_name = %s,
                    field_of_study = %s,
                    education_level = %s,
                    specialty = %s,
                    university = %s
                WHERE id = %s;
                """,
                (
                    username,
                    email,
                    first_name,
                    last_name,
                    field_of_study,
                    education_level,
                    specialty,
                    university,
                    user_id
                )
            )

        conn.commit()

    finally:
        conn.close()




def get_user_by_username(username):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, username, email, password_hash, role,
                       first_name, last_name
                FROM users
                WHERE username = %s;
                """,
                (username,)
            )
            row = cur.fetchone()

        if row is None:
            return None

        return {
            "id": row[0],
            "username": row[1],
            "email": row[2],
            "password_hash": row[3],
            "role": row[4],
            "first_name": row[5],
            "last_name": row[6]
        }
    finally:
        conn.close()


def get_user_by_id(user_id):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, username, email, role,
                       first_name, last_name,
                       field_of_study, education_level,
                       specialty, university
                FROM users
                WHERE id = %s;
                """,
                (user_id,)
            )
            row = cur.fetchone()

        if row is None:
            return None

        return {
            "id": row[0],
            "username": row[1],
            "email": row[2],
            "role": row[3],
            "first_name": row[4],
            "last_name": row[5],
            "field_of_study": row[6],
            "education_level": row[7],
            "specialty": row[8],
            "university": row[9]
        }
    finally:
        conn.close()



def get_exam_questions(exam_id):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    question_id,
                    question_text,
                    question_options,
                    correct_answer,
                    question_type
                FROM exam_questions
                WHERE exam_id = %s
                ORDER BY question_order;
                """,
                (exam_id,)
            )
            rows = cur.fetchall()

        questions = []
        for row in rows:
            questions.append({
                "id": row[0],
                "question": row[1],
                "options": row[2],
                "answer": row[3],
                "question_type": row[4]
            })

        return questions
    finally:
        conn.close()

        
        
def get_exam_by_id(exam_id):
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    id,
                    title,
                    description,
                    question_count,
                    duration_minutes,
                    category,
                    difficulty,
                    teacher_id,
                    language
                FROM exams
                WHERE id = %s;
                """,
                (exam_id,)
            )
            row = cur.fetchone()

        if row is None:
            return None

        return {
            "id": row[0],
            "title": row[1],
            "description": row[2],
            "question_count": row[3],
            "duration_minutes": row[4],
            "category": row[5],
            "difficulty": row[6],
            "teacher_id": row[7],
            "language": row[8]
        }

    finally:
        conn.close()
        
        
        
def get_user_by_email(email):
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, username, email
                FROM users
                WHERE LOWER(email) = LOWER(%s);
                """,
                (email.strip(),)
            )

            row = cur.fetchone()

        if row is None:
            return None

        return {
            "id": row[0],
            "username": row[1],
            "email": row[2]
        }

    finally:
        conn.close()


def create_password_reset_token(user_id, token_hash):
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            # حذف توکن‌های قبلی این کاربر
            cur.execute(
                """
                DELETE FROM password_reset_tokens
                WHERE user_id = %s;
                """,
                (user_id,)
            )

            # ساخت توکن جدید با اعتبار ۳۰ دقیقه
            cur.execute(
                """
                INSERT INTO password_reset_tokens
                    (user_id, token_hash, expires_at)
                VALUES (
                    %s,
                    %s,
                    CURRENT_TIMESTAMP + INTERVAL '30 minutes'
                );
                """,
                (user_id, token_hash)
            )

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def is_password_reset_token_valid(token_hash):
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT user_id
                FROM password_reset_tokens
                WHERE token_hash = %s
                  AND used_at IS NULL
                  AND expires_at > CURRENT_TIMESTAMP;
                """,
                (token_hash,)
            )

            return cur.fetchone() is not None

    finally:
        conn.close()



def reset_password_with_token(token_hash, new_password):
    password_hash = generate_password_hash(new_password)
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT u.id, u.role
                FROM password_reset_tokens AS t
                JOIN users AS u ON u.id = t.user_id
                WHERE t.token_hash = %s
                  AND t.used_at IS NULL
                  AND t.expires_at > CURRENT_TIMESTAMP
                FOR UPDATE OF t;
                """,
                (token_hash,)
            )

            row = cur.fetchone()

            if row is None:
                conn.rollback()
                return None

            user_id, role = row

            cur.execute(
                """
                UPDATE users
                SET password_hash = %s
                WHERE id = %s;
                """,
                (password_hash, user_id)
            )

            if cur.rowcount != 1:
                conn.rollback()
                return None

            cur.execute(
                """
                UPDATE password_reset_tokens
                SET used_at = CURRENT_TIMESTAMP
                WHERE token_hash = %s
                  AND used_at IS NULL;
                """,
                (token_hash,)
            )

            if cur.rowcount != 1:
                conn.rollback()
                return None

        conn.commit()
        return role

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()



def has_student_completed_exam(user_id, exam_id):
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT EXISTS (
                    SELECT 1
                    FROM exam_results
                    WHERE user_id = %s
                      AND exam_id = %s
                );
                """,
                (user_id, exam_id)
            )

            return cur.fetchone()[0]

    finally:
        conn.close()
        
        
def get_teacher_question_by_id(question_id, teacher_id):
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, question, options, answer,
                       category, difficulty, language,
                       question_type
                FROM questions
                WHERE id = %s
                  AND teacher_id = %s
                """,
                (question_id, teacher_id)
            )

            row = cur.fetchone()

        if row is None:
            return None

        return {
            "id": row[0],
            "question": row[1],
            "options": row[2],
            "answer": row[3],
            "category": row[4],
            "difficulty": row[5],
            "language": row[6],
            "question_type": row[7]
        }

    finally:
        conn.close()


def update_teacher_question(
    question_id, teacher_id, question, options,
    answer, category, difficulty, language,
    question_type="multiple_choice"
):
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE questions
                SET question = %s,
                    options = %s,
                    answer = %s,
                    category = %s,
                    difficulty = %s,
                    language = %s,
                    question_type = %s
                WHERE id = %s
                  AND teacher_id = %s
                """,
                (
                    question,
                    options,
                    answer,
                    category,
                    difficulty,
                    language,
                    question_type,
                    question_id,
                    teacher_id
                )
            )

            updated = cur.rowcount > 0

        conn.commit()
        return updated

    finally:
        conn.close()



def delete_teacher_question(question_id, teacher_id):
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                DELETE FROM questions
                WHERE id = %s
                  AND teacher_id = %s
                """,
                (question_id, teacher_id)
            )

            deleted = cur.rowcount > 0

        conn.commit()
        return deleted

    finally:
        conn.close()