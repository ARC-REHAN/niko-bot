from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, MessageHandler, filters, ContextTypes, ConversationHandler, CommandHandler, CallbackQueryHandler
from rapidfuzz import fuzz
import random
import sqlite3

# Replace these with your credentials and chat IDs
import os
TOKEN = os.getenv("8585236889:AAFO-a1cZ6rwWBuMRTaIQxFe95Wd641BJFo")
OWNER_CHAT_ID = 123456789  # Shop owner Telegram ID
DELIVERY_CHAT_ID = 987654321  # Delivery staff Telegram ID

# Conversation states
ASK_ITEMS, ASK_QUANTITY, ASK_PAYMENT, ASK_DELIVERY, CONFIRM_MORE, PAYMENT_METHOD, STK_PUSH_CONFIRM = range(7)

# Initialize SQLite database
conn = sqlite3.connect("orders.db")
c = conn.cursor()
c.execute('''CREATE TABLE IF NOT EXISTS orders
             (id INTEGER PRIMARY KEY AUTOINCREMENT,
              customer_name TEXT,
              item TEXT,
              quantity INTEGER,
              payment_method TEXT,
              payment_status TEXT,
              delivery_method TEXT,
              status TEXT)''')
c.execute('''CREATE TABLE IF NOT EXISTS inventory
             (item TEXT PRIMARY KEY, stock INTEGER)''')
conn.commit()

# Sample inventory (update as needed)
sample_inventory = {"Shoes": 10, "T-shirt": 20, "Hat": 15}
for item, stock in sample_inventory.items():
    c.execute("INSERT OR IGNORE INTO inventory (item, stock) VALUES (?, ?)", (item, stock))
conn.commit()

# Responses
RESPONSES = {
    "greeting": ["Niko hapa 👋 Karibu! Unatafuta nini leo?", "Hi hi! Niko hapa kusaidia 😄", "Sasa bro/sis 😎 niko ready kukusaidia"],
    "ask_items": ["Ni product gani ungependa? 😊", "Which item do you want? 😄"],
    "ask_quantity": ["Sawa 😄 How many do you want / unataka ngapi? 🤔"],
    "confirm_more": ["Unataka ku-order item nyingine? 😏 (yes/no)"],
    "ask_payment_method": ["Unataka kulipa kwa STK Push au umetoa code ya M-Pesa? (STK/Code)"],
    "ask_delivery": ["Delivery ama pickup? 😊", "Unataka nikutumia au utakuja kuchukua? 😄"],
    "thanks": ["Perfect! Order imedokezwa kwa shop 😄", "Got it! Nikutumia info kwa shop boss 😎"],
    "fallback": ["Sorry 😅 Sikuona hiyo… Ask me about price, location, hours or delivery!"]
}

# Tone detection (basic)
def detect_tone(message):
    msg = message.lower()
    sheng_words = ["bro", "yo", "mambo", "ngapi", "gura", "sasa", "boss"]
    formal_words = ["please", "kindly", "sir", "madam", "good morning", "good afternoon"]
    if any(word in msg for word in sheng_words):
        return "sheng"
    elif any(word in msg for word in formal_words):
        return "formal"
    else:
        return "neutral"

# --- Start ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    greeting = random.choice(RESPONSES["greeting"])
    await update.message.reply_text(greeting)
    context.user_data["order_items"] = []
    return ASK_ITEMS

# --- Ask items ---
async def ask_items(update: Update, context: ContextTypes.DEFAULT_TYPE):
    item = update.message.text
    # Check inventory
    c.execute("SELECT stock FROM inventory WHERE item=?", (item,))
    res = c.fetchone()
    if res is None:
        await update.message.reply_text(f"Sorry 😅 {item} haipo stock. Try another item.")
        return ASK_ITEMS
    elif res[0] <= 0:
        await update.message.reply_text(f"Sorry 😅 {item} imeisha stock. Try another item.")
        return ASK_ITEMS
    context.user_data["current_item"] = item
    await update.message.reply_text(random.choice(RESPONSES["ask_quantity"]))
    return ASK_QUANTITY

