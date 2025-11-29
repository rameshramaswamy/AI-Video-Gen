import re
import logging

logger = logging.getLogger(__name__)

class SecurityService:
    def __init__(self):
        # Compiled regex patterns for speed
        self.patterns = {
            "email": re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'),
            "phone": re.compile(r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b'),
            "ssn_us": re.compile(r'\b\d{3}-\d{2}-\d{4}\b'),
            # Australian TFN (simplified)
            "tfn_au": re.compile(r'\b\d{3}\s?\d{3}\s?\d{3}\b') 
        }

    def sanitize_input(self, text: str) -> str:
        """
        Redacts PII from text before it is sent to AI models.
        """
        sanitized_text = text
        redacted_count = 0

        for p_type, pattern in self.patterns.items():
            matches = pattern.findall(sanitized_text)
            if matches:
                redacted_count += len(matches)
                sanitized_text = pattern.sub(f"[REDACTED_{p_type.upper()}]", sanitized_text)
        
        if redacted_count > 0:
            logger.warning(f"🛡️ Security: Redacted {redacted_count} PII items from input brief.")
            
        return sanitized_text