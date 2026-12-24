# HTML Hosting + Telegram Mini Bot

Member HTML paste/upload kore nijer link `/s/<id>` pay. Coding server-e thake
(encoded kore pathano hoy, view-source-e asol HTML shohoje dekha jay na).

**Plan nai.** Balance system:
- Manual deposit: bKash/Nagad/Rocket number-e taka + TrxID, Admin approve korle credit (ekbar-i).
- Auto deposit: QuickPay payment link, pay + VERIFY/callback-e ekbar-i credit.
- Link toirite Admin-set price balance theke kate (default ৳10, Admin Panel theke 0 = free kora jay).

**Admin Panel full control** (`/admin`, side menu): Dashboard, Users
(balance add/cut/set, ban, delete), Sites (ON/OFF, delete), Deposits
(approve/reject), Deposit Setting (QuickPay Brand Key check kore save,
manual number, min/max, ON/OFF), Site Setting (name, welcome, announcement,
link price, maintenance), Mini Bot status.

**Telegram Mini Bot:** command dile notun page khule —
`/start /app /create /sites /deposit /balance /admin`.
**Registration/Login nai** — Mini Bot theke khulle auto login (initData verify), email/password login bondho. **Admin-er kono password nai** —
Admin Panel shudhu mini bot theke `ADMIN_TELEGRAM_ID` mille khulbe,
email/password diye admin login hobe na. Purono email/password admin
account thakle server start-e tar password login bondho hoye data
Telegram admin account-e chole jabe.

## Railway env
- `BOT_TOKEN` — BotFather theke bot token (chat-e dibe na, Railway env-e bosao)
- `PUBLIC_URL` — deploy-er por Railway domain, jemon `https://xxx.up.railway.app`
  (na dile `RAILWAY_PUBLIC_DOMAIN` theke nije nibe)
- `ADMIN_TELEGRAM_ID` — admin-er Telegram ID (na dile default admin ID thakbe)
- Volume `/data` lagao, jate database na hare.

QuickPay Brand Key Admin Panel → Deposit Setting-e bosao (SMS Secret na).
Key save-er age server diye check hoy, bhul key save hoy na.

Honest limit: browser-e page cholte HTML browser-e jetei hobe, tai
view-source 100% lukano jay na; encoded + right-click badha diye shohoj copy bondho.
