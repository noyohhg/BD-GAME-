# HTML Hosting + Telegram Mini Bot

Member HTML paste/upload kore nijer link `/s/<id>` pay. Coding server-e thake
(encoded kore pathano hoy, view-source-e asol HTML shohoje dekha jay na).

**Design QuickPay site-er moto:** dark blue + gold, side drawer menu,
bottom-e shudhu Home + Menu, emoji nai (SVG icon), bKash/Nagad/Rocket
asol logo pic.

**Plan system:** hosting korte plan kinte hobe.
- Admin Panel → Plans: plan create/edit/delete (name, price, days,
  site limit, 0 = Unlimited), ON/OFF. Default Starter ৳50/30din/5site,
  Pro ৳100/30din/20site, Premium ৳250/90din/Unlimited — Admin bodlate parbe.
- Member deposit kore balance diye plan kene, meyad thakle din jog hoy,
  site limit shesh/meyad shesh hole notun hosting bondho, plan kinte bolbe.
- Admin Users page theke free plan dite parbe, Plan Sales-e bikri dekhbe.

**Deposit:**
- Manual: bKash/Nagad/Rocket number-e taka + TrxID, Admin approve korle
  credit (ekbar-i, eki TrxID dubar cholbe na).
- Auto: QuickPay payment link, pay + VERIFY/callback-e ekbar-i credit.
  Brand Key save-er age check hoy, bhul key (SMS Secret) save hoy na.

**Admin Panel full control** (`/admin`, alada page, side menu): Dashboard,
Users (balance, plan dao, ban, delete), sob Sites, Plans, Plan Sales,
Deposits (approve/reject), Auto Deposit, Manual Deposit, Site Setting,
Mini Bot status.

**Telegram Mini Bot:** command dile notun page khule —
`/start /app /create /sites /plan /deposit /balance /admin`.
**Registration/Login nai** — Mini Bot theke khulle auto login (initData
verify). **Admin-er kono password nai** — Admin Panel shudhu mini bot
theke `ADMIN_TELEGRAM_ID` mille khulbe.

## Railway env
- `BOT_TOKEN` — BotFather theke bot token (chat-e dibe na, Railway env-e bosao)
- `PUBLIC_URL` — Railway domain (na dile `RAILWAY_PUBLIC_DOMAIN` theke nibe)
- `ADMIN_TELEGRAM_ID` — admin-er Telegram ID (na dile default admin ID thakbe)
- Volume `/data` lagao, jate database na hare.

QuickPay Brand Key Admin Panel → Auto Deposit-e bosao (SMS Secret na).

Honest limit: browser-e page cholte HTML browser-e jetei hobe, tai
view-source 100% lukano jay na; encoded + right-click badha diye shohoj copy bondho.
