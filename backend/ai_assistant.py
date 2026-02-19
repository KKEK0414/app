import os
import logging
from dotenv import load_dotenv
from emergentintegrations.llm.chat import LlmChat, UserMessage

logger = logging.getLogger(__name__)

load_dotenv()

class AIAssistant:
    def __init__(self):
        self.api_key = os.environ.get('EMERGENT_LLM_KEY', '')
        self.system_message = """You are an expert programming assistant integrated into LiveCode+, a collaborative code editor.

Your capabilities:
- Explain code and concepts clearly
- Detect bugs and suggest fixes
- Provide code optimization suggestions
- Estimate time and space complexity
- Convert natural language descriptions to code
- Suggest test cases
- Help with debugging

Be concise, accurate, and helpful. Always consider the programming language context when provided."""
    
    async def get_response(self, user_message: str, code_context: str = None, language: str = None) -> str:
        try:
            session_id = "ai_assistant_session"
            chat = LlmChat(
                api_key=self.api_key,
                session_id=session_id,
                system_message=self.system_message
            )
            chat.with_model("gemini", "gemini-3-flash-preview")
            
            full_message = user_message
            if code_context:
                full_message = f"Current code ({language or 'unknown'}):\n```\n{code_context}\n```\n\nUser query: {user_message}"
            
            message = UserMessage(text=full_message)
            response = await chat.send_message(message)
            
            return response
        except Exception as e:
            logger.error(f"AI Assistant error: {e}")
            return f"I apologize, but I encountered an error: {str(e)}. Please try again."

ai_assistant = AIAssistant()