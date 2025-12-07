# Chat Personality System

## Overview
The Telegram Chat Wrapped bot analyzes communication patterns to assign personality types based on message behavior. These personalities are calculated using statistical analysis of message content, length, emoji usage, and sharing patterns.

## Note
This personality system is designed to be fun and insightful while maintaining privacy and focusing on communication patterns rather than message content.

## Communication Styles
Based on average message length across all messages:

| Personality | Range | Description |
|-------------|--------|-------------|
| **The Essayist 📚** | 200+ characters | Detailed, thoughtful messages. Users who write comprehensive responses with rich detail and explanations. |
| **The Storyteller 📖** | 100-200 characters | Engaging narrative style. Users who tend to share stories and experiences with good descriptive detail. |
| **The Explainer 💡** | 50-100 characters | Clear, informative responses. Users who are concise but provide useful information and explanations. |
| **The Chatter 💬** | 20-50 characters | Conversational, friendly messages. Users who engage in quick back-and-forth conversations. |
| **The Rapid-Firer ⚡** | <20 characters | Quick, reactive responses. Users who send short, immediate messages and reactions. |

## Emoji Personalities
Based on emojis per message ratio:

| Personality | Range | Description |
|-------------|--------|-------------|
| **Emoji Explosion 🎆** | 3.0+ per message | Heavy emoji usage. Users who express themselves primarily through emojis and visual elements. |
| **Emoji Enthusiast 🎨** | 1.5-3.0 per message | Expressive with emojis. Users who liberally use emojis to add emotion and context. |
| **Balanced Expresser 😊** | 0.5-1.5 per message | Moderate emoji use. Users who balance text and emojis for effective communication. |
| **Minimal Expresser 🙂** | 0.1-0.5 per message | Selective emoji use. Users who use emojis sparingly for emphasis. |
| **Text Purist 📝** | <0.1 per message | Prefers text over emojis. Users who communicate primarily through written words. |

## Link Sharing Personalities
Based on ratio of links to total messages:

| Personality | Range | Description |
|-------------|--------|-------------|
| **The Curator 🔗** | 15%+ links | Content curators. Users who frequently share valuable resources, articles, and references. |
| **The Informer 📰** | 5-15% links | Information sharers. Users who regularly share news, updates, and useful links. |
| **Occasional Sharer 🌐** | 1-5% links | Selective link sharing. Users who share links when they find something particularly valuable. |
| **The Conversationalist 💬** | <1% links | Discussion-focused. Users who prefer direct conversation over link sharing. |

## Media Sharing Personalities
Based on ratio of media (photos, stickers, videos) to total messages:

| Personality | Range | Description |
|-------------|--------|-------------|
| **The Chronicler 📸** | 30%+ media | Documentarians. Users who capture and share moments extensively through photos and media. |
| **Visual Storyteller 🎬** | 10-30% media | Visual communicators. Users who supplement their text with relevant media to tell stories. |
| **Occasional Photographer 📷** | 3-10% media | Selective media sharing. Users who share photos for special moments or important content. |
| **The Writer ✍️** | <3% media | Text-focused. Users who prefer written communication over visual media. |

## Calculation Method

### Data Collection
- **Message Length**: Average characters per message across all text messages
- **Emoji Usage**: Total emoji count divided by total message count
- **Link Ratio**: Number of messages containing links divided by total messages
- **Media Ratio**: Combined count of photos, stickers, videos, GIFs, and voice messages divided by total messages

### Statistical Analysis
- **Percentile Rankings**: Users are compared against the entire chat population
- **Distribution Analysis**: Personality thresholds are based on natural breakpoints in the data distribution
- **Yearly Updates**: Personalities are recalculated yearly to reflect changing communication patterns

### Quality Filters
- **Word Filtering**: Common words and custom exclusion lists are filtered out for accurate vocabulary analysis
- **Emoji Filtering**: UI elements and color symbols are excluded from emoji statistics
- **Content Categorization**: Messages are properly categorized to ensure accurate percentage calculations

## Personality Combinations

Personalities can combine to create unique communication profiles:

### Common Combinations
- **The Visual Storyteller + Emoji Enthusiast**: Users who communicate through rich visual and emoji content
- **The Essayist + Curator**: Users who write detailed messages with supporting links and resources
- **The Chatter + Conversationalist**: Users who engage in quick, text-focused conversations
- **The Chronicler + Minimal Expresser**: Users who share photos but prefer text-based expression

### Interpretation Guide
- **Multiple High Scores**: Users with strong scores in multiple categories are versatile communicators
- **Specialized Profiles**: Users with one dominant personality have consistent, focused communication styles
- **Balanced Profiles**: Users with moderate scores across categories adapt their style to context
