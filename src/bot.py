"""
Telegram Wrapped Bot
Main bot implementation with conversation handlers for the Wrapped experience
"""

import os
import logging
import sqlite3
import json
import asyncio
from datetime import datetime, timedelta
from collections import defaultdict
from typing import Dict, Any, Optional
from dotenv import load_dotenv
from cachetools import TTLCache
import heapq
from operator import itemgetter

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ConversationHandler,
    ContextTypes
)

from .achievements import check_user_achievements, BADGE_DEFINITIONS
from . import wrapped_text_cards as text_cards
from .utils import safe_json_loads, escape_html

# Load environment variables from .env file
load_dotenv()

# Configure logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Conversation states
(WELCOME, YEAR_SELECTION, OVERVIEW, VOLUME, CONTENT, STYLE,
 EMOJI, REACTIONS, WORDS, LINKS, RANKINGS, BADGES, FINALE) = range(13)

# Configuration
DB_PATH = os.getenv("DB_PATH", "data/chat_stats.db")
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GROUP_ID = os.getenv("GROUP_ID", "")  # Optional: verify group membership

# Rate limiting with TTLCache (more efficient than manual tracking)
user_cooldowns = TTLCache(maxsize=10000, ttl=5)  # Reduced to 5 second cooldown


class StatsService:
    """Service for fetching user statistics from database"""

    def __init__(self, db_path: str):
        self.db_path = db_path
        # Cache for expensive stats queries (60 seconds TTL)
        self.stats_cache = TTLCache(maxsize=1000, ttl=60)

    def _get_connection(self):
        """Get a database connection (thread-safe by creating new connection)"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def get_user_stats(self, user_id: str, year: int = None) -> Optional[Dict[str, Any]]:
        """
        Fetch all stats for a user with rankings.
        If year is None, returns lifetime stats. Otherwise returns year-specific stats.
        """
        cache_key = f"stats_{user_id}_{year}"
        if cache_key in self.stats_cache:
            return self.stats_cache[cache_key]

        conn = self._get_connection()
        cursor = conn.cursor()

        try:
            if year is None:
                # Query lifetime stats from user_stats table
                cursor.execute("""
                    SELECT
                        us.*,
                        COALESCE(ur.message_percentile, 0) as message_percentile,
                        COALESCE(ur.message_rank, 0) as message_rank,
                        COALESCE(ur.consistency_percentile, 0) as consistency_percentile,
                        COALESCE(ur.consistency_rank, 0) as consistency_rank,
                        COALESCE(ur.streak_percentile, 0) as streak_percentile,
                        COALESCE(ur.streak_rank, 0) as streak_rank,
                        COALESCE(ur.vocabulary_percentile, 0) as vocabulary_percentile,
                        COALESCE(ur.link_percentile, 0) as link_percentile,
                        COALESCE(ur.photo_percentile, 0) as photo_percentile
                    FROM user_stats us
                    LEFT JOIN user_rankings ur ON us.user_id = ur.user_id
                    WHERE us.user_id = ?
                """, (user_id,))
            else:
                # Query year-specific stats from user_stats_yearly table
                cursor.execute("""
                    SELECT
                        usy.*,
                        COALESCE(ur.message_percentile, 0) as message_percentile,
                        COALESCE(ur.message_rank, 0) as message_rank,
                        COALESCE(ur.consistency_percentile, 0) as consistency_percentile,
                        COALESCE(ur.consistency_rank, 0) as consistency_rank,
                        COALESCE(ur.streak_percentile, 0) as streak_percentile,
                        COALESCE(ur.streak_rank, 0) as streak_rank,
                        COALESCE(ur.vocabulary_percentile, 0) as vocabulary_percentile,
                        COALESCE(ur.link_percentile, 0) as link_percentile,
                        COALESCE(ur.photo_percentile, 0) as photo_percentile
                    FROM user_stats_yearly usy
                    LEFT JOIN user_rankings ur ON usy.user_id = ur.user_id
                    WHERE usy.user_id = ? AND usy.year = ?
                """, (user_id, year))

            row = cursor.fetchone()

            if not row:
                return None

            stats = dict(row)

            # Parse JSON fields
            stats['top_emojis'] = safe_json_loads(stats.get('top_emojis'), {})
            stats['top_words'] = safe_json_loads(stats.get('top_words'), {})
            stats['top_domains'] = safe_json_loads(stats.get('top_domains'), {})
            stats['top_reactions_given'] = safe_json_loads(stats.get('top_reactions_given'), {})
            stats['top_reactions_received'] = safe_json_loads(stats.get('top_reactions_received'), {})
            
            # Cache the result
            self.stats_cache[cache_key] = stats
            return stats

        finally:
            conn.close()

    def get_available_years(self, user_id: str) -> list:
        """Get list of years with data for a user"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                SELECT DISTINCT year
                FROM user_stats_yearly
                WHERE user_id = ?
                ORDER BY year DESC
            """, (user_id,))

            return [row[0] for row in cursor.fetchall()]
        finally:
            conn.close()

    def get_user_achievements(self, user_id: str) -> list:
        """Get earned badges for a user"""
        # Achievements are usually computed offline, so we can check the achievements table directly
        # or calculate on-the-fly if needed. For speed, reading from DB is better if pre-calculated.
        # But legacy code calculated it from stats. Let's stick to calculating to ensure freshness 
        # without requiring a separate batch job run, but use cached stats.
        
        stats = self.get_user_stats(user_id)
        if not stats:
            return []

        return check_user_achievements(stats)

    def get_badge_unlock_rates(self) -> Dict[str, float]:
        """Get all badge unlock percentages"""
        # Cache this as it changes rarely
        cache_key = "badge_rates"
        if cache_key in self.stats_cache:
            return self.stats_cache[cache_key]

        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute("SELECT badge_id, unlock_percentage FROM badge_stats")
            result = {row[0]: row[1] for row in cursor.fetchall()}
            self.stats_cache[cache_key] = result
            return result
        finally:
            conn.close()

    def get_leaderboard_by_category(self, category: str, limit: int = 10) -> list:
        """Get leaderboard by category"""
        cache_key = f"leaderboard_{category}_{limit}"
        if cache_key in self.stats_cache:
            return self.stats_cache[cache_key]

        conn = self._get_connection()
        cursor = conn.cursor()

        try:
            # Map category to database columns
            category_queries = {
                'messages': """
                    SELECT user_id, username, first_name, total_messages as value
                    FROM user_stats
                    WHERE total_messages > 0
                    ORDER BY total_messages DESC
                    LIMIT ?
                """,
                'consistency': """
                    SELECT us.user_id, us.username, us.first_name,
                           CAST(us.active_days AS REAL) / us.total_days_in_period * 100 as value,
                           us.active_days, us.total_days_in_period
                    FROM user_stats us
                    WHERE us.total_days_in_period >= 30
                    ORDER BY value DESC
                    LIMIT ?
                """,
                'streak': """
                    SELECT user_id, username, first_name, longest_streak as value
                    FROM user_stats
                    WHERE longest_streak > 0
                    ORDER BY longest_streak DESC
                    LIMIT ?
                """,
                'vocabulary': """
                    SELECT user_id, username, first_name, unique_word_count as value
                    FROM user_stats
                    WHERE unique_word_count > 0
                    ORDER BY unique_word_count DESC
                    LIMIT ?
                """
            }

            query = category_queries.get(category)
            if not query:
                return []

            cursor.execute(query, (limit,))
            result = [dict(row) for row in cursor.fetchall()]
            self.stats_cache[cache_key] = result
            return result
        finally:
            conn.close()


# Initialize services
stats_service = StatsService(DB_PATH)


# ===== HELPER FUNCTIONS =====

async def run_async(func, *args, **kwargs):
    """Run a synchronous function in the default executor to prevent blocking"""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, lambda: func(*args, **kwargs))


def log_request(update: Update, action: str, details: str = ""):
    """Log user requests for monitoring"""
    user = update.effective_user
    chat_type = "DM" if update.effective_chat.type == "private" else update.effective_chat.type

    log_msg = (
        f"[REQUEST] User: {user.id} (@{user.username or 'none'}) | "
        f"Action: {action} | Chat: {chat_type}"
    )

    if details:
        log_msg += f" | {details}"

    logger.info(log_msg)


async def verify_group_membership(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """
    Verify if user is a member of the configured group.
    Returns True if no group is configured or user is a member.
    """
    if not GROUP_ID:
        # No group verification required
        return True

    user = update.effective_user

    try:
        # Check if user is member of the group
        member = await context.bot.get_chat_member(chat_id=GROUP_ID, user_id=user.id)

        # Allow all member statuses except 'left' and 'kicked'
        if member.status in ['member', 'administrator', 'creator']:
            # logger.info(f"[GROUP_CHECK] User {user.id} verified as {member.status} of group {GROUP_ID}")
            return True
        else:
            logger.warning(f"[GROUP_CHECK] User {user.id} is not a member (status: {member.status})")
            return False

    except Exception as e:
        logger.error(f"[GROUP_CHECK] Error verifying user {user.id}: {e}")
        return False


def check_cooldown(user_id: int) -> bool:
    """Check if user is on cooldown (using TTLCache for automatic expiry)"""
    if user_id in user_cooldowns:
        return False  # User is still in cache, on cooldown
    user_cooldowns[user_id] = True  # Add to cache (expires after TTL)
    return True


def get_user_identifier(update: Update) -> str:
    """Get user identifier for database lookup"""
    user = update.effective_user
    # Try to match by username or user_id
    return f"user{user.id}"


async def send_or_edit_message(query, context, text: str, reply_markup=None, parse_mode='HTML'):
    """
    Edit existing message, or send new if edit fails.
    This helper reduces code duplication across multiple handlers.
    """
    try:
        # Always try to edit first
        await query.edit_message_text(
            text,
            parse_mode=parse_mode,
            reply_markup=reply_markup
        )
    except Exception as e:
        logger.error(f"Error editing message: {e}")
        # Fallback to sending new message if edit fails (e.g., message too old)
        await context.bot.send_message(
            chat_id=query.message.chat_id,
            text=text,
            parse_mode=parse_mode,
            reply_markup=reply_markup
        )


def build_wrapped_navigation(current_index: int, total_cards: int = 11) -> InlineKeyboardMarkup:
    """
    Build navigation buttons for wrapped cards.
    """
    buttons = []

    # First row: Back / Next (or Finish on last card)
    navigation_row = []

    # Back button (show if not on first card)
    if current_index > 0:
        navigation_row.append(
            InlineKeyboardButton("⬅️ Back", callback_data="wrapped_back")
        )

    # Next button (show on all cards except finale)
    if current_index < total_cards - 1:
        navigation_row.append(
            InlineKeyboardButton("Next ➡️", callback_data="wrapped_next")
        )
    # On finale card (last card), no Next/Finish button - only Back and Main Menu

    if navigation_row:
        buttons.append(navigation_row)

    # Second row: Main Menu button
    buttons.append([
        InlineKeyboardButton("🏠 Main Menu", callback_data="main_menu")
    ])

    return InlineKeyboardMarkup(buttons)


# ===== COMMAND HANDLERS =====

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command"""
    log_request(update, "/start", "Welcome screen")

    keyboard = [
        [InlineKeyboardButton("🎁 Get My Wrapped", callback_data="wrapped_start")],
        [InlineKeyboardButton("📈 Quick Stats", callback_data="quick_stats")],
        [InlineKeyboardButton("🏆 Leaderboard", callback_data="leaderboard")],
        [InlineKeyboardButton("🎖️ View All Badges", callback_data="view_badges")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        "🎉 <b>Welcome to Chat Wrapped!</b>\n\n"
        "I can show you personalized statistics from your chat history, "
        "presented in a fun, Spotify Wrapped-style format.\n\n"
        "📊 Message counts &amp; rankings\n"
        "📅 Consistency &amp; streaks\n"
        "😊 Emoji personality\n"
        "🏆 Achievements earned\n"
        "🎯 Fun facts about your chat behavior\n\n"
        "Ready to see your Wrapped?",
        parse_mode='HTML',
        reply_markup=reply_markup
    )


async def main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show main menu (for callback queries)"""
    query = update.callback_query
    await query.answer()

    log_request(update, "main_menu", "Callback: main_menu")

    # Clear user data to reset conversation state
    context.user_data.clear()

    # Verify group membership
    if not await verify_group_membership(update, context):
        await query.edit_message_text(
            "❌ Sorry, this bot is restricted to members of the configured group only."
        )
        return ConversationHandler.END

    keyboard = [
        [InlineKeyboardButton("🎁 Get My Wrapped", callback_data="wrapped_start")],
        [InlineKeyboardButton("📈 Quick Stats", callback_data="quick_stats")],
        [InlineKeyboardButton("🏆 Leaderboard", callback_data="leaderboard")],
        [InlineKeyboardButton("🎖️ View All Badges", callback_data="view_badges")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    menu_text = (
        "🎉 <b>Welcome to Chat Wrapped!</b>\n\n"
        "I can show you personalized statistics from your chat history, "
        "presented in a fun, Spotify Wrapped-style format.\n\n"
        "📊 Message counts &amp; rankings\n"
        "📅 Consistency &amp; streaks\n"
        "😊 Emoji personality\n"
        "🏆 Achievements earned\n"
        "🎯 Fun facts about your chat behavior\n\n"
        "Ready to see your Wrapped?"
    )

    # Use helper to send or edit message based on previous message type
    await send_or_edit_message(query, context, menu_text, reply_markup)

    return ConversationHandler.END


async def quick_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle quick stats request"""
    query = update.callback_query
    await query.answer()

    log_request(update, "quick_stats", "Callback: quick_stats")

    # Verify group membership
    if not await verify_group_membership(update, context):
        await query.edit_message_text(
            "❌ Sorry, this bot is restricted to members of the configured group only."
        )
        return

    user_id = get_user_identifier(update)
    
    # Async database call
    stats = await run_async(stats_service.get_user_stats, user_id)

    if not stats:
        await send_or_edit_message(
            query, context,
            "Sorry, I couldn't find any stats for your account. Make sure you've been active in the chat!"
        )
        return

    # Async achievements calculation
    badges = await run_async(stats_service.get_user_achievements, user_id)
    badge_names = [b['name'] for b in badges[:3]]

    consistency_pct = stats['active_days']/max(stats['total_days_in_period'],1)*100

    display_name = escape_html(stats.get('username') or stats.get('first_name') or 'you')
    msg = (
        f"📊 <b>Quick Stats for {display_name}</b>\n\n"
        f"💬 <b>Messages</b>: {stats['total_messages']:,} (Rank #{stats.get('message_rank', '?')})\n"
        f"📅 <b>Active days</b>: {stats['active_days']}/{stats['total_days_in_period']} ({consistency_pct:.1f}%)\n"
        f"🔥 <b>Longest streak</b>: {stats['longest_streak']} days\n"
        f"🔗 <b>Links</b>: {stats['link_count']}  |  📸 <b>Photos</b>: {stats['photo_count']}\n"
    )

    # Add top 3 emojis
    top_emojis = stats.get('top_emojis', {})
    if top_emojis:
        sorted_emojis = heapq.nlargest(3, top_emojis.items(), key=itemgetter(1))
        emoji_parts = [f"{i}. {emoji} × {count}" for i, (emoji, count) in enumerate(sorted_emojis, 1)]
        emoji_line = "   ".join(emoji_parts)
        msg += f"\n😊 <b>Top Emojis</b>\n{emoji_line}\n"

    # Add reactions summary
    reactions_given_data = stats.get('top_reactions_given', {})
    reactions_received_data = stats.get('top_reactions_received', {})
    
    reactions_given = sum(reactions_given_data.values()) if reactions_given_data else 0
    reactions_received = sum(reactions_received_data.values()) if reactions_received_data else 0

    needs_html = True  # Always use HTML now

    if reactions_given > 0 or reactions_received > 0:
        msg += f"\n🔄 <b>Reactions</b>\n"
        msg += f"Given: {reactions_given:,}  |  Received: {reactions_received:,}\n"

        # Add favorite reaction
        if reactions_given_data:
            top_reaction_emoji, top_reaction_count = max(reactions_given_data.items(), key=itemgetter(1))
            # Format reactions for Telegram display
            if top_reaction_emoji.startswith("custom_emoji:"):
                # Custom emoji with document_id - extract ID for display
                emoji_id = top_reaction_emoji.replace("custom_emoji:", "")
                formatted_reaction = f"<tg-emoji emoji-id=\"{emoji_id}\">🎭</tg-emoji>"
            elif any(ord(char) > 127 for char in top_reaction_emoji):
                # Standard emoji - display as is
                formatted_reaction = top_reaction_emoji
            else:
                # Fallback for other cases
                formatted_reaction = f":{top_reaction_emoji}:"
            msg += f"Favorite: {formatted_reaction} × {top_reaction_count:,}\n"

    # Add badges
    msg += f"\n🏆 <b>Badges</b>: {len(badges)} earned\n"

    if badge_names:
        msg += f"Recent: {' • '.join(badge_names)}\n"

    keyboard = [[InlineKeyboardButton("⬅️ Back to Menu", callback_data="main_menu")]]
    reply_markup = InlineKeyboardMarkup(keyboard)

    # Use helper to send or edit message based on previous message type
    parse_mode = 'HTML'
    await send_or_edit_message(query, context, msg, reply_markup, parse_mode)


async def leaderboard_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show leaderboard with category selection"""
    query = update.callback_query
    if query:
        await query.answer()

    log_request(update, "leaderboard", "Command/Callback: leaderboard")

    # Verify group membership
    if not await verify_group_membership(update, context):
        msg = "❌ Sorry, this bot is restricted to members of the configured group only."
        if query:
            await query.edit_message_text(msg)
        else:
            await update.message.reply_text(msg)
        return

    # Get category from context or default to messages
    category = context.user_data.get('leaderboard_category', 'messages')

    # Show leaderboard for selected category
    await show_leaderboard_category(update, context, category)


async def show_leaderboard_category(update: Update, context: ContextTypes.DEFAULT_TYPE, category: str):
    """Display leaderboard for a specific category"""
    query = update.callback_query

    # Fetch leaderboard data asynchronously
    leaderboard = await run_async(stats_service.get_leaderboard_by_category, category, limit=10)

    # Category display info
    category_info = {
        'messages': {
            'title': '🏆 <b>Message Leaderboard</b>',
            'format': lambda u: f"{u['value']:,.0f} messages",
            'icon': '💬'
        },
        'consistency': {
            'title': '📅 <b>Consistency Leaderboard</b>\n<i>Lifetime activity rate: days active ÷ total days in chat</i>',
            'format': lambda u: f"{u['value']:.1f}%",
            'icon': '📈'
        },
        'streak': {
            'title': '🔥 <b>Streak Leaderboard</b>',
            'format': lambda u: f"{u['value']:.0f} day streak",
            'icon': '🔥'
        },
        'vocabulary': {
            'title': '📚 <b>Vocabulary Leaderboard</b>',
            'format': lambda u: f"{u['value']:,.0f} unique words",
            'icon': '📖'
        }
    }

    info = category_info.get(category, category_info['messages'])

    # Build message
    msg = f"{info['title']}\n\n"

    medal_icons = {1: "👑", 2: "🥈", 3: "🥉"}

    for i, user in enumerate(leaderboard, 1):
        icon = medal_icons.get(i, "")
        username = escape_html(user['username'] or user['first_name'])
        value_str = info['format'](user)
        msg += f"{icon} {i}. {username} — {value_str}\n"

    # Category selection buttons
    keyboard = [
        [
            InlineKeyboardButton("💬 Messages", callback_data="leaderboard_messages"),
            InlineKeyboardButton("📅 Consistency", callback_data="leaderboard_consistency")
        ],
        [
            InlineKeyboardButton("🔥 Streak", callback_data="leaderboard_streak"),
            InlineKeyboardButton("📚 Vocabulary", callback_data="leaderboard_vocabulary")
        ],
        [InlineKeyboardButton("⬅️ Back to Menu", callback_data="main_menu")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    # Send or edit message
    if query:
        await send_or_edit_message(query, context, msg, reply_markup)
    else:
        await update.message.reply_text(msg, parse_mode='HTML', reply_markup=reply_markup)


async def handle_leaderboard_category(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle leaderboard category selection"""
    query = update.callback_query
    await query.answer()

    # Extract category from callback_data (e.g., "leaderboard_messages" -> "messages")
    category = query.data.replace("leaderboard_", "")

    # Store in context
    context.user_data['leaderboard_category'] = category

    # Show leaderboard for selected category
    await show_leaderboard_category(update, context, category)


def get_badge_categories_list() -> list:
    """Get ordered list of badge categories"""
    return [
        "Volume",
        "Consistency",
        "Content",
        "Style",
        "Emoji",
        "Reactions",
        "Ranking",
        "Special"
    ]


def format_badges_single_column(badges: list, unlock_rates: dict) -> str:
    """Format badges in single column layout"""
    if not badges:
        return "<i>No badges in this category yet</i>"

    badge_lines = []

    for badge in badges:
        badge_id = badge.get('id', '')
        unlock_rate = unlock_rates.get(badge_id, 0)

        # Rarity indicator
        if unlock_rate < 5:
            rarity = "⭐⭐⭐ Ultra Rare"
        elif unlock_rate < 20:
            rarity = "⭐⭐ Rare"
        elif unlock_rate < 50:
            rarity = "⭐ Uncommon"
        else:
            rarity = ""

        # Single column format
        badge_lines.append(
            f"{badge.get('icon', '🏆')} <b>{badge.get('name', 'Badge')}</b> {rarity}\n"
            f"<i>{badge.get('description', '')}</i>"
        )

    return "\n\n".join(badge_lines)


async def view_all_badges(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show all available badges by category with pagination"""
    query = update.callback_query
    await query.answer()

    log_request(update, "view_badges", "Callback: view_badges")

    # Verify group membership
    if not await verify_group_membership(update, context):
        await query.edit_message_text(
            "❌ Sorry, this bot is restricted to members of the configured group only."
        )
        return

    # Start with first category
    context.user_data['badges_category_index'] = 0
    await show_badges_category(update, context)


async def show_badges_category(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Display badges for current category with navigation"""
    query = update.callback_query

    # Get user stats
    user_id = get_user_identifier(update)
    
    # Run DB calls in parallel if possible, or sequential async
    stats = await run_async(stats_service.get_user_stats, user_id)
    
    # Get earned badges
    if stats:
        earned_badges = await run_async(stats_service.get_user_achievements, user_id)
    else:
        earned_badges = []

    # Get unlock rates
    unlock_rates = await run_async(stats_service.get_badge_unlock_rates)

    # Get categories and current index
    categories = get_badge_categories_list()
    current_index = context.user_data.get('badges_category_index', 0)

    # Bounds check
    if current_index < 0:
        current_index = 0
    elif current_index >= len(categories):
        current_index = len(categories) - 1

    context.user_data['badges_category_index'] = current_index

    current_category = categories[current_index]

    # Filter earned badges by category
    category_badges = [b for b in earned_badges if b['category'] == current_category]

    # Build message
    total_earned = len(earned_badges)
    category_count = len(category_badges)

    msg = f"🎖️ <b>Your Badges</b>\n\n"
    msg += f"You've earned <b>{total_earned}</b> badge{'s' if total_earned != 1 else ''}!\n\n"
    msg += f"━━━ <b>{current_category}</b> ({category_count}) ━━━\n\n"
    msg += format_badges_single_column(category_badges, unlock_rates)

    # Navigation buttons
    nav_buttons = []

    # Previous button (if not first category)
    if current_index > 0:
        nav_buttons.append(InlineKeyboardButton("⬅️ Previous", callback_data="badges_prev"))

    # Next button (if not last category)
    if current_index < len(categories) - 1:
        nav_buttons.append(InlineKeyboardButton("Next ➡️", callback_data="badges_next"))

    keyboard = []
    if nav_buttons:
        keyboard.append(nav_buttons)

    # Page indicator
    keyboard.append([InlineKeyboardButton(f"📄 Page {current_index + 1}/{len(categories)}", callback_data="badges_noop")])

    # Back to menu
    keyboard.append([InlineKeyboardButton("⬅️ Back to Menu", callback_data="main_menu")])

    reply_markup = InlineKeyboardMarkup(keyboard)

    # Send or edit message
    await send_or_edit_message(query, context, msg, reply_markup)


async def handle_badges_navigation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle badge pagination navigation"""
    query = update.callback_query
    await query.answer()

    current_index = context.user_data.get('badges_category_index', 0)

    if query.data == "badges_prev":
        context.user_data['badges_category_index'] = max(0, current_index - 1)
    elif query.data == "badges_next":
        categories = get_badge_categories_list()
        context.user_data['badges_category_index'] = min(len(categories) - 1, current_index + 1)
    elif query.data == "badges_noop":
        # Page indicator clicked, do nothing
        return

    await show_badges_category(update, context)


# ===== WRAPPED CONVERSATION HANDLERS =====

async def start_wrapped(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start the Wrapped experience - show year selection first"""
    query = update.callback_query
    if query:
        await query.answer()

    log_request(update, "/wrapped", "Command/Callback: start wrapped")

    # Verify group membership
    if not await verify_group_membership(update, context):
        msg = "❌ Sorry, this bot is restricted to members of the configured group only."
        if query:
            await query.edit_message_text(msg)
        else:
            await update.message.reply_text(msg)
        return ConversationHandler.END

    user_id = get_user_identifier(update)

    # Check cooldown
    if not check_cooldown(update.effective_user.id):
        msg = "Please wait a few seconds before requesting your Wrapped again!"
        if query:
            await query.edit_message_text(msg)
        else:
            await update.message.reply_text(msg)
        return ConversationHandler.END

    # Check if user has any stats at all (async)
    lifetime_stats = await run_async(stats_service.get_user_stats, user_id)
    if not lifetime_stats:
        msg = "Sorry, I couldn't find any stats for your account. Make sure you've been active in the chat!"
        if query:
            await query.edit_message_text(msg)
        else:
            await update.message.reply_text(msg)
        return ConversationHandler.END

    # Show year selection
    return await show_year_selection(update, context)


async def show_year_selection(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show year selection menu"""
    query = update.callback_query
    user_id = get_user_identifier(update)

    # Get available years for this user (async)
    available_years = await run_async(stats_service.get_available_years, user_id)

    # Build keyboard
    keyboard = []

    # Lifetime wrapped button (always first)
    keyboard.append([InlineKeyboardButton(
        "📊 Lifetime Wrapped (All Time)",
        callback_data="select_year_lifetime"
    )])

    # Year buttons (2 per row)
    year_buttons = []
    for year in available_years:
        year_buttons.append(InlineKeyboardButton(
            f"🗓️ {year}",
            callback_data=f"select_year_{year}"
        ))

    # Arrange year buttons 2 per row
    for i in range(0, len(year_buttons), 2):
        keyboard.append(year_buttons[i:i+2])

    # Back button
    keyboard.append([InlineKeyboardButton("⬅️ Back to Menu", callback_data="main_menu")])

    reply_markup = InlineKeyboardMarkup(keyboard)

    msg = (
        "🎭 <b>Choose Your Wrapped Experience</b>\n\n"
        "Select a year to see your stats for that specific year, "
        "or choose <b>Lifetime Wrapped</b> to see your all-time statistics!"
    )

    if query:
        # Use helper to edit message instead of delete/send
        await send_or_edit_message(query, context, msg, reply_markup)
    else:
        await update.message.reply_text(
            msg,
            reply_markup=reply_markup,
            parse_mode='HTML'
        )

    return YEAR_SELECTION


async def handle_year_selection(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle year selection and fetch appropriate stats"""
    query = update.callback_query
    await query.answer()

    log_request(update, "year_selection", f"Selected: {query.data}")

    user_id = get_user_identifier(update)

    # Parse selection
    if query.data == "select_year_lifetime":
        selected_year = None
        year_label = "Lifetime"
    else:
        selected_year = int(query.data.replace("select_year_", ""))
        year_label = str(selected_year)

    # Fetch stats for selected year (async)
    stats = await run_async(stats_service.get_user_stats, user_id, year=selected_year)

    if not stats:
        await query.edit_message_text(
            f"Sorry, I couldn't find any stats for {year_label}. "
            "Please select a different option.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("⬅️ Back to Year Selection", callback_data="back_to_year_selection")
            ]])
        )
        return YEAR_SELECTION

    # Store in context
    context.user_data['stats'] = stats
    context.user_data['year'] = selected_year
    context.user_data['year_label'] = year_label

    # Preload all cards for instant navigation (heavy calculation, should be async)
    log_request(update, "wrapped_preload", f"Preloading cards for {year_label}")

    # Run preloading in executor as it involves CPU bound string formatting
    live_username = update.effective_user.username
    preloaded = await run_async(preload_all_cards_sync, user_id, stats, selected_year, year_label, live_username)
    
    context.user_data['preloaded_cards'] = preloaded
    context.user_data['current_card_index'] = -1  # Welcome card is index -1

    # Generate welcome card (text-based)
    welcome_text = text_cards.create_welcome_text(year_label)

    keyboard = [[InlineKeyboardButton("🎉 Let's Go!", callback_data="next_overview")]]
    reply_markup = InlineKeyboardMarkup(keyboard)

    # Edit the year selection message to welcome card
    await send_or_edit_message(query, context, welcome_text, reply_markup)

    return OVERVIEW