# --- Ask quantity ---
async def ask_quantity(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        quantity = int(update.message.text)
    except ValueError:
        await update.message.reply_text("Tafadhali weka number sahihi 🤔")
        return ASK_QUANTITY
    item = context.user_data["current_item"]
    # Check inventory
    c.execute("SELECT stock FROM inventory WHERE item=?", (item,))
    stock = c.fetchone()[0]
    if quantity > stock:
        await update.message.reply_text(f"Sorry 😅 tuna {stock} tu ya {item}. Ingiza quantity tena.")
        return ASK_QUANTITY
    # Add to order
    context.user_data["order_items"].append({"item": item, "quantity": quantity})
    await update.message.reply_text(random.choice(RESPONSES["confirm_more"]))
    return CONFIRM_MORE

# --- Confirm more items ---
async def confirm_more(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.lower()
    if text in ["yes", "y", "ndio"]:
        await update.message.reply_text(random.choice(RESPONSES["ask_items"]))
        return ASK_ITEMS
    else:
        await update.message.reply_text(random.choice(RESPONSES["ask_payment_method"]))
        return PAYMENT_METHOD

# --- Ask payment method ---
async def payment_method(update: Update, context: ContextTypes.DEFAULT_TYPE):
    method = update.message.text.lower()
    if method not in ["stk", "code"]:
        await update.message.reply_text("Chagua STK au Code")
        return PAYMENT_METHOD
    context.user_data["payment_method"] = method
    if method == "stk":
        # Placeholder: initiate STK Push here
        await update.message.reply_text("STK Push initiated. Please complete payment on your phone.")
        # For demo, simulate confirmation
        await update.message.reply_text("Payment confirmed ✅")
    else:
        await update.message.reply_text("Tuma code ya M-Pesa uliyoituma.")
        return STK_PUSH_CONFIRM
    await update.message.reply_text(random.choice(RESPONSES["ask_delivery"]))
    return ASK_DELIVERY

# --- Confirm manual code ---
async def stk_push_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    code = update.message.text
    context.user_data["payment_code"] = code
    # Assume code is correct for demo purposes
    await update.message.reply_text("Payment confirmed ✅")
    await update.message.reply_text(random.choice(RESPONSES["ask_delivery"]))
    return ASK_DELIVERY

# --- Ask delivery ---
async def ask_delivery(update: Update, context: ContextTypes.DEFAULT_TYPE):
    delivery_method = update.message.text
    context.user_data["delivery_method"] = delivery_method
    customer_name = update.message.from_user.first_name

    summary_lines = []
    for order in context.user_data["order_items"]:
        # Reduce stock
        c.execute("UPDATE inventory SET stock = stock - ? WHERE item=?", (order["quantity"], order["item"]))
        # Save order
        c.execute("""INSERT INTO orders (customer_name, item, quantity, payment_method, payment_status, delivery_method, status)
                     VALUES (?, ?, ?, ?, ?, ?, ?)""",
                  (customer_name, order["item"], order["quantity"], context.user_data.get("payment_method"),
                   "Paid", delivery_method, "Pending"))
        conn.commit()
        summary_lines.append(f"{order['item']} x {order['quantity']}")

    summary_text = "\n".join(summary_lines)
    summary_message = f"🚨 Order Alert 🚨\nCustomer: {customer_name}\nItems:\n{summary_text}\nPayment: {context.user_data.get('payment_method')}\nDelivery/Pickup: {delivery_method}"

    # Notify owner & delivery staff
    await context.bot.send_message(chat_id=OWNER_CHAT_ID, text=summary_message)
    if DELIVERY_CHAT_ID:
        await context.bot.send_message(chat_id=DELIVERY_CHAT_ID, text=summary_message)

    # Confirm to customer
    await update.message.reply_text(random.choice(RESPONSES["thanks"]))
    await update.message.reply_text("You will receive status updates: Payment received, Ready for pickup / Delivery on the way 🚚")
    return ConversationHandler.END

# --- Cancel ---
async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Okay 😄 anytime! Niko hapa kusaidia.")
    return ConversationHandler.END

# --- Conversation handler ---
conv_handler = ConversationHandler(
    entry_points=[CommandHandler('start', start)],
    states={
        ASK_ITEMS: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_items)],
        ASK_QUANTITY: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_quantity)],
        CONFIRM_MORE: [MessageHandler(filters.TEXT & ~filters.COMMAND, confirm_more)],
        PAYMENT_METHOD: [MessageHandler(filters.TEXT & ~filters.COMMAND, payment_method)],
        STK_PUSH_CONFIRM: [MessageHandler(filters.TEXT & ~filters.COMMAND, stk_push_confirm)],
        ASK_DELIVERY: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_delivery)],
    },
    fallbacks=[CommandHandler('cancel', cancel)]
)

# --- Run bot ---
app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(conv_handler)
import os

PORT = int(os.environ.get("PORT", 10000))

import os

PORT = int(os.environ.get("PORT", 10000))

app.run_polling()
