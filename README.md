# HTML Hosting + Telegram Mini Bot

Member HTML paste/upload kore nijer link `/s/<id>` pay, coding server-e thake
(encoded kore pathano hoy, view-source-e asol HTML shohoje dekha jay na).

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

**Telegram Mini Bot:** `/start /app /create /sites /plan /refer /deposit /balance /admin`
— protita command notun page khule. Registration/Login nai, auto login.
Admin-er kono password nai, shudhu `ADMIN_TELEGRAM_ID` mille Admin Panel khule.

## Railway env
- `BOT_TOKEN` — BotFather theke (chat-e dibe na)
- `PUBLIC_URL` — na dile `RAILWAY_PUBLIC_DOMAIN` theke nibe
- `ADMIN_TELEGRAM_ID` — na dile default admin ID
- Volume `/data` lagao, jate database na hare.

QuickPay Brand Key Admin Panel → Auto Deposit-e bosao (SMS Secret na).
