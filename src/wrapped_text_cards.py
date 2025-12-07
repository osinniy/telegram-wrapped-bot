"""
Text-based card formatters for Wrapped experience
Replaces image-based cards with rich HTML-formatted text
"""

from typing import Dict, List, Any, Tuple
import heapq
from operator import itemgetter
from .utils import safe_json_loads, escape_html

# ===== EMOJI FILTERING =====

# Global emoji filter list - colors, symbols, and common UI elements
GLOBAL_EMOJI_FILTER = {
    '🟥', '🟧', '🟨', '🟩', '🟦', '🟪', '🟫', '⬛️', '⬜️',  # Color squares
    '🔴', '🟠', '🟡', '🟢', '🔵', '🟣', '⚫️', '⚪️',  # Color circles
    '✔️', '✅', '❌', '❎',  # Checkmarks/crosses
    '➕', '➖', '➗', '✖️',  # Math symbols
    '🔺', '🔻', '🔼', '🔽',  # Direction arrows
    '⛓️', '🔗', '🔗‍💠', '⚡️',  # Chains/symbols
    '▪️', '▫️', '◾', '◽', '⚫', '⚪',  # Dots/circles
    '🔲', '🔳', '◼️', '◻️',  # Squares
    '🔹', '🔸', '🔶', '🔷',  # Diamonds
    '▶️', '⏸️', '⏹️', '⏺️', '⏭️', '⏮️',  # Media controls
    '🔀', '🔁', '🔂',  # Shuffle/repeat
    '➡️', '⬅️', '⬆️', '⬇️', '↗️', '↘️', '↙️', '↖️', '↪️', '↩️',  # Arrows
    '⤴️', '⤵️', '🔃', '🔄',  # More arrows
}


def filter_emojis(emoji_dict: dict, filter_emojis: set = None) -> tuple:
    """
    Filter out unwanted emojis from emoji dictionary.
    
    Args:
        emoji_dict: Dictionary of {emoji: count}
        filter_emojis: Set of emojis to filter (defaults to GLOBAL_EMOJI_FILTER)
    
    Returns:
        Tuple of (filtered_dict, removed_count)
    """
    if filter_emojis is None:
        filter_emojis = GLOBAL_EMOJI_FILTER
    
    filtered = {e: c for e, c in emoji_dict.items() if e not in filter_emojis}
    removed_count = sum(emoji_dict.get(e, 0) for e in filter_emojis if e in emoji_dict)
    
    return filtered, removed_count


# ===== HELPER FUNCTIONS =====

def format_divider(char="━", length=15) -> str:
    """Create a decorative divider line (optimized for mobile)"""
    return char * length


def format_percentage_bar(percentage: float, width: int = 10) -> str:
    """Create a text-based percentage bar

    Args:
        percentage: Value from 0-100
        width: Number of blocks in the bar

    Returns:
        String like "████████░░ 80%"
    """
    filled = int((percentage / 100) * width)
    empty = width - filled
    bar = "█" * filled + "░" * empty
    return f"{bar} {percentage:.2f}%"


def format_large_number(num: int) -> str:
    """Format large numbers with commas"""
    return f"{num:,}"


def format_top_reactions(reactions_dict: Dict, max_count: int = 5) -> str:
    """
    Format top reactions as numbered list using heapq for efficiency

    Args:
        reactions_dict: Dictionary of emoji to count
        max_count: Maximum number of reactions to show

    Returns:
        Formatted string with numbered list or "None yet!"
    """
    if not reactions_dict:
        return "None yet!"

    sorted_items = heapq.nlargest(max_count, reactions_dict.items(), key=itemgetter(1))

    return "\n".join(
        f"{i}. {emoji}  <b>{count}</b> times"
        for i, (emoji, count) in enumerate(sorted_items, 1)
    )


