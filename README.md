# HTML Hosting + Telegram Mini Bot

Member HTML paste kore link `/s/<id>`, ar **All Coding Hosting**-e ZIP ba
HTML/CSS/JS/PHP/Python/chhobi sob coding file upload kore link `/h/<id>/` pay
(khali HTML na). Coding server-e thake, HTML loader diye jay — view-source-e
asol HTML shohoje dekha jay na. All Coding Hosting-e cPanel nai; cPanel-er
jonno member panel-e **alada cPanel button** (Home/My Sites/Profile/drawer/bot),
cPanel plan-e thaklei khulbe. Honest limit: static hosting — HTML/CSS/JS site
cholbe, PHP/Python server code file hishebe thakbe, run hobe na, public
link-e server-code source-o deya hobe na.

**Design:** sada (white) design, rongin gradient button, side drawer menu,
bottom-e shudhu Home + Menu, emoji nai (SVG icon), bKash/Nagad/Rocket asol logo pic.
Admin Panel alada page, sada side-menu design, protita feature alada page.

**Plan system:** hosting korte plan kinte hobe.
- Admin Panel → Plans: plan create/edit/delete (name, price, days, site limit,
  0 = Unlimited), ON/OFF. Default Starter ৳50/30din/5site, Pro ৳100/30din/20site,
  Premium ৳250/90din/Unlimited.
- Member deposit kore balance diye plan kene, meyad thakle din jog hoy.

**Refer system:** prottek member-er refer link `https://t.me/<bot>?start=ref_CODE`.
Bondhu oi link diye eshe plan kinle referrer prothombar fixed bonus (default ৳10)
+ proti plan kenay commission (default 5%) balance-e pay, bot-e message-o jay.
Admin Panel → Refer Setting theke ON/OFF, bonus, percent bodlano jay.

**Force Join Channel:** Admin Panel → Force Join Channel-e channel jog korle
join na kora member panel bebohar korte parbe na (Admin bad). Bot-ke protita
channel-er **Admin** korte hobe, channel jog kore Test button-e jachai koro.

**Deposit:**
- Manual: bKash/Nagad/Rocket number-e taka + TrxID. Submit korlei **Admin-er
  bot-e message ashe** Approve/Reject button shoho; approve korle ekbar-i credit,
  member-o bot-e message pay. Eki TrxID dubar cholbe na.
- Auto: QuickPay payment link, pay + VERIFY/callback-e ekbar-i credit.
  Brand Key save-er age check hoy, bhul key (SMS Secret) save hoy na.

**Security:** panel shudhu Telegram Mini Bot initData (signature check) diye
khule — Chrome/browser-e link khulle shudhu chhoto block page, panel-er
coding/design jay na. Session 12 ghonta, notun Telegram login-e purono
session batil (cookie copy kore Chrome-e nileo purono cookie cholbe na).
Member site sandbox (alada origin) e chole — panel cookie/admin-e
haat dite pare na; CSRF protection, session token hash + expiry, rate limit,
security header (CSP/HSTS/nosniff), initData signature + purono login block,
banned user block, server file/.env 403, right-click/F12 badha.
Honest limit: browser-e page cholte HTML browser-e jetei hobe, tai view-source
100% lukano jay na; encoded + sandbox diye shohoj copy o khoti bondho.
Note: sandbox-er karone member site-e localStorage kaj nao korte pare.

**Telegram Mini Bot:** `/start /app /create /sites /plan /cpanel /bothosting /refer /deposit /balance /admin`
— protita command notun page khule. Registration/Login nai, auto login.
Admin-er kono password nai, shudhu `ADMIN_TELEGRAM_ID` mille Admin Panel khule.

## Railway env
- `BOT_TOKEN` — BotFather theke (chat-e dibe na)
- `PUBLIC_URL` — na dile `RAILWAY_PUBLIC_DOMAIN` theke nibe
- `ADMIN_TELEGRAM_ID` — na dile default admin ID
- Volume `/data` lagao, jate database na hare.

QuickPay Brand Key Admin Panel → Auto Deposit-e bosao (SMS Secret na).

**cPanel (বড় সাইট hosting):**
- cPanel **সম্পূর্ণ আলাদা page/design** — সাদা side menu (Dashboard / আমার সাইট /
  নতুন সাইট / প্রতিটা সাইটের File Manager), member panel-এর bottom nav নেই।
  Admin Panel-ও একইভাবে সম্পূর্ণ আলাদা page, নিজের side menu সহ।
- Admin Panel → Plans: plan তৈরি/edit-এর সময় **cPanel থাকবে কিনা** ON/OFF আর
  **cPanel Storage MB** (0 = Unlimited) set করা যায়। Default Starter-এ cPanel নেই,
  Pro-তে 50 MB, Premium-এ 500 MB।
- Member-এর active plan-এ cPanel না থাকলে /cpanel-এ **Lock page** দেখাবে,
  cPanel-ওয়ালা plan কিনলেই খুলবে। Plan-এর মেয়াদ শেষ হলে সাইটও বন্ধ থাকবে,
  ফাইল delete হবে না।
- File Manager: ফাইল/folder/ZIP upload, নতুন ফাইল/folder, edit, rename,
  delete, download, পুরো সাইট ZIP download। এক ফাইল সর্বোচ্চ 10 MB, ZIP 12 MB।
- বড় সাইটের লিংক `/h/<id>/` — index.html, style.css, script.js, ছবি, folder,
  অন্য page (about.html) সব সত্যি সত্যি চলবে। HTML page loader দিয়ে আসে,
  view-source-এ আসল HTML coding থাকে না; CSS/JS/ছবি ফাইল সরাসরি যায়।
