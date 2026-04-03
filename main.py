import telebot
import asyncio
import aiohttp
import time
import os
import random
import re
import threading
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiohttp import ClientSession, ClientTimeout, TCPConnector

from proxy import check_proxy, parse_proxy_input

BOT_TOKEN = '7391498765:AAGFs8SlD3FXJO5YD492DrGzFG5taUEuja8'
bot = telebot.TeleBot(BOT_TOKEN, threaded=True)

# Turbo Configuration 
MAX_TIMEOUT = 2  
MAX_CONNECTIONS = 500
MAX_WORKERS = 200 
RESULTS_BATCH_SIZE = 20
PROGRESS_UPDATE_INTERVAL = 0.5 
REGISTERED_FILE = 'registered.txt'

mpx_running = {}
mpx_files = {}

def is_registered(user_id):
    if not os.path.exists(REGISTERED_FILE):
        return False
    with open(REGISTERED_FILE, 'r') as f:
        return str(user_id) in f.read()

def register_user(user_id):
    with open(REGISTERED_FILE, 'a') as f:
        f.write(f"{user_id}\n")

async def async_check_proxy(session, proxy):
    """Ultra-optimized async proxy checker"""
    try:
        start_time = time.monotonic()
        result, is_working = await asyncio.wait_for(
            check_proxy(proxy, session),
            timeout=MAX_TIMEOUT
        )
        elapsed = time.monotonic() - start_time
        return proxy, result, is_working, elapsed, None
    except asyncio.TimeoutError:
        return proxy, "TimeoutError|Timeout after 2 seconds", False, MAX_TIMEOUT, None
    except Exception as e:
        return proxy, f"Error|{str(e)}", False, 0, str(e)

async def check_proxies_async(proxies, user_id):
    """Turbo-charged async checking with massive connection pool"""
    timeout = ClientTimeout(total=MAX_TIMEOUT)
    connector = TCPConnector(
        limit=MAX_CONNECTIONS,
        limit_per_host=20,
        force_close=True,  # Better for high throughput
        enable_cleanup_closed=True  # Faster connection recycling
    )
    
    async with ClientSession(timeout=timeout, connector=connector) as session:
        semaphore = asyncio.Semaphore(MAX_WORKERS)
        
        async def limited_check(proxy):
            async with semaphore:
                return await async_check_proxy(session, proxy)
        
        tasks = [limited_check(proxy) for proxy in proxies]
        return await asyncio.gather(*tasks, return_exceptions=True)

def create_dev_button():
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton("𝗗𝗘𝗩", url="t.me/@Dhruv0757"))
    return markup

@bot.message_handler(commands=['start'])
def start_handler(msg):
    bot.reply_to(msg, "⚡  Turbo PROXY CHECKER ⚡\n\nUse /register to get started\n/px for single proxy\n/mpx for mass check (BLAZING FAST)", 
                 reply_markup=create_dev_button())

@bot.message_handler(commands=['register'])
def reg(msg):
    user_id = msg.from_user.id
    if not is_registered(user_id):
        register_user(user_id)
        bot.reply_to(msg, "✅ Registered! Now you can use /px and /mpx", 
                     reply_markup=create_dev_button())
    else:
        bot.reply_to(msg, "Already registered ✅", 
                     reply_markup=create_dev_button())

@bot.message_handler(commands=['px'])
def check_single_proxy(msg):
    user_id = msg.from_user.id
    if not is_registered(user_id):
        return bot.reply_to(msg, "❌ Not registered. Use /register", 
                           reply_markup=create_dev_button())

    args = msg.text.split(maxsplit=1)
    if len(args) < 2:
        return bot.reply_to(msg, "❌ Send proxy like: /px ip:port:user:pass", 
                           reply_markup=create_dev_button())

    proxy_raw = args[1].strip().replace("https://", "").replace("http://", "")
    try:
        parsed = parse_proxy_input(proxy_raw)
        start_time = time.time()
        
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        result = loop.run_until_complete(async_check_proxy(None, parsed))
        loop.close()
        
        proxy, result, is_working, duration, error = result
        result_clean = re.sub(r'\x1b\[[0-9;]*m', '', result)
        status_icon = "✅" if is_working else "❌"
        proxy_display = f"<code>{parsed}</code>"

        response = (
            f"✦━━━[ ᴛᴜʀʙᴏ ᴄʜᴇᴄᴋ ]━━━✦\n\n"
            f"{proxy_display}\n"
            f"⏱ <b>Time:</b> <code>{duration:.2f}s</code>\n"
            f"📶 <b>Status:</b> {status_icon} <code>{result_clean.split('|')[2].strip()}</code>\n"
            f"🌐 <b>Response:</b> <code>{result_clean.split('|')[-1].strip()}</code>"
        )

        bot.reply_to(msg, response, parse_mode='HTML', 
                     reply_markup=create_dev_button())

    except Exception as e:
        bot.reply_to(msg, f"❌ Error: {e}", 
                     reply_markup=create_dev_button())