def format_date_range(first_date: str, last_date: str) -> str:
    """Format date range in readable format using efficient string slicing for ISO dates"""
    if first_date and last_date and len(first_date) >= 10 and len(last_date) >= 10:
        try:
            # Parse manually to avoid datetime overhead for ISO dates (YYYY-MM-DD)
            # We want "Month DD, YYYY"
            
            def format_iso(iso_date):
                year = iso_date[:4]
                month_num = int(iso_date[5:7])
                day = int(iso_date[8:10])
                
                months = [
                    "", "January", "February", "March", "April", "May", "June", 
                    "July", "August", "September", "October", "November", "December"
                ]
                return f"{months[month_num]} {day:02d}, {year}"

            return f"{format_iso(first_date)} — {format_iso(last_date)}"
        except (ValueError, IndexError):
            return "Unknown date range"
    return "Unknown date range"


# ===== CARD FORMATTERS =====

def create_welcome_text(year_label: str = "Lifetime") -> str:
    """Welcome card

    Returns:
        Formatted text string
    """
    safe_year = escape_html(year_label)
    return f"""🎊 <b>CHAT WRAPPED {safe_year.upper()}</b>

{format_divider()}

📊 Your year in chat, visualized.

✨ Ready to see your stats?

{format_divider()}

Let's dive in! 🚀"""


def create_overview_text(first_date: str, last_date: str, total_days: int, active_days: int, longest_streak: int = 0) -> str:
    """Card 1: Year overview

    Returns:
        Formatted text string
    """
    date_range = format_date_range(first_date, last_date)
    consistency_pct = (active_days / max(total_days, 1)) * 100

    return f"""🎊 <b>YOUR YEAR IN CHAT</b>

{format_divider()}

📅 <b>Timeline</b>
📆 {date_range}

📊 <b>Activity Overview</b>
• 🗓️ <b>{total_days}</b> days together
• ✅ <b>{active_days}</b> days you showed up
• 📈 <b>{consistency_pct:.2f}%</b> consistency
• 🔥 <b>{longest_streak}</b> day longest streak

{format_divider()}

Let's see what you accomplished!"""


def create_volume_text(total_messages: int, daily_avg: float, percentile: float) -> str:
    """Card 2: Message volume statistics

    Returns:
        Formatted text string
    """
    pct_value = 100 - percentile

    return f"""💬 <b>YOUR MESSAGES</b>

{format_divider()}

📊 <b>Volume Stats</b>
• 📨 <b>{format_large_number(total_messages)}</b> messages sent
• 📅 ~<b>{daily_avg:.1f}</b> messages per day

🏆 <b>Ranking</b>
🌟 You're in the top <b>{pct_value:.2f}%</b> most active chatters!

{format_percentage_bar(percentile, 10)}

{format_divider()}"""


def create_consistency_text(active_days_dict: Dict[str, int], longest_streak: int,
                           total_days: int) -> str:
    """Card 3: Consistency and streak stats

    Returns:
        Formatted text string
    """
    active_count = len(active_days_dict) if active_days_dict else 0
    consistency = (active_count / max(total_days, 1)) * 100

    return f"""🔥 <b>YOUR CONSISTENCY</b>

{format_divider()}

📈 <b>Activity Stats</b>
• 📅 <b>{active_count}/{total_days}</b> days active
• ✅ <b>{consistency:.2f}%</b> consistency
• 🏆 <b>{longest_streak}</b> day longest streak

{format_divider()}

You kept showing up!"""


def create_content_mix_text(text_pct: float, photo_pct: float, link_pct: float,
                           other_pct: float, text_count: int = 0, photo_count: int = 0,
                           link_count: int = 0, other_count: int = 0) -> str:
    """Card 4: Content type breakdown

    Returns:
        Formatted text string
    """
    # Calculate total percentage for verification
    total_pct = text_pct + photo_pct + link_pct + other_pct
    
    return f"""📝 <b>CONTENT MIX</b>

{format_divider()}

📊 <b>What You Shared</b>

💭 <i>Message breakdown by type</i>

📝 Text Messages: <b>{format_large_number(text_count)}</b> (<b>{text_pct:.2f}%</b>)
{format_percentage_bar(text_pct, 10)}

📸 Photos & Media: <b>{format_large_number(photo_count)}</b> (<b>{photo_pct:.2f}%</b>)
{format_percentage_bar(photo_pct, 10)}

🔗 Links Shared: <b>{format_large_number(link_count)}</b> (<b>{link_pct:.2f}%</b>)
{format_percentage_bar(link_pct, 10)}

🎨 Other: <b>{format_large_number(other_count)}</b> (<b>{other_pct:.2f}%</b>)
{format_percentage_bar(other_pct, 10)}

{format_divider()}

<i>Total: {total_pct:.2f}%</i>"""


