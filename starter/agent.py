from __future__ import annotations

import json
import math
import re
import sqlite3
from pathlib import Path

import numpy as np
import torch
from tqdm import tqdm
from transformers import AutoModel, AutoTokenizer


TOKEN_RE = re.compile(r"[a-z0-9]+", re.IGNORECASE)

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "for", "from",
    "i", "in", "is", "it", "me", "my", "of", "on", "or", "please", "some",
    "that", "the", "this", "to", "want", "with", "would", "you", "looking",
    # Conversation-policy boilerplate. These words describe the dialogue rather
    # than the requested product and otherwise pollute BM25's protected head.
    "actually", "additional", "ask", "attribute", "don", "earlier", "exploring",
    "have", "ignore", "judgment", "key", "matters", "need", "options", "other",
    "preference", "quite", "requirement", "right", "specific", "still", "those",
    "use", "what", "yet", "your",
}

MODEL_NAME = "hyp1231/blair-roberta-base"

BM25_CANDIDATES = 100
DENSE_CANDIDATES = 100

RRF_K = 60
BM25_PROTECTED_HEAD = 3
CLARIFICATION_ATTRIBUTE = "other"
POPULARITY_RERANK_WEIGHT = 0.75

OVERRIDE_RE = re.compile(
    r"\b(?:actually|instead)\b.*\b(?:ignore|need|prefer|want)\b",
    re.IGNORECASE,
)

NO_INFORMATION_RE = re.compile(
    r"not quite right yet|i don't have (?:an additional )?preference",
    re.IGNORECASE,
)


# =========================================================
# 一些表示“明确购买约束”的词
# =========================================================

CONSTRAINT_WORDS = {
    # 价格
    "budget", "price", "under", "below", "less", "maximum", "max",

    # 尺码
    "size", "small", "medium", "large", "xl", "xxl",

    # 属性
    "color", "colour", "material", "brand",

    # 常见颜色
    "black", "white", "red", "blue", "green",
    "pink", "brown", "gray", "grey", "purple",
    "yellow", "orange", "beige",

    # 常见材料
    "cotton", "leather", "wool", "polyester",
    "silk", "denim", "nylon",

    # 性别 / 人群约束
    "men", "mens", "women", "womens",
    "boys", "girls", "kids",
}


# =========================================================
# 表示用户需求比较模糊的表达
# =========================================================

VAGUE_PHRASES = {
    "something",
    "anything",
    "recommend",
    "recommendation",
    "suggest",
    "suggestion",
    "not sure",
    "surprise me",
    "gift",
    "ideas",
    "idea",
}


def _text(value: object) -> str:
    """把不同格式的商品字段转换成普通字符串。"""

    if value is None:
        return ""

    if isinstance(value, dict):
        return " ".join(
            f"{key} {item}"
            for key, item in value.items()
        )

    if isinstance(value, list):
        return " ".join(
            str(item)
            for item in value
        )

    return str(value)


def _terms(text: str) -> list[str]:
    """提取搜索关键词。"""

    return [
        token.lower()
        for token in TOKEN_RE.findall(text)
        if len(token) > 1
        and token.lower() not in STOPWORDS
    ]