@bot.message_handler(commands=['mpx'])
def mpx_check(msg):
    user_id = msg.from_user.id
    if not is_registered(user_id):
        return bot.reply_to(msg, "❌ Not registered. Use /register", 
                           reply_markup=create_dev_button())

    if not msg.reply_to_message:
        return bot.reply_to(msg, "❌ Reply to proxy list .txt file or message", 
                           reply_markup=create_dev_button())

    reply = msg.reply_to_message
    text = ""
    if reply.document:
        file_info = bot.get_file(reply.document.file_id)
        text = bot.download_file(file_info.file_path).decode('utf-8', errors='ignore')
    else:
        text = reply.text

    raw_proxies = [line.strip().replace("https://", "").replace("http://", "") for line in text.splitlines() if line.strip()]

    try:
        proxies = [parse_proxy_input(p) for p in raw_proxies]
    except Exception as e:
        return bot.reply_to(msg, f"❌ Error parsing proxies: {e}", 
                           reply_markup=create_dev_button())

    if not proxies:
        return bot.reply_to(msg, "❌ No valid proxies found", 
                           reply_markup=create_dev_button())

    mpx_running[user_id] = True
    working, dead = [], []
    rand_id = str(random.randint(10000000, 99999999))
    working_path = f"approved_{rand_id}.txt"
    dead_path = f"rejected_{rand_id}.txt"
    mpx_files[user_id] = (working_path, dead_path)

    total = len(proxies)
    progress_msg = bot.send_message(user_id, "🚀 TURBO CHECK INITIATED...", 
                                   reply_markup=create_dev_button())

    # Create a dictionary to store progress data
    progress_data = {
        'total_checked': 0,
        'start_time': time.time()
    }

    async def process_proxies():
        nonlocal working, dead
        
        results = await check_proxies_async(proxies, user_id)
        
        for result in results:
            if not mpx_running.get(user_id):
                break
                
            if isinstance(result, Exception):
                dead.append(f"Error: {str(result)}")
                progress_data['total_checked'] += 1
                continue
                
            proxy, result, is_working, elapsed, error = result
            result_clean = re.sub(r'\x1b\[[0-9;]*m', '', result)
            response_msg = result_clean.split('|')[-1].strip()

            progress_data['total_checked'] += 1
            if is_working:
                working.append(proxy)
                try:
                    bot.send_message(
                        user_id,
                        f"✅ WORKING PROXY\n\n<code>{proxy}</code>\n"
                        f"⏱ <b>Time:</b> <code>{elapsed:.2f}s</code>\n"
                        f"🌐 <b>Response:</b> <code>{response_msg}</code>",
                        parse_mode='HTML',
                        reply_markup=create_dev_button()
                    )
                except:
                    pass
            else:
                dead.append(f"{proxy} | {response_msg}")

            # Update progress
            if progress_data['total_checked'] % 10 == 0 or progress_data['total_checked'] == total:
                update_progress(user_id, progress_msg.message_id, total, len(working), len(dead), progress_data)

    def update_progress(chat_id, msg_id, total, working, dead, progress_data):
        elapsed = time.time() - progress_data['start_time']
        speed = progress_data['total_checked'] / elapsed if elapsed > 0 else 0
        
        # Calculate ETA
        remaining = total - progress_data['total_checked']
        eta = remaining / speed if speed > 0 else 0
        
        # Progress bar
        bar_len = 20
        filled = int(bar_len * progress_data['total_checked'] / total) if total else 0
        bar = '█' * filled + '░' * (bar_len - filled)
        
        try:
            bot.edit_message_text(
                f"🚀 𝙏𝙧𝙤𝙡𝙡 𝙏𝙪𝙧𝙗𝙤 𝘾𝙝𝙚𝙘𝙠𝙚𝙧\n\n"
                f"[{bar}] {progress_data['total_checked']}/{total}\n"
                f"✅ <b>Good:</b> {working} | ❌ <b>Bad:</b> {dead}\n"
                f"⚡ <b>Speed:</b> {speed:.1f} proxies/sec\n"
                f"⏳ <b>ETA:</b> {eta:.1f}s",
                chat_id,
                msg_id,
                parse_mode='HTML',
                reply_markup=create_dev_button()
            )
        except:
            pass

    def run_async():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(process_proxies())
        loop.close()
        
        finalize_results(user_id, progress_msg.message_id, total, working, dead, working_path, dead_path, progress_data)

    threading.Thread(target=run_async).start()

def finalize_results(user_id, msg_id, total, working, dead, working_path, dead_path, progress_data):
    total_time = time.time() - progress_data['start_time']
    
    # Save results
    with open(working_path, 'w') as w:
        w.write('\n'.join(working))
    with open(dead_path, 'w') as d:
        d.write('\n'.join(dead))

    # Send summary
    summary = (
        f"✦━━━[ TURBO CHECK COMPLETE ]━━━✦\n\n"
        f"✅ <b>Working:</b> {len(working)}\n"
        f"❌ <b>Dead:</b> {len(dead)}\n"
        f"📊 <b>Total:</b> {total}\n"
        f"⏱ <b>Total Time:</b> <code>{total_time:.2f}s</code>\n"
        f"⚡ <b>Speed:</b> <code>{total/total_time:.1f} proxies/sec</code>"
    )
    
    bot.edit_message_text(summary, user_id, msg_id, parse_mode='HTML',
                         reply_markup=create_dev_button())
    
    # Send files
    if os.path.exists(working_path) and os.path.getsize(working_path) > 0:
        bot.send_document(user_id, open(working_path, 'rb'), caption="✅ Working Proxies",
                         reply_markup=create_dev_button())
    if os.path.exists(dead_path) and os.path.getsize(dead_path) > 0:
        bot.send_document(user_id, open(dead_path, 'rb'), caption="❌ Dead Proxies",
                         reply_markup=create_dev_button())
    
    # Cleanup
    mpx_running[user_id] = False
    try:
        os.remove(working_path)
        os.remove(dead_path)
    except:
        pass

@bot.message_handler(commands=['stop'])
def stop_mpx(msg):
    user_id = msg.from_user.id
    mpx_running[user_id] = False
    bot.reply_to(msg, "🛑 Stopping turbo check...",
                reply_markup=create_dev_button())

if __name__ == '__main__':
    print("⚡ Turbo Proxy Checker started...")
    bot.infinity_polling()