def get_personality_explanation(personality: str, category: str) -> str:
    """Get explanation for a specific personality type"""
    explanations = {
        # Communication styles
        "The Essayist 📚": "<i>200+ characters per message</i>",
        "The Storyteller 📖": "<i>100-200 characters per message</i>",
        "The Explainer 💡": "<i>50-100 characters per message</i>",
        "The Chatter 💬": "<i>20-50 characters per message</i>",
        "The Rapid-Firer ⚡": "<i>Under 20 characters per message</i>",

        # Emoji personalities
        "Emoji Explosion 🎆": "<i>Over 3 emojis per message</i>",
        "Emoji Enthusiast 🎨": "<i>1.5-3 emojis per message</i>",
        "Balanced Expresser 😊": "<i>0.5-1.5 emojis per message</i>",
        "Minimal Expresser 🙂": "<i>Occasional emoji usage</i>",
        "Text Purist 📝": "<i>Rare emoji usage</i>",

        # Link personalities
        "The Curator 🔗": "<i>Over 15% of messages contain links</i>",
        "The Informer 📰": "<i>5-15% of messages contain links</i>",
        "Occasional Sharer 🌐": "<i>1-5% of messages contain links</i>",
        "The Conversationalist 💬": "<i>Rarely shares links</i>",

        # Media personalities
        "The Chronicler 📸": "<i>Over 30% of messages are photos</i>",
        "Visual Storyteller 🎬": "<i>10-30% of messages are photos</i>",
        "Occasional Photographer 📷": "<i>3-10% of messages are photos</i>",
        "The Writer ✍️": "<i>Rarely shares photos</i>"
    }

    return explanations.get(personality, "")


def create_personality_text(personality_type: str, link_personality: str,
                           emoji_personality: str, media_personality: str) -> str:
    """Card 5: Personality summary

    Returns:
        Formatted text string
    """
    comm_explain = get_personality_explanation(personality_type, "communication")
    link_explain = get_personality_explanation(link_personality, "link")
    emoji_explain = get_personality_explanation(emoji_personality, "emoji")
    media_explain = get_personality_explanation(media_personality, "media")

    return f"""✨ <b>YOUR CHAT PERSONALITY</b>

{format_divider()}

🎭 <b>Communication Style</b>
<b>{personality_type}</b>
{comm_explain}

🔗 <b>Link Sharing</b>
<b>{link_personality}</b>
{link_explain}

😊 <b>Emoji Usage</b>
<b>{emoji_personality}</b>
{emoji_explain}

📸 <b>Media Habits</b>
<b>{media_personality}</b>
{media_explain}

{format_divider()}

That's your unique chat style!"""


def create_emoji_text(top_emojis: Dict[str, int], emoji_personality: str) -> str:
    """Card 6: Emoji statistics

    Returns:
        Formatted text string
    """
    emoji_lines = []

    top_emojis = safe_json_loads(top_emojis, {})

    total_emojis = sum(top_emojis.values()) if top_emojis else 0

    # Apply emoji filter
    filtered_emojis, removed_count = filter_emojis(top_emojis)

    # Top 10 emojis (after filtering) - using heapq for efficiency
    sorted_emojis = heapq.nlargest(10, filtered_emojis.items(), key=itemgetter(1))

    for i, (emoji, count) in enumerate(sorted_emojis, 1):
        emoji_lines.append(f"{i}. {emoji}  <b>{count}</b> times")

    emoji_list = "\n".join(emoji_lines) if emoji_lines else "No emoji data available"

    # Add filter notice if emojis were removed
    filter_notice = ""
    if removed_count > 0:
        filter_notice = f"\n🚫 <b>{removed_count}</b> filtered emojis hidden"

    return f"""😊 <b>YOUR EMOJIS</b>

{format_divider()}

🎨 <b>You are:</b> <i>{emoji_personality}</i>

🏆 <b>Top Emojis</b> (Showing {len(filtered_emojis)} of {total_emojis} total{filter_notice})

{emoji_list}
{format_divider()}"""


