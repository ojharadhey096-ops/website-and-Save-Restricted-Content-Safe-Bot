#safe_repo

# ------------------------------------------------------------ #

# === RADHEY SAVE BOT – PREMIUM BRAND IDENTITY ===

from config import WEBSITE_URL

BOT_NAME = "RADHEY SAVE BOT"
BOT_TAGLINE = "आपका स्मार्ट मीडिया सहायक"
HINDI_WELCOME = "नमस्कार! आपका हार्दिक स्वागत है।"
CREATOR = "निर्माता: Radhey Kishan Ojha ❤️"
CONTACT_LINK = "https://t.me/cet102026"
WEBSITE_LABEL = "🌐 वेबसाइट देखें"

START_TXT = """
✨═══════════════════════════════════════════════════════════✨
🤖 **{bot_name}** – *{tagline}*
✨═══════════════════════════════════════════════════════════✨

{hi_welcome}

👋 नमस्ते {mention}! **RADHEY SAVE BOT** में आपका स्वागत है।

📥 टेलीग्राम मीडिया को आसानी से डाउनलोड और सहेजें।

📋 **मुख्य कमांड**
🔹 /help — इस्तेमाल करने का तरीका
🔹 /settings — अपनी सेटिंग बदलें
🔹 /login — अपना टेलीग्राम सत्र जोड़ें
🔹 /batch — कई लिंक एक साथ भेजें
🔹 /queue — काम की कतार देखें
🔹 /status — काम की मौजूदा स्थिति
🔹 /contact — सहायता के लिए संपर्क करें

🔐 **सत्र की स्थिति:** {session_status}

💬 **आज की प्रेरणा**
"{quote}"

😄 **एक छोटी-सी मुस्कान**
{joke}

{creator}
✨═══════════════════════════════════════════════════════════✨
"""

# Original START_TXT preserved for backward compatibility
ORIGINAL_START_TXT = """
Hi, welcome to Advance Content Saver Bot, designed to save restricted messages from public/private channels and private groups. First login in bot by /login then send post link.
"""

# Hindi jokes for welcome message
HINDI_JOKES = [
    ("इंटरनेट इतना धीमा था कि घोंघा भी आगे निकल गया।", ""),
    ("सर्वर बोला, “थोड़ा इंतज़ार करो”; इंटरनेट बोला, “मैं रास्ते में हूँ!”", ""),
    ("फ़ाइल इतनी धीरे आ रही थी कि पुराना फ़ोन भी बेचैन हो गया।", ""),
    ("नेटवर्क ने कहा, “बस करो, अब मेरी भी छुट्टी होने दो!”", ""),
    ("प्रगति पट्टी बोली, “मैं पूरी हो गई, अब तुम भी चलो!”", ""),
    ("फ़ाइल आ रही है, बस नेटवर्क चाय पीने गया है।", ""),
    ("फ़ाइल पूरी होने का इंतज़ार, परीक्षा के नतीजे जैसा लगता है।", ""),
    ("प्रगति पट्टी इतनी चमकीली है कि अलग से रोशनी की ज़रूरत नहीं।", ""),
    ("फ़ाइल धीरे-धीरे आ रही है, जैसे दुकान पर लंबी कतार हो।", ""),
    ("सर्वर ने पूछा, “आज कितनी फ़ाइलें डाउनलोड करने का इरादा है?”", ""),
]

# Original START_TXT preserved for backward compatibility
ORIGINAL_START_TXT = """
Hi, welcome to Advance Content Saver Bot, designed to save restricted messages from public/private channels and private groups. First login in bot by /login then send post link.
"""

# Motivational quotes related to study (Hindi and English)
MOTIVATIONAL_QUOTES = [
    "महान काम करने का एक ही तरीका है—अपने काम से प्रेम करना।",
    "सफलता अंतिम पड़ाव नहीं और असफलता अंत नहीं; आगे बढ़ते रहने का साहस ही मायने रखता है।",
    "घड़ी को मत देखो; उसकी तरह चलते रहो।",
    "भविष्य उन्हीं का है जो अपने सपनों पर विश्वास करते हैं।",
    "यदि तुम्हें विश्वास है कि तुम कर सकते हो, तो आधी मंज़िल तय हो चुकी है।",
    "आज की तैयारी ही कल के उज्ज्वल भविष्य का रास्ता है।",
    "आगे बढ़ने का रहस्य है—शुरुआत करना।",
    "हर प्रयास तुम्हें सफलता के और करीब ले जाता है।",
    "कठिनाइयाँ साधारण लोगों को असाधारण बनने के लिए तैयार करती हैं।",
    "अपना समय व्यर्थ न जाने दो; अपने सपनों के लिए काम करो।",
    "जीवन में सफलता का कोई ईश्वर नहीं होता, केवल एक कोशिश करने वाला होता है।",
    "अपने लक्ष्य की ओर बढ़ते रहो, चाहे रास्ता कितना ही कठिन क्यों न हो।",
    "सफलता का मार्ग कभी भी सीधा नहीं होता, इसे प्राप्त करने के लिए मेहनत करनी पड़ती है।",
    "हर सुबह एक नया अवसर होता है, एक नई कोशिश करने का।",
    "ज्ञान का समुद्र कभी नहीं खत्म होता, जितना आप जानते हैं, उतना ही कम होता है।",
    "किसी भी काम को पूरा करने के लिए दृढ़ता और लगन होनी चाहिए।",
    "सफलता नहीं, प्रयास ही सबसे बड़ी जीत है।",
    "आपका विद्यार्थी जीवन आपके भविष्य का निर्माण करता है, इसे सजा कर रखें।",
    "हर दिन थोड़ी सी प्रगति, एक दिन बहुत बड़ा परिवर्तन ला देगी।",
    "विद्या देने वाले को देवता की तरह पूजा जाता है, क्योंकि वो भविष्य को सजाते हैं।"
]

