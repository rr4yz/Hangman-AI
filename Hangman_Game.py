
"""
HANGMAN GAME - Python + MySQL
CBSE Class 12 Computer Science Project

Requirements:
    pip install mysql-connector-python
    MySQL Server running on your computer

The database and tables are created automatically on first run.
"""

import time
import json
from google import genai

GEMINI_API_KEY = "AQ.Ab8RN6LzU5hH8HxoXZQo4SZSmI73EHvgk5Zz4PesvEZqMAdCRg"

import random
import mysql.connector
from mysql.connector import Error

# ---------------- CONFIGURATION ----------------
MYSQL_HOST = "localhost"
MYSQL_USER = "root"
MYSQL_PASSWORD = "root"   # <-- change this
DB_NAME = "hangman_db"
MAX_WRONG = 6                      # lives per game

# ASCII art: one picture for each number of wrong guesses (0 to 6)
STAGES = [
    """
      +---+
      |   |
          |
          |
          |
          |
    =========""",
    """
      +---+
      |   |
      O   |
          |
          |
          |
    =========""",
    """
      +---+
      |   |
      O   |
      |   |
          |
          |
    =========""",
    """
      +---+
      |   |
      O   |
     /|   |
          |
          |
    =========""",
    """
      +---+
      |   |
      O   |
     /|\\  |
          |
          |
    =========""",
    """
      +---+
      |   |
      O   |
     /|\\  |
     /    |
          |
    =========""",
    """
      +---+
      |   |
      O   |
     /|\\  |
     / \\  |
          |
    =========""",
]

# Words added to the database the first time the program runs
STARTER_WORDS = [
    ("python", "Animals", "A big snake (and a programming language)"),
    ("elephant", "Animals", "Largest land animal"),
    ("giraffe", "Animals", "Has a very long neck"),
    ("penguin", "Animals", "Bird that cannot fly, lives in cold places"),
    ("dolphin", "Animals", "Intelligent sea mammal"),
    ("computer", "Technology", "You are using one right now"),
    ("keyboard", "Technology", "Used for typing"),
    ("database", "Technology", "Stores data in tables"),
    ("internet", "Technology", "Worldwide network"),
    ("processor", "Technology", "The brain of the computer"),
    ("india", "Countries", "Home of the Taj Mahal"),
    ("japan", "Countries", "Land of the rising sun"),
    ("brazil", "Countries", "Famous for football and carnival"),
    ("canada", "Countries", "Maple leaf is on its flag"),
    ("egypt", "Countries", "Land of the pyramids"),
    ("mathematics", "Subjects", "Study of numbers and shapes"),
    ("chemistry", "Subjects", "Study of elements and reactions"),
    ("physics", "Subjects", "Study of matter and energy"),
    ("biology", "Subjects", "Study of living things"),
    ("geography", "Subjects", "Study of the Earth"),
]


# ---------------- DATABASE FUNCTIONS ----------------
def setup_database():
    """Create the database, tables and starter words if they don't exist."""
    con = mysql.connector.connect(
        host=MYSQL_HOST, user=MYSQL_USER, password=MYSQL_PASSWORD
    )
    cur = con.cursor()
    cur.execute(f"CREATE DATABASE IF NOT EXISTS {DB_NAME}")
    cur.execute(f"USE {DB_NAME}")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS words (
            word_id  INT AUTO_INCREMENT PRIMARY KEY,
            word     VARCHAR(500) NOT NULL UNIQUE,
            category VARCHAR(50) NOT NULL,
            hint     VARCHAR(500)
        )""")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS players (
            player_id    INT AUTO_INCREMENT PRIMARY KEY,
            name         VARCHAR(20) NOT NULL UNIQUE,
            games_played INT DEFAULT 0,
            wins         INT DEFAULT 0,
            total_score  INT DEFAULT 0
        )""")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS game_history (
            game_id       INT AUTO_INCREMENT PRIMARY KEY,
            player_id     INT NOT NULL,
            word_id       INT NOT NULL,
            result        VARCHAR(4) NOT NULL,
            wrong_guesses INT NOT NULL,
            score         INT NOT NULL,
            played_on     DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (player_id) REFERENCES players(player_id),
            FOREIGN KEY (word_id)   REFERENCES words(word_id)
        )""")

    # Add starter words only if the words table is empty
    cur.execute("SELECT COUNT(*) FROM words")
    if cur.fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO words (word, category, hint) VALUES (%s, %s, %s)",
            STARTER_WORDS,
        )
    con.commit()
    cur.close()
    con.close()


def get_connection():
    """Return a connection to the hangman database."""
    return mysql.connector.connect(
        host=MYSQL_HOST,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        database=DB_NAME,
    )


def get_or_create_player(con, name):
    """Return (player_id, name). Creates the player if the name is new."""
    cur = con.cursor()
    cur.execute("SELECT player_id FROM players WHERE name = %s", (name,))
    row = cur.fetchone()
    if row:
        print(f"\nWelcome back, {name}!")
        player_id = row[0]
    else:
        cur.execute("INSERT INTO players (name) VALUES (%s)", (name,))
        con.commit()
        player_id = cur.lastrowid
        print(f"\nNew player created. Welcome, {name}!")
    cur.close()
    return player_id


def get_categories(con):
    cur = con.cursor()
    cur.execute("SELECT DISTINCT category FROM words ORDER BY category")
    cats = [r[0] for r in cur.fetchall()]
    cur.close()
    return cats


def get_random_word(con, category=None):
    """Return (word_id, word, hint) for a random word, or None if no words."""
    cur = con.cursor()
    if category:
        cur.execute(
            "SELECT word_id, word, hint FROM words "
            "WHERE category = %s ORDER BY RAND() LIMIT 1",
            (category,),
        )
    else:
        cur.execute("SELECT word_id, word, hint FROM words ORDER BY RAND() LIMIT 1")
    row = cur.fetchone()
    cur.close()
    return row


def save_result(con, player_id, word_id, result, wrong, score):
    """Record the game in game_history and update the player's totals."""
    cur = con.cursor()
    cur.execute(
        "INSERT INTO game_history (player_id, word_id, result, wrong_guesses, score) "
        "VALUES (%s, %s, %s, %s, %s)",
        (player_id, word_id, result, wrong, score),
    )
    win_add = 1 if result == "WIN" else 0
    cur.execute(
        "UPDATE players SET games_played = games_played + 1, "
        "wins = wins + %s, total_score = total_score + %s "
        "WHERE player_id = %s",
        (win_add, score, player_id),
    )
    con.commit()
    cur.close()