def create_reactions_text(reactions_given: int, reactions_received: int,
                         top_given: dict, top_received: dict) -> str:
    """Card 7: Reaction statistics

    Returns:
        Formatted text string
    """
    given_lines = []
    received_lines = []

    top_given = safe_json_loads(top_given, {})
    top_received = safe_json_loads(top_received, {})

    # Format top reactions using helper (with heapq)
    given_list = format_top_reactions(top_given) if top_given else "No reactions given"
    received_list = format_top_reactions(top_received) if top_received else "No reactions received"

    return f"""🔄 <b>YOUR REACTIONS</b>

{format_divider()}

📤 <b>Reactions Given</b>: <b>{format_large_number(reactions_given)}</b>

{given_list}

{format_divider()}

📥 <b>Reactions Received</b>: <b>{format_large_number(reactions_received)}</b>

{received_list}

{format_divider()}"""


def create_words_text(top_words: Dict[str, int], vocab_richness: float) -> str:
    """Card 7: Word statistics (HTML-safe)."""

    word_lines = []

    top_words = safe_json_loads(top_words, {})

    # Filter out non-meaningful entries (numbers, single chars, etc.)
    def is_valid_word(word):
        # Filter out: single digits, single characters, empty strings
        if len(word) <= 1:
            return False
        # Filter out pure numbers
        if word.isdigit():
            return False
        # Filter out common non-word patterns
        if word in ['.', ',', '!', '?', ';', ':', '-', '_', '(', ')', '[', ']']:
            return False
        return True

    # Filter and get top 10 valid words
    valid_words = {word: count for word, count in top_words.items() if is_valid_word(word)}
    sorted_words = heapq.nlargest(10, valid_words.items(), key=itemgetter(1))

    for i, (word, count) in enumerate(sorted_words, 1):
        safe_word = escape_html(word)
        word_lines.append(f"{i}. <b>{safe_word}</b>  —  {count} times")

    word_list = "\n".join(word_lines) if word_lines else "No word data available"

    return (
        "🔤 <b>YOUR WORDS</b>\n\n"
        f"{format_divider()}\n\n"
        f"📚 <b>Vocabulary Richness:</b> <b>{vocab_richness:.2f}%</b>\n\n"
        "📝 <b>Most Used Words</b>\n\n"
        f"{word_list}\n\n"
        f"{format_divider()}\n\n"
        "Your vocabulary in action!"
    )


def create_links_text(link_count: int, top_domains: Dict[str, int],
                     link_personality: str) -> str:
    """Card 8: Link sharing statistics

    Returns:
        Formatted text string
    """
    domain_lines = []

    top_domains = safe_json_loads(top_domains, {})

    # Top 5 domains (using heapq for efficiency)
    sorted_domains = heapq.nlargest(5, top_domains.items(), key=itemgetter(1))

    for i, (domain, count) in enumerate(sorted_domains, 1):
        domain_lines.append(f"{i}. {domain}  —  {count} times")

    domain_list = "\n".join(domain_lines) if domain_lines else "No domain data available"

    return f"""🔗 <b>YOUR LINKS</b>

{format_divider()}

🎭 <b>You are:</b> <i>{link_personality}</i>

📊 <b>Total Links Shared:</b> <b>{format_large_number(link_count)}</b>

🌐 <b>Top Domains</b>

{domain_list}

{format_divider()}"""


