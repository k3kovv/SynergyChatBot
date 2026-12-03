import sqlite3
from datetime import datetime
from typing import Optional

class SupportDatabase:
    def __init__(self, db_path: str):
        self.db_path = db_path

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self) -> None:
        with self._connect() as conn:
            cursor = conn.cursor()

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    client_id INTEGER UNIQUE NOT NULL,
                    full_name TEXT,
                    username TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS topics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    code TEXT UNIQUE NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL
                )
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS knowledge_base (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    topic_id INTEGER NOT NULL,
                    question_sample TEXT NOT NULL,
                    keywords TEXT NOT NULL,
                    answer_text TEXT NOT NULL,
                    FOREIGN KEY (topic_id) REFERENCES topics (id)
                )
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS requests_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    topic_id INTEGER,
                    input_type TEXT NOT NULL,
                    raw_text TEXT NOT NULL,
                    matched_confidence REAL NOT NULL,
                    response_text TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users (id),
                    FOREIGN KEY (topic_id) REFERENCES topics (id)
                )
                """
            )

            conn.commit()

        self._seed_initial_data()

    def _seed_initial_data(self) -> None:
        topics_data = [
            (
                "schedule",
                "Расписание и сессия",
                "Вопросы по расписанию занятий, зачётам, экзаменам и пересдачам",
            ),
            (
                "documents",
                "Справки и документы",
                "Заказ справок об обучении, выписок, договоров и архивных документов",
            ),
            (
                "payment",
                "Оплата обучения",
                "Вопросы по оплате, квитанциям, рассрочке и сверке платежей",
            ),
            (
                "lms_account",
                "Личный кабинет и LMS",
                "Доступ к личному кабинету, пароли, электронные курсы и зачётная книжка",
            ),
            (
                "admission",
                "Поступление и перевод",
                "Вопросы абитуриентов, приём документов, перевод и академический отпуск",
            ),
        ]

        with self._connect() as conn:
            cursor = conn.cursor()

            for code, title, description in topics_data:
                cursor.execute(
                    """
                    INSERT OR IGNORE INTO topics (code, title, description)
                    VALUES (?, ?, ?)
                    """,
                    (code, title, description),
                )

            cursor.execute("SELECT COUNT(*) AS cnt FROM knowledge_base")
            kb_count = cursor.fetchone()["cnt"]

            if kb_count == 0:
                cursor.execute("SELECT id, code FROM topics")
                topic_map = {row["code"]: row["id"] for row in cursor.fetchall()}

                kb_items = [
                    (
                        topic_map["schedule"],
                        "Где посмотреть расписание занятий и сессии?",
                        "расписание пары занятия сессия экзамен зачет пересдача когда",
                        "Расписание занятий и график сессии доступны в личном кабинете студента и электронной образовательной среде (LMS). Если расписание ещё не отображается, уточните номер группы и форму обучения — обращение можно направить в учебный отдел.",
                    ),
                    (
                        topic_map["documents"],
                        "Как заказать справку об обучении или справку-вызов?",
                        "справка вызов обучение документ заказать деканат печать подпись",
                        "Заказать справку об обучении или справку-вызов можно через раздел обращений в личном кабинете или в деканате/учебном офисе. Обычно при оформлении указываются ФИО, группа, цель получения справки и способ выдачи (электронный или в университете).",
                    ),
                    (
                        topic_map["payment"],
                        "Как оплатить обучение или оформить рассрочку?",
                        "оплата плата договор рассрочка квитанция счет платеж задолженность",
                        "Оплата обучения производится по реквизитам договора через личный кабинет или банковское приложение. По вопросам рассрочки, переноса сроков оплаты или проверки зачисления платежа рекомендуется обратиться в финансовый отдел / службу поддержки.",
                    ),
                    (
                        topic_map["lms_account"],
                        "Не могу войти в личный кабинет или забыл пароль",
                        "личный кабинет вход пароль логин доступ lms кабинет не заходит",
                        "При проблемах со входом в личный кабинет или LMS проверьте правильность логина и раскладки клавиатуры, а также воспользуйтесь функцией восстановления пароля. Если доступ заблокирован, подготовьте ФИО, учебную почту или номер договора для обращения в техподдержку.",
                    ),
                    (
                        topic_map["admission"],
                        "Как подать документы на поступление или перевод?",
                        "поступление абитуриент документы приемная комиссия перевод академ отпуск",
                        "По вопросам поступления, подачи документов, перевода из другого вуза или оформления академического отпуска можно обратиться в приёмную комиссию или деканат. Укажите интересующий уровень образования, направление подготовки и форму обучения для точной консультации.",
                    ),
                ]

                cursor.executemany(
                    """
                    INSERT INTO knowledge_base (topic_id, question_sample, keywords, answer_text)
                    VALUES (?, ?, ?, ?)
                    """,
                    kb_items,
                )

            conn.commit()

    def upsert_user(
        self, client_id: int, full_name: Optional[str], username: Optional[str]
    ) -> int:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO users (client_id, full_name, username, created_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(client_id) DO UPDATE SET
                    full_name = COALESCE(excluded.full_name, users.full_name),
                    username = COALESCE(excluded.username, users.username)
                """,
                (client_id, full_name, username, now),
            )
            cursor.execute(
                "SELECT id FROM users WHERE client_id = ?", (client_id,)
            )
            row = cursor.fetchone()
            conn.commit()
            return int(row["id"])

    def get_all_knowledge(self) -> list[sqlite3.Row]:
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT
                    kb.id,
                    kb.topic_id,
                    t.code AS topic_code,
                    t.title AS topic_title,
                    kb.question_sample,
                    kb.keywords,
                    kb.answer_text
                FROM knowledge_base kb
                JOIN topics t ON kb.topic_id = t.id
                """
            )
            return cursor.fetchall()

    def get_topics(self) -> list[sqlite3.Row]:
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, code, title, description FROM topics ORDER BY id")
            return cursor.fetchall()

    def log_request(
        self,
        user_id: int,
        topic_id: Optional[int],
        input_type: str,
        raw_text: str,
        matched_confidence: float,
        response_text: str,
    ) -> int:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO requests_log (
                    user_id, topic_id, input_type, raw_text,
                    matched_confidence, response_text, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    topic_id,
                    input_type,
                    raw_text,
                    matched_confidence,
                    response_text,
                    now,
                ),
            )
            conn.commit()
            return int(cursor.lastrowid)