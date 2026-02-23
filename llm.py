import os
from dotenv import load_dotenv

load_dotenv()

# We only initialize if the API key exists, otherwise we fallback
api_key = os.environ.get("GEMINI_API_KEY")
model_name = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
client = None

if api_key:
    try:
        from google import genai
        client = genai.Client(api_key=api_key)
    except ImportError:
        pass

async def summarize_markdown(markdown_content: str, max_chars: int = 24000) -> str:
    """
    Sends massive markdown documents to Gemini to be intelligently compressed.
    """
    if not client:
        # If the user hasn't set up the API key, just perform naive truncation 
        # so the server doesn't crash.
        return markdown_content[:max_chars] + "\n\n...[Content truncated to fit context limits (Configure GEMINI_API_KEY for intelligent summarization)]..."

    prompt = f"""
    You are a technical proxy server. I am sending you a massive Markdown documentation page that is too large for downstream LLMs to process efficiently. 
    
    Your goal is to intelligently compress this page into a dense, highly technical summary that preserves ALL:
    - Code blocks and examples
    - API endpoints, parameters, and return types
    - Step-by-step instructions
    - Type definitions
    
    You must REMOVE:
    - Marketing fluff and introductory paragraphs
    - Repetitive examples
    - "Why use X" sections
    - Community links, author bios, and footer data
    
    Compress the following Markdown:
    
    {markdown_content}
    """
    
    try:
        response = await client.aio.models.generate_content(
            model=model_name,
            contents=prompt,
        )
        return response.text
    except Exception as e:
        # If Gemini fails (e.g., quota exceeded), gracefully fallback to truncation
        return markdown_content[:max_chars] + f"\n\n...[Content truncated (Gemini Summarization Failed: {e})]..."