def preload_all_cards_sync(user_id: str, stats: dict, year: int, year_label: str, live_username: str = None) -> dict:
    """
    Preload all wrapped cards for instant navigation.
    Synchronous version to be run in executor.
    """
    preloaded = {}

    # Card 1: Overview
    text = text_cards.create_overview_text(
        first_date=stats.get('first_message_date'),
        last_date=stats.get('last_message_date'),
        total_days=stats.get('total_days_in_period', 0),
        active_days=stats.get('active_days', 0),
        longest_streak=stats.get('longest_streak', 0)
    )
    preloaded['overview'] = text

    # Card 2: Volume
    daily_avg = stats['total_messages'] / max(stats.get('total_days_in_period', 1), 1)
    text = text_cards.create_volume_text(
        total_messages=stats['total_messages'],
        daily_avg=daily_avg,
        percentile=stats.get('message_percentile', 0)
    )
    preloaded['volume'] = text

    # Card 4: Content Mix
    total = max(stats['total_messages'], 1)
    text_count = stats.get('text_messages', 0)
    photo_count = stats.get('photo_count', 0)
    link_count = stats.get('link_count', 0)
    
    # Calculate media count properly (photos + stickers + gifs + voice + video)
    sticker_count = stats.get('sticker_count', 0)
    gif_count = stats.get('gif_count', 0)
    voice_count = stats.get('voice_count', 0)
    video_count = stats.get('video_count', 0)
    
    media_count = photo_count + sticker_count + gif_count + voice_count + video_count
    
    # Calculate other count as remaining messages
    other_count = max(0, total - text_count - link_count - media_count)

    text_pct = (text_count / total) * 100
    photo_pct = (media_count / total) * 100  # Show all media together
    link_pct = (link_count / total) * 100
    # Calculate other as remainder to ensure total = 100%
    other_pct = 100 - text_pct - photo_pct - link_pct

    text = text_cards.create_content_mix_text(
        text_pct=text_pct,
        photo_pct=photo_pct,
        link_pct=link_pct,
        other_pct=other_pct,
        text_count=text_count,
        photo_count=media_count,  # Use total media count
        link_count=link_count,
        other_count=other_count
    )
    preloaded['content'] = text

    # Card 5: Style
    text = text_cards.create_personality_text(
        personality_type=stats.get('communication_style', 'The Chatter 💬'),
        link_personality=stats.get('link_personality', 'The Conversationalist 💬'),
        emoji_personality=stats.get('emoji_personality', 'Emoji User 😊'),
        media_personality=stats.get('media_personality', 'Media Sharer 📸')
    )
    preloaded['style'] = text

    # Card 6: Emoji
    text = text_cards.create_emoji_text(
        top_emojis=stats.get('top_emojis', {}),
        emoji_personality=stats.get('emoji_personality', 'Emoji User 😊')
    )
    preloaded['emoji'] = text

    # Card 7: Reactions
    text = text_cards.create_reactions_text(
        reactions_given=stats.get('reactions_given', 0),
        reactions_received=stats.get('reactions_received', 0),
        top_given=stats.get('top_reactions_given', {}),
        top_received=stats.get('top_reactions_received', {})
    )
    preloaded['reactions'] = text

    # Card 8: Words
    text = text_cards.create_words_text(
        top_words=stats.get('top_words', {}),
        vocab_richness=stats.get('vocabulary_richness', 0)
    )
    preloaded['words'] = text

    # Card 8: Links
    text = text_cards.create_links_text(
        link_count=stats.get('link_count', 0),
        top_domains=stats.get('top_domains', {}),
        link_personality=stats.get('link_personality', 'The Conversationalist 💬')
    )
    preloaded['links'] = text

    # Card 9: Rankings
    rankings = {
        'message': (stats.get('message_rank', 0), stats.get('message_percentile', 0)),
        'consistency': (stats.get('consistency_rank', 0), stats.get('consistency_percentile', 0)),
        'vocabulary': (0, stats.get('vocabulary_percentile', 0)),
        'link': (0, stats.get('link_percentile', 0)),
        'photo': (0, stats.get('photo_percentile', 0))
    }
    stats_values = {
        'total_messages': stats.get('total_messages', 0),
        'active_days': stats.get('active_days', 0),
        'unique_words': stats.get('unique_word_count', 0),
        'link_count': stats.get('link_count', 0),
        'photo_count': stats.get('photo_count', 0)
    }
    text = text_cards.create_rankings_text(rankings, stats_values)
    preloaded['rankings'] = text

    # Card 10: Badges
    # Use service to get achievements synchronously inside this thread
    # NOTE: This requires stats_service to be accessible or passed in
    # For now we use the global stats_service which is thread-safe via _get_connection
    earned_badges = stats_service.get_user_achievements(user_id)
    unlock_rates = stats_service.get_badge_unlock_rates()
    text = text_cards.create_badges_text(
        earned_badges=earned_badges,
        unlock_rates=unlock_rates
    )
    preloaded['badges'] = text

    # Card 11: Finale
    top_badge = earned_badges[0]['name'] if earned_badges else "Participant"
    # Use live username from Telegram API if available, otherwise fall back to stored data
    finale_username = live_username or stats.get('username') or stats.get('first_name') or 'You'
    text = text_cards.create_finale_text(
        username=finale_username,
        total_messages=stats['total_messages'],
        longest_streak=stats.get('longest_streak', 0),
        top_badge=top_badge
    )
    preloaded['finale'] = text

    return preloaded


