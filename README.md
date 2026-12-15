# Examly – Online Examination System

Examly is a web-based online examination system developed using Python, Flask, and PostgreSQL.

The system allows teachers to create and manage online exams, while students can take exams and view their results.

## Features

### Student
- Student registration and login
- Browse and search for teachers
- View and take available exams
- Timed examinations
- View exam results and history
- Edit personal information
- Password reset functionality

### Teacher
- Teacher registration and login
- Create, edit, and delete exams
- Create and manage questions
- Question bank
- View student results

### Question Types
- Multiple Choice
- True / False
- Fill in the Blank

### Other Features
- English and Persian language support
- Question categories and difficulty levels
- Password reset functionality

## Technologies Used

- Python
- Flask
- PostgreSQL
- HTML
- CSS
- JavaScript
- Jinja2

## Project Structure

```text
online_exam/
│
├── app/
│   ├── static/
│   ├── templates/
│   ├── __init__.py
│   ├── main.py
│   └── database.py
│
├── requirements.txt
├── .gitignore
└── README.md
```

## Installation and Setup

1. Clone the repository:

```bash
git clone https://github.com/mobihp7/Examly.git
```

2. Navigate to the project directory:

```bash
cd Examly
```

3. Create and activate a virtual environment:

```bash
python -m venv venv
```

On Windows:

```bash
venv\Scripts\activate
```

4. Install the required packages:

```bash
pip install -r requirements.txt
```

5. Create a `.env` file in the project root directory and configure the required environment variables:

```text
SECRET_KEY=
DB_NAME=
DB_USER=
DB_PASSWORD=
DB_HOST=
DB_PORT=
MAIL_USERNAME=
MAIL_PASSWORD=
```

6. Create and configure the PostgreSQL database.

7. Run the application:

```bash
python -m app.main
```

8. Open the following address in your browser:

```text
http://127.0.0.1:5000
```

## Developer

Developed as a university project using Python, Flask, and PostgreSQL.