def get_ai_word(con, category):
    cur = con.cursor()
    cur.execute("SELECT word FROM words WHERE category = %s", (category.title(),))
    existing_words = [r[0] for r in cur.fetchall()]
    cur.close()

    client = genai.Client(api_key=GEMINI_API_KEY)
    avoid_text = f" Do NOT use any of these words: {', '.join(existing_words)}." if existing_words else ""
    prompt = (
        f"Generate 1 single English word for a Hangman game in the category '{category}'. "
        "The word must contain ONLY letters A-Z (no spaces, hyphens, or numbers). "
        "Also write a clever 1-sentence clue under 90 characters without saying the word."
        f"{avoid_text} "
        'Return strictly JSON: {"word": "example", "hint": "your clue here"}'
    )

    # Tries multiple models if one is overloaded (503)
    models_to_try = ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-3.5-flash-lite"]

    for model_name in models_to_try:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config={"response_mime_type": "application/json"},
            )
            data = json.loads(response.text)
            raw_word = "".join(ch for ch in data["word"].lower() if ch.isalpha() or ch == " ")
            word = " ".join(raw_word.split())[:255]
            hint = data["hint"].strip()[:100]
            cat_clean = category.strip().title()[:20]

            cur = con.cursor()
            cur.execute(
                "INSERT IGNORE INTO words (word, category, hint) VALUES (%s, %s, %s)",
                (word, cat_clean, hint),
            )
            con.commit()
            cur.execute("SELECT word_id, word, hint FROM words WHERE word = %s", (word,))
            row = cur.fetchone()
            cur.close()
            return row
        except Exception as e:
            last_error = e
            continue

    print(f"\n[AI busy/offline ({last_error}) — falling back to offline database]")
    return None



# ---------------- GAME LOGIC ----------------
def play_game(con, player_id):
    """Play one round of Hangman."""
    cats = get_categories(con)
    print("\nChoose a category:")
    for i, c in enumerate(cats, 1):
        print(f"  {i}. {c}")
    print(f"  {len(cats) + 1}. Surprise Mode ")
    choice = input("Enter choice number: ").strip()
    
    if choice.isdigit() and 1 <= int(choice) <= len(cats):
        selected_cat = cats[int(choice) - 1]
    else:
        selected_cat = random.choice([
            "Movies", "Space", "History", "Food", "Sports", 
            "Mythology", "Science", "Animals", "Technology", "Countries"
        ])

    print(f"\nAsking Gemini AI for a fresh '{selected_cat}' word...")
    row = get_ai_word(con, selected_cat)
    
    # Only falls back to offline DB if your internet or API key fails
    if row is None:
        row = get_random_word(con, selected_cat if selected_cat in cats else None)

    if row is None:
        print("No words available!")
        return
    

    word_id, word, hint = row
    word = word.lower()
    # ... keep the rest of your while True guessing loop exactly the same ...


    guessed = []     # all letters guessed so far
    wrong = 0

    while True:
        # Split by spaces so each word renders on its own stacked line
        lines = []
        for part in word.split():
            lines.append(" ".join(ch if ch in guessed else "_" for ch in part))
        display = "\n        ".join(lines)

        print(STAGES[wrong])
        print(f"\n  Word: {display}")
        print(f"  Wrong guesses: {wrong}/{MAX_WRONG}")
        print(f"  Guessed letters: {' '.join(sorted(guessed)) or '-'}")
        if wrong >= 3 and hint:
            print(f"  Hint: {hint}")

        # Win check (ignores spaces automatically!)
        if all(ch in guessed or ch == " " for ch in word):
            score = 50 + 10 * (MAX_WRONG - wrong)
            print(f"\n*** YOU WON! The word was '{word.upper()}'. Score: {score} ***")
            save_result(con, player_id, word_id, "WIN", wrong, score)
            return


        # Lose check
        if wrong >= MAX_WRONG:
            print(f"\n*** GAME OVER! The word was '{word.upper()}'. ***")
            save_result(con, player_id, word_id, "LOSS", wrong, 0)
            return

        letter = input("\nGuess a letter: ").strip().lower()
        if len(letter) != 1 or not letter.isalpha():
            print("Please enter a single letter.")
        elif letter in guessed:
            print("You already guessed that letter.")
        else:
            guessed.append(letter)
            if letter in word:
                print("Correct!")
            else:
                wrong += 1
                print("Wrong!")