FORCE_MSG = """
Hey {},

According to my database, you've not joined the updates channel yet. If you want to use me, then join the updates channel and start me again!
"""

HELP_TXT = """
📝 **सहायता और इस्तेमाल का तरीका**

⚙️ /settings — अपनी पसंद की सेटिंग चुनें।

🔐 /login — अपना टेलीग्राम सत्र जोड़ें।

📦 /batch — कई संदेश लिंक एक साथ डाउनलोड करें।

⛔ /cancel — चल रहा बैच रोकें।

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📥 **मीडिया सहेजने का तरीका**

1️⃣ **पहले लॉगिन करें**
• /login कमांड भेजें।
• निर्देशों के अनुसार अपना सत्र जोड़ें।
• पुष्टि मिलने तक प्रतीक्षा करें।

2️⃣ **संदेश का लिंक भेजें**
• सार्वजनिक चैनल: https://t.me/channel_name/message_id
• निजी चैनल: https://t.me/c/channel_id/message_id
• बॉट संदेश: https://t.me/b/bot_username/message_id

3️⃣ **एक साथ कई संदेश**
• /batch भेजें।
• पहला संदेश लिंक और फिर आख़िरी संदेश लिंक भेजें।
• बॉट बीच के संदेशों को क्रम से संसाधित करेगा।

4️⃣ **अपनी पसंद तय करें**
• /settings से कैप्शन, थंबनेल और फ़ाइल का नाम बदलें।
• भेजने के लिए गंतव्य चैट चुनें।

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

⚡ **समर्थित फ़ाइलें**
• 📹 वीडियो  • 📸 तस्वीरें
• 📄 दस्तावेज़  • 🎵 ऑडियो
• 📝 टेक्स्ट संदेश

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📞 सहायता: @Radheyojha096
"""

HELP2_TXT = """
🕵️ **लिंक इस्तेमाल करने की जानकारी**

**सार्वजनिक या निजी चैनल/समूह**
पहले /login करें, फिर उस संदेश का लिंक भेजें जिसे आपका लॉगिन किया हुआ खाता देख सकता है।

**बॉट के संदेश**
इस प्रारूप का लिंक भेजें: https://t.me/b/bot_username/message_id

**समूह के विषय**
निजी समूह के लिंक में विषय वाला पहला संदेश क्रमांक हटाकर लिंक भेजें।
सार्वजनिक समूह के लिए लिंक में `/c/` हटाकर भेजें।

**आम समस्या**
अगर बॉट चैनल में शामिल होने को कहे, तो अपने खाते से चैनल जाँचें और फिर कोशिश करें।

अगर बैच अटक जाए, तो /cancel भेजें।
"""

ADMIN_TXT = """
ADMINS PANEL 🛠️

➕ /add - Add user ID to the premium section.

➖ /rem - Remove user ID from the premium section.

🔍 /check - Check if a user ID is in the premium section.

📢 /broadcast - Broadcast a message without a forward tag.

📣 /announce - Broadcast a message with a forward tag.

📊 /stats - Check your bot's stats.
"""

SETTINGS_TXT = """
Welcome to the settings section. Here, you can choose button: caption or session and thumbnail.
"""

# === PREMIUM SETTINGS TEXT ===
PREMIUM_SETTINGS_TXT = """
⚙️ **सेटिंग्स पैनल – RADHEY SAVE BOT**

🛠️ अपनी पसंद के अनुसार बॉट तैयार करें:

• 📝 अपना कैप्शन चुनें
• 🖼️ थंबनेल तय करें
• 🔄 फ़ाइल का नाम बदलने का प्रारूप चुनें
• 🎯 गंतव्य चैट तय करें
• 🔐 लॉगिन या लॉगआउट करें

{creator}
"""

CAPTI0NS_TXT = """
Customize the bot's caption here to tailor it to your preferences and needs!
"""

THUMBNAIL_TXT = """
Customize the bot's thumbnail here to tailor it to your preferences and needs!
"""

SESSION_TXT = """
Customize the bot's session here to tailor it to your preferences and needs!
"""

CHANNEL_TXT = """
Customize the bot's channel here to tailor it to your preferences and needs!
"""

# ------------------------------------------------------------ #

# Command Help Menu for CMD