- Static hosting: HTML/CSS/JS/ছবি/font/media চলবে, PHP/server code চলবে না।
- বটে `/cpanel` command আর /start-এ cPanel বাটন আছে।

**Bot button colourful:** /start-এ blue/green/red (primary/success/danger) button + emoji,
premium custom emoji icon; owner Premium na hole / purono app-e style na cholle
plain emoji button diye auto fallback, message atke thakbe na.

**Bot Hosting (Python Bot):**
- Member Panel / বটে **Bot Hosting** বাটনে চাপ দিলে mini app-এর মধ্যে **আলাদা
  নতুন page** খুলবে (সাদা side-menu design, member bottom nav নেই)। বটে
  `/bothosting` command-ও আছে।
- Python bot **ZIP / .py ফাইল** upload, **BOT_TOKEN + env panel-এই** দিতে হবে
  (chat-এ না) — encrypted থাকে, masked দেখায়, log-এও token লুকানো থাকে।
  `main.py`/`bot.py` entry নিজে ধরে, চাইলে বদলানো যায়। `requirements.txt`
  থাকলে package নিজে install হবে।
- **Start / Stop / Restart + Log**, ফাইল edit/upload-replace/ZIP download/delete।
  Crash হলে auto-restart (ঘণ্টায় সর্বোচ্চ 5 বার), server restart হলেও চালু bot
  আবার উঠবে।
- **Plan lock:** Admin Panel → Plans-এ plan তৈরি/edit-এর সময় **Bot Hosting
  থাকবে কিনা ON/OFF + Bot limit** set করা যায়। Default Starter-এ নেই,
  Pro-তে 1টা bot, Premium-এ 3টা bot। Plan-এর মেয়াদ শেষ / ব্যান হলে bot
  auto বন্ধ, ফাইল থাকবে — আবার plan কিনলে চালু হবে।
- Admin Panel → **Bot Hosting**: সব bot দেখা, Start/Stop/Delete, global
  Bot Hosting ON/OFF।
- Security: member-এর Python code server-এ subprocess-এ চলে — আলাদা uid
  (database/অন্যের bot পড়তে পারবে না), clean env (panel-এর secret নেই),
  memory/file/process limit। সৎ কথা: এটা full VM sandbox না, code server-এই
  চলে — দক্ষ member network/file access চেষ্টা করতে পারবে, limit দিয়ে ক্ষতি
  কমানো হয়েছে। Bot বেশি হলে Railway RAM/CPU খরচ বাড়বে।

**Hosting Notice (Admin Panel → Hosting Notice):**
- কেউ site hosting করলেই (All Coding / এক পেজের HTML / cPanel সাইট) সোজা
  Admin-এর বটে message: member নাম/username, Telegram ID, সাইটের লিংক +
  লিংক খোলার বাটন।
- কেউ bot hosting করলে message-এ member ID, bot username আর coding ZIP।
  BOT_TOKEN/env কখনোই পাঠানো হয় না; code-এ token লেখা থাকলেও মুছে দেওয়া হয়।
- Admin Panel থেকে ON/OFF: site notice, bot notice, coding ZIP, নিজে hosting
  করলেও notice, আর message কোন Chat ID-তে যাবে (খালি = Admin নিজে)।
  Test message বাটনও আছে।
- Bot Hosting সবসময় mini app-এর মধ্যে আলাদা নতুন page-এ খুলবে, সব bot
  hosting ওইখানেই। Member panel-এ (member/cPanel/Bot Hosting page) Admin
  Panel-এর কোনো link/button নেই — Admin Panel শুধু বটে `/admin` দিয়ে খুলবে।

**Welcome + Home button + Gift Code + Admin full control (update):**
- Bot Hosting page খুললেই **welcome message** আসবে, বের হওয়ার জন্য
  **Member Panel / Home** বাটন থাকবে। cPanel page-এও একই। Home-এও welcome card।
  সব welcome লেখা Admin Panel → **Welcome / Site Setting** থেকে set করা যায়।
- Home-এ AutoPay-এর মতো সামনে সব দরকারি রঙিন button: **Bot Hosting,
  Site Hosting, cPanel, Plan, Auto Pay, Manually Pay, Gift Code, Refer,
  আমার সাইট, প্রোফাইল**। কোনটা দেখাবে Admin Panel থেকে ON/OFF করা যায়।
- **Gift Code:** Admin Panel → **Gift Code** থেকে code তৈরি (নিজের code বা
  auto), ব্যালেন্স (৳) আর/বা plan, কয়জন ব্যবহার করতে পারবে (0 = Unlimited),
  মেয়াদ দিন, ON/OFF/delete, Copy Code, redeem history। Member **Gift Code**
  button/page (`/gift`, বটে `/gift` command) থেকে redeem করবে — এক ID এক
  code একবারই, limit শেষ হলে চলবে না, redeem হলেই Admin-এর বটে message।
- **Admin full control:** সব Site/cPanel/Bot-এ ON/OFF + delete, সব একসাথে
  OFF/ON, bot Start/Stop/Restart/Log/Coding ZIP, site HTML/ZIP download,
  owner নাম/Telegram ID দেখা। Global **Site Hosting / cPanel / Bot Hosting /
  Gift Code** OFF করলে member-এর বন্ধ, Admin-এর নিজের সব খোলা থাকবে।
- **Admin ID থেকে টাকা কাটবে না:** Admin plan কিনলে balance কাটবে না,
  Admin balance cut/set-কম করাও বন্ধ।