def create_rankings_text(rankings: Dict[str, Tuple[int, float]],
                         stats_values: Dict[str, int] = None) -> str:
    """Card 9: Comparative rankings

    Returns:
        Formatted text string
    """
    if stats_values is None:
        stats_values = {}

    rank_lines = []

    rank_items = [
        ('Messages', '💬', rankings.get('message', (0, 0)), stats_values.get('total_messages', 0)),
        ('Consistency', '🔥', rankings.get('consistency', (0, 0)), stats_values.get('active_days', 0)),
        ('Vocabulary', '📚', rankings.get('vocabulary', (0, 0)), stats_values.get('unique_words', 0)),
        ('Links', '🔗', rankings.get('link', (0, 0)), stats_values.get('link_count', 0)),
        ('Photos', '📸', rankings.get('photo', (0, 0)), stats_values.get('photo_count', 0))
    ]

    for label, icon, (rank, percentile), value in rank_items:
        if percentile > 0:
            pct_value = 100 - percentile
            if label == 'Consistency':
                rank_lines.append(f"{icon} <b>{label}</b>\n   {format_large_number(value)} active days  —  Top <b>{pct_value:.2f}%</b>")
            elif label == 'Vocabulary':
                rank_lines.append(f"{icon} <b>{label}</b>\n   {format_large_number(value)} unique words  —  Top <b>{pct_value:.2f}%</b>")
            else:
                rank_lines.append(f"{icon} <b>{label}</b>\n   {format_large_number(value)}  —  Top <b>{pct_value:.2f}%</b>")
        elif rank > 0:
            if label == 'Consistency':
                rank_lines.append(f"{icon} <b>{label}</b>\n   {format_large_number(value)} active days  —  Rank #{rank}")
            elif label == 'Vocabulary':
                rank_lines.append(f"{icon} <b>{label}</b>\n   {format_large_number(value)} unique words  —  Rank #{rank}")
            else:
                rank_lines.append(f"{icon} <b>{label}</b>\n   {format_large_number(value)}  —  Rank #{rank}")

    rankings_list = "\n\n".join(rank_lines) if rank_lines else "No ranking data available"

    return f"""🏆 <b>YOUR RANKINGS</b>

{format_divider()}

🌟 {rankings_list}

{format_divider()}

✨ You're making your mark!"""


def create_badges_text(earned_badges: List[Dict[str, Any]],
                       unlock_rates: Dict[str, float]) -> str:
    """Card 10: Achievement badges

    Returns:
        Formatted text string
    """
    badge_lines = []

    for badge in earned_badges[:15]:  # Show top 15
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

        badge_lines.append(
            f"{badge.get('icon', '🏆')} <b>{badge.get('name', 'Badge')}</b> {rarity}\n"
            f"   <i>{badge.get('description', '')}</i>"
        )

    if len(earned_badges) > 15:
        badge_lines.append(f"\n...and <b>{len(earned_badges) - 15}</b> more!")

    badges_list = "\n\n".join(badge_lines) if badge_lines else "No badges earned yet"

    count = len(earned_badges)

    return f"""🎖️ <b>YOUR BADGES</b>

{format_divider()}

🏆 You've earned <b>{count}</b> badge{"s" if count != 1 else ""}!

{badges_list}

{format_divider()}"""


def create_finale_text(username: str, total_messages: int, longest_streak: int,
                      top_badge: str) -> str:
    """Card 11: Grand finale

    Returns:
        Formatted text string
    """
    # Escape username for HTML
    safe_username = escape_html(username.upper())
    return f"""🎉 <b>CHAT WRAPPED</b>
{format_divider()}

🌟 <b>{safe_username}, YOU'RE A LEGEND!</b>

{format_divider()}

📊 <b>Your Year in Numbers</b>

📨 <b>{format_large_number(total_messages)}</b> messages sent
🔥 <b>{longest_streak}</b>-day streak achieved
🏆 <b>{top_badge}</b> badge earned

{format_divider()}

Thanks for being awesome!
Your presence makes this chat amazing. 💙

"""
