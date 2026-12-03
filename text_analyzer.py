import re
import sqlite3
from dataclasses import dataclass
from typing import Optional

@dataclass
class AnalysisResult:
    topic_id: Optional[int]
    topic_title: str
    confidence: float
    response_text: str

class TextAnalyzer:
    STOP_WORDS = {
        "и",
        "или",
        "в",
        "во",
        "на",
        "по",
        "с",
        "со",
        "к",
        "ко",
        "из",
        "у",
        "о",
        "об",
        "от",
        "для",
        "за",
        "при",
        "как",
        "что",
        "где",
        "когда",
        "какие",
        "какой",
        "какая",
        "мне",
        "мой",
        "моя",
        "мои",
        "меня",
        "подскажите",
        "скажите",
        "пожалуйста",
        "нужно",
        "нужен",
        "нужна",
    }

    GREETING_TOKENS = {
        "привет",
        "приветик",
        "здравствуй",
        "здравствуйте",
        "добр",
        "вечер",
        "утро",
        "день",
        "дела",
        "делишк",
        "хай",
        "ку",
    }

    THANKS_TOKENS = {
        "спасиб",
        "благодар",
        "сябк",
        "отличн",
        "понятн",
        "ясн",
    }

    def __init__(self, min_confidence: float = 0.35):
        self.min_confidence = min_confidence

    @staticmethod
    def normalize_text(text: str) -> str:
        cleaned = text.lower().replace("ё", "е")
        cleaned = re.sub(r"[^a-zа-я0-9\s]", " ", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        return cleaned

    @classmethod
    def _stem_ru(cls, word: str) -> str:
        if len(word) <= 4:
            return word
        return re.sub(
            r"(ами|ями|ого|ему|ому|ыми|ими|ах|ях|ов|ев|ей|ий|ый|ой|ая|яя|ое|ее|ые|ие|у|ю|а|я|ы|и|е|о)$",
            "",
            word,
        ) or word

    @classmethod
    def _tokenize(cls, text: str) -> set[str]:
        words = text.split()
        tokens = set()
        for w in words:
            if len(w) < 2 or w in cls.STOP_WORDS:
                continue
            tokens.add(cls._stem_ru(w))
        return tokens

    def _check_smalltalk(self, normalized_query: str) -> Optional[AnalysisResult]:
        raw_words = [w for w in normalized_query.split() if w]
        if not raw_words:
            return None

        stemmed_set = {self._stem_ru(w) for w in raw_words}

        if len(raw_words) <= 4 and (stemmed_set & self.GREETING_TOKENS):
            return AnalysisResult(
                topic_id=None,
                topic_title="Приветствие",
                confidence=1.0,
                response_text=(
                    "Здравствуйте! Я справочный ассистент Университета «Синергия». "
                    "Подскажите, какой вопрос вас интересует: расписание и сессия, справки и документы, "
                    "оплата обучения, личный кабинет/LMS или поступление и перевод?"
                ),
            )

        if len(raw_words) <= 3 and (stemmed_set & self.THANKS_TOKENS):
            return AnalysisResult(
                topic_id=None,
                topic_title="Благодарность",
                confidence=1.0,
                response_text="Пожалуйста! Если появятся ещё вопросы по учёбе, расписанию или документам — обращайтесь.",
            )

        return None

    def analyze(self, user_text: str, kb_rows: list[sqlite3.Row]) -> AnalysisResult:
        normalized_query = self.normalize_text(user_text)

        smalltalk_result = self._check_smalltalk(normalized_query)
        if smalltalk_result is not None:
            return smalltalk_result

        query_tokens = self._tokenize(normalized_query)

        if not query_tokens or not kb_rows:
            return AnalysisResult(
                topic_id=None,
                topic_title="Не определена",
                confidence=0.0,
                response_text=(
                    "Не удалось распознать суть вопроса. Уточните запрос "
                    "(например: расписание, справка, оплата обучения, личный кабинет или поступление)."
                ),
            )

        best_score = 0.0
        best_row: Optional[sqlite3.Row] = None

        for row in kb_rows:
            normalized_keywords = self.normalize_text(row["keywords"])
            normalized_sample = self.normalize_text(row["question_sample"])

            kw_tokens = self._tokenize(normalized_keywords)
            sample_tokens = self._tokenize(normalized_sample)
            target_tokens = kw_tokens | sample_tokens

            if not target_tokens:
                continue

            overlap = query_tokens & target_tokens
            if not overlap:
                continue

            query_coverage = len(overlap) / len(query_tokens)
            kw_hit = any(tok in kw_tokens for tok in overlap)
            score = query_coverage * (0.85 if kw_hit else 0.65)

            if len(overlap) >= 2:
                score = min(1.0, score + 0.15)

            if score > best_score:
                best_score = score
                best_row = row

        confidence = round(min(1.0, best_score), 2)

        if best_row is not None and confidence >= self.min_confidence:
            formatted_answer = (
                f"<b>Тема:</b> {best_row['topic_title']}\n"
                f"<b>Уверенность анализа:</b> {int(confidence * 100)}%\n\n"
                f"{best_row['answer_text']}"
            )
            return AnalysisResult(
                topic_id=int(best_row["topic_id"]),
                topic_title=str(best_row["topic_title"]),
                confidence=confidence,
                response_text=formatted_answer,
            )

        return AnalysisResult(
            topic_id=None,
            topic_title="Требуется уточнение / оператор",
            confidence=confidence,
            response_text=(
                "Я проанализировал ваш запрос, но не нашёл достаточно точного совпадения в базе знаний. "
                "Попробуйте сформулировать вопрос иначе или уточните тему (расписание, справки, оплата, личный кабинет, поступление)."
            ),
        )