CMD_HELP_TXT = """
╔══════════════════════════════════════════════════════════════╗
║              🔧 BOT COMMAND HELP MENU 🔧                     ║
╚══════════════════════════════════════════════════════════════╝

📌 GENERAL COMMANDS:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 🔹 /start - Start the bot & show welcome message
 🔹 /help  - Show help menu with usage instructions
 🔹 /settings - Open settings panel

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📦 CONTENT COPY/DOWNLOAD COMMANDS:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 🔹 [Single Link] - Copy any media from Telegram
    Usage: Simply paste any Telegram message link
    Example: https://t.me/channel_name/12345
    Example: https://t.me/c/123456789/12345

 🔹 /batch - Download multiple messages in bulk
    Usage: /batch then provide start and end links
    Example: Start: https://t.me/c/123456/100
             End: https://t.me/c/123456/105
    Result: Downloads messages 100-105

 🔹 /cancel - Stop current batch processing
    Usage: /cancel

 🔹 /yt - Add a YouTube embed to the public website or search
    Usage: /yt <YouTube video link> or /yt <search words>
    Website publishing is owner-only; keyword search needs YOUTUBE_API_KEY

 🔹 /archive - Save an authorized video to your configured study group
    Usage: Reply to a video with /archive, or provide a direct HTTPS video-file URL

 🔹 /howtocopy - Detailed guide for copying media
    Usage: /howtocopy (shows step-by-step instructions) (works only during batch process)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

🔐 SESSION COMMANDS:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 🔹 /login - Login with your userbot session
    Usage: /login then send session string
    
 🔹 /logout - Logout and delete session
    Usage: /logout

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

⚙️ CUSTOMIZATION COMMANDS:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 🔹 Set Chat ID - Send messages to specific chat
 🔹 Set Rename Tag - Customize file rename tag
 🔹 Caption - Set custom caption for files
 🔹 Replace Words - Replace words in caption
 🔹 Remove Words - Remove specific words from caption
 🔹 Set Thumbnail - Set custom thumbnail image
 🔹 Remove Thumbnail - Delete current thumbnail
 🔹 Reset - Reset all settings to default

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

👑 ADMIN COMMANDS (Owner Only):
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 🔹 /add <user_id> <time> - Add premium user
    Example: /add 123456789 30d
    
 🔹 /rem <user_id> - Remove premium user
    Example: /rem 123456789
    
 🔹 /check <user_id> - Check premium status
    Example: /check 123456789
    
 🔹 /broadcast <text> - Broadcast message
 🔹 /announce <text> - Broadcast with forward tag
 🔹 /stats - View bot statistics
 🔹 /plan - Manage subscription plans

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📋 FILE EDIT HISTORY:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

╔═══════════════════════════════════════════════════════════════╗
║ File Path                              │ Status             ║
╠═══════════════════════════════════════════════════════════════╣
║ safe_repo/core/get_func.py             │ ✅ FIXED            ║
║ safe_repo/core/func.py                  │ ✅ WORKING          ║
║ safe_repo/core/script.py                │ ✅ UPDATED          ║
║ safe_repo/modules/main.py              │ ✅ WORKING          ║
║ safe_repo/modules/start.py              │ ✅ WORKING          ║
║ safe_repo/modules/login.py              │ ✅ WORKING          ║
║ safe_repo/modules/plans.py              │ ✅ WORKING          ║
║ safe_repo/modules/stats.py              │ ✅ WORKING          ║
║ safe_repo/modules/gcast.py              │ ✅ WORKING          ║
║ safe_repo/modules/eval.py               │ ✅ WORKING          ║
║ safe_repo/core/mongo/db.py              │ ✅ WORKING          ║
║ safe_repo/core/mongo/users_db.py       │ ✅ WORKING          ║
║ safe_repo/core/mongo/plans_db.py       │ ✅ WORKING          ║
║ config.py                              │ ✅ CONFIGURED        ║
║ app.py                                 │ ✅ WORKING          ║
╚═══════════════════════════════════════════════════════════════╝

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📊 BOT STATUS: 🟢 ONLINE

🔹 Clone Function: Working ✅
🔹 Private Channel: Working ✅
🔹 Public Channel: Working ✅
🔹 Batch Download: Working ✅
🔹 Session Login: Working ✅

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 💡 Tip: Use /settings to customize your experience!

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📋 COPY MEDIA EXAMPLES:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

🎯 PUBLIC CHANNEL:
• Link: https://t.me/channel_name/12345
• Bot Action: Downloads and uploads the media

🎯 PRIVATE CHANNEL:
• Link: https://t.me/c/123456789/12345
• Bot Action: Accesses via your session and copies

🎯 BOT MESSAGES:
• Link: https://t.me/b/bot_username/12345
• Bot Action: Copies bot messages and media

🎯 GROUP TOPICS:
• Private: https://t.me/c/123456789/12345
• Public: https://t.me/group_name/12345

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

⚠️ IMPORTANT NOTES:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

• 🔐 Login required for private content
• ⏳ Large files may take time to process
• 📊 Premium users get priority processing
• 🚫 Some content may be restricted by Telegram
• 🔄 Bot adds "BY @Radheyojha096" to all uploads

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📞 SUPPORT: @Radheyojha096
__**Powered by safe_repo**__
"""
