import json
import random
import streamlit as st
from google import genai
import psycopg2
from psycopg2 import Error

# ---------------- PAGE CONFIG ----------------
st.set_page_config(page_title="AI Hangman", page_icon="🎮", layout="centered")

MAX_WRONG = 6

STAGES = [
    "  +---+\n  |   |\n      |\n      |\n      |\n      |\n=========",
    "  +---+\n  |   |\n  O   |\n      |\n      |\n      |\n=========",
    "  +---+\n  |   |\n  O   |\n  |   |\n      |\n      |\n=========",
    "  +---+\n  |   |\n  O   |\n /|   |\n      |\n      |\n=========",
    "  +---+\n  |   |\n  O   |\n /|\\  |\n      |\n      |\n=========",
    "  +---+\n  |   |\n  O   |\n /|\\  |\n /    |\n      |\n=========",
    "  +---+\n  |   |\n  O   |\n /|\\  |\n / \\  |\n      |\n=========",
]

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


# ---------------- DATABASE CONNECTION ----------------
def get_connection():
    """Connects securely to Neon PostgreSQL using Streamlit Secrets."""
    return psycopg2.connect(st.secrets["DATABASE_URL"], connect_timeout=10)


@st.cache_resource
def init_database():
    """Creates tables and starter words once on startup."""
    con = get_connection()
    cur = con.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS words (
            word_id  SERIAL PRIMARY KEY,
            word     VARCHAR(255) NOT NULL UNIQUE,
            category VARCHAR(50) NOT NULL,
            hint     VARCHAR(500)
        )""")
    cur.execute("""
        CREATE TABLE IF NOT EXISTS players (
            player_id    SERIAL PRIMARY KEY,
            name         VARCHAR(20) NOT NULL UNIQUE,
            games_played INT DEFAULT 0,
            wins         INT DEFAULT 0,
            total_score  INT DEFAULT 0
        )""")
    cur.execute("""
        CREATE TABLE IF NOT EXISTS game_history (
            game_id       SERIAL PRIMARY KEY,
            player_id     INT NOT NULL REFERENCES players(player_id),
            word_id       INT NOT NULL REFERENCES words(word_id),
            result        VARCHAR(4) NOT NULL,
            wrong_guesses INT NOT NULL,
            score         INT NOT NULL,
            played_on     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""")
    cur.execute("SELECT COUNT(*) FROM words")
    if cur.fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO words (word, category, hint) VALUES (%s, %s, %s) ON CONFLICT (word) DO NOTHING",
            STARTER_WORDS,
        )
    con.commit()
    cur.close()
    con.close()
    return True


# ---------------- DATABASE HELPERS ----------------
def get_or_create_player(name):
    con = get_connection()
    cur = con.cursor()
    cur.execute("SELECT player_id FROM players WHERE LOWER(name) = LOWER(%s)", (name,))
    row = cur.fetchone()
    if row:
        player_id = row[0]
    else:
        cur.execute("INSERT INTO players (name) VALUES (%s) RETURNING player_id", (name,))
        player_id = cur.fetchone()[0]
        con.commit()
    cur.close()
    con.close()
    return player_id


def get_categories():
    con = get_connection()
    cur = con.cursor()
    cur.execute("SELECT DISTINCT category FROM words ORDER BY category")
    cats = [r[0] for r in cur.fetchall()]
    cur.close()
    con.close()
    return cats


def get_random_word(category=None):
    con = get_connection()
    cur = con.cursor()
    if category:
        cur.execute(
            "SELECT word_id, word, hint FROM words WHERE category = %s ORDER BY RANDOM() LIMIT 1",
            (category,),
        )
    else:
        cur.execute("SELECT word_id, word, hint FROM words ORDER BY RANDOM() LIMIT 1")
    row = cur.fetchone()
    cur.close()
    con.close()
    return row


def get_ai_word(category):
    con = get_connection()
    cur = con.cursor()
    cur.execute("SELECT word FROM words WHERE category = %s", (category.title(),))
    existing_words = [r[0] for r in cur.fetchall()]
    cur.close()
    con.close()

    try:
        client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
    except Exception:
        return None

    avoid_text = f" Do NOT use any of these words: {', '.join(existing_words)}." if existing_words else ""
    prompt = (
        f"Generate 1 single English word for a Hangman game in the category '{category}'. "
        "The word must contain ONLY letters A-Z (no spaces, hyphens, or numbers). "
        "Also write a clever 1-sentence clue under 90 characters without saying the word."
        f"{avoid_text} "
        'Return strictly JSON: {"word": "example", "hint": "your clue here"}'
    )

    for model_name in ["gemini-2.5-flash", "gemini-2.5-flash-lite"]:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config={"response_mime_type": "application/json"},
            )
            data = json.loads(response.text)
            raw_word = "".join(ch for ch in data["word"].lower() if ch.isalpha())
            word = raw_word[:255]
            hint = data["hint"].strip()[:100]
            cat_clean = category.strip().title()[:50]

            if not word:
                continue

            con = get_connection()
            cur = con.cursor()
            cur.execute(
                "INSERT INTO words (word, category, hint) VALUES (%s, %s, %s) ON CONFLICT (word) DO NOTHING",
                (word, cat_clean, hint),
            )
            con.commit()
            cur.execute("SELECT word_id, word, hint FROM words WHERE word = %s", (word,))
            row = cur.fetchone()
            cur.close()
            con.close()
            return row
        except Exception:
            continue
    return None


def save_result(player_id, word_id, result, wrong, score):
    con = get_connection()
    cur = con.cursor()
    cur.execute(
        "INSERT INTO game_history (player_id, word_id, result, wrong_guesses, score) "
        "VALUES (%s, %s, %s, %s, %s)",
        (player_id, word_id, result, wrong, score),
    )
    win_add = 1 if result == "WIN" else 0
    cur.execute(
        "UPDATE players SET games_played = games_played + 1, "
        "wins = wins + %s, total_score = total_score + %s WHERE player_id = %s",
        (win_add, score, player_id),
    )
    con.commit()
    cur.close()
    con.close()


# ---------------- INITIALIZE APP ----------------
try:
    init_database()
except Error as e:
    st.error(f"Database Connection Error: {e}")
    st.info("Verify DATABASE_URL in Streamlit Secrets.")
    st.stop()

st.title("🎮 AI Hangman")

# Player Login
if "player_id" not in st.session_state:
    with st.form("login_form"):
        name_input = st.text_input("Enter your player name (max 20 characters):", max_chars=20)
        if st.form_submit_button("Start Playing"):
            clean_name = name_input.strip()
            if clean_name:
                st.session_state.player_id = get_or_create_player(clean_name)
                st.session_state.player_name = clean_name
                st.rerun()
            else:
                st.warning("Please enter a valid name.")
    st.stop()

st.caption(f"Playing as **{st.session_state.player_name}**")

tab_play, tab_lead, tab_stats, tab_add = st.tabs(["Play", "Leaderboard", "My Stats", "Add Word"])

# ---------------- TAB 1: PLAY GAME ----------------
with tab_play:
    cats = get_categories()
    cat_choice = st.selectbox("Choose Category", ["Surprise Mode (AI)"] + cats)

    if st.button("New Round", type="primary"):
        selected_cat = (
            random.choice(["Movies", "Space", "History", "Food", "Sports", "Mythology", "Science"] + cats)
            if cat_choice == "Surprise Mode (AI)"
            else cat_choice
        )
        with st.spinner(f"Fetching a fresh '{selected_cat}' word..."):
            row = get_ai_word(selected_cat) or get_random_word(
                selected_cat if selected_cat in cats else None
            )
        if row:
            st.session_state.game = {
                "word_id": row[0],
                "word": row[1].lower(),
                "hint": row[2],
                "category": selected_cat,
                "guessed": [],
                "wrong": 0,
                "finished": False,
            }
            st.rerun()
        else:
            st.error("No words available.")

    if "game" in st.session_state:
        g = st.session_state.game
        word = g["word"]
        guessed = g["guessed"]
        wrong = g["wrong"]

        col1, col2 = st.columns([1, 2])
        with col1:
            st.code(STAGES[wrong])
        with col2:
            st.write(f"**Category:** {g['category']}")
            st.write(f"**Lives Left:** {MAX_WRONG - wrong} / {MAX_WRONG}")
            display_word = "  ".join(ch.upper() if ch in guessed else "_" for ch in word)
            st.subheader(display_word)
        if wrong >= 3 and g["hint"]:
            st.info(f"💡 **Hint:** {g['hint']}")

        won = all(ch in guessed or ch == " " for ch in word)
        lost = wrong >= MAX_WRONG

        if won:
            score = 50 + 10 * (MAX_WRONG - wrong)
            if not g["finished"]:
                save_result(st.session_state.player_id, g["word_id"], "WIN", wrong, score)
                g["finished"] = True
            st.success(f"🎉 YOU WON! The word was **{word.upper()}**. Score: **+{score}**")
        elif lost:
            if not g["finished"]:
                save_result(st.session_state.player_id, g["word_id"], "LOSS", wrong, 0)
                g["finished"] = True
            st.error(f"💀 GAME OVER! The word was **{word.upper()}**.")
        else:
            st.write("**Pick a letter:**")
            alphabet = "abcdefghijklmnopqrstuvwxyz"
            cols = st.columns(9)
            for idx, letter in enumerate(alphabet):
                with cols[idx % 9]:
                    if st.button(
                        letter.upper(),
                        key=f"btn_{letter}",
                        disabled=(letter in guessed),
                        use_container_width=True,
                    ):
                        g["guessed"].append(letter)
                        if letter not in word:
                            g["wrong"] += 1
                        st.rerun()

# ---------------- TAB 2: LEADERBOARD ----------------
with tab_lead:
    con = get_connection()
    cur = con.cursor()
    cur.execute(
        "SELECT name, wins, games_played, total_score "
        "FROM players ORDER BY total_score DESC LIMIT 10"
    )
    rows = cur.fetchall()
    cur.close()
    con.close()
    if rows:
        st.table([{"Rank": i + 1, "Player": r[0], "Wins": r[1], "Played": r[2], "Score": r[3]} for i, r in enumerate(rows)])
    else:
        st.info("No games played yet.")

# ---------------- TAB 3: MY STATS ----------------
with tab_stats:
    con = get_connection()
    cur = con.cursor()
    cur.execute(
        "SELECT games_played, wins, total_score FROM players WHERE player_id = %s",
        (st.session_state.player_id,),
    )
    played, wins, score = cur.fetchone()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Played", played)
    c2.metric("Wins", wins)
    c3.metric("Total Score", score)
    c4.metric("Win Rate", f"{(wins * 100 / played):.1f}%" if played > 0 else "0%")

    cur.execute(
        "SELECT w.word, g.result, g.wrong_guesses, g.score, g.played_on "
        "FROM game_history g JOIN words w ON g.word_id = w.word_id "
        "WHERE g.player_id = %s ORDER BY g.played_on DESC LIMIT 5",
        (st.session_state.player_id,),
    )
    hist = cur.fetchall()
    cur.close()
    con.close()
    if hist:
        st.write("**Last 5 Games:**")
        st.table([{"Word": h[0].upper(), "Result": h[1], "Wrong": h[2], "Score": h[3], "Date": h[4].strftime("%d-%m-%Y %H:%M")} for h in hist])

# ---------------- TAB 4: ADD WORD ----------------
with tab_add:
    with st.form("add_word_form"):
        new_w = st.text_input("Word (letters and spaces only)")
        new_c = st.text_input("Category (e.g. Animals)")
        new_h = st.text_input("Hint")
        if st.form_submit_button("Save Word"):
            clean_w = " ".join(new_w.strip().lower().split())
            clean_c = new_c.strip().title()
            clean_h = new_h.strip()[:500]
            if not clean_w or not all(ch.isalpha() or ch == " " for ch in clean_w):
                st.error("Use letters and spaces only.")
            elif not clean_c:
                st.error("Category cannot be empty.")
            else:
                con = get_connection()
                cur = con.cursor()
                cur.execute(
                    "INSERT INTO words (word, category, hint) VALUES (%s, %s, %s) ON CONFLICT (word) DO NOTHING RETURNING word_id",
                    (clean_w, clean_c, clean_h),
                )
                inserted = cur.fetchone()
                con.commit()
                cur.close()
                con.close()
                if inserted:
                    st.success(f"Added **{clean_w.upper()}** to {clean_c}!")
                else:
                    st.warning("That word already exists.")