async def show_wrapped_card(update: Update, context: ContextTypes.DEFAULT_TYPE, direction: str = 'next'):
    """
    Unified handler for showing wrapped cards using preloaded data.
    """
    query = update.callback_query
    await query.answer()

    # Get current position
    current_index = context.user_data.get('current_card_index', -1)
    preloaded = context.user_data.get('preloaded_cards', {})

    if not preloaded:
        await query.edit_message_text("Error: Cards not preloaded. Please restart /wrapped")
        return ConversationHandler.END

    # Calculate new position
    if direction == 'next':
        new_index = current_index + 1
    elif direction == 'back':
        new_index = current_index - 1
    else:
        new_index = current_index

    # Card sequence mapping
    card_names = ['overview', 'volume', 'content', 'style',
                  'emoji', 'reactions', 'words', 'links', 'rankings', 'badges', 'finale']

    # Bounds check
    if new_index < 0 or new_index >= len(card_names):
        return ConversationHandler.END

    # Get card data
    card_name = card_names[new_index]
    card_text = preloaded.get(card_name, None)

    if not card_text:
        await query.edit_message_text(f"Error: {card_name} card not found")
        return ConversationHandler.END

    # Update context
    context.user_data['current_card_index'] = new_index

    # Build navigation buttons
    keyboard = build_wrapped_navigation(new_index)

    # Log
    log_request(update, "wrapped_card", f"Card: {card_name} (index {new_index})")

    # Display card (text-based)
    await send_or_edit_message(query, context, card_text, keyboard)

    # Return appropriate state (for conversation handler)
    state_map = {
        0: OVERVIEW, 1: VOLUME, 2: CONTENT, 3: STYLE,
        4: EMOJI, 5: REACTIONS, 6: WORDS, 7: LINKS, 8: RANKINGS, 9: BADGES, 10: FINALE
    }

    # If on finale and clicked Finish
    if new_index == 10 and direction == 'next':
        return ConversationHandler.END

    return state_map.get(new_index, OVERVIEW)


