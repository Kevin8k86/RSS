import re
import time
from typing import Dict, Any
import requests
from bs4 import BeautifulSoup


def clean_text_from_html(html_content: str, max_chars: int = 1500) -> str:
    """Extract plain text from HTML and truncate for fast, high-accuracy evaluation."""
    if not html_content:
        return ""
    soup = BeautifulSoup(html_content, "html.parser")
    for s in soup(["script", "style", "nav", "footer", "aside"]):
        s.extract()
    text = soup.get_text(separator=" ", strip=True)
    text = re.sub(r"\s+", " ", text)
    return text[:max_chars]


DECISION_QUESTIONS = {
    "is_fluff": {
        "type": "noul",
        "instructions": (
            "这篇文章是否属于低质灌水、厂商公关软文、促销优惠广告、"
            "情绪煽动型标题党，或缺乏实质细节的碎片化快讯？"
        ),
    },
    "quality": {
        "type": "score",
        "instructions": (
            "作为资深科技、财经与时政主编，综合评估这篇文章的信息密度、"
            "事实扎实度、分析深度与长期阅读价值。"
        ),
        "criteria": [
            "垃圾水文：公关软文、促销广告、情绪标题党或无实质内容的碎片播报",
            "普通快讯：常规动态或数字搬运，缺乏背景梳理与深度分析",
            "中规中矩：有一定事实整理和可读性，但缺乏独家视角或深入拆解",
            "优质深度：扎实的数据复盘、技术/商业拆解、行业内幕或有价值的时政财经分析",
            "顶级必读：极高信息密度、深刻原创洞察或影响深远的重大深度报道",
        ],
    },
}


class ContentEvaluator:
    """Fast, zero-output-token article evaluator powered by Gemini Decisions API."""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta/decisions",
        model: str = "gemini-decision-2",
        fluff_threshold: float = 0.5,
    ):
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self.fluff_threshold = fluff_threshold
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Content-Type": "application/json",
                "x-goog-api-key": self.api_key,
            }
        )

    def _call_with_retry(self, payload: Dict[str, Any], retries: int = 3) -> Dict[str, Any]:
        last_err = None
        for attempt in range(retries):
            try:
                resp = self.session.post(self.base_url, json=payload, timeout=30)
                if resp.status_code == 200:
                    return resp.json()
                last_err = RuntimeError(f"HTTP {resp.status_code}: {resp.text[:300]}")
                if resp.status_code in (400, 401, 403):
                    raise last_err
            except Exception as e:
                last_err = e
                if isinstance(e, RuntimeError) and any(
                    code in str(e) for code in ("HTTP 400", "HTTP 401", "HTTP 403")
                ):
                    raise
            time.sleep((attempt + 1) * 2)
        raise last_err

    def evaluate(self, title: str, content: str, score_threshold: float = 6.5) -> Dict[str, Any]:
        clean_content = clean_text_from_html(content, max_chars=1500)

        if len(clean_content) < 30 and len(title) < 15:
            return {
                "score": 0.0,
                "keep": False,
                "reason": "",
            }

        input_text = f"标题：{title}\n\n正文节选：\n{clean_content}"
        payload = {
            "model": self.model,
            "input": input_text,
            "questions": DECISION_QUESTIONS,
        }

        try:
            data = self._call_with_retry(payload, retries=3)
            answers = data.get("answers", {})
            quality_ans = answers.get("quality", {})
            fluff_ans = answers.get("is_fluff", {})

            raw_score = float(quality_ans.get("score", 0.0))  # 0.0 ~ 4.0
            score_10 = round((raw_score / 4.0) * 10.0, 1)
            fluff_prob = float(fluff_ans.get("noul", 0.0))

            keep = (fluff_prob < self.fluff_threshold) and (score_10 >= score_threshold)
            return {
                "score": score_10,
                "fluff_prob": round(fluff_prob, 3),
                "keep": keep,
                "reason": "",
            }
        except Exception as e:
            return {
                "score": 0.0,
                "keep": False,
                "reason": f"评估异常: {str(e)}",
                "error": True,
            }
