import re
import json
from groq import Groq
from app.config import settings

class HarassmentClassifier:
    def __init__(self):
        # Local keyword lists for fallback matching
        self.categories_keywords = {
            "sexual_harassment": [
                r"\bsex(ual)?\b", r"\brape\b", r"\bmodesty\b", r"\btouch\b", 
                r"\bnude\b", r"\bnaked\b", r"\bboobs\b", r"\bass\b", r"\bbreast\b"
            ],
            "threats_stalking": [
                r"\bkill\b", r"\btrack\b", r"\bfollow\b", r"\bstalk\b", 
                r"\bwatch(ing)?\b", r"\bhurt\b", r"\bbeat\b", r"\bfind you\b", r"\bknow where you\b"
            ],
            "trolling_insults": [
                r"\bstupid\b", r"\bidiot\b", r"\bdumb\b", r"\bugly\b", 
                r"\bbitch\b", r"\bwhore\b", r"\bslut\b", r"\bhate\b", r"\bworthless\b"
            ],
            "doxxing_privacy": [
                r"\baddress\b", r"\bphone( number)?\b", r"\bleak\b", 
                r"\bexpose\b", r"\bpersonal details\b", r"\bip address\b", r"\bwhere do you live\b"
            ]
        }

    def analyze_text(self, text: str) -> dict:
        # Normalize input text
        cleaned_text = text.strip().lower()

        # If Groq Key is missing, run high-fidelity local keyword analyzer
        if not settings.groq_api_key or settings.groq_api_key.strip() == "":
            return self._local_analyze(text)

        # Groq API LLM Classification
        try:
            client = Groq(api_key=settings.groq_api_key)
            system_prompt = (
                "You are an API service that classifies input text for online or offline harassment and toxicity. "
                "You must perform classification and return the output in a strict, valid JSON format.\n\n"
                "JSON Structure:\n"
                "{\n"
                "  \"is_toxic\": bool,\n"
                "  \"toxicity_score\": float (0.0 to 1.0),\n"
                "  \"categories\": {\n"
                "    \"sexual_harassment\": float (0.0 to 1.0),\n"
                "    \"threats_stalking\": float (0.0 to 1.0),\n"
                "    \"trolling_insults\": float (0.0 to 1.0),\n"
                "    \"doxxing_privacy\": float (0.0 to 1.0)\n"
                "  },\n"
                "  \"explanation\": \"A clean 1-2 sentence comforting explanation of the text's contents in plain language without double asterisks or markdown.\",\n"
                "  \"suggested_action\": \"Short advice on what to do next (e.g. 'Preserve screenshots as legal evidence', 'High risk, trigger SOS Alarm', or 'Safe').\"\n"
                "}"
            )

            completion = client.chat.completions.create(
                model=settings.groq_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Analyze this text: \"{text}\""}
                ],
                response_format={"type": "json_object"},
                temperature=0.0,
                extra_body={"reasoning_effort": "low"},
            )

            response_content = completion.choices[0].message.content
            return json.loads(response_content)
        except Exception as e:
            print(f"Groq classification failed: {e}. Falling back to local rules.")
            return self._local_analyze(text)

    def _local_analyze(self, text: str) -> dict:
        cleaned_text = text.lower()
        scores = {cat: 0.0 for cat in self.categories_keywords.keys()}
        
        # Search for keyword matches
        match_count = 0
        for category, patterns in self.categories_keywords.items():
            matches = 0
            for pattern in patterns:
                if re.search(pattern, cleaned_text):
                    matches += 1
            if matches > 0:
                # Score escalates based on matches count, capped at 0.95
                scores[category] = min(0.3 + (matches * 0.25), 0.95)
                match_count += matches

        # Calculate total toxicity score
        max_score = max(scores.values()) if scores else 0.0
        toxicity_score = min(max_score + (match_count * 0.05), 0.98) if match_count > 0 else 0.05
        is_toxic = toxicity_score >= 0.45

        # Choose top category for targeted explanation
        top_category = None
        if is_toxic:
            top_category = max(scores, key=scores.get)

        # Formulate human explanation
        if is_toxic:
            category_names = {
                "sexual_harassment": "explicit sexual remarks",
                "threats_stalking": "threatening or stalking behavior",
                "trolling_insults": "offensive insults or trolling",
                "doxxing_privacy": "privacy threat or attempts to expose personal information"
            }
            explanation = f"This message appears to contain {category_names[top_category]}. Please be careful."
            
            if top_category == "threats_stalking":
                suggested_action = "High safety risk. Recommend logging evidence and triggering SOS Alarm if in danger."
            elif top_category == "sexual_harassment":
                suggested_action = "Preserve screenshots as evidence and report via SafeSaathi Legal Aid/POSH panel."
            else:
                suggested_action = "Document this communication and block the sender from further contact."
        else:
            explanation = "No specific harassment patterns or safety threats were detected in the text."
            suggested_action = "Safe to read. No urgent precautions are needed."

        return {
            "is_toxic": is_toxic,
            "toxicity_score": round(toxicity_score, 2),
            "categories": {cat: round(val, 2) for cat, val in scores.items()},
            "explanation": explanation,
            "suggested_action": suggested_action
        }
