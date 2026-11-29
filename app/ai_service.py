import json
import logging
from openai import OpenAI, OpenAIError
from pydantic import ValidationError
from app.config import settings
from app.schemas import AIClassificationResult

logger = logging.getLogger(name)

SYSTEM_PROMPT = """
You are a customer support AI classifier. Analyze the incoming customer message and return strictly a JSON object with:
- "category": one of ["order_status", "billing_refund", "technical_issue", "account_access", "general_inquiry", "other"]
- "requires_crm": boolean (true if order lookup, refund, account verification, or CRM agent escalation is needed; false otherwise)

Return valid JSON only without markdown formatting.
""".strip()


class AIService:
    def init(self) -> None:
        self.api_key = settings.openai_api_key
        self.model = settings.openai_model
        self.timeout = settings.openai_timeout
        self.client = OpenAI(api_key=self.api_key, timeout=self.timeout) if self.api_key else None

    def classify_message(self, message: str) -> AIClassificationResult:
        if not self.client or self.api_key == "your_openai_api_key_here":
            logger.warning("OPENAI_API_KEY not configured, using fallback classification")
            return self._fallback_classification(message)

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                temperature=0.0,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": message},
                ],
            )
            raw_content = response.choices[0].message.content or "{}"
            parsed_data = json.loads(raw_content)
            return AIClassificationResult.model_validate(parsed_data)

        except (OpenAIError, json.JSONDecodeError, ValidationError, Exception) as exc:
            logger.error("AI service error during classification: %s", exc)
            return AIClassificationResult(category="other", requires_crm=True)

    @staticmethod
    def _fallback_classification(message: str) -> AIClassificationResult:
        lower = message.lower()
        if any(word in lower for word in ("order", "delivery", "track", "shipment")):
            return AIClassificationResult(category="order_status", requires_crm=True)
        if any(word in lower for word in ("refund", "payment", "invoice", "charge", "bill")):
            return AIClassificationResult(category="billing_refund", requires_crm=True)
        if any(word in lower for word in ("error", "bug", "crash", "not working", "issue")):
            return AIClassificationResult(category="technical_issue", requires_crm=False)
        return AIClassificationResult(category="general_inquiry", requires_crm=False)


ai_service = AIService()
