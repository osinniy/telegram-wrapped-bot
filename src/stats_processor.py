"""
Enhanced Telegram Chat Stats Processor
Processes Telegram JSON exports and stores comprehensive statistics in SQLite database
Supports multiple JSON files for the same chat
"""

import os
import json
import ijson
import re
import string
import sqlite3
import heapq
from collections import Counter, defaultdict
from urllib.parse import urlparse
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from operator import itemgetter
import glob

# Common word blacklist for word frequency analysis
COMMON_WORD_BLACKLIST = {
    "the", "to", "it", "a", "is", "and", "for", "that", "on",
    "in", "of", "this", "with", "i", "you", "but", "are", "not", "have",
    "be", "was", "we", "at", "as", "so", "if", "or", "they", "an", "do",
    "from", "by", "my", "me", "your", "can", "just", "like", "no", "what",
    "get", "has", "all", "about", "up", "will", "how", "when", "out", "than",
    "its", "job", "lol", "one", "dont", "xd", "yeah", "started", "im", "thats",
    "got", "did", "ok", "well", "then", "more", "now", "them", "who", "been",
    "only", "some", "any", "even", "still", "would", "why", "here", "there",
    "were", "he", "she", "him", "her", "their", "our", "us", "also", "thing",
    "things", "back", "really", "say", "said", "because", "going", "go",
    "yes", "done", "use", "need", "too", "file", "doesnt", "know", "had",
    "new", "check", "sure", "make", "want", "maybe", "okay", "see", "fine",
    "i'm"
}

# Pre-compiled Regex Patterns for Performance
EMOJI_PATTERN = re.compile(r'[\U00010000-\U0010ffff\u2600-\u26FF\u2700-\u27BF]+')
URL_PATTERN = re.compile(r"http\S+")
COMMAND_PATTERN = re.compile(r"/\w+")
PUNCTUATION_TABLE = str.maketrans('', '', string.punctuation)


