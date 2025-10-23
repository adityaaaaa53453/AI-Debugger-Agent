import os
import subprocess
import json
import time
import sys

from dotenv import load_dotenv

load_dotenv()

try:
    import requests
except ImportError:
    print("The 'requests' library is not installed.")
    print("Please install it by running: pip install requests")
    sys.exit(1)


API_KEY = os.environ.get("GEMINI_API_KEY")
API_URL = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-09-2025:generateContent?key={API_KEY}"

# The system prompt is now more generic
SYSTEM_PROMPT = """You are an expert code debugging assistant, acting as an interactive AI terminal.
The user's first message will be a block of code.
Your first task is to analyze this code *statically* (without running it) to identify potential bugs, errors, or areas for improvement.
Respond with your analysis, pointing out where the errors might be and how to fix them.
After your initial analysis, the user will chat with you to understand the code, fix the bugs, or ask other questions.
Continue the conversation, helping the user debug and understand their code.
"""

def call_gemini(chat_history):
    """
    Calls the Gemini API with the current chat history and system prompt.
    Implements exponential backoff for retries.
    """
    if not API_KEY:
        print("Error: GEMINI_API_KEY environment variable not set.")
        print("Please set the variable and restart the script.")
        return None

    headers = {'Content-Type': 'application/json'}
    payload = {
        "contents": chat_history,
        "systemInstruction": {
            "parts": [{"text": SYSTEM_PROMPT}]
        }
    }

    max_retries = 5
    delay = 1 

    for attempt in range(max_retries):
        try:
            response = requests.post(API_URL, headers=headers, data=json.dumps(payload), timeout=60)
            
            response.raise_for_status() 

            result = response.json()

            if 'error' in result:
                print(f"Error from API: {result['error'].get('message', 'Unknown error')}")
                return None
            
            # Extract the text response
            if (result.get('candidates') and 
                result['candidates'][0].get('content') and
                result['candidates'][0]['content'].get('parts') and
                result['candidates'][0]['content']['parts'][0].get('text')):
                
                return result['candidates'][0]['content']['parts'][0]['text']
            else:
                print("Error: Invalid response structure from API.")
                print(f"Full response: {result}")
                return None

        except requests.exceptions.HTTPError as http_err:
            # Handle specific HTTP status codes if needed
            if response.status_code == 429:  # Too Many Requests
                print(f"Rate limited. Retrying in {delay}s... (Attempt {attempt + 1}/{max_retries})")
            elif response.status_code >= 500: # Server error
                print(f"Server error ({response.status_code}). Retrying in {delay}s... (Attempt {attempt + 1}/{max_retries})")
            else:
                print(f"HTTP error occurred: {http_err}")
                return None 
        
        except requests.exceptions.RequestException as e:
            print(f"An error occurred during API call: {e}")
            print(f"Retrying in {delay}s... (Attempt {attempt + 1}/{max_retries})")
        
        time.sleep(delay)
        delay *= 2  

    print(f"Failed to call Gemini API after {max_retries} attempts.")
    return None

def get_multiline_input(prompt_message):
    """
    Asks the user to paste multi-line text (for code, stdout, or stderr).
    Also handles 'exit' or 'quit' as the first line.
    """
    print(prompt_message)
    print("-----------------------------------------------------------------------")
    lines = []
    try:
        first_line = input()
        
        if first_line.strip().lower() in ['exit', 'quit']:
            return "exit"
        
        lines.append(first_line)
        
        while True:
            line = input()
            if line.strip().upper() == 'EOF':
                break
            lines.append(line)
            
    except EOFError:
        pass 
    print("-----------------------------------------------------------------------")
    return "\n".join(lines)

def start_debugger_chat(buggy_code):
    """
    Starts the interactive chat loop with the Gemini API.
    The first message is the code itself.
    """
    print("\n--- AI Debugger Chat ---")
    print("AI is analyzing your code...")
    print("Type 'exit' or 'quit' at any time to end the chat.")

    initial_prompt = buggy_code
    chat_history = [
        {"role": "user", "parts": [{"text": initial_prompt}]}
    ]

    while True:
        ai_response = call_gemini(chat_history)
        
        if ai_response:
            print(f"\nAI Assistant:\n{ai_response}\n")
            chat_history.append({"role": "model", "parts": [{"text": ai_response}]})
        else:
            print("\nAI Assistant: I'm sorry, I couldn't process that. Please try again.")

        try:
            user_message = input("You: ")
        except EOFError:
            print("\nExiting chat...")
            break
            
        if user_message.strip().lower() in ['exit', 'quit']:
            print("\nExiting chat. Goodbye!")
            break
            
        chat_history.append({"role": "user", "parts": [{"text": user_message}]})

def main():
    """
    Main function to run the AI Debugger.
    """
    print("--- Welcome to the AI Code Debugger ---")
    
    buggy_code = get_multiline_input("Paste your code here. Type 'EOF' on a new line when you're done.")
    
    if not buggy_code.strip():
        print("No code provided. Exiting.")
        return

    if buggy_code == "exit":
        print("Exiting.")
        return

    start_debugger_chat(buggy_code)

if __name__ == "__main__":
    main()

