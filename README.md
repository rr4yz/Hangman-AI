AI HANGMAN WEB APP

An interactive, AI-powered Hangman web game built with Python, Streamlit, Google Gemini AI, and Neon PostgreSQL. Players can compete on a live global leaderboard, track their personal win rates, and unlock clues while guessing fresh AI-generated words.

FEATURES

• Dynamic AI Word Generation: Uses Google Gemini AI to generate unique, non-repeating words and custom hints across multiple categories (plus a Surprise Mode).
• Persistent Cloud Database: Backed by Neon PostgreSQL to permanently store player profiles, custom words, and game history.
• Live Leaderboard & Player Stats: Tracks games played, wins, win percentage, total score, and the last 5 matches for every player.
• Smart Hint System: Automatically reveals a helpful clue after 3 wrong guesses.
• Offline Fallback: Seamlessly pulls from built-in starter words if the AI service is temporarily busy.

TECH STACK

• Frontend & Hosting: Streamlit / Streamlit Community Cloud
• Backend Language: Python 3
• AI Integration: Google GenAI SDK (Gemini 2.5 Flash)
• Database: Neon PostgreSQL (via psycopg2)

PROJECT STRUCTURE

• app.py             : Main Streamlit application, game logic, and database queries.
• requirements.txt   : Required Python dependencies for cloud deployment.
• README.txt         : Project documentation and setup instructions.

DEPLOYMENT & SETUP

1. Store app.py and requirements.txt in a private GitHub repository.
2. Connect the repository to Streamlit Community Cloud.
3. Add the following credentials inside Streamlit App Settings -> Secrets:DATABASE_URL = "your-neon-postgresql-connection-string"
GEMINI_API_KEY = "your-google-ai-studio-api-key"
4. Deploy the app and share the public URL so anyone can play from their browser.