# ---------------- MENU FUNCTIONS ----------------
def show_leaderboard(con):
    cur = con.cursor()
    cur.execute(
        "SELECT name, wins, games_played, total_score FROM players "
        "ORDER BY total_score DESC LIMIT 10"
    )
    rows = cur.fetchall()
    cur.close()

    print("\n========== TOP 10 LEADERBOARD ==========")
    print(f"{'Rank':<6}{'Player':<15}{'Wins':<7}{'Played':<9}{'Score':<6}")
    print("-" * 43)
    if not rows:
        print("No players yet.")
    for i, (name, wins, played, score) in enumerate(rows, 1):
        print(f"{i:<6}{name:<15}{wins:<7}{played:<9}{score:<6}")


def show_my_stats(con, player_id, name):
    cur = con.cursor()
    cur.execute(
        "SELECT games_played, wins, total_score FROM players WHERE player_id = %s",
        (player_id,),
    )
    played, wins, score = cur.fetchone()
    print(f"\n----- Stats for {name} -----")
    print(f"Games played : {played}")
    print(f"Wins         : {wins}")
    print(f"Losses       : {played - wins}")
    print(f"Total score  : {score}")
    if played > 0:
        print(f"Win rate     : {wins * 100 / played:.1f}%")

    cur.execute(
        "SELECT w.word, g.result, g.wrong_guesses, g.score, g.played_on "
        "FROM game_history g JOIN words w ON g.word_id = w.word_id "
        "WHERE g.player_id = %s ORDER BY g.played_on DESC LIMIT 5",
        (player_id,),
    )
    rows = cur.fetchall()
    cur.close()
    if rows:
        print("\nLast 5 games:")
        print(f"{'Word':<14}{'Result':<8}{'Wrong':<7}{'Score':<7}{'Date'}")
        for word, result, wrong, score, when in rows:
            print(f"{word:<14}{result:<8}{wrong:<7}{score:<7}{when:%d-%m-%Y %H:%M}")


def add_word(con):
    print("\n--- Add a new word ---")
    word = " ".join(input("Word (letters and spaces only): ").strip().lower().split())
    if not word or not all(ch.isalpha() or ch == " " for ch in word) or len(word) > 255:
        print("Invalid word. Use letters and spaces only.")
        return
    category = input("Category (e.g. Animals): ").strip().title()
    if not category or len(category) > 50:
        print("Invalid category.")
        return
    hint = input("Hint: ").strip()[:500]

    cur = con.cursor()
    try:
        cur.execute(
            "INSERT INTO words (word, category, hint) VALUES (%s, %s, %s)",
            (word, category, hint),
        )
        con.commit()
        print("Word added successfully!")
    except Error as e:
        if e.errno == 1062:   # duplicate entry
            print("That word already exists.")
        else:
            print("Database error:", e)
    cur.close()



# ---------------- MAIN PROGRAM ----------------
def main():
    try:
        setup_database()
        con = get_connection()
    except Error as e:
        print("Could not connect to MySQL:", e)
        print("Check that MySQL is running and the password in the code is correct.")
        return

    print("=" * 40)
    print("        WELCOME TO HANGMAN")
    print("=" * 40)

    name = ""
    while not name or len(name) > 20:
        name = input("Enter your player name (max 20 characters): ").strip()
    player_id = get_or_create_player(con, name)

    while True:
        print("\n========== MAIN MENU ==========")
        print("1. Play Hangman")
        print("2. Leaderboard")
        print("3. My stats")
        print("4. Add new words")
        print("5. Exit")
        choice = input("Enter your choice (1-5): ").strip()

        try:
            if choice == "1":
                play_game(con, player_id)
            elif choice == "2":
                show_leaderboard(con)
            elif choice == "3":
                show_my_stats(con, player_id, name)
            elif choice == "4":
                add_word(con)
            elif choice == "5":
                print("\nThanks for playing, goodbye!")
                break
            else:
                print("Invalid choice, try again.")
        except Error as e:
            print("Database error:", e)

    con.close()


if __name__ == "__main__":
    main()
