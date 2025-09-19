import logging
import re
from datetime import time
import requests
from bs4 import BeautifulSoup
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

# ✅ Dati del tuo bot
TOKEN = "8285519995:AAHOXWCSMrI2SSWyMGK8vkQLHI8rcRJ-tNw"
CHAT_ID = "-4912306987"
NUMERI_GRUPPO = [10, 16, 19, 23, 36]

# Orari invio automatico (usati quando saremo online h24)
ORA_PRANZO = time(13, 2)
ORA_SERA   = time(20, 35)

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("millionday-bot")

# --------- Lettura estrazione (più fonti, finto browser) ---------
def fetch_millionday_latest():
    HEADERS = {
        "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) "
                       "Chrome/127.0.0.0 Safari/537.36"),
        "Accept-Language": "it-IT,it;q=0.9,en;q=0.8",
    }
    sources = [
        "https://www.tuttomillionday.it/",
        "https://www.estrazionilottooggi.it/estrazione-millionday-oggi/",
    ]
    pat_num = re.compile(r"\b([1-9]|[1-4]\d|5[0-5])\b")
    for url in sources:
        try:
            r = requests.get(url, headers=HEADERS, timeout=12)
            r.raise_for_status()
            text = BeautifulSoup(r.text, "html.parser").get_text(" ", strip=True).lower()
            nums = [int(n) for n in pat_num.findall(text)]
            if len(nums) >= 5:
                return nums[:5], url
        except Exception as e:
            logger.warning(f"Errore fonte {url}: {e}")
    return None, None

# --------- Confronto vincita ---------
def check_win(giocata, estrazione):
    s1, s2 = set(giocata), set(estrazione)
    match = len(s1 & s2)
    premio = 0
    if match == 2: premio = 2
    elif match == 3: premio = 50
    elif match == 4: premio = 1000
    elif match == 5: premio = 1_000_000
    return match, premio

# --------- Estrazione da messaggi (piano B) ---------
def estrai_cinquina_da_testo(testo: str):
    nums = [int(n) for n in re.findall(r"\b([1-9]|[1-4]\d|5[0-5])\b", testo)]
    for i in range(0, max(0, len(nums) - 4)):
        blocco = nums[i:i+5]
        if len(set(blocco)) == 5:
            return blocco
    return None

# --------- Comandi ---------
async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = (
        "👋 Bot MillionDAY attivo!\n\n"
        "/postnow → messaggio di prova\n"
        "/shownumbers → mostra la vostra cinquina\n"
        "/checknow → prova a leggere l’estrazione\n"
        "/setdraw n1 n2 n3 n4 n5 → inserisci manualmente un’estrazione\n\n"
        "Puoi anche inoltrare un messaggio con 5 numeri → il bot calcola da solo."
    )
    await update.message.reply_text(msg)

async def postnow_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await context.bot.send_message(chat_id=CHAT_ID, text="✅ Test dal bot nel gruppo!")

async def shownumbers_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"Vostra cinquina: {', '.join(map(str, NUMERI_GRUPPO))}")

async def do_check_and_post(context: ContextTypes.DEFAULT_TYPE):
    estr, source = fetch_millionday_latest()
    if not estr:
        await context.bot.send_message(chat_id=CHAT_ID, text="⚠️ Non riesco a leggere i numeri MillionDAY ora.")
        return
    match, premio = check_win(NUMERI_GRUPPO, estr)
    msg = (
        f"🎯 Estratti: {', '.join(map(str, estr))}\n"
        f"Vostra giocata: {', '.join(map(str, NUMERI_GRUPPO))}\n"
    )
    if match >= 2:
        msg += f"✅ Presi {match} numeri"
        if premio > 0:
            msg += f" → Vincita stimata: €{premio}"
    else:
        msg += "❌ Nessuna vincita."
    if source:
        msg += f"\nFonte: {source}"
    await context.bot.send_message(chat_id=CHAT_ID, text=msg)

async def checknow_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("⏳ Controllo estrazione…")
    await do_check_and_post(context)

async def setdraw_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        parts = update.message.text.strip().split()
        seq = list(map(int, parts[1:]))
        if len(seq) != 5 or any(x < 1 or x > 55 for x in seq) or len(set(seq)) != 5:
            await update.message.reply_text("Formato: /setdraw n1 n2 n3 n4 n5 (numeri diversi 1..55)")
            return
        await gestisci_estrazione(seq, context)
    except Exception:
        await update.message.reply_text("Errore. Usa: /setdraw n1 n2 n3 n4 n5")

async def gestisci_estrazione(estr, context: ContextTypes.DEFAULT_TYPE):
    match, premio = check_win(NUMERI_GRUPPO, estr)
    msg = (
        f"🎯 Estratti: {', '.join(map(str, estr))}\n"
        f"Vostra giocata: {', '.join(map(str, NUMERI_GRUPPO))}\n"
    )
    if match >= 2:
        msg += f"✅ Presi {match} numeri"
        if premio > 0:
            msg += f" → Vincita stimata: €{premio}"
    else:
        msg += "❌ Nessuna vincita."
    await context.bot.send_message(chat_id=CHAT_ID, text=msg)

# Piano B: se qualcuno inoltra/scrive 5 numeri nel gruppo, il bot li riconosce
async def on_any_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        testo = (update.effective_message.text or "").strip()
        if not testo:
            return
        seq = estrai_cinquina_da_testo(testo)
        if not seq:
            return
        await gestisci_estrazione(seq, context)
    except Exception as e:
        logger.warning(f"Errore parsing messaggio: {e}")

def main():
    app = (
        Application
        .builder()
        .token(TOKEN)
        .build()
    )
    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("postnow", postnow_cmd))
    app.add_handler(CommandHandler("shownumbers", shownumbers_cmd))
    app.add_handler(CommandHandler("checknow", checknow_cmd))
    app.add_handler(CommandHandler("setdraw", setdraw_cmd))
    app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), on_any_message))

    logger.info("✅ Bot in ascolto…")
    app.run_polling()

if __name__ == "__main__":
    main()