async def show_overview(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show year overview card (uses preloaded data with navigation)"""
    query = update.callback_query
    await query.answer()

    log_request(update, "wrapped_card", "Card: overview")

    # Use preloaded card data
    preloaded = context.user_data.get('preloaded_cards', {})

    if preloaded and 'overview' in preloaded:
        # Use preloaded text
        card_text = preloaded['overview']
        context.user_data['current_card_index'] = 0
    else:
        # Fallback: generate on demand
        stats = context.user_data.get('stats', {})
        card_text = text_cards.create_overview_text(
            first_date=stats.get('first_message_date'),
            last_date=stats.get('last_message_date'),
            total_days=stats.get('total_days_in_period', 0),
            active_days=stats.get('active_days', 0),
            longest_streak=stats.get('longest_streak', 0)
        )
        context.user_data['current_card_index'] = 0

    # Use new navigation with back/menu buttons
    keyboard = build_wrapped_navigation(0)

    await send_or_edit_message(query, context, card_text, keyboard)

    return VOLUME


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Cancel the conversation"""
    log_request(update, "/cancel", "Command: cancel wrapped")
    await update.message.reply_text("Wrapped cancelled. Use /start to begin again!")
    return ConversationHandler.END


# ===== MAIN =====

def main():
    """Start the bot"""
    if not BOT_TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN not set!")
        return

    # Check database existence and validity
    if not os.path.exists(DB_PATH):
        logger.error(f"Database not found at {DB_PATH}")
        print(f"Error: Database not found at {DB_PATH}")
        print("Please run: python process_data.py data/your_export.json")
        return

    try:
        # Verify tables exist
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='user_stats'")
        if not cursor.fetchone():
            logger.error("Database exists but tables are missing!")
            print("Error: Database tables are missing.")
            print("Please run: python process_data.py data/your_export.json")
            conn.close()
            return
        conn.close()
    except Exception as e:
        logger.error(f"Database check failed: {e}")
        return

    # Create application
    application = Application.builder().token(BOT_TOKEN).build()

    # Wrapped conversation handler
    wrapped_conv = ConversationHandler(
        entry_points=[
            CommandHandler("wrapped", start_wrapped),
            CallbackQueryHandler(start_wrapped, pattern="^wrapped_start$")
        ],
        states={
            YEAR_SELECTION: [
                CallbackQueryHandler(handle_year_selection, pattern="^select_year_"),
                CallbackQueryHandler(show_year_selection, pattern="^back_to_year_selection$"),
                CallbackQueryHandler(main_menu, pattern="^main_menu$")
            ],
            # All card states use unified navigation
            OVERVIEW: [
                CallbackQueryHandler(lambda u, c: show_wrapped_card(u, c, 'next'), pattern="^wrapped_next$"),
                CallbackQueryHandler(lambda u, c: show_wrapped_card(u, c, 'back'), pattern="^wrapped_back$"),
                CallbackQueryHandler(show_overview, pattern="^next_overview$"),  # Keep old pattern for welcome card transition
                CallbackQueryHandler(main_menu, pattern="^main_menu$")
            ],
            VOLUME: [
                CallbackQueryHandler(lambda u, c: show_wrapped_card(u, c, 'next'), pattern="^wrapped_next$"),
                CallbackQueryHandler(lambda u, c: show_wrapped_card(u, c, 'back'), pattern="^wrapped_back$"),
                CallbackQueryHandler(main_menu, pattern="^main_menu$")
            ],
            CONTENT: [
                CallbackQueryHandler(lambda u, c: show_wrapped_card(u, c, 'next'), pattern="^wrapped_next$"),
                CallbackQueryHandler(lambda u, c: show_wrapped_card(u, c, 'back'), pattern="^wrapped_back$"),
                CallbackQueryHandler(main_menu, pattern="^main_menu$")
            ],
            STYLE: [
                CallbackQueryHandler(lambda u, c: show_wrapped_card(u, c, 'next'), pattern="^wrapped_next$"),
                CallbackQueryHandler(lambda u, c: show_wrapped_card(u, c, 'back'), pattern="^wrapped_back$"),
                CallbackQueryHandler(main_menu, pattern="^main_menu$")
            ],
            EMOJI: [
                CallbackQueryHandler(lambda u, c: show_wrapped_card(u, c, 'next'), pattern="^wrapped_next$"),
                CallbackQueryHandler(lambda u, c: show_wrapped_card(u, c, 'back'), pattern="^wrapped_back$"),
                CallbackQueryHandler(main_menu, pattern="^main_menu$")
            ],
            REACTIONS: [
                CallbackQueryHandler(lambda u, c: show_wrapped_card(u, c, 'next'), pattern="^wrapped_next$"),
                CallbackQueryHandler(lambda u, c: show_wrapped_card(u, c, 'back'), pattern="^wrapped_back$"),
                CallbackQueryHandler(main_menu, pattern="^main_menu$")
            ],
            WORDS: [
                CallbackQueryHandler(lambda u, c: show_wrapped_card(u, c, 'next'), pattern="^wrapped_next$"),
                CallbackQueryHandler(lambda u, c: show_wrapped_card(u, c, 'back'), pattern="^wrapped_back$"),
                CallbackQueryHandler(main_menu, pattern="^main_menu$")
            ],
            LINKS: [
                CallbackQueryHandler(lambda u, c: show_wrapped_card(u, c, 'next'), pattern="^wrapped_next$"),
                CallbackQueryHandler(lambda u, c: show_wrapped_card(u, c, 'back'), pattern="^wrapped_back$"),
                CallbackQueryHandler(main_menu, pattern="^main_menu$")
            ],
            RANKINGS: [
                CallbackQueryHandler(lambda u, c: show_wrapped_card(u, c, 'next'), pattern="^wrapped_next$"),
                CallbackQueryHandler(lambda u, c: show_wrapped_card(u, c, 'back'), pattern="^wrapped_back$"),
                CallbackQueryHandler(main_menu, pattern="^main_menu$")
            ],
            BADGES: [
                CallbackQueryHandler(lambda u, c: show_wrapped_card(u, c, 'next'), pattern="^wrapped_next$"),
                CallbackQueryHandler(lambda u, c: show_wrapped_card(u, c, 'back'), pattern="^wrapped_back$"),
                CallbackQueryHandler(main_menu, pattern="^main_menu$")
            ],
            FINALE: [
                CallbackQueryHandler(lambda u, c: show_wrapped_card(u, c, 'next'), pattern="^wrapped_next$"),
                CallbackQueryHandler(lambda u, c: show_wrapped_card(u, c, 'back'), pattern="^wrapped_back$"),
                CallbackQueryHandler(lambda u, c: show_wrapped_card(u, c, 'next'), pattern="^wrapped_finish$"),
                CallbackQueryHandler(main_menu, pattern="^main_menu$")
            ]
        },
        fallbacks=[
            CommandHandler("cancel", cancel),
            CallbackQueryHandler(main_menu, pattern="^main_menu$")
        ],
        per_user=True,
        conversation_timeout=600
    )

    # Add handlers
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(wrapped_conv)
    application.add_handler(CommandHandler("leaderboard", leaderboard_command))
    application.add_handler(CallbackQueryHandler(quick_stats, pattern="^quick_stats$"))
    application.add_handler(CallbackQueryHandler(leaderboard_command, pattern="^leaderboard$"))
    application.add_handler(CallbackQueryHandler(handle_leaderboard_category, pattern="^leaderboard_(messages|consistency|streak|vocabulary)$"))
    application.add_handler(CallbackQueryHandler(view_all_badges, pattern="^view_badges$"))
    application.add_handler(CallbackQueryHandler(handle_badges_navigation, pattern="^badges_(prev|next|noop)$"))
    application.add_handler(CallbackQueryHandler(main_menu, pattern="^main_menu$"))

    # Start bot
    logger.info("Starting bot...")
    application.run_polling(allowed_updates=["message", "callback_query"])


if __name__ == "__main__":
    main()