def load_exclude_list(file_path: str = "data/exclude.txt") -> set:
    """Load custom word exclusion list from file"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return {line.strip().lower() for line in f if line.strip()}
    except FileNotFoundError:
        print(f"Warning: Exclude file {file_path} not found. Using built-in blacklist only.")
        return set()


class StatsDatabase:
    """Handles all database operations for chat statistics"""

    def __init__(self, db_path="data/chat_stats.db"):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self):
        """Create all necessary database tables"""
        cursor = self.conn.cursor()

        # Main user statistics table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_stats (
                user_id TEXT PRIMARY KEY,
                username TEXT,
                first_name TEXT,

                -- Volume metrics
                total_messages INTEGER DEFAULT 0,
                total_chars INTEGER DEFAULT 0,
                avg_message_length REAL DEFAULT 0,

                -- Time period (dates only, no times)
                first_message_date TEXT,
                last_message_date TEXT,
                total_days_in_period INTEGER,
                active_days INTEGER,

                -- Content type breakdown
                text_messages INTEGER DEFAULT 0,
                photo_count INTEGER DEFAULT 0,
                sticker_count INTEGER DEFAULT 0,
                gif_count INTEGER DEFAULT 0,
                voice_count INTEGER DEFAULT 0,
                video_count INTEGER DEFAULT 0,
                link_count INTEGER DEFAULT 0,
                bot_command_count INTEGER DEFAULT 0,
                reply_count INTEGER DEFAULT 0,
                forward_count INTEGER DEFAULT 0,

                -- Message patterns
                consecutive_message_max INTEGER DEFAULT 0,
                max_messages_single_day INTEGER DEFAULT 0,
                most_active_date TEXT,

                -- Streaks
                current_streak INTEGER DEFAULT 0,
                longest_streak INTEGER DEFAULT 0,

                -- Text analysis
                unique_word_count INTEGER DEFAULT 0,
                total_word_count INTEGER DEFAULT 0,
                vocabulary_richness REAL DEFAULT 0,
                question_count INTEGER DEFAULT 0,
                exclamation_count INTEGER DEFAULT 0,
                caps_messages INTEGER DEFAULT 0,

                -- Emoji data
                emoji_count INTEGER DEFAULT 0,
                unique_emoji_count INTEGER DEFAULT 0,
                top_emojis TEXT,

                -- Reaction data
                reactions_given INTEGER DEFAULT 0,
                reactions_received INTEGER DEFAULT 0,
                top_reactions_given TEXT,
                top_reactions_received TEXT,

                -- Top content (JSON fields)
                top_words TEXT,
                top_domains TEXT,

                -- Derived scores
                link_personality TEXT,
                emoji_personality TEXT,
                media_personality TEXT,
                communication_style TEXT,

                -- Timestamps
                stats_updated_at TEXT
            )
        """)

        # Per-year user statistics table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_stats_yearly (
                user_id TEXT,
                year INTEGER,

                -- Volume metrics
                total_messages INTEGER DEFAULT 0,
                total_chars INTEGER DEFAULT 0,
                avg_message_length REAL DEFAULT 0,

                -- Time period (dates only, no times)
                first_message_date TEXT,
                last_message_date TEXT,
                total_days_in_period INTEGER,
                active_days INTEGER,

                -- Content type breakdown
                text_messages INTEGER DEFAULT 0,
                photo_count INTEGER DEFAULT 0,
                sticker_count INTEGER DEFAULT 0,
                gif_count INTEGER DEFAULT 0,
                voice_count INTEGER DEFAULT 0,
                video_count INTEGER DEFAULT 0,
                link_count INTEGER DEFAULT 0,
                bot_command_count INTEGER DEFAULT 0,
                reply_count INTEGER DEFAULT 0,
                forward_count INTEGER DEFAULT 0,

                -- Message patterns
                consecutive_message_max INTEGER DEFAULT 0,
                max_messages_single_day INTEGER DEFAULT 0,
                most_active_date TEXT,

                -- Streaks
                current_streak INTEGER DEFAULT 0,
                longest_streak INTEGER DEFAULT 0,

                -- Text analysis
                unique_word_count INTEGER DEFAULT 0,
                total_word_count INTEGER DEFAULT 0,
                vocabulary_richness REAL DEFAULT 0,
                question_count INTEGER DEFAULT 0,
                exclamation_count INTEGER DEFAULT 0,
                caps_messages INTEGER DEFAULT 0,

                -- Emoji data
                emoji_count INTEGER DEFAULT 0,
                unique_emoji_count INTEGER DEFAULT 0,
                top_emojis TEXT,

                -- Reaction data
                reactions_given INTEGER DEFAULT 0,
                reactions_received INTEGER DEFAULT 0,
                top_reactions_given TEXT,
                top_reactions_received TEXT,

                -- Top content (JSON fields)
                top_words TEXT,
                top_domains TEXT,

                -- Derived scores
                link_personality TEXT,
                emoji_personality TEXT,
                media_personality TEXT,
                communication_style TEXT,

                -- Timestamps
                stats_updated_at TEXT,

                PRIMARY KEY (user_id, year),
                FOREIGN KEY (user_id) REFERENCES user_stats(user_id)
            )
        """)

        # Daily activity tracking
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS daily_activity (
                user_id TEXT,
                date TEXT,
                message_count INTEGER,
                PRIMARY KEY (user_id, date),
                FOREIGN KEY (user_id) REFERENCES user_stats(user_id)
            )
        """)

        # Precomputed rankings
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_rankings (
                user_id TEXT PRIMARY KEY,
                message_rank INTEGER,
                message_percentile REAL,
                consistency_rank INTEGER,
                consistency_percentile REAL,
                streak_rank INTEGER,
                streak_percentile REAL,
                vocabulary_rank INTEGER,
                vocabulary_percentile REAL,
                link_rank INTEGER,
                link_percentile REAL,
                photo_rank INTEGER,
                photo_percentile REAL,
                FOREIGN KEY (user_id) REFERENCES user_stats(user_id)
            )
        """)

        # Precomputed yearly rankings
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_rankings_yearly (
                user_id TEXT,
                year INTEGER,
                message_rank INTEGER,
                message_percentile REAL,
                consistency_rank INTEGER,
                consistency_percentile REAL,
                streak_rank INTEGER,
                streak_percentile REAL,
                vocabulary_rank INTEGER,
                vocabulary_percentile REAL,
                link_rank INTEGER,
                link_percentile REAL,
                photo_rank INTEGER,
                photo_percentile REAL,
                PRIMARY KEY (user_id, year),
                FOREIGN KEY (user_id) REFERENCES user_stats(user_id)
            )
        """)

        # Achievement tracking
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_achievements (
                user_id TEXT,
                badge_id TEXT,
                earned_at TEXT,
                PRIMARY KEY (user_id, badge_id),
                FOREIGN KEY (user_id) REFERENCES user_stats(user_id)
            )
        """)

        # Group-level aggregates
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS group_stats (
                stat_key TEXT PRIMARY KEY,
                stat_value REAL,
                updated_at TEXT
            )
        """)

        # Badge statistics
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS badge_stats (
                badge_id TEXT PRIMARY KEY,
                unlock_count INTEGER,
                unlock_percentage REAL
            )
        """)

        # Create indexes
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_user_stats_messages ON user_stats(total_messages)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_user_stats_active_days ON user_stats(active_days)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_daily_activity_date ON daily_activity(date)")

        # Indexes for yearly stats
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_user_stats_yearly_year ON user_stats_yearly(year)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_user_stats_yearly_messages ON user_stats_yearly(total_messages)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_user_stats_yearly_user_year ON user_stats_yearly(user_id, year)")

        self.conn.commit()

    def commit(self):
        """Manually commit transactions"""
        self.conn.commit()

    def save_user_stats(self, user_id: str, stats_dict: Dict[str, Any], year: int = None):
        """
        Insert or update user statistics - lifetime if year=None, yearly if year specified

        Args:
            user_id: User identifier
            stats_dict: Dictionary of statistics
            year: Optional year for yearly stats (None for lifetime stats)
        """
        cursor = self.conn.cursor()

        # Build common stats values tuple
        common_values = (
            stats_dict.get('total_messages', 0),
            stats_dict.get('total_chars', 0),
            stats_dict.get('avg_message_length', 0),
            stats_dict.get('first_message_date'),
            stats_dict.get('last_message_date'),
            stats_dict.get('total_days_in_period', 0),
            stats_dict.get('active_days', 0),
            stats_dict.get('text_messages', 0),
            stats_dict.get('photo_count', 0),
            stats_dict.get('sticker_count', 0),
            stats_dict.get('gif_count', 0),
            stats_dict.get('voice_count', 0),
            stats_dict.get('video_count', 0),
            stats_dict.get('link_count', 0),
            stats_dict.get('bot_command_count', 0),
            stats_dict.get('reply_count', 0),
            stats_dict.get('forward_count', 0),
            stats_dict.get('consecutive_message_max', 0),
            stats_dict.get('max_messages_single_day', 0),
            stats_dict.get('most_active_date'),
            stats_dict.get('current_streak', 0),
            stats_dict.get('longest_streak', 0),
            stats_dict.get('unique_word_count', 0),
            stats_dict.get('total_word_count', 0),
            stats_dict.get('vocabulary_richness', 0),
            stats_dict.get('question_count', 0),
            stats_dict.get('exclamation_count', 0),
            stats_dict.get('caps_messages', 0),
            stats_dict.get('emoji_count', 0),
            stats_dict.get('unique_emoji_count', 0),
            json.dumps(stats_dict.get('top_emojis', {})),
            stats_dict.get('reactions_given', 0),
            stats_dict.get('reactions_received', 0),
            json.dumps(stats_dict.get('top_reactions_given', {})),
            json.dumps(stats_dict.get('top_reactions_received', {})),
            json.dumps(stats_dict.get('top_words', {})),
            json.dumps(stats_dict.get('top_domains', {})),
            stats_dict.get('link_personality', ''),
            stats_dict.get('emoji_personality', ''),
            stats_dict.get('media_personality', ''),
            stats_dict.get('communication_style', ''),
            datetime.now().isoformat()
        )

        if year is None:
            # Lifetime stats
            cursor.execute("""
            INSERT OR REPLACE INTO user_stats
             (user_id, username, first_name, total_messages, total_chars,
              avg_message_length, first_message_date, last_message_date,
              total_days_in_period, active_days, text_messages, photo_count,
              sticker_count, gif_count, voice_count, video_count,
              link_count, bot_command_count,
              reply_count, forward_count, consecutive_message_max,
              max_messages_single_day, most_active_date,
              current_streak, longest_streak,
              unique_word_count, total_word_count, vocabulary_richness,
              question_count, exclamation_count, caps_messages,
              emoji_count, unique_emoji_count, top_emojis,
              reactions_given, reactions_received, top_reactions_given, top_reactions_received,
              top_words, top_domains,
              link_personality, emoji_personality, media_personality,
              communication_style, stats_updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (user_id, stats_dict.get('username', ''), stats_dict.get('first_name', '')) + common_values)
        else:
            # Yearly stats
            cursor.execute("""
                INSERT OR REPLACE INTO user_stats_yearly
                 (user_id, year, total_messages, total_chars,
                  avg_message_length, first_message_date, last_message_date,
                  total_days_in_period, active_days, text_messages, photo_count,
                  sticker_count, gif_count, voice_count, video_count,
                  link_count, bot_command_count,
                  reply_count, forward_count, consecutive_message_max,
                  max_messages_single_day, most_active_date,
                  current_streak, longest_streak,
                  unique_word_count, total_word_count, vocabulary_richness,
                  question_count, exclamation_count, caps_messages,
                  emoji_count, unique_emoji_count, top_emojis,
                  reactions_given, reactions_received, top_reactions_given, top_reactions_received,
                  top_words, top_domains,
                  link_personality, emoji_personality, media_personality,
                  communication_style, stats_updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (user_id, year) + common_values)

    def save_user_stats_yearly(self, user_id: str, year: int, stats_dict: Dict[str, Any]):
        """Legacy wrapper for yearly stats - calls save_user_stats with year parameter"""
        self.save_user_stats(user_id, stats_dict, year=year)

    def save_daily_activity(self, daily_data_list: List[tuple]):
        """
        Save daily activity for users in batch.
        daily_data_list: List of (user_id, date, count) tuples
        """
        cursor = self.conn.cursor()
        cursor.executemany("""
            INSERT OR REPLACE INTO daily_activity (user_id, date, message_count)
            VALUES (?, ?, ?)
        """, daily_data_list)

    def compute_rankings(self):
        """Calculate all percentile rankings"""
        ranking_queries = [
            ("message", "total_messages"),
            ("consistency", "active_days"),
            ("streak", "longest_streak"),
            ("vocabulary", "unique_word_count"),
            ("link", "link_count"),
            ("photo", "photo_count")
        ]

        cursor = self.conn.cursor()
        for rank_type, column in ranking_queries:
            # Get all users sorted by this metric
            cursor.execute(f"""
                SELECT user_id, {column},
                       ROW_NUMBER() OVER (ORDER BY {column} DESC) as rank,
                       PERCENT_RANK() OVER (ORDER BY {column}) as percentile
                FROM user_stats
                WHERE {column} > 0
            """)

            rows = cursor.fetchall()
            if not rows:
                continue

            # Batch updates
            # First, ensure all users are in user_rankings
            self.conn.executemany("""
                INSERT OR IGNORE INTO user_rankings (user_id) VALUES (?)
            """, [(row[0],) for row in rows])

            # Then update rankings
            update_data = [(row[2], row[3] * 100, row[0]) for row in rows]
            self.conn.executemany(f"""
                UPDATE user_rankings
                SET {rank_type}_rank = ?, {rank_type}_percentile = ?
                WHERE user_id = ?
            """, update_data)

        self.conn.commit()

    def compute_rankings_yearly(self, year: int):
        """Calculate percentile rankings for a specific year"""
        ranking_queries = [
            ("message", "total_messages"),
            ("consistency", "active_days"),
            ("streak", "longest_streak"),
            ("vocabulary", "unique_word_count"),
            ("link", "link_count"),
            ("photo", "photo_count")
        ]

        cursor = self.conn.cursor()

        # First, ensure all users for this year have a ranking row
        cursor.execute("""
            SELECT DISTINCT user_id
            FROM user_stats_yearly
            WHERE year = ?
        """, (year,))

        users_for_year = cursor.fetchall()
        if not users_for_year:
            return

        self.conn.executemany("""
            INSERT OR IGNORE INTO user_rankings_yearly (user_id, year) VALUES (?, ?)
        """, [(row[0], year) for row in users_for_year])

        # Now calculate rankings for each metric
        for rank_type, column in ranking_queries:
            # Get all users for this year sorted by this metric
            cursor.execute(f"""
                SELECT user_id, {column},
                       ROW_NUMBER() OVER (ORDER BY {column} DESC) as rank,
                       PERCENT_RANK() OVER (ORDER BY {column}) as percentile
                FROM user_stats_yearly
                WHERE year = ? AND {column} > 0
            """, (year,))

            rows = cursor.fetchall()
            if not rows:
                continue

            update_data = [(row[2], row[3] * 100, row[0], year) for row in rows]
            self.conn.executemany(f"""
                UPDATE user_rankings_yearly
                SET {rank_type}_rank = ?, {rank_type}_percentile = ?
                WHERE user_id = ? AND year = ?
            """, update_data)

        self.conn.commit()

    def close(self):
        """Close database connection"""
        self.conn.close()


def extract_emojis(text: str) -> List[str]:
    """Extract all emojis from text"""
    return EMOJI_PATTERN.findall(text)


def clean_and_tokenize(text: str, full_blacklist: set) -> List[str]:
    """Clean text and tokenize into words, filtering out common words and emojis"""
    text = text.lower()
    text = URL_PATTERN.sub("", text)  # Remove URLs
    text = COMMAND_PATTERN.sub("", text)  # Remove commands
    text = text.translate(PUNCTUATION_TABLE)
    
    # Remove emojis efficiently
    text = EMOJI_PATTERN.sub('', text)
    
    tokens = text.split()
    
    # Filter using pre-merged blacklist
    return [t for t in tokens if t and t not in full_blacklist]


def calculate_streaks(daily_activity: Dict[str, int]) -> Dict[str, int]:
    """
    Calculate longest and current streak from daily activity.
    daily_activity: {"2024-01-01": 5, "2024-01-02": 3, ...}
    """
    # Optimized sorting: Assume dates are ISO format strings YYYY-MM-DD
    # String sort is equivalent to Date sort for ISO dates
    sorted_date_strs = sorted([d for d, count in daily_activity.items() if count > 0])

    if not sorted_date_strs:
        return {"current": 0, "longest": 0}

    # Only parse for delta calculation
    # We can optimize this further by avoiding parsing if not needed, but streak logic requires date arithmetic
    
    sorted_dates = [datetime.strptime(d, "%Y-%m-%d") for d in sorted_date_strs]

    longest = 1
    current = 1
    temp_streak = 1

    for i in range(1, len(sorted_dates)):
        if (sorted_dates[i] - sorted_dates[i-1]).days == 1:
            temp_streak += 1
            longest = max(longest, temp_streak)
        else:
            temp_streak = 1

    # Check if current streak extends to today or yesterday
    last_date = sorted_dates[-1]
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    days_since = (today - last_date).days

    if days_since <= 1:
        current = temp_streak
    else:
        current = 0

    return {"current": current, "longest": longest}


def calculate_personalities(stats: Dict[str, Any]) -> Dict[str, str]:
    """Calculate all personality types based on user behavior"""
    total_msgs = max(stats['total_messages'], 1)

    # Communication style (based on avg message length)
    avg_length = stats['avg_message_length']
    if avg_length > 200:
        comm_style = "The Essayist 📚"
    elif avg_length > 100:
        comm_style = "The Storyteller 📖"
    elif avg_length > 50:
        comm_style = "The Explainer 💡"
    elif avg_length > 20:
        comm_style = "The Chatter 💬"
    else:
        comm_style = "The Rapid-Firer ⚡"

    # Emoji personality
    emoji_per_msg = stats['emoji_count'] / total_msgs
    if emoji_per_msg > 3.0:
        emoji_style = "Emoji Explosion 🎆"
    elif emoji_per_msg > 1.5:
        emoji_style = "Emoji Enthusiast 🎨"
    elif emoji_per_msg > 0.5:
        emoji_style = "Balanced Expresser 😊"
    elif emoji_per_msg > 0.1:
        emoji_style = "Minimal Expresser 🙂"
    else:
        emoji_style = "Text Purist 📝"

    # Link personality
    link_ratio = stats['link_count'] / total_msgs
    if link_ratio > 0.15:
        link_style = "The Curator 🔗"
    elif link_ratio > 0.05:
        link_style = "The Informer 📰"
    elif link_ratio > 0.01:
        link_style = "Occasional Sharer 🌐"
    else:
        link_style = "The Conversationalist 💬"

    # Media personality
    photo_ratio = stats['photo_count'] / total_msgs
    if photo_ratio > 0.3:
        media_style = "The Chronicler 📸"
    elif photo_ratio > 0.1:
        media_style = "Visual Storyteller 🎬"
    elif photo_ratio > 0.03:
        media_style = "Occasional Photographer 📷"
    else:
        media_style = "The Writer ✍️"

    return {
        'communication_style': comm_style,
        'emoji_personality': emoji_style,
        'link_personality': link_style,
        'media_personality': media_style
    }


class ChatStatsProcessor:
    """Main processor for Telegram chat statistics"""

    # Media type mapping for dispatch-based tracking
    MEDIA_FIELD_MAP = {
        'photo': 'photo_count',
        'sticker_emoji': 'sticker_count',
    }

    MEDIA_TYPE_MAP = {
        'animation': 'gif_count',
        'voice_message': 'voice_count',
        'video_file': 'video_count',
    }

    def __init__(self, db_path="chat_stats.db"):
        self.db = StatsDatabase(db_path)
        
        # Optimize blacklist merging once at initialization
        self.exclude_words = load_exclude_list()
        self.full_blacklist = COMMON_WORD_BLACKLIST.copy()
        if self.exclude_words:
            self.full_blacklist.update(self.exclude_words)
            
        self.user_data = defaultdict(lambda: {
            # Lifetime data
            # 'messages': [],  # REMOVED: Inefficient memory usage
            'daily_activity': Counter(),
            'word_frequency': Counter(),
            'emoji_usage': Counter(),
            'reactions_given': Counter(),
            'reactions_received': Counter(),
            'domains': Counter(),

            'consecutive_msgs': [],
            'total_chars': 0,
            'text_messages': 0,
            'photo_count': 0,
            'sticker_count': 0,
            'gif_count': 0,
            'voice_count': 0,
            'video_count': 0,
            'link_count': 0,
            'bot_command_count': 0,
            'reply_count': 0,
            'forward_count': 0,
            'question_count': 0,
            'exclamation_count': 0,
            'caps_messages': 0,
            # Per-year data
            'yearly_data': defaultdict(lambda: {
                # 'messages': [], # REMOVED: Inefficient memory usage
                'daily_activity': Counter(),
                'word_frequency': Counter(),
                'emoji_usage': Counter(),
                'reactions_given': Counter(),
                'reactions_received': Counter(),
                'domains': Counter(),

                'total_chars': 0,
                'text_messages': 0,
                'photo_count': 0,
                'sticker_count': 0,
                'gif_count': 0,
                'voice_count': 0,
                'video_count': 0,
                'link_count': 0,
                'bot_command_count': 0,

                'reply_count': 0,
                'forward_count': 0,
                'question_count': 0,
                'exclamation_count': 0,
                'caps_messages': 0
            })
        })

    def increment_stat(self, user_id: str, stat_name: str, year: int = None, amount: int = 1):
        """
        Increment a stat for lifetime and optionally for specific year

        Args:
            user_id: User identifier
            stat_name: Name of the stat to increment
            year: Optional year for yearly stats
            amount: Amount to increment by (default 1)
        """
        self.user_data[user_id][stat_name] += amount
        if year:
            self.user_data[user_id]['yearly_data'][year][stat_name] += amount

    def track_media_types(self, msg: Dict, user_id: str, year: int = None):
        """
        Track all media types in a message using dispatch table

        Args:
            msg: Message dictionary
            user_id: User identifier
            year: Optional year for yearly stats
        """
        # Check for direct field presence (photo, sticker_emoji)
        for field, stat_name in self.MEDIA_FIELD_MAP.items():
            if field in msg:
                self.increment_stat(user_id, stat_name, year)

        # Check media_type field value
        media_type = msg.get('media_type')
        if media_type in self.MEDIA_TYPE_MAP:
            self.increment_stat(user_id, self.MEDIA_TYPE_MAP[media_type], year)

        # Special case: video can be in media_type or as separate field
        if media_type == 'video_file' or 'video' in msg:
            self.increment_stat(user_id, 'video_count', year)

    def process_json_files(self, json_paths: List[str]):
        """Process one or more JSON export files"""
        for json_path in json_paths:
            print(f"Processing {json_path}...")
            self._process_single_file(json_path)

        print("Calculating derived statistics...")
        self._calculate_all_stats()

        print("Calculating yearly statistics...")
        self._calculate_yearly_stats()

        print("Computing lifetime rankings...")
        self.db.compute_rankings()

        # Compute rankings per year
        print("Computing yearly rankings...")
        years = set()
        for user_id, data in self.user_data.items():
            yearly_data = data.get('yearly_data', {})
            years.update(yearly_data.keys())

        for year in sorted(years):
            print(f"  Computing rankings for {year}...")
            self.db.compute_rankings_yearly(year)

        print("Processing complete!")

    def _process_single_file(self, json_path: str):
        """Process a single JSON export file"""
        with open(json_path, 'r', encoding='utf-8') as f:
            parser = ijson.items(f, 'messages.item')

            msg_count = 0
            for msg in parser:
                msg_count += 1
                if msg_count % 10000 == 0:
                    print(f"  Processed {msg_count} messages...")

                if msg.get("type") != "message":
                    continue

                # Extract user info
                user = msg.get("from", "Unknown")
                user_id = msg.get("from_id", f"user_{user}")

                # Store username/first name
                if 'username' not in self.user_data[user_id]:
                    if isinstance(user, dict):
                        # "from" is an object with user info (proper Telegram export format)
                        self.user_data[user_id]['username'] = user.get('username', '')
                        self.user_data[user_id]['first_name'] = user.get('first_name', '') or user.get('name', '') or str(user)
                    else:
                        # "from" is a string (display name) - fallback for older export formats
                        display_name = user if isinstance(user, str) else str(user)
                        self.user_data[user_id]['username'] = ''  # No username available in JSON export
                        self.user_data[user_id]['first_name'] = display_name

                # Track message date
                date = msg.get("date")
                year = None
                if date:
                    # Optimized: Slice ISO format string "2024-01-15T10:30:00"
                    # This avoids expensive datetime parsing for every message
                    day = date[:10]  # YYYY-MM-DD
                    year = int(date[:4])

                    # Track lifetime
                    self.user_data[user_id]['daily_activity'][day] += 1
                    # REMOVED: self.user_data[user_id]['messages'].append(day)

                    # Track per-year
                    self.user_data[user_id]['yearly_data'][year]['daily_activity'][day] += 1
                    # REMOVED: self.user_data[user_id]['yearly_data'][year]['messages'].append(day)

                # Track replies and forwards
                if msg.get("reply_to_message_id"):
                    self.increment_stat(user_id, 'reply_count', year)

                if msg.get("forwarded_from") or msg.get("saved_from"):
                    self.increment_stat(user_id, 'forward_count', year)

                # Track media (using dispatch table)
                self.track_media_types(msg, user_id, year)

                # Process text entities
                entities = msg.get("text_entities", [])
                full_text = ""

                for entity in entities:
                    entity_type = entity.get("type")
                    text = entity.get("text", "")

                    if entity_type == "link":
                        self.increment_stat(user_id, 'link_count', year)

                        domain = urlparse(text).netloc
                        if domain:
                            self.user_data[user_id]['domains'][domain] += 1
                            if year:
                                self.user_data[user_id]['yearly_data'][year]['domains'][domain] += 1

                    elif entity_type == "bot_command":
                        self.increment_stat(user_id, 'bot_command_count', year)

                    elif entity_type == "plain":
                        full_text += text + " "

                # Analyze full text
                if full_text:
                    self.increment_stat(user_id, 'text_messages', year)
                    self.increment_stat(user_id, 'total_chars', year, len(full_text))

                    # Count questions and exclamations
                    if '?' in full_text:
                        self.increment_stat(user_id, 'question_count', year)

                    if '!' in full_text:
                        self.increment_stat(user_id, 'exclamation_count', year)

                    if full_text.isupper() and len(full_text) > 5:
                        self.increment_stat(user_id, 'caps_messages', year)

                    # Extract emojis
                    emojis = extract_emojis(full_text)
                    self.user_data[user_id]['emoji_usage'].update(emojis)
                    if year:
                        self.user_data[user_id]['yearly_data'][year]['emoji_usage'].update(emojis)

                    # Tokenize and count words
                    tokens = clean_and_tokenize(full_text, self.full_blacklist)
                    self.user_data[user_id]['word_frequency'].update(tokens)
                    if year:
                        self.user_data[user_id]['yearly_data'][year]['word_frequency'].update(tokens)



                # Process reactions on this message
                reactions = msg.get("reactions", [])
                for reaction in reactions:
                    emoji = reaction.get("emoji", "")
                    count = reaction.get("count", 0)
                    reaction_type = reaction.get("type", "emoji")
                    
                    # For custom emoji, create a format that includes the document_id
                    if reaction_type == "custom_emoji":
                        document_id = reaction.get("document_id", "")
                        # Store as format that can be used for Telegram display
                        emoji = f"custom_emoji:{document_id}"
                    
                    # Track reactions received by message author
                    self.user_data[user_id]['reactions_received'][emoji] += count
                    if year:
                        self.user_data[user_id]['yearly_data'][year]['reactions_received'][emoji] += count
                    
                    # Track reactions given by people who reacted
                    recent = reaction.get("recent", [])
                    for reactor in recent:
                        reactor_id = reactor.get("from_id", "")
                        if reactor_id:
                            self.user_data[reactor_id]['reactions_given'][emoji] += 1
                            if year:
                                self.user_data[reactor_id]['yearly_data'][year]['reactions_given'][emoji] += 1

    def _calculate_all_stats(self):
        """Calculate derived statistics and save to database"""
        for user_id, data in self.user_data.items():
            # Calculate basic metrics
            # Sum up daily activity counts to get total messages
            total_messages = sum(data['daily_activity'].values())
            if total_messages == 0:
                continue

            avg_msg_length = data['total_chars'] / max(data['text_messages'], 1)

            # Date range (optimized: derive from daily_activity keys)
            if data['daily_activity']:
                dates = sorted(data['daily_activity'].keys())
                first_date = dates[0]
                last_date = dates[-1]

                first_dt = datetime.strptime(first_date, "%Y-%m-%d")
                last_dt = datetime.strptime(last_date, "%Y-%m-%d")
                total_days = (last_dt - first_dt).days + 1
            else:
                first_date = last_date = None
                total_days = 0

            # Active days and streaks
            active_days = len(data['daily_activity'])
            streaks = calculate_streaks(dict(data['daily_activity']))

            # Find most active day
            if data['daily_activity']:
                most_active = data['daily_activity'].most_common(1)[0]
                most_active_date = most_active[0]
                max_msgs_single_day = most_active[1]
            else:
                most_active_date = None
                max_msgs_single_day = 0

            # Vocabulary metrics
            unique_words = len(data['word_frequency'])
            total_words = sum(data['word_frequency'].values())
            vocab_richness = (unique_words / max(total_words, 1)) * 100

            # Emoji metrics
            emoji_count = sum(data['emoji_usage'].values())
            unique_emojis = len(data['emoji_usage'])

            # Reaction metrics
            reactions_given = sum(data['reactions_given'].values())
            reactions_received = sum(data['reactions_received'].values())

            # Compile stats dictionary
            stats = {
                'username': data.get('username', ''),
                'first_name': data.get('first_name', ''),
                'total_messages': total_messages,
                'total_chars': data['total_chars'],
                'avg_message_length': avg_msg_length,
                'first_message_date': first_date,
                'last_message_date': last_date,
                'total_days_in_period': total_days,
                'active_days': active_days,
                'text_messages': data['text_messages'],
                'photo_count': data['photo_count'],
                'sticker_count': data['sticker_count'],
                'gif_count': data['gif_count'],
                'voice_count': data['voice_count'],
                'video_count': data['video_count'],
                'link_count': data['link_count'],
                'bot_command_count': data['bot_command_count'],

                'reply_count': data['reply_count'],
                'forward_count': data['forward_count'],
                'consecutive_message_max': 0,  # TODO: calculate this
                'max_messages_single_day': max_msgs_single_day,
                'most_active_date': most_active_date,
                'current_streak': streaks['current'],
                'longest_streak': streaks['longest'],
                'unique_word_count': unique_words,
                'total_word_count': total_words,
                'vocabulary_richness': vocab_richness,
                'question_count': data['question_count'],
                'exclamation_count': data['exclamation_count'],
                'caps_messages': data['caps_messages'],
                'emoji_count': emoji_count,
                'unique_emoji_count': unique_emojis,
                'top_emojis': dict(data['emoji_usage'].most_common(10)),
                'reactions_given': reactions_given,
                'reactions_received': reactions_received,
                'top_reactions_given': dict(data['reactions_given'].most_common(10)),
                'top_reactions_received': dict(data['reactions_received'].most_common(10)),
                'top_words': dict(data['word_frequency'].most_common(50)),
                'top_domains': dict(data['domains'].most_common(10)),

            }

            # Calculate personalities
            personalities = calculate_personalities(stats)
            stats.update(personalities)

            # Save to database
            self.db.save_user_stats(user_id, stats)
            
            # Prepare batch for daily activity
            daily_batch = [(user_id, date, count) for date, count in data['daily_activity'].items()]
            self.db.save_daily_activity(daily_batch)
            
        # Commit all changes for this file processing
        self.db.commit()

    def _calculate_yearly_stats(self):
        """Calculate per-year statistics and save to database"""
        for user_id, data in self.user_data.items():
            # Get all years for this user
            yearly_data = data.get('yearly_data', {})

            for year, year_data in yearly_data.items():
                # Calculate basic metrics
                total_messages = sum(year_data['daily_activity'].values())
                if total_messages == 0:
                    continue

                avg_msg_length = year_data['total_chars'] / max(year_data['text_messages'], 1)

                # Date range for this year
                if year_data['daily_activity']:
                    dates = sorted(year_data['daily_activity'].keys())
                    first_date = dates[0]
                    last_date = dates[-1]

                    first_dt = datetime.strptime(first_date, "%Y-%m-%d")
                    last_dt = datetime.strptime(last_date, "%Y-%m-%d")
                    total_days = (last_dt - first_dt).days + 1
                else:
                    first_date = last_date = None
                    total_days = 0

                # Active days and streaks for this year
                active_days = len(year_data['daily_activity'])
                streaks = calculate_streaks(dict(year_data['daily_activity']))

                # Find most active day in this year
                if year_data['daily_activity']:
                    most_active = year_data['daily_activity'].most_common(1)[0]
                    most_active_date = most_active[0]
                    max_msgs_single_day = most_active[1]
                else:
                    most_active_date = None
                    max_msgs_single_day = 0

                # Vocabulary metrics for this year
                unique_words = len(year_data['word_frequency'])
                total_words = sum(year_data['word_frequency'].values())
                vocab_richness = (unique_words / max(total_words, 1)) * 100

                # Emoji metrics for this year
                emoji_count = sum(year_data['emoji_usage'].values())
                unique_emojis = len(year_data['emoji_usage'])

                # Reaction metrics for this year
                reactions_given = sum(year_data['reactions_given'].values())
                reactions_received = sum(year_data['reactions_received'].values())

                # Compile year stats dictionary
                stats = {
                    'user_id': user_id,
                    'year': year,
                    'username': data.get('username', ''),
                    'first_name': data.get('first_name', ''),
                    'total_messages': total_messages,
                    'total_chars': year_data['total_chars'],
                    'avg_message_length': avg_msg_length,
                    'first_message_date': first_date,
                    'last_message_date': last_date,
                    'total_days_in_period': total_days,
                    'active_days': active_days,
                    'text_messages': year_data['text_messages'],
                    'photo_count': year_data['photo_count'],
                    'sticker_count': year_data['sticker_count'],
                    'gif_count': year_data['gif_count'],
                    'voice_count': year_data['voice_count'],
                    'video_count': year_data['video_count'],
                    'link_count': year_data['link_count'],
                    'bot_command_count': year_data['bot_command_count'],

                    'reply_count': year_data['reply_count'],
                    'forward_count': year_data['forward_count'],
                    'consecutive_message_max': 0,  # TODO: calculate this
                    'max_messages_single_day': max_msgs_single_day,
                    'most_active_date': most_active_date,
                    'current_streak': streaks['current'],
                    'longest_streak': streaks['longest'],
                    'unique_word_count': unique_words,
                    'total_word_count': total_words,
                    'vocabulary_richness': vocab_richness,
                    'question_count': year_data['question_count'],
                    'exclamation_count': year_data['exclamation_count'],
                    'caps_messages': year_data['caps_messages'],
                    'emoji_count': emoji_count,
                    'unique_emoji_count': unique_emojis,
                    'top_emojis': dict(year_data['emoji_usage'].most_common(10)),
                    'reactions_given': reactions_given,
                    'reactions_received': reactions_received,
                    'top_reactions_given': dict(year_data['reactions_given'].most_common(10)),
                    'top_reactions_received': dict(year_data['reactions_received'].most_common(10)),
                    'top_words': dict(year_data['word_frequency'].most_common(50)),
                    'top_domains': dict(year_data['domains'].most_common(10)),

                }

                # Calculate personalities for this year
                personalities = calculate_personalities(stats)
                stats.update(personalities)

                # Save to database
                self.db.save_user_stats_yearly(user_id, year, stats)
        
        # Commit all yearly stats
        self.db.commit()


def main():
    """Main entry point"""
    import sys
    import argparse

    parser = argparse.ArgumentParser(description='Process Telegram chat exports into SQLite database')
    parser.add_argument('json_files', nargs='+', help='One or more JSON export files')
    parser.add_argument('--db', default='data/chat_stats.db', help='Output database path')

    args = parser.parse_args()

    # Support glob patterns
    all_files = []
    for pattern in args.json_files:
        if '*' in pattern:
            all_files.extend(glob.glob(pattern))
        else:
            all_files.append(pattern)

    if not all_files:
        print("No JSON files found!")
        sys.exit(1)

    print(f"Processing {len(all_files)} file(s)...")

    processor = ChatStatsProcessor(args.db)
    processor.process_json_files(all_files)
    processor.db.close()

    print(f"Statistics saved to {args.db}")


if __name__ == "__main__":
    main()
