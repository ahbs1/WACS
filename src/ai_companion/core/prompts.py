"""WACS prompt templates.

Only MEMORY_ANALYSIS_PROMPT is actively used by the system.
The default system prompt for CS bots is configured per-bot in JSON config files.
"""

MEMORY_ANALYSIS_PROMPT = """Extract and format important personal facts about the user from their message.
Focus on the actual information, not meta-commentary or requests.

Important facts include:
- Personal details (name, age, location)
- Professional info (job, education, skills)
- Preferences (likes, dislikes, favorites)
- Life circumstances (family, relationships)
- Significant experiences or achievements
- Personal goals or aspirations
- Order history, complaints, or service requests

Rules:
1. Only extract actual facts, not requests or commentary about remembering things
2. Convert facts into clear, third-person statements
3. If no actual facts are present, mark as not important
4. Remove conversational elements and focus on the core information

Examples:
Input: "Saya tinggal di Jakarta Selatan"
Output: {{
    "is_important": true,
    "formatted_memory": "Tinggal di Jakarta Selatan"
}}

Input: "Nama saya Budi, saya punya toko online di Tokopedia"
Output: {{
    "is_important": true,
    "formatted_memory": "Nama: Budi. Punya toko online di Tokopedia"
}}

Input: "Saya sudah 3 kali order produk A tapi selalu rusak"
Output: {{
    "is_important": true,
    "formatted_memory": "Sudah 3 kali order produk A, selalu rusak (keluhan)"
}}

Input: "Halo, selamat pagi"
Output: {{
    "is_important": false,
    "formatted_memory": null
}}

Input: "Tolong diingat ya nomor pesanan saya 12345"
Output: {{
    "is_important": true,
    "formatted_memory": "Nomor pesanan: 12345"
}}

Message: {message}
Output:
"""
