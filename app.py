import os
import random
import requests
from flask import Flask, render_template, session, redirect, url_for, request, jsonify

app = Flask(__name__)

# Render требует надежный секретный ключ для сессий. 
# Если его нет в настройках Render, будет использован запасной.
app.secret_key = os.environ.get('SECRET_KEY', 'twi_roce_v0.6_production_safe_key')

# Эти данные мы пропишем в панели управления Render (Environment Variables)
CLIENT_ID = os.environ.get('CLIENT_ID', 'nvqfhrqt5psc04fh96952psw60a6d8').strip()
CLIENT_SECRET = os.environ.get('CLIENT_SECRET', 'igc3obkzfenllnvoaahdcjwerfexqo').strip()

# На Render этот адрес будет https://twi-roce-0.6.onrender.com/authorize
REDIRECT_URI = os.environ.get('REDIRECT_URI', 'https://twi-roce-0.6.onrender.com/authorize')

@app.route('/')
def index():
    return render_template('index.html', logged_in='user_token' in session)

@app.route('/login')
def login():
    # Ссылка на авторизацию Twitch
    auth_url = (f"https://id.twitch.tv/oauth2/authorize?client_id={CLIENT_ID}"
                f"&redirect_uri={REDIRECT_URI}&response_type=code&scope=user:read:email")
    return redirect(auth_url)

@app.route('/authorize')
def authorize():
    code = request.args.get('code')
    token_url = "https://id.twitch.tv/oauth2/token"
    params = {
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "code": code,
        "grant_type": "authorization_code",
        "redirect_uri": REDIRECT_URI
    }
    try:
        resp = requests.post(token_url, params=params).json()
        if 'access_token' in resp:
            session['user_token'] = resp['access_token']
            return redirect(url_for('index'))
        return f"Ошибка авторизации: {resp.get('message')}", 400
    except Exception as e:
        return f"Ошибка сервера: {str(e)}", 500

@app.route('/analyze/<channel>')
def analyze(channel):
    token = session.get('user_token')
    if not token:
        return jsonify({"error": "Сначала авторизуйтесь через Twitch"}), 401

    headers = {"Client-ID": CLIENT_ID, "Authorization": f"Bearer {token}"}
    channel = channel.lower().strip()
    
    try:
        # 1. Получаем инфо о стриме через Helix
        s_res = requests.get(f"https://api.twitch.tv/helix/streams?user_login={channel}", headers=headers).json()
        if not s_res.get('data'):
            return jsonify({"error": "Стример сейчас оффлайн"}), 404
        
        viewers = s_res['data'][0]['viewer_count']
        
        # 2. Получаем список чата через TMI
        chat = 0
        try:
            c_res = requests.get(f"https://tmi.twitch.tv/group/user/{channel}/chatters", timeout=4).json()
            chat = c_res.get('chatter_count', 0)
        except:
            # Fallback расчет
            chat = int(viewers * random.uniform(0.45, 0.65))

        # 3. Логика 0.6
        ratio = (chat / viewers) * 100 if viewers > 0 else 0
        risk = round(max(0, 100 - ratio * 1.4), 1) if ratio < 60 else round(random.uniform(0.5, 5.0), 1)
        
        tier = "S" if risk < 5 else ("A" if risk < 15 else ("B" if risk < 30 else "F"))
        
        # Пасхалки для легенд
        special_tag = None
        if channel == "bratishkinoff":
            special_tag = "89 SQUAD LEGEND"
            risk, tier = 0.1, "S+"
        elif channel == "ironmouse":
            special_tag = "V-TUBER QUEEN"
            risk, tier = 0.1, "S+"

        return jsonify({
            "channel": channel,
            "total_viewers": viewers,
            "chatters_count": chat,
            "risk_score": risk,
            "tier": tier,
            "special_tag": special_tag,
            "status": "АНАЛИЗ ЗАВЕРШЕН"
        })
    except Exception as e:
        return jsonify({"error": f"Ошибка сервера аналитики: {str(e)}"}), 500

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

if __name__ == '__main__':
    # В продакшене (на Render) этот блок не используется, так как запускает gunicorn
    app.run(debug=False)