class Agent:
    """
    V5.9 experiment

    Conversation Memory
    + BM25
    + BLaIR Dense Retrieval
    + Query-aware Dynamic Weighted RRF
    + BM25 Top-N Head Protection
    + Active Clarification
    + Dialogue-boilerplate stopword filtering for BM25
    + Cross-turn recommendation diversification
    + No-information turn filtering
    + BM25-only exploration after constraints are exhausted
    + In-list popularity prior
    """

    def __init__(
        self,
        catalog_path: str | Path = "data/catalog.jsonl",
    ) -> None:

        self.catalog_path = Path(catalog_path)

        # =====================================================
        # Session Memory
        # =====================================================

        self._sessions: set[str] = set()
        self._history: dict[str, list[str]] = {}
        self._shown_asins: dict[str, set[str]] = {}

        # =====================================================
        # SQLite BM25
        # =====================================================

        self.connection = sqlite3.connect(":memory:")

        # 商品 ASIN
        self.product_asins: list[str] = []

        # 商品文本，用于 BLaIR
        self.product_texts: list[str] = []

        # Quality-adjusted review-count prior, used only to reorder an already
        # chosen recommendation set. It never changes Top-10 membership.
        self.product_popularity: dict[str, float] = {}

        self._build_index()

        # =====================================================
        # BLaIR
        # =====================================================

        self.device = torch.device(
            "cuda"
            if torch.cuda.is_available()
            else "cpu"
        )

        print(f"BLaIR device: {self.device}")

        self.tokenizer = AutoTokenizer.from_pretrained(
            MODEL_NAME
        )

        self.model = AutoModel.from_pretrained(
            MODEL_NAME
        )

        self.model.to(self.device)
        self.model.eval()

        # =====================================================
        # Embedding Cache
        # =====================================================

        self.embedding_path = Path(
            "data/blair_product_embeddings.npy"
        )

        self.asin_path = Path(
            "data/blair_product_asins.json"
        )

        self.product_embeddings = (
            self._load_or_build_embeddings()
        )

    # =========================================================
    # 建立商品索引
    # =========================================================

    def _build_index(self) -> None:

        cursor = self.connection.cursor()

        cursor.execute(
            "CREATE VIRTUAL TABLE products USING fts5("
            "parent_asin UNINDEXED, "
            "title, "
            "categories, "
            "features, "
            "details, "
            "store, "
            "description, "
            "tokenize='unicode61 remove_diacritics 2'"
            ")"
        )

        batch: list[
            tuple[str, str, str, str, str, str, str]
        ] = []

        with self.catalog_path.open(
            encoding="utf-8"
        ) as handle:

            for line in handle:

                product = json.loads(line)

                asin = str(
                    product["parent_asin"]
                )

                title = _text(
                    product.get("title")
                )

                categories = _text(
                    product.get("categories")
                )

                features = _text(
                    product.get("features")
                )

                details = _text(
                    product.get("details")
                )

                store = _text(
                    product.get("store")
                )

                description = _text(
                    product.get("description")
                )

                try:
                    rating_number = max(
                        0.0,
                        float(
                            product.get(
                                "rating_number",
                                0,
                            )
                            or 0
                        ),
                    )
                except (TypeError, ValueError):
                    rating_number = 0.0

                try:
                    average_rating = min(
                        5.0,
                        max(
                            1.0,
                            float(
                                product.get(
                                    "average_rating",
                                    5.0,
                                )
                                or 5.0
                            ),
                        ),
                    )
                except (TypeError, ValueError):
                    average_rating = 5.0

                # Interpret the 1-5 star scale as the fraction of review-count
                # evidence that should contribute to the popularity prior. A
                # missing rating preserves the V5.3 review-count behavior.
                quality_fraction = (
                    average_rating - 1.0
                ) / 4.0

                self.product_popularity[
                    asin
                ] = math.log1p(
                    rating_number
                    * quality_fraction
                )

                # -----------------------------
                # BM25
                # -----------------------------

                batch.append(
                    (
                        asin,
                        title,
                        categories,
                        features,
                        details,
                        store,
                        description,
                    )
                )

                # -----------------------------
                # BLaIR
                # -----------------------------

                self.product_asins.append(
                    asin
                )

                product_text = " ".join(
                    [
                        title,
                        categories,
                        features,
                        details,
                        description,
                    ]
                )

                self.product_texts.append(
                    product_text
                )

                if len(batch) >= 1000:

                    cursor.executemany(
                        "INSERT INTO products "
                        "VALUES (?, ?, ?, ?, ?, ?, ?)",
                        batch,
                    )

                    batch.clear()

        if batch:

            cursor.executemany(
                "INSERT INTO products "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                batch,
            )

        self.connection.commit()

    # =========================================================
    # BLaIR Encoding
    # =========================================================

    def _encode(
        self,
        texts: list[str],
        batch_size: int = 64,
    ) -> np.ndarray:

        all_embeddings = []

        for start in tqdm(
            range(
                0,
                len(texts),
                batch_size,
            ),
            desc="BLaIR encoding",
        ):

            batch_texts = texts[
                start:start + batch_size
            ]

            inputs = self.tokenizer(
                batch_texts,
                padding=True,
                truncation=True,
                max_length=256,
                return_tensors="pt",
            )

            inputs = {
                key: value.to(self.device)
                for key, value in inputs.items()
            }

            with torch.no_grad():

                outputs = self.model(
                    **inputs,
                    return_dict=True,
                )

                # CLS embedding
                embeddings = (
                    outputs.last_hidden_state[:, 0]
                )

                # L2 normalization
                embeddings = (
                    embeddings
                    / embeddings.norm(
                        dim=1,
                        keepdim=True,
                    )
                )

            all_embeddings.append(
                embeddings
                .cpu()
                .numpy()
                .astype(np.float32)
            )

        return np.vstack(
            all_embeddings
        )

    # =========================================================
    # 加载 / 创建商品 Embeddings
    # =========================================================

    def _load_or_build_embeddings(
        self,
    ) -> np.ndarray:

        if (
            self.embedding_path.exists()
            and self.asin_path.exists()
        ):

            print(
                "Loading cached BLaIR "
                "product embeddings..."
            )

            with self.asin_path.open(
                encoding="utf-8"
            ) as handle:

                cached_asins = json.load(
                    handle
                )

            embeddings = np.load(
                self.embedding_path
            )

            if (
                cached_asins == self.product_asins
                and embeddings.shape[0]
                == len(self.product_asins)
            ):

                return embeddings

            print(
                "Embedding cache mismatch. "
                "Rebuilding..."
            )

        print(
            "Building BLaIR embeddings "
            "for 50,000 products..."
        )

        embeddings = self._encode(
            self.product_texts
        )

        np.save(
            self.embedding_path,
            embeddings,
        )

        with self.asin_path.open(
            "w",
            encoding="utf-8",
        ) as handle:

            json.dump(
                self.product_asins,
                handle,
            )

        print(
            "BLaIR embeddings saved."
        )

        return embeddings

    # =========================================================
    # Reset
    # =========================================================

    def reset(
        self,
        session_id: str,
        user_profile: dict,
    ) -> None:

        self._sessions.add(
            session_id
        )

        self._history[
            session_id
        ] = []
        self._shown_asins[
            session_id
        ] = set()

    # =========================================================
    # V2.2 核心：
    # 判断当前 Query 应该更相信 BM25 还是 BLaIR
    # =========================================================

    def _choose_weights(
        self,
        conversation_text: str,
        user_message: str,
    ) -> tuple[float, float]:

        current_lower = user_message.lower()

        current_terms = set(
            _terms(user_message)
        )

        conversation_terms = set(
            _terms(conversation_text)
        )

        specificity_score = 0

        # -----------------------------------------------------
        # 1. 出现数字
        # 例如：
        # $100
        # size 8
        # -----------------------------------------------------

        if re.search(
            r"\b\d+(?:\.\d+)?\b",
            user_message,
        ):
            specificity_score += 2

        # -----------------------------------------------------
        # 2. 出现货币符号
        # -----------------------------------------------------

        if any(
            symbol in user_message
            for symbol in ["$", "£", "€"]
        ):
            specificity_score += 1

        # -----------------------------------------------------
        # 3. 明确属性约束
        # -----------------------------------------------------

        constraint_count = len(
            current_terms
            & CONSTRAINT_WORDS
        )

        specificity_score += min(
            constraint_count,
            2,
        )

        # -----------------------------------------------------
        # 4. 整个对话已经积累了很多有效关键词
        # -----------------------------------------------------

        if len(conversation_terms) >= 8:
            specificity_score += 1

        # -----------------------------------------------------
        # 判断有没有模糊表达
        # -----------------------------------------------------

        vague = any(
            phrase in current_lower
            for phrase in VAGUE_PHRASES
        )

        # -----------------------------------------------------
        # 情况 A：
        # 很具体
        #
        # 更相信 BM25
        # -----------------------------------------------------

        if specificity_score >= 3:

            return 3.0, 1.0

        # -----------------------------------------------------
        # 情况 B：
        # 明显比较模糊
        #
        # 给 BLaIR 更多话语权
        # -----------------------------------------------------

        if vague and specificity_score == 0:

            return 1.0, 1.0

        # -----------------------------------------------------
        # 情况 C：
        # 用户当前只说了很少的信息
        #
        # 例如：
        # "for travelling"
        # "comfortable"
        # -----------------------------------------------------

        if (
            len(current_terms) <= 2
            and specificity_score == 0
        ):

            return 1.0, 1.0

        # -----------------------------------------------------
        # 默认情况
        #
        # 使用 V2.1 已验证有效的 2:1
        # -----------------------------------------------------

        return 2.0, 1.0

    # =========================================================
    # BM25 Search
    # =========================================================

    def _bm25_search(
        self,
        conversation_text: str,
        candidate_count: int,
    ) -> list[str]:

        unique_terms = list(
            dict.fromkeys(
                _terms(
                    conversation_text
                )
            )
        )[:40]

        expression = " OR ".join(
            f'"{term}"'
            for term in unique_terms
        )

        if not expression:
            return []

        rows = self.connection.execute(
            "SELECT parent_asin "
            "FROM products "
            "WHERE products MATCH ? "
            "ORDER BY bm25("
            "products, "
            "0.0, "
            "6.0, "
            "4.0, "
            "2.5, "
            "2.5, "
            "1.5, "
            "1.0"
            ") "
            "LIMIT ?",
            (
                expression,
                candidate_count,
            ),
        ).fetchall()

        return [
            str(row[0])
            for row in rows
        ]

    # =========================================================
    # BLaIR Dense Search
    # =========================================================

    def _dense_search(
        self,
        conversation_text: str,
        candidate_count: int,
    ) -> list[str]:

        query_embedding = self._encode(
            [conversation_text],
            batch_size=1,
        )[0]

        # embedding 已经归一化
        # dot product = cosine similarity

        scores = (
            self.product_embeddings
            @ query_embedding
        )

        candidate_count = min(
            candidate_count,
            len(scores),
        )

        indices = np.argpartition(
            scores,
            -candidate_count,
        )[-candidate_count:]

        indices = indices[
            np.argsort(
                scores[indices]
            )[::-1]
        ]

        return [
            self.product_asins[index]
            for index in indices
        ]

    # =========================================================
    # Dynamic Weighted RRF
    # =========================================================

    def _rrf_fusion(
        self,
        bm25_results: list[str],
        dense_results: list[str],
        top_k: int,
        bm25_weight: float,
        dense_weight: float,
    ) -> list[str]:

        scores: dict[str, float] = {}

        # -----------------------------------------------------
        # BM25
        # -----------------------------------------------------

        for rank, asin in enumerate(
            bm25_results,
            start=1,
        ):

            scores[asin] = (
                scores.get(
                    asin,
                    0.0,
                )
                + bm25_weight
                / (RRF_K + rank)
            )

        # -----------------------------------------------------
        # BLaIR
        # -----------------------------------------------------

        for rank, asin in enumerate(
            dense_results,
            start=1,
        ):

            scores[asin] = (
                scores.get(
                    asin,
                    0.0,
                )
                + dense_weight
                / (RRF_K + rank)
            )

        ranked = sorted(
            scores.items(),
            key=lambda item: item[1],
            reverse=True,
        )

        # Preserve BM25's strongest lexical matches before allowing dense
        # retrieval to expand and reorder the remaining recommendation slots.
        protected = list(
            dict.fromkeys(
                bm25_results[
                    :BM25_PROTECTED_HEAD
                ]
            )
        )[:top_k]

        protected_set = set(
            protected
        )

        remaining = [
            asin
            for asin, _ in ranked
            if asin not in protected_set
        ]

        return (
            protected
            + remaining[
                :top_k - len(protected)
            ]
        )

    # =========================================================
    # Popularity reranking inside the selected recommendation set
    # =========================================================

    def _popularity_rerank(
        self,
        asins: list[str],
    ) -> list[str]:

        ranked = sorted(
            enumerate(asins),
            key=lambda item: (
                -item[0]
                + POPULARITY_RERANK_WEIGHT
                * self.product_popularity.get(
                    item[1],
                    0.0,
                )
            ),
            reverse=True,
        )

        return [
            asin
            for _, asin in ranked
        ]

    # =========================================================
    # Respond
    # =========================================================

    def respond(
        self,
        session_id: str,
        user_message: str,
        turn: int,
        top_k: int,
    ) -> dict:

        if session_id not in self._sessions:

            raise RuntimeError(
                "reset must be called "
                "before respond"
            )

        shown_asins = self._shown_asins[
            session_id
        ]
        no_information = bool(
            NO_INFORMATION_RE.search(
                user_message
            )
        )

        # Products shown before an explicit intent change must be eligible again
        # under the new intent. In ordinary sessions, a previously shown target
        # would already have ended evaluation, so suppressing repeats is safe.
        if OVERRIDE_RE.search(user_message):
            shown_asins.clear()

        # =====================================================
        # Conversation Memory
        # =====================================================

        if not no_information:
            self._history[
                session_id
            ].append(
                user_message
            )

        conversation_text = " ".join(
            self._history[
                session_id
            ]
        )

        # =====================================================
        # V2.2：
        # 动态决定 BM25 / BLaIR 权重
        # =====================================================

        bm25_weight, dense_weight = (
            self._choose_weights(
                conversation_text,
                user_message,
            )
        )

        # =====================================================
        # BM25
        # =====================================================

        bm25_results = (
            self._bm25_search(
                conversation_text,
                BM25_CANDIDATES,
            )
        )

        # =====================================================
        # BLaIR
        # =====================================================

        dense_results = (
            self._dense_search(
                conversation_text,
                DENSE_CANDIDATES,
            )
        )

        # =====================================================
        # Dynamic Hybrid Fusion
        # =====================================================

        if no_information:
            candidate_asins = bm25_results
        else:
            candidate_pool_size = min(
                len(
                    set(bm25_results)
                    | set(dense_results)
                ),
                top_k + len(shown_asins),
            )

            candidate_asins = (
                self._rrf_fusion(
                    bm25_results,
                    dense_results,
                    candidate_pool_size,
                    bm25_weight,
                    dense_weight,
                )
            )

        final_asins = [
            asin
            for asin in candidate_asins
            if asin not in shown_asins
        ][:top_k]

        final_asins = self._popularity_rerank(
            final_asins
        )

        shown_asins.update(
            final_asins
        )

        recommendations = [
            {
                "parent_asin": asin
            }
            for asin in final_asins
        ]

        return {
            "message":
                "What else matters most for this product?",

            "ask_attribute":
                CLARIFICATION_ATTRIBUTE,

            "recommendations":
                recommendations,

            "usage": {
                "prompt_tokens": 0,
                "completion_tokens": 0,
            },
        }
